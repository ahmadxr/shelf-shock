"""Write the Power BI report as project files, which Power BI Desktop opens like any report.

shelfshock.export calls this. The data sits inside the files as small tables, so
the report opens on any computer without a database. Only results and one
rounded index of 24 months go in, no table of a data source.

The look follows the MIT-licensed guide github.com/abdiraimov-otabek/dashboard-design-skill:
one question for each page, white cards on a quiet page, colour only on data,
each number shown once, and the explanations on a page of their own.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd

from shelfshock.charts import COLOR, INK, MUTED

NAME = "shelf_shock"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
WIDTH, HEIGHT = 1280, 720
PAGE, CARD, LINE, WARN = "#f8f8f6", "#ffffff", "#e7e7e7", "#b45309"
LINES = {"Official": "Official dollar", "Street": "Street dollar", "Food": "Food prices"}
KEYS = dict(zip(LINES, ("official", "street", "food"), strict=True))


# The data model, in Power BI's own text format (TMDL)

def _value(value) -> str:
    if isinstance(value, str):
        return f'"{value}"'
    if isinstance(value, pd.Period):
        return f"#date({value.year}, {value.month}, 1)"
    return repr(int(value)) if value == int(value) else repr(round(float(value), 6))


def _table(name: str, rows: pd.DataFrame, sort: dict[str, str], hidden: tuple[str, ...], measures: list[tuple[str, str, str]],
           formats: dict[str, str]) -> str:
    kinds = {}
    for column in rows:
        first = rows[column].iloc[0]
        kinds[column] = (("text", "string") if isinstance(first, str) else ("date", "dateTime") if isinstance(first, pd.Period)
                         else ("number", "double"))
    out = [f"table '{name}'", ""]
    for measure, dax, form in measures:
        out += [f"\tmeasure '{measure}' =", *(f"\t\t\t{line}" for line in dax.strip().splitlines())]
        out += [f"\t\tformatString: {form}"] if form else []
        out += [""]
    for column, (_, kind) in kinds.items():
        out += [f"\tcolumn '{column}'", f"\t\tdataType: {kind}"]
        out += ["\t\tisHidden"] if column in hidden else []
        out += [f"\t\tformatString: {formats[column]}"] if column in formats else []
        out += ["\t\tsummarizeBy: none", f"\t\tsourceColumn: {column}"]
        out += [f"\t\tsortByColumn: '{sort[column]}'"] if column in sort else []
        out += [""]
    head = ", ".join(f'#"{column}" = {kind}' for column, (kind, _) in kinds.items())
    body = [f"\t\t\t\t\t\t{{{', '.join(map(_value, row))}}}" for row in rows.itertuples(index=False)]
    out += [f"\tpartition '{name}' = m", "\t\tmode: import", "\t\tsource =", "\t\t\t\tlet",
            f"\t\t\t\t\tSource = #table(type table [{head}], {{", ",\n".join(body), "\t\t\t\t\t})", "\t\t\t\tin", "\t\t\t\t\tSource", ""]
    return "\n".join(out)


def _measures(main: str, both: str, start: float, small: float, now: float) -> list[tuple[str, str, str]]:
    def rise(column: str) -> str:  # empty when the range of the effect includes zero
        return f"""
VAR chosen = [Chosen dollar]
VAR effect = CALCULATE(SELECTEDVALUE('What if'[{column}]), 'What if'[Dollar] = chosen)
VAR lowest = CALCULATE(SELECTEDVALUE('What if'[Low]), 'What if'[Dollar] = chosen)
RETURN IF(lowest > 0, POWER(1 + [Chosen rise], effect) - 1)"""

    def cost(measure: str) -> str:  # what 100 pounds of food costs later
        return f"FORMAT(100 * (1 + CALCULATE([{measure}], 'What if'[Food] = \"{main}\")), \"0\")"

    def later(answer: str, otherwise: str) -> str:
        return f"""
