import unittest
from unittest.mock import patch

from core.editor import edit, validate

items = [
    dict(references=[dict(url=str(n), source="Fed")], title="CPI", published_utc=str(n))
    for n in range(2)
]
group = dict(
    ids=[0, 1], score=87, text=dict(en=dict(summary="A", analysis="B")), url="bad"
)


class Editor(unittest.TestCase):
    def test_merge(self):
        story = validate([group], items, ["en"])[0]
        self.assertEqual([r["url"] for r in story["references"]], ["0", "1"])
        self.assertNotIn("url", story)

    def test_reject(self):
        for ids in [[1], [0, 0], [0, 2], [-1, 0]]:
            with self.assertRaises(ValueError):
                validate([dict(group, ids=ids)], items, ["en"])

    @patch.dict("os.environ", BRIEF_MODEL="mock")
    @patch("core.editor.generate", side_effect=TimeoutError)
    def test_fallback(self, generate):
        self.assertEqual(
            edit(items, dict(limit=6, languages=["en"]), "")["status"], "unavailable"
        )

    def test_json_fence(self):
        from core.editor import parse_answer

        self.assertEqual(parse_answer('```json\n{"groups":[]}\n```'), [])
