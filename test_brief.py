import unittest
from datetime import UTC, datetime
from unittest.mock import patch

from core.collector import run

END = datetime(2026, 12, 28, 23, tzinfo=UTC)
URL = "https://www.stats.gov.cn/sj/zxfb/rss.xml"


def rss(*dates):
    entries = "".join(
        f"<item><title>T{i}</title><link>https://example.org/{i}</link>"
        f"<pubDate>{dt}</pubDate></item>"
        for i, dt in enumerate(dates)
    )
    return f'<rss version="2.0"><channel>{entries}</channel></rss>'.encode()


@patch("core.collector.fetch")
class Tests(unittest.TestCase):
    def test_window(self, fetch):
        fetch.return_value = rss(
            "2026-12-28 07:00:00", "2026-12-29 07:00:00", "2026-12-29 07:00:01", "bad"
        )
        report = run({"CN": URL}, END)
        self.assertEqual([x["title"] for x in report["items"]], ["T1"])
        self.assertEqual(report["health"][0]["invalid"], 2)

    def test_duplicates(self, fetch):
        xml = rss("2026-12-29 06:00:00")
        fetch.side_effect = lambda u: {
            URL: xml,
            URL + "2": xml.replace(b"T0", b"X").replace(b"/0<", b"/0?utm_source=test<"),
            URL + "3": xml.replace(b"/0<", b"/1<"),
        }[u]
        result = run({"a": URL, "b": URL + "2", "c": URL + "3"}, END)
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(len(result["items"][0]["references"]), 3)

    def test_empty(self, fetch):
        fetch.return_value = rss()
        self.assertEqual(run({"a": URL}, END)["health"][0]["status"], "error")

    def test_partial_failure(self, fetch):
        def response(url):
            if url == URL:
                raise TimeoutError()
            return rss("Mon, 28 Dec 2026 17:00:00 -0500")

        fetch.side_effect = response
        report = run({"bad": URL, "good": "https://example.org"}, END, len)
        self.assertEqual(report["ai"], 1)
        self.assertEqual(report["health"][0]["status"], "error")

    def test_stale(self, fetch):
        fetch.return_value = rss("2020-12-29 06:00:00")
        self.assertEqual(run({"old": URL}, END)["health"][0]["status"], "stale")

    def test_atom(self, fetch):
        fetch.return_value = b"""<feed xmlns="http://www.w3.org/2005/Atom">
        <entry><title>GDP</title><link href="https://example.org/a"/>
        <updated>2026-12-28T22:00:00Z</updated></entry></feed>"""
        self.assertEqual(len(run({"atom": "https://example.org"}, END)["items"]), 1)


class Channels(unittest.TestCase):
    def test_cutoff(self):
        from datetime import timedelta

        from brief import cutoff

        self.assertEqual(cutoff(END), END)
        self.assertEqual(cutoff(END - timedelta(seconds=1)), END - timedelta(days=1))

    def test_unknown_channel(self):
        from brief import channel

        with self.assertRaises(ValueError):
            channel("../", END)

    @patch("core.collector.fetch", return_value=rss("Mon, 28 Dec 2026 22:00:00 GMT"))
    def test_channels(self, fetch):
        from brief import channel, discover

        for name in discover():
            report = channel(
                name, END, lambda items, config, prompt: config["languages"]
            )
            self.assertEqual(report["channel"], name)
            self.assertIn("zh", report["ai"])

    def test_public(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from brief import publish

        report = dict(
            health=[{"error": "secret"}],
            ai="secret",
            items=[
                dict(
                    title="secret",
                    excerpt="secret",
                    references=[],
                    published_utc="date",
                )
            ],
        )
        with TemporaryDirectory() as tmp:
            publish(report, Path(tmp), True)
            for path in Path(tmp).glob("*.json"):
                self.assertNotIn("secret", path.read_text())
            self.assertEqual(
                len(json.loads((Path(tmp) / "brief.json").read_text())["items"]), 1
            )
        self.assertIn("excerpt", report["items"][0])
