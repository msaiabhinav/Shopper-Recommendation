"""The result tables, checked against a second calculation.

dbt builds the result tables with SQL (dbt/models/reporting): the answers to the ten business
questions and the tables of the markdown check. This file works out the same figures a second
time, in plain Python and straight from the raw rows, and compares the two. If the SQL joins,
filters or counts something wrongly, the two calculations disagree.

Every customer, product and purchase here is made up, by a fixed random recipe, so the same
rows come out on every run. They feed no result, no chart and no example of the project.
"""

from __future__ import annotations

import random
import shutil
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

import duckdb
import pytest
from local_bench import (
    FIRST_DAY,
    LAST_DAY,
    all_days,
    fill_raw_tables,
    made_up_id,
    made_up_product,
    run_dbt,
    wednesday_on_or_before,
)

from retail.reports import collect_answers, export_answers
from retail.reports.answers import SMALLEST_GROUP, TABLE_SETS, AnswersError, from_csv
from retail.reports.markdown_check import (
    ABOVE_AT_LEAST_PERCENT,
    EARLY_WEEKS,
    REDUCED_AT_MOST_PERCENT,
    REGULAR_PRICE_TOP_PERCENT,
)

DAY_AFTER_THE_DATA = LAST_DAY + timedelta(days=1)

# Prices that a computer can add up exactly, in any order: 1/128, 1/64, 1/32, 3/64, 1/16.
# With them, the SQL and this file get the very same sums, down to the last digit.
PRICES = ["0.0078125", "0.015625", "0.03125", "0.046875", "0.0625"]

# article id, index group, product group, and the day of the two years on which it is first
# on sale. None means that nobody ever buys it.
PRODUCTS = [
    ("0100000001", "Made-up index A", "Made-up group X", 0),
    ("0100000002", "Made-up index A", "Made-up group Y", 0),
    ("0200000001", "Made-up index B", "Made-up group X", 200),
    ("0200000002", "Made-up index B", "Made-up group Y", 380),
    ("0300000001", "Made-up index A", "Made-up group X", 500),
    ("0300000002", "Made-up index B", "Made-up group Z", 650),
    ("0400000001", "Made-up index A", "Made-up group Z", 715),
    # Never sold, and alone in its index group and its product group.
    ("0500000001", "Made-up index C", "Made-up group W", None),
]

# The first customers get the ages at which one age group ends and the next one begins.
AGES_AT_THE_EDGES = [19, 20, 24, 25, 29, 30, 39, 40, 49, 50, 59, 60, 69, 70]

# Customers who buy by chance: on which days, what and how much is drawn with dice.
CUSTOMERS_BY_CHANCE = 260

# Three weeks in which nothing is sold through channel 1. The real data has weeks like these.
CHANNEL_1_CLOSED_FROM = date(2020, 4, 1)
CHANNEL_1_CLOSED_UNTIL = date(2020, 4, 21)

# After them come customers who buy exactly twice, this many weeks apart. The numbers sit on
# both sides of each limit of the question "back within 1, 2, 4, 8, 13, 26 or 52 weeks?".
WEEKS_UNTIL_BACK = [1, 2, 3, 4, 5, 8, 9, 13, 14, 26, 27, 52, 53]


def made_up_world() -> tuple[list[tuple], list[tuple], list[tuple], dict[int, int | None]]:
    """The raw rows of customers, products and purchases, and the age of each customer."""
    dice = random.Random(20261225)
    days = all_days()
    first_day_of_year_2 = DAY_AFTER_THE_DATA - timedelta(days=364)
    # The very last customer buys once, in the six days before year 1 begins.
    how_many = CUSTOMERS_BY_CHANCE + len(WEEKS_UNTIL_BACK) + 1

    ages: dict[int, int | None] = {}
    customers = []
    for number in range(1, how_many + 1):
        if number % 11 == 0:
            age = None
        elif 2 <= number < 2 + len(AGES_AT_THE_EDGES):
            age = AGES_AT_THE_EDGES[number - 2]
        else:
            age = dice.randint(16, 85)
        ages[number] = age
        customers.append(
            (
                made_up_id(number),
                dice.choice(["1.0", None]),
                dice.choice(["1.0", None]),
                dice.choice(["ACTIVE", "PRE-CREATE", "LEFT CLUB", None]),
                dice.choice(["NONE", "Regularly", "Monthly", None]),
                None if age is None else str(age),
                made_up_id(dice.randint(1, 9)),
            )
        )

    products = [
        made_up_product(article, f"Made-up product {article}", "It does not exist.", group, index)
        for article, index, group, _ in PRODUCTS
    ]

    def on_sale(day: date) -> list[str]:
        return [
            article
            for article, _, _, first in PRODUCTS
            if first is not None and (day - FIRST_DAY).days >= first
        ]

    # Customer 1 buys one piece of every product on sale, on every single day. So every day
    # and week of the data exists, and every product is sold in every week from its first.
    purchases = [
        (day.isoformat(), made_up_id(1), article, PRICES[1], "2")
        for day in days
        for article in on_sale(day)
    ]

    for number in range(2, CUSTOMERS_BY_CHANCE + 1):
        kind = number % 6
        if kind == 0:
            continue  # never buys
        if kind == 1:
            shopping_days = [dice.choice(days)]  # buys on one day only
        elif kind == 2:
            shopping_days = dice.sample(days, 30)  # buys often, in both years
        elif kind == 3:
            shopping_days = dice.sample([d for d in days if d < first_day_of_year_2], 6)
        elif kind == 4:
            shopping_days = dice.sample([d for d in days if d >= first_day_of_year_2], 6)
        else:
            shopping_days = dice.sample(days, 9)
        for day in shopping_days:
            # How many pieces on this day. 5, 6, 9 and 10 sit at the limits of the basket sizes.
            for _ in range(dice.choice([1, 1, 1, 2, 2, 3, 4, 5, 6, 9, 10, 13])):
                # A third of the customers use only channel 1, a third only channel 2, and
                # the rest both, sometimes on the same day.
                channel = {0: "1", 1: "2"}.get(number % 3) or dice.choice(["1", "2"])
                if channel == "1" and CHANNEL_1_CLOSED_FROM <= day <= CHANNEL_1_CLOSED_UNTIL:
                    continue
                purchases.append(
                    (
                        day.isoformat(),
                        made_up_id(number),
                        dice.choice(on_sale(day)),
                        dice.choice(PRICES),
                        channel,
                    )
                )

    # The customers who buy exactly twice. Their first purchase is in year 1.
    first_purchase = FIRST_DAY + timedelta(days=20)
    for place, weeks in enumerate(WEEKS_UNTIL_BACK):
        number = CUSTOMERS_BY_CHANCE + 1 + place
        for day in (first_purchase, first_purchase + timedelta(weeks=weeks)):
            purchases.append((day.isoformat(), made_up_id(number), PRODUCTS[0][0], PRICES[0], "1"))
    purchases.append((FIRST_DAY.isoformat(), made_up_id(how_many), PRODUCTS[1][0], PRICES[4], "2"))
    return customers, products, purchases, ages


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    """The test bench after "dbt build" on the made-up world, and the raw rows themselves."""
    customers, products, purchases, ages = made_up_world()
    work = tmp_path_factory.mktemp("results")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, purchases)
    # The same smallest group as for the real tables: this world has weeks on both sides.
    statuses = run_dbt("build", database, work, smallest_group=SMALLEST_GROUP)
    return database, statuses, purchases, ages


