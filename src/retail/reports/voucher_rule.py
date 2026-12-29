"""The yes or no rule of step 3.2 on the voucher test: its names, its lines and its check.

The voucher test is not H&M's data. The online shop Lazada once gave vouchers to some of its
customers by chance and published what happened, with the research paper DESCN (KDD 2022).
docs/data_card.md has the source. The project sends nothing to anybody: it only reads those
published results.

Step 3.1 read the test out: for all customers taken together, the voucher raised the
response a little. Step 3.2 asks whether a rule can tell in advance for which customers a
voucher does more. A job learns such a rule on the test itself
(src/retail/discount/learn_voucher_rule.py), in a way that never judges a customer by a
model that saw them. The rule says yes, "give a discount", to the upper half of the
customers and no, "no discount needed", to the others.

dbt does the counting: six small result tables hold the totals (dbt/models/reporting, the
tables whose names start with "voucher_"). This file holds what the pages and the tests need
to know: the names, the lines that were set in advance, and the check that says what the
test shows about the rule.

The check has two steps, in this order.

1. Does the answer hang together with who got a voucher? Chance decided who got a voucher,
   and the answer comes from facts about the customer alone, so it should not. It counts as
   hanging together if the share with a yes differs between the customers with a voucher
   and those without by more than BALANCE_LINE, measured as in step 3.1. Then the rule
   cannot be judged.
2. Does a voucher do more for the customers with a yes than for those with a no? It does if
   the whole range of the difference of the two differences lies above zero.

A caution is written next to a verdict if the answer hangs together with the voucher by
more than chance explains, though by less than the line: more than Z_OF_95_PERCENT standard
errors. Step 3.1 taught that: its line was not crossed, and single facts still lay far out.

The lines and the check were written down before the job had run on the real test: they
were in this file, and in docs/decisions.md, before any table of the step was built.
"""

from __future__ import annotations

from dataclasses import dataclass

from retail.discount.rule_plan import (
    LIKELY_TO_RESPOND,
    RULES,
    TENTHS,
    TENTHS_WITH_A_YES,
    THE_RULE,
    TWO_MODELS,
    X_LEARNER,
)
from retail.reports.voucher_readout import BALANCE_LINE, Z_OF_95_PERCENT

__all__ = [
    "ANSWERS",
    "BALANCE_LINE",
    "CANNOT_SAY",
    "CANNOT_TELL",
    "FINDS",
    "LIKELY_TO_RESPOND",
    "NO",
    "NOT_ALIKE",
    "RULES",
    "TENTHS",
    "TENTHS_WITH_A_YES",
    "THE_RULE",
    "TWO_MODELS",
    "WRONG_WAY",
    "X_LEARNER",
    "YES",
    "Z_OF_95_PERCENT",
]

# The two answers: the column answer_order of the tables, and the words of the design.
YES = 1
NO = 2
ANSWERS = {YES: "Give a discount", NO: "No discount needed"}

# The one part of the test that the rule uses: the column part_order of the one-row tables.
RANDOM_PART = 1
PART = "Random part"

# What the check can say.
FINDS = "The rule finds the customers for whom a voucher does more"
WRONG_WAY = "The rule picks the customers for whom a voucher does less"
CANNOT_TELL = "The test cannot tell the rule from a random choice"
NOT_ALIKE = "The answer of the rule hangs together with who got a voucher"
CANNOT_SAY = "The rule cannot be judged"

Row = dict[str, object]
Tables = dict[str, list[Row]]


class RuleError(Exception):
    """A table of the rule does not have the rows it must have."""


@dataclass(frozen=True)
class Group:
    """The customers of one order with one answer, or in one tenth: counts and shares.

    Every figure is empty where the table says nothing, because of the rule on small groups.
    """

    customers: int | None
    with_voucher: int | None
    with_voucher_responded: int | None
    without_voucher: int | None
    without_voucher_responded: int | None
    share_with: float | None
    share_without: float | None
    difference: float | None

    @property
    def is_shown(self) -> bool:
        return self.customers is not None


@dataclass(frozen=True)
class Answer(Group):
    """The customers of one order with one answer, with the ranges of the three figures."""

    share_with_lowest: float | None
    share_with_highest: float | None
    share_without_lowest: float | None
    share_without_highest: float | None
    difference_lowest: float | None
    difference_highest: float | None


