import tempfile
import unittest
from pathlib import Path

from core.learning import lessons


class Learning(unittest.TestCase):
    def test_matching(self):
        story = {
            "text": {"fi": {"summary": "Kaupunki, kaupunki, kaupungin ja koulussa."}}
        }
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "data/import").mkdir(parents=True)
            (root / "LICENSE").write_text("MIT")
            (root / "data/import/words.csv").write_text(
                "芬兰语词条,中文释义,建议等级\nkaupunki,城市,A1\nkoulu,学校,A2\n"
            )
            self.assertEqual(lessons([{"digest": {"stories": [story]}}], root), "MIT")
            self.assertEqual(story["words"], [("kaupunki", "城市", "A1")])
