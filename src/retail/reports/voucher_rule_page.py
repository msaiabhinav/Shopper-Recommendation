"""Write the page of step 3.2: a yes or no rule for vouchers, tried on the voucher test.

    uv run python -m retail.reports.voucher_rule_page

draws the charts (voucher_rule_charts.py) and writes docs/voucher_rule.md. Both are made
from the saved result tables in reports/voucher_rule (collect_answers.py), and from nothing
else.

The voucher test is not H&M's data. The online shop Lazada once gave vouchers to some of its
customers and not to others, and published what happened with the research paper DESCN
(KDD 2022). docs/data_card.md has the source. The project sends nothing to anybody: it only
reads those published results.

The rules are not made here. Who is judged, the four quarters, the facts that a model may
read, the rule of the step, the line between yes and no, the two steps of the check and
every other read-out were written down in docs/decisions.md, in rule_plan.py and in
voucher_rule.py before a model had learned from the test. This file reads the result off
the tables by those rules and puts it into plain words. The check is worked out in one
place, the class RuleCheck of voucher_rule.py.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "above zero" or "more". Each such claim is either tested
against the tables before the sentence is written (the function "holds" of findings.py), or
the sentence is chosen by what the tables say. This file was written before any table of
the step had been printed, so it has a sentence for every outcome of the check: the rule
finds the customers for whom a voucher does more, it picks those for whom a voucher does
less, the test cannot tell the rule from a random choice, the answer hangs together with
who got a voucher, or the rule cannot be judged. The tables decide which.

Before the page is written, the six tables are compared with each other, with the counts
that the authors publish, and with a second calculation of every share, range and figure of
the check in plain Python.

Figures that the tables leave empty. No page of the project shows a count of 1 to 9
customers, so the tables leave such a count empty, together with the figures that rest on
it. The page then writes "not shown" in a table and leaves out a sentence that would need
the figure. It never works such a count out from the figures around it. A sum is written
only if every part of it is shown.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from retail.discount import voucher_test
from retail.discount.rule_plan import (
    FACTS,
    FACTS_HELD_FIXED,
    INPUT_FACTS,
    LEARNING_RATE,
    LEAVES,
    QUARTERS,
    SEED,
    SHARE_OF_INPUTS_PER_TREE,
    SHARE_OF_ROWS_PER_TREE,
    SMALLEST_LEAF,
    TREES,
)
from retail.discount.voucher_test import Published
from retail.reports import voucher_rule_charts
from retail.reports.answers import SMALLEST_GROUP, VOUCHER_RULE, AnswersError
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.findings import (
    MINUS,
    REPOSITORY,
    FindingsError,
    bullets,
    holds,
    share,
    whole,
    wrap,
)
from retail.reports.groups_charts import NOT_SHOWN
from retail.reports.groups_page import cell, close, sources, table
from retail.reports.markdown_page import in_a_word
from retail.reports.voucher_page import (
    AUTHORS_PAGE,
    DATA_CARD,
    PAPER,
    digits_for,
    percent,
    points,
    small,
    with_its_sign,
)
from retail.reports.voucher_readout import CONFIDENCE, newcombe_range, wilson_range
from retail.reports.voucher_rule import (
    ANSWERS,
    BALANCE_LINE,
    CANNOT_SAY,
    CANNOT_TELL,
    FINDS,
    LIKELY_TO_RESPOND,
    NO,
    NOT_ALIKE,
    PART,
    RANDOM_PART,
    RULES,
    TENTHS,
    TENTHS_WITH_A_YES,
    THE_RULE,
    WRONG_WAY,
    X_LEARNER,
    YES,
    Z_OF_95_PERCENT,
    Answer,
    Group,
    Line,
    RuleCheck,
    RuleError,
    answers,
    checks,
    lines,
    tenths,
    the_check,
)
from retail.reports.voucher_rule_charts import (
    difference_in,
    difference_of_counts,
)

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]

PAGE = Path("docs/voucher_rule.md")
# The commit that holds the rules of this step, the job and the SQL that carry them out. It
# was pushed before a model had learned from the test. A commit cannot name itself, so the
# name is filled in afterwards, and the sentences that need it are written only once it is
# there.
RULES_COMMIT = "2235f4c8e7e78c6e14a56b1a798f3da1165d9112"
# The run of GitHub's checks on that commit, in which the job ran and the tables were built
# for the first time: into the datasets that the project uses for trials. Its log shows
# counts and times only, the check of the result tables prints no number, and nobody looked
# at those tables.
FIRST_TRIAL = "52620971379"
# The run of "Build the discount tables" in which the tables were built in "reporting".
FIRST_BUILD = "52626438178"
# The commits between the rules and that run, each with what it changed. None changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The commit with the code of this page: pushed after that build and before any result was
# printed. It is filled in afterwards as well.
PAGE_CODE_COMMIT = "6bfde9465cd81cde695f200591c2b0810e93571b"
# The heading on the decisions page under which everything is listed that was changed on
# this page after the result was known. A test makes sure that the heading is there.
WHAT_HAPPENED = "What happened when the rule for vouchers was tried"

# The page of step 3.1, which read the test out.
THE_READ_OUT = "voucher_test.md"
# The counts that the authors publish for the random part of the test. The job that loads
# the files compares them with what it counts and loads nothing if they differ.
PUBLISHED: Published = voucher_test.RANDOM_PART.published

# The two orders that are shown next to the rule of the step, and decide nothing.
OTHER_ORDERS = tuple(rule for rule in RULES if rule != THE_RULE)
# The simple thing that the rule is set against: an order by who responds at all.
THE_SIMPLE_ORDER = LIKELY_TO_RESPOND
# How an answer is called in a sentence: "a yes", "a no".
A_YES, A_NO = "a yes", "a no"
IN_A_SENTENCE = {YES: A_YES, NO: A_NO}
# The answer that each tenth gets by the line of the check.
ANSWER_OF_A_TENTH = {
    tenth: YES if tenth <= TENTHS_WITH_A_YES else NO for tenth in range(1, TENTHS + 1)
}
# The facts that no model may read: the one that has a single value among all customers, and
# the facts that differed between the two groups of the test by more than chance gives.
FACTS_LEFT_OUT = FACTS - len(INPUT_FACTS)
FACTS_THAT_DIFFERED = FACTS_LEFT_OUT - 1
# What a figure is called that follows from the test as a whole and from no result of this
# step: it is worked out from the four counts that the authors publish.
FROM_THE_PUBLISHED_COUNTS = "worked out from the four counts that the authors publish"


# ----------------------------------------------------------------------------------------
# How a figure is written
# ----------------------------------------------------------------------------------------


def tenths_of_a_percent(value: float) -> int:
    """A share as the page shows it: rounded to one digit after the point, in tenths of a
    percent. What a sentence says about a share goes by this, so that no sentence says
    "more" of two shares that the page writes with the same digits."""
    return round(10 * float(share(value, 1).rstrip("%")))


def one_digit(value: float) -> str:
    """A share with one digit after the point: 0.5 as 50.0%, with a real minus."""
    if tenths_of_a_percent(value) == 0:
        return share(0.0, 1)
    return share(value, 1).replace("-", MINUS)


def more_than_all(value: float) -> bool:
    """True if a share is written as more than 100 percent."""
    return tenths_of_a_percent(value) > 1000


def less_than_nothing(value: float) -> bool:
    """True if a share is written as less than zero."""
    return tenths_of_a_percent(value) < 0


def read_the_same(one: float, other: float) -> bool:
    """True if two shares are written with the same digits."""
    return tenths_of_a_percent(one) == tenths_of_a_percent(other)


def points_of(*differences: float | None) -> list[str]:
    """Some differences in percentage points, all with as many digits as the smallest needs."""
    digits = digits_for(*differences)
    return [points(value, digits) for value in differences if value is not None]


def a_range_in_words(difference: float, lowest: float, highest: float) -> str:
    """The range of a difference in words: "from 0.20 to 0.54 percentage points"."""
    _, low, high = points_of(difference, lowest, highest)
    return f"from {low} to {high} percentage points"


def range_in_a_cell(difference: float | None, lowest: float | None, highest: float | None) -> str:
    """The range of a difference in a table: "0.20 to 0.54"."""
    if None in (difference, lowest, highest):
        return ""
    _, low, high = points_of(difference, lowest, highest)
    return f"{low} to {high}"


def where_it_lies(lowest: float, highest: float) -> str:
    """Where a range lies: above zero, below zero, or around it."""
    if lowest > 0:
        return "lies above zero"
    if highest < 0:
        return "lies below zero"
    return "holds zero"


def in_standard_errors(value: float) -> str:
    """How far two shares lie apart, in standard errors: 2.31, with a real minus."""
    return f"{abs(value):.2f}"


def standardised(value: float) -> str:
    """A standardised difference as step 3.1 writes it: 0.004. A value that differs from
    zero only in the last digits that a computer keeps is written as zero."""
    return small(0.0 if close(value, 0.0) else value)


def with_a_sign(value: float) -> str:
    """How far two shares lie apart in standard errors, with the way it goes: +2.31. A
    value that rounds to nothing is written without a sign."""
    return "0.00" if float(f"{value:.2f}") == 0 else with_its_sign(value, 2)


def as_a_word(number: int) -> str:
    """A small number as a word, up to ten: the page speaks of "ten tenths"."""
    return "ten" if number == 10 else in_a_word(number)


def chance_line() -> str:
    """1.96, as the pages write the number that belongs to 95 percent."""
    return f"{Z_OF_95_PERCENT:.2f}"


def name_of(rule: int) -> str:
    """The name of an order as the page writes it: in quotation marks."""
    return f'"{RULES[rule]}"'


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{voucher_rule_charts.FOLDER.as_posix()}/{name}.png)"


def count_or_not_shown(value: object) -> str:
    return cell(value, whole)


def share_or_not_shown(value: object, nobody: bool = False) -> str:
    return cell(value, percent, nothing_to_count=nobody)


# ----------------------------------------------------------------------------------------
# What the tables say
# ----------------------------------------------------------------------------------------


def the_two_answers_of(tables: Tables, rule: int) -> tuple[Answer, Answer]:
    """The customers with a yes and the customers with a no, for one order."""
    by_answer = answers(tables)
    return by_answer[rule, YES], by_answer[rule, NO]


def has_a_difference(answer: Answer) -> bool:
    """True if the row gives what a voucher did, with its range."""
    return None not in (answer.difference, answer.difference_lowest, answer.difference_highest)


def the_one_row(tables: Tables, name: str) -> Row:
    """The row of a table that has one row, about the random part of the test."""
    rows = tables[name]
    if len(rows) != 1 or rows[0]["part_order"] != RANDOM_PART or rows[0]["part"] != PART:
        raise RuleError(f"{name} does not have one row about the random part.")
    return rows[0]


def effect_of_the_test(published: Published) -> tuple[float, float, float] | None:
    """The effect of the voucher among all customers of the test, with its range.

    It is the figure of step 3.1, worked out from the four counts that the authors publish.
    Nothing if a group of the test holds nobody.
    """
    return difference_of_counts(
        published.with_voucher,
        published.with_voucher_responded,
        published.without_voucher,
        published.without_voucher_responded,
    )


def reach_of_chance(published: Published) -> float | None:
    """How far chance alone moves the figure of the check to either side, roughly.

    The figure of the check is what a voucher did in one half of the customers minus what
    it did in the other half. With two halves of a random choice, its standard error is
    twice the standard error of the effect in the whole test. The reach is that standard
    error times the number that belongs to 95 percent.
    """
    with_voucher, without = published.with_voucher, published.without_voucher
    if not with_voucher or not without:
        return None
    share_with = published.with_voucher_responded / with_voucher
    share_without = published.without_voucher_responded / without
    error = math.sqrt(
        share_with * (1 - share_with) / with_voucher + share_without * (1 - share_without) / without
    )
    return Z_OF_95_PERCENT * 2 * error


def share_that_passes(published: Published) -> float | None:
    """The share of the whole effect that the half with a yes has to carry, roughly.

    With two equal halves, the effect of the whole test is the mean of the two effects. The
    check is passed, roughly, if the effect with a yes lies above the effect with a no by
    more than the reach of chance. Nothing is said where the test shows no effect above
    zero: a share of nothing has no meaning.
    """
    effect, reach = effect_of_the_test(published), reach_of_chance(published)
    if effect is None or reach is None or effect[0] <= 0:
        return None
    return 0.5 + reach / (4 * effect[0])


def share_with_a_yes(check: RuleCheck) -> float | None:
    """The customers with a yes, as a share of all customers: what is not saved."""
    return None if check.vouchers_saved is None else 1 - check.vouchers_saved


def keeps_are_known(check: RuleCheck) -> bool:
    """True if the table gives everything about what the order saves and keeps."""
    return None not in (
        check.vouchers_saved,
        check.responding_with_vouchers_for_all,
        check.responding_with_the_rule,
        check.responding_with_no_vouchers,
        check.responses_kept,
    )


# ----------------------------------------------------------------------------------------
# In short
# ----------------------------------------------------------------------------------------


def figures_of_the_check(tables: Tables, check: RuleCheck) -> str:
    """The two differences and the figure of the check, without the full stop at the end."""
    yes, no = the_two_answers_of(tables, THE_RULE)
    with_a_yes, with_a_no, figure, lowest, highest = points_of(
        yes.difference, no.difference, check.difference, check.lowest, check.highest
    )
    return (
        f"Among the {whole(yes.customers)} customers with {A_YES}, "
        f"{percent(yes.share_with)} responded with a voucher and "
        f"{percent(yes.share_without)} without one: a difference of {with_a_yes} percentage "
        f"points. Among the {whole(no.customers)} customers with {A_NO} it was "
        f"{percent(no.share_with)} and {percent(no.share_without)}: a difference of "
        f"{with_a_no} points. The first difference minus the second is {figure} percentage "
        f"points, and with {CONFIDENCE} percent confidence the true figure lies in the range "
        f"from {lowest} to {highest}"
    )


def why_not_alike(check: RuleCheck) -> str:
    """What breaks step one, as a sentence without its full stop."""
    return (
        f"The share of customers with {A_YES} is {percent(check.yes_among_with)} among the "
        f"customers with a voucher and {percent(check.yes_among_without)} among those "
        f"without. Measured as in step 3.1 that is a standardised difference of "
        f"{standardised(check.standardised_difference)}, beyond the line of {BALANCE_LINE}"
    )


def verdict_in_short(tables: Tables, check: RuleCheck) -> str:
    """The first line of the page: what the check says, with its figures."""
    verdict = check.verdict
    if verdict == CANNOT_SAY:
        return (
            f"**{CANNOT_SAY}.** The tables leave a figure empty that the check needs: a "
            f"group of customers that it compares has 1 to {SMALLEST_GROUP - 1} customers, "
            "or nobody is in it. No page of this project shows a count that small."
        )
    figures = figures_of_the_check(tables, check)
    if verdict == NOT_ALIKE:
        return (
            f"**{NOT_ALIKE}.** {why_not_alike(check)}. Chance decided who got a voucher, and "
            "the answer comes from facts about the customer alone, so the two shares should "
            f"be the same apart from chance. They are not. So the customers with {A_YES} who "
            "got a voucher differ from those who got none in more than the voucher, and "
            "this page shows the figures without calling a difference a finding about the "
            f"rule. {figures}. The owner of the project is asked how to go on."
        )
    if verdict == FINDS:
        holds(check.lowest > 0, "the whole range lies above zero")
        return f"**{FINDS}.** {figures}, so the whole range lies above zero."
    if verdict == WRONG_WAY:
        holds(check.highest < 0, "the whole range lies below zero")
        return (
            f"**{WRONG_WAY}.** {figures}, so the whole range lies below zero. The voucher "
            f"did more for the customers to whom the rule says no. Turning the rule round "
            "now would be a new rule, chosen on the result."
        )
    holds(check.lowest <= 0 <= check.highest, "the range holds zero")
    return (
        f"**{CANNOT_TELL}.** {figures}. That range holds zero, so the test cannot tell the "
        "two halves apart. It does not say that the rule does not work. The rules of the "
        "step had said before any result that this test is small for the question, and "
        "that this was the likely outcome."
    )


def caution_in_words(check: RuleCheck) -> str:
    """The caution that goes with a verdict of step two, where step one was passed narrowly."""
    holds(
        abs(check.in_standard_errors) > Z_OF_95_PERCENT
        and abs(check.standardised_difference) <= BALANCE_LINE,
        "the two shares with a yes differ by more than chance gives, and by less than the line",
    )
    return (
        f"The share of customers with {A_YES} is {percent(check.yes_among_with)} among the "
        f"customers with a voucher and {percent(check.yes_among_without)} among those "
        f"without. The two differ by {in_standard_errors(check.in_standard_errors)} standard "
        f"errors, where chance alone stays within {chance_line()} in {CONFIDENCE} of 100 "
        f"draws. The line of the check, {BALANCE_LINE}, is not crossed. But the answer hangs "
        "together with who got a voucher by more than chance gives, and the figures of step "
        "two are less sure for it."
    )


def caution_in_short(check: RuleCheck) -> str | None:
    if not check.needs_a_caution:
        return None
    return f"**A caution goes with that.** {caution_in_words(check)}"


def most_respond_anyway(check: RuleCheck) -> bool:
    """True if more than half of the responses come without any voucher."""
    for_all, none = check.responding_with_vouchers_for_all, check.responding_with_no_vouchers
    return for_all is not None and none is not None and for_all > 0 and none / for_all > 0.5


def what_the_check_says_of_the_gap(check: RuleCheck) -> str:
    """Whether the gap between the rule and customers picked by chance is more than chance."""
    verdict = check.verdict
    if verdict == FINDS:
        return "By the check above, that gap is more than chance."
    if verdict == WRONG_WAY:
        return (
            "By the check above, that gap is more than chance, and it goes the wrong way: "
            "the rule keeps less than customers picked by chance."
        )
    if verdict == CANNOT_TELL:
        return "By the check above, the test cannot tell that gap from chance."
    return "Step one of the check failed, so nothing is concluded from that gap."


def keeps_in_short(check: RuleCheck) -> str | None:
    """What the rule saves and keeps, in the list at the top."""
    if not keeps_are_known(check) or check.verdict == CANNOT_SAY:
        return None
    text = (
        f"**What the rule saves and keeps.** The rule gives a voucher only to the customers "
        f"with {A_YES}, so it saves {one_digit(check.vouchers_saved)} of the vouchers. As far "
        f"as the test can say, {percent(check.responding_with_vouchers_for_all)} of all "
        f"customers respond if everybody gets a voucher, "
        f"{percent(check.responding_with_the_rule)} with the rule and "
        f"{percent(check.responding_with_no_vouchers)} if nobody gets one. So the rule keeps "
        f"{one_digit(check.responses_kept)} of the responses."
    )
    extra = check.extra_responses_kept
    if extra is None:
        return text
    if most_respond_anyway(check):
        text += (
            " That figure flatters every rule, because most customers who respond do so "
            "without a voucher."
        )
    by_chance = share_with_a_yes(check)
    text = (
        f"{text} Of the extra responses that vouchers bring, the rule keeps "
        f"{one_digit(extra)}, where customers picked by chance would keep "
        f"{one_digit(by_chance)} on average."
    )
    if read_the_same(extra, by_chance):
        return text
    return f"{text} {what_the_check_says_of_the_gap(check)}"


def figure_of_an_order(check: RuleCheck) -> str:
    """The figure of the check of one order with its range, as part of a sentence."""
    figure = points_of(check.difference, check.lowest, check.highest)[0]
    return (
        f"{figure} percentage points, with a range "
        f"{a_range_in_words(check.difference, check.lowest, check.highest)} that "
        f"{where_it_lies(check.lowest, check.highest)}"
    )


def simple_against_the_rule(tables: Tables) -> str | None:
    """Which of the two lies ahead by the figure of the check: the rule or the simple order."""
    by_rule = checks(tables)
    rule, simple = by_rule[THE_RULE], by_rule[THE_SIMPLE_ORDER]
    if not rule.is_known or not simple.is_known:
        return None
    of_the_rule, of_the_simple = points_of(rule.difference, simple.difference)
    if simple.difference > rule.difference:
        start = (
            f"By the figure of the check, the simple order {name_of(THE_SIMPLE_ORDER)} lies "
            f"ahead of the rule of the step: {of_the_simple} against {of_the_rule} percentage "
            "points."
        )
    elif simple.difference < rule.difference:
        start = (
            f"By the figure of the check, the rule of the step lies ahead of the simple "
            f"order {name_of(THE_SIMPLE_ORDER)}: {of_the_rule} against {of_the_simple} "
            "percentage points."
        )
    else:
        start = (
            f"By the figure of the check, the rule of the step and the simple order "
            f"{name_of(THE_SIMPLE_ORDER)} are level, at {of_the_rule} percentage points."
        )
    return (
        f"{start} All orders are tried on the same customers, and this step has no range "
        "for the gap between two orders, so nothing here says whether that gap is more "
        "than chance."
    )


def another_order_looks_better(tables: Tables) -> bool:
    """True if the rule did not pass, and the range of another order lies above zero."""
    by_rule = checks(tables)
    return not by_rule[THE_RULE].passed and any(by_rule[rule].passed for rule in OTHER_ORDERS)


NAMED_IN_ADVANCE = (
    f"The verdict of the step comes from {name_of(THE_RULE)} alone. It was named as the rule "
    "of the step before any result, and an order that is picked afterwards because it "
    "looks best was chosen on the result."
)


def other_orders_in_short(tables: Tables) -> str:
    by_rule = checks(tables)
    what_each_is = {
        X_LEARNER: "the second way of learning that the design names",
        LIKELY_TO_RESPOND: "the simple order of a shop without a test: who responds at all",
    }
    sentences = []
    for rule in OTHER_ORDERS:
        check = by_rule[rule]
        if check.is_known:
            sentences.append(
                f"For {name_of(rule)}, {what_each_is[rule]}, the figure of the check is "
                f"{figure_of_an_order(check)}."
            )
        else:
            sentences.append(
                f"For {name_of(rule)}, {what_each_is[rule]}, the figure of the check is not shown."
            )
    comparison = simple_against_the_rule(tables)
    if comparison is not None:
        sentences.append(comparison)
    if another_order_looks_better(tables):
        sentences.append(NAMED_IN_ADVANCE)
    return "**Two more orders stand next to the rule, and they decide nothing.** " + " ".join(
        sentences
    )


def within_facts_is_known(within: Row) -> bool:
    return None not in (
        within["difference"], within["difference_lowest"], within["difference_highest"]
    )  # fmt: skip


def second_looks_in_short(tables: Tables, published: Published) -> str | None:
    within = the_one_row(tables, "voucher_effect_within_facts")
    same = the_one_row(tables, "voucher_same_facts")
    sentences = []
    if within_facts_is_known(within):
        figure = points_of(
            within["difference"], within["difference_lowest"], within["difference_highest"]
        )[0]
        sentence = (
            f"Among customers who are alike in the {in_a_word(within['facts_held_fixed'])} "
            "facts that lay furthest out in step 3.1, the voucher made a difference of "
            f"{figure} percentage points, with a range "
            + a_range_in_words(
                within["difference"], within["difference_lowest"], within["difference_highest"]
            )
        )
        of_the_test = effect_of_the_test(published)
        if of_the_test is not None:
            sentence += (
                f". For all customers of the test together it is "
                f"{points_of(*of_the_test)[0]}, with a range {a_range_in_words(*of_the_test)}"
            )
        sentences.append(f"{sentence}.")
    if same["customers_sharing_their_facts"] is not None and same["customers"]:
        sentences.append(
            f"{whole(same['customers_sharing_their_facts'])} of the "
            f"{whole(same['customers'])} customers of the test, "
            f"{one_digit(same['share_of_customers_sharing_their_facts'])}, are written "
            f"exactly like at least one other customer in all {FACTS} facts."
        )
    if not sentences:
        return None
    return (
        "**Two second looks at the caution of step 3.1.** "
        + " ".join(sentences)
        + " Neither look decides anything, and no range on this page is corrected with it."
    )


def in_short(tables: Tables, published: Published) -> str:
    check = the_check(tables)
    listed = [
        verdict_in_short(tables, check),
        caution_in_short(check),
        keeps_in_short(check),
        other_orders_in_short(tables),
        second_looks_in_short(tables, published),
        "**What this proves, and what it does not.** The test is about the customers of an "
        "online shop in Southeast Asia, and the facts about them have no names. So this "
        "page proves a method: how a yes or no rule for discounts is made from a test, and "
        "how it is judged on customers that its models did not see. It says nothing about "
        f"H&M's customers, and nobody can say what kind of customer gets {A_YES}. The "
        "answer is judged for groups of customers and never for a single one. Nothing is "
        "counted in money.",
    ]
    return bullets([entry for entry in listed if entry is not None])


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def likely_outcome(published: Published) -> str:
    """What the rules said about the outcome before any result, with its figures."""
    start = "**One outcome was called likely before any result: that the test cannot tell.**"
    effect, reach = effect_of_the_test(published), reach_of_chance(published)
    needed = share_that_passes(published)
    if effect is None or reach is None:
        return (
            f"{start} The rules said so because the whole effect of the voucher is small, "
            "and the check asks whether the voucher did more in one half of the customers "
            "than in the other."
        )
    text = (
        f"{start} The whole effect of the voucher is {points_of(*effect)[0]} percentage "
        f"points ([step 3.1]({THE_READ_OUT})). The rule cuts the customers into two halves, "
        "and the check asks whether the voucher did more in the one than in the other. "
        f"Roughly, and {FROM_THE_PUBLISHED_COUNTS}: chance alone moves the difference "
        f"between two such halves by about {points(reach)} percentage points to either side."
    )
    if needed is not None:
        text += (
            f" So the check can only be passed if the half with {A_YES} carries about "
            f"{share(needed, 0)} or more of everything that the voucher did. The rules said "
            'this in advance, in rougher words ("roughly three quarters or more"). They '
            "also said that a rule which is right, but less sharp than that, ends with "
            f'"{CANNOT_TELL}", and that this would mean that the test is too small to show '
            "it."
        )
    return text


def rules_first(published: Published) -> str:
    start = (
        "Who is judged, how the test is cut into quarters, which facts a model may read, "
        "the rule of the step and its settings, the line between yes and no, the two steps "
        "of the check and every other read-out of this page were written down before a "
        "model had learned from the test and before any customer of the test had a score: "
        'on [the decisions page](decisions.md#during-stage-3), under "Step 3.2"'
    )
    if RULES_COMMIT and FIRST_TRIAL and FIRST_BUILD:
        blocks = [
            wrap(
                f"{start}, and in the code of [this commit]({REPOSITORY}/commit/{RULES_COMMIT}). "
                "After that commit the job ran and the tables were built for the first "
                f"time, in [these checks]({REPOSITORY}/actions/runs/{FIRST_TRIAL}), into "
                "the datasets that the project uses for trials. The voucher test is small, "
                "so it has no tenth of its own: the trial learned from all of it, and its "
                "tables hold what the real ones hold, or nearly so. Its log shows counts "
                "and times only, the check of the result tables prints no number, and "
                "nobody looked at those tables. Then the tables were built once in "
                f"`reporting`, in [this run]({REPOSITORY}/actions/runs/{FIRST_BUILD}). No "
                "rule, setting, line or read-out was changed because of a result."
            )
        ]
    else:
        blocks = [wrap(f"{start}.")]
    if COMMITS_BETWEEN:
        blocks.append(
            wrap(
                f"{in_a_word(len(COMMITS_BETWEEN)).capitalize()} "
                f"{'commit lies' if len(COMMITS_BETWEEN) == 1 else 'commits lie'} between "
                "the rules and that run. None of them changed a rule:"
            )
        )
        blocks.append(
            bullets(
                [
                    f"[{commit[:7]}]({REPOSITORY}/commit/{commit}): {what}"
                    for commit, what in COMMITS_BETWEEN
                ]
            )
        )
    blocks.append(wrap(likely_outcome(published)))
    if PAGE_CODE_COMMIT:
        blocks.append(
            wrap(
                "The code that writes this page was pushed before any result was printed as "
                f"well, in [this commit]({REPOSITORY}/commit/{PAGE_CODE_COMMIT}). It has a "
                "sentence for every outcome, and tests write the page from made-up tables "
                "for each of them. This paragraph was added afterwards, because a commit "
                "cannot name itself. Whatever else was changed on this page after the "
                "result was known is listed on [the decisions page](decisions.md), under "
                f'"{WHAT_HAPPENED}".'
            )
        )
    return "\n\n".join(blocks)


def how_the_rule_is_made(tables: Tables) -> str:
    run = the_one_row(tables, "voucher_rule_model")
    rows = [
        [
            "Customers of the random part, who all got their scores",
            count_or_not_shown(run["customers"]),
        ],
        ["Quarters", str(run["quarters"])],
        [
            "Customers in the smallest quarter",
            count_or_not_shown(run["customers_in_the_smallest_quarter"]),
        ],
        [
            "Customers in the largest quarter",
            count_or_not_shown(run["customers_in_the_largest_quarter"]),
        ],
        [f"Facts that a model may read, of the {FACTS}", str(run["inputs"])],
        ["Trees of a model", str(run["trees"])],
        ["Leaves of a tree, at most", str(run["leaves"])],
        ["Day of the run, in world time", day_text(run["run_on"])],
    ]
    return "\n\n".join(
        [
            wrap(
                "A rule is learned from the test and judged on the test. That is fair only "
                "if no customer is judged by a model that had seen them. This is how the "
                "step makes sure of it."
            ),
            bullets(
                [
                    "**Who is judged.** Every customer of the random part of the test, the "
                    "part in which chance decided who got a voucher. One row of the file "
                    f"counts as one customer, as in [step 3.1]({THE_READ_OUT}). The part in "
                    "which the shop chose who got a voucher is not used.",
                    f"**{in_a_word(QUARTERS).capitalize()} quarters.** A fixed draw cuts the "
                    f"test into {in_a_word(QUARTERS)} parts. It goes by the {FACTS} facts "
                    "of a customer as the file writes them, and reads neither the voucher "
                    "nor the response. Customers who are written alike share a quarter. "
                    "Each quarter is scored by models that learned from the other "
                    f"{in_a_word(QUARTERS - 1)}, so every customer gets a score, and no "
                    "score comes from a model that had seen the customer.",
                    f"**{len(INPUT_FACTS)} of the {FACTS} facts.** A model may not read the "
                    f"fact that has one value only, nor the {FACTS_THAT_DIFFERED} facts that "
                    "differ between the customers with a voucher and those without by more "
                    f"than {chance_line()} standard errors in step 3.1. Such a fact may "
                    "have been measured after the vouchers went out, and a model that "
                    "reads it would look ahead.",
                    f"**The rule of the step: {name_of(THE_RULE)}.** One model learns who "
                    "responds among the customers who got a voucher. A second one learns "
                    "who responds among the customers who got none. The score of a "
                    "customer is the chance that the first model gives them, minus the "
                    "chance that the second gives them: what a voucher adds for this "
                    "customer, as far as the two models can tell. Every model is LightGBM "
                    f"with settings that were fixed in advance: {TREES} trees, {LEAVES} "
                    f"leaves, a learning rate of {LEARNING_RATE}, at least {SMALLEST_LEAF} "
                    f"customers in a leaf, {SHARE_OF_ROWS_PER_TREE} of the rows and "
                    f"{SHARE_OF_INPUTS_PER_TREE} of the inputs for each tree, and the seed "
                    f"{SEED}. Nothing is tuned, and no model is chosen among candidates.",
                    "**The answer.** Inside each quarter the customers stand in the order "
                    f"of their score, the highest first, and are cut into {as_a_word(TENTHS)} "
                    f'tenths by place. The answer is yes, "{ANSWERS[YES]}", in the tenths 1 '
                    f'to {TENTHS_WITH_A_YES}, and no, "{ANSWERS[NO]}", in the others. In '
                    "this shop a discount is a voucher. The answer is never a percentage "
                    "and never an amount.",
                    f"**Two more orders, which decide nothing.** {name_of(X_LEARNER)} is "
                    "the second way of learning that the design names: it starts from the "
                    "two models and lets two more learn what each customer did, minus what "
                    f"the model of the other group expects of them. "
                    f"{name_of(LIKELY_TO_RESPOND)} is one model of who responds at all, "
                    "whether they got a voucher or not. It says nothing about what a "
                    "voucher adds, and it is what a shop without a test would go by. Both "
                    "get the same answer, the same tables and the same figures as the rule.",
                ]
            ),
            table(["The run of the job", ""], rows),
            wrap(
                f"The scores are an order and no chance: the {in_a_word(QUARTERS)} quarters "
                f"are scored by {in_a_word(QUARTERS)} sets of models, so a customer is only "
                "ever set against the other customers of their own quarter."
            ),
            sources("voucher_rule_model"),
        ]
    )


def figure_or_not(check: RuleCheck, value: float | None, as_text) -> str:
    """A figure of the check in a table: "not shown" if hidden, blank if there is none."""
    return cell(value, as_text, nothing_to_count=check.customers is not None)


def name_in_a_table(rule: int) -> str:
    return f"{RULES[rule]}: the rule of the step" if rule == THE_RULE else RULES[rule]


def other_orders_and_chance(tables: Tables) -> str | None:
    """Whether the answers of the two other orders hang together with the voucher."""
    by_rule = checks(tables)
    known = [rule for rule in OTHER_ORDERS if by_rule[rule].is_known]
    if not known:
        return None
    beyond = [rule for rule in known if by_rule[rule].beyond_chance]
    within = [rule for rule in known if rule not in beyond]
    sentences = []
    if within:
        sentences.append(
            f"For {in_words([name_of(rule) for rule in within])} the two shares lie within "
            f"{chance_line()} standard errors of each other."
        )
    if beyond:
        sentences.append(
            f"For {in_words([name_of(rule) for rule in beyond])} they lie further apart "
            "than that, so the figures of "
            f"{'that order' if len(beyond) == 1 else 'those orders'} are less sure as well."
        )
    return " ".join(sentences)


def step_one(tables: Tables) -> str:
    by_rule = checks(tables)
    check = by_rule[THE_RULE]
    rows = [
        [
            name_in_a_table(rule),
            figure_or_not(one, one.yes_among_with, percent),
            figure_or_not(one, one.yes_among_without, percent),
            figure_or_not(one, one.standardised_difference, standardised),
            figure_or_not(one, one.in_standard_errors, with_a_sign),
        ]
        for rule, one in by_rule.items()
    ]
    blocks = [
        wrap(
            "Chance decided who got a voucher, long before any rule. The answer of the rule "
            "comes from facts about a customer alone. So the share of customers with "
            f"{A_YES} should be the same among the customers with a voucher and among those "
            "without, apart from chance. If it is not, the customers with a yes who got a "
            "voucher differ from the customers with a yes who got none in more than the "
            "voucher, and their difference is no longer the work of the voucher alone. "
            f"Leaving out the {FACTS_THAT_DIFFERED} facts that differed in step 3.1 is meant "
            "to prevent that, and this step shows whether it did."
        ),
        table(
            [
                "Order",
                "Share with a yes among the customers with a voucher",
                "Share with a yes among those without",
                "Standardised difference",
                "Difference in standard errors",
            ],
            rows,
        ),
    ]
    if check.is_known:
        spread = math.sqrt(
            (
                check.yes_among_with * (1 - check.yes_among_with)
                + check.yes_among_without * (1 - check.yes_among_without)
            )
            / 2
        )
        blocks.append(
            wrap(
                f"The line of the check is {BALANCE_LINE} in either direction, measured as "
                "in step 3.1: the difference of the two shares, divided by how far such a "
                "share spreads. Here the line is crossed if the two shares lie more than "
                f"about {points(BALANCE_LINE * spread, 1)} percentage points apart. For the "
                f"rule of the step the measure is {standardised(check.standardised_difference)}."
            )
        )
        if check.alike:
            blocks.append(
                wrap(
                    "**Step one: the line is not crossed. The answer of the rule does not "
                    "hang together with who got a voucher beyond the line.**"
                )
            )
        else:
            blocks.append(
                wrap(
                    f"**Step one fails: the line is crossed. {NOT_ALIKE}.** The figures "
                    "further down are shown all the same. No difference among them is "
                    "called a finding about the rule, and the owner of the project is "
                    "asked how to go on."
                )
            )
        second = (
            "The last column has a rule of its own, fixed before the result. With so many "
            f"customers the line of {BALANCE_LINE} is far away, so it catches a rule that "
            "is broken and not one that is doubtful. The last column does that: it is the "
            "difference of the two shares, divided by its standard error, and chance "
            f"alone keeps it within {chance_line()} in {CONFIDENCE} of 100 draws. For the "
            f"rule of the step it is {in_standard_errors(check.in_standard_errors)} "
            "standard errors"
        )
        if check.beyond_chance:
            blocks.append(wrap(f"{second}, which is beyond that."))
            if check.needs_a_caution:
                blocks.append(wrap(f"**So a caution is written.** {caution_in_words(check)}"))
        else:
            blocks.append(wrap(f"{second}, which is within that. So no caution is written."))
    else:
        blocks.append(
            wrap(
                "The figures of step one cannot be read for the rule of the step: a group "
                f"that they need has 1 to {SMALLEST_GROUP - 1} customers, or nobody is in "
                f"it. **{CANNOT_SAY}.**"
            )
        )
    others = other_orders_and_chance(tables)
    if others is not None:
        blocks.append(wrap(others))
    blocks.append(sources("voucher_rule_check"))
    return "\n\n".join(blocks)


def range_of_a_share(lowest: float | None, highest: float | None) -> str:
    if lowest is None or highest is None:
        return ""
    return f"{percent(lowest)} to {percent(highest)}"


def effect_of_an_answer(answer: int, group: Answer) -> str | None:
    """What a voucher did for the customers with one answer, in a sentence."""
    if not has_a_difference(group):
        return None
    figure = points_of(group.difference, group.difference_lowest, group.difference_highest)[0]
    return (
        f"For the customers with {IN_A_SENTENCE[answer]} the difference is {figure} "
        "percentage points, and its range runs "
        f"{a_range_in_words(group.difference, group.difference_lowest, group.difference_highest)}"
        f": it {where_it_lies(group.difference_lowest, group.difference_highest)}."
    )


def how_the_two_answers_are_read(check: RuleCheck) -> str:
    """What the difference inside an answer stands for, by what step one found.

    Mended after the first reading of the real page. The page had said for every outcome
    that the voucher "has nothing to do with the answer". Step one of the check asks
    exactly that, and where it finds that the two hang together, the sentence was wrong.
    So the sentence now follows step one. Where step one finds nothing beyond chance, or
    cannot be worked out, the words are the ones that were pushed before the result.
    """
    start = (
        f"The rule {name_of(THE_RULE)} says yes to the upper half of each quarter and no "
        "to the lower half. Whether a customer really got a voucher was decided by chance"
    )
    if check.is_known and not check.alike:
        return (
            f"{start}, so it should have nothing to do with the answer. Step one found "
            "that the two hang together beyond the line. Each answer still holds "
            "customers who got a voucher and customers who got none, and the tables show "
            "the difference between their shares who responded. But that difference "
            "cannot be read as what a voucher did for the customers with that answer."
        )
    if check.beyond_chance:
        return (
            f"{start}, so it should have nothing to do with the answer. Step one found "
            "that the two hang together by more than chance gives, though by less than "
            "the line. Each answer holds customers who got a voucher and customers who "
            "got none, and the difference between their shares who responded is read as "
            "what a voucher did for the customers with that answer. The caution of step "
            "one goes with that reading."
        )
    return (
        f"{start}, and has nothing to do with the answer. So each answer holds customers "
        "who got a voucher and customers who got none, and the difference between "
        "their shares who responded is what a voucher did for the customers with that "
        "answer."
    )


def the_two_answers(tables: Tables) -> str:
    groups = dict(zip(ANSWERS, the_two_answers_of(tables, THE_RULE), strict=True))
    counts, shares = [], []
    for answer, group in groups.items():
        counts.append(
            [
                f"{'Yes' if answer == YES else 'No'}: {ANSWERS[answer]}",
                count_or_not_shown(group.customers),
                count_or_not_shown(group.with_voucher),
                count_or_not_shown(group.with_voucher_responded),
                count_or_not_shown(group.without_voucher),
                count_or_not_shown(group.without_voucher_responded),
            ]
        )
        hidden = not group.is_shown
        shares.append(
            [
                "Yes" if answer == YES else "No",
                cell(group.share_with, percent, nothing_to_count=not hidden),
                NOT_SHOWN
                if hidden
                else range_of_a_share(group.share_with_lowest, group.share_with_highest),
                cell(group.share_without, percent, nothing_to_count=not hidden),
                NOT_SHOWN
                if hidden
                else range_of_a_share(group.share_without_lowest, group.share_without_highest),
                cell(
                    group.difference,
                    lambda value, group=group: points_of(
                        value, group.difference_lowest, group.difference_highest
                    )[0],
                    nothing_to_count=not hidden,
                ),
                NOT_SHOWN
                if hidden
                else range_in_a_cell(
                    group.difference, group.difference_lowest, group.difference_highest
                ),
            ]
        )
    blocks = [
        wrap(how_the_two_answers_are_read(the_check(tables))),
        table(
            [
                "Answer of the rule",
                "Customers",
                "Of them with a voucher",
                "Of those responded",
                "Without a voucher",
                "Of those responded",
            ],
            counts,
        ),
        table(
            [
                "Answer",
                "Responded with a voucher",
                f"Range ({CONFIDENCE} percent)",
                "Responded without",
                f"Range ({CONFIDENCE} percent)",
                "Difference in points",
                f"Range ({CONFIDENCE} percent)",
            ],
            shares,
        ),
        picture(
            "the_voucher_by_answer",
            "Two rows on a scale of percentage points that holds zero: what a voucher did "
            "for the customers with a yes and for the customers with a no. Each is a dot on "
            "a line, which is its range. A dashed line stands at zero.",
        ),
    ]
    in_words_of_each = [
        sentence
        for sentence in (effect_of_an_answer(answer, group) for answer, group in groups.items())
        if sentence is not None
    ]
    if in_words_of_each:
        blocks.append(
            wrap(
                " ".join(in_words_of_each)
                + " The ranges are the ones of step 3.1: Wilson's for a share and "
                "Newcombe's for a difference. They take every row of the file for a "
                "customer of their own."
            )
        )
    blocks.append(sources("voucher_rule"))
    return "\n\n".join(blocks)


def second_step_in_words(check: RuleCheck) -> str:
    """What step two of the check says, in bold."""
    verdict = check.verdict
    if verdict == FINDS:
        return f"**Step two: the whole range lies above zero. {FINDS}.**"
    if verdict == WRONG_WAY:
        return (
            f"**Step two: the whole range lies below zero. {WRONG_WAY}.** The voucher did "
            "more for the customers to whom the rule says no. A rule that is turned round "
            "afterwards would be a new rule, chosen on the result."
        )
    if verdict == CANNOT_TELL:
        return (
            f"**Step two: the range holds zero. {CANNOT_TELL}.** That is not the same as "
            '"the rule does not work". A test can be too small to show what a rule does, '
            "and the rules of the step had said in advance that this one is small for the "
            "question."
        )
    # Step one failed. The range is read all the same, and nothing is built on it.
    return (
        "**Step two is not read as a finding about the rule.** The range "
        f"{where_it_lies(check.lowest, check.highest)}. But step one failed, so the "
        "difference can come from how the customers with a voucher and those without "
        "differ inside an answer, and no range can repair that."
    )


def step_two(tables: Tables) -> str:
    check = the_check(tables)
    blocks = [
        wrap(
            "The figure of the check is the difference of the two differences: what a "
            f"voucher did for the customers with {A_YES}, minus what it did for the "
            f"customers with {A_NO}. If the rule were a random choice, the voucher would do "
            "the same in both halves, apart from chance, and the figure would lie around "
            "zero. Its range puts the two ranges of the last table together by squaring "
            "and adding, the way Newcombe's range itself puts the ranges of two shares "
            "together. The rule was set in advance: the rule finds the customers for whom "
            f"a voucher does more if the whole {CONFIDENCE} percent range lies above zero."
        )
    ]
    known = None not in (check.difference, check.lowest, check.highest)
    if known:
        blocks.append(
            wrap(
                f"The figure is {points_of(check.difference, check.lowest, check.highest)[0]} "
                "percentage points. Its range runs "
                f"{a_range_in_words(check.difference, check.lowest, check.highest)}."
            )
        )
    else:
        blocks.append(
            wrap(
                "The figure is not shown: it needs a figure that rests on a count of 1 to "
                f"{SMALLEST_GROUP - 1} customers, or on a group that nobody is in."
            )
        )
    blocks.append(
        picture(
            "yes_against_no",
            "Three rows on a scale of percentage points that holds zero, one for each "
            "order of the customers: what a voucher did with a yes minus what it did with a "
            "no. Each is a dot on a line, which is its range. A dashed line stands at zero, "
            "where a voucher does the same with a yes and with a no.",
        )
    )
    if check.verdict == CANNOT_SAY:
        blocks.append(wrap(f"**{CANNOT_SAY}.** The check has no figures to be read from."))
    else:
        blocks.append(wrap(second_step_in_words(check)))
        if check.needs_a_caution:
            blocks.append(
                wrap(
                    "The caution of step one goes with this verdict: the answer hangs "
                    "together with who got a voucher by more than chance gives, though by "
                    "less than the line."
                )
            )
    blocks.append(
        wrap(
            "The chart shows the two other orders as well. They are read in their own part "
            "further down, and they decide nothing."
        )
    )
    blocks.append(sources("voucher_rule_check"))
    return "\n\n".join(blocks)


def in_customers(check: RuleCheck) -> str:
    """What the rule saves and loses for every 1,000 customers, in a sentence."""
    saved = 1000 * check.vouchers_saved
    for_all, with_the_rule = check.responding_with_vouchers_for_all, check.responding_with_the_rule
    lost = 1000 * (for_all - with_the_rule)
    # Two shares that are the same figure can differ in their last digits.
    if close(for_all, with_the_rule):
        change = "and as many responses come in"
    elif lost > 0:
        change = f"and {lost:.1f} responses fewer come in"
    else:
        change = f"and {-lost:.1f} responses more come in"
    return (
        "Said in customers and not in shares: for every 1,000 customers of the test the rule "
        f"hands out {saved:.0f} vouchers fewer than a voucher for everybody, {change}."
    )


def extra_in_words(tables: Tables, check: RuleCheck) -> list[str]:
    """The paragraphs on the extra responses kept, the figure that does not flatter a rule."""
    for_all, with_the_rule, none = (
        check.responding_with_vouchers_for_all,
        check.responding_with_the_rule,
        check.responding_with_no_vouchers,
    )
    without_any = none / for_all
    start = (
        f"{one_digit(without_any)} of the responses come without any voucher: the last row "
        "divided by the first."
    )
    if most_respond_anyway(check):
        start = (
            f"The responses kept flatter every rule. {start} So even a rule that gives "
            "nobody a voucher keeps that much."
        )
    extra = check.extra_responses_kept
    if extra is None:
        return [
            wrap(
                f"{start} In this test a voucher for everybody brings no more responses "
                "than no vouchers at all, so there are no extra responses of which a rule "
                "could keep a share."
            )
        ]
    added_by_all, added_by_the_rule = points_of(for_all - none, with_the_rule - none)
    text = (
        f"{start} The page shows the extra responses kept as well, which count only what "
        f"vouchers add. A voucher for everybody adds {added_by_all} percentage points to no "
        "vouchers at all. The rule adds "
        f"{added_by_the_rule} points, which is {one_digit(extra)} of that."
    )
    yes, no = the_two_answers_of(tables, THE_RULE)
    if more_than_all(extra):
        holds(no.difference < 0, "among the customers with a no, the voucher lowered the response")
        text += (
            f" That is more than all of it: among the customers with {A_NO}, fewer "
            "responded with a voucher than without one."
        )
    elif less_than_nothing(extra):
        holds(yes.difference < 0, "among the customers with a yes, the voucher lowered it")
        text += (
            f" That is less than nothing: among the customers with {A_YES}, fewer responded "
            "with a voucher than without one."
        )
    by_chance = share_with_a_yes(check)
    if check.difference is not None:
        holds(
            (extra > by_chance) == (check.difference > 0) or close(extra, by_chance),
            "the rule keeps more than customers picked by chance exactly if the voucher did "
            "more with a yes than with a no",
        )
    if read_the_same(extra, by_chance):
        compared = "The rule keeps as much as that, to the one digit that this page shows."
    else:
        compared = (
            f"The rule keeps {'more' if extra > by_chance else 'less'} than that. "
            f"{what_the_check_says_of_the_gap(check)}"
        )
    return [
        wrap(text),
        wrap(
            "Customers picked by chance would keep as large a share of the extra responses "
            f"as their share of all customers, on average: {one_digit(by_chance)}. {compared}"
        ),
    ]


def saves_and_keeps(tables: Tables) -> str:
    check = the_check(tables)
    chart = picture(
        "three_ways_to_hand_out_vouchers",
        "Three rows on a scale that starts at zero: the share of all customers of the test "
        "who respond if everybody gets a voucher, if only the customers with a yes get one, "
        "and if nobody gets one.",
    )
    blocks = [
        wrap(
            "The design asks what the rule keeps and what it saves, against a voucher for "
            "everybody. The test lets three ways of handing out vouchers be set next to "
            "each other. Each is the share of all customers of the test who respond, worked "
            "out from the two answers of the last part."
        ),
        bullets(
            [
                "**A voucher for everybody.** The customers of each answer respond as those "
                "of them did who got a voucher.",
                f"**The rule.** The customers with {A_YES} respond as those of them did who "
                f"got a voucher, and the customers with {A_NO} as those of them did who got "
                "none.",
                "**No vouchers.** The customers of each answer respond as those of them did "
                "who got none.",
            ]
        ),
    ]
    if not keeps_are_known(check):
        blocks += [
            wrap(
                "These figures are not shown: a figure that they need is missing. It rests "
                f"on a count of 1 to {SMALLEST_GROUP - 1} customers or on a group that nobody "
                "is in, or nobody at all responded with a voucher."
            ),
            chart,
            sources("voucher_rule_check"),
        ]
        return "\n\n".join(blocks)
    rows = [
        [
            "A voucher for everybody",
            one_digit(1.0),
            percent(check.responding_with_vouchers_for_all),
        ],
        [
            "The rule: a voucher only with a yes",
            one_digit(share_with_a_yes(check)),
            percent(check.responding_with_the_rule),
        ],
        ["No vouchers", one_digit(0.0), percent(check.responding_with_no_vouchers)],
    ]
    blocks += [
        table(
            [
                "Who gets a voucher",
                "Share of the customers who get one",
                "Share of all customers who respond",
            ],
            rows,
        ),
        chart,
        wrap(
            f"The rule saves {one_digit(check.vouchers_saved)} of the vouchers: the customers "
            f"with {A_NO}, as a share of all customers. It keeps "
            f"{one_digit(check.responses_kept)} of the responses: the second row divided by "
            f"the first. {in_customers(check)}"
        ),
        *extra_in_words(tables, check),
        wrap(
            "None of these figures has a range of its own. They are built from the two "
            "differences of the last part and are no more sure than those."
        ),
        sources("voucher_rule_check"),
    ]
    return "\n\n".join(blocks)


def a_difference_in_cells(figure: tuple[float, float, float] | None, hidden: bool) -> list[str]:
    """A difference and its range, as two cells of a table."""
    if hidden:
        return [NOT_SHOWN, NOT_SHOWN]
    if figure is None:
        return ["", ""]
    return [points_of(*figure)[0], range_in_a_cell(*figure)]


def ranges_that_hold_zero(figures: Sequence[tuple[float, float, float] | None]) -> str | None:
    """How many of the ranges of the tenths hold zero, in a sentence."""
    known = [figure for figure in figures if figure is not None]
    if not known:
        return None
    holding = sum(1 for _, lowest, highest in known if lowest <= 0 <= highest)
    return (
        f"Of the {as_a_word(len(known))} ranges, {as_a_word(holding)} "
        f"{'holds' if holding == 1 else 'hold'} zero."
    )


def table_of_the_lines(of_the_rule: Sequence[Line]) -> str:
    rows = [
        [
            f"{line.tenths_with_a_yes}: the line of the check"
            if line.tenths_with_a_yes == TENTHS_WITH_A_YES
            else str(line.tenths_with_a_yes),
            one_digit(line.vouchers_saved),
            percent(line.responding_with_the_line),
            cell(line.responses_kept, one_digit, nothing_to_count=True),
            cell(line.extra_responses_kept, one_digit, nothing_to_count=True),
            one_digit(1 - line.vouchers_saved),
        ]
        for line in of_the_rule
    ]
    return table(
        [
            "Yes for the first ... tenths",
            "Vouchers saved",
            "Share of all customers who respond",
            "Responses kept",
            "Extra responses kept",
            "Customers picked by chance would keep",
        ],
        rows,
    )


def beyond_all_or_nothing(of_the_rule: Sequence[Line]) -> str | None:
    """How to read a line that keeps more than all, or less than nothing, if there is one.

    A line keeps more than 100 percent exactly if fewer of the customers below it responded
    with a voucher than without one, and less than nothing of the extra responses exactly
    if that is so for the customers above it. Both are tested before the sentence is
    written.
    """
    above = [
        line
        for line in of_the_rule
        if any(
            kept is not None and more_than_all(kept)
            for kept in (line.responses_kept, line.extra_responses_kept)
        )
    ]
    below = [
        line
        for line in of_the_rule
        if line.extra_responses_kept is not None and less_than_nothing(line.extra_responses_kept)
    ]
    sentences = []
    if above:
        holds(
            all(line.difference_with_a_no < 0 for line in above),
            "below a line that keeps more than all, fewer responded with a voucher",
        )
        sentences.append(
            "Where the table shows more than 100%, fewer of the customers below that line "
            "responded with a voucher than without one, all of them taken together. Leaving "
            "them out then brings in more responses than a voucher for everybody does."
        )
    if below:
        holds(
            all(line.difference_with_a_yes < 0 for line in below),
            "above a line that keeps less than nothing, fewer responded with a voucher",
        )
        sentences.append(
            "Where the table shows a share below zero, fewer of the customers above that "
            "line responded with a voucher than without one, all of them taken together."
        )
    if not sentences:
        return None
    sentences.append(
        "Such a difference can come from chance alone. No figure of this table has a range, "
        "and this page draws no conclusion from a single line."
    )
    return " ".join(sentences)


def the_tenths(tables: Tables) -> str:
    by_tenth = tenths(tables)
    groups = [by_tenth[THE_RULE, tenth] for tenth in range(1, TENTHS + 1)]
    figures = [difference_in(group) for group in groups]
    rows = [
        [
            str(tenth),
            "Yes" if ANSWER_OF_A_TENTH[tenth] == YES else "No",
            count_or_not_shown(group.customers),
            cell(group.share_with, percent, nothing_to_count=group.is_shown),
            cell(group.share_without, percent, nothing_to_count=group.is_shown),
            *a_difference_in_cells(figure, hidden=not group.is_shown),
        ]
        for tenth, (group, figure) in enumerate(zip(groups, figures, strict=True), start=1)
    ]
    blocks = [
        wrap(
            "The half is a line for the check. Where the line between yes and no lies in a "
            "shop is left to the owner of the project by the design, from numbers that show "
            "vouchers saved against responses kept. This part holds those numbers: the "
            f"customers of the test tenth by tenth, in the order of the rule "
            f"{name_of(THE_RULE)}, and what each of the {in_a_word(TENTHS - 1)} possible "
            "lines would save and keep. Tenth 1 holds the customers with the highest scores "
            "of each quarter."
        ),
        table(
            [
                "Tenth",
                "Answer at the half",
                "Customers",
                "Responded with a voucher",
                "Responded without",
                "Difference in points",
                f"Range ({CONFIDENCE} percent)",
            ],
            rows,
            words=2,
        ),
        picture(
            "the_voucher_by_tenth",
            "Ten rows on a scale of percentage points that holds zero, one for each tenth "
            "of the order of the rule: what a voucher did in that tenth. Each is a dot on a "
            "line, which is its range. A dashed line stands at zero, and a thin line "
            "divides the tenths with a yes from those with a no.",
        ),
    ]
    holding = ranges_that_hold_zero(figures)
    blocks.append(
        wrap(
            ("" if holding is None else f"{holding} ")
            + "A single tenth is a small test of its own, so its difference moves a lot by "
            "chance, and this page draws no conclusion from a single tenth. The ranges of "
            "the tenths are worked out by this page from the counts of the table, with the "
            "formula of step 3.1."
        )
    )
    of_the_rule = lines(tables, THE_RULE)
    blocks.append(
        wrap(
            "**What each line would save and keep.** A line says yes to the first so many "
            "tenths of each quarter and no to the others. Its figures are worked out as "
            "those of the rule are: the customers above the line are taken together, and so "
            "are those below it."
        )
    )
    if of_the_rule:
        blocks.append(table_of_the_lines(of_the_rule))
        how_to_read = beyond_all_or_nothing(of_the_rule)
        if how_to_read is not None:
            blocks.append(wrap(how_to_read))
    else:
        blocks.append(
            wrap(
                "The table of the lines is not shown: a tenth of the order is not shown or "
                "holds nobody to compare, and every line needs every tenth. A count that "
                "the tables leave empty is never worked out from the others."
            )
        )
    blocks += [
        picture(
            "what_each_line_keeps",
            "A line chart. From left to right the share of the customers who get a voucher, "
            "from none to all, the highest scores first. Upwards the share of the extra "
            "responses that is kept. One line is the rule of the step and one the simple "
            "order by who responds at all. A dashed straight line shows customers picked "
            "by chance.",
        ),
        wrap(
            "**A line that is picked from this table was chosen on the customers on whom it "
            "is shown.** Its figures then look better than a new test would find them. The "
            "check of this step is made at the half and nowhere else, because the half was "
            "written down before any result. If the owner of the project moves the line, "
            "this page names the day, and the verdict stays the one of the half."
        ),
        sources("voucher_rule_by_tenth"),
    ]
    return "\n\n".join(blocks)


def figures_of_an_order(check: RuleCheck) -> list[str]:
    """The cells of one order in the table of the three orders."""
    digits = digits_for(
        check.difference_with_a_yes,
        check.difference_with_a_no,
        check.difference,
        check.lowest,
        check.highest,
    )

    def in_points(value: float) -> str:
        return points(value, digits)

    return [
        figure_or_not(check, check.difference_with_a_yes, in_points),
        figure_or_not(check, check.difference_with_a_no, in_points),
        figure_or_not(check, check.difference, in_points),
        NOT_SHOWN
        if check.customers is None
        else range_in_a_cell(check.difference, check.lowest, check.highest),
        figure_or_not(check, check.extra_responses_kept, one_digit),
    ]


def first_and_last_tenth(tables: Tables, rule: int) -> tuple[float, float] | None:
    """The share who responded without a voucher in the first and in the last tenth."""
    by_tenth = tenths(tables)
    first, last = by_tenth[rule, 1].share_without, by_tenth[rule, TENTHS].share_without
    return None if first is None or last is None else (first, last)


def who_responds_anyway(tables: Tables) -> str | None:
    """How far each order sorts the customers by who responds without a voucher.

    The last sentence was mended after the first reading of the real page. It had said
    that an order by who responds "says where the responses are, and not where a voucher
    adds one". That is what such an order is made for, and not what a test has to find:
    the figure of the check of that order is what the test says. So the sentence now says
    what the order is made for and sends the reader to that figure, where it is shown.
    """
    simple, rule = (
        first_and_last_tenth(tables, THE_SIMPLE_ORDER),
        first_and_last_tenth(tables, THE_RULE),
    )
    if simple is None or rule is None:
        return None
    made_for = (
        "An order by who responds is made to say where the responses are, and not where a "
        "voucher adds one."
    )
    if checks(tables)[THE_SIMPLE_ORDER].is_known:
        made_for += (
            " Whether the two go together in this test is what its figure of the check "
            "says, in the table above."
        )
    return (
        f"One more thing can be read from the tenths: how far an order sorts the customers "
        f"by who responds anyway. In the first tenth of {name_of(THE_SIMPLE_ORDER)}, "
        f"{percent(simple[0])} of the customers without a voucher responded, and in its "
        f"last tenth {percent(simple[1])}. For the rule of the step the two shares are "
        f"{percent(rule[0])} and {percent(rule[1])}. {made_for}"
    )


def the_other_orders(tables: Tables) -> str:
    by_rule = checks(tables)
    by_tenth = tenths(tables)
    rows = [[name_in_a_table(rule), *figures_of_an_order(check)] for rule, check in by_rule.items()]
    of_the_tenths = []
    for tenth in range(1, TENTHS + 1):
        cells = [str(tenth)]
        for rule in RULES:
            group = by_tenth[rule, tenth]
            cells.append(a_difference_in_cells(difference_in(group), hidden=not group.is_shown)[0])
        of_the_tenths.append(cells)
    sentences = []
    for rule in OTHER_ORDERS:
        check = by_rule[rule]
        if check.is_known:
            sentences.append(
                f"For {name_of(rule)} the figure of the check is {figure_of_an_order(check)}."
            )
        else:
            sentences.append(f"For {name_of(rule)} the figure of the check is not shown.")
    comparison = simple_against_the_rule(tables)
    if comparison is not None:
        sentences.append(comparison)
    blocks = [
        wrap(
            f"Two more orders of the customers were made next to the rule. "
            f"{name_of(X_LEARNER)} is the second way of learning that the design names. "
            f"{name_of(LIKELY_TO_RESPOND)} is the simple thing that the rule is set against: "
            "a shop without a test would give its vouchers to the customers who respond "
            "most. Each order gets the same answer, yes for the upper half of each quarter, "
            "and the same figures. They decide nothing."
        ),
        table(
            [
                "Order",
                "What a voucher did with a yes",
                "With a no",
                "Yes minus no",
                f"Range ({CONFIDENCE} percent)",
                "Extra responses kept",
            ],
            rows,
        ),
        wrap(
            "The first four columns of figures are in percentage points. The last column is "
            "a share of the extra responses that a voucher for everybody brings, and "
            "customers picked by chance would keep about half."
        ),
        wrap(" ".join(sentences)),
        wrap(NAMED_IN_ADVANCE),
        wrap(
            "**Tenth by tenth.** What a voucher did in each tenth of each order, in "
            "percentage points. The ranges of single tenths are wide for every order, as "
            "the chart of the last part shows for the rule."
        ),
        table(["Tenth", *(RULES[rule] for rule in RULES)], of_the_tenths),
    ]
    anyway = who_responds_anyway(tables)
    if anyway is not None:
        blocks.append(wrap(anyway))
    blocks.append(sources("voucher_rule_check", "voucher_rule_by_tenth"))
    return "\n\n".join(blocks)


def names_of_the_facts_held_fixed() -> str:
    return in_words([f"`f{number}`" for number in FACTS_HELD_FIXED])


def the_second_reading(tables: Tables, published: Published) -> list[str]:
    """The effect of the voucher among customers who are alike in the facts furthest out."""
    within = the_one_row(tables, "voucher_effect_within_facts")
    of_the_test = effect_of_the_test(published)
    known = within_facts_is_known(within)
    inside = (
        (within["difference"], within["difference_lowest"], within["difference_highest"])
        if known
        else None
    )
    rows = [
        [
            f"All customers of the test, as [step 3.1]({THE_READ_OUT}) read it out",
            *a_difference_in_cells(of_the_test, hidden=False),
        ],
        [
            f"Customers who are alike in {names_of_the_facts_held_fixed()}",
            *a_difference_in_cells(inside, hidden=False),
        ],
    ]
    left_out = within["customers_left_out"]
    if left_out is None:
        about_the_rest = (
            "How many customers stand in a combination that cannot be compared is not shown."
        )
    elif left_out == 0:
        about_the_rest = "No customer stands in a combination that cannot be compared."
    else:
        about_the_rest = (
            f"{whole(left_out)} customers stand in a combination that cannot be compared, "
            "and they are left out."
        )
    blocks = [
        wrap(
            "**The second reading: the two groups were not alike before the vouchers went "
            "out.** Then a part of the difference between them is not the work of the "
            "voucher. So the effect of the voucher is worked out a second time, among "
            f"customers who are alike in {names_of_the_facts_held_fixed()}: the facts that "
            "lay further from zero in step 3.1 than chance leaves even the furthest fact. "
            "The customers are put into cells, one for each combination of values of those "
            "facts. Inside a cell the customers with a voucher and those without are alike "
            "in them. The effect is worked out in each cell, and the cells are put "
            "together, each weighted with its customers."
        ),
        table(
            ["The effect of the voucher", "Difference in points", f"Range ({CONFIDENCE} percent)"],
            rows,
        ),
        picture(
            "the_effect_two_ways",
            "Two rows on a scale of percentage points that holds zero: the effect of the "
            "voucher among all customers of the test, and among customers who are alike in "
            f"{in_a_word(len(FACTS_HELD_FIXED))} facts. Each is a dot on a line, which is its "
            "range. A dashed line stands at zero.",
        ),
        wrap(
            f"The {in_a_word(len(FACTS_HELD_FIXED))} facts take {within['cells']} "
            f"{'combination' if within['cells'] == 1 else 'combinations'} of values among "
            f"the customers of the test, and {within['cells_compared']} of them hold both "
            f"customers with a voucher and customers without. {about_the_rest}"
        ),
    ]
    if known and of_the_test is not None:
        both = (
            "Both ranges lie above zero."
            if of_the_test[1] > 0 and inside[1] > 0
            else f"The range of the first figure {where_it_lies(of_the_test[1], of_the_test[2])}, "
            f"and the range of the second {where_it_lies(inside[1], inside[2])}."
        )
        blocks.append(wrap(both))
    blocks.append(
        wrap(
            "How to read the second figure was written down before it was known. If the "
            "facts were known before the vouchers went out, it compares like with like and "
            "is the fairer of the two. If they were measured afterwards, the voucher "
            "itself may have moved them, and holding them fixed can take away a part of "
            "what the voucher did, or add to it. The files do not say which is the case. "
            "So the two figures stand next to each other, and this page does not say which "
            "is right. No figure of step 3.1 is changed."
        )
    )
    return blocks


def the_third_reading(tables: Tables) -> list[str]:
    """How many customers of the test are written alike in every fact."""
    same = the_one_row(tables, "voucher_same_facts")
    nobody = same["customers"] == 0
    rows = [
        ["Customers of the random part", count_or_not_shown(same["customers"])],
        [f"Different sets of {FACTS} facts among them", count_or_not_shown(same["sets_of_facts"])],
        [
            "Sets that stand in two or more rows",
            count_or_not_shown(same["sets_of_facts_shared"]),
        ],
        [
            "Customers who are written like at least one other customer",
            count_or_not_shown(same["customers_sharing_their_facts"]),
        ],
        [
            "The same as a share of all customers",
            cell(
                same["share_of_customers_sharing_their_facts"],
                one_digit,
                nothing_to_count=nobody,
            ),
        ],
        [
            "Of them: in a set that holds both a customer with a voucher and one without",
            count_or_not_shown(same["customers_in_sets_with_both_groups"]),
        ],
        [
            "Of them: in a set of ten or more customers",
            count_or_not_shown(same["customers_in_sets_of_ten_or_more"]),
        ],
    ]
    return [
        wrap(
            "**The third reading: one customer of the shop stands in several rows.** Then "
            "every range of step 3.1 and of this page is too narrow, because the ranges "
            "take every row for a customer of their own. The authors do not say whether "
            f"that happens. One count says something about it: the rows that are alike in "
            f"all {FACTS} facts."
        ),
        table(["Written alike", ""], rows),
        wrap(
            "What these counts can say was written down before they were made. If few rows "
            "are alike, nothing in the files speaks for the third reading, though rows of "
            "one customer that differ in a single fact would stay unseen. If many are "
            f"alike, they can be one customer in several rows, or different customers whom "
            f"{FACTS} facts cannot tell apart. If the rows of a set were one customer with "
            "one draw, no set would hold both a customer with a voucher and one without. "
            "This page gives the counts and corrects no range with them."
        ),
        wrap(
            "One thing this step did about it all the same: the quarter of a customer "
            "follows from their facts. So rows that are written alike are never split "
            "between the customers that a model learns from and the customers that it "
            "scores."
        ),
    ]


def second_looks(tables: Tables, published: Published) -> str:
    blocks = [
        wrap(
            f"[Step 3.1]({THE_READ_OUT}) found that the voucher raised the response, and a "
            "caution with it: a few facts differ between the customers with a voucher and "
            "those without by more than chance explains. Three readings were left, and the "
            "files cannot tell them apart. This step was asked to say how it deals with "
            "each."
        ),
        wrap(
            "**The first reading: such a fact was measured after the vouchers went out.** "
            "Then a model that reads it looks ahead. So no model of this step reads one: "
            f"the {FACTS_LEFT_OUT} facts that are left out are the one with a single value and "
            f"every fact that differed by more than {chance_line()} standard errors. Chance "
            "alone puts a few facts there, so a few harmless ones are left out as well. The "
            "price is a model that knows less."
        ),
        *the_second_reading(tables, published),
        *the_third_reading(tables),
        sources("voucher_effect_within_facts", "voucher_same_facts"),
    ]
    return "\n\n".join(blocks)


def cannot_say(tables: Tables) -> str:
    check = the_check(tables)
    listed = [
        "**It is not about H&M, and not about fashion.** The test is about the customers of "
        "an online shop in Southeast Asia. It proves a method. A retailer would have to run "
        "such a test on its own customers.",
        f"**What kind of customer gets {A_YES}.** The {len(INPUT_FACTS)} facts that a model "
        "reads have no names. So the rule can be judged, and it cannot be explained.",
        "**What a single customer would have done.** A yes or no is judged for groups of "
        "customers. Each customer either got a voucher or did not, and nobody can know what "
        "they would have done with the other draw.",
        "**How many vouchers a shop should hand out.** The half is a line for the check, "
        "and no advice. A line that is picked from the table of the tenths was chosen on "
        "the customers on whom it is shown.",
        "**What a voucher costs or earns.** Nobody outside the shop knows what counted as a "
        "response, how large a voucher was or when the test ran. Nothing on this page is "
        "counted in money.",
        "**That a score is a chance.** A score is an order of the customers of one quarter, "
        "and nothing more.",
        "**That a model for new customers exists.** What is judged is a way of making a "
        f"rule: {in_a_word(QUARTERS)} sets of models, each judged on the quarter it had not "
        "seen. No single model for new customers is built.",
        "**Whether the ranges are a little too narrow.** They take every row of the file "
        "for a customer of their own. The caution of step 3.1 goes with every effect on "
        "this page too.",
        "**Whether it would come out the same again.** It is one test at one time. Another "
        "season, another voucher or another shop can give another result.",
    ]
    if check.verdict == CANNOT_TELL:
        listed.append(
            "**That the rule does not work.** A range that holds zero says that this test "
            "cannot tell the rule from a random choice. A larger test might."
        )
    return bullets(listed)


def can_change() -> str:
    return "\n\n".join(
        [
            wrap(
                "These are choices that a reader may reasonably make otherwise. Each change "
                "is a new build with new figures, and it is written down on "
                "[the decisions page](decisions.md) before its result is looked at."
            ),
            bullets(
                [
                    f"The {in_a_word(QUARTERS)} quarters and how they are cut.",
                    "Which facts a model may read.",
                    "The learner and its settings.",
                    "Which of the orders is the rule of the step.",
                    "The line between yes and no, which the check puts at the half.",
                    f"The line of step one, {BALANCE_LINE}, and whether step one comes first.",
                    f"The {CONFIDENCE} percent of the ranges, and how two ranges are put together.",
                    "What counts as passed in the table of the tests.",
                    "What the other read-outs show.",
                    "Whether the part of the files in which the shop chose is used.",
                ]
            ),
        ]
    )


def comes_next(tables: Tables) -> str:
    verdict = the_check(tables).verdict
    if verdict in (NOT_ALIKE, CANNOT_SAY):
        return wrap(
            "By the check of this page the rule cannot be judged as it stands. So the owner "
            "of the project is asked how to go on before anything is built on it."
        )
    return wrap(
        "The line between yes and no is the owner's to place, from the numbers of the part "
        '"Tenth by tenth" above. Stage 3 then ends with the second half of step 3.3: a '
        "one-page design of a test that a retailer would run on its own customers, because "
        "nothing on this page is about H&M's customers. The owner of the project starts "
        "that step."
    )


def how_made(run: str) -> str:
    folder = VOUCHER_RULE.folder.as_posix()
    return bullets(
        [
            "The voucher test was loaded into BigQuery for step 3.1, into a dataset of its "
            "own, `raw_voucher_test`. The job that loaded it had checked the fingerprints "
            "that are published for the files and compared its counts with the authors'. "
            "No table joins the voucher test with an H&M table. "
            f"[raw_data.md](raw_data.md) has the counts, and [the data card]({DATA_CARD}) "
            f"the source: the paper [DESCN (Zhong and others, KDD 2022)]({PAPER}), and "
            f"[the authors' page]({AUTHORS_PAGE}).",
            "dbt works out for each customer of the random part the code of their facts, "
            "their quarter and a second code for level scores. One view is all that the "
            f"job reads: the quarter, the voucher, the response and the {len(INPUT_FACTS)} "
            "facts.",
            "The job `python -m retail.discount.learn_voucher_rule` lets the models learn, "
            "quarter by quarter, and writes three scores for each customer. It turns no "
            "score into an answer, counts no response among the customers it scored, and "
            "prints counts and times only.",
            "dbt then puts each customer into a tenth and builds six small result tables in "
            "the dataset `reporting`, which hold totals only. The SQL is in "
            "[dbt/models/reporting](../dbt/models/reporting), in the files whose names "
            "start with `voucher_`. The tables and views about single customers of the test "
            "are read by nothing public.",
            "Five checks run at every build. One goes through the table of the customers, "
            "their codes and their quarters. One makes sure that every customer has scores "
            "and that the scores name the quarter of the customer. One counts the answers "
            "and the tenths a second time, straight from the scores. One works every share, "
            "range and figure of the check out a second time. One counts the two second "
            "looks again by another route.",
            "Tests on made-up voucher tests work every score out a second time with a "
            "second set of models and all six tables a second time in plain Python. One "
            "test turns round the voucher and the response of every customer of a quarter, "
            "and no score of that quarter may change "
            "([tests/test_voucher_rule.py](../tests/test_voucher_rule.py)).",
            'The job "Build the discount tables" runs these steps on the voucher test. '
            'The job "Print the answers" then prints the result tables: '
            f"[this run]({REPOSITORY}/actions/runs/{run}). Only totals are printed, and no "
            f"count of 1 to {SMALLEST_GROUP - 1} customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            "fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.voucher_rule_page` draws the charts and writes "
            "this page from the saved tables. Before it writes, it works every share, range "
            "and figure of the check out once more and compares the counts with the "
            "authors'. A test writes the page once more and compares, so the page and the "
            "tables cannot drift apart.",
        ]
    )


# ----------------------------------------------------------------------------------------
# What has to be true of the tables before the page is written
# ----------------------------------------------------------------------------------------


def stop(reason: str) -> RuleError:
    return RuleError(f"The tables of the rule do not fit together. {reason}")


def same(found: object, expected: object) -> bool:
    """Two figures are the same figure, or both are empty."""
    if found is None or expected is None:
        return found is None and expected is None
    return close(float(found), float(expected))


def is_a_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def may_be_shown(count: int) -> bool:
    """The rule on small groups: nobody, or at least the smallest group."""
    return count == 0 or count >= SMALLEST_GROUP


def check_a_group(group: Group, where: str) -> None:
    """Stop unless the counts of a group fit together and its shares follow from them."""
    counts = (
        group.customers,
        group.with_voucher,
        group.with_voucher_responded,
        group.without_voucher,
        group.without_voucher_responded,
    )
    figures = (group.share_with, group.share_without, group.difference)
    if group.customers is None:
        if any(value is not None for value in (*counts, *figures)):
            raise stop(f"{where} is not shown and gives a figure all the same.")
        return
    if not all(is_a_count(count) for count in counts):
        raise stop(f"{where} lacks a count.")
    _, with_voucher, with_responded, without, without_responded = counts
    if group.customers != with_voucher + without:
        raise stop(f"{where}: the customers are not those with a voucher plus those without.")
    if with_responded > with_voucher or without_responded > without:
        raise stop(f"{where}: more customers responded than the group has.")
    if not all(
        may_be_shown(count)
        for count in (
            with_voucher,
            with_responded,
            with_voucher - with_responded,
            without,
            without_responded,
            without - without_responded,
        )
    ):
        raise stop(f"{where} shows a count of 1 to {SMALLEST_GROUP - 1} customers.")
    share_with = with_responded / with_voucher if with_voucher else None
    share_without = without_responded / without if without else None
    difference = None if share_with is None or share_without is None else share_with - share_without
    if not (
        same(group.share_with, share_with)
        and same(group.share_without, share_without)
        and same(group.difference, difference)
    ):
        raise stop(f"{where}: a share or the difference is not what the counts give.")


def check_the_ranges(answer: Answer, where: str) -> None:
    """Stop unless the ranges of an answer are the ranges that its counts give."""
    found = (
        answer.share_with_lowest,
        answer.share_with_highest,
        answer.share_without_lowest,
        answer.share_without_highest,
        answer.difference_lowest,
        answer.difference_highest,
    )
    if not answer.is_shown:
        if any(value is not None for value in found):
            raise stop(f"{where} is not shown and gives a range all the same.")
        return
    of_those_with = (answer.with_voucher_responded, answer.with_voucher)
    of_those_without = (answer.without_voucher_responded, answer.without_voucher)
    nothing = (None, None)
    expected = (
        *(wilson_range(*of_those_with) if answer.with_voucher else nothing),
        *(wilson_range(*of_those_without) if answer.without_voucher else nothing),
        *(
            newcombe_range(of_those_with, of_those_without)
            if answer.with_voucher and answer.without_voucher
            else nothing
        ),
    )
    if not all(same(one, other) for one, other in zip(found, expected, strict=True)):
        raise stop(f"{where}: a range is not the range that the counts give.")


def worked_out_check(yes: Answer, no: Answer) -> dict[str, object]:
    """One row of voucher_rule_check, worked out from the two rows of the answers."""

    def plus(one: int | None, other: int | None) -> int | None:
        return None if one is None or other is None else one + other

    def over(top: float | None, bottom: float | None) -> float | None:
        return None if top is None or bottom is None or bottom == 0 else top / bottom

    customers = plus(yes.customers, no.customers)
    with_voucher = plus(yes.with_voucher, no.with_voucher)
    without = plus(yes.without_voucher, no.without_voucher)
    among_with = over(yes.with_voucher, with_voucher)
    among_without = over(yes.without_voucher, without)
    standardised = in_errors = None
    if among_with is not None and among_without is not None:
        variances = among_with * (1 - among_with), among_without * (1 - among_without)
        spread = math.sqrt(sum(variances) / 2)
        error = math.sqrt(variances[0] / with_voucher + variances[1] / without)
        standardised = (among_with - among_without) / spread if spread else None
        in_errors = (among_with - among_without) / error if error else None
    difference = lowest = highest = None
    if has_a_difference(yes) and has_a_difference(no):
        difference = yes.difference - no.difference
        lowest = difference - math.hypot(
            yes.difference - yes.difference_lowest, no.difference_highest - no.difference
        )
        highest = difference + math.hypot(
            yes.difference_highest - yes.difference, no.difference - no.difference_lowest
        )

    def responding(of_a_yes: float | None, of_a_no: float | None) -> float | None:
        if customers is None or of_a_yes is None or of_a_no is None or customers == 0:
            return None
        return (yes.customers * of_a_yes + no.customers * of_a_no) / customers

    for_all = responding(yes.share_with, no.share_with)
    with_the_rule = responding(yes.share_with, no.share_without)
    return {
        "customers": customers,
        "customers_with_voucher": with_voucher,
        "customers_without_voucher": without,
        "share_with_a_yes_with_voucher": among_with,
        "share_with_a_yes_without_voucher": among_without,
        "standardised_difference": standardised,
        "difference_in_standard_errors": in_errors,
        "difference_with_a_yes": yes.difference,
        "difference_with_a_no": no.difference,
        "difference_of_differences": difference,
        "difference_of_differences_lowest": lowest,
        "difference_of_differences_highest": highest,
        "share_of_vouchers_saved": over(no.customers, customers),
        "share_responding_with_vouchers_for_all": for_all,
        "share_responding_with_the_rule": with_the_rule,
        "share_responding_with_no_vouchers": responding(yes.share_without, no.share_without),
        "share_of_responses_kept": over(with_the_rule, for_all),
    }


COUNTS_OF_A_GROUP = (
    "customers",
    "with_voucher",
    "with_voucher_responded",
    "without_voucher",
    "without_voucher_responded",
)


def check_an_order(tables: Tables, rule: int, published: Published) -> None:
    """Stop unless the rows of one order fit together, and fit the counts of the test."""
    name = RULES[rule]
    by_answer = dict(zip(ANSWERS, the_two_answers_of(tables, rule), strict=True))
    for answer, group in by_answer.items():
        where = f"{name}, the customers with {IN_A_SENTENCE[answer]}"
        check_a_group(group, where)
        check_the_ranges(group, where)
    by_tenth = tenths(tables)
    of_the_order = {tenth: by_tenth[rule, tenth] for tenth in range(1, TENTHS + 1)}
    for tenth, group in of_the_order.items():
        check_a_group(group, f"{name}, tenth {tenth}")

    # Every customer of the test has one of the two answers.
    if all(group.is_shown for group in by_answer.values()):
        together = tuple(
            sum(getattr(group, count) for group in by_answer.values())
            for count in COUNTS_OF_A_GROUP[1:]
        )
        expected = (
            published.with_voucher,
            published.with_voucher_responded,
            published.without_voucher,
            published.without_voucher_responded,
        )
        if together != expected:
            raise stop(
                f"{name}: the two answers together do not hold the customers of the test "
                "that the authors publish."
            )
    # The tenths of an answer together are the customers with that answer.
    for answer, group in by_answer.items():
        its_tenths = [
            of_the_order[tenth] for tenth in of_the_order if ANSWER_OF_A_TENTH[tenth] == answer
        ]
        if not group.is_shown or not all(tenth.is_shown for tenth in its_tenths):
            continue
        for count in COUNTS_OF_A_GROUP:
            if sum(getattr(tenth, count) for tenth in its_tenths) != getattr(group, count):
                raise stop(
                    f"{name}: the tenths with {IN_A_SENTENCE[answer]} together are not the "
                    f"customers with {IN_A_SENTENCE[answer]}."
                )
    # A quarter is cut into tenths by place, so two tenths of a quarter differ by at most
    # one customer, and two tenths of the test by at most one for each quarter.
    if all(group.is_shown for group in of_the_order.values()):
        sizes = [group.customers for group in of_the_order.values()]
        if max(sizes) - min(sizes) > QUARTERS:
            raise stop(f"{name}: the tenths are not equally large.")

    row = next(row for row in tables["voucher_rule_check"] if row["rule_order"] == rule)
    expected_row = worked_out_check(by_answer[YES], by_answer[NO])
    for column, expected_value in expected_row.items():
        if column.startswith("customers"):
            fits = row[column] == expected_value
        else:
            fits = same(row[column], expected_value)
        if not fits:
            raise stop(f"{name}: {column} of the check is not what the two answers give.")

    # The line at the half is the rule: the same figures by another route, from the tenths.
    check = checks(tables)[rule]
    of_the_lines = lines(tables, rule)
    if of_the_lines and keeps_are_known(check):
        half = of_the_lines[TENTHS_WITH_A_YES - 1]
        pairs = (
            (half.vouchers_saved, check.vouchers_saved),
            (half.responding_with_vouchers_for_all, check.responding_with_vouchers_for_all),
            (half.responding_with_the_line, check.responding_with_the_rule),
            (half.responding_with_no_vouchers, check.responding_with_no_vouchers),
            (half.difference_with_a_yes, check.difference_with_a_yes),
            (half.difference_with_a_no, check.difference_with_a_no),
        )
        if not all(same(one, other) for one, other in pairs):
            raise stop(f"{name}: the line at the half does not give the figures of the check.")


def check_the_run(tables: Tables, published: Published) -> None:
    """Stop unless the row about the run of the job has the settings of the plan."""
    run = the_one_row(tables, "voucher_rule_model")
    settings = (run["quarters"], run["inputs"], run["trees"], run["leaves"])
    if settings != (QUARTERS, len(INPUT_FACTS), TREES, LEAVES):
        raise stop("The run of the job does not have the settings of the plan.")
    if not isinstance(run["run_on"], date):
        raise stop("The run of the job has no day.")
    customers = run["customers"]
    if customers is None:
        if may_be_shown(published.rows):
            raise stop("The run of the job does not say how many customers it scored.")
    elif customers != published.rows:
        raise stop("The job did not score the customers of the test that the authors publish.")
    smallest, largest = (
        run["customers_in_the_smallest_quarter"],
        run["customers_in_the_largest_quarter"],
    )
    if smallest is None or largest is None:
        if smallest is not None or largest is not None:
            raise stop("The run of the job gives the size of one quarter only.")
        return
    if (
        customers is None
        or not (is_a_count(smallest) and is_a_count(largest))
        or not (may_be_shown(smallest) and may_be_shown(largest))
        or not QUARTERS * smallest <= customers <= QUARTERS * largest
    ):
        raise stop("The sizes of the quarters do not fit the customers of the test.")


def check_the_same_facts(tables: Tables, published: Published) -> None:
    """Stop unless the counts of the customers who are written alike fit together."""
    row = the_one_row(tables, "voucher_same_facts")
    customers = row["customers"]
    if customers is None:
        if may_be_shown(published.rows):
            raise stop("voucher_same_facts does not say how many customers the test has.")
    elif customers != published.rows:
        raise stop("voucher_same_facts does not count the customers that the authors publish.")
    about_sharing = (
        row["sets_of_facts"],
        row["sets_of_facts_shared"],
        row["customers_sharing_their_facts"],
        row["share_of_customers_sharing_their_facts"],
    )
    last_two = (row["customers_in_sets_with_both_groups"], row["customers_in_sets_of_ten_or_more"])
    sharing = row["customers_sharing_their_facts"]
    if sharing is None:
        if any(value is not None for value in (*about_sharing, *last_two)):
            raise stop("voucher_same_facts hides the customers who share their facts in part only.")
        return
    sets_of_facts, shared = row["sets_of_facts"], row["sets_of_facts_shared"]
    counts = (sets_of_facts, shared, sharing)
    if customers is None or not all(is_a_count(count) for count in counts):
        raise stop("voucher_same_facts lacks a count.")
    if (
        shared > sets_of_facts
        or sharing < 2 * shared
        or sharing > customers
        # A customer who shares their facts with nobody has a set of their own.
        or customers - sharing != sets_of_facts - shared
        or not may_be_shown(sharing)
        or not may_be_shown(customers - sharing)
    ):
        raise stop("The counts of the customers who are written alike do not fit together.")
    expected_share = sharing / customers if customers else None
    if not same(row["share_of_customers_sharing_their_facts"], expected_share):
        raise stop("The share of the customers who are written alike is not its count.")
    for count in last_two:
        if count is None:
            continue
        if (
            not is_a_count(count)
            or count > sharing
            or not may_be_shown(count)
            or not may_be_shown(sharing - count)
            # A set that holds both groups, or ten customers, holds at least two.
            or count == 1
        ):
            raise stop("A count of the customers who are written alike does not fit the others.")


def check_within_facts(tables: Tables, published: Published) -> None:
    """Stop unless the second look at the effect of the voucher fits together."""
    row = the_one_row(tables, "voucher_effect_within_facts")
    if row["facts_held_fixed"] != len(FACTS_HELD_FIXED):
        raise stop("voucher_effect_within_facts holds other facts fixed than the plan names.")
    cells, compared = row["cells"], row["cells_compared"]
    if not (is_a_count(cells) and is_a_count(compared)) or compared > cells:
        raise stop("The cells of voucher_effect_within_facts do not fit together.")
    customers = row["customers"]
    if customers is None:
        if may_be_shown(published.rows):
            raise stop("voucher_effect_within_facts does not say how many customers there are.")
    elif customers != published.rows or (customers == 0) != (cells == 0):
        raise stop("voucher_effect_within_facts does not count the customers of the test.")
    left_out = row["customers_left_out"]
    if left_out is not None and (
        customers is None
        or not is_a_count(left_out)
        or left_out > customers
        or not may_be_shown(left_out)
        # Customers are left out exactly if a cell cannot be compared.
        or (left_out == 0) != (compared == cells)
    ):
        raise stop("The customers that voucher_effect_within_facts leaves out do not fit.")
    figures = (row["difference"], row["difference_lowest"], row["difference_highest"])
    if compared == 0:
        if any(figure is not None for figure in figures):
            raise stop("voucher_effect_within_facts gives a difference without a cell to compare.")
        return
    if None in figures or not figures[1] <= figures[0] <= figures[2]:
        raise stop("The difference of voucher_effect_within_facts does not lie in its range.")


def check_the_tables(tables: Tables, published: Published = PUBLISHED) -> None:
    """Stop unless the six tables fit together, and fit what the authors publish."""
    missing = [table.name for table in VOUCHER_RULE.tables if table.name not in tables]
    if missing:
        raise stop(f"{in_words(missing)} {'is' if len(missing) == 1 else 'are'} missing.")
    answers(tables)
    tenths(tables)
    checks(tables)
    for rule in RULES:
        check_an_order(tables, rule, published)
    check_the_run(tables, published)
    check_the_same_facts(tables, published)
    check_within_facts(tables, published)


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def the_question(published: Published) -> str:
    """The second paragraph of the page: what step 3.1 found, and what this step asks."""
    effect = effect_of_the_test(published)
    found = (
        ""
        if effect is None
        else (
            " For all customers of the test taken together, the share who responded was "
            f"{points_of(*effect)[0]} percentage points higher with a voucher than without "
            f"one, with a range {a_range_in_words(*effect)}."
            if effect[0] >= 0
            else " For all customers of the test taken together, the share who responded "
            f"was {points_of(-effect[0], -effect[1], -effect[2])[0]} percentage points lower "
            "with a voucher than without one."
        )
    )
    return (
        f"[Step 3.1]({THE_READ_OUT}) read that test out.{found} That is one average over "
        "everybody. A voucher can do much for some customers and nothing for others, and a "
        "shop that gives one to everybody also gives one to the many who respond anyway. "
        "This page is step 3.2. It asks the next question: can a rule tell in advance for "
        "which customers a voucher does more, so that the others need none?"
    )


def render(tables: Tables, run: str, published: Published = PUBLISHED) -> str:
    """The whole page as text. "tables" holds the six saved result tables.

    "published" are the counts of the test that the tables are compared with. They are the
    authors' counts, and only a test hands over others, together with its made-up tables.
    """
    try:
        check_the_tables(tables, published)
    except RuleError as problem:
        raise FindingsError(str(problem)) from None
    blocks = [
        "# Who gets a voucher: a yes or no rule, tried on a real test",
        "<!-- This page is written by src/retail/reports/voucher_rule_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            "Stage 3 of this project asks who really needs a discount. A shop cannot read "
            "that from its sales: a customer who bought with a voucher might have bought "
            "without one, and no list of purchases shows which. Only a test can show it. "
            "H&M's data holds no such test, so the project reads the published results of "
            "one that another shop ran. Lazada, an online shop in Southeast Asia, once gave "
            "vouchers to some of its customers by chance, and what happened was published "
            f"together with the research paper [DESCN (Zhong and others, KDD 2022)]({PAPER})."
        ),
        wrap(the_question(published)),
        wrap(
            'The answer of such a rule is a yes or a no for each customer: "'
            f'{ANSWERS[YES]}" or "{ANSWERS[NO]}". In this shop a discount is a voucher. The '
            "rule is learned from the test and judged on the test, in a way that never "
            "judges a customer by a model that had seen them."
        ),
        wrap(
            "The project sends nothing to anybody. No voucher, no e-mail and no message "
            "goes out. It only reads results that a shop published about a past test of its "
            "own. This is a personal project. Neither Lazada nor H&M has a part in it, and "
            "the voucher test is kept apart from H&M's data: it proves the method, and it "
            "says nothing about H&M's customers."
        ),
        "## In short",
        in_short(tables, published),
        "## The rules were written first",
        rules_first(published),
        "## How the rule is made",
        how_the_rule_is_made(tables),
        "## Step one of the check: does the answer hang together with who got a voucher?",
        step_one(tables),
        "## The customers with a yes and the customers with a no",
        the_two_answers(tables),
        "## Step two of the check: does a voucher do more for the customers with a yes?",
        step_two(tables),
        "## What the rule saves and keeps",
        saves_and_keeps(tables),
        "## Tenth by tenth: where another line would lie",
        the_tenths(tables),
        "## The two other orders, next to the rule",
        the_other_orders(tables),
        "## Three readings of the caution of step 3.1",
        second_looks(tables, published),
        "## What this page cannot say",
        cannot_say(tables),
        "## What the owner of the project can change",
        can_change(),
        "## What comes next",
        comes_next(tables),
        "## How this page is made",
        how_made(run),
    ]
    return "\n\n".join(blocks) + "\n"


def saved_tables() -> tuple[Tables, str]:
    """The saved result tables of the step, and the run they come from."""
    return saved_answers(VOUCHER_RULE)


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = voucher_rule_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {voucher_rule_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
