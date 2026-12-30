"""Public, keyless time series. Never fill missing observations."""

from core.rights import permits
import csv
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from math import isfinite
from urllib.request import urlopen

ECB = "https://data-api.ecb.europa.eu/service/data/EXR/D.USD+CNY.EUR.SP00.A?lastNObservations=30&format=csvdata"
BLS = "https://api.bls.gov/publicAPI/v2/timeseries/data/CUUR0000SA0"


def series(name, url, pairs):
    points = sorted(
        (d, float(v))
        for d, v in pairs
        if v and v != "-" and isfinite(float(v)) and float(v) > 0
    )
    if len(points) < 2:
        raise ValueError("Insufficient observations")
    return dict(name=name, url=url, points=points[-30:])


def ecb(data):
    rows = list(csv.DictReader(io.StringIO(data)))
    return [
        series(
            "EUR/" + currency,
            ECB,
            [
                (r["TIME_PERIOD"], r["OBS_VALUE"])
                for r in rows
                if r["CURRENCY"] == currency and r["CURRENCY_DENOM"] == "EUR"
            ],
        )
        for currency in ["CNY", "USD"]
    ]


def bls(data):
    response = json.loads(data)["Results"]["series"][0]
    if response["seriesID"] != "CUUR0000SA0":
        raise ValueError("unexpected series")
    return [
        series(
            "US CPI-U · NSA",
            BLS,
            [
                (r["year"] + "-" + r["period"][1:], r["value"])
                for r in response["data"]
                if "M01" <= r["period"] <= "M12"
            ],
        )
    ]


def load(pair):
    url, parser = pair
    try:
        with urlopen(url, timeout=45) as r:
            return parser(r.read(1024 * 1024).decode("utf-8-sig"))
    except Exception as exc:
        print("::warning::Indicator unavailable", parser.__name__, type(exc).__name__)
        return []


def indicators():
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(
                load,
                [
                    (url, parser)
                    for url, parser in [(ECB, ecb), (BLS, bls)]
                    if permits(parser.__name__.upper() + " data", url, "indicator")
                ],
            )
        )
    return dict(
        fetched=datetime.now(UTC).isoformat(),
        series=[s for batch in results for s in batch],
    )
