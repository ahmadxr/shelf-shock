"""Made-up source files, so the tests run without the real data.

`write` saves files in the same formats as the real sources and returns the true
numbers behind them. The files carry the same faults as CAPMAS's tables (those in
corrections.csv and check_exceptions.csv), so a test can ask whether the pipeline
gets back to the truth. None of these numbers describe Egypt.
"""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd

from shelfshock import download, sources

MONTHS = pd.period_range("2010-01", "2026-11", freq="M")
LAST_PRICE = pd.Period("2026-10", "M")
LAST_IMF = pd.Period("2026-06", "M")  # the World Bank fills the months after this
NEW_BASE = pd.Period("2019-09", "M")  # CAPMAS moves to its 2018/19 base
FIRST_LEVEL = pd.Period("2020-01", "M")
MOVED = pd.Period("2022-07", "M")  # oils move to a table of their own


@dataclass
class Truth:
    items: pd.DataFrame
    index: pd.DataFrame
    official: pd.Series
    street: pd.Series


def month(text: str) -> pd.Period:
    return pd.Period(text, "M")


def _walk(rng: np.random.Generator, names: list[str], months: pd.PeriodIndex, start: float) -> pd.DataFrame:
    steps = rng.normal(0.01, 0.01, (len(months), len(names)))
    return pd.DataFrame(start * np.exp(steps.cumsum(axis=0)), index=months, columns=names)


def _truth(rng: np.random.Generator) -> Truth:
    groups = list(sources.reference("cpi_groups")["group"])
    fixes = sources.reference("corrections")

    monthly = _walk(rng, groups, MONTHS, 100).pct_change() * 100
    for fix in fixes[fixes["action"] == "set_monthly"].itertuples():
        monthly.loc[month(fix.month), fix.series] = float(fix.value)
    index = (1 + monthly.fillna(0) / 100).cumprod()
    index = 110 * index / index.loc[FIRST_LEVEL]

    official = pd.Series(6.0, MONTHS)
    for start, rate in (("2016-03", 8.8), ("2016-11", 17.0), ("2022-03", 18.5), ("2022-10", 24.0),
                        ("2023-01", 31.0), ("2024-03", 49.0)):
        official[month(start):] = rate
    street = official.copy()
    street["2016-05":"2016-10"] *= 1.4
    street["2023-06":"2024-02"] *= 1.6

    names = list(sources.reference("item_map")["item"])
    items = _walk(rng, names, pd.period_range(MONTHS[0], LAST_PRICE, freq="M"), 10)
    return Truth(items, index, official, street)


def _published_items(truth: pd.DataFrame) -> pd.DataFrame:
    """The true prices with the known faults put in."""
    out = truth.copy()
    fixes = sources.reference("corrections").query("dataset == 'items'")
    for fix in fixes.itertuples():
        at = month(fix.month)
        if fix.action == "swap_with":
            other = month(fix.value)
            out.loc[at], out.loc[other] = truth.loc[other], truth.loc[at]
        elif fix.action == "repeated_month":
            out.loc[at] = out.loc[at - 1]
        elif fix.action == "set_missing":
            out.loc[at, fix.series] *= 1.15
    out.loc[month("2025-08"), "tea"] = truth.loc[month("2025-08"), "tea"]  # not everything repeated
    gaps = sources.reference("check_exceptions").query("check_name == 'gaps'")
    for gap in gaps.itertuples():
        out.loc[month(gap.month), gap.series] = 0  # CAPMAS writes a missing price as zero
    return out


def _capmas(path: Path, table: pd.DataFrame) -> None:
    """Save one table the way CAPMAS's service sends it."""
    series = [
        {
            "name": "اسم عربي",
            "filterTranslations": [{"locale": "en", "name": f" {name}  "}],
            "data": [
                {"year": m.year, "month": m.month, "value": None if pd.isna(v) else float(v)}
                for m, v in table[name].items()
            ],
        }
        for name in table
    ]
    path.write_text(json.dumps({"data": series}), encoding="utf-8")


