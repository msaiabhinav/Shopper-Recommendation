"""Write the page of step 3.1: the read-out of the voucher test.

    uv run python -m retail.reports.voucher_page

draws the charts (voucher_charts.py) and writes docs/voucher_test.md. Both are made from the
saved result tables in reports/voucher_test (collect_answers.py), and from nothing else.

The voucher test is not H&M's data. The online shop Lazada once gave vouchers to some of its
customers and not to others, and published what happened with the research paper DESCN
(KDD 2022). docs/data_card.md has the source. The project sends nothing to anybody: it only
reads those published results.

The rules are not made here. What is read out, the two ranges, the line of the balance and
the check were written down in docs/decisions.md and in voucher_readout.py before the
project worked out a number of its own from the files. This file reads the result off the
tables by those rules and puts it into plain words. The check is worked out in one place,
the function "the_check" of voucher_readout.py.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "above zero" or "larger". Each such claim is either tested
against the tables before the sentence is written (the function "holds" of findings.py), or
the sentence is chosen by what the tables say. This file was written before the tables had
been built from the files of the test, so it has a sentence for every outcome of the check:
the voucher raised the response, it lowered it, the test shows no effect, the two groups
are not alike, or the test cannot be read out. The tables decide which.

Before the page is written, the tables are compared with each other, with the counts that
the authors publish, and with a second calculation of every range in plain Python.

One thing in this file was added after the result was known, and it says so on the page: how
far single facts lie from zero (the functions from "furthest_by_chance" to
"cannot_say_about_the_draw"). The sentences on the balance that were written in advance
showed how many facts differ by more than chance, and not how far a single one lies from
zero. The real table then held facts so far out that neither chance nor those sentences
explain them. So the page says it, as a caution. It touches no rule, no line, the check or
the verdict. docs/decisions.md lists it, under the heading that WHAT_HAPPENED names.

Figures that the tables leave empty. No page of the project shows a count of 1 to 9
customers, so the tables leave such a count empty, together with the figures that rest on
it. The page then writes "not shown" in a table and leaves out a sentence that would need
the figure. It never works such a count out from the figures around it. The files of the
real test hold many thousands of customers in every group, so this matters for the made-up
tables of the tests.
"""

from __future__ import annotations

import math
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from statistics import NormalDist

from retail.discount import voucher_test
from retail.discount.voucher_test import Published
from retail.reports import voucher_charts
from retail.reports.answers import SMALLEST_GROUP, VOUCHER_TEST, AnswersError
from retail.reports.charts import in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.findings import (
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
from retail.reports.voucher_readout import (
    BALANCE_LINE,
    CANNOT_SAY,
    CONFIDENCE,
    FACTS,
    LOWERED,
    MOST_BY_CHANCE_IN_100_DRAWS,
    NO_EFFECT,
    NOT_ALIKE,
    PARTS,
    RAISED,
    RANDOM_PART,
    SHARE_BEYOND_CHANCE,
    TARGETED_PART,
    VOUCHER_GROUPS,
    WITH_VOUCHER,
    WITHOUT_VOUCHER,
    Z_OF_95_PERCENT,
    Balance,
    Effect,
    Group,
    ReadoutError,
    VoucherCheck,
    balance,
    effects,
    groups,
    newcombe_range,
    the_check,
    wilson_range,
)

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]

PAGE = Path("docs/voucher_test.md")
# The commit that holds the rules of this step, the SQL that carries them out and the code
# of this page. It was pushed before the project worked out a number of its own from the
# files of the test. A commit cannot name itself, so the name is filled in afterwards, and
# the sentences that need it are written only once it is there.
RULES_COMMIT = "18cc6238c2d89d182249e3ad0cdd4aa4a0391137"
# The run of GitHub's checks on that commit, in which the tables were built for the first
# time: into the datasets of the sample. Its log shows counts only, the check of the result
# tables prints no number, and nobody looked at those tables.
FIRST_TRIAL = "52354938488"
# The run of "Build the discount tables" in which the tables were built in "reporting".
FIRST_BUILD = "52360269532"
# The commits between the rules and that run, each with what it changed. None changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The heading on the decisions page under which everything is listed that was changed on
# this page after the result was known. A test makes sure that the heading is there.
WHAT_HAPPENED = "What happened when the voucher test was read out"

# Where the test comes from.
PAPER = "https://arxiv.org/abs/2207.09920"
AUTHORS_PAGE = "https://github.com/kailiang-zhong/DESCN/tree/main/data/Lazada_dataset"
# The part of the data card that describes the voucher test.
DATA_CARD = "data_card.md#2-the-voucher-test-lazada"
# The counts that the authors publish for the two parts, by the number of the part. The job
# that loads the files compares them with what it counts and loads nothing if they differ.
PUBLISHED: Mapping[int, Published] = {
    RANDOM_PART: voucher_test.RANDOM_PART.published,
    TARGETED_PART: voucher_test.TARGETED_PART.published,
}

MINUS = "\u2212"
# What each part of the files is called in a table of the page.
NAME_OF_A_PART = {
    RANDOM_PART: "Random part: chance decided",
    TARGETED_PART: "Targeted part: the shop chose",
}
# The names of at most so many facts are written out in a sentence.
MOST_NAMES = 12
# From this many times on, one gap is called so many times as large as another.
CLEARLY_LARGER = 2.0
# A share of the responses that would have come anyway is called "most" above a half.
MOST = 0.5
# What stands in front of everything that was added to the page after the result was known.
ADDED_AFTERWARDS = "added after the result was known"
# A standard error on this page takes every row of a file for a customer of its own. The
# authors do not say whether that is so, and the rules of the step said so in advance.
IF_A_ROW_IS_A_CUSTOMER = "if every row is a customer of its own"


# ----------------------------------------------------------------------------------------
# How a figure is written
# ----------------------------------------------------------------------------------------


def percent(value: float) -> str:
    """A share with two digits after the point: 0.037 as 3.70%.

    The shares of the test lie close together, and their ranges are narrow. With one digit
    two shares that differ could read as the same.
    """
    return share(value, 2)


def digits_for(*differences: float | None) -> int:
    """Two digits after the point, or as many as it takes for no difference to read as zero."""
    for digits in range(2, 7):
        if all(
            value is None or value == 0 or float(f"{100 * value:.{digits}f}") != 0
            for value in differences
        ):
            return digits
    return 6


def points(difference: float, digits: int = 2) -> str:
    """A difference of two shares in percentage points: 0.0037 as 0.37, with a real minus."""
    return f"{100 * difference:.{digits}f}".replace("-", MINUS)


def with_its_sign(number: float, digits: int = 1) -> str:
    """A number that says which way it goes: +3.7 or a minus sign and 2.1."""
    return f"{number:+.{digits}f}".replace("-", MINUS)


def small(value: float) -> str:
    """A standardised difference: three digits after the point, or more if it would read as
    nothing."""
    for digits in range(3, 7):
        text = f"{value:.{digits}f}"
        if value == 0 or float(text) != 0:
            return text.replace("-", MINUS)
    return f"{value:.6f}".replace("-", MINUS)


def about(number: float) -> str:
    """A rough figure with two digits that count: 268.4 as 270, 26.84 as 27, 2.684 as 2.7."""
    if number >= 10:
        size = 10 ** (math.floor(math.log10(number)) - 1)
        return whole(round(number / size) * size)
    return f"{number:.1f}"


def facts_in_words(count: int) -> str:
    """ "no fact", "one fact", "12 facts"."""
    if count == 0:
        return "no fact"
    return f"{in_a_word(count)} {'fact' if count == 1 else 'facts'}"


