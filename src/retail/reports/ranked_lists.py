"""The ranked list of step 4.2: the names, the settings in plain words, and the check on it.

Step 4.1 made two lists of twelve products by one rule each, and named the better one as
the list to beat. Step 4.2 builds a third list with more effort, "the ranked list":

    1  Sources    gather products that might fit the customer, from three places: what the
                  customer bought before, what other customers bought together with that,
                  and the best-sellers of the week
    2  Hydrator   add to each of them what is known about it before the week
    3  Filter     drop every product that sold nothing in the last four weeks
    4  Scorer     a model gives each product that is left a chance of being bought
    5  Selector   the twelve with the highest chance are the list
    6  Side       the lists are written to the warehouse
       effects

A job of its own makes the lists (src/retail/recommend, where plan.py holds every number).
dbt compares them with what the customers bought and counts the hits, next to the two
simple lists and on the same buyers: seven small result tables hold the totals
(dbt/models/reporting, the tables whose names start with "ranked_lists"). This file holds
what the pages and the tests need to know: the names of the lists and of the sources in
the order of a page, each rule in plain words, and the check of the step.

The rules, the settings, the measure and the check were written down before any ranked
list was made from the real data: they were in this file, in plan.py and in
docs/decisions.md before the job ran on the real data for the first time. That order
matters. Somebody who sees the numbers first can always pick the sources, the model, the
weeks or the measure that looks best.
"""

from __future__ import annotations

from dataclasses import dataclass

from retail.recommend.plan import (
    LEARNING_RATE,
    LEAVES,
    LIST_PLACES,
    ON_SALE_WEEKS,
    ONE_IN,
    OWN_PRODUCTS_AT_MOST,
    OWN_WEEKS,
    PARTNERS_OF_A_PRODUCT,
    TOGETHER_AT_LEAST,
    TOGETHER_PRODUCTS_AT_MOST,
    TOGETHER_WEEKS,
    TREES,
    WEEKS_TO_WIN,
)
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN

# The lists are made for the 12 judging weeks of stage 2, 8 Apr to 30 Jun 2020, and the
# model learns from the 28 weeks before them. No list is made for a live week in this step.
LIST_WEEKS = 12
WEEKS_TO_LEARN_FROM = 28

# The names of the three lists, in the order in which a page shows them. The place in this
# list, counted from 1, is the column list_order of the tables.
RANKED_LIST = "Ranked list"
LISTS = (BEST_SELLERS, BUY_AGAIN, RANKED_LIST)

# Where a product of a ranked list comes from, as the purchases before the week say it. The
# place in this list, counted from 1, is the column source_order of the tables.
BOUGHT_BEFORE = "Bought before"
BOUGHT_TOGETHER = "Bought together"
FROM_THE_BEST_SELLERS = "Best-sellers"
SOURCES = (BOUGHT_BEFORE, BOUGHT_TOGETHER, FROM_THE_BEST_SELLERS)

# Each stage of the ranked list in plain words. "The week" is the week the list is made
# for, from Wednesday to Tuesday. Its first day is the cut-off date: a list uses purchases
# before it.
RULES = {
    "Sources": (
        "Three places bring products for a customer. Bought before: the customer's own "
        f"different products of the {OWN_WEEKS} weeks before the week, in the order of "
        f'"Buy again", at most the first {OWN_PRODUCTS_AT_MOST}. Bought together: products '
        "that customers bought on the same day as one of those own products. Two different "
        "products are a pair on a shopping day, a customer and a day, that held both. The "
        f"pairs are counted on the shopping days of all customers in the {TOGETHER_WEEKS} "
        f"weeks before the week. A pair counts if it was seen on at least "
        f"{TOGETHER_AT_LEAST} shopping days, and each product keeps its "
        f"{PARTNERS_OF_A_PRODUCT} strongest partners. A partner counts for a customer with "
        "the shopping days of every own product it was bought together with, added up, and "
        f"the {TOGETHER_PRODUCTS_AT_MOST} strongest go on. Best-sellers: the "
        f"{LIST_PLACES} best-sellers of the week, for every customer. Wherever products are "
        "level, the lower product number comes first."
    ),
    "Hydrator": (
        "Each candidate, a customer and a product, gets a row of whole numbers, all worked "
        "out from purchases before the week: how the customer bought this product, how it "
        "was bought together with the customer's products, how the product sells, how much "
        "the customer buys, and how the customer bought other products of the same kind."
    ),
    "Filter": (
        f"A product that sold no piece in the {ON_SALE_WEEKS} weeks before the week is "
        "dropped: as far as the data shows, it is no longer on sale."
    ),
    "Scorer": (
        "A model gives each candidate the chance that the customer buys the product in the "
        f"week. It is LightGBM, {TREES} boosted trees with {LEAVES} leaves each and a "
        f"learning rate of {LEARNING_RATE}, with settings that were fixed in advance and "
        "not tried out against each other. It learned from the candidates of the buyers of "
        "the weeks before the weeks of the lists: every candidate that was bought, and one "
        f"in {ONE_IN} of the others."
    ),
    "Selector": (
        f"The {LIST_PLACES} candidates with the highest chance are the list, the highest "
        "first. Among candidates that are level, the lower product number comes first. A "
        f"list is shorter than {LIST_PLACES} only where a customer has fewer candidates."
    ),
    "Side effects": (
        "The job writes the lists, what the model leans on and one row about the run to "
        "the warehouse. It counts no hit: dbt compares the lists with the purchases "
        "afterwards."
    ),
}
STAGES = tuple(RULES)

