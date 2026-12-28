"""The page of the judgement is written by code, whatever the tables say.

The page of step 4.3 (docs/judged_lists.md) says how often a customer bought a product that
stood on their list in the 12 live weeks, for three lists: the best-seller list, the list
"Buy again" and the ranked list. It says whether the ranked list holds up there, by a check
that was written down before any list was made for a live week. And it shows a few example
customers under neutral labels, with the products of their ranked list by name. Nobody knew
the answer before the tables had been built from the full data. So the code that writes the
page has a sentence for either outcome, and these tests try each of them. They were written
before any result was printed.

Two kinds of made-up tables are used here.

The first are the result tables of the made-up world (tests/conftest.py): a few hundred
made-up customers who buy by chance. That world has five products, so a list has five
places there, every list finds every buyer, and many rows of its tables count nobody. The
page has to cope with that.

The second is the small world of tests/test_ranked_page.py: kinds of buyers, and how many
of each kind buy in a week. Here it gets twelve more weeks, the live weeks, a model that
has learned from all 40 weeks before them, a customer group for every kind of buyer, and
six example customers with made-up products. Every count in it is nobody or at least ten
customers, as it is likely to be in the real data, so every sentence of the page can be
written. Some tests change the buyers of a week, to bring about an outcome, or change a
number in a copy of the tables, to see that the page then refuses to be written.

Every number and every name that is written out in this file is made up or changed on
purpose. None is a result, and none is kept.

That is true of everything up to the last part of the file. The last part was added after
the result was known, and its heading says so. It reads the saved tables and the pages in
the repository, and where it writes out a figure, that figure is a result that a page typed
by hand repeats.
"""

from __future__ import annotations

import copy
import re
import shutil
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest
import test_ranked_page
import yaml
from local_bench import DBT_PROJECT
from test_ranked_page import (
    AGAIN,
    BEST,
    BUY_AGAIN_AHEAD,
    DEEP,
    EARLIER,
    GAINS,
    KINDS,
    NO_CHANNEL_1,
    ORDINARY,
    OTHER,
    PARTNER,
    PNG_START,
    SPLITS,
    WORLD,
    Week,
    found_by,
    in_one_line,
    may_be_shown,
    part,
    part_of,
    read_outs,
    tables_of,
    together,
    weeks_of_the_small_world,
    width_and_height,
)

from retail.recommend import pipeline, plan
from retail.replay import live_lists
from retail.reports import (
    charts,
    findings,
    groups_charts,
    judged_charts,
    judged_page,
    lists_charts,
    markdown_charts,
    model_charts,
    moves_charts,
    ranked_charts,
    ranked_lists,
    ranked_page,
    replay_charts,
    simple_lists,
    target_charts,
)
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    CUSTOMER_GROUPS,
    JUDGED_LISTS,
    RANKED_LISTS,
    REPLAY,
    SIMPLE_LISTS,
    SMALLEST_GROUP,
    AnswersError,
    as_csv,
    check_table,
    from_csv,
    in_order,
)
from retail.reports.collect_answers import SOURCE_FILE, saved_answers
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
from retail.reports.findings import FindingsError
from retail.reports.groups_charts import NOT_SHOWN
from retail.reports.groups_page import WHY_NOT_SHOWN as WHY_A_FIGURE_IS_NOT_SHOWN
from retail.reports.judged_charts import (
    FIRST_WEEK,
    LAST_DAY,
    LAST_DAY_OF_THE_MODEL,
    THE_WEEKS,
    WEEKS_OF_THE_MODEL,
)
from retail.reports.judged_lists import (
    BUY_AGAIN_NOT_AHEAD,
    BUY_AGAIN_STILL_AHEAD,
    DOES_NOT_HOLD_UP,
    EXAMPLE_GROUPS,
    EXAMPLE_LABELS,
    HOLDS_UP,
    LIVE_WEEKS,
    RULES,
    WEEKS_TO_WIN,
    the_check,
    the_simple_lists,
)
from retail.reports.ranked_lists import (
    BOUGHT_BEFORE,
    BOUGHT_TOGETHER,
    FROM_THE_BEST_SELLERS,
    LISTS,
    RANKED_LIST,
    SOURCES,
)
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN, LIST_PLACES

ROOT = Path(__file__).parents[1]
# A run on GitHub has a number. The made-up tables come from no run.
NO_RUN = "1"
SETTINGS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]
# The sets of saved tables that the page reads.
TABLE_SETS = (BUSINESS_QUESTIONS, REPLAY, CUSTOMER_GROUPS, SIMPLE_LISTS, RANKED_LISTS, JUDGED_LISTS)

HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## How the judgement was made",
    "## What the three lists found",
    '## The check: does the ranked list still find more buyers than "Buy again"?',
    "## The live weeks next to the first look",
    "## Where the products of the ranked list come from",
    "## What the model leans on",
    "## For whom the lists work",
    "## The lists by customer group",
    "## Which places of a list are right",
    "## The measure of the competition",
    "## What the model had learned from",
    "## The example customers",
    "## What the judgement cannot say",
    "## What the owner of the project can change",
    "## What comes next",
    "## How this page is made",
]

# ----------------------------------------------------------------------------------------
# The made-up world of the other tests
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def made_up(built_world) -> dict:
    """The result tables of the made-up world, read as the saved tables are read."""
    tables = {}
    with duckdb.connect(str(built_world[0]), read_only=True) as connection:
        for table_set in TABLE_SETS:
            for table in table_set.tables:
                answer = connection.execute(f"select * from reporting.{table.name}")
                names = [column[0] for column in answer.description]
                # In the order of its key, written as text and read back, as a saved table is.
                names, rows = from_csv(
                    as_csv(names, in_order(table, names, answer.fetchall())), table.names_products
                )
                tables[table.name] = [dict(zip(names, row, strict=True)) for row in rows]
    return tables


def page_of(tables: dict) -> str:
    return in_one_line(judged_page.render(tables, NO_RUN))


def table_rows(tables: dict) -> list[str]:
    """The rows of the tables of the page, each as it is written: on one line."""
    page = judged_page.render(tables, NO_RUN)
    return [line for line in page.splitlines() if line.startswith("|")]


# ----------------------------------------------------------------------------------------
# The small world, with twelve live weeks
# ----------------------------------------------------------------------------------------

# An ordinary live week of the small world. It has fewer buyers of whom nothing is known
# than an ordinary week of the first look, and more buyers who bought a product that others
# bought together with theirs. So the three lists find other shares of the buyers than in
# the first look, and the ranked list is further ahead of "Buy again".
LIVE_ORDINARY: Week = {**ORDINARY, (0, OTHER): 45, (6, PARTNER): 24}
# A live week with more buyers of whom nothing is known and who bought something else.
LIVE_QUIET: Week = {**LIVE_ORDINARY, (0, OTHER): 180}
# A live week in which many more buyers bought a product that others bought together with
# theirs.
LIVE_STRONG: Week = {**LIVE_ORDINARY, (3, PARTNER): 110}
# The buyers of the 12 live weeks of the small world. The ranked list finds more buyers
# than "Buy again" in every one of them. The quiet week and the strong week are other weeks
# than in the first look.
QUIET_WEEK, STRONG_WEEK = 2, 7
LIVE: list[Week] = [
    LIVE_QUIET if number == QUIET_WEEK else LIVE_STRONG if number == STRONG_WEEK else LIVE_ORDINARY
    for number in range(LIVE_WEEKS)
]
# A live week in which "Buy again" finds more buyers than the ranked list, one in which the
# two find equally many, and one in which the best-seller list finds more than "Buy again".
LIVE_BUY_AGAIN_AHEAD: Week = {**LIVE_ORDINARY, (LIST_PLACES, DEEP): 300}
LIVE_LEVEL: Week = {**LIVE_ORDINARY, (LIST_PLACES, DEEP): 146}
LIVE_BEST_SELLERS_AHEAD: Week = {**LIVE_ORDINARY, (LIST_PLACES, BEST): 400}
# What the model of the live weeks gained from each of its 22 inputs: other figures than
# the model of the first look, with the same input on top.
LIVE_GAINS = tuple(gain + 50 * (number % 3) for number, gain in enumerate(GAINS))
LIVE_SPLITS = tuple(gain // 25 + 4 for gain in LIVE_GAINS)

# The customer group of each kind of buyer on the first day of the first live week. A kind
# with more products of its own is in a group that buys more often.
GROUP_BY_OWN_PRODUCTS = {
    1: NEW,
    2: BACK,
    3: SLIPPING_AWAY,
    4: OCCASIONAL,
    5: OCCASIONAL,
    6: OCCASIONAL,
    7: REGULAR,
    8: REGULAR,
    9: REGULAR,
    10: FREQUENT,
    11: FREQUENT,
    12: FREQUENT,
}


def members_of(group: str, everybody: Week) -> Week:
    """The buyers of one customer group, by their kind.

    A kind with products of its own is in one group. The buyers without a product of their
    own had bought nothing in the year before, so they are "Gone" or in "No purchase yet".
    Of those who bought a best-seller, one in three is "Gone". Of those who bought
    something else, two in three are. So the two groups hold both kinds, and the lists find
    another share of the buyers in each.
    """
    members = {}
    for kind, count in everybody.items():
        own, what = kind
        if own:
            mine = count if GROUP_BY_OWN_PRODUCTS[own] == group else 0
        else:
            gone = count // 3 if what == BEST else count - count // 3
            mine = gone if group == GONE else count - gone if group == NO_PURCHASE_YET else 0
        if mine:
            members[kind] = mine
    return members


def live_world_with(changed: dict[int, Week]) -> list[Week]:
    """The live weeks of the small world with other buyers in some weeks, by their number."""
    return [dict(changed.get(number, week)) for number, week in enumerate(LIVE)]


# The six example customers of the small world: the kind of buyer that each one is, in how
# many of the 52 weeks before they bought, and how many different products.
EXAMPLES = {
    FREQUENT: ((12, AGAIN), 20, 31),
    REGULAR: ((8, PARTNER), 6, 8),
    OCCASIONAL: ((5, BEST), 2, 5),
    NEW: ((1, OTHER), 1, 1),
    SLIPPING_AWAY: ((3, OTHER), 1, 3),
    GONE: ((0, BEST), 0, 0),
}
# Names of made-up products. One looks like a number, one has marks that Markdown reads,
# and one has a bar, which would end the cell of a table.
A_NAME_LIKE_A_NUMBER = "1984"
A_NAME_WITH_MARKS = "Made-up *top* [new]_2"
A_NAME_WITH_A_BAR = "Made-up skirt | long"
PRODUCT_TYPES = ("Made-up trousers", "Made-up dress", "Made-up sweater")
COLOURS = ("Made-up black", "Made-up white")


def name_of_a_product(example: int, place: int) -> str:
    if (example, place) == (1, 2):
        return A_NAME_LIKE_A_NUMBER
    if (example, place) == (2, 1):
        return A_NAME_WITH_MARKS
    if (example, place) == (3, 3):
        return A_NAME_WITH_A_BAR
    return f"Made-up product {example}-{place}"


def examples_of_the_small_world(groups: tuple[str, ...] = EXAMPLE_GROUPS) -> tuple[list, list]:
    """The two tables of the example customers, for the groups that have a buyer."""
    customers, their_lists = [], []
    for order, group in enumerate(EXAMPLE_GROUPS, start=1):
        if group not in groups:
            continue
        kind, weeks_before, products_before = EXAMPLES[group]
        buyer = KINDS[kind]
        customers.append(
            {
                "example_order": order,
                "example_label": EXAMPLE_LABELS[order - 1],
                "group_order": GROUPS.index(group) + 1,
                "customer_group": group,
                "week_start": FIRST_WEEK,
                "weeks_with_a_purchase_before": weeks_before,
                "products_bought_before": products_before,
                "products_bought_in_the_week": buyer.bought,
                "best_seller_hits": len(buyer.best),
                "buy_again_hits": len(buyer.again),
                "ranked_list_hits": len(buyer.ranked),
            }
        )
        for place, source in enumerate(buyer.sources, start=1):
            their_lists.append(
                {
                    "example_order": order,
                    "example_label": EXAMPLE_LABELS[order - 1],
                    "place": place,
                    "product_name": name_of_a_product(order, place),
                    "product_type": PRODUCT_TYPES[place % len(PRODUCT_TYPES)],
                    "colour": COLOURS[place % len(COLOURS)],
                    "source_order": SOURCES.index(source) + 1,
                    "source_name": source,
                    "was_bought": place in buyer.ranked,
                }
            )
    return customers, their_lists


def by_group_of(world: list[Week]) -> list[dict]:
    """The table by customer group that dbt would build for the live weeks of a world."""
    everybody = together(world)
    all_buyers = sum(everybody.values())
    rows = []
    for list_order, name in enumerate(LISTS, start=1):
        for group_order, group in enumerate(GROUPS, start=1):
            figures = read_outs(
                found_by(members_of(group, everybody), name),
                "customer_weeks",
                "customer_weeks_with_a_hit",
                "share_of_customer_weeks_with_a_hit",
            )
            buyers = figures.pop("customer_weeks")
            rows.append(
                {
                    "list_order": list_order,
                    "list_name": name,
                    "group_order": group_order,
                    "customer_group": group,
                    "customer_weeks": buyers,
                    "share_of_customer_weeks": (
                        None if buyers is None else part(buyers, all_buyers)
                    ),
                    **figures,
                }
            )
    return rows


def groups_of_step_2b_1(world: list[Week]) -> list[dict]:
    """What the page reads of the table of step 2B.1: who bought in the live weeks.

    A customer of the small world who buys in the live weeks buys in two of them, so a
    group has half as many such customers as buyers, rounded up.
    """
    everybody = together(world)
    rows = []
    for group_order, group in enumerate(GROUPS, start=1):
        buyers = sum(members_of(group, everybody).values())
        customers = (buyers + 1) // 2
        rows.append(
            {
                "group_order": group_order,
                "customer_group": group,
                "customers_who_bought_afterwards": customers if may_be_shown(customers) else None,
            }
        )
    return rows


def replay_of_the_small_world(world: list[Week]) -> list[dict]:
    """What the page reads of the weekly table of the replay: the buyers of each live week."""
    rows = []
    for start, members in zip(THE_WEEKS, world, strict=True):
        with_a_score = sum(count for kind, count in members.items() if KINDS[kind].own)
        without_one = sum(count for kind, count in members.items() if not KINDS[kind].own)
        rows.append(
            {
                "week_start": start,
                "last_day": start + timedelta(days=6),
                "buying_customers": with_a_score + without_one,
                "scored_customers_who_bought": with_a_score,
                "buying_customers_not_scored": without_one,
            }
        )
    return rows


def judged_tables_of(
    live: list[Week],
    first_look: list[Week] = WORLD,
    without_channel_1: tuple[date, ...] = NO_CHANNEL_1,
    to_beat: str = BUY_AGAIN,
    gains: tuple[int, ...] = LIVE_GAINS,
    splits: tuple[int, ...] = LIVE_SPLITS,
    example_groups: tuple[str, ...] = EXAMPLE_GROUPS,
) -> dict:
    """The tables that dbt would build for the small world and its live weeks."""
    assert len(live) == LIVE_WEEKS
    # The first look of step 4.2, with everything that its page reads of the steps before.
    tables = tables_of(first_look, EARLIER, without_channel_1, to_beat)
    # The live weeks, worked out as the weeks of step 4.2 are, and then moved in time.
    now = tables_of(live, EARLIER, without_channel_1, to_beat, gains, splits)
    moved = THE_WEEKS[0] - min(row["week_start"] for row in now["ranked_lists_weekly"])
    for row in now["ranked_lists_weekly"]:
        row["week_start"] += moved
        row["last_day"] += moved
    # The model of the live weeks learned from all weeks before them: the 28 weeks that the
    # first model learned from, and the 12 weeks of the first look.
    learned_from = together([*EARLIER, *first_look])
    candidates = sum(count * KINDS[kind].candidates for kind, count in learned_from.items())
    bought = sum(count * KINDS[kind].candidates_bought for kind, count in learned_from.items())
    now["ranked_lists_model"][0].update(
        {
            "first_training_week": WEEKS_OF_THE_MODEL[0],
            "last_training_week": WEEKS_OF_THE_MODEL[-1],
            "training_weeks": len(WEEKS_OF_THE_MODEL),
            "training_customer_weeks": sum(learned_from.values()),
            "training_candidates": candidates,
            "training_candidates_bought": bought,
            "candidates_learned_from": bought + (candidates - bought) // plan.ONE_IN,
            "first_list_week": THE_WEEKS[0],
            "last_list_week": THE_WEEKS[-1],
            "list_weeks": LIVE_WEEKS,
            "lists_fingerprint": "lists-fedcba9876543210",
        }
    )
    for mine, theirs in judged_charts.READ_LIKE.items():
        tables[mine] = now[theirs]
    tables["judged_lists_by_group"] = by_group_of(live)
    tables["customer_examples"], tables["customer_example_lists"] = examples_of_the_small_world(
        example_groups
    )
    tables["customer_groups"] = groups_of_step_2b_1(live)
    tables["replay_weekly"] = replay_of_the_small_world(live)
    all_weeks = [*WEEKS_OF_THE_MODEL, *THE_WEEKS]
    tables["kpi_weekly"] = weeks_of_the_small_world(
        all_weeks, [*EARLIER, *first_look, *live], without_channel_1
    )
    return tables


@pytest.fixture
def small() -> dict:
    """The tables of the small world. Each test gets a copy of its own."""
    return judged_tables_of(copy.deepcopy(LIVE))


WITH_THE_SOURCE = "customer_weeks_with_the_source"


def the_list(tables: dict, name: str) -> dict:
    return judged_charts.lists(tables)[name]


def the_week(tables: dict, number: int, name: str) -> dict:
    return judged_charts.weeks(tables)[number][name]


def the_number(tables: dict, own_products: int, name: str) -> dict:
    return judged_charts.by_own_products(tables)[own_products][name]


def the_group(tables: dict, group: str, name: str) -> dict:
    return judged_charts.by_group(tables)[GROUPS.index(group)][name]


def the_place(tables: dict, place: int, name: str) -> dict:
    return judged_charts.by_place(tables)[place - 1][name]


def the_source(tables: dict, place: int, name: str) -> dict:
    return judged_charts.by_source(tables)[place - 1][name]


def the_model(tables: dict) -> dict:
    return tables["judged_lists_model"][0]


def the_example(tables: dict, label: str) -> dict:
    return findings.one(tables["customer_examples"], "example_label", label)


def list_of_the_example(tables: dict, label: str) -> list[dict]:
    return [row for row in tables["customer_example_lists"] if row["example_label"] == label]


def test_the_live_weeks_of_the_small_world_could_have_been_built_by_dbt(small):
    """The world written out above agrees with itself, and with the rule on small counts."""
    judged_page.check_the_tables(small)
    weeks = (LIVE_ORDINARY, LIVE_QUIET, LIVE_STRONG)
    assert [sum(week.values()) for week in weeks] == [963, 1098, 1063]
    assert [found_by(LIVE_ORDINARY, name).with_a_hit for name in LISTS] == [174, 370, 506]
    assert [found_by(LIVE_BUY_AGAIN_AHEAD, name).with_a_hit for name in LISTS] == [174, 660, 506]
    assert [found_by(LIVE_LEVEL, name).with_a_hit for name in LISTS] == [174, 506, 506]
    assert [found_by(LIVE_BEST_SELLERS_AHEAD, name).with_a_hit for name in LISTS] == [
        562,
        370,
        894,
    ]
    assert the_list(small, RANKED_LIST)["customer_weeks"] == 10 * 963 + 1098 + 1063 == 11_791
    assert the_list(small, RANKED_LIST)["customer_weeks_with_a_hit"] == 11 * 506 + 606 == 6_172
    assert the_list(small, BUY_AGAIN)["customer_weeks_with_a_hit"] == 12 * 370 == 4_440
    assert the_list(small, BEST_SELLERS)["customer_weeks_with_a_hit"] == 12 * 174 == 2_088
    for table in JUDGED_LISTS.tables:
        names = list(small[table.name][0])
        rows = [tuple(row[name] for name in names) for row in small[table.name]]
        check_table(table, names, rows, SMALLEST_GROUP)
        assert rows == in_order(table, names, rows)
    # Nothing is left empty but what cannot be said: the list to beat is not ahead of
    # itself, and a source that has no product at a place has no share that was bought.
    for table in JUDGED_LISTS.tables:
        for row in small[table.name]:
            empty = {column for column, value in row.items() if value is None}
            if table.name == "judged_lists" and row["is_the_list_to_beat"]:
                assert empty == {"weeks_ahead_of_the_list_to_beat"}
            elif table.name == "judged_lists_by_source" and not row[WITH_THE_SOURCE]:
                assert empty == {"share_that_bought_it"}
            else:
                assert empty == set(), (table.name, row)
    # The check holds in the small world: the ranked list is ahead in every live week.
    check = the_check(small)
    assert check.holds and check.verdict == HOLDS_UP
    assert check.weeks_ranked_ahead == LIVE_WEEKS and check.list_to_beat == BUY_AGAIN
    assert the_simple_lists(small) == BUY_AGAIN_STILL_AHEAD
    # The first look of the small world passed its own check too, with other figures.
    before = ranked_lists.the_check(small)
    assert before.holds and (before.ranked_found, before.to_beat_found) == (6_004, 4_440)
    assert check.ranked_found != before.ranked_found


def test_every_buyer_of_the_small_world_is_in_one_customer_group(small):
    everybody = together(LIVE)
    in_groups = [members_of(group, everybody) for group in GROUPS]
    assert together(in_groups) == everybody
    assert [sum(members.values()) for members in in_groups] == [
        2_712,
        2_592,
        2_760,
        864,
        864,
        964,
        570,
        465,
    ]
    # A kind with products of its own is in one group. The two kinds without are in two.
    for kind in everybody:
        homes = [group for group, members in zip(GROUPS, in_groups, strict=True) if kind in members]
        assert (homes == [GONE, NO_PURCHASE_YET]) if kind[0] == 0 else (len(homes) == 1), kind
    # Who had bought nothing in the year before has nothing that a list could know.
    for group in (GONE, NO_PURCHASE_YET):
        figures = [the_group(small, group, name) for name in LISTS]
        assert len({row["customer_weeks_with_a_hit"] for row in figures}) == 1
    assert the_group(small, GONE, RANKED_LIST)["customer_weeks_with_a_hit"] == 120
    assert the_group(small, NO_PURCHASE_YET, RANKED_LIST)["customer_weeks_with_a_hit"] == 240
    # Half as many customers as buyers bought in the live weeks, in every group.
    for row in small["customer_groups"]:
        buyers = the_group(small, row["customer_group"], RANKED_LIST)["customer_weeks"]
        assert row["customers_who_bought_afterwards"] == (buyers + 1) // 2


def test_the_examples_of_the_small_world_are_buyers_of_their_groups(small):
    assert [row["example_label"] for row in small["customer_examples"]] == list(EXAMPLE_LABELS)
    assert [row["customer_group"] for row in small["customer_examples"]] == list(EXAMPLE_GROUPS)
    everybody = together(LIVE)
    for group, (kind, weeks_before, products_before) in EXAMPLES.items():
        # The kind of buyer of the example is one that the group holds.
        assert kind in members_of(group, everybody), group
        assert (weeks_before == 0) == (products_before == 0) == (KINDS[kind].own == 0)
        assert products_before >= KINDS[kind].own
    assert len(small["customer_example_lists"]) == len(EXAMPLE_GROUPS) * LIST_PLACES
    names = [row["product_name"] for row in small["customer_example_lists"]]
    assert len(set(names)) == len(names)
    assert {A_NAME_LIKE_A_NUMBER, A_NAME_WITH_MARKS, A_NAME_WITH_A_BAR} < set(names)


def test_the_tables_of_the_small_world_have_the_columns_that_dbt_builds(made_up, small):
    for table in JUDGED_LISTS.tables:
        assert list(small[table.name][0]) == list(made_up[table.name][0]), table.name
        if not table.shows_examples:
            assert len(small[table.name]) == len(made_up[table.name]), table.name
    for table in RANKED_LISTS.tables:
        assert list(small[table.name][0]) == list(made_up[table.name][0]), table.name
    for name in ("simple_lists", "simple_lists_weekly", "kpi_weekly", "customer_groups"):
        assert set(small[name][0]) <= set(made_up[name][0]), name
        assert len(small[name]) == len(made_up[name]), name
    assert set(small["replay_weekly"][0]) <= set(made_up["replay_weekly"][0])
    assert [row["week_start"] for row in small["replay_weekly"]] == [
        row["week_start"] for row in made_up["replay_weekly"]
    ]
    assert [row["customer_group"] for row in small["customer_groups"]] == [
        row["customer_group"] for row in made_up["customer_groups"]
    ]
    # The names of the inputs and of their groups are those that the job writes.
    for mine, theirs in zip(
        small["judged_lists_inputs"], made_up["judged_lists_inputs"], strict=True
    ):
        for column in ("input_order", "input_name", "group_order", "group_name"):
            assert mine[column] == theirs[column]
    # The made-up world has fewer examples: not every group has a buyer in its first week.
    assert 1 <= len(made_up["customer_examples"]) < len(small["customer_examples"])


# ----------------------------------------------------------------------------------------
# The page as a whole
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("which", ["the made-up world", "the small world"])
def test_the_page_can_be_written_from_made_up_tables(made_up, small, which):
    tables = made_up if which == "the made-up world" else small
    page = judged_page.render(tables, NO_RUN)
    assert page.startswith(
        "# The judgement: three lists of products on the live weeks, with example customers"
    )
    check = the_check(tables)
    headings = list(HEADINGS)
    if check.list_to_beat == BEST_SELLERS:
        headings[4] = (
            "## The check: does the ranked list still find more buyers than the best-sellers?"
        )
    assert [line for line in page.splitlines() if line.startswith("## ")] == headings
    labels = [row["example_label"] for row in tables["customer_examples"]]
    assert [line[4:] for line in page.splitlines() if line.startswith("### ")] == labels
    assert page.endswith("\n") and not page.endswith("\n\n")
    assert "\n\n\n" not in page
    # Written twice, it is the same page.
    assert judged_page.render(tables, NO_RUN) == page
    # No line of text is longer than the others of the repository. Tables and pictures are.
    for line in page.splitlines():
        if not line.startswith(("|", "![", "<!--", "     ")) and "](" not in line:
            assert len(line) <= findings.WIDTH
    # "None" is the name of one row of a table: the buyers with no product of their own.
    assert page.count("None") == 1 and "| None |" in page
    assert "nan" not in page and "  " not in in_one_line(page)
    # Whatever the check says about the world, the page says the same, twice. And it
    # answers the second question twice, in the words that were fixed with the rules.
    assert page_of(tables).count(f"**{check.verdict}") == 2
    assert page_of(tables).count(f"**{the_simple_lists(tables)}.**") == 2


def test_the_made_up_world_is_not_like_the_real_data_and_the_page_copes(made_up):
    """Five products, lists of five places, and every list finds nearly every buyer."""
    check = the_check(made_up)
    # The two simple lists are level there, so the rule of step 4.1 names the best-sellers.
    assert check.list_to_beat == BEST_SELLERS and not check.holds
    assert check.ranked_found == check.to_beat_found
    assert the_simple_lists(made_up) == BUY_AGAIN_NOT_AHEAD
    page = page_of(made_up)
    assert f"**{DOES_NOT_HOLD_UP}**, by the check that was written down in advance." in page
    assert (
        "The ranked list and the best-seller list found equally many buyers. In the first "
        "look of step 4.2 the ranked list and the best-seller list had found equally many "
        "buyers."
    ) in page
    assert (
        "By this judgement the best-seller list is the better choice of the two: it finds "
        "as many buyers or more, with less effort."
    ) in page
    assert f"**{BUY_AGAIN_NOT_AHEAD}.**" in page
    # A list of that world has five places, so the three shares of a place do not add up.
    assert (
        "A list is shorter than 12 where a customer has fewer candidates, so the three "
        "shares of a place can add up to less than 100%."
    ) in page
    assert "Their list has 5 products: the sources brought no more candidates" in page
    # Groups without a buyer have blank cells. A group of 1 to 9 buyers is not shown.
    rows = table_rows(made_up)
    assert "| New | 0 | 0.0% |  |  |  |" in rows
    assert "| No purchase yet | not shown | not shown | not shown | not shown | not shown |" in rows
    assert in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN) in page
    # Three of the six groups of the draw had no buyer in the first live week.
    assert (
        "No customer of the groups New, Slipping away and Gone bought in that week, so they "
        "have no example."
    ) in page
    assert "This part shows three customers, each under a neutral label" in page


