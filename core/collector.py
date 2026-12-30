"""SisuMind sisu-brief"""

import gzip
import html
import io
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qsl, urlencode, urlsplit
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import feedparser

from core import statfin
from core.rights import RULES, permits

BEIJING = ZoneInfo("Asia/Shanghai")
VERSION = "0.14.0"
LIMIT = 12 * 1024 * 1024


def fetch(url):
    req = Request(url, headers={"User-Agent": f"SisuMind-SisuBrief/{VERSION}"})
    traffic = urlsplit(url).hostname == "tie.digitraffic.fi"
    if traffic:
        req.add_header("Digitraffic-User", "SisuMind/SisuBrief 1.0")
        req.add_header("Accept-Encoding", "gzip")
    for attempt in range(2):
        try:
            with urlopen(req, timeout=18) as r:
                data = r.read(LIMIT + 1)
                if len(data) > LIMIT:
                    raise ValueError("feed exceeds 12 MiB")
                if traffic and data.startswith(b"\x1f\x8b"):
                    with gzip.GzipFile(fileobj=io.BytesIO(data)) as stream:
                        data = stream.read(LIMIT + 1)
                    if len(data) > LIMIT:
                        raise ValueError("expanded feed exceeds 12 MiB")
                return data
        except OSError as exc:
            if attempt or getattr(exc, "code", 500) < 500:
                raise
            time.sleep(1)


def timestamp(entry, url):
    raw = entry.get("published") or entry.get("updated", "")
    if urlsplit(url).hostname == "www.stats.gov.cn":
        dt = datetime.fromisoformat(raw)
        return (dt if dt.tzinfo else dt.replace(tzinfo=BEIJING)).astimezone(UTC)
    key = "published_parsed" if entry.get("published") else "updated_parsed"
    parsed = entry.get(key)
    if not parsed:
        raise ValueError("missing timestamp")
    return datetime(*parsed[:6], tzinfo=UTC)


def clean(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value)).split())


def collect(pair, end, *, headlines=False):
    name, url = pair
    health = dict(source=name, url=url, status="error", invalid=0, recent=0)
    rows = []
    try:
        if url == statfin.HOME:
            entries = statfin.releases(fetch, end)
            if not entries:
                health.update(entries=0, status="ok")
                return health, []
        else:
            feed = feedparser.parse(io.BytesIO(fetch(url)))
            if not feed.version or not feed.entries:
                raise ValueError("empty or invalid RSS/Atom")
            if feed.bozo:
                health["warning"] = str(feed.bozo_exception)[:180]
            entries = feed.entries
        health["entries"] = len(entries)
        latest = None
        for entry in entries:
            try:
                dt = timestamp(entry, url)
                title = entry.get("title", "").strip()
                if not headlines:
                    title = clean(title)
                link = entry.get("link", "").strip()
                parts = urlsplit(link)
                if (
                    not title
                    or (
                        headlines
                        and (parts.netloc != "yle.fi" or parts.scheme != "https")
                    )
                    or parts.username is not None
                    or "\\" in link
                    or parts.scheme not in ("https", "http")
                    or not parts.hostname
                    or dt > end
                ):
                    raise ValueError("invalid fields or future date")
            except (ValueError, TypeError, OverflowError):
                health["invalid"] += 1
                continue
            latest = max(latest or dt, dt)
            if dt > end - timedelta(days=1):
                ref = dict(source=name, url=link)
                if name.startswith("引自国家统计局") and (
                    entry.get("author")
                    or not link.startswith("https://www.stats.gov.cn/sj/zxfb/")
                    or re.search(
                        "不得转载|禁止转载|未经许可|作者[：:]", entry.get("summary", "")
                    )
                ):
                    continue
                if url == statfin.HOME or url.startswith("https://www.hel.fi/"):
                    ref["license"] = "https://creativecommons.org/licenses/by/4.0/"
                rows.append(
                    dict(
                        title=title,
                        published_utc=dt.isoformat(),
                        excerpt=""
                        if headlines
                        else clean(entry.get("summary", ""))[:500],
                        references=[ref],
                    )
                )
        if latest is None:
            raise ValueError("no valid entries")
        health.update(
            latest_utc=latest.isoformat(),
            recent=len(rows),
            status="stale" if end - latest > timedelta(days=60) else "ok",
        )
    except Exception as exc:
        if (
            name == "BLS"
            and permits(name, url, "digest", "links")
            and getattr(exc, "code", None) in (403, 429)
        ):
            health.update(
                status="blocked",
                retry_utc=(end + timedelta(days=1)).isoformat(),
                fallback=RULES[name]["fallback"],
            )
        if name == "BLS" and permits(name, url, "digest", "links"):
            health["fallback"] = RULES[name]["fallback"]
        health["error"] = str(exc)[:200]
        return health, []
    return health, rows


def yle_headlines(end):
    """Only for direct links on the free, ad-free web page. No AI or syndication."""
    feeds = [
        (
            "Yle News",
            "https://feeds.yle.fi/uutiset/v1/recent.rss?publisherIds=YLE_NEWS",
        ),
        ("Yle Tuoreimmat", "https://yle.fi/rss/uutiset/tuoreimmat"),
    ]
    links = {}
    with ThreadPoolExecutor(2) as pool:
        for health, rows in pool.map(
            lambda pair: collect(pair, end, headlines=True),
            [pair for pair in feeds if permits(*pair, "headline")],
        ):
            if health["status"] != "ok":
                print("::warning::Headlines unavailable", health["source"])
            for row in rows:
                ref = row["references"][0]
                links[ref["url"]] = dict(
                    **ref, title=row["title"], published_utc=row["published_utc"]
                )
    return sorted(links.values(), key=lambda r: r["published_utc"], reverse=True)


def canonical(url):
    p = urlsplit(url)
    query = [
        (k, v)
        for k, v in parse_qsl(p.query, keep_blank_values=True)
        if not k.lower().startswith(("utm_", "at_campaign", "at_medium", "fbclid"))
    ]
    return p._replace(
        netloc=p.netloc.lower(), query=urlencode(query), fragment=""
    ).geturl()


def deduplicate(rows):
    seen, items = {}, []
    for row in sorted(rows, key=lambda x: x["published_utc"], reverse=True):
        keys = [
            ("url", canonical(row["references"][0]["url"])),
            (
                "title",
                row["title"].casefold(),
                row["published_utc"],
                row.get("excerpt", ""),
            ),
        ]
        item = next((seen[k] for k in keys if k in seen), None)
        if item is None:
            item = row
            items.append(item)
        else:
            for ref in row["references"]:
                if ref not in item["references"]:
                    item["references"].append(ref)
        for key in keys:
            seen[key] = item
    return sorted(items, key=lambda x: x["published_utc"], reverse=True)


def run(sources, end, enrich=None):
    """Optional enrich(items) returns bilingual summaries and analysis for this channel."""
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda pair: collect(pair, end), sources.items()))
    items = deduplicate([row for _, rows in results for row in rows])
    return dict(
        version=VERSION,
        start_utc=(end - timedelta(days=1)).isoformat(),
        end_utc=end.isoformat(),
        health=[h for h, _ in results],
        items=items,
        ai=enrich(items) if enrich and items else None,
    )
