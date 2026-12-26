"""The forecast, on made-up prices only."""

import made_up_data
import numpy as np
import pandas as pd
import pytest

from shelfshock import backtest, charts, forecast, simulate, sources
from shelfshock.forecast import CRASH, END, EXPERTS, HIGHEST, LOWEST, NOTHING, PAST_EXPERTS, REAL, SAME, STILL
from shelfshock.model import MONTHS

INFLATION = pd.Series(12.0, range(2000, 2027))
LAST, BANK = pd.Period("2026-08", "M"), pd.Period("2026-05", "M")
TABLE = pd.DataFrame(
    [("dollar", "Bank", "2026-12", 50.0), ("dollar", "A", "2027-12", 50.0), ("dollar", "B", "2027-06", 55.0),
     ("dollar", "B", "2029-06", 55.0), ("dollar", "C", "2028-12", 72.0), ("crash", "A", "2028-06", 20.0),
     ("crash", "A", "2029-06", 0.0), ("world food", "W", "2027-07", 130.0), ("world food", "W", "2028-07", 120.0),
     ("inflation", "A", "2027-06", 12.0), ("inflation", "A", "2028-06", 9.0)],
    columns=["what", "source", "month", "value"])
IMF = pd.DataFrame([(edition, year, 10.0 + year - 2018) for edition in ("2018-10", "2021-04") for year in range(2018, 2030)],
                   columns=["edition", "fiscal_year", "pounds_per_dollar"])


@pytest.fixture(scope="module")
def drivers():
    return made_up_data.drivers()


@pytest.fixture(scope="module")
def prices(drivers):
    noise = simulate.noise(np.random.default_rng(3), 1, np.full(len(MONTHS), 0.2))[0]
    return pd.Series(0.5 + simulate.signal(drivers, 0.2, 0.3, "corrected") + noise, MONTHS)


@pytest.fixture(scope="module")
def now(drivers, prices):
    cut = drivers[:LAST].copy()
    cut.loc[cut.index > BANK, "official"] = np.nan
    return forecast.known(cut, None, INFLATION, prices, TABLE, IMF)


def test_what_is_known_today(now, drivers):
    assert (now.last, now.bank) == (LAST, BANK)
    ratio = now.drivers["official"] / now.drivers["street_corrected"]
    assert ratio["2026-06":LAST].to_numpy() == pytest.approx(ratio[BANK])  # follows the street rate until there is a bank rate
    assert now.drivers.loc["2027-02", "ramadan"] == pytest.approx(21 / 28)  # expected from 8 February 2027
    assert now.drivers.loc["2028-05", "eid"] == pytest.approx(4 / 31)


def test_the_middle_of_the_experts(now):
    path = now.experts.rename(index=str)
    assert path.loc["2026-12"].tolist() == pytest.approx([50.0] * 4)
    assert path.loc["2027-12", [LOWEST, EXPERTS, HIGHEST]].tolist() == pytest.approx([50, 55, 60])  # C is halfway: 50 x 1.2
    assert path.loc["2028-12", [LOWEST, EXPERTS, HIGHEST]].tolist() == pytest.approx([55, 63.5, 72])  # A has dropped out
    assert path.loc["2027-06", CRASH] == path.loc["2027-06", EXPERTS]
    assert path.loc[["2028-06", "2028-12"], CRASH].to_numpy() == pytest.approx(path.loc["2027-06", EXPERTS] / 0.8)


def test_the_saved_forecasts_can_be_read():
    table = sources.reference("expert_forecasts")
    each = forecast.by_expert(table)
    assert len(each.columns) == 6 and each.loc[:"2027-12"].notna().all().all()
    assert table[["source", "made", "month", "value", "url", "note"]].notna().all().all()
    path = forecast.expected(table)
    assert (path[LOWEST] <= path[EXPERTS]).all() and (path[EXPERTS] <= path[HIGHEST]).all()
    assert (path[CRASH] >= path[EXPERTS] - 1e-9).all()


def test_the_paths_of_the_dollar(now):
    rates = {path: forecast.dollars(now, LAST, path) for path in (STILL, SAME, EXPERTS, CRASH)}
    street = {path: rate["street"] for path, rate in rates.items()}
    assert (street[STILL][LAST:] == street[STILL][LAST]).all()
    assert street[SAME][LAST + 24] == pytest.approx(street[SAME][LAST] * 1.12**2)
    for name in backtest.DOLLARS:
        assert rates[EXPERTS].loc[now.experts.index, name].to_numpy() == pytest.approx(now.experts[EXPERTS].to_numpy())
    assert (street[CRASH][:"2027-06"] == street[EXPERTS][:"2027-06"]).all()
    for rate in rates.values():
        assert rate[LAST:END].notna().all().all()
        assert rate["world"]["2027-07"] == pytest.approx(130) and rate["world"]["2028-07":].to_numpy() == pytest.approx(120)


def test_past_dollars(now):
    start = pd.Period("2021-09", "M")
    goals = backtest.imf_dollar(now.imf, start)
    assert [str(m) for m in goals.index[:2]] == ["2022-12", "2023-12"]  # December 2021 is too close
    assert goals.iloc[:2].tolist() == [15.0, 16.0]
    told = forecast.dollars(now, start, PAST_EXPERTS)
    assert told["official"]["2022-12"] == pytest.approx(15) and told["street"]["2023-12"] == pytest.approx(16)
    assert told["world"][start + 1 :].nunique() == 1
    real = forecast.dollars(now, start, REAL)
    for name in backtest.DOLLARS:
        assert real[name][: now.last].to_numpy() == pytest.approx(now.drivers[name][: now.last].to_numpy())