@pytest.fixture
def bench(world):
    with duckdb.connect(str(world[0]), read_only=True) as connection:
        yield connection


# ----------------------------------------------------------------------------------------
# The second calculation. It reads the raw rows, never a table that dbt built.
# ----------------------------------------------------------------------------------------


class Purchase:
    """One raw purchase row, with its values turned into a day, numbers and a week."""

    def __init__(self, row: tuple):
        day, customer_id, article, price, channel = row
        self.day = date.fromisoformat(day)
        self.week = wednesday_on_or_before(self.day)
        # made_up_id writes the customer's number as a code. This reads the number back.
        self.customer = int(customer_id, 16)
        self.article = int(article)
        self.price = float(price)
        self.channel = int(channel)


def calendar(week: date) -> dict:
    """Which year and quarter of the data a week belongs to, counted back from the end."""
    weeks_before_the_end = (DAY_AFTER_THE_DATA - week).days // 7
    if weeks_before_the_end <= 52:
        year, week_of_year = 2, 53 - weeks_before_the_end
    elif weeks_before_the_end <= 104:
        year, week_of_year = 1, 105 - weeks_before_the_end
    else:
        year, week_of_year = None, None
    return {
        "is_full_week": weeks_before_the_end <= 104,
        "data_year": year,
        "week_of_year": week_of_year,
        "quarter_of_year": None if week_of_year is None else (week_of_year - 1) // 13 + 1,
    }


def totals(purchases: list[Purchase]) -> dict:
    return {
        "shopping_days": len({(p.customer, p.day) for p in purchases}),
        "pieces": len(purchases),
        "spend": sum(p.price for p in purchases),
    }


def channel_use(purchases: list[Purchase]) -> int:
    """1 when only channel 1 was used, 2 when only channel 2, 3 when both."""
    channels = {p.channel for p in purchases}
    return 3 if channels == {1, 2} else channels.pop()


def by(purchases: list[Purchase], key) -> dict:
    groups = defaultdict(list)
    for purchase in purchases:
        groups[key(purchase)].append(purchase)
    return dict(sorted(groups.items()))


def divide(top: float, bottom: float) -> float | None:
    return None if not bottom else top / bottom


def customers_by_channel(purchases: list[Purchase]) -> tuple[int, int]:
    """How many customers bought through channel 1, and how many through channel 2."""
    one = {p.customer for p in purchases if p.channel == 1}
    two = {p.customer for p in purchases if p.channel == 2}
    return len(one), len(two)


def split_may_be_shown(week: list[Purchase]) -> bool:
    """Nobody, or at least the smallest group, in each channel: then the split is shown."""
    return all(count == 0 or count >= SMALLEST_GROUP for count in customers_by_channel(week))


def expected_kpi_weekly(purchases: list[Purchase]) -> list[dict]:
    weeks = by(purchases, lambda p: p.week)
    full = [rows for week, rows in weeks.items() if calendar(week)["is_full_week"]]
    average_pieces = sum(len(rows) for rows in full) / len(full)
    average_spend = sum(p.price for rows in full for p in rows) / len(full)
    expected = []
    for week, rows in weeks.items():
        one = [p for p in rows if p.channel == 1]
        two = [p for p in rows if p.channel == 2]
        spend = sum(p.price for p in rows)
        by_channel = {
            "pieces_channel_1": len(one),
            "pieces_channel_2": len(two),
            "spend_channel_1": sum(p.price for p in one),
            "spend_channel_2": sum(p.price for p in two),
            "customers_channel_1": len({p.customer for p in one}),
            "customers_channel_2": len({p.customer for p in two}),
            "share_of_pieces_channel_2": len(two) / len(rows),
            "share_of_spend_channel_2": sum(p.price for p in two) / spend,
        }
        if not split_may_be_shown(rows):
            by_channel = dict.fromkeys(by_channel)
        expected.append(
            {
                "week_start": week,
                "last_day": week + timedelta(days=6),
                **calendar(week),
                "buying_customers": len({p.customer for p in rows}),
                "shopping_days": len({(p.customer, p.day) for p in rows}),
                "pieces": len(rows),
                "spend": spend,
                "pieces_index": 100 * len(rows) / average_pieces,
                "spend_index": 100 * spend / average_spend,
                **by_channel,
            }
        )
    return expected


