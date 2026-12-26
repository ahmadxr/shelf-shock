"""Fit the model on the past only, and compare its predictions with what food prices did next.

Run:  uv run python -m shelfshock.backtest

The rules are in docs/backtest_spec.md. The width of the 80% ranges, and how often
the rule is wrong, are set on made-up prices before the real ones are read. The
results go to docs/backtest.json, docs/backtest.md and docs/charts/.
"""

from __future__ import annotations

import json
import math
import sys
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd
import psycopg

from shelfshock import charts, fx, load, model, score, simulate, sources, study
from shelfshock.model import MONTHS, Fit, Version
from shelfshock.paths import ROOT
from shelfshock.study import Group

SAVED = ROOT / "docs" / "backtest.json"
REPORT = ROOT / "docs" / "backtest.md"

STARTS = tuple(pd.Period(m, "M") for m in ("2023-06", "2023-08", "2023-10", "2024-02"))  # last known month
LATER = tuple(pd.Period(m, "M") for m in ("2024-08", "2025-02", "2025-08"))  # after the crisis, reported apart
AHEAD = 12
HORIZONS = (1, 3, 6, 12)
DECIDE = (3, 6, 12)  # the horizons that count in the rule
TESTS = ("scenario", "forecast")
MAIN, TOTAL = score.MAIN, score.TOTAL

PULL = 20.0  # chosen on made-up prices and on real prices before June 2023
OURS = "Main: both dollars"
MODELS = {
    OURS: Version(street="corrected", pull=PULL),
    "The same with raw gold": Version(pull=PULL),
    "First version of the model": Version(),
    "Street dollar only": Version(street="corrected", dollars=("street",)),
    "Official dollar only": Version(dollars=("official",)),
    "No dollar": Version(dollars=()),
}
YEARS = 10  # of past inflation, averaged to guess the dollar
NEAR = 6  # months: an expert forecast for a date closer than this is skipped
CATCH_UP = 3  # months in which the bank rate closes its gap to the street rate
DOLLARS = ("official", "street", "street_corrected")
TREND, STILL = "Last year's trend", "No change"
BASELINES = ("No dollar", STILL, TREND)

SHARE = 0.80  # of real prices that a range should hold
DRIFT = 0.8  # made-up prices rise by this many points a month on their own
RUNS = 4000


@dataclass(frozen=True)
class Target:
    """What is predicted: monthly changes to fit on, and price levels to check against."""

    group: Group
    levels: pd.DataFrame  # one column for an index, one for each item of a group

    def real(self, start: pd.Period) -> np.ndarray:
        """Change since the start in 1 to 12 months, as 100 x the change in the logarithm.

        The average over the items with a price in both months. Unknown if those are half of the items or fewer.
        """
        after = self.levels.reindex(pd.period_range(start + 1, periods=AHEAD, freq="M"))
        moves = 100 * np.log(after / self.levels.loc[start])
        return moves.mean(axis=1).where(moves.notna().sum(axis=1) > moves.shape[1] / 2).to_numpy()


def expected_rise(inflation: pd.Series, start: pd.Period) -> float:
    """Average inflation of the last 10 calendar years that were over at the start, in percent a year."""
    return float(inflation.loc[list(range(start.year - YEARS, start.year))].mean())


def joined(points: pd.Series, months: pd.PeriodIndex) -> pd.Series:
    """Steady growth from each point to the next. Unknown outside the points."""
    at = np.array([(m - points.index[0]).n for m in points.index])
    ahead = np.array([(m - points.index[0]).n for m in months])
    line = np.exp(np.interp(ahead, at, np.log(points.to_numpy(dtype=float)), left=np.nan, right=np.nan))
    return pd.Series(line, months)


def editions(table: pd.DataFrame) -> pd.DataFrame:
    """The IMF's past forecasts of the dollar: one row for each edition, one column for each fiscal year."""
    table = table.assign(edition=pd.PeriodIndex(table["edition"], freq="M"))
    return table.pivot(index="edition", columns="fiscal_year", values="pounds_per_dollar")


