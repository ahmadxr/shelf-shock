"""M0: is Egypt's data good enough? Prints each test with its pass mark.

Run:  uv run python -m shelfshock.m0
"""

from __future__ import annotations

import pandas as pd

from shelfshock import cpi_chain, items, sources

START, END = pd.Period("2014-01", "M"), pd.Period("2026-08", "M")
ANNUAL_MARK = 1.5  # points, 12-month change against the published annual rate
IMF_MARK = 1.0  # points, 12-month change against the IMF index
MAX_MISSING, MAX_RUN = 8, 2  # an item may miss 5% of 152 months, two in a row at most
MIN_ITEMS, MIN_PER_GROUP = 10, 2


def twelve_month(level: pd.DataFrame | pd.Series) -> pd.DataFrame | pd.Series:
    return 100 * (level / level.shift(12) - 1)


def longest_gap(series: pd.Series) -> int:
    missing = series.isna()
    return int(missing.groupby((~missing).cumsum()).sum().max())


def index_gaps(level: pd.DataFrame, annual: pd.DataFrame) -> pd.DataFrame:
    """Largest gap to the published annual rates.

    Starts December 2015: the 2014 levels are built from the 2015 annual rates,
    so earlier months would only be tested against themselves.
    """
    gap = (twelve_month(level) - annual).loc["2015-12":END].abs()
    return pd.DataFrame({"largest_gap": gap.max(), "month": gap.idxmax(), "months": gap.count()})


def level_gaps(level: pd.DataFrame) -> pd.DataFrame:
    """Rebuilt against published levels, in percent, January 2020 onwards."""
    return (100 * (level / cpi_chain.published_levels() - 1)).loc["2020-01":END]


def item_table(prices: pd.DataFrame) -> pd.DataFrame:
    window = prices.loc[START:END]
    exposure = sources.reference("item_map").set_index("item")["exposure"]
    table = pd.DataFrame(
        {
            "exposure": exposure,
            "missing": window.isna().sum(),
            "longest_gap": window.apply(longest_gap),
            "first": prices.apply(pd.Series.first_valid_index),
            "last": prices.apply(pd.Series.last_valid_index),
        }
    )
    table["passes"] = (
        (table["missing"] <= MAX_MISSING)
        & (table["longest_gap"] <= MAX_RUN)
        & (table["first"] <= START)
        & (table["last"] >= END)
    )
    return table.sort_values(["exposure", "missing"])


def verdict(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


def main() -> None:
    level = cpi_chain.food_index()
    _, annual = cpi_chain.corrected_rates()
    window = level.loc[START:END]

    print(f"1. Rebuilt food groups, {START} to {END}")
    missing = int(window.isna().sum().sum())
    print(f"   missing months: {missing}  {verdict(missing == 0 and len(window) == 152)}")
    gaps = index_gaps(level, annual)
    print(gaps.round(2).to_string())
    print(f"   mark {ANNUAL_MARK} points: {verdict((gaps['largest_gap'] <= ANNUAL_MARK).all())}")

    print("\n   Rebuilt against published levels since 2020 (percent)")
    levels = level_gaps(level)
    print(levels.abs().agg(["median", "max"]).round(2).to_string())

    print("\n2. Rebuilt national total against the IMF index (urban)")
    imf = sources.imf("food_index")
    gap = (twelve_month(level["total"]) - twelve_month(imf)).loc["2015-01":].dropna()
    inside = (gap.abs() <= IMF_MARK).mean()
    print(f"   months {len(gap)}, median gap {gap.abs().median():.2f}, largest {gap.abs().max():.2f}"
          f" in {gap.abs().idxmax()}, within {IMF_MARK}: {inside:.0%}  {verdict(inside == 1)}")

    print("\n3. Items")
    table = item_table(items.build())
    print(table.to_string())
    counts = table[table["passes"]].groupby("exposure").size()
    good = len(counts) == 4 and counts.min() >= MIN_PER_GROUP and table["passes"].sum() >= MIN_ITEMS
    print(f"   {table['passes'].sum()} of {len(table)} pass: {verdict(good)}")


if __name__ == "__main__":
    main()
