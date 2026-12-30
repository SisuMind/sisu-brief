"""Online-only official links and structured data. No model input or syndication."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from core.collector import clean, fetch

URLS = {
    "suomi": "https://www.suomi.fi/news",
    "kela": "https://www.kela.fi/main-page",
    "traffic": "https://tie.digitraffic.fi/api/traffic-message/v2/roadworks",
    "euro": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/une_rt_m?lang=EN&geo=FI&geo=EU27_2020&unit=PC_ACT&sex=T&age=TOTAL&s_adj=SA&lastTimePeriod=5",
}
HELSINKI = ZoneInfo("Europe/Helsinki")


def notices(raw, now, source):
    today = now.astimezone(HELSINKI).date()
    rows = {}
    domain = URLS[source].split("/", 3)[2]
    for slug, body, after in re.findall(
        r'<a\b[^>]*href="(/news/[a-z0-9-]+)"[^>]*>(.*?)</a>(?=(.{0,220}))',
        raw.decode(),
        re.S,
    ):
        if source == "suomi":
            after = after.split("<p>")[0]
            if "Disruption notice" in after:
                continue
            title, meta = clean(body), after
        else:
            heading = re.search(r"<h3\b[^>]*>(.*?)</h3>", body, re.S)
            if not heading:
                continue
            title, meta = clean(heading[1]), body[: heading.start()]
        match = re.search(r"\b\d{1,2}/\d{1,2}/\d{4}\b", clean(meta))
        if not match or not 5 <= len(title) <= 240:
            continue
        date = datetime.strptime(match[0], "%d/%m/%Y").date()
        if 0 <= (today - date).days < 30:
            rows[slug] = dict(
                source=source,
                title=title,
                date=date.isoformat(),
                url="https://" + domain + slug,
            )
    return sorted(rows.values(), key=lambda r: r["date"], reverse=True)[:3]


def comparison(raw, now):
    data = json.loads(raw)
    dims = data["dimension"]
    if data["source"] != "ESTAT" or data["id"] != [
        "freq",
        "s_adj",
        "age",
        "unit",
        "sex",
        "geo",
        "time",
    ]:
        raise ValueError("unexpected dataset")

    def index(name):
        return dims[name]["category"]["index"]

    for name, code in zip(data["id"], ("M", "SA", "TOTAL", "PC_ACT", "T")):
        if index(name) != {code: 0}:
            raise ValueError(name)
    months = index("time")
    for month in sorted(months, reverse=True):
        start = datetime.strptime(month, "%Y-%m").date()
        if not 0 <= (now.date() - start).days <= 160:
            continue
        keys = [
            str(index("geo")[geo] * len(months) + months[month])
            for geo in ("FI", "EU27_2020")
        ]
        values = [data["value"].get(k) for k in keys]
        if all(type(v) in (int, float) and 0 <= v <= 100 for v in values) and not any(
            data.get("status", {}).get(k) for k in keys
        ):
            return dict(month=month, fi=values[0], eu=values[1])
    return None


def works(raw, now):
    data = json.loads(raw)
    rows = []
    if (
        not timedelta(minutes=-5)
        <= now - datetime.fromisoformat(data["dataUpdatedTime"])
        < timedelta(hours=3)
    ):
        return rows
    for item in data["features"]:
        props = item["properties"]
        if props["situationType"] != "road work":
            continue
        for a in props["announcements"]:
            if a["language"] != "fi":
                continue
            point = (
                a.get("locationDetails", {})
                .get("roadAddressLocation", {})
                .get("primaryPoint", {})
            )
            if point.get("municipality") != "Kuopio":
                continue
            times = a.get("timeAndDuration", {})
            if not all(times.get(k) for k in ("startTime", "endTime")):
                continue
            start, end = [
                datetime.fromisoformat(times[k]) for k in ("startTime", "endTime")
            ]
            if start < end and now < end and start < now + timedelta(days=7):
                rows.append(
                    dict(
                        place=a["location"]["description"],
                        start=start.isoformat(),
                        end=end.isoformat(),
                        released=props["versionTime"],
                    )
                )
    return sorted(rows, key=lambda row: row["released"], reverse=True)[:4]


def official(channels, now):
    groups = {"finland": ["kela", "suomi"], "economy": ["euro"], "kuopio": ["traffic"]}

    def load(source):
        try:
            raw = fetch(URLS[source])
            if source in ("kela", "suomi"):
                result = notices(raw, now, source)
            else:
                result = (works if source == "traffic" else comparison)(raw, now)
            print(
                "Official",
                source,
                len(result or []) if source != "euro" else (result or {}).get("month"),
            )
            return source, result
        except Exception as exc:
            print("Official", source, "unavailable", str(exc)[:100])
            return source, None

    with ThreadPoolExecutor(4) as pool:
        return dict(pool.map(load, [s for c in channels for s in groups.get(c, [])]))