def imf_dollar(imf: pd.DataFrame, start: pd.Period) -> pd.Series:
    """The dollar as the IMF expected it at `start`. A fiscal year runs from July to June, so its middle is December."""
    edition = imf[:start].iloc[-1].dropna()
    edition.index = pd.PeriodIndex([f"{year - 1}-12" for year in edition.index], freq="M")
    return edition[[(m - start).n >= NEAR for m in edition.index]]


def toward(out: pd.DataFrame, start: pd.Period, goals: pd.DataFrame) -> pd.DataFrame:
    """Each column of `goals` grows steadily from its own value at the start to the goals, and then stays."""
    later = out.index[out.index > start]
    for name, goal in goals.items():
        first = pd.Series([out.loc[start, name]], pd.PeriodIndex([start]))
        out.loc[later, name] = joined(pd.concat([first, goal]), later).ffill()
    return out


def given(drivers: pd.DataFrame, start: pd.Period, test: str, gaps: pd.Series | None = None,
          rise: float = 0.0, goal: pd.Series | None = None) -> pd.DataFrame:
    """What the model may know. In the forecast test world prices stay at their last value after the start.

    With a `goal`, the price of a dollar at a few later dates, both dollars go there. Without one the bank rate
    closes its gap to the street rate, and both dollars go up by `rise` percent a year.
    """
    if test == "scenario":
        return drivers
    out = drivers.copy()
    if gaps is not None:  # a later press quote may not correct an earlier month
        out.loc[:start, "street_corrected"] = fx.corrected(out.loc[:start, "street"], gaps)
    prices = [name for name in out if name not in ("ramadan", "eid")]
    later = out.index > start
    out.loc[later, prices] = out.loc[start, prices].to_numpy()
    if goal is not None:
        return toward(out, start, pd.DataFrame({name: goal for name in out.columns.intersection(DOLLARS)}))
    ahead = np.arange(1, later.sum() + 1)
    gap = out.loc[start, "street_corrected"] / out.loc[start, "official"]
    out.loc[later, "official"] *= gap ** np.minimum(ahead / CATCH_UP, 1)
    growth = (1 + rise / 100) ** (ahead / 12)
    for name in out.columns.intersection(DOLLARS):
        out.loc[later, name] *= growth
    return out


class Window:
    """One model fitted up to a start date, and its predictions for the 12 months after it."""

    def __init__(self, drivers: pd.DataFrame, version: Version, start: pd.Period, known: np.ndarray | None = None):
        use = np.asarray(MONTHS <= start) & (True if known is None else known)
        self.fit = Fit(drivers, version, use)
        first = MONTHS.get_loc(start) + 1
        self.weights = self.fit.predict[first : first + AHEAD].cumsum(axis=0)  # months ahead x months used
        self.crisis = model.crisis_months()[self.fit.use]

    def path(self, prices: np.ndarray) -> np.ndarray:
        """Predicted change since the start, 1 to 12 months ahead."""
        return np.asarray(prices)[..., self.fit.use] @ self.weights.T

    def spread(self, prices: np.ndarray) -> np.ndarray:
        """Expected size of the error, before the factor: uncertain coefficients plus new noise."""
        moved = self.fit.residuals(prices) / (1 - self.fit.leverage)
        noise = (moved[..., self.crisis] ** 2).mean(axis=-1, keepdims=True)
        return np.sqrt(self.fit.error(prices, weights=self.weights) ** 2 + noise * summed(simulate.LINK))


def summed(link: float) -> np.ndarray:
    """Variance of 1 to 12 months of noise added up, when one month of it has variance 1."""
    return np.array([n + 2 * sum((n - k) * link**k for k in range(1, n)) for n in range(1, AHEAD + 1)])


def trend(prices: np.ndarray, start: pd.Period) -> np.ndarray:
    """The average monthly change of the last 12 months, going on."""
    last = MONTHS.get_loc(start) + 1
    return np.nanmean(np.asarray(prices)[..., last - 12 : last], axis=-1)[..., None] * np.arange(1, AHEAD + 1)


def percent(logs):
    return 100 * (np.exp(np.asarray(logs) / 100) - 1)


