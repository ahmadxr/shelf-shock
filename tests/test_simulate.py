"""The simulation, on made-up exchange rates, and the marks its saved results must meet."""

import json

import made_up_data
import numpy as np
import pytest

from shelfshock import simulate


@pytest.fixture(scope="module")
def drivers():
    return made_up_data.drivers()


@pytest.fixture(scope="module")
def saved():
    return json.loads(simulate.SAVED.read_text(encoding="utf-8"))


def test_noise_has_the_size_and_link_asked_for():
    noise = simulate.noise(np.random.default_rng(1), 4000, 1.1 * simulate.level(2))
    crisis = simulate.level(2) == 2
    assert noise[:, ~crisis].std() == pytest.approx(1.1, rel=0.02)
    assert noise[:, crisis].std() == pytest.approx(2.2, rel=0.02)
    assert np.corrcoef(noise[:, 0], noise[:, 1])[0, 1] == pytest.approx(0.3, abs=0.05)


def test_effects_are_spread_in_full():
    assert simulate.FAST.sum() == pytest.approx(1)
    assert simulate.SLOW.sum() == pytest.approx(1)


def test_factor_is_rounded_up():
    found = simulate.round_up({"a": 2.91, "b": 3.0, "c": 2.999, "d": 3.001})
    assert found == {"a": 2.95, "b": 3.0, "c": 3.0, "d": 3.05}


def test_ranges_hold_the_truth_and_ties_have_no_clear_winner(drivers):
    result = simulate.run(drivers, runs=200, range_runs=1500)
    share = result["coverage"]["Crisis months 2 times as noisy"]
    assert all(0.93 <= v <= 0.99 for v in share.values())
    assert np.mean([v["street"] + v["official"] for v in simulate.equal(result)]) <= 0.05
    for case in result["verdicts"]:
        assert sum(case[name] for name in simulate.model.SENTENCES) == pytest.approx(1)
    assert "| Neither dollar matters | twice |" in simulate.report(result)


def test_missed_marks_are_reported(saved):
    assert simulate.problems(saved) == []
    worse = json.loads(json.dumps(saved))
    worse["factor, by block length"]["6"]["official"] = 3.4
    worse["coverage"]["Crisis months 2 times as noisy"]["street"] = 0.92
    worse["recovery"]["only the street dollar, months 0 to 6"]["street"] = 0.31
    simulate.equal(worse)[0]["street"] = 0.06
    assert len(simulate.problems(worse)) == 4


def test_saved_results_and_report_agree(saved):
    assert saved["problems"] == []
    assert (saved["runs"], saved["range runs"]) == (simulate.RUNS, simulate.RANGE_RUNS)
    assert simulate.REPORT.read_text(encoding="utf-8") == simulate.report(saved)


def test_a_changed_exchange_rate_changes_the_fingerprint(drivers):
    other = drivers.copy()
    assert simulate.fingerprint(other) == simulate.fingerprint(drivers)
    other.loc["2024-02", "street"] *= 1.001
    assert simulate.fingerprint(other) != simulate.fingerprint(drivers)
