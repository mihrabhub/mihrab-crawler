#!/usr/bin/env python3
"""Sync verified QuranEnc.com translations into translations/<lang>.json and translations/manifest.json.

Only downloads a language when its live version differs from the manifest (or the local file is missing/invalid).
Every downloaded pack is validated for exactly 6,236 non-empty ayahs before replacing any existing file.
All translation and footnote texts are stored verbatim as published by QuranEnc.com.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request

EXPECTED_AYAHS = 6236
TOTAL_SURAHS = 114
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(BASE_DIR, "translations")
MANIFEST_PATH = os.path.join(OUT_DIR, "manifest.json")

USER_AGENT = "mihrab-crawler/1.0 (https://mihrabhub.com; contact@mihrabhub.com)"

TRANSLATIONS = [
    {
        "lang": "en",
        "key": "english_rwwad",
        "credit": "Rowwad Translation Center",
        "url": "https://quranenc.com/en/browse/english_rwwad",
    },
    {
        "lang": "fr",
        "key": "french_rashid",
        "credit": "Rachid Maach",
        "url": "https://quranenc.com/fr/browse/french_rashid",
    },
    {
        "lang": "id",
        "key": "indonesian_affairs",
        "credit": "Indonesian Ministry of Religious Affairs",
        "url": "https://quranenc.com/id/browse/indonesian_affairs",
    },
    {
        "lang": "tr",
        "key": "turkish_rwwad",
        "credit": "Rowwad Translation Center",
        "url": "https://quranenc.com/tr/browse/turkish_rwwad",
    },
    {
        "lang": "ur",
        "key": "urdu_junagarhi",
        "credit": "Muhammad Ibrahim Junagarhi",
        "url": "https://quranenc.com/ur/browse/urdu_junagarhi",
    },
    {
        "lang": "bn",
        "key": "bengali_zakaria",
        "credit": "Abu Bakr Muhammad Zakaria",
        "url": "https://quranenc.com/bn/browse/bengali_zakaria",
        "fallback_version": "1.1.1",
    },
]


def fetch_json(url: str, timeout: int = 30) -> dict:
    """Fetch JSON via urllib, falling back to curl.exe if local SSL certificates fail (Windows)."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        res = subprocess.run(
            ["curl.exe", "-sSL", "--max-time", str(timeout), "-H", f"User-Agent: {USER_AGENT}", url],
            capture_output=True,
        )
        if res.returncode != 0 or not res.stdout:
            raise RuntimeError(f"Failed to fetch {url}: rc={res.returncode}")
        return json.loads(res.stdout.decode("utf-8"))


def fetch_catalog() -> dict[str, dict]:
    """Return mapping of translation key -> catalog entry from QuranEnc API."""
    by_key: dict[str, dict] = {}
    for endpoint in (
        "https://quranenc.com/api/v1/translations/list",
        "https://quranenc.com/api/v1/translations/list/bn",
    ):
        try:
            payload = fetch_json(endpoint, timeout=25)
            for item in payload.get("translations", []):
                key = item.get("key")
                if key:
                    by_key[key] = item
        except Exception as exc:
            print(f"  WARN: catalog endpoint {endpoint} failed: {exc}", flush=True)
    return by_key


def load_manifest() -> dict:
    if os.path.isfile(MANIFEST_PATH):
        try:
            return json.load(open(MANIFEST_PATH, encoding="utf-8"))
        except Exception:
            pass
    return {
        "source": "QuranEnc.com",
        "catalog_url": "https://quranenc.com/en/home#devs_api",
        "updated_at": None,
        "translations": {},
    }


def is_valid_local_file(path: str) -> bool:
    if not os.path.isfile(path):
        return False
    try:
        data = json.load(open(path, encoding="utf-8"))
        ayahs = data.get("ayahs", [])
        return len(ayahs) == EXPECTED_AYAHS and all(a.get("text") for a in ayahs)
    except Exception:
        return False


def format_iso_date(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) or (isinstance(value, str) and value.isdigit()):
        return dt.datetime.fromtimestamp(int(value), tz=dt.timezone.utc).strftime("%Y-%m-%d")
    return str(value)


