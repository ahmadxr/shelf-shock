"""The scoring step. It only ever sees made-up prices here, also when real files are present."""

import os

import made_up_data
import numpy as np
import pandas as pd
import psycopg
import pytest

from shelfshock import download, load, model, score, simulate, sources, study
from shelfshock.model import MONTHS
from shelfshock.study import Group

SIMULATION = {
    "seed": 5,
    "factor, by block length": {
        length: dict(zip(model.EFFECTS, factors, strict=True))
        for length, factors in {"3": (2.8, 2.5, 2.6, 2.6), "6": (3.0, 2.7, 2.8, 2.9), "12": (3.5, 3.0, 3.1, 3.2)}.items()
    },
    "problems": [],
}


@pytest.fixture(scope="module")
def drivers():
    return made_up_data.drivers()


def made_up_groups(drivers, official, street, size=0.2):
    rng = np.random.default_rng(6)

    def prices(noise=size):
        return pd.Series(simulate.signal(drivers, official, street)
                         + simulate.noise(rng, 1, noise * simulate.level(2))[0], MONTHS)

    names = [score.MAIN, score.TOTAL, "meat", "items: imported", "items: made_from_imports",
             "items: government_influenced", "items: local", "items: made_from_imports_no_cottonseed"]
    groups = {name: Group(prices(), drivers["world"]) for name in names}
    groups["items: local"] = Group(prices().where(MONTHS != pd.Period("2024-05", "M")), None)
    weights = {name: Group(prices(), drivers["world"]) for name in ("vegetable weight -0.03", "vegetable weight +0.03")}
    return groups, weights


@pytest.mark.parametrize("official, street, verdict", [
    (0.0, 0.4, "Prices moved with the street dollar"),
    (0.4, 0.0, "Prices moved with the official dollar"),
    (0.3, 0.3, "Both matter"),
])
def test_quiet_prices_give_the_right_verdict(drivers, official, street, verdict):
    rows, summary = score.evaluate(drivers, *made_up_groups(drivers, official, street), SIMULATION)
    assert summary["verdict"] == verdict
    assert summary["fragile"] == summary["prices moved first"] == []
    assert not rows.duplicated(["outcome", "street_version", "check_name", "effect"]).any()

    main = rows.query("check_name == 'main' and street_version == 'raw'").set_index(["outcome", "effect"])
    combined = main.loc[(score.MAIN, "combined")]
    assert combined["estimate"] == pytest.approx(official + street, abs=0.05)
    assert combined["high"] - combined["estimate"] == pytest.approx(summary["factors"]["6"]["combined"] * combined["std_error"])
    assert main.loc[("items: local", "combined"), "months"] == 150
    assert main.loc[(score.MAIN, score.EARLY), "estimate"] == pytest.approx(0.7, abs=0.1)


def test_a_verdict_that_rests_on_one_crisis_is_fragile(drivers):
    groups, weights = made_up_groups(drivers, 0, 0)
    one_crisis = model.between(*model.PERIODS["without March to October 2024"])
    prices = simulate.signal(drivers, 0.15, 0.05) + simulate.signal(drivers, 0, 0.45) * one_crisis
    prices += simulate.noise(np.random.default_rng(6), 1, 0.2 * simulate.level(1))[0]
    groups[score.MAIN] = groups[score.TOTAL] = Group(pd.Series(prices, MONTHS), drivers["world"])
    _, summary = score.evaluate(drivers, groups, weights, SIMULATION)
    assert summary["verdict"] == "Leans towards the street dollar"
    assert "without March to October 2024" in summary["fragile"]
    assert "without November 2016 to June 2017" not in summary["fragile"]


def test_every_check_in_the_rules_is_run(drivers):
    rows, _ = score.evaluate(drivers, *made_up_groups(drivers, 0, 0.4), SIMULATION)
    main = rows[rows["outcome"] == score.MAIN]
    two_versions = {
        "main", *model.PERIODS, "seven monthly coefficients", "month dummies", "with the diesel price",
        "blocks of 3 months", "blocks of 12 months", "vegetable weight -0.03", "vegetable weight +0.03",
        "street dollar alone, 6 months", "street dollar alone, 9 months", "street dollar alone, 12 months",
        "do prices move first",
    }
    for street in ("raw", "corrected"):
        assert set(main[main["street_version"] == street]["check_name"]) == two_versions
    assert set(main[main["street_version"] == "none"]["check_name"]) == {
        f"official dollar alone, {months} months" for months in (6, 9, 12)
    }
    strategic = rows[rows["check_name"] == "without January to June 2024"]
    assert set(strategic["outcome"]) == {f"items: {name}" for name in score.STRATEGIC}
    assert (strategic["months"] == 145).all()
    longer = main[main["check_name"] == "blocks of 12 months"].iloc[0]  # the official effect
    assert longer["high"] - longer["estimate"] == pytest.approx(3.5 * longer["std_error"])


def test_speed_is_hidden_when_the_combined_effect_may_be_zero(drivers):
    rows, summary = score.evaluate(drivers, *made_up_groups(drivers, 0, 0, size=1.1), SIMULATION)
    hidden = rows[(rows["effect"] == score.EARLY) & (rows["outcome"] == score.MAIN)]
    assert hidden[["estimate", "low", "high"]].isna().all(axis=None)
    assert summary["verdict"] == "The data cannot separate them"