def rule(errors: dict[str, np.ndarray]) -> np.ndarray:
    """'helped', 'did not help' or 'mixed', from average errors. The last axis follows DECIDE."""
    better = np.logical_and.reduce([errors[OURS] < errors[name] for name in BASELINES])
    return np.select([better.all(axis=-1), ~better.any(axis=-1)], ["helped", "did not help"], "mixed")


# --- made-up prices ------------------------------------------------------------


def rehearse(drivers: pd.DataFrame, runs: int = RUNS) -> dict:
    """The factors of the 80% ranges, and how often the scenario rule says 'helped'. Reads no real price."""
    windows = {(name, start): Window(drivers, MODELS[name], start) for name in (OURS, "No dollar") for start in STARTS}
    at = np.array(HORIZONS) - 1
    counted = [HORIZONS.index(h) for h in DECIDE]
    needed, says = np.zeros(len(HORIZONS)), {}
    for number, (official, street) in enumerate(((0.35, 0.0), (0.0, 0.35), (0.25, 0.25), (0.0, 0.0))):
        rng = np.random.default_rng([simulate.SEED, 2, number])
        prices = DRIFT + simulate.signal(drivers, official, street, MODELS[OURS].street)
        prices = prices + simulate.noise(rng, runs, simulate.CALM_NOISE * simulate.level(simulate.REFERENCE))
        ratios, errors = [], {name: 0.0 for name in (OURS, *BASELINES)}
        for start in STARTS:
            first = MONTHS.get_loc(start) + 1
            real = prices[:, first : first + AHEAD].cumsum(axis=1)[:, at]
            guess = {name: windows[name, start].path(prices)[:, at] for name in (OURS, "No dollar")}
            guess |= {STILL: np.zeros_like(real), TREND: trend(prices, start)[:, at]}
            ratios.append(np.abs(guess[OURS] - real) / windows[OURS, start].spread(prices)[:, at])
            for name, values in guess.items():
                errors[name] = errors[name] + np.abs(percent(values) - percent(real)) / len(STARTS)
        needed = np.maximum(needed, np.quantile(np.concatenate(ratios), SHARE, axis=0))
        verdicts = rule({name: values[:, counted] for name, values in errors.items()})
        says[f"official {official}, street {street}"] = {
            word: round(float((verdicts == word).mean()), 3) for word in ("helped", "mixed", "did not help")
        }
    factors = {str(h): math.ceil(round(v * 20, 6)) / 20 for h, v in zip(HORIZONS, needed, strict=True)}
    return {"runs": runs, "range factors": factors, "rule on made-up prices": says}


# --- the backtest ----------------------------------------------------------------


def predictions(drivers: pd.DataFrame, gaps: pd.Series | None, imf: pd.DataFrame, targets: dict[str, Target],
                factors: dict[str, float], starts: tuple[pd.Period, ...] = STARTS) -> pd.DataFrame:
    """Every prediction for every month ahead, in percent, next to the real change."""
    wide = np.interp(range(1, AHEAD + 1), HORIZONS, [factors[str(h)] for h in HORIZONS])
    rows = []
    for outcome, target in targets.items():
        prices = target.group.outcome.reindex(MONTHS).to_numpy(dtype=float)
        known, world = ~np.isnan(prices), target.group.world
        own = drivers if world is None else drivers.assign(world=world)
        for start in starts:
            real = percent(target.real(start))
            for test in TESTS:
                seen = given(own, start, test, gaps, goal=imf_dollar(imf, start))
                guess = {STILL: (np.zeros(AHEAD), None), TREND: (trend(prices, start), None)}
                for name, version in MODELS.items():
                    version = replace(version, world=world is not None)
                    window = Window(seen, version, start, known)
                    guess[name] = window.path(prices), window.spread(prices) * wide
                for name, (middle, half) in guess.items():
                    low, high = (np.full(AHEAD, np.nan),) * 2 if half is None else (middle - half, middle + half)
                    rows.append(pd.DataFrame({
                        "outcome": outcome, "test": test, "start": start, "ahead": range(1, AHEAD + 1), "method": name,
                        "predicted": percent(middle), "low": percent(low), "high": percent(high), "real": real,
                    }))
    return pd.concat(rows, ignore_index=True)