def test_the_page_says_whose_project_it_is_and_what_the_data_holds(small):
    page = page_of(small)
    assert (
        "This is a personal project on the data that H&M published for a competition on "
        "Kaggle. H&M has no part in it."
    ) in page
    # A hit is not an effect, and the page says so at the top and at the end.
    assert (
        "A hit says that a list named a product that the customer bought. It does not say "
        "that showing the list would have made them buy it: nobody was shown a list."
    ) in part_of(page, "## In short", "## The rules were written first")
    cannot = part_of(page, "## What the judgement cannot say", "## What the owner")
    for said in (
        "**Whether a list makes anybody buy.** A hit is not an effect.",
        "**Anything about customers who did not buy.** Only buyers get a list here",
        "**How the lists do on weeks that nothing was known of.**",
        "who bought in them had been looked at in earlier steps",
        "**How a list would do that is kept up to date.** The model learned once, before "
        "the live weeks. By the last live week it had learned nothing from the 11 weeks "
        "before, and the customer group of a buyer was 11 weeks old.",
        "**How likely a customer is to buy a product.** The number of the model is an order",
        "The data has no order number.",
        "It holds purchases only, never what a customer looked at.",
        "**Anything about customers from the examples.**",
    ):
        assert said in cannot, said
    # The data holds purchases only. No page speaks of browsing, and none of money.
    lower = page.lower()
    for word in ("browse", "browsing", "clicked", "viewed", "basket size", "revenue"):
        assert word not in lower, word
    for sign in ("$", "€", "£", " SEK", " EUR", " USD"):
        assert sign not in page, sign
    # What the owner can change, and that every change is written down first.
    change = part_of(page, "## What the owner of the project can change", "## What comes next")
    assert "**What the model learns from before the judgement.** The owner chose all 40" in change
    assert "**Everything about the example customers.**" in change
    assert "Less can be shown at any time." in change
    assert "It is written down on [the decisions page](decisions.md) before its result" in change
    # Stage 3 is on hold, by the owner's decision, and the page names no next step.
    nxt = part_of(page, "## What comes next", "## How this page is made")
    assert "Stage 4 ends with this step." in nxt and "(walkthroughs/stage_4.md)" in nxt
    assert "the product suggestions come first and the discount part later" in nxt
    assert "What is built next is the owner's choice." in nxt


def test_every_picture_has_words_for_readers_who_cannot_see_it(small):
    page = judged_page.render(small, NO_RUN)
    pictures = re.findall(r"^!\[(.*)\]\((.*)\)$", page, flags=re.MULTILINE)
    assert [Path(path).stem for _, path in pictures] == [
        "judged_lists_by_week",
        "judged_sources_by_place",
        "judged_bought_by_source",
        "what_the_judged_model_leans_on",
        "judged_lists_by_own_products",
        "judged_lists_by_group",
        "judged_lists_by_place",
    ]
    assert sorted(Path(path).stem for _, path in pictures) == sorted(
        chart.__name__ for chart in judged_charts.CHARTS
    )
    for words, path in pictures:
        assert words.startswith(
            ("Line chart: ", "Bar chart: ", "Three small line charts ", "Dot chart ")
        )
        assert len(words) > 60
        assert path == f"../{judged_charts.FOLDER.as_posix()}/{Path(path).name}"


def test_the_rules_of_the_page_are_those_of_the_decisions_page(small):
    assert re.fullmatch(r"[0-9a-f]{40}", judged_page.RULES_COMMIT)
    assert re.fullmatch(r"[0-9]+", judged_page.FIRST_TRIAL)
    assert re.fullmatch(r"[0-9]+", judged_page.FIRST_BUILD)
    assert judged_page.FIRST_TRIAL != judged_page.FIRST_BUILD
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    rules = decisions[
        decisions.index("**Step 4.3: the judgement on the live weeks, with example customers.**") :
    ]
    for rule in (
        "**How the words of the design are read.**",
        "**The model learns once more, from all 40 weeks before the live weeks. The owner "
        "decided that on 27 Dec 2026.**",
        "**The model learns once and is not trained again as the live weeks go by.**",
        "**The weeks are the 12 live weeks, 1 Jul to 22 Sep 2020.**",
        "**Who gets a list: every customer who bought in the live week,**",
        "**The three lists are made by the rules of steps 4.1 and 4.2, and no rule is changed.**",
        '**The list to beat is "Buy again", and it is not chosen anew.**',
        "**The read-outs are those of step 4.2, for the three lists on the same buyers, and "
        "one new one.**",
        "**The read-out by customer group uses the group of 1 Jul 2020 for all 12 weeks.**",
        "**The check: does the ranked list hold up on weeks that no list was tried on?**",
        "**A second question is answered next to the check, and it is no part of it:**",
        "**What either answer would mean,**",
        "**What the judgement cannot say.**",
        "**The example customers: six at most, picked by a fixed draw that looks at nothing "
        "they bought.**",
        "**What is shown of an example, and what is not.**",
        '**These two tables are the one exception to "tables of totals only", and it is a '
        "narrow one.**",
    ):
        assert rule in rules, rule
    # The numbers that the rules name are the settings that the page writes out.
    assert (LIST_PLACES, LIVE_WEEKS, len(WEEKS_OF_THE_MODEL), WEEKS_TO_WIN) == (12, 12, 40, 10)
    assert (plan.OWN_WEEKS, plan.TOGETHER_WEEKS, plan.TREES, plan.ONE_IN) == (52, 13, 300, 10)
    assert len(EXAMPLE_GROUPS) == len(EXAMPLE_LABELS) == 6
    # The page uses the words of the rules for its verdict and for the second question.
    assert HOLDS_UP == "The ranked list holds up on the live weeks"
    assert DOES_NOT_HOLD_UP == "The ranked list does not hold up on the live weeks"
    assert BUY_AGAIN_STILL_AHEAD == (
        "Buy again finds more buyers than the best-sellers on the live weeks too"
    )
    assert BUY_AGAIN_NOT_AHEAD == (
        "Buy again does not find more buyers than the best-sellers on the live weeks"
    )
    assert "(decisions.md)" in judged_page.rules_first()
    assert 'under "Step 4.3"' in in_one_line(judged_page.rules_first())
    assert "(decisions.md)" in judged_page.can_change()
    # The five rules that the page writes out are those of the file that holds the check.
    made = part_of(page_of(small), "## How the judgement was made", "## What the three lists")
    for name, rule in RULES.items():
        assert f"**{name}.** {rule}" in made, name


def test_the_weeks_of_the_page_are_the_weeks_that_dbt_and_the_job_use(made_up):
    last_day = date.fromisoformat(SETTINGS["last_day_of_data"])
    first_week = last_day + timedelta(days=1) - timedelta(weeks=52)
    assert list(WEEKS_OF_THE_MODEL) + list(THE_WEEKS) == [
        first_week + timedelta(weeks=number) for number in range(52)
    ]
    assert (len(WEEKS_OF_THE_MODEL), len(THE_WEEKS)) == (40, LIVE_WEEKS)
    assert (WEEKS_OF_THE_MODEL[0], LAST_DAY_OF_THE_MODEL, FIRST_WEEK, LAST_DAY) == (
        date(2019, 9, 25),
        date(2020, 6, 30),
        date(2020, 7, 1),
        date(2020, 9, 22),
    )
    assert LAST_DAY == last_day and all(week.weekday() == 2 for week in THE_WEEKS)
    # The first live week starts on the day of the customer groups of step 2B.1: dbt counts
    # that day back from the day after the last day of the data (macros/day_of_the_groups.sql).
    assert FIRST_WEEK == last_day + timedelta(days=1) - timedelta(weeks=SETTINGS["live_weeks"])
    assert SETTINGS["live_weeks"] == LIVE_WEEKS
    # The job makes its lists for the same weeks and learns from the weeks before them.
    assert tuple(live_lists.the_weeks().of_the_lists) == THE_WEEKS
    assert tuple(live_lists.the_weeks().to_learn_from) == tuple(WEEKS_OF_THE_MODEL)
    # dbt counts the hits for the same weeks.
    assert sorted({row["week_start"] for row in made_up["judged_lists_weekly"]}) == list(THE_WEEKS)
    model = the_model(made_up)
    assert (model["first_training_week"], model["last_training_week"]) == (
        WEEKS_OF_THE_MODEL[0],
        WEEKS_OF_THE_MODEL[-1],
    )
    assert (model["first_list_week"], model["last_list_week"]) == (THE_WEEKS[0], THE_WEEKS[-1])
    # The weeks of the first look of step 4.2 end the day before the first live week.
    assert max(row["last_day"] for row in made_up["ranked_lists_weekly"]) == (
        FIRST_WEEK - timedelta(days=1)
    )


def test_the_page_names_the_weeks_and_says_what_was_known_of_them(small):
    page = page_of(small)
    assert (
        "Who gets a list: every customer who bought in one of the 12 weeks from 1 Jul 2020 "
        "to 22 Sep 2020, and nobody else."
    ) in page
    assert (
        "For the first look it had learned from 28 weeks. Before the judgement it learned "
        "once more, from the buyers of all 40 weeks before the live weeks: from 25 Sep 2019 "
        "to 30 Jun 2020. The owner of the project chose that, before any list was made."
    ) in page
    assert (
        "The model learned once and was not trained again as the live weeks went by. So a "
        "list of a later live week can use what a customer bought in an earlier live week, "
        "but the model behind it has learned from no live week."
    ) in page
    assert (
        "What was known of the live weeks before. Who bought in them had been looked at: on "
        "[the page of the replay](replay.md), on [the page on the customer groups]"
        "(customer_groups.md) and on [the page on how customers move between the groups]"
        "(customer_moves.md)."
    ) in page
    assert (
        "Before this step, no list of products had been made for a live week or tried on "
        "one, in the full data or in the tenth of the customers that the code is tried on."
    ) in page
    # The job knows who bought in a week of the lists, and never what they bought.
    assert (
        "That is no look ahead: the job that makes the lists knows who bought in a week, "
        "and never what they bought in it."
    ) in page
    assert (
        "The live weeks are 12 weeks of one summer, in a year that was no ordinary one. Who "
        "bought in them had been looked at before this step, though no list of products had "
        "been made for them or tried on them."
    ) in page


def test_tables_from_two_runs_are_refused(monkeypatch):
    def from_two_runs(table_set, folder=None):
        return {}, "1" if table_set is JUDGED_LISTS else "2"

    monkeypatch.setattr(judged_page, "saved_answers", from_two_runs)
    with pytest.raises(AnswersError, match="do not come from the same run"):
        judged_page.saved_tables()
    assert judged_page.TABLE_SETS_OF_THE_PAGE == TABLE_SETS


def test_the_paragraph_about_the_code_of_the_page_waits_for_its_commit(monkeypatch):
    """A commit cannot name itself. The paragraph is written once the commit has a name."""
    said = "The code that writes this page was pushed before any result was printed"
    monkeypatch.setattr(judged_page, "PAGE_CODE_COMMIT", "")
    assert said not in in_one_line(judged_page.rules_first())
    monkeypatch.setattr(judged_page, "PAGE_CODE_COMMIT", "0123456789abcdef" * 2 + "01234567")
    text = in_one_line(judged_page.rules_first())
    assert said in text
    assert f'under "{judged_page.WHAT_HAPPENED}"' in text
    assert "/commit/0123456789abcdef0123456789abcdef01234567)" in text


def test_the_trial_the_build_and_commits_between_are_named(monkeypatch):
    assert judged_page.COMMITS_BETWEEN == ()
    text = in_one_line(judged_page.rules_first())
    assert "between the rules and that run" not in text
    assert f"/commit/{judged_page.RULES_COMMIT})" in text
    assert f"/actions/runs/{judged_page.FIRST_TRIAL})" in text
    assert f"/actions/runs/{judged_page.FIRST_BUILD})" in text
    assert "nobody looked at the tables of that trial" in text
    assert "Then the lists were made once from the full data" in text
    assert (
        "No rule, read-out or check was changed because of a result, and neither was the "
        "draw of the examples or what is shown of them."
    ) in text
    assert (
        "One thing had been the choice of the owner of the project before that: whether "
        "the model learns once more before the judgement."
    ) in text
    monkeypatch.setattr(
        judged_page, "COMMITS_BETWEEN", (("a" * 40, "A made-up fix of a name in the SQL."),)
    )
    text = in_one_line(judged_page.rules_first())
    assert "One commit lies between the rules and that run. None of them changed a rule:" in text
    assert "[aaaaaaa](" in text and "A made-up fix of a name in the SQL." in text


# ----------------------------------------------------------------------------------------
# The check: every outcome has its sentence
# ----------------------------------------------------------------------------------------

# The worlds of the outcomes. In the first, "Buy again" finds more buyers in 10 of the 12
# live weeks. In the second, the two lists find equally many buyers in every live week.
FEWER = live_world_with(
    {
        number: LIVE_BUY_AGAIN_AHEAD
        for number in range(LIVE_WEEKS)
        if number not in (QUIET_WEEK, STRONG_WEEK)
    }
)
ALL_LEVEL = live_world_with({number: LIVE_LEVEL for number in range(LIVE_WEEKS)})
# A first look in which the ranked list did not pass its check: "Buy again" found more
# buyers in every one of its 12 weeks.
A_FIRST_LOOK_THAT_FAILED: list[Week] = [dict(BUY_AGAIN_AHEAD) for _ in range(LIVE_WEEKS)]

STILL_FINDS_MORE = (
    "So on weeks that no list of products had been tried on, the effort of the ranked list "
    "still finds more buyers than a list that is made by one rule."
)
DOES_NOT_FIND_MORE = (
    "So on weeks that no list of products had been tried on, the effort of the ranked list "
    "does not find more buyers than a list that is made by one rule. By this judgement "
    '"Buy again" is the better choice of the two: it finds as many buyers or more, with '
    "less effort."
)
AHEAD_IN_TOO_FEW_WEEKS = (
    "So on weeks that no list of products had been tried on, the ranked list found more "
    'buyers than "Buy again" over all weeks together, but it was ahead in too few of the '
    "single weeks. By the check that was fixed in advance that is not enough, so this page "
    "does not say that the ranked list holds up."
)
CANNOT_BE_READ = (
    "The check cannot be passed where its first part cannot be read. So this page cannot "
    'say that the ranked list finds more buyers than "Buy again" on the live weeks.'
)
THE_FIRST_LOOK_PASSED = (
    "The first look of step 4.2 had passed the same check, on the 12 weeks before the live weeks."
)
EVERY_MEANING = (STILL_FINDS_MORE, DOES_NOT_FIND_MORE, AHEAD_IN_TOO_FEW_WEEKS, CANNOT_BE_READ)


def weeks_behind(count: int) -> dict:
    """The small world with so many live weeks in which "Buy again" finds more buyers."""
    return judged_tables_of(
        live_world_with({number: LIVE_BUY_AGAIN_AHEAD for number in range(count)})
    )


def the_meaning_on(page: str) -> list[str]:
    """Which of the sentences on what the answer means a page has."""
    return [meaning for meaning in EVERY_MEANING if meaning in page]


def test_the_page_says_so_when_the_ranked_list_holds_up(small):
    page = page_of(small)
    assert (
        f"**{HOLDS_UP}**, by the check that was written down in advance. Over the 12 live "
        "weeks together, 52.3% of the buyers bought at least one product of their ranked "
        'list, and 37.7% bought one of their "Buy again" list. The ranked list had more '
        "buyers with a hit in 12 of the 12 live weeks. - The ranked list found 1,732 more "
        'buyers than "Buy again", which is 39.0% more. In the first look of step 4.2 the '
        'ranked list had found 35.2% more buyers than "Buy again".'
    ) in page
    assert (
        "Part one: over the 12 live weeks together, the ranked list found 6,172 buyers and "
        '"Buy again" 4,440. That is more than "Buy again", so part one holds. Part two: the '
        "ranked list had more buyers with a hit in 12 of the 12 live weeks, and the check "
        "asks for at least 10. So part two holds."
    ) in page
    assert f"**{HOLDS_UP}.** {STILL_FINDS_MORE} {THE_FIRST_LOOK_PASSED} ![Line chart" in page
    assert (
        'The list to beat is "Buy again", as step 4.1 named it from its 40 weeks. It was not '
        "chosen anew on the live weeks. The ranked list found 1,732 more buyers than "
        '"Buy again", which is 39.0% more.'
    ) in page
    assert DOES_NOT_HOLD_UP not in page and the_meaning_on(page) == [STILL_FINDS_MORE]
    assert "part one does not hold" not in page and "part two does not hold" not in page
    assert "cannot be read" not in page


def test_the_page_says_so_when_the_ranked_list_finds_fewer():
    tables = judged_tables_of(FEWER)
    check = the_check(tables)
    assert not check.holds and check.weeks_ranked_ahead == 2
    assert (check.ranked_found, check.to_beat_found) == (6_172, 7_340)
    page = page_of(tables)
    assert (
        f"**{DOES_NOT_HOLD_UP}**, by the check that was written down in advance. Over the "
        "12 live weeks together, 42.0% of the buyers bought at least one product of their "
        'ranked list, and 50.0% bought one of their "Buy again" list. The ranked list had '
        "more buyers with a hit in 2 of the 12 live weeks. Over all live weeks together the "
        'ranked list found fewer buyers than "Buy again". The check asks for more buyers on '
        "the side of the ranked list in at least 10 of the 12 live weeks. - "
        '"Buy again" found 1,168 more buyers than the ranked list, which is 18.9% more. In '
        'the first look of step 4.2 the ranked list had found 35.2% more buyers than "Buy '
        'again".'
    ) in page
    assert (
        'That is fewer than "Buy again", so part one does not hold. Part two: the ranked '
        "list had more buyers with a hit in 2 of the 12 live weeks, and the check asks for "
        "at least 10. So part two does not hold."
    ) in page
    assert (
        f"**{DOES_NOT_HOLD_UP}.** {DOES_NOT_FIND_MORE} {THE_FIRST_LOOK_PASSED} On the live "
        "weeks the ranked list did not pass it. ![Line chart"
    ) in page
    assert (
        'The ranked list had more buyers with a hit than "Buy again" in 2 of the 12 weeks. '
        '"Buy again" had more in 10 weeks. For'
    ) in page
    assert f"**{HOLDS_UP}" not in page and the_meaning_on(page) == [DOES_NOT_FIND_MORE]


def test_the_page_says_so_when_the_two_lists_are_level():
    tables = judged_tables_of(ALL_LEVEL)
    check = the_check(tables)
    assert check.ranked_found == check.to_beat_found == 6_072
    assert not check.holds and check.weeks_ranked_ahead == 0
    page = page_of(tables)
    assert (
        "The ranked list had more buyers with a hit in 0 of the 12 live weeks. Over all "
        'live weeks together the ranked list and "Buy again" found equally many buyers, and '
        "the check asks for more on the side of the ranked list. The check asks for more "
        "buyers on the side of the ranked list in at least 10 of the 12 live weeks. - The "
        'ranked list and "Buy again" found equally many buyers. In the first look of step '
        '4.2 the ranked list had found 35.2% more buyers than "Buy again".'
    ) in page
    assert 'That is as many as "Buy again", so part one does not hold.' in page
    assert f"**{DOES_NOT_HOLD_UP}.** {DOES_NOT_FIND_MORE}" in page
    assert (
        'The ranked list had more buyers with a hit than "Buy again" in 0 of the 12 weeks. '
        "In 12 weeks the two had equally many."
    ) in page
    assert " more buyers than " not in part_of(
        page, "## What the three lists found", "## The check"
    )
    assert the_meaning_on(page) == [DOES_NOT_FIND_MORE]


@pytest.mark.parametrize(
    "behind, ahead, holds",
    [(0, 12, True), (2, 10, True), (3, 9, False), (5, 7, False)],
)
def test_the_ranked_list_has_to_be_ahead_in_enough_weeks(behind, ahead, holds):
    """More buyers over all weeks together are not enough: it takes 10 of the 12 weeks."""
    tables = weeks_behind(behind)
    check = the_check(tables)
    assert check.more_over_all_weeks and check.weeks_ranked_ahead == ahead
    assert check.holds is holds and (ahead >= WEEKS_TO_WIN) is holds
    page = page_of(tables)
    verdict = HOLDS_UP if holds else DOES_NOT_HOLD_UP
    assert page.count(f"**{verdict}") == 2
    assert 'That is more than "Buy again", so part one holds.' in page
    assert (
        f"Part two: the ranked list had more buyers with a hit in {ahead} of the 12 live "
        "weeks, and the check asks for at least 10. So part two "
        f"{'holds' if holds else 'does not hold'}."
    ) in page
    reason = (
        f"The ranked list had more buyers with a hit in {ahead} of the 12 live weeks. The "
        "check asks for more buyers on the side of the ranked list in at least 10 of the 12 "
        "live weeks."
    )
    assert (reason in page) is not holds
    # A list that is ahead over all weeks but in too few of them is not called the worse
    # list. The page says what happened, and that the check was not passed.
    assert the_meaning_on(page) == [STILL_FINDS_MORE if holds else AHEAD_IN_TOO_FEW_WEEKS]
    if behind:
        assert f'"Buy again" had more in {behind} weeks.' in page


