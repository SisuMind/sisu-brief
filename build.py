"""Build an offline-capable issue using only sanitized public exports."""

import json
from pathlib import Path

from core.archive import archive
from core.indicators import indicators
from core.learning import lessons
from core.subscriptions import rss

ROOT = Path(__file__).resolve().parent


def build(src=ROOT / "output/public", dest=ROOT / "output/site"):
    dest.mkdir(parents=True, exist_ok=True)
    reports = []
    for path in sorted(src.glob("*/brief.json")):
        report = json.loads(path.read_text())
        report["health"] = json.loads(path.with_name("health.json").read_text())
        reports.append(report)
        for lang in report["languages"]:
            (dest / f"{path.parent.name}-{lang}.xml").write_bytes(rss(report, lang))
    if not reports:
        raise RuntimeError("No public channels")
    payload = dict(reports=reports, wordLicense=lessons(reports))
    payload["archive"] = archive(reports, dest)
    if any(r["channel"] == "economy" for r in reports):
        payload["metrics"] = indicators()
    web = ROOT / "web"
    page = (
        (web / "index.html")
        .read_text()
        .replace("/*STYLE*/", (web / "style.css").read_text())
        .replace("/*SCRIPT*/", (web / "app.js").read_text())
    )
    content = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
    (dest / "index.html").write_text(page.replace("/*ISSUE*/", content))
    return payload


if __name__ == "__main__":
    build()
