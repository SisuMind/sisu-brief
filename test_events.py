import json
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from core.events import reviewed, record, extract
from core.policy import track
from core.rights import RULES
from build import edition_index

NOW = datetime(2026, 12, 30, 7, tzinfo=UTC)


class Events(unittest.TestCase):
    def test_versions(self):
        old = None
        for day in range(11):
            row = dict(
                url="https://example.org/",
                dates=[["effective", f"2027-01-{day + 1:02}"]],
                stage="proposal" if day == 0 else "passed",
            )
            state = dict(token=str(day))
            record(row, state, old, NOW + timedelta(hours=day))
            old = state
        self.assertEqual(len(row["history"]), 8)
        self.assertEqual(row["history"][-1]["before"]["dates"][0][1], "2027-01-10")
        self.assertNotIn("https", json.dumps(state))
        self.assertIn(
            row["tracking"],
            edition_index(dict(reports=[], official=dict(kela=[row])))["events"],
        )

    def test_same_subject_and_disagreement(self):
        info = {}
        state = {}

        def get(url):
            if url == RULES["vero_card"]["url"]:
                return b"<main>Page last updated 11/18/2026 Your 2027 tax card is in effect from 1 January 2027.</main>"
            if url == RULES["kela_card"]["url"]:
                return b"<main>Published 29/12/2026 Tax cards for 2027 will be valid from 1 January 2027.</main>"
            raise TimeoutError

        reviewed(info, state, NOW, get)
        first, partial = info["events"]
        self.assertEqual(first["check"], "agree")
        self.assertEqual(partial["check"], "unavailable")
        self.assertNotIn("stamp", partial)
        reviewed(
            info,
            state,
            NOW,
            lambda url: get(url).replace(b"valid from 1", b"valid from 2"),
        )
        changed = info["events"][0]
        self.assertEqual(changed["check"], "conflict")
        self.assertEqual(changed["tracking"], first["tracking"])
        self.assertNotEqual(changed["stamp"], first["stamp"])
        self.assertEqual(len(changed["history"]), 1)
        reviewed(info, state, NOW, lambda url: b"<main>unavailable</main>")
        self.assertEqual(info["events"][0]["check"], "unavailable")
        self.assertNotIn("stamp", info["events"][0])
        reviewed(info, state, NOW, get)
        self.assertEqual(len(info["events"][0]["history"]), 2)
        reviewed(info, state, datetime(2028, 2, 2, tzinfo=UTC), get)
        self.assertEqual(info["events"], [])

    def test_ambiguous_evidence(self):
        fact = "Your 2027 tax card is in effect from "
        text = f"<main>Page last updated 11/18/2026 {fact}1 January 2027. {fact}2 January 2027.</main>"
        with self.assertRaises(ValueError):
            extract("vero_card", text.encode())

    def test_tax_title_revisions_without_page_fetch(self):
        with TemporaryDirectory() as tmp, patch("core.policy.fetch") as fetch:
            for i in [1, 2, 2]:
                row = dict(
                    url="https://www.vero.fi/en/example",
                    title=f"Rules will take effect on {i} January 2027",
                    source="vero",
                )
                track({"vero": [row]}, Path(tmp), NOW)
            fetch.assert_not_called()
            self.assertEqual(len(row["history"]), 1)
            self.assertEqual(
                row["history"][0]["after"]["dates"], [["effective", "2027-01-02"]]
            )
            self.assertNotIn("Rules", Path(tmp, "policy.json").read_text())
