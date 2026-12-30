import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from build import build


class Website(unittest.TestCase):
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