def expected_sales_year_on_year(purchases: list[Purchase]) -> list[dict]:
    in_years = [p for p in purchases if calendar(p.week)["data_year"]]
    periods = {
        quarter: [p for p in in_years if calendar(p.week)["quarter_of_year"] == quarter]
        for quarter in (1, 2, 3, 4)
    }
    periods[5] = in_years
    expected = []
    for order, rows in periods.items():
        of_year = {n: [p for p in rows if calendar(p.week)["data_year"] == n] for n in (1, 2)}
        figures = {
            n: {"buying_customers": len({p.customer for p in of_year[n]}), **totals(of_year[n])}
            for n in (1, 2)
        }
        line = {
            "period_order": order,
            "period_name": "Whole year" if order == 5 else f"Quarter {order}",
            "first_day_year_1": min(p.week for p in of_year[1]),
            "first_day_year_2": min(p.week for p in of_year[2]),
        }
        for name in ("buying_customers", "shopping_days", "pieces", "spend"):
            line[f"{name}_year_1"] = figures[1][name]
            line[f"{name}_year_2"] = figures[2][name]
            line[f"change_in_{name}"] = figures[2][name] / figures[1][name] - 1
        expected.append(line)
    return expected


def expected_customers_by_channel_use(purchases: list[Purchase]) -> list[dict]:
    customers = by(purchases, lambda p: p.customer)
    groups = defaultdict(list)
    for rows in customers.values():
        groups[channel_use(rows)].append(rows)
    everything = totals(purchases)
    names = {1: "Only channel 1", 2: "Only channel 2", 3: "Both channels"}
    expected = []
    for order, members in sorted(groups.items()):
        of_group = totals([p for rows in members for p in rows])
        expected.append(
            {
                "channel_use_order": order,
                "channel_use": names[order],
                "customers": len(members),
                "share_of_customers": len(members) / len(customers),
                "shopping_days": of_group["shopping_days"],
                "pieces": of_group["pieces"],
                "share_of_pieces": of_group["pieces"] / everything["pieces"],
                "spend": of_group["spend"],
                "share_of_spend": of_group["spend"] / everything["spend"],
                "shopping_days_per_customer": of_group["shopping_days"] / len(members),
                "pieces_per_customer": of_group["pieces"] / len(members),
            }
        )
    return expected


