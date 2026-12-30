import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from build import build, content_id, edition_index


class Website(unittest.TestCase):
    def test_counts_do_not_duplicate_covered_links(self):
        ref = dict(url="https://example.org/news")
        story = dict(references=[ref], score=85)
        report = dict(
            items=[story, dict(references=[dict(url="https://example.org/b")])]
        )
        data = dict(reports=[report])
        original = edition_index(data)
        self.assertEqual(len(original["news"]), 2)
        report["digest"] = dict(stories=[story])
        self.assertEqual(edition_index(data), original)
        self.assertNotIn("example.org", json.dumps(original))

    def test_notice_revision_identity(self):
        notice = dict(
            title="test policy", url="https://example.org/policy", date="2026-12-01"
        )
        payload = dict(
            reports=[], official=dict(kela=[notice], traffic=[dict(place="hidden")])
        )
        first = edition_index(payload)["notices"]
        notice["revision"] = "changed"
        second = edition_index(payload)["notices"]
        self.assertEqual(first.keys(), second.keys())
        self.assertNotEqual(first, second)
        self.assertEqual(len(first), 1)
        self.assertNotIn("policy", json.dumps(first))

    def test_update_signal(self):
        story = dict(
            text={"zh": {"summary": "初稿"}},
            references=[dict(url="https://example.org")],
        )
        report = dict(channel="finland", items=[], digest=dict(stories=[story]))
        payload = dict(reports=[report])
        initial = content_id(payload)
        report.update(end_utc="later", health=[{"status": "ok"}])
        story.update(fingerprint="different", score=10)
        self.assertEqual(initial, content_id(payload))
        story["text"]["zh"]["summary"] = "修订稿"
        changed = content_id(payload)
        self.assertNotEqual(initial, changed)
        payload["headlines"] = [dict(title="news")]
        self.assertNotEqual(changed, content_id(payload))

    @patch("build.indicators", return_value={"series": []})
    def test_safe_offline_issue(self, metrics):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            dest = Path(tmp) / "site"
            for name in ["economy", "finland", "kuopio"]:
                folder = src / name
                folder.mkdir(parents=True)
                langs = ["zh", "en"] + (["fi"] if name != "economy" else [])
                issue = dict(
                    channel=name,
                    languages=langs,
                    items=[],
                    end_utc="2026-12-28T23:00:00+00:00",
                    title="</script><script>unexpected",
                )
                (folder / "brief.json").write_text(json.dumps(issue))
                (folder / "health.json").write_text("[]")
            with patch("build.yle_headlines", return_value=[{"title": "ONLINE-ONLY"}]):
                build(src, dest, headlines=True)
            self.assertIn("ONLINE-ONLY", (dest / "index.html").read_text())
            offline = (dest / "offline.html").read_text()
            version = json.loads((dest / "version.json").read_text())
            self.assertIn(version["content_id"], offline)
            self.assertIn(version["content_id"], (dest / "index.html").read_text())
            self.assertNotIn("ONLINE-ONLY", offline)
            self.assertIn('name="sisu-offline"', offline)
            self.assertTrue((dest / "sw.js").exists())
            manifest = json.loads((dest / "manifest.webmanifest").read_text())
            self.assertEqual(manifest["scope"], "./")
            for icon in manifest["icons"]:
                raw = (dest / icon["src"]).read_bytes()
                self.assertEqual(
                    int.from_bytes(raw[16:20], "big"), int(icon["sizes"].split("x")[0])
                )
            page = (dest / "index.html").read_text()
            self.assertNotIn("<script>unexpected", page)
            self.assertNotIn("/*ISSUE*/", page)
            self.assertEqual(len(list(dest.glob("*.xml"))), 8)
            for f in dest.glob("*.xml"):
                self.assertEqual(
                    ET.parse(f).findtext("channel/language"), f.stem.split("-")[-1]
                )
