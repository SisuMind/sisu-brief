"""Public aggregate counters only. Never copy excerpts, prompts or error strings."""

import json
import os
from pathlib import Path
from core.collector import VERSION


def ratio(n, d):
    return round(n / d, 4) if d else None


def quality(payload, dest, checked):
    reports = payload["reports"]
    feeds = [h for r in reports for h in r["health"]]
    results = {}
    for r in reports:
        raw = sum(h.get("recent", 0) for h in r["health"])
        unique = len(r["items"])
        generated = r.get("generation", {})
        tried = generated.get("attempted", 0)
        passed = generated.get("accepted", 0)
        covered = {
            ref["url"]
            for s in r.get("digest", {}).get("stories", [])
            for ref in s["references"]
        }
        results[r["channel"]] = dict(
            collected=raw,
            unique=unique,
            duplicate_rate=ratio(max(0, raw - unique), raw),
            link_only=sum(
                not any(ref["url"] in covered for ref in i["references"])
                for i in r["items"]
            ),
            attempted=tried,
            accepted=passed,
            pass_rate=ratio(passed, tried),
            first_pass_reasons=generated.get("reasons", {}),
            retried=generated.get("retried", 0),
        )
    healthy = sum(h["status"] == "ok" for h in feeds)
    info = payload.get("official", {})
    result = dict(
        version=VERSION,
        end_utc=reports[0]["end_utc"],
        channels=results,
        healthy=healthy,
        total=len(feeds),
        healthy_rate=ratio(healthy, len(feeds)),
        feeds={
            h["source"]: {
                k: h[k]
                for k in ("status", "invalid", "recent", "latest_utc", "retry_utc")
                if k in h
            }
            for h in feeds
        },
        online={
            k: None if v is None else len(v) if isinstance(v, list) else 1
            for k, v in info.items()
            if k != "directory"
        },
        event_checks={e["event"]: e["check"] for e in info.get("events", [])},
        checked_notices=checked,
        headlines=len(payload.get("headlines", [])),
        bls_retry_utc=next(
            (h.get("retry_utc") for h in feeds if h["source"] == "BLS"), None
        ),
    )
    (dest / "quality.json").write_text(json.dumps(result, ensure_ascii=False, indent=2))
    if os.getenv("BRIEF_QUALITY_SUMMARY") == "true" and (
        path := os.getenv("GITHUB_STEP_SUMMARY")
    ):
        with Path(path).open("a") as out:
            print(
                f"## Sisu Brief v{VERSION} · 新闻质量\n\n常规来源正常 {healthy}/{len(feeds)} · 核对公告 {checked} 条\n",
                file=out,
            )
            print(
                "|频道|采集|去重后|新摘要通过 / 尝试|仅链接|\n|---|---:|---:|---:|---:|",
                file=out,
            )
            for name, v in results.items():
                print(
                    f"|{name}|{v['collected']}|{v['unique']}|{v['accepted']} / {v['attempted']}|{v['link_only']}|",
                    file=out,
                )
            print(
                "\n[在线质量报告](https://sisumind.org/sisu-brief/quality.json)",
                file=out,
            )
    return result