def test_large_effects_are_reviewed(drivers):
    _, summary = score.evaluate(drivers, *made_up_groups(drivers, 0, 0.9), SIMULATION)
    found = summary["review, change if the month is left out"]
    assert len(found[f"{score.MAIN}, raw gold, street"]) == 3


def test_noisier_crises_widen_the_ranges(drivers, monkeypatch):
    asked = []

    def widening(drivers, times, link, length):
        asked.append((times, length))
        return SIMULATION["factor, by block length"][str(length)] | {3: {"official": 2.0}, 6: {"street": 3.42}, 12: {}}[length]

    monkeypatch.setattr(simulate, "widening", widening)
    groups, _ = made_up_groups(drivers, 0, 0.4)
    quiet = score.Scorer(drivers, SIMULATION)
    quiet.widen_if_noisy(groups[score.MAIN])
    assert asked == [] and quiet.factors[6]["official"] == 3.0

    noise = simulate.noise(np.random.default_rng(8), 1, simulate.level(7))[0]
    loud = score.Scorer(drivers, SIMULATION)
    times, _ = loud.widen_if_noisy(Group(pd.Series(noise, MONTHS), drivers["world"]))
    assert times > 4
    before = {int(k): v for k, v in SIMULATION["factor, by block length"].items()}
    assert loud.factors == before | {6: before[6] | {"street": 3.45}}  # up where needed, never down


def test_an_untested_simulation_is_refused(drivers):
    good = SIMULATION | {"drivers": simulate.fingerprint(drivers)}
    score.check_simulation(good, drivers)
    with pytest.raises(score.ScoreRefused, match="exchange rates changed"):
        score.check_simulation(good | {"drivers": "other"}, drivers)
    with pytest.raises(score.ScoreRefused, match="missed a mark"):
        score.check_simulation(good | {"problems": ["too many winners"]}, drivers)


def test_code_that_is_not_committed_is_refused(monkeypatch):
    class Reply:
        stdout = " M src/shelfshock/model.py\n"

    monkeypatch.setattr(score.subprocess, "run", lambda *a, **k: Reply)
    with pytest.raises(score.ScoreRefused, match="not committed"):
        score.code_version()


@pytest.fixture(scope="module")
def db(tmp_path_factory):
    """The whole pipeline on made-up files. Everything is rolled back."""
    try:
        conn = load.connect()
    except (load.LoadRefused, psycopg.OperationalError) as why:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"no database: {why}")
    with pytest.MonkeyPatch.context() as patch:
        folder = tmp_path_factory.mktemp("made_up")
        made_up_data.write(folder)
        patch.setattr(sources, "RAW", folder / "raw")
        patch.setattr(download, "MANIFEST", folder / "manifest.csv")
        load.build(conn)
        yield conn
        conn.rollback()
        conn.close()


def test_outcomes_from_the_database(db):
    groups, weights = score.outcomes(db)
    assert len(groups) == 2 + 6 + 4 + 2
    assert groups["items: local"].world is None
    assert all(g.outcome.reindex(MONTHS).notna().sum() > 140 for g in groups.values())
    index = study.index_changes(db)
    month = pd.Period("2020-05", "M")
    core = groups[score.MAIN].outcome[month]
    assert 0.14 * index.loc[month, "vegetables"] + 0.86 * core == pytest.approx(index.loc[month, "total"])
    assert set(weights) == {"vegetable weight -0.03", "vegetable weight +0.03"}


def test_corrected_gold_uses_only_months_with_quotes_nearby(db):
    drivers = study.drivers(db)
    changed = drivers.index[(drivers["street"] / drivers["street_corrected"] - 1).abs() > 1e-9]
    assert pd.Period("2022-12", "M") in changed  # a quote falls on a day that has a made-up gold price
    assert pd.Period("2020-05", "M") not in changed


def test_results_are_saved_and_survive_a_rebuild(db):
    drivers = made_up_data.drivers()
    rows, summary = score.evaluate(drivers, *made_up_groups(drivers, 0, 0.4), SIMULATION)
    run_id = score.save(db, rows, summary, "abc", 5)
    assert score.save(db, rows, summary, "abc", 5) == run_id  # the same run replaces itself
    assert score.save(db, rows, summary, "abd", 5) != run_id  # other code is another run

    load.build(db)
    count, hidden = db.execute(
        "select count(*), count(*) filter (where estimate is null) from results.fct_model_result where run_id = %s",
        [run_id],
    ).fetchone()
    assert (count, hidden) == (len(rows), int(rows["estimate"].isna().sum()))
    assert db.execute("select verdict from results.model_run where run_id = %s",
                      [run_id]).fetchone() == ("Prices moved with the street dollar",)
    assert db.execute(
        "select bool_and(abs(high - estimate - widening_factor * std_error) < 1e-9) from results.fct_model_result "
        "where run_id = %s and std_error is not null", [run_id]).fetchone() == (True,)
