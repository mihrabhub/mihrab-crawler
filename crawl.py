"""Reads the official moon-sighting statements and publishes offsets.json, what the app downloads.

Runs every few hours (GitHub Actions). An announcement counts whenever it is published, not on a set night:
for the months that started (by Umm al-Qura) in the last 40 days or start within 3 days, each country's
official sources (sources.json) are read; a start is kept only when the sources that speak agree, and goes to
months.json with its evidence (url and sentence). offsets.json carries only, per country, the months that
differ from Umm al-Qura in days, plus the corrections of the Umm al-Qura table itself (uq_fixes.json).

  python crawl.py
  python crawl.py --today 2027-02-07 --dry
"""
import argparse
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import announce
import turkey
import extract
import ummalqura

ROOT = Path(__file__).parent
KEEP_MONTHS = 24


def fetch_raw(url: str) -> str:
    data, ctype = extract.get(url)
    return extract.decode(data, ctype)


def to_text(raw: str) -> str:
    return extract.html_text(raw)


def fetch(url: str) -> str:
    return extract.document(url)[0]


def published(raw: str) -> date | None:
    m = re.search(r'"datePublished"\s*(?:content=|:)\s*"(\d{4}-\d{2}-\d{2})', raw) or re.search(
        r'article:published_time"\s+content="(\d{4}-\d{2}-\d{2})', raw)
    return date.fromisoformat(m.group(1)) if m else None


def pages(src, today: date):
    """The texts to read for one source, with their publication date when the page gives one:
      "url"                                  the page (HTML, PDF or image)
      {"page": url, "attach": re}            the page and the PDFs / images it links (statements as files)
      {"list", "link", "base", "take", "attach"}  the newest announcements linked from a listing (and their files)
    Only documents that speak of the moon are kept."""
    if isinstance(src, str):
        src = {"page": src}
    if "page" in src:
        urls = [src["page"]]
    else:
        raw = fetch_raw(src["list"])
        links = sorted(set(re.findall(src["link"], raw)), key=lambda l: [int(n) for n in re.findall(r"\d+", l)], reverse=True)
        urls = [src.get("base", "") + l for l in links[: src.get("take", 12)]]
    for url in urls:
        try:
            text, _, raw = extract.document(url)
        except Exception as e:
            print(f"! {url}: {e}", file=sys.stderr)
            continue
        pub = published(raw) if raw else None
        if extract.MOON.search(text):
            yield url, text, pub
        if raw and "attach" in src:
            for a in extract.attachments(url, raw, src["attach"] or None, src.get("attach_take", 3)):
                try:
                    t = extract.document(a)[0]
                except Exception as e:
                    print(f"! {a}: {e}", file=sys.stderr)
                    continue
                if extract.MOON.search(t):
                    yield a, t, pub


def base(year: int, month: int, fixes: dict) -> date | None:
    """Umm al-Qura's start, with the published corrections of the table itself (uq_fixes.json)."""
    s = ummalqura.start(year, month)
    return None if s is None else s + timedelta(days=fixes.get(f"{year}-{month:02d}", 0))


def candidates(today: date, fixes: dict) -> list[tuple[int, int, date]]:
    """The months an announcement found today can be about: those that started (by Umm al-Qura) in the last
    40 days or start within 3 days. An announcement is read whenever it is published, not on a set night."""
    y, m = ummalqura.month_of(today)
    out = []
    for k in (-1, 0, 1):
        i = y * 12 + m - 1 + k
        yy, mm = i // 12, i % 12 + 1
        s = base(yy, mm, fixes)
        if s is not None and (s - today).days <= 3 and (today - s).days <= 40:
            out.append((yy, mm, s))
    return out


