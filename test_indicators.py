import json
import unittest

from core.indicators import bls, ecb, series


class Indicators(unittest.TestCase):
    def test_bls(self):
        data = [dict(year="2025", period="M" + str(m), value=m) for m in [13, 12, 11]]
        report = {"Results": {"series": [dict(seriesID="CUUR0000SA0", data=data)]}}
        self.assertEqual(
            bls(json.dumps(report))[0]["points"], [("2025-11", 11), ("2025-12", 12)]
        )

    def test_missing(self):
        with self.assertRaises(ValueError):
            series("x", "", [("a", "NaN"), ("b", "1")])

    def test_quotes(self):
        data = "CURRENCY,CURRENCY_DENOM,TIME_PERIOD,OBS_VALUE\n"
        for c, value in [("USD", 1), ("CNY", 7)]:
            data += "".join(f"{c},EUR,2026-01-0{i},{value}\n" for i in (1, 2))
        self.assertEqual(ecb(data)[0]["points"][-1][1], 7)
