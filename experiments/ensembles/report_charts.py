"""Draw the charts of RESULTS.md.

Each chart is a picture (a PNG file) in the folder "charts" next to this file. It is drawn
from the saved tables of the three rounds only, so every mark is a count that a round worked
out on the full data. report.py calls draw_all when it writes the page.

The charts follow the rules of the product's charts (src/retail/reports/charts.py) and use
its parts: one colour for one series, thin lines, light grid lines, text in black or grey.
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from pathlib import Path

from matplotlib.axes import Axes
from matplotlib.figure import Figure

from experiments.ensembles.plan import (
    NETWORK,
    ONE_MORE_BUYER_IN,
    WAYS,
    Line,
    the_seeds_of,
)
from experiments.ensembles.report import (
    Outcome,
    Rounds,
    Scored,
    combinations,
    lines_of,
    per_thousand,
    shares_of_boosting,
    single,
    the_better_rule,
    weighted,
)
from retail.reports.charts import (
    AXIS,
    BLUE,
    BLUES,
    GREY_INK,
    GRID,
    ORANGE,
    PX,
    SURFACE,
    TEXT_SIZE,
    WIDTH,
    band,
    day_text,
    dot,
    footnote,
    key,
    line,
    new_chart,
    reference_line,
    save,
)

# The lead that earns a combination its place, for every 1,000 buyers.
THE_BAR = 1000 / ONE_MORE_BUYER_IN
# One colour for each round, from light to dark, where a chart has a line for each round.
ROUND_COLOURS = (BLUES[0], BLUES[1], BLUES[3])


# ----------------------------------------------------------------------------------------
# The parts that the charts of this page share
# ----------------------------------------------------------------------------------------


def panels(
    height: float,
    title: str,
    subtitle: str,
    how_many: int,
    left: float = 0.55,
    right: float = 0.3,
    top: float = 0.8,
    bottom: float = 0.42,
    gap: float = 0.4,
) -> tuple[Figure, list[Axes]]:
    """A chart with several plots next to each other, each in the way of new_chart."""
    figure, first = new_chart(height, title, subtitle, left, right, top, bottom)
    first.remove()
    width = (WIDTH - left - right - gap * (how_many - 1)) / how_many
    made = []
    for number in range(how_many):
        axes = figure.add_axes(
            (
                (left + number * (width + gap)) / WIDTH,
                bottom / height,
                width / WIDTH,
                1 - (top + bottom) / height,
            )
        )
        axes.set_facecolor(SURFACE)
        for side in ("top", "right", "left"):
            axes.spines[side].set_visible(False)
        axes.spines["bottom"].set_color(AXIS)
        axes.spines["bottom"].set_linewidth(PX)
        axes.tick_params(length=0, labelsize=TEXT_SIZE, colors=GREY_INK, pad=5)
        axes.grid(axis="y", color=GRID, linewidth=PX)
        axes.set_axisbelow(True)
        made.append(axes)
    return figure, made


def words_above(axes: Axes, text: str, x: float | None = None) -> None:
    """A few grey words above a plot: over its middle, or over a place on its x-axis."""
    place = (0.5, 1) if x is None else (x, 1)
    kind = "axes fraction" if x is None else ("data", "axes fraction")
    axes.annotate(
        text, place, xycoords=kind, xytext=(0, 5 * PX), textcoords="offset points",
        ha="center", va="bottom", fontsize=TEXT_SIZE, color=GREY_INK, annotation_clip=False,
    )  # fmt: skip


def a_line_at_nothing(axes: Axes, across: bool = True) -> None:
    """A thin grey line where the difference is nothing: neither ahead nor behind."""
    draw = axes.axhline if across else axes.axvline
    draw(0, color=AXIS, linewidth=PX, zorder=1.4)


def share_found(scored: Scored, the_line: Line, week: date) -> float:
    """Of the week's buyers with a score, the share in the top tenth of a line."""
    return scored.found_in(the_line, week) / scored.of_week[week]["scored_customers_who_bought"]


def lead_in(scored: Scored, the_line: Line, of: Line, week: date) -> float:
    """The buyers more than another line in one week, for every 1,000 buyers of the week."""
    more = scored.found_in(the_line, week) - scored.found_in(of, week)
    return per_thousand(more, scored.of_week[week]["scored_customers_who_bought"])


def lead_over(scored: Scored, the_line: Line, of: Line) -> float:
    """The buyers more than another line in a round, for every 1,000 buyers of the round."""
    return per_thousand(scored.found(the_line) - scored.found(of), scored.buyers)


def the_rounds_on_the_time_axis(axes: Axes, rounds: Rounds) -> None:
    """Name each round above its weeks, shade the one in the middle, and name the weeks."""
    days = [week for scored in rounds.values() for week in scored.weeks]
    half = timedelta(days=3.5)
    for number, scored in rounds.items():
        start, end = scored.weeks[0] - half, scored.weeks[-1] + half
        if number == 2:
            band(axes, start, end, scored.name)
        else:
            words_above(axes, scored.name, start + (end - start) / 2)
    axes.set_xlim(days[0] - timedelta(days=5), days[-1] + timedelta(days=5))
    # Every fourth week is named, by its first day without the year.
    axes.set_xticks(days[::4], [day_text(day)[:-5] for day in days[::4]])


