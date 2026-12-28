"""Draw the charts of the page of step 3.1: the read-out of the voucher test.

Each chart is a picture (a PNG file) in reports/voucher_test/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the files of the test. voucher_page.py calls draw_all and writes
the page.

The voucher test is not H&M's data. The online shop Lazada published it with the research
paper DESCN (KDD 2022), and docs/data_card.md has the source.

The charts use the parts that all charts of the project share (charts.py) and follow the
same rules: thin marks, light grid lines, text in black or grey. Three forms are used:

- A share with its range: a dot where the share is, on a line that runs from the lowest to
  the highest end of the range in which the true share lies with 95 percent confidence. The
  scale starts at zero, so the picture does not make a small difference look large.
- A difference with its range, on a scale that holds zero. A dashed line stands at zero:
  where the whole range lies on one side of it, the test shows a difference.
- A dot for each of the 83 facts about a customer, with a dashed line on each side of zero.
  Between the two lines the groups count as alike in a fact.

Two colours tell the two groups apart wherever both are in one chart: blue for the customers
with a voucher and orange for those without. The difference of the two is neither group, so
it is drawn in black. In the chart of the facts a darker blue marks the facts that differ by
more than chance alone gives.

No count of 1 to 9 customers is shown on any page of the project. The tables leave such a
count empty, together with the figures that rest on it. A chart then draws no mark and says
"not shown", and a line of words under the chart says what that means.

This file was written before the tables of the step had been built from the files of the
test, so no chart knows what its numbers will be.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path

from matplotlib.axes import Axes
from matplotlib.figure import Figure

from retail.reports.answers import SMALLEST_GROUP
from retail.reports.charts import (
    AXIS,
    BLUE,
    BLUES,
    DPI,
    GREY_INK,
    GRID,
    INK,
    ORANGE,
    PX,
    SURFACE,
    TEXT_SIZE,
    WIDTH,
    dot,
    footnote,
    key,
    new_chart,
    note,
    reference_line,
    save,
)
from retail.reports.voucher_readout import (
    BALANCE_LINE,
    CONFIDENCE,
    FACTS,
    PARTS,
    RANDOM_PART,
    TARGETED_PART,
    VOUCHER_GROUPS,
    WITH_VOUCHER,
    WITHOUT_VOUCHER,
    Z_OF_95_PERCENT,
    balance,
    effects,
    groups,
)

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]

FOLDER = Path("reports/voucher_test/charts")

MINUS = "\u2212"
# The colour of each group, wherever both groups are in one chart.
COLOUR_OF_A_GROUP = {WITH_VOUCHER: BLUE, WITHOUT_VOUCHER: ORANGE}
# The difference of the two groups is neither of them.
COLOUR_OF_THE_DIFFERENCE = INK
# The facts: a blue for those within what chance gives, and the darkest blue for the others.
WITHIN_CHANCE = BLUES[1]
BEYOND_CHANCE = BLUES[3]

# What a chart writes where a table leaves a figure empty.
NOT_SHOWN = "not shown"
# What it writes for a group that nobody is in.
NO_CUSTOMERS = "no customers"
WHY_NOT_SHOWN = (
    f'"{NOT_SHOWN}": the figure rests on a count of 1 to {SMALLEST_GROUP - 1} customers, or on '
    "a group that nobody is in."
)
# How much higher a chart is for each line of words under it, in inches.
ROOM_FOR_A_LINE = 0.3
# What each part of the files is called at the left of a chart.
NAME_OF_A_PART = {
    RANDOM_PART: "Random part:\nchance decided",
    TARGETED_PART: "Targeted part:\nthe shop chose",
}
# The steps between two marks of a scale, as shares: 0.1 percent up to 50 percent.
STEPS = (0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.25, 0.5)
# A scale has at most so many steps.
MOST_STEPS = 6
# The steps of the scale of the facts, which has no unit.
STEPS_OF_THE_FACTS = (0.05, 0.1, 0.2, 0.5, 1.0, 2.0, 5.0, 10.0)
# The scale of the facts reaches at least this far beyond the line of the check.
BEYOND_THE_LINE = 1.25
# Every tenth fact is named along the bottom.
EVERY_TENTH = 10


# ----------------------------------------------------------------------------------------
# The parts that the charts of this page share
# ----------------------------------------------------------------------------------------


def step_for(span: float, steps: Sequence[float] = STEPS) -> float:
    """The smallest step with which a scale of this length has at most MOST_STEPS steps."""
    for step in steps:
        if span <= step * MOST_STEPS * (1 + 1e-9):
            return step
    return steps[-1]


def digits_of(step: float) -> int:
    """How many decimals a percentage needs so that two neighbouring marks read differently."""
    return 0 if step >= 0.01 - 1e-12 else 1


def as_percent(share: float, digits: int = 2) -> str:
    """0.0370 as 3.70%."""
    return f"{100 * share:.{digits}f}%"


def in_points(difference: float, digits: int = 2, sign: bool = True) -> str:
    """A difference of two shares in percentage points: 0.0037 as +0.37, with a real minus."""
    text = f"{100 * difference:+.{digits}f}" if sign else f"{100 * abs(difference):.{digits}f}"
    return text.replace("-", MINUS)


def without_unit(value: float, digits: int = 2) -> str:
    """A number of the scale of the facts: -0.1 as a minus sign and 0.10."""
    text = f"{value:.{digits}f}"
    if float(text) == 0:
        return "0"
    return text.replace("-", MINUS)


def scale_from_zero(axes: Axes, largest: float) -> None:
    """Give a chart a scale of shares that starts at zero and holds the largest value."""
    step = step_for(max(largest, STEPS[0]))
    steps = max(math.ceil(largest / step - 1e-9), 1)
    axes.set_xlim(0, steps * step)
    ticks = [step * number for number in range(steps + 1)]
    axes.set_xticks(ticks, [f"{100 * tick:.{digits_of(step)}f}%" for tick in ticks])


def scale_around_zero(axes: Axes, lowest: float, highest: float) -> None:
    """Give a chart a scale of percentage points that holds zero and both ends of a range."""
    lowest, highest = min(lowest, 0.0), max(highest, 0.0)
    step = step_for(max(highest - lowest, STEPS[0]))
    first = math.floor(lowest / step + 1e-9)
    last = math.ceil(highest / step - 1e-9)
    if first == last:
        last += 1
    # A little room on each side, so that a mark at the end of the scale is not cut.
    room = 0.06 * (last - first) * step
    axes.set_xlim(first * step - room, last * step + room)
    ticks = [step * number for number in range(first, last + 1)]
    digits = digits_of(step)
    axes.set_xticks(
        ticks, ["0" if tick == 0 else in_points(tick, digits) for tick in ticks]
    )  # fmt: skip


def scale_of_the_facts(largest: float) -> tuple[float, float]:
    """How far the scale of the facts reaches to each side of zero, and its step.

    The scale always holds the two lines of the check, with some room beyond them. If a
    fact lies further out, the scale grows to the next mark beyond that fact.
    """
    least = BALANCE_LINE * BEYOND_THE_LINE
    if largest * 1.05 <= least:
        return least, step_for(2 * least, STEPS_OF_THE_FACTS)
    step = step_for(2 * largest * 1.05, STEPS_OF_THE_FACTS)
    return math.ceil(largest * 1.05 / step - 1e-9) * step, step


def chart_of_rows(
    names: Sequence[str],
    title: str,
    subtitle: str,
    lines_below: int = 0,
    with_a_key: bool = False,
    left: float = 1.62,
    right: float = 1.75,
) -> tuple[Figure, Axes, float]:
    """An empty chart with one row for each name and a scale along the bottom."""
    top = 1.22 if with_a_key else 0.86
    bottom = 0.5 + ROOM_FOR_A_LINE * lines_below
    height = top + bottom + 0.5 * len(names)
    figure, axes = new_chart(
        height, title, subtitle, left=left, right=right, top=top, bottom=bottom
    )
    # The grid lines stand upright here: the values run from left to right.
    axes.grid(False)
    axes.grid(axis="x", color=GRID, linewidth=PX)
    axes.set_ylim(len(names) - 0.5, -0.5)
    axes.set_yticks(range(len(names)), names)
    axes.tick_params(axis="y", colors=INK, pad=8)
    return figure, axes, height


def a_range(axes: Axes, lowest: float, highest: float, row: float, colour: str) -> None:
    """The line of a range, with a short stroke at each end."""
    axes.plot(
        [lowest, highest], [row, row], color=colour, linewidth=2 * PX, solid_capstyle="butt",
        zorder=4,
    )  # fmt: skip
    for end in (lowest, highest):
        axes.plot(
            [end, end], [row - 0.13, row + 0.13], color=colour, linewidth=2 * PX,
            solid_capstyle="butt", zorder=4,
        )  # fmt: skip


def nothing_to_draw(axes: Axes, row: float, words: str) -> None:
    """The words that stand in a row without a mark."""
    # The words stand on a patch in the colour of the page, so that no grid line runs
    # through them.
    axes.annotate(
        words, (0, row), xycoords=("axes fraction", "data"), xytext=(7 * PX, 0),
        textcoords="offset points", ha="left", va="center", fontsize=TEXT_SIZE, color=GREY_INK,
        annotation_clip=False, zorder=6,
        bbox={"facecolor": SURFACE, "edgecolor": "none", "pad": 1.5},
    )  # fmt: skip


def words_for_no_figure(customers: object) -> str:
    """Why a group has no share: nobody is in it, or the rule on small groups hides it."""
    return NO_CUSTOMERS if customers == 0 else NOT_SHOWN


def line_at_zero(axes: Axes, words: str) -> None:
    """A dashed grey line at zero, from top to bottom, with its name above the chart."""
    axes.axvline(0, color=GREY_INK, linewidth=1.5 * PX, dashes=(6, 4), zorder=1.5)
    axes.annotate(
        words, (0, 1), xycoords=("data", "axes fraction"), xytext=(0, 5 * PX),
        textcoords="offset points", ha="center", va="bottom", fontsize=TEXT_SIZE, color=GREY_INK,
        annotation_clip=False,
    )  # fmt: skip


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def response_by_group(tables: Tables, folder: Path) -> Path:
    """The share who responded in each group of the random part, with its range."""
    of_the_part = [groups(tables)[RANDOM_PART, group] for group in VOUCHER_GROUPS]
    known = [group for group in of_the_part if group.share is not None]
    hidden = len(known) < len(of_the_part)
    figure, axes, height = chart_of_rows(
        [VOUCHER_GROUPS[group.group] for group in of_the_part],
        "Share of customers who responded, with and without a voucher",
        "The random part of the voucher test. Each line is the range in which the true share "
        f"lies with {CONFIDENCE} percent confidence.",
        lines_below=1 if hidden else 0,
    )
    scale_from_zero(axes, max([group.highest for group in known], default=0.0))
    axes.axvline(0, color=AXIS, linewidth=PX, zorder=3)
    for row, group in enumerate(of_the_part):
        if group.share is None:
            nothing_to_draw(axes, row, words_for_no_figure(group.customers))
            continue
        colour = COLOUR_OF_A_GROUP[group.group]
        a_range(axes, group.lowest, group.highest, row, colour)
        dot(axes, group.share, row, colour)
        note(axes, as_percent(group.share), group.highest, row, move=(9, 0), align="left")
    if hidden:
        footnote(figure, height, WHY_NOT_SHOWN)
    return save(figure, folder, "response_by_group")


def difference_with_its_range(tables: Tables, folder: Path) -> Path:
    """The difference of the two shares in the random part, with its range, against zero."""
    effect = effects(tables)[RANDOM_PART]
    figure, axes, height = chart_of_rows(
        ["With a voucher\nminus without"],
        "The difference between the two groups, and how sure it is",
        "Share who responded with a voucher minus the share without, in percentage points. "
        f"The line is its {CONFIDENCE} percent range. Random part.",
        lines_below=0 if effect.is_known else 1,
    )
    if effect.is_known:
        scale_around_zero(axes, effect.lowest, effect.highest)
        a_range(axes, effect.lowest, effect.highest, 0, COLOUR_OF_THE_DIFFERENCE)
        dot(axes, effect.difference, 0, COLOUR_OF_THE_DIFFERENCE)
        note(
            axes, f"{in_points(effect.difference)} points", effect.highest, 0, move=(9, 0),
            align="left",
        )  # fmt: skip
    else:
        scale_around_zero(axes, -STEPS[3], STEPS[3])
        nothing_to_draw(axes, 0, NOT_SHOWN)
        footnote(figure, height, WHY_NOT_SHOWN)
    line_at_zero(axes, "No difference")
    return save(figure, folder, "difference_with_its_range")


def balance_of_the_facts(tables: Tables, folder: Path) -> Path:
    """The standardised difference of each of the 83 facts, with the line of the check."""
    the_balance = balance(tables)
    rows = sorted(tables["discount_balance"], key=lambda row: row["fact_order"])
    # Without the sizes of the two groups nothing is read from the facts, so nothing is drawn.
    drawn = [
        row for row in rows if the_balance.is_known and row["standardised_difference"] is not None
    ]
    beyond = [
        row for row in drawn if abs(row["difference_in_standard_errors"]) > Z_OF_95_PERCENT
    ]  # fmt: skip

    below = []
    if not the_balance.is_known:
        below.append(
            "No fact is shown: the size of a group of the random part is not shown, or "
            "nobody is in a group."
        )
    else:
        if the_balance.with_one_value:
            below.append(
                f"Not drawn: {the_balance.with_one_value} "
                f"{'fact' if the_balance.with_one_value == 1 else 'facts'} with one value only "
                "among all customers. Such a fact cannot differ."
            )
        if the_balance.telling_the_groups_apart:
            apart = len(the_balance.telling_the_groups_apart)
            below.append(
                f"Not drawn: {apart} {'fact' if apart == 1 else 'facts'} with one value in each "
                "group, and not the same one. That is beyond any line."
            )
    height = 3.55 + (0.28 if beyond else 0) + ROOM_FOR_A_LINE * len(below)
    figure, axes = new_chart(
        height,
        f"How alike the two groups are in each of the {FACTS} facts about a customer",
        "Standardised difference of each fact between the customers with and without a "
        "voucher. Random part.",
        left=0.72,
        right=1.05,
        top=1.14 if beyond else 0.86,
        bottom=0.5 + ROOM_FOR_A_LINE * len(below),
    )
    if beyond:
        key(
            figure,
            height,
            [
                (
                    WITHIN_CHANCE,
                    f"Differs by no more than chance gives in {CONFIDENCE} of 100 draws",
                ),
                (BEYOND_CHANCE, "Differs by more than that"),
            ],
            top=0.78,
        )

    reach, step = scale_of_the_facts(
        max([abs(row["standardised_difference"]) for row in drawn], default=0.0)
    )
    last = math.floor(reach / step + 1e-9)
    marks = [step * number for number in range(-last, last + 1)]
    axes.set_ylim(-reach, reach)
    axes.set_yticks(marks, [without_unit(mark, 2 if step < 0.1 else 1) for mark in marks])
    axes.set_xlim(0, FACTS + 1)
    named = range(0, FACTS, EVERY_TENTH)
    axes.set_xticks([number + 1 for number in named], [f"f{number}" for number in named])
    # The line that the dots are measured from is zero, and not the lower edge of the chart.
    axes.spines["bottom"].set_visible(False)
    axes.axhline(0, color=AXIS, linewidth=PX, zorder=1.4)
    reference_line(axes, BALANCE_LINE, f"Line: +{BALANCE_LINE}")
    reference_line(axes, -BALANCE_LINE, f"Line: {MINUS}{BALANCE_LINE}")

    for chosen, colour in ((False, WITHIN_CHANCE), (True, BEYOND_CHANCE)):
        of_the_kind = [row for row in drawn if (row in beyond) is chosen]
        axes.plot(
            [row["fact_order"] for row in of_the_kind],
            [row["standardised_difference"] for row in of_the_kind],
            marker="o", markersize=7 * PX, color=colour, markeredgecolor=SURFACE,
            markeredgewidth=1 * PX, linestyle="none", zorder=5 if chosen else 4, clip_on=False,
        )  # fmt: skip
    if not the_balance.is_known:
        axes.annotate(
            NOT_SHOWN, (0.5, 0.75), xycoords="axes fraction", ha="center", va="center",
            fontsize=TEXT_SIZE, color=GREY_INK,
        )  # fmt: skip
    if below:
        footnote(figure, height, "\n".join(below))
    return save(figure, folder, "balance_of_the_facts")


def the_two_parts(tables: Tables, folder: Path) -> Path:
    """The two shares of each part of the files on one scale: how far apart the groups lie."""
    of_the_parts = groups(tables)
    by_part = effects(tables)
    shares = [group.share for group in of_the_parts.values() if group.share is not None]
    hidden = len(shares) < len(of_the_parts)
    figure, axes, height = chart_of_rows(
        [NAME_OF_A_PART[part] for part in PARTS],
        "How far apart the two groups lie, where chance decided and where the shop chose",
        "Share of customers who responded, in each part of the files of the voucher test.",
        lines_below=1 if hidden else 0,
        with_a_key=True,
    )
    key(
        figure,
        height,
        [(COLOUR_OF_A_GROUP[group], VOUCHER_GROUPS[group]) for group in VOUCHER_GROUPS],
        top=0.78,
    )
    scale_from_zero(axes, max(shares, default=0.0))
    axes.axvline(0, color=AXIS, linewidth=PX, zorder=3)
    for row, part in enumerate(PARTS):
        of_the_part = [of_the_parts[part, group] for group in VOUCHER_GROUPS]
        known = [group for group in of_the_part if group.share is not None]
        if len(known) < len(of_the_part):
            words = {words_for_no_figure(group.customers) for group in of_the_part}
            nothing_to_draw(axes, row, NOT_SHOWN if len(words) > 1 else words.pop())
            continue
        # A grey line joins the two dots of a part: its length is the gap between the groups.
        axes.plot(
            [group.share for group in known], [row, row], color=AXIS, linewidth=2 * PX,
            solid_capstyle="round", zorder=3,
        )  # fmt: skip
        for group in known:
            dot(axes, group.share, row, COLOUR_OF_A_GROUP[group.group])
        note(
            axes,
            f"{in_points(by_part[part].difference, sign=False)} points apart",
            max(group.share for group in known),
            row,
            move=(10, 0),
            align="left",
        )
    if hidden:
        footnote(figure, height, WHY_NOT_SHOWN)
    return save(figure, folder, "the_two_parts")


CHARTS = (
    balance_of_the_facts,
    response_by_group,
    difference_with_its_range,
    the_two_parts,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw every chart of the page and return the files."""
    return [chart(tables, folder) for chart in CHARTS]


# The size of a picture in dots, for the tests: every chart is as wide as the others.
WIDTH_IN_DOTS = round(WIDTH * DPI)
