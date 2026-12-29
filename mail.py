import json
import os
from pathlib import Path

from core.subscriptions import deliver

if __name__ == "__main__":
    if os.getenv("MAIL_ENABLED") != "true":
        raise SystemExit("Mail disabled")
    reports = [
        json.loads(p.read_text())
        for p in sorted(Path("output/public").glob("*/brief.json"))
    ]
    try:
        deliver(reports, os.environ)
    except Exception as exc:
        raise SystemExit("Delivery failed: " + type(exc).__name__) from None
