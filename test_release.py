import json
import os
from datetime import datetime, UTC, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from brief import channel
from core.collector import collect
from core.editor import edit
from core.official import tax_notices, URLS
from core.policy import describe, track
from core.quality import quality
from core.rights import feed_modes, permits, RULES, directory

NOW = datetime(2026, 12, 30, 8, tzinfo=UTC)


class Release(unittest.TestCase):
    def test_modes(self):
        self.assertFalse(permits("BLS", "https://example.org", "digest"))
        self.assertEqual(set(directory()), {"Migri", "Studyinfo"})
        for name in ("vero", "Migri", "Studyinfo", "Yle News"):
            with self.assertRaises(ValueError):
                feed_modes("finland", {name: RULES[name]["url"]})
        self.assertEqual(
            feed_modes("kuopio", {"Kuopion kaupunki": "https://www.kuopio.fi/feed/"}),
            [],
        )
        self.assertTrue(permits("vero", URLS["vero"], "rss_title"))

    def test_tax(self):
        def record(url, day):
            return f"<item><title>Rules for students will take effect on 1 January 2027</title><link>{url}</link><pubDate>{day} Dec 2026 10:00:00 GMT</pubDate></item>"

        good = "https://www.vero.fi/en/About-us/newsroom/news/example/"
        entries = (
            record(good, 20)
            + record(good, 31)
            + record(good.replace("vero.fi", "other.fi"), 22)
        )
        feed = f'<rss version="2.0"><channel>{entries}</channel></rss>'.encode()
        rows = tax_notices(feed, NOW)
        self.assertEqual(len(rows), 1)
        with TemporaryDirectory() as d, patch("core.policy.fetch") as fetch:
            track({"vero": rows}, Path(d), NOW)
            fetch.assert_not_called()
        self.assertEqual(rows[0]["audience"], ["students"])
        self.assertEqual(rows[0]["stage"], "scheduled")
        self.assertEqual(rows[0]["dates"], [["effective", "2027-01-01"]])

    def test_stage(self):
        for title, stage in [
            ("Parliament has adopted a bill", "passed"),
            ("Proposal for employers", "proposal"),
            ("Changes have taken effect", "effective"),
            ("If approved, rules will take effect on 1 January 2027", None),
            ("Changes for students in 2027", None),
        ]:
            row = dict(title=title)
            describe(row)
            self.assertEqual(row.get("stage"), stage)

    def test_backoff(self):
        url = RULES["BLS"]["url"]
        with patch(
            "core.collector.fetch", side_effect=HTTPError(url, 403, "Denied", {}, None)
        ):
            h, rows = collect(("BLS", url), NOW)
        self.assertFalse(rows)
        self.assertEqual(h["status"], "blocked")
        retry = datetime.fromisoformat(h["retry_utc"])
        with patch(
            "brief.run", side_effect=lambda *a: dict(health=[], items=[])
        ) as run:
            result = channel("economy", NOW, retry=retry)
            self.assertNotIn("BLS", run.call_args.args[0])
            self.assertEqual(result["health"][0]["status"], "cooldown")
            channel("economy", NOW + timedelta(days=1), retry=retry)
            self.assertIn("BLS", run.call_args.args[0])

    @patch.dict(os.environ, BRIEF_MODEL="mock")
    @patch("brief.run")
    @patch("core.editor.generate")
    def test_rewrite(self, generate, run):
        run.return_value = dict(
            health=[],
            items=[
                dict(
                    title="Data",
                    excerpt="Output",
                    references=[
                        dict(source="BEA", url="https://www.bea.gov/news/test")
                    ],
                    published_utc=NOW.isoformat(),
                )
            ],
            start_utc=(NOW - timedelta(days=1)).isoformat(),
            end_utc=NOW.isoformat(),
        )

        def model(title):
            return [
                dict(
                    ids=[0],
                    score=70,
                    text=dict(
                        zh=dict(title=title, summary="本期产出增加"),
                        en=dict(title="New report", summary="Output increased"),
                    ),
                )
            ]

        generate.side_effect = [model("重磅发布"), model("产出数据发布")]
        r = channel("economy", NOW, edit)
        self.assertEqual(
            r["generation"],
            dict(accepted=1, attempted=1, retried=1, reasons={"promotional title": 1}),
        )
        self.assertEqual(r["ai"]["status"], "ready")

    def test_report(self):
        item = dict(references=[dict(url="url")])
        data = dict(
            reports=[
                dict(
                    channel="x",
                    items=[item],
                    health=[dict(source="S", status="ok", recent=2, error="secret")],
                    end_utc=NOW.isoformat(),
                )
            ]
        )
        with TemporaryDirectory() as d:
            report = quality(data, Path(d), 0)
            self.assertNotIn("secret", json.dumps(report))
            self.assertIsNone(report["channels"]["x"]["pass_rate"])
            self.assertEqual(report["channels"]["x"]["duplicate_rate"], 0.5)
            self.assertEqual(report["channels"]["x"]["link_only"], 1)