@dataclass(frozen=True)
class RuleCheck:
    """One row of voucher_rule_check: the two steps of the check and what the rule keeps."""

    rule: int
    customers: int | None
    # Step one: the share with a yes among the customers with a voucher and without.
    yes_among_with: float | None
    yes_among_without: float | None
    standardised_difference: float | None
    in_standard_errors: float | None
    # Step two: what a voucher did with a yes and with a no, and the difference of the two.
    difference_with_a_yes: float | None
    difference_with_a_no: float | None
    difference: float | None
    lowest: float | None
    highest: float | None
    # What the rule saves and keeps.
    vouchers_saved: float | None
    responding_with_vouchers_for_all: float | None
    responding_with_the_rule: float | None
    responding_with_no_vouchers: float | None
    responses_kept: float | None

    @property
    def is_known(self) -> bool:
        """False if a figure that the check needs is missing."""
        return None not in (
            self.standardised_difference,
            self.in_standard_errors,
            self.difference,
            self.lowest,
            self.highest,
        )

    @property
    def alike(self) -> bool:
        """Step one: the answer does not hang together with the voucher beyond the line."""
        return self.is_known and abs(self.standardised_difference) <= BALANCE_LINE

    @property
    def beyond_chance(self) -> bool:
        """True if the two shares with a yes differ by more than chance gives in 95 of 100."""
        return self.is_known and abs(self.in_standard_errors) > Z_OF_95_PERCENT

    @property
    def verdict(self) -> str:
        if not self.is_known:
            return CANNOT_SAY
        if not self.alike:
            return NOT_ALIKE
        if self.lowest > 0:
            return FINDS
        if self.highest < 0:
            return WRONG_WAY
        return CANNOT_TELL

    @property
    def passed(self) -> bool:
        return self.verdict == FINDS

    @property
    def needs_a_caution(self) -> bool:
        """True if a verdict of step two stands, and step one was passed only by the line."""
        return self.verdict in (FINDS, WRONG_WAY, CANNOT_TELL) and self.beyond_chance

    @property
    def extra_responses_kept(self) -> float | None:
        """Of the responses that vouchers for everybody add, the share that the rule keeps.

        A random half of the customers keeps half of them. Nothing is said where vouchers
        for everybody add nothing, because a share of nothing has no meaning.
        """
        return extra_kept(
            self.responding_with_vouchers_for_all,
            self.responding_with_the_rule,
            self.responding_with_no_vouchers,
        )


def extra_kept(
    for_all: float | None, with_a_line: float | None, with_none: float | None
) -> float | None:
    """Of the responses that vouchers for everybody add, the share that a line keeps."""
    if None in (for_all, with_a_line, with_none) or for_all - with_none <= 0:
        return None
    return (with_a_line - with_none) / (for_all - with_none)


@dataclass(frozen=True)
class Line:
    """What a line between yes and no would have meant: yes for the first so many tenths."""

    tenths_with_a_yes: int
    vouchers_saved: float
    responding_with_vouchers_for_all: float
    responding_with_the_line: float
    responding_with_no_vouchers: float
    difference_with_a_yes: float
    difference_with_a_no: float

    @property
    def responses_kept(self) -> float | None:
        if self.responding_with_vouchers_for_all <= 0:
            return None
        return self.responding_with_the_line / self.responding_with_vouchers_for_all

    @property
    def extra_responses_kept(self) -> float | None:
        return extra_kept(
            self.responding_with_vouchers_for_all,
            self.responding_with_the_line,
            self.responding_with_no_vouchers,
        )


def _group(row: Row) -> dict[str, object]:
    return {
        "customers": row["customers"],
        "with_voucher": row["customers_with_voucher"],
        "with_voucher_responded": row["customers_with_voucher_who_responded"],
        "without_voucher": row["customers_without_voucher"],
        "without_voucher_responded": row["customers_without_voucher_who_responded"],
        "share_with": row["share_with_voucher"],
        "share_without": row["share_without_voucher"],
        "difference": row["difference"],
    }


def answers(tables: Tables) -> dict[tuple[int, int], Answer]:
    """The six rows of voucher_rule, by the numbers of the order and of the answer."""
    found = {}
    for row in tables["voucher_rule"]:
        key = (int(row["rule_order"]), int(row["answer_order"]))
        if RULES.get(key[0]) != row["rule_name"] or ANSWERS.get(key[1]) != row["answer"]:
            raise RuleError("voucher_rule names an order or an answer that the rules lack.")
        found[key] = Answer(
            **_group(row),
            share_with_lowest=row["share_with_voucher_lowest"],
            share_with_highest=row["share_with_voucher_highest"],
            share_without_lowest=row["share_without_voucher_lowest"],
            share_without_highest=row["share_without_voucher_highest"],
            difference_lowest=row["difference_lowest"],
            difference_highest=row["difference_highest"],
        )
    if set(found) != {(rule, answer) for rule in RULES for answer in ANSWERS} or len(
        tables["voucher_rule"]
    ) != len(found):
        raise RuleError("voucher_rule does not have each order with each answer once.")
    return found


