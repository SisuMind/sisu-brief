"""Check official text in memory. Persist no article text or source URLs."""

import hashlib
import json
import re
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor
from core.collector import clean, fetch
from core.events import record, reviewed

DATE = r"(\d{1,2} [A-Za-z]+ \d{4})\b"
EVENT = re.compile(
    r"\b(?:(?P<valid>(?:will be |is |are )?valid from)|(?P<effective>(?:take[s]? effect|enter[s]? into force|come[s]? into force)(?: for the most part)? on)) "
    + DATE,
    re.I,
)
BREAK = re.compile(
    r"\bwill be down from " + DATE + r" (?:\d{1,2}(?::\d\d)? [ap]m )?to " + DATE, re.I
)
UNCERTAIN = re.compile(
    r"\b(if|unless|until|conditional|subject to|propos\w*|draft|not|never|may(?! \d{4})|might|could|would|should|expected|planned|pending|intend\w*|aim\w*|unlikely|delay\w*|postpon\w*|cancel\w*|no longer)\b",
    re.I,
)


def dates(blocks):
    result = set()

    def iso(raw):
        return datetime.strptime(raw, "%d %B %Y").date().isoformat()

    for block in blocks:
        if re.search(
            r"\b(?:propos\w*|draft|pending|subject to|if approved)\b", block, re.I
        ):
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", block):
            if sentence.endswith("?") or UNCERTAIN.search(sentence):
                continue
            for match in EVENT.finditer(sentence):
                try:
                    result.add(
                        ("valid" if match["valid"] else "effective", iso(match[3]))
                    )
                except ValueError:
                    continue
            for start, end in BREAK.findall(sentence):
                try:
                    if iso(start) <= iso(end):
                        result.add(("break", iso(start), iso(end)))
                except ValueError:
                    continue
    return [list(item) for item in sorted(result, key=lambda x: (x[1], x[0]))]


def describe(row):
    """Classify only the headline. Never infer adoption from the calendar."""
    title = row["title"].casefold()
    if (
        re.search(
            r"\b(?:not|never|unless|if|could|might|would|withdrawn|delayed|postponed|rejected|no longer)\b",
            title,
        )
        or "?" in title
    ):
        return
    if re.search(r"\b(?:proposes?|proposal|proposed|draft bill)\b", title):
        row["stage"] = "proposal"
    elif not UNCERTAIN.search(title):
        if re.search(r"\bparliament (?:has )?(?:approved|adopted|passed)\b", title):
            row["stage"] = "passed"
        elif re.search(r"\b(?:has|have) (?:entered into force|taken effect)\b", title):
            row["stage"] = "effective"
        elif re.search(r"\bwill (?:enter into force|take effect)\b", title) and dates(
            [title]
        ):
            row["stage"] = "scheduled"
    groups = {
        "students": r"students?",
        "employers": r"employers?",
        "pensioners": r"pensioners?",
        "families": r"families with children",
        "developers": r"software developers",
        "taxpayers": r"taxpayers?",
        "entrepreneurs": r"entrepreneurs?",
        "unemployed": r"unemployed (?:persons|people|jobseekers)",
    }
    people = [
        name
        for name, pattern in groups.items()
        if re.search(
            r"\b(?:for|affects?|applies to|aimed at) (?:all )?(?:" + pattern + r")\b",
            title,
        )
    ]
    if people:
        row["audience"] = people


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def inspect_notice(row, raw, old, today):
    tag = "article" if row["source"] == "kela" else "main"
    article = re.search(rf"<{tag}\b[^>]*>(.*?)</{tag}>", raw.decode(), re.S | re.I)
    if not article:
        raise ValueError("missing article")
    blocks = [
        clean(v)
        for v in re.findall(
            r"<(?:h[1-4]|p|li)\b[^>]*>(.*?)</(?:h[1-4]|p|li)>", article[1], re.S | re.I
        )
    ]
    if len(blocks) < 2 or blocks[0].casefold() != row["title"].casefold():
        raise ValueError("unconfirmed article")
    describe(row)
    marks = dates(blocks)
    token = digest("\n".join(blocks))
    state = dict(token=token, marks=digest(json.dumps(marks)), seen=today)
    if old and old.get("token") != token:
        state["change"] = "dates" if old.get("marks") != state["marks"] else "text"
        state["changed"] = today
    elif old and old.get("change"):
        state.update(change=old["change"], changed=old["changed"])
    if marks:
        row["dates"] = marks
    if "change" in state:
        row.update(revision=token, change=state["change"], changed=state["changed"])
    return state


def track(info, dest, now, *, events=False):
    path = dest / "policy.json"
    previous = json.loads(path.read_text()) if path.exists() else {}
    cutoff = (now.date() - timedelta(days=30)).isoformat()
    state = {k: v for k, v in previous.items() if v["seen"] > cutoff}

    pages = {}

    def scan(source):
        result = {}
        for row in info.get(source) or []:
            key = digest(row["url"])
            try:
                if source == "vero":
                    describe(row)
                    marks = dates([row["title"]])
                    if marks:
                        row["dates"] = marks
                    result[key] = dict(
                        token=digest(row["title"]), seen=now.date().isoformat()
                    )
                else:
                    raw = fetch(row["url"])
                    pages[row["url"]] = raw
                    result[key] = inspect_notice(
                        row, raw, state.get(key), now.date().isoformat()
                    )
                record(row, result[key], state.get(key), now)
            except Exception as exc:
                print("Notice check skipped", source, type(exc).__name__)
        return result

    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(scan, ("kela", "suomi", "vero")))
    for batch in results:
        state.update(batch)
    if events:
        reviewed(
            info, state, now, lambda url: pages[url] if url in pages else fetch(url)
        )
    print("Notices checked", sum(map(len, results[:2])))
    path.write_text(json.dumps(state))
    return sum(map(len, results[:2]))
