import unittest
import json
from datetime import datetime, UTC
from unittest.mock import patch
from core.official import works, notices, comparison, official
from build import content_id

NOW = datetime(2026, 12, 30, 8, tzinfo=UTC)


class OfficialTests(unittest.TestCase):
    def test_notices(self):
        raw = b'<a href="/news/a">Title A</a><div>22/12/2026</div><p>extra</p><a href="/news/b">Title B</a>Disruption notice 25/12/2026<p>extra</p>'
        self.assertEqual([n["title"] for n in notices(raw, NOW, "suomi")], ["Title A"])
        kela = "".join(
            f'<a href="/news/{slug}">{day}<h3>Same title</h3></a>'
            for slug, day in zip(
                "abcd", ["14/12/2026", "17/12/2026", "01/01/2027", "12/11/2026"]
            )
        )
        self.assertEqual(
            [n["date"] for n in notices(kela.encode(), NOW, "kela")],
            ["2026-12-17", "2026-12-14"],
        )

    def test_comparison(self):
        dims = dict(
            freq=["M"],
            s_adj=["SA"],
            age=["TOTAL"],
            unit=["PC_ACT"],
            sex=["T"],
            geo=["EU27_2020", "FI"],
            time=["2026-10", "2026-11"],
        )
        d = dict(
            source="ESTAT",
            id=list(dims),
            dimension={
                k: dict(category=dict(index={code: i for i, code in enumerate(v)}))
                for k, v in dims.items()
            },
            value={"0": 6, "2": 10, "3": 11},
        )
        self.assertEqual(
            comparison(json.dumps(d), NOW), dict(month="2026-10", fi=10, eu=6)
        )
        d["status"] = {"0": "p"}
        self.assertIsNone(comparison(json.dumps(d), NOW))

    def test_road(self):
        point = dict(municipality="Kuopio")
        a = dict(
            language="fi",
            location=dict(description="Kuopio road"),
            locationDetails=dict(roadAddressLocation=dict(primaryPoint=point)),
            timeAndDuration=dict(
                startTime="2026-12-30T07:00Z", endTime="2026-12-30T09:00Z"
            ),
        )
        d = dict(
            dataUpdatedTime=NOW.isoformat(),
            features=[
                dict(
                    properties=dict(
                        situationType="road work",
                        versionTime=NOW.isoformat(),
                        announcements=[a],
                    )
                )
            ],
        )
        self.assertEqual(len(works(json.dumps(d), NOW)), 1)
        self.assertFalse(works(json.dumps(d), NOW.replace(hour=9)))
        point["municipality"] = "Liperi"
        self.assertFalse(works(json.dumps(d), NOW))

    @patch("core.official.fetch", side_effect=OSError("unavailable"))
    def test_isolated(self, fetch):
        self.assertEqual(
            official(["finland"], NOW), {"kela": None, "suomi": None, "vero": None}
        )
        payload = dict(reports=[], official=dict(kela=None))
        old = content_id(payload)
        payload["accessed"] = "tomorrow"
        self.assertEqual(old, content_id(payload))
        payload["official"]["kela"] = ["change"]
        self.assertNotEqual(old, content_id(payload))