def test_a_week_in_which_the_lists_are_level_is_ahead_for_neither():
    tables = judged_tables_of(live_world_with({0: LIVE_LEVEL, 1: LIVE_BUY_AGAIN_AHEAD}))
    assert the_list(tables, RANKED_LIST)["weeks_ahead_of_the_list_to_beat"] == 10
    assert the_list(tables, BUY_AGAIN)["weeks_ahead_of_the_list_to_beat"] is None
    assert the_check(tables).holds
    assert (
        'The ranked list had more buyers with a hit than "Buy again" in 10 of the 12 weeks. '
        '"Buy again" had more in 1 week. In 1 week the two had equally many.'
    ) in page_of(tables)


@pytest.mark.parametrize(
    "live, first_look, said",
    [
        (LIVE, WORLD, THE_FIRST_LOOK_PASSED + " ![Line chart"),
        (
            LIVE,
            A_FIRST_LOOK_THAT_FAILED,
            "The first look of step 4.2 had not passed that check, on the 12 weeks before "
            "the live weeks.",
        ),
        (
            FEWER,
            WORLD,
            THE_FIRST_LOOK_PASSED + " On the live weeks the ranked list did not pass it.",
        ),
        (
            FEWER,
            A_FIRST_LOOK_THAT_FAILED,
            "The first look of step 4.2 had not passed that check either, on the 12 weeks "
            "before the live weeks.",
        ),
    ],
    ids=["both passed", "only now", "only the first look", "neither"],
)
def test_the_page_says_what_the_first_look_had_found(live, first_look, said):
    tables = judged_tables_of(copy.deepcopy(live), first_look=copy.deepcopy(first_look))
    assert ranked_lists.the_check(tables).holds is (first_look is WORLD)
    assert the_check(tables).holds is (live is LIVE)
    page = page_of(tables)
    checked = part_of(page, "## The check", "## The live weeks next to the first look")
    assert checked.count("The first look of step 4.2 had") == 1
    assert said in checked


def test_the_list_to_beat_is_the_one_that_step_4_1_named(small):
    """The page does not choose the list to beat. It reads it, and says which one it is."""
    assert (
        'does it still find more buyers than "Buy again", the simple list that step 4.1 '
        "named as the list to beat?"
    ) in page_of(small)
    tables = judged_tables_of(copy.deepcopy(LIVE), to_beat=BEST_SELLERS)
    check = the_check(tables)
    assert check.list_to_beat == BEST_SELLERS and check.holds
    assert (check.ranked_found, check.to_beat_found) == (6_172, 2_088)
    page = page_of(tables)
    assert (
        "does it still find more buyers than the best-seller list, the simple list that "
        "step 4.1 named as the list to beat?"
    ) in page
    assert (
        "## The check: does the ranked list still find more buyers than the best-sellers?"
    ) in page
    assert (
        f"**{HOLDS_UP}**, by the check that was written down in advance. Over the 12 live "
        "weeks together, 52.3% of the buyers bought at least one product of their ranked "
        "list, and 17.7% bought one of the best-seller list. The ranked list had more "
        "buyers with a hit in 12 of the 12 live weeks. - The ranked list found 4,084 more "
        "buyers than the best-seller list, which is 195.6% more. In the first look of step "
        "4.2 the ranked list had found 187.5% more buyers than the best-seller list."
    ) in page
    assert (
        "the ranked list found 6,172 buyers and the best-seller list 2,088. That is more "
        "than the best-seller list, so part one holds."
    ) in page
    # The second question is about the two simple lists, whichever is the list to beat.
    assert page.count(f"**{BUY_AGAIN_STILL_AHEAD}.**") == 2
    # The other tables say which list step 4.1 named. A table that names another is refused.
    for row in tables["simple_lists"]:
        row["is_the_list_to_beat"] = row["list_name"] == BUY_AGAIN
    with pytest.raises(FindingsError, match="The list to beat is the one that step 4.1 named"):
        judged_page.render(tables, NO_RUN)


# A world in which "Buy again" has a hit for five buyers of one live week, and for nobody
# else. The tables leave that count empty.
HITS_NOT_SHOWN = [
    {
        (0, OTHER): 60,
        **{(own, PARTNER): 10 + own for own in range(1, LIST_PLACES + 1)},
        **{(own, OTHER): 40 - own for own in range(1, LIST_PLACES + 1)},
        **({(LIST_PLACES, DEEP): 5} if number == 0 else {}),
    }
    for number in range(LIVE_WEEKS)
]


def test_the_check_cannot_be_read_when_a_count_is_not_shown():
    tables = judged_tables_of(HITS_NOT_SHOWN)
    assert the_list(tables, BUY_AGAIN)["customer_weeks_with_a_hit"] is None
    assert the_list(tables, RANKED_LIST)["customer_weeks_with_a_hit"] == 2_376
    check = the_check(tables)
    assert not check.holds and not check.more_over_all_weeks and check.ahead_in_enough_weeks
    assert the_simple_lists(tables) is None
    page = page_of(tables)
    assert (
        f"**{DOES_NOT_HOLD_UP}**, by the check that was written down in advance. The "
        "ranked list had more buyers with a hit in 12 of the 12 live weeks. The buyers "
        "with a hit are not shown for both lists, so the first part of the check cannot be "
        'read. - Whether "Buy again" finds more buyers than the best-seller list on the '
        "live weeks cannot be read: the buyers with a hit are not shown for both lists. - "
        "Of all the products on the ranked lists,"
    ) in page
    assert (
        "Part one cannot be read: the buyers with a hit are not shown for both lists. Part "
        "two: the ranked list had more buyers with a hit in 12 of the 12 live weeks"
    ) in page
    assert f"**{DOES_NOT_HOLD_UP}.** {CANNOT_BE_READ}" in page
    assert the_meaning_on(page) == [CANNOT_BE_READ]
    # Nothing is worked out from a count that is not shown.
    assert " more buyers than " not in part_of(
        page, "## What the three lists found", "## The check"
    )
    assert "Of all the products that the buyers bought" not in page
    assert "the measure is" not in page
    assert "In the first look of step 4.2 the ranked list had found" not in page
    assert "| Buy again | 7,925 | not shown | not shown | 16,930 | not shown | not shown |" in (
        table_rows(tables)
    )
    assert "| Buy again | 11,808 | 37.6% | 7,925 | not shown |" in table_rows(tables)
    assert in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN) in page
    assert BUY_AGAIN_STILL_AHEAD not in page and BUY_AGAIN_NOT_AHEAD not in page


@pytest.mark.parametrize(
    "more, said",
    [
        (0, 'The ranked list and "Buy again" found equally many buyers.'),
        (5, ""),
        (9, ""),
        (10, 'The ranked list found 10 more buyers than "Buy again", which is 0.2% more.'),
    ],
)
def test_a_difference_of_1_to_9_buyers_is_not_written(more, said):
    """The page works the lead of a list out from two counts. A small one is not written."""
    level = live_world_with({number: LIVE_LEVEL for number in range(LIVE_WEEKS)})
    level[0] = {**LIVE_LEVEL, (1, PARTNER): LIVE_LEVEL[1, PARTNER] + more}
    tables = judged_tables_of(level)
    check = the_check(tables)
    assert check.ranked_found - check.to_beat_found == more
    judged_page.check_the_tables(tables)
    assert judged_page.how_much_more(tables) == said
    page = page_of(tables)
    found = part_of(page, "## What the three lists found", "## The check")
    assert f"It was not chosen anew on the live weeks. {said}".strip() in found
    assert (" more buyers than " in found) is (more >= SMALLEST_GROUP)
    # What the lead had been in the first look is said only next to the lead of now.
    top = part_of(page, "## In short", "## The rules were written first")
    assert ("In the first look of step 4.2" in top) is bool(said)
    if said:
        assert f"- {said} In the first look of step 4.2 the ranked list had found" in top


# The second question: what the two simple lists did on the live weeks.
BEST_SELLERS_AHEAD = live_world_with(
    {number: LIVE_BEST_SELLERS_AHEAD for number in range(LIVE_WEEKS)}
)
# A live week in which "Buy again" and the best-seller list both find 370 buyers.
SIMPLE_LISTS_LEVEL: Week = {**LIVE_ORDINARY, (LIST_PLACES, BEST): 208}


def test_the_second_question_is_answered_plainly_either_way(small):
    asked = (
        "A second question was written down with the rules, and it is no part of the check. "
        'Step 4.1 found on its 40 weeks that "Buy again" finds more buyers than the '
        "best-seller list. Is that so on the live weeks as well?"
    )
    page = page_of(small)
    assert (
        f'{asked} **{BUY_AGAIN_STILL_AHEAD}.** 37.7% of the buyers had a hit on "Buy again" '
        'and 17.7% on the best-seller list. "Buy again" had more buyers with a hit in 12 of '
        "the 12 live weeks."
    ) in page
    assert BUY_AGAIN_NOT_AHEAD not in page
    # The best-seller list finds more buyers than "Buy again" in every live week.
    tables = judged_tables_of(BEST_SELLERS_AHEAD)
    assert the_simple_lists(tables) == BUY_AGAIN_NOT_AHEAD
    assert judged_page.again_ahead_in(tables) == 0
    # The answer to the second question does not move the check.
    assert the_check(tables).holds
    page = page_of(tables)
    assert (
        f'{asked} **{BUY_AGAIN_NOT_AHEAD}.** 27.4% of the buyers had a hit on "Buy again" '
        'and 41.6% on the best-seller list. "Buy again" had more buyers with a hit in 0 of '
        "the 12 live weeks."
    ) in page
    assert BUY_AGAIN_STILL_AHEAD not in page and page.count(f"**{HOLDS_UP}") == 2
    # Level is not ahead: the two simple lists find equally many buyers in every week.
    tables = judged_tables_of(
        live_world_with({number: SIMPLE_LISTS_LEVEL for number in range(LIVE_WEEKS)})
    )
    assert the_list(tables, BUY_AGAIN)["customer_weeks_with_a_hit"] == 12 * 370
    assert the_list(tables, BEST_SELLERS)["customer_weeks_with_a_hit"] == 12 * 370
    assert the_simple_lists(tables) == BUY_AGAIN_NOT_AHEAD
    assert f"**{BUY_AGAIN_NOT_AHEAD}.**" in page_of(tables)
    # Ahead in some weeks and behind in others: the weeks are counted from the weekly table.
    tables = judged_tables_of(live_world_with({0: LIVE_BEST_SELLERS_AHEAD, 1: SIMPLE_LISTS_LEVEL}))
    assert judged_page.again_ahead_in(tables) == 10
    assert '"Buy again" had more buyers with a hit in 10 of the 12 live weeks.' in page_of(tables)
    the_week(tables, 4, BEST_SELLERS)["customers_with_a_hit"] = None
    assert judged_page.again_ahead_in(tables) is None


# ----------------------------------------------------------------------------------------
# The live weeks next to the first look
# ----------------------------------------------------------------------------------------


def next_to_the_first_look(tables: dict) -> str:
    return part_of(
        page_of(tables),
        "## The live weeks next to the first look",
        "## Where the products of the ranked list come from",
    )


def test_the_page_sets_the_live_weeks_next_to_the_first_look(small):
    part = next_to_the_first_look(small)
    assert (
        "[Step 4.2](ranked_lists.md) took a first look at the three lists on the 12 weeks "
        "from 8 Apr 2020 to 30 Jun 2020, the weeks right before the live weeks."
    ) in part
    # Two shares of one list that differ are written so that they read differently.
    assert "| Best-sellers | 11,808 | 17.68% | 11,791 | 17.71% |" in part
    assert "| Buy again | 11,808 | 37.60% | 11,791 | 37.66% |" in part
    assert "| Ranked list | 11,808 | 50.85% | 11,791 | 52.35% |" in part
    assert (
        "For all three lists the share of buyers with a hit was higher on the live weeks "
        "than in the first look. In the first look the ranked list found 35.2% more buyers "
        'than "Buy again", and on the live weeks 39.0% more.'
    ) in part
    assert (
        "The two columns differ in more than one thing. They are other weeks with other "
        "buyers. And the model behind the ranked lists of the live weeks had learned from "
        "40 weeks, where the model of the first look had learned from 28. So a difference "
        "between the two columns cannot be put down to one cause."
    ) in part
    assert "(../reports/ranked_lists/ranked_lists.csv)" in part
    assert "(../reports/judged_lists/judged_lists.csv)" in part


def test_the_page_says_which_way_the_shares_moved():
    # The same buyers in the live weeks as in the first look.
    same = judged_tables_of(copy.deepcopy(WORLD))
    assert (
        "For all three lists the share of buyers with a hit was the same on the live weeks "
        "as in the first look. In the first look the ranked list found 35.2% more buyers "
        'than "Buy again", and on the live weeks 35.2% more.'
    ) in next_to_the_first_look(same)
    assert "| Ranked list | 11,808 | 50.8% | 11,808 | 50.8% |" in next_to_the_first_look(same)
    # The two worlds the other way round.
    lower = judged_tables_of(copy.deepcopy(WORLD), first_look=copy.deepcopy(LIVE))
    assert (
        "For all three lists the share of buyers with a hit was lower on the live weeks "
        "than in the first look. In the first look the ranked list found 39.0% more buyers "
        'than "Buy again", and on the live weeks 35.2% more.'
    ) in next_to_the_first_look(lower)
    # "Buy again" finds more in the live weeks, and the others a smaller share of more buyers.
    mixed = judged_tables_of(FEWER)
    assert (
        "Set against the first look, the share of buyers with a hit on the live weeks was "
        'higher for "Buy again" and lower for the best-seller list and the ranked list. In '
        'the first look the ranked list found 35.2% more buyers than "Buy again". On the '
        'live weeks "Buy again" found 18.9% more buyers than the ranked list.'
    ) in next_to_the_first_look(mixed)
    level = judged_tables_of(ALL_LEVEL)
    assert (
        'In the first look the ranked list found 35.2% more buyers than "Buy again". On the '
        'live weeks the ranked list and "Buy again" found equally many buyers.'
    ) in next_to_the_first_look(level)
    # Nothing is said about a share or a lead that is not shown.
    hidden = next_to_the_first_look(judged_tables_of(HITS_NOT_SHOWN))
    assert "share of buyers with a hit was" not in hidden and "In the first look the" not in hidden
    assert "The two columns differ in more than one thing." in hidden


# ----------------------------------------------------------------------------------------
# The read-out by customer group
# ----------------------------------------------------------------------------------------


def by_customer_group(tables: dict) -> str:
    return part_of(
        page_of(tables), "## The lists by customer group", "## Which places of a list are right"
    )


def rows_of_the_groups(tables: dict) -> list[str]:
    """The rows of the table by customer group, as the page writes them."""
    return [row for row in table_rows(tables) if row.split("|")[1].strip() in GROUPS]


# The live weeks of the small world without a buyer who had two products of their own: the
# group "Back" then has no buyer. And the same with five such buyers in one week: a count
# that no page shows.
NOBODY_IS_BACK = [{kind: count for kind, count in week.items() if kind[0] != 2} for week in LIVE]
FIVE_ARE_BACK = [
    {**week, **({(2, OTHER): 5} if number == 0 else {})}
    for number, week in enumerate(NOBODY_IS_BACK)
]


def test_the_page_sorts_the_buyers_by_their_customer_group(small):
    rows = rows_of_the_groups(small)
    assert [row.split("|")[1].strip() for row in rows] == list(GROUPS)
    # Worked out by hand. A buyer with 10, 11 or 12 own products is "Frequent": 226 buyers
    # in each of the 12 live weeks, of whom 36 bought a best-seller, 97 have a hit on "Buy
    # again" and 129 on the ranked list.
    assert rows[0] == "| Frequent | 2,712 | 23.0% | 15.9% | 42.9% | 57.1% |"
    assert rows[1] == "| Regular | 2,592 | 22.0% | 16.7% | 41.7% | 55.6% |"
    assert rows[2] == "| Occasional | 2,760 | 23.4% | 15.7% | 35.2% | 54.3% |"
    assert rows[3] == "| New | 864 | 7.3% | 16.7% | 31.9% | 45.8% |"
    assert rows[4] == "| Back | 864 | 7.3% | 16.7% | 33.3% | 47.2% |"
    assert rows[5] == "| Slipping away | 964 | 8.2% | 14.9% | 31.1% | 53.9% |"
    # Of the buyers who had bought nothing before, 360 bought a best-seller and 675
    # something else. A third of the first and two thirds of the others are "Gone": 120 and
    # 450. All three lists hold the best-sellers for them, so the three shares are the same.
    assert rows[6] == "| Gone | 570 | 4.8% | 21.1% | 21.1% | 21.1% |"
    assert rows[7] == "| No purchase yet | 465 | 3.9% | 51.6% | 51.6% | 51.6% |"
    part = by_customer_group(small)
    assert (
        "[Step 2B.1](customer_groups.md) sorted every customer into one of eight groups, by "
        "plain rules, as the retailer would have seen them on 1 Jul 2020: the first day of "
        "the first live week. That day is the cut-off date of the groups, so a group says "
        "nothing about what a customer did in a live week."
    ) in part
    said = (
        "By the customer group of 1 Jul 2020, the ranked list had its largest share of "
        'buyers with a hit in the group "Frequent" (57.1%) and its smallest in the group '
        '"Gone" (21.1%).'
    )
    assert (
        f'{said} The ranked list found more buyers than "Buy again" in 6 of the 8 customer '
        "groups whose figures are shown, and fewer in 0. In 2 groups the two found equally "
        "many."
    ) in part
    assert (
        "How to read the table. The group is the one of 1 Jul 2020 for all 12 weeks, so by "
        "the last live week it is 11 weeks old. A buyer counts once for each live week in "
        "which they bought, under the same group each time. A customer who was "
        '"Gone" or in "No purchase yet" on 1 Jul 2020 had bought nothing in the 52 weeks '
        "before that day. In their first week as a buyer all three lists hold the "
        "best-sellers of the week for them. The lists can differ for them only in a later "
        "live week, once they have bought."
    ) in part
    assert (
        "So a share of one group is set against the other lists in the same row first, and "
        "against another group with care."
    ) in part
    assert "(../reports/judged_lists/judged_lists_by_group.csv)" in part
    assert "(../dbt/models/reporting/judged_lists_by_group.sql)" in part
    # The same sentence stands in the list at the top.
    top = part_of(page_of(small), "## In short", "## The rules were written first")
    assert f"- {said} - " in top


def test_the_groups_are_counted_against_the_list_to_beat():
    # "Buy again" finds more buyers in 10 of the 12 live weeks: many buyers with twelve own
    # products buy their twelfth again, and they are "Frequent".
    part = by_customer_group(judged_tables_of(FEWER))
    assert "| Frequent | 5,612 | 38.2% | 7.7% | 72.4% | 27.6% |" in part
    assert (
        "By the customer group of 1 Jul 2020, the ranked list had its largest share of "
        'buyers with a hit in the group "Regular" (55.6%) and its smallest in the group '
        '"Gone" (21.1%). The ranked list found more buyers than "Buy again" in 5 of the 8 '
        "customer groups whose figures are shown, and fewer in 1. In 2 groups the two found "
        "equally many."
    ) in part
    # With the best-seller list as the list to beat, the groups are counted against it.
    part = by_customer_group(judged_tables_of(copy.deepcopy(LIVE), to_beat=BEST_SELLERS))
    assert (
        "The ranked list found more buyers than the best-seller list in 6 of the 8 customer "
        "groups whose figures are shown, and fewer in 0. In 2 groups the two found equally "
        "many."
    ) in part


def test_a_customer_group_without_buyers_has_a_row_with_nothing_in_it():
    tables = judged_tables_of(NOBODY_IS_BACK)
    assert the_group(tables, BACK, RANKED_LIST)["customer_weeks"] == 0
    assert the_group(tables, BACK, RANKED_LIST)["share_of_customer_weeks_with_a_hit"] is None
    assert rows_of_the_groups(tables)[4] == "| Back | 0 | 0.0% |  |  |  |"
    part = by_customer_group(tables)
    # Nothing is hidden in a group that nobody is in, so nothing is said about hidden figures.
    assert "not shown" not in part and "among the groups" not in part
    assert (
        'and its smallest in the group "Gone" (21.1%). The ranked list found more buyers '
        'than "Buy again" in 5 of the 7 customer groups whose figures are shown, and fewer '
        "in 0. In 2 groups the two found equally many."
    ) in part


def test_a_customer_group_whose_count_is_not_shown_is_not_worked_out():
    tables = judged_tables_of(FIVE_ARE_BACK)
    for name in LISTS:
        row = the_group(tables, BACK, name)
        assert row["customer_weeks"] is None and row["share_of_customer_weeks"] is None
        assert row["share_of_customer_weeks_with_a_hit"] is None
    assert rows_of_the_groups(tables)[4] == (
        "| Back | not shown | not shown | not shown | not shown | not shown |"
    )
    part = by_customer_group(tables)
    assert in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN) in part
    # A group whose share is hidden could be the highest or the lowest, and the page says so.
    assert (
        "By the customer group of 1 Jul 2020, the ranked list had its largest share of "
        'buyers with a hit in the group "Frequent" (57.1%) and its smallest in the group '
        '"Gone" (21.1%), among the groups whose figure is shown. The ranked list found more '
        'buyers than "Buy again" in 5 of the 7 customer groups whose figures are shown, and '
        "fewer in 0."
    ) in part
    # The other rows of the table are those of the world in which nobody is "Back".
    nobody = rows_of_the_groups(judged_tables_of(NOBODY_IS_BACK))
    assert [row for row in rows_of_the_groups(tables) if "Back" not in row] == [
        row.replace("| 25.3% |", "| 25.2% |") for row in nobody if "Back" not in row
    ]


def test_a_number_of_own_products_that_is_not_shown_is_not_worked_out(small):
    # With every figure shown. By hand: 10,756 of the 11,791 buyers had a product of their
    # own. 5,812 of them had a hit on the ranked list, 4,080 on "Buy again" and 1,728 on
    # the best-seller list.
    shown = page_of(small)
    assert (
        "Among the buyers with at least one product of their own, 54.0% had a hit on the "
        'ranked list, 37.9% on "Buy again" and 16.1% on the best-seller list.'
    ) in shown
    assert "in 12 of the 12 rows whose figures are shown, and a lower one in 0." in shown
    # Five buyers of one week had two products of their own: a count that no page shows.
    tables = judged_tables_of(FIVE_ARE_BACK)
    assert the_number(tables, 2, RANKED_LIST)["customer_weeks"] is None
    page = page_of(tables)
    part = part_of(page, "## For whom the lists work", "## The lists by customer group")
    assert "| 2 | not shown | not shown | not shown | not shown |" in part
    assert in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN) in part
    # A sum with a part that is not shown is not written, and the row is not counted.
    assert "Among the buyers with at least one product of their own" not in page
    assert (
        "Leaving out the first row, the ranked list has a higher share of buyers with a hit "
        'than "Buy again" in 11 of the 11 rows whose figures are shown, and a lower one in 0.'
    ) in part


def test_groups_that_are_level_at_the_top_or_the_bottom_are_not_named(small):
    column = "share_of_customer_weeks_with_a_hit"
    assert '"Frequent" (57.1%)' in judged_page.highest_and_lowest_group(small)
    # Two groups share the largest share.
    level = copy.deepcopy(small)
    the_group(level, REGULAR, RANKED_LIST)[column] = the_group(level, FREQUENT, RANKED_LIST)[column]
    assert judged_page.highest_and_lowest_group(level) == ""
    # Two groups share the smallest share.
    level = copy.deepcopy(small)
    the_group(level, NEW, RANKED_LIST)[column] = the_group(level, GONE, RANKED_LIST)[column]
    assert judged_page.highest_and_lowest_group(level) == ""
    # Every group has the same share, or only one group has a share that is shown.
    level = copy.deepcopy(small)
    for group in GROUPS:
        the_group(level, group, RANKED_LIST)[column] = 0.5
    assert judged_page.highest_and_lowest_group(level) == ""
    for group in GROUPS[1:]:
        the_group(level, group, RANKED_LIST)[column] = None
    assert judged_page.highest_and_lowest_group(level) == ""
    # Two shares that read alike with one digit are written with as many as it takes.
    close = copy.deepcopy(small)
    for group in GROUPS:
        the_group(close, group, RANKED_LIST)[column] = 0.5
    the_group(close, FREQUENT, RANKED_LIST)[column] = 0.5004
    the_group(close, GONE, RANKED_LIST)[column] = 0.4996
    assert '"Frequent" (50.04%) and its smallest in the group "Gone" (49.96%)' in (
        judged_page.highest_and_lowest_group(close)
    )


# ----------------------------------------------------------------------------------------
# The example customers
# ----------------------------------------------------------------------------------------


def the_example_customers(tables: dict) -> str:
    return part_of(page_of(tables), "## The example customers", "## What the judgement cannot say")


def lists_on_the_page(tables: dict) -> list[list[str]]:
    """The rows of the lists of the example customers on the page, each as its cells."""
    page = judged_page.render(tables, NO_RUN)
    start = page.index("## The example customers")
    end = page.index("## What the judgement cannot say")
    rows = [line for line in page[start:end].splitlines() if re.match(r"\| [0-9]+ \|", line)]
    return [[cell.strip() for cell in row.strip("|").split("|")] for row in rows]