def summarise(table: pd.DataFrame) -> dict:
    """Average errors, bias, range hits and the answers of the rule."""
    some = table[table["ahead"].isin(HORIZONS)].dropna(subset=["real"])
    some = some.assign(error=some["predicted"] - some["real"])
    some["size"] = some["error"].abs()
    some["inside"] = some["real"].between(some["low"], some["high"])
    keys = ["outcome", "test", "method", "ahead"]
    scores = some.groupby(keys, sort=False).agg(
        error=("size", "mean"), bias=("error", "mean"), inside=("inside", "sum"), starts=("size", "size")
    ).reset_index()
    answers = {}
    for test in TESTS:
        part = scores[(scores["outcome"] == MAIN) & (scores["test"] == test)]
        errors = part.pivot(index="method", columns="ahead", values="error")[list(DECIDE)]
        better = [h for h in DECIDE if (errors.loc[OURS, h] < errors.loc[list(BASELINES), h]).all()]
        answers[test] = {"answer": str(rule({n: errors.loc[n].to_numpy() for n in (OURS, *BASELINES)})),
                         "better at months": better}
    scores.loc[~scores["method"].isin(MODELS), "inside"] = None
    return {"answers": answers, "scores": scores}


def targets(conn: psycopg.Connection) -> dict[str, Target]:
    index = study.index_changes(conn)
    world = study.drivers(conn)["world"]
    out = {}
    for name, moves in ((MAIN, study.without_vegetables(index["total"], index["vegetables"])), (TOTAL, index["total"])):
        out[name] = Target(Group(moves, world), np.exp(moves.fillna(0).cumsum() / 100).to_frame())
    prices = study.by_month(study.table(conn, "select month, item, price::float from marts.fct_price_monthly"))
    members = study.table(conn, "select exposure, item from marts.dim_item").groupby("exposure")["item"].agg(list)
    groups = study.item_groups(conn)
    return out | {f"items: {name}": Target(groups[name], prices[members[name]]) for name in members.index}


# --- words and files ---------------------------------------------------------------

ANSWER = {
    "helped": "The model helped: at 3, 6 and 12 months it was closer than all three baselines",
    "did not help": "The model did not help: at 3, 6 and 12 months a simpler method was as good or better",
    "mixed": "Mixed",
}


def sentence(result: dict) -> str:
    if result["answer"] != "mixed":
        return ANSWER[result["answer"]] + "."
    good = " and ".join(str(h) for h in result["better at months"])
    bad = " and ".join(str(h) for h in DECIDE if h not in result["better at months"])
    return f"Mixed: the model beat all three baselines at {good} months, but not at {bad} months."


def plain(scores: pd.DataFrame) -> list[dict]:
    """Scores as rows for a JSON file."""
    rows = scores.astype(object).where(scores.notna(), None).to_dict("records")
    return [{k: round(v, 3) if isinstance(v, float) else v for k, v in row.items()} for row in rows]


def expected(imf: pd.DataFrame) -> dict[str, dict[str, float]]:
    """The IMF's dollar for each start date, as the model gets it."""
    return {str(start): {str(m): float(v) for m, v in imf_dollar(imf, start).items()} for start in STARTS + LATER}