def one_or_many(count: int, one: str, many: str) -> str:
    """The form of a verb after "no fact", "one fact" or "three facts"."""
    return one if count <= 1 else many


def names_of(facts: Sequence[str]) -> str:
    """The names of some facts as they stand in the files, and how many more there are."""
    named = [f"`{name}`" for name in facts[:MOST_NAMES]]
    more = len(facts) - len(named)
    return in_words(named) + (f" and {more} more" if more > 0 else "")


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{voucher_charts.FOLDER.as_posix()}/{name}.png)"


# ----------------------------------------------------------------------------------------
# What the tables say
# ----------------------------------------------------------------------------------------


def of_the_part(tables: Tables, part: int) -> tuple[Group, Group]:
    """The two groups of one part: with a voucher, and without."""
    by_group = groups(tables)
    return by_group[part, WITH_VOUCHER], by_group[part, WITHOUT_VOUCHER]


def is_alike(check: VoucherCheck) -> bool:
    return check.balance.is_known and check.balance.alike


def range_of(effect: Effect) -> str:
    """The range of a difference in words: "from 0.20 to 0.54 percentage points"."""
    digits = digits_for(effect.difference, effect.lowest, effect.highest)
    return (
        f"from {points(effect.lowest, digits)} to {points(effect.highest, digits)} "
        "percentage points"
    )


def difference_of(effect: Effect) -> str:
    """A difference in words: "0.37 percentage points"."""
    digits = digits_for(effect.difference, effect.lowest, effect.highest)
    return f"{points(effect.difference, digits)} percentage points"


def why_not_alike(the_balance: Balance) -> str:
    """What breaks the balance, as the start of a sentence."""
    reasons = []
    beyond, apart = the_balance.beyond_the_line, the_balance.telling_the_groups_apart
    if beyond:
        reasons.append(
            f"{facts_in_words(len(beyond)).capitalize()} of the {the_balance.facts} facts "
            f"about a customer {one_or_many(len(beyond), 'differs', 'differ')} between the two "
            f"groups by more than the line of {BALANCE_LINE}"
        )
    if apart:
        reasons.append(
            f"{facts_in_words(len(apart))} {one_or_many(len(apart), 'has', 'have')} one "
            "value among the customers with a voucher and another among those without"
        )
    text = ", and ".join(reasons)
    return text[0].upper() + text[1:]


def the_two_shares(with_voucher: Group, without: Group) -> str:
    """The two shares of the random part in one sentence."""
    return (
        f"{percent(with_voucher.share)} of the {whole(with_voucher.customers)} customers with "
        f"a voucher responded, and {percent(without.share)} of the {whole(without.customers)} "
        "customers without one"
    )


def verdict_in_short(tables: Tables, check: VoucherCheck) -> str:
    """The first line of the page: what the check says, with its figures."""
    verdict = check.verdict
    with_voucher, without = of_the_part(tables, RANDOM_PART)
    effect = check.effect
    if verdict == CANNOT_SAY:
        return (
            f"**{CANNOT_SAY}.** The tables leave a figure empty that the check needs: a group "
            f"of the random part has 1 to {SMALLEST_GROUP - 1} customers, or nobody is in it. "
            "No page of this project shows a count that small."
        )
    where = "In the part of the test where chance decided who got a voucher, "
    figures = (
        f"{where}{the_two_shares(with_voucher, without)}. The difference is "
        f"{difference_of(effect)}. With {CONFIDENCE} percent confidence the true difference "
        f"lies in the range {range_of(effect)}"
    )
    if verdict == NOT_ALIKE:
        return (
            f"**{NOT_ALIKE}.** {why_not_alike(check.balance)}. A difference between two "
            "groups is the work of the voucher only if the groups were alike before. So this "
            "page shows the figures and does not call their difference an effect of the "
            f"voucher. {figures}. The owner of the project is asked how to go on before "
            "step 3.2."
        )
    if verdict == RAISED:
        return f"**{RAISED}.** {figures}, so the whole range lies above zero."
    if verdict == LOWERED:
        return f"**{LOWERED}.** {figures}, so the whole range lies below zero."
    return (
        f"**{NO_EFFECT}.** {figures}. That range holds zero, so the test cannot tell this "
        "difference from chance. It does not say that a voucher does nothing: a test can be "
        "too small to see an effect."
    )


def chance_in_words(the_balance: Balance) -> str:
    """The count of the facts beyond chance, with the two yardsticks, in one or two sentences."""
    count, most = the_balance.beyond_chance, the_balance.most_by_chance
    counted = (
        f"{facts_in_words(count).capitalize()} "
        f"{one_or_many(count, 'differs', 'differ')} by more than chance gives in {CONFIDENCE} of "
        f"100 draws. Chance alone puts about {the_balance.expected_beyond_chance:.0f} of the "
        f"{the_balance.compared} compared facts there"
    )
    if count <= most:
        return f"{counted}, so that count is one that chance alone gives."
    return (
        f"{counted}, and {most} or fewer in {MOST_BY_CHANCE_IN_100_DRAWS} of 100 draws if "
        "the facts have nothing to do with each other. So the count is higher than chance "
        "alone explains under that reading. It has no line of its own, and the part on the "
        "balance below says why."
    )


def balance_in_short(check: VoucherCheck) -> str | None:
    the_balance = check.balance
    if not the_balance.is_known:
        return None
    if not the_balance.alike:
        if not the_balance.compared:
            return None
        return (
            "**A second number of the balance, which has no line of its own.** "
            f"{chance_in_words(the_balance)}"
        )
    return (
        "**The two groups are alike in what the files say about their customers.** The files "
        f"hold {the_balance.facts} facts about each customer. In none of them do the two "
        f"groups differ by more than the line that was set in advance, {BALANCE_LINE} of the "
        f"spread of the fact. The largest difference is {small(the_balance.largest)}. "
        f"{chance_in_words(the_balance)}"
    )


def extra_responses(effect: Effect) -> tuple[float, float, float]:
    """The difference and the two ends of its range, as responses for every 1,000 customers."""
    return 1000 * effect.difference, 1000 * effect.lowest, 1000 * effect.highest


def vouchers_for_one_response(effect: Effect) -> tuple[float, float, float]:
    """How many vouchers go out for one extra response: one divided by the difference.

    The two other figures come from the two ends of the range of the difference: the
    highest end gives the fewest vouchers, and the lowest end the most.
    """
    return 1 / effect.difference, 1 / effect.highest, 1 / effect.lowest


def responded_anyway(effect: Effect) -> float:
    """Of the customers who responded with a voucher, the share who would have responded
    without one: the share without a voucher divided by the share with one.

    That reading rests on one assumption: a voucher keeps nobody from responding who would
    have responded without one. Then everybody who responds without a voucher responds
    with one as well, and the figure is exact. If a voucher keeps some customers from
    responding, the true share is lower than this figure. No test can check the assumption
    for a single customer, because nobody is seen both with a voucher and without one. The
    page says so next to the figure.
    """
    return effect.share_without_voucher / effect.share_with_voucher


def of_a_hundred(part: float) -> str:
    """A share as "about 90 of 100". A share that would round to all 100 is not all."""
    rounded = round(100 * part)
    return "more than 99 of 100" if rounded >= 100 else f"about {rounded} of 100"


