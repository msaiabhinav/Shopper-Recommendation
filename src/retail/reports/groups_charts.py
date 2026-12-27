"""Draw the charts of the page of step 2B.1: the customer groups and a profile of each.

Each chart is a picture (a PNG file) in reports/customer_groups/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the full data. groups_page.py calls draw_all and writes the page.

The charts use the parts that all charts of the project share (charts.py), and follow the
same rules: one colour for one series, text in black or grey, a number at the end of every
bar. Two things are new here:

- Two panels side by side. Each panel holds one bar per customer group, and both panels use
  one scale, so a bar on the left can be set against the bar next to it on the right.
- A grid of cells, for a table of shares with a row for each customer group. Every cell
  holds its number. The darker the cell, the larger the share, in one colour from light to
  dark.

No count of 1 to 9 customers is shown on any page of the project. The tables leave such a
count empty, together with the figures that rest on it. A chart then draws a bar of no
length, or a grey cell, and says "not shown". A line of words under the chart says what that
means.
"""

from __future__ import annotations

import textwrap
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from retail.propensity.plan import LIVE_WEEKS, the_plan
from retail.reports.answers import SMALLEST_GROUP
from retail.reports.charts import (
    BAND,
    BLUE,
    BLUES,
    DPI,
    GREY_INK,
    INK,
    ORANGE,
    SURFACE,
    TEXT_SIZE,
    WIDTH,
    bar_chart_height,
    bars,
    day_text,
    footnote,
    key,
    new_chart,
    percent,
    save,
)
from retail.reports.customer_groups import GROUPS, NO_PURCHASE_YET, ORDER_OF_THE_CHECK
from retail.reports.model_charts import MOST_OFTEN, NAME_OF_RULE

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]

FOLDER = Path("reports/customer_groups/charts")

# The day of the groups: the first day of the first live week, a Wednesday. dbt works out the
# same day (dbt/macros/day_of_the_groups.sql), and a test makes sure that the two agree.
DAY = the_plan().first_live_week
# The weeks after the day of the groups in which the page looks at what each group did.
WEEKS_AFTERWARDS = LIVE_WEEKS
# The groups that can have a score for the week of the day of the groups: every group but
# "Gone" and "No purchase yet", whose customers did not buy in the 52 weeks before.
GROUPS_WITH_A_SCORE = GROUPS[:6]

# What a chart writes where a table leaves a figure empty.
NOT_SHOWN = "not shown"
# What stands in a grid of cells for a share that does not exist: a group without any
# customer has no share of its customers in an age group. Its cell is left blank.
NOTHING_TO_COUNT = "nothing to count"
# What a chart writes for a share of the customers of a group that has no customer.
NO_CUSTOMERS = "no customers"
# The line under a chart of bars in which a share is "not shown".
WHY_NOT_SHOWN = f'"{NOT_SHOWN}": the share rests on a count of 1 to {SMALLEST_GROUP - 1} customers.'
# The line under the chart of what each group did next. The customer file covers the whole
# time of the data, so everybody whose first purchase came after the day of the groups is in
# the group "No purchase yet". Its bar is no finding about customers who have not bought.
ABOUT_NO_PURCHASE_YET = (
    f"{NO_PURCHASE_YET} holds every customer whose first purchase came in these weeks. "
    f"Its bar says how the customer file is made up."
)
# How much higher a chart is for each line of words under it, in inches.
ROOM_FOR_A_LINE = 0.3
# The colours of a grid of cells, from a share of nothing to the largest share of the grid:
# one blue from very light to dark. The darkest one is still light enough for black text.
CELLS = LinearSegmentedColormap.from_list(
    "from light to dark", ["#eaf3fe", "#cce3fd", BLUES[0], BLUES[1]]
)


# ----------------------------------------------------------------------------------------
# Reading the tables
# ----------------------------------------------------------------------------------------


def groups(tables: Tables) -> Rows:
    """The rows of the table customer_groups, in the order of a page."""
    return sorted(tables["customer_groups"], key=lambda row: row["group_order"])


def groups_and_the_model(tables: Tables) -> Rows:
    """The rows of the table customer_groups_and_the_model, in the order of a page."""
    return sorted(tables["customer_groups_and_the_model"], key=lambda row: row["group_order"])


def age_groups(tables: Tables) -> list[str]:
    """The names of the age groups, from the youngest to "Age not known"."""
    rows = sorted(tables["customer_groups_by_age_group"], key=lambda row: row["age_group_order"])
    return list(dict.fromkeys(str(row["age_group"]) for row in rows))


