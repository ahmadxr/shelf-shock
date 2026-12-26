"""The backtest, on made-up prices only."""

import json

import made_up_data
import numpy as np
import pandas as pd
import pytest

from shelfshock import backtest, charts, fx, model, simulate, sources
from shelfshock.backtest import AHEAD, MAIN, OURS, STARTS, Target, Window
from shelfshock.model import MONTHS, Version
from shelfshock.study import Group

FACTORS = {"1": 1.3, "3": 1.4, "6": 1.5, "12": 1.6}
START = STARTS[1]
INFLATION = pd.Series(range(2000, 2027), range(2000, 2027)) - 2000.0  # 1% in 2001, 2% in 2002, and so on


IMF = backtest.editions(pd.DataFrame(
    [(edition, year, first + year - 2024) for edition, first in (("2023-04", 34.0), ("2023-10", 40.0), ("2024-04", 50.0))
     for year in range(2023, 2028)], columns=["edition", "fiscal_year", "pounds_per_dollar"]))


@pytest.fixture(scope="module")
def drivers():
    return made_up_data.drivers()


def target(drivers, official, street, noise=0.2):
    rng = np.random.default_rng(3)
    moves = 0.5 + simulate.signal(drivers, official, street, "corrected") + simulate.noise(rng, 1, np.full(len(MONTHS), noise))[0]
    moves = pd.Series(moves, MONTHS)
    return Target(Group(moves, drivers["world"]), np.exp(moves.cumsum() / 100).to_frame())


def test_nothing_after_the_start_reaches_a_prediction(drivers):
    prices = target(drivers, 0.2, 0.3).group.outcome.to_numpy()
    later = np.asarray(MONTHS > START)
    changed = np.where(later, 999.0, prices)
    path = Window(drivers, Version(), START).path
    assert path(changed) == pytest.approx(path(prices))
    assert backtest.trend(changed, START) == pytest.approx(backtest.trend(prices, START))

    other = drivers.copy()
    names = ["official", "street", "street_corrected", "world", "diesel"]
    other.loc[other.index > START, names] *= 3
    gaps = pd.Series([0.1, 0.1], pd.PeriodIndex(["2023-06", "2023-09"], freq="M"))
    for version in backtest.MODELS.values():
        paths = [Window(backtest.given(d, START, "forecast", gaps, 12), version, START).path(prices) for d in (drivers, other)]
        assert paths[0] == pytest.approx(paths[1])


def test_the_forecast_raises_only_the_dollars_and_ignores_later_quotes(drivers):
    gaps = pd.Series([0.1, 0.1], pd.PeriodIndex(["2023-06", "2023-09"], freq="M"))
    full = drivers.assign(street_corrected=fx.corrected(drivers["street"], gaps))
    seen = backtest.given(full, START, "forecast", gaps, rise=12)
    july = pd.Period("2023-07", "M")
    assert full.loc[july, "street_corrected"] == pytest.approx(full.loc[july, "street"] / 1.1)
    assert seen.loc[july, "street_corrected"] == full.loc[july, "street"]  # the September quote is not known yet
    for name in ("street", "street_corrected"):
        steps = seen.loc[START:, name].pct_change().dropna()
        assert steps.to_numpy() == pytest.approx(1.12 ** (1 / 12) - 1)
    bank, street = seen["official"], seen["street_corrected"]  # the bank rate closes a gap that was there at the start
    gap = np.log(street / bank)
    assert gap[START] > 0.1
    assert gap["2023-09":"2023-10"].to_numpy() == pytest.approx(gap[START] * np.array([2, 1]) / 3)
    assert gap["2023-11":].to_numpy() == pytest.approx(0)
    assert bank["2024-08"] == pytest.approx(1.12 * street[START])
    for name in ("world", "diesel"):
        assert (seen.loc["2023-09":, name] == drivers.loc[START, name]).all()
    assert seen["ramadan"].equals(drivers["ramadan"])
    assert backtest.given(full, START, "scenario", gaps).equals(full)


