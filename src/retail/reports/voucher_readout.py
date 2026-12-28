"""The read-out of the voucher test of step 3.1: its settings, its two lines and its check.

The voucher test is not H&M's data. The online shop Lazada once gave vouchers to some of its
customers and not to others, and published what happened with the research paper DESCN
(KDD 2022). docs/data_card.md has the source. The project sends nothing to anybody: it only
reads those published results.

The files have two parts. In the random part chance decided who got a voucher, so the two
groups differ in nothing but the voucher, apart from chance. That part is the test. In the
targeted part the shop chose who got a voucher, so its two groups differ in more than the
voucher. It is shown next to the random part, and it decides nothing.

dbt does the counting: three small result tables hold the totals (dbt/models/reporting, the
tables whose names start with "discount"). This file holds what the pages and the tests need
to know: the names, the two lines that were set in advance, and the check that says what the
test shows.

The check has two steps, in this order.

1. Are the two groups of the random part alike? The files hold 83 facts about each customer.
   If chance decided who got a voucher, the two groups should be alike in every fact, apart
   from chance. They count as alike if no fact differs by more than BALANCE_LINE.
2. Did the voucher change the response? It did if the whole range of the difference lies on
   one side of zero.

The lines, the methods of the ranges and the check were written down before the project
worked out a number of its own from the files: they were in this file, and in
docs/decisions.md, before the tables were built. That order matters. Somebody who sees the
numbers first can always pick the method that looks best.

One thing was known before, and no order of work can change that: the authors publish how
many customers each group has and how many of them responded. Those four counts settle the
second step of the check. So what was fixed in advance is the method. The first step, the
balance of the 83 facts, was not known to anybody here in advance.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import comb, sqrt

# The files of the test hold this many facts about a customer, in the columns f0 to f82.
FACTS = 83

# A share is shown with a range: the true share lies in it with this much confidence, in
# percent. 95 is the common choice, and nothing here needed another one.
CONFIDENCE = 95
# The number that belongs to 95 percent. Under a bell curve, 95 percent of the area lies
# within so many standard deviations of the middle. dbt/dbt_project.yml holds the same
# number, and a test makes sure that the two agree.
Z_OF_95_PERCENT = 1.959963984540054

# The first line: two groups count as alike in a fact if its standardised difference is at
# most this far from zero. The standardised difference is the difference of the two
# averages, divided by how far the values of the fact spread. 0.1 is a rule of thumb that
# is widely used for comparing two groups: a tenth of the spread.
BALANCE_LINE = 0.1

# Next to the first line the page shows a second number, without a line of its own: how
# many facts differ by more than chance gives in 95 of 100 draws. That is the case when the
# difference of the two averages is more than Z_OF_95_PERCENT of its standard errors. Chance
# alone puts this share of the facts there.
SHARE_BEYOND_CHANCE = 1 - CONFIDENCE / 100
# With facts that have nothing to do with each other, chance gives at most a certain number
# of them in so many of 100 draws. The page names that number, so that a reader can place
# the count.
MOST_BY_CHANCE_IN_100_DRAWS = 99

# The two parts of the test: the column part_order of the tables, and the names.
RANDOM_PART = 1
TARGETED_PART = 2
PARTS = {RANDOM_PART: "Random part", TARGETED_PART: "Targeted part"}
# The two groups of a part: the column group_order of the tables, and the names.
WITH_VOUCHER = 1
WITHOUT_VOUCHER = 2
VOUCHER_GROUPS = {WITH_VOUCHER: "With a voucher", WITHOUT_VOUCHER: "Without a voucher"}

# What the check can say.
RAISED = "The voucher raised the response"
LOWERED = "The voucher lowered the response"
NO_EFFECT = "The test shows no effect of the voucher"
NOT_ALIKE = "The two groups of the test are not alike"
CANNOT_SAY = "The test cannot be read out"

Row = dict[str, object]
Tables = dict[str, list[Row]]


class ReadoutError(Exception):
    """A table of the read-out does not have the rows it must have."""


@dataclass(frozen=True)
class Group:
    """One group of one part: how many customers, how many responded, and the range."""

    part: int
    group: int
    # Empty where the table says nothing, because of the rule on small groups.
    customers: int | None
    responded: int | None
    # Empty for a group that nobody is in as well.
    share: float | None
    lowest: float | None
    highest: float | None


@dataclass(frozen=True)
class Effect:
    """What the voucher changed in one part: the two shares, the difference and its range."""

    part: int
    customers: int | None
    share_with_a_voucher_among_customers: float | None
    share_with_voucher: float | None
    share_without_voucher: float | None
    difference: float | None
    lowest: float | None
    highest: float | None

    @property
    def is_known(self) -> bool:
        return None not in (self.difference, self.lowest, self.highest)


@dataclass(frozen=True)
class Balance:
    """The first step of the check: how alike the two groups of the random part are."""

    # How many facts the table has.
    facts: int
    # Facts with a standardised difference: their values spread in at least one group.
    compared: int
    # Facts that take one value only among all customers. They cannot differ.
    with_one_value: int
    # Facts that have one value in each group, and not the same one. Such a fact tells the
    # two groups apart completely. It has no standardised difference and is beyond any line.
    telling_the_groups_apart: tuple[str, ...]
    # Facts whose standardised difference is beyond BALANCE_LINE, in the order of the file.
    beyond_the_line: tuple[str, ...]
    # The largest standardised difference, taken without its sign, and the fact it belongs
    # to. If two facts are level, the first in the file is named.
    largest: float | None
    largest_fact: str | None
    # Facts whose difference is more than chance gives in 95 of 100 draws.
    beyond_chance: int
    # False if the table says nothing, because one of the two groups has 1 to 9 customers,
    # or because one of them is empty.
    is_known: bool

    @property
    def alike(self) -> bool:
        """True if no fact is beyond the line and none tells the groups apart."""
        return self.is_known and not self.beyond_the_line and not self.telling_the_groups_apart

    @property
    def expected_beyond_chance(self) -> float:
        """How many of the compared facts chance alone puts beyond its limit, on average."""
        return SHARE_BEYOND_CHANCE * self.compared

    @property
    def most_by_chance(self) -> int:
        """Chance gives this many or fewer in 99 of 100 draws, if the facts are independent."""
        return most_by_chance(self.compared)


@dataclass(frozen=True)
class VoucherCheck:
    """The check of step 3.1: its two steps and what they say together."""

    balance: Balance
    # The effect in the random part, which is the test.
    effect: Effect

    @property
    def verdict(self) -> str:
        if not self.balance.is_known or not self.effect.is_known:
            return CANNOT_SAY
        if not self.balance.alike:
            return NOT_ALIKE
        if self.effect.lowest > 0:
            return RAISED
        if self.effect.highest < 0:
            return LOWERED
        return NO_EFFECT


def most_by_chance(facts: int) -> int:
    """The smallest number that chance does not exceed in 99 of 100 draws.

    Each of the facts lies beyond the limit with a chance of SHARE_BEYOND_CHANCE, and here
    they are taken to have nothing to do with each other. Real facts about a customer do
    hang together, so this number is a help for reading and no line of the check.
    """
    within = 0.0
    for count in range(facts + 1):
        within += (
            comb(facts, count)
            * SHARE_BEYOND_CHANCE**count
            * (1 - SHARE_BEYOND_CHANCE) ** (facts - count)
        )
        if within >= MOST_BY_CHANCE_IN_100_DRAWS / 100:
            return count
    return facts


def wilson_range(responded: int, customers: int) -> tuple[float, float]:
    """The range of a share: the Wilson score interval, as discount_readout works it out.

    The page of the step works the ranges of the saved tables out a second time with this
    function before it is written, so a range that was changed by hand is noticed.
    """
    z = Z_OF_95_PERCENT
    share = responded / customers
    middle = (share + z * z / (2 * customers)) / (1 + z * z / customers)
    reach = (
        z
        * sqrt(share * (1 - share) / customers + z * z / (4 * customers * customers))
        / (1 + z * z / customers)
    )
    return max(middle - reach, 0.0), min(middle + reach, 1.0)


def newcombe_range(
    with_voucher: tuple[int, int], without_voucher: tuple[int, int]
) -> tuple[float, float]:
    """The range of the difference of two shares: Newcombe's, as discount_effect has it.

    Each group is given as its customers who responded and all its customers.
    """
    share_with = with_voucher[0] / with_voucher[1]
    share_without = without_voucher[0] / without_voucher[1]
    lowest_with, highest_with = wilson_range(*with_voucher)
    lowest_without, highest_without = wilson_range(*without_voucher)
    difference = share_with - share_without
    return (
        difference - sqrt((share_with - lowest_with) ** 2 + (highest_without - share_without) ** 2),
        difference + sqrt((highest_with - share_with) ** 2 + (share_without - lowest_without) ** 2),
    )


def groups(tables: Tables) -> dict[tuple[int, int], Group]:
    """The four rows of discount_readout, by the numbers of the part and of the group."""
    found = {}
    for row in tables["discount_readout"]:
        key = (int(row["part_order"]), int(row["group_order"]))
        if PARTS.get(key[0]) != row["part"] or VOUCHER_GROUPS.get(key[1]) != row["voucher_group"]:
            raise ReadoutError("discount_readout names a part or a group that the rules lack.")
        found[key] = Group(
            part=key[0],
            group=key[1],
            customers=row["customers"],
            responded=row["customers_who_responded"],
            share=row["share_responded"],
            lowest=row["share_lowest"],
            highest=row["share_highest"],
        )
    if set(found) != {(part, group) for part in PARTS for group in VOUCHER_GROUPS} or len(
        tables["discount_readout"]
    ) != len(found):
        raise ReadoutError("discount_readout does not have each part with each group once.")
    return found


def effects(tables: Tables) -> dict[int, Effect]:
    """The two rows of discount_effect, by the number of the part."""
    found = {}
    for row in tables["discount_effect"]:
        part = int(row["part_order"])
        if PARTS.get(part) != row["part"]:
            raise ReadoutError("discount_effect names a part that the rules lack.")
        found[part] = Effect(
            part=part,
            customers=row["customers"],
            share_with_a_voucher_among_customers=row["share_of_customers_with_voucher"],
            share_with_voucher=row["share_with_voucher"],
            share_without_voucher=row["share_without_voucher"],
            difference=row["difference"],
            lowest=row["difference_lowest"],
            highest=row["difference_highest"],
        )
    if set(found) != set(PARTS) or len(tables["discount_effect"]) != len(found):
        raise ReadoutError("discount_effect does not have each part once.")
    return found


def balance(tables: Tables) -> Balance:
    """Read the first step of the check from discount_balance and the sizes of the groups."""
    rows = sorted(tables["discount_balance"], key=lambda row: row["fact_order"])
    names = [str(row["fact"]) for row in rows]
    if names != [f"f{number}" for number in range(FACTS)]:
        raise ReadoutError(f"discount_balance does not have the {FACTS} facts in their order.")
    for row in rows:
        if (row["standardised_difference"] is None) != (
            row["difference_in_standard_errors"] is None
        ):
            raise ReadoutError(f"discount_balance has one figure of {row['fact']} and not both.")
    sizes = [groups(tables)[RANDOM_PART, group].customers for group in VOUCHER_GROUPS]
    # Without two groups to compare, or where the rule on small groups hides them, nothing
    # can be said about any fact.
    is_known = all(size is not None and size > 0 for size in sizes) and all(
        row["different_values"] is not None for row in rows
    )
    if not is_known:
        return Balance(
            facts=len(rows),
            compared=0,
            with_one_value=0,
            telling_the_groups_apart=(),
            beyond_the_line=(),
            largest=None,
            largest_fact=None,
            beyond_chance=0,
            is_known=False,
        )
    compared = [row for row in rows if row["standardised_difference"] is not None]
    largest = max(compared, key=lambda row: abs(row["standardised_difference"]), default=None)
    return Balance(
        facts=len(rows),
        compared=len(compared),
        with_one_value=sum(1 for row in rows if row["different_values"] == 1),
        telling_the_groups_apart=tuple(
            str(row["fact"])
            for row in rows
            if row["standardised_difference"] is None and row["different_values"] > 1
        ),
        beyond_the_line=tuple(
            str(row["fact"])
            for row in compared
            if abs(row["standardised_difference"]) > BALANCE_LINE
        ),
        largest=None if largest is None else abs(largest["standardised_difference"]),
        largest_fact=None if largest is None else str(largest["fact"]),
        beyond_chance=sum(
            1 for row in compared if abs(row["difference_in_standard_errors"]) > Z_OF_95_PERCENT
        ),
        is_known=True,
    )


def the_check(tables: Tables) -> VoucherCheck:
    """The check of step 3.1, from the three result tables."""
    return VoucherCheck(balance=balance(tables), effect=effects(tables)[RANDOM_PART])
