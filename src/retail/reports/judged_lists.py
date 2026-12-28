"""The judgement of step 4.3: the names, the rules in plain words, and the check.

Step 4.1 made two simple lists of twelve products, the best-sellers and "Buy again", and
named the better one as the list to beat. Step 4.2 built a third list with more effort, the
ranked list, and took a first look at it on 12 weeks that the simple lists had been tried
on before. Step 4.3 is the judgement. All three lists are made for the customers who bought
in the 12 live weeks, 1 Jul to 22 Sep 2020, by the unchanged rules of the two steps before.
No list of products had been made for a live week or tried on one until this step.

A job of its own makes the ranked lists of the live weeks (src/retail/replay/live_lists.py,
with the program of the what-to-show job of step 4.2). dbt makes the two simple lists,
compares all three with what the customers bought and counts the hits: eight small result
tables hold the totals (dbt/models/reporting, the tables whose names start with
"judged_lists"). Two more tables show a few example customers under neutral labels, with
the products of their ranked list by name. This file holds what the page and the tests
need to know: the names in the order of a page, each rule in plain words, and the check.

The rules, the read-outs and the check were written down before any list was made for a
live week from the real data: they were in this file and in docs/decisions.md before the
job ran on the real data for the first time. That order matters. Somebody who sees the
numbers first can always pick the weeks, the measure or the examples that look best.
"""

from __future__ import annotations

from dataclasses import dataclass

from retail.reports.customer_groups import (
    FREQUENT,
    GONE,
    GROUPS,
    NEW,
    OCCASIONAL,
    REGULAR,
    SLIPPING_AWAY,
)
from retail.reports.ranked_lists import IN_A_SENTENCE, LISTS, RANKED_LIST, SOURCES
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN

__all__ = ["LISTS", "RANKED_LIST", "SOURCES"]

# The lists are judged on the 12 live weeks, 1 Jul to 22 Sep 2020.
LIVE_WEEKS = 12
# The ranked list holds up only if it is ahead of the list to beat in at least so many of
# the 12 single weeks. The same line as in steps 2.2, 2.3 and 4.2.
WEEKS_TO_WIN = 10

# The example customers: one from each of these groups of step 2B.1, in this order. The
# place in this list, counted from 1, is the column example_order of the two tables of the
# examples. dbt/dbt_project.yml names the same groups by their numbers, "example_groups".
EXAMPLE_GROUPS = (FREQUENT, REGULAR, OCCASIONAL, NEW, SLIPPING_AWAY, GONE)
# The neutral label of each example, in the same order. A label says nothing about the
# customer.
EXAMPLE_LABELS = tuple(f"Customer {letter}" for letter in "ABCDEF")
# The numbers of those groups, as dbt has them.
EXAMPLE_GROUP_ORDERS = tuple(GROUPS.index(group) + 1 for group in EXAMPLE_GROUPS)

# Each rule of the judgement in plain words. "The week" is the week a list is made for, from
# Wednesday to Tuesday. Its first day is the cut-off date: a list uses purchases before it.
RULES = {
    "The weeks": (
        f"The {LIVE_WEEKS} live weeks, 1 Jul to 22 Sep 2020: the last weeks of the data. "
        "No list of products was made for them or tried on them before this step. A list "
        "of a live week uses purchases before the first day of that week, also those of "
        "the live weeks before it: on the morning of that week they are the past."
    ),
    "The lists": (
        "The three lists of steps 4.1 and 4.2, by their unchanged rules: the best-sellers "
        'of the seven days before the week, "Buy again" from the customer\'s own products '
        "of the 52 weeks before the week, and the ranked list from its three sources, its "
        "filter and its model. A list is made for every customer who bought in the week, "
        "and for nobody else."
    ),
    "The list to beat": (
        'The simple list that step 4.1 named from its 40 weeks, "Buy again". It is not '
        "chosen anew on the live weeks."
    ),
    "The read-outs": (
        "Those of steps 4.1 and 4.2, for all three lists on the same buyers: the share of "
        "a week's buyers who bought at least one product of their list, which is the main "
        "one, the share of the bought products that stood on the list, and the measure of "
        "the Kaggle competition. They are counted over all weeks together, week by week, "
        "by how many own products stand on a buyer's list, by the place on the list, and, "
        "new in this step, by the customer group of step 2B.1."
    ),
    "The example customers": (
        "One customer from each of six groups of step 2B.1, picked among the buyers of the "
        "first live week by a fixed draw that looks at nothing they bought. Each is shown "
        "under a neutral label, with the twelve products of their ranked list by name. "
        "They are not picked for what their lists found."
    ),
}