def _write_items(folder: Path, published: pd.DataFrame) -> None:
    names = sources.reference("item_map").set_index("item")["capmas_series"]
    table = published.rename(columns=names)
    oils = list(names[["sunflower_oil", "corn_oil", "cottonseed_oil"]])
    rest = [name for name in table if name not in oils]
    others = [name for name in download.ITEM_TABLES.values() if name not in ("groceries_old", "oils")]
    parts = {name: table[rest[i :: len(others)]] for i, name in enumerate(others)}
    parts["groceries_old"] = table.loc[: MOVED + 2, oils]  # both tables hold the months of the move
    parts["oils"] = table.loc[MOVED:, oils]
    for name, part in parts.items():
        _capmas(folder / f"prices_{name}.json", part)


def _write_index(folder: Path, index: pd.DataFrame) -> None:
    names = sources.reference("cpi_groups").set_index("group")["capmas_series"]
    fixes = sources.reference("corrections").query("dataset == 'cpi'")
    monthly = 100 * (index / index.shift(1) - 1)
    annual = 100 * (index / index.shift(12) - 1)
    monthly.loc["2014-01":"2014-11"] = np.nan
    for fix in fixes.itertuples():
        at = month(fix.month)
        if fix.action == "swap_monthly_annual":
            held = monthly.loc[at].copy()
            monthly.loc[at], annual.loc[at] = annual.loc[at], held
        elif fix.action == "set_monthly":
            monthly.loc[at, fix.series] *= -1
        elif fix.action == "ignore_annual":
            annual.loc[at, fix.series] = 14.3
    for kind, table in (("monthly", monthly), ("annual", annual)):
        table = table.rename(columns=names)
        _capmas(folder / f"cpi_{kind}_change_2010_base.json", table.loc[: NEW_BASE - 1])
        _capmas(folder / f"cpi_{kind}_change_2018_19_base.json", table.loc[NEW_BASE:])

    # A misprinted level is listed twice: the jump, and the return a month later.
    level = index.loc[FIRST_LEVEL:].copy()
    listed = sources.reference("check_exceptions").query("check_name == 'index_levels_and_rates'")
    for group, months in listed.groupby("series")["month"]:
        for text in sorted(months)[::2]:
            level.loc[month(text), group] *= 1.05
    _capmas(folder / "cpi_level_2018_19_base.json", level.rename(columns=names))


def _write_dollars(raw: Path, truth: Truth) -> None:
    rows = "".join(
        f'<Obs TIME_PERIOD="{m.year}-M{m.month:02d}" OBS_VALUE="{v}"/>'
        for m, v in truth.official[:LAST_IMF].items()
    )
    (raw / "imf" / "official_rate_average.xml").write_text(f"<Data>{rows}</Data>", encoding="utf-8")

    bank = truth.official.copy()
    for text in sources.reference("check_exceptions").query("series == 'official'")["month"]:
        bank[month(text)] *= 1.05
    points = [{"date": f"{m.year}M{m.month:02d}", "value": v} for m, v in bank.items()]
    points[-1]["value"] = None
    (raw / "worldbank" / "official_rate_average.json").write_text(json.dumps([{}, points]), encoding="utf-8")


def _write_world_prices(raw: Path, rng: np.random.Generator) -> pd.Series:
    """The World Bank workbook. Returns its gold price."""
    listed = sources.reference("item_map")["world_price"].dropna().str.split(" + ", regex=False)
    names = ["Gold", *sorted(set(listed.explode()))]
    prices = _walk(rng, names, MONTHS, 1500)
    food = _walk(rng, ["Food **"], MONTHS, 100)
    book = openpyxl.Workbook()
    book.remove(book.active)
    for title, table in (("Monthly Prices", prices), ("Monthly Indices", food)):
        sheet = book.create_sheet(title)
        sheet.append(["Made-up numbers for tests"])
        sheet.append([None, *table.columns])
        sheet.append([None, *["(unit)"] * len(table.columns)])
        for m, row in table.iterrows():
            sheet.append([f"{m.year}M{m.month:02d}", *map(float, row)])
    book.save(raw / "worldbank" / "commodity_prices.xlsx")
    return prices["Gold"]


