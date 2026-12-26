"""The monthly numbers that the charts, the model and the simulation read.

`drivers` holds exchange rates, world prices and the calendar, and no Egyptian
food price. The simulation reads only that, so it cannot peek at the answer.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import psycopg

from shelfshock import fx, gold_check, sources

NEW_WEIGHTS = pd.Period("2019-09", "M")  # CAPMAS moves to its 2018/19 base
VEGETABLE_WEIGHT = (0.24, 0.14)  # before and after, measured in calm months
EID_DAYS = 4


def table(conn: psycopg.Connection, query: str) -> pd.DataFrame:
    cur = conn.execute(query)
    return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def by_month(rows: pd.DataFrame) -> pd.DataFrame:
    """Rows of month, name, value turned into months down, names across."""
    month, name, value = rows.columns
    out = rows.pivot(index=month, columns=name, values=value).rename_axis(index=None, columns=None)
    out.index = pd.PeriodIndex(out.index.astype(str), freq="M")
    return out.sort_index()


def change(levels):
    """Monthly change as 100 x the change in the logarithm. A gap removes two changes."""
    return 100 * np.log(levels).diff()


# --- what may explain food prices ------------------------------------------


def _share_of_month(days: pd.DatetimeIndex, months: pd.PeriodIndex) -> pd.Series:
    count = pd.Series(1, days.to_period("M")).groupby(level=0).sum()
    return count.reindex(months, fill_value=0) / months.days_in_month


def calendar(months: pd.PeriodIndex) -> pd.DataFrame:
    """Share of each month's days in Ramadan, and in the four days of Eid al-Adha."""
    dates = sources.reference("ramadan")
    day = {event: pd.to_datetime(rows["date"]).tolist() for event, rows in dates.groupby("event")}
    ramadan, eid = pd.DatetimeIndex([]), pd.DatetimeIndex([])
    for start, end in zip(day["ramadan_starts"], day["eid_al_fitr"], strict=True):
        ramadan = ramadan.append(pd.date_range(start, end, inclusive="left"))
    for start in day["eid_al_adha"]:
        eid = eid.append(pd.date_range(start, periods=EID_DAYS))
    return pd.DataFrame({"ramadan": _share_of_month(ramadan, months), "eid": _share_of_month(eid, months)})


def diesel(months: pd.PeriodIndex) -> pd.Series:
    """Average diesel price of each month, from the dates of the price changes."""
    fuel = sources.reference("fuel")
    days = pd.date_range(months[0].start_time, months[-1].end_time.normalize())
    price = pd.Series(fuel["diesel_after"].to_numpy(), pd.to_datetime(fuel["date"]))
    daily = price.reindex(days, method="ffill").fillna(fuel["diesel_before"].iloc[0])
    return daily.groupby(days.to_period("M")).mean()


def press_gaps(conn: psycopg.Connection) -> pd.Series:
    """Average gap between gold and the press quotes, for each month that has a quote."""
    gold = table(conn, "select day, egp_per_gram_21k::float as egp from raw.gold_egypt").set_index("day")["egp"]
    gold.index = pd.to_datetime(gold.index)
    world = by_month(
        table(conn, "select month, commodity, price::float from marts.fct_world_price_monthly "
                    "where commodity = 'Gold'")
    )["Gold"]
    rate = fx.gold_implied_rate(gold, world.reindex(gold.index.to_period("M")).to_numpy())
    gap = gold_check.compare(rate, gold_check.press())["gap_pct"] / 100
    return gap.groupby(gap.index.to_period("M")).mean()


def drivers(conn: psycopg.Connection) -> pd.DataFrame:
    """Levels by month: both dollars, corrected street dollar, world food, diesel, calendar."""
    rates = table(conn, "select month, official::float, street::float from marts.fct_fx_monthly")
    out = rates.set_index("month").sort_index()
    out.index = pd.PeriodIndex(out.index.astype(str), freq="M", name=None)
    out["street_corrected"] = fx.corrected(out["street"], press_gaps(conn))
    out["world"] = by_month(
        table(conn, "select month, commodity, price::float from marts.fct_world_price_monthly "
                    "where commodity = 'Food'")
    )["Food"]
    out["diesel"] = diesel(out.index)
    return out.join(calendar(out.index))


# --- what has to be explained ----------------------------------------------


@dataclass(frozen=True)
class Group:
    """Monthly food price changes, and the world price that belongs to them."""

    outcome: pd.Series
    world: pd.Series | None  # an index; None when the group has no world price


def without_vegetables(total: pd.Series, vegetables: pd.Series, shift: float = 0.0) -> pd.Series:
    """Change of the food index with vegetables taken out. `shift` moves the weight."""
    before, after = VEGETABLE_WEIGHT
    weight = np.where(total.index < NEW_WEIGHTS, before, after) + shift
    return (total - weight * vegetables) / (1 - weight)


def index_changes(conn: psycopg.Connection) -> pd.DataFrame:
    rows = table(conn, "select month, food_group, level::float from marts.fct_cpi_monthly")
    return change(by_month(rows))


def item_group(prices: pd.DataFrame, world: pd.DataFrame, names: dict[str, str | None]) -> Group:
    """Average change of some items. `names` gives each item its world price or prices.

    A month counts only when more than half of the items have a change.
    """
    moves = change(prices[list(names)])
    outcome = moves.mean(axis=1).where(moves.notna().sum(axis=1) > len(names) / 2)
    own = [change(world[text.split(" + ")]).mean(axis=1) for text in names.values() if text]
    if not own:
        return Group(outcome, None)
    steps = pd.concat(own, axis=1).mean(axis=1)
    steps.iloc[0] = 0  # the first month is the base of the index
    return Group(outcome, np.exp(steps.cumsum() / 100))


def item_groups(conn: psycopg.Connection) -> dict[str, Group]:
    """The four item groups, and 'made from imports' without the cottonseed oil blend."""
    prices = by_month(table(conn, "select month, item, price::float from marts.fct_price_monthly"))
    world = by_month(table(conn, "select month, commodity, price::float from marts.fct_world_price_monthly"))
    items = table(conn, "select exposure, item, world_price from marts.dim_item order by item")
    out = {
        exposure: item_group(prices, world, dict(zip(rows["item"], rows["world_price"], strict=True)))
        for exposure, rows in items.groupby("exposure")
    }
    made = items[(items["exposure"] == "made_from_imports") & (items["item"] != "cottonseed_oil")]
    out["made_from_imports_no_cottonseed"] = item_group(
        prices, world, dict(zip(made["item"], made["world_price"], strict=True))
    )
    return out
