"""The pass-through model. Every choice here is fixed in docs/model_spec.md.

Monthly food price changes are explained by the changes in both dollars, world
prices, Ramadan, Eid and the season. This file only calculates. Real prices are
scored by score.py, and made-up prices by simulate.py.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from shelfshock.study import change

MONTHS = pd.period_range("2014-02", "2026-08", freq="M")
BLOCKS = ((0, 2), (3, 6))
EFFECTS = ("official", "street", "combined", "difference")
STREET = {"raw": "street", "corrected": "street_corrected"}
BLOCK_MONTHS = 6
CRISES = (("2016-03", "2017-08"), ("2022-03", "2024-09"))  # noisier months

# Checks that leave out some months of food prices.
PERIODS = {
    "without March to September 2016": ("2016-03", "2016-09"),
    "without November 2016 to June 2017": ("2016-11", "2017-06"),
    "without March to September 2022": ("2022-03", "2022-09"),
    "without October 2022 to August 2023": ("2022-10", "2023-08"),
    "without September 2023 to February 2024": ("2023-09", "2024-02"),
    "without March to October 2024": ("2024-03", "2024-10"),
    "without February 2024": ("2024-02", "2024-02"),
    "from October 2016": ("2014-02", "2016-09"),
}


def between(first: str, last: str) -> np.ndarray:
    """True for the model's months from `first` to `last`."""
    return np.asarray((MONTHS >= pd.Period(first, "M")) & (MONTHS <= pd.Period(last, "M")))


def crisis_months() -> np.ndarray:
    return np.logical_or.reduce([between(*span) for span in CRISES])


@dataclass(frozen=True)
class Version:
    """One way to set up the regression. The defaults are the main model."""

    street: str = "raw"
    dollars: tuple[str, ...] = ("official", "street")
    blocks: tuple[tuple[int, int], ...] = BLOCKS  # first and last month of each lag block
    month_dummies: bool = False
    diesel: bool = False
    leads: bool = False
    world: bool = True
    pull: float = 0.0  # months of evidence that both dollars have the same effect; only for predictions


def _sum_of_lags(moves: pd.Series, first: int, last: int, months: pd.PeriodIndex) -> np.ndarray:
    return sum(moves.shift(lag).reindex(months) for lag in range(first, last + 1)).to_numpy()