def _write_gold(folder: Path, street: pd.Series, world: pd.Series) -> None:
    local = street * world / sources.TROY_OUNCE_GRAMS * sources.PURITY_21K
    for m, price in local.items():
        days = [
            {"date": f"{m}-{day:02d}",
             "prices": {"21": {"close": price * move * 1.01, "close_sell": price * move * 0.99}}}
            for day, move in ((5, 0.98), (15, 1.0), (25, 1.02))
        ]
        (folder / f"{m}.json").write_text(json.dumps({"days": days}), encoding="utf-8")


def _write_fao(folder: Path, items: pd.DataFrame) -> None:
    by_series = sources.reference("item_map").dropna(subset=["fao_series"]).set_index("fao_series")["item"]
    for name in download.FAO_SERIES:
        prices = items[by_series.get(name, "chicken")]
        points = [{"date": f"{m}-01", "periodicity": "monthly", "price_value": v} for m, v in prices.items()]
        points.append({"date": "2025-01-15", "periodicity": "weekly", "price_value": 1.0})
        (folder / f"{name}.json").write_text(json.dumps({"datapoints": points}), encoding="utf-8")


def write(folder: Path) -> Truth:
    """Save a full set of files in folder/raw, with folder/manifest.csv."""
    rng = np.random.default_rng(7)
    raw = folder / "raw"
    for name in ("capmas", "imf", "worldbank", "gramaty", "fao"):
        (raw / name).mkdir(parents=True)
    truth = _truth(rng)
    _write_items(raw / "capmas", _published_items(truth.items))
    _write_index(raw / "capmas", truth.index)
    _write_dollars(raw, truth)
    _write_gold(raw / "gramaty", truth.street, _write_world_prices(raw, rng))
    _write_fao(raw / "fao", truth.items)

    with (folder / "manifest.csv").open("w", encoding="utf-8", newline="") as f:
        out = csv.writer(f)
        out.writerow(["path", "publisher", "url", "pulled_utc", "bytes", "sha256"])
        for path in sorted(p for p in raw.rglob("*") if p.is_file()):
            body = path.read_bytes()
            out.writerow([path.relative_to(raw).as_posix(), "made up", "none", "2026-01-01T00:00:00Z",
                          len(body), hashlib.sha256(body).hexdigest()])
    return truth


def drivers() -> pd.DataFrame:
    """Made-up exchange rates and world prices, with two crises and a street premium in each."""
    from shelfshock import study

    rng = np.random.default_rng(11)
    official = pd.Series(7.0, MONTHS)
    for start, rate in (("2016-03", 8.8), ("2016-11", 15.0), ("2016-12", 18.0), ("2017-06", 17.8),
                        ("2022-03", 18.4), ("2022-05", 19.0), ("2022-10", 20.5), ("2022-11", 24.4),
                        ("2023-01", 29.0), ("2023-02", 30.6), ("2024-03", 45.0), ("2024-04", 48.0)):
        official[month(start):] = rate
    premium = pd.Series(0.0, MONTHS)
    premium["2015-10":"2016-10"] = np.linspace(0.05, 0.6, 13)
    premium["2022-04":"2022-12"] = np.linspace(0.05, 0.3, 9)
    premium["2023-03":"2024-02"] = np.linspace(0.1, 1.0, 12)
    calm = lambda size: np.exp(rng.normal(0, size, len(MONTHS)).cumsum())  # noqa: E731
    official = official * calm(0.004)
    out = pd.DataFrame({"official": official, "street": official * (1 + premium)})
    out["street"] *= np.exp(rng.normal(0, 0.01, len(MONTHS)))
    out["street_corrected"] = out["street"]
    out.loc["2023-03":"2023-06", "street_corrected"] /= 1.1
    out["world"] = 100 * calm(0.03)
    out["diesel"] = study.diesel(MONTHS)
    return out.join(study.calendar(MONTHS))
