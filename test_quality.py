import json
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from core.policy import dates, track
from core.collector import deduplicate
from core.editor import check_facts
from build import content_id


class PolicyTests(unittest.TestCase):
    def test_multiple_dates(self):
        self.assertEqual(
            dates(
                [
                    "Rules will take effect on 1 October 2027. Others enter into force on 1 January 2028."
                ]
            ),
            [["effective", "2027-10-01"], ["effective", "2028-01-01"]],
        )
        self.assertEqual(
            dates(["Tax cards will be valid from 1 January 2027."]),
            [["valid", "2027-01-01"]],
        )
        self.assertEqual(
            dates(
                ["Page will be down from 1 January 2027 0 am to 2 January 2027 8 am."]
            ),
            [["break", "2027-01-01", "2027-01-02"]],
        )

    def test_adjacent_sentence(self):
        self.assertEqual(
            dates(
                [
                    "Do not file twice. Cards are valid from 1 May 2027. If needed, check online."
                ]
            ),
            [["valid", "2027-05-01"]],
        )
        self.assertFalse(
            dates(["A proposal is pending. The rules take effect on 1 May 2027."])
        )

    def test_exclusions(self):
        for line in (
            "Published 01/02/2026",
            "If approved, the bill will take effect on 1 March 2027.",
            "Draft rules take effect on 2 January 2027.",
            "Cards are valid from 31 February 2027.",
            "Rules will not take effect on 3 May 2028.",
        ):
            self.assertEqual(dates([line]), [])

    @patch("core.policy.fetch")
    def test_revisions(self, fetch):
        now = datetime(2026, 12, 30, tzinfo=UTC)
        with TemporaryDirectory() as tmp:

            def run(day, body):
                item = dict(
                    url="https://www.kela.fi/news/test",
                    source="kela",
                    title="Announcement",
                )
                data = {"kela": [item]}
                fetch.return_value = (
                    f"<article><h1>Announcement</h1><p>{body}</p></article>".encode()
                )
                track(data, Path(tmp), now + timedelta(days=day))
                return item, content_id(dict(reports=[], official=data))

            first, original = run(0, "Private text")
            self.assertNotIn("change", first)
            self.assertEqual(original, run(1, "Private text")[1])
            state = (Path(tmp) / "policy.json").read_text()
            self.assertNotIn("Private", state)
            self.assertNotIn("kela", state)
            changed, revision = run(2, "New text")
            self.assertEqual(changed["change"], "text")
            self.assertNotEqual(original, revision)
            self.assertEqual(run(2, "New text"), (changed, revision))
            self.assertNotEqual(revision, run(2, "Third text")[1])
            self.assertEqual(
                run(3, "Rules take effect on 1 March 2027.")[0]["change"], "dates"
            )
            fetch.side_effect = TimeoutError
            self.assertNotIn("dates", run(4, "")[0])
            self.assertEqual(
                json.loads((Path(tmp) / "policy.json").read_text()).popitem()[1][
                    "changed"
                ],
                "2027-01-02",
            )

    def test_distinct_notices(self):
        rows = [
            dict(
                title="Same",
                published_utc=str(n),
                references=[dict(url=f"https://example.org/{n}")],
            )
            for n in range(2)
        ]
        self.assertEqual(len(deduplicate(rows)), 2)


class EconomyTests(unittest.TestCase):
    def check(self, source, zh, en):
        check_facts(
            dict(zh=dict(summary=zh), en=dict(summary=en)),
            [dict(title="Data", excerpt=source)],
        )

    def test_period_and_direction(self):
        source = "同比增长2%，环比下降1%。"
        self.check(
            source,
            "同比上升2%，环比减少1%",
            "Up 2% year-on-year, down 1% month-on-month",
        )
        for wrong in ("Down 2% year-on-year", "Up 2% month-on-month"):
            with self.assertRaises(ValueError):
                self.check(source, "同比上升2%", wrong)

    def test_negative(self):
        self.check("Annual change −0.5%", "同比下降0.5%", "Down 0.5%")
        for bad in ("Up 0.5%", "0.5%"):
            with self.assertRaises(ValueError):
                self.check("Annual change -0.5%", "下降0.5%", bad)

    def test_amounts(self):
        self.check("产值为12亿元", "总额12亿元", "Total 1.2 billion yuan")
        with self.assertRaises(ValueError):
            self.check("产值为12亿元", "总额120亿元", "Total 12 billion yuan")