def report(summary: dict, table: pd.DataFrame, rehearsal: dict, imf: pd.DataFrame, later: pd.DataFrame) -> str:
    scores, later_scores = summary["scores"], summarise(later)["scores"]

    def grid(outcome: str, test: str, column: str, scores: pd.DataFrame = scores) -> list[str]:
        part = scores[(scores["outcome"] == outcome) & (scores["test"] == test)]
        cells = part.pivot(index="method", columns="ahead", values=column)
        sign = "+" if column == "bias" else ""
        lines = ["| Method | " + " | ".join(f"{h} month{'s' * (h > 1)}" for h in HORIZONS) + " |", "|---|---|---|---|---|"]
        for name in (*MODELS, STILL, TREND):
            values = " | ".join("–" if pd.isna(v) else f"{v:{sign}.1f}".replace("-", "−")
                                for v in cells.loc[name].reindex(HORIZONS))
            lines.append(f"| {'**' + name + '**' if name == OURS else name} | {values} |")
        return [*lines, ""]

    def by_start(table: pd.DataFrame) -> list[str]:
        out = ["| Start | What happened | Guess, dollar known | 80% range | Guess, dollar from experts |", "|---|---|---|---|---|"]
        some = table[(table["outcome"] == MAIN) & (table["ahead"] == AHEAD) & (table["method"] == OURS)]
        for start, part in some.groupby("start"):
            a, b = (part[part["test"] == test].iloc[0] for test in TESTS)
            text = "| {} | {:+.0f}% | {:+.0f}% | {:+.0f}% to {:+.0f}% | {:+.0f}% |".format(
                start.strftime("%B %Y"), a["real"], a["predicted"], a["low"], a["high"], b["predicted"])
            out.append(text.replace("-", "−"))
        return out

    def hits(test: str, scores: pd.DataFrame = scores) -> str:
        part = scores[(scores["outcome"] == MAIN) & (scores["test"] == test) & (scores["method"] == OURS)]
        return f"{int(part['inside'].sum())} of {int(part['starts'].sum())}"

    goals = [f"{start.strftime('%B %Y')}: {g.iloc[0]:.0f} by {g.index[0].strftime('%B %Y')}"
             for start in STARTS + LATER for g in [imf_dollar(imf, start)]]
    titles = {"scenario": "Test 1, dollar known: we give the model the later dollar",
              "forecast": "Test 2, dollar from experts: what the IMF expected at that time"}
    short = {"scenario": "1. Dollar known", "forecast": "2. Dollar from experts"}
    says = rehearsal["rule on made-up prices"]
    nothing = says["official 0.0, street 0.0"]["helped"]
    matters = [v for k, v in says.items() if k != "official 0.0, street 0.0"]
    something, missed = ([v[word] for v in matters] for word in ("helped", "did not help"))
    lines = [
        "# Backtest: how close would the model have come?", "",
        "Written by `src/shelfshock/backtest.py`. Do not edit by hand. The rules were set first, in "
        "[backtest_spec.md](backtest_spec.md).", "",
        "The model is fitted only on the months up to a start date, and then predicts the next 12. "
        "This is **one crisis, not four separate tests**: the four windows overlap, and all contain the float of March 2024.",
        "", "It was tested in two ways:", "",
        "1. **Dollar known.** The model gets the bank rate, the street rate and world food prices of those 12 months, and works out "
        "food prices from them. This asks whether it links the dollar to food correctly. (The rules call it the scenario test.)",
        "2. **Dollar from experts.** Nobody knows the later dollar, so both dollars go where the IMF expected it at that time. "
        "World prices stay the same. This is the method of the [forecast for 2027 and 2028](forecast.md), but with one forecaster "
        "in place of six. (The rules call it the forecast test.)", "",
        "Pounds for a dollar that the IMF expected, by start date: " + "; ".join(goals) + ".", "",
        "![The guess and the real price, month by month](charts/detail/backtest_by_month.png)", "",
        "These few dates are a strict test of one crisis. How far off the forecast was on every month since 2018 is in "
        "[forecast.md](forecast.md#how-accurate-is-it).", "",
        "| Test | Answer, for food without vegetables | Real prices inside the 80% range |", "|---|---|---|",
        *(f"| {short[test]} | {sentence(summary['answers'][test])} | {hits(test)} |" for test in TESTS), "",
        "In test 2 the range leaves out the chance that the dollar moves differently, so misses are to be expected there.", "",
    ]
    for test in TESTS:
        lines += [f"## {titles[test]}", "", "Average size of the error, in percentage points. Food without vegetables:", "",
                  *grid(MAIN, test, "error"), "Bias (above zero: predicted too high):", "", *grid(MAIN, test, "bias")]
    lines += ["## Each start date, 12 months ahead", "", "Food without vegetables, main model, change since the start:", "",
              *by_start(table), "", "## Three later dates, after the crisis", "",
              "These were tested for the first time after the rules were final. They do not count in the answers above. "
              f"Real prices inside the 80% range: {hits('scenario', later_scores)} with the dollar known, "
              f"{hits('forecast', later_scores)} with the dollar from experts.", "", *by_start(later), ""]
    for test in TESTS:
        lines += [f"Average size of the error, {short[test][3:].lower()}:", "", *grid(MAIN, test, "error", later_scores)]
    lines += ["## Total food and item groups", "", "Average size of the error, in percentage points. Item prices are urban.", ""]
    for outcome in scores["outcome"].unique():
        if outcome != MAIN:
            for test in TESTS:
                lines += [f"**{outcome[0].upper() + outcome[1:].replace('_', ' ')}, {short[test][3:].lower()}**", "",
                          *grid(outcome, test, "error")]
    fewer = scores[scores["starts"] < len(STARTS)][["outcome", "ahead", "starts"]].drop_duplicates()
    lines += [*(f"- {r.outcome.replace('_', ' ')}, {r.ahead} months: {r.starts} of {len(STARTS)} start dates. "
                "The others have too few prices." for r in fewer.itertuples()), ""] if len(fewer) else []
    lines += [
        "## How far to trust the answer", "",
        f"On made-up prices the rule for test 1 said \"helped\" in {100 * nothing:.0f}% of runs when no dollar mattered, and in "
        f"{100 * min(something):.0f}–{100 * max(something):.0f}% when one or both did. "
        f"It said \"did not help\" in {100 * min(missed):.0f}–{100 * max(missed):.0f}% of runs when a dollar did matter. "
        "So \"helped\" is fairly strong evidence, while \"mixed\" and \"did not help\" are weak evidence.", "",
        "The model's terms were chosen after seeing charts of this period, so the test is not fully blind.", "",
        "Factors of the 80% range at 1, 3, 6 and 12 months: "
        + ", ".join(f"{v:.2f}" for v in rehearsal["range factors"].values()) + ".",
    ]
    return "\n".join(lines) + "\n"


