"""Checks turkey.py against Diyanet's dates (first day of the month in Turkey). Not a unit test: it needs
skyfield and the ephemeris. python tests/turkey_check.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import turkey  # noqa: E402
import ummalqura  # noqa: E402

# Ramazan, Şevval (Ramazan Bayramı) and Zilhicce (Kurban Bayramı minus 9 days), from Diyanet's calendars.
KNOWN = [
    (1445, 9, "2024-03-11"), (1445, 10, "2024-04-10"), (1445, 12, "2024-06-07"),
    (1446, 9, "2025-03-01"), (1446, 10, "2025-03-30"), (1446, 12, "2025-05-28"),
    (1447, 9, "2026-02-19"), (1447, 10, "2026-03-20"), (1447, 12, "2026-05-18"),
]
bad = 0
for y, m, known in KNOWN:
    got = turkey.month_start(ummalqura.start(y, m))
    ok = str(got) == known
    bad += not ok
    print(f"{y}-{m:02d}: computed {got} · Diyanet {known} · uq {ummalqura.start(y, m)} · {'OK' if ok else 'DIFF'}")
sys.exit(1 if bad else 0)
