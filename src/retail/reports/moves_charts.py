"""Draw the charts of the page of step 2B.2: how customers move between the groups in a year.

Each chart is a picture (a PNG file) in reports/customer_moves/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the full data. moves_page.py calls draw_all and writes the page.

The charts use the parts that all charts of the project share (charts.py) and the colours of
the charts of step 2B.1 (groups_charts.py), and follow the same rules: one colour for one
series, text in black or grey, a number at the end of every bar and in every cell. Two forms
are used:

- Two panels side by side. Each panel holds one bar per customer group, and both panels use
  one scale, so a bar on the left can be set against the bar next to it on the right.
- A grid of cells with a row for each group of the earlier day and a column for each group
  of the later day. Every cell holds its number. The darker the cell, the larger the share,
  in one colour from light to dark.

No count of 1 to 9 customers is shown on any page of the project. The tables leave such a
count empty, together with the figures that rest on it. A chart then draws a bar of no
length, or a grey cell, and says "not shown". A line of words under the chart says what that
means.

This file was written before the tables of the step had been printed, so no chart knows
what its numbers will be.
"""

from __future__ import annotations

import textwrap
from collections.abc import Callable, Sequence
from datetime import timedelta
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from retail.reports.answers import SMALLEST_GROUP
from retail.reports.charts import (
    BAND,
    BLUE,
    BLUES,
    DPI,
    GREY_INK,
    INK,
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
from retail.reports.customer_groups import BACK, FREQUENT, GONE, NEW, NO_PURCHASE_YET
from retail.reports.customer_moves import (
    EARLIER_GROUPS,
    GONE_OR_NO_PURCHASE_YET,
    LATER_GROUPS,
    NEW_OR_BACK,
    ORDER_OF_FREQUENT,
    ORDER_OF_GONE,
    WEEKS_APART,
)
from retail.reports.groups_charts import (
    CELLS,
    NO_CUSTOMERS,
    NOT_SHOWN,
    NOTHING_TO_COUNT,
    ROOM_FOR_A_LINE,
    last_day_afterwards,
)

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]

FOLDER = Path("reports/customer_moves/charts")

# The later of the two days: the morning after the last day of the data. dbt works out the
# same day (dbt/macros/days_of_the_moves.sql), and a test makes sure that the two agree.
LATER_DAY = last_day_afterwards() + timedelta(days=1)
# The earlier day lies 52 weeks before it. The 52 weeks before the earlier day are year 1 of
# the data, and the 52 weeks between the two days are year 2.
EARLIER_DAY = LATER_DAY - timedelta(weeks=WEEKS_APART)

# The groups of the later day that one group of the earlier day stands for. On the earlier
# day two pairs of groups are one group each, so a comparison of the two days adds the two
# groups of a pair up on the later day.
SAME_ON_THE_LATER_DAY = {
    name: {NEW_OR_BACK: (NEW, BACK), GONE_OR_NO_PURCHASE_YET: (GONE, NO_PURCHASE_YET)}.get(
        name, (name,)
    )
    for name in EARLIER_GROUPS
}
# The groups of the earlier day whose customers bought in year 1: all but the last one.
BOUGHT_IN_YEAR_1 = tuple(name for name in EARLIER_GROUPS if name != GONE_OR_NO_PURCHASE_YET)

# The room for the names of the groups at the left of a chart, in inches. The longest name,
# "Gone or No purchase yet", has to fit.
ROOM_FOR_A_NAME = 1.95
# How high a row of a grid is, in inches, and the room above a grid: the title, the subtitle
# and the names of the columns, which take up to two lines.
ROW_OF_A_GRID = 0.4
ABOVE_A_GRID = 1.22
# How wide a name of a column of a grid may be before it goes on in a second line, and how
# wide a name of a row, in letters.
LETTERS_IN_A_COLUMN_NAME = 11
LETTERS_IN_A_ROW_NAME = 23
# The line under a chart of bars in which a figure is "not shown". Not every bar of this
# page is a share, so the line speaks of a figure.
FIGURE_NOT_SHOWN = (
    f'"{NOT_SHOWN}": the figure rests on a count of 1 to {SMALLEST_GROUP - 1} customers.'
)
# The line under a grid in which a share is not shown.
DASH_IS_NOT_SHOWN = (
    f"\u2013  A count of 1 to {SMALLEST_GROUP - 1} customers is not shown, "
    "and neither is its share."
)


# ----------------------------------------------------------------------------------------
# Reading the tables
# ----------------------------------------------------------------------------------------


def pairs(tables: Tables) -> dict[tuple[str, str], Row]:
    """The rows of the table customer_moves, by the names of the earlier and the later group."""
    return {
        (str(row["earlier_group"]), str(row["later_group"])): row
        for row in tables["customer_moves"]
    }


