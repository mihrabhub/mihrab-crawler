"""Reads a month's start from the Gregorian dates written in any language (OCR'd images, PDFs, English, French,
Malay, Turkish or Arabic statements).

Only three days can be the start: Umm al-Qura's day, the day before or the day after. A written date counts
when it is one of them and a «first day» word stands near it (1st, first, awal, ilk, premier, غرة، فاتح…);
a date preceded by «evening» (the night of the sighting) does not. Two different dates counting = nothing.
"""
import re
from datetime import date, timedelta

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

MONTHS = {
    1: "january jan janvier januari ocak يناير جانفي كانون الثاني جنوری",
    2: "february feb février fevrier februari şubat subat فبراير فيفري شباط فروری",
    3: "march mar mars mac mart مارس آذار مارچ",
    4: "april apr avril nisan أبريل ابريل أفريل افريل نيسان اپریل",
    5: "may mai mei mayıs mayis مايو ماي أيار ايار مئی",
    6: "june jun juin haziran يونيو جوان حزيران یونیو",
    7: "july jul juillet julai temmuz يوليو جويلية يوليوز تموز جولائی",
    8: "august aug août aout ogos ağustos agustos أغسطس اغسطس أوت اوت غشت آب اگست",
    9: "september sep sept septembre eylül eylul سبتمبر شتنبر أيلول ايلول ستمبر",
    10: "october oct octobre oktober ekim أكتوبر اكتوبر تشرين الأول اکتوبر",
    11: "november nov novembre kasım kasim نوفمبر نونبر تشرين الثاني نومبر",
    12: "december dec décembre decembre disember aralık aralik ديسمبر دجنبر كانون الأول دسمبر",
}
_names = sorted(((n, m) for m, s in MONTHS.items() for n in re.split(r"\s(?=[^\s]*$)|\s+", s) if n), key=lambda x: -len(x[0]))
# Two-word Arabic month names first.
_names = sorted([(n, m) for m, s in MONTHS.items() for n in re.findall(r"(?:كانون|تشرين) ال\S+", s)] + _names, key=lambda x: -len(x[0]))
_name_re = "|".join(re.escape(n) for n, _ in _names)
_by_name = {n: m for n, m in _names}

FIRST = re.compile(r"\b1st\b|\bfirst\b|\bawal\b|\bpertama\b|\bilk\b|\bpremier\b|\b1er\b|غرة|غرّة|أول|اول|فاتح|مستهل|پہلی|یکم|1\s*(?:st)?\s*(?:of\s+)?(?:jama|rabi|raj|sha|ram|shaw|zul|dhul|muh|saf|ذو|ربيع|جماد|رجب|شعبان|رمضان|شوال|محرم|صفر)", re.I)
EVENING = re.compile(r"evening|night|soir|petang|malam|akşam|aksam|مساء|ليلة|شام", re.I)

_dmy = re.compile(r"\b(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{4})\b")
_ymd = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_d_name = re.compile(rf"(?<!\d)(\d{{1,2}})(?!\d)(?:st|nd|rd|th|er)?\s*(?:of\s+|de\s+|من\s+)?({_name_re})\.?,?\s*(\d{{4}})?", re.I)
_name_d = re.compile(rf"({_name_re})\.?\s+(\d{{1,2}})(?!\d)(?:st|nd|rd|th)?,?\s*(\d{{4}})?", re.I)


def dates(text: str, year_hint: int):
    """(date, start index) of every Gregorian date written in text."""
    for m in _dmy.finditer(text):
        yield _mk(int(m.group(3)), int(m.group(2)), int(m.group(1))), m.start()
    for m in _ymd.finditer(text):
        yield _mk(int(m.group(1)), int(m.group(2)), int(m.group(3))), m.start()
    for m in _d_name.finditer(text):
        yield _mk(int(m.group(3) or year_hint), _by_name.get(m.group(2).lower(), _by_name.get(m.group(2))), int(m.group(1))), m.start()
    for m in _name_d.finditer(text):
        yield _mk(int(m.group(3) or year_hint), _by_name.get(m.group(1).lower(), _by_name.get(m.group(1))), int(m.group(2))), m.start()


def _mk(y, m, d):
    try:
        return date(y, m, d) if m else None
    except ValueError:
        return None


def read(text: str, uq: date) -> date | None:
    text = text.translate(DIGITS)
    allowed = {uq - timedelta(days=1), uq, uq + timedelta(days=1)}
    found = set()
    for d, at in dates(text, uq.year):
        if d not in allowed:
            continue
        before, after = text[max(0, at - 90):at], text[at:at + 50]
        if EVENING.search(before[-30:]):
            continue
        if FIRST.search(before) or FIRST.search(after[:25]):
            found.add(d)
    return found.pop() if len(found) == 1 else None
