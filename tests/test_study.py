"""The shared monthly numbers: changes, calendar, corrected gold, item groups."""

import numpy as np
import pandas as pd
import pytest

from shelfshock import fx, sources, study

MONTHS = pd.period_range("2014-01", "2026-08", freq="M")


def test_ramadan_and_eid_dates_are_possible():
    dates = sources.reference("ramadan")
    day = {e: pd.to_datetime(rows["date"]).reset_index(drop=True) for e, rows in dates.groupby("event")}
    assert [len(d) for d in day.values()] == [15, 15, 15]  # 2014 to 2028
    # An Islamic month has 29 or 30 days, and Eid al-Adha is two months and nine days after Ramadan.
    assert set((day["eid_al_fitr"] - day["ramadan_starts"]).dt.days) <= {29, 30}
    assert (day["eid_al_adha"] - day["eid_al_fitr"]).dt.days.between(67, 70).all()
    assert day["ramadan_starts"].diff().dt.days.dropna().between(353, 356).all()
    assert dates["source"].str.startswith("https://").all()


def test_calendar_counts_days():
    shares = study.calendar(MONTHS)
    days = shares.mul(MONTHS.days_in_month, axis=0).groupby(MONTHS.year).sum().round(6)
    assert days["ramadan"].isin([29, 30]).all()
    assert (days["eid"] == 4).all()
    assert shares.loc[pd.Period("2024-03", "M"), "ramadan"] == pytest.approx(21 / 31)  # from 11 March
    assert shares.loc[pd.Period("2020-08", "M"), "eid"] == pytest.approx(3 / 31)  # Eid began on 31 July


def test_diesel_is_averaged_by_day():
    diesel = study.diesel(MONTHS)
    assert diesel[pd.Period("2014-01", "M")] == 1.10
    assert diesel[pd.Period("2014-07", "M")] == pytest.approx((4 * 1.10 + 27 * 1.80) / 31)
    assert diesel[pd.Period("2016-12", "M")] == 2.35


def test_corrected_gold():
    months = pd.period_range("2023-01", "2023-12", freq="M")
    street = pd.Series(40.0, months)
    gaps = pd.Series([0.20, 0.10, 0.25], pd.PeriodIndex(["2023-04", "2023-07", "2023-11"], freq="M"))
    gap = 40 / fx.corrected(street, gaps) - 1
    # April to July is three months: a straight line. July to November is four: left alone.
    expected = [0, 0, 0, 0.20, 0.2 - 0.1 / 3, 0.2 - 0.2 / 3, 0.10, 0, 0, 0, 0.25, 0]
    assert gap.to_numpy() == pytest.approx(expected)


def test_a_missing_price_removes_two_changes():
    prices = pd.Series([10.0, 11, np.nan, 12, 13])
    assert study.change(prices).isna().tolist() == [True, False, True, True, False]


def test_vegetables_are_taken_out_with_the_weight_of_their_time():
    months = pd.PeriodIndex(["2019-08", "2019-09"], freq="M")
    other, vegetables = pd.Series([1.0, 1.0], months), pd.Series([10.0, 10.0], months)
    weight = np.array([0.24, 0.14])
    total = weight * vegetables + (1 - weight) * other
    assert study.without_vegetables(total, vegetables).to_numpy() == pytest.approx([1, 1])
    assert study.without_vegetables(total, vegetables, 0.03).iloc[0] < 1


def test_item_group_needs_more_than_half_of_its_items():
    months = pd.period_range("2020-01", periods=4, freq="M")
    grow = pd.Series(np.exp([0.0, 0.1, 0.2, 0.3]), months)
    prices = pd.DataFrame({"a": grow, "b": grow, "c": grow**2, "d": grow**2})
    prices.loc[months[1], "d"] = np.nan  # no change in February or March: three of four are left
    world = pd.DataFrame({"wheat": grow, "maize": grow**3})
    names = {"a": "wheat", "b": "wheat + maize", "c": None, "d": None}
    group = study.item_group(prices, world, names)
    assert group.outcome.iloc[1:].to_numpy() == pytest.approx([40 / 3, 40 / 3, 15])
    assert study.change(group.world).iloc[1:].to_numpy() == pytest.approx([15, 15, 15])  # 10, and 10 with 30

    prices.loc[months[1], "c"] = np.nan  # now exactly half
    assert study.item_group(prices, world, names).outcome.isna().tolist() == [True, True, True, False]
    assert study.item_group(prices, world, {"a": None}).world is None
