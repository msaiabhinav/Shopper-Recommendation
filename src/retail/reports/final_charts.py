"""Draw the charts of the page on the final list (step 5.1).

Each chart is a picture (a PNG file) in reports/final_list/charts. It is drawn from the saved
result tables only (collect_answers.py), so every mark in a chart is a number that BigQuery
worked out from the full data. final_page.py calls draw_all and writes the page.

The charts follow the rules written at the top of charts.py, and use its shared parts. A
colour means the same thing in every chart of this page:

    blue   the final list, for the week from 23 Sep 2020
    grey   the weeks on which a part of the list was tested, which the list is set next to

Three forms are used:

- Bars from left to right, one per row, with its number at the end of every bar.
- Two panels of such bars side by side, with one row for each name. Both panels show the
  same measure, so they share one scale: a bar of the same length means the same share in
  both. The heading of a panel says whose shares it shows.
- Three small charts side by side, one for each source of a list of products, on one
  shared scale, with two lines each and a key that says which colour is which.

A figure that a table leaves empty, because it rests on a count of 1 to 9 customers, is
never drawn and never worked out from the figures around it: a bar has no length and the
words "not shown", and a line has a gap there.

This file was written before the tables of the step had been printed, so no chart knows
what its numbers will be.
"""

from __future__ import annotations

import textwrap
from collections.abc import Sequence
from pathlib import Path

from retail.reports import judged_charts, score_charts
from retail.reports.charts import (
    AXIS,
    BLUE,
    DPI,
    GREY_INK,
    GRID,
    INK,
    PX,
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
    save,
)
from retail.reports.discount_score import LIVE_WEEKS
from retail.reports.final_list import (
    KNOWLEDGE,
    KNOWN_HIGH_FROM_PIECES,
    KNOWN_MEDIUM_FROM_PIECES,
    LIST_PLACES,
    NOTES,
    SOURCES,
    THE_WEEK,
)
from retail.reports.groups_charts import NO_CUSTOMERS, NOT_SHOWN, ROOM_FOR_A_LINE
from retail.reports.lists_charts import (
    A_GAP_IS_NOT_SHOWN,
    in_percent,
    name_of_a_tick,
    scale_from_zero,
)
from retail.reports.ranked_charts import PLACES_WITH_A_NAME
from retail.reports.score_charts import (
    NO_SCORED_CUSTOMERS,
    about_what_is_not_shown,
    length,
    share_or,
)

FOLDER = Path("reports/final_list/charts")

Row = dict[str, object]

# The two colours of the page.
OF_THE_LIST = BLUE
OF_THE_TESTED_WEEKS = GREY_INK

# What a bar says where there is nobody to take a share of.
NO_CUSTOMERS_WITH_A_YES = "no customers with a yes"

# How much we know about a customer, as the chart names the three levels.
LEVELS = (
    f"High: {KNOWN_HIGH_FROM_PIECES} pieces or more",
    f"Medium: {KNOWN_MEDIUM_FROM_PIECES} to {KNOWN_HIGH_FROM_PIECES - 1} pieces",
    f"Low: 1 to {KNOWN_MEDIUM_FROM_PIECES - 1} pieces",
)
# The name of a note takes two lines next to its bar, of at most so many letters each.
LETTERS_IN_A_LINE = 24
# The height of a row whose name takes two lines, in inches.
ROW_OF_TWO_LINES = 0.46


# ----------------------------------------------------------------------------------------
# The tables of the final list
# ----------------------------------------------------------------------------------------


def totals(tables: Tables) -> Row:
    """The one row of the final list in a few numbers."""
    return tables["final_list_totals"][0]


def by_group(tables: Tables) -> Rows:
    """The customer groups of the list, in their order."""
    return sorted(tables["final_list_by_group"], key=lambda group: group["group_order"])


def by_note(tables: Tables) -> Rows:
    """The four notes of the list, in their order."""
    return sorted(tables["final_list_by_note"], key=lambda note: note["note_order"])


def by_knowledge(tables: Tables) -> Rows:
    """The three levels of "how much we know", from high to low."""
    return sorted(tables["final_list_by_knowledge"], key=lambda level: level["knowledge_order"])


def by_source(tables: Tables) -> list[dict[str, Row]]:
    """The places of a list, from 1 to 12. Each holds the row of each source."""
    together: dict[object, dict[str, Row]] = {}
    for row in tables["final_list_by_source"]:
        together.setdefault(row["place"], {})[str(row["source_name"])] = row
    return [together[place] for place in sorted(together)]


def models(tables: Tables) -> Row:
    """The one row about the two models behind the list."""
    return tables["final_list_models"][0]


