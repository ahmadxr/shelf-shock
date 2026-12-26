"""The regression, its ranges and the verdict rule. Made-up prices only."""

import made_up_data
import numpy as np
import pandas as pd
import pytest

from shelfshock import model, simulate
from shelfshock.model import MONTHS, Fit, Version, between


@pytest.fixture(scope="module")
def drivers():
    return made_up_data.drivers()


@pytest.fixture(scope="module")
def prices(drivers):
    noise = simulate.noise(np.random.default_rng(1), 1, 1.1 * simulate.level(2))[0]
    return simulate.signal(drivers, 0.1, 0.25) + noise


def test_study_months():
    assert len(MONTHS) == 151
    assert between("2014-02", "2014-04").sum() == 3


def test_a_known_effect_is_found(drivers):
    fit = Fit(drivers)
    official, street, combined, difference, early = fit.estimate(simulate.signal(drivers, 0.35, 0))
    assert (official, street, combined) == pytest.approx((0.35, 0, 0.35), abs=0.03)
    # With the same coefficient in every month of a block, the answer is exact.
    even = np.array([0.08, 0.08, 0.08, 0.02, 0.02, 0.02, 0.02])
    exact = fit.estimate(simulate.signal(drivers, 0, 1, speeds=(even, even)))
    assert exact == pytest.approx([0, 0.32, 0.32, 0.32, 0.24], abs=1e-9)


@pytest.mark.parametrize("version", [
    Version(street="corrected"),
    Version(blocks=tuple((lag, lag) for lag in range(7))),
    Version(dollars=("street",), blocks=((0, 2), (3, 6), (7, 12))),
    Version(month_dummies=True, diesel=True),
    Version(leads=True, world=False),
])
def test_estimates_match_ordinary_least_squares(drivers, prices, version):
    table, effects = model.design(drivers, version)
    use = table.notna().all(axis=1).to_numpy()
    coefficients = np.linalg.lstsq(table[use].to_numpy(), prices[use], rcond=None)[0]
    fit = Fit(drivers, version)
    assert fit.estimate(prices) == pytest.approx(effects.to_numpy() @ coefficients)
    assert fit.effects[:1] == [version.dollars[0]]
    if len(version.dollars) == 2:
        assert tuple(fit.effects[:4]) == model.EFFECTS
        assert effects.loc["combined"].abs().sum() == 2 * 7


def test_leads_are_the_next_three_months(drivers):
    table, _ = model.design(drivers, Version(leads=True))
    logs = 100 * np.log(drivers["official"])
    at = pd.Period("2022-08", "M")
    assert table.loc[at, "official next 3 months"] == pytest.approx(logs[at + 3] - logs[at])
    assert table.loc[at, "official 0 to 2"] == pytest.approx(logs[at] - logs[at - 3])
    assert table.loc[at, "official 3 to 6"] == pytest.approx(logs[at - 3] - logs[at - 7])


def test_error_equals_drawing_block_signs_at_random(drivers, prices):
    fit = Fit(drivers)
    moved = fit.residuals(prices) / (1 - fit.leverage)
    rng = np.random.default_rng(2)
    drawn = []
    for _ in range(20000):
        block = (np.arange(len(MONTHS)) + rng.integers(6)) // 6
        drawn.append(fit.weights @ (moved * rng.choice([-1, 1], block.max() + 1)[block]))
    assert fit.error(prices) == pytest.approx(np.std(drawn, axis=0), rel=0.02)


def test_many_histories_at_once_give_the_same_answers(drivers, prices):
    fit = Fit(drivers)
    both = np.stack([prices, prices[::-1]])
    assert fit.estimate(both)[0] == pytest.approx(fit.estimate(prices))
    assert fit.error(both, 3)[1] == pytest.approx(fit.error(prices[::-1], 3))


def test_a_month_left_out_does_not_count_or_shift_the_blocks(drivers, prices):
    gap = between("2015-03", "2015-04")
    holed = np.where(gap, np.nan, prices)
    fit = Fit(drivers, use=~gap)
    assert fit.use.sum() == 149
    assert np.isfinite(fit.estimate(holed)).all() and np.isfinite(fit.error(holed)).all()
    # Months 0 to 5 are block 0. Month 15 follows the gap at 13 and 14 and stays in block 2.
    assert fit._blocks(0, 6)[13].argmax() == 2


