"""Use the tested model on months that have not happened yet: food prices in 2027 and 2028.

Run:  uv run python -m shelfshock.forecast

The rules are in docs/forecast_spec.md. The results go to docs/forecast.json,
docs/forecast.md, docs/charts/6_forecast.png and docs/charts/7_backtest.png.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass

import numpy as np
import pandas as pd
import psycopg

from shelfshock import backtest, charts, load, sources, study
from shelfshock.backtest import MAIN, TOTAL, YEARS
from shelfshock.model import MONTHS, Fit
from shelfshock.paths import ROOT

SAVED = ROOT / "docs" / "forecast.json"
REPORT = ROOT / "docs" / "forecast.md"

END = pd.Period("2028-12", "M")
FROM = pd.Period("2026-12", "M")  # rises are counted from here
FIRST_TEST = pd.Period("2017-12", "M")
LEFT_OUT = 0.10  # of past misses, at each end of the range
CALM = 15.0  # percent: a period in which the street dollar rose by less counts as one without a crash

EXPERTS, LOWEST, HIGHEST = "goes where experts expect", "lowest expert forecast", "highest expert forecast"
STILL, SAME, CRASH = "stays the same", "rises with past inflation", "pound crashes"
PAST_EXPERTS, REAL = "past IMF forecasts", "real later dollar"
NOTHING = "no model: prices do not change"
AHEAD = (3, 12, 24)  # months
CLOSE = (5, 10, 15)  # points
TODAY = (EXPERTS, LOWEST, HIGHEST, CRASH)
AT = tuple(pd.Period(m, "M") for m in ("2027-06", "2027-12", "2028-06", "2028-12"))
CRASH_FROM = AT[0]
RISES = {"2027": (FROM, FROM + 12), "2028": (FROM + 12, END), "both years": (FROM, END)}


@dataclass(frozen=True)
class Known:
    """Everything that is known today."""

    drivers: pd.DataFrame  # one row for each month up to END; the unknown ones are filled in by a dollar path
    gaps: pd.Series | None  # press quotes that correct the street rate
    inflation: pd.Series
    last: pd.Period  # last month with a food price and a street rate
    bank: pd.Period  # last month with a real bank rate
    experts: pd.DataFrame  # price of a dollar at a few dates (rows) for each path in TODAY (columns)
    world: pd.Series  # expected world food prices at a few dates
    imf: pd.DataFrame  # past forecasts: one row for each edition, one column for each fiscal year


def points(table: pd.DataFrame, what: str) -> pd.DataFrame:
    rows = table[table["what"] == what]
    return rows.assign(month=pd.PeriodIndex(rows["month"], freq="M"), value=rows["value"].astype(float))


def by_expert(table: pd.DataFrame) -> pd.DataFrame:
    """What a dollar costs in each forecast (columns) at the first month and at the four dates."""
    rows = points(table, "dollar").sort_values("month")
    begin = rows.iloc[0]
    dates = pd.PeriodIndex([begin["month"], *AT])
    found = {}
    for name, own in rows.iloc[1:].groupby("source", sort=False):
        path = pd.Series([begin["value"], *own["value"]], pd.PeriodIndex([begin["month"], *own["month"]]))
        found[name] = backtest.joined(path, dates)
    return pd.DataFrame(found)


def expected(table: pd.DataFrame) -> pd.DataFrame:
    """The dollar at each date: middle, lowest and highest forecast, and the crash."""
    each = by_expert(table)
    out = pd.DataFrame({EXPERTS: each.median(axis=1), LOWEST: each.min(axis=1), HIGHEST: each.max(axis=1)})
    out[CRASH] = out[EXPERTS]
    lost = points(table, "crash").set_index("month")["value"]
    years = pd.Series([out.loc[CRASH_FROM, EXPERTS], *(1 / (1 - lost.to_numpy() / 100))],
                      pd.PeriodIndex([CRASH_FROM, *lost.index])).cumprod()
    out.loc[CRASH_FROM:, CRASH] = backtest.joined(years, out.loc[CRASH_FROM:].index)
    return out


def known(drivers: pd.DataFrame, gaps: pd.Series | None, inflation: pd.Series, prices: pd.Series,
          table: pd.DataFrame, imf: pd.DataFrame) -> Known:
    bank = drivers["official"].last_valid_index()
    last = min(prices.last_valid_index(), drivers["street"].last_valid_index(), drivers["world"].last_valid_index())
    months = pd.period_range(drivers.index[0], END, freq="M")
    out = drivers.reindex(months)
    out[["ramadan", "eid"]] = study.calendar(months)
    street = out["street_corrected"]
    later = (months > bank) & (months <= last)  # no bank rate yet: it moves like the street rate
    out.loc[later, "official"] = out.loc[bank, "official"] * street[later] / street[bank]
    return Known(out, gaps, inflation, last, bank, expected(table), points(table, "world food").set_index("month")["value"],
                 backtest.editions(imf))


def dollars(now: Known, start: pd.Period, path: str = EXPERTS) -> pd.DataFrame:
    """The drivers with everything after `start` replaced by one path of the dollar.

    World food prices stay at their last value in past forecasts, and follow the World Bank's forecast in today's.
    """
    rise = backtest.expected_rise(now.inflation, start) if path == SAME else 0.0
    goal = now.experts[path] if path in TODAY else backtest.imf_dollar(now.imf, start) if path == PAST_EXPERTS else None
    out = backtest.given(now.drivers, start, "forecast", now.gaps, rise, goal)
    if path == REAL:
        out = backtest.toward(out, start, now.drivers.loc[start + 1 : now.last, list(backtest.DOLLARS)])
    if start == now.last:
        out = backtest.toward(out, start, pd.DataFrame({"world": now.world}))
    return out


def predict(now: Known, prices: pd.Series, start: pd.Period, path: str = EXPERTS) -> pd.Series:
    """Change of food prices since `start`, as 100 x the change in the logarithm, for every month up to END."""
    months = pd.period_range(MONTHS[0], END, freq="M")
    values = prices.reindex(months).to_numpy(dtype=float)
    use = np.asarray(months <= min(start, now.bank)) & ~np.isnan(values)
    fit = Fit(dollars(now, start, path), backtest.MODELS[backtest.OURS], use, months)
    moves = pd.Series(fit.predict @ values[fit.use], months)
    return moves[moves.index > start].cumsum()


def past_misses(now: Known, prices: pd.Series, path: str, first: pd.Period = FIRST_TEST) -> pd.DataFrame:
    """Real minus predicted, for the same kind of forecast made in every earlier month. Months ahead go across."""
    rows = {}
    for start in pd.period_range(first, min(now.bank, now.last - 1), freq="M"):
        real = prices[start + 1 : now.last].cumsum()
        miss = (real - predict(now, prices, start, path)).dropna()
        rows[start] = pd.Series(miss.to_numpy(), range(1, len(miss) + 1))
    return pd.DataFrame(rows).T.reindex(columns=range(1, (END - now.last).n + 1))


def without_crash(now: Known, misses: pd.DataFrame) -> pd.DataFrame:
    """True where the street dollar rose by less than CALM percent between the start and that many months later."""
    street = now.drivers["street"][: now.last]
    rise = pd.DataFrame({h: 100 * (street.shift(-h) / street - 1) for h in misses.columns})
    return rise.reindex(misses.index) < CALM


def between(misses: pd.Series) -> tuple[float, float]:
    low, high = misses.dropna().quantile([LEFT_OUT, 1 - LEFT_OUT])
    return low, high


def trials(now: Known, prices: pd.Series) -> pd.DataFrame:
    """Every past forecast of 3, 12 and 24 months, one row each: the real and the predicted rise in percent.

    `dollar` says what the model was told about the dollar. A crash is a rise of the street dollar by CALM or more.
    """
    rows = []
    for path in (PAST_EXPERTS, REAL, STILL, SAME):
        misses = past_misses(now, prices, path, now.imf.index[0])
        calm = without_crash(now, misses)
        for ahead in AHEAD:
            for start in misses.index[misses[ahead].notna()]:
                real = prices[start + 1 : start + ahead].sum()
                rows.append((path, ahead, start, not calm.loc[start, ahead], real, real - misses.loc[start, ahead]))
    out = pd.DataFrame(rows, columns=["dollar", "ahead", "start", "crash", "real", "guess"])
    out = pd.concat([out, out[out["dollar"] == REAL].assign(dollar=NOTHING, guess=0.0)], ignore_index=True)
    out[["real", "guess"]] = backtest.percent(out[["real", "guess"]])
    return out.assign(off=(out["real"] - out["guess"]).abs())


def record(table: pd.DataFrame) -> dict:
    """How far off the forecasts were on average, and how many of them came close."""
    out = {}
    for (dollar, ahead), part in table.groupby(["dollar", "ahead"], sort=False):
        for name, some in (("all", part), ("calm", part[~part["crash"]]), ("crash", part[part["crash"]])):
            out.setdefault(dollar, {})[f"{name}, {ahead} months"] = {
                "off": float(some["off"].mean()), "tests": len(some),
                "too low": float((some["real"] - some["guess"]).mean()),
                **{f"within {size}": float((some["off"] <= size).mean()) for size in CLOSE}}
    return out


def by_year(now: Known, table: pd.DataFrame) -> pd.DataFrame:
    """One forecast a year, made 12 months before: the rises in percent, by the month that was forecast."""
    ours = table[(table["dollar"] == PAST_EXPERTS) & (table["ahead"] == 12)]
    out = ours.set_index("start")[["guess", "real"]]
    out = out.set_axis(out.index + 12)
    out = out[out.index.month == now.last.month]  # so that the newest price is in it
    street = now.drivers["street"]
    out["dollar"] = [100 * (street[month] / street[month - 12] - 1) for month in out.index]
    return out


def ends(misses: pd.DataFrame, calm: pd.DataFrame, near: int, far: int) -> tuple[float, float]:
    """The usual misses of the rise between two months ahead, where the whole time up to `far` had no crash.

    They always hold a perfect forecast.
    """
    low, high = between((misses[far] - misses[near])[calm[far]])
    return min(low, 0.0), max(high, 0.0)


def forecast(now: Known, prices: pd.Series) -> dict:
    """The path with its range, the rise of each year, and the other dollars. All are counted from FROM."""
    paths = {path: predict(now, prices, now.last, path) for path in (EXPERTS, LOWEST, HIGHEST)}
    told = past_misses(now, prices, REAL)
    calm = without_crash(now, told)
    every = past_misses(now, prices, STILL)
    ahead = lambda month: (month - now.last).n  # noqa: E731
    months = pd.period_range(FROM + 1, END, freq="M")
    misses = np.array([ends(told, calm, ahead(FROM), ahead(m)) for m in months])
    since = {path: (move - move[FROM])[months] for path, move in paths.items()}
    # The range never gets narrower with time, although the counted misses may.
    band = pd.DataFrame({"middle": since[EXPERTS],
                         "low": np.minimum(since[LOWEST], since[HIGHEST]) + np.minimum.accumulate(misses[:, 0]),
                         "high": np.maximum(since[LOWEST], since[HIGHEST]) + np.maximum.accumulate(misses[:, 1])})
    band.loc[FROM] = 0.0
    band = band.sort_index()
    rises, wide = {}, {}
    for name, (a, b) in RISES.items():
        move = {path: way[b] - way[a] for path, way in paths.items()}
        less, more = ends(told, calm, ahead(a), ahead(b))
        found = [move[EXPERTS], min(move.values()) + less, max(move.values()) + more]
        if a == FROM:
            found = band.loc[b, ["middle", "low", "high"]]
        rises[name] = [float(backtest.percent(v)) for v in found]
        wide[name] = [float(backtest.percent(move[EXPERTS] + v)) for v in between(every[ahead(b)] - every[ahead(a)])]
    other = {}
    for name in (STILL, EXPERTS, SAME, CRASH):
        way, rate = predict(now, prices, now.last, name), dollars(now, now.last, name)["street"]
        other[name] = {"dollar at the end": float(rate[END]),
                       **{k: float(backtest.percent(way[b] - way[a])) for k, (a, b) in RISES.items()}}
    return {"band": band, "until the start": float(paths[EXPERTS][FROM]), "rises": rises, "with crashes": wide, "other": other,
            "periods without a crash": {h: int((calm[h] & told[h].notna()).sum()) for h in (12, 24)},
            "periods": {h: int(told[h].notna().sum()) for h in (12, 24)}}


def signed(value: float) -> str:
    return f"{value:+.0f}%".replace("-", "−") if round(value) else "0%"


def report(now: Known, main: dict, total: dict, past: dict, table: pd.DataFrame) -> str:
    row = lambda name, r, w: (f"| {name} | {signed(r[0])} | {signed(r[1])} to {signed(r[2])} "  # noqa: E731
                              f"| {signed(w[0])} to {signed(w[1])} |")
    day = lambda m: m.strftime("%B %Y")  # noqa: E731
    rate, each = now.experts, by_expert(table)
    five = [now.inflation.loc[list(range(a, a + 5))].mean() for a in (2016, 2021)]
    prices = points(table, "inflation").pivot(index="source", columns="month", values="value").sort_index()
    names = {PAST_EXPERTS: "**Goes where the IMF expected it (our method)**", REAL: "Real later dollar",
             STILL: "Stays the same", SAME: "Rises with past inflation (first version)",
             NOTHING: "No model: prices do not change"}
    kinds = [f"{name}, {h} months" for name in ("calm", "crash") for h in AHEAD]
    ours = past[PAST_EXPERTS]
    share = lambda name, size: f"{10 * ours[name][f'within {size}']:.0f} of 10"  # noqa: E731
    head = "| {} | Forecast | Range without a crash | Range with past crashes counted |\n|---|---|---|---|"
    show = lambda v: "" if np.isnan(v) else f"{v:.0f}"  # noqa: E731
    lines = [
        "# Forecast: food prices in 2027 and 2028", "",
        "Written by `src/shelfshock/forecast.py`. Do not edit by hand. The rules are in "
        "[forecast_spec.md](forecast_spec.md).", "",
        "![Forecast of food prices in Egypt for 2027 and 2028](charts/6_forecast.png)", "",
        f"**If the dollar goes where experts expect it**, from {rate[EXPERTS].iloc[0]:.0f} pounds now to about "
        f"{rate.loc[AT[1], EXPERTS]:.0f} at the end of 2027 and {rate.loc[END, EXPERTS]:.0f} at the end of 2028, food would "
        f"cost about {main['rises']['2027'][0]:.0f}% more in December 2027 than in December 2026, and rise about "
        f"{main['rises']['2028'][0]:.0f}% in the year after.", "",
        head.format("Food without vegetables"),
        *(row(name, values, main["with crashes"][name]) for name, values in main["rises"].items()), "",
        head.format("Total food"),
        *(row(name, values, total["with crashes"][name]) for name, values in total["rises"].items()), "",
        "\"2027\" means from December 2026 to December 2027. The range without a crash runs from the lowest to the highest "
        "expert forecast of the dollar, plus the usual miss of the model.", "",
        "## What experts expect", "",
        "Pounds for one dollar. Each number and its source are in "
        "[expert_forecasts.csv](../data/reference/expert_forecasts.csv).", "",
        "| Forecast | " + " | ".join(day(m) for m in AT) + " |", "|---|---|---|---|---|",
        *(f"| {name} | " + " | ".join(show(v) for v in each.loc[list(AT), name]) + " |" for name in each),
        "| **Middle** | " + " | ".join(f"**{v:.1f}**" for v in rate.loc[list(AT), EXPERTS]) + " |", "",
        "## If the dollar does something else", "",
        f"In {day(now.last)} a dollar cost {now.drivers['street'][now.last]:.1f} pounds on the street.", "",
        "| The dollar | Its price in December 2028 | Food in 2027 | Food in 2028 | Both years |", "|---|---|---|---|---|",
        *(f"| {name[0].upper() + name[1:]} | {v['dollar at the end']:.0f} pounds | "
          + " | ".join(signed(v[k]) for k in RISES) + " |" for name, v in main["other"].items()), "",
        "The crash is BNP Paribas's currency crisis case, moved onto the middle path.", "",
        "## How accurate is it?", "",
        "![Forecast and real rise of food prices for each year](charts/7_backtest.png)", "",
        f"The same method was used on every month since {day(now.imf.index[0])}, with only what was known then. The dollar goes "
        "where the IMF expected it at that time. The table shows how far off the forecast was on average, in pounds for food "
        f"that cost 100 pounds. In calm times the street dollar rose by less than {CALM:.0f}% in the period, in a crash by more.", "",
        "| What the model was told about the dollar | " + " | ".join(
            f"{k.split(',')[0].capitalize()},{k.split(',')[1]}" for k in kinds) + " |",
        "|---|" + "---|" * len(kinds),
        *(f"| {text} | " + " | ".join(f"{past[path][k]['off']:.0f}" for k in kinds) + " |" for path, text in names.items()),
        "| Number of tests | " + " | ".join(str(ours[k]["tests"]) for k in kinds) + " |", "",
        f"- **Calm times: a rough guide.** After a year {share('calm, 12 months', 10)} forecasts were within 10 pounds and "
        f"{share('calm, 12 months', 15)} within 15. They were mostly too high.",
        f"- **A crash: not reliable.** After a year the forecast was {ours['crash, 12 months']['off']:.0f} pounds off, almost "
        "always too low.",
        "- **At least half of the miss comes from the dollar.** With the real later dollar the same model is much closer.",
        f"- **In calm times \"prices do not change\" was closer** after a year ({past[NOTHING]['calm, 12 months']['off']:.0f} "
        f"against {ours['calm, 12 months']['off']:.0f}). The IMF expected a weaker pound than came. A dollar that stays the "
        "same would have done better too, and that is close to what experts expect now.",
        "- The tests overlap, so they count for far fewer. Parts of the model were chosen with months up to May 2023, so a "
        "real forecast could be somewhat worse.",
        "- So the range without a crash at the top is a possibility, not a promise. If today's experts are as far off as the "
        "IMF was, it is too narrow.", "",
        "## Inflation: the last five years and the five before", "",
        f"Prices in Egypt rose by {five[0]:.1f}% a year on average from 2016 to 2020 and by {five[1]:.1f}% from 2021 to 2025, "
        "after the war in Ukraine, the supply crisis and the devaluations. The first version let the dollar rise at the "
        "average of all ten years, so it carried the crisis into 2028. Forecasters expect less:", "",
        "| General inflation | " + " | ".join(f"July {m.year - 1} to June {m.year}" for m in prices) + " |",
        "|---|" + "---|" * len(prices.columns),
        *(f"| {name} | " + " | ".join(f"{v:.1f}%" for v in values) + " |" for name, values in
          zip(prices.index, prices.to_numpy(), strict=True)), "",
        "## Limits", "",
        f"- The range without a crash rests on {main['periods without a crash'][12]} of {main['periods'][12]} past periods of 12 "
        f"months and {main['periods without a crash'][24]} of {main['periods'][24]} of 24 months. In the others the dollar rose by "
        f"{CALM:.0f}% or more, so a crash is not rare.",
        "- The World Bank's forecast of world food prices was not tested on the past.",
        "- The Reuters poll and the Capital Economics forecast were read in search results and not on the page.",
        f"- Food prices are known up to {day(now.last)} and the monthly bank rate up to {day(now.bank)}.",
    ]
    return "\n".join(line.rstrip() for line in lines) + "\n"


def draw(now: Known, prices: pd.Series, found: dict, table: pd.DataFrame) -> None:
    start = pd.Period("2021-12", "M")
    past = prices[start + 1 : now.last]
    real = pd.concat([pd.Series({start: 0.0}), past.cumsum()]) - past.sum() - found["until the start"]
    other = {name: (v["dollar at the end"], v["both years"]) for name, v in found["other"].items()}
    texts = {STILL: "Dollar stays at {:.0f} pounds", EXPERTS: "Experts are right: {:.0f} pounds",
             CRASH: "Pound crashes: {:.0f} pounds"}
    charts._style()
    charts.forecast(100 * np.exp(real / 100), 100 * np.exp(found["band"] / 100), found["rises"],
                    [(text.format(other[name][0]), other[name][1]) for name, text in texts.items()],
                    [now.experts[EXPERTS].iloc[0], *now.experts.loc[[AT[1], END], EXPERTS]],
                    1 - found["periods without a crash"][12] / found["periods"][12])
    ours = record(table)[PAST_EXPERTS]
    charts.accuracy(by_year(now, table), {name: ours[f"{name}, 12 months"]["off"] for name in ("calm", "crash")})


def main() -> int:
    table = sources.reference("expert_forecasts")
    try:
        with load.connect() as conn:
            targets = {name: t.group.outcome for name, t in backtest.targets(conn).items() if name in (MAIN, TOTAL)}
            now = known(study.drivers(conn), study.press_gaps(conn), sources.yearly_inflation(), targets[MAIN], table,
                        sources.reference("imf_past_dollar"))
    except psycopg.errors.UndefinedTable:
        print("Stopped. The database is empty. Run: uv run python -m shelfshock.run --all")
        return 1
    except FileNotFoundError as why:
        print(f"Stopped. {why.filename} is missing. Run: uv run python -m shelfshock.download")
        return 1
    except (load.LoadRefused, psycopg.OperationalError) as why:
        print(f"Stopped. {why}")
        return 1
    results = {name: forecast(now, prices) for name, prices in targets.items()}
    tests = trials(now, targets[MAIN])
    past = record(tests)
    rounded = lambda found: json.loads(json.dumps(found), parse_float=lambda text: round(float(text), 3))  # noqa: E731
    paths = now.experts.rename(index=str)
    saved = {"pounds for a dollar": rounded(paths.to_dict()), "past forecasts": rounded(past)}
    for name, found in results.items():
        band = found["band"].round(3)
        saved[name] = rounded({k: v for k, v in found.items() if k != "band"})
        saved[name][f"100 x log change since {FROM}"] = {str(m): row.to_dict() for m, row in band.iterrows()}
    SAVED.write_text(json.dumps(saved, indent=1) + "\n", encoding="utf-8", newline="\n")
    REPORT.write_text(report(now, results[MAIN], results[TOTAL], past, table), encoding="utf-8", newline="\n")
    draw(now, targets[MAIN], results[MAIN], tests)
    print("Results in docs/forecast.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