def share_of_the_yes(level: Row, tables: Tables) -> object:
    """Of all customers of the list with a yes: the share at one level of knowledge.

    Nothing if one of the two counts is not shown, or if nobody has a yes.
    """
    of_the_level = level["customers_with_a_yes"]
    of_the_list = totals(tables)["customers_with_a_yes"]
    if of_the_level is None or of_the_list is None or of_the_list == 0:
        return None
    return of_the_level / of_the_list


# ----------------------------------------------------------------------------------------
# The tables of the weeks that were tested
# ----------------------------------------------------------------------------------------


def tested_weeks(tables: Tables) -> Rows:
    """The live weeks of the test of the discount score (step 3.3), in order."""
    return score_charts.weeks(tables)


def tested_groups(tables: Tables) -> Rows:
    """The answers by customer group for the first live week, as step 3.3 counted them."""
    return score_charts.groups(tables)


def tested_notes(tables: Tables) -> list[tuple[object, object]]:
    """Each note over all live weeks of step 3.3 together: its customer-weeks and its share.

    A customer with a score in three weeks counts three times. A count is nothing if a week
    of it is not shown, and so is the share that rests on it: a sum with a part that is not
    shown is not worked out.
    """
    scored = [week["scored_customers"] for week in tested_weeks(tables)]
    of_all = None if None in scored else sum(scored)
    together = []
    for number in range(1, len(NOTES) + 1):
        counts = [
            row["customers"] for row in score_charts.notes(tables) if row["note_order"] == number
        ]
        customers = None if None in counts or not counts else sum(counts)
        share = None if customers is None or not of_all else customers / of_all
        together.append((customers, share))
    return together


def tested_sources(tables: Tables) -> list[dict[str, Row]]:
    """The places of the ranked lists of the live weeks (step 4.3), each with its sources."""
    return judged_charts.by_source(tables)


# ----------------------------------------------------------------------------------------
# Shared parts
# ----------------------------------------------------------------------------------------


def two_panels(
    height: float,
    title: str,
    subtitle: str,
    names: Sequence[str],
    left_panel: tuple[str, str, Sequence[float], Sequence[str]],
    right_panel: tuple[str, str, Sequence[float], Sequence[str]],
    below: Sequence[str] = (),
    left: float = 1.75,
):
    """Two panels of bars side by side, with one row for each name and one scale for both.

    Each panel is given as its heading, its colour, the lengths of its bars and the words
    at their ends. Both panels show the same measure, so the longest bar of the two fills
    its panel and every other bar is measured against it. The lines of "below" are written
    under the panels.
    """
    gap, right, top = 1.25, 1.05, 1.12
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
    # Room for the words at the end of a bar, also if no bar has a length.
    longest = max([*left_panel[2], *right_panel[2], 0.0001]) * 1.05
    for axes, (heading, colour, values, labels), row_names in (
        (first, left_panel, list(names)),
        (second, right_panel, [""] * len(names)),
    ):
        bars(figure, axes, row_names, list(values), list(labels), colour=colour, longest=longest)
        axes.annotate(
            heading, (0, 1), xycoords="axes fraction", xytext=(0, 9), textcoords="offset points",
            ha="left", va="bottom", fontsize=TEXT_SIZE, color=INK, fontweight="bold",
            annotation_clip=False,
        )  # fmt: skip
    if below:
        footnote(figure, height, "\n".join(below))
    return figure


def share_of_a_group(row: Row, customers: str, share: str, nobody: str) -> str:
    """The words at the end of a bar of a group: its share, or why there is none."""
    if row[customers] == 0:
        return nobody
    return share_or(row[share])


# ----------------------------------------------------------------------------------------
# Who is on the list
# ----------------------------------------------------------------------------------------


def who_is_on_the_list(tables: Tables, folder: Path) -> Path:
    """One bar per customer group: its share of the customers of the list."""
    rows = by_group(tables)
    names = [str(row["customer_group"]) for row in rows]
    shares = [length(row["share_of_customers"]) for row in rows]
    labels = [
        share_of_a_group(row, "customers", "share_of_customers", NO_CUSTOMERS) for row in rows
    ]
    below = about_what_is_not_shown(labels)
    height = bar_chart_height(len(rows)) + ROOM_FOR_A_LINE * len(below)
    figure, axes = new_chart(
        height,
        "The customers of the final list, by customer group",
        f"Share of the customers of the list for the week from {day_text(THE_WEEK)}. The "
        "group of a customer is the one of that day.",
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
        colour=OF_THE_LIST,
        longest=max([*shares, 0.0001]) * 1.05,
    )
    if below:
        footnote(figure, height, "\n".join(below))
    return save(figure, folder, "who_is_on_the_list")


