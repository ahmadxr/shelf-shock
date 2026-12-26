"""Test the model on made-up food prices, with the real exchange rates.

Run:  uv run python -m shelfshock.simulate

The made-up prices follow the dollars in a way we choose, plus noise. So we know
the right answer, and can count how often the model finds it. No Egyptian food
price is read. The results go to docs/simulation.json, which score.py needs, and
to docs/simulation.md for people.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import product

import numpy as np
import pandas as pd
import psycopg

from shelfshock import load, model, study
from shelfshock.model import EFFECTS, MONTHS, Fit, Version, between
from shelfshock.paths import ROOT

SAVED = ROOT / "docs" / "simulation.json"
REPORT = ROOT / "docs" / "simulation.md"

SEED = 20261226
CALM_NOISE, LINK = 1.1, 0.3  # points a month; share carried over to the next month
VEGETABLE_NOISE = 9.0  # makes total food a little noisier than it was in calm months
REFERENCE = 2  # crisis months are twice as noisy as calm ones
LEVELS = (1, 2, 3)
RUNS, RANGE_RUNS = 2000, 20000
MAX_FALSE_WINNERS = 0.05
EXPECTED_FACTOR, FACTOR_TOLERANCE = 3.0, 0.3
MAX_BIAS, COVERAGE = 0.03, (0.93, 0.99)

# How an effect spreads over months 0 to 6.
FAST = np.array([0.30, 0.25, 0.15, 0.10, 0.10, 0.05, 0.05])
SLOW = np.array([0.05, 0.08, 0.12, 0.20, 0.20, 0.20, 0.15])
TRUTHS = {  # official effect, street effect
    "only the official dollar, 0.35": (0.35, 0.0),
    "only the street dollar, 0.35": (0.0, 0.35),
    "neither": (0.0, 0.0),
}
TIES = (0.35, 0.5, 0.7)
SPEEDS = {"both fast": (FAST, FAST), "both slow": (SLOW, SLOW), "street slower": (FAST, SLOW),
          "official slower": (SLOW, FAST)}


def lags(drivers: pd.DataFrame, column: str, count: int = 13) -> np.ndarray:
    moves = study.change(drivers[column])
    return np.column_stack([moves.shift(k).reindex(MONTHS) for k in range(count)])


def signal(drivers: pd.DataFrame, official: float, street: float, version: str = "raw",
           speeds: tuple[np.ndarray, np.ndarray] = (FAST, FAST)) -> np.ndarray:
    """The part of made-up prices that follows the dollars. No noise."""
    parts = ((official, "official", speeds[0]), (street, model.STREET[version], speeds[1]))
    return sum(size * lags(drivers, column, len(speed)) @ speed for size, column, speed in parts)


def noise(rng: np.random.Generator, runs: int, size: np.ndarray, link: float = LINK) -> np.ndarray:
    """Rows of made-up monthly noise. `size` is its standard deviation in each month."""
    warm_up = 40
    fresh = rng.standard_normal((runs, len(size) + warm_up))
    out = fresh.copy()
    for month in range(1, out.shape[1]):
        out[:, month] = link * out[:, month - 1] + math.sqrt(1 - link**2) * fresh[:, month]
    return out[:, warm_up:] * size


def level(times: float, where: np.ndarray | None = None) -> np.ndarray:
    """Noise relative to a calm month: `times` as much in the crisis months."""
    return np.where(model.crisis_months() if where is None else where, times, 1.0)


# --- ranges ------------------------------------------------------------------


def widening(drivers: pd.DataFrame, times: float = REFERENCE, link: float = LINK,
             length: int = model.BLOCK_MONTHS, runs: int = RANGE_RUNS) -> dict[str, float]:
    """For each effect, the factor that makes its range hold the true value in 95% of runs. Not rounded."""
    fit = Fit(drivers)
    needed = np.zeros(4)
    for official, street in ((0.35, 0.0), (0.0, 0.35), (0.175, 0.175), (0.0, 0.0)):
        prices = noise(np.random.default_rng(SEED), runs, CALM_NOISE * level(times), link)
        prices = prices + signal(drivers, official, street)
        true = np.array([official, street, official + street, street - official])
        miss = np.abs(fit.estimate(prices)[:, :4] - true) / fit.error(prices, length)[:, :4]
        needed = np.maximum(needed, np.quantile(miss, 0.95, axis=0))
    return dict(zip(EFFECTS, needed.tolist(), strict=True))


def round_up(factors: dict[str, float]) -> dict[str, float]:
    """Up to the next 0.05."""
    return {name: math.ceil(round(value * 20, 6)) / 20 for name, value in factors.items()}


def recovery(drivers: pd.DataFrame) -> dict[str, dict[str, float]]:
    """Average effects the model finds when 0.35 is put in. Noise averages out, so none is added."""
    fit = Fit(drivers)
    cases = {
        "only the official dollar, months 0 to 6": signal(drivers, 0.35, 0),
        "only the street dollar, months 0 to 6": signal(drivers, 0, 0.35),
        "only the official dollar, evenly over 12 months": 0.35 * lags(drivers, "official", 12).mean(axis=1),
        "only the street dollar, evenly over 12 months": 0.35 * lags(drivers, "street", 12).mean(axis=1),
    }
    return {
        name: dict(zip(EFFECTS, fit.estimate(prices)[:4].round(4).tolist(), strict=True))
        for name, prices in cases.items()
    }


def coverage(drivers: pd.DataFrame, factors: dict[str, float], runs: int = RANGE_RUNS) -> dict[str, dict[str, float]]:
    """Share of runs whose range holds the true value, under ordinary and awkward noise.

    Tried with an effect of 0.35 from either dollar. The lower share is returned.
    """
    fit = Fit(drivers)
    width = model.widths(factors, list(EFFECTS))
    rng = np.random.default_rng(SEED + 1)  # not the noise that set the factor

    def share(prices: np.ndarray) -> dict[str, float]:
        held = []
        for official, street in ((0.35, 0.0), (0.0, 0.35)):
            made_up = prices + signal(drivers, official, street)
            true = np.array([official, street, official + street, street - official])
            miss = np.abs(fit.estimate(made_up)[:, :4] - true)
            held.append((miss <= width * fit.error(made_up)[:, :4]).mean(axis=0))
        return dict(zip(EFFECTS, np.min(held, axis=0).round(4).tolist(), strict=True))

    def plain(size: np.ndarray, link: float = LINK) -> np.ndarray:
        return noise(rng, runs, CALM_NOISE * size, link)

    moves = pd.concat([study.change(drivers[d]) for d in ("official", "street")], axis=1).reindex(MONTHS)
    big_moves = (moves.abs().max(axis=1) > 5).to_numpy()
    shock = plain(level(2))
    shock[:, between("2024-02", "2024-02")] += rng.choice([-12.0, 12.0], (runs, 1))
    extreme = plain(level(2)) * rng.standard_t(4, (runs, len(MONTHS))) / math.sqrt(2)
    cases = {f"Crisis months {n} times as noisy" if n > 1 else "Crisis months as calm as others": plain(level(n))
             for n in (1, 2, 3, 4)}
    cases |= {
        "Stronger link between months (0.5)": plain(level(2), 0.5),
        "Only October 2022 to February 2024 noisy, 4 times": plain(level(4, between("2022-10", "2024-02"))),
        "Only November 2016 to May 2017 noisy, 4 times": plain(level(4, between("2016-11", "2017-05"))),
        "Only March to October 2024 noisy, 4 times": plain(level(4, between("2024-03", "2024-10"))),
        "Noise only in months with a big dollar move, 3 times": plain(level(3, big_moves)),
        "A one-month shock of 12 points in February 2024": shock,
        "Many small extreme months": extreme,
    }
    return {name: share(prices) for name, prices in cases.items()}


# --- the verdict ---------------------------------------------------------------


class Rule:
    """The whole verdict rule, with its period checks, for many made-up histories at once."""

    def __init__(self, drivers: pd.DataFrame, factors: dict[str, float]):
        self.factors = factors
        self.fits = {street: Fit(drivers, Version(street=street)) for street in model.STREET}
        self.periods = {
            street: [Fit(drivers, Version(street=street), ~between(*span)) for span in model.PERIODS.values()]
            for street in model.STREET
        }
        self.leads = Fit(drivers, Version(leads=True))

    def half(self, fit: Fit, prices: np.ndarray) -> np.ndarray:
        return model.widths(self.factors, fit.effects) * fit.error(prices)

    def ranges(self, fit: Fit, prices: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        middle, half = fit.estimate(prices), self.half(fit, prices)
        return middle - half, middle + half

    def __call__(self, core: np.ndarray, total: np.ndarray) -> dict[str, float]:
        def answers(prices):
            return [model.answer(*self.ranges(self.fits[street], prices)) for street in model.STREET]

        verdict = model.verdict(*answers(core), *answers(total))
        out = {name: float((verdict == name).mean()) for name in model.SENTENCES}
        fit = self.fits["raw"]
        low, _ = self.ranges(fit, core)
        out["combined above zero"] = float((low[:, 2] > 0).mean())
        half = self.half(fit, core)[:, :3].mean(axis=0)
        out |= {f"half range, {name}": round(float(v), 3) for name, v in zip(EFFECTS, half, strict=False)}

        dollar = model.named(verdict)
        fragile = np.zeros(len(core), bool)
        for name in ("official", "street"):
            rows = dollar == name
            for raw, corrected in zip(*self.periods.values(), strict=True):
                fragile[rows] |= model.is_fragile(name, raw.estimate(core[rows]), corrected.estimate(core[rows]))
        some = dollar != ""
        out["names or leans"] = float(some.mean())
        out["fragile when named"] = float(fragile[some].mean()) if some.sum() >= 30 else None

        low, _ = self.ranges(self.leads, core)
        for name in ("official", "street"):
            out[f"{name} leads, false alarm"] = float((low[:, self.leads.effects.index(f"{name} leads")] > 0).mean())
        return out


def cases() -> list[dict]:
    """Every made-up world the verdict rule is tried in."""
    out = []
    for street, times in product(model.STREET, LEVELS):
        world = {"true street rate": street, "crisis noise": times}
        out += [world | {"truth": name, "official effect": o, "street effect": s, "speed": speed}
                for (name, (o, s)), speed in product(TRUTHS.items(), ("both fast", "both slow"))
                if name != "neither" or speed == "both fast"]
        out += [world | {"truth": f"both equal, {both} together", "official effect": both / 2,
                         "street effect": both / 2, "speed": speed}
                for both, speed in product(TIES, SPEEDS)]
    return out


def verdicts(drivers: pd.DataFrame, factors: dict[str, float], runs: int = RUNS) -> list[dict]:
    rule = Rule(drivers, factors)
    before, after = study.VEGETABLE_WEIGHT
    weight = np.where(MONTHS < study.NEW_WEIGHTS, before, after)

    def one(numbered: tuple[int, dict]) -> dict:
        number, case = numbered
        rng = np.random.default_rng([SEED, number])
        true = signal(drivers, case["official effect"], case["street effect"], case["true street rate"],
                      SPEEDS[case["speed"]])
        size = level(case["crisis noise"])
        core = true + noise(rng, runs, CALM_NOISE * size)
        vegetables = true + noise(rng, runs, VEGETABLE_NOISE * size, link=0)
        return case | rule(core, (1 - weight) * core + weight * vegetables)

    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(one, enumerate(cases())))


# --- all of it -------------------------------------------------------------------


def fingerprint(drivers: pd.DataFrame) -> str:
    """Changes when an exchange rate, world price or date changes."""
    # Seven significant digits, so a harmless difference in the last digit does not count.
    text = drivers.loc["2013-06":"2026-11"].to_csv(float_format="%.7g")
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def run(drivers: pd.DataFrame, runs: int = RUNS, range_runs: int = RANGE_RUNS) -> dict:
    needed = {str(length): widening(drivers, length=length, runs=range_runs) for length in (3, 6, 12)}
    factors = {length: round_up(value) for length, value in needed.items()}
    own = factors[str(model.BLOCK_MONTHS)]
    out = {
        "seed": SEED,
        "runs": runs,
        "range runs": range_runs,
        "drivers": fingerprint(drivers),
        "factor needed, by block length": {
            length: {name: round(value, 3) for name, value in by_effect.items()} for length, by_effect in needed.items()
        },
        "factor, by block length": factors,
        "recovery": recovery(drivers),
        "coverage": coverage(drivers, own, range_runs),
        "verdicts": verdicts(drivers, own, runs),
    }
    return out | {"problems": problems(out)}


def false_winners(result: dict) -> float:
    """The most often a clear winner was named when both dollars mattered equally."""
    return max(case["street"] + case["official"] for case in equal(result))


def equal(result: dict) -> list[dict]:
    return [case for case in result["verdicts"] if case["truth"].startswith("both equal")]


def problems(result: dict) -> list[str]:
    """Every mark in docs/model_spec.md that the simulation misses."""
    out = []
    factor = max(result["factor, by block length"][str(model.BLOCK_MONTHS)].values())
    if abs(factor - EXPECTED_FACTOR) > FACTOR_TOLERANCE:
        out.append(f"the largest widening factor is {factor}, too far from {EXPECTED_FACTOR}")
    for name, own in (("only the official dollar, months 0 to 6", "official"),
                      ("only the street dollar, months 0 to 6", "street")):
        found = result["recovery"][name][own]
        if abs(found - 0.35) > MAX_BIAS:
            out.append(f"{name}: 0.35 was found as {found}")
    for name, share in result["coverage"][f"Crisis months {REFERENCE} times as noisy"].items():
        if not COVERAGE[0] <= share <= COVERAGE[1]:
            out.append(f"the {name} range holds the true value in {share:.1%} of runs")
    if false_winners(result) > MAX_FALSE_WINNERS:
        out.append(f"a clear winner is named in {false_winners(result):.1%} of runs with equal effects")
    return out


def main() -> int:
    try:
        with load.connect() as conn:
            drivers = study.drivers(conn)
    except psycopg.errors.UndefinedTable:
        print("Stopped. The database is empty. Run: uv run python -m shelfshock.run --all")
        return 1
    except (load.LoadRefused, psycopg.OperationalError) as why:
        print(f"Stopped. {why}")
        return 1
    result = run(drivers)
    SAVED.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    REPORT.write_text(report(result), encoding="utf-8", newline="\n")
    print(f"Widening factors {result['factor, by block length']['6']}. Results in docs/simulation.md")
    for problem in result["problems"]:
        print(f"  Missed: {problem}")
    return 1 if result["problems"] else 0


def percent(low: float, high: float | None = None) -> str:
    low, high = (f"{100 * v:.0f}" for v in (low, low if high is None else high))
    return f"{low}%" if low == high else f"{low}–{high}%"


def span(rows: list[dict], *names: str) -> str:
    """Smallest to largest share over some made-up worlds, with the named verdicts added up."""
    shares = [sum(row[name] for name in names) for row in rows if row[names[0]] is not None]
    return percent(min(shares), max(shares)) if shares else "–"


def report(result: dict) -> str:
    factors, needed = result["factor, by block length"], result["factor needed, by block length"]
    rows = result["verdicts"]
    lines = [
        "# What the model can and cannot find",
        "",
        "Written by `src/shelfshock/simulate.py`. Do not edit by hand.",
        "",
        "The exchange rates are real and the food prices are made up, so the right answer is known. "
        f"Each verdict case has {result['runs']:,} runs and each range case {result['range runs']:,}. "
        "The rules being tested are in [model_spec.md](model_spec.md).",
        "",
        "**Marks missed:** " + ("; ".join(result["problems"]) or "none") + ".",
        "",
        "## Ranges",
        "",
        "Widening factors, rounded up to the next 0.05. The main model uses blocks of six months.",
        "",
        "| Block length | " + " | ".join(name[0].upper() + name[1:] for name in EFFECTS) + " |",
        "|---|---|---|---|---|",
        *(f"| {length} months | " + " | ".join(f"{factors[length][name]:.2f} (needed {needed[length][name]:.2f})"
                                               for name in EFFECTS) + " |" for length in factors),
        "",
        "Lowest share of runs in which a range held the true value:",
        "",
        "| Made-up noise | Lowest share |",
        "|---|---|",
        *(f"| {name} | {percent(min(shares.values()))} |" for name, shares in result["coverage"].items()),
        "",
        "## A known effect of 0.35",
        "",
        "Average effects found:",
        "",
        "| Put in | Official | Street | Combined |",
        "|---|---|---|---|",
        *(f"| {name[0].upper() + name[1:]} | {e['official']:.2f} | {e['street']:.2f} | {e['combined']:.2f} |"
          for name, e in result["recovery"].items()),
        "",
        "## The verdict",
        "",
        f"With equal effects, a clear winner was named in at most **{100 * false_winners(result):.1f}%** of runs "
        f"(limit: {percent(MAX_FALSE_WINNERS)}).",
        "",
        "| True state | Crisis noise | Clear, right | Leans, right | Clear, wrong | Leans, wrong | Combined effect above zero |",
        "|---|---|---|---|---|---|---|",
    ]
    noise_names = {1: "same as calm", 2: "twice", 3: "three times"}
    for own, other in (("official", "street"), ("street", "official")):
        for times in LEVELS:
            some = [r for r in rows if r["truth"].startswith(f"only the {own}") and r["crisis noise"] == times]
            lines.append(
                f"| Only the {own} dollar, 0.35 | {noise_names[times]} | {span(some, own)} | {span(some, 'leans ' + own)} "
                f"| {span(some, other)} | {span(some, 'leans ' + other)} | {span(some, 'combined above zero')} |"
            )
    lines += ["", "| True state | Crisis noise | Both matter | Any clear winner | Leans street | Leans official | "
              "Cannot separate | Undecided |", "|---|---|---|---|---|---|---|---|"]
    for name in [*(f"both equal, {both} together" for both in TIES), "neither"]:
        for times in LEVELS:
            some = [r for r in rows if r["truth"] == name and r["crisis noise"] == times]
            title = "Neither dollar matters" if name == "neither" else name[0].upper() + name[1:]
            lines.append(
                f"| {title} | {noise_names[times]} | {span(some, 'both')} | {span(some, 'street', 'official')} "
                f"| {span(some, 'leans street')} | {span(some, 'leans official')} | {span(some, 'neither')} "
                f"| {span(some, 'undecided')} |"
            )
    alone = [r for r in rows if r["truth"].startswith("only")]
    twice = [r for r in rows if r["crisis noise"] == REFERENCE]
    half = {name: np.mean([r[f"half range, {name}"] for r in twice]) for name in EFFECTS[:3]}
    leads = [r[f"{name} leads, false alarm"] for r in rows for name in ("official", "street")]
    lines += [
        "",
        f"At twice the noise, the average range was ±{half['official']:.2f} for the official effect, "
        f"±{half['street']:.2f} for the street effect and ±{half['combined']:.2f} for the combined effect.",
        "",
        "## The warning signs",
        "",
        f"- The \"fragile\" tag marked {span(alone, 'fragile when named')} of verdicts that named a dollar when only "
        f"one mattered, and {span(equal(result), 'fragile when named')} when both mattered equally.",
        f"- The test of whether prices move first gave a false alarm in at most {100 * max(leads):.1f}% of runs.",
        "",
        "Two percentages show the lowest and highest result in that row: either version of the gold rate as the true "
        "street rate, and prices that follow the dollars quickly or slowly.",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    sys.exit(main())
