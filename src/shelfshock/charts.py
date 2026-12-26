"""Draw the event-study charts from the marts.

Run:  uv run python -m shelfshock.charts      (writes docs/charts/)

The charts describe what moved, when, and next to which dollar. They do not
estimate how much of a price change the dollar caused. Every number printed on
a chart is calculated here from the database.
"""

from __future__ import annotations

import sys
import textwrap

import matplotlib

matplotlib.use("Agg")

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import psycopg
from matplotlib.lines import Line2D

from shelfshock import gold_check, load, m0, sources, study
from shelfshock.paths import ROOT

OUT = ROOT / "docs" / "charts"

# Each series keeps its color on every chart. The three colors were checked for
# color-blind readers; two are pale, so lines are always named in dark text too.
COLOR = {"food": "#257de0", "street": "#f47230", "official": "#00b894"}
NAME = {"food": "Food prices", "street": "Street dollar", "official": "Official dollar"}
INK, MUTED, GRID, BASE, SHADE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#f3f3f3"

BEFORE, AFTER = 3, 12  # months drawn on each side of a devaluation
FLAT = (pd.Period("2023-03", "M"), pd.Period("2024-02", "M"))  # official rate does not move
CRISIS = (pd.Period("2022-02", "M"), pd.Period("2025-02", "M"))  # both dollars agree at each end
FLOAT = pd.Period("2024-03", "M")  # the bank rate is freed
MAIN = (pd.Period("2023-01", "M"), pd.Period("2024-12", "M"))
GROUPS = ["bread", "oils", "dairy_eggs", "meat", "sugar", "vegetables"]
EXPOSURE = {
    "imported": "Mostly imported",
    "made_from_imports": "Made from imports",
    "government_influenced": "Government-influenced",
    "local": "Local vegetables",
}
SHORT = {  # labels in the database that are longer than a chart needs
    "Imported frozen beef": "Frozen beef",
    "Whole lentils": "Lentils",
    "Dry fava beans": "Fava beans",
    "Tea (packet)": "Tea",
    "Pasta (unpacked)": "Pasta",
    "Wheat flour 72% (unpacked)": "Wheat flour",
    "Farm chicken": "Chicken",
    "Sugar (packed)": "Sugar",
    "Rice (unpacked)": "Rice",
    "Sugar, jam, honey and sweets": "Sugar and sweets",
}
SOURCE = "Sources: CAPMAS, IMF, World Bank, Gramaty (CC BY 4.0). More: docs/charts/README.md"


# --- numbers ---------------------------------------------------------------


def monthly(conn: psycopg.Connection) -> pd.DataFrame:
    """One row per month: both dollars, total food and every food group."""
    fx = study.table(conn, "select month, official::float, street::float from marts.fct_fx_monthly")
    fx = fx.set_index("month")
    fx.index = pd.PeriodIndex(fx.index.astype(str), freq="M")
    cpi = study.table(conn, "select month, food_group, level::float from marts.fct_cpi_monthly")
    return fx.join(study.by_month(cpi)).rename(columns={"total": "food"}).sort_index()


def item_prices(conn: psycopg.Connection) -> pd.DataFrame:
    """One row per item, one column per month, with label and exposure in the index."""
    rows = study.table(
        conn,
        "select exposure, label, month, price::float from marts.fct_price_monthly "
        "join marts.dim_item using (item)",
    )
    table = rows.pivot(index=["exposure", "label"], columns="month", values="price")
    table.columns = pd.PeriodIndex(table.columns.astype(str), freq="M")
    return table


def change(series: pd.Series, start: pd.Period, end: pd.Period) -> float:
    """Percentage change between two months."""
    return 100 * (series[end] / series[start] - 1)


def window(table: pd.DataFrame, event: pd.Period, next_event: pd.Period | None) -> pd.DataFrame:
    """Months around a devaluation, with the month before it equal to 100.

    The window stops before the next devaluation, so two never share a panel.
    """
    end = event + AFTER
    if next_event is not None:
        end = min(end, next_event - 1)
    part = 100 * table.loc[event - BEFORE : end] / table.loc[event - 1]
    part.index = [(m - event).n for m in part.index]
    return part


def windows(table: pd.DataFrame) -> list[tuple[str, pd.Period, pd.DataFrame]]:
    events = sources.reference("events")
    months = [pd.Period(m, "M") for m in events["event"]]
    return [
        (name, month, window(table, month, following))
        for name, month, following in zip(events["name"], months, [*months[1:], None], strict=True)
    ]