# ----------------------------------------------------------------------------------------
# The discount answer by customer group, next to the week that was tested
# ----------------------------------------------------------------------------------------


def yes_on_the_list_by_group(tables: Tables, folder: Path) -> Path:
    """Two panels, one row per customer group: the share with a yes on the list, and in the
    first live week of the test of step 3.3."""
    rows, tested = by_group(tables), tested_groups(tables)
    names = [str(row["customer_group"]) for row in rows]
    on_the_list = [
        share_of_a_group(row, "customers", "share_with_a_yes", NO_CUSTOMERS) for row in rows
    ]
    in_the_test = [
        share_of_a_group(
            row, "scored_customers", "share_of_scored_customers_with_a_yes", NO_SCORED_CUSTOMERS
        )
        for row in tested
    ]
    weeks = tested_weeks(tables)
    tested_day = f"the week from {day_text(weeks[0]['week_start'])}" if weeks else "the tested week"
    figure = two_panels(
        bar_chart_height(len(rows)) + 0.32,
        "Customers whose answer is yes, by customer group: the list and the tested week",
        "Share of the customers of each group. The groups of each panel are those of the "
        "first day of its\nweek. Both panels have the same scale.",
        names,
        (
            f"The final list, week from {day_text(THE_WEEK)}",
            OF_THE_LIST,
            [length(row["share_with_a_yes"]) for row in rows],
            on_the_list,
        ),
        (
            f"The test of step 3.3, {tested_day}",
            OF_THE_TESTED_WEEKS,
            [length(row["share_of_scored_customers_with_a_yes"]) for row in tested],
            in_the_test,
        ),
        below=about_what_is_not_shown(on_the_list + in_the_test),
        left=1.35,
    )
    return save(figure, folder, "yes_on_the_list_by_group")


# ----------------------------------------------------------------------------------------
# The four notes, next to the weeks that were tested
# ----------------------------------------------------------------------------------------


def notes_of_the_list(tables: Tables, folder: Path) -> Path:
    """Two panels, one row per note: its share on the list, and over the live weeks."""
    rows, tested = by_note(tables), tested_notes(tables)
    names = [textwrap.fill(str(row["note"]), LETTERS_IN_A_LINE) for row in rows]
    on_the_list = [share_or(row["share_of_customers"]) for row in rows]
    in_the_test = [share_or(share) for _, share in tested]
    figure = two_panels(
        0.92 + ROW_OF_TWO_LINES * len(rows) + 0.32,
        "The four notes: the list and the weeks that were tested",
        "Share of the customers who get each note. Every customer has exactly one note. "
        "Both panels have\nthe same scale.",
        names,
        (
            f"The final list, week from {day_text(THE_WEEK)}",
            OF_THE_LIST,
            [length(row["share_of_customers"]) for row in rows],
            on_the_list,
        ),
        (
            f"The {LIVE_WEEKS} live weeks of step 3.3 together",
            OF_THE_TESTED_WEEKS,
            [length(share) for _, share in tested],
            in_the_test,
        ),
        below=about_what_is_not_shown(on_the_list + in_the_test),
        left=1.95,
    )
    return save(figure, folder, "notes_of_the_list")


# ----------------------------------------------------------------------------------------
# How much is known
# ----------------------------------------------------------------------------------------


def yes_at_a_level(level: Row, tables: Tables) -> str:
    """The words at the end of a bar of the customers with a yes at one level."""
    if totals(tables)["customers_with_a_yes"] == 0:
        return NO_CUSTOMERS_WITH_A_YES
    return share_or(share_of_the_yes(level, tables))


def how_much_is_known(tables: Tables, folder: Path) -> Path:
    """Two panels, one row per level: all customers of the list, and those with a yes."""
    rows = by_knowledge(tables)
    names = [LEVELS[KNOWLEDGE.index(str(row["how_much_we_know"]))] for row in rows]
    of_all = [share_or(row["share_of_customers"]) for row in rows]
    of_the_yes = [yes_at_a_level(row, tables) for row in rows]
    figure = two_panels(
        bar_chart_height(len(rows)) + 0.32,
        "How much is known about a customer: the whole list, and the customers with a yes",
        "Share of the customers at each level. A level says how many pieces the customer "
        "bought in the\n52 weeks before the week of the list. Both panels have the same "
        "scale.",
        names,
        (
            "Of all customers of the list",
            OF_THE_LIST,
            [length(row["share_of_customers"]) for row in rows],
            of_all,
        ),
        (
            "Of the customers with a yes",
            OF_THE_LIST,
            [length(share_of_the_yes(row, tables)) for row in rows],
            of_the_yes,
        ),
        below=about_what_is_not_shown(of_all + of_the_yes),
        left=2.2,
    )
    return save(figure, folder, "how_much_is_known")