def index_groups(tables: Tables) -> list[str]:
    """The names of the index groups: the one with the most pieces first.

    The pieces are those that the tables show, added up over the customer groups. They are
    whole numbers, so the order is the same on every build. Two index groups with the same
    number of pieces stand in the order of the alphabet.
    """
    pieces: dict[str, int] = {}
    for row in tables["customer_groups_by_index_group"]:
        name = str(row["index_group_name"])
        pieces[name] = pieces.get(name, 0) + (row["pieces_last_52"] or 0)
    return sorted(pieces, key=lambda name: (-pieces[name], name))


def by_age_group(tables: Tables) -> dict[tuple[str, str], Row]:
    """The rows of customer_groups_by_age_group, by customer group and age group."""
    return {
        (str(row["customer_group"]), str(row["age_group"])): row
        for row in tables["customer_groups_by_age_group"]
    }


def by_index_group(tables: Tables) -> dict[tuple[str, str], Row]:
    """The rows of customer_groups_by_index_group, by customer group and index group."""
    return {
        (str(row["customer_group"]), str(row["index_group_name"])): row
        for row in tables["customer_groups_by_index_group"]
    }


def share_in_a_cell(row: Row, column: str) -> object:
    """A share of a table by age group or by index group, as a grid of cells takes it.

    The share itself, nothing where the table leaves it empty because it rests on a count of
    1 to 9 customers, and NOTHING_TO_COUNT where the group has nobody to count.
    """
    if row[column] is None and row["customers"] == 0:
        return NOTHING_TO_COUNT
    return row[column]


def last_day_afterwards() -> date:
    """The last day of the weeks after the day of the groups: the last day of the data."""
    return DAY + timedelta(weeks=WEEKS_AFTERWARDS) - timedelta(days=1)


def first_day_before() -> date:
    """The first day of the 52 weeks before the day of the groups."""
    return DAY - timedelta(weeks=52)


# ----------------------------------------------------------------------------------------
# The parts that the charts of this page share
# ----------------------------------------------------------------------------------------


def share_or_nothing(value: object) -> float:
    """The length of a bar: the share, or no length where the table shows none."""
    return 0.0 if value is None else float(value)


def share_as_text(value: object) -> str:
    return NOT_SHOWN if value is None else percent(float(value), 1)


def about_shares_not_shown(shares: Sequence[object]) -> list[str]:
    """The line of words that a chart of bars needs when one of its shares is not shown."""
    return [WHY_NOT_SHOWN] if any(share is None for share in shares) else []


def below_what_each_group_did(tables: Tables) -> list[str]:
    """The lines of words under the chart of what each group did next.

    One line about the group "No purchase yet", if the chart shows that somebody of it
    bought in the weeks afterwards. And one line about shares that are not shown, if any.
    """
    lines = []
    for row in groups(tables):
        share = row["share_who_bought_afterwards"]
        if row["customer_group"] == NO_PURCHASE_YET and share is not None and share > 0:
            lines.append(ABOUT_NO_PURCHASE_YET)
    shown = [row["share_who_bought_afterwards"] for row in groups(tables) if row["customers"] != 0]
    return lines + about_shares_not_shown(shown)


def two_panels(
    height: float,
    title: str,
    subtitle: str,
    names: Sequence[str],
    left_panel: tuple[str, Sequence[object], str],
    right_panel: tuple[str, Sequence[object], str],
) -> Figure:
    """Two panels of bars side by side, with one row for each name and one scale for both.

    Each panel is given as its heading, its shares and its colour. A share that the table
    does not show is drawn as a bar of no length and named "not shown", and a line under
    the panels says what that means. The chart is higher by the room for that line.
    """
    below = about_shares_not_shown(
        [value for _, values, _ in (left_panel, right_panel) for value in values]
    )
    left, gap, right, top = 1.35, 1.1, 0.95, 1.12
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

    shown = [
        float(value) for _, values, _ in (left_panel, right_panel) for value in values if value
    ]
    # Room at the end of the longest bar for its number.
    longest = max(shown, default=1.0) * 1.3
    for axes, (heading, values, colour), row_names in (
        (first, left_panel, list(names)),
        (second, right_panel, [""] * len(names)),
    ):
        bars(
            figure,
            axes,
            row_names,
            [share_or_nothing(value) for value in values],
            [share_as_text(value) for value in values],
            colour=colour,
            longest=longest,
        )
        axes.annotate(
            heading, (0, 1), xycoords="axes fraction", xytext=(0, 9), textcoords="offset points",
            ha="left", va="bottom", fontsize=TEXT_SIZE, color=INK, fontweight="bold",
            annotation_clip=False,
        )  # fmt: skip
    if below:
        footnote(figure, height, "\n".join(below))
    return figure


