"""Pull every source file once and record where it came from.

Run:  uv run python -m shelfshock.download            (only missing or damaged files)
      uv run python -m shelfshock.download --refresh  (everything again)

Files are saved exactly as received in data/raw/, which git ignores. The
manifest (data/manifest.csv) is committed: it holds each file's address, date
and SHA-256, so anyone can tell whether they have the same data.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime

import requests
import truststore

from shelfshock.paths import MANIFEST, RAW

truststore.inject_into_ssl()  # use the computer's own certificate store

CAPMAS = "https://www.capmas.gov.eg:8080/api/Indicator/IndicatorFilter?SubSubjectId=13&IndicatorId={}"
FAO = "https://fpma.fao.org/giews/v4/global/price_module/api/v1"
IMF = "https://api.imf.org/external/sdmx/2.1/data"

# Food price index, national, by group.
CPI_TABLES = {
    2215: "level_2018_19_base",
    2326: "monthly_change_2018_19_base",
    2305: "annual_change_2018_19_base",
    1958: "monthly_change_2010_base",
    1806: "annual_change_2010_base",
}
# Average retail prices, urban.
ITEM_TABLES = {
    4695: "poultry_eggs",
    4696: "vegetables_fruit",
    4697: "groceries_old",
    4698: "dairy",
    4699: "grains_pulses",
    4701: "meat",
    7740: "oils",
}
# FAO copies of CAPMAS prices. FAO "chicken" is frozen whole chicken, not the farm
# chicken this project uses, so item_map.csv does not link to it.
FAO_SERIES = {
    "sugar": "08db7bb5-3790-4429-8072-608c9b07715c",
    "cottonseed_oil": "17177ca0-ebc5-42ee-8b6f-87add5d2b4f8",
    "rice_unpacked": "7f51ebf1-1842-44f0-b021-4202826df612",
    "chicken": "835ac6b2-93bb-4aed-b0d1-40aca692b73b",
    "flour": "9eea3d84-d1d2-42a1-a13c-2706feff1dbc",
    "potatoes": "adc06a33-3e54-4fae-af95-7d8c2d8417db",
    "tomatoes": "b259603c-1b4b-40d2-925d-5ca0057288df",
}
GOLD_FIRST, GOLD_LAST = (2010, 1), (2026, 11)


@dataclass(frozen=True)
class Source:
    path: str  # inside data/raw
    url: str
    publisher: str


def sources() -> list[Source]:
    out = [
        Source(f"capmas/cpi_{name}.json", CAPMAS.format(i), "CAPMAS")
        for i, name in CPI_TABLES.items()
    ]
    out += [
        Source(f"capmas/prices_{name}.json", CAPMAS.format(i), "CAPMAS")
        for i, name in ITEM_TABLES.items()
    ]
    out += [
        Source(f"fao/{name}.json", f"{FAO}/FpmaSeriePrice/{uuid}/", "FAO FPMA")
        for name, uuid in FAO_SERIES.items()
    ]
    (year, month), last = GOLD_FIRST, GOLD_LAST
    while (year, month) <= last:
        out.append(
            Source(
                f"gramaty/{year}-{month:02d}.json",
                f"https://api.gramaty.app/v1/archive/{year}/{month:02d}.json",
                "Gramaty",
            )
        )
        year, month = (year, month + 1) if month < 12 else (year + 1, 1)
    out += [
        Source(
            "imf/official_rate_average.xml",
            f"{IMF}/ER/EGY.XDC_USD.PA_RT.M?startPeriod=2010-01",
            "IMF",
        ),
        Source(
            "imf/food_index.xml",
            f"{IMF}/CPI/EGY.CPI.CP01.IX.M?startPeriod=2010-01",
            "IMF",
        ),
        Source(
            "worldbank/official_rate_average.json",
            "https://api.worldbank.org/v2/country/EGY/indicator/DPANUSLCU"
            "?source=15&date=2010M01:2026M12&format=json&per_page=300",
            "World Bank",
        ),
        Source(
            "worldbank/inflation_yearly.json",
            "https://api.worldbank.org/v2/country/EGY/indicator/FP.CPI.TOTL.ZG"
            "?date=2000:2026&format=json&per_page=100",
            "World Bank",
        ),
        Source(
            "worldbank/commodity_prices.xlsx",
            "https://thedocs.worldbank.org/en/doc/74e8be41ceb20fa0da750cda2f6b9e4e-0050012026"
            "/related/CMO-Historical-Data-Monthly.xlsx",
            "World Bank",
        ),
        Source(
            "wfp/food_prices_egy.csv",
            "https://data.humdata.org/dataset/230e991f-3438-4763-8044-e424b5a67bec"
            "/resource/561cea27-29af-40b8-bf3f-633c734cecb2/download/wfp_food_prices_egy.csv",
            "WFP via HDX",
        ),
    ]
    return out


def fetch(source: Source, tries: int = 3) -> bytes:
    for attempt in range(1, tries + 1):
        try:
            reply = requests.get(source.url, timeout=60)
            reply.raise_for_status()
            if not reply.content:
                raise ValueError("empty reply")
            if b"<html" in reply.content[:500].lower():
                raise ValueError(f"got a web page instead of data: {source.url}")
            return reply.content
        except (requests.RequestException, ValueError):
            if attempt == tries:
                raise
            time.sleep(2 * attempt)
    raise AssertionError("unreachable")


def read_manifest() -> dict[str, dict]:
    if not MANIFEST.exists():
        return {}
    with MANIFEST.open(encoding="utf-8", newline="") as f:
        return {row["path"]: row for row in csv.DictReader(f)}


def pull(refresh: bool = False) -> None:
    known = read_manifest()
    # Files left by an interrupted run do not match the manifest, so they are pulled again.
    bad = set(verify())

    def one(source: Source) -> dict:
        target = RAW / source.path
        if source.path in known and source.path not in bad and not refresh:
            return known[source.path]
        body = fetch(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
        return {
            "path": source.path,
            "publisher": source.publisher,
            "url": source.url,
            "pulled_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "bytes": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
        }

    todo = sources()
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(one, todo))
    with MANIFEST.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(rows)} files in {RAW}")
    changed = [r["path"] for r in rows if known.get(r["path"], r)["sha256"] != r["sha256"]]
    if changed:
        print(f"{len(changed)} changed at the source since the last manifest: {', '.join(changed)}")


def verify() -> list[str]:
    """Paths whose saved file is missing or differs from the manifest."""
    bad = []
    for path, row in read_manifest().items():
        target = RAW / path
        if not target.exists() or hashlib.sha256(target.read_bytes()).hexdigest() != row["sha256"]:
            bad.append(path)
    return bad


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="download everything again")
    pull(parser.parse_args().refresh)
