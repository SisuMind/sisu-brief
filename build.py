"""Build an offline-capable issue using only sanitized public exports."""

import hashlib
import json
import os
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

from core.archive import archive
from core.collector import VERSION, yle_headlines
from core.policy import track
from core.quality import quality
from core.rights import directory, permits
from core.indicators import indicators
from core.official import official
from core.learning import lessons
from core.subscriptions import rss

ROOT = Path(__file__).resolve().parent


def metrics(dest):
    # BLS limits anonymous API use. Keep last good readings between builds.
    path = dest / "metrics.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    if old:
        old["series"] = [
            s
            for s in old["series"]
            if permits(
                "ECB data" if s["name"].startswith("EUR/") else "BLS data",
                s.get("url", ""),
                "indicator",
            )
        ]
        path.write_text(json.dumps(old))
    now = datetime.now(UTC)
    if old and now - datetime.fromisoformat(old["checked"]) < timedelta(hours=6):
        return old
    current = indicators()
    previous = {s["name"]: s for s in old.get("series", [])}
    for series in current["series"]:
        previous[series["name"]] = dict(series, fetched=current["fetched"])
    result = dict(checked=now.isoformat(), series=list(previous.values()))
    path.write_text(json.dumps(result))
    return result


def content_id(payload):
    """Only reader-facing content should trigger a refresh prompt."""
    channels = {}
    for report in payload["reports"]:
        stories = report.get("digest", {}).get("stories", [])
        covered = {ref["url"] for s in stories for ref in s["references"]}
        channels[report["channel"]] = dict(
            stories=[
                {
                    k: s[k]
                    for k in ("text", "references", "published_utc", "revised")
                    if k in s
                }
                for s in stories
            ],
            links=[
                i
                for i in report["items"]
                if not any(ref["url"] in covered for ref in i["references"])
            ],
        )
    readings = {
        s["name"]: s["points"] for s in payload.get("metrics", {}).get("series", [])
    }
    content = [
        channels,
        payload.get("headlines", []),
        readings,
        {k: v for k, v in payload.get("official", {}).items() if v},
    ]
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def edition_index(payload):
    """Opaque identities for comparisons across skipped editions, without source text."""

    def token(value):
        return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[
            :24
        ]

    news = set()
    for report in payload["reports"]:
        stories = report.get("digest", {}).get("stories", [])
        covered = {r["url"] for s in stories for r in s["references"]}
        for s in stories:
            news.add(token(s["references"][0]["url"]))
        for item in report["items"]:
            if not any(r["url"] in covered for r in item["references"]):
                news.add(token(item["references"][0]["url"]))
    notices = {}
    for source in ("kela", "suomi", "vero"):
        for row in payload.get("official", {}).get(source) or []:
            notices[token(row["url"])] = token(
                [row.get(k) for k in ("title", "date", "revision", "dates")]
            )
    official = payload.get("official", {})
    events = {
        r["tracking"]: r["stamp"]
        for name in ("suomi", "kela", "vero", "events")
        for r in official.get(name) or []
        if r.get("stamp")
    }
    return dict(news=sorted(news), notices=notices, events=events)


def build(
    src=ROOT / "output/public",
    dest=ROOT / "output/site",
    *,
    headlines=False,
    updates=False,
):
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
    if headlines and any(r["channel"] == "finland" for r in reports):
        payload["headlines"] = yle_headlines(
            datetime.fromisoformat(reports[0]["end_utc"])
        )
    if any(r["channel"] == "economy" for r in reports):
        payload["metrics"] = metrics(dest)
    checked = 0
    if updates:
        payload["accessed"] = datetime.now(UTC).date().isoformat()
        payload["official"] = official(
            {r["channel"] for r in reports}, datetime.now(UTC)
        )
        checked = track(
            payload["official"],
            dest,
            datetime.now(UTC),
            events=any(r["channel"] == "finland" for r in reports),
        )
        payload["official"]["directory"] = directory()
    quality(payload, dest, checked)
    payload["content_id"] = content_id(payload)
    payload["index"] = edition_index(payload)
    version = dict(
        index=payload["index"],
        version=VERSION,
        end_utc=reports[0]["end_utc"],
        content_id=payload["content_id"],
    )
    (dest / "version.json").write_text(json.dumps(version))
    web = ROOT / "web"
    page = (
        (web / "index.html")
        .read_text()
        .replace("/*STYLE*/", (web / "style.css").read_text())
        .replace(
            "/*SCRIPT*/",
            (web / "events.js").read_text()
            + "\n"
            + (web / "preferences.js").read_text()
            + "\n"
            + (web / "app.js").read_text(),
        )
    )
    for file in [
        "manifest.webmanifest",
        "icon-180.png",
        "icon-192.png",
        "icon-512.png",
        "sw.js",
    ]:
        shutil.copyfile(web / file, dest / file)
    for filename in ("index.html", "offline.html"):
        template = page
        data = payload
        if filename == "offline.html":
            template = page.replace(
                "<title>", '<meta name="sisu-offline" content="1"><title>'
            )
            data = {
                k: v
                for k, v in payload.items()
                if k not in ("headlines", "official", "accessed")
            }
        content = json.dumps(data, ensure_ascii=False).replace("<", r"\u003c")
        (dest / filename).write_text(template.replace("/*ISSUE*/", content))
    return payload


if __name__ == "__main__":
    build(updates=True, headlines=os.getenv("DISABLE_YLE") != "true")
