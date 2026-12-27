"""The customer groups of step 2B.1: their names, their limits, and the check on them.

A marketing team cannot speak to more than a million customers one by one. It speaks to
groups: the customers who buy all the time, the ones who have just arrived, the ones who are
slipping away. Step 2B.1 sorts every customer of the customer file into one such group, by
rules that anyone can read, and then describes each group.

dbt does the sorting: dbt/models/marts/dim_customer_groups.sql has the rules, and four small
result tables hold the profile of the groups (dbt/models/reporting, the tables whose names
start with "customer_groups"). This file holds what the pages and the tests need to know
about the groups: their names in the order of a page, the four limits, each rule in plain
words, and the check that says whether the groups tell the customers apart.

The rules, the limits and the check were written down before any group was counted: they
were in this file, and in docs/decisions.md, before the tables were built from the real data
for the first time. That order matters. Somebody who sees the numbers first can always move a
limit until the groups look good.
"""

from __future__ import annotations

from dataclasses import dataclass

# The four limits of the rules. dbt/dbt_project.yml holds the same numbers under the same
# names in small letters, and a test makes sure that the two agree.
#
# "Frequent" from this many weeks with a purchase among the last 52: about once a month.
FREQUENT_FROM_WEEKS = 12
# "Regular" from this many weeks with a purchase: about once a quarter. Fewer is "Occasional".
REGULAR_FROM_WEEKS = 4
# "Slipping away": no purchase in the last so many weeks, which is half a year.
RECENT_WEEKS = 26
# "New" or "Back": every purchase of the last 52 weeks was in the last so many weeks, which
# is a quarter.
NEW_WITHIN_WEEKS = 13
# How far back the rules look from the day of the groups: a year of 52 weeks.
LOOKS_BACK_WEEKS = 52

# The names of the groups, in the order in which a page shows them: the customers who buy
# most often first, the ones who are gone or have not bought yet last. The place in this
# list, counted from 1, is the column group_order of the tables.
FREQUENT = "Frequent"
REGULAR = "Regular"
OCCASIONAL = "Occasional"
NEW = "New"
BACK = "Back"
SLIPPING_AWAY = "Slipping away"
GONE = "Gone"
NO_PURCHASE_YET = "No purchase yet"
GROUPS = (FREQUENT, REGULAR, OCCASIONAL, NEW, BACK, SLIPPING_AWAY, GONE, NO_PURCHASE_YET)

# The rule of each group in plain words. "The last 52 weeks" are the 52 weeks before the day
# of the groups. The first rule that fits gives the group, in the order of
# dim_customer_groups.sql: No purchase yet, Gone, Slipping away, New, Back, and then the
# three groups by how often a customer bought.
RULES = {
    FREQUENT: f"Bought in {FREQUENT_FROM_WEEKS} or more of the last {LOOKS_BACK_WEEKS} weeks.",
    REGULAR: (
        f"Bought in {REGULAR_FROM_WEEKS} to {FREQUENT_FROM_WEEKS - 1} of the last "
        f"{LOOKS_BACK_WEEKS} weeks."
    ),
    OCCASIONAL: f"Bought in 1 to {REGULAR_FROM_WEEKS - 1} of the last {LOOKS_BACK_WEEKS} weeks.",
    NEW: (
        f"Every purchase of the last {LOOKS_BACK_WEEKS} weeks was in the last "
        f"{NEW_WITHIN_WEEKS} weeks, and there is none before the {LOOKS_BACK_WEEKS} weeks."
    ),
    BACK: (
        f"Every purchase of the last {LOOKS_BACK_WEEKS} weeks was in the last "
        f"{NEW_WITHIN_WEEKS} weeks, and the customer had bought before the "
        f"{LOOKS_BACK_WEEKS} weeks."
    ),
    SLIPPING_AWAY: (
        f"Bought in the last {LOOKS_BACK_WEEKS} weeks, but not in the last {RECENT_WEEKS}."
    ),
    GONE: f"Bought before, but not in the last {LOOKS_BACK_WEEKS} weeks.",
    NO_PURCHASE_YET: "No purchase before the day of the groups.",
}

# The check of the step: do the groups tell the customers apart? They do if the share of
# customers who buy in the weeks after the day of the groups falls from group to group in
# this order. Each share has to be lower than the one before it. "New" and "Back" have no
# place that was set in advance, and nobody in "No purchase yet" had bought before.
ORDER_OF_THE_CHECK = (FREQUENT, REGULAR, OCCASIONAL, SLIPPING_AWAY, GONE)

THE_GROUPS_TELL_APART = "The groups tell the customers apart"
THE_GROUPS_DO_NOT_TELL_APART = "The groups do not tell the customers apart"

Row = dict[str, object]
Tables = dict[str, list[Row]]


@dataclass(frozen=True)
class OrderCheck:
    """The check of step 2B.1: what it looked at and whether it holds."""

    # The groups of the check in their order, each with the share of its customers who
    # bought afterwards. A share is empty if the table does not show it.
    shares: tuple[tuple[str, float | None], ...]
    # The first two neighbours that are not in order: the share of the second is not lower
    # than the share of the first, or one of the two is not known. Nothing if all are.
    first_break: tuple[str, str] | None

    @property
    def holds(self) -> bool:
        return self.first_break is None

    @property
    def verdict(self) -> str:
        return THE_GROUPS_TELL_APART if self.holds else THE_GROUPS_DO_NOT_TELL_APART


def group_rows(tables: Tables) -> dict[str, Row]:
    """The rows of the table customer_groups, by the name of the group."""
    return {str(row["customer_group"]): row for row in tables["customer_groups"]}


def the_check(tables: Tables) -> OrderCheck:
    """Whether the share who bought afterwards falls in the order that was set in advance."""
    rows = group_rows(tables)
    shares = tuple(
        (name, rows[name]["share_who_bought_afterwards"] if name in rows else None)
        for name in ORDER_OF_THE_CHECK
    )
    first_break = None
    for (before, share_before), (after, share_after) in zip(shares, shares[1:], strict=False):
        in_order = (
            share_before is not None and share_after is not None and share_after < share_before
        )
        if not in_order:
            first_break = (before, after)
            break
    return OrderCheck(shares, first_break)
