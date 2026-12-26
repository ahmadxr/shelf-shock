"""The what-if tool: its rules, the Excel file and the Power BI files, on made-up results only."""

import json
import os
import re

import openpyxl
import pandas as pd
import psycopg
import pytest

from shelfshock import charts, export, load, powerbi
from shelfshock.export import BOTH, EARLY, FOODS, MAIN, START

OFFICIAL = export.DOLLARS["official"]
FIRST = FOODS[MAIN]
NOTES = export.limits(4, 18)


def results() -> pd.DataFrame:
    """Every food moves with both dollars. With the official dollar alone, one gold version has a range below zero."""
    numbers = {
        "raw": {"combined": (0.5, 0.2, 0.8), "street": (0.4, 0.1, 0.7), "official": (0.2, 0.1, 0.3), EARLY: (0.8, 0.5, 1.0)},
        "corrected": {"combined": (0.7, 0.3, 1.1), "street": (0.6, 0.2, 1.0), "official": (0.1, -0.1, 0.3), EARLY: (0.6, 0.3, 0.9)},
    }
    return pd.DataFrame(
        [(food, gold, effect, *values) for food in FOODS for gold, effects in numbers.items() for effect, values in effects.items()],
        columns=["outcome", "street_version", "effect", "estimate", "low", "high"])


@pytest.fixture(scope="module")
def table():
    return export.effects(results())


@pytest.fixture(scope="module")
def book(table, tmp_path_factory):
    path = tmp_path_factory.mktemp("excel") / "what_if.xlsx"
    export.excel(path, table, export.by_month(results()), 53.9, NOTES)
    return {shown: openpyxl.load_workbook(path, data_only=shown) for shown in (True, False)}


@pytest.fixture(scope="module")
def report(table, tmp_path_factory):
    folder = tmp_path_factory.mktemp("powerbi")
    index = pd.period_range("2023-01", "2024-12", freq="M")
    months = pd.DataFrame({name: range(90, 114) for name in powerbi.LINES}, index)
    words = {"main": FIRST, "both": BOTH, "start": START, "small": export.SMALL, "totals": [FIRST, FOODS[export.TOTAL]], "now": 53.9, "frozen": charts.FLAT, "floated": charts.FLOAT}
    for _ in range(2):  # the second time it replaces its own files
        powerbi.write(folder, table, months, export.RISES, NOTES, **words)
    return folder


def test_an_effect_is_reliable_only_if_both_gold_versions_agree(table):
    rows = table[table["food"] == FIRST].set_index("dollar")
    assert rows.loc[BOTH, ["effect", "low", "high"]].tolist() == pytest.approx([0.6, 0.2, 1.1])
    assert rows["reliable"].to_dict() == {BOTH: True, export.DOLLARS["street"]: True, OFFICIAL: False}


def test_the_formula(table):
    rows = export.what_if(table, 1.0).query("food == @FIRST").set_index("dollar")
    assert rows.loc[BOTH, ["rise", "low", "high"]].tolist() == pytest.approx([2**0.6 - 1, 2**0.2 - 1, 2**1.1 - 1])
    assert rows.loc[OFFICIAL, ["rise", "low", "high"]].isna().all()


def test_the_path_ends_at_the_full_effect(table):
    path = export.by_month(results()).loc[FIRST]
    assert path[6] == pytest.approx(0.6)
    assert path[2] == pytest.approx((0.5 * 0.8 + 0.7 * 0.6) / 2)
    assert path[0] == pytest.approx(path[2] / 3)
    assert path.is_monotonic_increasing


def test_excel_is_saved_with_the_right_answers(book, table):
    sheet, answers = book[True]["What if"], export.what_if(table, START).query("dollar == @BOTH").set_index("food")
    assert (sheet["C5"].value, sheet["C6"].value, sheet["C7"].value) == (START, BOTH, 54)
    for row, food in enumerate(FOODS.values(), 13):
        assert sheet[f"B{row}"].value == food
        assert [sheet[f"{c}{row}"].value for c in "CDE"] == pytest.approx(answers.loc[food, ["rise", "low", "high"]].tolist())
    assert sheet["B9"].value == "A dollar would cost 65 pounds. Food that costs 100 pounds now would cost about 112."
    last = book[True]["Month by month"]["I6"].value
    assert last == pytest.approx(answers.loc[FIRST, "rise"])


