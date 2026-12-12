"""Builds books.json: the IslamHouse Arabic book catalog (PDF only) trimmed to what the Mihrab library shows.

The IslamHouse API sends every author's full biography and every attachment with each book (~26 MB gzipped
for the whole catalog); the app needs ~0.2 MB. Run daily by .github/workflows/books.yml. Standard library only.
"""
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://api3.islamhouse.com/v3/paV29H2gm56kvLPy/main"

# Top-level IslamHouse categories -> app field. Order = priority when a book sits in several.
# Keep in step with mihrab-native lib/books/islamhouse_catalog.dart.
CATEGORIES = [
    (192525, "aqeedah"), (86219, "quran"), (199946, "fiqh"), (132381, "hadith"), (795, "seerah"),
    (276190, "arabic"), (464847, "general"), (276187, "general"), (794, "general"), (5301, "general"),
    (398193, "general"), (764, "general"), (768, "general"), (769, "general"), (786, "general"), (801, "general"),
]


def get(cat, page):
    url = f"{BASE}/get-category-items/{cat}/books/ar/ar/{page}/50/json"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "mihrab-books/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            err = e
            time.sleep(2 + attempt * 3)
    raise RuntimeError(f"{url}: {err}")


def trim(it, field):
    pdf = next((a for a in it.get("attachments") or [] if str(a.get("extension_type")).upper() == "PDF"), None)
    if not pdf:
        return None
    author = next((p for p in it.get("prepared_by") or [] if p.get("kind") == "author"), None) or {}
    return {
        "id": int(it["id"]),
        "title": str(it.get("title") or "").strip(),
        "author": str(author.get("title") or "").strip(),
        "authorId": int(author.get("id") or 0),
        "desc": str(it.get("description") or "").strip(),
        "pdf": pdf["url"],
        "size": pdf.get("size") or "",
        "field": field,
    }


def main():
    by_id = {}  # id -> (rank, item)
    with ThreadPoolExecutor(6) as ex:
        firsts = list(ex.map(lambda c: get(c[0], 1), CATEGORIES))
        jobs = []
        for rank, (first, (cat, _)) in enumerate(zip(firsts, CATEGORIES)):
            pages = int((first.get("links") or {}).get("pages_number") or 1)
            jobs += [(rank, cat, p) for p in range(2, pages + 1)]
        rest = list(ex.map(lambda j: (j[0], get(j[1], j[2])), jobs))
    for rank, page in list(enumerate(firsts)) + rest:
        for it in page.get("data") or []:
            i = int(it.get("id") or 0)
            if i and (i not in by_id or rank < by_id[i][0]):
                by_id[i] = (rank, it)
    items = [b for rank, it in by_id.values() if (b := trim(it, CATEGORIES[rank][1]))]
    items.sort(key=lambda b: -b["id"])
    if len(items) < 500:
        sys.exit(f"only {len(items)} books: keeping the previous catalog")
    with open("books.json", "w", encoding="utf-8") as f:
        json.dump({"v": 1, "items": items}, f, ensure_ascii=False, separators=(",", ":"))
    print(len(items), "books")


if __name__ == "__main__":
    main()
