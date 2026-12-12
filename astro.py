"""Sun and moon positions without any library: Jean Meeus, «Astronomical Algorithms» (2nd ed.), ch. 12 (sidereal
time), 22 (nutation, low accuracy), 25 (sun, low accuracy) and 47 (moon, the main periodic terms of ELP-2000/82).
Accuracy: sun ~0.01°, moon ~0.05° in longitude, enough for the 5° / 8° thresholds of the unified calendar.
"""
import math
from datetime import datetime, timedelta, timezone

RAD = math.pi / 180

# Table 47.A: D, M, M', F, Σl (1e-6 °), Σr (1e-3 km).
_LR = [
    (0, 0, 1, 0, 6288774, -20905355), (2, 0, -1, 0, 1274027, -3699111), (2, 0, 0, 0, 658314, -2955968),
    (0, 0, 2, 0, 213618, -569925), (0, 1, 0, 0, -185116, 48888), (0, 0, 0, 2, -114332, -3149),
    (2, 0, -2, 0, 58793, 246158), (2, -1, -1, 0, 57066, -152138), (2, 0, 1, 0, 53322, -170733),
    (2, -1, 0, 0, 45758, -204586), (0, 1, -1, 0, -40923, -129620), (1, 0, 0, 0, -34720, 108743),
    (0, 1, 1, 0, -30383, 104755), (2, 0, 0, -2, 15327, 10321), (0, 0, 1, 2, -12528, 0),
    (0, 0, 1, -2, 10980, 79661), (4, 0, -1, 0, 10675, -34782), (0, 0, 3, 0, 10034, -23210),
    (4, 0, -2, 0, 8548, -21636), (2, 1, -1, 0, -7888, 24208), (2, 1, 0, 0, -6766, 30824),
    (1, 0, -1, 0, -5163, -8379), (1, 1, 0, 0, 4987, -16675), (2, -1, 1, 0, 4036, -12831),
    (2, 0, 2, 0, 3994, -10445), (4, 0, 0, 0, 3861, -11650), (2, 0, -3, 0, 3665, 14403),
    (0, 1, -2, 0, -2689, -7003), (2, 0, -1, 2, -2602, 0), (2, -1, -2, 0, 2390, 10056),
    (1, 0, 1, 0, -2348, 6322), (2, -2, 0, 0, 2236, -9884), (0, 1, 2, 0, -2120, 5751),
    (0, 2, 0, 0, -2069, 0), (2, -2, -1, 0, 2048, -4950),
]
# Table 47.B: D, M, M', F, Σb (1e-6 °).
_B = [
    (0, 0, 0, 1, 5128122), (0, 0, 1, 1, 280602), (0, 0, 1, -1, 277693), (2, 0, 0, -1, 173237),
    (2, 0, -1, 1, 55413), (2, 0, -1, -1, 46271), (2, 0, 0, 1, 32573), (0, 0, 2, 1, 17198),
    (2, 0, 1, -1, 9266), (0, 0, 2, -1, 8822), (2, -1, 0, -1, 8216), (2, 0, -2, -1, 4324),
    (2, 0, 1, 1, 4200), (2, 1, 0, -1, -3359), (2, -1, -1, 1, 2463), (2, -1, 0, 1, 2211),
    (2, -1, -1, -1, 2065), (0, 1, -1, -1, -1870), (4, 0, -1, -1, 1828), (0, 1, 0, 1, -1794),
    (0, 0, 0, 3, -1749), (0, 1, -1, 1, -1565), (1, 0, 0, 1, -1491), (0, 1, 1, 1, -1475),
    (0, 1, 1, -1, -1410), (0, 1, 0, -1, -1344), (1, 0, 0, -1, -1335), (0, 0, 3, 1, 1107),
    (4, 0, 0, -1, 1021), (4, 0, -1, 1, 833),
]


def jd(t: datetime) -> float:
    return 2440587.5 + t.timestamp() / 86400.0


def _centuries(t: datetime) -> float:
    return (jd(t) - 2451545.0) / 36525.0


def _nutation(T: float) -> tuple[float, float]:
    """Δψ and Δε in degrees (ch. 22, ±0.5")."""
    om = (125.04452 - 1934.136261 * T) * RAD
    ls = (280.4665 + 36000.7698 * T) * RAD
    lm = (218.3165 + 481267.8813 * T) * RAD
    dpsi = (-17.20 * math.sin(om) - 1.32 * math.sin(2 * ls) - 0.23 * math.sin(2 * lm) + 0.21 * math.sin(2 * om)) / 3600
    deps = (9.20 * math.cos(om) + 0.57 * math.cos(2 * ls) + 0.10 * math.cos(2 * lm) - 0.09 * math.cos(2 * om)) / 3600
    return dpsi, deps


def _obliquity(T: float) -> float:
    return 23.4392911 - 0.0130042 * T + _nutation(T)[1]


