"""The what-if tool: how much more food costs if the dollar goes up.

Run:  uv run python -m shelfshock.export

It takes the newest saved model run and writes the table results.fct_scenario,
excel/what_if.xlsx and the Power BI report in powerbi/.
The rules are in docs/what_if.md.
"""

from __future__ import annotations

import datetime
import json
import sys

import pandas as pd
import psycopg
import xlsxwriter

from shelfshock import charts, load, model, powerbi, sources
from shelfshock.forecast import REAL, SAVED
from shelfshock.paths import ROOT
from shelfshock.score import EARLY, MAIN, TOTAL

EXCEL = ROOT / "excel" / "what_if.xlsx"
POWERBI = ROOT / "powerbi"
START = 0.20  # the rise shown first
FOODS = {
    MAIN: "Food without vegetables", TOTAL: "All food", "bread": "Bread and cereals", "oils": "Oils and fats",
    "dairy_eggs": "Dairy and eggs", "meat": "Meat", "sugar": "Sugar and sweets", "vegetables": "Vegetables",
}
DOLLARS = {"combined": "Both dollars", "street": "Only the street dollar", "official": "Only the official dollar"}
BOTH = DOLLARS["combined"]
RISES = [step / 20 for step in range(1, 21)]  # 5% to 100%, the steps of the slider in Power BI
SMALL, LARGEST = 0.10, 1.00  # below and above this the model has nothing to go by
NO = "Not reliable"
CHANGE = "[<0.005]0%;+0%"  # no plus sign in front of a zero
MONTHS = 7  # the month of the dollar's rise and the six after it


def newest(conn: psycopg.Connection) -> tuple[str, pd.DataFrame]:
    """The ID and the main results of the last model run."""
    run = conn.execute("select run_id from results.model_run order by run_at desc limit 1").fetchone()
    if run is None:
        raise load.LoadRefused("No model run is saved. Run: uv run python -m shelfshock.score")
    names = ["outcome", "street_version", "effect", "estimate", "low", "high"]
    rows = conn.execute(f"select {', '.join(names)} from results.fct_model_result "
                        "where run_id = %s and check_name = 'main'", run).fetchall()
    return run[0], pd.DataFrame(rows, columns=names)


def effects(rows: pd.DataFrame) -> pd.DataFrame:
    """One effect for each food and dollar, from the two versions of the street dollar.

    The effect is their average and the range covers both ranges. It is reliable
    only if the whole range is above zero, so both versions have to agree.
    """
    out = []
    for outcome, food in FOODS.items():
        part = rows[rows["outcome"] == outcome].set_index(["effect", "street_version"])
        for effect, dollar in DOLLARS.items():
            both = part.loc[effect]
            low, high = both["low"].min(), both["high"].max()
            out.append((food, dollar, both["estimate"].mean(), low, high, low > 0))
    return pd.DataFrame(out, columns=["food", "dollar", "effect", "low", "high", "reliable"])


def by_month(rows: pd.DataFrame) -> pd.DataFrame:
    """How much of the effect of both dollars has arrived by each month. The last month has all of it."""
    out = {}
    for outcome, food in FOODS.items():
        part = rows[rows["outcome"] == outcome].set_index(["effect", "street_version"])["estimate"]
        full, early = part["combined"], part[EARLY]
        # The model has one coefficient for months 0 to 2 and one for months 3 to 6.
        paths = [full * (early * min(m + 1, 3) / 3 + (1 - early) * max(m - 2, 0) / 4) for m in range(MONTHS)]
        out[food] = [path.mean() for path in paths]
    return pd.DataFrame(out).T


def what_if(table: pd.DataFrame, rise: float) -> pd.DataFrame:
    """The rise in food prices for one rise of the dollar, empty where the effect is not reliable."""
    out = table[["food", "dollar"]].copy()
    for name, effect in (("rise", "effect"), ("low", "low"), ("high", "high")):
        out[name] = model.price_rise(rise, table[effect]).where(table["reliable"])
    return out


def two_years(conn: psycopg.Connection) -> pd.DataFrame:
    """Both dollars and food for the first page of the dashboard, rounded, with 100 in the month the dollar froze."""
    part = charts.monthly(conn)[["official", "street", "food"]].loc[slice(*charts.MAIN)]
    return (100 * part / part.loc[charts.FLAT[0]]).round().set_axis(list(powerbi.LINES), axis=1)


def save(conn: psycopg.Connection, run_id: str, table: pd.DataFrame) -> int:
    """Store the answers for every step of the slider."""
    conn.execute((load.SQL / "04_results.sql").read_text(encoding="utf-8"))
    conn.execute("delete from results.fct_scenario")
    answers = pd.concat([what_if(table, rise).assign(dollar_rise=rise) for rise in RISES])
    with conn.cursor().copy("copy results.fct_scenario from stdin") as copy:
        for row in answers[["food", "dollar", "dollar_rise", "rise", "low", "high"]].itertuples(index=False):
            copy.write_row([run_id, *(None if pd.isna(value) else value for value in row)])
    return len(answers)