def expected_return_rates(purchases: list[Purchase]) -> list[dict]:
    # For every customer and week of year 1 with a purchase: how many weeks until the same
    # customer buys again, or None if never.
    waits: list[int | None] = []
    for rows in by(purchases, lambda p: p.customer).values():
        weeks = sorted({p.week for p in rows})
        for this_week, next_week in zip(weeks, weeks[1:] + [None], strict=True):
            if calendar(this_week)["data_year"] == 1:
                waits.append(None if next_week is None else (next_week - this_week).days // 7)
    expected = []
    for within in (1, 2, 4, 8, 13, 26, 52):
        came_back = sum(1 for wait in waits if wait is not None and wait <= within)
        expected.append(
            {
                "within_weeks": within,
                "customer_weeks": len(waits),
                "came_back": came_back,
                "share_came_back": came_back / len(waits),
            }
        )
    return expected


def in_billionths(price: float) -> int:
    """A price as a whole number of billionths of a price unit. A half is rounded up."""
    return int(Decimal(price * 1_000_000_000).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def expected_spend_by_customer_percentile(purchases: list[Purchase]) -> list[dict]:
    customers = by(purchases, lambda p: p.customer)
    spend = {customer: sum(p.price for p in rows) for customer, rows in customers.items()}
    # The customers are sorted by a spend that is added up in whole numbers, which give the
    # same total in any order of adding. The sum of decimal numbers above does not.
    sorts = {
        customer: sum(in_billionths(p.price) for p in rows) for customer, rows in customers.items()
    }
    # From the highest spend to the lowest. Equal spend: the lower customer number first.
    line = sorted(customers, key=lambda customer: (-sorts[customer], customer))
    # 100 parts of equal size. If they cannot be equal, the first parts get one more each.
    size, one_more = divmod(len(line), 100)
    everything = totals(purchases)
    expected, start, cumulative = [], 0, 0.0
    for percentile in range(1, 101):
        members = line[start : start + size + (1 if percentile <= one_more else 0)]
        start += len(members)
        if not members:
            continue
        pieces = sum(len(customers[customer]) for customer in members)
        spent = sum(spend[customer] for customer in members)
        cumulative += spent / everything["spend"]
        expected.append(
            {
                "percentile": percentile,
                "customers": len(members),
                "pieces": pieces,
                "spend": spent,
                "share_of_pieces": pieces / everything["pieces"],
                "share_of_spend": spent / everything["spend"],
                "cumulative_share_of_spend": cumulative,
            }
        )
    return expected


def expected_customers_across_years(purchases: list[Purchase]) -> list[dict]:
    in_years = [p for p in purchases if calendar(p.week)["data_year"]]
    groups = defaultdict(list)
    for rows in by(in_years, lambda p: p.customer).values():
        years = {calendar(p.week)["data_year"] for p in rows}
        groups[1 if years == {1, 2} else 2 if years == {1} else 3] += rows
    names = {
        1: "Kept: bought in both years",
        2: "Lost: bought in the first year only",
        3: "New: bought in the second year only",
    }
    customers = {order: len({p.customer for p in rows}) for order, rows in groups.items()}
    year = {n: totals([p for p in in_years if calendar(p.week)["data_year"] == n]) for n in (1, 2)}
    expected = []
    for order, rows in sorted(groups.items()):
        first = totals([p for p in rows if calendar(p.week)["data_year"] == 1])
        second = totals([p for p in rows if calendar(p.week)["data_year"] == 2])
        expected.append(
            {
                "group_order": order,
                "customer_group": names[order],
                "customers": customers[order],
                "share_of_year_1_customers": (
                    None if order == 3 else customers[order] / (customers[1] + customers[2])
                ),
                "share_of_year_2_customers": (
                    None if order == 2 else customers[order] / (customers[1] + customers[3])
                ),
                "pieces_year_1": first["pieces"],
                "pieces_year_2": second["pieces"],
                "spend_year_1": first["spend"],
                "spend_year_2": second["spend"],
                "share_of_spend_year_1": first["spend"] / year[1]["spend"],
                "share_of_spend_year_2": second["spend"] / year[2]["spend"],
            }
        )
    return expected


AGE_GROUPS = [
    (1, "16 to 19", 16, 19),
    (2, "20 to 24", 20, 24),
    (3, "25 to 29", 25, 29),
    (4, "30 to 39", 30, 39),
    (5, "40 to 49", 40, 49),
    (6, "50 to 59", 50, 59),
    (7, "60 to 69", 60, 69),
    (8, "70 and older", 70, 200),
]


def expected_customers_by_age_group(
    purchases: list[Purchase], ages: dict[int, int | None]
) -> list[dict]:
    bought = by(purchases, lambda p: p.customer)
    everything = totals(purchases)
    members = defaultdict(list)
    for customer, age in ages.items():
        if age is None:
            members[(9, "Age not known")].append(customer)
        else:
            order, name = next((o, n) for o, n, low, high in AGE_GROUPS if low <= age <= high)
            members[(order, name)].append(customer)
    expected = []
    for (order, name), customers in sorted(members.items()):
        rows = [p for customer in customers for p in bought.get(customer, [])]
        buyers = sum(1 for customer in customers if customer in bought)
        spend = sum(p.price for p in rows)
        average_price = everything["spend"] / everything["pieces"]
        expected.append(
            {
                "age_group_order": order,
                "age_group": name,
                "customers": len(customers),
                "share_of_customers": len(customers) / len(ages),
                "buying_customers": buyers,
                "pieces": len(rows),
                "share_of_pieces": len(rows) / everything["pieces"],
                "spend": spend,
                "share_of_spend": spend / everything["spend"],
                "pieces_per_buying_customer": divide(len(rows), buyers),
                "spend_per_buying_customer": divide(spend, buyers),
                "price_index": None if not rows else 100 * (spend / len(rows)) / average_price,
            }
        )
    return expected


def basket_size_order(pieces: int) -> int:
    return pieces if pieces <= 5 else 6 if pieces <= 9 else 7


def expected_baskets(purchases: list[Purchase]) -> dict[str, list[dict]]:
    """The three basket tables. A basket is everything one customer bought on one day."""
    baskets = list(by(purchases, lambda p: (p.customer, p.day)).values())
    everything = totals(purchases)

    def added_up(key) -> dict:
        groups = defaultdict(list)
        for basket in baskets:
            groups[key(basket)].append(basket)
        return {
            name: {
                "shopping_days": len(members),
                "pieces": sum(len(basket) for basket in members),
                "spend": sum(p.price for basket in members for p in basket),
            }
            for name, members in sorted(groups.items())
        }

    detail = [
        {"channel_use_order": channel, "basket_size_order": size, **figures}
        for (channel, size), figures in added_up(
            lambda basket: (channel_use(basket), basket_size_order(len(basket)))
        ).items()
    ]

    sizes = {1: "1 piece", 2: "2 pieces", 3: "3 pieces", 4: "4 pieces", 5: "5 pieces"}
    sizes |= {6: "6 to 9 pieces", 7: "10 pieces or more"}
    by_size = [
        {
            "basket_size_order": order,
            "basket_size": sizes[order],
            "shopping_days": figures["shopping_days"],
            "share_of_shopping_days": figures["shopping_days"] / len(baskets),
            "pieces": figures["pieces"],
            "share_of_pieces": figures["pieces"] / everything["pieces"],
            "spend": figures["spend"],
            "share_of_spend": figures["spend"] / everything["spend"],
        }
        for order, figures in added_up(lambda basket: basket_size_order(len(basket))).items()
    ]

    channels = added_up(channel_use)
    channels[4] = {"shopping_days": len(baskets), **{k: everything[k] for k in ("pieces", "spend")}}
    names = {1: "Only channel 1", 2: "Only channel 2", 3: "Both channels", 4: "All shopping days"}
    average_price = everything["spend"] / everything["pieces"]
    by_channel = [
        {
            "channel_use_order": order,
            "channel_use": names[order],
            "shopping_days": figures["shopping_days"],
            "share_of_shopping_days": figures["shopping_days"] / len(baskets),
            "pieces": figures["pieces"],
            "spend": figures["spend"],
            "pieces_per_shopping_day": figures["pieces"] / figures["shopping_days"],
            "spend_per_shopping_day": figures["spend"] / figures["shopping_days"],
            "price_index": 100 * (figures["spend"] / figures["pieces"]) / average_price,
        }
        for order, figures in channels.items()
    ]
    return {
        "baskets_by_channel_and_size": detail,
        "baskets_by_size": by_size,
        "baskets_by_channel": by_channel,
    }


def expected_product_groups(purchases: list[Purchase]) -> dict[str, list[dict]]:
    """The three tables on the range: by index group and product group, and each alone."""
    everything = totals(purchases)
    average_price = everything["spend"] / everything["pieces"]
    groups_of = {int(article): (index, group) for article, index, group, _ in PRODUCTS}

    def added_up(key) -> dict:
        products = defaultdict(set)
        for article, pair in groups_of.items():
            products[key(pair)].add(article)
        figures = {}
        for name, articles in sorted(products.items()):
            rows = [p for p in purchases if p.article in articles]
            figures[name] = {
                "products": len(articles),
                "products_sold": len({p.article for p in rows}),
                "pieces": len(rows),
                "spend": sum(p.price for p in rows),
            }
        return figures

    detail = [
        {"index_group_name": index, "product_group_name": group, **figures}
        for (index, group), figures in added_up(lambda pair: pair).items()
    ]

    def summary(column: str, key) -> list[dict]:
        return [
            {
                column: name,
                "products": figures["products"],
                "share_of_products": figures["products"] / len(PRODUCTS),
                "products_sold": figures["products_sold"],
                "pieces": figures["pieces"],
                "share_of_pieces": figures["pieces"] / everything["pieces"],
                "spend": figures["spend"],
                "share_of_spend": figures["spend"] / everything["spend"],
                "pieces_per_product_sold": divide(figures["pieces"], figures["products_sold"]),
                "price_index": (
                    None
                    if not figures["pieces"]
                    else 100 * (figures["spend"] / figures["pieces"]) / average_price
                ),
            }
            for name, figures in added_up(key).items()
        ]

    return {
        "sales_by_index_and_product_group": detail,
        "sales_by_index_group": summary("index_group_name", lambda pair: pair[0]),
        "sales_by_product_group": summary("product_group_name", lambda pair: pair[1]),
    }


def expected_range_newness_weekly(purchases: list[Purchase]) -> list[dict]:
    first_week: dict[int, date] = {}
    for purchase in purchases:
        first_week[purchase.article] = min(
            purchase.week, first_week.get(purchase.article, purchase.week)
        )
    expected = []
    for week, rows in by(purchases, lambda p: p.week).items():
        if calendar(week)["data_year"] != 2:
            continue
        weeks_on_sale = {p.article: (week - first_week[p.article]).days // 7 for p in rows}
        line = {
            "week_start": week,
            "products_sold": len(weeks_on_sale),
            "products_first_sold": sum(1 for age in weeks_on_sale.values() if age == 0),
            "pieces": len(rows),
        }
        for under in (4, 13, 26, 52):
            new = sum(1 for p in rows if weeks_on_sale[p.article] < under)
            line[f"pieces_under_{under}_weeks"] = new
        for under in (4, 13, 26, 52):
            line[f"share_under_{under}_weeks"] = line[f"pieces_under_{under}_weeks"] / len(rows)
        expected.append(line)
    return expected


# ----------------------------------------------------------------------------------------
# The second calculation of the markdown check. Like the one above, it reads the raw rows.
# It goes through the pieces one by one, where the SQL first adds up equal prices of a day.
# ----------------------------------------------------------------------------------------

PRICE_LEVEL_NAMES = {
    1: "1 price",
    2: "2 prices",
    3: "3 prices",
    4: "4 prices",
    5: "5 prices",
    6: "6 to 10 prices",
    7: "11 to 20 prices",
    8: "More than 20 prices",
}
DAY_SIZE_NAMES = {
    1: "1 piece",
    2: "2 to 4 pieces",
    3: "5 to 9 pieces",
    4: "10 to 19 pieces",
    5: "20 to 49 pieces",
    6: "50 pieces or more",
}


def percent_of(price: float, other: float) -> int:
    """A price as a whole percentage of another price. A half is rounded up."""
    exact = Decimal(100 * price / other)
    return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def is_reduced(price: float, regular: float) -> bool:
    return percent_of(price, regular) <= REDUCED_AT_MOST_PERCENT


def price_reached_by_the_top_tenth(prices: list[float]) -> float:
    """Line the pieces up from the dearest to the cheapest. A tenth of the way down the line
    stands the piece whose price is the regular price."""
    line = sorted(prices, reverse=True)
    # A tenth of the pieces, rounded up to a whole piece.
    place = -(-len(line) * REGULAR_PRICE_TOP_PERCENT // 100)
    return line[place - 1]


def most_common_price(prices: list[float]) -> float:
    """The price paid most often. If two prices are level, the higher one counts."""
    how_often = Counter(prices)
    return max(how_often, key=lambda price: (how_often[price], price))


def price_levels_order(different_prices: int) -> int:
    if different_prices <= 5:
        return different_prices
    return 6 if different_prices <= 10 else 7 if different_prices <= 20 else 8


def day_size_order(pieces: int) -> int:
    for order, most in ((1, 1), (2, 4), (3, 9), (4, 19), (5, 49)):
        if pieces <= most:
            return order
    return 6


def expected_markdown_check(purchases: list[Purchase]) -> dict[str, list[dict]]:
    everything = len(purchases)
    products = by(purchases, lambda p: p.article)
    first_week = {article: min(p.week for p in rows) for article, rows in products.items()}
    # The regular price of every product, found in three ways.
    top_tenth = {
        article: price_reached_by_the_top_tenth([p.price for p in rows])
        for article, rows in products.items()
    }
    highest = {article: max(p.price for p in rows) for article, rows in products.items()}
    early = {
        article: most_common_price(
            [p.price for p in rows if (p.week - first_week[article]).days < 7 * EARLY_WEEKS]
        )
        for article, rows in products.items()
    }

    def reduced(purchase: Purchase) -> bool:
        return is_reduced(purchase.price, top_tenth[purchase.article])

    def with_reduced(rows: list[Purchase]) -> dict:
        how_many = sum(1 for p in rows if reduced(p))
        return {"pieces": len(rows), "reduced_pieces": how_many}

    price_levels = [
        {
            "price_levels_order": order,
            "price_levels": PRICE_LEVEL_NAMES[order],
            "products": len(members),
            "share_of_products": len(members) / len(products),
            "pieces": sum(len(rows) for rows in members),
            "share_of_pieces": sum(len(rows) for rows in members) / everything,
        }
        for order, members in by(
            list(products.values()), lambda rows: price_levels_order(len({p.price for p in rows}))
        ).items()
    ]

    percents = Counter(
        min(percent_of(p.price, top_tenth[p.article]), ABOVE_AT_LEAST_PERCENT) for p in purchases
    )
    depth = [
        {
            "percent_of_regular_price": percent,
            "is_reduced": percent <= REDUCED_AT_MOST_PERCENT,
            "pieces": pieces,
            "share_of_pieces": pieces / everything,
        }
        for percent, pieces in sorted(percents.items())
    ]

    answers = Counter(
        (reduced(p), is_reduced(p.price, highest[p.article]), is_reduced(p.price, early[p.article]))
        for p in purchases
    )
    methods = [
        {
            "reduced_by_top_tenth": by_top_tenth,
            "reduced_by_highest_price": by_highest,
            "reduced_by_early_price": by_early,
            "all_three_agree": by_top_tenth == by_highest == by_early,
            "pieces": pieces,
            "share_of_pieces": pieces / everything,
        }
        for (by_top_tenth, by_highest, by_early), pieces in sorted(answers.items())
    ]

    # A product day: one product in one sales channel on one day.
    sizes: dict[int, Counter] = defaultdict(Counter)
    for (article, _, _), rows in by(purchases, lambda p: (p.article, p.channel, p.day)).items():
        price_of_the_day = most_common_price([p.price for p in rows])
        reduced_pieces = sum(1 for p in rows if reduced(p))
        figures = sizes[day_size_order(len(rows))]
        figures["product_days"] += 1
        figures["product_days_with_one_price"] += len({p.price for p in rows}) == 1
        figures["pieces"] += len(rows)
        figures["pieces_at_day_price"] += sum(
            1
            for p in rows
            if REDUCED_AT_MOST_PERCENT
            < percent_of(p.price, price_of_the_day)
            < ABOVE_AT_LEAST_PERCENT
        )
        figures["reduced_pieces"] += reduced_pieces
        if is_reduced(price_of_the_day, top_tenth[article]):
            figures["reduced_pieces_on_reduced_days"] += reduced_pieces
    same_day = [
        {
            "day_size_order": order,
            "day_size": DAY_SIZE_NAMES[order],
            "is_busy_day": order >= 4,
            "product_days": figures["product_days"],
            "product_days_with_one_price": figures["product_days_with_one_price"],
            "share_with_one_price": (
                figures["product_days_with_one_price"] / figures["product_days"]
            ),
            "pieces": figures["pieces"],
            "share_of_pieces": figures["pieces"] / everything,
            "pieces_at_day_price": figures["pieces_at_day_price"],
            "share_at_day_price": figures["pieces_at_day_price"] / figures["pieces"],
            "reduced_pieces": figures["reduced_pieces"],
            "reduced_pieces_on_reduced_days": figures["reduced_pieces_on_reduced_days"],
            "share_on_reduced_days": divide(
                figures["reduced_pieces_on_reduced_days"], figures["reduced_pieces"]
            ),
        }
        for order, figures in sorted(sizes.items())
    ]

    of_new_products = [p for p in purchases if calendar(first_week[p.article])["data_year"] == 2]
    by_weeks_on_sale = [
        {
            "weeks_on_sale": weeks,
            "products": len({p.article for p in rows}),
            **with_reduced(rows),
            "share_reduced": with_reduced(rows)["reduced_pieces"] / len(rows),
        }
        for weeks, rows in by(
            of_new_products, lambda p: (p.week - first_week[p.article]).days // 7
        ).items()
    ]

    weekly = [
        {
            "week_start": week,
            "data_year": calendar(week)["data_year"],
            "week_of_year": calendar(week)["week_of_year"],
            **with_reduced(rows),
            "share_reduced": with_reduced(rows)["reduced_pieces"] / len(rows),
        }
        for week, rows in by(purchases, lambda p: p.week).items()
    ]

    by_channel = [
        {
            "sales_channel": channel,
            "pieces": len(rows),
            "share_of_pieces": len(rows) / everything,
            "reduced_pieces": with_reduced(rows)["reduced_pieces"],
            "share_reduced": with_reduced(rows)["reduced_pieces"] / len(rows),
        }
        for channel, rows in by(purchases, lambda p: p.channel).items()
    ]

    return {
        "markdown_price_levels": price_levels,
        "markdown_depth": depth,
        "markdown_methods": methods,
        "markdown_same_day": same_day,
        "markdown_by_weeks_on_sale": by_weeks_on_sale,
        "markdown_weekly": weekly,
        "markdown_by_channel": by_channel,
    }


# ----------------------------------------------------------------------------------------
# The comparison.
# ----------------------------------------------------------------------------------------


def built_table(bench, table: str, key: str) -> list[dict]:
    answer = bench.execute(f"select * from reporting.{table} order by {key}")
    names = [column[0] for column in answer.description]
    return [dict(zip(names, row, strict=True)) for row in answer.fetchall()]


def assert_same(found: list[dict], expected: list[dict]) -> None:
    assert len(found) == len(expected)
    for found_row, expected_row in zip(found, expected, strict=True):
        assert list(found_row) == list(expected_row), "the columns, in their order"
        for name, value in expected_row.items():
            if isinstance(value, float):
                # The two calculations may differ in the very last digits of a division.
                assert found_row[name] == pytest.approx(value, rel=1e-12), name
            else:
                assert found_row[name] == value, name


@pytest.fixture(scope="module")
def purchases(world) -> list[Purchase]:
    return [Purchase(row) for row in world[2]]


def test_the_made_up_world_is_rich_enough(world, purchases):
    """Every case the SQL has to handle occurs in the made-up rows, on both sides of a limit."""
    _, statuses, _, ages = world
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    assert {p.week for p in purchases} == {wednesday_on_or_before(day) for day in all_days()}

    buyers = by(purchases, lambda p: p.customer)
    assert len(buyers) < len(ages), "some customers never buy"
    assert {channel_use(rows) for rows in buyers.values()} == {1, 2, 3}
    # Someone bought only in the six days before year 1, so belongs to neither year.
    assert any({calendar(p.week)["data_year"] for p in rows} == {None} for rows in buyers.values())

    # Sales channels by week: a week on each side of the smallest group that may be shown,
    # and a week in which nobody bought through channel 1 while enough did through channel 2.
    by_week = [customers_by_channel(rows) for rows in by(purchases, lambda p: p.week).values()]
    assert any(SMALLEST_GROUP - 1 in counts for counts in by_week)
    assert any(min(counts) == SMALLEST_GROUP for counts in by_week)
    assert any(one == 0 and two >= SMALLEST_GROUP for one, two in by_week)

    # Ages: a customer without one, and one at each end of every age group.
    assert None in ages.values()
    assert set(AGES_AT_THE_EDGES) <= set(ages.values())

    # Baskets: every size up to 10 and one above, and a day on which both channels were used.
    baskets = by(purchases, lambda p: (p.customer, p.day)).values()
    assert {1, 2, 3, 4, 5, 6, 9, 10, 13} <= {len(basket) for basket in baskets}
    assert 3 in {channel_use(basket) for basket in baskets}

    # Coming back: for each limit, someone who is back exactly then and someone a week later.
    waits = set()
    for rows in buyers.values():
        weeks = sorted({p.week for p in rows})
        for this_week, next_week in zip(weeks, weeks[1:], strict=False):
            if calendar(this_week)["data_year"] == 1:
                waits.add((next_week - this_week).days // 7)
    assert set(WEEKS_UNTIL_BACK) <= waits

    # The best customers: more than 100 buyers, and not a round number, so the 100 parts are
    # of unequal size. And two customers with the same spend but different pieces stand next
    # to each other at a cut between two parts, so the order among equals matters.
    assert len(buyers) > 200 and len(buyers) % 100 != 0
    spend = {customer: sum(p.price for p in rows) for customer, rows in buyers.items()}
    line = sorted(buyers, key=lambda customer: (-spend[customer], customer))
    size, one_more = divmod(len(line), 100)
    cuts, place = [], 0
    for percentile in range(1, 100):
        place += size + (1 if percentile <= one_more else 0)
        cuts.append(place)
    assert any(
        spend[line[cut - 1]] == spend[line[cut]]
        and len(buyers[line[cut - 1]]) != len(buyers[line[cut]])
        for cut in cuts
    )

    # The range: in year 2, products that are on sale for exactly as many weeks as each limit
    # of "new", and for one week less.
    first_week: dict[int, date] = {}
    for purchase in purchases:
        earlier = first_week.get(purchase.article, purchase.week)
        first_week[purchase.article] = min(purchase.week, earlier)
    weeks_on_sale = {
        (p.week - first_week[p.article]).days // 7
        for p in purchases
        if calendar(p.week)["data_year"] == 2
    }
    assert {0, 3, 4, 12, 13, 25, 26, 51, 52} <= weeks_on_sale
    # One product is never sold, and nothing else is in its index group or product group.
    assert len(first_week) == len(PRODUCTS) - 1
    assert [index for _, index, _, _ in PRODUCTS].count("Made-up index C") == 1
    assert [group for _, _, group, _ in PRODUCTS].count("Made-up group W") == 1


def test_question_1_and_3_sales_by_week(bench, purchases):
    assert_same(built_table(bench, "kpi_weekly", "week_start"), expected_kpi_weekly(purchases))


@pytest.mark.parametrize(
    "fault",
    [
        # A week whose split by channel has to stay empty gets one of its figures back.
        "update reporting.kpi_weekly set customers_channel_1 = 1 where week_start = "
        "(select min(week_start) from reporting.kpi_weekly where pieces_channel_1 is null)",
        # A week whose split may be shown loses one of its figures.
        "update reporting.kpi_weekly set share_of_spend_channel_2 = null where week_start = "
        "(select min(week_start) from reporting.kpi_weekly where pieces_channel_1 is not null)",
        # A figure of one channel is wrong, while the week's total is still right.
        "update reporting.kpi_weekly set pieces_channel_1 = pieces_channel_1 + 1, "
        "pieces_channel_2 = pieces_channel_2 - 1 where week_start = "
        "(select min(week_start) from reporting.kpi_weekly where pieces_channel_2 > 0)",
    ],
)
def test_the_check_on_the_weekly_split_by_channel_notices_a_fault(world, tmp_path, fault):
    """The split is empty exactly where a channel had a very small group, and right elsewhere."""
    broken = tmp_path / "broken.duckdb"
    shutil.copy(world[0], broken)
    with duckdb.connect(str(broken)) as connection:
        connection.execute(fault)
    check = "weekly_figures_equal_the_purchases"
    statuses = run_dbt("test", broken, tmp_path, smallest_group=SMALLEST_GROUP, select=check)
    assert statuses[check] == "fail"


def test_the_years_and_quarters_are_counted_back_from_the_end(bench):
    rows = bench.execute(
        "select data_year, quarter_of_year, count(*), min(week_start), max(last_day) "
        "from reporting.kpi_weekly group by 1, 2 order by 1 nulls first, 2"
    ).fetchall()
    assert rows == [
        # The six days before year 1 belong to no year.
        (None, None, 1, date(2018, 9, 19), date(2018, 9, 25)),
        (1, 1, 13, date(2018, 9, 26), date(2018, 12, 25)),
        (1, 2, 13, date(2018, 12, 26), date(2019, 3, 26)),
        (1, 3, 13, date(2019, 3, 27), date(2019, 6, 25)),
        (1, 4, 13, date(2019, 6, 26), date(2019, 9, 24)),
        (2, 1, 13, date(2019, 9, 25), date(2019, 12, 24)),
        (2, 2, 13, date(2019, 12, 25), date(2020, 3, 24)),
        (2, 3, 13, date(2020, 3, 25), date(2020, 6, 23)),
        (2, 4, 13, date(2020, 6, 24), date(2020, 9, 22)),
    ]


def test_question_2_year_on_year(bench, purchases):
    assert_same(
        built_table(bench, "sales_year_on_year", "period_order"),
        expected_sales_year_on_year(purchases),
    )


def test_question_3_customers_by_channel_use(bench, purchases):
    assert_same(
        built_table(bench, "customers_by_channel_use", "channel_use_order"),
        expected_customers_by_channel_use(purchases),
    )


def test_question_4_return_rates(bench, purchases):
    expected = expected_return_rates(purchases)
    assert_same(built_table(bench, "return_rates", "within_weeks"), expected)
    # In the made-up world some come back quickly, some late and some never.
    shares = [row["share_came_back"] for row in expected]
    assert 0 < shares[0] < shares[-1] < 1


def test_question_5_spend_by_customer_percentile(bench, purchases):
    expected = expected_spend_by_customer_percentile(purchases)
    assert_same(built_table(bench, "spend_by_customer_percentile", "percentile"), expected)
    assert len(expected) == 100
    assert expected[-1]["cumulative_share_of_spend"] == pytest.approx(1)


def test_customers_with_the_same_spend_stand_in_the_order_of_their_number(tmp_path):
    """Two made-up customers spend the same: one buys a piece at 0.3, the other two pieces at
    0.1 and 0.2. A computer adds 0.1 and 0.2 to a tiny bit more than 0.3, because it cannot
    hold these numbers exactly. Sorted by that sum, the second customer would come first.

    The table adds the spend up in whole numbers before it sorts, so the two are level and
    the lower customer number comes first. Without this, BigQuery put customers with the same
    spend in another order on every build, and a few pieces moved between neighbouring parts.
    """
    assert 0.1 + 0.2 > 0.3
    assert in_billionths(0.1) + in_billionths(0.2) == in_billionths(0.3)
    customers = [
        (made_up_id(1), None, None, "ACTIVE", "NONE", "30", made_up_id(7)),
        (made_up_id(2), None, None, "ACTIVE", "NONE", "30", made_up_id(7)),
    ]
    products = [made_up_product(PRODUCTS[0][0], "A made-up product", "It does not exist.")]
    purchases = [
        (FIRST_DAY.isoformat(), made_up_id(1), PRODUCTS[0][0], "0.3", "1"),
        (FIRST_DAY.isoformat(), made_up_id(2), PRODUCTS[0][0], "0.1", "1"),
        (FIRST_DAY.isoformat(), made_up_id(2), PRODUCTS[0][0], "0.2", "1"),
    ]
    database = tmp_path / "bench.duckdb"
    fill_raw_tables(database, customers, products, purchases)
    statuses = run_dbt("run", database, tmp_path, select="+spend_by_customer_percentile")
    assert statuses["spend_by_customer_percentile"] == "success"
    with duckdb.connect(str(database), read_only=True) as connection:
        parts = connection.execute(
            "select percentile, customers, pieces from reporting.spend_by_customer_percentile "
            "order by percentile"
        ).fetchall()
    # The customer with the lower number, who bought one piece, is in the first part.
    assert parts == [(1, 1, 1), (2, 1, 2)]
    expected = expected_spend_by_customer_percentile([Purchase(row) for row in purchases])
    assert [(row["percentile"], row["customers"], row["pieces"]) for row in expected] == parts


def test_question_6_customers_across_years(bench, purchases):
    expected = expected_customers_across_years(purchases)
    assert_same(built_table(bench, "customers_across_years", "group_order"), expected)
    assert [row["group_order"] for row in expected] == [1, 2, 3]


def test_question_7_customers_by_age_group(bench, purchases, world):
    expected = expected_customers_by_age_group(purchases, world[3])
    assert_same(built_table(bench, "customers_by_age_group", "age_group_order"), expected)
    assert len(expected) == 9


@pytest.mark.parametrize(
    ("table", "key"),
    [
        ("baskets_by_channel_and_size", "channel_use_order, basket_size_order"),
        ("baskets_by_size", "basket_size_order"),
        ("baskets_by_channel", "channel_use_order"),
    ],
)
def test_question_8_baskets(bench, purchases, table, key):
    assert_same(built_table(bench, table, key), expected_baskets(purchases)[table])


@pytest.mark.parametrize(
    ("table", "key"),
    [
        ("sales_by_index_and_product_group", "index_group_name, product_group_name"),
        ("sales_by_index_group", "index_group_name"),
        ("sales_by_product_group", "product_group_name"),
    ],
)
def test_question_9_product_groups(bench, purchases, table, key):
    assert_same(built_table(bench, table, key), expected_product_groups(purchases)[table])


def test_question_10_range_newness(bench, purchases):
    expected = expected_range_newness_weekly(purchases)
    assert_same(built_table(bench, "range_newness_weekly", "week_start"), expected)
    assert len(expected) == 52
    # Products go on sale during year 2 in the made-up world, so some weeks have new ones.
    assert any(row["products_first_sold"] for row in expected)
    assert any(0 < row["share_under_13_weeks"] < 1 for row in expected)


# The key of every table of the markdown check: the columns that name one row.
MARKDOWN_TABLES = {
    "markdown_price_levels": "price_levels_order",
    "markdown_depth": "percent_of_regular_price",
    "markdown_methods": "reduced_by_top_tenth, reduced_by_highest_price, reduced_by_early_price",
    "markdown_same_day": "day_size_order",
    "markdown_by_weeks_on_sale": "weeks_on_sale",
    "markdown_weekly": "week_start",
    "markdown_by_channel": "sales_channel",
}


@pytest.mark.parametrize("table", MARKDOWN_TABLES)
def test_markdown_check(bench, purchases, table):
    """The prices of this world are drawn with dice, so its prices follow no rule at all.

    That is a hard test for the SQL: a product has up to five prices on the same day. The
    limits of the markdown check are tested on a second world that is made for them
    (tests/test_markdown_check.py).
    """
    expected = expected_markdown_check(purchases)[table]
    assert_same(built_table(bench, table, MARKDOWN_TABLES[table]), expected)
    assert expected, "the table has rows in this world"


# ----------------------------------------------------------------------------------------
# From the result tables to the files in the repository.
# ----------------------------------------------------------------------------------------


def read_from_the_bench(bench):
    """Read a result table from the test bench, as the job on GitHub reads it from BigQuery."""

    def read(name: str) -> tuple[list[str], list[tuple]]:
        answer = bench.execute(f"select * from reporting.{name}")
        return [column[0] for column in answer.description], answer.fetchall()

    return read


def test_the_result_tables_survive_the_way_into_the_repository(bench, capsys, tmp_path):
    """Print every result table as the job does, save it from the log, and compare."""
    # The made-up world is small, so some of its groups count fewer than ten customers. The
    # rule on small groups is switched off here. tests/test_answers.py tests that rule.
    assert export_answers.run(read_from_the_bench(bench), check_only=False, smallest_group=0) == 0
    log = capsys.readouterr().out
    collect_answers.collect(log, "1", tmp_path, smallest_group=0)
    for table_set in TABLE_SETS:
        for table in table_set.tables:
            file = tmp_path / table_set.name / f"{table.name}.csv"
            names, rows = from_csv(file.read_text(encoding="utf-8"))
            found = bench.execute(
                f"select * from reporting.{table.name} order by {', '.join(table.keys)}"
            )
            assert names == [column[0] for column in found.description]
            # Exactly the same values, to the last digit, and of the same kind.
            built = found.fetchall()
            assert rows == built
            assert [[type(value) for value in row] for row in rows] == [
                [type(value) for value in row] for row in built
            ]


def test_the_made_up_groups_are_too_small_to_print(bench):
    """With the rule on small groups switched on, the made-up tables are refused."""
    with pytest.raises(AnswersError, match="fewer than 10 customers"):
        export_answers.run(read_from_the_bench(bench), check_only=True)