def spread(values: list[float], gap: float) -> list[float]:
    """Move label positions apart until neighbours are at least `gap` apart."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    placed = [float(values[i]) for i in order]
    for _ in range(100):
        for a in range(len(placed) - 1):
            short = gap - (placed[a + 1] - placed[a])
            if short > 1e-6:
                placed[a] -= short / 2
                placed[a + 1] += short / 2
    out = [0.0] * len(values)
    for position, i in zip(placed, order, strict=True):
        out[i] = position
    return out


def signed(percent: float) -> str:
    rounded = round(percent)
    return "0%" if rounded == 0 else f"{rounded:+d}%".replace("-", "−")


# --- drawing ---------------------------------------------------------------
#
# Sized for a README about 850 pixels wide: a figure is 10 inches wide and no
# text is smaller than 11 points. Details that do not fit go in docs/charts/README.md.


def _middle(months: pd.PeriodIndex) -> list[pd.Timestamp]:
    """Monthly averages are drawn on the 15th, so the float on 6 March 2024 falls between two points."""
    return [pd.Timestamp(m.year, m.month, 15) for m in months]


def _style() -> None:
    plt.rcParams.update(
        {
            "font.family": ["Segoe UI", "DejaVu Sans"],
            "font.size": 13,
            "text.color": INK,
            "axes.edgecolor": BASE,
            "axes.labelcolor": MUTED,
            "xtick.color": MUTED,
            "ytick.color": MUTED,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "axes.axisbelow": True,
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "lines.linewidth": 2.6,
            "lines.solid_capstyle": "round",
            "lines.solid_joinstyle": "round",
            "savefig.dpi": 170,
            "figure.facecolor": "white",
        }
    )


def _page(height: float, title: str, subtitle: str, note: str) -> plt.Figure:
    """A 10-inch wide page with a title, one line under it, and a short note at the bottom."""
    fig = plt.figure(figsize=(10, height))
    fig.text(0.03, 1 - 0.18 / height, title, fontsize=20, weight="bold", va="top", linespacing=1.2)
    lines = title.count("\n") + 1
    fig.text(0.03, 1 - (0.28 + 0.36 * lines) / height, subtitle, fontsize=13.5, color=MUTED, va="top")
    fig.text(0.03, 0.12 / height, f"{note}\n{SOURCE}", fontsize=11, color=MUTED, va="bottom", linespacing=1.45)
    return fig


def _axes(fig: plt.Figure, left: float, top: float, width: float, height: float, **options) -> plt.Axes:
    """Axes placed in inches from the left and the top of the page."""
    w, h = fig.get_size_inches()
    return fig.add_axes((left / w, 1 - (top + height) / h, width / w, height / h), **options)


def _legend(fig: plt.Figure, top: float, food: str = NAME["food"]) -> None:
    names = NAME | {"food": food}
    keys = [Line2D([], [], color=COLOR[k], lw=4, label=names[k]) for k in COLOR]
    fig.legend(
        handles=keys, loc="upper left", ncols=3, frameon=False, fontsize=13, handlelength=1.3,
        bbox_to_anchor=(0.026, 1 - top / fig.get_figheight()), columnspacing=2, borderaxespad=0,
    )


def _save(fig: plt.Figure, name: str) -> None:
    path = OUT / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, metadata={"Software": None})
    plt.close(fig)
    print(f"  {path.relative_to(OUT).as_posix()}")


def which_dollar(table: pd.DataFrame) -> None:
    """Main chart: the year when the two dollars disagreed, and the months after the float."""
    start, end = FLAT
    data = table.loc[MAIN[0] : MAIN[1]]
    x = _middle(data.index)
    left, float_day, right = pd.Timestamp("2023-03-01"), pd.Timestamp("2024-03-06"), pd.Timestamp("2024-12-31")

    fig = _page(
        9.7,
        "Egypt's food prices kept rising\nwhile the official dollar stood still",
        "The street dollar, the price people pay outside the banks, rose at the same time.",
        "Moving together is not proof of cause: food may also have been reacting late to earlier devaluations.\n"
        "The street line is worked out from gold prices and is too high in spring 2023.",
    )
    cards = _axes(fig, 0.75, 1.45, 8.95, 1.55)
    top = _axes(fig, 0.75, 3.5, 8.95, 2.75)
    low = _axes(fig, 0.75, 6.8, 8.95, 1.55)
    for ax in (cards, top, low):
        ax.set_xlim(pd.Timestamp("2023-01-01"), right)
        ax.axvspan(left, float_day, color=SHADE, zorder=0, lw=0)

    # The answer in numbers, above the months it belongs to.
    cards.axis("off")
    cards.set_ylim(0, 1)
    phases = [
        (left, float_day, "Official dollar frozen", "March 2023 to February 2024", start, end),
        (float_day, right, "After the pound was floated", "February to December 2024", end, MAIN[1]),
    ]
    for a, b, head, months, first, last in phases:
        a, b = mdates.date2num([a, b])
        inset, step = 9, (b - a) / 3
        cards.text(a + inset, 0.94, head, fontsize=14, weight="bold", va="top")
        cards.text(a + inset, 0.765, months, fontsize=11.5, color=MUTED, va="top")
        for i, key in enumerate(("official", "street", "food")):
            at = a + inset + i * step
            cards.text(at, 0.27, signed(change(table[key], first, last)), fontsize=23, weight="bold")
            cards.text(at, 0.125, NAME[key], fontsize=11.5)
            cards.plot([at, at + step * 0.8], [0.055, 0.055], color=COLOR[key], lw=4, solid_capstyle="butt")

    for key in ("official", "street"):
        top.plot(x, data[key], color=COLOR[key], zorder=3)
    quotes = gold_check.press()
    quotes = quotes.groupby(quotes.index.to_period("M")).mean().loc[MAIN[0] : MAIN[1]]
    top.scatter(
        _middle(quotes.index), quotes, s=34, zorder=4, facecolor="white", edgecolor=COLOR["street"], linewidth=1.5
    )
    top.set_ylim(0, 70)
    top.set_yticks(range(0, 61, 20))
    top.set_title("Pounds needed to buy one US dollar", loc="left", fontsize=14, weight="bold", pad=8)
    top.text(pd.Timestamp("2023-08-15"), 23.5, "Official dollar", ha="center")
    top.text(pd.Timestamp("2023-07-25"), 53, "Street dollar", ha="center")
    top.text(pd.Timestamp("2023-07-25"), 47.5, "dots: rates quoted in the press", ha="center", fontsize=11, color=MUTED)
    _points(top, data["official"], [(end, (0, -20), "center")])
    _points(top, data["street"], [(end, (8, 5), "left")])
    top.text(pd.Timestamp("2024-09-01"), 38.5, "Both about 50", ha="center", weight="bold")

    food = 100 * data["food"] / table["food"][start]
    low.plot(x, food, color=COLOR["food"], zorder=3)
    low.set_ylim(75, 160)
    low.set_yticks([100, 120, 140])
    low.set_title("Cost of food that was 100 pounds in March 2023", loc="left", fontsize=14, weight="bold", pad=8)
    _points(low, food, [(start, (4, -20), "left"), (end, (-6, 9), "right"), (MAIN[1], (0, -21), "right")])

    top.tick_params(labelbottom=False)
    low.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10), bymonthday=15))
    top.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10), bymonthday=15))
    low.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    _save(fig, "1_which_dollar")


def _points(ax: plt.Axes, series: pd.Series, labels: list[tuple[pd.Period, tuple[int, int], str]]) -> None:
    """Mark a few months with a dot and the value in pounds."""
    for month, shift, side in labels:
        at = (_middle([month])[0], series[month])
        ax.scatter(*at, s=60, color=INK, edgecolor="white", linewidth=1.5, zorder=5)
        ax.annotate(
            f"{series[month]:.0f}", at, xytext=shift, textcoords="offset points", ha=side, weight="bold", zorder=6
        )


def _paths(ax: plt.Axes, part: pd.DataFrame, food: str) -> None:
    """Percentage change from the month before the devaluation. Food is the thick line."""
    ax.axvline(0, color=BASE, lw=1, zorder=1)
    ax.axhline(0, color=MUTED, lw=1, zorder=2)
    for key in ("official", "street", "food"):
        ax.plot(
            part.index, part[food if key == "food" else key] - 100, color=COLOR[key], zorder=3,
            lw=3.4 if key == "food" else 2,
        )
    ax.set_xlim(-BEFORE, AFTER)
    ax.set_xticks([0, 6, 12])
    ax.set_ylim(-35, 125)
    ax.set_yticks([0, 50, 100])
    ax.yaxis.set_major_formatter(lambda v, _: signed(v))


def devaluations(panels: list[tuple[str, pd.Period, pd.DataFrame]]) -> None:
    """Total food beside both dollars around each devaluation."""
    fig = _page(
        12.2,
        "Food rose after every devaluation,\nbut by very different amounts",
        "Change since the month before each devaluation. The pound was devalued in month 0.",
        "Food also rose in most years without a devaluation, so not all of each rise comes from the dollar.\n"
        "The street line is worked out from gold prices and is too high in spring 2023 (October 2022, months 5 to 8).",
    )
    _legend(fig, 1.65)
    spots = [(0.85, 2.65), (5.55, 2.65), (0.85, 5.75), (5.55, 5.75), (0.85, 8.85)]
    for (left, top), (name, _, part) in zip(spots, panels, strict=True):
        ax = _axes(fig, left, top, 2.9, 2.05)
        _paths(ax, part, "food")
        last = part.index[-1]
        ends = [part[k].iloc[-1] - 100 for k in COLOR]
        for key, value, place in zip(COLOR, ends, spread(ends, 16), strict=True):
            ax.scatter(last, value, s=48, color=COLOR[key], edgecolor="white", linewidth=1.3, zorder=4, clip_on=False)
            ax.annotate(
                f"{NAME[key].split()[0]} {signed(value)}", (last, value), xytext=(last + 0.8, place), va="center",
                fontsize=12.5, weight="bold" if key == "food" else "normal", annotation_clip=False,
                arrowprops={"arrowstyle": "-", "color": BASE, "lw": 0.8, "shrinkA": 0, "shrinkB": 4},
            )
        ax.set_title(name, loc="left", fontsize=15, weight="bold", pad=8)
        ax.set_xticklabels(["0", "6", "12 months"])
    fig.text(
        0.555, 1 - 8.6 / 12.2,
        "Good to know",
        fontsize=15, weight="bold", va="top",
    )
    fig.text(
        0.555, 1 - 8.98 / 12.2,
        "The street dollar is the price people pay\noutside the banks.\n\n"
        "March 2016 and March 2022 end early,\nwhere the next devaluation begins.\n\n"
        "October 2022 had a second step\nin January 2023 (month 3).",
        fontsize=12.5, color=MUTED, va="top", linespacing=1.4,
    )
    _save(fig, "2_five_devaluations")


def food_groups(table: pd.DataFrame, labels: dict[str, str]) -> None:
    """One card per food: how many times the price multiplied, and the path in pounds."""
    start, end = CRISIS
    pounds = 100 * table.loc[start:end] / table.loc[start]
    times = pounds.loc[end] / 100
    shocks = [m for m in (pd.Period(e, "M") for e in sources.reference("events")["event"]) if start < m <= end]

    fig = _page(
        11.2,
        "How much did each food go up?",
        "February 2022 to February 2025. 2.8× means the price is 2.8 times what it was",
        "Each chart follows food that cost 100 pounds in February 2022. Dotted lines are the devaluations of\n"
        "March 2022, October 2022 and March 2024. The biggest jump is the largest rise in a single month.",
    )
    strip = _axes(fig, 0.3, 1.2, 9.4, 0.72)
    strip.set_facecolor(SHADE)
    strip.set(xticks=[], yticks=[], xlim=(0, 9.4), ylim=(0, 1))
    strip.spines["bottom"].set_visible(False)
    for x, gap, name, key in ((0.18, 1.0, "All food", "food"), (3.38, 1.6, "One US dollar", "official")):
        strip.text(x, 0.5, name, va="center", fontsize=14)
        strip.text(x + gap, 0.47, f"{times[key]:.1f}×", va="center", fontsize=22, weight="bold")

    width, height = 3.0, 3.88
    for i, group in enumerate(sorted(GROUPS, key=lambda g: times[g], reverse=True)):
        left, top = 0.3 + (i % 3) * 3.2, 2.12 + (i // 3) * (height + 0.2)
        card = _axes(fig, left, top, width, height)
        card.set(xticks=[], yticks=[], xlim=(0, width), ylim=(height, 0))  # inches from the top left
        for side in card.spines.values():
            side.set(visible=True, color=GRID)
        jump = pounds[group].pct_change(fill_method=None)
        card.text(0.18, 0.18, SHORT.get(labels[group], labels[group]), va="top", fontsize=14, weight="bold")
        card.text(0.18, 0.43, f"{times[group]:.1f}×", va="top", fontsize=32, weight="bold")
        card.text(0.18, 1.18, f"100 pounds became {pounds[group][end]:.0f}", va="center", fontsize=12)
        card.text(0.18, 1.5, "Price in pounds", va="center", fontsize=11, color=MUTED)
        card.text(
            0.18, height - 0.2, f"Biggest jump: {signed(100 * jump.max())} in {jump.idxmax().strftime('%b %Y')}",
            va="center", fontsize=11, color=MUTED,
        )

        ax = _axes(fig, left + 0.52, top + 1.73, width - 0.76, 1.32)
        x = range(len(pounds))
        for shock in shocks:
            ax.axvline((shock - start).n - 0.3, color=MUTED, lw=1, ls=(0, (1.5, 2.5)), zorder=2)
        ax.fill_between(x, 0, pounds[group], color=COLOR["food"], alpha=0.12, lw=0, zorder=1)
        ax.plot(x, pounds[group], color=COLOR["food"], lw=2.4, zorder=3, clip_on=False)
        ax.scatter(x[-1], pounds[group][end], s=42, color=COLOR["food"], edgecolor="white", lw=1.2, zorder=4,
                   clip_on=False)
        ax.set(xlim=(0, x[-1]), ylim=(0, 300), yticks=[0, 100, 200, 300], xticks=[0, 12, 24, 36])
        ax.set_xticklabels([(start + n).strftime("%b\n%Y") for n in (0, 12, 24, 36)], linespacing=1.1)
        ax.tick_params(labelsize=11, pad=4)
    _save(fig, "3_food_groups")


def steady_year(table: pd.DataFrame) -> float:
    """Middle 12-month food rise when neither dollar moved much (official 3%, street 8%)."""
    study = table.loc[m0.START : m0.END, ["official", "street", "food"]]
    year = 100 * (study / study.shift(12) - 1)
    calm = year[(year["official"].abs() < 3) & (year["street"].abs() < 8)]
    return calm["food"].median()


def verdict(table: pd.DataFrame, prices: pd.DataFrame) -> None:
    """The one-page conclusion: five findings, each with the numbers behind it."""
    month = lambda text: pd.Period(text, "M")  # noqa: E731

    def three(start: pd.Period, end: pd.Period) -> list[tuple[str, float, str]]:
        return [(NAME[k], change(table[k], start, end), COLOR[k]) for k in ("official", "street", "food")]

    year = 100 * (prices[month("2024-02")] / prices[month("2023-02")] - 1)
    findings = [
        (
            "The dollar more than tripled.\nFood rose a lot too, but less",
            "February 2022 to February 2025",
            three(*CRISIS),
        ),
        (
            "Food kept rising while\nthe official dollar was frozen",
            f"March 2023 to February 2024. In steady years\nfood rises about {steady_year(table):.0f}%",
            three(*FLAT),
        ),
        (
            "When the official dollar jumped,\nfood hardly moved",
            "February to December 2024",
            three(FLAT[1], MAIN[1]),
        ),
        (
            "But the street dollar\ncan mislead too",
            "February to October 2016: it raced ahead,\nand food rose only a little",
            three(month("2016-02"), month("2016-10")),
        ),
        (
            "Local food rose as much\nas imported food",
            "February 2023 to February 2024. A weak test:\nonly potatoes and tomatoes are local",
            [
                ("Imported (6 items)", year["imported"].mean(), COLOR["food"]),
                ("Local (2 items)", year["local"].mean(), COLOR["food"]),
            ],
        ),
    ]

    fig = _page(
        11.75,
        "Verdict: do not price food in Egypt\nby the official dollar alone",
        "Five findings. The street dollar is the price people pay outside the banks.",
        "The charts show what moved together, not what caused it. The street dollar is worked out from gold prices.",
    )
    first, row = 1.75, 1.52
    for i, (head, detail, bars) in enumerate(findings):
        top = first + i * row
        page = lambda inches: 1 - inches / 11.75  # noqa: E731
        fig.add_artist(Line2D([0.03, 0.97], [page(top - 0.12)] * 2, color=GRID, lw=1))
        fig.text(0.03, page(top + 0.02), str(i + 1), fontsize=26, weight="bold", color=COLOR["food"], va="top")
        fig.text(0.085, page(top + 0.06), head, fontsize=14.5, weight="bold", va="top", linespacing=1.2)
        fig.text(0.085, page(top + 0.66), detail, fontsize=11.5, color=MUTED, va="top", linespacing=1.35)
        ax = _axes(fig, 6.35, top + 0.02, 3.3, 0.4 * len(bars))
        ax.set_xlim(-22, 300)
        ax.set_ylim(len(bars) - 0.5, -0.5)
        ax.axis("off")
        ax.plot([0, 0], [-0.45, len(bars) - 0.55], color=BASE, lw=1, zorder=3)
        for y, (name, value, color) in enumerate(bars):
            food = color == COLOR["food"]
            ax.barh(y, value, height=0.62, color=color, lw=0, zorder=2)
            ax.text(-0.02, y, name, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=12)
            ax.text(max(value, 0) + 6, y, signed(value), va="center", fontsize=13, weight="bold" if food else "normal")

    top = first + len(findings) * row
    box = _axes(fig, 0.3, top - 0.02, 9.4, 1.3)
    box.set_facecolor(SHADE)
    box.set_xticks([])
    box.set_yticks([])
    box.spines["bottom"].set_visible(False)
    for x, head, text in (
        (0.025, "What to do with it", "Watch both dollars. When they split,\nthe official rate alone can hide a price rise."),
        (0.53, "What we do not know yet", "How much of a dollar rise reaches the shelf,\nand how fast. The next stage measures it."),
    ):
        box.text(x, 0.86, head, transform=box.transAxes, fontsize=14, weight="bold", va="top")
        box.text(x, 0.6, text, transform=box.transAxes, fontsize=12.5, va="top", linespacing=1.4)
    _save(fig, "5_verdict")


def group_paths(panels: list[tuple[str, pd.Period, pd.DataFrame]], labels: dict[str, str]) -> None:
    """Detail: the monthly path of every group. Not meant for the README."""
    fig = _page(
        13.6,
        "Detail: monthly path of each food group",
        "Change since the month before each devaluation. Month 0 is the devaluation.",
        "The street line is worked out from gold prices and is too high in spring 2023 (October 2022, months 5 to 8).",
    )
    _legend(fig, 1.2, "Food group")
    for r, group in enumerate(GROUPS):
        for c, (name, _, part) in enumerate(panels):
            ax = _axes(fig, 2.15 + c * 1.55, 2.0 + r * 1.75, 1.4, 1.5)
            _paths(ax, part, group)
            ax.tick_params(labelleft=c == 0, labelbottom=r == len(GROUPS) - 1, labelsize=11)
            ax.set_ylim(-35, 130)
            if r == 0:
                ax.set_title(name.replace(" ", "\n"), loc="left", fontsize=13, weight="bold")
            if c == 0:
                fig.text(0.03, 1 - (2.0 + r * 1.75 + 0.75) / 13.6, textwrap.fill(labels[group], 12),
                         va="center", fontsize=13, weight="bold", linespacing=1.3)
    _save(fig, "detail/food_group_paths")


def items(prices: pd.DataFrame, table: pd.DataFrame) -> None:
    """Imported beside local items, before and after the float."""
    spans = [("2023-02", "2024-02"), ("2024-02", "2025-02")]
    spans = [tuple(pd.Period(m, "M") for m in s) for s in spans]
    moves = pd.DataFrame({i: 100 * (prices[b] / prices[a] - 1) for i, (a, b) in enumerate(spans)})

    rows = [("The dollar", None, None)]
    for key in ("official", "street"):
        rows.append((NAME[key], pd.Series([change(table[key], a, b) for a, b in spans]), COLOR[key]))
    for exposure, title in EXPOSURE.items():
        rows.append((title, None, None))
        for label, move in moves.loc[exposure].sort_values(0, ascending=False).iterrows():
            rows.append((SHORT.get(label, label), move, COLOR["food"]))

    index = signed(change(table["food"], *spans[1]))
    fig = _page(
        11.5,
        "These prices jumped while the official dollar\nbarely moved, then most fell after the float",
        "Local vegetables moved like imported food, so imports alone do not explain it.",
        f"The falls do not mean all food got cheaper: the national index of all food moved {index} in the second year.\n"
        "These city prices jumped sharply in February 2024, and part of the fall may be that jump being undone.",
    )
    heads = ["Official dollar almost frozen", "After the pound was floated"]
    limits = [(0, 122), (-46, 80)]
    axes = [_axes(fig, 2.75, 2.25, 3.35, 8.0), _axes(fig, 6.35, 2.25, 3.45, 8.0)]
    place, header = 0.0, True
    for label, move, color in rows:
        if move is None:
            place += 0.0 if header else 0.75
            axes[0].text(-0.732, place, label, transform=axes[0].get_yaxis_transform(), va="center", fontsize=13,
                         weight="bold")
            header, place = False, place + 1
            continue
        axes[0].text(-0.03, place, label, transform=axes[0].get_yaxis_transform(), ha="right", va="center")
        for i, ax in enumerate(axes):
            if pd.isna(move[i]):
                ax.text(2, place, "no price", va="center", fontsize=11.5, color=MUTED)
                continue
            ax.barh(place, move[i], height=0.68, color=color, zorder=2)
            up = move[i] >= 0
            ax.annotate(signed(move[i]), (move[i], place), xytext=(5 if up else -5, 0), textcoords="offset points",
                        va="center", ha="left" if up else "right", fontsize=12.5)
        place += 1
    for i, (ax, (a, b)) in enumerate(zip(axes, spans, strict=True)):
        ax.set_xlim(*limits[i])
        ax.set_ylim(place - 0.4, -0.6)
        ax.axis("off")
        ax.plot([0, 0], [0.5, place - 0.4], color=BASE, lw=1, zorder=3)
        ax.text(0, 1.052, heads[i], transform=ax.transAxes, fontsize=14, weight="bold", va="bottom")
        ax.text(0, 1.02, f"{a.strftime('%b %Y')} to {b.strftime('%b %Y')}", transform=ax.transAxes, fontsize=12,
                color=MUTED, va="bottom")
    _save(fig, "4_imported_and_local")


SAME = "#dedede"
KNOWN, GUESSED = "Guess, dollar known", "Guess, expert dollar"


def _bars(ax: plt.Axes, bars: list[tuple[str, float, str, str]], limits: tuple[float, float]) -> None:
    """Flat bars. Each has a name (may be empty), a value, a color and the text at its end."""
    ax.set_xlim(*limits)
    ax.set_ylim(len(bars) - 0.5, -0.5)
    ax.axis("off")
    ax.plot([0, 0], [-0.45, len(bars) - 0.55], color=BASE, lw=1, zorder=3)
    for y, (name, value, color, text) in enumerate(bars):
        ax.barh(y, value, height=0.66, color=color, lw=0, zorder=2)
        ax.text(-0.03, y, name, transform=ax.get_yaxis_transform(), ha="right", va="center", fontsize=12)
        ax.text(max(value, 0) + 0.02 * (limits[1] - limits[0]), y, text, va="center", fontsize=12.5,
                weight="bold" if color == COLOR["food"] else "normal")


def forecast(real: pd.Series, band: pd.DataFrame, rises: dict[str, list[float]], other: list[tuple[str, float]],
             dollar: list[float], crashes: float) -> None:
    """Food prices up to now and in the next two years.

    `real` and `band` (middle, low, high) are price levels by month, with the first forecast month at 100.
    `rises` has the forecast, low and high percent for 2027, 2028 and both years. `other` has the name of each
    path of the dollar and the rise of food over both years. `dollar` is its price now and at the end of each
    year, and `crashes` the share of past years in which it jumped.
    """
    height = 12.8
    fig = _page(
        height, "Food prices in Egypt: forecast for 2027 and 2028",
        f"If the dollar goes where experts expect: {dollar[0]:.0f} pounds now, {dollar[1]:.0f} in a year, {dollar[2]:.0f} in two years.",
        f"Now is {band.index[0].strftime('%B %Y')}. Light blue does not cover a crash. The dollar jumped by 15% or more in about "
        f"{10 * crashes:.0f} of 10 past 12-month periods.\nFood without vegetables. Dollar: IMF, S&P, Reuters poll, Goldman Sachs, "
        "Capital Economics, BNP Paribas. World food: World Bank.",
    )
    page = lambda inches: 1 - inches / height  # noqa: E731

    def heading(top: float, text: str, detail: str) -> None:
        fig.add_artist(Line2D([0.03, 0.97], [page(top - 0.14)] * 2, color=GRID, lw=1))
        fig.text(0.03, page(top), text, fontsize=16, weight="bold", va="top")
        fig.text(0.03, page(top + 0.33), detail, fontsize=12.5, color=MUTED, va="top")

    first = band.index[0]
    cost = [band["middle"].iloc[i] for i in (0, 12, 24)]
    texts = ["", f"{signed(rises['2027'][0])} in 2027",
             f"{signed(rises['2028'][0])} in 2028\n{signed(rises['both years'][0])} over both years"]
    heading(1.35, "What could 100 pounds of food cost later?", "The forecast. Blue is the extra money you would pay for the same food.")
    ax = _axes(fig, 1.95, 2.1, 7.75, 1.85)
    ax.set_xlim(0, 247)
    ax.set_ylim(2.5, -0.5)
    ax.axis("off")
    for y, (value, text) in enumerate(zip(cost, texts, strict=True)):
        month = "Now" if y == 0 else f"{(first + 12 * y).strftime('%B %Y')}"
        ax.text(-3, y, month, ha="right", va="center", fontsize=13.5)
        ax.barh(y, 100, height=0.7, color=SAME, lw=0)
        ax.barh(y, value - 100, left=100, height=0.7, color=COLOR["food"], lw=0)
        ax.text(value + 3, y, f"{value:.0f} pounds", va="center", fontsize=17, weight="bold")
        ax.text(188, y, text, va="center", fontsize=13, linespacing=1.35)

    top = 4.4
    heading(top, "The same food, month by month", "In pounds. Light blue: how far off it could be if the pound does not crash.")
    ax = _axes(fig, 0.75, top + 0.85, 7.7, 3.65)
    at = lambda months: [(m - first).n for m in months]  # noqa: E731
    ax.fill_between(at(band.index), band["low"], band["high"], color="#dfeaf8", lw=0, zorder=1)
    ax.plot(at(real.index), real, color=COLOR["food"], lw=3.2, zorder=3)
    ax.plot(at(band.index), band["middle"], color=COLOR["food"], lw=3.2, ls=(0, (2, 1.2)), zorder=3)
    marks = [first, first + 12, first + 24]
    ax.plot(at(marks), band.loc[marks, "middle"], "o", ms=9, color=COLOR["food"], mec="white", mew=2, zorder=4, clip_on=False)
    for m in marks[:2]:
        ax.annotate(f"{band.loc[m, 'middle']:.0f}", (at([m])[0], band.loc[m, "middle"]), xytext=(-5, 9),
                    textcoords="offset points", ha="right", fontsize=13, weight="bold", zorder=5)
    end = at(marks[2:])[0]
    for y, text, weight in ((band["middle"].iloc[-1], f"{band['middle'].iloc[-1]:.0f} forecast", "bold"),
                            (band["high"].iloc[-1], f"{band['high'].iloc[-1]:.0f} high end", "normal"),
                            (band["low"].iloc[-1], f"{band['low'].iloc[-1]:.0f} low end", "normal")):
        ax.text(end + 1.2, y, text, va="center", fontsize=13, weight=weight, color=INK if weight == "bold" else MUTED)
    ax.axvline(0, color=BASE, lw=1, zorder=2)
    ceiling = 1.15 * band["high"].max()
    ax.text(-1, 0.98 * ceiling, "real prices", ha="right", va="top", fontsize=12, color=MUTED)
    ax.text(1, 0.98 * ceiling, "forecast", ha="left", va="top", fontsize=12, color=MUTED)
    ax.set_ylim(0, ceiling)
    ax.set_xlim(at(real.index)[0], end)
    ticks = [m for m in real.index.append(band.index) if m.month == 12]
    ax.set_xticks(at(ticks), [m.strftime("Dec %Y") for m in ticks], fontsize=11.5)
    ax.tick_params(axis="y", labelsize=11.5)

    top = 9.55
    heading(top, "What if the dollar does something else?",
            "Rise of food prices over both years, for the price of a dollar in December 2028.")
    limits = (0, 1.35 * max(rise for _, rise in other))
    _bars(_axes(fig, 4.75, top + 0.8, 4.4, 1.3), [
        (name, rise, COLOR["food"] if i == 1 else SAME, signed(rise)) for i, (name, rise) in enumerate(other)
    ], limits)
    _save(fig, "6_forecast")


CRASHED = 50  # percent: the accuracy chart marks a year in which the dollar went up by more than this
FORECAST = "#b9bcc0"


def accuracy(years: pd.DataFrame, off: dict[str, float]) -> None:
    """The forecast from a year earlier, next to what happened, one pair of bars for each year.

    `years` has, by the month that was forecast, the percent rises `guess`, `real` and `dollar`.
    `off` is the average miss over all months, in calm times and in a crash.
    """
    height = 7.7
    shown = years.round()  # so that the difference printed agrees with the two numbers above it
    gap = shown["guess"] - shown["real"]
    bad = years["dollar"] > CRASHED
    month = years.index[0].strftime("%B")
    fig = _page(
        height, f"Food price prediction model: accuracy test, {years.index[0].year} to {years.index[-1].year}",
        f"In calm times the forecast is about {off['calm']:.0f} points off. When the pound crashed, it was far too low.",
        f"Rise of food prices in the 12 months to {month}, without vegetables. Each forecast is rebuilt with the data of a year earlier\n"
        "and the IMF’s dollar forecast of that time. Grey area: the dollar rose by more than half in the year.\n"
        f"Average miss, counting a forecast from every month: {off['calm']:.0f} points if the dollar rose less than 15%, {off['crash']:.0f} if it rose more.",
    )
    for x, color, name in ((0.034, FORECAST, "Forecast one year before"), (0.33, COLOR["food"], "What really happened")):
        y = 1 - 1.32 / height
        fig.add_artist(Line2D([x, x + 0.018], [y, y], color=color, lw=13, solid_capstyle="butt"))
        fig.text(x + 0.032, y, name, fontsize=14, va="center")

    ax = _axes(fig, 0.3, 1.7, 9.4, 4.15)
    top, bottom = shown[["guess", "real"]].max().max(), min(shown[["guess", "real"]].min().min(), 0)
    ax.set_xlim(-0.5, len(years) - 0.5)
    ax.set_ylim(bottom - 0.06 * top, 1.22 * top)
    ax.axis("off")
    ax.axhline(0, color=BASE, lw=1, zorder=3)
    crashed = [i for i, flag in enumerate(bad) if flag]
    for i in crashed:
        ax.axvspan(i - 0.5, i + 0.5, color=SHADE, lw=0, zorder=0)
    if crashed:
        ax.text(crashed[0] - 0.4, 1.19 * top, "The pound crashed", va="top", fontsize=13, weight="bold", color=MUTED)
    for i, (when, row) in enumerate(shown.iterrows()):
        for shift, name, color in ((-0.2, "guess", FORECAST), (0.2, "real", COLOR["food"])):
            value = row[name]
            ax.bar(i + shift, value, width=0.38, color=color, lw=0, zorder=2)
            ax.text(i + shift, max(value, 0) + 0.015 * top, signed(value), ha="center", va="bottom", fontsize=12,
                    weight="bold" if name == "real" else "normal")
        x = (0.3 + 9.4 * (i + 0.5) / len(years)) / 10
        fig.text(x, 1 - 5.96 / height, str(when.year), ha="center", va="top", fontsize=14, weight="bold")
        words = "exact" if gap.iloc[i] == 0 else f"{abs(gap.iloc[i]):.0f} too {'high' if gap.iloc[i] > 0 else 'low'}"
        fig.text(x, 1 - 6.26 / height, words, ha="center", va="top", fontsize=12.5,
                 color=INK if bad.iloc[i] else MUTED, weight="bold" if bad.iloc[i] else "normal")
    _save(fig, "7_backtest")


def backtest_months(paths: pd.DataFrame) -> None:
    """The same test month by month, with the 80% range.

    `paths` has one row per start date and month ahead, all as percent changes since the start.
    """
    lines = (
        ("real", "Real food prices", {"color": COLOR["food"], "lw": 3.2}),
        ("told", KNOWN, {"color": INK, "lw": 2}),
        ("experts", GUESSED, {"color": MUTED, "lw": 2, "ls": (0, (3, 2))}),
    )
    height = 8.75
    fig = _page(
        height, "The guess and the real price, month by month",
        "Food without vegetables: change since each start date. The model saw no food price after it.",
        "Shaded: where the real price should be 80% of the time, if the later dollar is known.\n"
        "All four start dates cover the same crisis, so they are not four separate tests.",
    )
    keys = [Line2D([], [], label=label, **look) for _, label, look in lines]
    fig.legend(handles=keys, loc="upper left", ncols=3, frameon=False, fontsize=13, handlelength=1.6,
               bbox_to_anchor=(0.026, 1 - 1.0 / height), columnspacing=1.8, borderaxespad=0)
    values = paths[["real", "told", "experts", "low", "high"]]
    bottom, top = min(values.min().min(), 0), values.max().max()
    for i, (start, part) in enumerate(paths.groupby("start")):
        part = part.set_index("ahead")
        ax = _axes(fig, 0.75 + 4.65 * (i % 2), 1.8 + 3.05 * (i // 2), 3.95, 2.45)
        ax.fill_between(part.index, part["low"], part["high"], color=SHADE, lw=0, zorder=1)
        ax.axhline(0, color=BASE, lw=1, zorder=1.5)
        for name, _, look in reversed(lines):
            ax.plot(part.index, part[name], zorder=3, **look)
        ends = [part.loc[12, name] for name, *_ in lines]
        for (_, _, look), value, y in zip(lines, ends, spread(ends, 0.085 * (top - bottom)), strict=True):
            ax.text(12.25, y, signed(value), color=INK if look["color"] != MUTED else MUTED, va="center", fontsize=12,
                    weight="bold" if look["color"] == COLOR["food"] else "normal")
        ax.set_title(f"From {start.strftime('%B %Y')}", loc="left", fontsize=14, weight="bold", color=INK)
        ax.set_xlim(0, 14)
        ax.set_ylim(bottom - 0.03 * (top - bottom), top * 1.05)
        ax.set_xticks([0, 3, 6, 9, 12], ["start", "3", "6", "9", "12 months"], fontsize=11.5)
        ax.yaxis.set_major_locator(plt.MaxNLocator(5, integer=True))
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%".replace("-", "−"))
        ax.tick_params(axis="y", labelsize=11.5)
    _save(fig, "detail/backtest_by_month")


def draw(conn: psycopg.Connection) -> None:
    table, prices = monthly(conn), item_prices(conn)
    labels = dict(conn.execute("select food_group, label from marts.dim_food_group").fetchall())
    _style()
    panels = windows(table)
    which_dollar(table)
    devaluations(panels)
    food_groups(table, labels)
    items(prices, table)
    verdict(table, prices)
    group_paths(panels, labels)


def main() -> int:
    print(f"Charts in {OUT.relative_to(ROOT).as_posix()}/")
    try:
        with load.connect() as conn:
            draw(conn)
    except psycopg.errors.UndefinedTable:
        print("Stopped. The database is empty. Run: uv run python -m shelfshock.run --all")
        return 1
    except (load.LoadRefused, psycopg.OperationalError) as why:
        print(f"Stopped. {why}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