def misses() -> tuple[float, float]:
    """How far off the model was after a year with the real dollar price, in calm times and in a crash."""
    past = json.loads(SAVED.read_text(encoding="utf-8"))["past forecasts"][REAL]
    return past["calm, 12 months"]["off"], past["crash, 12 months"]["off"]


def limits(calm: float, crash: float) -> list[tuple[str, str]]:
    return [
        ("What the answer means", "Food prices about six months after the dollar goes up and stays there."),
        ("What is not in it", "Only the part that moves with the dollar. Other price rises, such as fuel or world food "
                              "prices, come on top."),
        ("The range", "It is wide because Egypt had only a few devaluations. If it includes zero, the data cannot say how much "
                      f"and there is no number (“{NO}” in Excel). It does not mean that nothing happens."),
        ("How well it worked before", "When the model was given the real dollar price of past years, food prices were "
                                      f"about {calm:.0f} points off after a year in calm times and {crash:.0f} when the "
                                      "pound crashed."),
        ("Small rises", "The model learned from big jumps of the dollar. Below 10% it is a guess."),
        ("Which dollar?", "The model leans towards the street dollar, but the official one may matter just as much. "
                          "When both go up together, use “Both dollars”."),
        ("When the dollar goes down", "The model says nothing about that. It learned from a dollar that went up."),
        ("Moves with, not caused by", "Devaluations came together with fuel rises, taxes and shortages. "
                                      "Food may also react late to an earlier one."),
        ("The street dollar", "It is worked out from the price of gold in Egypt. Each number is the average of two "
                              "versions, gold alone and gold corrected with press quotes. It is too high in spring 2023."),
        ("Sources", "CAPMAS (food prices), Gramaty (gold in Egypt, CC BY 4.0), World Bank and IMF (exchange rates, "
                    "world prices). Method: github.com/ahmadxr/shelf-shock"),
    ]


