"""Sisu Brief CLI."""

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

from core.collector import BEIJING, run
from core.editor import edit, rank, validate

ROOT = Path(__file__).resolve().parent
CHANNELS = ROOT / "channels"


def discover():
    return sorted(p.parent.name for p in CHANNELS.glob("*/config.yaml"))


def cutoff(now):
    local = now.astimezone(BEIJING)
    end = local.replace(hour=7, minute=0, second=0, microsecond=0)
    if end > local:
        end -= timedelta(days=1)
    return end.astimezone(UTC)


def channel(name, end, enrich=None):
    if name not in discover():
        raise ValueError("unknown channel")
    folder = CHANNELS / name
    config = yaml.safe_load((folder / "config.yaml").read_text(encoding="utf8"))
    sources = yaml.safe_load((folder / "sources.yaml").read_text(encoding="utf8"))
    if not sources or not all(url.startswith("https://") for url in sources.values()):
        raise ValueError("expected HTTPS feed URLs")
    prompt = (folder / "prompt.md").read_text(encoding="utf8")
    result = run(sources, end)
    result.update(channel=name, title=config["title"], languages=config["languages"])
    result["items"].sort(key=rank, reverse=True)
    if enrich and result["items"]:
        selected = result["items"][: config["limit"]]
        review = (
            ROOT / "reviews" / (end.astimezone(BEIJING).date().isoformat() + ".json")
        )
        corrections = (
            json.loads(review.read_text(encoding="utf8")) if review.exists() else {}
        )
        fixed = []
        pending = []
        for item in selected:
            record = corrections.get(item["references"][0]["url"])
            if record:
                checked = validate(
                    [dict(record, ids=[0])], [item], config["languages"]
                )[0]
                checked["revised"] = True
                fixed.append(checked)
            else:
                pending.append(item)
        digest = (
            enrich(pending, config, prompt)
            if pending
            else {"status": "ready", "stories": []}
        )
        if fixed:
            digest["stories"] = sorted(
                fixed + digest["stories"], key=lambda x: -x["score"]
            )
            if digest["status"] != "ready":
                digest["status"] = "partial"
        result["ai"] = digest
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
    now = datetime.now(UTC)
    end = cutoff(now) if args.scheduled else now
    failed = []
    for name in discover() if args.channel == "all" else [args.channel]:
        try:
            result = channel(name, end, edit)
            print("Summary", (result["ai"] or {}).get("status", "empty"))
            publish(
                result,
                ROOT / "output" / ("public" if args.public else "local") / name,
                args.public,
            )
            print(name, len(result["items"]), "unique items")
            for h in result["health"]:
                print(h["source"], h["status"], h["recent"])
            if not any(h["status"] == "ok" for h in result["health"]):
                failed.append(name)
        except Exception as exc:
            print(name, type(exc).__name__)
            failed.append(name)
    if failed:
        raise SystemExit("Failed channels: " + ", ".join(failed))


if __name__ == "__main__":
    main()
