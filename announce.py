"""Reads a month announcement out of an Arabic text.

The weekday is what decides: the month starts on Umm al-Qura's day, the day before or the day after, three
consecutive days with three different weekdays. An announcement names the weekday of the first day («يوم
الأربعاء أول أيام شهر رمضان») or of the day completing the month («الثلاثاء هو المتمم لشهر شعبان»), so the
start follows without trusting any parsed Gregorian date.
"""
import re
from datetime import date, timedelta

import numeric
import ummalqura

MONTHS = {
    1: ["محرم", "المحرم"], 2: ["صفر"], 3: ["ربيع الأول", "ربيع الاول"], 4: ["ربيع الآخر", "ربيع الثاني", "ربيع الاخر"],
    5: ["جمادى الأولى", "جمادى الاولى"], 6: ["جمادى الآخرة", "جمادى الثانية", "جمادى الاخرة"], 7: ["رجب"],
    8: ["شعبان"], 9: ["رمضان"], 10: ["شوال"], 11: ["ذو القعدة", "ذي القعدة"], 12: ["ذو الحجة", "ذي الحجة"],
}
# Python: Monday = 0.
WEEKDAYS = {"الإثنين": 0, "الاثنين": 0, "الثلاثاء": 1, "الأربعاء": 2, "الاربعاء": 2, "الخميس": 3, "الجمعة": 4, "السبت": 5, "الأحد": 6, "الاحد": 6}

_wd = "|".join(sorted(WEEKDAYS, key=len, reverse=True))
_mn = "|".join(sorted((n for ns in MONTHS.values() for n in ns), key=len, reverse=True))
# «… يوم الأربعاء … (هو) أول أيام شهر رمضان» / «… غرة شهر رمضان … يوم الأربعاء» within one sentence.
FIRST_A = re.compile(rf"(?:يوم\s+)?({_wd})[^.؛\n]{{0,80}}?(?:أول|اول|غرة|غرّة|فاتح|مستهل)\s+(?:أيام\s+|ايام\s+)?(?:شهر\s+)?({_mn})")
FIRST_B = re.compile(rf"(?:أول|اول|غرة|غرّة|فاتح|مستهل)\s+(?:أيام\s+|ايام\s+)?(?:شهر\s+)?({_mn})[^.؛\n]{{0,80}}?(?:يوم\s+|غد\s+|غدا\s+|بعد\s+غد\s+)+({_wd})")
# «عيد الفطر (المبارك) يوم غد الجمعة» = 1 Shawwal; «عيد الأضحى يوم الأربعاء» = 10 Dhu al-Hijja.
EID = re.compile(rf"عيد\s+(الفطر|الأضحى|الاضحى)[^.؛\n]{{0,30}}?(?:يوم\s+)?(?:غد\s+|غدا\s+|بعد\s+غد\s+)?({_wd})")
# «… يوم الثلاثاء (هو) المتمم/مكملًا لشهر شعبان» or «إتمام/إكمال شهر شعبان ثلاثين يومًا».
COMPLETE = re.compile(rf"(?:يوم\s+)?({_wd})[^.؛\n]{{0,60}}?(?:المتمم|المكمل|متممًا|متمما|مكملًا|مكملا|تمام)\s+(?:(?:لل|ل)?ثلاثين\s+(?:يوما\s+)?(?:من\s+)?)?(?:لشهر|شهر|ل)\s*({_mn})")
THIRTY = re.compile(rf"(?:إتمام|اتمام|إكمال|اكمال|استكمال)\s+(?:عدة\s+)?(?:شهر\s+)?({_mn})\s+ثلاثين")


def _month(name: str) -> int:
    return next(m for m, ns in MONTHS.items() if name in ns)


def _pick(year: int, month: int, weekday: int, uq: date | None = None) -> date | None:
    uq = uq or ummalqura.start(year, month)
    if uq is None:
        return None
    for d in (uq, uq - timedelta(days=1), uq + timedelta(days=1)):
        if d.weekday() == weekday:
            return d
    return None


def read(text: str, year: int, month: int, uq: date | None = None) -> date | None:
    """The start of (year, month) announced in text, or None when the text says nothing clear about it.
    Conflicting statements in one text give None."""
    text = re.sub(r"[ً-ْـ]", "", text)  # harakat, tatweel
    found: set[date] = set()
    for m in FIRST_A.finditer(text):
        if _month(m.group(2)) == month and (d := _pick(year, month, WEEKDAYS[m.group(1)], uq)):
            found.add(d)
    for m in FIRST_B.finditer(text):
        if _month(m.group(1)) == month and (d := _pick(year, month, WEEKDAYS[m.group(2)], uq)):
            found.add(d)
    prev = month - 1 or 12
    prev_year = year if month > 1 else year - 1
    for m in COMPLETE.finditer(text):
        if _month(m.group(2)) == prev:
            wd = (WEEKDAYS[m.group(1)] + 1) % 7
            if d := _pick(year, month, wd, uq):
                found.add(d)
    for m in EID.finditer(text):
        if m.group(1) == "الفطر" and month == 10 and (d := _pick(year, month, WEEKDAYS[m.group(2)], uq)):
            found.add(d)
        if m.group(1) != "الفطر" and month == 12:
            u = uq or ummalqura.start(year, month)
            for c in (u - timedelta(days=1), u, u + timedelta(days=1)):
                if (c + timedelta(days=9)).weekday() == WEEKDAYS[m.group(2)]:
                    found.add(c)
    for m in THIRTY.finditer(text):
        if _month(m.group(1)) == prev and (s := ummalqura.start(prev_year, prev)):
            found.add(s + timedelta(days=30))
    # Gregorian dates in any language (images, PDFs, non-Arabic statements).
    if (base := uq or ummalqura.start(year, month)) and (d := numeric.read(text, base)):
        found.add(d)
    return found.pop() if len(found) == 1 else None
