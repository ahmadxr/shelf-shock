"""The SQL load, checked against the separate Python version of the same rules.

Needs the database in .env. Every test runs on made-up data, and again on the
downloaded files when they are there. Every change is rolled back.
"""

import os

import made_up_data
import pandas as pd
import psycopg
import pytest

from shelfshock import charts, cpi_chain, download, fx, items, load, sources
from shelfshock.paths import RAW


@pytest.fixture(scope="module", params=["made up", "real"])
def built(request, tmp_path_factory):
    if request.param == "real" and not (RAW / "capmas").exists():
        pytest.skip("no downloaded data")
    try:
        conn = load.connect()
    except (load.LoadRefused, psycopg.OperationalError) as why:
        if os.environ.get("CI"):  # GitHub must not pass by skipping
            raise
        pytest.skip(f"no database: {why}")
    with pytest.MonkeyPatch.context() as patch:
        if request.param == "made up":
            folder = tmp_path_factory.mktemp("made_up")
            made_up_data.write(folder)
            patch.setattr(sources, "RAW", folder / "raw")
            patch.setattr(download, "MANIFEST", folder / "manifest.csv")
        load.build(conn)
        yield conn
        conn.rollback()
        conn.close()


@pytest.fixture
def db(built):
    """The built database. Whatever a test changes is undone after it."""
    built.execute("savepoint before_test")
    yield built
    built.execute("rollback to savepoint before_test")


def table(db, query):
    rows = db.execute(query).fetchall()
    data = pd.DataFrame(rows, columns=["series", "month", "value"])
    data["month"] = pd.PeriodIndex(pd.to_datetime(data["month"]), freq="M")
    return data.pivot(index="month", columns="series", values="value").astype(float)


def same(sql, python):
    pd.testing.assert_frame_equal(
        sql, python[sql.columns], check_names=False, check_freq=False, rtol=1e-9
    )


def test_item_prices_match_python(db):
    same(table(db, "select item, month, price from marts.fct_price_monthly"), items.build())


def test_food_index_matches_python(db):
    same(table(db, "select food_group, month, level from marts.fct_cpi_monthly"), cpi_chain.food_index())


def test_exchange_rates_match_python(db):
    sql = table(
        db,
        "select 'official', month, official from marts.fct_fx_monthly "
        "union all select 'street', month, street from marts.fct_fx_monthly",
    )
    same(sql, pd.concat([fx.official_monthly(), fx.street_monthly()], axis=1).loc[: sql.index.max()])


def test_the_data_passes_every_check(db):
    assert load.run_checks(db) == (6, [])


BAD_DATA = {
    "conflicting_duplicates": "insert into raw.capmas select source_table, series, month, value + 1 "
    "from raw.capmas where series = 'Tomato' and month = '2020-05-01'",
    "zero_prices": "update marts.fct_price_monthly set price = 0 where item = 'tea' and month = '2020-05-01'",
    "gaps": "update marts.fct_price_monthly set price = null, status = 'not_published' "
    "where item = 'tea' and month = '2020-05-01'",
    "spikes": "update marts.fct_price_monthly set price = price * 1.3 "
    "where item = 'tea' and month = '2020-05-01'",
    "index_levels_and_rates": "update staging.cpi_rate set monthly = monthly + 1 "
    "where food_group = 'meat' and month = '2022-05-01'",
    "official_rates_disagree": "update raw.official_rate set egp_per_usd = egp_per_usd * 1.03 "
    "where source = 'IMF' and month = '2020-05-01'",
}


def test_two_index_bases_that_disagree_are_caught(db):
    """A month in both CPI tables would otherwise be settled silently by min()."""
    db.execute(
        "insert into raw.capmas select 'cpi_monthly_change_2010_base', series, month, value + 1 "
        "from raw.capmas where source_table = 'cpi_monthly_change_2018_19_base' "
        "and series = 'Meat' and month = '2020-05-01'"
    )
    _, problems = load.run_checks(db)
    assert ("conflicting_duplicates", "Meat", "2020-05") in {p[:3] for p in problems}


@pytest.mark.parametrize("check", BAD_DATA)
def test_each_check_catches_bad_data(db, check):
    db.execute(BAD_DATA[check])
    _, problems = load.run_checks(db)
    assert check in {p[0] for p in problems}


def test_exception_that_is_no_longer_needed_is_reported(db):
    db.execute("insert into reference.check_exceptions values ('gaps', 'tea', '2020-05', 'test')")
    _, problems = load.run_checks(db)
    assert [p[:3] for p in problems] == [("gaps", "tea", "2020-05")]


def test_every_chart_is_drawn(db, tmp_path, monkeypatch):
    monkeypatch.setattr(charts, "OUT", tmp_path)
    charts.draw(db)
    assert len(list(tmp_path.rglob("*.png"))) == 6


def test_refuses_a_database_with_another_name(monkeypatch):
    monkeypatch.setenv("PGDATABASE", "postgres")
    with pytest.raises(load.LoadRefused):
        load.connect()
