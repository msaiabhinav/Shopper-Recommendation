"""Draw the charts of the page of step 4.3: the three lists of products on the live weeks.

Each chart is a picture (a PNG file) in reports/judged_lists/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the full data. judged_page.py calls draw_all and writes the page.

The tables of this step have the columns of the tables of step 4.2, for other weeks. So
the charts use the parts that the charts of step 4.2 are built from (ranked_charts.py), and
a colour means the same list as on the pages of steps 4.1 and 4.2: the best-seller list is
orange, "Buy again" is blue and the ranked list is green. Four forms are used:

- Lines. One line for each of the three lists, over the live weeks, over the number of own
  products on a buyer's list, or over the places of a list. A key under the title says
  which colour is which list.
- Dots in rows, one row for each customer group and one dot for each list, on one scale
  from zero. A customer group is a name and not a number, so no line joins the groups. A
  short grey line joins the dots of a row, so that the eye stays in the row.
- Three small charts side by side, one for each source of the ranked list, on one shared
  scale.
- Bars from left to right, one per row, with its number at the end of every bar.

No count of 1 to 9 customers is shown on any page of the project. The tables leave such a
count empty, together with the figures that rest on it. A line then has a gap and a row
lacks a dot, and a line of words under the chart says what that means.

This file was written before the tables of the step had been printed, so no chart knows
what its numbers will be.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from matplotlib.figure import Figure
from matplotlib.lines import Line2D

from retail.propensity.plan import LIVE_WEEKS, the_plan
from retail.reports import ranked_charts
from retail.reports.charts import (
    AXIS,
    DPI,
    GREY_INK,
    GRID,
    INK,
    PX,
    SURFACE,
    TEXT_SIZE,
    WIDTH,
    band,
    bar_chart_height,
    bars,
    day_text,
    dot,
    footnote,
    new_chart,
    note,
    percent,
    save,
)
from retail.reports.groups_charts import ROOM_FOR_A_LINE
from retail.reports.lists_charts import (
    MOST_OWN_PRODUCTS,
    name_of_a_tick,
    scale_from_zero,
    side_by_side,
)
from retail.reports.ranked_charts import (
    COLOUR,
    NAME_IN_A_KEY,
    NAME_OF_AN_INPUT,
    NO_SPLIT,
    a_count_is_not_shown,
    name_of_a_week,
    three_lines,
    three_small_charts,
    years_of,
)
from retail.reports.ranked_lists import LISTS, RANKED_LIST, SOURCES

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]

FOLDER = Path("reports/judged_lists/charts")

# The weeks of the plan of stage 2. The lists of this step are made for its 12 live weeks,
# the last weeks of the data, and the model learns from the 40 weeks before them. The job
# works out the same weeks (src/retail/replay/live_lists.py) and so does dbt
# (int_judged_list_weeks.sql), and tests make sure that the three agree.
PLAN = the_plan()
THE_WEEKS = tuple(PLAN.first_live_week + timedelta(weeks=number) for number in range(LIVE_WEEKS))
FIRST_WEEK = THE_WEEKS[0]
LAST_DAY = THE_WEEKS[-1] + timedelta(days=6)
# The weeks that the model learns from, and the last day of the last one.
WEEKS_OF_THE_MODEL = PLAN.weeks_to_learn_from + PLAN.judging_weeks
LAST_DAY_OF_THE_MODEL = WEEKS_OF_THE_MODEL[-1] + timedelta(days=6)

# Seven tables of this step have the columns of a table of step 4.2. The key is the table of
# this step and the value the table of step 4.2 that it is read like.
READ_LIKE = {
    "judged_lists": "ranked_lists",
    "judged_lists_weekly": "ranked_lists_weekly",
    "judged_lists_by_own_products": "ranked_lists_by_own_products",
    "judged_lists_by_place": "ranked_lists_by_place",
    "judged_lists_by_source": "ranked_lists_by_source",
    "judged_lists_inputs": "ranked_lists_inputs",
    "judged_lists_model": "ranked_lists_model",
}

# What the chart by customer group says under its rows.
A_DOT_IS_NOT_SHOWN = (
    "A row without a dot: the figure rests on a count of 1 to 9 customers and is not shown."
)
DOTS_LIE_ON_EACH_OTHER = (
    "Fewer than three dots in a row: lists with nearly the same share lie on each other. "
    "The table on the page has every figure."
)
NO_BUYERS = "no buyers"
# Two dots of a row whose shares differ by less than this part of the scale look like one.
LOOKS_LIKE_ONE_DOT = 0.006
# The room above the rows of the chart by customer group, in inches: the title, the
# subtitle and the key.
TOP_OF_THE_ROWS = 1.05


# ----------------------------------------------------------------------------------------
# Reading the tables
# ----------------------------------------------------------------------------------------


def as_step_4_2_reads(tables: Tables) -> Tables:
    """The tables of this step under the names of the tables of step 4.2.

    The code of the page of step 4.2 reads its tables by name. With this, the same code
    reads the tables of the live weeks. The tables of the first look of step 4.2 are not
    in what this gives back: whoever needs them reads them from "tables" itself.
    """
    return {**tables, **{theirs: tables[mine] for mine, theirs in READ_LIKE.items()}}


def lists(tables: Tables) -> dict[str, Row]:
    """The rows of the table judged_lists, by the name of the list."""
    return ranked_charts.lists(as_step_4_2_reads(tables))


def weeks(tables: Tables) -> list[dict[str, Row]]:
    """The live weeks, the first one first. Each holds the row of each list."""
    return ranked_charts.weeks(as_step_4_2_reads(tables))


def by_own_products(tables: Tables) -> list[dict[str, Row]]:
    """The buyers by how many own products stand on their "Buy again" list, from 0 to 12."""
    return ranked_charts.by_own_products(as_step_4_2_reads(tables))


def by_group(tables: Tables) -> list[dict[str, Row]]:
    """The customer groups of step 2B.1 in their order. Each holds the row of each list."""
    return side_by_side(tables["judged_lists_by_group"], "group_order")


def by_place(tables: Tables) -> list[dict[str, Row]]:
    """The places of a list, from 1 to 12. Each holds the row of each list."""
    return ranked_charts.by_place(as_step_4_2_reads(tables))


def by_source(tables: Tables) -> list[dict[str, Row]]:
    """The places of the ranked list, from 1 to 12. Each holds the row of each source."""
    return ranked_charts.by_source(as_step_4_2_reads(tables))


def inputs(tables: Tables) -> Rows:
    """What the model is told, one row for each input, in the order of the job."""
    return ranked_charts.inputs(as_step_4_2_reads(tables))


def inputs_by_gain(tables: Tables) -> Rows:
    """The inputs, the one that the model gained the most from first."""
    return ranked_charts.inputs_by_gain(as_step_4_2_reads(tables))


def weeks_without_channel_1(tables: Tables) -> list[tuple[date, date]]:
    """Each run of live weeks in which nothing was sold through sales channel 1."""
    return ranked_charts.weeks_without_channel_1(as_step_4_2_reads(tables))


def a_source_is_not_shown(tables: Tables, column: str) -> bool:
    return any(row[name][column] is None for row in by_source(tables) for name in SOURCES)


# ----------------------------------------------------------------------------------------
# The check: the buyers with a hit, week by week
# ----------------------------------------------------------------------------------------


def judged_lists_by_week(tables: Tables, folder: Path) -> Path:
    """Three lines over the live weeks: the share of the buyers with a hit."""
    the_weeks = weeks(tables)
    days = [week[RANKED_LIST]["week_start"] for week in the_weeks]
    shares = {
        name: [week[name]["share_of_customers_with_a_hit"] for week in the_weeks] for name in LISTS
    }
    figure, axes, _ = three_lines(
        "Buyers who bought a product of their list, in each live week",
        "Share of a week's buyers who bought at least one product of their list. A week is "
        f"named by its first day, {years_of(days)}.",
        days,
        shares,
        a_figure_is_not_shown=a_count_is_not_shown(the_weeks, "customers_with_a_hit"),
    )
    first_day = days[0] - timedelta(days=4)
    for start, end in weeks_without_channel_1(tables):
        band(axes, max(start, first_day), end, "Nothing sold through channel 1")
    axes.set_xlim(first_day, days[-1] + timedelta(days=4))
    axes.set_xticks(days, [name_of_a_week(day) for day in days])
    return save(figure, folder, "judged_lists_by_week")


# ----------------------------------------------------------------------------------------
# The lists by customer group
# ----------------------------------------------------------------------------------------


def dots_that_look_like_one(shares: list[float], scale: float) -> bool:
    """True if two of the shares of a row, in percent, are too close to be told apart."""
    in_order = sorted(shares)
    return any(
        after - before < LOOKS_LIKE_ONE_DOT * scale
        for before, after in zip(in_order, in_order[1:], strict=False)
    )


def key_of_dots(figure: Figure, height: float, entries: list[tuple[str, str]], top: float) -> None:
    """A small legend under the subtitle: a dot in the colour, then the name.

    The charts with lines have a key of short lines (charts.py). The marks of this chart
    are dots, so its key shows dots, drawn like the dots of the chart.
    """
    x = 0.2
    for colour, name in entries:
        y = 1 - top / height
        figure.add_artist(
            Line2D(
                [(x + 0.06) / WIDTH],
                [y],
                marker="o",
                markersize=8.5 * PX,
                color=colour,
                markeredgecolor=SURFACE,
                markeredgewidth=2 * PX,
                linestyle="none",
                transform=figure.transFigure,
            )
        )
        label = figure.text(
            (x + 0.2) / WIDTH, y, name, fontsize=TEXT_SIZE, color=GREY_INK, va="center"
        )
        figure.canvas.draw()
        x += 0.2 + label.get_window_extent().width / DPI + 0.3


def judged_lists_by_group(tables: Tables, folder: Path) -> Path:
    """One row for each customer group, one dot for each list: the buyers with a hit."""
    rows = by_group(tables)
    names = [str(row[RANKED_LIST]["customer_group"]) for row in rows]
    shares = {
        name: [row[name]["share_of_customer_weeks_with_a_hit"] for row in rows] for name in LISTS
    }
    ticks = scale_from_zero([share for name in LISTS for share in shares[name]])
    in_a_row = [
        [100 * float(shares[name][place]) for name in LISTS if shares[name][place] is not None]
        for place in range(len(rows))
    ]
    below = []
    if a_count_is_not_shown(rows, "customer_weeks_with_a_hit"):
        below.append(A_DOT_IS_NOT_SHOWN)
    if any(dots_that_look_like_one(shown, ticks[-1]) for shown in in_a_row):
        below.append(DOTS_LIE_ON_EACH_OTHER)
    bottom = 0.42 + ROOM_FOR_A_LINE * len(below)
    height = TOP_OF_THE_ROWS + 0.36 * len(rows) + bottom
    figure, axes = new_chart(
        height,
        "Buyers who bought a product of their list, by customer group",
        f"Share of the buyers of the {LIVE_WEEKS} live weeks with at least one hit. A "
        f"customer's group is the one of {day_text(FIRST_WEEK)}.",
        left=1.45,
        right=0.45,
        top=TOP_OF_THE_ROWS,
        bottom=bottom,
    )
    key_of_dots(figure, height, [(COLOUR[name], NAME_IN_A_KEY[name]) for name in LISTS], top=0.78)
    # The scale runs from left to right here, so the lines of the grid stand upright.
    axes.grid(False)
    axes.grid(axis="x", color=GRID, linewidth=PX)
    axes.set_xlim(0, ticks[-1])
    axes.set_xticks(ticks, [name_of_a_tick(tick) for tick in ticks])
    axes.set_ylim(len(rows) - 0.5, -0.5)
    axes.set_yticks(range(len(rows)), names)
    axes.tick_params(axis="y", colors=INK, pad=8)
    axes.axvline(0, color=AXIS, linewidth=PX, zorder=3)
    for place, shown in enumerate(in_a_row):
        if len(shown) > 1:
            axes.plot(
                [min(shown), max(shown)],
                [place, place],
                color=AXIS,
                linewidth=2 * PX,
                solid_capstyle="round",
                zorder=2,
            )
        # The ranked list is drawn last, so it lies on top where the lists agree.
        for name in LISTS:
            if shares[name][place] is not None:
                dot(axes, 100 * float(shares[name][place]), place, COLOUR[name])
        if rows[place][RANKED_LIST]["customer_weeks"] == 0:
            note(axes, NO_BUYERS, 0, place, move=(7, 0), align="left", colour=GREY_INK)
    if below:
        footnote(figure, height, "\n".join(below))
    return save(figure, folder, "judged_lists_by_group")


# ----------------------------------------------------------------------------------------
# Where the products of the ranked list come from
# ----------------------------------------------------------------------------------------


def judged_sources_by_place(tables: Tables, folder: Path) -> Path:
    """Three small charts: at each place, the share of the ranked lists by source."""
    rows = by_source(tables)
    figure = three_small_charts(
        "Where the product at each place of the ranked list comes from, in the live weeks",
        f"Share of the ranked lists of the {LIVE_WEEKS} live weeks whose product at that "
        "place comes from the source. Place 1 is the top.",
        {name: [row[name]["share_of_customer_weeks"] for row in rows] for name in SOURCES},
        a_figure_is_not_shown=a_source_is_not_shown(tables, "customer_weeks_with_the_source"),
    )
    return save(figure, folder, "judged_sources_by_place")


def judged_bought_by_source(tables: Tables, folder: Path) -> Path:
    """Three small charts: at each place, how often a product of the source was bought."""
    rows = by_source(tables)
    hidden = a_source_is_not_shown(
        tables, "customer_weeks_with_the_source"
    ) or a_source_is_not_shown(tables, "customer_weeks_that_bought_it")
    figure = three_small_charts(
        "How often a product of the ranked list was bought in the live weeks, by its source",
        "Of the products that a source put at a place of the ranked list: the share that "
        "the customer bought in the week.",
        {name: [row[name]["share_that_bought_it"] for row in rows] for name in SOURCES},
        a_figure_is_not_shown=hidden,
    )
    return save(figure, folder, "judged_bought_by_source")


# ----------------------------------------------------------------------------------------
# What the model leans on
# ----------------------------------------------------------------------------------------


def what_the_judged_model_leans_on(tables: Tables, folder: Path) -> Path:
    """One bar for each input of the model: its share of everything the model gained."""
    rows = inputs_by_gain(tables)
    shares = [row["share_of_gain"] for row in rows]
    height = bar_chart_height(len(rows))
    figure, axes = new_chart(
        height,
        "What the model behind the ranked lists of the live weeks leans on",
        "Each input's share of the gain: how much better the model fitted what it learned "
        "from after its splits on that input.",
        left=4.05,
        right=0.75,
        top=0.8,
        bottom=0.12,
    )
    values = [0.0 if share is None else float(share) for share in shares]
    bars(
        figure,
        axes,
        [NAME_OF_AN_INPUT.get(str(row["input_name"]), str(row["input_name"])) for row in rows],
        values,
        [NO_SPLIT if share is None else percent(float(share), 1) for share in shares],
        colour=COLOUR[RANKED_LIST],
        # A chart in which no bar has a length still needs a scale.
        longest=max(values) or 1.0,
    )
    return save(figure, folder, "what_the_judged_model_leans_on")


# ----------------------------------------------------------------------------------------
# For whom the lists work, and which places are right
# ----------------------------------------------------------------------------------------


def judged_lists_by_own_products(tables: Tables, folder: Path) -> Path:
    """Three lines over the number of own products: the share of the buyers with a hit."""
    rows = by_own_products(tables)
    numbers = [int(row[RANKED_LIST]["own_products_on_the_list"]) for row in rows]
    shares = {
        name: [row[name]["share_of_customer_weeks_with_a_hit"] for row in rows] for name in LISTS
    }
    figure, axes, _ = three_lines(
        "Buyers of the live weeks who bought a product of their list, by what is known of them",
        f'By the number of own products on the buyer\'s "Buy again" list. '
        f"{MOST_OWN_PRODUCTS}+ is {MOST_OWN_PRODUCTS} or more.",
        numbers,
        shares,
        a_figure_is_not_shown=a_count_is_not_shown(rows, "customer_weeks_with_a_hit"),
    )
    axes.set_xlim(numbers[0] - 0.4, numbers[-1] + 0.4)
    axes.set_xticks(
        numbers,
        [f"{number}+" if number == MOST_OWN_PRODUCTS else str(number) for number in numbers],
    )
    return save(figure, folder, "judged_lists_by_own_products")


def judged_lists_by_place(tables: Tables, folder: Path) -> Path:
    """Three lines over the places of a list: the share of the buyers who bought the product."""
    rows = by_place(tables)
    places = [int(row[RANKED_LIST]["place"]) for row in rows]
    shares = {name: [row[name]["share_that_bought_it"] for row in rows] for name in LISTS}
    figure, axes, _ = three_lines(
        "How often the product at each place of a list was bought in the live weeks",
        f"Share of the buyers of the {LIVE_WEEKS} live weeks who bought the product at that "
        "place. Place 1 is the top of a list.",
        places,
        shares,
        a_figure_is_not_shown=a_count_is_not_shown(rows, "customer_weeks_that_bought_it"),
    )
    axes.set_xlim(places[0] - 0.4, places[-1] + 0.4)
    axes.set_xticks(places, [str(place) for place in places])
    return save(figure, folder, "judged_lists_by_place")


CHARTS = (
    judged_lists_by_week,
    judged_lists_by_group,
    judged_sources_by_place,
    judged_bought_by_source,
    what_the_judged_model_leans_on,
    judged_lists_by_own_products,
    judged_lists_by_place,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw every chart of the page and say where each one is."""
    return [chart(tables, folder) for chart in CHARTS]
