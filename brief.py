"""Sisu Brief CLI."""

import argparse
import hashlib
import json
import os
import subprocess
from functools import cache
from datetime import UTC, datetime
from pathlib import Path

import yaml

from core.collector import run
from core.archive import key, local_day, read_archive, recent
from core.editor import edit, validate

ROOT = Path(__file__).resolve().parent
CHANNELS = ROOT / "channels"


def discover():
    return sorted(p.parent.name for p in CHANNELS.glob("*/config.yaml"))


@cache
def start_model():
    """Only CI opts into provisioning Ollama, at most once per build."""
    if os.getenv("BRIEF_START_OLLAMA") == "true" and not os.getenv("BRIEF_MODEL"):
        try:
            subprocess.run(
                ["bash", str(ROOT / ".github/start-ollama.sh")],
                check=True,
                timeout=300,
            )
            os.environ["BRIEF_MODEL"] = "qwen3:4b-instruct"
        except (subprocess.SubprocessError, OSError):
            print("::warning::Local model startup failed")


def fingerprint(item):
    data = [
        "quality-v2",
        item["title"],
        item.get("excerpt", ""),
        item["published_utc"],
        item["references"],
    ]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def channel(name, end, enrich=None, history=None):
    if name not in discover():
        raise ValueError("unknown channel")
    folder = CHANNELS / name
    config = yaml.safe_load((folder / "config.yaml").read_text(encoding="utf8"))
    sources = yaml.safe_load((folder / "sources.yaml").read_text(encoding="utf8"))
    if not sources or not all(url.startswith("https://") for url in sources.values()):
        raise ValueError("expected HTTPS feed URLs")
    prompt = (folder / "prompt.md").read_text(encoding="utf8")
    result = run(sources, end)
    allowed = [] if config.get("links_only") else list(sources)
    result.update(
        channel=name,
        title=config["title"],
        languages=config["languages"],
        summary_sources=allowed,
    )
    if not allowed:
        result["ai"] = dict(status="links", stories=[])
        return result
    if not enrich:
        return result

    # Retain summaries when a short feed drops an item or a source is offline.
    stories = {
        url: s
        for url, s in recent(
            history or {}, name, result["start_utc"], result["end_utc"]
        ).items()
        if all(ref["source"] in allowed for ref in s["references"])
        and all(s["text"].get(lang, {}).get("title") for lang in config["languages"])
    }
    corrections = {}
    for stamp in (result["start_utc"], result["end_utc"]):
        review = ROOT / "reviews" / (local_day(stamp) + ".json")
        if review.exists():
            corrections.update(json.loads(review.read_text(encoding="utf8")))
    pending = []
    for item in result["items"]:
        url = key(item)
        record = corrections.get(item["references"][0]["url"])
        if record:
            checked = validate(
                [dict(record, ids=[0])], [item], config["languages"], review=True
            )[0]
            stories[url] = dict(checked, revised=True)
        elif stories.get(url, {}).get("fingerprint") != fingerprint(item):
            # Never reuse a stale summary for a corrected article.
            stories.pop(url, None)
            pending.append(item)
    status = "ready"
    if pending:
        if enrich is edit:
            start_model()
        batch = pending[: min(config["limit"], 6)]
        digest = enrich(batch, config, prompt)
        fingerprints = {key(i): fingerprint(i) for i in batch}
        for story in digest["stories"]:
            url = key(story)
            stories[url] = dict(story, fingerprint=fingerprints[url])
        status = digest["status"]
        if len(pending) > len(batch) or (stories and status != "ready"):
            status = "partial"
    result["ai"] = dict(
        status=status,
        stories=sorted(
            stories.values(),
            key=lambda s: s["published_utc"],
            reverse=True,
        ),
    )
    return result


def publish(result, out, public=False):
    out.mkdir(exist_ok=True, parents=True)
    brief = result.copy()
    health = brief.pop("health")
    if public:
        ai = brief.pop("ai", None)
        if isinstance(ai, dict):
            brief["digest"] = ai
        brief["items"] = [
            dict(published_utc=i["published_utc"], references=i["references"])
            for i in brief["items"]
        ]
        health = [
            {k: v for k, v in h.items() if k not in ("error", "warning")}
            for h in health
        ]
    for name, data in [("health", health), ("brief", brief)]:
        (out / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8"
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", choices=discover() + ["all"], default="all")
    parser.add_argument("--scheduled", action="store_true")
    parser.add_argument(
        "--public",
        action="store_true",
        help="export validated digests, links and metadata without raw excerpts",
    )
    args = parser.parse_args()
    end = datetime.now(UTC).replace(microsecond=0)
    history = read_archive(ROOT / "output/site") if args.scheduled else {}
    failed = []
    healthy = False
    for name in discover() if args.channel == "all" else [args.channel]:
        try:
            result = channel(name, end, edit, history)
            print("Summary", (result["ai"] or {}).get("status", "empty"))
            publish(
                result,
                ROOT / "output" / ("public" if args.public else "local") / name,
                args.public,
            )
            print(name, len(result["items"]), "unique items")
            for h in result["health"]:
                print(h["source"], h["status"], h["recent"])
            if any(h["status"] == "ok" for h in result["health"]):
                healthy = True
            else:
                print("::warning::No healthy sources for", name)
        except Exception as exc:
            print(name, type(exc).__name__)
            failed.append(name)
    if not healthy:
        raise SystemExit("No healthy sources in this run")
    if failed:
        raise SystemExit("Failed channels: " + ", ".join(failed))


if __name__ == "__main__":
    main()