def plain_numbers_in_short(check: VoucherCheck) -> str | None:
    """What the voucher brought, in customers. Only if the check says that it raised the
    response."""
    if check.verdict != RAISED:
        return None
    effect = check.effect
    responses, _, _ = extra_responses(effect)
    vouchers, _, _ = vouchers_for_one_response(effect)
    return (
        f"**In customers:** of every 1,000 customers with a voucher, about "
        f"{responses:.1f} more responded than would have without one. That is one extra "
        f"response for about {about(vouchers)} vouchers. And "
        f"{of_a_hundred(responded_anyway(effect))} customers who responded with a voucher "
        "would have responded without one, if a voucher keeps nobody from responding. These "
        "are rough figures: the page says further down what they rest on."
    )


def gap(effect: Effect) -> float:
    """How far apart the two groups of a part lie, whichever responded more."""
    return abs(effect.difference)


def the_two_gaps(tables: Tables) -> tuple[Effect, Effect] | None:
    """The effect of the random part and of the targeted part, if both are shown."""
    by_part = effects(tables)
    if not (by_part[RANDOM_PART].is_known and by_part[TARGETED_PART].is_known):
        return None
    return by_part[RANDOM_PART], by_part[TARGETED_PART]


def gaps_in_words(tables: Tables) -> str | None:
    """How far apart the two groups lie in each part, in one or two sentences."""
    both = the_two_gaps(tables)
    if both is None:
        return None
    random_part, targeted_part = both
    digits = digits_for(random_part.difference, targeted_part.difference)
    apart = (
        f"There the two groups lie {points(gap(targeted_part), digits)} percentage points "
        f"apart, and in the test {points(gap(random_part), digits)}"
    )
    if gap(random_part) > 0 and gap(targeted_part) >= CLEARLY_LARGER * gap(random_part):
        times = gap(targeted_part) / gap(random_part)
        return f"{apart}: the gap is about {about(times)} times as large where the shop chose."
    if gap(targeted_part) > gap(random_part):
        return f"{apart}: the gap is larger where the shop chose."
    return f"{apart}: in these files the gap is not larger where the shop chose."


def targeted_in_short(tables: Tables) -> str:
    start = (
        "**A comparison without chance tells another story.** In the other part of the files "
        "the shop chose who got a voucher."
    )
    in_words_of_gaps = gaps_in_words(tables)
    if in_words_of_gaps is None:
        return (
            f"{start} A figure of that comparison is not shown here, so the two parts cannot "
            "be set next to each other."
        )
    return (
        f"{start} {in_words_of_gaps} That gap is not the work of the voucher alone, because "
        "the shop picked the customers who got one. This is why the discount question needs "
        "a test."
    )


# ----------------------------------------------------------------------------------------
# How far single facts lie from zero. Added after the result was known.
# ----------------------------------------------------------------------------------------
#
# The second number of the balance counts the facts that differ by more than chance gives
# in 95 of 100 draws. As a yardstick it has a weak spot, which the rules named in advance:
# what chance gives for such a count depends on how the facts hang together. The sentences
# that were written in advance for a high count name two things that can lie behind it.
# They did not foresee a single fact that lies so far from zero that neither chance nor the
# first of those two things explains it. The real table holds such facts. So what follows
# was added, and the page marks it as added. It decides nothing: the line of the check, the
# check and the verdict are as they were set.


def furthest_by_chance(compared: int) -> float:
    """How far from zero chance alone leaves even the furthest of so many facts, in standard
    errors, in 99 of 100 draws.

    The chance that at least one of several facts lies beyond a distance is never more than
    the chances of the single facts added up, whatever the facts have to do with each other.
    So the distance is chosen such that those chances add up to 1 in 100. That makes it a
    yardstick without the weak spot of the count: nobody has to know how the facts hang
    together. The 99 of 100 are those of the second number of the rules. A difference in
    standard errors is read by the bell curve here, which fits the average of a fact over
    many thousands of customers. And a standard error is taken as the table gives it, with
    every row as a customer of its own: if one customer stands in many rows, the true
    standard error is larger, and the page names that as one of its readings.
    """
    of_one_fact = (1 - MOST_BY_CHANCE_IN_100_DRAWS / 100) / compared
    return NormalDist().inv_cdf(1 - of_one_fact / 2)


def far_from_zero(tables: Tables) -> list[tuple[str, float, float]]:
    """The facts that lie further from zero than chance leaves even the furthest fact.

    Each with its difference in standard errors and its standardised difference, the
    furthest first. Two facts that are level stay in the order of the file. Nothing is
    said where the balance is not known.
    """
    the_balance = balance(tables)
    if not the_balance.is_known or not the_balance.compared:
        return []
    yardstick = furthest_by_chance(the_balance.compared)
    rows = sorted(tables["discount_balance"], key=lambda row: row["fact_order"])
    far = [
        (
            str(row["fact"]),
            float(row["difference_in_standard_errors"]),
            float(row["standardised_difference"]),
        )
        for row in rows
        if row["difference_in_standard_errors"] is not None
        and abs(row["difference_in_standard_errors"]) > yardstick
    ]
    return sorted(far, key=lambda fact: -abs(fact[1]))


def is_cautioned(tables: Tables, check: VoucherCheck) -> bool:
    """True if the page calls the two groups alike and a fact lies that far from zero.

    Where the groups are not alike, the page calls no difference an effect of the voucher,
    so there is nothing to caution.
    """
    return is_alike(check) and bool(far_from_zero(tables))


def in_standard_errors(value: float) -> str:
    """A difference in standard errors with its sign: +11.01 or a minus sign and 9.67."""
    return with_its_sign(value, 2)


def distances_of(far: Sequence[tuple[str, float, float]]) -> str:
    """ "`f44` at +11.01 standard errors, `f43` at -9.67 and `f57` at +4.91"."""
    named = [f"`{name}` at {in_standard_errors(errors)}" for name, errors, _ in far[:MOST_NAMES]]
    named[0] += " standard errors"
    more = len(far) - len(named)
    return in_words(named) + (f" and {more} more" if more > 0 else "")


def sizes_of(far: Sequence[tuple[str, float, float]]) -> str:
    """How far apart the two groups lie in those facts, as a share of the spread."""
    sizes = [small(abs(size)) for _, _, size in far[:MOST_NAMES]]
    if len(far) == 1:
        return f"in this fact the two groups lie {sizes[0]} of the spread apart"
    if len(far) > MOST_NAMES:
        largest = small(max(abs(size) for _, _, size in far))
        return f"in these facts the two groups lie at most {largest} of the spread apart"
    return f"in these facts the two groups lie {in_words(sizes)} of the spread apart"


def caution_in_short(tables: Tables, check: VoucherCheck) -> str | None:
    """The caution in the first lines of the page."""
    if not is_cautioned(tables, check):
        return None
    far = far_from_zero(tables)
    name, errors, _ = far[0]
    largest = small(max(abs(size) for _, _, size in far))
    one = len(far) == 1
    return (
        f"**A caution, {ADDED_AFTERWARDS}.** {in_a_word(len(far)).capitalize()} of the "
        f"{check.balance.compared} compared facts {'differs' if one else 'differ'} between "
        f"the two groups by more than chance explains {IF_A_ROW_IS_A_CUSTOMER}, whatever "
        f"the facts have to do with each other: {'' if one else 'the furthest, '}`{name}`"
        f"{'' if one else ','} lies {abs(errors):.2f} standard errors from zero. "
        f"{'The difference is' if one else 'The differences are'} small in size, at most "
        f"{largest} of the spread of a fact, so the line of the check is not crossed. But "
        f"{'it leaves' if one else 'they leave'} three readings that the files cannot tell "
        "apart: such a fact was measured after the vouchers went out, or the two groups are "
        "not what chance alone gives, or one customer stands in many rows. In the second "
        "case a part of the difference in the response is not the work of the voucher, and "
        "in the third the ranges on this page are too narrow. The part on the balance below "
        "says more."
    )