def tenths(tables: Tables) -> dict[tuple[int, int], Group]:
    """The 30 rows of voucher_rule_by_tenth, by the numbers of the order and of the tenth."""
    found = {}
    for row in tables["voucher_rule_by_tenth"]:
        key = (int(row["rule_order"]), int(row["tenth"]))
        if RULES.get(key[0]) != row["rule_name"]:
            raise RuleError("voucher_rule_by_tenth names an order that the rules lack.")
        found[key] = Group(**_group(row))
    if set(found) != {(rule, tenth) for rule in RULES for tenth in range(1, TENTHS + 1)} or len(
        tables["voucher_rule_by_tenth"]
    ) != len(found):
        raise RuleError("voucher_rule_by_tenth does not have each order with each tenth once.")
    return found


def checks(tables: Tables) -> dict[int, RuleCheck]:
    """The three rows of voucher_rule_check, by the number of the order."""
    found = {}
    for row in tables["voucher_rule_check"]:
        rule = int(row["rule_order"])
        if RULES.get(rule) != row["rule_name"]:
            raise RuleError("voucher_rule_check names an order that the rules lack.")
        found[rule] = RuleCheck(
            rule=rule,
            customers=row["customers"],
            yes_among_with=row["share_with_a_yes_with_voucher"],
            yes_among_without=row["share_with_a_yes_without_voucher"],
            standardised_difference=row["standardised_difference"],
            in_standard_errors=row["difference_in_standard_errors"],
            difference_with_a_yes=row["difference_with_a_yes"],
            difference_with_a_no=row["difference_with_a_no"],
            difference=row["difference_of_differences"],
            lowest=row["difference_of_differences_lowest"],
            highest=row["difference_of_differences_highest"],
            vouchers_saved=row["share_of_vouchers_saved"],
            responding_with_vouchers_for_all=row["share_responding_with_vouchers_for_all"],
            responding_with_the_rule=row["share_responding_with_the_rule"],
            responding_with_no_vouchers=row["share_responding_with_no_vouchers"],
            responses_kept=row["share_of_responses_kept"],
        )
    if set(found) != set(RULES) or len(tables["voucher_rule_check"]) != len(found):
        raise RuleError("voucher_rule_check does not have each order once.")
    return found


def the_check(tables: Tables) -> RuleCheck:
    """The check of step 3.2: the row of the rule of the step."""
    return checks(tables)[THE_RULE]


def lines(tables: Tables, rule: int) -> list[Line]:
    """What each line between yes and no would have meant for one order, 1 to 9 tenths.

    A line says yes to the first so many tenths. Its figures are worked out as those of the
    rule are: the customers above the line are taken together, and those below it. The
    design leaves the line to the owner, so the page shows all of them.

    Nothing is returned if a tenth of the order is not shown, or holds nobody with a
    voucher or nobody without: every line needs every tenth, and a count that the table
    leaves empty is never worked out from the others.
    """
    by_tenth = tenths(tables)
    groups = [by_tenth[rule, tenth] for tenth in range(1, TENTHS + 1)]
    if not all(group.is_shown for group in groups):
        return []
    found = []
    for tenths_with_a_yes in range(1, TENTHS):
        sides = []
        for side in (groups[:tenths_with_a_yes], groups[tenths_with_a_yes:]):
            with_voucher = sum(group.with_voucher for group in side)
            without_voucher = sum(group.without_voucher for group in side)
            if with_voucher == 0 or without_voucher == 0:
                return []
            sides.append(
                (
                    with_voucher + without_voucher,
                    sum(group.with_voucher_responded for group in side) / with_voucher,
                    sum(group.without_voucher_responded for group in side) / without_voucher,
                )
            )
        (yes, yes_with, yes_without), (no, no_with, no_without) = sides
        found.append(
            Line(
                tenths_with_a_yes=tenths_with_a_yes,
                vouchers_saved=no / (yes + no),
                responding_with_vouchers_for_all=(yes * yes_with + no * no_with) / (yes + no),
                responding_with_the_line=(yes * yes_with + no * no_without) / (yes + no),
                responding_with_no_vouchers=(yes * yes_without + no * no_without) / (yes + no),
                difference_with_a_yes=yes_with - yes_without,
                difference_with_a_no=no_with - no_without,
            )
        )
    return found
