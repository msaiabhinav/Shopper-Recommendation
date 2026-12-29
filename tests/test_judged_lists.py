"""The judgement of step 4.3, tested on made-up rows.

Step 4.3 makes the three lists of stage 4 for the customers who bought in the 12 live
weeks, the last weeks of the data, and counts what each list found. A job in Python makes
the ranked lists with the program of step 4.2 (src/retail/replay/live_lists.py) and writes
them into the dataset "ml". dbt makes the two simple lists and counts the hits in eight
small result tables. Two more tables show a few example customers under neutral labels,
with the products of their ranked list by name.

Every customer, product and purchase in this file is made up. They feed no result, no chart
and no example of the project. They are here to answer nine questions before anything is
sent to BigQuery:

1. Are the lists of the live weeks what a second, slow calculation gives? It is the second
   calculation of tests/test_ranked_lists.py, in plain Python, set to the weeks of this
   step: it gathers every candidate, lets a second model learn and picks every list.
2. Does the model learn from the weeks that the rules name, and from no live week?
3. Does the job write what it should, run again only when something has changed, and keep
   its log free of anything that says how good a list is?
4. Does a list of a live week ever use a purchase from the first day of its week on? What
   is bought from a day on is changed, and no list of a week up to that day may change. A
   list of a later live week may use the purchases of an earlier one, and it does. And
   would these tests notice a job that looks ahead? One is made to, on purpose.
5. Do the ten result tables hold what their SQL files promise? Every figure is worked out
   a second time in plain Python, with the rule on small groups switched off and switched
   on.
6. Are the example customers the ones that the fixed draw names, do they appear under
   neutral labels only, and does the draw look at nothing they bought?
7. May the tables be printed? The rules for a public log are applied to all ten, and the
   two tables of the examples pass them only because they say what they are.
8. Do the settings of dbt and of Python agree?
9. Does the check of the step say "the ranked list holds up" only when both of its parts
   hold?

The made-up world is the one of tests/test_ranked_lists.py with its customers at the limits
added a second time, twelve weeks later, so that they buy in a live week. A few more
customers stand for the customer groups, and one product has a name that looks like a
number. tests/test_clean_tables.py breaks each rule of the fifteen new checks on purpose.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import re
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest
import yaml
from local_bench import DBT_PROJECT, build_with_scores, fill_raw_tables, made_up_id, run_dbt
from test_customer_groups import DAY, expected_groups
from test_ranked_lists import (
    A_NUMBER,
    CASES,
    LATE,
    LATER,
    NOTHING_HAS_CHANGED,
    RANKED,
    THE_SHORT_WEEK,
    THE_THREE_LISTS,
    THE_WEEK,
    Second,
    Tried,
    copy_of,
    expected_by_own_products,
    expected_by_place,
    expected_by_source,
    expected_inputs,
    expected_model,
    expected_overall,
    expected_weekly,
    product,
    product_row,
    ranked_rows,
    second_calculation,
    tried_from,
)
from test_ranked_lists import ALLOWED_LINES as LINES_OF_STEP_4_2
from test_result_tables import PRICES, Purchase, assert_same, built_table, by, made_up_world
from test_simple_lists import (
    BEST_SELLER_LIST,
    BUY_AGAIN_LIST,
    NEVER_SOLD,
    BuyerWeek,
    buy_again_lists,
    divided,
    figures,
    finished_query,
    may_be_shown,
    mean_precision,
    raw_id,
    rows_of,
    with_other_purchases_from,
)
from test_simple_lists import second_calculation as simple_second_calculation

from retail.ingest.raw_files import ARTICLES
from retail.propensity.compare_models import JobError
from retail.propensity.plan import the_plan
from retail.propensity.warehouse import TestBench
from retail.recommend import rank_products
from retail.recommend.pipeline import gather_candidates
from retail.recommend.plan import LIST_PLACES
from retail.recommend.plan import the_weeks as the_weeks_of_step_4_2
from retail.recommend.rank_products import LIBRARIES, PLACES, first_day_not_read
from retail.replay import live_lists
from retail.replay.live_lists import LISTS, MODEL_INPUTS, RUN, TABLES, run
from retail.reports import judged_lists, ranked_lists
from retail.reports.answers import (
    EXAMPLE_LABEL,
    JUDGED_LISTS,
    MAX_EXAMPLES,
    RANKED_LISTS,
    SIMPLE_LISTS,
    SMALLEST_GROUP,
    AnswersError,
    as_csv,
    check_table,
    from_csv,
)
from retail.reports.customer_groups import (
    BACK,
    FREQUENT,
    GONE,
    GROUPS,
    NEW,
    NO_PURCHASE_YET,
    OCCASIONAL,
    REGULAR,
    SLIPPING_AWAY,
)
from retail.reports.judged_lists import (
    BUY_AGAIN_NOT_AHEAD,
    BUY_AGAIN_STILL_AHEAD,
    DOES_NOT_HOLD_UP,
    EXAMPLE_GROUP_ORDERS,
    EXAMPLE_GROUPS,
    EXAMPLE_LABELS,
    HOLDS_UP,
    WEEKS_TO_WIN,
    JudgedCheck,
    the_check,
    the_simple_lists,
)
from retail.reports.ranked_lists import RANKED_LIST
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN, PRECISION_SCALE

# The weeks of the step. The model learns from the buyers of the weeks before the live
# weeks, and the lists are made for the buyers of the 12 live weeks.
WEEKS = live_lists.the_weeks()
WEEKS_TO_LEARN_FROM = list(WEEKS.to_learn_from)
LIVE_WEEKS = list(WEEKS.of_the_lists)
FIRST_LIVE_WEEK = LIVE_WEEKS[0]

# ----------------------------------------------------------------------------------------
# The made-up world
# ----------------------------------------------------------------------------------------

# The customers at the limits of tests/test_ranked_lists.py buy in two weeks of step 4.2.
# Here they are added a second time, so many weeks later: then those two weeks are live
# weeks, the fifth and the ninth of the twelve.
WEEKS_LATER = 12
THE_LIVE_WEEK = THE_WEEK + timedelta(weeks=WEEKS_LATER)
THE_SHORT_LIVE_WEEK = THE_SHORT_WEEK + timedelta(weeks=WEEKS_LATER)

# Twelve products that the made-up customers of the groups bought before the first live
# week, one on each of their shopping days, the most recent day first.
EARLIER = [product(16, number) for number in range(1, 13)]
# A product that some of them buy in the first live week and nobody before it. So it stands
# on no list of that week.
FIRST_SOLD_IN_THE_WEEK = product(16, 20)
# A product whose name looks like a number and has blanks at its ends. One made-up customer
# buys so many pieces of it in the seven days before the first live week that it is the
# first best-seller of that week.
ODD_NAME = product(17, 1)
ITS_NAME, ITS_COLOUR = "  1984 ", " Made-up colour  "
PIECES_OF_THE_ODD_NAME = 40

# What the made-up customers of each group bought before the first live week: how many days
# before its first day. The limits of the groups are those of step 2B.1:
#
#   Frequent        twelve weeks with a purchase, the earliest more than 13 weeks ago
#   Regular         five weeks
#   Occasional      two weeks, one of them more than 13 weeks ago
#   New             one purchase, in the last 13 weeks, and none ever before
#   Back            the same, and one purchase more than 52 weeks ago
#   Slipping away   nothing in the last 26 weeks
#   Gone            nothing in the last 52 weeks
#   No purchase yet nothing before the day
BEFORE_THE_DAY = {
    FREQUENT: [7 + 21 * turn for turn in range(12)],
    REGULAR: [7, 35, 63, 91, 119],
    OCCASIONAL: [14, 120],
    NEW: [10],
    BACK: [10, 500],
    SLIPPING_AWAY: [200, 250],
    GONE: [400],
    NO_PURCHASE_YET: [],
}
# Two customers of each group buy in the first live week: the first buys the product of
# their latest shopping day again, the second the product that nobody bought before.
OF_A_GROUP = ("first", "second")


def judged_rows() -> tuple[list[tuple], list[tuple], list[tuple], dict[str, int]]:
    """The raw rows of this file, and the numbers of the added customers by what they are."""
    customers, products, purchases, added = ranked_rows(once_more_weeks_later=WEEKS_LATER)
    products += [product_row(article) for article in (*EARLIER, FIRST_SOLD_IN_THE_WEEK)]
    odd = list(product_row(ODD_NAME))
    odd[ARTICLES.columns.index("prod_name")] = ITS_NAME
    odd[ARTICLES.columns.index("colour_group_name")] = ITS_COLOUR
    products.append(tuple(odd))

    def new_customer(what: str) -> str:
        number = len(customers) + 1
        assert what not in added, "two customers have the same words"
        added[what] = number
        customers.append(
            (made_up_id(number), None, None, "ACTIVE", "NONE", str(20 + number % 50), made_up_id(1))
        )
        return made_up_id(number)

    def piece(day: date, customer_id: str, article: int, turn: int = 0) -> tuple:
        return (day.isoformat(), customer_id, raw_id(article), PRICES[turn % len(PRICES)], "2")

    crowd = new_customer("the crowd before the first live week")
    for turn in range(PIECES_OF_THE_ODD_NAME):
        day = FIRST_LIVE_WEEK - timedelta(days=1 + turn % 7)
        purchases.append(piece(day, crowd, ODD_NAME, turn))

    for group, days_before in BEFORE_THE_DAY.items():
        for which in OF_A_GROUP:
            customer = new_customer(f"{group}, the {which}")
            for turn, days in enumerate(days_before):
                purchases.append(
                    piece(FIRST_LIVE_WEEK - timedelta(days=days), customer, EARLIER[turn], turn)
                )
            in_the_week = EARLIER[0] if which == "first" else FIRST_SOLD_IN_THE_WEEK
            # Each on another day of the week, so that the days of a week are all used.
            day = FIRST_LIVE_WEEK + timedelta(days=len(added) % 7)
            purchases.append(piece(day, customer, in_the_week))
    return customers, products, purchases, added


# ----------------------------------------------------------------------------------------
# The second calculation of what this step adds: the groups and the example customers
# ----------------------------------------------------------------------------------------


def draw_code(customer: int) -> str:
    """The code that orders the customers in the draw of the examples, as the SQL makes it."""
    return hashlib.md5(f"example customer {customer}".encode()).hexdigest()


def the_examples(tried: Tried, groups: dict[int, dict]) -> list[tuple[int, int, BuyerWeek]]:
    """The example customers: their number in the tables, their group, and what they did.

    One from each group that the step names, among the buyers of the first live week: the
    one with the lowest code. A group of which nobody bought in that week has no example.
    """
    first_week = tried.second.list_weeks[0]
    buyers = [member for member in tried.members if member.week == first_week]
    examples = []
    for example_order, group_order in enumerate(EXAMPLE_GROUP_ORDERS, start=1):
        of_the_group = [
            member for member in buyers if groups[member.customer]["group_order"] == group_order
        ]
        if of_the_group:
            drawn = min(of_the_group, key=lambda member: (draw_code(member.customer), member))
            examples.append((example_order, group_order, drawn))
    return examples


def expected_by_group(tried: Tried, groups: dict[int, dict], smallest_group: int) -> list[dict]:
    """What each list found for the buyers of each customer group of step 2B.1."""
    everybody = len(tried.members)
    of_group = by(tried.members, lambda member: groups[member.customer]["group_order"])
    expected = []
    for list_order, name in enumerate(judged_lists.LISTS, start=1):
        for group_order, group in enumerate(GROUPS, start=1):
            found = figures(of_group.get(group_order, []), list_order)
            buyers_shown = may_be_shown(found.buyers, smallest_group)
            hits_shown = buyers_shown and may_be_shown(found.with_a_hit, smallest_group)
            expected.append(
                {
                    "list_order": list_order,
                    "list_name": name,
                    "group_order": group_order,
                    "customer_group": group,
                    "customer_weeks": found.buyers if buyers_shown else None,
                    "share_of_customer_weeks": (
                        divided(found.buyers, everybody) if buyers_shown else None
                    ),
                    "customer_weeks_with_a_hit": found.with_a_hit if hits_shown else None,
                    "share_of_customer_weeks_with_a_hit": (
                        divided(found.with_a_hit, found.buyers) if hits_shown else None
                    ),
                    "bought_products": found.bought if buyers_shown else None,
                    "bought_products_on_the_list": found.found if hits_shown else None,
                    "share_of_bought_products_on_the_list": (
                        divided(found.found, found.bought) if hits_shown else None
                    ),
                    "map_at_12": mean_precision(found) if hits_shown else None,
                }
            )
    return expected


def expected_examples(tried: Tried, groups: dict[int, dict]) -> list[dict]:
    """One row for each example customer. No rule on small groups applies: it is one person."""
    return [
        {
            "example_order": example_order,
            "example_label": EXAMPLE_LABELS[example_order - 1],
            "group_order": group_order,
            "customer_group": GROUPS[group_order - 1],
            "week_start": member.week,
            "weeks_with_a_purchase_before": groups[member.customer]["weeks_with_purchase_last_52"],
            "products_bought_before": len(member.own_products),
            "products_bought_in_the_week": len(member.bought),
            "best_seller_hits": len(member.hits(BEST_SELLER_LIST)),
            "buy_again_hits": len(member.hits(BUY_AGAIN_LIST)),
            "ranked_list_hits": len(member.hits(RANKED)),
        }
        for example_order, group_order, member in the_examples(tried, groups)
    ]


def words_of(products: list[tuple]) -> dict[int, tuple[str, str, str]]:
    """The name, the type and the colour of each product, without the blanks at their ends."""
    column = ARTICLES.columns.index
    return {
        int(row[column("article_id")]): (
            row[column("prod_name")].strip(),
            row[column("product_type_name")].strip(),
            row[column("colour_group_name")].strip(),
        )
        for row in products
    }


def expected_example_lists(
    tried: Tried, groups: dict[int, dict], products: list[tuple]
) -> list[dict]:
    """The ranked list of each example customer, place by place, with the products by name."""
    words = words_of(products)
    expected = []
    for example_order, _, member in the_examples(tried, groups):
        for place, (article, source) in enumerate(member.lists[RANKED], start=1):
            name, kind, colour = words[article]
            expected.append(
                {
                    "example_order": example_order,
                    "example_label": EXAMPLE_LABELS[example_order - 1],
                    "place": place,
                    "product_name": name,
                    "product_type": kind,
                    "colour": colour,
                    "source_order": source,
                    "source_name": ranked_lists.SOURCES[source - 1],
                    "was_bought": article in member.bought,
                }
            )
    return expected


class Judged:
    """Everything the second calculation knows about the step, for one made-up world."""

    def __init__(self, purchases: list[Purchase], products: list[tuple], run_on: date, numbers):
        self.products = products
        self.second: Second = second_calculation(purchases, products, WEEKS)
        self.tried: Tried = tried_from(purchases, self.second, run_on)
        # The group of every customer on the day of the groups of step 2B.1.
        self.groups = expected_groups(purchases, list(numbers))

    def table(self, name: str, smallest_group: int) -> list[dict]:
        """A result table of the step as the second calculation has it."""
        tried = self.tried
        if name == "judged_lists_by_group":
            return expected_by_group(tried, self.groups, smallest_group)
        if name == "customer_examples":
            return expected_examples(tried, self.groups)
        if name == "customer_example_lists":
            return expected_example_lists(tried, self.groups, self.products)
        return SAME_AS_STEP_4_2[name](tried, smallest_group)


# Seven of the ten tables have the columns of the seven tables of step 4.2, for other weeks.
SAME_AS_STEP_4_2 = {
    "judged_lists": expected_overall,
    "judged_lists_weekly": expected_weekly,
    "judged_lists_by_own_products": expected_by_own_products,
    "judged_lists_by_place": expected_by_place,
    "judged_lists_by_source": expected_by_source,
    "judged_lists_inputs": expected_inputs,
    "judged_lists_model": expected_model,
}
THE_TEN_TABLES = [table.name for table in JUDGED_LISTS.tables]
THE_TWO_OF_THE_EXAMPLES = ("customer_examples", "customer_example_lists")
# The tables that apply no rule on small groups: two about the model, which count no group
# of buyers that could be small, and the two of the examples, which are about single
# customers under a neutral label.
WITHOUT_THE_RULE = ("judged_lists_inputs", "judged_lists_model", *THE_TWO_OF_THE_EXAMPLES)

THE_FIFTEEN_CHECKS = (
    "judged_best_sellers_follow_their_rule",
    "judged_list_hits_follow_the_lists",
    "judged_lists_are_made_for_the_buyers",
    "judged_lists_hold_different_products",
    "judged_lists_show_only_products_on_sale",
    "judged_lists_come_from_their_sources",
    "judged_lists_weekly_adds_up",
    "judged_lists_tables_fit_together",
    "judged_lists_by_place_fit_the_hits",
    "judged_lists_by_source_fit_the_lists",
    "judged_lists_by_group_adds_up",
    "the_judged_list_model_learned_only_from_earlier_weeks",
    "judged_list_inputs_are_complete",
    "customer_examples_follow_their_rule",
    "product_names_can_be_shown",
)


# ----------------------------------------------------------------------------------------
# The made-up world, built once
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def raw_rows():
    customers, products, purchases, added = judged_rows()
    return {
        "customers": customers,
        "products": products,
        "raw_purchases": purchases,
        "purchases": [Purchase(row) for row in purchases],
        "added": added,
    }


@pytest.fixture(scope="module")
def world(tmp_path_factory, raw_rows):
    """The test bench after the whole build on the made-up world, in its eight parts.

    The rule on small groups is switched off here, so that every figure can be compared.
    """
    work = tmp_path_factory.mktemp("judged")
    database = work / "bench.duckdb"
    fill_raw_tables(
        database, raw_rows["customers"], raw_rows["products"], raw_rows["raw_purchases"]
    )
    statuses = build_with_scores(database, work)
    ((run_on,),) = rows_of(database, f"select run_on from ml.{RUN}")
    numbers = range(1, len(raw_rows["customers"]) + 1)
    judged = Judged(raw_rows["purchases"], raw_rows["products"], run_on, numbers)
    return {
        "database": database,
        "work": work,
        "statuses": statuses,
        "judged": judged,
        "second": judged.second,
        "tried": judged.tried,
        "run_on": run_on,
    }


@pytest.fixture
def bench(world):
    with duckdb.connect(str(world["database"]), read_only=True) as connection:
        yield connection


def run_the_job(database: Path, **settings) -> list[str]:
    """Run the job of the live lists on a test bench. Returns the lines it said."""
    lines: list[str] = []
    warehouse = TestBench(database)
    try:
        assert run(warehouse, say=lines.append, **settings) == 0
    finally:
        warehouse.close()
    return lines


Lists = dict[tuple[date, int], list[int]]


def lists_in(database: Path) -> Lists:
    """The lists that the job wrote, by week and customer, place 1 first."""
    rows = rows_of(
        database,
        f"select week_start, customer_key, {', '.join(PLACES)} from ml.{LISTS} order by 1, 2",
    )
    lists = {}
    for week, customer, *places in rows:
        chosen = [article for article in places if article is not None]
        # The places are filled from the first on, without a gap.
        assert places == chosen + [None] * (LIST_PLACES - len(chosen))
        lists[week, customer] = chosen
    assert len(lists) == len(rows), "a customer has two lists for a week"
    return lists


def the_run_in(database: Path) -> dict:
    """The one row that the job wrote about its run, by the names of its columns."""
    names = list(live_lists.COLUMNS[RUN])
    ((*values,),) = rows_of(database, f"select {', '.join(names)} from ml.{RUN}")
    return dict(zip(names, values, strict=True))


# ----------------------------------------------------------------------------------------
# The settings, the weeks and the names
# ----------------------------------------------------------------------------------------


def test_the_settings_are_those_of_dbt():
    project = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))
    settings = project["vars"]
    # What the model learns from is one choice, held in two places.
    assert (
        settings["judged_model_learns_from_all_weeks_before"]
        is live_lists.LEARNS_FROM_ALL_WEEKS_BEFORE
    )
    # The groups of the examples, by their numbers in dbt and by their names in Python.
    assert settings["example_groups"] == list(EXAMPLE_GROUP_ORDERS) == [1, 2, 3, 4, 6, 7]
    assert EXAMPLE_GROUPS == (FREQUENT, REGULAR, OCCASIONAL, NEW, SLIPPING_AWAY, GONE)
    assert [GROUPS[order - 1] for order in EXAMPLE_GROUP_ORDERS] == list(EXAMPLE_GROUPS)
    # A label for each of them, and no more examples than the rules for a public log allow.
    assert len(EXAMPLE_LABELS) == len(EXAMPLE_GROUPS) == MAX_EXAMPLES == 6
    assert EXAMPLE_LABELS == tuple(f"Customer {letter}" for letter in "ABCDEF")
    assert all(EXAMPLE_LABEL.fullmatch(label) for label in EXAMPLE_LABELS)
    # The line of the check is the one of steps 2.2, 2.3 and 4.2.
    assert WEEKS_TO_WIN == 10 and judged_lists.LIVE_WEEKS == len(LIVE_WEEKS) == 12


def test_the_weeks_of_the_step_are_the_live_weeks_and_the_weeks_before_them(monkeypatch):
    plan = the_plan()
    assert LIVE_WEEKS == [date(2020, 7, 1) + timedelta(weeks=turn) for turn in range(12)]
    assert LIVE_WEEKS[0] == plan.first_live_week == DAY
    assert LIVE_WEEKS[-1] == date(2020, 9, 16)
    # With the setting as it is, the model learns from all 40 weeks before the live weeks.
    assert live_lists.LEARNS_FROM_ALL_WEEKS_BEFORE is True
    assert WEEKS_TO_LEARN_FROM == [date(2019, 9, 25) + timedelta(weeks=turn) for turn in range(40)]
    assert WEEKS_TO_LEARN_FROM[-1] + timedelta(weeks=1) == LIVE_WEEKS[0]
    assert not set(WEEKS_TO_LEARN_FROM) & set(LIVE_WEEKS)
    # They are the weeks of step 4.2 put together: what its model learned from, and the
    # weeks of its lists.
    of_step_4_2 = the_weeks_of_step_4_2()
    assert WEEKS_TO_LEARN_FROM == [*of_step_4_2.to_learn_from, *of_step_4_2.of_the_lists]
    # The job reads the purchases before the last live week, and none from it on.
    assert first_day_not_read(WEEKS) == LIVE_WEEKS[-1]

    # With the setting the other way, the model stays with the 28 weeks of step 4.2.
    monkeypatch.setattr(live_lists, "LEARNS_FROM_ALL_WEEKS_BEFORE", False)
    other = live_lists.the_weeks()
    assert other.to_learn_from == of_step_4_2.to_learn_from and len(other.to_learn_from) == 28
    assert list(other.of_the_lists) == LIVE_WEEKS


def test_the_made_up_customers_at_the_limits_buy_in_live_weeks(raw_rows, world):
    """The world has what the tests of this file lean on."""
    assert THE_LIVE_WEEK == date(2020, 7, 29) == LIVE_WEEKS[4]
    assert THE_SHORT_LIVE_WEEK == date(2020, 8, 26) == LIVE_WEEKS[8]
    added, second = raw_rows["added"], world["second"]
    # Each customer at a limit is there twice, and the second one buys in one of the two
    # live weeks of the limits. Some of them bought in earlier live weeks as well: what a
    # customer bought "before the week" lies in the live weeks before it.
    later = [what for what in added if what.endswith(LATER)]
    assert len(later) == len(CASES) > 10
    in_both = 0
    for what in later:
        assert what.removesuffix(LATER) in added
        weeks = {week for week in LIVE_WEEKS if added[what] in second.bought[week]}
        assert weeks & {THE_LIVE_WEEK, THE_SHORT_LIVE_WEEK}, what
        in_both += len(weeks) > 1
    assert in_both > 0
    # In the live week of the limits the best-seller list is full, and lists have twelve
    # products. In the short one it is short, and so are the lists.
    assert len(second.best_sellers[THE_LIVE_WEEK]) == LIST_PLACES
    assert len(second.best_sellers[THE_SHORT_LIVE_WEEK]) < LIST_PLACES
    lengths = {
        week: {len(second.lists[key]) for key in second.lists if key[0] == week}
        for week in (THE_LIVE_WEEK, THE_SHORT_LIVE_WEEK)
    }
    assert LIST_PLACES in lengths[THE_LIVE_WEEK]
    assert max(lengths[THE_SHORT_LIVE_WEEK]) < LIST_PLACES
    # Two made-up customers of every group buy in the first live week, and the second
    # calculation of step 2B.1 puts each of them into the group they stand for.
    groups = world["judged"].groups
    for group in GROUPS:
        for which in OF_A_GROUP:
            customer = added[f"{group}, the {which}"]
            assert groups[customer]["customer_group"] == group, (group, which)
            assert customer in second.bought[FIRST_LIVE_WEEK]
    # The product with the odd name is the first best-seller of the first live week.
    assert second.best_sellers[FIRST_LIVE_WEEK][0] == ODD_NAME


# ----------------------------------------------------------------------------------------
# The whole build on the test bench: the job, then the SQL
# ----------------------------------------------------------------------------------------


def test_everything_builds_and_every_check_passes(world):
    statuses = world["statuses"]
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    assert len(JUDGED_LISTS.tables) == 10
    for table in THE_TEN_TABLES:
        assert statuses[table] == "success"
    assert statuses["fct_judged_best_sellers"] == "success"
    for check in THE_FIFTEEN_CHECKS:
        assert statuses[check] == "pass"
    # These are all checks of the step that have a file of their own.
    files = {path.stem for path in (DBT_PROJECT / "tests").glob("*.sql")}
    of_the_step = {name for name in files if "judged" in name or "example" in name}
    assert of_the_step | {"product_names_can_be_shown"} == set(THE_FIFTEEN_CHECKS)
    assert set(THE_FIFTEEN_CHECKS) <= files and len(set(THE_FIFTEEN_CHECKS)) == 15


def test_the_tables_of_the_job_are_the_ones_dbt_expects(bench):
    """dbt/models/ml/sources.yml describes the tables in words. COLUMNS declares them."""
    file = DBT_PROJECT / "models" / "ml" / "sources.yml"
    described = {
        table["name"]: [column["name"] for column in table["columns"]]
        for table in yaml.safe_load(file.read_text(encoding="utf-8"))["sources"][0]["tables"]
    }
    assert (
        set(TABLES)
        == set(live_lists.COLUMNS)
        == set(live_lists.WHAT_IT_HOLDS)
        == {"replay_recommendations", "replay_recommendation_inputs", "replay_recommendation_run"}
    )
    for name, columns in live_lists.COLUMNS.items():
        assert described[name] == list(columns)
    # The three tables have the columns of the three tables of step 4.2, and other names.
    of_step_4_2 = (rank_products.LISTS, rank_products.MODEL_INPUTS, rank_products.RUN)
    for name, earlier in zip((LISTS, MODEL_INPUTS, RUN), of_step_4_2, strict=True):
        assert live_lists.COLUMNS[name] == rank_products.COLUMNS[earlier]
        assert described[name] == described[earlier]
    assert not set(TABLES) & set(rank_products.TABLES)
    kinds = {"BIGINT": "int64", "VARCHAR": "string", "DATE": "date32[day]"}
    for name, columns in live_lists.COLUMNS.items():
        built = bench.execute(
            "select column_name, data_type from information_schema.columns "
            f"where table_schema = 'ml' and table_name = '{name}' order by ordinal_position"
        ).fetchall()
        assert [(column, kinds[kind]) for column, kind in built] == [
            (column, str(kind)) for column, kind in columns.items()
        ]
    # The job has one file of its own. It stands in the folder of the replay, and never in
    # the folders of the comparison or of step 4.2: a change there lets those jobs run anew.
    assert live_lists.THE_PROGRAM == ("live_lists.py",)
    assert Path(live_lists.__file__).parent.name == "replay"
    assert live_lists.THE_PROGRAM_OF_THE_LISTS == rank_products.THE_PROGRAM


def test_the_lists_of_the_job_equal_the_second_calculation(world):
    """Every list of every buyer of the 12 live weeks, product by product and place by place."""
    found, expected = lists_in(world["database"]), world["second"].lists
    assert found.keys() == expected.keys()
    for key, chosen in expected.items():
        assert found[key] == chosen, key
    assert len(found) > 250
    second = world["second"]
    for (week, customer), chosen in found.items():
        candidates = {article for of, article in second.candidates[week] if of == customer}
        assert len(set(chosen)) == len(chosen) == min(LIST_PLACES, len(candidates))
        assert set(chosen) <= candidates
    # Some lists are full, and some are short.
    lengths = {len(chosen) for chosen in found.values()}
    assert LIST_PLACES in lengths and min(lengths) < LIST_PLACES
    # Every live week has buyers, and nobody else has a list.
    assert {week for week, _ in found} == set(LIVE_WEEKS)
    # No list of the step before is in this table, and none of this step in that one.
    earlier = rows_of(
        world["database"], f"select distinct week_start from ml.{rank_products.LISTS}"
    )
    assert not {week for (week,) in earlier} & set(LIVE_WEEKS)


def test_the_job_says_what_the_model_learned_from(world):
    written, expected = the_run_in(world["database"]), world["second"].facts()
    for name, value in expected.items():
        assert written[name] == value, name
    assert written["run_on"] == world["run_on"] and isinstance(written["run_on"], date)
    for library in LIBRARIES:
        version = importlib.metadata.version(library)
        assert written[f"version_of_{library}"] == f"{library} {version}"
    assert written["recipe_fingerprint"] == live_lists.code_of_the_job()
    # The model of this step learned from the 40 weeks, and the one of step 4.2 from 28 of
    # them. So it learned from more buyers and more candidates.
    assert written["first_training_week"] == WEEKS_TO_LEARN_FROM[0]
    assert written["last_training_week"] == WEEKS_TO_LEARN_FROM[-1] < LIVE_WEEKS[0]
    assert (written["first_list_week"], written["last_list_week"]) == (
        LIVE_WEEKS[0],
        LIVE_WEEKS[-1],
    )
    names = list(rank_products.COLUMNS[rank_products.RUN])
    ((*values,),) = rows_of(
        world["database"], f"select {', '.join(names)} from ml.{rank_products.RUN}"
    )
    of_step_4_2 = dict(zip(names, values, strict=True))
    for name in ("training_customer_weeks", "training_candidates", "candidates_learned_from"):
        assert written[name] > of_step_4_2[name], name
    # The two jobs do not have the same code: a change to this job leaves that one alone.
    assert written["recipe_fingerprint"] != of_step_4_2["recipe_fingerprint"]


def test_what_the_model_uses_is_written_down(world):
    found = rows_of(
        world["database"],
        "select input_order, input_name, group_order, group_name, splits, gain "
        f"from ml.{MODEL_INPUTS} order by input_order",
    )
    expected = expected_inputs(world["tried"], 1)
    assert found == [
        (
            row["input_order"],
            row["input_name"],
            row["group_order"],
            row["group_name"],
            row["splits"],
            row["gain"],
        )
        for row in expected
    ]
    assert sum(1 for row in found if row[4] > 0) > 3
    # The inputs are those of step 4.2. How much the model uses them is its own.
    names = "input_order, input_name, group_order, group_name"
    assert rows_of(
        world["database"], f"select {names} from ml.{MODEL_INPUTS} order by 1"
    ) == rows_of(
        world["database"], f"select {names} from ml.{rank_products.MODEL_INPUTS} order by 1"
    )


# ----------------------------------------------------------------------------------------
# The job runs again only when something has changed, and its log names no result
# ----------------------------------------------------------------------------------------

# The lines of the log, with every number replaced by N. The first is the job's own. The
# others are said by the program of step 4.2, which does the work.
ALLOWED_LINES = [
    r"The lists of the live weeks: the model learns from the buyers of N weeks, N-N-N to "
    r"N-N-N, and then makes a list for every buyer of the N live weeks from N-N-N\.",
    *LINES_OF_STEP_4_2[1:],
]


def test_a_second_run_does_nothing_and_a_forced_run_writes_the_same(world, tmp_path):
    database = world["database"]
    copy = copy_of(database, tmp_path / "copy")
    everything = [f"select * from ml.{table} order by all" for table in TABLES]
    before = [rows_of(copy, query) for query in everything]
    # Nothing has changed since the build: the job says so and writes nothing.
    assert run_the_job(copy) == [NOTHING_HAS_CHANGED]
    assert [rows_of(copy, query) for query in everything] == before
    # Told to run again, it makes the same lists.
    lines = run_the_job(copy, run_again=True, today=date(2027, 1, 2))
    assert len(lines) == len(ALLOWED_LINES)
    assert lists_in(copy) == lists_in(database)
    again, first = the_run_in(copy), the_run_in(database)
    assert again["run_on"] == date(2027, 1, 2)
    assert {**again, "run_on": first["run_on"]} == first
    assert rows_of(copy, everything[1]) == before[1]

    # A run that was cut short left no row about itself: the next one starts over.
    with duckdb.connect(str(copy)) as connection:
        connection.execute(f"delete from ml.{RUN}")
    assert len(run_the_job(copy)) == len(ALLOWED_LINES)
    # And so does a run after a table of the job is gone.
    with duckdb.connect(str(copy)) as connection:
        connection.execute(f"drop table ml.{MODEL_INPUTS}")
    assert len(run_the_job(copy)) == len(ALLOWED_LINES)
    assert lists_in(copy) == lists_in(database)
    # The job never touches the tables of step 4.2.
    of_step_4_2 = [f"select * from ml.{table} order by all" for table in rank_products.TABLES]
    assert [rows_of(copy, query) for query in of_step_4_2] == [
        rows_of(database, query) for query in of_step_4_2
    ]


def test_the_log_of_the_job_says_nothing_about_how_good_the_lists_are(world, tmp_path):
    copy = copy_of(world["database"], tmp_path / "copy")
    lines = run_the_job(copy, run_again=True)
    shapes = [re.sub(A_NUMBER, "N", line) for line in lines]
    # Each line is there once, in this order: the lists are fixed before anything is written.
    assert len(shapes) == len(ALLOWED_LINES)
    for shape, allowed in zip(shapes, ALLOWED_LINES, strict=True):
        assert re.fullmatch(allowed, shape), shape
    assert lines[0].startswith(
        "The lists of the live weeks: the model learns from the buyers of 40 weeks, "
        "2019-09-25 to 2020-06-24, and then makes a list for every buyer of the 12 live "
        "weeks from 2020-07-01."
    )
    # The job knows two numbers that say something about the lists: how many candidates of
    # the weeks to learn from were bought, and how many it learned from. Neither is in the
    # log.
    facts = world["second"].facts()
    numbers = {
        int(number.replace(",", "")) for line in lines for number in re.findall(A_NUMBER, line)
    }
    assert facts["training_candidates"] in numbers and facts["lists"] in numbers
    assert facts["training_candidates_bought"] not in numbers
    assert facts["candidates_learned_from"] not in numbers
    # And it could not say how many products of a list were bought: it never read that.
    for word in ("hit", "found", "share", "better", "worse", "ahead", "%"):
        assert not [line for line in lines if word in line.lower()], word


def test_the_job_from_the_command_line(world, tmp_path, monkeypatch, capsys):
    copy = copy_of(world["database"], tmp_path / "copy")
    monkeypatch.setenv("RETAIL_TEST_BENCH", str(copy))
    assert live_lists.main(["--target", "test_bench"]) == 0
    assert capsys.readouterr().out == NOTHING_HAS_CHANGED + "\n"
    assert live_lists.main(["--target", "test_bench", "--run-again"]) == 0
    assert "The lists are fixed now." in capsys.readouterr().out

    # Without a products table worth the name the job stops and says why.
    with duckdb.connect(str(copy)) as connection:
        connection.execute("delete from marts.dim_articles")
    assert live_lists.main(["--target", "test_bench"]) == 1
    said = capsys.readouterr().out.splitlines()
    assert said[-1] == "Stopped: The products table is empty."
    assert len(said) == 2 and said[0].startswith("The lists of the live weeks: the model learns")


def test_the_job_stops_when_it_is_handed_a_purchase_it_must_not_read(world, tmp_path, monkeypatch):
    """A guard behind the query: a day from the last live week on stops the job."""
    copy = copy_of(world["database"], tmp_path / "copy")
    asked = rank_products.purchases_before

    def one_week_more(marts: str, day_not_read: date) -> str:
        return asked(marts, day_not_read + timedelta(weeks=1))

    monkeypatch.setattr(rank_products, "purchases_before", one_week_more)
    warehouse = TestBench(copy)
    try:
        with pytest.raises(JobError, match="from a day that the job must not read"):
            run(warehouse, say=lambda line: None, run_again=True)
    finally:
        warehouse.close()


# ----------------------------------------------------------------------------------------
# The first day of a week is a cut-off date
# ----------------------------------------------------------------------------------------


def up_to(lists: Lists, day: date) -> Lists:
    return {key: chosen for key, chosen in lists.items() if key[0] <= day}


def test_no_list_changes_when_what_is_bought_from_the_first_day_of_its_week_on_changes(
    world, tmp_path
):
    """Change every purchase from the first day of a live week on, and make the lists again.

    Every list of that week and of the weeks before it has to stay as it was. If a list had
    used a purchase from the first day of its week or later, it would now be another one.
    """
    database = world["database"]
    changed = with_other_purchases_from(
        database, tmp_path / "changed" / database.name, THE_LIVE_WEEK
    )
    # The job sees that the purchases it reads are not the same, and runs.
    assert len(run_the_job(changed)) == len(ALLOWED_LINES)
    before, after = lists_in(database), lists_in(changed)
    assert after.keys() == before.keys()
    assert up_to(after, THE_LIVE_WEEK) == up_to(before, THE_LIVE_WEEK)
    assert len(up_to(before, THE_LIVE_WEEK)) > 100
    # The model learned from the weeks before the live weeks: nothing there changed.
    learned = ("training_candidates", "training_candidates_bought", "candidates_learned_from")
    assert [the_run_in(changed)[name] for name in learned] == [
        the_run_in(database)[name] for name in learned
    ]

    # The other way round, so that the change is seen where it should be. A list of a later
    # live week may use what was bought in an earlier one, and it does: in the week after,
    # the one product that everybody bought in the changed week is the only best-seller.
    next_week = THE_LIVE_WEEK + timedelta(weeks=1)
    of_next_week = {key: chosen for key, chosen in after.items() if key[0] == next_week}
    assert len(of_next_week) > 10
    assert sum(1 for chosen in of_next_week.values() if NEVER_SOLD in chosen) > 10
    assert not any(NEVER_SOLD in chosen for chosen in before.values())


def test_the_job_reads_nothing_from_the_last_live_week_on(world, tmp_path):
    """Change what is bought in the last live week: the job does not even run."""
    database = world["database"]
    last = LIVE_WEEKS[-1]
    changed = with_other_purchases_from(database, tmp_path / "changed" / database.name, last)
    with duckdb.connect(str(changed), read_only=True) as connection:
        assert connection.execute(
            "select count(distinct article_id), count(*) > 100 from marts.fct_purchases "
            "where purchase_date >= ?",
            [last],
        ).fetchone() == (1, True)
    assert run_the_job(changed) == [NOTHING_HAS_CHANGED]
    assert len(run_the_job(changed, run_again=True)) == len(ALLOWED_LINES)
    assert lists_in(changed) == lists_in(database)
    again, first = the_run_in(changed), the_run_in(database)
    assert {**again, "run_on": first["run_on"]} == first


def test_a_job_that_looks_ahead_is_noticed(world, raw_rows, tmp_path, monkeypatch):
    """Make the job look a week ahead on purpose, and every guard has to notice.

    The faulty job gathers the candidates of a week from what is known seven days later: the
    purchases of the week itself count as purchases before it.
    """
    database, second = world["database"], world["second"]

    def a_week_later(purchases, products, cut_off, buyers):
        return gather_candidates(purchases, products, cut_off + 7, buyers)

    monkeypatch.setattr(rank_products, "gather_candidates", a_week_later)
    faulty = copy_of(database, tmp_path / "faulty")
    run_the_job(faulty, run_again=True)
    found = lists_in(faulty)

    # The second calculation in Python does not agree with the faulty lists.
    assert lists_in(database) == second.lists
    assert found != second.lists
    # A customer bought a product in the short live week that was last sold eleven weeks
    # before it. The faulty list of that week holds it.
    customer = raw_rows["added"]["bought a product whose partner is no best-seller" + LATER]
    assert LATE in found[THE_SHORT_LIVE_WEEK, customer]
    assert LATE not in second.lists[THE_SHORT_LIVE_WEEK, customer]

    # The test on made-up rows: when what is bought from the first day of a week on
    # changes, a list of that week changes with it.
    changed = with_other_purchases_from(
        faulty, tmp_path / "changed" / database.name, THE_SHORT_LIVE_WEEK
    )
    run_the_job(changed, run_again=True)
    assert up_to(lists_in(changed), THE_SHORT_LIVE_WEEK) != up_to(found, THE_SHORT_LIVE_WEEK)

    # The checks in dbt, which also run on the real data at every build. The product comes
    # from no source, and it was not on sale in the four weeks before the week.
    checks = "judged_lists_come_from_their_sources judged_lists_show_only_products_on_sale"
    statuses = run_dbt("test", faulty, tmp_path, select=checks)
    assert {check: statuses[check] for check in checks.split()} == dict.fromkeys(
        checks.split(), "fail"
    )
    # On the lists of the honest job both pass.
    for check in checks.split():
        assert world["statuses"][check] == "pass"


# ----------------------------------------------------------------------------------------
# The steps of SQL that are not stored
# ----------------------------------------------------------------------------------------


def test_the_names_and_the_weeks_are_the_ones_of_the_sql(world, bench):
    assert set(SAME_AS_STEP_4_2) | {"judged_lists_by_group", *THE_TWO_OF_THE_EXAMPLES} == set(
        THE_TEN_TABLES
    )
    # The three lists and the three sources keep the names and numbers of step 4.2.
    assert judged_lists.LISTS == ranked_lists.LISTS == (BEST_SELLERS, BUY_AGAIN, RANKED_LIST)
    assert judged_lists.SOURCES == ranked_lists.SOURCES
    assert bench.execute(
        "select list_order, list_name from reporting.judged_lists order by 1"
    ).fetchall() == list(enumerate(judged_lists.LISTS, start=1))
    assert bench.execute(
        "select distinct source_order, source_name from reporting.judged_lists_by_source order by 1"
    ).fetchall() == list(enumerate(judged_lists.SOURCES, start=1))
    assert bench.execute(
        "select distinct group_order, customer_group from reporting.judged_lists_by_group "
        "order by 1"
    ).fetchall() == list(enumerate(GROUPS, start=1))
    # The weeks of the lists in SQL are the live weeks of the plan in Python.
    weeks = rows_of(world["database"], finished_query(world["work"], "int_judged_list_weeks"))
    assert sorted(week for (week,) in weeks) == LIVE_WEEKS
    # The groups are those of the day before the live weeks began.
    assert bench.execute(
        "select distinct cut_off_date from marts.dim_customer_groups"
    ).fetchall() == [(LIVE_WEEKS[0],)]


def test_the_two_simple_lists_of_the_live_weeks_equal_the_second_calculation(world, raw_rows):
    """The best-sellers and "Buy again", made for the live weeks by the rules of step 4.1."""
    database, work = world["database"], world["work"]
    best_sellers, _ = simple_second_calculation(raw_rows["purchases"], LIVE_WEEKS)
    found = rows_of(
        database,
        "select week_start, place, article_id, pieces_in_the_week_before "
        "from marts.fct_judged_best_sellers order by 1, 2",
    )
    assert found == [
        (week, place, article, pieces)
        for week in LIVE_WEEKS
        for place, (article, pieces) in enumerate(best_sellers[week], start=1)
    ]
    assert {week for week, *_ in found} == set(LIVE_WEEKS)
    # No best-seller list of a live week stands in the table of step 4.1, and none of the
    # 40 weeks in this one.
    earlier = rows_of(database, "select distinct week_start from marts.fct_best_sellers")
    assert not {week for (week,) in earlier} & set(LIVE_WEEKS)
    # Python and SQL make the same best-seller list for every live week.
    for week in LIVE_WEEKS:
        assert [article for article, _ in best_sellers[week]] == world["second"].best_sellers[week]

    members = world["tried"].members
    lists = buy_again_lists(database, finished_query(work, "int_judged_buy_again_lists"))
    assert lists == {
        (member.week, member.customer): list(member.lists[BUY_AGAIN_LIST]) for member in members
    }
    buyers = rows_of(database, finished_query(work, "int_judged_list_buyers"))
    assert sorted(buyers) == sorted(
        (member.customer, member.week, len(member.bought)) for member in members
    )
    own = rows_of(database, finished_query(work, "int_judged_own_products"))
    assert sorted(
        (customer, week, place, article) for customer, week, article, _, _, place, _ in own
    ) == sorted(
        (member.customer, member.week, place, article)
        for member in members
        for place, article in enumerate(member.own_products, start=1)
    )
    assert len(own) > 1_000


def test_the_lists_as_the_sql_reads_them_equal_the_second_calculation(world):
    """The job writes a list as one row with twelve columns. The SQL turns it into places."""
    found = rows_of(world["database"], finished_query(world["work"], "int_judged_ranked_lists"))
    expected = [
        (week, customer, place, article)
        for (week, customer), chosen in world["second"].lists.items()
        for place, article in enumerate(chosen, start=1)
    ]
    assert sorted(found) == sorted(expected) and len(found) > 2_500


def test_the_hits_and_the_sources_equal_the_second_calculation(world):
    """Which products of a list were bought, and where each product of a ranked list comes from."""
    database, work = world["database"], world["work"]
    members = world["tried"].members
    places = rows_of(database, finished_query(work, "int_judged_list_places"))
    expected = sorted(
        (member.week, member.customer, place, article, source, article in member.bought)
        for member in members
        for place, (article, source) in enumerate(member.lists[RANKED], start=1)
    )
    assert sorted(places) == expected
    # Every source is on a list, and of every source a product was bought and one was not.
    assert {(source, bought) for _, _, _, _, source, bought in expected} == {
        (source, bought) for source in (1, 2, 3) for bought in (True, False)
    }
    ranked_hits = rows_of(database, finished_query(work, "int_judged_ranked_list_hits"))
    assert sorted(ranked_hits) == sorted(
        (member.week, member.customer, place, article)
        for member in members
        for place, article, _ in member.hits(RANKED)
    )
    # The hits of all three lists, counted in two ways in SQL and a third time here.
    all_hits = sorted(
        (member.week, member.customer, article, list_order, place)
        for member in members
        for list_order in THE_THREE_LISTS
        for place, article, _ in member.hits(list_order)
    )
    assert sorted(rows_of(database, finished_query(work, "int_judged_list_hits"))) == all_hits
    by_the_day = rows_of(database, finished_query(work, "int_judged_list_hits_by_the_day"))
    assert sorted(by_the_day) == all_hits
    assert {list_order for _, _, _, list_order, _ in all_hits} == set(THE_THREE_LISTS)


def test_what_each_list_did_for_each_buyer_equals_the_second_calculation(world):
    found = rows_of(world["database"], finished_query(world["work"], "int_judged_list_results"))
    expected = []
    for member in world["tried"].members:
        for list_order in THE_THREE_LISTS:
            hits = member.hits(list_order)
            parts = member.precision(list_order) * PRECISION_SCALE**2
            assert parts.denominator == 1, "27,720 times 27,720 makes every value a whole number"
            expected.append(
                (
                    member.customer,
                    member.week,
                    list_order,
                    len(member.bought),
                    len(hits),
                    int(parts),
                )
            )
    assert sorted(found) == sorted(expected)
    assert len({row[5] for row in expected}) > 20


# ----------------------------------------------------------------------------------------
# The ten result tables, worked out a second time
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("table", JUDGED_LISTS.tables, ids=lambda table: table.name)
def test_a_result_table_equals_the_second_calculation(world, bench, table):
    expected = world["judged"].table(table.name, 1)
    assert_same(built_table(bench, table.name, ", ".join(table.keys)), expected)


def test_the_result_tables_have_the_rows_their_files_promise(world):
    judged = world["judged"]
    lists, sources = len(judged_lists.LISTS), len(judged_lists.SOURCES)
    assert len(judged.table("judged_lists", 1)) == lists == 3
    assert len(judged.table("judged_lists_weekly", 1)) == len(LIVE_WEEKS) * lists == 36
    assert len(judged.table("judged_lists_by_own_products", 1)) == lists * (LIST_PLACES + 1) == 39
    by_group = judged.table("judged_lists_by_group", 1)
    assert len(by_group) == lists * len(GROUPS) == 24
    assert len(judged.table("judged_lists_by_place", 1)) == lists * LIST_PLACES == 36
    assert len(judged.table("judged_lists_by_source", 1)) == sources * LIST_PLACES == 36
    assert len(judged.table("judged_lists_inputs", 1)) == 22
    assert len(judged.table("judged_lists_model", 1)) == 1

    # Every group has buyers in the live weeks here, and the groups add up to all buyers.
    everybody = len(judged.tried.members)
    for list_order in THE_THREE_LISTS:
        of_the_list = [row for row in by_group if row["list_order"] == list_order]
        assert all(row["customer_weeks"] > 0 for row in of_the_list)
        assert sum(row["customer_weeks"] for row in of_the_list) == everybody
        assert sum(row["share_of_customer_weeks"] for row in of_the_list) == pytest.approx(1)
    # The same buyers stand behind all three lists of a group.
    for group_order in range(1, len(GROUPS) + 1):
        rows = [row for row in by_group if row["group_order"] == group_order]
        assert len({(row["customer_weeks"], row["bought_products"]) for row in rows}) == 1
    # A buyer whose first purchase lies in a live week has no product of their own in that
    # week: all three lists are the best-sellers, and they have the same hits. In a later
    # live week the same customer has one, though the group is still "No purchase yet".
    members = by(judged.tried.members, lambda member: member.customer)
    not_yet = [
        number
        for number, row in judged.groups.items()
        if row["customer_group"] == NO_PURCHASE_YET and number in members
    ]
    assert len(not_yet) > 2
    assert any(len(members[number]) > 1 for number in not_yet)
    for number in not_yet:
        first, *later = sorted(members[number], key=lambda member: member.week)
        assert not first.own_products
        assert len({len(first.hits(list_order)) for list_order in THE_THREE_LISTS}) == 1
        assert all(member.own_products for member in later)


def test_the_model_learned_from_more_weeks_than_the_one_of_step_4_2(world, bench):
    (row,) = built_table(bench, "judged_lists_model", "model")
    (earlier,) = built_table(bench, "ranked_lists_model", "model")
    assert row["training_weeks"] == 40 and earlier["training_weeks"] == 28
    assert row["first_training_week"] == earlier["first_training_week"] == date(2019, 9, 25)
    assert row["last_training_week"] == date(2020, 6, 24) == earlier["last_list_week"]
    assert (row["first_list_week"], row["last_list_week"]) == (LIVE_WEEKS[0], LIVE_WEEKS[-1])
    assert row["list_weeks"] == 12
    assert row["training_customer_weeks"] > earlier["training_customer_weeks"]
    assert row["customer_weeks_with_a_list"] == len(world["tried"].members)


# ----------------------------------------------------------------------------------------
# The example customers
# ----------------------------------------------------------------------------------------


def test_the_example_customers_are_the_ones_of_the_fixed_draw(world, raw_rows):
    judged = world["judged"]
    examples = the_examples(judged.tried, judged.groups)
    # One for each of the six groups: every one of them has buyers in the first live week.
    assert [example_order for example_order, _, _ in examples] == [1, 2, 3, 4, 5, 6]
    assert [group_order for _, group_order, _ in examples] == list(EXAMPLE_GROUP_ORDERS)
    found = rows_of(world["database"], finished_query(world["work"], "int_example_customers"))
    assert sorted(found) == [
        (example_order, group_order, member.customer, FIRST_LIVE_WEEK, len(member.bought))
        for example_order, group_order, member in examples
    ]
    # Each example had others of its group to be drawn from, and has the lowest code.
    buyers = [member for member in judged.tried.members if member.week == FIRST_LIVE_WEEK]
    for _, group_order, drawn in examples:
        others = [
            member.customer
            for member in buyers
            if judged.groups[member.customer]["group_order"] == group_order
        ]
        assert len(others) >= 2
        assert draw_code(drawn.customer) == min(draw_code(customer) for customer in others)
    # The code scatters: neighbours in number are no neighbours in the draw.
    codes = [draw_code(number) for number in range(1, 1_001)]
    assert len(set(codes)) == 1_000 and all(re.fullmatch("[0-9a-f]{32}", code) for code in codes)
    assert sorted(range(1_000), key=codes.__getitem__)[:5] != [0, 1, 2, 3, 4]
    assert draw_code(1) == hashlib.md5(b"example customer 1").hexdigest()
    # No group of "Back" or "No purchase yet" among them, though both have buyers that week.
    groups_of_the_buyers = {judged.groups[member.customer]["customer_group"] for member in buyers}
    assert {BACK, NO_PURCHASE_YET} <= groups_of_the_buyers
    assert {BACK, NO_PURCHASE_YET}.isdisjoint(EXAMPLE_GROUPS)


def test_the_tables_of_the_examples_show_a_label_and_never_the_customer(world, bench, raw_rows):
    judged = world["judged"]
    summary = built_table(bench, "customer_examples", "example_order")
    lists = built_table(bench, "customer_example_lists", "example_order, place")
    assert [row["example_label"] for row in summary] == list(EXAMPLE_LABELS)
    assert [row["customer_group"] for row in summary] == list(EXAMPLE_GROUPS)
    assert {row["week_start"] for row in summary} == {FIRST_LIVE_WEEK}
    # No column names the customer, and no value is the number of an example customer or of
    # a product.
    for rows in (summary, lists):
        assert not {name for name in rows[0] if name.endswith(("_key", "_id", "_code"))}
        assert "customer" not in rows[0] and "article" not in rows[0]
    products = {int(row[0]) for row in raw_rows["products"]}
    assert not {value for row in lists for value in row.values()} & products
    # A list has up to twelve places, from the first on, and each example has one.
    of_example = by(lists, lambda row: row["example_label"])
    assert list(of_example) == list(EXAMPLE_LABELS)
    for rows in of_example.values():
        assert [row["place"] for row in rows] == list(range(1, len(rows) + 1))
        assert 1 <= len(rows) <= LIST_PLACES
    # The summary and the list agree on the hits.
    for row in summary:
        bought = [place for place in of_example[row["example_label"]] if place["was_bought"]]
        assert len(bought) == row["ranked_list_hits"] <= row["products_bought_in_the_week"]
    # What the made-up customers of the groups did shows in their rows, whoever was drawn.
    expected = {row["example_label"]: row for row in expected_examples(judged.tried, judged.groups)}
    assert expected["Customer A"]["weeks_with_a_purchase_before"] >= 12
    assert expected["Customer F"]["weeks_with_a_purchase_before"] == 0
    assert expected["Customer F"]["products_bought_before"] == 0
    # A name is shown without the blanks at its ends, and a name that looks like a number
    # stays a name.
    names = {row["product_name"] for row in lists}
    assert ITS_NAME.strip() == "1984" and "1984" in names
    assert all(name == name.strip() and name for name in names)
    assert {row["colour"] for row in lists if row["product_name"] == "1984"} == {"Made-up colour"}
    # Every source is on the lists of the examples, and a product was bought and one not.
    assert {row["source_name"] for row in lists} <= set(judged_lists.SOURCES)
    assert {row["was_bought"] for row in lists} == {True, False}


def test_the_draw_of_the_examples_looks_at_nothing_they_bought(world, tmp_path):
    """Change what everybody buys in the first live week: the same customers are drawn."""
    database = world["database"]
    changed = with_other_purchases_from(
        database, tmp_path / "changed" / database.name, FIRST_LIVE_WEEK
    )
    names = " ".join(THE_TWO_OF_THE_EXAMPLES)
    statuses = run_dbt("build", changed, tmp_path, select=names)
    assert [statuses[name] for name in THE_TWO_OF_THE_EXAMPLES] == ["success", "success"]
    drawn = "select example_order, group_order, customer_key from ({}) order by 1"
    before = rows_of(database, drawn.format(finished_query(world["work"], "int_example_customers")))
    after = rows_of(changed, drawn.format(finished_query(tmp_path, "int_example_customers")))
    assert after == before and len(before) == 6
    # The lists are the same too: they were made from what was known before the week.
    shown = (
        "select example_order, place, product_name, source_order "
        "from reporting.customer_example_lists order by 1, 2"
    )
    assert rows_of(changed, shown) == rows_of(database, shown)
    # Only what the week brought is another: nobody bought a product of their list now.
    assert rows_of(changed, "select distinct was_bought from reporting.customer_example_lists") == [
        (False,)
    ]
    assert rows_of(
        changed,
        "select distinct best_seller_hits, buy_again_hits, ranked_list_hits "
        "from reporting.customer_examples",
    ) == [(0, 0, 0)]
    assert rows_of(
        database, "select count(*) from reporting.customer_example_lists where was_bought"
    ) != [(0,)]


def test_the_tables_of_the_examples_pass_the_rules_only_as_what_they_are(bench):
    """The two tables may be printed because they say that they show examples."""
    for table in JUDGED_LISTS.tables:
        answer = bench.execute(
            f"select * from reporting.{table.name} order by {', '.join(table.keys)}"
        )
        names = [column[0] for column in answer.description]
        rows = answer.fetchall()
        if table.name not in THE_TWO_OF_THE_EXAMPLES:
            assert not table.shows_examples and not table.names_products
            continue
        assert table.shows_examples
        check_table(table, names, rows, SMALLEST_GROUP)
        # What is printed comes back as it was, also a name that looks like a number.
        assert from_csv(as_csv(names, rows), table.names_products) == (names, rows)
    lists = JUDGED_LISTS.tables[-1]
    assert lists.name == "customer_example_lists"
    assert lists.names_products == ("product_name", "product_type", "colour")
    answer = bench.execute("select * from reporting.customer_example_lists order by 1, 3")
    names = [column[0] for column in answer.description]
    rows = answer.fetchall()
    # Read without that word, the name "1984" would come back as a number.
    place = names.index("product_name")
    assert "1984" in {row[place] for row in rows}
    assert 1984 in {row[place] for row in from_csv(as_csv(names, rows))[1]}
    # As a table of totals it would be refused: it names products.
    as_totals = RANKED_LISTS.tables[0]
    with pytest.raises(AnswersError, match="would name a single customer or product"):
        check_table(as_totals, names, rows, SMALLEST_GROUP)


# ----------------------------------------------------------------------------------------
# The rule on small groups
# ----------------------------------------------------------------------------------------

# One that no count of this made-up world reaches.
NO_COUNT_IS_THAT_LARGE = 1_000
# The tables of all three steps of stage 4 that leave small groups empty. Checks compare
# the tables of one step with those of another, so all of them are built with the same rule.
THE_TABLES_OF_STAGE_4 = [
    *(table.name for table in SIMPLE_LISTS.tables),
    *(table.name for table in RANKED_LISTS.tables),
    *THE_TEN_TABLES,
]


@pytest.mark.parametrize("smallest_group", [SMALLEST_GROUP, NO_COUNT_IS_THAT_LARGE])
def test_the_ten_tables_equal_the_second_calculation_with_small_groups_left_empty(
    world, tmp_path, smallest_group
):
    """Build the result tables once more, with the rule on small groups switched on."""
    copy = copy_of(world["database"], tmp_path / "rule")
    statuses = run_dbt(
        "build", copy, tmp_path, smallest_group, select=" ".join(THE_TABLES_OF_STAGE_4)
    )
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for name in THE_TABLES_OF_STAGE_4:
        assert statuses[name] == "success"
    for check in (
        "judged_lists_weekly_adds_up",
        "judged_lists_tables_fit_together",
        "judged_lists_by_place_fit_the_hits",
        "judged_lists_by_source_fit_the_lists",
        "judged_lists_by_group_adds_up",
        "customer_examples_follow_their_rule",
    ):
        assert statuses[check] == "pass"

    judged = world["judged"]
    with duckdb.connect(str(copy), read_only=True) as connection:
        for table in JUDGED_LISTS.tables:
            expected = judged.table(table.name, smallest_group)
            assert_same(built_table(connection, table.name, ", ".join(table.keys)), expected)
            answer = connection.execute(f"select * from reporting.{table.name}")
            columns = [column[0] for column in answer.description]
            rows = answer.fetchall()
            if table.name == "judged_lists_model" and smallest_group == NO_COUNT_IS_THAT_LARGE:
                # This table applies no rule: on the real data its counts are in the
                # hundreds of thousands. The rules for a public log stand behind it all the
                # same, and they would not let a count below the smallest group through.
                with pytest.raises(AnswersError, match="counts fewer than 1000 customers"):
                    check_table(table, columns, rows, smallest_group)
            else:
                check_table(table, columns, rows, smallest_group)

    both_sides = set()
    for table in JUDGED_LISTS.tables:
        rows = judged.table(table.name, smallest_group)
        without_the_rule = judged.table(table.name, 1)
        if table.name in WITHOUT_THE_RULE:
            assert rows == without_the_rule
            continue
        counts = [
            (row[column], plain[column])
            for row, plain in zip(rows, without_the_rule, strict=True)
            for column in row
            if "customer" in column and isinstance(plain[column], int)
        ]
        # A count between 1 and the smallest group is always left empty. A count of nobody
        # is shown, unless it rests on a count that is left empty itself.
        for shown, counted in counts:
            assert shown in (None, counted)
            if 0 < counted < smallest_group:
                assert shown is None, table.name
        left_empty = any(shown is None for shown, _ in counts)
        is_shown = any(shown is not None and shown >= smallest_group for shown, _ in counts)
        if smallest_group == NO_COUNT_IS_THAT_LARGE:
            assert left_empty and not is_shown, table.name
        elif table.name == "judged_lists":
            assert is_shown and not left_empty
        elif left_empty and is_shown:
            both_sides.add(table.name)
    if smallest_group == SMALLEST_GROUP:
        # With ten, these tables have counts on both sides of the rule in this world.
        assert both_sides == {
            "judged_lists_weekly",
            "judged_lists_by_own_products",
            "judged_lists_by_group",
            "judged_lists_by_place",
            "judged_lists_by_source",
        }
    else:
        # What rests on a count that is left empty is left empty too.
        for row in judged.table("judged_lists", smallest_group):
            kept = {"list_order", "list_name", "weeks", "is_the_list_to_beat"}
            if not row["is_the_list_to_beat"]:
                kept.add("weeks_ahead_of_the_list_to_beat")
            assert {name for name, value in row.items() if value is not None} == kept
        for row in judged.table("judged_lists_by_group", smallest_group):
            assert {name for name, value in row.items() if value is not None} == {
                "list_order",
                "list_name",
                "group_order",
                "customer_group",
            }


# ----------------------------------------------------------------------------------------
# The same on the world that all test files share. It was built with the rule on small
# groups switched on, as for the real tables.
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def shared(built_world):
    database, statuses, purchases, _ = built_world
    customers, products, _, _ = made_up_world()
    rows = [Purchase(row) for row in purchases]
    ((run_on,),) = rows_of(database, f"select run_on from ml.{RUN}")
    judged = Judged(rows, products, run_on, range(1, len(customers) + 1))
    return {"database": database, "statuses": statuses, "judged": judged}


@pytest.fixture
def shared_bench(shared):
    with duckdb.connect(str(shared["database"]), read_only=True) as connection:
        yield connection


def test_the_fifteen_checks_pass_on_the_shared_world(shared):
    for check in THE_FIFTEEN_CHECKS:
        assert shared["statuses"][check] == "pass"
    for table in THE_TEN_TABLES:
        assert shared["statuses"][table] == "success"


def test_the_job_equals_the_second_calculation_on_the_shared_world(shared):
    second = shared["judged"].second
    assert lists_in(shared["database"]) == second.lists
    written = the_run_in(shared["database"])
    for name, value in second.facts().items():
        assert written[name] == value, name
    assert len(second.lists) > 200


def test_the_ten_tables_equal_the_second_calculation_on_the_shared_world(shared, shared_bench):
    judged = shared["judged"]
    for table in JUDGED_LISTS.tables:
        expected = judged.table(table.name, SMALLEST_GROUP)
        assert_same(built_table(shared_bench, table.name, ", ".join(table.keys)), expected)
    # In this world not every group of the examples has a buyer in the first live week, so
    # there are fewer than six examples. Each keeps the label of its group.
    examples = judged.table("customer_examples", SMALLEST_GROUP)
    assert 1 <= len(examples) <= MAX_EXAMPLES
    for row in examples:
        assert row["example_label"] == EXAMPLE_LABELS[row["example_order"] - 1]
        assert row["customer_group"] == EXAMPLE_GROUPS[row["example_order"] - 1]


def test_the_ten_tables_may_be_printed_as_they_are(shared_bench):
    """The rules for a public log pass all ten tables of the shared world."""
    for table in JUDGED_LISTS.tables:
        answer = shared_bench.execute(f"select * from reporting.{table.name}")
        names = [column[0] for column in answer.description]
        check_table(table, names, answer.fetchall(), SMALLEST_GROUP)


# ----------------------------------------------------------------------------------------
# The check of the step: does the ranked list hold up on the live weeks?
# ----------------------------------------------------------------------------------------


def made_up_tables(
    to_beat_found: int | None,
    ranked_found: int | None,
    weeks_ranked_ahead: int | None,
    to_beat: tuple[str, ...] = (BUY_AGAIN,),
    lists: tuple[str, ...] = judged_lists.LISTS,
    other_found: int | None = 400,
) -> dict[str, list[dict]]:
    """A table judged_lists that holds only what the check reads. The counts are made up."""
    rows = []
    for list_order, name in enumerate(lists, start=1):
        if name == RANKED_LIST:
            found, ahead = ranked_found, weeks_ranked_ahead
        elif name in to_beat:
            found, ahead = to_beat_found, None
        else:
            found, ahead = other_found, 0
        rows.append(
            {
                "list_order": list_order,
                "list_name": name,
                "weeks": len(LIVE_WEEKS),
                "customer_weeks_with_a_hit": found,
                "is_the_list_to_beat": name in to_beat,
                "weeks_ahead_of_the_list_to_beat": ahead,
            }
        )
    return {"judged_lists": rows}


def test_the_check_holds_when_both_parts_hold():
    found = the_check(made_up_tables(1_000, 1_500, WEEKS_TO_WIN))
    assert found.holds and found.more_over_all_weeks and found.ahead_in_enough_weeks
    assert found == JudgedCheck(
        weeks=len(LIVE_WEEKS),
        list_to_beat=BUY_AGAIN,
        to_beat_found=1_000,
        ranked_found=1_500,
        weeks_ranked_ahead=WEEKS_TO_WIN,
    )
    assert found.verdict == HOLDS_UP == "The ranked list holds up on the live weeks"
    assert found.to_beat_in_a_sentence == "Buy again"
    # One buyer more is more, and all 12 weeks are enough weeks.
    assert the_check(made_up_tables(1_000, 1_001, len(LIVE_WEEKS))).holds
    # The list to beat is the one that step 4.1 named, whichever it is.
    found = the_check(made_up_tables(1_000, 1_500, WEEKS_TO_WIN, to_beat=(BEST_SELLERS,)))
    assert found.holds and found.list_to_beat == BEST_SELLERS
    assert found.to_beat_in_a_sentence == "the best-sellers"


@pytest.mark.parametrize(
    ("to_beat_found", "ranked_found", "weeks_ahead", "over_all_weeks", "enough_weeks"),
    [
        # More buyers over all weeks together, but ahead in one week too few.
        (1_000, 1_500, WEEKS_TO_WIN - 1, True, False),
        # Ahead in enough weeks, but level over all weeks together: "more" means more.
        (1_000, 1_000, WEEKS_TO_WIN, False, True),
        # Ahead in enough weeks, and fewer buyers over all weeks together.
        (1_000, 999, WEEKS_TO_WIN, False, True),
        # Neither.
        (1_000, 400, 0, False, False),
        # A count that the table does not show cannot be more than another.
        (None, 1_500, len(LIVE_WEEKS), False, True),
        (1_000, None, len(LIVE_WEEKS), False, True),
    ],
)
def test_the_check_does_not_hold_when_a_part_does_not_hold(
    to_beat_found, ranked_found, weeks_ahead, over_all_weeks, enough_weeks
):
    found = the_check(made_up_tables(to_beat_found, ranked_found, weeks_ahead))
    assert not found.holds
    assert found.more_over_all_weeks == over_all_weeks
    assert found.ahead_in_enough_weeks == enough_weeks
    assert found.verdict == DOES_NOT_HOLD_UP
    assert found.verdict == "The ranked list does not hold up on the live weeks"


def test_the_check_wants_ten_of_the_twelve_weeks():
    for weeks_ahead in range(len(LIVE_WEEKS) + 1):
        found = the_check(made_up_tables(1_000, 1_500, weeks_ahead))
        assert found.holds == (weeks_ahead >= 10)


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        # No list to beat, two of them, or the ranked list itself.
        ({"to_beat": ()}, "Exactly one of the two simple lists"),
        ({"to_beat": (BEST_SELLERS, BUY_AGAIN)}, "Exactly one of the two simple lists"),
        ({"to_beat": (RANKED_LIST,)}, "Exactly one of the two simple lists"),
        # A list is missing, or the table has a list that the step does not know.
        ({"lists": (BEST_SELLERS, BUY_AGAIN)}, "exactly the three lists"),
        ({"lists": (*judged_lists.LISTS, "Another list")}, "exactly the three lists"),
        # The table does not say in how many weeks the ranked list was ahead.
        ({"weeks_ranked_ahead": None}, "in how many weeks the ranked list was ahead"),
    ],
)
def test_the_check_refuses_a_table_it_cannot_read(change, problem):
    settings = {"to_beat_found": 1_000, "ranked_found": 1_500, "weeks_ranked_ahead": 12}
    with pytest.raises(ValueError, match=problem):
        the_check(made_up_tables(**{**settings, **change}))


def test_the_second_question_is_answered_either_way():
    """Does "Buy again" find more buyers than the best-sellers on the live weeks too?"""
    # "Buy again" is the list to beat here, with 1,000 buyers, and the best-sellers have 400.
    tables = made_up_tables(1_000, 1_500, 12)
    assert the_simple_lists(tables) == BUY_AGAIN_STILL_AHEAD
    assert BUY_AGAIN_STILL_AHEAD.startswith("Buy again finds more buyers than the best-sellers")
    # Fewer, or equally many: then it is not ahead, and the sentence says so.
    for best_sellers_found in (1_000, 1_001, 5_000):
        tables = made_up_tables(1_000, 1_500, 12, other_found=best_sellers_found)
        assert the_simple_lists(tables) == BUY_AGAIN_NOT_AHEAD
    assert BUY_AGAIN_NOT_AHEAD.startswith("Buy again does not find more buyers")
    # A count that is not shown gives no sentence at all.
    assert the_simple_lists(made_up_tables(1_000, 1_500, 12, other_found=None)) is None
    assert the_simple_lists(made_up_tables(None, 1_500, 12)) is None
    # The second question is no part of the check: the check holds or not without it.
    for best_sellers_found in (400, 5_000, None):
        tables = made_up_tables(1_000, 1_500, 12, other_found=best_sellers_found)
        assert the_check(tables).holds


def test_the_check_reads_the_table_of_the_made_up_world(world, bench):
    """On the made-up world the check gives the answer that its counts give, whatever it is."""
    found = the_check({"judged_lists": built_table(bench, "judged_lists", "list_order")})
    weekly = built_table(bench, "judged_lists_weekly", "week_start, list_order")
    hits = {(row["week_start"], row["list_name"]): row["customers_with_a_hit"] for row in weekly}
    ahead = sum(1 for week in LIVE_WEEKS if hits[week, RANKED_LIST] > hits[week, BUY_AGAIN])
    assert found.weeks == len(LIVE_WEEKS)
    assert found.list_to_beat == BUY_AGAIN
    assert found.weeks_ranked_ahead == ahead
    assert found.to_beat_found == sum(hits[week, BUY_AGAIN] for week in LIVE_WEEKS)
    assert found.ranked_found == sum(hits[week, RANKED_LIST] for week in LIVE_WEEKS)
    assert found.holds == (found.more_over_all_weeks and found.ahead_in_enough_weeks)
    # The second calculation in Python gives the same answer.
    overall = {row["list_name"]: row for row in world["judged"].table("judged_lists", 1)}
    assert found.to_beat_found == overall[BUY_AGAIN]["customer_weeks_with_a_hit"]
    assert found.ranked_found == overall[RANKED_LIST]["customer_weeks_with_a_hit"]
    assert found.weeks_ranked_ahead == overall[RANKED_LIST]["weeks_ahead_of_the_list_to_beat"]
    # The list to beat is the one that step 4.1 named from its 40 weeks, in SQL and here.
    assert world["tried"].to_beat == BUY_AGAIN_LIST
    assert bench.execute(
        "select list_name from reporting.simple_lists where is_the_list_to_beat"
    ).fetchall() == [(BUY_AGAIN,)]