def caution_about_single_facts(tables: Tables) -> str | None:
    """The caution in the part on the balance, after the sentences written in advance."""
    check = the_check(tables)
    if not is_cautioned(tables, check):
        return None
    far = far_from_zero(tables)
    the_balance = check.balance
    yardstick = furthest_by_chance(the_balance.compared)
    one = len(far) == 1
    return (
        f"**{ADDED_AFTERWARDS.capitalize()}: how far single facts lie from zero.** The "
        "count above has a weak spot as a yardstick: what chance gives for it depends on how "
        "the facts hang together. How far a single fact lies from zero does not have that "
        "weak spot. Whatever the facts have to do with each other, chance alone leaves even "
        f"the furthest of the {the_balance.compared} compared facts within {yardstick:.2f} "
        f"standard errors of zero in at least {MOST_BY_CHANCE_IN_100_DRAWS} of 100 draws. "
        f"{facts_in_words(len(far)).capitalize()} {'lies' if one else 'lie'} further out: "
        f"{distances_of(far)}. So chance does not explain "
        f"{'it' if one else 'them'} {IF_A_ROW_IS_A_CUSTOMER}, as this page counts, and facts "
        "that hang together do not either: that explains how many facts move at once, and "
        "not how far one of them moves. Three readings are left, and the files cannot tell "
        "them apart. Such a fact was measured after the vouchers went out and moved because "
        "of the voucher: then the draw is not at fault. Or the two groups of the file are "
        "not what chance alone gives, for example because the vouchers went out in "
        "different shares to different kinds of customers, or because the file leaves out "
        "customers in a way that has to do with the voucher: then the groups differed a "
        "little before any voucher, and a part of the difference in the response can come "
        "from that and not from the voucher. Or one customer stands in many rows of the "
        "file, in the same group each time: then a standard error on this page is smaller "
        f"than it should be, {'the fact lies' if one else 'the facts lie'} less far from "
        "zero than the table says, and the ranges of the response are too narrow as well. "
        f"{'The difference is' if one else 'The differences are'} small in size: "
        f"{sizes_of(far)}, where the line of the check is {BALANCE_LINE}. So the check "
        "stands as it was set, and the two groups count as alike. How large a part of the "
        "difference in the response could come from groups that differed before is not "
        "something the totals of this page can say: it depends on how much the response "
        "hangs on such a fact, and this step does not split the customers by any fact. "
        "Step 3.2 has to say in its rules how it deals with this, before its results."
    )


def cannot_say_about_the_draw(tables: Tables) -> str | None:
    """The caution among the things that the page cannot say."""
    check = the_check(tables)
    if not is_cautioned(tables, check):
        return None
    far = far_from_zero(tables)
    one = len(far) == 1
    return (
        "**Whether chance alone decided who got a voucher.** The authors say that it did. "
        f"{facts_in_words(len(far)).capitalize()} {'differs' if one else 'differ'} between "
        f"the two groups by more than chance explains {IF_A_ROW_IS_A_CUSTOMER}, and the "
        "files cannot say why. If the groups differed before the vouchers went out, a part "
        "of the difference in the response is not the work of the voucher. The part on the "
        f"balance above has the three readings. This line was {ADDED_AFTERWARDS}."
    )


def in_short(tables: Tables) -> str:
    check = the_check(tables)
    lines = [
        verdict_in_short(tables, check),
        balance_in_short(check),
        caution_in_short(tables, check),
        plain_numbers_in_short(check),
        targeted_in_short(tables),
        "**What this proves, and what it does not.** The test is about the customers of an "
        "online shop in Southeast Asia. It is not about fashion and not about H&M's "
        "customers. Nobody outside the shop knows what counted as a response or how large a "
        "voucher was. And the result is one average over all customers of the test. So this "
        "page proves the method and no more: a retailer would have to run such a test on "
        "its own customers.",
    ]
    return bullets([line for line in lines if line is not None])


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def rules_first() -> str:
    start = (
        "What is read out, the two ways of working out a range, the line of the balance and "
        "the check were written down before the project worked out a number of its own from "
        'the files of the test: on [the decisions page](decisions.md), under "Step 3.1"'
    )
    if RULES_COMMIT and FIRST_TRIAL and FIRST_BUILD:
        lines = [
            wrap(
                f"{start}, and in [this commit]({REPOSITORY}/commit/{RULES_COMMIT}). The same "
                "commit holds the SQL of the tables and the code that writes this page, with "
                "a sentence for every outcome of the check. Tests write the page from "
                "made-up tables for each of them."
            ),
            wrap(
                "After that commit the tables were built for the first time, in "
                f"[these checks]({REPOSITORY}/actions/runs/{FIRST_TRIAL}), into the datasets "
                "that the project uses for trials. The voucher test is small, so it has no "
                "tenth of its own, and those trial tables hold the same figures as the real "
                "ones. Their log shows counts only, the check of the result tables prints no "
                "number, and nobody looked at them. Then the tables were built once in "
                f"`reporting`, in [this run]({REPOSITORY}/actions/runs/{FIRST_BUILD}), and "
                "printed. No rule, line or range was changed because of a result."
            ),
        ]
    else:
        lines = [wrap(f"{start}.")]
    if COMMITS_BETWEEN:
        lines.append(
            wrap(
                f"{in_a_word(len(COMMITS_BETWEEN)).capitalize()} "
                f"{'commit lies' if len(COMMITS_BETWEEN) == 1 else 'commits lie'} between "
                "the rules and that run. None of them changed a rule:"
            )
        )
        lines.append(
            bullets(
                [
                    f"[{commit[:7]}]({REPOSITORY}/commit/{commit}): {what}"
                    for commit, what in COMMITS_BETWEEN
                ]
            )
        )
    lines.append(
        wrap(
            "**One thing was known before, and no order of work can change that.** The "
            "authors publish how many customers each group has and how many of them "
            f"responded ([the data card]({DATA_CARD}) has their table). Those four counts "
            "settle the second step of the check: the two shares, their difference and its "
            "range all follow from them. Before the rules were written, a rough calculation "
            "from the published counts had shown that the difference is about four times as "
            "large as chance alone would make it. So what was fixed in advance is the "
            "method, so that nobody could pick the one that suits the result. The first "
            "step of the check, the balance of the two groups, was not known to anybody "
            "here in advance: nobody had looked at a fact."
        )
    )
    lines.append(
        wrap(
            "Whatever was changed on this page after the result was known is listed on "
            f'[the decisions page](decisions.md), under "{WHAT_HAPPENED}".'
        )
    )
    return "\n\n".join(lines)


def count_or_not_shown(value: object) -> str:
    return cell(value, whole)