IF(ISBLANK(CALCULATE([Food goes up by], 'What if'[Food] = "{main}")), "{otherwise}", {answer})"""

    def extra(measure: str) -> str:  # empty for the totals, so a chart of the foods leaves them out
        return f"IF(SELECTEDVALUE('What if'[Kind]) = \"food\", 100 * [{measure}])"

    percent, pounds = "+0%;-0%;0%", '0" pounds more"'
    return [
        ("Chosen rise", f"SELECTEDVALUE('Dollar rise'[The dollar goes up by], {start})", "0%"),
        ("Chosen dollar", f"SELECTEDVALUE('What if'[Dollar], \"{both}\")", ""),
        ("Food goes up by", rise("Effect"), percent),
        ("Lowest", rise("Low"), percent),
        ("Highest", rise("High"), percent),
        ("Extra pounds", extra("Food goes up by"), pounds),
        ("At least", extra("Lowest"), pounds),
        ("At most", extra("Highest"), pounds),
        ("Dollar price", f"""
"From {now:.0f} to " & FORMAT({now:.0f} * (1 + [Chosen rise]), "0") & " pounds for one dollar\"""", ""),
        ("Later", later(cost("Food goes up by") + ' & " pounds"', "? pounds"), ""),
        ("Range", later(f'"It could be anything from " & {cost("Lowest")} & " to " & {cost("Highest")} & "."',
                        "The data cannot say how much."), ""),
        ("Missing", f"""
VAR foods = CALCULATETABLE(VALUES('What if'[Food]), 'What if'[Kind] = "food")
VAR missing = FILTER(foods, ISBLANK([Food goes up by]))
RETURN SWITCH(COUNTROWS(missing) + 0, 0, " ", COUNTROWS(foods), "The data cannot say for any food.",
    "The data cannot say for: " & CONCATENATEX(missing, 'What if'[Food], ", "))""", ""),
        ("Warning", f"""IF([Chosen rise] < {small}, "Below 10% this is a guess", " ")""", ""),
    ]


def _model(folder: Path, effects: pd.DataFrame, months: pd.DataFrame, rises: list[float], totals: list[str], **words) -> None:
    table = effects[["food", "dollar", "effect", "low", "high"]].set_axis(["Food", "Dollar", "Effect", "Low", "High"], axis=1)
    for column in ("Food", "Dollar"):
        table[f"{column} order"] = pd.factorize(table[column])[0] + 1
    table["Kind"] = ["total" if food in totals else "food" for food in table["Food"]]
    lines = [(label, f"AVERAGE(Months[{column}])", "0") for column, label in LINES.items()]
    first, last = words.pop("frozen")
    lines += [(f"{label} change", f"""
VAR first = CALCULATE([{label}], Months[Month] = DATE({first.year}, {first.month}, 1))
VAR last = CALCULATE([{label}], Months[Month] = DATE({last.year}, {last.month}, 1))
RETURN last / first - 1""", "+0%;-0%;0%") for label in LINES.values()]
    tables = {
        "What if": _table("What if", table, {"Food": "Food order", "Dollar": "Dollar order"}, ("Food order", "Dollar order", "Kind"),
                          _measures(**words), dict.fromkeys(("Effect", "Low", "High"), "0.00")),
        "Dollar rise": _table("Dollar rise", pd.DataFrame({"The dollar goes up by": rises}), {}, (), [],
                              {"The dollar goes up by": "0%"}),
        "Months": _table("Months", months.reset_index(names="Month"), {}, (), lines, {"Month": "mmm yyyy"}),
    }
    definition = folder / "definition"
    (definition / "tables").mkdir(parents=True)
    _json(folder / "definition.pbism", {"$schema": f"{SCHEMA}item/semanticModel/definitionProperties/1.0.0/schema.json",
                                        "version": "4.2", "settings": {}})
    _text(definition / "database.tmdl", "database\n\tcompatibilityLevel: 1601\n")
    _text(definition / "model.tmdl", "model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
          "\tsourceQueryCulture: en-US\n\n\tannotation __PBI_TimeIntelligenceEnabled = 0\n\n"
          + "".join(f"ref table '{name}'\n" for name in tables))
    for name, text in tables.items():
        _text(definition / "tables" / f"{name}.tmdl", text)


