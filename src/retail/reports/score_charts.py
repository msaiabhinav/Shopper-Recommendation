"""Draw the charts of the page on the discount score (step 3.3, first half).

Each chart is a picture (a PNG file) in reports/discount_score/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the full data. score_page.py calls draw_all and writes the page.

The charts follow the rules written at the top of charts.py, and use its shared parts. A
colour means the same thing in every chart of this page:

    blue        the customers whose answer is yes by the discount score
    orange      the customers that the simple rule "part 2 alone" would pick
    grey        the customers whose answer is no
    near black  all scored customers together

A figure that a table leaves empty, because it rests on a count of 1 to 9 customers, is
never drawn and never worked out from the figures around it: a line has a gap there, and a
bar has no length and the words "not shown".
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import timedelta
from pathlib import Path

from retail.reports.charts import (
    BLUE,
    DPI,
    GREY_INK,
    INK,
    ORANGE,
    SURFACE,
    TEXT_SIZE,
    WIDTH,
    Rows,
    Tables,
    bar_chart_height,
    bars,
    day_text,
    dot,
    footnote,
    key,
    line,
    new_chart,
    percent,
    save,
)
from retail.reports.discount_score import (
    ALL_SCORED,
    NO_BY_THE_SCORE,
    WHO,
    YES_BY_PART_2_ALONE,
    YES_BY_THE_SCORE,
    YES_FROM_SCORE,
)
from retail.reports.groups_charts import NOT_SHOWN, ROOM_FOR_A_LINE, WHY_NOT_SHOWN

FOLDER = Path("reports/discount_score/charts")

Row = dict[str, object]

# The colour of each group of customers, in every chart of the page.
COLOUR = {
    ALL_SCORED: INK,
    YES_BY_THE_SCORE: BLUE,
    NO_BY_THE_SCORE: GREY_INK,
    YES_BY_PART_2_ALONE: ORANGE,
}

# What a bar says where there is nobody to count.
NO_CUSTOMERS = "no customers"
NO_SCORED_CUSTOMERS = "no scored customers"
NOTHING_BOUGHT = "nothing bought"


# ----------------------------------------------------------------------------------------
# The tables
# ----------------------------------------------------------------------------------------


def weeks(tables: Tables) -> Rows:
    """The live weeks of the test, in order."""
    return sorted(tables["discount_score_weekly"], key=lambda week: week["week_start"])


def totals(tables: Tables) -> dict[str, Row]:
    """The four groups of customer-weeks over all live weeks, by their name."""
    return {str(row["who"]): row for row in tables["discount_score"]}


def bands(tables: Tables) -> Rows:
    """The bands of the score, the lowest first."""
    return sorted(tables["discount_score_by_band"], key=lambda band: band["band_order"])


def groups(tables: Tables) -> Rows:
    """The customer groups of step 2B.1, in their order."""
    return sorted(tables["discount_score_by_group"], key=lambda group: group["group_order"])


def notes(tables: Tables) -> Rows:
    """The notes of every live week: by week, then by the number of the note."""
    return sorted(
        tables["discount_score_by_note"], key=lambda row: (row["week_start"], row["note_order"])
    )


# ----------------------------------------------------------------------------------------
# Shared parts
# ----------------------------------------------------------------------------------------


def steps_for(shares: Sequence[object]) -> tuple[int, int, int]:
    """The lowest tick, the highest tick and the step of a scale, in percent.

    The scale holds every share that is shown. Small shares get a finer step, so that two
    lines that lie a point apart do not fall onto each other.
    """
    shown = [100 * float(share) for share in shares if share is not None]
    if not shown:
        return 0, 10, 5
    highest = max(shown)
    step = 1 if highest < 6 else 2 if highest < 16 else 5 if highest < 50 else 10
    low = max(step * (int(min(shown) // step) - 1), 0)
    # A share is never more than all, so the scale ends at 100 percent at the latest.
    high = min(step * (int(highest // step) + 1), 100)
    return low, high, step


def two_lines_by_week(
    tables: Tables,
    folder: Path,
    name: str,
    title: str,
    subtitle: str,
    first: tuple[str, str, str],
    second: tuple[str, str, str],
) -> Path:
    """Two lines over the live weeks. Each line is given as its column, colour and name.

    A week whose share is not shown has no mark, and the line has a gap there. A line of
    words under the chart then says what that means.
    """
    rows = weeks(tables)
    days = [week["week_start"] for week in rows]
    shares = {column: [week[column] for week in rows] for column, _, _ in (first, second)}
    hidden = any(share is None for values in shares.values() for share in values)
    height = 3.8 + (ROOM_FOR_A_LINE if hidden else 0)
    figure, axes = new_chart(
        height,
        title,
        subtitle,
        left=0.62,
        top=1.3,
        bottom=0.42 + (ROOM_FOR_A_LINE if hidden else 0),
    )
    key(figure, height, [(colour, label) for _, colour, label in (first, second)], top=1.03)
    for column, colour, _ in (second, first):
        values = [float("nan") if share is None else 100 * float(share) for share in shares[column]]
        line(axes, days, values, colour)
        for day, share in zip(days, shares[column], strict=True):
            if share is not None:
                dot(axes, day, 100 * float(share), colour)
    low, high, step = steps_for([share for values in shares.values() for share in values])
    axes.set_ylim(low, high)
    ticks = range(low, high + 1, step)
    axes.set_yticks(ticks, [f"{tick}%" for tick in ticks])
    if days:
        axes.set_xlim(days[0] - timedelta(days=4), days[-1] + timedelta(days=4))
        # Every second week is named, by its first day without the year.
        axes.set_xticks(days[::2], [day_text(day)[:-5] for day in days[::2]])
    if hidden:
        footnote(figure, height, WHY_NOT_SHOWN)
    return save(figure, folder, name)


def two_panels(
    height: float,
    title: str,
    subtitle: str,
    names: Sequence[str],
    colours: Sequence[str],
    left_panel: tuple[str, Sequence[float], Sequence[str]],
    right_panel: tuple[str, Sequence[float], Sequence[str]],
    below: Sequence[str] = (),
):
    """Two panels of bars side by side, with one row for each name.

    Each panel is given as its heading, the lengths of its bars and the words at their
    ends. The two panels measure different things, so each has a scale of its own: its
    longest bar fills it. The lines of "below" are written under the panels.
    """
    left, gap, right, top = 1.75, 1.25, 1.05, 1.12
    bottom = 0.12 + ROOM_FOR_A_LINE * len(below)
    height += ROOM_FOR_A_LINE * len(below)
    panel = (WIDTH - left - gap - right) / 2
    figure, first = new_chart(
        height, title, subtitle, left=left, right=right + gap + panel, top=top, bottom=bottom
    )
    second = figure.add_axes(
        ((left + panel + gap) / WIDTH, bottom / height, panel / WIDTH, 1 - (top + bottom) / height)
    )
    second.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        second.spines[side].set_visible(False)
    second.tick_params(length=0, labelsize=TEXT_SIZE, colors=GREY_INK, pad=5)
    for axes, (heading, values, labels), row_names in (
        (first, left_panel, list(names)),
        (second, right_panel, [""] * len(names)),
    ):
        bars(
            figure,
            axes,
            row_names,
            list(values),
            list(labels),
            colours=list(colours),
            # Room for the words at the end of a bar, also if no bar has a length.
            longest=max([*values, 0.0001]) * 1.05,
        )
        axes.annotate(
            heading, (0, 1), xycoords="axes fraction", xytext=(0, 9), textcoords="offset points",
            ha="left", va="bottom", fontsize=TEXT_SIZE, color=INK, fontweight="bold",
            annotation_clip=False,
        )  # fmt: skip
    if below:
        footnote(figure, height, "\n".join(below))
    return figure


def length(value: object) -> float:
    """The length of a bar: the share, or no length where there is none to show."""
    return 0.0 if value is None else float(value)


def share_or(value: object, nothing: str = NOT_SHOWN) -> str:
    """The words at the end of a bar: the share, or why there is none."""
    return nothing if value is None else percent(float(value), 1)


def about_what_is_not_shown(labels: Sequence[str]) -> list[str]:
    """The line under a chart of bars, if one of its bars says "not shown"."""
    return [WHY_NOT_SHOWN] if NOT_SHOWN in labels else []


# ----------------------------------------------------------------------------------------
# The test, week by week
# ----------------------------------------------------------------------------------------


def bought_by_week(tables: Tables, folder: Path) -> Path:
    """The first pass line: who bought in the week, of all scored customers and of the yes
    customers. The line holds in a week in which blue lies below near black."""
    return two_lines_by_week(
        tables,
        folder,
        "bought_by_week",
        "Customers who bought in the week: all scored customers, and those with a yes",
        "Share of the customers of each group who bought in the live week. The answers were "
        "given\non the first morning of the week, from what was known before.",
        ("share_of_scored_customers_who_bought", COLOUR[ALL_SCORED], ALL_SCORED),
        ("share_of_yes_customers_who_bought", COLOUR[YES_BY_THE_SCORE], YES_BY_THE_SCORE),
    )


def reduced_share_by_week(tables: Tables, folder: Path) -> Path:
    """The second pass line: what the buyers of a week paid, by their answer. The line holds
    in a week in which blue lies above grey."""
    return two_lines_by_week(
        tables,
        folder,
        "reduced_share_by_week",
        "Pieces bought at a reduced price in the week: customers with a yes, and with a no",
        "Share of the pieces that the buyers of each group bought in the live week. "
        '"Reduced" is\nread by the regular price that was known on the first morning of the '
        "week.",
        ("yes_reduced_share", COLOUR[YES_BY_THE_SCORE], YES_BY_THE_SCORE),
        ("no_reduced_share", COLOUR[NO_BY_THE_SCORE], NO_BY_THE_SCORE),
    )


# ----------------------------------------------------------------------------------------
# The score next to the simple rule
# ----------------------------------------------------------------------------------------


def bought_label(row: Row) -> str:
    """The words at the end of a bar of "bought in their week"."""
    if row["customer_weeks"] == 0:
        return NO_CUSTOMERS
    return share_or(row["share_that_bought"])


def reduced_label(row: Row) -> str:
    """The words at the end of a bar of "pieces that were reduced"."""
    if row["customer_weeks"] == 0:
        return NO_CUSTOMERS
    if row["pieces"] == 0:
        return NOTHING_BOUGHT
    return share_or(row["reduced_share"])


def score_and_simple_rule(tables: Tables, folder: Path) -> Path:
    """Both measures of the test over all live weeks, for the four groups of customers."""
    by_name = totals(tables)
    rows = [by_name[name] for name in WHO]
    bought = [bought_label(row) for row in rows]
    reduced = [reduced_label(row) for row in rows]
    figure = two_panels(
        bar_chart_height(len(rows)) + 0.32,
        "The two measures of the test, for the score and for the simple rule",
        "All live weeks together. A customer with a score in several weeks counts once for "
        "each week.\nEach panel has a scale of its own.",
        list(WHO),
        [COLOUR[name] for name in WHO],
        (
            "Bought in their week",
            [length(row["share_that_bought"]) for row in rows],
            bought,
        ),
        (
            "Of the pieces they bought: reduced",
            [length(row["reduced_share"]) for row in rows],
            reduced,
        ),
        below=about_what_is_not_shown(bought + reduced),
    )
    return save(figure, folder, "score_and_simple_rule")


# ----------------------------------------------------------------------------------------
# The score in bands
# ----------------------------------------------------------------------------------------


def score_bands(tables: Tables, folder: Path) -> Path:
    """How the scored customers spread over the bands of the score, and who bought."""
    rows = bands(tables)
    names = [str(row["band"]) for row in rows]
    sizes = [share_or(row["share_of_customer_weeks"]) for row in rows]
    bought = [bought_label(row) for row in rows]
    figure = two_panels(
        bar_chart_height(len(rows)) + 0.32,
        "The discount score in bands of ten points: how many customers, and who bought",
        f"All live weeks together. The answer is yes from a score of {YES_FROM_SCORE} on "
        f"(blue) and no below it (grey).\nEach panel has a scale of its own.",
        names,
        [
            COLOUR[YES_BY_THE_SCORE] if row["answer_is_yes"] else COLOUR[NO_BY_THE_SCORE]
            for row in rows
        ],
        (
            "Share of all scored customers",
            [length(row["share_of_customer_weeks"]) for row in rows],
            sizes,
        ),
        (
            "Bought in their week",
            [length(row["share_that_bought"]) for row in rows],
            bought,
        ),
        below=about_what_is_not_shown(sizes + bought),
    )
    return save(figure, folder, "score_bands")


# ----------------------------------------------------------------------------------------
# The answers by customer group
# ----------------------------------------------------------------------------------------


def yes_label(row: Row) -> str:
    """The words at the end of the bar of a customer group."""
    if row["scored_customers"] == 0:
        return NO_SCORED_CUSTOMERS
    return share_or(row["share_of_scored_customers_with_a_yes"])


def yes_by_group(tables: Tables, folder: Path) -> Path:
    """One bar per customer group: the share of its scored customers with a yes."""
    rows = groups(tables)
    names = [str(row["customer_group"]) for row in rows]
    shares = [length(row["share_of_scored_customers_with_a_yes"]) for row in rows]
    labels = [yes_label(row) for row in rows]
    below = about_what_is_not_shown(labels)
    day = weeks(tables)[0]["week_start"] if weeks(tables) else None
    height = bar_chart_height(len(rows)) + ROOM_FOR_A_LINE * len(below)
    figure, axes = new_chart(
        height,
        "Share of the scored customers of each customer group whose answer is yes",
        "The groups of step 2B.1"
        + (f", and the answers for the week from {day_text(day)}." if day else "."),
        left=1.35,
        right=1.6,
        top=0.8,
        bottom=0.12 + ROOM_FOR_A_LINE * len(below),
    )
    bars(
        figure,
        axes,
        names,
        shares,
        labels,
        colour=COLOUR[YES_BY_THE_SCORE],
        longest=max([*shares, 0.0001]) * 1.05,
    )
    if below:
        footnote(figure, height, "\n".join(below))
    return save(figure, folder, "yes_by_group")


CHARTS = (
    bought_by_week,
    reduced_share_by_week,
    score_and_simple_rule,
    score_bands,
    yes_by_group,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw every chart of the page and return the files."""
    return [chart(tables, folder) for chart in CHARTS]


# The size of a picture in dots, for the tests: every chart is as wide as the others.
WIDTH_IN_DOTS = round(WIDTH * DPI)
