import unittest
from unittest.mock import patch

from core.editor import edit, validate

items = [
    dict(references=[dict(url=str(n), source="Fed")], title="CPI", published_utc=str(n))
    for n in range(2)
]
group = dict(
    ids=[0, 1], score=87, text=dict(en=dict(title="News", summary="A")), url="bad"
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

    def test_finnish_context(self):
        from core.editor import translation_conflict

        self.assertTrue(translation_conflict("Sarvilakki museossa", "博物馆展示法案"))
        self.assertTrue(
            translation_conflict("Vuosi vaihtuu, rakettien aika", "火箭发射")
        )
        self.assertFalse(translation_conflict("Avaruusraketti", "火箭发射"))

    @patch.dict("os.environ", BRIEF_MODEL="mock")
    @patch("core.editor.generate")
    def test_isolated_ambiguity(self, generate):
        batch = [dict(items[0], title="Sarvilakki"), dict(items[1], title="Prices")]
        generate.return_value = [
            dict(ids=[n], score=75, text={"zh": {"summary": value, "title": "新消息"}})
            for n, value in enumerate(["物价变化", "法案"])
        ]
        result = edit(batch, dict(limit=3, languages=["zh"]), "")
        self.assertEqual(result["status"], "partial")
        self.assertEqual(len(result["stories"]), 1)

    def test_percentages(self):
        from core.editor import check_facts

        source = [
            dict(
                title="Output",
                excerpt="Annual growth was 0.4 per cent, up 0.2 percentage points.",
            )
        ]
        text = dict(
            zh=dict(summary="同比增长0.4%，上升0.2个百分点"),
            fi=dict(summary="0,4 prosenttia, 0,2 prosenttiyksikköä"),
        )
        check_facts(text, source)
        for wrong in ("增长4%", "增长0.2%", "增长0.4%"):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                check_facts(dict(text, zh=dict(summary=wrong)), source)
        with self.assertRaises(ValueError):
            check_facts(dict(zh=dict(summary="增长9%")), source)

    def test_verbatim_sentence(self):
        from core.editor import check_facts

        excerpt = (
            "A complete source sentence that should not be copied. More information."
        )
        with self.assertRaises(ValueError):
            check_facts(
                dict(
                    en=dict(
                        summary="A complete source sentence that should not be copied. New ending."
                    )
                ),
                [dict(title="Test", excerpt=excerpt)],
            )

    def test_units(self):
        from core.editor import amounts_match

        self.assertTrue(
            amounts_match(
                "1400573亿元，减少1,306亿元",
                "140.0573 trillion yuan, down 130.6 billion yuan",
            )
        )
        self.assertFalse(amounts_match("1400573亿元", "1400573 billion CNY"))

    @patch.dict("os.environ", BRIEF_MODEL="mock")
    @patch("core.editor.generate")
    def test_conflicting_currency_not_published(self, generate):
        generate.return_value = [
            dict(
                group,
                ids=[0],
                text=dict(
                    zh=dict(summary="1306亿元", title="修订"),
                    en=dict(summary="1306 billion yuan", title="Revision"),
                ),
            )
        ]
        self.assertFalse(
            edit(items[:1], dict(limit=3, languages=["zh", "en"]), "")["stories"]
        )
