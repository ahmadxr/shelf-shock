"""Rebuild CAPMAS's national food index from its published rates of change.

CAPMAS publishes group index levels only from January 2020. Before that it
publishes monthly and annual percentage changes, so levels are chained:

  monthly_rate   Dec 2014 onwards   level = last month x (1 + monthly change)
  annual_rate    Jan to Nov 2014    level = same month in 2015 / (1 + annual change)

Known errors in the published rates come from data/reference/corrections.csv.
"""

from __future__ import annotations

import pandas as pd

from shelfshock import sources

ANCHOR = pd.Period("2014-12", "M")
FIRST = pd.Period("2014-01", "M")
BASE = pd.Period("2020-01", "M")  # first published level; sets the index scale


def published_rates() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Monthly and annual percentage changes by group, exactly as published."""
    groups = sources.reference("cpi_groups").set_index("capmas_series")["group"]

    def both_bases(kind: str) -> pd.DataFrame:
        parts = [sources.capmas(f"cpi_{kind}_change_{base}_base") for base in ("2010", "2018_19")]
        # Joined before wide(), so a month that differs between the bases is refused.
        table = sources.wide(pd.concat(parts))
        return table[groups.index].rename(columns=groups).rename_axis(columns=None)

    return both_bases("monthly"), both_bases("annual")


def corrected_rates() -> tuple[pd.DataFrame, pd.DataFrame]:
    monthly, annual = published_rates()
    fixes = sources.reference("corrections").query("dataset == 'cpi'")
    for fix in fixes.itertuples():
        month = pd.Period(fix.month, "M")
        columns = list(monthly.columns) if fix.series == "*" else [fix.series]
        if fix.action == "swap_monthly_annual":
            held = monthly.loc[month, columns].copy()
            monthly.loc[month, columns] = annual.loc[month, columns]
            annual.loc[month, columns] = held
        elif fix.action == "set_monthly":
            monthly.loc[month, columns] = float(fix.value)
        elif fix.action == "ignore_annual":
            annual.loc[month, columns] = float("nan")
        else:
            raise ValueError(f"unknown action: {fix.action}")
    return monthly, annual


def chain(monthly: pd.DataFrame, annual: pd.DataFrame) -> pd.DataFrame:
    """Index levels, 1.0 in December 2014. A missing rate leaves a gap."""
    last = monthly.index.max()
    level = pd.DataFrame(index=pd.period_range(FIRST, last, freq="M"), columns=monthly.columns)
    level = level.astype(float)
    level.loc[ANCHOR] = 1.0
    for month in pd.period_range(ANCHOR + 1, last, freq="M"):
        if month in monthly.index:
            level.loc[month] = level.loc[month - 1] * (1 + monthly.loc[month] / 100)
    for month in pd.period_range(FIRST, ANCHOR - 1, freq="M"):
        level.loc[month] = level.loc[month + 12] / (1 + annual.loc[month + 12] / 100)
    return level


def published_levels() -> pd.DataFrame:
    groups = sources.reference("cpi_groups").set_index("capmas_series")["group"]
    table = sources.wide(sources.capmas("cpi_level_2018_19_base"))
    return table[groups.index].rename(columns=groups).rename_axis(columns=None)


def build() -> pd.DataFrame:
    """Rows of group, month, index level and the rule that produced it."""
    level = chain(*corrected_rates())
    level = level / level.loc[BASE] * published_levels().loc[BASE]
    tidy = level.rename_axis("month").reset_index().melt("month", var_name="group", value_name="level")
    tidy["rule"] = tidy["month"].map(lambda m: "annual_rate" if m < ANCHOR else "monthly_rate")
    return tidy


def food_index() -> pd.DataFrame:
    return build().pivot(index="month", columns="group", values="level").rename_axis(columns=None)