def draw(table: pd.DataFrame) -> None:
    part = table[(table["outcome"] == MAIN) & (table["method"] == OURS)]
    told = part[part["test"] == "scenario"].set_index(["start", "ahead"])
    guessed = part[part["test"] == "forecast"].set_index(["start", "ahead"])
    paths = told[["real", "low", "high"]].assign(told=told["predicted"])
    paths["experts"] = guessed["predicted"]
    zero = pd.DataFrame(0.0, pd.MultiIndex.from_product([STARTS, [0]], names=["start", "ahead"]), paths.columns)
    charts._style()
    charts.backtest_months(pd.concat([zero, paths]).sort_index().reset_index())


def main() -> int:
    try:
        with load.connect() as conn:
            drivers, gaps = study.drivers(conn), study.press_gaps(conn)
            imf = editions(sources.reference("imf_past_dollar"))
            rehearsal = rehearse(drivers)  # before any real food price is read
            table, later = (predictions(drivers, gaps, imf, targets(conn), rehearsal["range factors"], starts)
                            for starts in (STARTS, LATER))
            data = score.data_version(conn)
    except psycopg.errors.UndefinedTable:
        print("Stopped. The database is empty. Run: uv run python -m shelfshock.run --all")
        return 1
    except FileNotFoundError as why:
        print(f"Stopped. {why.filename} is missing. Run: uv run python -m shelfshock.download")
        return 1
    except (load.LoadRefused, psycopg.OperationalError) as why:
        print(f"Stopped. {why}")
        return 1
    summary = summarise(table)
    saved = {"seed": simulate.SEED, "data": data,
             "pounds for a dollar that the IMF expected": expected(imf),
             **rehearsal, "answers": summary["answers"], "scores": plain(summary["scores"]),
             "scores of the later dates": plain(summarise(later)["scores"])}
    SAVED.write_text(json.dumps(saved, indent=1) + "\n", encoding="utf-8", newline="\n")
    REPORT.write_text(report(summary, table, rehearsal, imf, later), encoding="utf-8", newline="\n")
    draw(table)
    for test in TESTS:
        print(f"{test}: {sentence(summary['answers'][test])}")
    print("Results in docs/backtest.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
