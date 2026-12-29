"""Rolling archive of public summaries. Same-day reruns replace the issue."""

from datetime import datetime, timezone, timedelta
import json
from pathlib import Path


def issue_date(report):
    return (
        datetime.fromisoformat(report["end_utc"])
        .astimezone(timezone(timedelta(hours=8)))
        .date()
        .isoformat()
    )


def archive(reports, dest):
    path = Path(dest) / "archive.json"
    days = json.loads(path.read_text()) if path.exists() else {}
    key = issue_date(reports[0])
    if days and max(days) > key:
        raise ValueError("Refusing to roll archive back")
    edition = days.setdefault(key, {})
    for r in reports:
        if issue_date(r) != key:
            raise ValueError("Mixed issue dates")
        edition[r["channel"]] = r.get("digest", {}).get("stories", [])
    days = {d: days[d] for d in sorted(days, reverse=True)[:90]}
    path.write_text(json.dumps(days, ensure_ascii=False, separators=(",", ":")))
    return days
