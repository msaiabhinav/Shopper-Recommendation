"""The final list of step 5.1, tested on made-up rows.

Step 5.1 makes one row for each customer for the week from 23 Sep 2020, the first week after
the data ends. Two jobs in Python fill the list: one puts the customers in the order of the
purchase model (src/retail/final_list/order_customers.py), the other makes twelve products
for each of them with the program of step 4.2 (src/retail/final_list/list_products.py). dbt
does the rest: a stored table with the facts of each customer, four views on it, and six
small tables of totals, which are all that is ever shown of the list.

Every customer, product and purchase in this file is made up. They feed no result, no chart
and no example of the project. They are here to answer nine questions before anything is
sent to BigQuery:

1. Do the settings of dbt and of Python agree, and is the week of the list the week after
   the data?
2. Are the features of that week counted like the features of all other weeks? The text of
   the query is compared with the text of the view of year 2, and the features are worked
   out a second time in plain Python.
3. Does the first job take the model that the comparison of step 2.2 named, let it learn
   from the 40 weeks before the week, and score every customer of the list and nobody else?
   The scores are worked out once more by another route, from features made in plain Python.
4. Are the lists of products what a second, slow calculation gives? It is the second
   calculation of tests/test_ranked_lists.py, set to the week of the list and to everybody
   on it. And do the lists stay the same when they are made for a few customers at a time?
5. Does each job write what it should, run again only when something has changed, and keep
   its log free of anything that says how good a model is?
6. Do the stored list, the four views and the six tables of totals hold what their SQL files
   promise? Every figure is worked out a second time in plain Python, with the rule on small
   groups switched off and switched on.
7. Do the made-up customers at the limits of the discount score get, for the week of the
   list, the parts, the score, the answer and the note that are written next to them? They
   are the 21 customers of tests/test_discount_score.py, moved to the week of the list: the
   rules of step 3.3 are used without a change, so the same numbers have to come out.
8. Would the list use a purchase from the first day of its week on, if the data held one?
   Such purchases are added on purpose, and nothing may change. And would these tests notice
   SQL or a job that looks ahead? Both are made to, on purpose.
9. May the six tables be printed, and is nothing about a single customer among them?

Three made-up worlds are used. The first is the one of tests/test_ranked_lists.py with its
customers at the limits added a second time, twenty weeks later: then they stand at the
limits of the three sources for the week of the list. The second holds the 21 customers at
the limits of the discount score. The third is the world that all test files share, which
was built with the rule on small groups switched on. tests/test_clean_tables.py breaks each
rule of the thirteen new checks on purpose.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import duckdb
import numpy as np
import pytest
import yaml
from local_bench import (
    DBT_PROJECT,
    FIRST_DAY,
    LAST_DAY,
    NEEDS_THE_SCORES,
    all_days,
    build_with_scores,
    fill_raw_tables,
    made_up_id,
    made_up_product,
    run_dbt,
)
from test_customer_moves import LATER_DAY, expected_moves, weeks_before
from test_discount_score import (
    BOUGHT_LONG_AGO_ONLY,
    BOUGHT_ON_THE_DAY_BEFORE_THE_52_WEEKS,
    CASES,
    CUT,
    EVERY_DAY,
    FULL,
    NUMBER,
    PIECES_OF_ALL,
    PRODUCT_A,
    PRODUCT_B,
    PRODUCT_C,
    REDUCED_PIECES_OF_ALL,
    SECOND_PIECE_ON_DAYS_BEFORE,
    finished_query,
    regular_prices_before,
)
from test_discount_score import CUSTOMERS as CUSTOMERS_OF_STEP_3_3
from test_discount_score import NEVER_SOLD as NEVER_SOLD_IN_STEP_3_3
from test_judged_lists import words_of
from test_markdown_check import price
from test_propensity_job import first_parts
from test_ranked_lists import (
    A_NUMBER,
    LATER,
    Second,
    as_arrays,
    copy_of,
    ranked_rows,
    second_calculation,
)
from test_ranked_lists import THE_WEEK as THE_WEEK_OF_STEP_4_2
from test_result_tables import (
    Purchase,
    assert_same,
    built_table,
    by,
    is_reduced,
    made_up_world,
)
from test_simple_lists import NEVER_SOLD, divided, may_be_shown, rows_of
from test_target_and_features import buyers_of, expected_features

from retail.final_list import list_products, order_customers
from retail.final_list.plan import CUSTOMERS_AT_A_TIME, weeks_to_learn_from
from retail.propensity import plan as plan_of_the_comparison
from retail.propensity.candidates import CANDIDATES, trained
from retail.propensity.compare_models import (
    LIBRARIES,
    JobError,
    chance_of_several,
    columns_of,
    read_customer_weeks,
)
from retail.propensity.inputs import SQL_FEATURES, model_inputs
from retail.propensity.measure import MOST_OFTEN, MOST_RECENT, in_millionths
from retail.propensity.plan import the_plan
from retail.propensity.warehouse import TestBench, as_table, query_for_packed_rows
from retail.recommend import rank_products
from retail.recommend.pipeline import NO_PRODUCT
from retail.replay import live_lists
from retail.replay.live_weeks import live_weeks_of, the_best_model_of_the_comparison
from retail.reports import final_list
from retail.reports.answers import (
    FINAL_LIST,
    RESULT_TABLES,
    SMALLEST_GROUP,
    AnswersError,
    check_table,
)
from retail.reports.final_list import (
    ANSWER_NO,
    ANSWER_YES,
    CHANCE_HIGH,
    CHANCE_LOW,
    CHANCES,
    GROUPS,
    KNOWLEDGE,
    KNOWN_HIGH_FROM_PIECES,
    KNOWN_MEDIUM_FROM_PIECES,
    LEARNS_FROM_WEEKS,
    LIST_PLACES,
    LOOK_UP_VIEWS,
    NEVER_PUBLIC_IN_MARTS,
    NEVER_PUBLIC_IN_ML,
    NOTES,
    ON_THE_LIST_WEEKS,
    PART_IS_HIGH_FROM,
    PARTS_OF_THE_LINE,
    PULL_PIECES,
    SOURCES,
    THE_WEEK,
    TOP_PARTS,
    YES_FROM_SCORE,
)

SETTINGS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]
# The week of the list, named by its first day. That day is the cut-off date of the list.
FINAL = THE_WEEK
# A customer is on the list if they bought on one of this many days before the week: 52 weeks.
LOOKS_BACK = 7 * ON_THE_LIST_WEEKS
# The 40 weeks that both models learn from.
LEARN_FROM = list(weeks_to_learn_from())
# The numbers of the three sources, as the column "sources" of the list writes them.
OWN_SOURCE, TOGETHER_SOURCE, BEST_SELLER_SOURCE = 1, 2, 3

THE_SIX_TABLES = [table.name for table in FINAL_LIST.tables]
# The table about the two models counts no group of customers that could be small, so it
# applies no rule on small groups, like the tables about a model of the earlier steps.
WITHOUT_THE_RULE = ("final_list_models",)
THE_THIRTEEN_CHECKS = (
    "final_week_features_are_counted_like_the_others",
    "final_best_sellers_follow_their_rule",
    "final_lists_are_made_for_the_list",
    "final_lists_hold_different_products",
    "final_lists_show_only_products_on_sale",
    "final_lists_come_from_their_sources",
    "final_list_counts_only_earlier_purchases",
    "final_list_follows_the_order_of_the_model",
    "final_list_parts_follow_their_rule",
    "final_list_sources_follow_their_rule",
    "final_list_answers_follow_the_parts",
    "final_list_tables_add_up",
    "the_final_models_learned_only_from_earlier_weeks",
)
# What the two jobs say when nothing has changed since their last run.
THE_ORDER_IS_KEPT = (
    "Nothing has changed since the last run: the same program, the same libraries, "
    "the same features and answers, the same best model. The stored tables are kept."
)
THE_LISTS_ARE_KEPT = (
    "Nothing has changed since the last run: the same program, the same libraries, "
    "the same products and purchases. The stored tables are kept."
)

# ----------------------------------------------------------------------------------------
# The made-up worlds
# ----------------------------------------------------------------------------------------

# The customers at the limits of tests/test_ranked_lists.py buy around one week of step 4.2.
# Here they are added a second time, so many weeks later: then that week is the week of the
# final list, and they stand at the limits of the three sources for it.
WEEKS_LATER = 20


def rich_rows() -> tuple[list[tuple], list[tuple], list[tuple], dict[str, int]]:
    """The raw rows of the first world, and the numbers of the added customers.

    What the customers of the second round would buy in the week itself lies after the last
    day of the data. Those rows are left out: the data holds nothing from that week.
    """
    customers, products, purchases, added = ranked_rows(once_more_weeks_later=WEEKS_LATER)
    kept = [row for row in purchases if date.fromisoformat(row[0]) <= LAST_DAY]
    assert 0 < len(purchases) - len(kept) < 200
    return customers, products, kept, added


def rows_at_the_limits() -> tuple[list[tuple], list[tuple], list[tuple]]:
    """The raw rows of the second world: the customers at the limits of the discount score.

    tests/test_discount_score.py writes next to each of its 21 made-up customers what they
    bought before a week, where a made-up model puts them, and what the rules of step 3.3
    make of that. There the week is the first live week. Here the same customers buy the
    same things as many days before the week of the final list.
    """
    customers = [
        (made_up_id(number), None, None, "ACTIVE", "NONE", str(20 + number), made_up_id(1))
        for number in range(1, CUSTOMERS_OF_STEP_3_3 + 1)
    ]
    products = [
        made_up_product(PRODUCT_A, "Made-up shirt", "It does not exist."),
        made_up_product(PRODUCT_B, "Made-up shirt", "The same shirt in another colour."),
        made_up_product(PRODUCT_C, "Made-up trousers", None),
        made_up_product(NEVER_SOLD_IN_STEP_3_3, "Made-up scarf", "Nobody buys it in these rows."),
    ]
    purchases: list[tuple] = []

    def buys(number: int, day: date, article: str, parts: int, how_many: int = 1) -> None:
        assert FIRST_DAY <= day <= LAST_DAY
        for _ in range(how_many):
            purchases.append((day.isoformat(), made_up_id(number), article, price(parts), "2"))

    # The first customer buys one piece at the regular price on every day of the data, and a
    # second piece on 85 days. With those, exactly half of all pieces of the customers of
    # the list were reduced, and each part 2 can be worked out by hand.
    for day in all_days():
        buys(NUMBER[EVERY_DAY.what], day, PRODUCT_A, FULL)
    for days_before in SECOND_PIECE_ON_DAYS_BEFORE:
        buys(NUMBER[EVERY_DAY.what], FINAL - timedelta(days=days_before), PRODUCT_A, FULL)
    for case in CASES:
        for days_before, article, parts, how_many in case.history:
            buys(NUMBER[case.what], FINAL - timedelta(days=days_before), article, parts, how_many)
    # Two customers who are not on the list: their purchases are older than the 52 weeks.
    buys(BOUGHT_LONG_AGO_ONLY, FINAL - timedelta(days=400), PRODUCT_A, FULL)
    buys(
        BOUGHT_ON_THE_DAY_BEFORE_THE_52_WEEKS,
        FINAL - timedelta(days=LOOKS_BACK + 1),
        PRODUCT_A,
        CUT,
        2,
    )
    return customers, products, purchases


def made_up_order() -> dict[int, int]:
    """A score of a made-up purchase model for each customer at the limits, in millionths.

    The scores put the customers where the cases say: so many customers stand above each.
    Twice two customers get the same score, as in tests/test_discount_score.py.
    """
    return {NUMBER[case.what]: 950_000 - 40_000 * case.above for case in CASES}


# The name of the made-up purchase model of the second world, where no model was compared.
A_MADE_UP_MODEL = "A made-up order"

# ----------------------------------------------------------------------------------------
# The second calculation. It reads the raw rows and the scores of the purchase model, never
# a table that dbt built. It counts in days where the SQL counts in weeks, lines the
# customers up in a plain list where the SQL uses ntile(100), and finds a regular price by
# lining up the single pieces where the SQL adds up price levels.
# ----------------------------------------------------------------------------------------


def customers_on_the_list(purchases: list[Purchase]) -> list[int]:
    """Everybody who bought at least one piece in the 364 days before the week of the list."""
    return scored_before(purchases, FINAL)


def scored_before(purchases: list[Purchase], week: date) -> list[int]:
    """The customers with a purchase in the 364 days before a week, by their numbers."""
    return sorted({p.customer for p in purchases if 1 <= (week - p.day).days <= LOOKS_BACK})


def expected_list(
    purchases: list[Purchase],
    numbers: list[int],
    scores: dict[int, int],
    lists: dict[int, list[int]],
    best_sellers: list[int],
) -> dict[int, dict]:
    """The row of fct_final_list for every customer of the list, by the customer's number.

    scores holds the score that the purchase model gave each customer of the list, and lists
    the products of each customer in the order of their places.
    """
    bought = by(purchases, lambda p: p.customer)
    regular = regular_prices_before(purchases, FINAL)
    moves = expected_moves(purchases, list(numbers))
    on_the_list = customers_on_the_list(purchases)
    assert sorted(scores) == on_the_list == sorted(lists)

    # The line of the customers: the highest score first, then the lower customer number.
    line = sorted(on_the_list, key=lambda customer: (-scores[customer], customer))
    place = {customer: number for number, customer in enumerate(line, start=1)}
    top_tenth = set(first_parts(line, TOP_PARTS))

    before = {
        customer: [p for p in bought[customer] if 1 <= (FINAL - p.day).days <= LOOKS_BACK]
        for customer in on_the_list
    }
    reduced = {
        customer: sum(1 for p in pieces if is_reduced(p.price, regular[p.article]))
        for customer, pieces in before.items()
    }
    pieces_of_all = sum(len(pieces) for pieces in before.values())
    reduced_of_all = sum(reduced.values())

    expected = {}
    for customer in on_the_list:
        pieces = len(before[customer])
        own = {p.article for p in before[customer]}
        above = sum(1 for other in on_the_list if scores[other] > scores[customer])
        expected[customer] = {
            "week_start": FINAL,
            "customer_key": customer,
            "group_order": moves[customer]["later_group_order"],
            "weeks_with_purchase_last_52": len(
                {weeks_before((FINAL - p.day).days) for p in before[customer]}
            ),
            "different_products_last_52": len(own),
            "pieces_last_52": pieces,
            "reduced_pieces_last_52": reduced[customer],
            "place_by_the_model": place[customer],
            "in_top_tenth": customer in top_tenth,
            # "//" divides whole numbers and rounds down, without a decimal number on the way.
            "part_1": 100 * above // (len(line) - 1) if len(line) > 1 else 0,
            "part_2": (
                100
                * (reduced[customer] * pieces_of_all + PULL_PIECES * reduced_of_all)
                // ((pieces + PULL_PIECES) * pieces_of_all)
            ),
            "products_on_the_list": len(lists[customer]),
            # Bought before comes first. A best-seller that the customer bought before
            # counts as bought before, and a partner that is a best-seller as a best-seller.
            "sources": "".join(
                str(
                    OWN_SOURCE
                    if article in own
                    else BEST_SELLER_SOURCE
                    if article in best_sellers
                    else TOGETHER_SOURCE
                )
                for article in lists[customer]
            ),
        }
    return expected


def as_a_person_reads_it(row: dict) -> dict:
    """A row of the view final_list: the stored facts, and everything that follows from them."""
    product = row["part_1"] * row["part_2"]
    is_yes = product >= 100 * YES_FROM_SCORE
    if is_yes:
        note = 1
    elif row["part_2"] >= PART_IS_HIGH_FROM:
        note = 2
    elif row["part_1"] < PART_IS_HIGH_FROM:
        note = 3
    else:
        note = 4
    if row["pieces_last_52"] >= KNOWN_HIGH_FROM_PIECES:
        knowledge = 1
    elif row["pieces_last_52"] >= KNOWN_MEDIUM_FROM_PIECES:
        knowledge = 2
    else:
        knowledge = 3
    return {
        "week_start": row["week_start"],
        "customer_key": row["customer_key"],
        "group_order": row["group_order"],
        "customer_group": GROUPS[row["group_order"] - 1],
        "weeks_with_purchase_last_52": row["weeks_with_purchase_last_52"],
        "different_products_last_52": row["different_products_last_52"],
        "pieces_last_52": row["pieces_last_52"],
        "reduced_pieces_last_52": row["reduced_pieces_last_52"],
        "place_by_the_model": row["place_by_the_model"],
        "in_top_tenth": row["in_top_tenth"],
        "chance_of_buying": CHANCE_HIGH if row["part_1"] < PART_IS_HIGH_FROM else CHANCE_LOW,
        "part_1": row["part_1"],
        "part_2": row["part_2"],
        "discount_score": product // 100,
        "is_yes": is_yes,
        "discount_answer": ANSWER_YES if is_yes else ANSWER_NO,
        "note_order": note,
        "note": NOTES[note - 1],
        "knowledge_order": knowledge,
        "how_much_we_know": KNOWLEDGE[knowledge - 1],
        "products_on_the_list": row["products_on_the_list"],
        "sources": row["sources"],
    }


def is_looked_up(row: dict) -> bool:
    """The look-up page shows the customers in the top tenth and the customers with a yes."""
    return row["in_top_tenth"] or row["is_yes"]


class Expected:
    """Everything the second calculation knows about the final list of one made-up world.

    Three things are taken as they are and not worked out again: the score that the purchase
    model gave each customer, the name of that model, and the days on which the two jobs
    say they ran. The scores are tested on their own, by another route.
    """

    def __init__(
        self,
        purchases: list[Purchase],
        products: list[tuple],
        numbers: list[int],
        scores: dict[int, int],
        purchase_model: str,
        run_days: tuple[date, date],
    ):
        self.purchases = purchases
        self.products = products
        self.scores = scores
        self.purchase_model = purchase_model
        self.run_days = run_days
        self.on_the_list = customers_on_the_list(purchases)
        # The lists: the second calculation of step 4.2, for the week of the list and for
        # everybody on it.
        self.second: Second = second_calculation(
            purchases, products, list_products.the_weeks(), with_a_list=self.on_the_list
        )
        self.lists = {customer: self.second.lists[FINAL, customer] for customer in self.on_the_list}
        self.stored = expected_list(
            purchases, numbers, scores, self.lists, self.second.best_sellers[FINAL]
        )
        self.as_read = {
            customer: as_a_person_reads_it(row) for customer, row in self.stored.items()
        }

    def products_by_name(self) -> list[dict]:
        """The rows of the view final_list_products, by customer and place."""
        words = words_of(self.products)
        rows = []
        for customer in self.on_the_list:
            sources = self.stored[customer]["sources"]
            for place, article in enumerate(self.lists[customer], start=1):
                name, kind, colour = words[article]
                source = int(sources[place - 1])
                rows.append(
                    {
                        "week_start": FINAL,
                        "customer_key": customer,
                        "place": place,
                        "article_id": article,
                        "product_name": name,
                        "product_type": kind,
                        "colour_group": colour,
                        "source_order": source,
                        "source_name": SOURCES[source - 1],
                    }
                )
        return rows

    def look_up_customers(self) -> list[dict]:
        """The rows of the view look_up_customers, by customer."""
        return [
            {**row, "products": ",".join(str(article) for article in self.lists[customer])}
            for customer, row in self.as_read.items()
            if is_looked_up(row)
        ]

    def look_up_products(self) -> list[dict]:
        """The rows of the view look_up_products, by the number of the product."""
        words = words_of(self.products)
        shown = {
            article
            for customer, row in self.as_read.items()
            if is_looked_up(row)
            for article in self.lists[customer]
        }
        return [
            {
                "article_id": article,
                "product_name": words[article][0],
                "product_type": words[article][1],
                "colour_group": words[article][2],
            }
            for article in sorted(shown)
        ]

    def table(self, name: str, smallest_group: int) -> list[dict]:
        """A result table of the step as the second calculation has it."""
        return EXPECTED[name](self, smallest_group)


def expected_totals(final: Expected, smallest_group: int) -> list[dict]:
    rows = list(final.as_read.values())
    customers = len(rows)
    in_top_tenth = sum(1 for row in rows if row["in_top_tenth"])
    with_a_high_chance = sum(1 for row in rows if row["chance_of_buying"] == CHANCE_HIGH)
    with_a_yes = sum(1 for row in rows if row["is_yes"])
    to_look_up = sum(1 for row in rows if is_looked_up(row))
    list_shown = may_be_shown(customers, smallest_group)

    def shown(count: int) -> bool:
        return list_shown and may_be_shown(count, smallest_group)

    return [
        {
            "week_start": FINAL,
            "customers": customers if list_shown else None,
            "customers_in_top_tenth": in_top_tenth if shown(in_top_tenth) else None,
            "customers_with_a_high_chance": (
                with_a_high_chance if shown(with_a_high_chance) else None
            ),
            "share_with_a_high_chance": (
                divided(with_a_high_chance, customers) if shown(with_a_high_chance) else None
            ),
            "customers_with_a_yes": with_a_yes if shown(with_a_yes) else None,
            "share_with_a_yes": divided(with_a_yes, customers) if shown(with_a_yes) else None,
            "customers_to_look_up": to_look_up if shown(to_look_up) else None,
            "products_on_the_lists": (
                sum(len(chosen) for chosen in final.lists.values()) if list_shown else None
            ),
            "different_products": (
                len({article for chosen in final.lists.values() for article in chosen})
                if list_shown
                else None
            ),
        }
    ]


def with_their_yes(
    final: Expected,
    smallest_group: int,
    column: str,
    names: tuple[str, ...],
    words: tuple[str, str],
) -> list[dict]:
    """The customers of the list by one of their marks, and how many of each have a yes."""
    rows = list(final.as_read.values())
    expected = []
    for order, name in enumerate(names, start=1):
        of_these = [row for row in rows if row[column] == order]
        customers = len(of_these)
        with_a_yes = sum(1 for row in of_these if row["is_yes"])
        these_shown = may_be_shown(customers, smallest_group)
        yes_shown = these_shown and may_be_shown(with_a_yes, smallest_group)
        expected.append(
            {
                words[0]: order,
                words[1]: name,
                "customers": customers if these_shown else None,
                "share_of_customers": divided(customers, len(rows)) if these_shown else None,
                "customers_with_a_yes": with_a_yes if yes_shown else None,
                # Where nobody is, there is no share.
                "share_with_a_yes": divided(with_a_yes, customers) if yes_shown else None,
            }
        )
    return expected


def expected_by_group(final: Expected, smallest_group: int) -> list[dict]:
    return with_their_yes(
        final, smallest_group, "group_order", GROUPS, ("group_order", "customer_group")
    )


def expected_by_knowledge(final: Expected, smallest_group: int) -> list[dict]:
    return with_their_yes(
        final, smallest_group, "knowledge_order", KNOWLEDGE, ("knowledge_order", "how_much_we_know")
    )


def expected_by_note(final: Expected, smallest_group: int) -> list[dict]:
    rows = list(final.as_read.values())
    expected = []
    for note_order, note in enumerate(NOTES, start=1):
        customers = sum(1 for row in rows if row["note_order"] == note_order)
        note_shown = may_be_shown(customers, smallest_group)
        expected.append(
            {
                "note_order": note_order,
                "note": note,
                "customers": customers if note_shown else None,
                "share_of_customers": divided(customers, len(rows)) if note_shown else None,
            }
        )
    return expected


def expected_by_source(final: Expected, smallest_group: int) -> list[dict]:
    """What the lists are made of: the source of the product at each place."""
    lists = len(final.lists)
    lists_shown = may_be_shown(lists, smallest_group)
    with_the_source = Counter(
        (int(source), place)
        for row in final.stored.values()
        for place, source in enumerate(row["sources"], start=1)
    )
    expected = []
    for source_order, name in enumerate(SOURCES, start=1):
        for place in range(1, LIST_PLACES + 1):
            customers = with_the_source[source_order, place]
            source_shown = lists_shown and may_be_shown(customers, smallest_group)
            expected.append(
                {
                    "source_order": source_order,
                    "source_name": name,
                    "place": place,
                    "customers": lists if lists_shown else None,
                    "customers_with_the_source": customers if source_shown else None,
                    "share_of_customers": divided(customers, lists) if source_shown else None,
                }
            )
    return expected


def expected_models(final: Expected, smallest_group: int) -> list[dict]:
    """The one row about the two models. No rule on small groups applies to it."""
    scored = {week: set(scored_before(final.purchases, week)) for week in LEARN_FROM}
    facts = final.second.facts()
    scored_on, listed_on = final.run_days
    return [
        {
            "week_start": FINAL,
            "purchase_model": final.purchase_model,
            "purchase_model_first_training_week": LEARN_FROM[0],
            "purchase_model_last_training_week": LEARN_FROM[-1],
            "purchase_model_training_weeks": len(LEARN_FROM),
            "purchase_model_customer_weeks": sum(len(found) for found in scored.values()),
            "purchase_model_customer_weeks_that_bought": sum(
                len(scored[week] & buyers_of(final.purchases, week)) for week in LEARN_FROM
            ),
            "scored_customers": len(final.on_the_list),
            "purchase_model_run_on": scored_on,
            "product_model": rank_products.THE_MODEL,
            "product_model_first_training_week": facts["first_training_week"],
            "product_model_last_training_week": facts["last_training_week"],
            "product_model_training_weeks": len(LEARN_FROM),
            "product_model_customer_weeks": facts["training_customer_weeks"],
            "product_model_candidates": facts["training_candidates"],
            "product_model_candidates_bought": facts["training_candidates_bought"],
            "product_model_candidates_learned_from": facts["candidates_learned_from"],
            "customers_with_a_list": facts["lists"],
            "candidates_of_the_lists": facts["candidates_of_the_lists"],
            "product_model_run_on": listed_on,
        }
    ]


EXPECTED = {
    "final_list_totals": expected_totals,
    "final_list_by_group": expected_by_group,
    "final_list_by_note": expected_by_note,
    "final_list_by_knowledge": expected_by_knowledge,
    "final_list_by_source": expected_by_source,
    "final_list_models": expected_models,
}


# ----------------------------------------------------------------------------------------
# Reading the test bench
# ----------------------------------------------------------------------------------------


def stored(database: Path, relation: str, order: str = "customer_key") -> list[dict]:
    """A table or a view of the test bench, each row by the names of its columns."""
    with duckdb.connect(str(database), read_only=True) as connection:
        answer = connection.execute(f"select * from {relation} order by {order}")
        names = [column[0] for column in answer.description]
        return [dict(zip(names, row, strict=True)) for row in answer.fetchall()]


def scores_in(database: Path) -> dict[int, int]:
    """The score that the first job wrote for each customer, in millionths."""
    rows = rows_of(
        database,
        f"select customer_key, week_start, score_in_millionths from ml.{order_customers.SCORES}",
    )
    assert {week for _, week, _ in rows} == {FINAL}
    scores = {customer: score for customer, _, score in rows}
    assert len(scores) == len(rows), "a customer has two scores"
    return scores


def lists_in(database: Path) -> dict[int, list[int]]:
    """The list that the second job wrote for each customer, place 1 first."""
    places = ", ".join(rank_products.PLACES)
    rows = rows_of(
        database,
        f"select week_start, customer_key, {places} from ml.{list_products.LISTS} order by 2",
    )
    lists = {}
    for week, customer, *products in rows:
        assert week == FINAL
        chosen = [article for article in products if article is not None]
        # The places are filled from the first on, without a gap.
        assert products == chosen + [None] * (LIST_PLACES - len(chosen))
        lists[customer] = chosen
    assert len(lists) == len(rows), "a customer has two lists"
    return lists


def the_run_of(database: Path, job) -> dict:
    """The one row that a job wrote about its run, by the names of its columns."""
    names = list(job.COLUMNS[job.RUN])
    ((*values,),) = rows_of(database, f"select {', '.join(names)} from ml.{job.RUN}")
    return dict(zip(names, values, strict=True))


def as_given(database: Path) -> dict:
    """What the second calculation takes as it is from a world that both jobs ran on."""
    return {
        "scores": scores_in(database),
        "purchase_model": the_run_of(database, order_customers)["model"],
        "run_days": (
            the_run_of(database, order_customers)["run_on"],
            the_run_of(database, list_products)["run_on"],
        ),
    }


def run_a_job(job, database: Path, **settings) -> list[str]:
    """Run one of the two jobs on a test bench. Returns the lines it said."""
    lines: list[str] = []
    warehouse = TestBench(database)
    try:
        assert job.run(warehouse, say=lines.append, **settings) == 0
    finally:
        warehouse.close()
    return lines


# ----------------------------------------------------------------------------------------
# The three worlds
# ----------------------------------------------------------------------------------------

# A day that a test hands to a job as the day of its run.
A_DAY = date(2027, 1, 2)
# What dbt builds from the four tables of the two jobs, and one check among it that also
# reads what the comparison of step 2.2 wrote.
THE_LIST_AND_WHAT_READS_IT = " ".join(
    f"source:ml.{table}+" for table in (*order_customers.TABLES, *list_products.TABLES)
)
NEEDS_THE_COMPARISON = "the_final_models_learned_only_from_earlier_weeks"


def numbers_of(customers: list[tuple]) -> list[int]:
    """The number of every customer of the customer file. made_up_id wrote it as a code."""
    return [int(row[0], 16) for row in customers]


@pytest.fixture(scope="module")
def rich(tmp_path_factory) -> dict:
    """The first world after the whole build, in its eight parts.

    The rule on small groups is switched off here, so that every figure can be compared.
    """
    customers, products, raw_purchases, added = rich_rows()
    work = tmp_path_factory.mktemp("final_list")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, raw_purchases)
    statuses = build_with_scores(database, work)
    purchases = [Purchase(row) for row in raw_purchases]
    numbers = numbers_of(customers)
    return {
        "database": database,
        "work": work,
        "statuses": statuses,
        "purchases": purchases,
        "products": products,
        "numbers": numbers,
        "added": added,
        "expected": Expected(purchases, products, numbers, **as_given(database)),
    }


def write_a_made_up_order(database: Path, purchases: list[Purchase], scores: dict[int, int]):
    """Put made-up scores of a purchase model where the first job writes its own.

    The row about the run says what a model would have learned from in this world, so that
    the table about the two models can be compared like every other table.
    """
    scored = {week: set(scored_before(purchases, week)) for week in LEARN_FROM}
    customer_weeks = sum(len(found) for found in scored.values())
    customers = sorted(scores)
    run_row = {
        "run_on": A_DAY,
        "recipe_fingerprint": "a made-up program",
        "inputs_fingerprint": "made-up rows",
        "model": A_MADE_UP_MODEL,
        "models_in_the_blend": 1,
        "first_training_week": LEARN_FROM[0],
        "last_training_week": LEARN_FROM[-1],
        "training_customer_weeks": customer_weeks,
        "training_customer_weeks_that_bought": sum(
            len(scored[week] & buyers_of(purchases, week)) for week in LEARN_FROM
        ),
        "customer_weeks_learned_from": customer_weeks,
        "list_week": FINAL,
        "scored_customers": len(customers),
        "scores_fingerprint": "scores-made-up",
        **{
            f"version_of_{library.replace('-', '_')}": f"{library} made-up" for library in LIBRARIES
        },
    }
    tables = {
        order_customers.SCORES: {
            "customer_key": np.array(customers, dtype=np.int64),
            "week_start": np.full(len(customers), np.datetime64(FINAL, "D")),
            "score_in_millionths": np.array([scores[one] for one in customers], dtype=np.int64),
        },
        order_customers.RUN: columns_of([run_row]),
    }
    warehouse = TestBench(database)
    try:
        for table in order_customers.TABLES:
            warehouse.write(
                table,
                "Made up for a test.",
                as_table(tables[table], order_customers.COLUMNS[table]),
            )
    finally:
        warehouse.close()


@pytest.fixture(scope="module")
def limits(tmp_path_factory) -> dict:
    """The second world: the made-up customers at the limits of the discount score.

    dbt runs twice. First it builds everything that needs no model. Then the second job
    makes the lists of products, for real, and the scores of a made-up purchase model are
    written where the first job writes its own. Then dbt builds the list and everything
    that reads it. The rule on small groups is switched off.
    """
    customers, products, raw_purchases = rows_at_the_limits()
    work = tmp_path_factory.mktemp("final_list_limits")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, raw_purchases)
    purchases = [Purchase(row) for row in raw_purchases]
    numbers = numbers_of(customers)
    statuses = run_dbt("build", database, work, exclude=NEEDS_THE_SCORES)
    run_a_job(list_products, database, today=A_DAY)
    write_a_made_up_order(database, purchases, made_up_order())
    statuses |= run_dbt(
        "build", database, work, select=THE_LIST_AND_WHAT_READS_IT, exclude=NEEDS_THE_COMPARISON
    )
    return {
        "database": database,
        "work": work,
        "statuses": statuses,
        "purchases": purchases,
        "products": products,
        "numbers": numbers,
        "expected": Expected(purchases, products, numbers, **as_given(database)),
    }


@pytest.fixture(scope="module")
def shared(built_world) -> dict:
    """The world that all test files share. It was built with the rule on small groups."""
    database, statuses, raw_purchases, _ = built_world
    customers, products, _, _ = made_up_world()
    purchases = [Purchase(row) for row in raw_purchases]
    numbers = numbers_of(customers)
    return {
        "database": database,
        "statuses": statuses,
        "purchases": purchases,
        "products": products,
        "numbers": numbers,
        "expected": Expected(purchases, products, numbers, **as_given(database)),
    }


THE_WORLDS = ("rich", "limits", "shared")


@pytest.fixture
def world(request) -> dict:
    """One of the three worlds, by its name: for a test that runs on each of them."""
    return request.getfixturevalue(request.param)


on_every_world = pytest.mark.parametrize("world", THE_WORLDS, indirect=True)
# The two worlds that were built with the rule on small groups switched off.
without_the_rule = pytest.mark.parametrize("world", ("rich", "limits"), indirect=True)


def smallest_group_of(world: dict) -> int:
    """The shared world was built with the rule on small groups, the other two without it."""
    return SMALLEST_GROUP if "work" not in world else 1


# ----------------------------------------------------------------------------------------
# 1. The settings, and the week of the list
# ----------------------------------------------------------------------------------------


def test_the_settings_are_those_of_dbt():
    assert SETTINGS["final_models_learn_from_weeks"] == LEARNS_FROM_WEEKS == 40
    assert SETTINGS["discount_known_high_from_pieces"] == KNOWN_HIGH_FROM_PIECES == 10
    assert SETTINGS["discount_known_medium_from_pieces"] == KNOWN_MEDIUM_FROM_PIECES == 4
    # The rules of the discount score are those of step 3.3, without a change.
    assert SETTINGS["discount_pull_pieces"] == PULL_PIECES == 10
    assert SETTINGS["discount_yes_from_score"] == YES_FROM_SCORE == 50
    assert SETTINGS["discount_part_is_high_from"] == PART_IS_HIGH_FROM == 50
    # A list has twelve places, and who is on the list bought in the 52 weeks before.
    assert SETTINGS["list_places"] == LIST_PLACES == 12
    assert SETTINGS["buy_again_weeks"] == ON_THE_LIST_WEEKS == 52
    # The top tenth is the one of steps 2.2 and 2.3: the first ten of 100 equal parts.
    assert (PARTS_OF_THE_LINE, TOP_PARTS) == (plan_of_the_comparison.PARTS, 10)
    assert plan_of_the_comparison.TOP_PARTS == TOP_PARTS
    sql = (DBT_PROJECT / "models" / "marts" / "fct_final_list.sql").read_text(encoding="utf-8")
    assert f"ntile({PARTS_OF_THE_LINE}) over (" in sql
    assert f"in_order.part_of_the_line <= {TOP_PARTS} as in_top_tenth" in sql
    # The words that a list shows. The SQL has them in macros, and the views of the three
    # worlds are compared with rows that are written with the words of Python.
    assert CHANCES == (CHANCE_HIGH, CHANCE_LOW) == ("high", "low")
    assert KNOWLEDGE == ("high", "medium", "low")
    assert (ANSWER_YES, ANSWER_NO) == ("give a discount", "no discount needed")
    assert len(NOTES) == 4 and len(GROUPS) == 8 and len(SOURCES) == 3
    # The lists are made for so many customers at a time on the real data. That is far
    # more than a made-up world holds, so one test makes them in small portions.
    assert CUSTOMERS_AT_A_TIME == 100_000


def test_the_week_of_the_list_is_the_week_after_the_data():
    last_day = date.fromisoformat(SETTINGS["last_day_of_data"])
    assert last_day == LAST_DAY
    assert FINAL == last_day + timedelta(days=1) == date(2020, 9, 23) == LATER_DAY
    # A week runs from Wednesday to Tuesday and is named by its first day.
    assert FINAL.weekday() == 2
    # Both models learn from the 40 weeks before it: 18 Dec 2019 to 16 Sep 2020.
    assert len(LEARN_FROM) == LEARNS_FROM_WEEKS
    assert (LEARN_FROM[0], LEARN_FROM[-1]) == (date(2019, 12, 18), date(2020, 9, 16))
    assert [
        later - earlier for earlier, later in zip(LEARN_FROM, LEARN_FROM[1:], strict=False)
    ] == [timedelta(weeks=1)] * (LEARNS_FROM_WEEKS - 1)
    assert LEARN_FROM[-1] + timedelta(weeks=1) == FINAL
    # The last twelve of them are the live weeks, and the 28 before those are the last 28 of
    # the 40 weeks that the models of steps 2.3 and 4.3 learned from.
    plan = the_plan()
    live = list(live_weeks_of(plan))
    before_the_live_weeks = list(plan.weeks_to_learn_from + plan.judging_weeks)
    assert LEARN_FROM[-len(live) :] == live
    assert LEARN_FROM[: -len(live)] == before_the_live_weeks[len(live) :]
    # As many weeks as the models that were judged had behind them.
    assert len(before_the_live_weeks) == LEARNS_FROM_WEEKS
    assert len(live_lists.the_weeks().to_learn_from) == LEARNS_FROM_WEEKS
    # The weeks of the second job: those 40 to learn from, and the one week of the lists.
    weeks = list_products.the_weeks()
    assert (list(weeks.to_learn_from), weeks.of_the_lists) == (LEARN_FROM, (FINAL,))
    assert rank_products.first_day_not_read(weeks) == FINAL
    # The first world moves its customers at the limits to exactly that week.
    assert THE_WEEK_OF_STEP_4_2 + timedelta(weeks=WEEKS_LATER) == FINAL


def test_what_is_never_public_is_named(rich):
    """The settings file names what is about single customers, and dbt builds all of it."""
    with duckdb.connect(str(rich["database"]), read_only=True) as bench:
        built = {
            (schema, name): kind
            for schema, name, kind in bench.execute(
                "select table_schema, table_name, table_type from information_schema.tables"
            ).fetchall()
        }
    for name in NEVER_PUBLIC_IN_MARTS:
        assert ("marts", name) in built, name
    for name in NEVER_PUBLIC_IN_ML:
        assert built["ml", name] == "BASE TABLE", name
    assert set(LOOK_UP_VIEWS) <= set(NEVER_PUBLIC_IN_MARTS)
    # Four of them are views: they store nothing, and a change to the score changes them.
    views = {name for (schema, name), kind in built.items() if schema == "marts" and kind == "VIEW"}
    assert views >= {"features_final_week", "final_list", "final_list_products", *LOOK_UP_VIEWS}
    assert (
        built["marts", "fct_final_list"] == built["marts", "fct_final_best_sellers"] == "BASE TABLE"
    )
    # Nothing of it is a result table, and the six result tables are the six of the step.
    assert not set(NEVER_PUBLIC_IN_MARTS) & {table.name for table in RESULT_TABLES}
    assert THE_SIX_TABLES == [
        "final_list_totals",
        "final_list_by_group",
        "final_list_by_note",
        "final_list_by_knowledge",
        "final_list_by_source",
        "final_list_models",
    ]
    for name in THE_SIX_TABLES:
        assert built["reporting", name] == "BASE TABLE"
    assert final_list.THE_WEEK == FINAL


# ----------------------------------------------------------------------------------------
# 2. The features of the week of the list
# ----------------------------------------------------------------------------------------


def code_lines(text: str) -> list[str]:
    """The lines of a query that do something: no comment line, no comment behind a line."""
    lines = []
    for line in text.splitlines():
        code = line.split(" -- ")[0].strip()
        if code and not code.startswith("--"):
            lines.append(code)
    return lines


def test_the_features_of_the_final_week_are_counted_by_the_query_of_all_other_weeks():
    """The macro holds a copy of the query of features_customer_week. Compare the two texts.

    The view of year 2 is part of what the comparison of step 2.2 read, so it is left as it
    is, and the week of the list gets a view of its own. The copy may differ in one line
    only: where the weeks come from.
    """
    macros = (DBT_PROJECT / "macros" / "final_list.sql").read_text(encoding="utf-8")
    start = macros.index("{% macro features_of_weeks(list_of_weeks) -%}")
    copy = code_lines(macros[start : macros.index("{%- endmacro %}", start)].split("-%}", 1)[1])
    view = (DBT_PROJECT / "models" / "marts" / "features_customer_week.sql").read_text(
        encoding="utf-8"
    )
    original = code_lines(view[view.index("with purchases_before as (") :])
    assert len(copy) == len(original) > 50
    assert [
        (ours, theirs) for ours, theirs in zip(copy, original, strict=True) if ours != theirs
    ] == [("from {{ list_of_weeks }} as weeks", "from {{ ref('int_target_weeks') }} as weeks")]
    # The view of the week of the list is that macro and nothing else.
    final = (DBT_PROJECT / "models" / "marts" / "features_final_week.sql").read_text(
        encoding="utf-8"
    )
    assert code_lines(final) == [
        "{{ config(materialized='view') }}",
        "{{ features_of_weeks(ref('int_final_list_weeks')) }}",
    ]
    # And the list of weeks is the one week after the data.
    weeks = (DBT_PROJECT / "models" / "intermediate" / "int_final_list_weeks.sql").read_text(
        encoding="utf-8"
    )
    assert code_lines(weeks)[-1] == "select {{ first_day_of_the_final_week() }} as week_start"


@on_every_world
def test_the_features_of_the_final_week_equal_the_second_calculation(world):
    """Every feature of every customer of the list, worked out in plain Python, day by day."""
    expected = sorted(
        expected_features(world["purchases"], [FINAL]), key=lambda row: row["customer_key"]
    )
    found = stored(world["database"], "marts.features_final_week")
    assert [row["customer_key"] for row in found] == world["expected"].on_the_list
    assert len(found) > 20
    assert_same(found, expected)
    # The names of the features are those of the view of year 2, in the same order.
    with duckdb.connect(str(world["database"]), read_only=True) as bench:
        columns = [
            [
                name
                for (name,) in bench.execute(
                    "select column_name from information_schema.columns where table_schema = "
                    f"'marts' and table_name = '{view}' order by ordinal_position"
                ).fetchall()
            ]
            for view in ("features_final_week", "features_customer_week")
        ]
    assert columns[0] == columns[1] == ["customer_key", "week_start", *SQL_FEATURES]


# ----------------------------------------------------------------------------------------
# 3. The first job: the order of the customers
# ----------------------------------------------------------------------------------------

# What a line of the log of the first job may look like, with every number replaced by N. A
# count of rows or of seconds is fine. A line that says how good the model is has no place
# in a public log, and neither has its name.
LINES_OF_THE_ORDER = [
    r"The order of the final list: the best model of the comparison learns from N weeks, "
    r"N-N-N to N-N-N, and then scores the customers of the week from N-N-N\.",
    r"Read N customer-weeks of N weeks \(features and answers\) in N seconds",
    r"  The model learned in N seconds",
    r"Read N customer-weeks of N weeks \(features, without the answers\) in N seconds",
    r"Scored N customers of the list in N seconds\. The scores are fixed now\.",
    r"Wrote N tables to the dataset ml in N seconds\. The whole job took N minutes\.",
]


def scored_rows(purchases: list[Purchase], weeks: list[date]) -> list[dict]:
    """The scored customers of some weeks with all their features, from plain Python.

    They come week after week, and within a week in the order of the customer numbers, as
    the job holds them.
    """
    by_week = by(expected_features(purchases, list(weeks)), lambda row: row["week_start"])
    return [
        row
        for week in weeks
        for row in sorted(by_week.get(week, []), key=lambda row: row["customer_key"])
    ]


def as_inputs(rows: list[dict]) -> np.ndarray:
    """The 55 inputs of a model for some customer-weeks, from their features."""
    return model_inputs({name: np.array([row[name] for row in rows]) for name in SQL_FEATURES})


def the_best_model_in(database: Path):
    warehouse = TestBench(database)
    try:
        return the_best_model_of_the_comparison(warehouse)
    finally:
        warehouse.close()


@pytest.fixture(scope="module")
def another_route(rich) -> dict:
    """The scores of the first world once more, by a route that reads no table of dbt.

    The features of the 40 weeks and of the week of the list are worked out in plain Python
    from the raw rows, and so are the answers. The model that the comparison named learns
    from them with the settings of step 2.2. Only the name of the model is read.
    """
    purchases = rich["purchases"]
    best = the_best_model_in(rich["database"])
    to_learn_from = scored_rows(purchases, LEARN_FROM)
    buyers = {week: buyers_of(purchases, week) for week in LEARN_FROM}
    bought = np.array(
        [row["customer_key"] in buyers[row["week_start"]] for row in to_learn_from], dtype=np.uint8
    )
    inputs = as_inputs(to_learn_from)
    by_name = {candidate.name: candidate for candidate in CANDIDATES}
    models, rows_used = [], []
    for name in best.members:
        model, used = trained(by_name[name], inputs, bought)
        models.append(model)
        rows_used.append(used)
    of_the_list = scored_rows(purchases, [FINAL])
    scores = in_millionths(chance_of_several(models)(as_inputs(of_the_list)))
    return {
        "best": best,
        "customer_weeks": len(to_learn_from),
        "that_bought": int(bought.sum()),
        "learned_from": max(rows_used),
        "customers": [row["customer_key"] for row in of_the_list],
        "scores": scores,
    }


def test_the_first_job_reads_the_final_week_as_the_comparison_reads_any_week(rich):
    """The features of the week of the list reach the model by the code of step 2.2."""
    warehouse = TestBench(rich["database"])
    try:
        read = read_customer_weeks(
            order_customers.WithTheFinalWeek(warehouse),
            (FINAL,),
            answers=False,
            say=lambda line: None,
        )
    finally:
        warehouse.close()
    expected = scored_rows(rich["purchases"], [FINAL])
    assert read.weeks == (FINAL,)
    assert read.customer_keys.tolist() == [row["customer_key"] for row in expected]
    assert read.customer_keys.tolist() == rich["expected"].on_the_list
    assert read.starts.tolist() == [0, len(expected)]
    # The 55 inputs of every customer, from the features of the second calculation.
    assert np.array_equal(read.inputs, as_inputs(expected))
    # There is no answer for that week, and the job does not ask for one.
    assert read.bought is None


def test_the_final_week_is_asked_for_features_and_for_nothing_else(rich):
    """The wrapper passes on a question for the features, under the name of the other view."""
    warehouse = TestBench(rich["database"])
    try:
        wrapped = order_customers.WithTheFinalWeek(warehouse)
        assert (wrapped.marts, wrapped.ml) == (warehouse.marts, warehouse.ml)
        assert (
            wrapped.renamed("select * from marts.features_customer_week as features")
            == "select * from marts.features_final_week as features"
        )
        refused = (
            # The answers of a week: who bought in it.
            query_for_packed_rows(wrapped.marts, FINAL, FINAL, answers=True),
            "select * from marts.labels_customer_week",
            # Anything that is not about the features.
            "select * from marts.fct_purchases",
            "select 1",
        )
        for query in refused:
            with pytest.raises(JobError, match="asks for something else than features"):
                wrapped.ask(query)
            with pytest.raises(JobError, match="asks for something else than features"):
                wrapped.packed(query, lambda row: None)
        # Asked for the answers of the week of the list, the reading stops.
        with pytest.raises(JobError, match="asks for something else than features"):
            read_customer_weeks(wrapped, (FINAL,), answers=True, say=lambda line: None)
        # And a week that the view does not hold is not read as the week of the list.
        with pytest.raises(JobError, match="do not hold exactly the weeks of the plan"):
            read_customer_weeks(wrapped, (LEARN_FROM[-1],), answers=False, say=lambda line: None)
    finally:
        warehouse.close()


def test_the_scores_of_the_first_job_equal_those_of_another_route(rich, another_route):
    found = scores_in(rich["database"])
    expected = dict(zip(another_route["customers"], another_route["scores"].tolist(), strict=True))
    assert found == expected
    # Everybody on the list has a score, and nobody else.
    assert sorted(found) == rich["expected"].on_the_list
    assert len(found) > 200
    # The model does not give everybody the same score, and a few customers share one.
    assert 100 < len(set(found.values())) < len(found)
    assert all(0 <= score <= 1_000_000 for score in found.values())


def versions_of(libraries: tuple[str, ...]) -> dict[str, str]:
    """What a job writes about the libraries it ran with: the name, then the version."""
    return {
        f"version_of_{library.replace('-', '_')}": (
            f"{library} {importlib.metadata.version(library)}"
        )
        for library in libraries
    }


def test_the_one_row_about_the_run_of_the_first_job(rich, another_route):
    written = the_run_of(rich["database"], order_customers)
    best = another_route["best"]
    keys = np.array(another_route["customers"], dtype=np.int64)
    code = hashlib.sha256(keys.tobytes() + another_route["scores"].tobytes()).hexdigest()[:16]
    assert written == {
        "run_on": written["run_on"],
        "recipe_fingerprint": order_customers.code_of_the_job(),
        "inputs_fingerprint": written["inputs_fingerprint"],
        "model": best.name,
        "models_in_the_blend": len(best.members),
        "first_training_week": LEARN_FROM[0],
        "last_training_week": LEARN_FROM[-1],
        "training_customer_weeks": another_route["customer_weeks"],
        "training_customer_weeks_that_bought": another_route["that_bought"],
        "customer_weeks_learned_from": another_route["learned_from"],
        "list_week": FINAL,
        "scored_customers": len(another_route["customers"]),
        "scores_fingerprint": f"scores-{code}",
        **versions_of(LIBRARIES),
    }
    # The build ran a moment ago. Around midnight that can have been yesterday.
    assert date.today() - written["run_on"] in (timedelta(0), timedelta(days=1))
    assert re.fullmatch(r"[0-9a-f]{32}", written["recipe_fingerprint"])
    assert re.fullmatch(r"[0-9a-f]{32}", written["inputs_fingerprint"])
    assert another_route["that_bought"] > 100
    assert 0 < another_route["learned_from"] <= another_route["customer_weeks"]
    # The program of the job is the two files of its folder that it names, and the second
    # job has the other one. A change to the plan makes both run again.
    folder = Path(order_customers.__file__).parent
    assert {path.name for path in folder.glob("*.py")} - {"__init__.py"} == {
        *order_customers.THE_PROGRAM,
        *list_products.THE_PROGRAM,
    }
    assert order_customers.THE_PROGRAM == ("order_customers.py", "plan.py")
    assert list_products.THE_PROGRAM == ("list_products.py", "plan.py")


def test_the_tables_of_both_jobs_are_the_ones_dbt_expects(rich):
    """dbt/models/ml/sources.yml describes the tables in words. COLUMNS declares them."""
    file = DBT_PROJECT / "models" / "ml" / "sources.yml"
    described = {
        table["name"]: [column["name"] for column in table["columns"]]
        for table in yaml.safe_load(file.read_text(encoding="utf-8"))["sources"][0]["tables"]
    }
    declared = {**order_customers.COLUMNS, **list_products.COLUMNS}
    assert set(declared) == {
        "final_scores",
        "final_score_run",
        "final_recommendations",
        "final_recommendation_run",
    }
    assert set(order_customers.TABLES) == set(order_customers.COLUMNS)
    assert set(list_products.TABLES) == set(list_products.COLUMNS)
    for name, columns in declared.items():
        assert described[name] == list(columns), name
    # The lists and the row about their run have the columns of step 4.2.
    assert list_products.COLUMNS[list_products.LISTS] == rank_products.COLUMNS[rank_products.LISTS]
    assert list_products.COLUMNS[list_products.RUN] == rank_products.COLUMNS[rank_products.RUN]
    assert list(list_products.COLUMNS[list_products.LISTS]) == [
        "week_start",
        "customer_key",
        *rank_products.PLACES,
    ]
    kinds = {"BIGINT": "int64", "VARCHAR": "string", "DATE": "date32[day]"}
    with duckdb.connect(str(rich["database"]), read_only=True) as bench:
        for name, columns in declared.items():
            built = bench.execute(
                "select column_name, data_type from information_schema.columns "
                f"where table_schema = 'ml' and table_name = '{name}' order by ordinal_position"
            ).fetchall()
            assert [(column, kinds[kind]) for column, kind in built] == [
                (column, str(kind)) for column, kind in columns.items()
            ], name


def test_the_first_job_takes_the_model_that_the_comparison_named(rich, tmp_path):
    """The job picks nothing itself. If the comparison names another model, it follows."""
    database = rich["database"]
    best = the_best_model_in(database)
    assert the_run_of(database, order_customers)["model"] == best.name
    other = next(one.name for one in CANDIDATES if one.name not in (best.name, *best.members))
    copy = copy_of(database, tmp_path / "copy")
    with duckdb.connect(str(copy)) as connection:
        connection.execute("update ml.propensity_run set best_candidate = ?", [other])
        connection.execute(
            "update ml.propensity_contest set is_the_best = (candidate = ?)", [other]
        )
    # What the job reads has changed, so it runs without being told to.
    assert len(run_a_job(order_customers, copy)) == len(LINES_OF_THE_ORDER)
    written = the_run_of(copy, order_customers)
    assert (written["model"], written["models_in_the_blend"]) == (other, 1)
    # Another model gives other scores to the same customers.
    after, before = scores_in(copy), scores_in(database)
    assert sorted(after) == sorted(before) and after != before


@pytest.mark.parametrize(
    ("fault", "message"),
    [
        ("drop table ml.propensity_contest", "has not written its tables yet"),
        ("delete from ml.propensity_run", "do not name exactly one best model"),
        (
            # A simple rule is no model: it gives an order and no chance to buy.
            "update ml.propensity_contest set is_the_best = (candidate = 'Bought most often'); "
            "update ml.propensity_run set best_candidate = 'Bought most often'",
            "is not a model that this job knows",
        ),
    ],
)
def test_the_first_job_stops_if_the_comparison_names_no_single_model(
    rich, tmp_path, fault, message
):
    copy = copy_of(rich["database"], tmp_path / "copy")
    everything = [f"select * from ml.{table} order by all" for table in order_customers.TABLES]
    before = [rows_of(copy, query) for query in everything]
    with duckdb.connect(str(copy)) as connection:
        connection.execute(fault)
    warehouse = TestBench(copy)
    try:
        with pytest.raises(JobError, match=message):
            order_customers.run(warehouse, say=lambda line: None, run_again=True)
    finally:
        warehouse.close()
    # Nothing was written: the stored tables are as they were.
    assert [rows_of(copy, query) for query in everything] == before


def test_the_first_job_runs_again_only_if_something_has_changed(rich, tmp_path, monkeypatch):
    database = rich["database"]
    copy = copy_of(database, tmp_path / "copy")
    everything = [f"select * from ml.{table} order by all" for table in order_customers.TABLES]
    before = [rows_of(copy, query) for query in everything]
    # Nothing has changed since the build: the job says so and writes nothing.
    assert run_a_job(order_customers, copy) == [THE_ORDER_IS_KEPT]
    assert [rows_of(copy, query) for query in everything] == before

    # Told to run again, it gives every customer the same score.
    lines = run_a_job(order_customers, copy, run_again=True, today=A_DAY)
    assert len(lines) == len(LINES_OF_THE_ORDER)
    assert scores_in(copy) == scores_in(database)
    again, first = the_run_of(copy, order_customers), the_run_of(database, order_customers)
    assert again["run_on"] == A_DAY
    assert {**again, "run_on": first["run_on"]} == first
    assert run_a_job(order_customers, copy) == [THE_ORDER_IS_KEPT]

    # One customer bought one piece more in the week before the week of the list: a feature
    # of that week changed.
    with duckdb.connect(str(copy)) as connection:
        connection.execute(
            "update marts.fct_customer_week set pieces = pieces + 1 where week_start = ? and "
            "customer_key = (select min(customer_key) from marts.fct_customer_week "
            "where week_start = ?)",
            [LEARN_FROM[-1], LEARN_FROM[-1]],
        )
    assert len(run_a_job(order_customers, copy)) == len(LINES_OF_THE_ORDER)
    assert run_a_job(order_customers, copy) == [THE_ORDER_IS_KEPT]

    # The program of the job has changed.
    monkeypatch.setattr(order_customers, "code_of_the_job", lambda: "another program")
    assert len(run_a_job(order_customers, copy)) == len(LINES_OF_THE_ORDER)
    assert run_a_job(order_customers, copy) == [THE_ORDER_IS_KEPT]
    monkeypatch.undo()
    assert len(run_a_job(order_customers, copy)) == len(LINES_OF_THE_ORDER)
    assert run_a_job(order_customers, copy) == [THE_ORDER_IS_KEPT]

    # The comparison of the models ran again and wrote another code about itself.
    with duckdb.connect(str(copy)) as connection:
        connection.execute("update ml.propensity_run set inputs_fingerprint = 'another one'")
    assert len(run_a_job(order_customers, copy)) == len(LINES_OF_THE_ORDER)
    assert run_a_job(order_customers, copy) == [THE_ORDER_IS_KEPT]

    # A run that was cut short left no row about itself: the next one starts over. And so
    # does a run after a table of the job is gone.
    with duckdb.connect(str(copy)) as connection:
        connection.execute(f"delete from ml.{order_customers.RUN}")
    assert len(run_a_job(order_customers, copy)) == len(LINES_OF_THE_ORDER)
    with duckdb.connect(str(copy)) as connection:
        connection.execute(f"drop table ml.{order_customers.SCORES}")
    assert len(run_a_job(order_customers, copy)) == len(LINES_OF_THE_ORDER)
    assert sorted(scores_in(copy)) == sorted(scores_in(database))


def test_the_log_of_the_first_job_says_nothing_about_the_model(rich, another_route, tmp_path):
    copy = copy_of(rich["database"], tmp_path / "copy")
    lines = run_a_job(order_customers, copy, run_again=True)
    shapes = [re.sub(A_NUMBER, "N", line) for line in lines]
    # Each line is there once, in this order: the scores are fixed before anything is written.
    assert len(shapes) == len(LINES_OF_THE_ORDER)
    for shape, allowed in zip(shapes, LINES_OF_THE_ORDER, strict=True):
        assert re.fullmatch(allowed, shape), shape
    # No line names the model, a candidate or a simple rule.
    best = another_route["best"]
    names = [one.name for one in CANDIDATES] + [best.name, MOST_OFTEN, MOST_RECENT]
    assert not [line for line in lines for name in names if name in line]
    # The log says how many customer-weeks were read and how many customers got a score.
    # It does not say how many of the customer-weeks bought: with the first number that
    # would be the share of buyers that the model starts from.
    numbers = {
        int(number.replace(",", "")) for line in lines for number in re.findall(A_NUMBER, line)
    }
    assert another_route["customer_weeks"] in numbers
    assert len(another_route["customers"]) in numbers
    assert another_route["that_bought"] not in numbers
    for word in ("chance", "share", "better", "worse", "ahead", "found", "%"):
        assert not [line for line in lines if word in line.lower()], word


def test_the_first_job_from_the_command_line(rich, tmp_path, monkeypatch, capsys):
    copy = copy_of(rich["database"], tmp_path / "copy")
    monkeypatch.setenv("RETAIL_TEST_BENCH", str(copy))
    assert order_customers.main(["--target", "test_bench"]) == 0
    assert capsys.readouterr().out == THE_ORDER_IS_KEPT + "\n"
    assert order_customers.main(["--target", "test_bench", "--run-again"]) == 0
    assert "The scores are fixed now." in capsys.readouterr().out

    # The comparison has not run: the job stops and says why.
    with duckdb.connect(str(copy)) as connection:
        connection.execute("drop table ml.propensity_run")
    assert order_customers.main(["--target", "test_bench"]) == 1
    assert capsys.readouterr().out == (
        "Stopped: The comparison of the models has not written its tables yet.\n"
    )


# ----------------------------------------------------------------------------------------
# 4. The second job: twelve products for each customer
# ----------------------------------------------------------------------------------------

# What a line of the log of the second job may look like, with every number replaced by N.
LINES_OF_THE_LISTS = [
    r"The products of the final list: the model learns from the buyers of N weeks, N-N-N to "
    r"N-N-N, and then makes a list for every customer who bought in the N weeks before N-N-N\.",
    r"Read N products and N purchases from before N-N-N in N seconds",
    r"Gathered the candidates of N weeks to learn from in N seconds: N buyers, N candidates",
    r"The model learned in N seconds",
    r"Made N lists for the week from N-N-N in N seconds, N customers at a time\. "
    r"The lists are fixed now\.",
    r"Wrote N tables to the dataset ml in N seconds\. The whole job took N minutes\.",
]


@on_every_world
def test_the_lists_of_the_second_job_equal_the_second_calculation(world):
    expected = world["expected"]
    found = lists_in(world["database"])
    # Everybody who bought in the 52 weeks before the week has a list, and nobody else.
    assert sorted(found) == expected.on_the_list
    assert found == expected.lists
    for chosen in found.values():
        assert len(set(chosen)) == len(chosen) <= LIST_PLACES


@on_every_world
def test_the_one_row_about_the_run_of_the_second_job(world):
    written = the_run_of(world["database"], list_products)
    facts = world["expected"].second.facts()
    assert written == {
        "run_on": written["run_on"],
        "recipe_fingerprint": list_products.code_of_the_job(),
        "inputs_fingerprint": written["inputs_fingerprint"],
        **facts,
        **versions_of(rank_products.LIBRARIES),
    }
    assert (facts["first_list_week"], facts["last_list_week"]) == (FINAL, FINAL)
    assert (facts["first_training_week"], facts["last_training_week"]) == (
        LEARN_FROM[0],
        LEARN_FROM[-1],
    )
    assert facts["lists"] == len(world["expected"].on_the_list)
    assert re.fullmatch(r"lists-[0-9a-f]{16}", written["lists_fingerprint"])
    assert re.fullmatch(r"[0-9a-f]{32}", written["recipe_fingerprint"])
    assert re.fullmatch(r"[0-9a-f]{32}", written["inputs_fingerprint"])
    # The code of the program covers the program of step 4.2 as well, which does the work.
    assert written["recipe_fingerprint"] != rank_products.code_of_the_job()
    assert list_products.THE_PROGRAM_OF_THE_LISTS == rank_products.THE_PROGRAM


def test_the_first_world_is_rich_enough_for_the_lists(rich):
    """The lists of the first world are full, varied, and made from all three sources."""
    expected = rich["expected"]
    assert len(expected.lists) > 200
    assert {len(chosen) for chosen in expected.lists.values()} == {LIST_PLACES}
    assert len({tuple(chosen) for chosen in expected.lists.values()}) > 100
    sources = Counter(source for row in expected.stored.values() for source in row["sources"])
    assert set(sources) == {str(OWN_SOURCE), str(TOGETHER_SOURCE), str(BEST_SELLER_SOURCE)}
    assert min(sources.values()) > 300
    # The customers at the limits of the three sources were added a second time, twenty
    # weeks later. Those who bought before the week of the list are on it.
    second_round = [number for what, number in rich["added"].items() if what.endswith(LATER)]
    assert len(second_round) > 10
    assert len(set(second_round) & set(expected.on_the_list)) > 10
    # A customer of the customer file who is not on the list bought long ago or never.
    assert len(rich["numbers"]) - len(expected.on_the_list) > 100
    # The model learned from candidates that were bought and from candidates that were not.
    facts = expected.second.facts()
    assert 0 < facts["training_candidates_bought"] < facts["candidates_learned_from"]
    assert facts["candidates_learned_from"] < facts["training_candidates"]
    assert facts["candidates_of_the_lists"] > LIST_PLACES * facts["lists"]


def as_plain_lists(columns: dict[str, np.ndarray]) -> dict[int, list[int]]:
    """The lists as the job hands them on, by customer, without the empty places."""
    places = np.column_stack(
        [np.ma.filled(columns[name], NO_PRODUCT) for name in rank_products.PLACES]
    )
    assert {str(week) for week in columns["week_start"]} == {FINAL.isoformat()}
    return {
        int(customer): [int(article) for article in row if article != NO_PRODUCT]
        for customer, row in zip(columns["customer_key"], places, strict=True)
    }


def test_the_lists_do_not_depend_on_how_many_customers_are_taken_at_a_time(rich):
    """On the real data the lists are made for 100,000 customers at a time.

    The made-up world has far fewer customers, so the job of the build made all lists in one
    go. Here they are made one customer at a time, a few at a time, and all at once.
    """
    expected = rich["expected"]
    products, purchases = as_arrays(rich["purchases"], rich["products"])
    model, facts_of_the_model = rank_products.learn(
        purchases, products, list_products.the_weeks(), lambda line: None
    )
    customers = list_products.customers_of_the_list(purchases)
    assert customers.tolist() == expected.on_the_list
    written = the_run_of(rich["database"], list_products)
    for name, value in facts_of_the_model.items():
        assert written[name] == value, name

    for at_a_time in (1, 10, 64, len(customers), CUSTOMERS_AT_A_TIME):
        said: list[str] = []
        columns, facts = list_products.make_the_lists(
            model, purchases, products, customers, said.append, at_a_time=at_a_time
        )
        assert as_plain_lists(columns) == expected.lists, at_a_time
        assert list(columns) == list(list_products.COLUMNS[list_products.LISTS])
        assert columns["customer_key"].tolist() == expected.on_the_list
        # The same code stands for the same lists, however they were made.
        assert facts == {
            name: written[name]
            for name in (
                "first_list_week",
                "last_list_week",
                "lists",
                "candidates_of_the_lists",
                "lists_fingerprint",
            )
        }, at_a_time
        # One line for all portions together.
        assert len(said) == 1 and f"{at_a_time:,} customers at a time" in said[0]

    # Without a customer there is no list to make, and the job says so.
    with pytest.raises(JobError, match="Nobody bought in the 52 weeks before the week"):
        list_products.make_the_lists(model, purchases, products, customers[:0], lambda line: None)


def test_the_second_job_runs_again_only_if_something_has_changed(rich, tmp_path, monkeypatch):
    database = rich["database"]
    copy = copy_of(database, tmp_path / "copy")
    everything = [f"select * from ml.{table} order by all" for table in list_products.TABLES]
    before = [rows_of(copy, query) for query in everything]
    # Nothing has changed since the build: the job says so and writes nothing.
    assert run_a_job(list_products, copy) == [THE_LISTS_ARE_KEPT]
    assert [rows_of(copy, query) for query in everything] == before

    # Told to run again, it makes the same lists: the same code stands for all of them.
    lines = run_a_job(list_products, copy, run_again=True, today=A_DAY)
    assert len(lines) == len(LINES_OF_THE_LISTS)
    assert lists_in(copy) == lists_in(database)
    again, first = the_run_of(copy, list_products), the_run_of(database, list_products)
    assert again["run_on"] == A_DAY
    assert {**again, "run_on": first["run_on"]} == first
    assert run_a_job(list_products, copy) == [THE_LISTS_ARE_KEPT]

    # The program of the job has changed.
    monkeypatch.setattr(list_products, "code_of_the_job", lambda: "another program")
    assert len(run_a_job(list_products, copy)) == len(LINES_OF_THE_LISTS)
    assert run_a_job(list_products, copy) == [THE_LISTS_ARE_KEPT]
    monkeypatch.undo()
    assert len(run_a_job(list_products, copy)) == len(LINES_OF_THE_LISTS)
    assert run_a_job(list_products, copy) == [THE_LISTS_ARE_KEPT]

    # The program of step 4.2 has changed: it makes the lists, so the job runs again.
    monkeypatch.setattr(rank_products, "code_of_the_job", lambda: "another program of step 4.2")
    assert len(run_a_job(list_products, copy)) == len(LINES_OF_THE_LISTS)
    assert run_a_job(list_products, copy) == [THE_LISTS_ARE_KEPT]
    monkeypatch.undo()
    assert len(run_a_job(list_products, copy)) == len(LINES_OF_THE_LISTS)

    # One purchase from before the week is gone: what the job reads has changed.
    with duckdb.connect(str(copy)) as connection:
        connection.execute(
            "delete from marts.fct_purchases where purchase_date = "
            "(select min(purchase_date) from marts.fct_purchases)"
        )
    assert len(run_a_job(list_products, copy)) == len(LINES_OF_THE_LISTS)
    assert run_a_job(list_products, copy) == [THE_LISTS_ARE_KEPT]

    # A run that was cut short left no row about itself: the next one starts over. And so
    # does a run after a table of the job is gone.
    with duckdb.connect(str(copy)) as connection:
        connection.execute(f"delete from ml.{list_products.RUN}")
    assert len(run_a_job(list_products, copy)) == len(LINES_OF_THE_LISTS)
    with duckdb.connect(str(copy)) as connection:
        connection.execute(f"drop table ml.{list_products.LISTS}")
    assert len(run_a_job(list_products, copy)) == len(LINES_OF_THE_LISTS)
    assert sorted(lists_in(copy)) == sorted(lists_in(database))


def test_the_log_of_the_second_job_says_nothing_about_how_good_a_list_is(rich, tmp_path):
    copy = copy_of(rich["database"], tmp_path / "copy")
    lines = run_a_job(list_products, copy, run_again=True)
    shapes = [re.sub(A_NUMBER, "N", line) for line in lines]
    # Each line is there once, in this order: the lists are fixed before anything is written.
    assert len(shapes) == len(LINES_OF_THE_LISTS)
    for shape, allowed in zip(shapes, LINES_OF_THE_LISTS, strict=True):
        assert re.fullmatch(allowed, shape), shape
    # The job knows two numbers that say something about the lists: how many candidates of
    # the weeks to learn from were bought, and how many it learned from, which is the first
    # number plus a tenth of the rest. Neither is in the log.
    facts = rich["expected"].second.facts()
    numbers = {
        int(number.replace(",", "")) for line in lines for number in re.findall(A_NUMBER, line)
    }
    assert facts["training_candidates"] in numbers and facts["lists"] in numbers
    assert facts["training_customer_weeks"] in numbers
    assert facts["training_candidates_bought"] not in numbers
    assert facts["candidates_learned_from"] not in numbers
    # And it could not say how many products of a list are bought: nobody will ever know.
    for word in ("hit", "found", "share", "better", "worse", "ahead", "%"):
        assert not [line for line in lines if word in line.lower()], word


def test_the_second_job_from_the_command_line(rich, tmp_path, monkeypatch, capsys):
    copy = copy_of(rich["database"], tmp_path / "copy")
    monkeypatch.setenv("RETAIL_TEST_BENCH", str(copy))
    assert list_products.main(["--target", "test_bench"]) == 0
    assert capsys.readouterr().out == THE_LISTS_ARE_KEPT + "\n"
    assert list_products.main(["--target", "test_bench", "--run-again"]) == 0
    assert "The lists are fixed now." in capsys.readouterr().out

    # Without a products table worth the name the job stops and says why.
    with duckdb.connect(str(copy)) as connection:
        connection.execute("delete from marts.dim_articles")
    assert list_products.main(["--target", "test_bench"]) == 1
    said = capsys.readouterr().out.splitlines()
    assert said[-1] == "Stopped: The products table is empty."
    # It says what it is about to do, and then that it stopped. Nothing else.
    assert len(said) == 2
    assert said[0].startswith("The products of the final list: the model learns from")


# ----------------------------------------------------------------------------------------
# 5. The stored list, the four views and the six tables of totals
# ----------------------------------------------------------------------------------------

THE_STORED_AND_THE_VIEWS = (
    "fct_final_best_sellers",
    "fct_final_list",
    "features_final_week",
    "final_list",
    "final_list_products",
    *LOOK_UP_VIEWS,
)


def test_everything_builds_and_every_check_passes(rich, limits):
    for world in (rich, limits):
        statuses = world["statuses"]
        assert {
            name for name, status in statuses.items() if status not in ("success", "pass")
        } == set()
        for name in (*THE_STORED_AND_THE_VIEWS, *THE_SIX_TABLES):
            assert statuses[name] == "success", name
    assert len(FINAL_LIST.tables) == 6
    for check in THE_THIRTEEN_CHECKS:
        assert rich["statuses"][check] == "pass", check
        # The second world has no comparison of models, so one check did not run there.
        if check != NEEDS_THE_COMPARISON:
            assert limits["statuses"][check] == "pass", check
    assert NEEDS_THE_COMPARISON not in limits["statuses"]
    assert {path.stem for path in (DBT_PROJECT / "tests").glob("*final*.sql")} == set(
        THE_THIRTEEN_CHECKS
    )


def test_the_thirteen_checks_pass_on_the_shared_world(shared):
    for check in THE_THIRTEEN_CHECKS:
        assert shared["statuses"][check] == "pass", check
    for name in (*THE_STORED_AND_THE_VIEWS, *THE_SIX_TABLES):
        assert shared["statuses"][name] == "success", name


@on_every_world
def test_the_best_sellers_of_the_week_equal_the_second_calculation(world):
    """The twelve products that sold the most pieces in the seven days before the week."""
    sold = Counter(p.article for p in world["purchases"] if 1 <= (FINAL - p.day).days <= 7)
    best = world["expected"].second.best_sellers[FINAL]
    assert 0 < len(best) <= LIST_PLACES
    assert rows_of(
        world["database"],
        "select week_start, place, article_id, pieces_in_the_week_before "
        "from marts.fct_final_best_sellers order by place",
    ) == [(FINAL, place, article, sold[article]) for place, article in enumerate(best, start=1)]


@on_every_world
def test_the_stored_list_equals_the_second_calculation(world):
    expected = world["expected"]
    found = stored(world["database"], "marts.fct_final_list")
    assert_same(found, [expected.stored[customer] for customer in expected.on_the_list])
    # Everybody on the list stands at a place of their own, from 1 on without a gap.
    assert sorted(row["place_by_the_model"] for row in found) == list(range(1, len(found) + 1))
    # The top tenth is as large as the top tenth of steps 2.2 and 2.3, and it holds the
    # first places.
    top = plan_of_the_comparison.customers_in_top_tenth(len(found))
    assert {row["place_by_the_model"] for row in found if row["in_top_tenth"]} == set(
        range(1, top + 1)
    )
    for row in found:
        assert 0 <= row["part_1"] <= 100 and 0 <= row["part_2"] <= 100
        assert len(row["sources"]) == row["products_on_the_list"] <= LIST_PLACES
        assert 0 <= row["reduced_pieces_last_52"] <= row["pieces_last_52"]
        assert 1 <= row["different_products_last_52"] <= row["pieces_last_52"]
        assert 1 <= row["weeks_with_purchase_last_52"] <= ON_THE_LIST_WEEKS


@on_every_world
def test_the_four_views_equal_the_second_calculation(world):
    database, expected = world["database"], world["expected"]
    assert_same(stored(database, "marts.final_list"), list(expected.as_read.values()))
    assert_same(
        stored(database, "marts.final_list_products", "customer_key, place"),
        expected.products_by_name(),
    )
    looked_up = expected.look_up_customers()
    assert_same(stored(database, "marts.look_up_customers"), looked_up)
    assert_same(
        stored(database, "marts.look_up_products", "article_id"), expected.look_up_products()
    )
    # The look-up holds a part of the list, and never somebody who is not on it.
    assert 0 < len(looked_up) < len(expected.on_the_list)
    assert {row["customer_key"] for row in looked_up} < set(expected.on_the_list)


@on_every_world
@pytest.mark.parametrize("table", FINAL_LIST.tables, ids=lambda table: table.name)
def test_a_result_table_equals_the_second_calculation(world, table):
    with duckdb.connect(str(world["database"]), read_only=True) as bench:
        found = built_table(bench, table.name, ", ".join(table.keys))
    assert_same(found, world["expected"].table(table.name, smallest_group_of(world)))


def test_the_result_tables_have_the_rows_their_files_promise(rich):
    expected = rich["expected"]
    rows = {name: expected.table(name, 1) for name in THE_SIX_TABLES}
    assert [len(rows[name]) for name in THE_SIX_TABLES] == [
        1,
        len(GROUPS),
        len(NOTES),
        len(KNOWLEDGE),
        len(SOURCES) * LIST_PLACES,
        1,
    ]
    customers = len(expected.on_the_list)
    (totals,) = rows["final_list_totals"]
    assert totals["customers"] == customers
    # Every customer is in one group, has one note and one level of "how much we know".
    for name in ("final_list_by_group", "final_list_by_note", "final_list_by_knowledge"):
        assert sum(row["customers"] for row in rows[name]) == customers, name
    for name in ("final_list_by_group", "final_list_by_knowledge"):
        assert (
            sum(row["customers_with_a_yes"] for row in rows[name])
            == (totals["customers_with_a_yes"])
        ), name
    # The first note goes with a yes, and no other note does.
    assert rows["final_list_by_note"][0]["customers"] == totals["customers_with_a_yes"]
    # At every place of the lists, the three sources together are all lists that are that
    # long.
    for place in range(1, LIST_PLACES + 1):
        at_the_place = [row for row in rows["final_list_by_source"] if row["place"] == place]
        assert sum(row["customers_with_the_source"] for row in at_the_place) == sum(
            1 for chosen in expected.lists.values() if len(chosen) >= place
        )
    # Who bought nothing in the 52 weeks before the week is not on the list, so two groups
    # are empty by the rules: Gone and "No purchase yet".
    by_group = rows["final_list_by_group"]
    assert [row["customers"] for row in by_group[-2:]] == [0, 0]
    assert [row["customer_group"] for row in by_group[-2:]] == list(GROUPS[-2:])
    assert all(row["customers"] > 0 for row in by_group[:-2])
    (models,) = rows["final_list_models"]
    assert models["scored_customers"] == models["customers_with_a_list"] == customers


def test_the_first_world_stands_on_both_sides_of_every_limit_of_the_list(rich):
    expected = rich["expected"]
    rows = list(expected.as_read.values())
    assert {row["note_order"] for row in rows} == {1, 2, 3, 4}
    assert {row["is_yes"] for row in rows} == {True, False}
    assert {row["chance_of_buying"] for row in rows} == set(CHANCES)
    assert {row["in_top_tenth"] for row in rows} == {True, False}
    assert {is_looked_up(row) for row in rows} == {True, False}
    # "How much we know": customers with a piece less and with exactly as many pieces as
    # each of the two limits.
    pieces = {row["pieces_last_52"] for row in rows}
    assert {
        KNOWN_MEDIUM_FROM_PIECES - 1,
        KNOWN_MEDIUM_FROM_PIECES,
        KNOWN_HIGH_FROM_PIECES - 1,
        KNOWN_HIGH_FROM_PIECES,
    } <= pieces
    assert {row["knowledge_order"] for row in rows} == {1, 2, 3}
    # Customers with the same score of the model share a part 1, and they stand next to
    # each other in the order of their customer numbers.
    level = [
        group
        for group in by(rows, lambda row: expected.scores[row["customer_key"]]).values()
        if len(group) > 1
    ]
    assert level
    for group in level:
        assert len({row["part_1"] for row in group}) == 1
        in_order = sorted(group, key=lambda row: row["customer_key"])
        places = [row["place_by_the_model"] for row in in_order]
        assert places == list(range(places[0], places[0] + len(group)))
    # A customer with a score of 49 has a no and one with 50 a yes, wherever both exist.
    for row in rows:
        assert row["is_yes"] == (row["discount_score"] >= YES_FROM_SCORE)
        assert row["discount_score"] == row["part_1"] * row["part_2"] // 100


# With ten, the smallest group of the real tables, three of the tables have counts on both
# sides of the rule in the first world. So the tables are also built with a smallest group
# of a thousand, which no count of this world reaches: then every count but a zero is left
# empty.
NO_COUNT_IS_THAT_LARGE = 1_000
BOTH_SIDES_WITH_TEN = ("final_list_by_group", "final_list_by_note", "final_list_by_source")


@pytest.mark.parametrize("smallest_group", [SMALLEST_GROUP, NO_COUNT_IS_THAT_LARGE])
def test_the_six_tables_equal_the_second_calculation_with_small_groups_left_empty(
    rich, tmp_path, smallest_group
):
    """Build the result tables once more, with the rule on small groups switched on."""
    copy = copy_of(rich["database"], tmp_path / "rule")
    statuses = run_dbt("build", copy, tmp_path, smallest_group, select=" ".join(THE_SIX_TABLES))
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for name in THE_SIX_TABLES:
        assert statuses[name] == "success"
    # The check that compares the six tables with the list ran with the same smallest group.
    assert statuses["final_list_tables_add_up"] == "pass"

    expected = rich["expected"]
    with duckdb.connect(str(copy), read_only=True) as connection:
        for table in FINAL_LIST.tables:
            assert_same(
                built_table(connection, table.name, ", ".join(table.keys)),
                expected.table(table.name, smallest_group),
            )
            answer = connection.execute(f"select * from reporting.{table.name}")
            columns = [column[0] for column in answer.description]
            rows = answer.fetchall()
            if table.name in WITHOUT_THE_RULE and smallest_group == NO_COUNT_IS_THAT_LARGE:
                # This table applies no rule: on the real data its counts are in the
                # hundreds of thousands. The rules for a public log stand behind it all the
                # same, and they would not let a count below the smallest group through.
                with pytest.raises(AnswersError, match="counts fewer than 1000 customers"):
                    check_table(table, columns, rows, smallest_group)
            else:
                # The rules for a public log find no count of 1 to 9 customers in the table.
                check_table(table, columns, rows, smallest_group)

    for table in FINAL_LIST.tables:
        rows = expected.table(table.name, smallest_group)
        plain = expected.table(table.name, 1)
        if table.name in WITHOUT_THE_RULE:
            assert rows == plain
            continue
        counts = [
            (row[column], without[column])
            for row, without in zip(rows, plain, strict=True)
            for column in row
            if "customers" in column and isinstance(without[column], int)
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
        elif table.name in BOTH_SIDES_WITH_TEN:
            # Both sides of the rule: a count that is left empty, and a count that is shown.
            assert left_empty and is_shown, table.name
        else:
            assert is_shown and not left_empty, table.name

    if smallest_group == NO_COUNT_IS_THAT_LARGE:
        # What rests on a count that is left empty is left empty too: of the row of totals
        # only the week is left.
        (totals,) = expected.table("final_list_totals", smallest_group)
        assert {name for name, value in totals.items() if value is not None} == {"week_start"}
        # A source at a place says nothing when the number of lists is left empty.
        for row in expected.table("final_list_by_source", smallest_group):
            assert {name for name, value in row.items() if value is not None} == {
                "source_order",
                "source_name",
                "place",
            }
        # A group that nobody is in is shown as empty, and has no share with a yes.
        gone = expected.table("final_list_by_group", smallest_group)[-2]
        assert (gone["customers"], gone["customers_with_a_yes"]) == (0, 0)
        assert (gone["share_of_customers"], gone["share_with_a_yes"]) == (0.0, None)
    else:
        # With ten, a group can be shown while its customers with a yes are left empty.
        by_group = expected.table("final_list_by_group", smallest_group)
        assert any(
            row["customers"] is not None and row["customers_with_a_yes"] is None for row in by_group
        )
        assert any(row["customers"] is None for row in by_group)
        # A yes count of nobody is shown.
        assert any(row["customers_with_a_yes"] == 0 and row["customers"] for row in by_group)


# ----------------------------------------------------------------------------------------
# 7. The customers at the limits of the discount score
# ----------------------------------------------------------------------------------------


def test_every_customer_at_a_limit_of_the_score_gets_what_is_written_next_to_them(limits):
    """The rules of step 3.3 give the same parts, score, answer and note for this week.

    tests/test_discount_score.py wrote them next to each made-up customer, for the first
    live week. Here the customers bought the same things as many days before the week of the
    final list, and a made-up model puts them in the same order.
    """
    expected = limits["expected"]
    read = {row["customer_key"]: row for row in stored(limits["database"], "marts.final_list")}
    assert sorted(read) == [NUMBER[case.what] for case in CASES] == expected.on_the_list
    # Who bought more than 52 weeks before the week, or never, is not on the list.
    assert BOUGHT_LONG_AGO_ONLY not in read
    assert BOUGHT_ON_THE_DAY_BEFORE_THE_52_WEEKS not in read
    assert len(limits["numbers"]) == CUSTOMERS_OF_STEP_3_3 == len(read) + 5
    for case in CASES:
        row = read[NUMBER[case.what]]
        found = (
            row["part_1"],
            row["pieces_last_52"],
            row["reduced_pieces_last_52"],
            row["part_2"],
            row["discount_score"],
            row["note_order"],
            row["is_yes"],
        )
        assert found == (
            case.part_1,
            case.pieces,
            case.reduced,
            case.part_2,
            case.score,
            case.note,
            case.is_yes,
        ), case.what
        assert row["discount_answer"] == (ANSWER_YES if case.is_yes else ANSWER_NO), case.what
        assert row["note"] == NOTES[case.note - 1], case.what
        assert row["chance_of_buying"] == (
            CHANCE_HIGH if case.part_1 < PART_IS_HIGH_FROM else CHANCE_LOW
        ), case.what
    assert {case.note for case in CASES} == {1, 2, 3, 4}
    # Exactly half of all pieces of the customers of the list were reduced, as in step 3.3.
    assert sum(row["pieces_last_52"] for row in read.values()) == PIECES_OF_ALL
    assert sum(row["reduced_pieces_last_52"] for row in read.values()) == REDUCED_PIECES_OF_ALL

    # The order of the made-up model: so many customers stand above each one. Two customers
    # with the same score stand in the order of their customer numbers.
    above = {NUMBER[case.what]: case.above for case in CASES}
    line = sorted(read, key=lambda customer: read[customer]["place_by_the_model"])
    assert line == sorted(read, key=lambda customer: (above[customer], customer))
    assert len(set(above.values())) < len(above)
    # 21 customers in 100 equal parts: each of the first 21 parts holds one customer, so
    # the top tenth is the first ten places.
    assert plan_of_the_comparison.customers_in_top_tenth(len(read)) == 10
    assert [customer for customer in line if read[customer]["in_top_tenth"]] == line[:10]
    # "How much we know" on each side of its two limits.
    levels = {row["pieces_last_52"]: row["how_much_we_know"] for row in read.values()}
    for pieces, level in levels.items():
        assert level == (
            KNOWLEDGE[0]
            if pieces >= KNOWN_HIGH_FROM_PIECES
            else KNOWLEDGE[1]
            if pieces >= KNOWN_MEDIUM_FROM_PIECES
            else KNOWLEDGE[2]
        )
    assert set(levels.values()) == set(KNOWLEDGE)
    # This world sells three products, so no list is full, and the list says so.
    assert {row["products_on_the_list"] for row in read.values()} <= {1, 2, 3}
    assert all(len(row["sources"]) == row["products_on_the_list"] for row in read.values())


# ----------------------------------------------------------------------------------------
# 8. The first day of the week is a cut-off date
# ----------------------------------------------------------------------------------------

# A price that no piece of the made-up worlds comes near.
A_VERY_HIGH_PRICE = 100.0
ONE_CHECK_COUNTS_AGAIN = "final_list_counts_only_earlier_purchases"


def with_purchases_from_the_week_on(database: Path, folder: Path) -> Path:
    """A copy of a test bench in which the data goes on into the week of the list.

    The real data ends the day before that week, so the list cannot use a purchase of its
    own week: there is none. Here some are added, straight into the two tables of
    purchases, as if the data went on. A list that looked at its own week would then come
    out differently.

    On the first day of the week, every piece of the most sold product is bought once more
    by the same customer, at a price far above every other. That would count the week as a
    week with a purchase, add pieces, and lift the regular price of the product. On the
    second day, every customer who is not on the list buys a product that was never sold
    before. That would put them on the list, and the product among the best-sellers.
    """
    copy = copy_of(database, folder)
    with duckdb.connect(str(copy)) as bench:
        assert bench.execute("select max(purchase_date) from marts.fct_purchases").fetchone() == (
            LAST_DAY,
        )
        ((most_sold,),) = bench.execute(
            "select article_id from marts.fct_purchases "
            "group by 1 order by count(*) desc, 1 limit 1"
        ).fetchall()
        assert most_sold != NEVER_SOLD
        bench.execute(
            "insert into marts.fct_purchases "
            "(purchase_date, week_start, customer_key, article_id, price, sales_channel_id) "
            "select ?, ?, customer_key, article_id, ?, sales_channel_id "
            "from marts.fct_purchases where article_id = ?",
            [FINAL, FINAL, A_VERY_HIGH_PRICE, most_sold],
        )
        bench.execute(
            "insert into marts.fct_purchases "
            "(purchase_date, week_start, customer_key, article_id, price, sales_channel_id) "
            "select ?, ?, customer_key, ?, ?, 2 from marts.dim_customers "
            "where customer_key not in (select customer_key from marts.fct_final_list)",
            [FINAL + timedelta(days=1), FINAL, NEVER_SOLD, A_VERY_HIGH_PRICE],
        )
        bench.execute(
            "insert into marts.fct_customer_week "
            "(customer_key, week_start, pieces, shopping_days, different_articles, spend, "
            "pieces_channel_1, pieces_channel_2, last_purchase_date, spend_in_billionths) "
            "select customer_key, week_start, count(*), count(distinct purchase_date), "
            "count(distinct article_id), sum(price), "
            "sum(case when sales_channel_id = 1 then 1 else 0 end), "
            "sum(case when sales_channel_id = 2 then 1 else 0 end), max(purchase_date), "
            "cast(round(sum(price) * 1000000000) as hugeint) "
            "from marts.fct_purchases where week_start >= ? group by 1, 2",
            [FINAL],
        )
    return copy


@pytest.fixture(scope="module")
def later(rich, tmp_path_factory) -> Path:
    """The first world with purchases from the first day of the week of the list on."""
    return with_purchases_from_the_week_on(
        rich["database"], tmp_path_factory.mktemp("later") / "copy"
    )


# Everything that dbt builds for the list, and in which order a test reads its rows.
EVERYTHING_OF_THE_LIST = {
    "marts.fct_final_best_sellers": "place",
    "marts.fct_final_list": "customer_key",
    "marts.features_final_week": "customer_key",
    "marts.final_list": "customer_key",
    "marts.final_list_products": "customer_key, place",
    "marts.look_up_customers": "customer_key",
    "marts.look_up_products": "article_id",
    **{f"reporting.{name}": "all" for name in THE_SIX_TABLES},
}
THE_TABLES_ONCE_MORE = ("fct_final_best_sellers", "fct_final_list", *THE_SIX_TABLES)


def everything_of(database: Path) -> dict[str, list[dict]]:
    return {
        relation: stored(database, relation, order)
        for relation, order in EVERYTHING_OF_THE_LIST.items()
    }


def test_nothing_changes_when_the_data_goes_on_into_the_week_of_the_list(rich, later, tmp_path):
    """Add purchases from the first day of the week on, and make the whole list again.

    Every score, every list of products and every row of every table has to stay as it was.
    If anything had used a purchase from the first day of the week or later, it would now
    be another one.
    """
    database = rich["database"]
    changed = copy_of(later, tmp_path / "changed")
    with duckdb.connect(str(changed), read_only=True) as bench:
        pieces, buyers, products = bench.execute(
            "select count(*), count(distinct customer_key), count(distinct article_id) "
            "from marts.fct_purchases where purchase_date >= ?",
            [FINAL],
        ).fetchone()
        assert pieces > 1_000 and buyers > 200 and products == 2
        assert bench.execute(
            "select count(*) from marts.fct_customer_week where week_start >= ?", [FINAL]
        ).fetchone() == (buyers,)
    # Customers of the list bought in the week, and so did customers who are not on it.
    on_the_list = set(rich["expected"].on_the_list)
    bought_in_the_week = {
        customer
        for (customer,) in rows_of(
            changed,
            "select distinct customer_key from marts.fct_purchases "
            f"where purchase_date >= '{FINAL}'",
        )
    }
    assert len(bought_in_the_week & on_the_list) > 50
    assert len(bought_in_the_week - on_the_list) > 100

    # The first job reads the features of the weeks before and of the week of the list, and
    # the answers of the weeks before. None of that has changed, so it does not even run.
    assert run_a_job(order_customers, changed) == [THE_ORDER_IS_KEPT]
    assert len(run_a_job(order_customers, changed, run_again=True)) == len(LINES_OF_THE_ORDER)
    assert scores_in(changed) == scores_in(database)

    # The second job asks for the purchases before the week. It sees that somebody bought
    # in the week of the lists now, runs, and makes the same lists from the same purchases.
    first = the_run_of(database, list_products)
    lines = run_a_job(list_products, changed, today=first["run_on"])
    assert len(lines) == len(LINES_OF_THE_LISTS)
    assert lists_in(changed) == lists_in(database)
    again = the_run_of(changed, list_products)
    assert again["inputs_fingerprint"] != first["inputs_fingerprint"]
    assert {**again, "inputs_fingerprint": first["inputs_fingerprint"]} == first

    # dbt builds the stored tables and the six tables again, and all thirteen checks run.
    # The day of the run of the first job is put back, so that the table about the models
    # can be compared as a whole.
    with duckdb.connect(str(changed)) as connection:
        connection.execute(
            f"update ml.{order_customers.RUN} set run_on = ?",
            [the_run_of(database, order_customers)["run_on"]],
        )
    statuses = run_dbt(
        "build",
        changed,
        tmp_path,
        select=" ".join((*THE_TABLES_ONCE_MORE, *THE_THIRTEEN_CHECKS)),
    )
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for name in THE_TABLES_ONCE_MORE:
        assert statuses[name] == "success", name
    for check in THE_THIRTEEN_CHECKS:
        assert statuses[check] == "pass", check
    before, after = everything_of(database), everything_of(changed)
    for relation in EVERYTHING_OF_THE_LIST:
        assert after[relation] == before[relation], relation
        assert before[relation], relation


# How the SQL of the stored list is made to look at its own week: the line that keeps it
# from doing so, and the same line with "<=" in place of "<".
LOOKS_AHEAD = {
    "the week of the list counts as a week with a purchase": (
        "    on bought.week_start < weeks.week_start\n",
        "    on bought.week_start <= weeks.week_start\n",
    ),
    "the pieces of a customer include what they buy in the week": (
        "        -- Only purchases before the cut-off date ...\n"
        "        on purchases.week_start < weeks.week_start\n",
        "        -- Only purchases before the cut-off date ...\n"
        "        on purchases.week_start <= weeks.week_start\n",
    ),
    "the regular price of a product knows what is sold in the week": (
        "        on sold.sold_in_week < weeks.week_start\n",
        "        on sold.sold_in_week <= weeks.week_start\n",
    ),
}


@pytest.mark.parametrize("how", LOOKS_AHEAD)
def test_sql_that_looks_ahead_is_noticed(rich, later, tmp_path, how):
    """Change the SQL of the stored list so that it looks ahead, and every guard has to fail."""
    right, wrong = LOOKS_AHEAD[how]
    query = finished_query(rich["work"], "fct_final_list")
    assert query.count(right) == 1
    everything = "select * from marts.fct_final_list order by customer_key"
    honest = rows_of(rich["database"], everything)
    # The query as it is gives the same table on the copy with the later purchases.
    assert rows_of(later, f"select * from ({query}) order by customer_key") == honest

    # The query names the database by the name of its file, so the copy keeps that name.
    faulty = copy_of(later, tmp_path / "faulty")
    with duckdb.connect(str(faulty)) as connection:
        connection.execute(
            "create or replace table marts.fct_final_list as " + query.replace(right, wrong)
        )
    found = rows_of(faulty, everything)
    assert found != honest

    # The second calculation in Python does not agree with the faulty table.
    expected = rich["expected"]
    as_rows = [tuple(expected.stored[customer].values()) for customer in expected.on_the_list]
    assert honest == as_rows
    assert found != as_rows

    # The check in dbt, which also runs on the real data at every build.
    statuses = run_dbt("test", faulty, tmp_path, select=ONE_CHECK_COUNTS_AGAIN)
    assert statuses[ONE_CHECK_COUNTS_AGAIN] == "fail"
    assert rich["statuses"][ONE_CHECK_COUNTS_AGAIN] == "pass"


def test_features_that_look_ahead_are_noticed(rich, later, tmp_path):
    """Make the features of the week of the list look at the week itself.

    The view is replaced by its own query with one sign changed. The second calculation
    does not agree, the first job stops or gives other scores, and the check in dbt fails.
    """
    right = "        on bought.week_start < weeks.week_start\n"
    wrong = "        on bought.week_start <= weeks.week_start\n"
    query = finished_query(rich["work"], "features_final_week")
    assert query.count(right) == 1
    looks_ahead = query.replace(right, wrong)
    expected = sorted(
        expected_features(rich["purchases"], [FINAL]), key=lambda row: row["customer_key"]
    )
    # On the copy with the later purchases the honest view still gives the honest features.
    assert_same(stored(later, "marts.features_final_week"), expected)

    faulty = copy_of(later, tmp_path / "faulty")
    with duckdb.connect(str(faulty)) as connection:
        connection.execute("create or replace view marts.features_final_week as " + looks_ahead)
    found = stored(faulty, "marts.features_final_week")
    # Customers who only bought in the week have features now, and the others have more
    # pieces than they bought before the week.
    assert len(found) > len(expected)
    by_customer = {row["customer_key"]: row for row in found}
    assert any(
        by_customer[row["customer_key"]]["pieces_last_52"] > row["pieces_last_52"]
        for row in expected
    )

    # The first job sees that what it reads has changed, and runs. It stops: a customer who
    # bought only in the week itself has no purchase in the 52 weeks before it, and the
    # program of step 2.2 does not take such a row. Nothing is written.
    honest_scores = scores_in(rich["database"])
    warehouse = TestBench(faulty)
    try:
        with pytest.raises(ValueError, match="has to hold 1 to 52 binary digits"):
            order_customers.run(warehouse, say=lambda line: None)
    finally:
        warehouse.close()
    assert scores_in(faulty) == honest_scores
    # The check in dbt fails: it counts the pieces of every customer again, day by day.
    statuses = run_dbt("test", faulty, tmp_path, select=ONE_CHECK_COUNTS_AGAIN)
    assert statuses[ONE_CHECK_COUNTS_AGAIN] == "fail"

    # A view that looks ahead for the customers of the list only gets past that guard of
    # the job. Then the job gives the same customers other scores, and the check fails too.
    with duckdb.connect(str(faulty)) as connection:
        connection.execute(
            f"create or replace view marts.features_final_week as select * from ({looks_ahead}) "
            "as looked_ahead where customer_key in (select customer_key from marts.fct_final_list)"
        )
    assert len(run_a_job(order_customers, faulty)) == len(LINES_OF_THE_ORDER)
    faulty_scores = scores_in(faulty)
    assert sorted(faulty_scores) == sorted(honest_scores)
    assert faulty_scores != honest_scores
    statuses = run_dbt("test", faulty, tmp_path, select=ONE_CHECK_COUNTS_AGAIN)
    assert statuses[ONE_CHECK_COUNTS_AGAIN] == "fail"


def test_a_job_that_looks_ahead_is_noticed(rich, later, tmp_path, monkeypatch):
    """Make the second job look a week ahead on purpose, and every guard has to notice."""
    faulty = copy_of(later, tmp_path / "faulty")

    # First guard: the query asks for the purchases before the week. Made to ask for one
    # week more, the job is handed purchases of the week of the list, and it stops.
    asked = rank_products.purchases_before

    def one_week_more(marts: str, day_not_read: date) -> str:
        return asked(marts, day_not_read + timedelta(weeks=1))

    monkeypatch.setattr(rank_products, "purchases_before", one_week_more)
    warehouse = TestBench(faulty)
    try:
        with pytest.raises(JobError, match="from a day that the job must not read"):
            list_products.run(warehouse, say=lambda line: None, run_again=True)
    finally:
        warehouse.close()
    monkeypatch.undo()
    assert lists_in(faulty) == rich["expected"].lists

    # Now that guard is taken away as well: the job may read a week more, and it gathers
    # the candidates of a week from what is known seven days later.
    gather = rank_products.gather_candidates

    def a_week_later(purchases, products, cut_off, buyers):
        return gather(purchases, products, cut_off + 7, buyers)

    monkeypatch.setattr(
        rank_products, "first_day_not_read", lambda weeks: FINAL + timedelta(weeks=1)
    )
    monkeypatch.setattr(rank_products, "gather_candidates", a_week_later)
    run_a_job(list_products, faulty, run_again=True)
    found = lists_in(faulty)

    # The second calculation in Python does not agree with the faulty lists. They hold the
    # product that was first sold in the week of the list.
    assert found != rich["expected"].lists
    assert any(NEVER_SOLD in chosen for chosen in found.values())
    assert not any(NEVER_SOLD in chosen for chosen in rich["expected"].lists.values())

    # The checks in dbt, which also run on the real data at every build. That product comes
    # from no source, and it was not on sale before the week.
    checks = "final_lists_come_from_their_sources final_lists_show_only_products_on_sale"
    statuses = run_dbt("test", faulty, tmp_path, select=checks)
    assert {check: statuses[check] for check in checks.split()} == dict.fromkeys(
        checks.split(), "fail"
    )
    for check in checks.split():
        assert rich["statuses"][check] == "pass"


# ----------------------------------------------------------------------------------------
# 9. What may be printed
# ----------------------------------------------------------------------------------------


@on_every_world
def test_the_six_tables_are_tables_of_totals(world):
    """No table of the step is about a single customer, and none names a product."""
    with duckdb.connect(str(world["database"]), read_only=True) as bench:
        for table in FINAL_LIST.tables:
            answer = bench.execute(f"select * from reporting.{table.name}")
            names = [column[0] for column in answer.description]
            rows = answer.fetchall()
            assert not table.shows_examples and not table.names_products
            assert not {"customer_key", "article_id", "product_name", "products"} & set(names)
            # No table has more rows than its file promises, whatever the list holds.
            assert len(rows) <= len(SOURCES) * LIST_PLACES
            assert len(rows) == len(world["expected"].table(table.name, 1))


def test_the_six_tables_may_be_printed_as_they_are(shared):
    """The rules for a public log find no count of 1 to 9 customers in the six tables."""
    with duckdb.connect(str(shared["database"]), read_only=True) as bench:
        for table in FINAL_LIST.tables:
            answer = bench.execute(f"select * from reporting.{table.name}")
            names = [column[0] for column in answer.description]
            check_table(table, names, answer.fetchall(), SMALLEST_GROUP)
    assert set(THE_SIX_TABLES) <= {table.name for table in RESULT_TABLES}