# ----------------------------------------------------------------------------------------
# Where the products of the lists come from
# ----------------------------------------------------------------------------------------


def a_source_is_not_shown(tables: Tables) -> bool:
    """True if a share of a source is left empty, on the list or in the live weeks."""
    return any(
        row[name][column] is None
        for rows, column in (
            (by_source(tables), "share_of_customers"),
            (tested_sources(tables), "share_of_customer_weeks"),
        )
        for row in rows
        for name in SOURCES
    )


def sources_of_the_lists(tables: Tables, folder: Path) -> Path:
    """Three small charts, one for each source: at each place of a list, the share of the
    lists whose product comes from the source. Blue is the final list, and grey are the
    lists of the live weeks that step 4.3 judged."""
    shares = {
        OF_THE_TESTED_WEEKS: {
            name: [row[name]["share_of_customer_weeks"] for row in tested_sources(tables)]
            for name in SOURCES
        },
        OF_THE_LIST: {
            name: [row[name]["share_of_customers"] for row in by_source(tables)] for name in SOURCES
        },
    }
    below = [A_GAP_IS_NOT_SHOWN] if a_source_is_not_shown(tables) else []
    height = 3.85 + ROOM_FOR_A_LINE * len(below)
    left, right, between, top = 0.62, 0.3, 0.3, 1.5
    bottom = 0.42 + ROOM_FOR_A_LINE * len(below)
    width = (WIDTH - left - right - between * (len(SOURCES) - 1)) / len(SOURCES)
    figure, first = new_chart(
        height,
        "Where the product at each place of a list comes from",
        "Share of the lists whose product at that place comes from the source. Place 1 is "
        "the top. In the\nlive weeks only the buyers of a week had a list. On the final "
        "list everybody has one.",
        left=left,
        right=WIDTH - left - width,
        top=top,
        bottom=bottom,
    )
    key(
        figure,
        height,
        [
            (OF_THE_LIST, f"The final list, week from {day_text(THE_WEEK)}"),
            (OF_THE_TESTED_WEEKS, f"The lists of the {LIVE_WEEKS} live weeks (step 4.3)"),
        ],
        top=1.03,
    )
    panels = [first]
    for number in range(1, len(SOURCES)):
        start = left + number * (width + between)
        axes = figure.add_axes(
            (start / WIDTH, bottom / height, width / WIDTH, 1 - (top + bottom) / height)
        )
        # The look of the first small chart, which charts.new_chart gave it.
        axes.set_facecolor(SURFACE)
        for side in ("top", "right", "left"):
            axes.spines[side].set_visible(False)
        axes.spines["bottom"].set_color(AXIS)
        axes.spines["bottom"].set_linewidth(PX)
        axes.tick_params(length=0, labelsize=TEXT_SIZE, colors=GREY_INK, pad=5)
        axes.grid(axis="y", color=GRID, linewidth=PX)
        axes.set_axisbelow(True)
        panels.append(axes)

    places = list(range(1, LIST_PLACES + 1))
    ticks = scale_from_zero(
        [share for of_whom in shares.values() for name in SOURCES for share in of_whom[name]]
    )
    for number, (axes, name) in enumerate(zip(panels, SOURCES, strict=True)):
        # The final list is drawn last, so it lies on top where the two agree.
        for colour, of_whom in shares.items():
            line(axes, places, in_percent(of_whom[name]), colour)
            for place, share in zip(places, of_whom[name], strict=True):
                if share is not None:
                    dot(axes, place, 100 * float(share), colour)
        axes.set_title(name, loc="left", fontsize=TEXT_SIZE, color=INK, pad=6)
        axes.set_ylim(0, ticks[-1])
        axes.set_yticks(ticks, [name_of_a_tick(tick) if number == 0 else "" for tick in ticks])
        axes.set_xlim(places[0] - 0.5, places[-1] + 0.5)
        axes.set_xticks(PLACES_WITH_A_NAME, [str(place) for place in PLACES_WITH_A_NAME])
    for words in below:
        footnote(figure, height, words)
    return save(figure, folder, "sources_of_the_lists")


CHARTS = (
    who_is_on_the_list,
    yes_on_the_list_by_group,
    notes_of_the_list,
    how_much_is_known,
    sources_of_the_lists,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw every chart of the page and return the files."""
    return [chart(tables, folder) for chart in CHARTS]


# The size of a picture in dots, for the tests: every chart is as wide as the others.
WIDTH_IN_DOTS = round(WIDTH * DPI)

# What the charts name where a figure is left out. The page uses the same words.
__all__ = ["NOT_SHOWN"]
