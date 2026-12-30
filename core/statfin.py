"""Read dated statistical releases from Statistics Finland's CC BY 4.0 site."""

import re
from datetime import datetime, timedelta
from html import unescape
from zoneinfo import ZoneInfo

HOME = "https://stat.fi/en"
RELEASE = re.compile(
    r'<a href="(/en/publication/[a-z0-9]+)">([^<]+)</a>[^<]*</h3>'
    r'.{0,240}?<time datetime="(\d{4}-\d{2}-\d{2})"',
    re.I | re.S,
)
TIMESTAMP = re.compile(r'<time datetime="(\d{4}-\d{2}-\d{2}T[^"]+)"', re.I)


def releases(fetch, end):
    # A date on the index is insufficient for ordering. Use the publication's
    # first full timestamp, never the update time or a guessed time of day.
    start = (end - timedelta(days=1)).astimezone(ZoneInfo("Europe/Helsinki")).date()
    index = fetch(HOME).decode()
    matches = RELEASE.findall(index)
    if not matches:
        raise ValueError("Statistics Finland release list unavailable")
    rows = []
    for path, title, day in matches[:6]:
        if day < start.isoformat():
            continue
        link = "https://stat.fi" + path
        page = fetch(link).decode()
        stamp = TIMESTAMP.search(page)
        if not stamp:
            raise ValueError("No release time")
        dt = datetime.fromisoformat(stamp[1])
        if not dt.tzinfo:
            raise ValueError("Missing time zone")
        paragraphs = re.findall(
            r"<p\b[^>]*>(.*?)</p>", page[stamp.end() :], re.S | re.I
        )
        intro = next((p for p in paragraphs if len(re.sub("<[^>]+>", "", p)) > 80), "")
        rows.append(
            dict(
                title=unescape(title),
                link=link,
                summary=intro,
                published=dt.isoformat(),
                published_parsed=dt.utctimetuple(),
            )
        )
    return rows
