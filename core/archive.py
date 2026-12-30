"""Archive by publication date. Keep a single story per original URL."""

import json
from datetime import datetime
from pathlib import Path

from core.collector import BEIJING, canonical


def local_day(stamp):
    return datetime.fromisoformat(stamp).astimezone(BEIJING).date().isoformat()


def key(story):
    return canonical(story["references"][0]["url"])


def read_archive(dest):
    path = Path(dest) / "archive.json"
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else {}


def recent(days, channel, start, end):
    found = {}
    for day in sorted(days):
        for story in days[day].get(channel, []):
            if start < story["published_utc"] <= end:
                found[key(story)] = story
    return found


def archive(reports, dest):
    previous = read_archive(dest)
    end = reports[0]["end_utc"]
    today = local_day(end)
    if previous and max(previous) > today:
        raise ValueError("Refusing to roll archive back")
    days = {today: {}}
    latest = {}
    allowed = {r["channel"]: r.get("summary_sources") for r in reports}
    # Legacy archives used the issue day, which could differ from the publication day.
    for day in sorted(previous):
        for channel, stories in previous[day].items():
            for story in stories:
                sources = allowed.get(channel)
                # The attribution label changed in 0.9. Preserve these two legacy
                # official feeds only for matching URLs and an enabled source.
                for ref in story["references"]:
                    for label, updated, prefix in (
                        (
                            "国家统计局",
                            "引自国家统计局网站 www.stats.gov.cn",
                            "https://www.stats.gov.cn/sj/zxfb/",
                        ),
                        (
                            "Fed",
                            "Federal Reserve Board",
                            "https://www.federalreserve.gov/",
                        ),
                    ):
                        if ref["source"] == label and ref["url"].startswith(prefix):
                            ref["source"] = updated
                if sources is not None and not all(
                    ref["source"] in sources for ref in story["references"]
                ):
                    continue
                latest[channel, key(story)] = story
    for report in reports:
        if report["end_utc"] != end:
            raise ValueError("Mixed update times")
        channel = report["channel"]
        days[today][channel] = []
        # If an article has been corrected and the replacement fails validation,
        # do not let the old summary resurface in archive searches.
        for item in report.get("items", []):
            latest.pop((channel, key(item)), None)
        for story in report.get("digest", {}).get("stories", []):
            latest[channel, key(story)] = story
    for (channel, _), story in sorted(
        latest.items(), key=lambda pair: pair[1]["published_utc"], reverse=True
    ):
        day = local_day(story["published_utc"])
        days.setdefault(day, {}).setdefault(channel, []).append(story)
    days = {d: days[d] for d in sorted(days, reverse=True)[:90]}
    (Path(dest) / "archive.json").write_text(
        json.dumps(days, ensure_ascii=False, separators=(",", ":")), encoding="utf8"
    )
    return days