# The room above a grid of cells, in inches: the title, the subtitle and the names of the
# columns, which can take two lines.
ABOVE_A_GRID = 1.22
# How high a row of a grid is, in inches.
ROW_OF_A_GRID = 0.36


def grid_height(rows: int, with_a_footnote: bool) -> float:
    """The rows of the grid, the room above them, and a line of words below if needed."""
    return ABOVE_A_GRID + rows * ROW_OF_A_GRID + (0.42 if with_a_footnote else 0.12)


def grid_of_shares(
    title: str,
    subtitle: str,
    row_names: Sequence[str],
    column_names: Sequence[str],
    shares: Sequence[Sequence[object]],
) -> Figure:
    """A grid with one cell for each pair of a row and a column, and its share in the cell.

    The darker a cell, the larger its share. All cells share one scale, from a share of
    nothing to the largest share of the grid. A share that the table does not show is a grey
    cell with a dash, and a line under the grid says what the dash stands for. A share that
    does not exist, because the group has nobody, is a blank cell.
    """
    hidden = any(share is None for row in shares for share in row)
    height = grid_height(len(row_names), hidden)
    left, right, top = 1.35, 0.2, ABOVE_A_GRID
    bottom = height - top - len(row_names) * ROW_OF_A_GRID
    figure, axes = new_chart(
        height, title, subtitle, left=left, right=right, top=top, bottom=bottom
    )
    axes.grid(False)
    axes.spines["bottom"].set_visible(False)
    axes.set_xlim(0, len(column_names))
    axes.set_ylim(len(row_names), 0)
    axes.xaxis.tick_top()
    axes.set_xticks(
        [place + 0.5 for place in range(len(column_names))],
        ["\n".join(textwrap.wrap(name, 9, break_long_words=False)) for name in column_names],
    )
    axes.set_yticks([place + 0.5 for place in range(len(row_names))], row_names)
    axes.tick_params(axis="both", colors=INK, pad=6)
    axes.tick_params(axis="y", pad=8)

    known = [
        float(share)
        for row in shares
        for share in row
        if share is not None and share != NOTHING_TO_COUNT
    ]
    largest = max(known, default=0.0) or 1.0
    # A thin gap in the colour of the page parts two cells: a hundredth of an inch on each
    # side of a cell, measured in the units of the grid, where a cell is 1 wide and 1 high.
    gap_across = 0.01 / ((WIDTH - left - right) / len(column_names))
    gap_down = 0.01 / ROW_OF_A_GRID
    for down, row in enumerate(shares):
        for across, share in enumerate(row):
            if share == NOTHING_TO_COUNT:
                continue
            axes.add_patch(
                Rectangle(
                    (across + gap_across, down + gap_down),
                    1 - 2 * gap_across,
                    1 - 2 * gap_down,
                    facecolor=BAND if share is None else CELLS(float(share) / largest),
                    edgecolor="none",
                )
            )
            axes.text(
                across + 0.5,
                down + 0.5,
                "\u2013" if share is None else percent(float(share), 1),
                ha="center",
                va="center",
                fontsize=TEXT_SIZE,
                color=GREY_INK if share is None else INK,
            )
    if hidden:
        footnote(
            figure,
            height,
            "\u2013  A count of 1 to 9 customers is not shown, and neither is its share.",
        )
    return figure


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def customers_and_spend_by_group(tables: Tables, folder: Path) -> Path:
    """Two panels: each group's share of all customers, and of all that was spent.

    The first says how big a group is, the second what it is worth. Both are shares of a
    whole, so they share one scale.
    """
    rows = groups(tables)
    figure = two_panels(
        bar_chart_height(len(rows)) + 0.32,
        "How big each customer group is, and how much of the spend it stands for",
        f"The groups as they were on {day_text(DAY)}. The spend is that of the 52 weeks "
        f"before that day. One scale for both panels.",
        [str(row["customer_group"]) for row in rows],
        ("Share of all customers", [row["share_of_customers"] for row in rows], BLUE),
        (
            "Share of all that was spent",
            [row["share_of_spend_last_52"] for row in rows],
            BLUE,
        ),
    )
    return save(figure, folder, "customers_and_spend_by_group")


