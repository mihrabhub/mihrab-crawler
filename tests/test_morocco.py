"""A year of Morocco's statements as relayed by MAP (Jumada I 1447 – Jumada II 1448): every one must read."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import announce  # noqa: E402

CASES = json.loads((Path(__file__).parent / "fixtures" / "morocco_map.json").read_text(encoding="utf-8"))


class Morocco(unittest.TestCase):
    def test_statements(self):
        for c in CASES:
            with self.subTest(c["title"]):
                self.assertEqual(str(announce.read(c["text"], c["year"], c["month"])), c["expected"])


if __name__ == "__main__":
    unittest.main()
