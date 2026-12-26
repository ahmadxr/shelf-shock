"""Average urban retail prices for the 14 items, with known errors corrected."""

from __future__ import annotations

import pandas as pd

from shelfshock import sources
from shelfshock.download import ITEM_TABLES


def published() -> pd.DataFrame:
    """Months down, items across, as published. Zero means no price."""
    tables = pd.concat([sources.capmas(f"prices_{name}") for name in ITEM_TABLES.values()])
    prices = sources.wide(tables[tables["value"] != 0])
    names = sources.reference("item_map").set_index("capmas_series")["item"]
    prices = prices[names.index].rename(columns=names).rename_axis(columns=None)
    return prices.reindex(pd.period_range(prices.index.min(), prices.index.max(), freq="M"))


def correct(prices: pd.DataFrame, fixes: pd.DataFrame, fao: dict[str, pd.Series]) -> pd.DataFrame:
    """Apply the corrections list. Every rule reads the published values."""
    out = prices.copy()
    for fix in fixes.itertuples():
        month = pd.Period(fix.month, "M")
        columns = list(prices.columns) if fix.series == "*" else [fix.series]
        if fix.action == "swap_with":
            other = pd.Period(fix.value, "M")
            out.loc[month, columns] = prices.loc[other, columns]
            out.loc[other, columns] = prices.loc[month, columns]
        elif fix.action == "repeated_month":
            for item in columns:
                if prices.loc[month, item] == prices.loc[month - 1, item]:
                    copy = fao.get(item, pd.Series(dtype=float))
                    out.loc[month, item] = copy.get(month, float("nan"))
        elif fix.action == "set_missing":
            out.loc[month, columns] = float("nan")
        else:
            raise ValueError(f"unknown action: {fix.action}")
    return out


def build() -> pd.DataFrame:
    fixes = sources.reference("corrections").query("dataset == 'items'")
    names = sources.reference("item_map").dropna(subset=["fao_series"])
    fao = {row.item: sources.fao(row.fao_series) for row in names.itertuples()}
    return correct(published(), fixes, fao)