def padded(values: list[float], least: float = 0.5) -> tuple[float, float]:
    """A scale with some room around all values. It always holds nothing and the bar."""
    low, high = min([*values, 0]), max([*values, THE_BAR])
    room = max((high - low) * 0.08, least * 0.2)
    return low - room, high + room


# ----------------------------------------------------------------------------------------
# The best combination and the best single model, week by week
# ----------------------------------------------------------------------------------------


def week_by_week(rounds: Rounds, outcome: Outcome, folder: Path) -> Path:
    """Three lines over all scored weeks: the simple rule, the single model, the combination."""
    rule = the_better_rule(rounds[1])
    height = 4.6
    figure, axes = new_chart(
        height,
        "Next week's buyers found in the top tenth of the customers, in each scored week",
        "Of the buyers with a score. Every round trains its models anew, so each line "
        "starts again with each round.",
        left=0.62,
        top=1.55,
        bottom=0.75,
    )
    key(
        figure,
        height,
        [
            (GREY_INK, f'Simple rule "{rule.name}"'),
            (BLUE, f'Best single model: "{outcome.single.name}"'),
        ],
        top=0.78,
    )
    key(figure, height, [(ORANGE, f'Best combination: "{outcome.combination.name}"')], top=1.02)
    every = []
    for scored in rounds.values():
        for the_line, colour in (
            (rule, GREY_INK),
            (outcome.combination, ORANGE),
            (outcome.single, BLUE),
        ):
            shares = [100 * share_found(scored, the_line, week) for week in scored.weeks]
            line(axes, scored.weeks, shares, colour)
            every += shares
    low, high = 5 * math.floor(min(every) / 5), 5 * math.ceil(max(every) / 5)
    axes.set_ylim(low, high)
    steps = range(low, high + 1, 5)
    axes.set_yticks(steps, [f"{step}%" for step in steps])
    the_rounds_on_the_time_axis(axes, rounds)
    footnote(
        figure,
        height,
        "Where the two upper lines cannot be told apart, the combination and the single "
        "model found nearly the same buyers.",
    )
    return save(figure, folder, "week_by_week")


def lead_week_by_week(rounds: Rounds, outcome: Outcome, folder: Path) -> Path:
    """The lead of the best combination over the best single model, week by week.

    Behind it, for each week, how far the other random starts of the network lie from its
    first start: what luck alone does to a count.
    """
    height = 4.0
    with_luck = outcome.single == single(NETWORK)
    figure, axes = new_chart(
        height,
        "How many more buyers the best combination found than the best single model",
        "For every 1,000 buyers of the week. Above the dashed line a combination earns its place.",
        left=0.62,
        right=1.75,
        top=1.3,
    )
    entries = [(ORANGE, f'"{outcome.combination.name}"')]
    if with_luck:
        entries.append((BLUES[0], "The same network from other random starts: lowest to highest"))
    key(figure, height, entries, top=0.78)
    every = []
    for scored in rounds.values():
        if with_luck:
            others = [single(model) for model in the_seeds_of(NETWORK)[1:]]
            for week in scored.weeks:
                leads = [lead_in(scored, other, outcome.single, week) for other in others]
                axes.plot(
                    [week, week], [min(leads), max(leads)], color=BLUES[0],
                    linewidth=5 * PX, solid_capstyle="round", zorder=1.6,
                )  # fmt: skip
                every += leads
        leads = [
            lead_in(scored, outcome.combination, outcome.single, week) for week in scored.weeks
        ]
        line(axes, scored.weeks, leads, ORANGE)
        for week, value in zip(scored.weeks, leads, strict=True):
            dot(axes, week, value, ORANGE)
        every += leads
    a_line_at_nothing(axes)
    reference_line(axes, THE_BAR, "One more in 1,000")
    axes.set_ylim(*padded(every))
    the_rounds_on_the_time_axis(axes, rounds)
    return save(figure, folder, "lead_week_by_week")


# ----------------------------------------------------------------------------------------
# XGBoost with the network: from one alone to the other alone
# ----------------------------------------------------------------------------------------


def weight_of_boosting(rounds: Rounds, outcome: Outcome, folder: Path) -> Path:
    """One line for each round: the lead over the network alone, by the weight of XGBoost."""
    height = 3.9
    figure, axes = new_chart(
        height,
        "XGBoost and the network averaged, from the network alone to XGBoost alone",
        "Buyers more than the network alone, for every 1,000 buyers of the round.",
        left=0.62,
        right=1.75,
        top=1.3,
        bottom=0.75,
    )
    key(
        figure,
        height,
        [
            (colour, scored.name)
            for colour, scored in zip(ROUND_COLOURS, rounds.values(), strict=True)
        ],
        top=0.78,
    )
    shares = shares_of_boosting()
    network = single(NETWORK)
    every = []
    for colour, scored in zip(ROUND_COLOURS, rounds.values(), strict=True):
        leads = [lead_over(scored, weighted(percent), network) for percent in shares]
        line(axes, shares, leads, colour)
        for percent, value in zip(shares, leads, strict=True):
            dot(axes, percent, value, colour)
        every += leads
    a_line_at_nothing(axes)
    reference_line(axes, THE_BAR, "One more in 1,000")
    axes.set_ylim(*padded(every))
    axes.set_xlim(-4, 104)
    axes.set_xticks(shares, [f"{percent}%" for percent in shares])
    footnote(
        figure,
        height,
        "The weight of XGBoost in the average. 0% is the network alone, 50% the plain "
        "average of the two, 100% XGBoost alone.",
    )
    return save(figure, folder, "weight_of_boosting")