def test_the_expert_dollar_uses_only_what_was_published(drivers):
    goal = backtest.imf_dollar(IMF, START)  # August 2023: the edition of April, and December 2023 is too close
    assert goal.rename(index=str).to_dict() == {"2024-12": 35.0, "2025-12": 36.0, "2026-12": 37.0}
    assert backtest.imf_dollar(IMF, STARTS[2]).iloc[0] == 41.0  # the edition of October
    changed = IMF.copy()
    changed.loc[changed.index > START] = 999.0
    assert backtest.imf_dollar(changed, START).equals(goal)
    gaps = pd.Series([0.1, 0.1], pd.PeriodIndex(["2023-06", "2023-09"], freq="M"))
    seen = backtest.given(drivers, START, "forecast", gaps, goal=goal)
    assert seen["street_corrected"][START] == drivers["street"][START]  # the September quote is not known yet
    for name in backtest.DOLLARS:
        steps = seen.loc[START:"2024-12", name].pct_change().dropna()
        assert steps.to_numpy() == pytest.approx(steps.iloc[0]) and seen[name]["2024-12"] == pytest.approx(35)
    assert (seen.loc["2023-09":, "world"] == drivers.loc[START, "world"]).all()
    assert seen[:"2023-07"].drop(columns="street_corrected").equals(drivers[:"2023-07"].drop(columns="street_corrected"))


def test_the_expected_rise_uses_only_years_that_are_over():
    assert backtest.expected_rise(INFLATION, STARTS[0]) == pytest.approx(np.mean(range(13, 23)))  # 2013 to 2022
    assert backtest.expected_rise(INFLATION, STARTS[3]) == pytest.approx(np.mean(range(14, 24)))  # 2014 to 2023
    changed = INFLATION.where(INFLATION.index < 2023, 999.0)
    assert backtest.expected_rise(changed, STARTS[2]) == backtest.expected_rise(INFLATION, STARTS[2])
    with pytest.raises(KeyError):
        backtest.expected_rise(INFLATION.drop(2020), START)


def test_reading_yearly_inflation(tmp_path, monkeypatch):
    (tmp_path / "worldbank").mkdir()
    rows = [{"date": "2025", "value": None}, {"date": "2024", "value": 28.3}, {"date": "2023", "value": 33.9}]
    (tmp_path / "worldbank" / "inflation_yearly.json").write_text(json.dumps([{}, rows]), encoding="utf-8")
    monkeypatch.setattr(sources, "RAW", tmp_path)
    assert sources.yearly_inflation().to_dict() == {2023: 33.9, 2024: 28.3}


def test_a_true_link_is_predicted_when_the_dollar_is_known(drivers):
    table = backtest.predictions(drivers, None, IMF, {MAIN: target(drivers, 0.1, 0.4)}, FACTORS)
    ours = table[(table["method"] == OURS) & (table["test"] == "scenario")]
    assert (ours["predicted"] - ours["real"]).abs().max() < 6  # the two flat blocks only come near the true timing
    summary = backtest.summarise(table)
    assert summary["answers"]["scenario"] == {"answer": "helped", "better at months": [3, 6, 12]}
    assert len(table) == len(STARTS) * AHEAD * 2 * (len(backtest.MODELS) + 2)
    still = summary["scores"].query("method == 'No change' and test == 'scenario' and ahead == 12").iloc[0]
    assert still["bias"] == pytest.approx(-still["error"])  # prices rose, so standing still was too low
    assert still["error"] == pytest.approx(ours[ours["ahead"] == 12]["real"].mean())


def test_the_real_change_and_the_trend():
    months = pd.period_range("2022-01", "2024-12", freq="M")
    flat = pd.Series(1.0, months)
    levels = pd.DataFrame({name: np.exp(flat.cumsum() / 100) for name in "abc"})
    levels.loc["2023-09", "a"] = np.nan
    levels.loc["2023-10", ["a", "b"]] = np.nan
    real = Target(Group(flat, None), levels).real(START)
    assert real[0] == pytest.approx(1) and np.isnan(real[1]) and real[11] == pytest.approx(12)
    assert backtest.trend(np.ones(len(MONTHS)), START) == pytest.approx(np.arange(1, 13))
    assert backtest.percent(100 * np.log(1.5)) == pytest.approx(50)