def the_test(tables: Tables) -> str:
    by_part = effects(tables)
    rows = []
    for part in PARTS:
        with_voucher, without = of_the_part(tables, part)
        rows.append(
            [
                NAME_OF_A_PART[part],
                count_or_not_shown(with_voucher.customers),
                count_or_not_shown(without.customers),
                count_or_not_shown(by_part[part].customers),
                cell(
                    by_part[part].share_with_a_voucher_among_customers,
                    lambda value: share(value, 1),
                    nothing_to_count=by_part[part].customers == 0,
                ),
            ]
        )
    return "\n\n".join(
        [
            wrap(
                "The authors' archive holds two files with the same 86 columns: the number "
                "of the row, whether the customer got a voucher, whether the customer "
                f"responded, and {FACTS} facts about the customer, as numbers without names. "
                "One row counts as one customer on this page."
            ),
            bullets(
                [
                    "**The random part.** Chance decided who got a voucher. So the customers "
                    "with a voucher and those without differ in nothing but the voucher, "
                    "apart from chance. This part is the test.",
                    "**The targeted part.** The shop chose who got a voucher. Its two groups "
                    "differ in more than the voucher. It is shown next to the test further "
                    "down, and it decides nothing.",
                ]
            ),
            table(
                [
                    "Part of the files",
                    "Customers with a voucher",
                    "Customers without",
                    "All customers",
                    "Share with a voucher",
                ],
                rows,
            ),
            wrap(
                "Every count of this page that is shown equals the count that the authors "
                f"publish on [their page]({AUTHORS_PAGE}). The job that loaded the files had "
                "compared them before, and it loads nothing if a count differs. The share of "
                "customers with a voucher is shown and not checked: the authors do not say "
                "which share they had planned."
            ),
            wrap(
                "The authors leave much open. They do not say what counts as a response, how "
                f"large a voucher was, what the {FACTS} facts mean and when they were "
                "measured, when and where the test ran, whether one customer can stand in "
                "several rows, or how the customers of each part were chosen among all "
                'customers of the shop. So this page says "responded" and does not guess. '
                f"[The data card]({DATA_CARD}) has what is known."
            ),
            sources("discount_effect", "discount_readout"),
        ]
    )


def balance_table(the_balance: Balance) -> str:
    rows = [
        ["Facts about a customer in the files", whole(the_balance.facts)],
        [
            "Facts with one value only among all customers, which cannot differ",
            whole(the_balance.with_one_value),
        ],
        ["Facts that were compared", whole(the_balance.compared)],
        [
            f"Facts beyond the line of {BALANCE_LINE}",
            whole(len(the_balance.beyond_the_line)),
        ],
        [
            "Facts with one value in each group, and not the same one",
            whole(len(the_balance.telling_the_groups_apart)),
        ],
        [
            "Largest standardised difference, without its sign",
            ""
            if the_balance.largest is None
            else f"{small(the_balance.largest)} (`{the_balance.largest_fact}`)",
        ],
        [
            f"Facts that differ by more than chance gives in {CONFIDENCE} of 100 draws",
            whole(the_balance.beyond_chance),
        ],
    ]
    return table(["What is counted", "Number"], rows)


def first_step_in_words(the_balance: Balance) -> str:
    """What the first step of the check says, in bold, with its reason."""
    if the_balance.alike:
        if the_balance.largest is None:
            return (
                "**Step one holds: the two groups are alike.** No fact could differ: every "
                "fact has one value only among all customers."
            )
        return (
            "**Step one holds: the two groups are alike.** No fact lies beyond the line. "
            f"The largest standardised difference is {small(the_balance.largest)}, in the "
            f"fact `{the_balance.largest_fact}`, and the line is {BALANCE_LINE}."
        )
    lines = ["**Step one fails: the two groups are not alike.**"]
    if the_balance.beyond_the_line:
        beyond = the_balance.beyond_the_line
        lines.append(
            f"{facts_in_words(len(beyond)).capitalize()} "
            f"{one_or_many(len(beyond), 'lies', 'lie')} beyond the line of {BALANCE_LINE}: "
            f"{names_of(beyond)}. The largest standardised difference is "
            f"{small(the_balance.largest)}, in the fact `{the_balance.largest_fact}`."
        )
    if the_balance.telling_the_groups_apart:
        apart = the_balance.telling_the_groups_apart
        lines.append(
            f"{facts_in_words(len(apart)).capitalize()} "
            f"{one_or_many(len(apart), 'has', 'have')} one value among the customers with a "
            f"voucher and another among those without: {names_of(apart)}. Such a fact tells "
            "the two groups apart completely, so it has no place on the scale and counts as "
            "beyond any line."
        )
    return " ".join(lines)


def second_number_in_words(the_balance: Balance, a_fact_lies_far_out: bool = False) -> str:
    """The count of the facts beyond chance, with the sentence that was written for it.

    One sentence was mended after the result was known, and the real page does not use it:
    for a count that chance alone gives, the page said that nothing in the facts speaks
    against a fair draw. That is not true where a single fact lies far from zero, so the
    words are left out there.
    """
    count, most = the_balance.beyond_chance, the_balance.most_by_chance
    start = (
        "**A second number stands next to the line, and it has no line of its own.** With "
        f"many customers, a difference far below {BALANCE_LINE} can still be more than "
        "chance. So the table also counts the facts whose two averages lie further apart "
        f"than chance gives in {CONFIDENCE} of 100 draws: more than {Z_OF_95_PERCENT:.2f} "
        f"standard errors. Chance alone puts about {100 * SHARE_BEYOND_CHANCE:.0f} in 100 "
        f"facts there, which is about {the_balance.expected_beyond_chance:.0f} of the "
        f"{the_balance.compared} facts compared here. If the facts had nothing to do with "
        f"each other, {MOST_BY_CHANCE_IN_100_DRAWS} of 100 draws would give {most} or fewer."
    )
    if count <= most:
        end = f"The count here is {count}. That is a count that chance alone gives" + (
            ", so both yardsticks say the same: nothing in the facts speaks against a fair draw."
            if the_balance.alike and not a_fact_lies_far_out
            else "."
        )
    else:
        end = (
            f"The count here is {count}, which is more than that. The number has no line "
            "because nobody outside the shop can say what chance gives here, and two things "
            "can lie behind such a count that the files cannot tell apart. The facts about a "
            "customer hang together, so several can move at once. And the authors do not say "
            "when a fact was measured: a fact that was measured after the vouchers went out "
            "can differ because of the voucher, and then a difference is no fault of the "
            "draw."
            + (
                " The line of the check is about the size of a difference, and no fact is "
                "beyond it."
                if the_balance.alike
                else ""
            )
        )
    return f"{start} {end}"


def the_balance_part(tables: Tables) -> str:
    the_balance = balance(tables)
    blocks = [
        wrap(
            "A difference between two groups is the work of the voucher only if the groups "
            "were alike before. So the check starts here, as the design asks: the groups of "
            "a test are checked for balance first."
        ),
        wrap(
            f"The files hold {FACTS} facts about each customer. If chance decided who got a "
            "voucher, the two groups should be alike in every fact, apart from chance. For "
            "each fact the table gives the standardised difference: the average of the fact "
            "among the customers with a voucher, minus the average among those without, "
            "divided by how far the values of the fact spread. It has no unit, so facts on "
            "any scale can be set next to each other. The line was set in advance: the two "
            f"groups count as alike if no fact is further than {BALANCE_LINE} from zero, in "
            "either direction. That is a tenth of the spread, a widely used rule of thumb."
        ),
        picture(
            "balance_of_the_facts",
            f"A dot for each of the {FACTS} facts about a customer, from f0 on the left to "
            "f82 on the right. The height of a dot is the standardised difference of the "
            f"fact between the two groups. Two dashed lines stand at plus and minus "
            f"{BALANCE_LINE}.",
        ),
    ]
    if not the_balance.is_known:
        blocks.append(
            wrap(
                "**Step one cannot be read.** The size of a group of the random part is "
                "not shown, or nobody is in a group. So the two groups cannot be compared "
                "here."
            )
        )
    else:
        far = far_from_zero(tables)
        blocks += [
            balance_table(the_balance),
            wrap(first_step_in_words(the_balance)),
            wrap(second_number_in_words(the_balance, a_fact_lies_far_out=bool(far))),
        ]
        caution = caution_about_single_facts(tables)
        if caution is not None:
            blocks.append(wrap(caution))
    blocks.append(sources("discount_balance"))
    return "\n\n".join(blocks)


