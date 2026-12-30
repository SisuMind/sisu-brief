"""Source processing modes. Missing and changed feeds require an explicit review."""

import json
from pathlib import Path

RULES = json.loads((Path(__file__).resolve().parents[1] / "sources.json").read_text())


def permits(name, url, *modes):
    rule = RULES.get(name, {})
    return (
        url.startswith("https://")
        and rule.get("url") == url
        and rule.get("mode") in modes
    )


def feed_modes(channel, sources):
    allowed = []
    for name, url in sources.items():
        if (
            not permits(name, url, "digest", "links")
            or RULES[name].get("channel") != channel
        ):
            raise ValueError(f"unreviewed feed: {name}")
        if RULES[name]["mode"] == "digest":
            allowed.append(name)
    return allowed


def directory():
    return {k: v["url"] for k, v in RULES.items() if permits(k, v["url"], "directory")}