def test_periods_with_a_crash_are_left_out(now, prices):
    misses = pd.DataFrame(0.0, pd.period_range("2022-01", "2025-01", freq="M"), [6, 12])
    calm = forecast.without_crash(now, misses)
    street = now.drivers["street"]
    for start in misses.index:
        assert calm.loc[start, 12] == (street[start + 12] < 1.15 * street[start])
    assert calm[12].nunique() == 2
    # A jump in the first month that is gone again at the end does not count as a crash.
    misses = pd.DataFrame({1: [0.0, 5.0], 12: [1.0, 9.0]})
    calm = pd.DataFrame({1: [True, False], 12: [True, True]})
    assert forecast.ends(misses, calm, 1, 12) == pytest.approx((0, 3.7))  # misses of 1 and 4


def test_a_past_forecast_is_the_same_as_in_the_backtest(now, prices, drivers):
    start = backtest.STARTS[1]
    seen = backtest.given(drivers, start, "forecast", None, 12.0)
    expected = backtest.Window(seen, backtest.MODELS[backtest.OURS], start).path(prices.to_numpy())
    assert forecast.predict(now, prices, start, SAME).iloc[:12].to_numpy() == pytest.approx(expected)
    later = prices.where(prices.index <= start, 999.0)
    for path in (SAME, STILL, PAST_EXPERTS, REAL):
        assert forecast.predict(now, later, start, path).to_numpy() == pytest.approx(forecast.predict(now, prices, start, path).to_numpy())


def test_a_true_link_gives_the_right_rise(now, prices):
    found = forecast.forecast(now, prices)
    # Half of the dollar's rise plus 0.5 points a month.
    dollar = 100 * np.log(now.experts[EXPERTS]["2028-12"] / 50)
    assert found["rises"]["both years"][0] == pytest.approx(backtest.percent(0.5 * dollar + 12), abs=3)
    assert found["other"][STILL]["2028"] == pytest.approx(backtest.percent(6), abs=1.5)
    assert found["other"][EXPERTS]["both years"] == pytest.approx(found["rises"]["both years"][0])
    band = found["band"]
    assert (band["low"] <= band["middle"]).all() and (band["middle"] <= band["high"]).all()
    # The chart and the table say the same.
    for name, month in (("2027", "2027-12"), ("both years", "2028-12")):
        assert backtest.percent(band.loc[month, ["middle", "low", "high"]]) == pytest.approx(found["rises"][name])
    assert found["periods"][12] == len(pd.period_range(forecast.FIRST_TEST, LAST - 12, freq="M"))
    assert found["periods without a crash"][12] < found["periods"][12]


def test_the_record_of_past_forecasts(now, prices):
    table = forecast.trials(now, prices)
    first = now.imf.index[0]
    for ahead in forecast.AHEAD:
        rows = table[table["ahead"] == ahead]
        assert set(rows.groupby("dollar")["start"].count()) == {len(pd.period_range(first, min(BANK, LAST - ahead), freq="M"))}
    one = table[(table["dollar"] == PAST_EXPERTS) & (table["ahead"] == 12)].iloc[0]
    start, street = one["start"], now.drivers["street"]
    assert one["real"] == pytest.approx(backtest.percent(prices[start + 1 : start + 12].sum()))
    assert one["guess"] == pytest.approx(backtest.percent(forecast.predict(now, prices, start, PAST_EXPERTS)[start + 12]))
    assert one["off"] == pytest.approx(abs(one["real"] - one["guess"]))
    assert one["crash"] == (street[start + 12] >= 1.15 * street[start])

    past = forecast.record(table)
    nothing = table[(table["dollar"] == NOTHING) & (table["ahead"] == 12)]
    assert past[NOTHING]["all, 12 months"]["off"] == pytest.approx(nothing["real"].abs().mean())
    for rows in past.values():
        assert rows["calm, 12 months"]["tests"] + rows["crash, 12 months"]["tests"] == rows["all, 12 months"]["tests"]
        assert rows["all, 12 months"]["within 5"] <= rows["all, 12 months"]["within 15"] <= 1
    # With the real dollar known the made-up prices are easier to predict.
    assert past[REAL]["all, 12 months"]["off"] < past[STILL]["all, 12 months"]["off"]


def test_one_forecast_for_each_year(now, prices):
    table = forecast.trials(now, prices)
    years = forecast.by_year(now, table)
    assert [str(month) for month in years.index] == [f"{year}-08" for year in range(2020, 2027)]
    month, street = LAST - 12, now.drivers["street"]
    assert years.loc[month, "real"] == pytest.approx(backtest.percent(prices[month - 11 : month].sum()))
    guess = forecast.predict(now, prices, month - 12, PAST_EXPERTS)[month]
    assert years.loc[month, "guess"] == pytest.approx(backtest.percent(guess))
    assert years.loc[month, "dollar"] == pytest.approx(100 * (street[month] / street[month - 12] - 1))


def test_report_and_charts(now, prices, tmp_path, monkeypatch):
    found, table = forecast.forecast(now, prices), forecast.trials(now, prices)
    text = forecast.report(now, found, found, forecast.record(table), TABLE)
    assert "from 50 pounds now" in text and "nan" not in text
    monkeypatch.setattr(charts, "OUT", tmp_path)
    forecast.draw(now, prices, found, table)
    for name in ("6_forecast.png", "7_backtest.png"):
        assert (tmp_path / name).stat().st_size > 20000
