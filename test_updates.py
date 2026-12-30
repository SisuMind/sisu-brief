import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

import yaml

from brief import channel, publish
from build import metrics
from core.indicators import ECB
from core.archive import archive
from core.collector import collect, yle_headlines
from core.editor import edit, validate
from core.statfin import HOME
from core.subscriptions import rss


NOW = datetime(2026, 12, 29, 16, 15, tzinfo=UTC)


def item(n):
    return dict(
        title="Input " + str(n),
        excerpt="Fact " + str(n),
        published_utc=(NOW - timedelta(minutes=n)).isoformat(),
        references=[dict(source="BEA", url="https://www.bea.gov/news/" + str(n))],
    )


def fake_model(batch, config, prompt):
    return [
        dict(
            ids=[i],
            score=10 if i == 0 else 95,
            text={
                lang: dict(title=f"Title {i}", summary=f"Details {i}")
                for lang in config["languages"]
            },
        )
        for i in range(len(batch))
    ]


def feed(items, end=NOW):
    return dict(
        health=[],
        items=items,
        channel="economy",
        ai=None,
        start_utc=(end - timedelta(days=1)).isoformat(),
        end_utc=end.isoformat(),
    )


@patch.dict("os.environ", BRIEF_MODEL="mock")
class Updates(unittest.TestCase):
    def test_newest_before_limit(self):
        with patch("core.editor.generate", side_effect=fake_model):
            stories = edit(
                [item(20), item(0), item(4)], dict(limit=2, languages=["en"]), ""
            )["stories"]
        self.assertEqual([s["score"] for s in stories], [10, 95])
        self.assertEqual(
            [s["published_utc"] for s in stories],
            [item(i)["published_utc"] for i in [0, 4]],
        )

    @patch("core.editor.generate")
    def test_bad_headline_isolated_without_mixed_citations(self, generate):
        config = dict(limit=3, languages=["en"])
        answers = fake_model([item(0), item(1)], config, "")
        answers[0]["text"]["en"]["title"] = "Input 0"
        generate.return_value = answers
        result = edit([item(0), item(1)], config, "")
        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["stories"][0]["references"], item(1)["references"])
        answers[0]["ids"] = [1]
        self.assertEqual(edit([item(0), item(1)], config, "")["stories"], [])

    def test_invalid_titles(self):
        for title in [
            "",
            "Input 0",
            "Fact 0",
            "Details 0",
            "https://example.org",
            "<a>",
        ]:
            group = fake_model([item(0)], dict(languages=["en"]), "")[0]
            group["text"]["en"]["title"] = title
            with self.subTest(title=title), self.assertRaises(ValueError):
                validate([group], [item(0)], ["en"])

    @patch("core.editor.generate", side_effect=fake_model)
    @patch("brief.run")
    def test_multiple_runs_and_rollover(self, run, model):
        with tempfile.TemporaryDirectory() as tmp:
            run.return_value = feed([item(0), item(20)])
            first = channel("economy", NOW, edit)
            publish(first, Path(tmp), True)
            public = json.loads((Path(tmp) / "brief.json").read_text())
            self.assertNotIn("Input 0", str(public))
            self.assertNotIn("Fact 0", str(public))
            days = archive([public], tmp)
            self.assertEqual(sorted(days), ["2026-12-29", "2026-12-30"])
            self.assertEqual(len(days["2026-12-29"]["economy"]), 1)
            end = NOW + timedelta(minutes=30)
            run.return_value = feed([item(0)], end)
            second = channel("economy", end, edit, days)
            self.assertEqual(second["ai"]["stories"], first["ai"]["stories"])
            self.assertEqual(model.call_count, 1)
            run.return_value = feed([item(-25), item(0)], end)
            third = channel("economy", end, edit, days)
            self.assertEqual(model.call_args.args[0], [item(-25)])
            third["digest"] = third.pop("ai")
            days = archive([third], tmp)
            self.assertEqual(
                [s["published_utc"] for s in days["2026-12-30"]["economy"]],
                [item(-25)["published_utc"], item(0)["published_utc"]],
            )
            self.assertEqual(archive([third], tmp), days)
            run.return_value = feed([dict(item(0), excerpt="Corrected")], end)
            channel("economy", end, edit, days)
            self.assertEqual(model.call_args.args[0][0]["excerpt"], "Corrected")
            later = NOW + timedelta(days=1)
            run.return_value = feed([], later)
            last = channel("economy", later, edit, days)
            self.assertEqual(len(last["ai"]["stories"]), 1)
            self.assertEqual(
                last["ai"]["stories"][0]["published_utc"], item(-25)["published_utc"]
            )

    @patch("brief.run", return_value=feed([item(0)]))
    def test_links_only_never_enter_model_or_restore(self, run):
        model = Mock()
        report = channel("kuopio", NOW, model)
        model.assert_not_called()
        self.assertEqual(report["ai"], dict(status="links", stories=[]))
        with tempfile.TemporaryDirectory() as tmp:
            archive([dict(report, digest={"stories": [item(0)]})], tmp)
            self.assertEqual(archive([report], tmp)["2026-12-30"]["kuopio"], [])

    def test_rss(self):
        with patch("core.editor.generate", side_effect=fake_model):
            digest = edit([item(2), item(0)], dict(limit=3, languages=["en"]), "")
        digest["stories"].reverse()
        report = dict(feed([]), digest=digest, title="Title")
        entries = ET.fromstring(rss(report, "en")).findall("channel/item")
        self.assertEqual(entries[0].findtext("title"), "Title 0")
        self.assertEqual(entries[0].findtext("link"), item(0)["references"][0]["url"])
        self.assertIn("AI summary · Details 0", entries[0].findtext("description"))
        self.assertIn("BEA", entries[0].findtext("description"))

    def test_partial_rss_retains_newer_link(self):
        with patch("core.editor.generate", side_effect=fake_model):
            digest = edit([item(2)], dict(limit=3, languages=["en"]), "")
        report = dict(feed([item(2), item(0)]), digest=digest, title="Title")
        entries = ET.fromstring(rss(report, "en")).findall("channel/item")
        self.assertEqual(
            [e.findtext("link") for e in entries],
            [item(n)["references"][0]["url"] for n in (0, 2)],
        )
        self.assertNotIn("AI", entries[0].findtext("title"))

    @patch("core.collector.fetch")
    def test_finland_release(self, fetch):
        fetch.side_effect = [
            b'<h3><a href="/en/publication/abc">Output</a></h3><time dateTime="2026-12-29">',
            b'<time dateTime="2026-12-29T15:15:00.000Z"></time><p>'
            + b"detail " * 20
            + b"</p>",
        ]
        h, items = collect(("Statistics Finland", HOME), NOW)
        self.assertEqual(h["status"], "ok")
        self.assertEqual(items[0]["published_utc"], "2026-12-29T15:15:00+00:00")
        self.assertIn("detail", items[0]["excerpt"])
        self.assertIn("license", items[0]["references"][0])

    @patch("core.collector.fetch")
    def test_headlines_are_direct_and_unmodified(self, fetch):
        fetch.return_value = b"""<rss version="2.0"><channel>
        <item><title>Original text</title><link>https://yle.fi/a/11</link>
        <description>Private excerpt</description><pubDate>Tue, 29 Dec 2026 14:00:00 GMT</pubDate></item>
        <item><title>Misleading link</title><link>https://example.org/a</link>
        <pubDate>Tue, 29 Dec 2026 14:01:00 GMT</pubDate></item></channel></rss>"""
        rows = yle_headlines(NOW)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Original text")
        self.assertNotIn("excerpt", rows[0])
        self.assertEqual(rows[0]["url"], "https://yle.fi/a/11")

    @patch("build.indicators")
    def test_metrics_refresh(self, indicators):
        with tempfile.TemporaryDirectory() as tmp:
            indicators.return_value = dict(
                fetched=NOW.isoformat(), series=[dict(name="EUR/USD", url=ECB)]
            )
            data = metrics(Path(tmp))
            self.assertEqual(metrics(Path(tmp)), data)
            indicators.assert_called_once()
            with patch("build.permits", return_value=False):
                self.assertEqual(metrics(Path(tmp))["series"], [])
            (Path(tmp) / "metrics.json").write_text(
                json.dumps(dict(data, checked="2020-01-01T00:00:00Z"))
            )
            indicators.return_value = dict(series=[])
            self.assertEqual(metrics(Path(tmp))["series"], data["series"])

    @patch("core.collector.fetch")
    def test_restricted_statistics_notice(self, fetch):
        fetch.return_value = """<rss version="2.0"><channel><item><title>GDP</title>
        <link>https://www.stats.gov.cn/sj/zxfb/202612/release.html</link>
        <pubDate>2026-12-29 20:00:00</pubDate><description>未经许可不得转载</description>
        </item></channel></rss>""".encode()
        health, entries = collect(
            (
                "引自国家统计局网站 www.stats.gov.cn",
                "https://www.stats.gov.cn/sj/zxfb/rss.xml",
            ),
            NOW,
        )
        self.assertEqual(health["status"], "ok")
        self.assertFalse(entries)

    def test_unavailable_correction_retracts_superseded_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = dict(feed([]), digest={"stories": [item(1), item(2)]})
            archive([report], tmp)
            days = archive([feed([dict(item(1), excerpt="correction")])], tmp)
            self.assertEqual(days["2026-12-30"]["economy"], [item(2)])

    def test_schedule(self):
        config = yaml.load(
            Path(".github/workflows/daily.yml").read_text(), Loader=yaml.BaseLoader
        )
        slots = []
        for job in config["on"]["schedule"]:
            m, h, *days = job["cron"].split()
            self.assertEqual(days, ["*"] * 3)
            hours = (
                range(24)
                if h == "*"
                else range(int(h.split("-")[0]), int(h.split("-")[-1]) + 1)
            )
            slots.extend(int(m) + hour * 60 for hour in hours)
        self.assertEqual(sorted(slots), list(range(7, 24 * 60, 60)))
        self.assertIn(
            "github.event.schedule == '7 23 * * *'", config["jobs"]["email"]["if"]
        )
        self.assertIn(
            "github.repository == 'SisuMind/sisu-brief'",
            config["jobs"]["website"]["if"],
        )
        self.assertIn("vars.BRIEF_PUBLISH != 'false'", config["jobs"]["deploy"]["if"])