def range_of_a_share(group: Group) -> str:
    if group.share is None:
        return "" if group.customers == 0 else NOT_SHOWN
    return f"{percent(group.lowest)} to {percent(group.highest)}"


def the_two_groups(tables: Tables) -> str:
    with_voucher, without = of_the_part(tables, RANDOM_PART)
    rows = [
        [
            VOUCHER_GROUPS[group.group],
            count_or_not_shown(group.customers),
            count_or_not_shown(group.responded),
            cell(group.share, percent, nothing_to_count=group.customers == 0),
            range_of_a_share(group),
        ]
        for group in (with_voucher, without)
    ]
    blocks = [
        wrap(
            "This is the random part, group by group. A share from a test is never exact: "
            "another draw of customers would have given a slightly different one. The range "
            f"says how far it could be off. With {CONFIDENCE} percent confidence the true "
            "share lies in it. The range used here is the Wilson score interval. The "
            "simplest textbook range is known to promise more than it keeps when a share is "
            "small, and this one keeps its promise better there."
        ),
        table(
            [
                "Group",
                "Customers",
                "Of them responded",
                "Share",
                f"Range ({CONFIDENCE} percent)",
            ],
            rows,
        ),
        picture(
            "response_by_group",
            "Two rows on a scale that starts at zero: the share of customers who responded "
            "with a voucher and without one. Each is a dot on a short line, which is its "
            "range.",
        ),
    ]
    if with_voucher.share is not None and without.share is not None:
        apart = with_voucher.lowest > without.highest or without.lowest > with_voucher.highest
        blocks.append(
            wrap(
                "The two ranges do not overlap: the lowest end of the one lies above the "
                "highest end of the other."
                if apart
                else "The two ranges overlap. That alone decides nothing. What counts is "
                "the range of the difference, which is the second step of the check."
            )
        )
    blocks.append(sources("discount_readout"))
    return "\n\n".join(blocks)


def second_step_in_words(check: VoucherCheck) -> str:
    """What the second step of the check says, in bold."""
    verdict = check.verdict
    if verdict == RAISED:
        return f"**Step two: the whole range lies above zero. {RAISED}.**"
    if verdict == LOWERED:
        return f"**Step two: the whole range lies below zero. {LOWERED}.**"
    if verdict == NO_EFFECT:
        return (
            f"**Step two: the range holds zero. {NO_EFFECT}.** That is not the same as "
            '"the voucher has no effect": a test can be too small to see one.'
        )
    # The groups are not alike. The range is read all the same, and nothing is built on it.
    effect = check.effect
    where = (
        "lies above zero"
        if effect.lowest > 0
        else "lies below zero"
        if effect.highest < 0
        else "holds zero"
    )
    return (
        f"**Step two is not read as an effect.** The range {where}. But step one failed, so "
        "this page does not say what the voucher did: the difference can come from how the "
        "two groups differ, and no range can repair that."
    )


def in_customers(check: VoucherCheck) -> list[str]:
    """The difference as responses for every 1,000 customers, and the two rough figures."""
    effect = check.effect
    responses, lowest, highest = extra_responses(effect)
    blocks = [
        wrap(
            "The same difference, said in customers and not in percentage points: "
            f"{with_its_sign(responses)} responses for every 1,000 customers with a voucher, "
            f"with a range from {with_its_sign(lowest)} to {with_its_sign(highest)}."
        )
    ]
    if check.verdict != RAISED:
        return blocks
    vouchers, fewest, most = vouchers_for_one_response(effect)
    anyway = responded_anyway(effect)
    blocks.append(
        wrap(
            "Two rough figures follow from that. They are worked out from the difference "
            "itself, and they are no more exact than its range:"
        )
    )
    blocks.append(
        bullets(
            [
                f"**One extra response takes about {about(vouchers)} vouchers.** That is "
                f"one divided by the difference. At the two ends of the range it is about "
                f"{about(fewest)} and about {about(most)} vouchers.",
                f"**{of_a_hundred(anyway).capitalize()} customers who responded with a "
                "voucher would have responded without one.** That is the share of the "
                "customers without a voucher who responded, divided by the share with one. "
                "It rests on one assumption, which no test can check for a single customer: "
                "a voucher keeps nobody from responding who would have responded without "
                "one. If it keeps some, the true figure is lower.",
            ]
        )
    )
    if anyway > MOST:
        blocks.append(
            wrap(
                "So most of the customers who responded with a voucher would have responded "
                "anyway, and a voucher for everybody reaches all of them. That is the reason "
                "for the next step: to look for the customers for whom the voucher makes the "
                "difference."
            )
        )
    blocks.append(
        wrap(
            "Both figures are averages over all customers of the test. They say nothing "
            "about what a voucher costs or what a response is worth: nobody outside the shop "
            "knows either."
        )
    )
    return blocks


def the_difference_part(tables: Tables) -> str:
    check = the_check(tables)
    effect = check.effect
    alike = is_alike(check)
    blocks = [
        wrap(
            "What the voucher changed is the difference of the two shares, in percentage "
            "points: one point is one customer in a hundred. Every customer of the group "
            "gets the voucher, and the extra responses are what the vouchers bring. The "
            f"difference has a range as well. It is Newcombe's, built from the ranges of the "
            f"two shares. The rule was set in advance: the voucher raised the response if "
            f"the whole {CONFIDENCE} percent range lies above zero, and it lowered it if the "
            "whole range lies below zero."
        )
    ]
    if effect.is_known:
        blocks.append(
            wrap(f"The difference is {difference_of(effect)}. Its range runs {range_of(effect)}.")
        )
    else:
        blocks.append(
            wrap(
                "The difference is not shown: a figure that it needs rests on a count of 1 "
                f"to {SMALLEST_GROUP - 1} customers, or a group holds nobody."
            )
        )
    blocks.append(
        picture(
            "difference_with_its_range",
            "One row: the difference of the two shares as a dot on a line, which is its "
            "range. A dashed line stands at zero, where there is no difference.",
        )
    )
    if check.verdict == CANNOT_SAY:
        blocks.append(wrap(f"**{CANNOT_SAY}.** The check has no figures to be read from."))
    else:
        blocks.append(wrap(second_step_in_words(check)))
        if alike:
            blocks += in_customers(check)
    blocks.append(sources("discount_effect"))
    return "\n\n".join(blocks)


