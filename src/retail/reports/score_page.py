"""Write the page of step 3.3, first half: the discount score and its test.

    uv run python -m retail.reports.score_page

draws the charts (score_charts.py) and writes docs/discount_score.md. Both are made from the
saved result tables in reports/discount_score, reports/replay and reports/customer_groups
(collect_answers.py), and from nothing else.

The rules are not made here. How the score is put together, what its test asks and what
counts as passing was written down in docs/decisions.md and in discount_score.py before a
score was worked out for any customer of the real data. This file reads the result off the
tables by those rules and puts it into plain words. The test is worked out in one place, the
function "the_check" of discount_score.py.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "a smaller share" or "ahead". Each such claim is either tested
against the tables before the sentence is written (the function "holds" of findings.py), or
the sentence is chosen by what the tables say. This file was written before the tables had
been built from the full data, so it has a sentence for every outcome: the score passes its
test, one of the two pass lines fails, or both do. The tables decide which.

Before the page is written, the six tables are compared with each other, with the weeks of
the replay of step 2.3 and with the customer groups of step 2B.1.

Figures that the tables leave empty. No page of the project shows a count of 1 to 9
customers, so the tables leave such a count empty, together with the figures that rest on
it. The page then writes "not shown" in a table and leaves out a sentence that would need
the figure. It never works such a count out from the figures around it: a sum with a part
that is not shown is not written. The real tables hold many thousands of customers in
almost every cell, so this matters most for the made-up tables of the tests.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from datetime import timedelta
from pathlib import Path

from retail.propensity.plan import the_plan
from retail.reports import score_charts
from retail.reports.answers import (
    CUSTOMER_GROUPS,
    DISCOUNT_SCORE,
    REPLAY,
    SMALLEST_GROUP,
    AnswersError,
)
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.customer_groups import FREQUENT, GONE, GROUPS, NO_PURCHASE_YET
from retail.reports.discount_score import (
    ALL_SCORED,
    ANSWER_NO,
    ANSWER_YES,
    BAND_WIDTH,
    BOUGHT_ANYWAY,
    DOES_NOT_PASS,
    LINES,
    LIVE_WEEKS,
    LOOKS_BACK_WEEKS,
    NO_BY_THE_SCORE,
    NOTE_SENTENCES,
    NOTES,
    PART_IS_HIGH_FROM,
    PASSES,
    PULL_PIECES,
    REDUCED_AT_MOST_PERCENT,
    REDUCED_SHARE_LATER,
    REGULAR_PRICE_TOP_PERCENT,
    RULES,
    STEADY_WEEKS_LATER,
    WEEKS_NEEDED,
    WHO,
    YES_BY_PART_2_ALONE,
    YES_BY_THE_SCORE,
    YES_FROM_SCORE,
    PassLine,
    ScoreError,
    bought_anyway_holds_in,
    reduced_share_later_holds_in,
    the_check,
)
from retail.reports.findings import (
    REPOSITORY,
    FindingsError,
    bullets,
    holds,
    in_a_row,
    share,
    whole,
    wrap,
)
from retail.reports.findings import table as table_of_words
from retail.reports.groups_charts import NOT_SHOWN
from retail.reports.groups_page import cell, close, sources, table
from retail.reports.markdown_page import in_a_word
from retail.reports.score_charts import bands, groups, notes, totals, weeks

PAGE = Path("docs/discount_score.md")
# The commit that holds the rules of this step and the SQL that carries them out. It was
# pushed before a discount score was worked out for any customer of the real data.
RULES_COMMIT = "bf9b1d3002d96a3e0534cdd1dd49b9fd2be365aa"
# The run of GitHub's checks in which the tables were first built in BigQuery: on the
# sample, a tenth of the customers. Its log shows counts only, and nobody looked at the
# tables of the sample.
FIRST_TRIAL = "52402627360"
# The run of "Build the discount score" in which the tables were built from the full data.
FIRST_BUILD = "52405535478"
# The commits between the rules and that run, each with what it changed. None changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The commit that holds the code of this page, with a sentence for every outcome. It was
# pushed before any result was printed. A commit cannot name itself, so this line is filled
# in afterwards, and the page says so.
PAGE_CODE_COMMIT = "3580736e797d068d9ddeab5be92236c98c6b63f9"
# The heading under which docs/decisions.md lists what happened in the build and whatever
# was changed on this page after the result was known.
WHAT_HAPPENED = "What happened when the discount score was built"

# Who gets each of the four notes, by the first rule that fits, with what the rule means for
# the customer. A no with a high part 2 does not mean a likely buyer: it means that part 1
# is too low for a yes with the part 2 that the customer has.
WHO_GETS_A_NOTE = (
    "The answer is yes.",
    f"The answer is no, and part 2 is {PART_IS_HIGH_FROM} or more: the customer bought much "
    "at reduced prices, and is too likely to buy for a yes.",
    f"The answer is no, and both parts are below {PART_IS_HIGH_FROM}: the customer is among "
    "the likelier buyers, and bought little at reduced prices.",
    f"The answer is no, part 2 is below {PART_IS_HIGH_FROM} and part 1 is "
    f"{PART_IS_HIGH_FROM} or more: the customer is among the less likely buyers, and bought "
    "little at reduced prices.",
)

# The words of a week in the tables of the test.
HOLDS = "holds"
DOES_NOT_HOLD = "does not hold"
NOT_JUDGED = "not judged"

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{score_charts.FOLDER.as_posix()}/{name}.png)"


def count(value: object) -> str:
    """A count in a table of the page, or "not shown"."""
    return cell(value, whole)


def part(value: object, nothing_to_count: bool = False) -> str:
    """A share in a table of the page: "not shown", or blank where nobody could be counted."""
    return cell(value, share, nothing_to_count)


def digits_for(*shares: float) -> int:
    """How many digits after the point shares need so that different shares read differently."""
    for digits in (1, 2):
        if len({share(value, digits) for value in shares}) == len(set(shares)):
            return digits
    return 3


def side_by_side(one: float, other: float) -> tuple[str, str]:
    """Two shares as text, with as many digits as it takes to tell them apart."""
    digits = digits_for(one, other)
    return share(one, digits), share(other, digits)


def added_up(rows: Rows, column: str) -> int | None:
    """A column added up over rows, or nothing if a part of the sum is not shown."""
    values = [row[column] for row in rows]
    return None if None in values else sum(values)


def one_of(top: object, bottom: object) -> float | None:
    """One count divided by another, or nothing if one is not shown or there is none."""
    if top is None or bottom is None or bottom == 0:
        return None
    return top / bottom


def weeks_in_words(number: int) -> str:
    return f"{in_a_word(number)} week" if number == 1 else f"{in_a_word(number)} weeks"


def from_to(some_weeks: Rows) -> str:
    """The first and the last day of a run of weeks: "1 Jul 2020 to 22 Sep 2020"."""
    return f"{day_text(some_weeks[0]['week_start'])} to {day_text(some_weeks[-1]['last_day'])}"


def in_a_week(holds_in_the_week: object) -> str:
    """Whether a pass line holds in a week, in the words of the tables of the page."""
    if holds_in_the_week is None:
        return NOT_JUDGED
    return HOLDS if holds_in_the_week else DOES_NOT_HOLD


def with_a_later_week(tables: Tables) -> Rows:
    """The live weeks whose week of "steady" is a live week as well."""
    rows = weeks(tables)
    return rows[: len(rows) - STEADY_WEEKS_LATER]


def smallest_equal_parts() -> int:
    """The smallest number that both parts can be for a yes: 71 for a line of 50."""
    return next(value for value in range(101) if value * value >= 100 * YES_FROM_SCORE)


# ----------------------------------------------------------------------------------------
# The verdict
# ----------------------------------------------------------------------------------------


def not_judged(line: PassLine) -> str:
    """A sentence about the weeks of a line that could not be judged, if there are any."""
    if line.weeks_not_judged == 0:
        return ""
    it_does = "It does" if line.weeks_not_judged == 1 else "They do"
    return (
        f" {weeks_in_words(line.weeks_not_judged).capitalize()} could not be judged, "
        f"because a count that the line needs is not shown. {it_does} not count as a week "
        f"in which the line holds."
    )


def first_line_in_words(tables: Tables) -> str:
    """What the tables say about the first pass line."""
    line = the_check(tables).bought_anyway
    everybody, yes = totals(tables)[ALL_SCORED], totals(tables)[YES_BY_THE_SCORE]
    text = (
        f'"{BOUGHT_ANYWAY}": in {line.weeks_that_hold} of the {line.weeks} weeks a smaller '
        f"share of the customers with a yes bought in the week than of all scored "
        f"customers, and at least {WEEKS_NEEDED} were asked for.{not_judged(line)}"
    )
    if yes["share_that_bought"] is not None and everybody["share_that_bought"] is not None:
        of_yes, of_all = side_by_side(yes["share_that_bought"], everybody["share_that_bought"])
        text += (
            f" Over all weeks together, {of_yes} of the customers with a yes bought in "
            f"their week, and {of_all} of all scored customers."
        )
    return text


def second_line_in_words(tables: Tables) -> str:
    """What the tables say about the second pass line."""
    line = the_check(tables).reduced_share_later
    yes, no = totals(tables)[YES_BY_THE_SCORE], totals(tables)[NO_BY_THE_SCORE]
    text = (
        f'"{REDUCED_SHARE_LATER}": in {line.weeks_that_hold} of the {line.weeks} weeks the '
        f"customers with a yes who bought paid a reduced price for a larger share of their "
        f"pieces than the customers with a no who bought, and at least {WEEKS_NEEDED} were "
        f"asked for.{not_judged(line)}"
    )
    if yes["reduced_share"] is not None and no["reduced_share"] is not None:
        of_yes, of_no = side_by_side(yes["reduced_share"], no["reduced_share"])
        text += (
            f" Over all weeks together, {of_yes} of the pieces that customers with a yes "
            f"bought in their week were reduced, and {of_no} of the pieces of the customers "
            f"with a no."
        )
    return text


def verdict_in_words(tables: Tables) -> str:
    """The verdict as one paragraph: what was asked for and what came out."""
    check = the_check(tables)
    first, second = check.lines
    if check.passes:
        opening = (
            f"**{PASSES}.** Both pass lines that were set in advance hold in at least "
            f"{WEEKS_NEEDED} of the {LIVE_WEEKS} live weeks."
        )
    elif first.holds:
        opening = (
            f'**{DOES_NOT_PASS}.** The second pass line, "{REDUCED_SHARE_LATER}", does not '
            f"hold in enough weeks. The first one does."
        )
    elif second.holds:
        opening = (
            f'**{DOES_NOT_PASS}.** The first pass line, "{BOUGHT_ANYWAY}", does not hold in '
            f"enough weeks. The second one does."
        )
    else:
        opening = (
            f"**{DOES_NOT_PASS}.** Neither of the two pass lines that were set in advance "
            f"holds in enough weeks."
        )
    return wrap(f"{opening} {first_line_in_words(tables)} {second_line_in_words(tables)}")


# ----------------------------------------------------------------------------------------
# In short
# ----------------------------------------------------------------------------------------


def how_many_have_a_yes(tables: Tables) -> str | None:
    """How many of the scored customers have a yes, over all weeks and in a single week."""
    everybody, yes = totals(tables)[ALL_SCORED], totals(tables)[YES_BY_THE_SCORE]
    if yes["customer_weeks"] is None or everybody["customer_weeks"] is None:
        return None
    text = (
        f"**{share(yes['share_of_scored_customer_weeks'])} of the scored customers have a "
        f"yes.** Over the {LIVE_WEEKS} live weeks a score was given "
        f"{whole(everybody['customer_weeks'])} times, where a customer who has a score in "
        f"three weeks counts three times. {whole(yes['customer_weeks'])} of those scores "
        f"are {YES_FROM_SCORE} or more."
    )
    in_a_single_week = [week["yes_customers"] for week in weeks(tables)]
    if None not in in_a_single_week:
        low, high = min(in_a_single_week), max(in_a_single_week)
        text += (
            f" In every single week {whole(low)} customers have a yes."
            if low == high
            else f" In a single week between {whole(low)} and {whole(high)} customers have a yes."
        )
    return text


def against_the_simple_rule(tables: Tables) -> str:
    """The score next to the simple rule, by both measures of the test, in words."""
    score, simple = totals(tables)[YES_BY_THE_SCORE], totals(tables)[YES_BY_PART_2_ALONE]
    sentences = []
    if score["share_that_bought"] is None or simple["share_that_bought"] is None:
        sentences.append(
            "How many of the customers of each bought in their week cannot be set side by "
            "side: a count that the comparison needs is not shown."
        )
    else:
        of_score, of_simple = side_by_side(score["share_that_bought"], simple["share_that_bought"])
        if score["share_that_bought"] < simple["share_that_bought"]:
            sentences.append(
                f"Fewer of the customers that the score picks bought in their week: "
                f"{of_score}, against {of_simple} of the customers of the simple rule. By "
                f"the first measure the score is ahead: it picks fewer customers who buy "
                f"anyway."
            )
        elif score["share_that_bought"] > simple["share_that_bought"]:
            sentences.append(
                f"More of the customers that the score picks bought in their week: "
                f"{of_score}, against {of_simple} of the customers of the simple rule. By "
                f"the first measure the simple rule is ahead."
            )
        else:
            sentences.append(
                f"As many of the customers of each bought in their week: {of_score}. By the "
                f"first measure neither is ahead."
            )
    if score["reduced_share"] is None or simple["reduced_share"] is None:
        sentences.append(
            "What the buyers of each paid cannot be set side by side: a count that the "
            "comparison needs is not shown, or one of the two bought no piece that could be "
            "compared."
        )
    else:
        of_score, of_simple = side_by_side(score["reduced_share"], simple["reduced_share"])
        if score["reduced_share"] > simple["reduced_share"]:
            sentences.append(
                f"When they bought, the customers of the score paid a reduced price for a "
                f"larger share of their pieces: {of_score}, against {of_simple}. By the "
                f"second measure the score is ahead as well."
                if score["share_that_bought"] is not None
                and simple["share_that_bought"] is not None
                and score["share_that_bought"] < simple["share_that_bought"]
                else f"When they bought, the customers of the score paid a reduced price "
                f"for a larger share of their pieces: {of_score}, against {of_simple}. By "
                f"the second measure the score is ahead."
            )
        elif score["reduced_share"] < simple["reduced_share"]:
            sentences.append(
                f"When they bought, the customers of the simple rule paid a reduced price "
                f"for a larger share of their pieces: {of_simple}, against {of_score} for "
                f"the customers of the score. By the second measure the simple rule is "
                f"ahead, as a rule that picks by reduced prices alone can be expected to be."
            )
        else:
            sentences.append(
                f"When they bought, the customers of each paid a reduced price for the same "
                f"share of their pieces: {of_score}. By the second measure neither is ahead."
            )
    return " ".join(sentences)


def steady_in_words(tables: Tables) -> str | None:
    """How many yes customers still have a yes four weeks later, over the weeks that count."""
    rows = with_a_later_week(tables)
    yes = added_up(rows, "yes_customers")
    still = added_up(rows, "yes_customers_still_yes_later")
    a_no = added_up(rows, "yes_customers_with_a_no_later")
    no_score = added_up(rows, "yes_customers_without_a_score_later")
    if None in (yes, still, a_no, no_score) or not yes:
        return None
    return (
        f"Of the customers with a yes in one of the first {len(rows)} live weeks, "
        f"{share(still / yes)} still had a yes {STEADY_WEEKS_LATER} weeks later. "
        f"{share(a_no / yes)} had a no then, and {share(no_score / yes)} had no score any "
        f"more, because they had not bought in the {LOOKS_BACK_WEEKS} weeks before the "
        f"later week."
    )


FORESEEABLE = (
    f"**The first pass line was foreseeable, and the rules said so before the result.** A "
    f"yes needs a score of {YES_FROM_SCORE}, so a customer with a yes stands in the lower "
    f"half of the order of the purchase model, and [step 2.3](replay.md) had shown that "
    f"this order holds on these very weeks. So the first line makes sure that the score was "
    f"put together as designed, and the second line is the one that could go either way."
)


def foreseeable(tables: Tables) -> str:
    """What was foreseeable about the first pass line, and whether it came out that way."""
    line = the_check(tables).bought_anyway
    if line.holds:
        return f"{FORESEEABLE} The first line holds, and that is no new finding."
    judged = line.weeks - line.weeks_not_judged
    if judged < WEEKS_NEEDED:
        why = (
            f"Only {judged} of the {line.weeks} weeks could be judged, which is fewer than "
            f"the {WEEKS_NEEDED} that the line needs."
        )
    else:
        why = (
            "In too many weeks the customers with a yes bought as often as the scored "
            "customers in general, or more often."
        )
    return (
        f"{FORESEEABLE} The first line does not hold in enough weeks all the same. That was "
        f"not expected. {why}"
    )


NOT_A_CHANCE = (
    "**The score is not the chance that a discount works.** H&M's data holds purchases only "
    "and never says who was offered a discount, so nothing in it can show what a discount "
    'changes. The score sorts customers by two things that are known. And "reduced" is a '
    "guess: the [markdown check](markdown_check.md) of step 1.3 asked whether a reduced "
    'price can be read from the prices, and its answer was "no". The owner of the project '
    "allowed the label for this score as an exception."
)


def in_short(tables: Tables) -> str:
    items = [verdict_in_words(tables).replace("\n", " "), foreseeable(tables)]
    how_many = how_many_have_a_yes(tables)
    if how_many:
        items.append(how_many)
    items.append(
        f'**Next to a simple rule.** The rule "part 2 alone" needs no model: in each week '
        f"it picks as many customers as the score gives a yes, by their part 2 only. "
        f"{against_the_simple_rule(tables)}"
    )
    steady = steady_in_words(tables)
    if steady:
        items.append(f"**How steady the answer is.** {steady}")
    items.append(NOT_A_CHANCE)
    return bullets(items)


# ----------------------------------------------------------------------------------------
# The rules
# ----------------------------------------------------------------------------------------


def rules_first() -> str:
    lines = [
        wrap(
            "How the score is put together, what its test asks and what counts as passing "
            "was written down before a discount score was worked out for any customer of "
            "the real data: on [the decisions page](decisions.md#during-stage-3), under "
            '"Step 3.3, first half", and in the code of '
            f"[this commit]({REPOSITORY}/commit/{RULES_COMMIT}). After that commit the "
            f"tables were first built on a tenth of the customers, in "
            f"[these checks]({REPOSITORY}/actions/runs/{FIRST_TRIAL}). Their log shows "
            f"counts only, and nobody looked at the tables of that trial. Then the tables "
            f"were built once from the full data, in "
            f"[this run]({REPOSITORY}/actions/runs/{FIRST_BUILD}). No rule, limit, note or "
            f"pass line was changed because of a result."
        )
    ]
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
    lines.append(wrap(FORESEEABLE))
    if PAGE_CODE_COMMIT:
        lines.append(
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
    return "\n\n".join(lines)


def how_the_score_is_put_together() -> str:
    equal = smallest_equal_parts()
    return "\n\n".join(
        [
            wrap(
                "On the first morning of a week, H&M's data knows two things about a "
                "customer that bear on a discount. The score is built from them, and from "
                "nothing else."
            ),
            bullets(
                [
                    "**Part 1: how unlikely the customer is to buy in the week on their "
                    "own.** A discount for a customer who buys anyway is money given away. "
                    "Part 1 comes from the order of the purchase model of stage 2.",
                    "**Part 2: how much of what the customer bought was bought at a reduced "
                    "price.** A customer who has always paid the regular price shows no "
                    "sign that a lower price moves them.",
                ]
            ),
            wrap(
                f"Each part is a whole number from 0 to 100. The score is part 1 times "
                f"part 2, divided by 100, so it is high only if both parts are high. The "
                f'answer is yes, "{ANSWER_YES}", from a score of {YES_FROM_SCORE} on, and '
                f'no, "{ANSWER_NO}", below it. Two parts of {equal} each are just enough '
                f"for a yes, and so is a part 1 of 100 with a part 2 of {YES_FROM_SCORE}. "
                f"No customer with a part 1 below {YES_FROM_SCORE} can have a yes, whatever "
                f"they paid. The answer is never a percentage and never an amount: how "
                f"large a discount is stays the decision of a person."
            ),
            table_of_words(
                ["", "The rule"], [[f"**{name}**", rule] for name, rule in RULES.items()], words=2
            ),
            wrap(
                "**The notes.** Next to the answer, every scored customer gets one of four "
                'notes for the marketing team. "Their 12 products" are the '
                "[ranked list](judged_lists.md) of stage 4. A note is a hint in words. No "
                "note is tested: the data holds nobody who was shown a combo or something "
                "new, so nothing in it can say what either would do."
            ),
            table_of_words(
                ["", "The note", "Who gets it"],
                [
                    [str(number), sentence, rule]
                    for number, (sentence, rule) in enumerate(
                        zip(NOTE_SENTENCES, WHO_GETS_A_NOTE, strict=True), start=1
                    )
                ],
                words=3,
            ),
        ]
    )


# ----------------------------------------------------------------------------------------
# The test, week by week
# ----------------------------------------------------------------------------------------


def no_buyers(week: Row) -> object:
    """The customers with a no who bought in a week, where the table says what they paid."""
    if week["no_pieces"] is None:
        return None
    return week["scored_customers_who_bought"] - week["yes_customers_who_bought"]


def first_line_table(tables: Tables) -> str:
    rows = [
        [
            day_text(week["week_start"]),
            count(week["scored_customers"]),
            count(week["yes_customers"]),
            part(week["share_of_scored_customers_with_a_yes"]),
            part(week["share_of_scored_customers_who_bought"]),
            part(week["share_of_yes_customers_who_bought"], week["yes_customers"] == 0),
            in_a_week(week["bought_anyway_holds"]),
        ]
        for week in weeks(tables)
    ]
    everybody, yes = totals(tables)[ALL_SCORED], totals(tables)[YES_BY_THE_SCORE]
    rows.append(
        [
            f"**All {LIVE_WEEKS} weeks**",
            count(everybody["customer_weeks"]),
            count(yes["customer_weeks"]),
            part(yes["share_of_scored_customer_weeks"]),
            part(everybody["share_that_bought"], everybody["customer_weeks"] == 0),
            part(yes["share_that_bought"], yes["customer_weeks"] == 0),
            "",
        ]
    )
    return table(
        [
            "Week from",
            "Scored customers",
            "With a yes",
            "Share with a yes",
            "Of all scored customers: bought in the week",
            "Of the customers with a yes: bought in the week",
            f'"{BOUGHT_ANYWAY}"',
        ],
        rows,
    )


def second_line_table(tables: Tables) -> str:
    rows = [
        [
            day_text(week["week_start"]),
            count(week["yes_customers_who_bought"]),
            count(week["yes_pieces"]),
            part(week["yes_reduced_share"], week["yes_pieces"] == 0),
            count(no_buyers(week)),
            count(week["no_pieces"]),
            part(week["no_reduced_share"], week["no_pieces"] == 0),
            in_a_week(week["reduced_share_later_holds"]),
        ]
        for week in weeks(tables)
    ]
    yes, no = totals(tables)[YES_BY_THE_SCORE], totals(tables)[NO_BY_THE_SCORE]
    rows.append(
        [
            f"**All {LIVE_WEEKS} weeks**",
            count(yes["customer_weeks_that_bought"]),
            count(yes["pieces"]),
            part(yes["reduced_share"], yes["pieces"] == 0),
            count(no["customer_weeks_that_bought"]),
            count(no["pieces"]),
            part(no["reduced_share"], no["pieces"] == 0),
            "",
        ]
    )
    return table(
        [
            "Week from",
            "Customers with a yes who bought",
            "Their pieces",
            "Of them reduced",
            "Customers with a no who bought",
            "Their pieces",
            "Of them reduced",
            f'"{REDUCED_SHARE_LATER}"',
        ],
        rows,
    )


def rests_on_few(tables: Tables) -> str | None:
    """How few customers with a yes bought at all, set against those with a no."""
    yes, no = totals(tables)[YES_BY_THE_SCORE], totals(tables)[NO_BY_THE_SCORE]
    needed = (
        yes["customer_weeks_that_bought"],
        yes["pieces"],
        no["customer_weeks_that_bought"],
        no["pieces"],
    )
    if None in needed:
        return None
    text = (
        f"Only customers who bought in a week show what they paid. Over the {LIVE_WEEKS} "
        f"weeks that was {whole(yes['customer_weeks_that_bought'])} times a customer with a "
        f"yes, with {whole(yes['pieces'])} pieces that could be compared, and "
        f"{whole(no['customer_weeks_that_bought'])} times a customer with a no, with "
        f"{whole(no['pieces'])} pieces."
    )
    # Said only if the tables show it.
    if yes["customer_weeks_that_bought"] < no["customer_weeks_that_bought"]:
        text += (
            " A yes needs a customer who is unlikely to buy, so the second line rests on "
            "the smaller of the two groups."
        )
    return text


def the_test(tables: Tables) -> str:
    rows = weeks(tables)
    check = the_check(tables)
    first, second = check.lines
    blocks = [
        wrap(
            f"The score was tested on the last {len(rows)} weeks of the data, from "
            f"{from_to(rows)}, one after the other. For each week every scored customer got "
            f"their two parts, their score and their answer from what was known before the "
            f"first day of the week. Only then was it read what happened in the week: who "
            f"bought, and what the buyers paid."
        ),
        wrap(
            f"**The first pass line: bought anyway.** {RULES['The first pass line, bought anyway']}"
        ),
        picture(
            "bought_by_week",
            f"Two lines over the {len(rows)} live weeks: the share of all scored customers "
            f"who bought in the week, and the share of the customers with a yes who bought "
            f'in the week. The pass line "{BOUGHT_ANYWAY}" holds in '
            f"{first.weeks_that_hold} of the {first.weeks} weeks.",
        ),
        first_line_table(tables),
        wrap(
            f'"{HOLDS.capitalize()}" means that a smaller share of the customers with a yes '
            f"bought in the week than of all scored customers. The two shares are compared "
            f"as fractions of whole numbers, so no rounding decides a week. The row of all "
            f"weeks counts a customer once for each week in which they have a score."
        ),
        wrap(
            f"**The second pass line: reduced share later.** "
            f"{RULES['The second pass line, reduced share later']} "
            f"{RULES['What happened in a week']}"
        ),
        picture(
            "reduced_share_by_week",
            f"Two lines over the {len(rows)} live weeks: the share of the pieces bought in "
            f"the week that were reduced, for the customers with a yes and for the "
            f'customers with a no. The pass line "{REDUCED_SHARE_LATER}" holds in '
            f"{second.weeks_that_hold} of the {second.weeks} weeks.",
        ),
        second_line_table(tables),
    ]
    few = rests_on_few(tables)
    if few:
        blocks.append(wrap(few))
    blocks.append(verdict_in_words(tables))
    blocks.append(sources("discount_score_lines", "discount_score_weekly", "discount_score"))
    return "\n\n".join(blocks)


# ----------------------------------------------------------------------------------------
# Next to a simple rule
# ----------------------------------------------------------------------------------------


def weeks_in_which(tables: Tables, ahead: Callable[[Row], bool | None]) -> tuple[int, int]:
    """In how many weeks something is true, and in how many it can be said at all."""
    answers = [ahead(week) for week in weeks(tables)]
    return sum(1 for answer in answers if answer is True), sum(
        1 for answer in answers if answer is not None
    )


def fewer_bought_than_by_the_simple_rule(week: Row) -> bool | None:
    """True if fewer yes customers of the score bought in the week than of the simple rule.

    Both pick the same number of customers in a week, so the two counts can be compared as
    they are.
    """
    score, simple = week["yes_customers_who_bought"], week["part_2_alone_customers_who_bought"]
    if score is None or simple is None:
        return None
    return score < simple


def more_reduced_than_by_the_simple_rule(week: Row) -> bool | None:
    """True if the yes customers of the score had the larger reduced share in the week."""
    needed = (
        week["yes_pieces"],
        week["yes_reduced_pieces"],
        week["part_2_alone_pieces"],
        week["part_2_alone_reduced_pieces"],
    )
    if None in needed or week["yes_pieces"] == 0 or week["part_2_alone_pieces"] == 0:
        return None
    return (
        week["yes_reduced_pieces"] * week["part_2_alone_pieces"]
        > week["part_2_alone_reduced_pieces"] * week["yes_pieces"]
    )


def simple_rule_table(tables: Tables) -> str:
    by_name = totals(tables)
    rows = [
        [
            name,
            count(by_name[name]["customer_weeks"]),
            count(by_name[name]["customer_weeks_that_bought"]),
            part(by_name[name]["share_that_bought"], by_name[name]["customer_weeks"] == 0),
            count(by_name[name]["pieces"]),
            part(by_name[name]["reduced_share"], by_name[name]["pieces"] == 0),
        ]
        for name in WHO
    ]
    return table(
        [
            "",
            "Customer-weeks",
            "Of them with a purchase in the week",
            "Share",
            "Pieces bought in the week",
            "Of them reduced",
        ],
        rows,
    )


def simple_rule_by_week(tables: Tables) -> str:
    rows = [
        [
            day_text(week["week_start"]),
            count(week["yes_customers"]),
            part(week["share_of_yes_customers_who_bought"], week["yes_customers"] == 0),
            part(week["share_of_part_2_alone_customers_who_bought"], week["yes_customers"] == 0),
            part(week["yes_reduced_share"], week["yes_pieces"] == 0),
            part(week["part_2_alone_reduced_share"], week["part_2_alone_pieces"] == 0),
        ]
        for week in weeks(tables)
    ]
    return table(
        [
            "Week from",
            "Customers picked by each",
            "The score: bought in the week",
            "Part 2 alone: bought in the week",
            "The score: pieces reduced",
            "Part 2 alone: pieces reduced",
        ],
        rows,
    )


def simple_rule_week_by_week(tables: Tables) -> str:
    """In how many single weeks the score is ahead of the simple rule, by each measure.

    A week counts only if both of its figures are shown. If no week is left, the sentence
    says so and names no number of weeks.
    """
    all_weeks = len(weeks(tables))
    fewer, said = weeks_in_which(tables, fewer_bought_than_by_the_simple_rule)
    more, said_of_prices = weeks_in_which(tables, more_reduced_than_by_the_simple_rule)
    if said == 0:
        first = (
            "Week by week, the buyers of the two cannot be set side by side: in every week "
            "a count that the comparison needs is not shown."
        )
    else:
        of_the_weeks = (
            f"the {said} weeks"
            if said == all_weeks
            else f"the {said} weeks in which both counts are shown"
        )
        first = (
            f"Week by week: in {fewer} of {of_the_weeks}, fewer customers of the score "
            f"bought in the week than customers of the simple rule."
        )
    if said_of_prices == 0:
        second = (
            "What the buyers of the two paid cannot be set side by side in any single "
            "week: a count is not shown, or one of the two bought no piece that could be "
            "compared."
        )
    else:
        of_the_weeks = (
            f"the {said_of_prices} weeks"
            if said_of_prices == all_weeks
            else f"the {said_of_prices} weeks in which both can be compared"
        )
        second = (
            f"In {more} of {of_the_weeks}, the buyers among the customers of the score "
            f"paid a reduced price for a larger share of their pieces than the buyers "
            f"among the customers of the simple rule."
        )
    return f"{first} {second}"


def the_simple_rule(tables: Tables) -> str:
    return "\n\n".join(
        [
            wrap(
                "Every model and every score of this project is set against something "
                f"simple. {RULES['Against a simple rule']}"
            ),
            wrap(
                "The simple rule has no pass line, because the two do not aim at the same "
                "thing. It picks by reduced prices alone, so it can be expected to be ahead "
                "in what its customers pay. It knows nothing of who is likely to buy, so it "
                "can be expected to pick more customers who buy in their week anyway. The "
                "tables say what happened:"
            ),
            wrap(against_the_simple_rule(tables)),
            picture(
                "score_and_simple_rule",
                "Two panels of bars for four groups of customers over all live weeks: all "
                "scored customers, those with a yes by the score, those with a no by the "
                "score, and those that the simple rule would pick. The left panel shows the "
                "share who bought in their week, the right panel the share of their pieces "
                "that were reduced.",
            ),
            simple_rule_table(tables),
            wrap(
                'A "customer-week" is one customer with a score in one week. The pieces are '
                "those of products that had a regular price on the first day of the week."
            ),
            wrap(simple_rule_week_by_week(tables)),
            simple_rule_by_week(tables),
            sources("discount_score", "discount_score_weekly"),
        ]
    )


# ----------------------------------------------------------------------------------------
# Steady
# ----------------------------------------------------------------------------------------


def steady_table(tables: Tables) -> str:
    rows = []
    for week in with_a_later_week(tables):
        later = week["week_start"] + timedelta(weeks=STEADY_WEEKS_LATER)
        rows.append(
            [
                day_text(week["week_start"]),
                day_text(later),
                count(week["yes_customers"]),
                count(week["yes_customers_still_yes_later"]),
                part(week["share_of_yes_customers_still_yes_later"], week["yes_customers"] == 0),
                count(week["yes_customers_with_a_no_later"]),
                count(week["yes_customers_without_a_score_later"]),
            ]
        )
    return table(
        [
            "Week from",
            "Looked up again in the week from",
            "Customers with a yes",
            "Still a yes",
            "Share",
            "A no then",
            "No score then",
        ],
        rows,
        words=2,
    )


def how_steady(tables: Tables) -> str:
    rows = with_a_later_week(tables)
    blocks = [
        wrap(
            f"A marketing team cannot work with an answer that changes from week to week. "
            f"{RULES['Steady']} That leaves the first {len(rows)} of the {LIVE_WEEKS} live "
            f"weeks. Nobody can say in advance how steady is steady enough, so this "
            f"read-out has no pass line."
        )
    ]
    steady = steady_in_words(tables)
    if steady:
        blocks.append(wrap(steady))
    blocks.append(steady_table(tables))
    blocks.append(
        wrap(
            "An answer changes if one of the two parts moves far enough. Part 1 falls when "
            "the customer bought in the meantime, because the model then sees a likelier "
            f"buyer. Part 2 moves because the {LOOKS_BACK_WEEKS} weeks before the later "
            "week hold other purchases."
        )
    )
    blocks.append(sources("discount_score_weekly"))
    return "\n\n".join(blocks)


# ----------------------------------------------------------------------------------------
# The bands, the groups and the notes
# ----------------------------------------------------------------------------------------


def band_table(tables: Tables) -> str:
    rows = [
        [
            str(band["band"]),
            "yes" if band["answer_is_yes"] else "no",
            count(band["customer_weeks"]),
            part(band["share_of_customer_weeks"]),
            count(band["customer_weeks_that_bought"]),
            part(band["share_that_bought"], band["customer_weeks"] == 0),
        ]
        for band in bands(tables)
    ]
    return table(
        [
            "Score",
            "Answer",
            "Customer-weeks",
            "Share of all",
            "Of them with a purchase in the week",
            "Share",
        ],
        rows,
        words=2,
    )


def highest_and_lowest(
    figures: Sequence[tuple[str, object]],
) -> tuple[tuple[str, float], tuple[str, float]] | None:
    """The name with the highest figure and the name with the lowest, each with its figure.

    Nothing if fewer than two figures are shown, or if the highest and the lowest are the
    same number. Of two names with the same figure, the one that comes first is named.
    """
    known = [(name, float(figure)) for name, figure in figures if figure is not None]
    if len(known) < 2:
        return None
    highest = max(known, key=lambda pair: pair[1])
    lowest = min(known, key=lambda pair: pair[1])
    return None if highest[1] == lowest[1] else (highest, lowest)


def among_the_shown(figures: Sequence[object], counted: Sequence[object]) -> str:
    """Words for a sentence about a highest or lowest figure, if some figure is not shown."""
    hidden = any(
        figure is None and number != 0 for figure, number in zip(figures, counted, strict=True)
    )
    return ", among the figures that are shown" if hidden else ""


def the_bands(tables: Tables) -> str:
    rows = bands(tables)
    blocks = [
        wrap(
            f"The table and the chart show the scores of all {LIVE_WEEKS} live weeks in "
            f"bands of {BAND_WIDTH} points. The last band also holds a score of exactly "
            f"100. A customer with a score in several weeks counts once for each week."
        )
    ]
    sizes = highest_and_lowest(
        [(str(band["band"]), band["share_of_customer_weeks"]) for band in rows]
    )
    by_name = {str(band["band"]): band for band in rows}
    if sizes:
        (largest, largest_share), _ = sizes
        text = f'Most scores lie in the band "{largest}": {share(largest_share)} of all' + (
            among_the_shown([band["share_of_customer_weeks"] for band in rows], [1 for _ in rows])
        )
        # Why a score is low is said only if the largest band is one of the low ones.
        if not by_name[largest]["answer_is_yes"]:
            text += (
                ". A score is low if either part is low: the customer is likely to buy "
                "anyway, or has hardly bought at a reduced price, or both"
            )
        blocks.append(wrap(f"{text}."))
    bought = highest_and_lowest([(str(band["band"]), band["share_that_bought"]) for band in rows])
    if bought:
        (most, most_share), (least, least_share) = bought
        high, low = side_by_side(most_share, least_share)
        # The tables decide which of the two sentences is written.
        as_built = (
            "That is what the way the score is built leads one to expect: a high score "
            "needs a high part 1, and part 1 is high for the customers whom the model "
            "expects to stay away."
            if by_name[most]["band_order"] < by_name[least]["band_order"]
            else "The way the score is built leads one to expect the opposite: a high score "
            "needs a high part 1, and part 1 is high for the customers whom the model "
            "expects to stay away."
        )
        blocks.append(
            wrap(
                f'The share that bought in their week is highest in the band "{most}", '
                f'{high}, and lowest in the band "{least}", {low}'
                + among_the_shown(
                    [band["share_that_bought"] for band in rows],
                    [band["customer_weeks"] for band in rows],
                )
                + f". {as_built}"
            )
        )
    blocks += [
        picture(
            "score_bands",
            f"Two panels of bars for the bands of the discount score, from 0 to 9 up to 90 "
            f"to 100. The left panel shows what share of all scored customers falls into "
            f"each band, the right panel what share of the customers of a band bought in "
            f"their week. The bands from {YES_FROM_SCORE} on, whose answer is yes, are "
            f"blue.",
        ),
        band_table(tables),
        sources("discount_score_by_band"),
    ]
    return "\n\n".join(blocks)


def group_table(tables: Tables) -> str:
    rows = [
        [
            str(group["customer_group"]),
            count(group["scored_customers"]),
            count(group["yes_customers"]),
            part(group["share_of_scored_customers_with_a_yes"], group["scored_customers"] == 0),
            part(group["share_of_yes_customers"]),
        ]
        for group in groups(tables)
    ]
    return table(
        [
            "Customer group",
            "Scored customers",
            "With a yes",
            "Share of the group's scored customers",
            "Share of all customers with a yes",
        ],
        rows,
    )


def the_groups(tables: Tables) -> str:
    rows = groups(tables)
    first_week = weeks(tables)[0]
    day = day_text(first_week["week_start"])
    without_a_score = [
        str(group["customer_group"]) for group in rows if group["scored_customers"] == 0
    ]
    blocks = [
        wrap(
            f"[Step 2B.1](customer_groups.md) gave every customer one of eight groups on "
            f"{day}, from their purchases before that day. That day is the first day of the "
            f"first live week, so the groups fit the answers of that week and of no later "
            f"one. The table and the chart show the answers for the week from {day} only."
        )
    ]
    # Two groups cannot have a scored customer in this week: their customers bought nothing
    # in the 52 weeks before the day of the groups, which is the first day of the week.
    by_the_rules = [name for name in without_a_score if name in (GONE, NO_PURCHASE_YET)]
    others = [name for name in without_a_score if name not in by_the_rules]
    if by_the_rules:
        blocks.append(
            wrap(
                f"{in_words(by_the_rules)} "
                f"{'has' if len(by_the_rules) == 1 else 'have'} no scored customer. "
                f"That follows from the rules and is no finding: a customer gets a score "
                f"only if they bought in the {LOOKS_BACK_WEEKS} weeks before the week, and "
                f"the customers of "
                f"{'this group' if len(by_the_rules) == 1 else 'these groups'} did not."
            )
        )
    if others:
        blocks.append(
            wrap(
                f"{in_words(others)} {'has' if len(others) == 1 else 'have'} no scored "
                f"customer in these tables."
            )
        )
    shares = highest_and_lowest(
        [
            (str(group["customer_group"]), group["share_of_scored_customers_with_a_yes"])
            for group in rows
            if group["scored_customers"] != 0
        ]
    )
    if shares:
        (most, most_share), (least, least_share) = shares
        high, low = side_by_side(most_share, least_share)
        blocks.append(
            wrap(
                f"The share of scored customers with a yes is highest in the group "
                f'"{most}", {high}, and lowest in the group "{least}", {low}'
                + among_the_shown(
                    [group["share_of_scored_customers_with_a_yes"] for group in rows],
                    [group["scored_customers"] for group in rows],
                )
                + "."
                # Said only if the tables show it: the group that buys most often is the
                # one with the smallest share of yes answers.
                + (
                    " A group that buys often is a group of likely buyers, so its part 1 "
                    "is low and few of its customers can have a yes."
                    if least == FREQUENT
                    else ""
                )
            )
        )
    blocks += [
        picture(
            "yes_by_group",
            f"One bar for each of the eight customer groups of step 2B.1: the share of the "
            f"group's scored customers whose answer is yes, for the week from {day}.",
        ),
        group_table(tables),
        sources("discount_score_by_group"),
    ]
    return "\n\n".join(blocks)


def note_table(tables: Tables) -> str:
    scored = added_up(weeks(tables), "scored_customers")
    rows = []
    for number, (name, sentence) in enumerate(zip(NOTES, NOTE_SENTENCES, strict=True), start=1):
        of_the_note = [row for row in notes(tables) if row["note_order"] == number]
        customers = added_up(of_the_note, "customers")
        shares = [row["share_of_scored_customers"] for row in of_the_note]
        # The lowest and the highest share of a week are named only if the share of every
        # week is shown: a week that is left out could be either of them.
        complete = bool(shares) and None not in shares
        rows.append(
            [
                str(number),
                sentence,
                count(customers),
                part(one_of(customers, scored)),
                share(min(shares)) if complete else NOT_SHOWN,
                share(max(shares)) if complete else NOT_SHOWN,
            ]
        )
        holds(
            all(row["note"] == name for row in of_the_note),
            "Every row of a note carries the short name of that note.",
        )
    return table(
        [
            "",
            "The note",
            "Customer-weeks",
            "Share of all",
            "Lowest share of a week",
            "Highest share of a week",
        ],
        rows,
        words=2,
    )


def the_notes(tables: Tables) -> str:
    return "\n\n".join(
        [
            wrap(
                f"Every scored customer has exactly one note in every week. The table adds "
                f"the {LIVE_WEEKS} live weeks up and shows how far the share of a note "
                f"moves from week to week. The first note is the note of a yes, so it "
                f"counts the customers with a yes once more."
            ),
            note_table(tables),
            wrap(
                "The notes say what a person of the marketing team might try, in words. "
                "They are not results: this project shows nobody anything and sends nothing "
                "to anybody, so no note has been tried on a customer."
            ),
            sources("discount_score_by_note"),
        ]
    )


# ----------------------------------------------------------------------------------------
# The parts at the end of the page
# ----------------------------------------------------------------------------------------


def cannot_say() -> str:
    return bullets(
        [
            "**Whether a discount works.** H&M's data holds purchases only. It never says "
            "who was offered a discount, so nothing in it can show what a discount changes. "
            "That takes a test with two groups, as in the "
            "[read-out of the voucher test](voucher_test.md) of step 3.1, which is about "
            "the customers of another shop. The score sorts customers by two things that "
            "are known. It is no chance, and no percentage of anything.",
            '**What "reduced" really is.** A piece counts as reduced if it cost '
            f"{REDUCED_AT_MOST_PERCENT} percent of its product's regular price or less. The "
            "[markdown check](markdown_check.md) of step 1.3 said that a reduced price "
            "cannot be read from the prices in that way: two of its four conditions failed. "
            "A price below the regular one can be a price that only some buyers got. So a "
            "high part 2 may describe who gets lower prices, and not who waits for them.",
            "**Whether a customer with a very high score can be won at all.** A very high "
            "score needs a very high part 1, so these customers are among the least likely "
            "to buy. Some of them are lost, and a discount may not change that.",
            "**More than a habit.** The second pass line asks whether customers who bought "
            "at reduced prices before do so again. It cannot say that a discount would "
            "bring a customer to buy.",
            "**Much about the customers with a yes who do not buy.** Only customers who "
            "bought in a week show what they paid, and a yes needs a customer who is "
            "unlikely to buy. So the second line rests on the part of them that bought all "
            "the same.",
            f"**Anything about another time of the year.** The {LIVE_WEEKS} live weeks are "
            "one summer of a year that was no ordinary one. They were looked at before as "
            "well: step 2.3 read who bought in them, step 2B.1 set the customer groups "
            "against them, and step 4.3 judged the lists of products on them. No discount "
            "score had been worked out for them.",
            "**Whether the notes help.** No note is tested. The data holds nobody who was "
            "shown a combo or something new.",
            "**Anything about a single customer.** Every figure of this page is a total. "
            "The two tables with a row for each customer are not public.",
        ]
    )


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
                    f"The line of {YES_FROM_SCORE} from which the answer is yes.",
                    f"The {PULL_PIECES} pieces that pull a customer towards the average.",
                    "The two parts, and that they are multiplied.",
                    f'The {REDUCED_AT_MOST_PERCENT} percent behind "reduced", and the top '
                    f"{REGULAR_PRICE_TOP_PERCENT} percent of the prices behind the regular "
                    f"price.",
                    "The four notes and who gets each.",
                    f"The two pass lines, and the {WEEKS_NEEDED} of {LIVE_WEEKS} weeks that "
                    f"each needs.",
                    "The simple rule that the score is set against.",
                    f'The {STEADY_WEEKS_LATER} weeks of "steady".',
                    "What the other read-outs show.",
                ]
            ),
        ]
    )


def comes_next(tables: Tables) -> str:
    if the_check(tables).passes:
        return wrap(
            "The final list: one row for each customer for the week after the data ends, "
            "with the two parts, the score, the answer and the note next to what stages 2 "
            "and 4 say about that customer. That list is about single customers, so it is "
            "not public. After it, step 3.2 goes back to the voucher test of step 3.1 and "
            "asks, on a real test, whether choosing who gets a discount beats giving one to "
            "everybody."
        )
    return wrap(
        "By the test that was set in advance, the score does not do what it was built to "
        "do. The answers are shown on this page all the same. Before the final list is "
        "built from them, the owner of the project is asked how to go on."
    )


def how_made(run: str) -> str:
    folder = DISCOUNT_SCORE.folder.as_posix()
    return bullets(
        [
            "dbt works both parts out for every scored customer of every live week and "
            "stores them in `marts.fct_discount_scores`. A second table, "
            "`marts.fct_discount_outcomes`, holds what the buyers of each live week paid. "
            "Both are about single customers, so nothing public reads them. No model "
            "learns in this step: part 1 uses the scores that the replay of step 2.3 "
            "wrote.",
            "dbt then builds six small result tables in the dataset `reporting`, which "
            "hold totals only. The SQL is in "
            "[dbt/models/reporting](../dbt/models/reporting), in the files whose names "
            "start with `discount_score`.",
            "Seven checks run at every build. They work both parts out a second time "
            "without dividing and without ranking, count the pieces behind part 2 again "
            "day by day, go through what a regular price is by its rule, count again what "
            "the buyers of a week paid, and count every figure of the six tables a second "
            "time in another way. A build fails if a score uses a purchase or a price from "
            "the first day of its week or later.",
            "Tests on made-up customers who stand on each side of every limit work both "
            "stored tables and all six result tables out a second time in plain Python, "
            "remove every purchase from the first day of a week on and expect the same "
            "scores, and make the SQL look ahead on purpose to see the guards fail "
            "([tests/test_discount_score.py](../tests/test_discount_score.py)).",
            'The job "Build the discount score" builds the tables from the full data. The '
            'job "Print the answers" then prints the result tables: '
            f"[this run]({REPOSITORY}/actions/runs/{run}). Only totals are printed, and no "
            f"count of 1 to {SMALLEST_GROUP - 1} customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            "fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.score_page` draws the charts and writes this "
            "page from the saved tables. Before it writes, it compares the six tables with "
            "each other, with the weeks of the replay and with the customer groups. A test "
            "writes the page once more and compares, so the page and the tables cannot "
            "drift apart.",
        ]
    )


# ----------------------------------------------------------------------------------------
# What has to be true of the tables before the page is written
# ----------------------------------------------------------------------------------------


def fits(shown: object, top: object, bottom: object) -> bool:
    """Whether a share of a table is the one count divided by the other.

    A share is left empty where a count is not shown or where there is nothing to divide
    by. Then nothing can be compared, and nothing is wrong.
    """
    worked_out = one_of(top, bottom)
    if shown is None or worked_out is None:
        return True
    return close(float(shown), worked_out)


def at_most(smaller: object, larger: object) -> bool:
    """Whether one count is at most another, as far as both are shown."""
    return smaller is None or larger is None or smaller <= larger


def same(one: object, other: object) -> bool:
    """Whether two counts are the same, as far as both are shown."""
    return one is None or other is None or one == other


def check_the_weeks(tables: Tables) -> None:
    rows = weeks(tables)
    first_day = the_plan().first_live_week
    holds(
        len(rows) == LIVE_WEEKS
        and [week["week_start"] for week in rows]
        == [first_day + timedelta(weeks=number) for number in range(LIVE_WEEKS)]
        and in_a_row(rows),
        f"The score was tested on the {LIVE_WEEKS} live weeks.",
    )
    holds(
        all(
            week["week_start"].weekday() == 2
            and week["last_day"] == week["week_start"] + timedelta(days=6)
            for week in rows
        ),
        "A week runs from Wednesday to Tuesday.",
    )
    for week in rows:
        holds(
            at_most(week["scored_customers_who_bought"], week["scored_customers"])
            and at_most(week["yes_customers"], week["scored_customers"])
            and at_most(week["yes_customers_who_bought"], week["yes_customers"])
            and at_most(week["yes_customers_who_bought"], week["scored_customers_who_bought"])
            and at_most(week["part_2_alone_customers_who_bought"], week["yes_customers"])
            and at_most(
                week["part_2_alone_customers_who_bought"], week["scored_customers_who_bought"]
            ),
            "In every week the customers with a yes are scored customers, and the buyers "
            "of a group are customers of that group.",
        )
        holds(
            fits(
                week["share_of_scored_customers_who_bought"],
                week["scored_customers_who_bought"],
                week["scored_customers"],
            )
            and fits(
                week["share_of_scored_customers_with_a_yes"],
                week["yes_customers"],
                week["scored_customers"],
            )
            and fits(
                week["share_of_yes_customers_who_bought"],
                week["yes_customers_who_bought"],
                week["yes_customers"],
            )
            and fits(
                week["share_of_part_2_alone_customers_who_bought"],
                week["part_2_alone_customers_who_bought"],
                week["yes_customers"],
            ),
            "Each share of customers of a week is one count of the week divided by another.",
        )
        holds(
            all(
                at_most(week[f"{who}_reduced_pieces"], week[f"{who}_pieces"])
                and fits(
                    week[f"{who}_reduced_share"],
                    week[f"{who}_reduced_pieces"],
                    week[f"{who}_pieces"],
                )
                for who in ("yes", "no", "part_2_alone")
            ),
            "Each reduced share of a week is its reduced pieces divided by its pieces.",
        )
        holds(
            week["bought_anyway_holds"] == bought_anyway_holds_in(week)
            and week["reduced_share_later_holds"] == reduced_share_later_holds_in(week),
            "A pass line holds in a week exactly when the counts of the week say so.",
        )
    steady = (
        "yes_customers_still_yes_later",
        "share_of_yes_customers_still_yes_later",
        "yes_customers_with_a_no_later",
        "yes_customers_without_a_score_later",
    )
    holds(
        all(week[column] is None for week in rows[-STEADY_WEEKS_LATER:] for column in steady),
        f"The last {STEADY_WEEKS_LATER} live weeks have no later week to be looked up in.",
    )
    for week in with_a_later_week(tables):
        later = [week[column] for column in steady if not column.startswith("share")]
        holds(
            None in later or week["yes_customers"] is None or sum(later) == week["yes_customers"],
            f"Every customer with a yes has a yes, a no or no score {STEADY_WEEKS_LATER} "
            f"weeks later.",
        )
        holds(
            all(at_most(number, week["yes_customers"]) for number in later)
            and fits(
                week["share_of_yes_customers_still_yes_later"],
                week["yes_customers_still_yes_later"],
                week["yes_customers"],
            ),
            "The share that is still a yes is that count divided by the customers with a yes.",
        )


def check_the_lines(tables: Tables) -> None:
    rows = sorted(tables["discount_score_lines"], key=lambda row: row["line_order"])
    check = the_check(tables)
    holds(
        [row["line"] for row in rows] == list(LINES)
        and [row["line_order"] for row in rows] == [1, 2],
        "The test has its two pass lines.",
    )
    holds(
        all(
            row["weeks"] == line.weeks == LIVE_WEEKS
            and row["weeks_needed"] == WEEKS_NEEDED
            and row["weeks_that_hold"] == line.weeks_that_hold
            and row["weeks_not_judged"] == line.weeks_not_judged
            and row["holds"] == line.holds
            for row, line in zip(rows, check.lines, strict=True)
        ),
        "The table of the pass lines counts the weeks of the weekly table.",
    )


def check_the_totals(tables: Tables) -> None:
    table_rows = sorted(tables["discount_score"], key=lambda row: row["who_order"])
    holds(
        [row["who"] for row in table_rows] == list(WHO)
        and [row["who_order"] for row in table_rows] == [1, 2, 3, 4],
        "The table of totals has its four groups of customers.",
    )
    by_name = totals(tables)
    everybody, yes, no, simple = (by_name[name] for name in WHO)
    rows = weeks(tables)
    holds(
        same(everybody["customer_weeks"], added_up(rows, "scored_customers"))
        and same(
            everybody["customer_weeks_that_bought"], added_up(rows, "scored_customers_who_bought")
        )
        and same(yes["customer_weeks"], added_up(rows, "yes_customers"))
        and same(yes["customer_weeks_that_bought"], added_up(rows, "yes_customers_who_bought"))
        and same(yes["pieces"], added_up(rows, "yes_pieces"))
        and same(yes["reduced_pieces"], added_up(rows, "yes_reduced_pieces"))
        and same(no["pieces"], added_up(rows, "no_pieces"))
        and same(no["reduced_pieces"], added_up(rows, "no_reduced_pieces"))
        and same(
            simple["customer_weeks_that_bought"],
            added_up(rows, "part_2_alone_customers_who_bought"),
        )
        and same(simple["pieces"], added_up(rows, "part_2_alone_pieces"))
        and same(simple["reduced_pieces"], added_up(rows, "part_2_alone_reduced_pieces")),
        "The totals over all weeks are the weeks added up.",
    )
    holds(
        same(simple["customer_weeks"], yes["customer_weeks"]),
        "The simple rule picks as many customers as the score gives a yes.",
    )

    def taken_apart(column: str) -> bool:
        parts = (everybody[column], yes[column], no[column])
        return None in parts or parts[0] == parts[1] + parts[2]

    holds(
        all(
            taken_apart(column)
            for column in (
                "customer_weeks",
                "customer_weeks_that_bought",
                "pieces",
                "reduced_pieces",
            )
        ),
        "Every scored customer has a yes or a no, so the two add up to all scored customers.",
    )
    for row in table_rows:
        holds(
            at_most(row["customer_weeks_that_bought"], row["customer_weeks"])
            and at_most(row["reduced_pieces"], row["pieces"])
            and fits(
                row["share_of_scored_customer_weeks"],
                row["customer_weeks"],
                everybody["customer_weeks"],
            )
            and fits(
                row["share_that_bought"], row["customer_weeks_that_bought"], row["customer_weeks"]
            )
            and fits(row["reduced_share"], row["reduced_pieces"], row["pieces"]),
            "Each share of the table of totals is one of its counts divided by another.",
        )


def check_the_bands(tables: Tables) -> None:
    rows = bands(tables)
    count_of_bands = 100 // BAND_WIDTH
    holds(
        [band["band_order"] for band in rows] == list(range(1, count_of_bands + 1))
        and all(
            band["lowest_score"] == (band["band_order"] - 1) * BAND_WIDTH
            and band["highest_score"]
            == (
                100 if band["band_order"] == count_of_bands else band["band_order"] * BAND_WIDTH - 1
            )
            and band["band"] == f"{band['lowest_score']} to {band['highest_score']}"
            and band["answer_is_yes"] == (band["lowest_score"] >= YES_FROM_SCORE)
            for band in rows
        ),
        f"The scores are shown in bands of {BAND_WIDTH} points, and a band has one answer.",
    )
    everybody, yes = totals(tables)[ALL_SCORED], totals(tables)[YES_BY_THE_SCORE]
    with_a_yes = [band for band in rows if band["answer_is_yes"]]
    holds(
        same(added_up(rows, "customer_weeks"), everybody["customer_weeks"])
        and same(
            added_up(rows, "customer_weeks_that_bought"), everybody["customer_weeks_that_bought"]
        )
        and same(added_up(with_a_yes, "customer_weeks"), yes["customer_weeks"])
        and same(
            added_up(with_a_yes, "customer_weeks_that_bought"), yes["customer_weeks_that_bought"]
        ),
        "The bands add up to all scored customers, and the bands of a yes to the customers "
        "with a yes.",
    )
    holds(
        all(
            at_most(band["customer_weeks_that_bought"], band["customer_weeks"])
            and fits(
                band["share_of_customer_weeks"], band["customer_weeks"], everybody["customer_weeks"]
            )
            and fits(
                band["share_that_bought"],
                band["customer_weeks_that_bought"],
                band["customer_weeks"],
            )
            for band in rows
        ),
        "Each share of a band is one of its counts divided by another.",
    )


def check_the_groups(tables: Tables) -> None:
    rows = groups(tables)
    first_week = weeks(tables)[0]
    holds(
        [group["customer_group"] for group in rows] == list(GROUPS)
        and [group["group_order"] for group in rows] == list(range(1, len(GROUPS) + 1)),
        "The answers are shown for the eight customer groups of step 2B.1.",
    )
    holds(
        same(added_up(rows, "scored_customers"), first_week["scored_customers"])
        and same(added_up(rows, "yes_customers"), first_week["yes_customers"]),
        "The groups add up to the scored customers of the first live week, and to its "
        "customers with a yes.",
    )
    holds(
        all(
            at_most(group["yes_customers"], group["scored_customers"])
            and fits(
                group["share_of_scored_customers_with_a_yes"],
                group["yes_customers"],
                group["scored_customers"],
            )
            and fits(
                group["share_of_yes_customers"], group["yes_customers"], first_week["yes_customers"]
            )
            for group in rows
        ),
        "Each share of a customer group is one of its counts divided by another.",
    )
    holds(
        all(
            group["scored_customers"] == 0
            for group in rows
            if group["customer_group"] in (GONE, NO_PURCHASE_YET)
        ),
        f"A customer who had not bought in the {LOOKS_BACK_WEEKS} weeks before the day of "
        f"the groups has no score in the week from that day.",
    )
    of_step_2b1 = {row["customer_group"]: row for row in tables["customer_groups_and_the_model"]}
    holds(
        all(
            same(
                group["scored_customers"], of_step_2b1[group["customer_group"]]["scored_customers"]
            )
            for group in rows
        ),
        "Each customer group has the scored customers that step 2B.1 counted.",
    )


def check_the_notes(tables: Tables) -> None:
    rows = notes(tables)
    by_week = {week["week_start"]: week for week in weeks(tables)}
    holds(
        [(row["week_start"], row["note_order"]) for row in rows]
        == [(day, number) for day in sorted(by_week) for number in range(1, len(NOTES) + 1)]
        and all(row["note"] == NOTES[row["note_order"] - 1] for row in rows),
        "Every live week has its four notes.",
    )
    for day, week in by_week.items():
        of_the_week = [row for row in rows if row["week_start"] == day]
        holds(
            same(added_up(of_the_week, "customers"), week["scored_customers"]),
            "Every scored customer of a week has exactly one note.",
        )
        holds(
            same(of_the_week[0]["customers"], week["yes_customers"]),
            "The first note is the note of the customers with a yes.",
        )
        holds(
            all(
                fits(row["share_of_scored_customers"], row["customers"], week["scored_customers"])
                for row in of_the_week
            ),
            "The share of a note is its customers divided by the scored customers of the week.",
        )


def check_against_the_replay(tables: Tables) -> None:
    of_the_replay = {week["week_start"]: week for week in tables["replay_weekly"]}
    holds(
        all(
            week["week_start"] in of_the_replay
            and same(
                week["scored_customers"], of_the_replay[week["week_start"]]["scored_customers"]
            )
            and same(
                week["scored_customers_who_bought"],
                of_the_replay[week["week_start"]]["scored_customers_who_bought"],
            )
            for week in weeks(tables)
        ),
        "Every live week has the scored customers and the scored buyers that the replay of "
        "step 2.3 counted.",
    )


def check_the_tables(tables: Tables) -> None:
    """Stop unless the tables fit together, and fit the tables of the steps before."""
    try:
        the_check(tables)
    except ScoreError as problem:
        raise FindingsError(str(problem)) from None
    check_the_weeks(tables)
    check_the_lines(tables)
    check_the_totals(tables)
    check_the_bands(tables)
    check_the_groups(tables)
    check_the_notes(tables)
    check_against_the_replay(tables)


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds all three sets of saved result tables."""
    check_the_tables(tables)
    rows = weeks(tables)
    blocks = [
        "# The discount score: who gets a yes, and does the score pass its test?",
        "<!-- This page is written by src/retail/reports/score_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            "The third question of the project is who really needs a discount. "
            "[Step 3.1](voucher_test.md) read out a real test of another shop, which was "
            "published together with the research paper "
            "[DESCN (Zhong and others, KDD 2022)](https://arxiv.org/abs/2207.09920). That "
            "test is about the customers of that shop, and it says nothing about a single "
            "customer of H&M. This page is the first half of step 3.3. It gives each of "
            'H&M\'s own customers a yes or a no, "give a discount" or "no discount '
            "needed\", from H&M's own data, with a score from 0 to 100 next to it. And it "
            f"tests that score on the last {len(rows)} weeks of the data, from "
            f"{from_to(rows)}, by two pass lines that were written down before any result."
        ),
        wrap(
            "The score takes the place of a step that the design had planned and that "
            "could not be built: a yes or a no from how often a customer bought at a "
            "reduced price. The owner of the project asked for the score on 28 Dec 2026 "
            "and approved its design. How large a discount is, is never worked out here: "
            "a person decides that."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it. The project sends nothing to anybody: no "
            "customer was offered a discount, and every figure of this page is read from "
            "past purchases."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## How the score is put together",
        how_the_score_is_put_together(),
        "## The test, week by week",
        the_test(tables),
        "## Next to a simple rule: part 2 alone",
        the_simple_rule(tables),
        "## How steady the answer is",
        how_steady(tables),
        "## The score in bands of ten points",
        the_bands(tables),
        "## The answers by customer group",
        the_groups(tables),
        "## The four notes",
        the_notes(tables),
        "## What this page cannot say",
        cannot_say(),
        "## What the owner of the project can change",
        can_change(),
        "## What comes next",
        comes_next(tables),
        "## How this page is made",
        how_made(run),
    ]
    return "\n\n".join(blocks) + "\n"


def saved_tables() -> tuple[Tables, str]:
    """All three sets of saved result tables together, and the run they come from."""
    score, run = saved_answers(DISCOUNT_SCORE)
    replay, replay_run = saved_answers(REPLAY)
    customer_groups, groups_run = saved_answers(CUSTOMER_GROUPS)
    if not run == replay_run == groups_run:
        raise AnswersError("The three sets of saved tables do not come from the same run.")
    return {**customer_groups, **replay, **score}, run


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = score_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {score_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
