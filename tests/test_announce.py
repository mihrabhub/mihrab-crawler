import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import announce  # noqa: E402
import crawl  # noqa: E402
import ummalqura  # noqa: E402


class UmmAlQura(unittest.TestCase):
    def test_known_starts(self):  # checked against .NET UmAlQuraCalendar
        self.assertEqual(ummalqura.start(1447, 9), date(2026, 2, 18))
        self.assertEqual(ummalqura.start(1448, 9), date(2027, 2, 8))
        self.assertEqual(ummalqura.start(1318, 1), date(1900, 4, 30))

    def test_month_of(self):
        self.assertEqual(ummalqura.month_of(date(2026, 2, 18)), (1447, 9))
        self.assertEqual(ummalqura.month_of(date(2026, 2, 17)), (1447, 8))


class Announcements(unittest.TestCase):
    # 1448-09 by Umm al-Qura: Monday 2027-02-08.
    def test_first_day_same(self):
        t = "تعلن المحكمة العليا أن يوم الإثنين هو أول أيام شهر رمضان المبارك لهذا العام"
        self.assertEqual(announce.read(t, 1448, 9), date(2027, 2, 8))

    def test_first_day_later(self):
        t = "وعليه فإن يوم الثلاثاء غرة شهر رمضان المعظم"
        self.assertEqual(announce.read(t, 1448, 9), date(2027, 2, 9))

    def test_order_b(self):
        t = "يكون فاتح شهر رمضان، أي أول شهر رمضان يوم الثلاثاء"
        self.assertEqual(announce.read(t, 1448, 9), date(2027, 2, 9))

    def test_completion(self):
        t = "وعليه يكون يوم الإثنين هو المتمم لشهر شعبان"
        self.assertEqual(announce.read(t, 1448, 9), date(2027, 2, 9))

    def test_harakat(self):
        t = "يَوْمُ الأَحَدِ أَوَّلُ أَيَّامِ شَهْرِ رَمَضَانَ"
        self.assertEqual(announce.read(t, 1448, 9), date(2027, 2, 7))

    def test_other_month_ignored(self):
        t = "يوم الثلاثاء أول أيام شهر شوال"
        self.assertIsNone(announce.read(t, 1448, 9))

    def test_far_weekday_ignored(self):  # Thursday is not within a day of Umm al-Qura's Monday
        self.assertIsNone(announce.read("يوم الخميس أول أيام شهر رمضان", 1448, 9))

    def test_jordan_1447(self):  # Jordan's decision 330: the day after tomorrow is the first of Ramadan
        t = ("ثبت أن يوم غدٍ الأربعاء الموافق الثامن عشر من شهر شباط هو المتمم لعدة شعبان، "
             "وأن بعد غدٍ الخميس الموافق التاسع عشر من شهر شباط هو أول أيام شهر رمضان المبارك لهذا العام 1447هـ")
        self.assertEqual(announce.read(t, 1447, 9), date(2026, 2, 19))

    def test_saudi_completion_1447(self):  # Saudi Supreme Court: tomorrow Thursday completes thirty of Ramadan
        t = "المحكمة العليا تُقرر أن يوم غدٍ الخميس هو المكمل للثلاثين من شهر رمضان"
        self.assertEqual(announce.read(t, 1447, 10), date(2026, 3, 20))

    def test_conflict(self):
        t = "يوم الإثنين أول أيام شهر رمضان. يوم الثلاثاء أول أيام شهر رمضان"
        self.assertIsNone(announce.read(t, 1448, 9))


class Months(unittest.TestCase):
    def test_candidates(self):
        keys = lambda d: [(y, m) for y, m, _ in crawl.candidates(d, {})]
        self.assertEqual(keys(date(2027, 2, 6)), [(1448, 8), (1448, 9)])   # 29 Sha'ban: Ramadan may start
        self.assertEqual(keys(date(2027, 2, 20)), [(1448, 9)])  # a late statement still counts
        self.assertEqual(keys(date(2027, 3, 20)), [(1448, 9), (1448, 10)])

    def test_public_offsets(self):
        data = {"countries": {"EG": {"1447-09": "2026-02-19", "1447-10": "2026-03-20"}, "SA": {"1447-09": "2026-02-18"}}}
        self.assertEqual(crawl.public(data, {}), {"v": 1, "uq": {}, "countries": {"EG": {"1447-09": 1, "1447-10": 0}, "SA": {"1447-09": 0}}})

    def test_fixed_table(self):
        data = {"countries": {"SA": {"1447-09": "2026-02-18"}}}
        self.assertEqual(crawl.public(data, {"1447-09": 1}), {"v": 1, "uq": {"1447-09": 1}, "countries": {"SA": {"1447-09": -1}}})


if __name__ == "__main__":
    unittest.main()