def the_targeted_part(tables: Tables) -> str:
    by_part = effects(tables)
    known = [effect for effect in by_part.values() if effect.is_known]
    digits = digits_for(*(effect.difference for effect in known)) if known else 2
    rows = []
    for part in PARTS:
        effect = by_part[part]
        with_voucher, without = of_the_part(tables, part)
        rows.append(
            [
                NAME_OF_A_PART[part],
                cell(with_voucher.share, percent, nothing_to_count=with_voucher.customers == 0),
                cell(without.share, percent, nothing_to_count=without.customers == 0),
                NOT_SHOWN if not effect.is_known else f"{points(effect.difference, digits)} points",
                NOT_SHOWN
                if not effect.is_known
                else f"{points(effect.lowest, digits)} to {points(effect.highest, digits)} points",
            ]
        )
    blocks = [
        wrap(
            "The second file holds the customers for whom the shop chose who got a voucher. "
            "Here is the same read-out for that part, next to the test. It decides nothing "
            "and has no check."
        ),
        table(
            [
                "Part of the files",
                "Responded with a voucher",
                "Responded without",
                "Difference",
                f"Range ({CONFIDENCE} percent)",
            ],
            rows,
        ),
        picture(
            "the_two_parts",
            "Two rows on one scale that starts at zero, one for each part of the files. In "
            "each row a blue dot is the share who responded with a voucher and an orange dot "
            "the share without one, and a grey line joins them.",
        ),
    ]
    in_words_of_gaps = gaps_in_words(tables)
    if in_words_of_gaps is not None:
        blocks.append(
            wrap(
                f"The targeted part is the second row. {in_words_of_gaps} Somebody who took "
                "that gap for the work of the voucher would be making a mistake that is easy "
                "to make. In the targeted part the shop decided who got a voucher, by its "
                "own way of targeting. The authors say themselves that this part has "
                '"treatment bias": who got a voucher was a choice, so the customers with a '
                "voucher can differ from the others before any voucher is given. The gap "
                "between the two groups then holds both things, the choice and the voucher, "
                "and no arithmetic can pull them apart afterwards."
            )
        )
    blocks.append(
        wrap(
            "One caution about this picture. The two parts hold different customers, and "
            "the authors do not say how each was drawn from the shop's customers. So the two "
            "differences are not two measurements of the same thing, and this page does not "
            "call the difference of the targeted part an effect. What the picture shows is "
            "how far apart two groups can lie where no chance decided. That is the reason "
            "for stage 3: who needs a discount can only be learned from a test."
        )
    )
    blocks.append(sources("discount_effect", "discount_readout"))
    return "\n\n".join(blocks)


def cannot_say(tables: Tables) -> str:
    check = the_check(tables)
    lines = [
        "**It is not about H&M, and not about fashion.** The test is about the customers of "
        "an online shop in Southeast Asia. It proves the method. A retailer would have to "
        "run such a test on its own customers, and step 3.3 writes down how.",
        "**What a voucher costs or earns.** Nobody outside the shop knows what counted as a "
        "response, how large a voucher was, or when the test ran.",
        "**Whether the ranges are a little too narrow.** The authors do not say whether one "
        "customer can stand in several rows. If one does, the ranges on this page are "
        "narrower than they should be.",
        "**For whom the voucher works.** The page gives one average over all customers of "
        "the test. A voucher can do much for some customers and nothing for others, and an "
        "average says nothing about that. This step does not split the customers by any of "
        "their facts. Somebody who cuts a test into many groups after seeing it finds a "
        "group with a large effect by chance alone. That belongs to step 3.2, with rules of "
        "its own that are written down before its results.",
        "**Whether it would come out the same again.** It is one test at one time. Another "
        "season, another voucher or another shop can give another result.",
        f"**Whether the two groups differ in something the files do not hold.** The balance "
        f"can only be checked in the {FACTS} facts of the files, and the authors do not say "
        "what they mean or when they were measured.",
    ]
    if check.verdict == NO_EFFECT:
        lines.append(
            "**That a voucher does nothing.** A range that holds zero says that this test "
            "cannot tell the difference from chance. A larger test might."
        )
    about_the_draw = cannot_say_about_the_draw(tables)
    if about_the_draw is not None:
        lines.append(about_the_draw)
    return bullets(lines)


def can_change() -> str:
    return "\n\n".join(
        [
            wrap(
                "These are choices of method that a reader may reasonably make otherwise. "
                "Each change is a new build with new figures, and it is written down on "
                "[the decisions page](decisions.md) before its result is looked at."
            ),
            bullets(
                [
                    f"The {CONFIDENCE} percent of the ranges.",
                    "The two ways of working out a range: Wilson's for a share and "
                    "Newcombe's for the difference.",
                    f"The line of the balance, {BALANCE_LINE}.",
                    "Whether the balance comes first.",
                    "Whether the targeted part is shown.",
                ]
            ),
        ]
    )


def comes_next(tables: Tables) -> str:
    verdict = the_check(tables).verdict
    if verdict in (NOT_ALIKE, CANNOT_SAY):
        return wrap(
            "The design goes on with step 3.2: a model that looks for the customers who "
            "respond because of a voucher. That step builds on this test, and by the check "
            "of this page the test does not carry it as it stands. So the owner of the "
            "project is asked how to go on before step 3.2 is started."
        )
    return wrap(
        "Step 3.2 builds on this test. A model looks for the customers who respond because "
        "of a voucher, and a rule turns its answer into a yes or a no for each customer: "
        '"give a discount" or "no discount needed". The rule is judged on customers of the '
        "random part that the model has not seen, against a voucher for everybody: how many "
        "responses it keeps and how many vouchers it saves. Its rules are written down "
        "before its results, as on this page. The owner of the project starts that step."
    )


