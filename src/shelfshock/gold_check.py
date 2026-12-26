"""Compare the gold-implied street dollar with dated press quotes.

Run:  uv run python -m shelfshock.gold_check

Every quote in data/reference/press_quotes.csv was read on the page itself.
Quotes marked "main" name a specific day. The others (a vague date, or a
sentence repeated from an earlier article) are kept and reported separately.

The London daily gold price is read for the check and never saved, because its
terms are restricted. Published results use the World Bank's monthly price.
"""

from __future__ import annotations

import io

import pandas as pd
import requests

from shelfshock import fx, sources

LONDON_GOLD = (
    "https://raw.githubusercontent.com/unbalancedparentheses/forex-centuries"
    "/HEAD/data/sources/lbma/lbma_gold_daily.csv"
)
EPISODES = {"2013": ("2013", "2013"), "2016": ("2016", "2016"), "2022-24": ("2022", "2024")}
MARK, MIN_QUOTES = 5.0, 15


def london_gold() -> pd.Series:
    reply = requests.get(LONDON_GOLD, timeout=60)
    reply.raise_for_status()
    table = pd.read_csv(io.StringIO(reply.text), parse_dates=["date"], index_col="date")
    return table["gold_pm_usd"].dropna().sort_index()


def daily_street(local: pd.Series, world: pd.Series) -> pd.Series:
    """Uses the last London price on days London is closed."""
    return fx.gold_implied_rate(local, world.reindex(local.index, method="ffill", limit=5))


def press(use: str = "main") -> pd.Series:
    """One rate per day: middle of each quoted range, averaged across pages."""
    quotes = sources.reference("press_quotes")
    if use != "all":
        quotes = quotes[quotes["use"] == use]
    middle = (quotes["low"] + quotes["high"]) / 2
    return middle.groupby(pd.to_datetime(quotes["date"])).mean().rename("press")


def compare(rate: pd.Series, quotes: pd.Series) -> pd.DataFrame:
    table = pd.concat([rate.reindex(quotes.index).rename("gold"), quotes], axis=1).dropna()
    table["gap_pct"] = 100 * (table["gold"] / table["press"] - 1)
    return table


def summary(table: pd.DataFrame) -> pd.DataFrame:
    rows = {"all": table} | {k: table.loc[a:b] for k, (a, b) in EPISODES.items()}
    return pd.DataFrame(
        {
            name: {
                "days": len(t),
                "median_gap": t["gap_pct"].abs().median(),
                "average_signed": t["gap_pct"].mean(),
                "largest": t["gap_pct"].abs().max(),
                "within_5": (t["gap_pct"].abs() <= 5).mean(),
                "within_10": (t["gap_pct"].abs() <= 10).mean(),
            }
            for name, t in rows.items()
        }
    ).T


def main() -> None:
    street = daily_street(sources.gold_egypt_daily(), london_gold())
    table = compare(street, press())
    print(table.round(2).to_string())
    print("\nMain quotes\n", summary(table).round(2).to_string())
    print("\nAll quotes\n", summary(compare(street, press("all"))).round(2).to_string())
    official = fx.official_monthly()
    by_day = pd.Series(official.reindex(table.index.to_period("M")).to_numpy(), index=table.index)
    print("\nOfficial rate against the same quotes\n",
          summary(compare(by_day, press())).round(2).to_string())
    good = len(table) >= MIN_QUOTES and table["gap_pct"].abs().median() < MARK
    print(f"\n{len(table)} days, mark: median under {MARK}%  {'PASS' if good else 'FAIL'}")


if __name__ == "__main__":
    main()
