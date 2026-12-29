import unittest
import xml.etree.ElementTree as ET
from unittest.mock import patch

from core.subscriptions import compose, deliver, rss

story = dict(
    published_utc="2026-12-28T23:00:00+00:00",
    score=75,
    references=[dict(url="https://example.org/?x=1&y=2", source="Demo")],
    text={
        lang: dict(summary=lang + " & test", analysis="analysis")
        for lang in ("en", "zh")
    },
)
report = dict(
    channel="economy",
    title="Economy",
    languages=["zh", "en"],
    end_utc=story["published_utc"],
    digest=dict(stories=[story]),
    items=[story],
)
env = dict(
    MAIL_FROM="from@example.org",
    MAIL_TO="to@example.org",
    SMTP_HOST="example.org",
    SMTP_USER="user",
    SMTP_PASSWORD="secret",
)


class Subscriptions(unittest.TestCase):
    def test_xml(self):
        item = ET.fromstring(rss(report, "zh")).find("channel/item")
        self.assertEqual(item.findtext("title"), "zh & test")
        self.assertEqual(item.findtext("link"), story["references"][0]["url"])

    @patch("core.subscriptions.smtplib.SMTP_SSL")
    def test_mail(self, smtp):
        deliver([report], env)
        sender = smtp.return_value.__enter__.return_value
        msg = sender.send_message.call_args.args[0]
        for lang in ("zh", "en"):
            self.assertIn(lang + " & test", msg.get_content())
        self.assertNotIn("secret", msg.as_string())

    def test_filters(self):
        self.assertIsNone(compose([report], dict(env, MAIL_CHANNELS="finland")))
        self.assertIsNone(compose([report], dict(env, MAIL_MIN_SCORE="90")))
        with self.assertRaises(ValueError):
            compose([report], dict(env, MAIL_TO="a@example.org,b@example.org"))
