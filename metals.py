"""Builds metals.json: the price of one gram of pure gold (24k) and pure silver (999) in every currency, plus the
exchange rates, for the Mihrab zakat calculator.

Gold and silver are quoted in US dollars per troy ounce (gold-api.com); the dollar's rate in each currency comes
from open.er-api.com. Gram price = ounce price / 31.1034768 x rate. The app downloads the whole file, so it never
sends the user's country or currency. Run by .github/workflows/metals.yml. Standard library only.
"""
import json
import sys
import time
import urllib.request

OUNCE = 31.1034768


def get(url):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "mihrab-metals/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            print(f"retry {attempt + 1}: {url}: {e}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f"failed: {url}")


def main():
    gold = float(get("https://api.gold-api.com/price/XAU")["price"])
    silver = float(get("https://api.gold-api.com/price/XAG")["price"])
    fx = get("https://open.er-api.com/v6/latest/USD")
    if fx.get("result") != "success" or gold <= 0 or silver <= 0:
        raise SystemExit("bad data")
    rates = {k: float(v) for k, v in fx["rates"].items() if float(v) > 0}
    out = {
        "updated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "sources": ["gold-api.com", "open.er-api.com"],
        "usdPerGram": {"gold": round(gold / OUNCE, 4), "silver": round(silver / OUNCE, 5)},
        "rates": rates,
    }
    with open("metals.json", "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"), sort_keys=True)
    print(f"gold {gold}/oz silver {silver}/oz, {len(rates)} currencies")


if __name__ == "__main__":
    main()