def test_the_page_shows_the_example_customers_under_neutral_labels(small):
    part = the_example_customers(small)
    assert (
        "This part shows six customers, each under a neutral label, with the products of "
        "their ranked list for the week from 1 Jul 2020, the first live week."
    ) in part
    assert (
        "**How they were picked.** One customer from each of six customer groups of [step "
        "2B.1](customer_groups.md): Frequent, Regular, Occasional, New, Slipping away and "
        "Gone. Among the buyers of that week, every customer gets a code that is worked out "
        "from their customer number and from nothing else. The customer with the lowest "
        "code of a group is its example. The draw looks at nothing that a customer bought "
        "and at nothing that a list found. So no example was picked because its list looks "
        "good. **What is shown, and what is not.**"
    ) in part
    assert (
        "Not shown: a customer number or an id, anything from the customer file such as an "
        "age or a postal code, a product number, a picture, a price, a date of a purchase "
        "or a row of the purchases. These are the only public tables of the project about "
        "single customers, and the only ones that name a product."
    ) in part
    assert (
        "**What an example is not.** It is one customer in one week. It shows what a list "
        "looks like. It is no evidence of how good the lists are: the parts above hold "
        "that, for all buyers."
    ) in part
    rows = table_rows(small)
    for row in (
        "| Customer A | Frequent | 20 | 31 | 4 | 0 | 1 | 1 |",
        "| Customer B | Regular | 6 | 8 | 3 | 0 | 0 | 1 |",
        "| Customer C | Occasional | 2 | 5 | 3 | 1 | 1 | 1 |",
        "| Customer D | New | 1 | 1 | 1 | 0 | 0 | 0 |",
        "| Customer E | Slipping away | 1 | 3 | 1 | 0 | 0 | 0 |",
        "| Customer F | Gone | 0 | 0 | 2 | 1 | 1 | 1 |",
    ):
        assert row in rows
    assert re.findall(r"### (Customer [A-Z])", part) == list(EXAMPLE_LABELS)
    assert "bought in that week, so" not in part
    assert (
        'The lists follow, one for each example. "Where it comes from" is the source of the '
        'product, by the rule of the part on the sources above: "Bought before" says that '
        "the customer bought the product at some time in the 52 weeks before the week. "
        '"Bought in the week" marks a hit.'
    ) in part
    assert (
        'Customer A was in the group "Frequent" on 1 Jul 2020. In the 52 weeks before, they '
        "had bought 31 different products, in 20 weeks. In the week of the list they bought "
        "4 products. One of them stood on their ranked list: the last column marks it."
    ) in part
    assert (
        'Customer D was in the group "New" on 1 Jul 2020. In the 52 weeks before, they had '
        "bought 1 different product, in 1 week. In the week of the list they bought 1 "
        "product. It did not stand on their ranked list."
    ) in part
    assert (
        'Customer F was in the group "Gone" on 1 Jul 2020. They had bought nothing in the '
        "52 weeks before, so no source knew anything of them, and their ranked list holds "
        "best-sellers of the week only. In the week of the list they bought 2 products. One "
        "of them stood on their ranked list: the last column marks it."
    ) in part
    assert "(../reports/judged_lists/customer_examples.csv)" in part
    assert "(../reports/judged_lists/customer_example_lists.csv)" in part
    # The list at the top says what the examples are, and what they are not.
    top = part_of(page_of(small), "## In short", "## The rules were written first")
    assert (
        "- Six example customers show what a ranked list looks like, under neutral labels "
        "and with the products by name. They were picked by a fixed draw and not for what "
        "their lists found, so they are no evidence of how good the lists are."
    ) in top