def test_excel_calculates_from_the_yellow_cells(book):
    sheet = book[False]["What if"]
    for row in range(13, 13 + len(FOODS)):
        assert re.match(r"=IF\(SUMIFS\(.*\)>0,\(1\+\$C\$5\)\^SUMIFS\(.*\$C\$6\)-1,\"Not reliable\"\)$", sheet[f"C{row}"].value)
    assert sheet.protection.sheet
    assert [cell for cell in ("C5", "C6", "C7", "C13") if not sheet[cell].protection.locked] == ["C5", "C6", "C7"]
    assert {str(rule.sqref) for rule in sheet.data_validations.dataValidation} == {"C5", "C6", "C7"}


def test_the_power_bi_files_fit_together(report):
    pages = report / "shelf_shock.Report" / "definition" / "pages"
    order = json.loads((pages / "pages.json").read_text(encoding="utf-8"))
    assert order["pageOrder"] == ["which_dollar", "what_if", "limits"]
    assert order["activePageName"] == "which_dollar"

    tables = {path.stem: path.read_text(encoding="utf-8") for path in (report / "shelf_shock.SemanticModel").rglob("tables/*.tmdl")}
    known = {f"{name}.{field}" for name, text in tables.items() for field in re.findall(r"^\t(?:measure|column) '([^']+)'", text, re.M)}
    used = set()
    for page in order["pageOrder"]:
        visuals = [json.loads(path.read_text(encoding="utf-8")) for path in (pages / page).rglob("visual.json")]
        for visual in visuals:
            place = visual["position"]
            assert place["x"] >= 0 and place["x"] + place["width"] <= powerbi.WIDTH, visual["name"]
            assert place["y"] >= 0 and place["y"] + place["height"] <= powerbi.HEIGHT, visual["name"]
            for role in visual["visual"].get("query", {}).get("queryState", {}).values():
                used |= {field["queryRef"] for field in role["projections"]}
        shown = json.dumps(visuals, ensure_ascii=False)
        assert page != "limits" or all(json.dumps(text, ensure_ascii=False)[1:-1] in shown for note in NOTES for text in note)
    assert used and used <= known


def test_the_power_bi_model_has_every_number(report, table):
    text = (report / "shelf_shock.SemanticModel" / "definition" / "tables" / "What if.tmdl").read_text(encoding="utf-8")
    rows = re.findall(r'^\t+\{"([^"]+)", "([^"]+)", ([^,]+), ([^,]+), ([^,]+),', text, re.M)
    assert len(rows) == len(table)
    for (food, dollar, *numbers), row in zip(rows, table.itertuples(index=False), strict=True):
        assert (food, dollar) == (row.food, row.dollar)
        assert [float(n) for n in numbers] == pytest.approx([row.effect, row.low, row.high], abs=1e-6)
    assert text.count('"food"},') + text.count('"food"}\n') == 6 * 3  # the two totals are not drawn next to their own parts
    assert '"From 54 to "' in text


def test_the_newest_run_is_used_and_its_answers_are_saved():
    try:
        conn = load.connect()
    except (load.LoadRefused, psycopg.OperationalError) as why:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"no database: {why}")
    try:
        conn.execute((load.SQL / "04_results.sql").read_text(encoding="utf-8"))
        conn.execute("insert into results.model_run values ('test', now() + interval '1 day', 'a', 'b', 1, 1, 1, 'v', '{}')")
        with conn.cursor() as cursor:
            cursor.executemany(
                "insert into results.fct_model_result (run_id, outcome, street_version, check_name, effect, estimate, low, high, months) "
                "values ('test', %s, %s, 'main', %s, %s, %s, %s, 151)", list(results().itertuples(index=False, name=None)))
        run_id, rows = export.newest(conn)
        assert (run_id, len(rows)) == ("test", len(results()))
        assert export.save(conn, run_id, export.effects(rows)) == len(FOODS) * 3 * len(export.RISES)
        assert conn.execute("select price_rise, low, high from results.fct_scenario where food = %s and dollar = %s and dollar_rise = 1",
                            [FIRST, BOTH]).fetchone() == pytest.approx((2**0.6 - 1, 2**0.2 - 1, 2**1.1 - 1))
        assert conn.execute("select count(*), count(price_rise) from results.fct_scenario where dollar = %s",
                            [OFFICIAL]).fetchone() == (len(FOODS) * len(export.RISES), 0)
    finally:
        conn.rollback()
        conn.close()