def design(drivers: pd.DataFrame, version: Version, months: pd.PeriodIndex = MONTHS) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The regression's terms by month, and how to add coefficients up to effects.

    A coefficient applies to every month of its block, so an effect counts it
    once for each month.
    """
    terms, effects = {}, {name: {} for name in version.dollars}
    early, leads = {}, {}
    for dollar in version.dollars:
        moves = change(drivers[STREET[version.street] if dollar == "street" else dollar])
        for first, last in version.blocks:
            name = f"{dollar} {first} to {last}"
            terms[name] = _sum_of_lags(moves, first, last, months)
            effects[dollar][name] = last - first + 1
            if last <= 2:
                early[name] = last - first + 1
        if version.leads:
            name = f"{dollar} next 3 months"
            terms[name] = _sum_of_lags(moves, -3, -1, months)
            leads[f"{dollar} leads"] = {name: 1}
    if len(version.dollars) == 2:
        official, street = effects["official"], effects["street"]
        effects["combined"] = official | street
        effects["difference"] = street | {name: -n for name, n in official.items()}
        effects["early"] = early  # the part of the combined effect in months 0 to 2
    effects |= leads
    if version.world:
        for first, last in BLOCKS:
            terms[f"world {first} to {last}"] = _sum_of_lags(change(drivers["world"]), first, last, months)
    if version.diesel:
        terms["diesel 0 to 2"] = _sum_of_lags(change(drivers["diesel"]), 0, 2, months)
    for name in ("ramadan", "eid"):
        terms[name] = drivers[name].diff().reindex(months).to_numpy()
    month = months.month.to_numpy()
    if version.month_dummies:
        terms |= {f"month {m}": (month == m).astype(float) for m in range(2, 13)}
    else:
        for waves in (1, 2):
            terms[f"sine {waves}"] = np.sin(2 * np.pi * waves * month / 12)
            terms[f"cosine {waves}"] = np.cos(2 * np.pi * waves * month / 12)
    terms["constant"] = np.ones(len(months))
    table = pd.DataFrame(terms, index=months)
    return table, pd.DataFrame(effects).T.reindex(columns=table.columns).fillna(0)


def _pulled(table: pd.DataFrame, version: Version) -> np.ndarray:
    """Least squares with extra evidence that the two dollars have the same effect.

    When both dollars moved together, the months alone cannot split the effect between them.
    `pull` counts as that many months in which the two coefficients of a block were seen to be equal.
    """
    x = table.to_numpy()
    size = table.std(ddof=0)
    extra = np.zeros((x.shape[1],) * 2)
    for first, last in version.blocks:
        names = [f"{dollar} {first} to {last}" for dollar in ("official", "street")]
        gap = np.zeros(x.shape[1])
        gap[table.columns.get_indexer(names)] = 1, -1
        extra += version.pull * np.outer(gap, gap) / (1 / size[names] ** 2).sum()
    return np.linalg.solve(x.T @ x + extra, x.T)


class Fit:
    """The regression for one version and one set of months.

    Everything that does not depend on food prices is worked out once. Prices
    are passed in afterwards, as one row of changes (one for each of `months`) or as many rows at once.
    """

    def __init__(self, drivers: pd.DataFrame, version: Version = Version(), use: np.ndarray | None = None,
                 months: pd.PeriodIndex = MONTHS):
        table, effects = design(drivers, version, months)
        known = table.notna().all(axis=1).to_numpy()
        self.use = known if use is None else known & np.asarray(use)
        x = table[self.use].to_numpy()
        if np.linalg.matrix_rank(x) < x.shape[1]:
            raise ValueError("some terms cannot be told apart in these months")
        solve = np.linalg.pinv(x) if not version.pull else _pulled(table[self.use], version)
        self.effects = list(effects.index)
        self.weights = effects.to_numpy() @ solve  # effects x months
        self.predict = table.to_numpy() @ solve  # turns the prices used into the change of every month in `months`
        self.leverage = np.einsum("ij,ji->i", x, solve)
        if self.leverage.max() > 1 - 1e-9:
            raise ValueError("one month alone decides a term")
        self._leftover = np.eye(len(x)) - x @ solve
        self._months = months[self.use]
        self._when = np.flatnonzero(self.use)  # places in the calendar, so blocks do not shift

    def estimate(self, prices: np.ndarray) -> np.ndarray:
        """Effects, in the order of `effects`."""
        return np.asarray(prices)[..., self.use] @ self.weights.T

    def residuals(self, prices: np.ndarray) -> np.ndarray:
        return np.asarray(prices)[..., self.use] @ self._leftover

    def _blocks(self, start: int, length: int) -> np.ndarray:
        number = (self._when + start) // length
        return (number[:, None] == np.arange(number.max() + 1)).astype(float)

    def error(self, prices: np.ndarray, length: int = BLOCK_MONTHS, weights: np.ndarray | None = None) -> np.ndarray:
        """Standard error of each effect, or of other weighted sums of the prices used.

        How much the effect varies when the residuals of each block of months
        keep or flip their sign together, averaged over the possible starts.
        """
        moved = self.residuals(prices) / (1 - self.leverage)
        total = 0.0
        for start in range(length):
            blocks = self._blocks(start, length)
            total = total + np.stack(
                [(((moved * w) @ blocks) ** 2).sum(axis=-1) for w in (self.weights if weights is None else weights)], axis=-1
            )
        return np.sqrt(total / length)

    def influence(self, prices: np.ndarray) -> pd.DataFrame:
        """How much each effect would change if one month were left out."""
        moved = self.residuals(prices) / (1 - self.leverage)
        return pd.DataFrame(-(self.weights * moved).T, index=self._months, columns=self.effects)

    def early_share(self, prices: np.ndarray, seed: int, draws: int = 2000) -> tuple[float, float, float]:
        """Share of the combined effect in months 0 to 2, with its 5th and 95th percentiles."""
        rng = np.random.default_rng(seed)
        rows = [self.effects.index("early"), self.effects.index("combined")]
        early, combined = self.estimate(prices)[rows]
        moved = self.residuals(prices) / (1 - self.leverage) * self.weights[rows]
        shares = []
        for start, times in enumerate(np.bincount(rng.integers(0, BLOCK_MONTHS, draws), minlength=BLOCK_MONTHS)):
            blocks = self._blocks(start, BLOCK_MONTHS)
            shift = rng.choice([-1.0, 1.0], (times, blocks.shape[1])) @ (moved @ blocks).T
            shares.append((early + shift[:, 0]) / (combined + shift[:, 1]))
        return early / combined, *np.percentile(np.concatenate(shares), [5, 95])


def noise(fit: Fit, prices: np.ndarray) -> tuple[float, float]:
    """How many times noisier crisis months were, and the link from month to month."""
    left = fit.residuals(prices)
    crisis = crisis_months()[fit.use]
    # The regression mixes the noise of calm and crisis months in its residuals.
    # Two equations, one for each kind of month, separate the two sizes again.
    kinds = np.stack([~crisis, crisis]).astype(float)
    calm, noisy = np.linalg.solve(kinds @ fit._leftover**2 @ kinds.T, kinds @ left**2)
    calm = max(calm, 1e-12)
    even = left / np.sqrt(1 - fit.leverage) / np.sqrt(np.where(crisis, max(noisy, 1e-12), calm))
    next_to = np.diff(np.flatnonzero(fit.use)) == 1
    return float(np.sqrt(max(noisy, 0) / calm)), float((even[1:] * even[:-1])[next_to].mean())


def widths(factors: dict[str, float], effects: list[str]) -> np.ndarray:
    """The widening factor of each effect. Terms without their own, such as leads, get the largest."""
    return np.array([factors.get(name, max(factors.values())) for name in effects])


# --- the verdict -------------------------------------------------------------

SENTENCES = {
    "both": "Both matter",
    "street": "Prices moved with the street dollar",
    "official": "Prices moved with the official dollar",
    "leans street": "Leans towards the street dollar",
    "leans official": "Leans towards the official dollar",
    "neither": "The data cannot separate them",
    "undecided": "Undecided",
}


def answer(low: np.ndarray, high: np.ndarray) -> np.ndarray:
    """The answer for one street version. The last axis follows EFFECTS."""
    official, street = low[..., 0] > 0, low[..., 1] > 0
    larger_street, larger_official = low[..., 3] > 0, high[..., 3] < 0
    return np.select(
        [official & street, street & larger_street, official & larger_official, street, official],
        ["both", "street", "official", "leans street", "leans official"],
        "neither",
    )


def named(verdict: np.ndarray) -> np.ndarray:
    """The dollar that an answer names or leans towards, or an empty text."""
    return np.where(
        np.isin(verdict, ["street", "leans street"]),
        "street",
        np.where(np.isin(verdict, ["official", "leans official"]), "official", ""),
    )


def verdict(raw: np.ndarray, corrected: np.ndarray, total_raw: np.ndarray, total_corrected: np.ndarray):
    """Join the answers of both street versions, then let total food object."""

    def join(a, b):
        dollar = named(a)
        leans = np.char.add("leans ", dollar)
        same_dollar = (dollar != "") & (dollar == named(b))
        return np.where(a == b, a, np.where(same_dollar, leans, "undecided"))

    main, total = join(raw, corrected), join(total_raw, total_corrected)
    objects = (named(main) != "") & (named(total) != "") & (named(main) != named(total))
    return np.where(objects, "undecided", main)


def is_fragile(dollar: str, raw: np.ndarray, corrected: np.ndarray) -> np.ndarray:
    """True where the other dollar has the larger effect in a check, with both versions of the street rate.

    `raw` and `corrected` hold estimates from the same check. Their last axis follows EFFECTS.
    """
    own = EFFECTS.index(dollar)
    return (raw[..., 1 - own] > raw[..., own]) & (corrected[..., 1 - own] > corrected[..., own])


def price_rise(dollar_rise: float, effect: float) -> float:
    """Rise in food prices for a rise in pounds per dollar. Both are shares: 0.1 is 10%."""
    return (1 + dollar_rise) ** effect - 1