# The check of the step: is the ranked list worth its effort? It is if it finds more buyers
# than the list to beat, the simple list that step 4.1 named. Two things have to hold, as
# in steps 2.2 and 2.3.
#
# One: over all judging weeks together, more buyers bought at least one product of their
# ranked list than of the list to beat.
# Two: the same is true in at least 10 of the 12 single weeks (WEEKS_TO_WIN in plan.py).
#
# The verdict names the list to beat in the words of a sentence.
IN_A_SENTENCE = {BEST_SELLERS: "the best-sellers", BUY_AGAIN: "Buy again"}

Row = dict[str, object]
Tables = dict[str, list[Row]]


def finds_more(list_to_beat: str) -> str:
    return f"The ranked list finds more buyers than {IN_A_SENTENCE[list_to_beat]}"


def does_not_find_more(list_to_beat: str) -> str:
    return f"The ranked list does not find more buyers than {IN_A_SENTENCE[list_to_beat]}"


@dataclass(frozen=True)
class RankedCheck:
    """The check of step 4.2: what it looked at and whether it holds."""

    # How many weeks the lists were tried on.
    weeks: int
    # The simple list that the ranked list has to beat, as step 4.1 named it.
    list_to_beat: str
    # The buyers of all weeks who bought at least one product of their list, for the list
    # to beat and for the ranked list. A count is empty if the table does not show it.
    to_beat_found: int | None
    ranked_found: int | None
    # In how many of the weeks the ranked list had more buyers with a hit than the list to
    # beat.
    weeks_ranked_ahead: int

    @property
    def more_over_all_weeks(self) -> bool:
        """Part one: more buyers with a hit over all weeks together."""
        if self.to_beat_found is None or self.ranked_found is None:
            return False
        return self.ranked_found > self.to_beat_found

    @property
    def ahead_in_enough_weeks(self) -> bool:
        """Part two: ahead in enough of the single weeks."""
        return self.weeks_ranked_ahead >= WEEKS_TO_WIN

    @property
    def holds(self) -> bool:
        return self.more_over_all_weeks and self.ahead_in_enough_weeks

    @property
    def verdict(self) -> str:
        if self.holds:
            return finds_more(self.list_to_beat)
        return does_not_find_more(self.list_to_beat)


def list_rows(tables: Tables) -> dict[str, Row]:
    """The rows of the table ranked_lists, by the name of the list."""
    return {str(row["list_name"]): row for row in tables["ranked_lists"]}


def the_check(tables: Tables) -> RankedCheck:
    """Whether the ranked list finds more buyers than the list to beat."""
    rows = list_rows(tables)
    if set(rows) != set(LISTS):
        raise ValueError("The table does not have exactly the three lists.")
    named = [name for name in LISTS if rows[name]["is_the_list_to_beat"]]
    if len(named) != 1 or named[0] == RANKED_LIST:
        raise ValueError("Exactly one of the two simple lists is the list to beat.")
    ahead = rows[RANKED_LIST]["weeks_ahead_of_the_list_to_beat"]
    if ahead is None:
        raise ValueError("The table does not say in how many weeks the ranked list was ahead.")
    return RankedCheck(
        weeks=int(rows[RANKED_LIST]["weeks"]),
        list_to_beat=named[0],
        to_beat_found=rows[named[0]]["customer_weeks_with_a_hit"],
        ranked_found=rows[RANKED_LIST]["customer_weeks_with_a_hit"],
        weeks_ranked_ahead=int(ahead),
    )