def test_the_lists_of_the_examples_show_what_their_table_holds_and_nothing_else(small):
    cells = lists_on_the_page(small)
    assert len(cells) == len(small["customer_example_lists"]) == 6 * LIST_PLACES
    by_place = {
        (row["example_order"], row["place"]): row for row in small["customer_example_lists"]
    }
    # The lists stand on the page in the order of the examples, top place first.
    for number, shown in enumerate(cells):
        row = by_place[number // LIST_PLACES + 1, number % LIST_PLACES + 1]
        assert shown == [
            str(row["place"]),
            judged_page.name_on_the_page(row["product_name"]),
            row["product_type"],
            row["colour"],
            row["source_name"],
            "yes" if row["was_bought"] else "",
        ]
    # Customer A bought the product at the top of their list. Customer B bought the first
    # product of their list that others bought together with theirs, at place 9.
    assert cells[0] == [
        "1",
        "Made-up product 1-1",
        "Made-up dress",
        "Made-up white",
        BOUGHT_BEFORE,
        "yes",
    ]
    assert cells[LIST_PLACES + 8] == [
        "9",
        "Made-up product 2-9",
        "Made-up trousers",
        "Made-up white",
        BOUGHT_TOGETHER,
        "yes",
    ]
    # Customer F had bought nothing before: best-sellers only, and the first one was bought.
    last = cells[5 * LIST_PLACES :]
    assert {shown[4] for shown in last} == {FROM_THE_BEST_SELLERS}
    assert [shown[5] for shown in last] == ["yes"] + [""] * (LIST_PLACES - 1)
    # The page shows the rows in their order, whatever the order of the saved tables.
    page = judged_page.render(small, NO_RUN)
    small["customer_examples"].reverse()
    small["customer_example_lists"].sort(key=lambda row: (row["place"], -row["example_order"]))
    assert judged_page.render(small, NO_RUN) == page


def test_the_name_of_a_product_is_written_so_that_it_stays_a_name(small):
    part = judged_page.render(small, NO_RUN)
    # A name that looks like a number is written as it is.
    assert f"| 2 | {A_NAME_LIKE_A_NUMBER} | Made-up sweater | Made-up black |" in part
    # A mark that Markdown would read gets a backslash, so the name is shown as it is spelt.
    assert A_NAME_WITH_MARKS not in part
    assert r"| 1 | Made-up \*top\* \[new\]\_2 | Made-up dress |" in part
    # A bar would end the cell of a table, so it becomes a slash.
    assert A_NAME_WITH_A_BAR not in part
    assert "| 3 | Made-up skirt / long | Made-up trousers |" in part
    assert judged_page.name_on_the_page("A|B") == "A/B"
    assert judged_page.name_on_the_page("<b>bold</b> & `code`") == r"\<b\>bold\</b\> & \`code\`"
    assert judged_page.name_on_the_page(1984) == "1984"
    # dbt keeps a product without a name out of the table. If one came through, the page
    # would say so and would not write "None".
    assert judged_page.name_on_the_page(None) == "(no name)"
    list_of_the_example(small, "Customer D")[4]["colour"] = None
    page = judged_page.render(small, NO_RUN)
    assert "| 5 | Made-up product 4-5 | Made-up sweater | (no name) |" in page
    assert "None" not in part_of(
        in_one_line(page), "## The example customers", "## What the judgement cannot say"
    )


@pytest.mark.parametrize(
    "groups, shown, missing, top",
    [
        (
            tuple(group for group in EXAMPLE_GROUPS if group != NEW),
            "This part shows five customers, each under a neutral label, with the products "
            "of their ranked list for the week from 1 Jul 2020, the first live week.",
            "No customer of the group New bought in that week, so it has no example. | Example |",
            "- Five example customers show what a ranked list looks like, under neutral "
            "labels and with the products by name.",
        ),
        (
            tuple(group for group in EXAMPLE_GROUPS if group not in (NEW, GONE)),
            "This part shows four customers, each under a neutral label,",
            "No customer of the groups New and Gone bought in that week, so they have no "
            "example. | Example |",
            "- Four example customers show what a ranked list looks like,",
        ),
        (
            (REGULAR,),
            "This part shows one customer, under a neutral label, with the products of "
            "their ranked list for the week from 1 Jul 2020, the first live week.",
            "No customer of the groups Frequent, Occasional, New, Slipping away and Gone "
            "bought in that week, so they have no example. | Example |",
            "- One example customer shows what a ranked list looks like, under a neutral "
            "label and with the products by name. The example was picked by a fixed draw "
            "and not for what its list found, so it is no evidence of how good the lists "
            "are.",
        ),
    ],
    ids=["five", "four", "one"],
)
def test_a_group_without_a_buyer_in_the_week_has_no_example(groups, shown, missing, top):
    tables = judged_tables_of(copy.deepcopy(LIVE), example_groups=groups)
    assert len(tables["customer_examples"]) == len(groups)
    part = the_example_customers(tables)
    assert shown in part and missing in part
    # An example keeps the label of its group, so the labels can have a gap.
    labels = [EXAMPLE_LABELS[EXAMPLE_GROUPS.index(group)] for group in groups]
    assert re.findall(r"### (Customer [A-Z])", part) == labels
    assert len(lists_on_the_page(tables)) == len(groups) * LIST_PLACES
    assert ("The list follows." in part) is (len(groups) == 1)
    assert ("The lists follow, one for each example." in part) is (len(groups) > 1)
    assert top in part_of(page_of(tables), "## In short", "## The rules were written first")


def test_the_page_is_written_when_there_is_no_example_at_all():
    tables = judged_tables_of(copy.deepcopy(LIVE), example_groups=())
    assert tables["customer_examples"] == [] and tables["customer_example_lists"] == []
    part = the_example_customers(tables)
    assert (
        "This part has no customer to show: nobody of the groups of the draw bought in the "
        "week from 1 Jul 2020, the first live week. **How they were picked.**"
    ) in part
    assert "### Customer" not in part and "| Example |" not in part
    assert "customer_examples.csv" not in part and "follow" not in part
    assert part.rstrip().endswith("the parts above hold that, for all buyers.")
    top = part_of(page_of(tables), "## In short", "## The rules were written first")
    assert "example" not in top


def an_example(bought: int, hits: int, weeks_before: int = 3, products_before: int = 7) -> dict:
    return {
        "example_label": "Customer B",
        "customer_group": REGULAR,
        "week_start": FIRST_WEEK,
        "weeks_with_a_purchase_before": weeks_before,
        "products_bought_before": products_before,
        "products_bought_in_the_week": bought,
        "ranked_list_hits": hits,
    }


@pytest.mark.parametrize(
    "bought, hits, said",
    [
        (1, 0, "they bought 1 product. It did not stand on their ranked list."),
        (3, 0, "they bought 3 products. None of them stood on their ranked list."),
        (1, 1, "they bought 1 product. It stood on their ranked list: the last column marks it."),
        (
            4,
            4,
            "they bought 4 products. All four stood on their ranked list: the last column "
            "marks them.",
        ),
        (
            2,
            2,
            "they bought 2 products. All two stood on their ranked list: the last column "
            "marks them.",
        ),
        (
            5,
            1,
            "they bought 5 products. One of them stood on their ranked list: the last "
            "column marks it.",
        ),
        (
            5,
            2,
            "they bought 5 products. Two of them stood on their ranked list: the last "
            "column marks them.",
        ),
        (
            30,
            12,
            "they bought 30 products. 12 of them stood on their ranked list: the last "
            "column marks them.",
        ),
    ],
)
def test_the_hits_of_an_example_are_put_into_plain_words(bought, hits, said):
    full = [{}] * LIST_PLACES
    about = judged_page.about_one_example(an_example(bought, hits), full)
    assert about == (
        'Customer B was in the group "Regular" on 1 Jul 2020. In the 52 weeks before, they '
        f"had bought 7 different products, in 3 weeks. In the week of the list {said}"
    )


def test_an_example_with_a_short_list_or_without_earlier_purchases_is_described():
    about = judged_page.about_one_example(an_example(2, 1), [{}] * 5)
    assert about.endswith(
        "One of them stood on their ranked list: the last column marks it. Their list has 5 "
        "products: the sources brought no more candidates that passed the filter."
    )
    assert judged_page.about_one_example(an_example(2, 1), [{}]).endswith(
        "Their list has 1 product: the sources brought no more candidates that passed the filter."
    )
    assert "Their list has" not in judged_page.about_one_example(an_example(2, 1), [{}] * 12)
    nothing_before = judged_page.about_one_example(an_example(1, 0, 0, 0), [{}] * LIST_PLACES)
    assert nothing_before == (
        'Customer B was in the group "Regular" on 1 Jul 2020. They had bought nothing in '
        "the 52 weeks before, so no source knew anything of them, and their ranked list "
        "holds best-sellers of the week only. In the week of the list they bought 1 "
        "product. It did not stand on their ranked list."
    )


def test_the_page_says_how_ordinary_an_example_without_a_hit_is():
    said = "So an example without a hit is the ordinary case."
    # In the small world over half of the buyers have a hit on their ranked list, so the
    # page does not call an example without one the ordinary case.
    tables = judged_tables_of(copy.deepcopy(LIVE))
    assert the_list(tables, RANKED_LIST)["share_of_customer_weeks_with_a_hit"] > 0.5
    assert said not in page_of(tables)
    # Where most buyers have no hit, the page says so with the share, right after the draw.
    tables = judged_tables_of(FEWER)
    assert the_list(tables, RANKED_LIST)["share_of_customer_weeks_with_a_hit"] < 0.5
    assert (
        "So no example was picked because its list looks good. Over the 12 live weeks "
        "together, 58.0% of the buyers had no hit on their ranked list. So an example "
        "without a hit is the ordinary case. **What is shown, and what is not.**"
    ) in the_example_customers(tables)
    # Exactly half is not "most", and nothing is said of a share that is not shown.
    the_list(tables, RANKED_LIST)["share_of_customer_weeks_with_a_hit"] = 0.5
    assert judged_page.an_example_without_a_hit(tables) == ""
    the_list(tables, RANKED_LIST)["share_of_customer_weeks_with_a_hit"] = None
    assert judged_page.an_example_without_a_hit(tables) == ""


# ----------------------------------------------------------------------------------------
# The parts that the page of step 4.2 wrote for its weeks
# ----------------------------------------------------------------------------------------


def test_the_page_says_what_the_three_lists_found(small):
    rows = table_rows(small)
    # Worked out by hand. An ordinary live week has 963 buyers. 174 of them have a hit on
    # the best-seller list, 370 on "Buy again" and 506 on the ranked list. The quiet week
    # has 135 buyers more, of whom nothing is known, and the strong week 100 more who
    # bought a product that only the ranked list holds. Every hit is one product.
    assert "| Best-sellers | 11,791 | 2,088 | 17.7% | 27,127 | 2,088 | 7.7% |" in rows
    assert "| Buy again | 11,791 | 4,440 | 37.7% | 27,127 | 4,440 | 16.4% |" in rows
    assert "| Ranked list | 11,791 | 6,172 | 52.3% | 27,127 | 6,172 | 22.8% |" in rows
    assert "| 1 Jul 2020 | 963 | 18.1% | 38.4% | 52.5% |" in rows
    assert "| 15 Jul 2020 | 1,098 | 15.8% | 33.7% | 46.1% |" in rows
    assert "| 19 Aug 2020 | 1,063 | 16.4% | 34.8% | 57.0% |" in rows
    assert "| 16 Sep 2020 | 963 | 18.1% | 38.4% | 52.5% |" in rows
    first_cells = [row.split("|")[1].strip() for row in rows]
    assert [cell for cell in first_cells if re.fullmatch(r"[0-9]+ [A-Z][a-z]+ 2020", cell)] == [
        charts.day_text(start) for start in THE_WEEKS
    ]
    page = page_of(small)
    assert (
        "The 12 live weeks had 11,791 buyers. All three lists are tried on the same buyers, "
        "so the first column is the same for all. Together the buyers bought 27,127 "
        "products."
    ) in page
    assert (
        "Of all the products that the buyers bought, 22.8% stood on their ranked list, "
        '16.4% on their "Buy again" list and 7.7% on the best-seller list.'
    ) in page
    assert (
        'The ranked list had more buyers with a hit than "Buy again" in 12 of the 12 weeks. '
        "For the ranked list the share of buyers with a hit was highest in the week from 19 "
        "Aug 2020 (57.0%) and lowest in the week from 15 Jul 2020 (46.1%)."
    ) in page
    # 1,035 of the 11,791 buyers had bought nothing in the 52 weeks before.
    assert (
        "For 8.8% of the buyers all three lists hold the same products: the best-sellers of "
        "the week."
    ) in page


# The sentences that the page of step 4.2 writes from its tables. On this page the same
# code writes them from the tables of the live weeks.
SENTENCES_OF_STEP_4_2 = (
    ranked_page.what_the_lists_cover,
    ranked_page.where_the_products_come_from,
    ranked_page.where_the_hits_come_from,
    ranked_page.how_often_a_source_is_right,
    ranked_page.the_new_source,
    ranked_page.what_the_model_leans_on,
    ranked_page.nothing_known,
    ranked_page.a_full_list,
    ranked_page.first_and_last_place,
)


def test_a_sentence_of_step_4_2_is_written_from_the_tables_of_the_live_weeks(small):
    """The first look and the live weeks have other figures, and the page takes the right ones."""
    page = page_of(small)
    view = judged_charts.as_step_4_2_reads(small)
    differ = 0
    for sentence_of in SENTENCES_OF_STEP_4_2:
        now, before = in_one_line(sentence_of(view)), in_one_line(sentence_of(small))
        assert now and now in page, sentence_of.__name__
        if now != before:
            differ += 1
            assert before not in page, sentence_of.__name__
    assert differ >= 7
    # The tables of the first look are not changed by reading the live weeks like them.
    assert view["ranked_lists"] is small["judged_lists"]
    assert small["ranked_lists"] is not small["judged_lists"]
    # The pictures and the links of these parts lead to the tables of this step.
    for heading, next_heading in zip(HEADINGS[6:12], HEADINGS[7:13], strict=True):
        part = part_of(page, heading, next_heading)
        assert "reports/ranked_lists/" not in part and "ranked_lists_" not in part, heading
        assert "reports/judged_lists/" in part, heading


def test_the_page_says_what_the_two_models_lean_on(small):
    leans_on = part_of(page_of(small), "## What the model leans on", "## For whom the lists work")
    assert (
        'The model leans most on the inputs of the group "How the product sells": 33.3% of '
        "what it gained came from them. The single input with the largest share is "
        '"Days since the customer last bought this product", with 17.3%. The model of the '
        "first look leaned most on the same group of inputs and on the same single input. A "
        "large share does not make an input a cause."
    ) in leans_on
    assert "| How the product sells | 8 | 33.8% | 33.3% |" in leans_on
    # Another model of the first look: it gained the most from the first input of the job.
    other_input = list(GAINS)
    other_input[3] = 2_500
    tables = judged_tables_of(copy.deepcopy(LIVE))
    first_look = tables_of(WORLD, EARLIER, NO_CHANNEL_1, BUY_AGAIN, tuple(other_input), SPLITS)
    tables["ranked_lists_inputs"] = first_look["ranked_lists_inputs"]
    now = judged_page.on_top_of(judged_charts.as_step_4_2_reads(tables))
    before = judged_page.on_top_of(tables)
    assert now[1] != before[1]
    said = judged_page.same_as_the_first_look(tables)
    if now[0] == before[0]:
        assert said == (
            "The model of the first look leaned most on the same group of inputs. Its single "
            f'input with the largest share was "{ranked_charts.NAME_OF_AN_INPUT[before[1]]}".'
        )
    else:
        assert said == (
            f'The model of the first look leaned most on the group "{before[0]}", and its '
            "single input with the largest share was "
            f'"{ranked_charts.NAME_OF_AN_INPUT[before[1]]}".'
        )
    assert in_one_line(said) in page_of(tables)
    # Where two inputs are level at the top of one of the models, nothing is said.
    level = list(GAINS)
    level[3] = level[2]
    first_look = tables_of(WORLD, EARLIER, NO_CHANNEL_1, BUY_AGAIN, tuple(level), SPLITS)
    tables["ranked_lists_inputs"] = first_look["ranked_lists_inputs"]
    assert judged_page.same_as_the_first_look(tables) == ""
    assert "The model of the first look leaned" not in page_of(tables)


def test_the_page_says_what_the_model_had_learned_from(small):
    part = part_of(page_of(small), "## What the model had learned from", "## The example customers")
    # Worked out by hand: the model of the live weeks learned from the 28 weeks of the
    # first model, 964 buyers each, and from the 12 weeks of the first look, 11,808 buyers.
    assert (
        "The model is LightGBM, with 300 trees. Before the judgement it learned from the "
        "buyers of the 40 weeks from 25 Sep 2019 to 30 Jun 2020: 38,800 buyers. For them "
        "the three sources brought 1,275,680 candidates that passed the filter, 32.9 for a "
        "buyer on average. 20,180 of the candidates were bought in their week, which is "
        "1.6% of them. The model learned from 145,730 candidates: every one that was "
        "bought, and one in 10 of the others, drawn in a fixed way."
    ) in part
    assert (
        "The buyers of those 40 weeks bought 89,360 products in all, as [the page of step "
        "4.1](simple_lists.md) counted them. 22.6% of them were among the candidates. No "
        "list can show a product that is not a candidate."
    ) in part
    assert (
        "For the 12 live weeks the sources brought 389,332 candidates that passed the "
        "filter, for 11,791 buyers: 33.0 for a buyer on average. The job kept up to 12 of "
        "them for each buyer. It did not read what was bought in those weeks, so it could "
        "not count how many of these candidates were bought."
    ) in part
    model = the_model(small)
    assert model["training_customer_weeks"] == 28 * 964 + 11_808 == 38_800
    assert model["candidates_learned_from"] == 20_180 + (1_275_680 - 20_180) // 10 == 145_730
    # How the judgement was made says the same of the two models.
    made = part_of(page_of(small), "## How the judgement was made", "## What the three lists found")
    assert (
        "For the first look it had learned from 28 weeks. Before the judgement it learned "
        "once more, from the buyers of all 40 weeks before the live weeks: from 25 Sep 2019 "
        "to 30 Jun 2020. The owner of the project chose that, before any list was made."
    ) in made
    assert (
        "The model learned once and was not trained again as the live weeks went by. So a "
        "list of a later live week can use what a customer bought in an earlier live week, "
        "but the model behind it has learned from no live week."
    ) in made


def test_what_the_buyers_of_the_model_bought_is_said_only_if_step_4_1_shows_it(small):
    said = "products in all, as [the page of step 4.1](simple_lists.md) counted them."
    assert said in page_of(small)
    week = small["simple_lists_weekly"][0]["week_start"]
    assert week in WEEKS_OF_THE_MODEL
    for row in small["simple_lists_weekly"]:
        if row["week_start"] == week:
            row["bought_products"] = None
            row["bought_products_on_the_list"] = None
            row["share_of_bought_products_on_the_list"] = None
    assert judged_page.bought_in_the_weeks_of_the_model(small) is None
    page = page_of(small)
    assert said not in page and "The sources set that ceiling" not in page
    assert "Before the judgement it learned from the buyers of the 40 weeks" in page


@pytest.mark.parametrize(
    "ranked, again, said",
    [
        (0.15, 0.1, 'The value of the ranked list is higher than that of "Buy again".'),
        (0.1, 0.15, 'The value of the ranked list is lower than that of "Buy again".'),
        (0.1, 0.1, 'The value of the ranked list is the same as that of "Buy again".'),
    ],
)
def test_the_measure_of_the_competition_is_set_next_to_the_others(small, ranked, again, said):
    the_list(small, RANKED_LIST)["map_at_12"] = ranked
    the_list(small, BUY_AGAIN)["map_at_12"] = again
    assert in_one_line(judged_page.the_measure(small)).count("The value of the ranked list") == 1
    assert said in in_one_line(judged_page.the_measure(small))


def test_the_measure_of_the_live_weeks_is_the_one_worked_out_by_hand(small):
    part = part_of(
        page_of(small), "## The measure of the competition", "## What the model had learned from"
    )
    assert (
        "Over the 12 live weeks together the measure is 0.1417 for the ranked list, 0.1161 "
        'for "Buy again" and 0.0543 for the best-seller list. The value of the ranked list '
        'is higher than that of "Buy again".'
    ) in part
    assert (
        "These values cannot be set next to the leaderboard of the competition. The "
        "competition judged lists for one week that the published data does not hold: the "
        "seven days after its last day. The live weeks are the last 12 weeks that the data "
        "does hold, so they are as close to that week as this data comes, and still they "
        "are other weeks."
    ) in part
    assert "The check of this page does not use it." in part
    # By hand, for the best-seller list. A buyer of whom nothing is known and who bought a
    # best-seller bought two products and has their hit at place 3: one third, halved. A
    # buyer with own products who bought a best-seller has the hit at place 1, and bought
    # 2 to 5 products: 1 divided by that number.
    everybody = together(LIVE)
    measure = sum(
        count * KINDS[kind].precision(BEST_SELLERS) for kind, count in everybody.items()
    ) / sum(everybody.values())
    by_hand = (360 / 6 + 12 * 12 * (3 / 2 + 4 / 3 + 4 / 4 + 1 / 5)) / 11_791
    assert float(measure) == pytest.approx(by_hand)
    assert f"{by_hand:.4f}" == "0.0543"
    # The measure is not shown where a count behind it is not.
    tables = judged_tables_of(HITS_NOT_SHOWN)
    assert "the measure is" not in page_of(tables)


# ----------------------------------------------------------------------------------------
# A figure that is changed on purpose stops the page
# ----------------------------------------------------------------------------------------

# The week that the changes below pick.
WEEK = 3
FROM_THAT_WEEK = "the week from 22 Jul 2020"


def on_the_live_weeks(change: Callable[[dict], None]) -> Callable[[dict], None]:
    """A change that the tests of step 4.2 make to their tables, made to the live weeks.

    Seven tables of this step are read like a table of step 4.2. So a change that is
    written for a table of step 4.2 is made to the table of this step that is read like it.
    """

    def changed(tables: dict) -> None:
        view = judged_charts.as_step_4_2_reads(tables)
        change(view)
        theirs = set(judged_charts.READ_LIKE.values())
        tables.update({name: rows for name, rows in view.items() if name not in theirs})
        tables.update({mine: view[name] for mine, name in judged_charts.READ_LIKE.items()})

    changed.__name__ = change.__name__
    return changed


def share_again(row: dict, share: str, top: str, bottom: str) -> None:
    """Work a share of a changed row out again, so that only one thing about it is wrong."""
    row[share] = row[top] / row[bottom]


def without(rows: list[dict], column: str, value: object) -> list[dict]:
    return [row for row in rows if row[column] != value]


def of_the_replay(tables: dict) -> dict:
    return findings.one(tables["replay_weekly"], "week_start", THE_WEEKS[WEEK])


def of_step_2b_1(tables: dict, group: str) -> dict:
    return findings.one(tables["customer_groups"], "customer_group", group)


def first_model(tables: dict) -> dict:
    return tables["ranked_lists_model"][0]


# The weeks.
def a_live_week_has_only_two_lists(tables: dict) -> None:
    gone = the_week(tables, WEEK, BUY_AGAIN)
    tables["judged_lists_weekly"] = [
        row for row in tables["judged_lists_weekly"] if row is not gone
    ]


def a_live_week_is_missing(tables: dict) -> None:
    tables["judged_lists_weekly"] = without(
        tables["judged_lists_weekly"], "week_start", THE_WEEKS[WEEK]
    )


def the_weeks_start_before_the_live_weeks(tables: dict) -> None:
    for row in tables["judged_lists_weekly"]:
        row["week_start"] -= timedelta(weeks=1)
        row["last_day"] -= timedelta(weeks=1)


def a_live_week_of_eight_days(tables: dict) -> None:
    the_week(tables, WEEK, BUY_AGAIN)["last_day"] += timedelta(days=1)


def a_live_week_with_other_buyers_for_one_list(tables: dict) -> None:
    the_week(tables, WEEK, BEST_SELLERS)["buying_customers"] += 10


def a_live_week_with_other_bought_products_for_one_list(tables: dict) -> None:
    the_week(tables, WEEK, BUY_AGAIN)["bought_products"] += 10


def more_buyers_with_a_hit_than_buyers_in_a_live_week(tables: dict) -> None:
    row = the_week(tables, WEEK, RANKED_LIST)
    row["customers_with_a_hit"] = row["buying_customers"] + 10


def a_weekly_share_that_is_not_its_count(tables: dict) -> None:
    the_week(tables, WEEK, RANKED_LIST)["share_of_customers_with_a_hit"] += 0.01


def a_weekly_share_of_the_products_that_is_not_its_count(tables: dict) -> None:
    the_week(tables, WEEK, BUY_AGAIN)["share_of_bought_products_on_the_list"] += 0.01


def a_weekly_measure_out_of_its_bounds(tables: dict) -> None:
    the_week(tables, WEEK, BEST_SELLERS)["map_at_12"] = 1.5


def a_live_week_that_the_weekly_sales_do_not_know(tables: dict) -> None:
    tables["kpi_weekly"] = without(tables["kpi_weekly"], "week_start", THE_WEEKS[WEEK])


def a_live_week_that_the_replay_does_not_know(tables: dict) -> None:
    tables["replay_weekly"] = without(tables["replay_weekly"], "week_start", THE_WEEKS[WEEK])


def other_buyers_than_the_weekly_sales(tables: dict) -> None:
    findings.one(tables["kpi_weekly"], "week_start", THE_WEEKS[WEEK])["buying_customers"] += 10


def other_buyers_than_the_replay_counted(tables: dict) -> None:
    of_the_replay(tables)["buying_customers"] += 10


def live_weeks_that_do_not_add_up(tables: dict) -> None:
    for name in LISTS:
        row = the_list(tables, name)
        row["customer_weeks"] += 10
        share_again(
            row, "share_of_customer_weeks_with_a_hit", "customer_weeks_with_a_hit", "customer_weeks"
        )


def weeks_ahead_that_the_live_weeks_do_not_count(tables: dict) -> None:
    the_list(tables, RANKED_LIST)["weeks_ahead_of_the_list_to_beat"] = LIVE_WEEKS - 1


# The numbers of own products.
def a_number_of_own_products_is_missing(tables: dict) -> None:
    tables["judged_lists_by_own_products"] = without(
        tables["judged_lists_by_own_products"], "own_products_on_the_list", 5
    )


def a_number_with_other_buyers_for_one_list(tables: dict) -> None:
    the_number(tables, 5, BEST_SELLERS)["customer_weeks"] += 10


def a_share_of_all_buyers_that_is_not_its_count(tables: dict) -> None:
    for name in LISTS:
        the_number(tables, 5, name)["share_of_customer_weeks"] += 0.01


def other_hits_for_buyers_of_whom_nothing_is_known(tables: dict) -> None:
    row = the_number(tables, 0, RANKED_LIST)
    row["customer_weeks_with_a_hit"] -= 10
    row["bought_products_on_the_list"] -= 10
    share_again(
        row, "share_of_customer_weeks_with_a_hit", "customer_weeks_with_a_hit", "customer_weeks"
    )
    share_again(
        row,
        "share_of_bought_products_on_the_list",
        "bought_products_on_the_list",
        "bought_products",
    )


def numbers_that_do_not_add_up(tables: dict) -> None:
    for name in LISTS:
        row = the_number(tables, 5, name)
        row["customer_weeks"] += 10
        share_again(
            row, "share_of_customer_weeks_with_a_hit", "customer_weeks_with_a_hit", "customer_weeks"
        )
        row["share_of_customer_weeks"] = (
            row["customer_weeks"] / the_list(tables, name)["customer_weeks"]
        )


def other_buyers_with_a_score_than_the_replay(tables: dict) -> None:
    of_the_replay(tables)["scored_customers_who_bought"] += 10


def other_buyers_without_a_score_than_the_replay(tables: dict) -> None:
    of_the_replay(tables)["buying_customers_not_scored"] += 10


# The customer groups.
def a_customer_group_is_missing(tables: dict) -> None:
    tables["judged_lists_by_group"] = without(
        tables["judged_lists_by_group"], "customer_group", OCCASIONAL
    )


def two_customer_groups_have_changed_names(tables: dict) -> None:
    for name in LISTS:
        new, back = the_group(tables, NEW, name), the_group(tables, BACK, name)
        new["customer_group"], back["customer_group"] = BACK, NEW


def a_group_that_step_2b_1_does_not_have(tables: dict) -> None:
    of_step_2b_1(tables, REGULAR)["customer_group"] = "Another group"


def a_number_of_a_group_with_two_names(tables: dict) -> None:
    the_group(tables, REGULAR, BEST_SELLERS)["customer_group"] = "Another group"


def a_group_with_other_buyers_for_one_list(tables: dict) -> None:
    the_group(tables, REGULAR, BEST_SELLERS)["customer_weeks"] += 10


def a_share_of_a_group_that_is_not_its_count(tables: dict) -> None:
    the_group(tables, REGULAR, RANKED_LIST)["share_of_customer_weeks_with_a_hit"] += 0.01


def a_share_of_the_buyers_in_a_group_that_is_not_its_count(tables: dict) -> None:
    for name in LISTS:
        the_group(tables, REGULAR, name)["share_of_customer_weeks"] += 0.01


def a_measure_of_a_group_out_of_its_bounds(tables: dict) -> None:
    the_group(tables, REGULAR, BUY_AGAIN)["map_at_12"] = 1.5


def more_customers_of_a_group_than_buyers(tables: dict) -> None:
    buyers = the_group(tables, REGULAR, RANKED_LIST)["customer_weeks"]
    of_step_2b_1(tables, REGULAR)["customers_who_bought_afterwards"] = buyers + 10


def more_buyers_of_a_group_than_its_customers_can_be(tables: dict) -> None:
    buyers = the_group(tables, REGULAR, RANKED_LIST)["customer_weeks"]
    of_step_2b_1(tables, REGULAR)["customers_who_bought_afterwards"] = buyers // LIVE_WEEKS - 10


def groups_that_do_not_add_up(tables: dict) -> None:
    for name in LISTS:
        row = the_group(tables, REGULAR, name)
        row["customer_weeks"] += 10
        share_again(
            row, "share_of_customer_weeks_with_a_hit", "customer_weeks_with_a_hit", "customer_weeks"
        )
        row["share_of_customer_weeks"] = (
            row["customer_weeks"] / the_list(tables, name)["customer_weeks"]
        )


# The model of the live weeks.
def two_rows_about_the_model(tables: dict) -> None:
    tables["judged_lists_model"] = tables["judged_lists_model"] * 2


def another_number_of_trees(tables: dict) -> None:
    the_model(tables)["trees"] -= 1


def the_model_learned_from_other_weeks(tables: dict) -> None:
    the_model(tables)["first_training_week"] += timedelta(weeks=1)


def the_model_learned_from_the_weeks_of_the_first_look_only(tables: dict) -> None:
    the_model(tables).update(
        {
            "last_training_week": first_model(tables)["last_training_week"],
            "training_weeks": first_model(tables)["training_weeks"],
        }
    )


def lists_for_other_weeks(tables: dict) -> None:
    the_model(tables)["list_weeks"] = LIVE_WEEKS - 1


def the_model_learned_from_a_live_week(tables: dict) -> None:
    # The page asks for the 40 weeks by name first, so this is caught there.
    the_model(tables)["last_training_week"] = THE_WEEKS[0]


def more_candidates_bought_than_learned_from(tables: dict) -> None:
    model = the_model(tables)
    model["training_candidates_bought"] = model["candidates_learned_from"] + 10


def more_candidates_than_the_sources_can_bring(tables: dict) -> None:
    model = the_model(tables)
    model["training_candidates"] = (
        judged_page.MOST_CANDIDATES * model["training_customer_weeks"] + 1
    )


def more_candidates_of_the_lists_than_the_sources_can_bring(tables: dict) -> None:
    model = the_model(tables)
    model["candidates_of_the_lists"] = (
        judged_page.MOST_CANDIDATES * model["customer_weeks_with_a_list"] + 1
    )


def a_buyer_without_a_list(tables: dict) -> None:
    the_model(tables)["customer_weeks_with_a_list"] -= 10


def more_products_on_the_lists_than_candidates(tables: dict) -> None:
    model = the_model(tables)
    model["candidates_of_the_lists"] = LIST_PLACES * model["customer_weeks_with_a_list"] - 10


def a_week_of_the_model_that_step_4_1_did_not_try(tables: dict) -> None:
    # One of the weeks that only the model of the live weeks learned from.
    tables["simple_lists_weekly"] = without(
        tables["simple_lists_weekly"], "week_start", WEEKS_OF_THE_MODEL[-2]
    )


def the_model_learned_from_other_buyers_than_step_4_1_counted(tables: dict) -> None:
    the_model(tables)["training_customer_weeks"] += 10


def more_candidates_bought_than_products_were_bought(tables: dict) -> None:
    model = the_model(tables)
    model["training_candidates_bought"] = judged_page.bought_in_the_weeks_of_the_model(tables) + 10
    assert model["training_candidates_bought"] <= model["candidates_learned_from"]


# The first look of step 4.2.
def the_first_look_tried_other_lists(tables: dict) -> None:
    findings.one(tables["ranked_lists"], "list_name", BEST_SELLERS)["list_name"] = "Another list"


def another_list_to_beat_in_the_first_look(tables: dict) -> None:
    for row in tables["ranked_lists"]:
        if row["list_name"] != RANKED_LIST:
            row["is_the_list_to_beat"] = row["list_name"] == BEST_SELLERS


def a_first_look_that_reaches_into_the_live_weeks(tables: dict) -> None:
    for row in tables["ranked_lists_weekly"]:
        row["week_start"] += timedelta(weeks=1)
        row["last_day"] += timedelta(weeks=1)


def two_rows_about_the_first_model(tables: dict) -> None:
    tables["ranked_lists_model"] = tables["ranked_lists_model"] * 2


def a_first_model_that_learned_from_as_many_weeks(tables: dict) -> None:
    first_model(tables).update(
        {
            "last_training_week": the_model(tables)["last_training_week"],
            "training_weeks": the_model(tables)["training_weeks"],
        }
    )


def a_first_model_of_another_kind(tables: dict) -> None:
    first_model(tables)["model"] = "Another model"


def a_first_model_with_other_trees(tables: dict) -> None:
    first_model(tables)["trees"] += 100


def the_two_models_are_told_other_things(tables: dict) -> None:
    tables["ranked_lists_inputs"][0]["input_name"] = "an input of yesterday"


# The example customers.
EXAMPLE = "Customer B"


def seven_example_customers(tables: dict) -> None:
    tables["customer_examples"].append(
        {**the_example(tables, EXAMPLE), "example_order": 7, "example_label": "Customer G"}
    )


def two_examples_with_one_number(tables: dict) -> None:
    the_example(tables, "Customer F")["example_order"] = 2


def a_list_without_its_example(tables: dict) -> None:
    tables["customer_examples"] = without(tables["customer_examples"], "example_label", EXAMPLE)


def an_example_with_a_label_that_is_not_neutral(tables: dict) -> None:
    the_example(tables, EXAMPLE)["example_label"] = "The best customer"


def an_example_with_the_label_of_another_number(tables: dict) -> None:
    the_example(tables, EXAMPLE)["example_label"] = "Customer E"


def an_example_from_another_group(tables: dict) -> None:
    the_example(tables, EXAMPLE).update(
        {"customer_group": BACK, "group_order": GROUPS.index(BACK) + 1}
    )


def an_example_of_another_week(tables: dict) -> None:
    the_example(tables, EXAMPLE)["week_start"] += timedelta(weeks=1)


def an_example_who_bought_nothing_in_the_week(tables: dict) -> None:
    the_example(tables, EXAMPLE).update({"products_bought_in_the_week": 0, "ranked_list_hits": 0})
    for row in list_of_the_example(tables, EXAMPLE):
        row["was_bought"] = False


def an_example_with_more_hits_than_products_bought(tables: dict) -> None:
    example = the_example(tables, EXAMPLE)
    example["best_seller_hits"] = example["products_bought_in_the_week"] + 1


def an_example_with_more_hits_than_places(tables: dict) -> None:
    the_example(tables, EXAMPLE).update(
        {"products_bought_in_the_week": 20, "buy_again_hits": LIST_PLACES + 1}
    )


def a_frequent_example_who_bought_in_few_weeks(tables: dict) -> None:
    the_example(tables, "Customer A")["weeks_with_a_purchase_before"] = 5


def a_regular_example_who_bought_in_many_weeks(tables: dict) -> None:
    the_example(tables, EXAMPLE)["weeks_with_a_purchase_before"] = 12


def a_gone_example_who_bought_in_the_year_before(tables: dict) -> None:
    the_example(tables, "Customer F").update(
        {"weeks_with_a_purchase_before": 1, "products_bought_before": 1}
    )


def an_example_with_weeks_before_and_no_products(tables: dict) -> None:
    the_example(tables, EXAMPLE)["products_bought_before"] = 0


def a_gap_in_the_list_of_an_example(tables: dict) -> None:
    gone = list_of_the_example(tables, EXAMPLE)[3]
    assert not gone["was_bought"]
    tables["customer_example_lists"] = [
        row for row in tables["customer_example_lists"] if row is not gone
    ]


def an_example_without_a_list(tables: dict) -> None:
    the_example(tables, EXAMPLE)["ranked_list_hits"] = 0
    tables["customer_example_lists"] = without(
        tables["customer_example_lists"], "example_label", EXAMPLE
    )


def a_list_of_thirteen_products(tables: dict) -> None:
    last = list_of_the_example(tables, EXAMPLE)[-1]
    tables["customer_example_lists"].append({**last, "place": LIST_PLACES + 1})


def a_place_of_a_list_with_another_label(tables: dict) -> None:
    list_of_the_example(tables, EXAMPLE)[2]["example_label"] = "Customer A"


def a_product_from_a_source_that_is_not_one_of_the_three(tables: dict) -> None:
    list_of_the_example(tables, EXAMPLE)[2]["source_name"] = "Another source"


def a_source_with_the_number_of_another(tables: dict) -> None:
    list_of_the_example(tables, EXAMPLE)[2]["source_order"] = 3


def hits_that_the_list_does_not_mark(tables: dict) -> None:
    the_example(tables, EXAMPLE)["ranked_list_hits"] += 1


def more_own_products_on_a_list_than_were_bought_before(tables: dict) -> None:
    # Customer E had bought three different products before, and all three are on the list.
    assert the_example(tables, "Customer E")["products_bought_before"] == 3
    the_example(tables, "Customer E")["products_bought_before"] = 2


def an_example_without_earlier_purchases_with_another_list(tables: dict) -> None:
    the_example(tables, "Customer F")["buy_again_hits"] = 0


# The changes that the tests of step 4.2 make to a table that this step reads in the same
# way: the three lists over all weeks, the places, the sources and the inputs. The page of
# this step has to stop at each of them, with the sentence of the page of step 4.2.
OF_STEP_4_2 = {change.__name__: (change, sentence) for change, sentence in test_ranked_page.CHANGES}
READ_LIKE_STEP_4_2 = (
    "a_list_is_missing",
    "two_lists_have_changed_names",
    "no_list_is_the_list_to_beat",
    "both_simple_lists_are_the_list_to_beat",
    "the_ranked_list_is_the_list_to_beat",
    "another_list_to_beat_than_step_4_1_named",
    "another_number_of_weeks",
    "the_lists_have_other_buyers",
    "the_lists_have_other_bought_products",
    "more_buyers_with_a_hit_than_buyers",
    "a_share_of_the_buyers_that_is_not_its_count",
    "a_share_of_the_products_that_is_not_its_count",
    "more_products_on_the_list_than_were_bought",
    "fewer_products_on_the_list_than_buyers_with_a_hit",
    "more_than_twelve_products_on_the_list_of_a_buyer",
    "fewer_bought_products_than_buyers",
    "a_measure_above_its_highest_value",
    "a_measure_below_its_lowest_value",
    "the_list_to_beat_is_ahead_of_itself",
    "more_weeks_ahead_than_weeks",
    "no_weeks_ahead_for_a_list_that_is_not_the_list_to_beat",
    "a_place_is_missing",
    "a_place_with_other_buyers",
    "a_share_of_a_place_that_is_not_its_count",
    "more_buyers_bought_a_place_than_there_are",
    "places_that_do_not_add_up",
    "a_source_is_missing_at_a_place",
    "the_sources_in_another_order",
    "a_source_with_other_lists",
    "a_share_of_a_source_that_is_not_its_count",
    "a_share_bought_from_a_source_that_is_not_its_count",
    "more_bought_than_stood_at_a_place_of_a_source",
    "more_products_than_lists_at_a_place",
    "a_gap_in_the_lists",
    "sources_that_do_not_add_up_to_the_place",
    "an_input_is_missing",
    "a_gap_in_the_numbers_of_the_inputs",
    "an_input_that_the_page_has_no_words_for",
    "a_group_with_two_names",
    "two_groups_with_one_name",
    "a_group_without_its_number",
    "an_input_away_from_its_group",
    "a_gain_without_a_split",
    "a_negative_gain",
    "a_share_of_the_splits_that_is_not_its_figure",
    "a_share_of_the_gain_that_is_not_its_figure",
    "a_share_that_is_missing",
)

ABOUT_B = f": {EXAMPLE}"
# Each change with a part of the sentence that the tables no longer support.
CHANGES: list[tuple[Callable[[dict], None], str]] = [
    *[
        (on_the_live_weeks(OF_STEP_4_2[name][0]), OF_STEP_4_2[name][1])
        for name in READ_LIKE_STEP_4_2
    ],
    (a_live_week_has_only_two_lists, "Every live week has one row for each list"),
    (a_live_week_is_missing, "The weeks of the lists are the 12 live weeks"),
    (the_weeks_start_before_the_live_weeks, "The weeks of the lists are the 12 live weeks"),
    (a_live_week_of_eight_days, f"A week has seven days: {FROM_THAT_WEEK}"),
    (
        a_live_week_with_other_buyers_for_one_list,
        f"All three lists have the same buyers in {FROM_THAT_WEEK}",
    ),
    (
        a_live_week_with_other_bought_products_for_one_list,
        f"All three lists have the same buyers in {FROM_THAT_WEEK}",
    ),
    (
        more_buyers_with_a_hit_than_buyers_in_a_live_week,
        f"No more buyers have a hit than there are: Ranked list, {FROM_THAT_WEEK}",
    ),
    (
        a_weekly_share_that_is_not_its_count,
        f"the buyers with a hit of Ranked list in {FROM_THAT_WEEK}",
    ),
    (
        a_weekly_share_of_the_products_that_is_not_its_count,
        f"the bought products on the list of Buy again in {FROM_THAT_WEEK}",
    ),
    (
        a_weekly_measure_out_of_its_bounds,
        f"The measure of the competition lies within its bounds: Best-sellers, {FROM_THAT_WEEK}",
    ),
    (a_live_week_that_the_weekly_sales_do_not_know, f"The weekly sales know {FROM_THAT_WEEK}"),
    (
        a_live_week_that_the_replay_does_not_know,
        f"The replay of step 2.3 knows {FROM_THAT_WEEK}",
    ),
    (
        other_buyers_than_the_weekly_sales,
        f"The buyers are the buyers of the weekly sales in {FROM_THAT_WEEK}",
    ),
    (
        other_buyers_than_the_replay_counted,
        f"The buyers are the buyers that the replay of step 2.3 counted in {FROM_THAT_WEEK}",
    ),
    (
        live_weeks_that_do_not_add_up,
        "The live weeks add up to all weeks together: customer_weeks of Best-sellers",
    ),
    (
        weeks_ahead_that_the_live_weeks_do_not_count,
        "The weeks in which a list is ahead are counted from the live weeks: Ranked list",
    ),
    (
        a_number_of_own_products_is_missing,
        "The buyers of the live weeks are sorted by 0 to 12 own products, with one row for "
        "each list",
    ),
    (
        a_number_with_other_buyers_for_one_list,
        "All three lists have the same buyers in the live weeks: 5 own products",
    ),
    (a_share_of_all_buyers_that_is_not_its_count, "the buyers of Best-sellers, 5 own products"),
    (
        other_hits_for_buyers_of_whom_nothing_is_known,
        "For buyers of the live weeks without an own product every list holds the "
        "best-sellers: customer_weeks_with_a_hit of Ranked list",
    ),
    (
        numbers_that_do_not_add_up,
        "The numbers of own products add up to all buyers of the live weeks: customer_weeks "
        "of Best-sellers",
    ),
    (
        other_buyers_with_a_score_than_the_replay,
        "The buyers with an own product are the buyers with a score of the replay",
    ),
    (
        other_buyers_without_a_score_than_the_replay,
        "The buyers without an own product are the buyers without a score of the replay",
    ),
    (
        a_customer_group_is_missing,
        "The buyers of the live weeks are sorted by the customer groups of step 2B.1, in "
        "their order, with one row for each list",
    ),
    (
        two_customer_groups_have_changed_names,
        "The buyers of the live weeks are sorted by the customer groups of step 2B.1, in "
        "their order, with one row for each list",
    ),
    (
        a_group_that_step_2b_1_does_not_have,
        "The table of step 2B.1 has the same customer groups",
    ),
    (
        a_number_of_a_group_with_two_names,
        "A number of a group has one name: the group Regular",
    ),
    (
        a_group_with_other_buyers_for_one_list,
        "All three lists have the same buyers in a customer group: the group Regular",
    ),
    (
        a_share_of_a_group_that_is_not_its_count,
        "the buyers with a hit of Ranked list, the group Regular",
    ),
    (
        a_share_of_the_buyers_in_a_group_that_is_not_its_count,
        "the buyers of Best-sellers, the group Regular",
    ),
    (
        a_measure_of_a_group_out_of_its_bounds,
        "The measure of the competition lies within its bounds: Buy again, the group Regular",
    ),
    (
        more_customers_of_a_group_than_buyers,
        "The buyers of a customer group fit the customers of the group who bought in the "
        "live weeks, as step 2B.1 counted them: the group Regular",
    ),
    (
        more_buyers_of_a_group_than_its_customers_can_be,
        "The buyers of a customer group fit the customers of the group who bought in the "
        "live weeks, as step 2B.1 counted them: the group Regular",
    ),
    (
        groups_that_do_not_add_up,
        "The customer groups add up to all buyers of the live weeks: customer_weeks of "
        "Best-sellers",
    ),
    (two_rows_about_the_model, "The table about the model has one row"),
    (another_number_of_trees, "The model behind the live lists has 300 trees"),
    (
        the_model_learned_from_other_weeks,
        "The model learned from the 40 weeks before the live weeks",
    ),
    (
        the_model_learned_from_the_weeks_of_the_first_look_only,
        "The model learned from the 40 weeks before the live weeks",
    ),
    (
        the_model_learned_from_a_live_week,
        "The model learned from the 40 weeks before the live weeks",
    ),
    (lists_for_other_weeks, "The lists are made for the 12 live weeks"),
    (
        more_candidates_bought_than_learned_from,
        "The model behind the live lists learned from some of the candidates, and from "
        "every one that was bought",
    ),
    (
        more_candidates_than_the_sources_can_bring,
        "The model behind the live lists learned from some of the candidates, and from "
        "every one that was bought",
    ),
    (
        more_candidates_of_the_lists_than_the_sources_can_bring,
        "A buyer of a live week has at most 60 candidates",
    ),
    (a_buyer_without_a_list, "Every buyer of the live weeks has a list"),
    (
        more_products_on_the_lists_than_candidates,
        "Every product on a list of a live week is one of the candidates of the lists",
    ),
    (
        a_week_of_the_model_that_step_4_1_did_not_try,
        "Step 4.1 tried its lists on every week that the model of the live lists learned from",
    ),
    (
        the_model_learned_from_other_buyers_than_step_4_1_counted,
        "The model of the live lists learned from the buyers that step 4.1 counted",
    ),
    (
        more_candidates_bought_than_products_were_bought,
        "No more candidates were bought than products were bought in the weeks of the model "
        "of the live lists",
    ),
    (the_first_look_tried_other_lists, "The first look of step 4.2 tried the same three lists"),
    (
        another_list_to_beat_in_the_first_look,
        "The list to beat is the one of the first look of step 4.2",
    ),
    (
        a_first_look_that_reaches_into_the_live_weeks,
        "The weeks of the first look of step 4.2 lie before the live weeks",
    ),
    (two_rows_about_the_first_model, "The table about the first model has one row"),
    (
        a_first_model_that_learned_from_as_many_weeks,
        "The model of the live lists learned from the weeks of the first model and from more "
        "weeks after them",
    ),
    (
        a_first_model_of_another_kind,
        "The model of the live lists is of the kind of the first model",
    ),
    (
        a_first_model_with_other_trees,
        "The model of the live lists is of the kind of the first model",
    ),
    (
        the_two_models_are_told_other_things,
        "The model of the live lists is told what the first model was told",
    ),
    (
        seven_example_customers,
        "There are at most 6 example customers, each with a number of its own",
    ),
    (
        two_examples_with_one_number,
        "There are at most 6 example customers, each with a number of its own",
    ),
    (a_list_without_its_example, "Every list of an example belongs to an example customer"),
    (
        an_example_with_a_label_that_is_not_neutral,
        f"An example customer has the neutral label of its number{ABOUT_B}",
    ),
    (
        an_example_with_the_label_of_another_number,
        f"An example customer has the neutral label of its number{ABOUT_B}",
    ),
    (
        an_example_from_another_group,
        f"An example customer comes from the group of its number{ABOUT_B}",
    ),
    (
        an_example_of_another_week,
        f"An example customer is a buyer of the first live week{ABOUT_B}",
    ),
    (
        an_example_who_bought_nothing_in_the_week,
        f"An example customer bought in the week of the list{ABOUT_B}",
    ),
    (
        an_example_with_more_hits_than_products_bought,
        f"An example has no more hits than products bought or places{ABOUT_B}",
    ),
    (
        an_example_with_more_hits_than_places,
        f"An example has no more hits than products bought or places{ABOUT_B}",
    ),
    (
        a_frequent_example_who_bought_in_few_weeks,
        "What an example customer bought before fits the group: Customer A",
    ),
    (
        a_regular_example_who_bought_in_many_weeks,
        f"What an example customer bought before fits the group{ABOUT_B}",
    ),
    (
        a_gone_example_who_bought_in_the_year_before,
        "What an example customer bought before fits the group: Customer F",
    ),
    (
        an_example_with_weeks_before_and_no_products,
        f"What an example customer bought before fits the group{ABOUT_B}",
    ),
    (
        a_gap_in_the_list_of_an_example,
        f"The list of an example has the places from 1 on without a gap{ABOUT_B}",
    ),
    (
        an_example_without_a_list,
        f"The list of an example has the places from 1 on without a gap{ABOUT_B}",
    ),
    (
        a_list_of_thirteen_products,
        f"The list of an example has the places from 1 on without a gap{ABOUT_B}",
    ),
    (
        a_place_of_a_list_with_another_label,
        f"The list of an example carries the label of the example{ABOUT_B}",
    ),
    (
        a_product_from_a_source_that_is_not_one_of_the_three,
        f"Every product on the list of an example has one of the three sources{ABOUT_B}",
    ),
    (
        a_source_with_the_number_of_another,
        f"Every product on the list of an example has one of the three sources{ABOUT_B}",
    ),
    (
        hits_that_the_list_does_not_mark,
        f"The hits of an example are the products that its list marks as bought{ABOUT_B}",
    ),
    (
        more_own_products_on_a_list_than_were_bought_before,
        "No more products of an example are bought before than the customer bought before: "
        "Customer E",
    ),
    (
        an_example_without_earlier_purchases_with_another_list,
        "An example who bought nothing before has the best-sellers on every list: Customer F",
    ),
]


@pytest.mark.parametrize(
    "change, sentence", CHANGES, ids=[change.__name__ for change, _ in CHANGES]
)
def test_a_sentence_that_is_no_longer_true_stops_the_page(small, change, sentence):
    judged_page.render(small, NO_RUN)
    change(small)
    with pytest.raises(FindingsError) as stopped:
        judged_page.render(small, NO_RUN)
    assert str(stopped.value).startswith("The tables no longer support this sentence: ")
    assert sentence in str(stopped.value)


def test_the_changes_are_126_and_each_has_a_name_of_its_own():
    assert len(CHANGES) == len({change.__name__ for change, _ in CHANGES}) == 126
    # 47 of them are changes of the tests of step 4.2, made to the tables of the live weeks.
    assert len(READ_LIKE_STEP_4_2) == len(set(READ_LIKE_STEP_4_2)) == 47


def test_two_figures_that_differ_in_the_last_digits_are_the_same_figure(small):
    """BigQuery and the page divide in their own ways, so the last digits can differ."""
    page = judged_page.render(small, NO_RUN)
    for table_set in (RANKED_LISTS, JUDGED_LISTS):
        for table in table_set.tables:
            for row in small[table.name]:
                for column, value in row.items():
                    if isinstance(value, float) and column.startswith("share"):
                        row[column] = value * (1 + 1e-13)
    assert judged_page.render(small, NO_RUN) == page


def test_the_tables_of_the_made_up_world_pass_what_the_page_asks_of_them(made_up):
    judged_page.check_the_tables(made_up)


# ----------------------------------------------------------------------------------------
# What the judgement cannot say
# ----------------------------------------------------------------------------------------


def about_the_year(tables: dict) -> str:
    cannot = part_of(
        page_of(tables),
        "## What the judgement cannot say",
        "## What the owner of the project can change",
    )
    start = cannot.index("**How the lists do in an ordinary year.**")
    return cannot[start : cannot.index("- **How the lists do on weeks that nothing was known")]


@pytest.mark.parametrize(
    "without_channel_1, said, bands",
    [
        # As in the real data: five weeks in the spring, before the live weeks.
        (
            NO_CHANNEL_1,
            "Nothing was sold through sales channel 1 from 25 Mar 2020 to 28 Apr 2020. Five "
            "of the 40 weeks that the model learned from lie in that time. The pairs of "
            '"Bought together" are counted over the 13 weeks before a week, and for the '
            "first four of the 12 live weeks a part of those 13 weeks falls into that time.",
            [],
        ),
        (
            (THE_WEEKS[2], THE_WEEKS[3]),
            "Nothing was sold through sales channel 1 from 15 Jul 2020 to 28 Jul 2020. Two "
            'of the 12 live weeks lie in that time. The pairs of "Bought together" are '
            "counted over the 13 weeks before a week, and for the last nine of the 12 live "
            "weeks a part of those 13 weeks falls into that time.",
            [(THE_WEEKS[2], THE_WEEKS[3] + timedelta(days=6))],
        ),
        (
            (WEEKS_OF_THE_MODEL[-1], THE_WEEKS[0]),
            "Nothing was sold through sales channel 1 from 24 Jun 2020 to 7 Jul 2020. The "
            "first of the 12 live weeks lies in that time. The last of the 40 weeks that "
            'the model learned from lies in that time. The pairs of "Bought together" are '
            "counted over the 13 weeks before a week, and for all of the 12 live weeks a "
            "part of those 13 weeks falls into that time.",
            [(THE_WEEKS[0], THE_WEEKS[0] + timedelta(days=6))],
        ),
    ],
    ids=["in the spring", "two live weeks", "around the first live week"],
)
def test_the_page_says_what_the_time_without_channel_1_means(without_channel_1, said, bands):
    tables = judged_tables_of(copy.deepcopy(LIVE), without_channel_1=without_channel_1)
    assert about_the_year(tables).strip() == (
        "**How the lists do in an ordinary year.** The live weeks are 12 weeks of one "
        f"summer. {said} [The findings page](findings.md) shows how unusual that year was."
    )
    # The chart of the weeks marks only what lies in the live weeks.
    assert judged_charts.weeks_without_channel_1(tables) == bands


def test_a_year_in_which_channel_1_always_sold_is_still_no_ordinary_year():
    tables = judged_tables_of(copy.deepcopy(LIVE), without_channel_1=())
    assert about_the_year(tables).strip() == (
        "**How the lists do in an ordinary year.** The live weeks are 12 weeks of one "
        "summer, in a year that was no ordinary one. [The findings page](findings.md) shows "
        "how unusual that year was."
    )


def test_the_page_says_what_the_judgement_cannot_say(small):
    cannot = part_of(
        page_of(small),
        "## What the judgement cannot say",
        "## What the owner of the project can change",
    )
    for limit in (
        "**Whether a list makes anybody buy.** A hit is not an effect. Nobody was shown a list,",
        "**Anything about customers who did not buy.** Only buyers get a list here and only "
        "buyers are judged, and the model learned from buyers only.",
        "**How the lists do on weeks that nothing was known of.** No list of products had "
        "been tried on the live weeks, but who bought in them had been looked at in earlier "
        "steps, and this step was designed by somebody who knew that.",
        "**How a list would do that is kept up to date.** The model learned once, before "
        "the live weeks. By the last live week it had learned nothing from the 11 weeks "
        "before, and the customer group of a buyer was 11 weeks old.",
        "**How likely a customer is to buy a product.** The number of the model is an order "
        "of a customer's candidates and not a chance.",
        "**That two products were bought in one basket.** The data has no order number.",
        "**Whether a product could still be bought, or was sent back.** The data holds no "
        "stock and no returns. It holds purchases only, never what a customer looked at.",
        "**Anything about customers from the examples.** An example is one customer in one "
        "week, picked by a draw.",
    ):
        assert limit in cannot
    assert cannot.count("- **") == 9
    # The owner's choices are named, and so is what comes next.
    page = page_of(small)
    assert (
        "**What the model learns from before the judgement.** The owner chose all 40 weeks "
        "before the live weeks. The other way was the model of the first look as it was."
    ) in page
    assert (
        "**Everything about the example customers.** How many there are, which groups they "
        "come from, how they are drawn and what is shown of them. Less can be shown at any "
        "time."
    ) in page
    assert (
        "Stage 4 ends with this step. [The walkthrough of stage 4](walkthroughs/stage_4.md) "
        "sums up its three steps. Stage 3, the question of who really needs a discount, is "
        "on hold: the owner of the project decided that the product suggestions come first "
        "and the discount part later. What is built next is the owner's choice."
    ) in page


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def test_every_chart_can_be_drawn(made_up, small, tmp_path):
    for name, tables in (("made_up", made_up), ("small", small)):
        drawn = judged_charts.draw_all(tables, tmp_path / name)
        assert [path.stem for path in drawn] == [chart.__name__ for chart in judged_charts.CHARTS]
        for path in drawn:
            assert path.read_bytes().startswith(PNG_START)
            width, height = width_and_height(path)
            assert width == round(charts.WIDTH * charts.DPI)
            # The chart of the inputs has a bar for each of the 22 inputs, so it is the
            # highest chart of the page. The chart by customer group has eight rows.
            if path.stem == "what_the_judged_model_leans_on":
                assert 1400 < height < 1800
            elif path.stem == "judged_lists_by_group":
                assert 800 < height < 1100
            else:
                assert 400 < height < 1000
        # Drawn twice from the same tables, a picture is the same file.
        again = judged_charts.draw_all(tables, tmp_path / name / "again")
        for picture, same_picture in zip(drawn, again, strict=True):
            assert picture.read_bytes() == same_picture.read_bytes()


def test_the_charts_can_be_drawn_when_figures_are_left_empty(small, tmp_path):
    judged_charts.draw_all(small, tmp_path / "all shown")
    for world, higher in (
        # Nobody is in a group: a row without dots and with the words "no buyers", and
        # nothing is hidden.
        (NOBODY_IS_BACK, ()),
        # Five buyers are in a group and have two own products: both counts are hidden.
        (FIVE_ARE_BACK, ("judged_lists_by_group", "judged_lists_by_own_products")),
        (
            HITS_NOT_SHOWN,
            (
                "judged_lists_by_week",
                "judged_lists_by_group",
                "judged_lists_by_own_products",
                "judged_lists_by_place",
            ),
        ),
    ):
        folder = tmp_path / str(len(higher))
        tables = judged_tables_of(world)
        assert len(judged_charts.draw_all(tables, folder)) == len(judged_charts.CHARTS)
        # A picture with one more line of words under it is higher than one without.
        for chart in judged_charts.CHARTS:
            with_a_line = width_and_height(folder / f"{chart.__name__}.png")[1]
            without_one = width_and_height(tmp_path / "all shown" / f"{chart.__name__}.png")[1]
            assert (with_a_line > without_one) is (chart.__name__ in higher), chart.__name__
            assert with_a_line >= without_one


def test_a_row_without_a_dot_is_explained_only_if_it_hides_a_count(made_up, small):
    hidden = ranked_charts.a_count_is_not_shown
    column = "customer_weeks_with_a_hit"
    assert not hidden(judged_charts.by_group(small), column)
    # A group that nobody is in has nothing to count, and nothing is hidden there.
    nobody = judged_charts.by_group(judged_tables_of(NOBODY_IS_BACK))
    assert nobody[GROUPS.index(BACK)][RANKED_LIST]["customer_weeks"] == 0
    assert nobody[GROUPS.index(BACK)][RANKED_LIST]["share_of_customer_weeks_with_a_hit"] is None
    assert not hidden(nobody, column)
    # A group of five buyers is hidden, and the chart says what a row without a dot means.
    assert hidden(judged_charts.by_group(judged_tables_of(FIVE_ARE_BACK)), column)
    assert hidden(judged_charts.by_group(judged_tables_of(HITS_NOT_SHOWN)), column)
    # The made-up world has groups of a few customers.
    assert hidden(judged_charts.by_group(made_up), column)
    assert judged_charts.A_DOT_IS_NOT_SHOWN == (
        "A row without a dot: the figure rests on a count of 1 to 9 customers and is not shown."
    )
    assert judged_charts.NO_BUYERS == "no buyers"
    # The lines of the other charts are those of step 4.2, read from the live weeks.
    assert hidden(judged_charts.weeks(judged_tables_of(HITS_NOT_SHOWN)), "customers_with_a_hit")
    assert not hidden(judged_charts.weeks(small), "customers_with_a_hit")
    assert not judged_charts.a_source_is_not_shown(small, "customer_weeks_with_the_source")
    the_source(small, 4, BOUGHT_TOGETHER)["customer_weeks_with_the_source"] = None
    assert judged_charts.a_source_is_not_shown(small, "customer_weeks_with_the_source")


def test_dots_that_lie_on_each_other_are_explained(small):
    like_one = judged_charts.dots_that_look_like_one
    # On a scale that ends at 60 percent, two dots less than 0.36 points apart look like one.
    assert like_one([10.0, 10.2, 50.0], 60)
    assert like_one([50.0, 10.2, 10.0], 60)
    assert like_one([21.1, 21.1, 21.1], 60)
    assert not like_one([10.0, 10.4, 50.0], 60)
    assert not like_one([10.0, 11.0, 50.0], 60)
    assert not like_one([10.0], 60) and not like_one([], 60)
    # In the small world all three lists hold the best-sellers for the buyers who are
    # "Gone", so their three dots are one dot, and the chart says so.
    gone = judged_charts.by_group(small)[GROUPS.index(GONE)]
    assert len({gone[name]["share_of_customer_weeks_with_a_hit"] for name in LISTS}) == 1
    assert judged_charts.DOTS_LIE_ON_EACH_OTHER == (
        "Fewer than three dots in a row: lists with nearly the same share lie on each "
        "other. The table on the page has every figure."
    )


def test_a_colour_means_the_same_list_as_on_the_pages_before():
    assert judged_charts.COLOUR is ranked_charts.COLOUR
    assert judged_charts.COLOUR == {
        BEST_SELLERS: charts.ORANGE,
        BUY_AGAIN: charts.BLUE,
        RANKED_LIST: ranked_charts.GREEN,
    }
    assert list(judged_charts.NAME_IN_A_KEY) == list(LISTS)
    # The tables of this step are read like those of step 4.2, each like one of its own.
    assert set(judged_charts.READ_LIKE) == {
        table.name for table in JUDGED_LISTS.tables if not table.shows_examples
    } - {"judged_lists_by_group"}
    assert set(judged_charts.READ_LIKE.values()) == {table.name for table in RANKED_LISTS.tables}


def test_the_chart_of_the_inputs_has_the_input_with_the_largest_gain_at_the_top(small):
    rows = judged_charts.inputs_by_gain(small)
    assert [row["gain"] for row in rows] == sorted(LIVE_GAINS, reverse=True)
    assert rows[0]["input_name"] == "days since own purchase"
    # It is the model of the live weeks, with other figures than the model of the first look.
    assert [row["gain"] for row in ranked_charts.inputs_by_gain(small)] == sorted(
        GAINS, reverse=True
    )
    assert sorted(LIVE_GAINS) != sorted(GAINS)


def test_the_charts_of_the_pages_do_not_share_a_folder_or_a_name():
    others = (
        charts,
        markdown_charts,
        target_charts,
        model_charts,
        replay_charts,
        groups_charts,
        moves_charts,
        lists_charts,
        ranked_charts,
    )
    folders = [module.FOLDER for module in others] + [judged_charts.FOLDER]
    assert len(set(folders)) == len(others) + 1
    assert judged_charts.FOLDER.parent == JUDGED_LISTS.folder
    names = {chart.__name__ for chart in judged_charts.CHARTS}
    assert len(names) == len(judged_charts.CHARTS) == 7
    for other in others:
        assert not names & {chart.__name__ for chart in other.CHARTS}
    # Every picture of the page is one of the charts, and every chart is on the page.
    page = judged_page.render(judged_tables_of(copy.deepcopy(LIVE)), NO_RUN)
    on_the_page = re.findall(r"\]\(\.\./reports/judged_lists/charts/([a-z_0-9]+)\.png\)", page)
    assert sorted(on_the_page) == sorted(names)


# ----------------------------------------------------------------------------------------
# The page in the repository, and the saved tables it is written from
# ----------------------------------------------------------------------------------------
#
# Everything from here on was added after the result was known. No test above was changed
# for it: the tests above are those that were pushed with the code of the page. The tests
# from here on read the real saved tables and the real pages. Where one of them writes out
# a figure, it is a figure of the result, copied from a page typed by hand, so that the
# test can hold the page against the tables.

# One thing was mended on the page after its first reading with the real tables: the page
# now says why two rows of an example's list can look the same. These two tests hold that
# in place. The decisions page lists the mend.


def looks_like(tables: dict, label: str, place: int, other: int) -> None:
    """Gives the product at one place of an example's list the words of another place."""
    their_list = sorted(list_of_the_example(tables, label), key=lambda row: row["place"])
    for column in ("product_name", "product_type", "colour"):
        their_list[place - 1][column] = their_list[other - 1][column]


WHY_ROWS_LOOK_THE_SAME = (
    "They are different products all the same. A product is one row of the products table, "
    "and that table holds more of a product than these three things, such as the pattern "
    "of the fabric. So two of its rows can agree in all three. A check at every build makes "
    "sure that no ranked list holds a product twice."
)


def test_rows_of_a_list_that_look_the_same_are_explained(small):
    # In the small world every product has words of its own, so the page says nothing.
    assert judged_page.examples_with_rows_that_look_the_same(small) == []
    assert "look the same" not in page_of(small)
    # A list shows the name, the type and the colour group of a product. Two different
    # products can agree in all three, and then two rows of a list look like one product
    # that stands there twice. The page says so, right before the lists, and names the
    # examples.
    looks_like(small, "Customer B", place=7, other=3)
    assert judged_page.examples_with_rows_that_look_the_same(small) == ["Customer B"]
    assert (
        '"Bought in the week" marks a hit. Some rows of a list look the same: they show the '
        "same name, type and colour group. That is so on the list of Customer B. "
        f"{WHY_ROWS_LOOK_THE_SAME} ### Customer A"
    ) in the_example_customers(small)
    looks_like(small, "Customer E", place=12, other=1)
    looks_like(small, "Customer C", place=2, other=1)
    assert (
        "That is so on the lists of Customer B, Customer C and Customer E. "
        f"{WHY_ROWS_LOOK_THE_SAME} ### Customer A"
    ) in the_example_customers(small)
    # Nothing else on the page changes: the rows are shown as their table holds them.
    cells = lists_on_the_page(small)
    assert cells[LIST_PLACES + 6][1:4] == cells[LIST_PLACES + 2][1:4]
    assert len(cells) == 6 * LIST_PLACES


def test_rows_look_the_same_only_if_all_three_words_agree(small):
    their_list = sorted(list_of_the_example(small, "Customer D"), key=lambda row: row["place"])
    # The same name in another colour is another product to the reader's eye too.
    their_list[5]["product_name"] = their_list[4]["product_name"]
    their_list[5]["product_type"] = their_list[4]["product_type"]
    assert their_list[5]["colour"] != their_list[4]["colour"]
    assert judged_page.examples_with_rows_that_look_the_same(small) == []
    assert "look the same" not in page_of(small)
    # Markdown shows several blanks as one, so a name that differs only in its blanks
    # looks the same on the page.
    their_list[5]["colour"] = their_list[4]["colour"]
    their_list[5]["product_name"] = their_list[4]["product_name"].replace(" ", "  ", 1)
    assert their_list[5]["product_name"] != their_list[4]["product_name"]
    assert judged_page.examples_with_rows_that_look_the_same(small) == ["Customer D"]
    assert "That is so on the list of Customer D." in the_example_customers(small)
    # With one example the sentence still speaks of "a list", and with none it is not there.
    one = judged_tables_of(copy.deepcopy(LIVE), example_groups=(REGULAR,))
    looks_like(one, "Customer B", place=2, other=1)
    assert (
        "Some rows of a list look the same: they show the same name, type and colour group. "
        "That is so on the list of Customer B."
    ) in the_example_customers(one)
    none = judged_tables_of(copy.deepcopy(LIVE), example_groups=())
    assert judged_page.rows_that_look_the_same(none) == ""


PAGE = ROOT / judged_page.PAGE
SAVED = ROOT / JUDGED_LISTS.folder
CHARTS = ROOT / judged_charts.FOLDER
# The heading on the decisions page under which everything is listed that was changed on
# the page of the step, or noticed about it, after its result was known.
WHAT_HAPPENED = judged_page.WHAT_HAPPENED
# The run that printed the tables of this step for the first time. Every later step prints
# all tables again, and the saved tables then name that later run. The decisions page tells
# what happened when the lists were judged, so it keeps naming this one.
FIRST_PRINT = "52233458174"
# The checks that GitHub ran on the commit with the code of the page. The tables were
# printed while those checks were still running.
CHECKS_ON_THE_CODE_OF_THE_PAGE = "52233450403"
# How many rows each of the ten tables has: eight tables of totals, then the two tables of
# the example customers.
ROWS_OF_THE_TABLES = {
    "judged_lists": len(LISTS),
    "judged_lists_weekly": len(LISTS) * LIVE_WEEKS,
    "judged_lists_by_own_products": len(LISTS) * (LIST_PLACES + 1),
    "judged_lists_by_group": len(LISTS) * len(GROUPS),
    "judged_lists_by_place": len(LISTS) * LIST_PLACES,
    "judged_lists_by_source": len(SOURCES) * LIST_PLACES,
    "judged_lists_inputs": len(pipeline.INPUT_NAMES),
    "judged_lists_model": 1,
    "customer_examples": len(EXAMPLE_LABELS),
    "customer_example_lists": len(EXAMPLE_LABELS) * LIST_PLACES,
}
TABLES_OF_TOTALS = tuple(table for table in JUDGED_LISTS.tables if not table.shows_examples)
TABLES_OF_EXAMPLES = tuple(table for table in JUDGED_LISTS.tables if table.shows_examples)
# The columns of the eight tables of totals that count buyers. A customer who bought in a
# week is a buyer of that week, so each of them counts customers or customer-weeks.
COUNTS_OF_BUYERS = (
    "customer_weeks",
    "customer_weeks_with_a_hit",
    "buying_customers",
    "customers_with_a_hit",
    "customer_weeks_that_bought_it",
    "customer_weeks_with_the_source",
    "training_customer_weeks",
    "customer_weeks_with_a_list",
)
# What a list found for some buyers, as four counts.
FOUND = (
    "customer_weeks",
    "customer_weeks_with_a_hit",
    "bought_products",
    "bought_products_on_the_list",
)
# The examples of the real page on whose lists two rows show the same three words.
LOOK_THE_SAME = ["Customer B", "Customer C", "Customer E"]


@pytest.fixture(scope="module")
def saved() -> tuple[dict, str]:
    """The six sets of saved tables together, as the page reads them, and their run."""
    tables, runs = {}, set()
    for table_set in TABLE_SETS:
        answers, run = saved_answers(table_set, ROOT / table_set.folder)
        tables.update(answers)
        runs.add(run)
    assert len(runs) == 1, "the saved tables come from different runs"
    return tables, runs.pop()


@pytest.fixture(scope="module")
def real_page() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_the_saved_tables_are_complete_and_unchanged(saved):
    tables, run = saved
    assert run.isdigit()
    assert TABLE_SETS == judged_page.TABLE_SETS_OF_THE_PAGE
    names = [table.name for table in JUDGED_LISTS.tables]
    assert names == list(ROWS_OF_THE_TABLES)
    assert set(tables) >= set(names)
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{name}.csv" for name in names)])
    assert {name: len(tables[name]) for name in names} == ROWS_OF_THE_TABLES
    assert list(ROWS_OF_THE_TABLES.values()) == [3, 36, 39, 24, 36, 36, 22, 1, 6, 72]
    assert [table.name for table in TABLES_OF_EXAMPLES] == names[-2:]


def test_a_number_or_a_name_changed_by_hand_in_a_saved_table_is_noticed(tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(JUDGED_LISTS, folder)[1].isdigit()

    # A number in a table of totals.
    file = folder / "judged_lists.csv"
    text = file.read_text(encoding="utf-8")
    third_list = f"\n3,{RANKED_LIST},"
    assert text.count(third_list) == 1
    file.write_text(text.replace(third_list, third_list + "1"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"judged_lists\.csv was changed"):
        saved_answers(JUDGED_LISTS, folder)
    file.write_text(text, encoding="utf-8")
    assert saved_answers(JUDGED_LISTS, folder)[1].isdigit()

    # A mark in a table of examples: somebody makes a list look as if it had been right.
    file = folder / "customer_example_lists.csv"
    text = file.read_text(encoding="utf-8")
    first_row = text.splitlines()[1]
    assert first_row.startswith("1,Customer A,1,") and first_row.endswith(",false")
    file.write_text(text.replace(first_row, first_row[: -len("false")] + "true"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"customer_example_lists\.csv was changed"):
        saved_answers(JUDGED_LISTS, folder)


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, real_page):
    """If this fails, run: uv run python -m retail.reports.judged_page"""
    tables, run = saved
    assert judged_page.render(tables, run) == real_page


def found_in_the_live_weeks(tables: dict) -> tuple[dict[str, int], int, dict[str, int]]:
    """Counted here from the weekly table alone: the buyers with a hit of each list over the
    12 live weeks together, the buyers of those weeks, and in how many weeks the ranked list
    had more buyers with a hit than "Buy again", and "Buy again" more than the best-seller
    list."""
    found = dict.fromkeys(LISTS, 0)
    ahead = {RANKED_LIST: 0, BUY_AGAIN: 0}
    buyers = 0
    weeks = judged_charts.weeks(tables)
    assert len(weeks) == LIVE_WEEKS
    assert [week[RANKED_LIST]["week_start"] for week in weeks] == list(THE_WEEKS)
    for week in weeks:
        hits = {name: week[name]["customers_with_a_hit"] for name in LISTS}
        assert None not in hits.values(), "a count of the check is not shown"
        # All three lists are tried on the same buyers of the week.
        assert len({week[name]["buying_customers"] for name in LISTS}) == 1
        buyers += week[RANKED_LIST]["buying_customers"]
        for name in LISTS:
            found[name] += hits[name]
        if hits[RANKED_LIST] > hits[BUY_AGAIN]:
            ahead[RANKED_LIST] += 1
        if hits[BUY_AGAIN] > hits[BEST_SELLERS]:
            ahead[BUY_AGAIN] += 1
    return found, buyers, ahead


def test_the_verdict_on_the_page_is_the_verdict_of_the_saved_tables(saved, real_page):
    """Worked out here a second time, straight from the counts of the single weeks. The
    check of the step reads the table of all weeks together, which this test does not."""
    tables, _ = saved
    found, buyers, ahead = found_in_the_live_weeks(tables)
    # The list to beat is the one that step 4.1 named, in its own saved table.
    named = [row["list_name"] for row in tables["simple_lists"] if row["is_the_list_to_beat"]]
    assert named == [BUY_AGAIN]
    more = found[RANKED_LIST] > found[BUY_AGAIN]
    # The check asks for at least 10 of the 12 weeks.
    assert (LIVE_WEEKS, WEEKS_TO_WIN) == (12, 10)
    in_enough_weeks = ahead[RANKED_LIST] >= 10
    holds = more and in_enough_weeks
    check = the_check(tables)
    assert check.list_to_beat == BUY_AGAIN
    assert check.more_over_all_weeks is more
    assert check.ahead_in_enough_weeks is in_enough_weeks
    assert check.holds is holds
    assert check.weeks_ranked_ahead == ahead[RANKED_LIST]
    assert (check.ranked_found, check.to_beat_found) == (found[RANKED_LIST], found[BUY_AGAIN])
    text = in_one_line(real_page)
    assert (f"**{HOLDS_UP}.**" in text) is holds
    assert (f"**{HOLDS_UP}**, by the check" in text) is holds
    assert (DOES_NOT_HOLD_UP in text) is not holds
    assert 'The list to beat is "Buy again", as step 4.1 named it from its 40 weeks.' in text
    for name in LISTS:
        assert findings.whole(found[name]) in text
        assert findings.share(found[name] / buyers) in text
    assert (
        f"the ranked list found {findings.whole(found[RANKED_LIST])} buyers and "
        f'"Buy again" {findings.whole(found[BUY_AGAIN])}' in text
    )
    assert f"in {ahead[RANKED_LIST]} of the {LIVE_WEEKS} live weeks" in text
    assert f"the check asks for at least {WEEKS_TO_WIN}" in text
    # The second question, which is no part of the check: the two simple lists.
    still_ahead = found[BUY_AGAIN] > found[BEST_SELLERS]
    assert the_simple_lists(tables) == (
        BUY_AGAIN_STILL_AHEAD if still_ahead else BUY_AGAIN_NOT_AHEAD
    )
    assert (f"**{BUY_AGAIN_STILL_AHEAD}.**" in text) is still_ahead
    assert (BUY_AGAIN_NOT_AHEAD in text) is not still_ahead
    assert (
        f'"Buy again" had more buyers with a hit in {ahead[BUY_AGAIN]} of the {LIVE_WEEKS} '
        "live weeks." in text
    )


def test_the_saved_tables_agree_with_each_other(saved):
    """The checks in dbt make sure of this in BigQuery. Here it is seen on the saved copies."""
    tables, _ = saved
    judged_page.check_the_tables(tables)
    lists = judged_charts.lists(tables)
    found, buyers, ahead = found_in_the_live_weeks(tables)
    weeks = judged_charts.weeks(tables)
    numbers = judged_charts.by_own_products(tables)
    groups = judged_charts.by_group(tables)
    places = judged_charts.by_place(tables)
    sources = judged_charts.by_source(tables)
    assert len(numbers) == LIST_PLACES + 1
    assert len(places) == len(sources) == LIST_PLACES
    assert [three[RANKED_LIST]["customer_group"] for three in groups] == list(GROUPS)
    for name in LISTS:
        row = lists[name]
        # The single weeks add up to the row of all weeks together.
        assert row["weeks"] == LIVE_WEEKS
        assert row["customer_weeks"] == buyers
        assert row["customer_weeks_with_a_hit"] == found[name]
        for column in ("bought_products", "bought_products_on_the_list"):
            assert row[column] == sum(week[name][column] for week in weeks)
        # So do the buyers sorted by their number of own products, and the buyers sorted by
        # their customer group.
        for column in FOUND:
            assert row[column] == sum(number[name][column] for number in numbers), column
            assert row[column] == sum(three[name][column] for three in groups), column
        # Every hit stands at one place of the list.
        assert row["bought_products_on_the_list"] == sum(
            place[name]["customer_weeks_that_bought_it"] for place in places
        )
        for place in places:
            assert place[name]["customer_weeks"] == buyers
        # A buyer with a hit adds between 1 part in 144 and 1 to the measure.
        with_a_hit = row["share_of_customer_weeks_with_a_hit"]
        assert with_a_hit / 144 <= row["map_at_12"] <= with_a_hit
    # The list to beat is "Buy again". It cannot be ahead of itself, so that cell is empty.
    assert [name for name in LISTS if lists[name]["is_the_list_to_beat"]] == [BUY_AGAIN]
    assert lists[BUY_AGAIN]["weeks_ahead_of_the_list_to_beat"] is None
    assert lists[RANKED_LIST]["weeks_ahead_of_the_list_to_beat"] == ahead[RANKED_LIST]
    # For a buyer without an own product all three lists hold the best-sellers of the week.
    # So they find the same buyers and the same products. The two simple lists hold them in
    # the same order as well, the ranked list may hold them in another one.
    nothing_known = numbers[0]
    for column in FOUND:
        assert len({nothing_known[name][column] for name in LISTS}) == 1, column
    assert nothing_known[BUY_AGAIN]["map_at_12"] == nothing_known[BEST_SELLERS]["map_at_12"]
    # At every place of the ranked list the three sources add up to all lists, and the
    # products of the three that were bought add up to the buyers who bought that place.
    for place, three in zip(places, sources, strict=True):
        assert sum(three[name]["customer_weeks_with_the_source"] for name in SOURCES) == buyers
        assert (
            sum(three[name]["customer_weeks_that_bought_it"] for name in SOURCES)
            == place[RANKED_LIST]["customer_weeks_that_bought_it"]
        )
        for name in SOURCES:
            assert three[name]["customer_weeks"] == buyers
    # The buyers of a live week are the buyers that step 1.2 counted and that the replay of
    # step 2.3 counted. The buyers without an own product are the buyers without a score
    # of the replay: both had not bought in the 52 weeks before the week.
    sales = {week["week_start"]: week for week in tables["kpi_weekly"]}
    replay = {week["week_start"]: week for week in tables["replay_weekly"]}
    not_scored = 0
    for week in weeks:
        first_day = week[RANKED_LIST]["week_start"]
        assert week[RANKED_LIST]["buying_customers"] == sales[first_day]["buying_customers"]
        assert week[RANKED_LIST]["buying_customers"] == replay[first_day]["buying_customers"]
        not_scored += replay[first_day]["buying_customers_not_scored"]
    assert sorted(replay) == list(THE_WEEKS)
    assert nothing_known[RANKED_LIST]["customer_weeks"] == not_scored
    # The groups are the eight of step 2B.1, by name and by number.
    of_step_2b_1 = {row["group_order"]: row["customer_group"] for row in tables["customer_groups"]}
    for three in groups:
        for name in LISTS:
            assert of_step_2b_1[three[name]["group_order"]] == three[name]["customer_group"]
    # The row about the model: it made a list for every buyer of the 12 live weeks, and it
    # learned from the buyers of the 40 weeks before them, as step 4.1 counted those buyers.
    model = tables["judged_lists_model"][0]
    assert (model["first_list_week"], model["last_list_week"]) == (THE_WEEKS[0], THE_WEEKS[-1])
    assert model["list_weeks"] == LIVE_WEEKS
    assert model["customer_weeks_with_a_list"] == buyers
    learned_from = [
        week[BUY_AGAIN]
        for week in lists_charts.weeks(tables)
        if model["first_training_week"] <= week[BUY_AGAIN]["week_start"]
        and week[BUY_AGAIN]["week_start"] <= model["last_training_week"]
    ]
    assert len(learned_from) == model["training_weeks"] == len(WEEKS_OF_THE_MODEL) == 40
    assert model["last_training_week"] + timedelta(days=7) == model["first_list_week"]
    assert model["training_customer_weeks"] == sum(
        week["buying_customers"] for week in learned_from
    )
    assert (
        model["training_candidates_bought"]
        < model["candidates_learned_from"]
        < model["training_candidates"]
    )
    # No candidate that was bought is a product that the buyers did not buy.
    assert model["training_candidates_bought"] <= sum(
        week["bought_products"] for week in learned_from
    )
    # The model of the first look had learned from the first 28 of those 40 weeks.
    first_look = tables["ranked_lists_model"][0]
    assert first_look["first_training_week"] == model["first_training_week"]
    assert (first_look["training_weeks"], model["training_weeks"]) == (28, 40)
    assert first_look["trees"] == model["trees"] == plan.TREES


def test_no_saved_count_is_a_count_of_1_to_9_customers(saved):
    tables, _ = saved
    for table in JUDGED_LISTS.tables:
        rows = tables[table.name]
        names = list(rows[0])
        as_rows = [tuple(row[name] for name in names) for row in rows]
        check_table(table, names, as_rows, SMALLEST_GROUP)


def counts_of_buyers(tables: dict) -> list[int | None]:
    """Every count of buyers in the eight tables of totals."""
    counts = []
    for table in TABLES_OF_TOTALS:
        for row in tables[table.name]:
            counts.extend(row[column] for column in COUNTS_OF_BUYERS if column in row)
    return counts


def smallest_count(tables: dict) -> str:
    """The smallest count of buyers in the eight tables of totals, as a page writes it."""
    return findings.whole(min(counts_of_buyers(tables)))


def groups_that_follow_from_two_counts(tables: dict) -> dict[str, int]:
    """Every group of buyers whose size is not in a table but follows from two counts that
    are: the size is one count less the other. The name says which group it is."""
    groups = {}

    def less(name: str, larger: int | None, smaller: int | None) -> None:
        assert larger is not None and smaller is not None, name
        assert name not in groups
        groups[name] = larger - smaller

    for name, row in judged_charts.lists(tables).items():
        less(f"{name}: no hit", row["customer_weeks"], row["customer_weeks_with_a_hit"])
    for week in judged_charts.weeks(tables):
        for name, row in week.items():
            less(
                f"{name}, week from {row['week_start']}: no hit",
                row["buying_customers"],
                row["customers_with_a_hit"],
            )
    for number, three in enumerate(judged_charts.by_own_products(tables)):
        for name, row in three.items():
            less(
                f"{name}, {number} own products: no hit",
                row["customer_weeks"],
                row["customer_weeks_with_a_hit"],
            )
    for three in judged_charts.by_group(tables):
        for name, row in three.items():
            less(
                f"{name}, group {row['customer_group']}: no hit",
                row["customer_weeks"],
                row["customer_weeks_with_a_hit"],
            )
    for place, three in enumerate(judged_charts.by_place(tables), start=1):
        for name, row in three.items():
            less(
                f"{name}, place {place}: did not buy it",
                row["customer_weeks"],
                row["customer_weeks_that_bought_it"],
            )
    for place, three in enumerate(judged_charts.by_source(tables), start=1):
        for name, row in three.items():
            with_the_source = row["customer_weeks_with_the_source"]
            less(
                f"{name}, place {place}: a product of another source stood there",
                row["customer_weeks"],
                with_the_source,
            )
            less(
                f"{name}, place {place}: its product stood there and was not bought",
                with_the_source,
                row["customer_weeks_that_bought_it"],
            )
    return groups


def test_no_count_of_1_to_9_buyers_follows_from_two_saved_counts(saved):
    """The rule on small groups hides a count of 1 to 9. It cannot stop a reader from taking
    one count from another, and step 2B.1 found two places where that gives a small number.
    So this step looks for such places in its own tables, as steps 4.1 and 4.2 did."""
    tables, _ = saved
    counts = counts_of_buyers(tables)
    assert len(counts) == 2 * (3 + 36 + 39 + 24 + 36) + 3 * 36 + 2 == 386
    assert None not in counts, "a count of buyers is left empty"
    assert min(counts) >= SMALLEST_GROUP
    # One cell of the eight tables is empty, and it counts weeks: the list to beat has no
    # number of weeks in which it was ahead of itself. Nothing is hidden there.
    empty = [
        (table.name, row["list_name"], column)
        for table in TABLES_OF_TOTALS
        for row in tables[table.name]
        for column, value in row.items()
        if value is None
    ]
    assert empty == [("judged_lists", BUY_AGAIN, "weeks_ahead_of_the_list_to_beat")]
    groups = groups_that_follow_from_two_counts(tables)
    in_the_rows_of_the_lists = 1 + LIVE_WEEKS + LIST_PLACES + 1 + len(GROUPS) + LIST_PLACES
    assert len(groups) == 3 * in_the_rows_of_the_lists + 2 * 3 * 12 == 210
    for name, size in groups.items():
        assert size >= 0, f"{name}: more than there are"
        assert not 0 < size < SMALLEST_GROUP, f"{name}: a count of {size} can be worked out"
    # For a buyer without an own product the three lists hold the same products, so their
    # rows differ by nobody. That is all a reader can learn from setting them side by side.
    nothing_known = judged_charts.by_own_products(tables)[0]
    for column in ("customer_weeks", "customer_weeks_with_a_hit"):
        assert len({nothing_known[name][column] for name in LISTS}) == 1
    # What the decisions page says about the smallest of these groups.
    smallest = min(groups, key=groups.get)
    assert smallest == f"{RANKED_LIST}, group {BACK}: no hit"
    assert 17_000 < groups[smallest] < 18_000
    decisions = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    assert (
        "The smallest one that stands for a group of buyers is above seventeen thousand: the "
        'buyers of the group "Back" who bought nothing of their ranked list.' in decisions
    )
    assert (
        "Every count of buyers in the eight tables of totals is at least "
        f"{smallest_count(tables)}." in decisions
    )


def test_every_chart_of_the_page_is_in_the_repository(saved, tmp_path, real_page):
    drawn = judged_charts.draw_all(saved[0], tmp_path)
    names = sorted(path.name for path in drawn)
    assert len(names) == 7
    # The same pictures, no more and no fewer, are in the repository and on the page.
    assert names == sorted(path.name for path in CHARTS.iterdir())
    on_the_page = re.findall(r"\(([^)]+\.png)\)", real_page)
    assert names == sorted(Path(target).name for target in on_the_page)
    for path in drawn:
        assert width_and_height(CHARTS / path.name) == width_and_height(path)


def test_every_picture_and_every_link_of_the_page_leads_somewhere(real_page):
    targets = re.findall(r"\]\(([^)\s]+)\)", real_page)
    outside = [target for target in targets if target.startswith("https://")]
    files = [target for target in targets if target not in outside]
    assert outside and files
    for target in files:
        path, _, _ = target.partition("#")
        found = (PAGE.parent / path).resolve()
        assert found.exists(), f"The page links to {target}, which does not exist."
        assert ROOT.resolve() in found.parents
    for table in JUDGED_LISTS.tables:
        assert f"/{table.name}.csv)" in real_page and f"/{table.name}.sql)" in real_page
    # The page ends the stage, so it sends its reader to the walkthrough of the stage.
    assert f"({WALKTHROUGH.removeprefix('docs/')})" in real_page


def test_the_page_says_that_the_rules_came_first(real_page):
    assert f"/commit/{judged_page.RULES_COMMIT})" in real_page
    assert f"/commit/{judged_page.PAGE_CODE_COMMIT})" in real_page
    assert re.fullmatch(r"[0-9a-f]{40}", judged_page.PAGE_CODE_COMMIT)
    assert judged_page.RULES_COMMIT != judged_page.PAGE_CODE_COMMIT
    for run in (judged_page.FIRST_TRIAL, judged_page.FIRST_BUILD):
        assert run.isdigit()
        assert f"/actions/runs/{run})" in real_page
    # No commit lies between the rules and the build, so the page names none.
    assert judged_page.COMMITS_BETWEEN == ()
    text = in_one_line(real_page)
    assert (
        "No rule, read-out or check was changed because of a result, and neither was the "
        "draw of the examples or what is shown of them." in text
    )
    assert "nobody looked at the tables of that trial" in text
    assert "The code that writes this page was pushed before any result was printed" in text
    assert "The job that prints the tables had not been started by then." in text
    # The page sends its reader to the list of what happened after the result was known,
    # so that list has to exist.
    assert f'under "{WHAT_HAPPENED}"' in text
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    assert decisions.count(f"**{WHAT_HAPPENED}.**") == 1


def test_the_real_page_shows_every_figure_and_no_number_of_a_customer_or_a_product(
    saved, real_page
):
    """In the real tables no count is left empty. So the page has no figure that is "not
    shown", no chart explains a gap, and every sentence that needs a count is written."""
    tables, _ = saved
    text = in_one_line(real_page)
    assert f"| {NOT_SHOWN} |" not in real_page
    assert in_one_line(WHY_A_FIGURE_IS_NOT_SHOWN) not in text
    assert judged_charts.A_DOT_IS_NOT_SHOWN not in text
    assert [line for line in real_page.splitlines() if line.startswith("## ")] == HEADINGS
    labels = [row["example_label"] for row in tables["customer_examples"]]
    assert [line for line in real_page.splitlines() if line.startswith("### ")] == [
        f"### {label}" for label in labels
    ]
    # The tables of the page: the three lists, the 12 weeks, the first look, the sources by
    # place twice, the five groups of inputs, the numbers of own products, the customer
    # groups, the places, the examples and their lists, each with the two lines of its head.
    rows = [line for line in real_page.splitlines() if line.startswith("|")]
    groups_of_inputs = {row["group_name"] for row in tables["judged_lists_inputs"]}
    assert len(groups_of_inputs) == 5
    assert len(rows) == (
        (2 + len(LISTS))
        + (2 + LIVE_WEEKS)
        + (2 + len(LISTS))
        + 2 * (2 + LIST_PLACES)
        + (2 + len(groups_of_inputs))
        + (2 + LIST_PLACES + 1)
        + (2 + len(GROUPS))
        + (2 + LIST_PLACES)
        + (2 + len(labels))
        + len(labels) * (2 + LIST_PLACES)
    )
    # No table of totals names a product, and no table at all holds a number of a product
    # or of a customer.
    for table in JUDGED_LISTS.tables:
        for row in tables[table.name]:
            assert set(row) & {"article_id", "prod_name", "article", "product_code"} == set()
            assert set(row) & {"customer_id", "customer_key", "customer"} == set()
            assert not [column for column in row if column.endswith(("_id", "_key", "_code"))]
            if not table.shows_examples:
                assert set(row) & {"product_name", "product_type", "colour"} == set()
    assert not re.search(r"\b0[0-9]{9}\b", real_page), "a product number stands on the page"
    assert not re.search(r"[0-9a-f]{64}", real_page), "a customer number stands on the page"
    # The only strings of that kind are the names of the two commits.
    assert sorted(set(re.findall(r"[0-9a-f]{40}", real_page))) == sorted(
        [judged_page.RULES_COMMIT, judged_page.PAGE_CODE_COMMIT]
    )
    assert "a product number, a picture, a price, a date of a purchase" in text


def test_the_real_examples_are_six_customers_under_neutral_labels_and_none_has_a_hit(
    saved, real_page
):
    """The pages typed by hand say that none of the six examples has a hit. That is counted
    here in the two saved tables, and looked for on the page."""
    tables, _ = saved
    examples = tables["customer_examples"]
    assert [row["example_label"] for row in examples] == list(EXAMPLE_LABELS)
    assert [row["customer_group"] for row in examples] == list(EXAMPLE_GROUPS)
    assert {row["week_start"] for row in examples} == {FIRST_WEEK}
    their_lists = judged_page.lists_of_the_examples(tables)
    assert [len(their_list) for their_list in their_lists.values()] == [LIST_PLACES] * 6
    text = in_one_line(real_page)
    for row in examples:
        assert row["products_bought_in_the_week"] >= 1
        for hits in ("best_seller_hits", "buy_again_hits", "ranked_list_hits"):
            assert row[hits] == 0, f"{row['example_label']} has a hit"
    assert not [row for row in tables["customer_example_lists"] if row["was_bought"]]
    assert text.count("None of them stood on their ranked list.") == len(examples)
    assert "So an example without a hit is the ordinary case." in text
    # How ordinary: the share of the buyers without a hit on their ranked list.
    with_a_hit = judged_charts.lists(tables)[RANKED_LIST]["share_of_customer_weeks_with_a_hit"]
    without = findings.share(1 - with_a_hit)
    assert f"{without} of the buyers had no hit on their ranked list" in text
    for name, piece in what_the_pages_typed_by_hand_say().items():
        assert without in piece, f"{name} does not say how ordinary an example without a hit is"
    # The example of the group "Gone" had bought nothing in the 52 weeks before, so the
    # list holds best-sellers only, and the page says so.
    gone = examples[-1]
    assert (gone["weeks_with_a_purchase_before"], gone["products_bought_before"]) == (0, 0)
    assert {row["source_name"] for row in their_lists[gone["example_order"]]} == {
        FROM_THE_BEST_SELLERS
    }
    assert "their ranked list holds best-sellers of the week only" in text


def test_the_mend_of_the_real_page_names_the_examples_whose_rows_look_the_same(saved, real_page):
    """The one thing that was mended after the first reading of the real page."""
    tables, _ = saved
    assert judged_page.examples_with_rows_that_look_the_same(tables) == LOOK_THE_SAME
    text = in_one_line(real_page)
    assert (
        "Some rows of a list look the same: they show the same name, type and colour group. "
        "That is so on the lists of Customer B, Customer C and Customer E. "
        f"{WHY_ROWS_LOOK_THE_SAME} ### Customer A"
    ) in text
    assert text.count("look the same") == 1
    # The rows that look the same stand at different places of a list, and each list still
    # has a row for each of its twelve places.
    for label in LOOK_THE_SAME:
        their_list = list_of_the_example(tables, label)
        assert sorted(row["place"] for row in their_list) == list(range(1, LIST_PLACES + 1))
        as_shown = [judged_page.as_a_reader_sees_it(row) for row in their_list]
        assert len(set(as_shown)) < len(as_shown)
    # What the decisions page and the status say about it.
    decisions = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    assert "On the lists of three of the six examples, two rows show the same three words." in (
        decisions
    )
    assert "No column was added to the table of the examples" in decisions
    status = what_the_pages_typed_by_hand_say()["CLAUDE.md"]
    assert "**The first reading of the real page showed one thing to mend**" in status
    assert "On the lists of three examples, two rows show the same name, type and colour" in (
        status
    )


# ----------------------------------------------------------------------------------------
# The pages that are typed by hand
# ----------------------------------------------------------------------------------------

# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
THE_VERDICT = {True: HOLDS_UP, False: DOES_NOT_HOLD_UP}
# The walkthrough of the stage that ends with this step. It is typed by hand as well.
WALKTHROUGH = "docs/walkthroughs/stage_4.md"
# The parts of the walkthrough on the three steps of the stage, by the page of each step,
# and the heading that follows the last of them.
STEPS_OF_THE_WALKTHROUGH = {
    "docs/simple_lists.md": "## Step 4.1: two simple lists",
    "docs/ranked_lists.md": "## Step 4.2: a ranked list, and a first look at it",
    "docs/judged_lists.md": "## Step 4.3: the judgement on the live weeks",
}
AFTER_THE_STEPS = "## What a marketing team can take from this"


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def piece_of(text: str, start: str, end: str) -> str:
    """The piece of a page from some words up to other words that follow them."""
    assert text.count(start) == 1, f"the words {start!r} do not stand on the page exactly once"
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def place_of(figure: str, text: str) -> int:
    """Where a figure stands in a text for the first time, or -1 if it does not.

    It is looked for as a whole figure: 1.8% is not found in 11.8%.
    """
    found = re.search(rf"(?<![0-9.,]){re.escape(figure)}", text)
    return -1 if found is None else found.start()


def steps_in_the_walkthrough() -> dict[str, str]:
    """What the walkthrough of stage 4 says about each of its three steps, by the page of
    the step."""
    walkthrough = text_of(WALKTHROUGH)
    headings = [*STEPS_OF_THE_WALKTHROUGH.values(), AFTER_THE_STEPS]
    return {
        page_of_the_step: piece_of(walkthrough, heading, following)
        for page_of_the_step, heading, following in zip(
            STEPS_OF_THE_WALKTHROUGH, headings, headings[1:], strict=False
        )
    }


def what_the_pages_typed_by_hand_say() -> dict[str, str]:
    """The pieces of four pages that repeat results of this step, by the name of the page."""
    return {
        # The paragraph on the voucher test of step 3.1 follows this one on the front page.
        "README.md": piece_of(
            text_of("README.md"),
            f"**{HOLDS_UP}",
            "**The voucher raised the response",
        ),
        "CLAUDE.md": piece_of(text_of("CLAUDE.md"), "- Done: step 4.3", "- The rules of step 4.3"),
        "docs/decisions.md": piece_of(
            text_of("docs/decisions.md"), f"**{WHAT_HAPPENED}.**", "### During stage 3"
        ),
        # The parts before it tell steps 4.1 and 4.2. The part after it draws on all three.
        WALKTHROUGH: steps_in_the_walkthrough()["docs/judged_lists.md"],
    }


def test_a_figure_of_this_step_is_looked_for_as_a_whole_figure():
    assert place_of("1.8%", "of them 11.8%, of all 1.8%") == len("of them 11.8%, of all ")
    assert place_of("1.8%", "of them 11.8%") == -1
    assert place_of("8.4%", "18.4% and 28.4%") == -1
    assert FIGURE.findall("11.8% of 917,354 buyers in 12 of the 12 weeks, at 0.0281") == [
        "11.8%",
        "917,354",
    ]


def test_the_pages_typed_by_hand_repeat_the_verdict_of_the_saved_tables(saved):
    """Nobody may type a result that the saved tables do not hold. So these pieces of the
    front page, of the status, of the decisions page and of the walkthrough are compared
    with the tables."""
    tables, _ = saved
    check = the_check(tables)
    lists = judged_charts.lists(tables)
    shares = [
        findings.share(lists[name]["share_of_customer_weeks_with_a_hit"])
        for name in (RANKED_LIST, BUY_AGAIN)
    ]
    in_weeks = rf"in {check.weeks_ranked_ahead} of the {check.weeks} (live )?weeks"
    for name, piece in what_the_pages_typed_by_hand_say().items():
        assert THE_VERDICT[check.holds] in piece, f"{name} does not give the verdict"
        assert THE_VERDICT[not check.holds] not in piece, f"{name} gives the wrong verdict"
        # The two shares of the check, the one of the ranked list first.
        places = [place_of(value, piece) for value in shares]
        assert -1 not in places, f"{name} does not give the shares of the check"
        assert places == sorted(places), f"{name} does not give the shares in their order"
        assert re.search(in_weeks, piece), f"{name} does not say in how many weeks"
        # The list that the ranked list had to beat. Its name and the words "to beat" stand
        # close together, in either order.
        named = f'"{check.list_to_beat}"'
        assert re.search(rf"{named}.{{0,60}}to beat|to beat.{{0,60}}{named}", piece), (
            f"{name} does not name the list to beat"
        )
        # What makes these weeks the judgement: no list of products had been tried on them.
        assert re.search(r"no list (of products )?(had been|was) tried", piece), (
            f"{name} does not say what the live weeks had been kept for"
        )
    # The front page has both shares in its table of findings, and says how many more
    # buyers that is in words. Two fifths more: the ranked list found 39.8% more.
    front_page = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    rows = [line for line in front_page if line.startswith("| Judged on 12 later weeks")]
    assert len(rows) == 1, "the table of findings has no row about the judgement, or several"
    assert f"**{shares[0]}**" in rows[0] and place_of(shares[1], rows[0]) != -1
    assert "finds two fifths more buyers" in rows[0]
    assert abs(check.ranked_found / check.to_beat_found - 1 - 2 / 5) < 0.005
    # A hit is not an effect, and the front page says so where it gives the figures.
    assert "nobody was shown a list" in rows[0]
    assert "nobody was shown a list" in what_the_pages_typed_by_hand_say()["README.md"]
    # The row of the first look sends its reader on to this one.
    first_look = [line for line in front_page if line.startswith("| A list built with more")]
    assert len(first_look) == 1 and front_page.index(first_look[0]) + 1 == front_page.index(rows[0])
    assert "The next row is the judgement on later weeks." in first_look[0]


def test_the_decisions_page_lists_what_happened_after_the_result_was_known():
    """The page of the step sends its readers to that list, so each point has its line."""
    piece = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    # The runs behind the result, and the two commits that came before it.
    for run in (
        judged_page.FIRST_TRIAL,
        judged_page.FIRST_BUILD,
        FIRST_PRINT,
        CHECKS_ON_THE_CODE_OF_THE_PAGE,
    ):
        assert f"/actions/runs/{run})" in piece
    for commit in (judged_page.RULES_COMMIT, judged_page.PAGE_CODE_COMMIT):
        assert f"/commit/{commit})" in piece
    for words in (
        "The log of the build showed counts and times, and none of them is a result.",
        "The date in the table about the run is the date of the machine, and the build ran "
        "across midnight.",
        "The paragraph that names the commit with the code of the page appeared after the "
        "result was known.",
        "One paragraph was added to the page after the result was known: why two rows of an "
        "example's list can look the same.",
        "Nothing else on the page was changed after the result was known:",
        "None of the six example customers has a hit, on any of the three lists, and they "
        "stay the examples.",
        "The example customers were printed as the rules describe them, after the owner had "
        "been told.",
        "No count is left empty, and no small count can be worked out from the others.",
        "The older pages were written again, and only the run they name changed.",
        "The figures of a list on the new page are those of the live weeks, and the pages of "
        "steps 4.1 and 4.2 give others.",
        "What the live weeks show next to the first look, noticed on the page.",
        "For whom the lists work, noticed on the page.",
        "What the sources can reach, noticed on the page once more.",
        "What the step cost, set against the estimate.",
        "Stage 4 ends here, and what is built next is the owner's choice.",
    ):
        assert f"**{words}**" in piece, words
    # Every line of that list is dated by the owner's day after the build.
    lines = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8").splitlines()
    start = next(n for n, line in enumerate(lines) if line.startswith(f"**{WHAT_HAPPENED}.**"))
    end = lines.index("### During stage 3")
    dated = [line for line in lines[start:end] if line.startswith("| ") and "Dec 2026" in line[:15]]
    assert len(dated) == 15
    assert all(line.startswith("| 28 Dec 2026 | **") for line in dated)


def test_the_decisions_page_says_whose_date_the_table_about_the_run_holds(saved):
    """The job writes down the day of its run by the clock of the machine. The build was
    started late in the evening of 27 Dec 2026 in the owner's time, when that clock already
    showed 28 Dec, and it ended after midnight in the owner's time as well."""
    model = saved[0]["judged_lists_model"][0]
    assert model["run_on"] == date(2026, 12, 28)
    piece = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    assert "says in its column `run_on` that the lists were made on 28 Dec 2026" in piece
    assert "In the owner's time it was started shortly before midnight on 27 Dec 2026" in piece
    assert "the job ran once" in piece
    status = what_the_pages_typed_by_hand_say()["CLAUDE.md"]
    assert "The table about the run dates it 28 Dec 2026" in status
    assert "it is the same run" in status


def test_the_number_of_lists_in_the_log_is_the_buyers_that_the_replay_showed(saved):
    """The log of a build shows the number of rows of the table of the lists. The decisions
    page says that this number gives nothing away: it is the buyers of the 12 live weeks
    added up, and the weekly table of the replay of step 2.3 shows the buyers of each of
    those weeks."""
    tables, _ = saved
    buyers = sum(
        week["buying_customers"]
        for week in tables["replay_weekly"]
        if week["week_start"] in THE_WEEKS
    )
    model = tables["judged_lists_model"][0]
    assert buyers == model["customer_weeks_with_a_list"]
    piece = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    assert f"`replay_recommendations` has {findings.whole(buyers)}, one for each buyer" in piece
    assert "which the weekly table of the replay of step 2.3 already shows" in piece
    assert f"made {findings.whole(buyers)} lists" in piece
    status = what_the_pages_typed_by_hand_say()["CLAUDE.md"]
    assert f"The job made {findings.whole(buyers)} lists in 23 minutes." in status


def test_every_figure_that_a_page_typed_by_hand_repeats_stands_on_the_page(real_page):
    """The page of the step is written by code from the saved tables. A figure that only a
    page typed by hand has is a typing mistake, or a result that nobody can trace."""
    on_the_page = set(FIGURE.findall(real_page))
    for name, piece in what_the_pages_typed_by_hand_say().items():
        figures = set(FIGURE.findall(piece))
        assert len(figures) >= 3, f"{name} names hardly any figure"
        assert sorted(figures - on_the_page) == [], f"{name} has figures that the page lacks"


def test_what_the_status_says_in_words_is_true_of_the_saved_tables(saved, real_page):
    """The status of the project sums some tables up in words. A figure can be compared
    with the page. A word such as "each" or "smallest" has to be counted."""
    tables, _ = saved
    status = what_the_pages_typed_by_hand_say()["CLAUDE.md"]
    text = in_one_line(real_page)

    def hits(row: dict, name: str) -> float:
        return row[name]["share_of_customer_weeks_with_a_hit"]

    # Ahead in each of the eight customer groups, and by the least in two of them.
    groups = judged_charts.by_group(tables)
    assert (
        'the ranked list was ahead of "Buy again" in each of the eight groups of 1 Jul 2020'
        in status
    )
    leads = {}
    for three in groups:
        found = [three[name]["customer_weeks_with_a_hit"] for name in (RANKED_LIST, BUY_AGAIN)]
        assert found[0] > found[1]
        leads[three[RANKED_LIST]["customer_group"]] = hits(three, RANKED_LIST) - hits(
            three, BUY_AGAIN
        )
    assert len(leads) == 8
    assert set(sorted(leads, key=leads.get)[:2]) == {GONE, NO_PURCHASE_YET}
    assert (
        "Its lead is smallest in the two groups that had bought nothing in the 52 weeks "
        'before that day: Gone, with 8.2% against 7.4%, and "No purchase yet", with 7.7% '
        "against 6.8%." in status
    )
    for group in (GONE, NO_PURCHASE_YET):
        three = next(three for three in groups if three[RANKED_LIST]["customer_group"] == group)
        for name in (RANKED_LIST, BUY_AGAIN):
            assert findings.share(hits(three, name)) in ("8.2%", "7.4%", "7.7%", "6.8%")
    # The largest and the smallest share of the ranked list by group.
    by_share = sorted(groups, key=lambda three: hits(three, RANKED_LIST))
    assert by_share[-1][RANKED_LIST]["customer_group"] == FREQUENT
    assert by_share[0][RANKED_LIST]["customer_group"] == NO_PURCHASE_YET
    assert (
        "Its share of buyers with a hit was largest for the Frequent customers, "
        f"{findings.share(hits(by_share[-1], RANKED_LIST))}, and smallest for "
        f'"No purchase yet", {findings.share(hits(by_share[0], RANKED_LIST))}.' in status
    )
    # Ahead in every row by own products from one on, and at every place of the list.
    assert (
        'The ranked list was ahead of "Buy again" in every row by own products from one on '
        "and at every place of the list." in status
    )
    for number in judged_charts.by_own_products(tables)[1:]:
        ranked, again = (
            number[name]["customer_weeks_with_a_hit"] for name in (RANKED_LIST, BUY_AGAIN)
        )
        assert ranked > again
    for place in judged_charts.by_place(tables):
        ranked, again = (
            place[name]["customer_weeks_that_bought_it"] for name in (RANKED_LIST, BUY_AGAIN)
        )
        assert ranked > again
    # Lower than in the first look for all three lists, and a larger lead of the ranked list.
    assert (
        "For all three lists the share of buyers with a hit was lower on the live weeks than "
        "in the first look" in status
    )
    live, first_look = judged_charts.lists(tables), ranked_charts.lists(tables)
    for name in LISTS:
        assert hits(live, name) < hits(first_look, name)
    lead = [
        rows[RANKED_LIST]["customer_weeks_with_a_hit"]
        / rows[BUY_AGAIN]["customer_weeks_with_a_hit"]
        for rows in (live, first_look)
    ]
    assert lead[0] > lead[1]
    assert f"which is {findings.share(lead[0] - 1)} more" in status
    assert f"In the first look of step 4.2 it had been {findings.share(lead[1] - 1)} more" in status
    # The time without sales through channel 1, as the page says it.
    assert "Five of the 40 weeks that the model learned from lie in that time." in text
    assert (
        "five of the 40 weeks that the model learned from lie in the time without sales "
        "through channel 1" in status
    )
    assert "No count of the eight tables of totals is left empty, apart from one cell" in status
    assert "**None of the six example customers has a hit**, on any of the three lists." in status
    # The measure of the competition has no percent sign and no comma, so the comparison
    # of the figures does not see it.
    for name in LISTS:
        assert f"{live[name]['map_at_12']:.4f}" in status
        assert f"{live[name]['map_at_12']:.4f}" in text


def test_the_page_on_the_result_tables_describes_the_saved_tables(saved):
    tables, _ = saved
    result_tables = text_of("docs/result_tables.md")
    piece = piece_of(
        result_tables,
        "## The tables of the judgement",
        "## How the tables are checked",
    )
    for name, rows in ROWS_OF_THE_TABLES.items():
        assert re.search(rf"\| `{name}` \| [^|]+ \| {rows} \|", piece), name
    # The three tables behind them, which the job writes: a list for each buyer of each
    # live week, a row for each input of the model, and a row about the run.
    lists = findings.whole(tables["judged_lists_model"][0]["customer_weeks_with_a_list"])
    assert re.search(rf"\| `replay_recommendations` \| [^|]+ \| {lists} \|", piece)
    inputs = len(tables["judged_lists_inputs"])
    assert re.search(rf"\| `replay_recommendation_inputs` \| [^|]+ \| {inputs} \|", piece)
    assert re.search(r"\| `replay_recommendation_run` \| [^|]+ \| 1 \|", piece)
    assert f"/actions/runs/{judged_page.FIRST_BUILD})" in piece
    # The counts of buyers in the eight tables of totals: none is left empty, and the
    # smallest one.
    assert None not in counts_of_buyers(tables)
    assert "No count is left empty." in piece
    assert f"Every count of buyers in the eight tables is at least {smallest_count(tables)}." in (
        piece
    )
    # The two tables about single customers are named as what they are.
    assert "**Two tables show single customers, and they are the only ones.**" in piece
    assert "**Products are named in one table only.**" in piece
    # The run that printed the saved tables is named where the page compares the builds.
    assert f"/actions/runs/{saved[1]})" in result_tables
    # The part of step 4.2 ends where this one begins, and the tests of step 4.2 read it so.
    assert result_tables.index("## The tables of the ranked list") < result_tables.index(
        "## The tables of the judgement"
    )


def test_the_status_names_the_page_and_keeps_the_figures_of_this_step_together():
    status = text_of("CLAUDE.md")
    done = piece_of(status, "- Done: step 4.3", "- Found in step 4.3")
    assert "`docs/judged_lists.md` is the page of the step" in done
    assert f"`{WALKTHROUGH}` is the walkthrough" in done
    assert "Stage 4 is finished" in done
    # The tests of the earlier steps read the status up to the rules of their step, so the
    # parts of the steps must stay apart and in order.
    assert status.index("The rules of step 4.2") < status.index("Done: step 4.3")
    assert status.index("Found in step 4.3") < status.index("The rules of step 4.3")
    assert "Under way: step 4.3" not in status


def test_the_front_page_leads_to_the_page_of_the_step(saved):
    front_page = (ROOT / "README.md").read_text(encoding="utf-8")
    assert front_page.count("(docs/judged_lists.md)") == 2
    assert "(reports/judged_lists/charts/judged_lists_by_week.png)" in front_page
    # What the words for the picture say has to be true of every live week: the
    # best-seller list at the bottom, "Buy again" above it, and the ranked list at the top.
    words = (
        'The line of the ranked list lies above the line of the list "Buy again" in every '
        "week, and the line of the best-seller list lies below both."
    )
    pictures = [line for line in front_page.splitlines() if "judged_lists_by_week.png" in line]
    assert len(pictures) == 1 and words in pictures[0]
    for week in judged_charts.weeks(saved[0]):
        shares = [week[name]["share_of_customers_with_a_hit"] for name in LISTS]
        assert LISTS == (BEST_SELLERS, BUY_AGAIN, RANKED_LIST)
        assert shares == sorted(shares) and len(set(shares)) == len(LISTS)
    # The front page lists the walkthrough of the stage with the others.
    assert f"]({WALKTHROUGH})" in front_page


def test_the_walkthrough_of_stage_4_tells_the_three_steps_and_what_is_still_open(saved):
    """The walkthrough sums up the three steps of the stage. So it sends its reader to the
    page of each step and to the decisions, it gives the verdict of each step as the saved
    tables give it, and every figure of a step stands on the page of that step."""
    tables, _ = saved
    walkthrough = text_of(WALKTHROUGH)
    for page_of_a_step in STEPS_OF_THE_WALKTHROUGH:
        assert f"(../{page_of_a_step.removeprefix('docs/')})" in walkthrough
    assert "(../decisions.md#during-stage-4)" in walkthrough
    # The three steps are told one after the other, each under its own heading.
    headings = (*STEPS_OF_THE_WALKTHROUGH.values(), AFTER_THE_STEPS)
    places = [walkthrough.index(heading) for heading in headings]
    assert places == sorted(places)
    steps = steps_in_the_walkthrough()
    # The verdict of each step, as its check gives it from the saved tables.
    verdicts = {
        "docs/simple_lists.md": simple_lists.the_check(tables).verdict,
        "docs/ranked_lists.md": ranked_lists.the_check(tables).verdict,
        "docs/judged_lists.md": the_check(tables).verdict,
    }
    assert list(verdicts.values()) == [
        simple_lists.BUY_AGAIN_FINDS_MORE,
        test_ranked_page.FINDS_MORE,
        HOLDS_UP,
    ]
    for page_of_a_step, said in steps.items():
        assert f"**{verdicts[page_of_a_step]}.**" in said, page_of_a_step
        # Every figure of the part stands on the page of its step.
        on_the_page = set(FIGURE.findall((ROOT / page_of_a_step).read_text(encoding="utf-8")))
        figures = set(FIGURE.findall(said))
        assert len(figures) >= 3, f"the part on {page_of_a_step} names hardly any figure"
        assert sorted(figures - on_the_page) == [], page_of_a_step
    # Step 4.2 was a first look, and the walkthrough says so where it tells that step.
    assert "**It was a first look.**" in steps["docs/ranked_lists.md"]
    # The part after the steps draws on the page of the judgement.
    after = piece_of(walkthrough, AFTER_THE_STEPS, "## Mistakes found on the way")
    judged = set(FIGURE.findall((ROOT / "docs" / "judged_lists.md").read_text(encoding="utf-8")))
    assert sorted(set(FIGURE.findall(after)) - judged) == []
    assert "Nobody was shown a list" in after
    # What it says in words about the lists is true of the saved tables.
    live = judged_charts.lists(tables)
    found = {name: live[name]["customer_weeks_with_a_hit"] for name in LISTS}
    assert "On the live weeks the ranked list found two fifths more buyers" in after
    assert abs(found[RANKED_LIST] / found[BUY_AGAIN] - 1 - 2 / 5) < 0.005
    assert '"Buy again" finds almost twice as many buyers as the best-sellers' in after
    assert 1.8 < found[BUY_AGAIN] / found[BEST_SELLERS] < 2
    earlier = lists_charts.lists(tables)
    assert (
        1.8
        < (
            earlier[BUY_AGAIN]["customer_weeks_with_a_hit"]
            / earlier[BEST_SELLERS]["customer_weeks_with_a_hit"]
        )
        < 2
    )
    assert "Nearly nine in ten buyers bought nothing that their ranked list named." in after
    assert 0.85 < 1 - live[RANKED_LIST]["share_of_customer_weeks_with_a_hit"] < 0.9
    # The six examples, and that none of them has a hit.
    assert "None of the six has a hit, on any of the three lists." in steps["docs/judged_lists.md"]
    # What is still open: the owner chooses what comes next.
    still_open = piece_of(walkthrough, "## What is still open", "## Words used in this stage")
    assert "**What is built next.** The owner was asked on 28 Dec 2026." in still_open
    # The page of the step and the front page lead to the walkthrough.
    assert f"]({WALKTHROUGH})" in (ROOT / "README.md").read_text(encoding="utf-8")
