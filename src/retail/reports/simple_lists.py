"""The two simple lists of step 4.1: their names, their settings, and the check on them.

Stage 4 asks what to show each customer: twelve products for a customer and a week. Before
anything clever is built, step 4.1 makes two lists that need no model at all:

    Best-sellers   the twelve products that sold the most pieces in the week before. The
                   same list for every customer.
    Buy again      the products the customer bought themselves in the 52 weeks before, the
                   most recent first. Where fewer than twelve are known, best-sellers fill
                   the places that are left.

They are the yardstick of the stage. A list that a later step builds with more effort has to
find more than the better of these two, or the effort was not worth it.

dbt makes the lists and counts what they found: dbt/models/marts/fct_best_sellers.sql and
dbt/models/intermediate/int_buy_again_lists.sql have the rules, fct_list_hits keeps the
products that stood on a list and were bought, and four small result tables hold the totals
(dbt/models/reporting, the tables whose names start with "simple_lists"). This file holds
what the pages and the tests need to know: the names of the lists in the order of a page,
the settings, each rule in plain words, and the check of the step.

The rules, the settings, the measure and the check were written down before any list was
tried on the real data: they were in this file, and in docs/decisions.md, before the tables
were built from the real data for the first time. That order matters. Somebody who sees the
numbers first can always pick the list, the weeks or the measure that looks best.
"""

from __future__ import annotations

from dataclasses import dataclass

# The settings of the lists. dbt/dbt_project.yml holds the same numbers under the same names
# in small letters, and a test makes sure that the two agree.
#
# A list has this many places: twelve products for a customer.
LIST_PLACES = 12
# The best-sellers are the products that sold the most pieces in the last so many weeks
# before the week of the list.
BEST_SELLER_WEEKS = 1
# "Buy again" shows a customer the products they bought in the last so many weeks before
# the week of the list.
BUY_AGAIN_WEEKS = 52
# The measure of the competition adds up fractions with 1 to 12 below the line. 27,720 is
# the smallest number that 1 to 12 all divide, so the SQL can count in whole numbers.
PRECISION_SCALE = 27_720

# The lists are tried on the weeks before the live weeks: the 40 weeks from 25 Sep 2019 to
# 30 Jun 2020. The 12 live weeks after them are left for step 4.3.
LIST_WEEKS = 40

# The names of the lists, in the order in which a page shows them. The place in this list,
# counted from 1, is the column list_order of the tables.
BEST_SELLERS = "Best-sellers"
BUY_AGAIN = "Buy again"
LISTS = (BEST_SELLERS, BUY_AGAIN)

# The rule of each list in plain words. "The week" is the week the list is made for, from
# Wednesday to Tuesday. Its first day is the cut-off date: a list uses purchases before it.
RULES = {
    BEST_SELLERS: (
        f"The {LIST_PLACES} products that sold the most pieces in the week before the week. "
        "Among products with equally many pieces, the lower product number comes first. "
        "Every customer gets the same list."
    ),
    BUY_AGAIN: (
        f"The products the customer bought in the {BUY_AGAIN_WEEKS} weeks before the week, "
        "the most recently bought first. Among products last bought on the same day, the "
        "one bought in more pieces comes first, then the lower product number. If the "
        f"customer bought more than {LIST_PLACES} different products, the list holds the "
        f"first {LIST_PLACES}. If fewer, the best-sellers of the week that are not on the "
        "list yet fill the places that are left, in their order."
    ),
}

# The check of the step: does knowing what a customer bought before help to pick products
# for them? It does if "Buy again" finds more buyers than the best-seller list. Two things
# have to hold, as in steps 2.2 and 2.3.
#
# One: over all weeks together, more buyers bought at least one product of their "Buy again"
# list than of the best-seller list.
# Two: the same is true in at least this many of the 40 single weeks. Steps 2.2 and 2.3
# asked for 10 weeks in 12. The same share of 40 weeks is 33.3, so it takes 34.
WEEKS_TO_BE_AHEAD = 34

BUY_AGAIN_FINDS_MORE = "Buy again finds more buyers than the best-sellers"
BUY_AGAIN_DOES_NOT_FIND_MORE = "Buy again does not find more buyers than the best-sellers"

Row = dict[str, object]
Tables = dict[str, list[Row]]


@dataclass(frozen=True)
class ListsCheck:
    """The check of step 4.1: what it looked at and whether it holds."""

    # How many weeks the lists were tried on.
    weeks: int
    # The buyers of all weeks who bought at least one product of their list, for each of the
    # two lists. A count is empty if the table does not show it.
    best_sellers_found: int | None
    buy_again_found: int | None
    # In how many of the weeks "Buy again" had more buyers with a hit than the best-sellers.
    weeks_buy_again_ahead: int
    # The list that a later list has to beat, as the table names it.
    list_to_beat: str

    @property
    def more_over_all_weeks(self) -> bool:
        """Part one: more buyers with a hit over all weeks together."""
        if self.best_sellers_found is None or self.buy_again_found is None:
            return False
        return self.buy_again_found > self.best_sellers_found

    @property
    def ahead_in_enough_weeks(self) -> bool:
        """Part two: ahead in enough of the single weeks."""
        return self.weeks_buy_again_ahead >= WEEKS_TO_BE_AHEAD

    @property
    def holds(self) -> bool:
        return self.more_over_all_weeks and self.ahead_in_enough_weeks

    @property
    def verdict(self) -> str:
        return BUY_AGAIN_FINDS_MORE if self.holds else BUY_AGAIN_DOES_NOT_FIND_MORE


def list_rows(tables: Tables) -> dict[str, Row]:
    """The rows of the table simple_lists, by the name of the list."""
    return {str(row["list_name"]): row for row in tables["simple_lists"]}


def the_list_to_beat(best_sellers_found: int | None, buy_again_found: int | None) -> str | None:
    """The rule that names the list to beat, worked out from the two counts.

    It is the list with more buyers with a hit over all weeks together. If the two are
    level, it is the best-seller list, because it is the simpler one. Nothing if a count is
    not shown: then the rule cannot be worked out a second time.
    """
    if best_sellers_found is None or buy_again_found is None:
        return None
    return BUY_AGAIN if buy_again_found > best_sellers_found else BEST_SELLERS


def the_check(tables: Tables) -> ListsCheck:
    """Whether "Buy again" finds more buyers than the best-seller list."""
    rows = list_rows(tables)
    named = [name for name in LISTS if rows[name]["is_the_list_to_beat"]]
    if len(named) != 1:
        raise ValueError("Exactly one of the two lists is the list to beat.")
    return ListsCheck(
        weeks=int(rows[BUY_AGAIN]["weeks"]),
        best_sellers_found=rows[BEST_SELLERS]["customer_weeks_with_a_hit"],
        buy_again_found=rows[BUY_AGAIN]["customer_weeks_with_a_hit"],
        weeks_buy_again_ahead=int(rows[BUY_AGAIN]["weeks_ahead"]),
        list_to_beat=named[0],
    )
