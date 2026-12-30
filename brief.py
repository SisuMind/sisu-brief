"""Sisu Brief CLI."""

import argparse
import hashlib
import json
import os
import subprocess
from functools import cache
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from core.collector import run
from core.rights import RULES, feed_modes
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
        "quality-v4",
        item["title"],
        item.get("excerpt", ""),
        item["published_utc"],
        item["references"],
    ]
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def channel(name, end, enrich=None, history=None, retry=None):
    if name not in discover():
        raise ValueError("unknown channel")
    folder = CHANNELS / name
    config = yaml.safe_load((folder / "config.yaml").read_text(encoding="utf8"))
    sources = yaml.safe_load((folder / "sources.yaml").read_text(encoding="utf8"))
    if not sources or not all(url.startswith("https://") for url in sources.values()):
        raise ValueError("expected HTTPS feed URLs")
    prompt = (folder / "prompt.md").read_text(encoding="utf8")
    allowed = feed_modes(name, sources)
    if config.get("links_only"):
        allowed = []
    backoff = retry and "BLS" in sources and end < retry <= end + timedelta(days=1)
    result = run({k: v for k, v in sources.items() if not backoff or k != "BLS"}, end)
    if backoff:
        result["health"].append(
            dict(
                source="BLS",
                status="cooldown",
                retry_utc=retry.isoformat(),
                fallback=RULES["BLS"]["fallback"],
                recent=0,
                invalid=0,
            )
        )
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
        if not all(ref["source"] in allowed for ref in item["references"]):
            stories.pop(url, None)
            continue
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
        if digest["status"] != "disabled":
            stats = dict(
                attempted=len(batch),
                accepted=len(digest["stories"]),
                reasons=digest.get("reasons", {}),
            )
            result["generation"] = stats
            # One bounded, isolated rewrite per channel. Reuse every validator.
            if (
                enrich is edit
                and stats["reasons"]
                and "model or batch error" not in stats["reasons"]
            ):
                accepted = {key(s) for s in digest["stories"]}
                failed = next((i for i in batch if key(i) not in accepted), None)
                if failed:
                    rewrite = edit(
                        [failed],
                        config,
                        prompt
                        + "\n重新拟写更短的标题，摘要只补充原文明确的一点。不要照抄原句。若数字和比较期无法核对，所有语言均省略该组数字。",
                    )
                    stats["retried"] = 1
                    if rewrite["stories"]:
                        digest["stories"].extend(rewrite["stories"])
                        stats["accepted"] += 1
                        digest["status"] = (
                            "ready" if stats["accepted"] == len(batch) else "partial"
                        )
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
    retry = None
    state = ROOT / "output/site/quality.json"
    if args.scheduled and state.exists():
        try:
            retry = datetime.fromisoformat(
                json.loads(state.read_text())["bls_retry_utc"]
            ).astimezone(UTC)
        except (TypeError, ValueError, KeyError):
            pass
    failed = []
    healthy = False
    for name in discover() if args.channel == "all" else [args.channel]:
        try:
            result = channel(name, end, edit, history, retry)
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
