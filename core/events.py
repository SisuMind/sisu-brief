"""Reviewed events only. Parse narrow fields, never infer identity from similar titles."""

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

from core.collector import clean, fetch
from core.rights import RULES, permits

EVIDENCE = {
    "tax2027": ("2027-02-01", ("vero_card", "kela_card")),
    "students2027": ("2028-02-01", ("kela_bill", "kela_vote")),
}
DAY = r"(\d{1,2} [A-Za-z]+ 20\d\d)"


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()[:24]


def record(row, state, old, now):
    """Keep bounded field changes, never previous titles, links or full text."""
    current = {k: row[k] for k in ("stage", "dates", "evidence") if row.get(k)}
    history = list((old or {}).get("history", []))
    if (
        old
        and "fields" in old
        and (old["fields"] != current or old["token"] != state["token"])
    ):
        history.append(
            dict(
                at=now.isoformat(timespec="seconds"),
                before=old["fields"],
                after=current,
            )
        )
    state.update(fields=current, history=history[-8:])
    if history:
        row["history"] = state["history"]
    row["tracking"] = fingerprint(row.get("url") or row["event"])
    row["stamp"] = fingerprint([state["token"], current])


def extract(key, raw):
    main = re.search(r"<main\b[^>]*>(.*?)</main>", raw.decode(), re.S | re.I)
    if not main:
        raise ValueError("missing content")
    text = clean(main[1])
    if key == "vero_card":
        date = re.search(r"Page last updated (\d+/\d+/\d{4})", text)
        fmt = "%m/%d/%Y"
    else:
        date = re.search(r"Published (\d+/\d+/\d{4})", text)
        fmt = "%d/%m/%Y"
    if not date:
        raise ValueError("missing notice date")
    published = datetime.strptime(date[1], fmt)
    patterns = {
        "vero_card": ("valid", r"Your 2027 tax card is in effect from "),
        "kela_card": ("valid", r"Tax cards for 2027 will be valid from "),
        "kela_bill": (
            "proposal",
            r"If Parliament adopts the proposal, most of the changes will enter into force on ",
        ),
        "kela_vote": (
            "passed",
            r"Parliament has adopted a new Act on Student Benefits that will enter into force for the most part on ",
        ),
    }
    stage, prefix = patterns[key]
    if key == "kela_bill" and "new Act on Student Benefits" not in text:
        raise ValueError("missing subject")
    matches = set(re.findall(prefix + DAY + r"\.", text))
    if len(matches) != 1:
        raise ValueError("missing or ambiguous evidence")
    result = dict(
        source=key,
        stage=stage,
        published=published.date().isoformat(),
        date=datetime.strptime(matches.pop(), "%d %B %Y").date().isoformat(),
    )
    if key == "kela_vote":
        extra = re.search(
            r"provider supplement will take effect on "
            + DAY
            + r" and the changes to interest assistance \(korkoavustus\) on "
            + DAY
            + r"\.",
            text,
        )
        if extra:
            result["other"] = [
                datetime.strptime(v, "%d %B %Y").date().isoformat()
                for v in extra.groups()
            ]
    return result


def reviewed(info, state, now, fetcher=fetch):
    today = now.astimezone(ZoneInfo("Europe/Helsinki")).date().isoformat()
    active = {k: keys for k, (expires, keys) in EVIDENCE.items() if today < expires}

    def check(key):
        try:
            url = RULES[key]["url"]
            if not permits(key, url, "event_fact"):
                raise ValueError("not registered")
            evidence = extract(key, fetcher(url))
            if evidence["published"] > today:
                raise ValueError("future evidence")
            return evidence
        except Exception as exc:
            print("Event evidence unavailable", key, type(exc).__name__)
            return None

    keys = [key for group in active.values() for key in group]
    with ThreadPoolExecutor(2) as pool:
        checked = dict(zip(keys, pool.map(check, keys)))
    rows = []
    for event, keys in active.items():
        facts = [checked[k] for k in keys if checked[k]]
        row = dict(
            event=event,
            evidence=sorted(facts, key=lambda x: x["published"], reverse=True),
            links={
                k: RULES[k]["url"]
                for k in keys
                if RULES.get(k, {}).get("mode") == "event_fact"
            },
        )
        row["tracking"] = fingerprint(event)
        if len(facts) != len(keys):
            row["check"] = "unavailable"
        else:
            if event == "tax2027":
                row["check"] = (
                    "agree" if facts[0]["date"] == facts[1]["date"] else "conflict"
                )
            else:
                row["check"] = "progress"
            key = fingerprint(event)
            current = dict(token=fingerprint(row["evidence"]), seen=today)
            record(row, current, state.get(key), now)
            state[key] = current
        rows.append(row)
    info["events"] = rows
