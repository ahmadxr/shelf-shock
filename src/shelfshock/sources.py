"""Read the saved source files into tidy tables. No corrections happen here."""

from __future__ import annotations

import json
import re

import pandas as pd

from shelfshock.paths import RAW, REFERENCE

TROY_OUNCE_GRAMS = 31.1035
PURITY_21K = 0.875


def reference(name: str) -> pd.DataFrame:
    return pd.read_csv(REFERENCE / f"{name}.csv")


def capmas(name: str) -> pd.DataFrame:
    """One CAPMAS table as rows of series, month, value, in the order received."""
    reply = json.loads((RAW / "capmas" / f"{name}.json").read_text(encoding="utf-8"))
    rows = []
    for series in reply["data"]:
        names = [t["name"] for t in series.get("filterTranslations") or [] if t["locale"] == "en"]
        for point in series["data"]:
            rows.append(
                {
                    "table": name,
                    "series": re.sub(r"\s+", " ", names[0] if names else series["name"]).strip(),
                    "month": pd.Period(year=point["year"], month=point["month"], freq="M"),
                    "value": point["value"],
                }
            )
    return pd.DataFrame(rows)


def wide(table: pd.DataFrame) -> pd.DataFrame:
    """Months down, series across. Refuses two different values for one month."""
    t = table.dropna(subset=["value"]).drop_duplicates(["series", "month", "value"])
    clash = t[t.duplicated(["series", "month"], keep=False)]
    if len(clash):
        raise ValueError(f"different values for the same month:\n{clash}")
    return t.pivot(index="month", columns="series", values="value").sort_index()


def imf(name: str) -> pd.Series:
    text = (RAW / "imf" / f"{name}.xml").read_text(encoding="utf-8")
    found = re.findall(r'<Obs TIME_PERIOD="(\d{4})-M(\d{2})" OBS_VALUE="([^"]+)"', text)
    index = pd.PeriodIndex([f"{y}-{m}" for y, m, _ in found], freq="M")
    return pd.Series([float(v) for *_, v in found], index=index, name=name).sort_index()


def worldbank_official_rate() -> pd.Series:
    path = RAW / "worldbank" / "official_rate_average.json"
    _, rows = json.loads(path.read_text(encoding="utf-8"))
    pairs = {
        pd.Period(r["date"].replace("M", "-"), "M"): r["value"]
        for r in rows
        if r["value"] is not None
    }
    return pd.Series(pairs, name="official").sort_index()


def yearly_inflation() -> pd.Series:
    """Egypt's consumer price inflation by calendar year, in percent. The index is the year."""
    _, rows = json.loads((RAW / "worldbank" / "inflation_yearly.json").read_text(encoding="utf-8"))
    values = {int(r["date"]): r["value"] for r in rows if r["value"] is not None}
    return pd.Series(values, name="inflation", dtype=float).sort_index()


def _commodity_sheet(sheet_name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The World Bank monthly file: header rows, and data rows indexed by month."""
    sheet = pd.read_excel(
        RAW / "worldbank" / "commodity_prices.xlsx", sheet_name=sheet_name, header=None
    )
    is_data = sheet[0].astype(str).str.fullmatch(r"\d{4}M\d{2}")
    data = sheet[is_data]
    data.index = pd.PeriodIndex(data[0].str.replace("M", "-"), freq="M")
    return sheet[: is_data.idxmax()], data.apply(pd.to_numeric, errors="coerce")


def world_price(column: str, sheet_name: str = "Monthly Prices") -> pd.Series:
    """One commodity from the World Bank monthly file, by its header text."""
    header, data = _commodity_sheet(sheet_name)
    position = header.columns[header.eq(column).any()][0]
    return data[position].rename(column)


def world_prices() -> list[tuple[str, pd.Period, float]]:
    """Every commodity in dollars, plus the food price index, as name, month, value."""
    header, data = _commodity_sheet("Monthly Prices")
    names = header.iloc[-2].dropna()  # the last header row holds the units
    rows = [(n, m, v) for position, n in names.items() for m, v in data[position].items()]
    food = world_price("Food **", "Monthly Indices")
    return rows + [("Food **", m, v) for m, v in food.items()]


def gold_egypt_daily() -> pd.Series:
    """Egyptian 21-karat price per gram: middle of the shop's buy and sell price."""
    prices = {}
    for path in sorted((RAW / "gramaty").glob("*.json")):
        for day in json.loads(path.read_text(encoding="utf-8"))["days"]:
            p = day["prices"]["21"]
            prices[pd.Timestamp(day["date"])] = (p["close"] + p["close_sell"]) / 2
    return pd.Series(prices, name="gold_21k_egp").sort_index()


def fao(name: str) -> pd.Series:
    points = json.loads((RAW / "fao" / f"{name}.json").read_text(encoding="utf-8"))["datapoints"]
    monthly = {
        pd.Period(p["date"][:7], "M"): p["price_value"]
        for p in points
        if p["periodicity"] == "monthly" and p["price_value"] is not None
    }
    return pd.Series(monthly, name=name).sort_index()
