"""Draw the charts of the page of step 4.1: two simple lists of products.

Each chart is a picture (a PNG file) in reports/simple_lists/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the full data. lists_page.py calls draw_all and writes the page.

The charts use the parts that all charts of the project share (charts.py) and follow the
same rules: one colour for one series, text in black or grey, one scale per chart, and a
scale of shares that starts at zero. A colour means the same list in every chart of the
page: the best-seller list is orange, and "Buy again" is blue. Two forms are used:

- Lines. One line for each of the two lists, over the weeks, over the number of own
  products on a buyer's list, or over the places of a list. A key under the title says
  which colour is which list.
- Bars from left to right, one per row, with its number at the end of every bar.

No count of 1 to 9 customers is shown on any page of the project. The tables leave such a
count empty, together with the figures that rest on it. A line then has a gap, and a bar has
no length and says "not shown". A line of words under the chart says what that means. A
line also has a gap where there is nothing to count, such as a number of own products that
no buyer has. That gap hides nothing, so no words stand under the chart for it.

This file was written before the tables of the step had been printed, so no chart knows
what its numbers will be.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

from retail.propensity.plan import the_plan
from retail.reports import charts
from retail.reports.answers import SMALLEST_GROUP
from retail.reports.charts import (
    BLUE,
    ORANGE,
    band,
    bar_chart_height,
    bars,
    day_text,
    dot,
    footnote,
    key,
    line,
    month_ticks,
    new_chart,
    percent,
    save,
)
from retail.reports.groups_charts import NOT_SHOWN, ROOM_FOR_A_LINE
from retail.reports.simple_lists import (
    BEST_SELLERS,
    BUY_AGAIN,
    BUY_AGAIN_WEEKS,
    LIST_PLACES,
    LIST_WEEKS,
    LISTS,
)

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]

FOLDER = Path("reports/simple_lists/charts")

# The weeks on which the lists are tried: the weeks of year 2 before the live weeks. The
# plan of stage 2 splits them into training, selection and judging weeks, and the lists use
# all of them. dbt works out the same weeks (int_list_weeks.sql), and a test makes sure that
# the two agree.
PLAN = the_plan()
THE_WEEKS = PLAN.training_weeks + PLAN.selection_weeks + PLAN.judging_weeks
FIRST_WEEK = THE_WEEKS[0]
LAST_DAY = THE_WEEKS[-1] + timedelta(days=6)
# The first day of the first live week. No list is tried from that day on in this step.
FIRST_LIVE_DAY = PLAN.first_live_week

# One colour for each list, the same in every chart of the page.
COLOUR = {BEST_SELLERS: ORANGE, BUY_AGAIN: BLUE}
# How the key of a chart names the two lists.
NAME_IN_A_KEY = {BEST_SELLERS: "The best-seller list", BUY_AGAIN: 'The list "Buy again"'}
# The highest number of own products that a list can hold. A buyer with more own products
# than a list has places is counted here, so the number stands for "twelve or more".
MOST_OWN_PRODUCTS = LIST_PLACES
# The line under a chart of lines in which a figure is not shown.
A_GAP_IS_NOT_SHOWN = (
    f"A gap in a line: the figure rests on a count of 1 to {SMALLEST_GROUP - 1} customers "
    "and is not shown."
)
# The line under a chart of bars in which a figure is "not shown".
A_BAR_IS_NOT_SHOWN = (
    f'"{NOT_SHOWN}": the figure rests on a count of 1 to {SMALLEST_GROUP - 1} customers.'
)
# What a bar says at a place of the list where no list holds an own product.
NO_OWN_PRODUCT = "no own product stood here"


# ----------------------------------------------------------------------------------------
# Reading the tables
# ----------------------------------------------------------------------------------------


def lists(tables: Tables) -> dict[str, Row]:
    """The rows of the table simple_lists, by the name of the list."""
    return {str(row["list_name"]): row for row in tables["simple_lists"]}


def side_by_side(rows: Rows, column: str) -> list[dict[str, Row]]:
    """The rows of a table in the order of a column, the two lists of each value together.

    Each entry holds the row of each list, by the name of the list, for one value of the
    column: one week, one number of own products, or one place.
    """
    together: dict[object, dict[str, Row]] = {}
    for row in rows:
        together.setdefault(row[column], {})[str(row["list_name"])] = row
    return [together[value] for value in sorted(together)]


def weeks(tables: Tables) -> list[dict[str, Row]]:
    """The weeks of the lists, the first one first. Each holds the row of each list."""
    return side_by_side(tables["simple_lists_weekly"], "week_start")


def by_own_products(tables: Tables) -> list[dict[str, Row]]:
    """The buyers by how many own products stand on their "Buy again" list, from 0 to 12."""
    return side_by_side(tables["simple_lists_by_own_products"], "own_products_on_the_list")


def by_place(tables: Tables) -> list[dict[str, Row]]:
    """The places of a list, from 1 to 12. Each holds the row of each list."""
    return side_by_side(tables["simple_lists_by_place"], "place")


def sales_of_the_weeks(tables: Tables) -> Rows:
    """The weekly sales of the findings page (kpi_weekly), for the weeks of the lists."""
    the_weeks = {week[BUY_AGAIN]["week_start"] for week in weeks(tables)}
    sales = [week for week in tables["kpi_weekly"] if week["week_start"] in the_weeks]
    return sorted(sales, key=lambda week: week["week_start"])


def weeks_without_channel_1(tables: Tables) -> list[tuple[date, date]]:
    """Each run of weeks of the lists in which nothing was sold through sales channel 1."""
    return charts.weeks_without_channel_1(sales_of_the_weeks(tables))


def name_of_a_number(own_products: int) -> str:
    """How a chart names a number of own products on a list: "None", "1", "12 or more"."""
    if own_products == 0:
        return "None"
    return f"{own_products} or more" if own_products == MOST_OWN_PRODUCTS else str(own_products)


# ----------------------------------------------------------------------------------------
# The parts that the charts of this page share
# ----------------------------------------------------------------------------------------

# The steps that a scale of shares can take, in percent.
STEPS_OF_A_SCALE = (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 25, 50)
# A scale has at most this many steps above zero.
MOST_STEPS = 6


def scale_from_zero(shares: Sequence[object]) -> list[float]:
    """The ticks, in percent, of a scale that starts at zero and holds every share.

    The step is the smallest round one that reaches the highest share in at most six steps.
    A share that is not shown has no place on the scale.
    """
    highest = max((100 * float(share) for share in shares if share is not None), default=0.0)
    step = next(
        (step for step in STEPS_OF_A_SCALE if highest <= MOST_STEPS * step), STEPS_OF_A_SCALE[-1]
    )
    count = max(math.ceil(highest / step - 1e-9), 1)
    return [number * step for number in range(count + 1)]


def name_of_a_tick(tick: float) -> str:
    """5 as "5%", 0.5 as "0.5%"."""
    return f"{tick:.0f}%" if float(tick).is_integer() else f"{tick:.1f}%"


def in_percent(shares: Sequence[object]) -> list[float]:
    """Shares as percentages for a line. A share that is not shown leaves a gap."""
    return [math.nan if share is None else 100 * float(share) for share in shares]


def a_count_is_not_shown(rows: Sequence[dict[str, Row]], column: str) -> bool:
    """True if a table leaves a count of this column empty in one of these rows.

    A count is left empty when it is 1 to 9 customers, or rests on such a count. A share
    can also be empty because there is nothing to count: then its count is shown as nobody.
    """
    return any(row[name][column] is None for row in rows for name in LISTS)


def two_lines(
    title: str,
    subtitle: str,
    places: Sequence[object],
    shares: dict[str, Sequence[object]],
    with_dots: bool,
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
    # The line of "Buy again" is drawn last, so it lies on top where the two lists agree.
    for name in LISTS:
        line(axes, places, in_percent(shares[name]), COLOUR[name])
    if with_dots:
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


# ----------------------------------------------------------------------------------------
# The check: the buyers with a hit, week by week
# ----------------------------------------------------------------------------------------


def hits_by_week(tables: Tables, folder: Path) -> Path:
    """Two lines over the weeks of the lists: the share of the buyers with a hit."""
    the_weeks = weeks(tables)
    days = [week[BUY_AGAIN]["week_start"] for week in the_weeks]
    shares = {
        name: [week[name]["share_of_customers_with_a_hit"] for week in the_weeks] for name in LISTS
    }
    figure, axes, _ = two_lines(
        "Buyers who bought a product of their list, week by week",
        f"Share of a week's buyers who bought at least one of the {LIST_PLACES} products of "
        f"their list. {len(the_weeks)} weeks from {day_text(days[0])}.",
        days,
        shares,
        with_dots=False,
        a_figure_is_not_shown=a_count_is_not_shown(the_weeks, "customers_with_a_hit"),
    )
    first_day = days[0] - timedelta(days=4)
    for start, end in weeks_without_channel_1(tables):
        band(axes, max(start, first_day), end, "Nothing sold through channel 1")
    axes.set_xlim(first_day, days[-1] + timedelta(days=4))
    month_ticks(axes, days[0], days[-1], every=2)
    return save(figure, folder, "hits_by_week")


# ----------------------------------------------------------------------------------------
# For whom the lists work: by the number of own products on the list
# ----------------------------------------------------------------------------------------


def buyers_by_own_products(tables: Tables, folder: Path) -> Path:
    """One bar for each number of own products: the share of the buyers with that number."""
    rows = [row[BUY_AGAIN] for row in by_own_products(tables)]
    shares = [row["share_of_customer_weeks"] for row in rows]
    below = [A_BAR_IS_NOT_SHOWN] if any(share is None for share in shares) else []
    height = bar_chart_height(len(rows)) + ROOM_FOR_A_LINE * len(below)
    figure, axes = new_chart(
        height,
        'How many products of their own stand on a buyer\'s "Buy again" list',
        f"Share of the buyers of the {LIST_WEEKS} weeks. An own product: bought by the "
        f"customer in the {BUY_AGAIN_WEEKS} weeks before.",
        left=1.2,
        right=1.1,
        top=0.8,
        bottom=0.12 + ROOM_FOR_A_LINE * len(below),
    )
    bars(
        figure,
        axes,
        [name_of_a_number(int(row["own_products_on_the_list"])) for row in rows],
        [0.0 if share is None else float(share) for share in shares],
        [NOT_SHOWN if share is None else percent(float(share), 1) for share in shares],
    )
    for words in below:
        footnote(figure, height, words)
    return save(figure, folder, "buyers_by_own_products")


def hits_by_own_products(tables: Tables, folder: Path) -> Path:
    """Two lines over the number of own products: the share of the buyers with a hit."""
    rows = by_own_products(tables)
    numbers = [int(row[BUY_AGAIN]["own_products_on_the_list"]) for row in rows]
    shares = {
        name: [row[name]["share_of_customer_weeks_with_a_hit"] for row in rows] for name in LISTS
    }
    figure, axes, _ = two_lines(
        "Buyers who bought a product of their list, by how much is known of them",
        f'By the number of own products on the buyer\'s "Buy again" list. '
        f"{MOST_OWN_PRODUCTS}+ is {MOST_OWN_PRODUCTS} or more. With none, both lists are "
        f"the same.",
        numbers,
        shares,
        with_dots=True,
        a_figure_is_not_shown=a_count_is_not_shown(rows, "customer_weeks_with_a_hit"),
    )
    axes.set_xlim(numbers[0] - 0.4, numbers[-1] + 0.4)
    axes.set_xticks(
        numbers,
        [f"{number}+" if number == MOST_OWN_PRODUCTS else str(number) for number in numbers],
    )
    return save(figure, folder, "hits_by_own_products")


# ----------------------------------------------------------------------------------------
# Which places of a list are right
# ----------------------------------------------------------------------------------------


def hits_by_place(tables: Tables, folder: Path) -> Path:
    """Two lines over the places of a list: the share of the buyers who bought the product."""
    rows = by_place(tables)
    places = [int(row[BUY_AGAIN]["place"]) for row in rows]
    shares = {name: [row[name]["share_that_bought_it"] for row in rows] for name in LISTS}
    figure, axes, _ = two_lines(
        "How often the product at each place of a list was bought",
        f"Share of the buyers of the {LIST_WEEKS} weeks who bought the product at that "
        f"place. Place 1 is the top of a list.",
        places,
        shares,
        with_dots=True,
        a_figure_is_not_shown=a_count_is_not_shown(rows, "customer_weeks_that_bought_it"),
    )
    axes.set_xlim(places[0] - 0.4, places[-1] + 0.4)
    axes.set_xticks(places, [str(place) for place in places])
    return save(figure, folder, "hits_by_place")


def what_a_bar_of_own_products_says(row: Row) -> str:
    """The words at the end of a bar of the chart of own products that were bought again."""
    if row["customer_weeks_with_an_own_product"] == 0:
        return NO_OWN_PRODUCT
    if row["share_of_own_products_bought"] is None:
        return NOT_SHOWN
    return percent(float(row["share_of_own_products_bought"]), 1)


def own_products_bought_again(tables: Tables, folder: Path) -> Path:
    """One bar for each place of "Buy again": the own products there that were bought again."""
    rows = [row[BUY_AGAIN] for row in by_place(tables)]
    shares = [row["share_of_own_products_bought"] for row in rows]
    labels = [what_a_bar_of_own_products_says(row) for row in rows]
    below = [A_BAR_IS_NOT_SHOWN] if NOT_SHOWN in labels else []
    height = bar_chart_height(len(rows)) + ROOM_FOR_A_LINE * len(below)
    figure, axes = new_chart(
        height,
        'The own products on "Buy again" that were bought again, by their place',
        "Of the own products that stood at each place: the share that the customer bought "
        "again in the week.",
        left=1.0,
        right=2.1,
        top=0.8,
        bottom=0.12 + ROOM_FOR_A_LINE * len(below),
    )
    values = [0.0 if share is None else float(share) for share in shares]
    bars(
        figure,
        axes,
        [f"Place {int(row['place'])}" for row in rows],
        values,
        labels,
        # A chart in which no bar has a length still needs a scale.
        longest=max(values) or 1.0,
    )
    for words in below:
        footnote(figure, height, words)
    return save(figure, folder, "own_products_bought_again")


CHARTS = (
    hits_by_week,
    buyers_by_own_products,
    hits_by_own_products,
    hits_by_place,
    own_products_bought_again,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw every chart of the page and say where each one is."""
    return [chart(tables, folder) for chart in CHARTS]
