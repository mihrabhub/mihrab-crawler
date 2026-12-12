"""Turkey (Diyanet) and the Balkans: the unified Hijri calendar of the 2016 Istanbul congress, computed, not
read. A month starts on the day after the first evening when, somewhere on Earth, the moon at local sunset is
at least 8° from the sun (elongation) and 5° above the horizon, that sunset falling before 00:00 UTC.
Exception: a sighting possible only after 00:00 UTC (the Americas) still counts when the conjunction happened
before dawn in New Zealand. Sun and moon from astro.py (Meeus, no library); runs in the crawler, never in the app.
"""
import math
from datetime import date, datetime, timedelta, timezone

import astro

LATS = range(-60, 61, 3)
LONS = range(-180, 180, 3)


def conjunction_near(d: date) -> datetime:
    """The new moon closest to d (UTC)."""
    return astro.new_moon_near(datetime(d.year, d.month, d.day, 12, tzinfo=timezone.utc))


def _sunset_utc(day: date, lat: float, lon: float) -> datetime | None:
    """Sunset (UTC) at (lat, lon) on the local date `day`: NOAA approximation, within a few minutes."""
    g = 2 * math.pi / 365 * (day.timetuple().tm_yday - 1 + 0.5)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    phi = math.radians(lat)
    cos_h = math.cos(math.radians(90.833)) / (math.cos(phi) * math.cos(decl)) - math.tan(phi) * math.tan(decl)
    if abs(cos_h) > 1:
        return None
    minutes = 720 - 4 * (lon - math.degrees(math.acos(cos_h))) - eqt
    return datetime(day.year, day.month, day.day, tzinfo=timezone.utc) + timedelta(minutes=minutes)


def _criteria(s: datetime, lat: float, lon: float) -> bool:
    return astro.moon_altitude(s, lat, lon) >= 5 and astro.elongation(s) >= 8


def _americas_land(lat: int, lon: int) -> bool:
    """A coarse outline of the American mainland (the exception speaks of land, not ocean)."""
    if lat > 50:
        return False
    if lat >= 25:  # USA / Canada south
        return -125 <= lon <= -66
    if lat >= 15:  # Mexico
        return -117 <= lon <= -87
    if lat >= 7:  # Central America
        return -92 <= lon <= -77
    if lat >= -20:  # South America north
        return -81 <= lon <= -35
    return -75 <= lon <= -48 + (lat + 20) * 0.6  # the southern cone narrows


def visible_somewhere(day: date, conj: datetime, americas_after_midnight: bool = False) -> bool:
    midnight = datetime(day.year, day.month, day.day, tzinfo=timezone.utc) + timedelta(days=1)
    for lon in LONS:
        if americas_after_midnight and not -125 <= lon <= -35:  # the American mainland, not the Pacific
            continue
        for lat in LATS:
            if americas_after_midnight and not _americas_land(lat, lon):
                continue
            s = _sunset_utc(day, lat, lon)
            if s is None or s <= conj or (s >= midnight) != americas_after_midnight:
                continue
            if _criteria(s, lat, lon):
                return True
    return False


def month_start(uq: date) -> date:
    """Turkey's first day of the month whose Umm al-Qura start is uq."""
    conj = conjunction_near(uq)
    day = conj.date()
    for _ in range(3):
        if visible_somewhere(day, conj):
            return day + timedelta(days=1)
        # The Americas' evening of `day` is already the next morning in New Zealand: dawn there ~17:00 UTC of `day`.
        nz_dawn = datetime(day.year, day.month, day.day, 17, tzinfo=timezone.utc)
        if conj < nz_dawn and visible_somewhere(day, conj, True):
            return day + timedelta(days=1)
        day += timedelta(days=1)
    return day