def test_the_pull_is_the_same_as_extra_months(drivers):
    prices = target(drivers, 0.4, 0.0, noise=1.0).group.outcome.to_numpy()
    use = np.asarray(MONTHS <= START)
    table = model.design(drivers, Version())[0]
    x, names = table[use], list(table)
    extra = np.zeros((2, len(names)))
    for row, block in enumerate(("0 to 2", "3 to 6")):
        pair = [f"official {block}", f"street {block}"]
        typical = 1 / np.sqrt((1 / x[pair].std(ddof=0) ** 2).sum())
        extra[row, [names.index(name) for name in pair]] = np.sqrt(20) * typical * np.array([1, -1])
    by_hand = np.linalg.lstsq(np.vstack([x, extra]), np.append(prices[use], [0, 0]), rcond=None)[0]
    window = Window(drivers, Version(pull=20), START)
    first = MONTHS.get_loc(START) + 1
    assert window.path(prices) == pytest.approx((table.to_numpy()[first : first + 12] @ by_hand).cumsum())

    gap = {pull: abs(model.Fit(drivers, Version(pull=pull), use).estimate(prices)[3]) for pull in (0, 20, 1e9)}
    assert gap[0] > gap[20] > gap[1e9] and gap[1e9] == pytest.approx(0, abs=1e-3)


def test_noise_adds_up():
    assert backtest.summed(0.0) == pytest.approx(np.arange(1, 13))
    made_up = simulate.noise(np.random.default_rng(1), 40000, np.ones(12))
    assert backtest.summed(simulate.LINK) == pytest.approx(made_up.cumsum(axis=1).var(axis=0), rel=0.03)


def test_the_rule():
    ours = np.array([2.0, 2.0, 2.0])
    others = {name: np.array([3.0, 3.0, 3.0]) for name in backtest.BASELINES}
    assert backtest.rule({OURS: ours, **others}) == "helped"
    others["No change"] = np.array([3.0, 1.0, 3.0])
    assert backtest.rule({OURS: ours, **others}) == "mixed"
    others["No dollar"] = np.array([2.0, 3.0, 1.0])  # as good counts against the model
    assert backtest.rule({OURS: ours, **others}) == "did not help"


def test_ranges_hold_what_they_promise(drivers):
    found = backtest.rehearse(drivers, runs=1500)
    factors = np.array(list(found["range factors"].values()))
    window = Window(drivers, Version(), START)
    prices = simulate.signal(drivers, 0.35, 0) + simulate.noise(
        np.random.default_rng(8), 3000, simulate.CALM_NOISE * simulate.level(2))
    at = np.array(backtest.HORIZONS) - 1
    first = MONTHS.get_loc(START) + 1
    miss = window.path(prices)[:, at] - prices[:, first : first + 12].cumsum(axis=1)[:, at]
    held = (np.abs(miss) <= factors * window.spread(prices)[:, at]).mean(axis=0)
    assert ((held > 0.72) & (held < 0.93)).all(), held


def test_report_and_chart(drivers, tmp_path, monkeypatch):
    items = target(drivers, 0.1, 0.4)
    short = items.levels.copy()
    short.loc["2024-06"] = np.nan
    table = backtest.predictions(drivers, None, IMF, {MAIN: items, "items: local": Target(items.group, short)}, FACTORS)
    summary = backtest.summarise(table)
    says = {"official 0.35, street 0.0": {"helped": 0.7, "did not help": 0.2},
            "official 0.0, street 0.0": {"helped": 0.05, "did not help": 0.6}}
    later = backtest.predictions(drivers, None, IMF, {MAIN: items}, FACTORS, backtest.LATER)
    assert list(later["start"].unique()) == list(backtest.LATER) and later["real"].notna().all()
    text = backtest.report(summary, table, {"range factors": FACTORS, "rule on made-up prices": says}, IMF, later)
    assert "The model helped" in text and "in 5% of runs when no dollar mattered" in text
    assert "items: local, 12 months: 3 of 4 start dates" in text
    assert "nan" not in text and "| August 2025 |" in text
    monkeypatch.setattr(charts, "OUT", tmp_path)
    backtest.draw(table)
    assert (tmp_path / "detail" / "backtest_by_month.png").stat().st_size > 20000