def sentence(text: str, d: date) -> str:
    for line in re.split(r"[\n.؛]", text):
        if any(w in line for w in announce.WEEKDAYS) and any(n in line for ns in announce.MONTHS.values() for n in ns):
            return re.sub(r"\s+", " ", line).strip()[:240]
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--today")
    ap.add_argument("--dry", action="store_true")
    args = ap.parse_args()
    today = date.fromisoformat(args.today) if args.today else datetime.now(timezone.utc).date()
    fixes = json.loads((ROOT / "uq_fixes.json").read_text(encoding="utf-8"))["months"]
    months_wanted = candidates(today, fixes)
    sources = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    out_path = ROOT / "months.json"
    data = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {"countries": {}, "evidence": {}}
    changed = False

    # country -> month key -> (start, evidence)
    decided: dict[str, dict[str, tuple[date, list]]] = {}
    for country, entry in sources["countries"].items():
        if not entry.get("verified"):
            continue
        votes: dict[str, dict[date, list]] = {}
        for src in entry.get("sources", []):
            try:
                for url, text, pub in pages(src, today):
                    for y, m, start in months_wanted:
                        # The page must be from this month's turn: last year's announcement of the same month
                        # (when the page dates itself) does not count.
                        if pub is not None and not (-3 <= (pub - start).days <= 40):
                            continue
                        if d := announce.read(text, y, m, base(y, m, fixes)):
                            votes.setdefault(f"{y}-{m:02d}", {}).setdefault(d, []).append({"url": url, "quote": sentence(text, d)})
            except Exception as e:  # a failing site is reported, never guessed
                print(f"! {country} {src}: {e}", file=sys.stderr)
        for key, v in votes.items():
            if len(v) == 1:
                decided.setdefault(country, {})[key] = next(iter(v.items()))
            else:
                print(f"! {country} {key}: sources disagree {sorted(v)}", file=sys.stderr)
    # Countries whose calendar is computed, not announced: this month and the next two, from now on.
    y0, m0 = ummalqura.month_of(today)
    for country, method in sources.get("computed", {}).items():
        if method != "unified-2016":
            continue
        for k in range(3):
            i = y0 * 12 + m0 - 1 + k
            y, m = i // 12, i % 12 + 1
            if (b := base(y, m, fixes)) is not None:
                decided.setdefault(country, {})[f"{y}-{m:02d}"] = (turkey.month_start(b), [{"computed": method}])
    for country, leader in sources.get("follows", {}).items():
        for key, (d, ev) in decided.get(leader, {}).items():
            decided.setdefault(country, {}).setdefault(key, (d, [{"follows": leader}, *ev]))

    for country, found in decided.items():
        months = data["countries"].setdefault(country, {})
        for key, (d, ev) in found.items():
            if months.get(key) != d.isoformat():
                months[key] = d.isoformat()
                data["evidence"].setdefault(country, {})[key] = ev
                changed = True
                print(f"{country} {key} = {d}")
        for k in sorted(months)[:-KEEP_MONTHS]:
            months.pop(k)
            data["evidence"].get(country, {}).pop(k, None)

    offsets = public(data, fixes)
    pub_path = ROOT / "offsets.json"
    old = json.loads(pub_path.read_text(encoding="utf-8")) if pub_path.exists() else None
    if args.dry:
        print(json.dumps(offsets, ensure_ascii=False))
        return 0
    if changed:
        data["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        out_path.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if old is None or {k: v for k, v in old.items() if k != "updated"} != offsets:
        offsets["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        pub_path.write_text(json.dumps(offsets, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    return 0


def public(data: dict, fixes: dict) -> dict:
    """What the app downloads: for each country, every announced month's difference from Umm al-Qura in days
    (+1 = a day later, 0 = the same day), and the corrections of the Umm al-Qura table itself. An absent month
    was not announced: the app carries the last announced difference (a late Ramadan, a late Shawwal) until the
    next announcement, so a 0 matters (Egypt 1447: Ramadan +1, Shawwal 0)."""
    countries = {}
    for country, months in data["countries"].items():
        shifts = {}
        for key, start in months.items():
            y, m = map(int, key.split("-"))
            b = base(y, m, fixes)
            if b is not None:
                shifts[key] = (date.fromisoformat(start) - b).days
        if shifts:
            countries[country] = shifts
    return {"v": 1, "uq": {k: v for k, v in fixes.items() if v}, "countries": countries}


if __name__ == "__main__":
    sys.exit(main())