# The report pages, in Power BI's own text format (PBIR)

def _text(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8", newline="\n")


def _json(path: Path, content: dict) -> None:
    _text(path, json.dumps(content, indent=2, ensure_ascii=False) + "\n")


def _is(value) -> dict:
    """A fixed setting. Texts need quotes inside the value, numbers a D."""
    word = str(value).lower() if isinstance(value, bool) else f"{value}D" if isinstance(value, (int, float)) else f"'{value}'"
    return {"expr": {"Literal": {"Value": word}}}


def _color(value: str) -> dict:
    return {"solid": {"color": _is(value)}}


def _set(selector: dict | None = None, **settings) -> dict:
    values = {k: _color(v) if isinstance(v, str) and v.startswith("#") else v if isinstance(v, dict) else _is(v)
              for k, v in settings.items()}
    return {"properties": values} | ({"selector": selector} if selector else {})


def _column(table: str, column: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": column}}


def _field(table: str, name: str, measure: bool = True, label: str | None = None) -> dict:
    field = {"Measure": _column(table, name)["Column"]} if measure else _column(table, name)
    return {"field": field, "queryRef": f"{table}.{name}", "nativeQueryRef": name} | ({"displayName": label} if label else {})


def _visual(kind: str, at: tuple[int, int, int, int], roles: dict[str, list[dict]] | None = None, title: str | None = None,
            alt: str | None = None, card: bool = False, **objects) -> dict:
    x, y, width, height = at
    space = 18 if card else 0
    frame = {"background": [_set(show=card, color=CARD, transparency=0)], "border": [_set(show=card, color=LINE, radius=14)],
             "visualHeader": [_set(show=False)], "padding": [_set(top=space, bottom=space, left=space, right=space)]}
    frame["title"] = [_set(show=True, text=title, fontColor=INK, fontSize=14, bold=True)] if title else [_set(show=False)]
    if alt:
        frame["general"] = [_set(altText=alt)]
    visual = {"visualType": kind, "objects": objects, "visualContainerObjects": frame, "drillFilterOtherVisuals": True}
    if roles:
        visual["query"] = {"queryState": {role: {"projections": fields} for role, fields in roles.items()}}
    return {"position": {"x": x, "y": y, "z": 0, "width": width, "height": height}, "visual": visual}


def _words(at, *paragraphs: list[tuple[str, dict]]) -> dict:
    style = {"fontFamily": "Segoe UI", "fontSize": "14pt", "color": INK}
    runs = [{"textRuns": [{"value": text, "textStyle": style | more} for text, more in paragraph]} for paragraph in paragraphs]
    return _visual("textbox", at, general=[{"properties": {"paragraphs": runs}}])


def _heading(title: str, subtitle: str) -> dict:
    return _words((40, 22, 860, 84), [(title, {"fontSize": "24pt", "fontWeight": "bold"})],
                  [(subtitle, {"fontSize": "13pt", "color": MUTED})])


def _panel(at) -> dict:
    """An empty white card, for more than one visual on it."""
    return _visual("textbox", at, card=True, general=[{"properties": {"paragraphs": [{"textRuns": [{"value": ""}]}]}}])


def _tile(at, table: str, measure: str, label: str, color: str | None = None) -> dict:
    """One number on a white card, with a bar in the colour of what it measures."""
    default = {"id": "default"}
    tile = _visual("cardVisual", at, {"Data": [_field(table, measure)]}, card=True, title=label,
                   value=[_set(default, fontSize=26, fontColor=INK, bold=True, horizontalAlignment="left")],
                   label=[_set(default, show=False)], layout=[_set(default, paddingUniform=0)],
                   padding=[_set(default, paddingIndividual=True, leftMargin=12 if color else 0, rightMargin=0, topMargin=0, bottomMargin=0)], outline=[_set(default, show=False)],
                   fillCustom=[_set(default, show=False)],
                   accentBar=[_set(default, show=color is not None, **({"color": color, "width": 5} if color else {}))])
    tile["visual"]["visualContainerObjects"]["title"] = [_set(show=True, text=label, fontColor=MUTED, fontSize=12)]
    return tile


def _line(at, measure: str, size: int, color: str = INK, bold: bool = False) -> dict:
    """A sentence that a measure writes."""
    default = {"id": "default"}
    return _visual("cardVisual", at, {"Data": [_field("What if", measure)]},
                   value=[_set(default, fontSize=size, fontColor=color, bold=bold, horizontalAlignment="left")],
                   label=[_set(default, show=False)], layout=[_set(default, paddingUniform=0)],
                   padding=[_set(default, paddingUniform=0)], outline=[_set(default, show=False)],
                   fillCustom=[_set(default, show=False)])


def _slicer(at, table: str, column: str, mode: str, condition: dict, title: str,
            value: dict | None = None, **objects) -> dict:
    chosen = {"filter": {"Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}], "Where": [{"Condition": condition}]}}
    return _visual("slicer", at, {"Values": [_field(table, column, measure=False)]}, title=title,
                   data=[_set(mode=mode, **(value or {}))], header=[_set(show=False)],
                   general=[{"properties": {"filter": chosen}}], **objects)


def _pages() -> dict:
    """The buttons at the top right that lead to the other pages."""
    look = {"default": (CARD, MUTED, LINE), "hover": (PAGE, INK, LINE), "selected": ("#e9f2fd", INK, "#bcd8f7")}
    return _visual(
        "pageNavigator", (880, 34, 360, 38), shape=[_set({"id": "default"}, tileShape="rectangleRounded", rectangleRoundedCurve=40)],
        fill=[_set({"id": state}, show=True, fillColor=back, transparency=0) for state, (back, _, _) in look.items()],
        text=[_set({"id": state}, show=True, fontColor=ink, fontSize=11, bold=False) for state, (_, ink, _) in look.items()],
        outline=[_set({"id": state}, show=True, lineColor=line, weight=1) for state, (_, _, line) in look.items()],
        accentBar=[_set(show=False)])


def _source(column: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Source": "t"}}, "Property": column}}


def _date(month: pd.Period) -> dict:
    return {"expr": {"Literal": {"Value": f"datetime'{month.year}-{month.month:02}-01T00:00:00'"}}}


def _which_dollar(months: pd.DataFrame, floated: pd.Period) -> dict[str, dict]:
    names = list(LINES.values())
    series = [{"metadata": f"Months.{name}"} for name in names]
    colors = [COLOR[KEYS[column]] for column in LINES]
    first, last = months.index[0].strftime("%B %Y"), months.index[-1].strftime("%B %Y")
    tiles = {f"change_{KEYS[column]}": _tile((40 + 406 * i, 120, 388, 112), "Months", f"{name} change", name, COLOR[KEYS[column]])
             for i, (column, name) in enumerate(LINES.items())}
    ink = [_set({"metadata": f"Months.{name}"}, seriesColor=INK) for name in names]
    return {
        "heading": _heading("Do not price food by the official dollar alone",
                            "Egypt, March 2023 to February 2024, while the official dollar stood still"),
        **tiles,
        "lines": _visual(
            "lineChart", (40, 250, 1200, 430),
            {"Category": [_field("Months", "Month", measure=False) | {"active": True}], "Y": [_field("Months", n) for n in names]},
            title="Prices, March 2023 = 100", alt=f"Official dollar, street dollar and food prices from {first} to {last}", card=True,
            dataPoint=[_set(at, fill=color) for at, color in zip(series, colors, strict=True)],
            lineStyles=[_set(strokeWidth=4, showMarker=False)],
            legend=[_set(show=False)], seriesLabels=[_set(show=True, textSize=12, seriesMatchColor=False), *ink],
            xAxisReferenceLine=[_set({"id": "1"}, show=True, displayName="Pound floated", lineColor=MUTED, transparency=0, style="dashed",
                                     width=1, value=_date(floated), dataLabelShow=True, dataLabelText="Name", dataLabelColor=MUTED,
                                     dataLabelHorizontalPosition="right", dataLabelVerticalPosition="above")],
            categoryAxis=[_set(showAxisTitle=False, fontSize=12, labelColor=MUTED)],
            valueAxis=[_set(showAxisTitle=False, fontSize=12, labelColor=MUTED, start=60, end=180, gridlineColor=LINE)]),
    }


def _tool(start: float, both: str) -> dict[str, dict]:
    equal = {"Comparison": {"ComparisonKind": 0, "Left": _source("The dollar goes up by"), "Right": {"Literal": {"Value": f"{start}D"}}}}
    one = {"In": {"Expressions": [_source("Dollar")], "Values": [[{"Literal": {"Value": f"'{both}'"}}]]}}
    foods = _visual(
        "clusteredBarChart", (532, 364, 684, 264),
        {"Category": [_field("What if", "Food", measure=False) | {"active": True}], "Y": [_field("What if", "Extra pounds")],
         "Tooltips": [_field("What if", "At least"), _field("What if", "At most")]},
        alt="How many pounds more each food would cost, for every 100 pounds it costs today",
        dataPoint=[_set(fill=COLOR["food"])], labels=[_set(show=True, fontSize=13, color=INK, bold=True)],
        categoryAxis=[_set(showAxisTitle=False, fontSize=13, labelColor=INK, maxMarginFactor=50, innerPadding=35)],
        valueAxis=[_set(show=False, showAxisTitle=False, gridlineShow=False, start=0)], legend=[_set(show=False)])
    foods["visual"]["query"]["sortDefinition"] = {
        "sort": [{"field": _field("What if", "Extra pounds")["field"], "direction": "Descending"}], "isDefaultSort": False}
    small = {"fontSize": "13pt", "color": MUTED}
    return {
        "heading": _heading("What if the dollar goes up?", "This counts only the dollar. Fuel, taxes and world prices can add more."),
        "controls": _panel((40, 120, 1200, 150)),
        "rise": _slicer((64, 138, 420, 84), "Dollar rise", "The dollar goes up by", "Single", equal, "1. Choose how much the dollar goes up",
                        {"numericStart": start, "numericEnd": start},
                        slider=[_set(show=True, color=COLOR["food"])], numericInputStyle=[_set(fontSize=18, fontColor=INK)]),
        "price": _line((64, 226, 340, 30), "Dollar price", 12, MUTED),
        "warning": _line((410, 226, 230, 30), "Warning", 12, WARN, bold=True),
        "dollar": _slicer((660, 138, 520, 122), "What if", "Dollar", "Basic", one, "2. Choose which dollar goes up",
                          selection=[_set(strictSingleSelect=True, singleSelect=True)],
                          items=[_set(textSize=13, fontColor=INK)]),
        "answer": _panel((40, 286, 452, 394)),
        "today": _words((64, 306, 404, 60), [("Food that costs ", {"fontSize": "16pt"}), ("100 pounds", {"fontSize": "16pt", "fontWeight": "bold"}),
                                             (" today", {"fontSize": "16pt"})], [("would cost about", {"fontSize": "16pt"})]),
        "later": _line((64, 374, 404, 84), "Later", 44, COLOR["food"], bold=True),
        "when": _words((64, 460, 404, 34), [("six months later.", {"fontSize": "16pt"})]),
        "range": _line((64, 532, 404, 36), "Range", 14),
        "why": _words((64, 570, 404, 96), [("The range is wide because Egypt had only a few big jumps of the dollar. Vegetables are not in this number.", small)]),
        "sheet": _panel((508, 286, 732, 394)),
        "question": _words((532, 306, 684, 56), [("How much more would each food cost?", {"fontSize": "16pt", "fontWeight": "bold"})],
                           [("For every 100 pounds you pay today. Point at a bar to see its range.", small)]),
        "foods": foods,
        "missing": _line((532, 634, 684, 30), "Missing", 12, MUTED),
    }


def _limits(notes: list[tuple[str, str]]) -> dict[str, dict]:
    rows = -(-len(notes) // 2)
    step = 530 // rows
    cells = {f"note_{i + 1}": _words((64 + 590 * (i // rows), 138 + step * (i % rows), 550, step - 4),
                                     [(name, {"fontSize": "13pt", "fontWeight": "bold"})],
                                     [(text, {"fontSize": "12pt", "color": MUTED})]) for i, (name, text) in enumerate(notes)}
    return {"heading": _heading("What to keep in mind", "The limits of these numbers, and where they come from"),
            "sheet": _panel((40, 120, 1200, 560)), **cells}


def write(folder: Path, effects: pd.DataFrame, months: pd.DataFrame, rises: list[float], notes: list[tuple[str, str]], *,
          totals: list[str], main: str, both: str, start: float, small: float, now: float, frozen: tuple[pd.Period, pd.Period],
          floated: pd.Period) -> Path:
    """Write the whole project again and return the file to open."""
    report, model = folder / f"{NAME}.Report", folder / f"{NAME}.SemanticModel"
    for old in (report, model):
        shutil.rmtree(old, ignore_errors=True)
    _model(model, effects, months, rises, totals, now=now, main=main, both=both, start=start, small=small, frozen=frozen)
    pages = {"which_dollar": ("Which dollar?", _which_dollar(months, floated)), "what_if": ("What if?", _tool(start, both)),
             "limits": ("Limits", _limits(notes))}
    definition = report / "definition"
    definition.mkdir(parents=True)
    _json(folder / f"{NAME}.pbip", {"$schema": f"{SCHEMA}pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                    "artifacts": [{"report": {"path": report.name}}], "settings": {"enableAutoRecovery": True}})
    _json(report / "definition.pbir", {"$schema": f"{SCHEMA}item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
                                       "datasetReference": {"byPath": {"path": f"../{model.name}"}}})
    base = f"{SCHEMA}item/report/definition"
    _json(definition / "version.json", {"$schema": f"{base}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    _json(definition / "report.json", {"$schema": f"{base}/report/3.0.0/schema.json", "themeCollection": {},
                                       "settings": {"hideVisualContainerHeader": True, "useStylableVisualContainerHeader": True}})
    (definition / "pages").mkdir()
    _json(definition / "pages" / "pages.json", {"$schema": f"{base}/pagesMetadata/1.0.0/schema.json", "pageOrder": list(pages),
                                                "activePageName": next(iter(pages))})
    for page, (title, visuals) in pages.items():
        place = definition / "pages" / page
        place.mkdir()
        _json(place / "page.json", {"$schema": f"{base}/page/2.0.0/schema.json", "name": page, "displayName": title,
                                    "displayOption": "FitToPage", "width": WIDTH, "height": HEIGHT,
                                    "objects": {"background": [_set(color=PAGE, transparency=0)]}})
        visuals["pages"] = _pages()
        for order, (name, visual) in enumerate(visuals.items()):
            (place / "visuals" / name).mkdir(parents=True)
            visual["position"] |= {"z": 1000 * order, "tabOrder": 1000 * order}
            _json(place / "visuals" / name / "visual.json",
                  {"$schema": f"{base}/visualContainer/2.4.0/schema.json", "name": name, **visual})
    return folder / f"{NAME}.pbip"