def sun(t: datetime) -> tuple[float, float]:
    """Apparent geocentric ecliptic longitude and latitude of the sun (degrees)."""
    T = _centuries(t)
    l0 = 280.46646 + 36000.76983 * T + 0.0003032 * T * T
    m = (357.52911 + 35999.05029 * T - 0.0001537 * T * T) * RAD
    c = (1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(m) + (0.019993 - 0.000101 * T) * math.sin(2 * m) + 0.000289 * math.sin(3 * m)
    om = (125.04 - 1934.136 * T) * RAD
    return (l0 + c - 0.00569 - 0.00478 * math.sin(om)) % 360, 0.0


def moon(t: datetime) -> tuple[float, float, float]:
    """Apparent geocentric ecliptic longitude, latitude (degrees) and distance (km) of the moon."""
    T = _centuries(t)
    lp = 218.3164477 + 481267.88123421 * T - 0.0015786 * T * T
    d = 297.8501921 + 445267.1114034 * T - 0.0018819 * T * T
    m = 357.5291092 + 35999.0502909 * T - 0.0001536 * T * T
    mp = 134.9633964 + 477198.8675055 * T + 0.0087414 * T * T
    f = 93.2720950 + 483202.0175233 * T - 0.0036539 * T * T
    a1, a2, a3 = 119.75 + 131.849 * T, 53.09 + 479264.290 * T, 313.45 + 481266.484 * T
    e = 1 - 0.002516 * T - 0.0000074 * T * T
    sl = sr = sb = 0.0
    for cd, cm, cmp, cf, kl, kr in _LR:
        arg = (cd * d + cm * m + cmp * mp + cf * f) * RAD
        k = e ** abs(cm)
        sl += kl * k * math.sin(arg)
        sr += kr * k * math.cos(arg)
    for cd, cm, cmp, cf, kb in _B:
        sb += kb * e ** abs(cm) * math.sin((cd * d + cm * m + cmp * mp + cf * f) * RAD)
    sl += 3958 * math.sin(a1 * RAD) + 1962 * math.sin((lp - f) * RAD) + 318 * math.sin(a2 * RAD)
    sb += (-2235 * math.sin(lp * RAD) + 382 * math.sin(a3 * RAD) + 175 * math.sin((a1 - f) * RAD) + 175 * math.sin((a1 + f) * RAD)
           + 127 * math.sin((lp - mp) * RAD) - 115 * math.sin((lp + mp) * RAD))
    lon = lp + sl / 1e6 + _nutation(T)[0]
    return lon % 360, sb / 1e6, 385000.56 + sr / 1000


def _equatorial(lon: float, lat: float, eps: float) -> tuple[float, float]:
    l, b, e = lon * RAD, lat * RAD, eps * RAD
    ra = math.atan2(math.sin(l) * math.cos(e) - math.tan(b) * math.sin(e), math.cos(l))
    dec = math.asin(math.sin(b) * math.cos(e) + math.cos(b) * math.sin(e) * math.sin(l))
    return ra / RAD, dec / RAD


def _gmst(t: datetime) -> float:
    j = jd(t) - 2451545.0
    T = j / 36525
    return (280.46061837 + 360.98564736629 * j + 0.000387933 * T * T) % 360


def elongation(t: datetime) -> float:
    """Geocentric angle between the sun and the moon (degrees)."""
    ls, bs = sun(t)
    lm, bm, _ = moon(t)
    c = math.sin(bs * RAD) * math.sin(bm * RAD) + math.cos(bs * RAD) * math.cos(bm * RAD) * math.cos((lm - ls) * RAD)
    return math.acos(max(-1.0, min(1.0, c))) / RAD


def moon_altitude(t: datetime, lat: float, lon: float) -> float:
    """Topocentric altitude of the moon's centre (degrees, no refraction), with the moon's parallax."""
    T = _centuries(t)
    lm, bm, dist = moon(t)
    ra, dec = _equatorial(lm, bm, _obliquity(T))
    h = (_gmst(t) + lon - ra) * RAD
    phi, d = lat * RAD, dec * RAD
    alt = math.asin(math.sin(phi) * math.sin(d) + math.cos(phi) * math.cos(d) * math.cos(h))
    return (alt - math.asin(6378.14 / dist * math.cos(alt))) / RAD


def new_moon_near(t: datetime) -> datetime:
    """The conjunction (sun and moon at the same longitude) nearest to t, to the minute."""
    def gap(x):
        return (moon(x)[0] - sun(x)[0] + 180) % 360 - 180
    # The moon gains ~12.2° a day: step back from t by the gap, then bisect.
    x = t - timedelta(days=gap(t) / 12.19)
    lo, hi = x - timedelta(days=2), x + timedelta(days=2)
    for _ in range(40):
        mid = lo + (hi - lo) / 2
        if gap(mid) < 0:
            lo = mid
        else:
            hi = mid
    return lo.astimezone(timezone.utc)