# The check of the step: does the ranked list hold up on weeks that no list was tried on?
# Two things have to hold, as in steps 2.2, 2.3 and 4.2.
#
# One: over all live weeks together, more buyers bought at least one product of their
# ranked list than of the list to beat.
# Two: the same is true in at least 10 of the 12 single weeks.
HOLDS_UP = "The ranked list holds up on the live weeks"
DOES_NOT_HOLD_UP = "The ranked list does not hold up on the live weeks"

Row = dict[str, object]
Tables = dict[str, list[Row]]


@dataclass(frozen=True)
class JudgedCheck:
    """The check of step 4.3: what it looked at and whether it holds."""

    # How many weeks the lists were judged on.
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
        return HOLDS_UP if self.holds else DOES_NOT_HOLD_UP

    @property
    def to_beat_in_a_sentence(self) -> str:
        """The list to beat in the words of a sentence, such as "Buy again"."""
        return IN_A_SENTENCE[self.list_to_beat]


def list_rows(tables: Tables) -> dict[str, Row]:
    """The rows of the table judged_lists, by the name of the list."""
    return {str(row["list_name"]): row for row in tables["judged_lists"]}


def the_check(tables: Tables) -> JudgedCheck:
    """Whether the ranked list holds up on the live weeks."""
    rows = list_rows(tables)
    if set(rows) != set(LISTS):
        raise ValueError("The table does not have exactly the three lists.")
    named = [name for name in LISTS if rows[name]["is_the_list_to_beat"]]
    if len(named) != 1 or named[0] == RANKED_LIST:
        raise ValueError("Exactly one of the two simple lists is the list to beat.")
    ahead = rows[RANKED_LIST]["weeks_ahead_of_the_list_to_beat"]
    if ahead is None:
        raise ValueError("The table does not say in how many weeks the ranked list was ahead.")
    return JudgedCheck(
        weeks=int(rows[RANKED_LIST]["weeks"]),
        list_to_beat=named[0],
        to_beat_found=rows[named[0]]["customer_weeks_with_a_hit"],
        ranked_found=rows[RANKED_LIST]["customer_weeks_with_a_hit"],
        weeks_ranked_ahead=int(ahead),
    )


# A second question, which is no part of the check. Step 4.1 found that "Buy again" finds
# more buyers than the best-seller list on its 40 weeks. Is that so on the live weeks as
# well? The page says it plainly either way.
BUY_AGAIN_STILL_AHEAD = "Buy again finds more buyers than the best-sellers on the live weeks too"
BUY_AGAIN_NOT_AHEAD = "Buy again does not find more buyers than the best-sellers on the live weeks"


def the_simple_lists(tables: Tables) -> str | None:
    """What the two simple lists did on the live weeks, as one sentence.

    Nothing at all if one of the two counts is not shown.
    """
    rows = list_rows(tables)
    best = rows[BEST_SELLERS]["customer_weeks_with_a_hit"]
    again = rows[BUY_AGAIN]["customer_weeks_with_a_hit"]
    if best is None or again is None:
        return None
    return BUY_AGAIN_STILL_AHEAD if again > best else BUY_AGAIN_NOT_AHEAD
