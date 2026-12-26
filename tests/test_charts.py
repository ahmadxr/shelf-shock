import pandas as pd
import pytest

from shelfshock import charts, cpi_chain, fx, items, sources
from shelfshock.paths import RAW


def month(text: str) -> pd.Period:
    return pd.Period(text, "M")


@pytest.fixture
def table():
    months = pd.period_range("2016-01", "2017-12", freq="M")
    return pd.DataFrame({"food": [float(100 + i) for i in range(len(months))]}, index=months)


def test_window_starts_from_the_month_before(table):
    part = charts.window(table, month("2016-05"), None)
    assert part["food"][-1] == 100
    assert part["food"][0] == pytest.approx(100 * 104 / 103)
    assert (part.index[0], part.index[-1]) == (-3, 12)


def test_window_stops_before_the_next_devaluation(table):
    part = charts.window(table, month("2016-05"), month("2016-11"))
    assert part.index[-1] == 5


def test_change_is_a_percentage(table):
    assert charts.change(table["food"], month("2016-01"), month("2016-11")) == pytest.approx(10)


def test_labels_are_moved_apart_and_keep_their_order():
    placed = charts.spread([113, 115, 180], 10)
    assert placed[1] - placed[0] >= 10 - 1e-3
    assert placed[2] == 180
    assert charts.spread([50, 10, 90], 10) == [50, 10, 90]


def test_a_refused_database_gives_a_message_and_not_a_crash(monkeypatch, capsys):
    monkeypatch.setenv("PGDATABASE", "postgres")
    assert charts.main() == 1
    assert "must start with 'shelfshock'" in capsys.readouterr().out


def test_signed_numbers():
    assert [charts.signed(v) for v in (41.4, -17.9, 0.13, -0.2)] == ["+41%", "−18%", "0%", "0%"]


def test_short_names_match_items_that_exist():
    known = {*sources.reference("item_map")["label"], *sources.reference("cpi_groups")["label"]}
    assert set(charts.SHORT) <= known


def test_events_are_in_order_and_match_their_dates():
    events = sources.reference("events")
    assert events["event"].is_monotonic_increasing
    assert (events["date"].str[:7] == events["event"]).all()


# The headlines are fixed text, so these tests fail if the data stops supporting them.
# They use the saved files, not the database the charts are drawn from.
needs_files = pytest.mark.skipif(not (RAW / "capmas").exists(), reason="no downloaded data")


@pytest.fixture(scope="module")
def real():
    table = cpi_chain.food_index().rename(columns={"total": "food"})
    return table.assign(official=fx.official_monthly(), street=fx.street_monthly())


@needs_files
def test_headline_1_food_rose_while_the_official_dollar_stood_still(real):
    move = {k: charts.change(real[k], *charts.FLAT) for k in ("official", "street", "food")}
    assert abs(move["official"]) < 0.5
    assert move["street"] > 50 and move["food"] > 30


@needs_files
def test_headline_2_food_rose_after_every_devaluation(real):
    assert all(part["food"].iloc[-1] > 100 for _, _, part in charts.windows(real))


@needs_files
def test_chart_3_meat_bread_and_dairy_nearly_tripled(real):
    start, end = charts.CRISIS
    now = real.loc[end] / real.loc[start]
    assert now[["meat", "bread", "dairy_eggs"]].between(2.7, 3).all()
    assert (now[["sugar", "oils", "vegetables"]] < 2).all()
    for month in charts.CRISIS:  # one bar stands for both dollars
        assert real["street"][month] == pytest.approx(real["official"][month], rel=0.02)


@needs_files
def test_headline_4_most_items_rose_then_fell():
    prices = items.build()
    before, float_month, after = (prices.loc[month(m)] for m in ("2023-02", "2024-02", "2025-02"))
    assert (float_month > before).all()
    assert (after < float_month).sum() >= 10


@needs_files
def test_verdict_findings(real):
    def move(key, start, end):
        return charts.change(real[key], month(start), month(end))

    assert move("official", "2022-02", "2025-02") > 200 > move("food", "2022-02", "2025-02")
    assert move("official", "2024-02", "2024-12") > 60 and abs(move("food", "2024-02", "2024-12")) < 3
    assert move("street", "2016-02", "2016-10") > 75 and move("food", "2016-02", "2016-10") < 20
    assert charts.steady_year(real) == pytest.approx(10, abs=1)