def test_influence_is_the_change_from_leaving_a_month_out(drivers, prices):
    fit = Fit(drivers)
    out = between("2024-02", "2024-02")
    change = Fit(drivers, use=~out).estimate(prices) - fit.estimate(prices)
    assert fit.influence(prices).loc[pd.Period("2024-02", "M")].to_numpy() == pytest.approx(change)


def test_speed(drivers):
    fit = Fit(drivers)
    prices = simulate.signal(drivers, 0.1, 0.25) + simulate.noise(np.random.default_rng(1), 1, 0.3 * simulate.level(2))[0]
    share, low, high = fit.early_share(prices, seed=3)
    assert low < share < high
    assert low < 0.75 < high
    assert fit.early_share(prices, seed=3) == (share, low, high)


def test_terms_that_cannot_be_told_apart_are_refused(drivers):
    with pytest.raises(ValueError, match="cannot be told apart"):
        Fit(drivers.assign(street=drivers["official"]))


def test_measured_noise(drivers):
    fit = Fit(drivers)
    rows = simulate.noise(np.random.default_rng(4), 200, 1.1 * simulate.level(3))
    times, link = np.mean([model.noise(fit, row) for row in rows], axis=0)
    assert times == pytest.approx(3, abs=0.3)
    assert link == pytest.approx(0.3, abs=0.1)


# --- the verdict -------------------------------------------------------------

# Official, street, combined and difference: low and high ends.
RANGES = {
    "both": ([0.1, 0.1, 0.3, -0.2], [0.4, 0.4, 0.7, 0.2]),
    "street": ([-0.1, 0.2, 0.2, 0.1], [0.1, 0.5, 0.6, 0.6]),
    "official": ([0.2, -0.1, 0.2, -0.6], [0.5, 0.1, 0.6, -0.1]),
    "leans street": ([-0.1, 0.1, 0.2, -0.1], [0.3, 0.5, 0.6, 0.6]),
    "leans official": ([0.1, -0.1, 0.2, -0.6], [0.5, 0.3, 0.6, 0.1]),
    "neither": ([-0.2, -0.1, 0.1, -0.4], [0.3, 0.4, 0.5, 0.5]),
}


@pytest.mark.parametrize("name", RANGES)
def test_each_answer(name):
    low, high = map(np.array, RANGES[name])
    assert model.answer(low, high) == name


def test_an_effect_wholly_below_zero_is_not_above_zero():
    assert model.answer(np.array([-0.6, 0.1, -0.1, 0.3]), np.array([-0.2, 0.5, 0.2, 0.9])) == "street"
    assert model.answer(np.array([-0.6, -0.5, -0.9, -0.3]), np.array([-0.2, -0.1, -0.5, 0.3])) == "neither"


@pytest.mark.parametrize("raw, corrected, total_raw, total_corrected, expected", [
    ("street", "street", "neither", "neither", "street"),
    ("street", "leans street", "neither", "neither", "leans street"),
    ("leans official", "leans official", "neither", "street", "leans official"),  # total food is undecided
    ("street", "official", "street", "street", "undecided"),
    ("street", "both", "street", "street", "undecided"),
    ("street", "neither", "street", "street", "undecided"),
    ("both", "both", "official", "official", "both"),
    ("neither", "neither", "street", "street", "neither"),
    ("street", "street", "leans official", "official", "undecided"),
    ("leans street", "street", "street", "leans street", "leans street"),
])
def test_answers_are_joined(raw, corrected, total_raw, total_corrected, expected):
    found = model.verdict(*(np.array([a]) for a in (raw, corrected, total_raw, total_corrected)))
    assert found.tolist() == [expected]
    assert expected in model.SENTENCES


def test_fragile():
    official, street = np.array([0.31, 0.3]), np.array([0.1, 0.11])
    assert model.is_fragile("street", official, official)
    assert not model.is_fragile("street", official, street)  # only one version of the gold rate
    assert not model.is_fragile("street", street, official)
    assert not model.is_fragile("street", street, street)
    assert model.is_fragile("official", street, street)


def test_each_effect_has_its_own_width():
    factors = {"official": 3.0, "street": 2.7}
    assert model.widths(factors, ["street", "official", "street leads"]).tolist() == [2.7, 3.0, 3.0]


def test_price_rise():
    assert model.price_rise(49.5 / 30.9 - 1, 0.30) == pytest.approx(0.152, abs=0.0005)