# ----------------------------------------------------------------------------------------
# Every combination: by its way, and from one round to the next
# ----------------------------------------------------------------------------------------


def the_six_ways(rounds: Rounds, outcome: Outcome, folder: Path) -> Path:
    """Three plots, one for each round: every combination as a dot in the row of its way."""
    height = 0.8 + 0.5 + len(WAYS) * 0.42 + 0.75
    figure, plots = panels(
        height,
        "Every combination, by the way it puts its models together",
        f'Buyers more than the best single model, "{outcome.single.name}", for every '
        "1,000 buyers of the round.",
        how_many=len(rounds),
        left=1.45,
        top=1.3,
        bottom=0.75,
    )
    for place, (axes, scored) in enumerate(zip(plots, rounds.values(), strict=True)):
        leads = []
        for row, way in enumerate(WAYS):
            for the_line in lines_of(way):
                value = lead_over(scored, the_line, outcome.single)
                # The dots of a row are spread a little up and down, each always the same
                # way, so that dots with nearly the same lead can be told apart.
                shift = ((the_line.order * 0.6180339887) % 1 - 0.5) * 0.56
                axes.plot(
                    [value], [row + shift], marker="o", markersize=3.2 * PX, color=BLUE,
                    alpha=0.45, markeredgewidth=0, linestyle="none",
                )  # fmt: skip
                leads.append(value)
        axes.grid(False)
        for row in range(len(WAYS) + 1):
            axes.axhline(row - 0.5, color=GRID, linewidth=PX)
        a_line_at_nothing(axes, across=False)
        axes.axvline(THE_BAR, color=GREY_INK, linewidth=1.5 * PX, dashes=(6, 4), zorder=1.5)
        axes.set_ylim(len(WAYS) - 0.5, -0.5)
        axes.set_yticks(range(len(WAYS)), WAYS if place == 0 else [""] * len(WAYS))
        low, high = padded(leads)
        axes.set_xlim(low, high)
        words_above(axes, scored.name)
    footnote(
        figure,
        height,
        "Right of the grey line a combination found more buyers than the best single model. "
        "Right of the dashed line it earns its place.",
    )
    return save(figure, folder, "the_six_ways")


def carries_over(rounds: Rounds, outcome: Outcome, folder: Path) -> Path:
    """Two plots: the lead on the selection weeks against the lead on the later weeks."""
    height = 4.4
    combos = combinations()
    figure, plots = panels(
        height,
        "The lead of a combination on the selection weeks, and its lead afterwards",
        f"Each dot is one of the {len(combos)} combinations. Buyers more than the best "
        "single model, for every 1,000 buyers.",
        how_many=2,
        left=0.62,
        top=1.3,
        bottom=0.75,
        gap=0.55,
    )
    # The name of the orange dot stands above the plots. Next to the dot it lay on the
    # other dots.
    key(
        figure,
        height,
        [(ORANGE, f'The best combination of the selection weeks: "{outcome.combination.name}"')],
        top=0.78,
    )
    first = rounds[1]
    across = [lead_over(first, the_line, outcome.single) for the_line in combos]
    best = combos.index(outcome.combination)
    for axes, number in zip(plots, (2, 3), strict=True):
        scored = rounds[number]
        up = [lead_over(scored, the_line, outcome.single) for the_line in combos]
        axes.plot(
            across, up, marker="o", markersize=3.2 * PX, color=BLUE, alpha=0.45,
            markeredgewidth=0, linestyle="none",
        )  # fmt: skip
        a_line_at_nothing(axes)
        a_line_at_nothing(axes, across=False)
        dot(axes, across[best], up[best], ORANGE)
        axes.set_xlim(*padded(across))
        axes.set_ylim(*padded(up))
        words_above(axes, f"Up: the lead on the {scored.name.lower()}")
    footnote(
        figure,
        height,
        "Across, in both plots: the lead on the selection weeks. A dot above the grey line "
        "found more buyers than the best single model.",
    )
    return save(figure, folder, "carries_over")


CHARTS = (week_by_week, lead_week_by_week, weight_of_boosting, the_six_ways, carries_over)


def draw_all(rounds: Rounds, outcome: Outcome, folder: Path) -> list[Path]:
    """Draw every chart of the page. Returns the files."""
    return [chart(rounds, outcome, folder) for chart in CHARTS]