def excel(path, table: pd.DataFrame, months: pd.DataFrame, now: float, notes: list[tuple[str, str]]) -> None:
    """Write the tool. Every formula is saved with its answer, so it also shows where formulas do not run."""
    start, foods, last = START, list(FOODS.values()), len(table) + 4
    path.parent.mkdir(exist_ok=True)
    book = xlsxwriter.Workbook(path)
    book.set_properties({"title": "What if the dollar goes up?", "author": "ahmadxr",
                         "created": datetime.datetime(2026, 12, 26)})
    base = {"font_name": "Segoe UI", "font_size": 12, "font_color": charts.INK, "valign": "vcenter"}

    def style(**more):
        return book.add_format(base | more)

    line = {"bottom": 1, "bottom_color": "#e7e7e7"}
    title, small = style(bold=True, font_size=22), style(font_color=charts.MUTED, text_wrap=True, valign="top")
    head = style(bold=True, font_color=charts.MUTED, text_wrap=True, align="right", bottom=1, bottom_color=charts.BASE)
    head_left = style(bold=True, font_color=charts.MUTED, bottom=1, bottom_color=charts.BASE)
    text, percent = style(**line), style(num_format=CHANGE, align="right", **line)
    big, pounds = style(num_format=CHANGE, align="right", bold=True, **line), style(num_format="0", align="right", **line)
    number, wrap = style(num_format="0.00", align="right", **line), style(text_wrap=True, valign="top")
    bold_top = style(bold=True, valign="top")
    given = {"bg_color": "#fff3c4", "border": 1, "border_color": "#d9b840", "align": "center", "bold": True, "locked": False}

    tool, path_sheet, numbers, about = (book.add_worksheet(n) for n in ("What if", "Month by month", "Numbers", "Limits"))
    for sheet in (tool, path_sheet, numbers, about):
        sheet.hide_gridlines(2)
        sheet.set_column("A:A", 2)
    lists = {"food": f"Numbers!$B$5:$B${last}", "dollar": f"Numbers!$C$5:$C${last}"}

    # The tool
    tool.set_column("B:B", 36)
    tool.set_column("C:F", 19)
    tool.set_row(1, 34)
    tool.write("B2", "What if the dollar goes up?", title)
    tool.write("B3", "How much more food would cost in Egypt about six months later. Change the yellow cells.", style(font_color=charts.MUTED))
    for row, label, value, form in ((5, "The dollar goes up by", start, {"num_format": "0%"}),
                                    (6, "Which dollar?", BOTH, {}),
                                    (7, "A dollar costs now, in pounds", round(now), {"num_format": "0.0#"})):
        tool.set_row(row - 1, 24)
        tool.write(f"B{row}", label, style(bold=True))
        tool.merge_range(f"C{row}:D{row}", value, style(**given, **form))
    tool.data_validation("C5", {"validate": "decimal", "criteria": "between", "minimum": 0.01, "maximum": LARGEST,
                                "input_title": "Rise in pounds per dollar", "input_message": "From 1% to 100%",
                                "error_title": "Not possible", "error_message": "Enter a rise from 1% to 100%."})
    tool.data_validation("C6", {"validate": "list", "source": list(DOLLARS.values())})
    tool.data_validation("C7", {"validate": "decimal", "criteria": ">", "value": 0})

    answers = what_if(table, start).query("dollar == @BOTH").set_index("food")
    first = answers.loc[foods[0]]
    said = (f"A dollar would cost {round(now) * (1 + start):.0f} pounds. "
            f"Food that costs 100 pounds now would cost about {100 * (1 + first['rise']):.0f}.")
    tool.set_row(8, 30)
    tool.write_formula(
        "B9", '="A dollar would cost "&TEXT(C7*(1+C5),"0")&" pounds. "&IF(ISNUMBER(C13),'
              '"Food that costs 100 pounds now would cost about "&TEXT(100*(1+C13),"0")&".",'
              '"The data cannot say what that does to food.")',
        style(bold=True, font_size=15, font_color=charts.COLOR["food"]), said)
    tool.write_formula("B10", f'=IF(C5<{SMALL},"Careful: below 10% this is a guess. The model learned from big jumps.","")',
                       style(bold=True, font_color="#b45309"), "")
    tool.set_row(11, 58)
    tool.write("B12", "Food", head_left)
    for column, label in zip("CDEF", ("Price goes up by", "Could be as low as", "or as high as",
                                      "What costs 100 pounds now would cost"), strict=True):
        tool.write(f"{column}12", label, head)

    def looked_up(column: str, row: int) -> str:
        return f"SUMIFS(Numbers!${column}$5:${column}${last},{lists['food']},$B{row},{lists['dollar']},$C$6)"

    for row, food in enumerate(foods, 13):
        tool.set_row(row - 1, 22)
        tool.write(f"B{row}", food, style(bold=row == 13, **line))
        ok, answer = f"{looked_up('F', row)}>0", answers.loc[food]  # reliable when the low end is above zero
        tool.write_formula(f"C{row}", f'=IF({ok},(1+$C$5)^{looked_up("D", row)}-1,"{NO}")', big, answer["rise"])
        for column, name, source in (("D", "low", "F"), ("E", "high", "G")):
            tool.write_formula(f"{column}{row}", f'=IF({ok},(1+$C$5)^{looked_up(source, row)}-1,"")', percent, answer[name])
        tool.write_formula(f"F{row}", f'=IF(ISNUMBER(C{row}),100*(1+C{row}),"")', pounds, 100 * (1 + answer["rise"]))
    end = 12 + len(foods)
    tool.conditional_format(f"C13:C{end}", {"type": "text", "criteria": "containing", "value": NO, "stop_if_true": True,
                                            "format": book.add_format({"font_color": charts.MUTED, "bold": False})})
    tool.conditional_format(f"C13:C{end}", {"type": "data_bar", "bar_color": "#bcd8f7", "bar_solid": True, "min_type": "num",
                                            "min_value": 0, "max_type": "num", "max_value": 0.6})
    for row, note in enumerate(("Only the part that moves with the dollar. Other price rises come on top.",
                                f"“{NO}” means the data cannot say how much. It does not mean that nothing happens.",
                                "More in the sheet “Limits”."), end + 2):
        tool.write(f"B{row}", note, style(font_color=charts.MUTED))
    tool.protect(options={"select_locked_cells": True, "format_columns": True})

    # Month by month
    path_sheet.set_column("B:B", 36)
    path_sheet.set_column("C:I", 12)
    path_sheet.set_row(1, 34)
    path_sheet.write("B2", "How fast does it reach the shelf?", title)
    path_sheet.write_formula("B3", "=\"Food prices after both dollars go up by \"&TEXT('What if'!C5,\"0%\")&\" and stay there\"",
                             style(font_color=charts.MUTED), f"Food prices after both dollars go up by {start:.0%} and stay there")
    path_sheet.write("B5", "Food", head_left)
    path_sheet.set_row(4, 40)
    names = ["Same month", *(f"After {m} month{'s' if m > 1 else ''}" for m in range(1, MONTHS))]
    for column, name in enumerate(names, 2):
        path_sheet.write(4, column, name, head)
    for row, food in enumerate(foods, 5):
        path_sheet.set_row(row, 22)
        path_sheet.write(row, 1, food, style(bold=row == 5, **line))
        for month in range(MONTHS):
            cell = f"Numbers!{chr(ord('J') + month)}{row}"
            path_sheet.write_formula(row, 2 + month, f"=(1+'What if'!$C$5)^{cell}-1", percent,
                                     model.price_rise(start, months.loc[food, month]))
    chart = book.add_chart({"type": "column"})
    chart.add_series({"name": foods[0], "categories": "='Month by month'!$C$5:$I$5", "values": "='Month by month'!$C$6:$I$6",
                      "fill": {"color": charts.COLOR["food"]}, "gap": 60,
                      "data_labels": {"value": True, "num_format": "+0%", "font": {"size": 12, "bold": True}}})
    chart.set_title({"name": foods[0], "name_font": {"size": 14}, "overlay": False})
    chart.set_legend({"none": True})
    chart.set_y_axis({"visible": False, "major_gridlines": {"visible": False}, "min": 0})
    chart.set_x_axis({"num_font": {"size": 11}, "line": {"color": charts.BASE}})
    chart.set_chartarea({"border": {"none": True}})
    chart.set_size({"width": 900, "height": 300})
    path_sheet.insert_chart("B15", chart, {"description": "Rise of food prices, month by month"})
    path_sheet.merge_range("B31:I33", "The last month has the same range as in “What if” for both dollars. The months before it have "
                                      "no range of their own, so read them as the rough shape. The model spreads the rise evenly over "
                                      "months 0 to 2 and over months 3 to 6.", small)

    # Numbers
    numbers.set_column("B:B", 32)
    numbers.set_column("C:C", 26)
    numbers.set_column("D:G", 12)
    numbers.set_column("H:H", 3)
    numbers.set_column("I:I", 32)
    numbers.set_column("J:P", 9)
    numbers.write("B2", "The numbers behind the tool", title)
    numbers.write("B3", "0.50 means: if the dollar goes up 1%, food goes up 0.50%.  Food rise = (1 + dollar rise) ^ effect − 1",
                  style(font_color=charts.MUTED))
    numbers.write("I3", "Effect of both dollars that has arrived, by month", style(font_color=charts.MUTED))
    for column, name in ((1, "Food"), (2, "Dollar"), (8, "Food")):
        numbers.write(3, column, name, head_left)
    for column, name in enumerate(("Effect", "Reliable?", "Low", "High"), 3):
        numbers.write(3, column, name, head)
    for month in range(MONTHS):
        numbers.write(3, 9 + month, f"Month {month}", head)
    for row, item in enumerate(table.itertuples(index=False), 4):
        numbers.write(row, 1, item.food, text)
        numbers.write(row, 2, item.dollar, text)
        numbers.write(row, 3, item.effect, number)
        numbers.write(row, 4, "yes" if item.reliable else "no", style(align="right", **line))
        numbers.write(row, 5, item.low, number)
        numbers.write(row, 6, item.high, number)
    for row, food in enumerate(foods, 4):
        numbers.write(row, 8, food, text)
        for month in range(MONTHS):
            numbers.write(row, 9 + month, months.loc[food, month], number)

    # Limits
    about.set_column("B:B", 30)
    about.set_column("C:C", 95)
    about.write("B2", "What to keep in mind", title)
    about.set_row(1, 34)
    for row, (name, note) in enumerate(notes, 3):
        about.set_row(row, 40)
        about.write(row, 1, name, bold_top)
        about.write(row, 2, note, wrap)
    for sheet in (tool, path_sheet, numbers, about):
        sheet.set_landscape()
        sheet.fit_to_pages(1, 1)
    book.close()


def main() -> int:
    try:
        with load.connect() as conn:
            run_id, rows = newest(conn)
            table = effects(rows)
            answers, lines = save(conn, run_id, table), two_years(conn)
    except psycopg.errors.UndefinedTable:
        print("Stopped. No model run is saved. Run: uv run python -m shelfshock.score")
        return 1
    except (load.LoadRefused, psycopg.OperationalError) as why:
        print(f"Stopped. {why}")
        return 1
    dollar = sources.reference("expert_forecasts")
    now = float(dollar.loc[dollar["what"] == "dollar", "value"].iloc[0])  # the bank rate of today
    notes = limits(*misses())
    excel(EXCEL, table, by_month(rows), now, notes)
    report = powerbi.write(POWERBI, table, lines, RISES, notes, totals=[FOODS[MAIN], FOODS[TOTAL]], now=now, main=FOODS[MAIN], both=BOTH, start=START, small=SMALL,
                           frozen=charts.FLAT, floated=charts.FLOAT)
    print(f"Run {run_id}: {answers} answers saved to results.fct_scenario")
    for path in (EXCEL, report):
        print(f"  {path.relative_to(ROOT).as_posix()}")
    print(what_if(table, 0.2).round(3).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
