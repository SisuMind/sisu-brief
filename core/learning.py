"""Read Finnish Learn's public word list without accessing anyone's progress."""

import csv
import re
from pathlib import Path


def lessons(reports, root=Path("finnish-learn")):
    words = {}
    source = root / "data/import/words.csv"
    license_path = root / "LICENSE"
    if source.exists() and license_path.exists():
        with source.open(encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                word = row["芬兰语词条"].strip().casefold()
                if word.isalpha() and len(word) > 2:
                    words[word] = (row["中文释义"], row["建议等级"])
    for report in reports:
        for story in report.get("digest", {}).get("stories", []):
            if "fi" not in story["text"]:
                continue
            tokens = re.findall(r"[^\W\d_]+", story["text"]["fi"]["summary"].casefold())
            story["words"] = [
                (w, *words[w]) for w in dict.fromkeys(tokens) if w in words
            ][:8]
    return license_path.read_text() if words else ""