def earlier_groups(tables: Tables) -> Rows:
    """The rows of the table customer_moves_by_earlier_group, in the order of a page."""
    return sorted(
        tables["customer_moves_by_earlier_group"], key=lambda row: row["earlier_group_order"]
    )


def size_of_the_later_group(tables: Tables, name: str) -> int | None:
    """How many customers a group of the later day has, or nothing if that is not shown.

    The table of moves gives the size of a later group in each row of that group, and the
    same in each. The first group of the earlier day is as good as any.
    """
    return pairs(tables)[EARLIER_GROUPS[0], name]["customers_of_the_later_group"]


def all_customers(tables: Tables) -> int | None:
    """How many customers the groups of the earlier day hold together, if every size is shown."""
    sizes = [row["customers"] for row in earlier_groups(tables)]
    return None if None in sizes else sum(sizes)


def share_on_the_later_day(tables: Tables, earlier_name: str) -> float | None:
    """The share of all customers who are, on the later day, in what the earlier day calls
    one group: a group of the same name, or the two groups of a pair added up."""
    everybody = all_customers(tables)
    sizes = [size_of_the_later_group(tables, name) for name in SAME_ON_THE_LATER_DAY[earlier_name]]
    if not everybody or None in sizes:
        return None
    return sum(sizes) / everybody


def per_customer(row: Row, column: str) -> float | None:
    """A figure of a group of the earlier day divided by its customers, if both are shown."""
    if row[column] is None or not row["customers"]:
        return None
    return row[column] / row["customers"]


def share_of_the_earlier_group(tables: Tables, earlier: str, later: str) -> object:
    """A cell of the grid of where the customers went: of the customers of an earlier group,
    the share who are in a later group. NOTHING_TO_COUNT if the earlier group has nobody."""
    row = pairs(tables)[earlier, later]
    if row["share_of_the_earlier_group"] is None and row["customers_of_the_earlier_group"] == 0:
        return NOTHING_TO_COUNT
    return row["share_of_the_earlier_group"]


def share_of_the_later_group(tables: Tables, earlier: str, later: str) -> object:
    """A cell of the grid of where the customers came from: of the customers of a later
    group, the share who were in an earlier group. NOTHING_TO_COUNT if the later group has
    nobody."""
    row = pairs(tables)[earlier, later]
    if row["share_of_the_later_group"] is None and row["customers_of_the_later_group"] == 0:
        return NOTHING_TO_COUNT
    return row["share_of_the_later_group"]


# ----------------------------------------------------------------------------------------
# The parts that the charts of this page share
# ----------------------------------------------------------------------------------------


def length_of_a_bar(value: object) -> float:
    """The length of a bar: the figure, or no length where the table shows none."""
    return 0.0 if value is None else float(value)


def label_of_a_bar(value: object, customers: object, as_text: Callable[[float], str]) -> str:
    """What is written at the end of a bar.

    The figure itself, "no customers" for a group that has nobody to count, and "not shown"
    where the table leaves the figure empty because it rests on a count of 1 to 9 customers.
    """
    if value is not None:
        return as_text(float(value))
    return NO_CUSTOMERS if customers == 0 else NOT_SHOWN


def one_digit_percent(value: float) -> str:
    return percent(value, 1)


def one_digit(value: float) -> str:
    return f"{value:.1f}"


def about_figures_not_shown(labels: Sequence[str]) -> list[str]:
    """The line of words that a chart of bars needs when one of its figures is not shown."""
    return [FIGURE_NOT_SHOWN] if NOT_SHOWN in labels else []


