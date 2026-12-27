"""The moves between the customer groups of step 2B.2: the two days, the names, the check.

Step 2B.1 sorts every customer into one group on one day. A group is a picture of one
morning. Step 2B.2 asks how long the picture lasts: it sorts every customer on two days that
lie a year apart, and counts how many went from each group to each group.

dbt does the sorting and the counting: dbt/models/marts/dim_customer_moves.sql has the two
groups of every customer, and two small result tables hold the totals (dbt/models/reporting,
the tables whose names start with "customer_moves"). This file holds what the pages and the
tests need to know: the groups of each of the two days in the order of a page, and the check
that says whether the order of the groups lasts a year.

The two days, the groups, the read-outs and the check were written down before any move was
counted: they were in this file, and in docs/decisions.md, before the tables were built from
the real data for the first time. That order matters. Somebody who sees the numbers first can
always pick the comparison that looks best.
"""

from __future__ import annotations

from dataclasses import dataclass

from retail.reports.customer_groups import (
    FREQUENT,
    GONE,
    GROUPS,
    LOOKS_BACK_WEEKS,
    NEW_WITHIN_WEEKS,
    OCCASIONAL,
    REGULAR,
    SLIPPING_AWAY,
)

# How far apart the two days lie: a year of 52 weeks, which is as far as a group looks back.
# So the 52 weeks before the later day begin on the earlier day.
WEEKS_APART = LOOKS_BACK_WEEKS

# The later day has the eight groups of step 2B.1, in the same order and under the same
# numbers (customer_groups.GROUPS).
LATER_GROUPS = GROUPS

# The earlier day has six. The data starts six days before the 52 weeks of that day. The
# rules need purchases from before the 52 weeks to tell "New" from "Back", and "Gone" from
# "No purchase yet". So each of the two pairs is one group on the earlier day.
NEW_OR_BACK = "New or Back"
GONE_OR_NO_PURCHASE_YET = "Gone or No purchase yet"
# The number of each group of the earlier day: the column earlier_group_order of the tables.
# The four groups that both days have keep the number of the later day, and a pair has the
# number of its first group.
EARLIER_GROUP_ORDER = {
    FREQUENT: 1,
    REGULAR: 2,
    OCCASIONAL: 3,
    NEW_OR_BACK: 4,
    SLIPPING_AWAY: 6,
    GONE_OR_NO_PURCHASE_YET: 7,
}
EARLIER_GROUPS = tuple(EARLIER_GROUP_ORDER)

# The rule of each of the two pairs in plain words. "The last 52 weeks" are the 52 weeks
# before the earlier day. The other four groups have the rules of step 2B.1
# (customer_groups.RULES).
RULES_OF_THE_PAIRS = {
    NEW_OR_BACK: (
        f"Every purchase of the last {LOOKS_BACK_WEEKS} weeks was in the last "
        f"{NEW_WITHIN_WEEKS} weeks."
    ),
    GONE_OR_NO_PURCHASE_YET: f"No purchase in the last {LOOKS_BACK_WEEKS} weeks.",
}

# The groups that both days have under the same name and by the same rule. A customer can be
# in the same one on both days.
ON_BOTH_DAYS = (FREQUENT, REGULAR, OCCASIONAL, SLIPPING_AWAY)

# The check of the step: does the order of the groups last a year? It does if two things
# hold for the groups of the earlier day.
#
# One: the share of customers who are "Gone" a year later rises from group to group in this
# order. Each share has to be higher than the one before it.
ORDER_OF_GONE = (FREQUENT, REGULAR, OCCASIONAL, SLIPPING_AWAY)
# Two: the share of customers who are "Frequent" a year later falls from group to group in
# this order. Each share has to be lower than the one before it. "Slipping away" is not in
# this order: that group is drawn by when a customer last bought and not by how often, so
# nothing says in advance whether more of its customers or more of the "Occasional" ones buy
# often a year later.
ORDER_OF_FREQUENT = (FREQUENT, REGULAR, OCCASIONAL)
# "New or Back" has no place in either order that was set in advance, and nobody in "Gone or
# No purchase yet" bought in the year before the earlier day.

THE_ORDER_LASTS = "The order of the groups lasts a year"
THE_ORDER_DOES_NOT_LAST = "The order of the groups does not last a year"

Row = dict[str, object]
Tables = dict[str, list[Row]]


@dataclass(frozen=True)
class OrderOfShares:
    """One of the two orders of the check: the shares it looked at and whether they hold."""

    # The group of the later day whose share is looked at: "Gone" or "Frequent".
    later_group: str
    # True if each share has to be higher than the one before it, False if lower.
    rises: bool
    # The groups of the earlier day in their order, each with the share of its customers who
    # are in the later group a year later. A share is empty if the table does not show it.
    shares: tuple[tuple[str, float | None], ...]
    # The first two neighbours that are not in order: the share of the second is not higher
    # (or not lower) than the share of the first, or one of the two is not known. Nothing if
    # all are in order.
    first_break: tuple[str, str] | None

    @property
    def holds(self) -> bool:
        return self.first_break is None


@dataclass(frozen=True)
class MovesCheck:
    """The check of step 2B.2: its two orders and what they say together."""

    gone: OrderOfShares
    frequent: OrderOfShares

    @property
    def holds(self) -> bool:
        return self.gone.holds and self.frequent.holds

    @property
    def verdict(self) -> str:
        return THE_ORDER_LASTS if self.holds else THE_ORDER_DOES_NOT_LAST


def moves(tables: Tables) -> dict[tuple[str, str], Row]:
    """The rows of the table customer_moves, by the names of the earlier and the later group."""
    return {
        (str(row["earlier_group"]), str(row["later_group"])): row
        for row in tables["customer_moves"]
    }


def order_of_shares(
    tables: Tables, later_group: str, earlier_groups: tuple[str, ...], rises: bool
) -> OrderOfShares:
    """Whether the share who are in one later group rises, or falls, in the order given."""
    rows = moves(tables)
    shares = tuple(
        (
            name,
            rows[name, later_group]["share_of_the_earlier_group"]
            if (name, later_group) in rows
            else None,
        )
        for name in earlier_groups
    )
    first_break = None
    for (before, share_before), (after, share_after) in zip(shares, shares[1:], strict=False):
        if share_before is None or share_after is None:
            in_order = False
        elif rises:
            in_order = share_after > share_before
        else:
            in_order = share_after < share_before
        if not in_order:
            first_break = (before, after)
            break
    return OrderOfShares(later_group, rises, shares, first_break)


def the_check(tables: Tables) -> MovesCheck:
    """Whether the order of the groups of the earlier day is still there a year later."""
    return MovesCheck(
        gone=order_of_shares(tables, GONE, ORDER_OF_GONE, rises=True),
        frequent=order_of_shares(tables, FREQUENT, ORDER_OF_FREQUENT, rises=False),
    )
