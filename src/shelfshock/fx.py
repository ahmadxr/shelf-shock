"""The two dollar rates: official, and the street rate implied by gold.

A gram of gold is worth the same dollars everywhere, so the pounds Egyptians
pay for it reveal the exchange rate they are really using.
"""

from __future__ import annotations

import pandas as pd

from shelfshock import sources
from shelfshock.sources import PURITY_21K, TROY_OUNCE_GRAMS


def gold_implied_rate(egp_per_gram_21k, usd_per_ounce):
    """Pounds per dollar implied by the local and world price of gold."""
    return egp_per_gram_21k / (usd_per_ounce / TROY_OUNCE_GRAMS * PURITY_21K)


def street_monthly() -> pd.Series:
    daily = sources.gold_egypt_daily()
    local = daily.groupby(daily.index.to_period("M")).mean()
    rate = gold_implied_rate(local, sources.world_price("Gold").reindex(local.index))
    return rate.rename("street")


def official_monthly() -> pd.Series:
    """IMF monthly average, filled with the World Bank where the IMF has none."""
    return sources.imf("official_rate_average").combine_first(
        sources.worldbank_official_rate()
    ).rename("official")


def corrected(street: pd.Series, gaps: pd.Series, reach: int = 3) -> pd.Series:
    """The gold rate divided by one plus its average gap to the press quotes.

    `gaps` has one value for each month with a quote. Months between two quoted
    months at most `reach` apart use a straight line. All others stay as they are.
    """
    known = gaps.reindex(street.index)
    line = known.interpolate()  # the months are evenly spaced
    months = pd.Series(range(len(street)), street.index, dtype=float)
    before, after = months.where(known.notna()).ffill(), months.where(known.notna()).bfill()
    return (street / (1 + line.where(after - before <= reach).fillna(0))).rename("street_corrected")