def how_made(run: str) -> str:
    folder = VOUCHER_TEST.folder.as_posix()
    return bullets(
        [
            'The job "Load the voucher test" fetched the authors\' archive on GitHub, '
            "checked the fingerprints that are published for it and for its two files, "
            "counted the four groups of each file, compared them with the authors' counts "
            "and only then loaded the files into BigQuery, into a dataset of their own, "
            "`raw_voucher_test`. No table joins the voucher test with an H&M table. "
            "[raw_data.md](raw_data.md) has the counts.",
            "dbt gives the columns their proper types, in two views of the dataset "
            "`staging`. Those views are about single customers of the test, so nothing "
            "public reads them.",
            "dbt then builds three small result tables in the dataset `reporting`, which "
            "hold totals only: the two parts group by group, the difference of each part, "
            f"and the {FACTS} facts of the random part. The SQL, with both formulas of the "
            "ranges, is in [dbt/models/reporting](../dbt/models/reporting), in the files "
            "whose names start with `discount`.",
            "Five checks run at every build. One counts the customers of every group a "
            "second time, straight from the raw tables. One puts each end of a range of a "
            "share into the equation that defines the range. One works every figure of the "
            "difference out a second time. One makes sure that every fact is in the table "
            "once. One works the balance out a second time in another way.",
            "Tests on a made-up voucher test, whose groups and facts sit on each side of "
            "every rule, work all three tables out a second time in plain Python and try "
            "the two ranges on the examples of the papers that introduced them "
            "([tests/test_voucher_readout.py](../tests/test_voucher_readout.py)).",
            'The job "Build the discount tables" builds the three tables from the files of '
            'the test. The job "Print the answers" then prints the result tables: '
            f"[this run]({REPOSITORY}/actions/runs/{run}). Only totals are printed, and no "
            f"count of 1 to {SMALLEST_GROUP - 1} customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            "fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.voucher_page` draws the charts and writes "
            "this page from the saved tables. Before it writes, it works every range out "
            "once more and compares the counts with the authors'. A test writes the page "
            "once more and compares, so the page and the tables cannot drift apart.",
        ]
    )


# ----------------------------------------------------------------------------------------
# What has to be true of the tables before the page is written
# ----------------------------------------------------------------------------------------


def check_a_group(group: Group, published: Published) -> None:
    """Stop unless the row of one group fits together and fits the authors' counts."""
    name = f"{PARTS[group.part]}, {VOUCHER_GROUPS[group.group].lower()}"
    figures = (group.share, group.lowest, group.highest)
    holds(
        (group.customers is None) == (group.responded is None),
        f"{name}: the customers and those who responded are shown together or not at all.",
    )
    if group.customers is None:
        holds(
            all(figure is None for figure in figures),
            f"{name}: a group that is not shown has no share and no range.",
        )
        return
    holds(
        0 <= group.responded <= group.customers,
        f"{name}: no more customers responded than the group has.",
    )
    holds(
        all(
            count == 0 or count >= SMALLEST_GROUP
            for count in (group.customers, group.responded, group.customers - group.responded)
        ),
        f"{name}: no count of 1 to {SMALLEST_GROUP - 1} customers is shown, and none can be "
        "worked out.",
    )
    expected = (
        (published.with_voucher, published.with_voucher_responded)
        if group.group == WITH_VOUCHER
        else (published.without_voucher, published.without_voucher_responded)
    )
    holds(
        (group.customers, group.responded) == expected,
        f"{name}: the counts are the counts that the authors publish.",
    )
    if group.customers == 0:
        holds(
            all(figure is None for figure in figures),
            f"{name}: a group that nobody is in has no share and no range.",
        )
        return
    holds(
        all(figure is not None for figure in figures),
        f"{name}: a group that is shown has its share and its range.",
    )
    holds(
        close(group.share, group.responded / group.customers),
        f"{name}: the share is the customers who responded among the customers.",
    )
    lowest, highest = wilson_range(group.responded, group.customers)
    holds(
        close(group.lowest, lowest) and close(group.highest, highest),
        f"{name}: the range is the Wilson range of the share.",
    )
    holds(
        0 <= group.lowest <= group.share <= group.highest <= 1,
        f"{name}: the range holds its share and stays between nobody and everybody.",
    )


def check_an_effect(effect: Effect, with_voucher: Group, without: Group) -> None:
    """Stop unless the row of one part is what its two groups give."""
    name = PARTS[effect.part]
    counted = None not in (with_voucher.customers, without.customers)
    holds(
        (effect.customers is not None) == counted,
        f"{name}: the customers of the part are shown exactly when both groups are.",
    )
    if counted:
        holds(
            effect.customers == with_voucher.customers + without.customers,
            f"{name}: the customers of the part are those of its two groups.",
        )
        holds(
            (effect.share_with_a_voucher_among_customers is not None) == (effect.customers > 0),
            f"{name}: the share of customers with a voucher is there unless nobody is.",
        )
        if effect.customers:
            holds(
                close(
                    effect.share_with_a_voucher_among_customers,
                    with_voucher.customers / effect.customers,
                ),
                f"{name}: the share of customers with a voucher is their count among all.",
            )
    else:
        holds(
            effect.share_with_a_voucher_among_customers is None,
            f"{name}: no share of customers with a voucher without the counts.",
        )
    for share_of_the_part, group in (
        (effect.share_with_voucher, with_voucher),
        (effect.share_without_voucher, without),
    ):
        holds(
            (share_of_the_part is None) == (group.share is None)
            and (group.share is None or close(share_of_the_part, group.share)),
            f"{name}: the two shares are those of the two groups.",
        )
    both = with_voucher.share is not None and without.share is not None
    figures = (effect.difference, effect.lowest, effect.highest)
    holds(
        all((figure is not None) == both for figure in figures),
        f"{name}: the difference and its range are shown exactly when both shares are.",
    )
    if not both:
        return
    holds(
        close(effect.difference, with_voucher.share - without.share),
        f"{name}: the difference is the share with a voucher minus the share without.",
    )
    lowest, highest = newcombe_range(
        (with_voucher.responded, with_voucher.customers), (without.responded, without.customers)
    )
    holds(
        close(effect.lowest, lowest) and close(effect.highest, highest),
        f"{name}: the range of the difference is Newcombe's.",
    )
    holds(
        effect.lowest <= effect.difference <= effect.highest,
        f"{name}: the range of the difference holds the difference.",
    )


def check_the_balance(tables: Tables) -> None:
    """Stop unless the figures of every fact fit together, and fit the sizes of the groups."""
    with_voucher, without = of_the_part(tables, RANDOM_PART)
    sizes = (with_voucher.customers, without.customers)
    if None in sizes:
        # The read-out does not show the size of a group, so the page reads nothing from the
        # facts. The table can hold figures all the same: it hides a fact by the sizes of
        # the two groups alone, and the read-out also hides a group for the few customers
        # in it who responded, or who did not.
        return
    for row in tables["discount_balance"]:
        name = row["fact"]
        values, size = row["different_values"], row["standardised_difference"]
        errors = row["difference_in_standard_errors"]
        if sum(sizes) == 0:
            holds(
                values is None and size is None and errors is None,
                f"{name}: nothing is said about a fact when the random part holds nobody.",
            )
            continue
        holds(
            values is not None and values >= 1,
            f"{name}: a fact takes at least one value among the customers of the random part.",
        )
        holds(
            values != 1 or size is None,
            f"{name}: a fact with one value only has no difference.",
        )
        if size is not None:
            holds(
                math.isfinite(size) and math.isfinite(errors),
                f"{name}: the two figures are numbers.",
            )
            holds(
                not (size > 0 > errors or size < 0 < errors),
                f"{name}: the two figures do not point in opposite directions.",
            )
            holds(
                min(sizes) > 0,
                f"{name}: a fact is compared only if both groups hold customers.",
            )


def check_the_tables(tables: Tables, published: Mapping[int, Published] = PUBLISHED) -> None:
    """Stop unless the three tables fit together, and fit what the authors publish."""
    by_group = groups(tables)
    by_part = effects(tables)
    for (part, _), group in by_group.items():
        check_a_group(group, published[part])
    for part, effect in by_part.items():
        check_an_effect(effect, by_group[part, WITH_VOUCHER], by_group[part, WITHOUT_VOUCHER])
    balance(tables)
    check_the_balance(tables)


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def render(tables: Tables, run: str, published: Mapping[int, Published] = PUBLISHED) -> str:
    """The whole page as text. "tables" holds the three saved result tables.

    "published" are the counts that the tables are compared with. They are the authors'
    counts, and only a test hands over others, together with its made-up tables.
    """
    try:
        check_the_tables(tables, published)
    except ReadoutError as problem:
        raise FindingsError(str(problem)) from None
    blocks = [
        "# What the vouchers did: the read-out of a real test",
        "<!-- This page is written by src/retail/reports/voucher_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            "Stage 3 of this project asks who really needs a discount. A shop cannot read "
            "that from its sales. A customer who bought with a voucher might have bought "
            "without one, and no list of purchases shows which. The only way to find out is "
            "a test: some customers get a voucher by chance, the others do not, and the two "
            "groups are compared."
        ),
        wrap(
            "H&M's data holds no such test. So the project reads the published results of "
            "one that another shop ran. Lazada, an online shop in Southeast Asia, once gave "
            "vouchers to some of its customers by chance, and what happened was published "
            "together with the research paper "
            f"[DESCN (Zhong and others, KDD 2022)]({PAPER}). This page is step 3.1, the "
            "first step of stage 3. It reads that test out and asks one question: did the "
            "customers with a voucher respond more often than the customers without?"
        ),
        wrap(
            "The project sends nothing to anybody. No voucher, no e-mail and no message "
            "goes out. It only reads results that a shop published about a past test of its "
            "own. This is a personal project. Neither Lazada nor H&M has a part in it, and "
            "the voucher test is kept apart from H&M's data: it proves the method, and it "
            "says nothing about H&M's customers."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## The test and its two files",
        the_test(tables),
        "## Step one of the check: are the two groups alike?",
        the_balance_part(tables),
        "## The two groups of the test",
        the_two_groups(tables),
        "## Step two of the check: did the voucher change the response?",
        the_difference_part(tables),
        "## The targeted part, next to the test",
        the_targeted_part(tables),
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
    return saved_answers(VOUCHER_TEST)


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = voucher_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {voucher_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