def download_translation(spec: dict, version: str, last_update: str | None) -> tuple[bytes, dict]:
    """Download all 114 surahs verbatim and validate exactly 6,236 non-empty ayahs."""
    key = spec["key"]
    ayahs: list[dict] = []
    for sura in range(1, TOTAL_SURAHS + 1):
        url = f"https://quranenc.com/api/v1/translation/sura/{key}/{sura}"
        payload = None
        last_err = None
        for attempt in range(3):
            try:
                payload = fetch_json(url, timeout=30)
                break
            except Exception as exc:
                last_err = exc
                time.sleep(1.5 * (attempt + 1))
        if payload is None:
            raise RuntimeError(f"[{spec['lang']}] sura {sura} failed after 3 attempts: {last_err}")

        rows = payload.get("result")
        if not isinstance(rows, list) or not rows:
            raise RuntimeError(f"[{spec['lang']}] sura {sura} returned empty/invalid result")

        for row in rows:
            text = row.get("translation")
            if text is None or not str(text).strip():
                raise RuntimeError(f"[{spec['lang']}] empty ayah at {sura}:{row.get('aya')}")
            entry: dict = {
                "s": int(row["sura"]),
                "a": int(row["aya"]),
                "text": text,
            }
            fn = row.get("footnotes")
            if fn:
                entry["fn"] = fn
            ayahs.append(entry)

        if sura % 25 == 0 or sura == TOTAL_SURAHS:
            print(f"    [{spec['lang']}] fetched {sura}/{TOTAL_SURAHS} surahs ({len(ayahs)} ayahs)", flush=True)
        time.sleep(0.12)

    if len(ayahs) != EXPECTED_AYAHS:
        raise RuntimeError(f"[{spec['lang']}] validation failed: got {len(ayahs)} ayahs, expected {EXPECTED_AYAHS}")

    doc = {
        "source": "QuranEnc.com",
        "lang": spec["lang"],
        "key": spec["key"],
        "credit": spec["credit"],
        "url": spec["url"],
        "version": version,
        "last_update": last_update,
        "ayah_count": len(ayahs),
        "ayahs": ayahs,
    }
    raw = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    meta = {
        "lang": spec["lang"],
        "key": spec["key"],
        "credit": spec["credit"],
        "url": spec["url"],
        "version": version,
        "last_update": last_update,
        "file": f"translations/{spec['lang']}.json",
        "ayah_count": len(ayahs),
        "bytes": len(raw),
        "sha256": digest,
    }
    return raw, meta


def main() -> int:
    parser = argparse.ArgumentParser(description="Sync QuranEnc.com translations with validation.")
    parser.add_argument("--check", action="store_true", help="Check live versions without downloading.")
    parser.add_argument("--lang", help="Only process a single language code (e.g. en, fr).")
    args = parser.parse_args()

    specs = [s for s in TRANSLATIONS if not args.lang or s["lang"] == args.lang]
    if not specs:
        print(f"Unknown --lang: {args.lang}", file=sys.stderr)
        return 1

    os.makedirs(OUT_DIR, exist_ok=True)
    catalog = fetch_catalog()
    manifest = load_manifest()
    entries = manifest.setdefault("translations", {})

    if args.check:
        print("Live QuranEnc.com version check:")
        for spec in specs:
            cat = catalog.get(spec["key"])
            local_ver = entries.get(spec["lang"], {}).get("version") or "none"
            if cat:
                live_ver = str(cat.get("version", "?"))
                live_date = format_iso_date(cat.get("last_update"))
                status = "UP_TO_DATE" if local_ver == live_ver else "UPDATE_AVAILABLE"
                print(f"  {spec['lang']} | {spec['key']:20s} | local={local_ver:10s} | live={live_ver:10s} | date={live_date} | {status}")
            else:
                print(f"  {spec['lang']} | {spec['key']:20s} | local={local_ver:10s} | live=NOT_IN_LIST")
        return 0

    changed = False
    failures = 0
    for spec in specs:
        lang = spec["lang"]
        key = spec["key"]
        cat = catalog.get(key)
        if not cat and spec.get("fallback_version"):
            live_ver = str(spec["fallback_version"])
            live_date = None
        elif not cat:
            print(f"  SKIP [{lang}] {key}: not found in QuranEnc catalog API (keeping existing if any)", flush=True)
            continue
        else:
            live_ver = str(cat.get("version", "")).strip()
            live_date = format_iso_date(cat.get("last_update"))
        out_path = os.path.join(OUT_DIR, f"{lang}.json")
        prev_ver = entries.get(lang, {}).get("version")

        if prev_ver == live_ver and is_valid_local_file(out_path):
            print(f"  OK   [{lang}] {key}: already at version {live_ver} ({EXPECTED_AYAHS} ayahs)", flush=True)
            continue

        print(f"  SYNC [{lang}] {key}: {prev_ver or 'none'} -> {live_ver} ...", flush=True)
        try:
            raw, meta = download_translation(spec, live_ver, live_date)
            tmp_path = out_path + ".tmp"
            with open(tmp_path, "wb") as f:
                f.write(raw)
            os.replace(tmp_path, out_path)
            entries[lang] = meta
            changed = True
            print(f"  DONE [{lang}] {key}: v{live_ver} | {meta['ayah_count']} ayahs | {meta['bytes']:,} bytes | sha256={meta['sha256'][:12]}", flush=True)
        except Exception as exc:
            failures += 1
            print(f"  FAIL [{lang}] {key}: {exc} (previous file preserved)", file=sys.stderr, flush=True)

    if changed or not os.path.isfile(MANIFEST_PATH):
        manifest["updated_at"] = dt.datetime.now(tz=dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
        print(f"Updated {MANIFEST_PATH}", flush=True)

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