def two_panels(
    title: str,
    subtitle: str,
    names: Sequence[str],
    left_panel: tuple[str, Sequence[object], Sequence[str]],
    right_panel: tuple[str, Sequence[object], Sequence[str]],
    colours: tuple[Sequence[str], Sequence[str]] | None = None,
    kinds: Sequence[tuple[str, str]] = (),
) -> Figure:
    """Two panels of bars side by side, with one row for each name and one scale for both.

    Each panel is given as its heading, its figures and what is written at the end of each
    bar. A figure that the table does not show is drawn as a bar of no length, and a line
    under the panels says what "not shown" means. The chart is higher by the room for that
    line.

    All bars are blue. If the bars are of two kinds, "colours" names the colour of each bar
    of each panel, and "kinds" says which colour is which kind, in a key under the subtitle.
    """
    below = about_figures_not_shown([*left_panel[2], *right_panel[2]])
    room_for_the_key = 0.3 if kinds else 0.0
    left, gap, right = ROOM_FOR_A_NAME, 1.1, 0.95
    top = 1.12 + room_for_the_key
    bottom = 0.12 + ROOM_FOR_A_LINE * len(below)
    height = bar_chart_height(len(names)) + 0.32 + room_for_the_key + ROOM_FOR_A_LINE * len(below)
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
    if kinds:
        key(figure, height, list(kinds), top=0.78)

    lengths = [
        [length_of_a_bar(value) for value in values] for _, values, _ in (left_panel, right_panel)
    ]
    # Room at the end of the longest bar for its number, and for the words "not shown" even
    # if no figure is known.
    longest = max([length for panel_lengths in lengths for length in panel_lengths] + [0.0])
    longest = longest * 1.3 if longest > 0 else 1.0
    for place, (axes, (heading, _, labels), row_names) in enumerate(
        ((first, left_panel, list(names)), (second, right_panel, [""] * len(names)))
    ):
        bars(
            figure,
            axes,
            row_names,
            lengths[place],
            list(labels),
            colour=BLUE,
            longest=longest,
            colours=None if colours is None else list(colours[place]),
        )
        axes.annotate(
            heading, (0, 1), xycoords="axes fraction", xytext=(0, 9), textcoords="offset points",
            ha="left", va="bottom", fontsize=TEXT_SIZE, color=INK, fontweight="bold",
            annotation_clip=False,
        )  # fmt: skip
    if below:
        footnote(figure, height, "\n".join(below))
    return figure


def in_lines(name: str, letters: int) -> str:
    """A name in lines of at most so many letters, broken between words."""
    return "\n".join(textwrap.wrap(name, letters, break_long_words=False))


def grid_of_moves(title: str, subtitle: str, shares: Sequence[Sequence[object]]) -> Figure:
    """A grid with a row for each group of the earlier day and a column for each group of
    the later day, and a share in every cell.

    The darker a cell, the larger its share. All cells share one scale, from a share of
    nothing to the largest share of the grid. A share that the table does not show is a grey
    cell with a dash, and a line under the grid says what the dash stands for. A share that
    does not exist, because the group has nobody, is a blank cell.
    """
    row_names, column_names = EARLIER_GROUPS, LATER_GROUPS
    hidden = any(share is None for row in shares for share in row)
    height = ABOVE_A_GRID + len(row_names) * ROW_OF_A_GRID + (0.42 if hidden else 0.12)
    left, right, top = ROOM_FOR_A_NAME, 0.2, ABOVE_A_GRID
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
        [in_lines(name, LETTERS_IN_A_COLUMN_NAME) for name in column_names],
    )
    axes.set_yticks(
        [place + 0.5 for place in range(len(row_names))],
        [in_lines(name, LETTERS_IN_A_ROW_NAME) for name in row_names],
    )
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
        footnote(figure, height, DASH_IS_NOT_SHOWN)
    return figure


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def groups_on_the_two_days(tables: Tables, folder: Path) -> Path:
    """Two panels: how big each group is on the earlier day and on the later day.

    The rows are the six groups of the earlier day. On the later day the two groups of a
    pair are added up, so that a row compares like with like.
    """
    rows = earlier_groups(tables)
    names = [str(row["earlier_group"]) for row in rows]
    earlier = [row["share_of_customers"] for row in rows]
    later = [share_on_the_later_day(tables, name) for name in names]
    figure = two_panels(
        "How big each group is on the two days",
        f"Shares of all customers. On {day_text(LATER_DAY)}, {NEW} and {BACK} are added up, "
        f"and so are {GONE} and {NO_PURCHASE_YET}.",
        names,
        (
            f"On {day_text(EARLIER_DAY)}",
            earlier,
            [label_of_a_bar(value, None, one_digit_percent) for value in earlier],
        ),
        (
            f"On {day_text(LATER_DAY)}",
            later,
            [label_of_a_bar(value, None, one_digit_percent) for value in later],
        ),
    )
    return save(figure, folder, "groups_on_the_two_days")


def where_the_customers_went(tables: Tables, folder: Path) -> Path:
    """A grid: of the customers of each group of the earlier day, the share in each group
    of the later day. Each row adds up to 100%."""
    figure = grid_of_moves(
        "Where the customers of each group stand a year later",
        f"Rows: the group on {day_text(EARLIER_DAY)}. Columns: the group on "
        f"{day_text(LATER_DAY)}. Each row adds up to 100%.",
        [
            [share_of_the_earlier_group(tables, earlier, later) for later in LATER_GROUPS]
            for earlier in EARLIER_GROUPS
        ],
    )
    return save(figure, folder, "where_the_customers_went")


