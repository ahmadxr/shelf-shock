"""Run the model on the real food prices, with every check, and save the results.

Run:  uv run python -m shelfshock.score

The rules are in docs/model_spec.md. This refuses to run until the simulation
has passed with the same exchange rates and the code is committed, so every
saved number can be traced to a code version and to the files behind it.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from dataclasses import replace

import numpy as np
import pandas as pd
import psycopg

from shelfshock import load, model, simulate, study
from shelfshock.model import BLOCKS, EFFECTS, MONTHS, Fit, Version, between
from shelfshock.paths import ROOT
from shelfshock.study import Group

MAIN, TOTAL = "food without vegetables", "total food"
EARLY = "share in months 0 to 2"
REVIEW = 0.8
MOST_NOISE, MOST_LINK = 4.0, 0.3  # beyond these the widening factor is worked out again
STRATEGIC = ("imported", "made_from_imports", "government_influenced")  # hold goods on the 2024 list
COLUMNS = ["outcome", "street_version", "check_name", "effect", "estimate", "std_error",
           "widening_factor", "low", "high", "months"]


class ScoreRefused(Exception):
    """Something the rules ask for has not been done yet."""


def outcomes(conn: psycopg.Connection) -> tuple[dict[str, Group], dict[str, Group]]:
    """What the model explains, and the same main outcome with other vegetable weights."""
    index, items = study.index_changes(conn), study.item_groups(conn)
    main = study.without_vegetables(index["total"], index["vegetables"])
    world = study.drivers(conn)["world"]
    groups = {MAIN: Group(main, world), TOTAL: Group(index["total"], world)}
    groups |= {name: Group(index[name], world) for name in index if name != "total"}
    # The same word can name an index group and an item group, so item groups are marked.
    groups |= {f"items: {name}": group for name, group in items.items()}
    groups["items: imported minus local"] = Group(items["imported"].outcome - items["local"].outcome, world)
    weights = {
        f"vegetable weight {shift:+.2f}": Group(
            study.without_vegetables(index["total"], index["vegetables"], shift), world
        )
        for shift in (-0.03, 0.03)
    }
    return groups, weights


class Scorer:
    def __init__(self, drivers: pd.DataFrame, simulation: dict):
        self.drivers = drivers
        self.seed = simulation["seed"]
        self.factors = {int(k): v for k, v in simulation["factor, by block length"].items()}
        self.rows: list[tuple] = []

    def fit(self, group: Group, version: Version, use: np.ndarray | None = None) -> tuple[Fit, np.ndarray]:
        prices = group.outcome.reindex(MONTHS).to_numpy(dtype=float)
        known = ~np.isnan(prices)
        drivers = self.drivers if group.world is None else self.drivers.assign(world=group.world)
        version = replace(version, world=group.world is not None)
        return Fit(drivers, version, known if use is None else known & use), prices

    def score(self, name: str, group: Group, version: Version = Version(), check: str = "main",
              use: np.ndarray | None = None, length: int = model.BLOCK_MONTHS) -> pd.DataFrame:
        """Work out one model, keep its rows, and return them by effect."""
        fit, prices = self.fit(group, version, use)
        table = pd.DataFrame({"estimate": fit.estimate(prices), "std_error": fit.error(prices, length)}, fit.effects)
        table["factor"] = model.widths(self.factors[length], fit.effects)
        table["low"] = table["estimate"] - table["factor"] * table["std_error"]
        table["high"] = table["estimate"] + table["factor"] * table["std_error"]
        table = table.drop("early", errors="ignore")
        if check == "main":
            clear = table.loc["combined", "low"] > 0 or table.loc["combined", "high"] < 0
            share = fit.early_share(prices, self.seed) if clear else (np.nan,) * 3
            table.loc[EARLY] = [share[0], np.nan, np.nan, share[1], share[2]]
        street = version.street if "street" in version.dollars else "none"
        self.rows += [
            (name, street, check, effect, *map(float, values), int(fit.use.sum()))
            for effect, values in zip(table.index, table.to_numpy(), strict=True)
        ]
        return table

    def widen_if_noisy(self, main: Group) -> tuple[float, float]:
        """Measure the noise of the main model. More than the simulation allowed for means wider ranges."""
        found = [model.noise(*self.fit(main, Version(street=street))) for street in model.STREET]
        times, link = (max(values) for values in zip(*found, strict=True))
        if times > MOST_NOISE or link > MOST_LINK:
            for length, old in self.factors.items():
                new = simulate.round_up(simulate.widening(self.drivers, times, min(max(link, 0), 0.9), length))
                self.factors[length] = {effect: max(value, new[effect]) for effect, value in old.items()}
        return times, link


def _checks(scorer: Scorer, groups: dict[str, Group], weights: dict[str, Group]) -> dict[str, pd.DataFrame]:
    """Every check in docs/model_spec.md. Returns the period checks and the leads, by street version."""
    main = groups[MAIN]
    kept = {}
    for street in model.STREET:
        version = Version(street=street)
        for name, months in model.PERIODS.items():
            kept[street, name] = scorer.score(MAIN, main, version, name, use=~between(*months))
        single = tuple((lag, lag) for lag in range(7))
        scorer.score(MAIN, main, replace(version, blocks=single), "seven monthly coefficients")
        scorer.score(MAIN, main, replace(version, month_dummies=True), "month dummies")
        scorer.score(MAIN, main, replace(version, diesel=True), "with the diesel price")
        for length in (3, 12):
            scorer.score(MAIN, main, version, f"blocks of {length} months", length=length)
        for name, group in weights.items():
            scorer.score(MAIN, group, version, name)
        for blocks, months in ((BLOCKS, 6), ((*BLOCKS, (7, 9)), 9), ((*BLOCKS, (7, 12)), 12)):
            alone = replace(version, dollars=("street",), blocks=blocks)
            scorer.score(MAIN, main, alone, f"street dollar alone, {months} months")
        kept[street, "leads"] = scorer.score(MAIN, main, replace(version, leads=True), "do prices move first")
        for name in STRATEGIC:
            scorer.score(f"items: {name}", groups[f"items: {name}"], version, "without January to June 2024",
                         use=~between("2024-01", "2024-06"))
    for blocks, months in ((BLOCKS, 6), ((*BLOCKS, (7, 9)), 9), ((*BLOCKS, (7, 12)), 12)):
        alone = Version(dollars=("official",), blocks=blocks)
        scorer.score(MAIN, main, alone, f"official dollar alone, {months} months")
    return kept


def evaluate(drivers: pd.DataFrame, groups: dict[str, Group], weights: dict[str, Group],
             simulation: dict) -> tuple[pd.DataFrame, dict]:
    """All results as rows, and a summary with the verdict. Reads and writes nothing."""
    scorer = Scorer(drivers, simulation)
    times, link = scorer.widen_if_noisy(groups[MAIN])
    main = {
        (name, street): scorer.score(name, group, Version(street=street))
        for name, group in groups.items()
        for street in model.STREET
    }
    kept = _checks(scorer, groups, weights)

    ranges = {key: tuple(table.loc[list(EFFECTS), side].to_numpy() for side in ("low", "high"))
              for key, table in main.items() if key[0] in (MAIN, TOTAL)}
    answers = {f"{name}, {street} gold": str(model.answer(*ranges[name, street])) for name, street in ranges}
    verdict = str(model.verdict(*(model.answer(*ranges[name, street])
                                  for name in (MAIN, TOTAL) for street in model.STREET)))
    dollar = str(model.named(np.array(verdict)))

    fragile = [
        name for name in model.PERIODS
        if dollar and model.is_fragile(dollar, *(kept[street, name].loc[list(EFFECTS), "estimate"].to_numpy()
                                                 for street in model.STREET))
    ]
    first = [f"{name} dollar, {street} gold" for street in model.STREET for name in ("official", "street")
             if kept[street, "leads"].loc[f"{name} leads", "low"] > 0]

    review = {}
    for (name, street), table in main.items():
        for effect in EFFECTS[:3]:
            if table.loc[effect, "estimate"] > REVIEW:
                fit, prices = scorer.fit(groups[name], Version(street=street))
                pull = fit.influence(prices)[effect]
                top = pull.loc[pull.abs().nlargest(3).index]
                review[f"{name}, {street} gold, {effect}"] = {str(m): round(v, 3) for m, v in top.items()}
    summary = {
        "verdict": model.SENTENCES[verdict],
        "answers": {name: model.SENTENCES[text] for name, text in answers.items()},
        "fragile": fragile,
        "prices moved first": first,
        "review, change if the month is left out": review,
        "crisis noise": round(times, 2),
        "noise link": round(link, 2),
        "factors": {str(length): factor for length, factor in scorer.factors.items()},
    }
    return pd.DataFrame(scorer.rows, columns=COLUMNS), summary


# --- where the numbers come from ----------------------------------------------


def code_version() -> str:
    """The commit. Refuses when a file that can change a result is not committed."""
    def git(*words: str) -> str:
        return subprocess.run(["git", *words], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()

    files = ("src", "sql", "data/reference", "docs/simulation.json", "docs/model_spec.md", "uv.lock")
    changed = git("status", "--porcelain", "--", *files)
    if changed:
        raise ScoreRefused(f"These files are not committed:\n{changed}")
    return git("rev-parse", "--short=12", "HEAD")


def data_version(conn: psycopg.Connection) -> str:
    """Changes when any loaded file changes."""
    rows = conn.execute("select path, sha256 from raw.source_file order by path collate \"C\"").fetchall()
    return hashlib.sha256(repr(rows).encode()).hexdigest()[:12]


def check_simulation(simulation: dict, drivers: pd.DataFrame) -> None:
    if simulation["problems"]:
        raise ScoreRefused(f"The simulation missed a mark: {'; '.join(simulation['problems'])}")
    if simulation["drivers"] != simulate.fingerprint(drivers):
        raise ScoreRefused("The exchange rates changed since the simulation. Run shelfshock.simulate again.")


def save(conn: psycopg.Connection, rows: pd.DataFrame, summary: dict, code: str, seed: int) -> str:
    """Store one run and return its ID. The same code, files and seed give the same ID."""
    data = data_version(conn)
    run_id = hashlib.sha256(f"{code} {data} {seed}".encode()).hexdigest()[:12]
    conn.execute((load.SQL / "04_results.sql").read_text(encoding="utf-8"))
    conn.execute("delete from results.model_run where run_id = %s", [run_id])
    conn.execute(
        "insert into results.model_run (run_id, code_version, data_version, seed, "
        "crisis_noise, noise_link, verdict, details) values (%s, %s, %s, %s, %s, %s, %s, %s)",
        [run_id, code, data, seed, summary["crisis noise"], summary["noise link"],
         summary["verdict"], json.dumps(summary)],
    )
    with conn.cursor().copy("copy results.fct_model_result from stdin") as copy:
        for row in rows.itertuples(index=False):
            copy.write_row([run_id, *(None if pd.isna(value) else value for value in row)])
    return run_id


def main() -> int:
    try:
        code = code_version()
        if not simulate.SAVED.exists():
            raise ScoreRefused("docs/simulation.json is missing. Run shelfshock.simulate first.")
        simulation = json.loads(simulate.SAVED.read_text(encoding="utf-8"))
        with load.connect() as conn:
            drivers = study.drivers(conn)
            check_simulation(simulation, drivers)
            rows, summary = evaluate(drivers, *outcomes(conn), simulation)
            run_id = save(conn, rows, summary, code, simulation["seed"])
    except psycopg.errors.UndefinedTable:
        print("Stopped. The database is empty. Run: uv run python -m shelfshock.run --all")
        return 1
    except (ScoreRefused, load.LoadRefused, psycopg.OperationalError) as why:
        print(f"Stopped. {why}")
        return 1
    print(f"Run {run_id}: {len(rows)} results saved to results.fct_model_result")
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    print(rows[rows["check_name"] == "main"].round(2).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