def bought_afterwards_by_group(tables: Tables, folder: Path) -> Path:
    """One bar per group: the share of its customers who bought in the weeks afterwards.

    The five groups of the check are dark, in the order that was set in advance. The groups
    without a set place are light. A key says which is which. Lines of words under the bars
    say how to read the bar of "No purchase yet" and what "not shown" means.
    """
    rows = groups(tables)
    names = [str(row["customer_group"]) for row in rows]
    shares = [row["share_who_bought_afterwards"] for row in rows]
    # A group without any customer has no share: nobody could buy.
    labels = [
        NO_CUSTOMERS if row["customers"] == 0 else share_as_text(share)
        for row, share in zip(rows, shares, strict=True)
    ]
    in_the_check, without_a_place = BLUE, BLUES[0]
    below = below_what_each_group_did(tables)
    height = bar_chart_height(len(rows)) + 0.3 + ROOM_FOR_A_LINE * len(below)
    figure, axes = new_chart(
        height,
        f"Share of each group that bought in the {WEEKS_AFTERWARDS} weeks afterwards",
        f"Customers who bought at least once from {day_text(DAY)} to "
        f"{day_text(last_day_afterwards())}, as a share of the customers of their group.",
        left=1.35,
        right=0.9,
        top=1.1,
        bottom=0.12 + ROOM_FOR_A_LINE * len(below),
    )
    key(
        figure,
        height,
        [
            (in_the_check, f"The groups of the check: {', '.join(ORDER_OF_THE_CHECK)}"),
            (without_a_place, "Groups without a place set in advance"),
        ],
        top=0.78,
    )
    bars(
        figure,
        axes,
        names,
        [share_or_nothing(share) for share in shares],
        labels,
        colours=[in_the_check if name in ORDER_OF_THE_CHECK else without_a_place for name in names],
        # Room for the words "not shown" even if no share is known.
        longest=max([share_or_nothing(share) for share in shares] + [0.01]) * 1.05,
    )
    if below:
        footnote(figure, height, "\n".join(below))
    return save(figure, folder, "bought_afterwards_by_group")


def age_groups_by_group(tables: Tables, folder: Path) -> Path:
    """A grid: a row for each customer group, a column for each age group."""
    rows = by_age_group(tables)
    names = [str(row["customer_group"]) for row in groups(tables)]
    columns = age_groups(tables)
    figure = grid_of_shares(
        "Who is in each group: the customers of a group by age group",
        "Each row is one customer group, and its cells add up to 100%. The darker a cell, the "
        "larger the share.",
        names,
        columns,
        [
            [share_in_a_cell(rows[name, column], "share_of_group") for column in columns]
            for name in names
        ],
    )
    return save(figure, folder, "age_groups_by_group")


def index_groups_by_group(tables: Tables, folder: Path) -> Path:
    """A grid: a row for each customer group that bought, a column for each index group."""
    rows = by_index_group(tables)
    columns = index_groups(tables)
    names = [name for name in GROUPS if any((name, column) in rows for column in columns)]
    figure = grid_of_shares(
        "What each group buys: the pieces of a group by index group",
        f"Pieces bought in the 52 weeks before {day_text(DAY)}. Each row is one customer group, "
        f"and its cells add up to 100%.",
        names,
        columns,
        [
            [share_in_a_cell(rows[name, column], "share_of_group_pieces") for column in columns]
            for name in names
        ],
    )
    return save(figure, folder, "index_groups_by_group")


def groups_in_the_top_tenth(tables: Tables, folder: Path) -> Path:
    """Two panels: which groups the model's top tenth is made of, and the rule's."""
    rows = [
        row for row in groups_and_the_model(tables) if row["customer_group"] in GROUPS_WITH_A_SCORE
    ]
    figure = two_panels(
        bar_chart_height(len(rows)) + 0.32,
        f"Which groups the top tenth is made of, for the week from {day_text(DAY)}",
        "Each bar: the share of a top tenth of the scored customers that belongs to the "
        "group. Gone and No purchase yet have no score.",
        [str(row["customer_group"]) for row in rows],
        (
            "Top tenth of the model",
            [row["share_of_top_tenth_by_model"] for row in rows],
            BLUE,
        ),
        (
            f'Top tenth of the rule "{NAME_OF_RULE[MOST_OFTEN]}"',
            [row["share_of_top_tenth_by_rule"] for row in rows],
            ORANGE,
        ),
    )
    return save(figure, folder, "groups_in_the_top_tenth")


CHARTS = (
    customers_and_spend_by_group,
    bought_afterwards_by_group,
    age_groups_by_group,
    index_groups_by_group,
    groups_in_the_top_tenth,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw every chart of the page and return the files."""
    return [chart(tables, folder) for chart in CHARTS]


# The size of a picture in dots, for the tests: every chart is as wide as the others.
WIDTH_IN_DOTS = round(WIDTH * DPI)