def where_the_customers_came_from(tables: Tables, folder: Path) -> Path:
    """A grid: of the customers of each group of the later day, the share who were in each
    group of the earlier day. Each column adds up to 100%."""
    figure = grid_of_moves(
        "Where the customers of each group stood a year before",
        f"Rows: the group on {day_text(EARLIER_DAY)}. Columns: the group on "
        f"{day_text(LATER_DAY)}. Each column adds up to 100%.",
        [
            [share_of_the_later_group(tables, earlier, later) for later in LATER_GROUPS]
            for earlier in EARLIER_GROUPS
        ],
    )
    return save(figure, folder, "where_the_customers_came_from")


def gone_and_frequent_a_year_later(tables: Tables, folder: Path) -> Path:
    """Two panels for the check: of the customers of each group of the earlier day, the
    share who are Gone a year later and the share who are Frequent a year later.

    The groups that have a place in an order of the check are dark, the others are light,
    and a key says which is which. "Gone or No purchase yet" is not drawn: the check does
    not ask about it, and its shares say how the customer file is made up.
    """
    rows = pairs(tables)
    sizes = {str(row["earlier_group"]): row["customers"] for row in earlier_groups(tables)}
    names = list(BOUGHT_IN_YEAR_1)
    in_an_order, without_a_place = BLUE, BLUES[0]
    panels = []
    colours = []
    for later, order in ((GONE, ORDER_OF_GONE), (FREQUENT, ORDER_OF_FREQUENT)):
        shares = [rows[name, later]["share_of_the_earlier_group"] for name in names]
        panels.append(
            (
                f"{later} a year later",
                shares,
                [
                    label_of_a_bar(share, sizes[name], one_digit_percent)
                    for name, share in zip(names, shares, strict=True)
                ],
            )
        )
        colours.append([in_an_order if name in order else without_a_place for name in names])
    figure = two_panels(
        f"How many customers of each group are {GONE} or {FREQUENT} a year later",
        f"Shares of the customers of each group of {day_text(EARLIER_DAY)}, by their group on "
        f"{day_text(LATER_DAY)}. One scale for both panels.",
        names,
        panels[0],
        panels[1],
        colours=(colours[0], colours[1]),
        kinds=[
            (in_an_order, "Groups with a place in this order of the check"),
            (without_a_place, "Groups without a place set in advance"),
        ],
    )
    return save(figure, folder, "gone_and_frequent_a_year_later")


def weeks_before_and_after(tables: Tables, folder: Path) -> Path:
    """Two panels: in how many weeks a customer of each group of the earlier day bought, in
    the year before that day and in the year after it."""
    rows = earlier_groups(tables)
    names = [str(row["earlier_group"]) for row in rows]
    panels = []
    for heading, column in (
        ("Year 1, before that day", "customer_weeks_with_purchase_year_1"),
        ("Year 2, after that day", "customer_weeks_with_purchase_year_2"),
    ):
        weeks = [per_customer(row, column) for row in rows]
        panels.append(
            (
                heading,
                weeks,
                [
                    label_of_a_bar(value, row["customers"], one_digit)
                    for row, value in zip(rows, weeks, strict=True)
                ],
            )
        )
    figure = two_panels(
        "In how many weeks of a year a customer of each group bought",
        f"Weeks with a purchase per customer, out of 52, by the group of "
        f"{day_text(EARLIER_DAY)}. One scale for both panels.",
        names,
        panels[0],
        panels[1],
    )
    return save(figure, folder, "weeks_before_and_after")


def spend_before_and_after(tables: Tables, folder: Path) -> Path:
    """Two panels: the share of each group of the earlier day in all that was spent, in the
    year before that day and in the year after it."""
    rows = earlier_groups(tables)
    names = [str(row["earlier_group"]) for row in rows]
    panels = []
    for heading, column in (
        ("Share of the spend of year 1", "share_of_spend_year_1"),
        ("Share of the spend of year 2", "share_of_spend_year_2"),
    ):
        shares = [row[column] for row in rows]
        panels.append(
            (
                heading,
                shares,
                [label_of_a_bar(value, None, one_digit_percent) for value in shares],
            )
        )
    figure = two_panels(
        "How much of each year's spend the groups stand for",
        f"The groups of {day_text(EARLIER_DAY)}. Year 1 is the 52 weeks before that day, "
        f"year 2 the 52 weeks after it. One scale for both panels.",
        names,
        panels[0],
        panels[1],
    )
    return save(figure, folder, "spend_before_and_after")


CHARTS = (
    groups_on_the_two_days,
    where_the_customers_went,
    gone_and_frequent_a_year_later,
    where_the_customers_came_from,
    weeks_before_and_after,
    spend_before_and_after,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw every chart of the page and return the files."""
    return [chart(tables, folder) for chart in CHARTS]


# The size of a picture in dots, for the tests: every chart is as wide as the others.
WIDTH_IN_DOTS = round(WIDTH * DPI)
