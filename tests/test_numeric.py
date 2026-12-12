import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numeric  # noqa: E402

UQ = date(2026, 11, 21)


class Numeric(unittest.TestCase):
    def check(self, text, expected):
        self.assertEqual(numeric.read(text, UQ), expected, text)

    def test_english_evening_is_not_the_start(self):
        self.check("Moon was not sighted on the evening of 20th November 2026. 1st Jamadi-us-Sani will be on Sunday 22nd November 2026.", date(2026, 11, 22))

    def test_numeric(self):
        self.check("Ruet-e-Hilal: 1st Jamadi-us-Sani 1448 AH shall be on 21-11-2026", date(2026, 11, 21))

    def test_malay(self):
        self.check("Awal Jamadilakhir 1448H jatuh pada 22 November 2026", date(2026, 11, 22))

    def test_turkish(self):
        self.check("Cemaziyelahir ayının ilk günü 21 Kasım 2026 Cumartesi", date(2026, 11, 21))

    def test_french(self):
        self.check("le premier jour de Joumada II sera le samedi 21 novembre 2026", date(2026, 11, 21))

    def test_maghreb_names_and_digits(self):
        self.check("فاتح شهر جمادى الآخرة هو يوم الأحد ٢٢ نونبر ٢٠٢٦", date(2026, 11, 22))

    def test_no_first_word(self):
        self.check("تحري الهلال مساء 20/11/2026", None)

    def test_two_answers(self):
        self.check("1st will be 21 Nov 2026 or first 22 Nov 2026", None)

    def test_far_date(self):
        self.check("1st Rajab will be on 25 November 2026", None)


if __name__ == "__main__":
    unittest.main()
