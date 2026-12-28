"""Draw the charts of the page of step 4.2: the ranked list of products.

Each chart is a picture (a PNG file) in reports/ranked_lists/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the full data. ranked_page.py calls draw_all and writes the page.

The charts use the parts that all charts of the project share (charts.py) and follow the
same rules: one colour for one series, text in black or grey, one scale per chart, and a
scale of shares that starts at zero. A colour means the same list in every chart of the
page, and the same as on the page of step 4.1: the best-seller list is orange and "Buy
again" is blue. The ranked list is new and gets a colour of its own, a green that stays
apart from the other two for readers who see colours differently. Three forms are used:

- Lines. One line for each of the three lists, over the weeks, over the number of own
  products on a buyer's list, or over the places of a list. A key under the title says
  which colour is which list.
- Three small charts side by side, one for each source of the ranked list, on one shared
  scale. All three are about the ranked list, so all three have its colour, and the name
  of the source stands above each. A fourth colour is not used: no fourth one stays apart
  from the other three for every reader.
- Bars from left to right, one per row, with its number at the end of every bar.

No count of 1 to 9 customers is shown on any page of the project. The tables leave such a
count empty, together with the figures that rest on it. A line then has a gap, and a line
of words under the chart says what that means. A line also has a gap where there is
nothing to count, such as a number of own products that no buyer has. That gap hides
nothing, so no words stand under the chart for it.

This file was written before the tables of the step had been printed, so no chart knows
what its numbers will be.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

from retail.propensity.plan import the_plan
from retail.reports import charts
from retail.reports.charts import (
    AXIS,
    BLUE,
    GREY_INK,
    GRID,
    INK,
    MONTHS,
    ORANGE,
    PX,
    SURFACE,
    TEXT_SIZE,
    WIDTH,
    band,
    bar_chart_height,
    bars,
    dot,
    footnote,
    key,
    line,
    new_chart,
    percent,
    save,
)
from retail.reports.groups_charts import ROOM_FOR_A_LINE
from retail.reports.lists_charts import (
    A_GAP_IS_NOT_SHOWN,
    MOST_OWN_PRODUCTS,
    in_percent,
    name_of_a_tick,
    scale_from_zero,
    side_by_side,
)
from retail.reports.ranked_lists import LIST_WEEKS, LISTS, RANKED_LIST, SOURCES
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN, LIST_PLACES

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]

FOLDER = Path("reports/ranked_lists/charts")

# The weeks of the plan of stage 2. The lists of this step are made for its 12 judging
# weeks, and the model learns from the 28 weeks before them. dbt works out the same weeks
# (int_ranked_list_weeks.sql), and a test makes sure that the two agree.
PLAN = the_plan()
THE_WEEKS = PLAN.judging_weeks
FIRST_WEEK = THE_WEEKS[0]
LAST_DAY = THE_WEEKS[-1] + timedelta(days=6)
# The weeks that the model learns from, and the last day of the last one.
WEEKS_OF_THE_MODEL = PLAN.weeks_to_learn_from
LAST_DAY_OF_THE_MODEL = WEEKS_OF_THE_MODEL[-1] + timedelta(days=6)
# The first day of the first live week. No list is made or tried from that day on.
FIRST_LIVE_DAY = PLAN.first_live_week

# The colour of the ranked list. With the orange and the blue of the two simple lists it
# passes the checks of the palette for every pair of the three, also for readers who do not
# see red and green apart. It is light on white, so every chart that uses it has its
# numbers in a table on the page as well.
GREEN = "#00b894"
# One colour for each list, the same in every chart of the page.
COLOUR = {BEST_SELLERS: ORANGE, BUY_AGAIN: BLUE, RANKED_LIST: GREEN}
# How the key of a chart names the three lists.
NAME_IN_A_KEY = {
    BEST_SELLERS: "The best-seller list",
    BUY_AGAIN: 'The list "Buy again"',
    RANKED_LIST: "The ranked list",
}
# The places of a list that a small chart names along the bottom.
PLACES_WITH_A_NAME = (1, 4, 8, LIST_PLACES)
# What the bar of an input says when the model made no split at all.
NO_SPLIT = "no split"

# What each input of the model says, in plain words. The key is the name of the input as
# the table of the inputs holds it. The page shows these words in its table, and the chart
# of the inputs at its bars.
NAME_OF_AN_INPUT = {
    "own pieces": "Pieces of this product that the customer bought",
    "own days": "Days on which the customer bought this product",
    "days since own purchase": "Days since the customer last bought this product",
    "own place": "Its place among the customer's own products",
    "together times": "Times it was bought together with the customer's products",
    "together links": "How many of the customer's products it was bought with",
    "together place": "Its place among the products bought together",
    "pieces last week": "Pieces sold in the last week",
    "pieces last 4 weeks": "Pieces sold in the last 4 weeks",
    "pieces last 13 weeks": "Pieces sold in the last 13 weeks",
    "buyers last 4 weeks": "Customers who bought it in the last 4 weeks",
    "buyers last 13 weeks": "Customers who bought it in the last 13 weeks",
    "bought again per 1000": "Of 1,000 of its buyers, how many bought it on a second day",
    "best seller place": "Its place on the best-seller list",
    "days on sale": "Days since the product was first sold",
    "customer products": "Different products that the customer bought",
    "customer pieces": "Pieces that the customer bought",
    "customer days": "Days on which the customer bought",
    "customer days since last purchase": "Days since the customer's last purchase",
    "own pieces same design": "Pieces of the same design in another colour",
    "own pieces same type": "Pieces of other products of the same type",
    "own pieces same department": "Pieces of other products of the same department",
}


# ----------------------------------------------------------------------------------------
# Reading the tables
# ----------------------------------------------------------------------------------------


def lists(tables: Tables) -> dict[str, Row]:
    """The rows of the table ranked_lists, by the name of the list."""
    return {str(row["list_name"]): row for row in tables["ranked_lists"]}


def weeks(tables: Tables) -> list[dict[str, Row]]:
    """The weeks of the lists, the first one first. Each holds the row of each list."""
    return side_by_side(tables["ranked_lists_weekly"], "week_start")


def by_own_products(tables: Tables) -> list[dict[str, Row]]:
    """The buyers by how many own products stand on their "Buy again" list, from 0 to 12."""
    return side_by_side(tables["ranked_lists_by_own_products"], "own_products_on_the_list")


def by_place(tables: Tables) -> list[dict[str, Row]]:
    """The places of a list, from 1 to 12. Each holds the row of each list."""
    return side_by_side(tables["ranked_lists_by_place"], "place")


def by_source(tables: Tables) -> list[dict[str, Row]]:
    """The places of the ranked list, from 1 to 12. Each holds the row of each source."""
    together: dict[object, dict[str, Row]] = {}
    for row in tables["ranked_lists_by_source"]:
        together.setdefault(row["place"], {})[str(row["source_name"])] = row
    return [together[place] for place in sorted(together)]


def inputs(tables: Tables) -> Rows:
    """What the model is told, one row for each input, in the order of the job."""
    return sorted(tables["ranked_lists_inputs"], key=lambda row: row["input_order"])


def inputs_by_gain(tables: Tables) -> Rows:
    """The inputs, the one that the model gained the most from first.

    Inputs with the same gain keep the order of the job. The gain is a whole number, so the
    order comes out the same on every machine.
    """
    return sorted(inputs(tables), key=lambda row: (-int(row["gain"]), row["input_order"]))


def sales_of_the_weeks(tables: Tables) -> Rows:
    """The weekly sales of the findings page (kpi_weekly), for the weeks of the lists."""
    the_weeks = {week[RANKED_LIST]["week_start"] for week in weeks(tables)}
    sales = [week for week in tables["kpi_weekly"] if week["week_start"] in the_weeks]
    return sorted(sales, key=lambda week: week["week_start"])


def weeks_without_channel_1(tables: Tables) -> list[tuple[date, date]]:
    """Each run of weeks of the lists in which nothing was sold through sales channel 1."""
    return charts.weeks_without_channel_1(sales_of_the_weeks(tables))


def name_of_a_week(day: date) -> str:
    """How a chart names a week along the bottom: by its first day, as "8 Apr"."""
    return f"{day.day} {MONTHS[day.month - 1]}"


def years_of(days: Sequence[date]) -> str:
    """The year of some days, or the first and the last year if they are not the same."""
    first, last = days[0].year, days[-1].year
    return str(first) if first == last else f"{first} to {last}"


# ----------------------------------------------------------------------------------------
# The parts that the charts of this page share
# ----------------------------------------------------------------------------------------


def a_count_is_not_shown(rows: Sequence[dict[str, Row]], column: str) -> bool:
    """True if a table leaves a count of this column empty in one of these rows.

    A count is left empty when it is 1 to 9 customers, or rests on such a count. A share
    can also be empty because there is nothing to count: then its count is shown as nobody.
    """
    return any(row[name][column] is None for row in rows for name in row)


def three_lines(
    title: str,
    subtitle: str,
    places: Sequence[object],
    shares: dict[str, Sequence[object]],
    a_figure_is_not_shown: bool,
) -> tuple[object, object, float]:
    """A chart with one line for each list over the same places, and its key.

    "places" are the values along the bottom: days or whole numbers. "shares" holds the
    shares of each list, by the name of the list, one for each place. The chart gets a scale
    from zero that holds every share. The names along the bottom are left to the caller.
    """
    everything = [share for name in LISTS for share in shares[name]]
    below = [A_GAP_IS_NOT_SHOWN] if a_figure_is_not_shown else []
    height = 3.8 + ROOM_FOR_A_LINE * len(below)
    figure, axes = new_chart(
        height, title, subtitle, left=0.62, top=1.3, bottom=0.42 + ROOM_FOR_A_LINE * len(below)
    )
    key(figure, height, [(COLOUR[name], NAME_IN_A_KEY[name]) for name in LISTS], top=0.78)
    # The ranked list is drawn last, so it lies on top where the lists agree.
    for name in LISTS:
        line(axes, places, in_percent(shares[name]), COLOUR[name])
    for name in LISTS:
        for place, share in zip(places, shares[name], strict=True):
            if share is not None:
                dot(axes, place, 100 * float(share), COLOUR[name])
    ticks = scale_from_zero(everything)
    axes.set_ylim(0, ticks[-1])
    axes.set_yticks(ticks, [name_of_a_tick(tick) for tick in ticks])
    for words in below:
        footnote(figure, height, words)
    return figure, axes, height


def three_small_charts(
    title: str,
    subtitle: str,
    shares: dict[str, Sequence[object]],
    a_figure_is_not_shown: bool,
) -> object:
    """Three small charts side by side, one for each source, with one scale for all three.

    "shares" holds one share for each place of the list, by the name of the source. Each
    small chart is a line over the places 1 to 12. The scale stands at the left chart only:
    the lines across all three charts are at the same heights.
    """
    below = [A_GAP_IS_NOT_SHOWN] if a_figure_is_not_shown else []
    height = 3.5 + ROOM_FOR_A_LINE * len(below)
    left, right, between, top = 0.62, 0.3, 0.3, 1.15
    bottom = 0.42 + ROOM_FOR_A_LINE * len(below)
    width = (WIDTH - left - right - between * (len(SOURCES) - 1)) / len(SOURCES)
    figure, first = new_chart(
        height, title, subtitle, left=left, right=WIDTH - left - width, top=top, bottom=bottom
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
    ticks = scale_from_zero([share for name in SOURCES for share in shares[name]])
    for number, (axes, name) in enumerate(zip(panels, SOURCES, strict=True)):
        line(axes, places, in_percent(shares[name]), COLOUR[RANKED_LIST])
        for place, share in zip(places, shares[name], strict=True):
            if share is not None:
                dot(axes, place, 100 * float(share), COLOUR[RANKED_LIST])
        axes.set_title(name, loc="left", fontsize=TEXT_SIZE, color=INK, pad=6)
        axes.set_ylim(0, ticks[-1])
        axes.set_yticks(ticks, [name_of_a_tick(tick) if number == 0 else "" for tick in ticks])
        axes.set_xlim(places[0] - 0.5, places[-1] + 0.5)
        axes.set_xticks(PLACES_WITH_A_NAME, [str(place) for place in PLACES_WITH_A_NAME])
    for words in below:
        footnote(figure, height, words)
    return figure


# ----------------------------------------------------------------------------------------
# The check: the buyers with a hit, week by week
# ----------------------------------------------------------------------------------------


def three_lists_by_week(tables: Tables, folder: Path) -> Path:
    """Three lines over the weeks of the lists: the share of the buyers with a hit."""
    the_weeks = weeks(tables)
    days = [week[RANKED_LIST]["week_start"] for week in the_weeks]
    shares = {
        name: [week[name]["share_of_customers_with_a_hit"] for week in the_weeks] for name in LISTS
    }
    figure, axes, _ = three_lines(
        "Buyers who bought a product of their list, week by week",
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
    return save(figure, folder, "three_lists_by_week")


# ----------------------------------------------------------------------------------------
# Where the products of the ranked list come from
# ----------------------------------------------------------------------------------------


def a_source_is_not_shown(tables: Tables, column: str) -> bool:
    return any(row[name][column] is None for row in by_source(tables) for name in SOURCES)


def sources_by_place(tables: Tables, folder: Path) -> Path:
    """Three small charts: at each place, the share of the ranked lists by source."""
    rows = by_source(tables)
    figure = three_small_charts(
        "Where the product at each place of the ranked list comes from",
        f"Share of the ranked lists of the {LIST_WEEKS} weeks whose product at that place "
        "comes from the source. Place 1 is the top.",
        {name: [row[name]["share_of_customer_weeks"] for row in rows] for name in SOURCES},
        a_figure_is_not_shown=a_source_is_not_shown(tables, "customer_weeks_with_the_source"),
    )
    return save(figure, folder, "sources_by_place")


def bought_by_source(tables: Tables, folder: Path) -> Path:
    """Three small charts: at each place, how often a product of the source was bought."""
    rows = by_source(tables)
    hidden = a_source_is_not_shown(
        tables, "customer_weeks_with_the_source"
    ) or a_source_is_not_shown(tables, "customer_weeks_that_bought_it")
    figure = three_small_charts(
        "How often a product of the ranked list was bought, by its source",
        "Of the products that a source put at a place of the ranked list: the share that "
        "the customer bought in the week.",
        {name: [row[name]["share_that_bought_it"] for row in rows] for name in SOURCES},
        a_figure_is_not_shown=hidden,
    )
    return save(figure, folder, "bought_by_source")


# ----------------------------------------------------------------------------------------
# What the model leans on
# ----------------------------------------------------------------------------------------


def what_the_model_leans_on(tables: Tables, folder: Path) -> Path:
    """One bar for each input of the model: its share of everything the model gained."""
    rows = inputs_by_gain(tables)
    shares = [row["share_of_gain"] for row in rows]
    height = bar_chart_height(len(rows))
    figure, axes = new_chart(
        height,
        "What the model of the ranked list leans on",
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
    return save(figure, folder, "what_the_model_leans_on")


# ----------------------------------------------------------------------------------------
# For whom the lists work, and which places are right
# ----------------------------------------------------------------------------------------


def three_lists_by_own_products(tables: Tables, folder: Path) -> Path:
    """Three lines over the number of own products: the share of the buyers with a hit."""
    rows = by_own_products(tables)
    numbers = [int(row[RANKED_LIST]["own_products_on_the_list"]) for row in rows]
    shares = {
        name: [row[name]["share_of_customer_weeks_with_a_hit"] for row in rows] for name in LISTS
    }
    figure, axes, _ = three_lines(
        "Buyers who bought a product of their list, by how much is known of them",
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
    return save(figure, folder, "three_lists_by_own_products")


def three_lists_by_place(tables: Tables, folder: Path) -> Path:
    """Three lines over the places of a list: the share of the buyers who bought the product."""
    rows = by_place(tables)
    places = [int(row[RANKED_LIST]["place"]) for row in rows]
    shares = {name: [row[name]["share_that_bought_it"] for row in rows] for name in LISTS}
    figure, axes, _ = three_lines(
        "How often the product at each place of a list was bought",
        f"Share of the buyers of the {LIST_WEEKS} weeks who bought the product at that "
        "place. Place 1 is the top of a list.",
        places,
        shares,
        a_figure_is_not_shown=a_count_is_not_shown(rows, "customer_weeks_that_bought_it"),
    )
    axes.set_xlim(places[0] - 0.4, places[-1] + 0.4)
    axes.set_xticks(places, [str(place) for place in places])
    return save(figure, folder, "three_lists_by_place")


CHARTS = (
    three_lists_by_week,
    sources_by_place,
    bought_by_source,
    what_the_model_leans_on,
    three_lists_by_own_products,
    three_lists_by_place,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw every chart of the page and say where each one is."""
    return [chart(tables, folder) for chart in CHARTS]
