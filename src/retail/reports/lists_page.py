"""Write the page of step 4.1: two simple lists of products, the best-sellers and "Buy again".

    uv run python -m retail.reports.lists_page

draws the charts (lists_charts.py) and writes docs/simple_lists.md. Both are made from the
saved result tables in reports/simple_lists, reports/business_questions and
reports/target_and_features (collect_answers.py), and from nothing else.

The rules are not made here. The two lists, the weeks, what the page reads out and the check
were written down in docs/decisions.md and in simple_lists.py before any list was tried on
the real data. This file reads the result off the tables by those rules and puts it into
plain words. The check is worked out in one place, the function "the_check" of
simple_lists.py.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "more" or "highest". Each such claim is either tested against
the tables before the sentence is written (the function "holds" of findings.py), or the
sentence is chosen by what the tables say. This file was written before the tables had been
printed, so it has a sentence for either outcome of the check: the page can say that "Buy
again" finds more buyers than the best-sellers and it can say that it does not, and the
tables decide which.

Figures that the tables leave empty. No page of the project shows a count of 1 to 9
customers, so the tables leave such a count empty, together with the figures that rest on
it. The page then writes "not shown" in a table and leaves out a sentence that would need
the figure. It never works such a count out from the figures around it. A cell of a table is
left blank where there is nothing to count: a number of own products that no buyer has
gives no share of buyers with a hit.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from datetime import timedelta
from pathlib import Path

from retail.reports import lists_charts
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    SIMPLE_LISTS,
    SMALLEST_GROUP,
    TARGET_AND_FEATURES,
    AnswersError,
)
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.findings import (
    REPOSITORY,
    FindingsError,
    bullets,
    decimal,
    holds,
    share,
    whole,
    wrap,
)
from retail.reports.groups_page import cell, close, digits_that_tell_apart, sources, table
from retail.reports.lists_charts import (
    FIRST_LIVE_DAY,
    FIRST_WEEK,
    LAST_DAY,
    MOST_OWN_PRODUCTS,
    THE_WEEKS,
    by_own_products,
    by_place,
    lists,
    name_of_a_number,
    weeks,
    weeks_without_channel_1,
)
from retail.reports.markdown_page import in_a_word
from retail.reports.simple_lists import (
    BEST_SELLER_WEEKS,
    BEST_SELLERS,
    BUY_AGAIN,
    BUY_AGAIN_WEEKS,
    LIST_PLACES,
    LIST_WEEKS,
    LISTS,
    RULES,
    WEEKS_TO_BE_AHEAD,
    ListsCheck,
    the_check,
    the_list_to_beat,
)

PAGE = Path("docs/simple_lists.md")
# The commit that holds the rules of this step and the code that carries them out. It was
# pushed before the tables of the step were built from real data.
RULES_COMMIT = "3731d410e206df349d533ad0356f533610e43a10"
# The run of GitHub's checks in which the tables were first built from real data: on the
# sample, a tenth of the customers. Its log shows counts only, the check of the result
# tables prints no number, and nobody looked at the tables of the sample.
FIRST_TRIAL = "52172263138"
# The run of "Build the tables" in which the tables were built from the full data.
FIRST_BUILD = "52173689840"
# The commits between the rules and that run, each with what it changed. None changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The commit that holds the code of this page, with a sentence for either outcome of the
# check. A commit cannot name itself, so the name is filled in afterwards, and the paragraph
# that needs it is written only once it is there.
PAGE_CODE_COMMIT = "5d056cd4d5fd12ad50ff8e94438af5d33429db17"
# The heading on the decisions page under which everything is listed that was changed on
# this page after the result was known. A test makes sure that the heading is there.
WHAT_HAPPENED = "What happened when the lists were tried"

# How a sentence names each of the two lists.
IN_A_SENTENCE = {BEST_SELLERS: "the best-seller list", BUY_AGAIN: '"Buy again"'}
# The measure of the competition lies between 0 and 1. It is written with this many digits.
DIGITS_OF_THE_MEASURE = 4
# A buyer with a hit adds at least one part in this many to the measure of the competition:
# one hit at the last place of the list, divided by the most products that count.
SMALLEST_PART_OF_THE_MEASURE = LIST_PLACES * LIST_PLACES

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{lists_charts.FOLDER.as_posix()}/{name}.png)"


def added_up(counts: Sequence[object]) -> int | None:
    """Counts added up, or nothing if one of them is not shown.

    A count that is not shown stands for 1 to 9 customers. A sum that left it out would be
    wrong, and a sum that is shown next to its other parts would give the count away.
    """
    return None if any(count is None for count in counts) else sum(counts)


def divided(top: object, bottom: object) -> float | None:
    """One count as a share of another. Nothing if one is not shown or there is none."""
    if top is None or bottom is None or bottom == 0:
        return None
    return top / bottom


def may_be_written(count: int) -> bool:
    """True for a number of customers that a page may show: nobody, or at least ten.

    The page works a few counts out from two counts of the tables, such as how many more
    buyers one list found than the other. Such a number is written only if it could also
    stand in a table.
    """
    return count == 0 or abs(count) >= SMALLEST_GROUP


def two_shares(first: float, second: float) -> tuple[str, str]:
    """Two shares that are set next to each other, written so that they read differently."""
    digits = digits_that_tell_apart([first, second])
    return share(first, digits), share(second, digits)


def digits_of(shares: Sequence[object]) -> int:
    """The digits after the point for a column of shares, some of which may not be shown."""
    return digits_that_tell_apart([float(value) for value in shares if value is not None])


def weeks_in_words(count: int) -> str:
    return "1 week" if count == 1 else f"{count} weeks"


def at_the_start(name: str) -> str:
    """The name of a list as it is written at the start of a sentence."""
    return name[0].upper() + name[1:]


def not_zero(part: float) -> str:
    """A share that is not zero, written with as many digits as it takes not to read as zero."""
    return share(part, digits_that_tell_apart([part, 0.0]))


def the_two_counts(check: ListsCheck) -> tuple[int, int] | None:
    """The buyers with a hit of "Buy again" and of the best-seller list, if both are shown."""
    if check.buy_again_found is None or check.best_sellers_found is None:
        return None
    return check.buy_again_found, check.best_sellers_found


# ----------------------------------------------------------------------------------------
# The check and the list to beat, in words
# ----------------------------------------------------------------------------------------


def figures_of_the_check(tables: Tables) -> str:
    """The two shares and the number of weeks that the check looks at, in two sentences."""
    check = the_check(tables)
    rows = lists(tables)
    again = rows[BUY_AGAIN]["share_of_customer_weeks_with_a_hit"]
    best = rows[BEST_SELLERS]["share_of_customer_weeks_with_a_hit"]
    ahead = (
        f'"Buy again" had more buyers with a hit in {check.weeks_buy_again_ahead} of the '
        f"{check.weeks} weeks."
    )
    if again is None or best is None:
        return ahead
    again_text, best_text = two_shares(again, best)
    return (
        f"Over the {check.weeks} weeks together, {again_text} of the buyers bought at least "
        f'one product of their "Buy again" list, and {best_text} bought one of the '
        f"best-seller list. {ahead}"
    )


def why_not(check: ListsCheck) -> str:
    """Which part of the check does not hold, in words."""
    reasons = []
    counts = the_two_counts(check)
    if counts is None:
        reasons.append(
            "The buyers with a hit are not shown for both lists, so the first part of the "
            "check cannot be read."
        )
    elif counts[0] == counts[1]:
        reasons.append(
            "Over all weeks together the two lists found equally many buyers, and the check "
            'asks for more on the side of "Buy again".'
        )
    elif counts[0] < counts[1]:
        reasons.append(
            'Over all weeks together "Buy again" found fewer buyers than the best-seller list.'
        )
    if not check.ahead_in_enough_weeks:
        reasons.append(
            f'The check asks for more buyers on the side of "Buy again" in at least '
            f"{WEEKS_TO_BE_AHEAD} of the {check.weeks} weeks."
        )
    return " ".join(reasons)


def verdict_in_words(tables: Tables) -> str:
    """The answer to the check, in bold, with the figures that it rests on."""
    check = the_check(tables)
    start = f"**{check.verdict}**, by the check that was written down in advance."
    if check.holds:
        return f"{start} {figures_of_the_check(tables)}"
    return f"{start} {figures_of_the_check(tables)} {why_not(check)}"


def are_level(check: ListsCheck) -> bool:
    counts = the_two_counts(check)
    return counts is not None and counts[0] == counts[1]


def list_to_beat_in_words(tables: Tables) -> str:
    """Which of the two lists a later list has to beat, and why it is that one."""
    check = the_check(tables)
    name = IN_A_SENTENCE[check.list_to_beat]
    what_follows = (
        "A list that a later step builds has to find more buyers than this one, or the "
        "effort was not worth it."
    )
    if are_level(check):
        return (
            "The two lists found equally many buyers, so the list to beat is "
            f"{name}, the simpler of the two. {what_follows}"
        )
    if the_two_counts(check) is None:
        return f"The list to beat is {name}. {what_follows}"
    return f"The list to beat is {name}: it found more buyers. {what_follows}"


# ----------------------------------------------------------------------------------------
# The sentences of the list at the top
# ----------------------------------------------------------------------------------------


def without_a_hit(tables: Tables) -> str:
    """How many buyers bought nothing that stood on the list to beat."""
    check = the_check(tables)
    found = lists(tables)[check.list_to_beat]["share_of_customer_weeks_with_a_hit"]
    if found is None:
        return ""
    name = IN_A_SENTENCE[check.list_to_beat]
    missed = 1 - found
    if missed > 0.5:
        return (
            f"Most buyers bought nothing that their list named: {share(missed)} of them had "
            f"no hit on {name}, the list to beat."
        )
    return f"{share(missed)} of the buyers had no hit on {name}, the list to beat."


def what_the_lists_cover(tables: Tables) -> str:
    """The share of all bought products that stood on a list."""
    rows = lists(tables)
    again = rows[BUY_AGAIN]["share_of_bought_products_on_the_list"]
    best = rows[BEST_SELLERS]["share_of_bought_products_on_the_list"]
    if again is None or best is None:
        return ""
    again_text, best_text = two_shares(again, best)
    return (
        f"Of all the products that the buyers bought, {again_text} stood on their "
        f'"Buy again" list and {best_text} on the best-seller list.'
    )


def nothing_known(tables: Tables) -> str:
    """The buyers for whom the two lists are the same list."""
    row = by_own_products(tables)[0][BUY_AGAIN]
    if row["share_of_customer_weeks"] is None:
        return ""
    return (
        f"For {share(row['share_of_customer_weeks'])} of the buyers the two lists are one "
        f"and the same list. They had not bought in the {BUY_AGAIN_WEEKS} weeks before, so "
        "nothing is known of them."
    )


def a_full_list(tables: Tables) -> str:
    """The buyers whose "Buy again" list holds no best-seller, and what the lists found."""
    rows = by_own_products(tables)[MOST_OWN_PRODUCTS]
    part = rows[BUY_AGAIN]["share_of_customer_weeks"]
    again = rows[BUY_AGAIN]["share_of_customer_weeks_with_a_hit"]
    best = rows[BEST_SELLERS]["share_of_customer_weeks_with_a_hit"]
    if part is None or again is None or best is None:
        return ""
    again_text, best_text = two_shares(again, best)
    return (
        f"{share(part)} of the buyers had {in_a_word(MOST_OWN_PRODUCTS)} or more products of "
        f'their own, so their "Buy again" list held no best-seller. Of them {again_text} '
        f'had a hit on "Buy again" and {best_text} on the best-seller list.'
    )


def first_and_last_place(tables: Tables) -> str:
    """How often the first and the last place of each list were bought."""
    rows = by_place(tables)
    first, last = rows[0], rows[-1]
    figures = {
        name: (first[name]["share_that_bought_it"], last[name]["share_that_bought_it"])
        for name in LISTS
    }
    if any(value is None for pair in figures.values() for value in pair):
        return ""
    written = {name: two_shares(*figures[name]) for name in LISTS}
    if all(top > end for top, end in figures.values()):
        return (
            "The first place of a list was bought more often than the last one: by "
            f"{written[BUY_AGAIN][0]} of the buyers against {written[BUY_AGAIN][1]} for "
            f'"Buy again", and by {written[BEST_SELLERS][0]} against '
            f"{written[BEST_SELLERS][1]} for the best-seller list."
        )
    return (
        f'The product at the first place of "Buy again" was bought by '
        f"{written[BUY_AGAIN][0]} of the buyers and the one at the last place by "
        f"{written[BUY_AGAIN][1]}. For the best-seller list it is {written[BEST_SELLERS][0]} "
        f"and {written[BEST_SELLERS][1]}."
    )


def bought_again_at_the_top(tables: Tables) -> str:
    """How often the own product at the first place of "Buy again" was bought again."""
    row = by_place(tables)[0][BUY_AGAIN]
    if row["share_of_own_products_bought"] is None:
        return ""
    return (
        f'At the first place of "Buy again" stands the product that the customer bought '
        f"most recently. {share(row['share_of_own_products_bought'])} of those products "
        "were bought again in the week."
    )


def not_an_effect() -> str:
    return (
        "A hit says that a list named a product that the customer bought. It does not say "
        "that showing the list would have made them buy it: nobody was shown a list."
    )


def in_short(tables: Tables) -> str:
    check = wrap(verdict_in_words(tables), first="- ", rest="  ")
    items = [
        list_to_beat_in_words(tables),
        without_a_hit(tables),
        what_the_lists_cover(tables),
        nothing_known(tables),
        a_full_list(tables),
        first_and_last_place(tables),
        bought_again_at_the_top(tables),
        not_an_effect(),
    ]
    return check + "\n" + bullets([item for item in items if item])


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def rules_first() -> str:
    built = (
        f" Then the tables were built once from the full data, in "
        f"[this run]({REPOSITORY}/actions/runs/{FIRST_BUILD})."
        if FIRST_BUILD
        else ""
    )
    lines = [
        wrap(
            "The two lists, the weeks, what the page reads out and the check were written "
            "down before any list was tried on the real data: on "
            '[the decisions page](decisions.md), under "Step 4.1", and in the code of '
            f"[this commit]({REPOSITORY}/commit/{RULES_COMMIT}). After that commit the "
            f"tables were first built on a tenth of the customers, in "
            f"[these checks]({REPOSITORY}/actions/runs/{FIRST_TRIAL}). Their log shows counts "
            f"only, and nobody looked at the tables of that trial.{built} No rule, limit, "
            "read-out or check was changed because of a result."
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
    if PAGE_CODE_COMMIT:
        lines.append(
            wrap(
                "The code that writes this page was pushed before any result was printed, in "
                f"[this commit]({REPOSITORY}/commit/{PAGE_CODE_COMMIT}). The job that prints "
                "the tables had not been started by then. The code has a sentence for either "
                "outcome of the check, and tests write the page from made-up tables for each "
                "of them. This paragraph was written in that commit and could appear only "
                "afterwards, because a commit cannot name itself. Whatever else was changed "
                "on this page after the result was known is listed on "
                f'[the decisions page](decisions.md), under "{WHAT_HAPPENED}".'
            )
        )
    return "\n\n".join(lines)


def the_two_lists() -> str:
    days_of_the_best_sellers = 7 * BEST_SELLER_WEEKS
    return "\n\n".join(
        [
            wrap(
                f"A list is {in_a_word(LIST_PLACES)} products for one customer and one week. "
                "A product is one row of the products table of the data: one design in one "
                "colour or pattern. A week runs from Wednesday to Tuesday, like every week "
                "of the project. Its first day is the cut-off date of the list: a list is "
                "made from purchases before that day and from nothing after."
            ),
            bullets(
                [
                    f"**Best-sellers.** {RULES[BEST_SELLERS]} The week before is the "
                    f"{in_a_word(days_of_the_best_sellers)} days that end on the day before "
                    "the week of the list.",
                    f"**Buy again.** {RULES[BUY_AGAIN]} A customer who did not buy in those "
                    f"{BUY_AGAIN_WEEKS} weeks has no products of their own, so their list is "
                    "the best-seller list.",
                ]
            ),
            wrap(
                "A list can only be tried on a customer who buys something in the week: "
                "where nothing is bought, no list can be right or wrong. So each list is "
                "set against what the customer bought in the seven days of the week. A "
                "product that stood on the list and was bought is a hit. It counts once, "
                "however many pieces were bought. That is no look ahead: the list is made "
                "from purchases before the week, whether or not the customer buys in it."
            ),
            wrap(
                "This page calls a customer who bought in a week a buyer of that week. Over "
                "several weeks together, a customer who bought in three of them counts as "
                "three buyers."
            ),
            wrap(
                f"The lists are tried on {LIST_WEEKS} weeks: from {day_text(FIRST_WEEK)} to "
                f"{day_text(LAST_DAY)}. These are the weeks before the live weeks, which "
                f"start on {day_text(FIRST_LIVE_DAY)}. No list is tried on a live week here. "
                "Step 4.3 judges the lists of this stage on later weeks, and the live weeks "
                "are the only weeks that are left for that. Who bought in the live weeks has "
                "been looked at before, on [the page of the replay](replay.md) and on "
                "[the page on the customer groups](customer_groups.md). No list of products "
                "has been tried on them."
            ),
            wrap(
                "The two lists learn nothing. Each is made by a fixed rule, so trying them "
                f"on these {LIST_WEEKS} weeks cannot bend them towards a good result."
            ),
            wrap(
                "No product is named on this page. Its tables hold totals: how many buyers, "
                "how many hits. Products appear by name in step 4.3, with example customers."
            ),
        ]
    )


def how_much_more(tables: Tables) -> str:
    """How many more buyers one list found than the other, if that may be written."""
    counts = the_two_counts(the_check(tables))
    if counts is None:
        return ""
    again, best = counts
    if again == best:
        return "The two lists found equally many buyers."
    more = abs(again - best)
    if not may_be_written(more):
        return ""
    ahead, behind = (BUY_AGAIN, BEST_SELLERS) if again > best else (BEST_SELLERS, BUY_AGAIN)
    least = min(again, best)
    as_a_share = f", which is {not_zero(more / least)} more" if least else ""
    return (
        f"{at_the_start(IN_A_SENTENCE[ahead])} found {whole(more)} more buyers than "
        f"{IN_A_SENTENCE[behind]}{as_a_share}."
    )


def what_they_found(tables: Tables) -> str:
    rows = lists(tables)
    with_a_hit = digits_of([rows[name]["share_of_customer_weeks_with_a_hit"] for name in LISTS])
    on_the_list = digits_of([rows[name]["share_of_bought_products_on_the_list"] for name in LISTS])
    lines = [
        table(
            [
                "List",
                "Buyers",
                "Buyers with a hit",
                "Share of the buyers",
                "Bought products",
                "On the list",
                "Share of the bought products",
            ],
            [
                [
                    name,
                    cell(rows[name]["customer_weeks"], whole),
                    cell(rows[name]["customer_weeks_with_a_hit"], whole),
                    cell(
                        rows[name]["share_of_customer_weeks_with_a_hit"],
                        lambda value: share(value, with_a_hit),
                        nothing_to_count=rows[name]["customer_weeks"] == 0,
                    ),
                    cell(rows[name]["bought_products"], whole),
                    cell(rows[name]["bought_products_on_the_list"], whole),
                    cell(
                        rows[name]["share_of_bought_products_on_the_list"],
                        lambda value: share(value, on_the_list),
                        nothing_to_count=rows[name]["bought_products"] == 0,
                    ),
                ]
                for name in LISTS
            ],
        ),
        sources("simple_lists"),
    ]
    buyers, products = rows[BUY_AGAIN]["customer_weeks"], rows[BUY_AGAIN]["bought_products"]
    if buyers is not None and products is not None:
        lines.append(
            wrap(
                f"The {LIST_WEEKS} weeks had {whole(buyers)} buyers. Both lists are tried on "
                f"the same buyers, so the first column is the same for both. Together the "
                f"buyers bought {whole(products)} products. A product counts once for each "
                "buyer who bought it in a week, however many pieces they bought."
            )
        )
    lines.append(
        wrap(
            '"Buyers with a hit" is the main read-out of the step: the buyers who bought at '
            f"least one of the {in_a_word(LIST_PLACES)} products of their list. "
            f"{how_much_more(tables)}".strip()
        )
    )
    covered = what_the_lists_cover(tables)
    if covered:
        lines.append(
            wrap(
                f'"On the list" asks how much of what was bought the lists name. {covered} '
                f"A list has {in_a_word(LIST_PLACES)} places, and the buyers choose from the "
                "whole range of products."
            )
        )
    return "\n\n".join(lines)


def highest_and_lowest_week(tables: Tables, name: str) -> str:
    """The week with the highest share of buyers with a hit on a list, and the lowest."""
    figures = [
        (week[name]["week_start"], week[name]["share_of_customers_with_a_hit"])
        for week in weeks(tables)
    ]
    known = [(day, value) for day, value in figures if value is not None]
    if len(known) < 2:
        return ""
    high = max(known, key=lambda pair: pair[1])
    low = min(known, key=lambda pair: pair[1])
    if high[1] == low[1]:
        return ""
    high_text, low_text = two_shares(high[1], low[1])
    among = ", among the weeks whose figure is shown" if len(known) < len(figures) else ""
    return (
        f"For {IN_A_SENTENCE[name]} the share of buyers with a hit was highest in the week "
        f"from {day_text(high[0])} ({high_text}) and lowest in the week from "
        f"{day_text(low[0])} ({low_text}){among}."
    )


def the_weeks_in_words(tables: Tables) -> str:
    """In how many weeks each list had more buyers with a hit, and in how many they were level."""
    check = the_check(tables)
    best_ahead = int(lists(tables)[BEST_SELLERS]["weeks_ahead"])
    level = check.weeks - check.weeks_buy_again_ahead - best_ahead
    sentences = [
        f'"Buy again" had more buyers with a hit than the best-seller list in '
        f"{check.weeks_buy_again_ahead} of the {check.weeks} weeks."
    ]
    if best_ahead:
        sentences.append(f"The best-seller list had more in {weeks_in_words(best_ahead)}.")
    if level:
        sentences.append(f"In {weeks_in_words(level)} the two had equally many.")
    return " ".join(sentences)


def channel_1_in_words(tables: Tables) -> str:
    """The weeks of the lists in which nothing was sold through sales channel 1."""
    runs = weeks_without_channel_1(tables)
    if not runs:
        return ""
    stretches = in_words([f"from {day_text(start)} to {day_text(end)}" for start, end in runs])
    return (
        f"Nothing was sold through sales channel 1 {stretches}: the grey band in the chart. "
        "Those weeks were no ordinary weeks, and the lists are tried on them like on any other."
    )


def the_check_in_words(tables: Tables) -> str:
    check = the_check(tables)
    counts = the_two_counts(check)
    if counts is None:
        part_one = "Part one cannot be read: the buyers with a hit are not shown for both lists."
    else:
        again, best = counts
        how = "more than" if again > best else "as many as" if again == best else "fewer than"
        so = "holds" if check.more_over_all_weeks else "does not hold"
        part_one = (
            f'Part one: over the {check.weeks} weeks together, "Buy again" found '
            f"{whole(again)} buyers and the best-seller list {whole(best)}. That is {how} "
            f"the best-seller list, so part one {so}."
        )
    part_two = (
        f'Part two: "Buy again" had more buyers with a hit in {check.weeks_buy_again_ahead} '
        f"of the {check.weeks} weeks, and the check asks for at least {WEEKS_TO_BE_AHEAD}. "
        f"So part two {'holds' if check.ahead_in_enough_weeks else 'does not hold'}."
    )
    lines = [
        wrap(
            "The question behind the check: does knowing what a customer bought before help "
            'to pick products for them? It does if "Buy again", the list that knows the '
            "customer, finds more buyers than the best-seller list, which is the same for "
            "everybody. Two things have to hold, and both were fixed before any list was "
            "tried."
        ),
        bullets(
            [
                f"Over the {LIST_WEEKS} weeks together, more buyers bought at least one "
                'product of their "Buy again" list than of the best-seller list.',
                f"The same is true in at least {WEEKS_TO_BE_AHEAD} of the {LIST_WEEKS} "
                "single weeks. This keeps a few strong weeks from deciding the answer alone.",
            ]
        ),
        wrap(f"{part_one} {part_two}"),
        wrap(f"**{check.verdict}.** {list_to_beat_in_words(tables)}"),
        picture(
            "hits_by_week",
            "Line chart: for each of the weeks, the share of the buyers who bought at least "
            "one product of their list, with one line for the best-seller list and one for "
            'the list "Buy again"',
        ),
        sources("simple_lists_weekly"),
    ]
    about_the_weeks = [
        the_weeks_in_words(tables),
        highest_and_lowest_week(tables, BUY_AGAIN),
        highest_and_lowest_week(tables, BEST_SELLERS),
        channel_1_in_words(tables),
    ]
    lines.append(wrap(" ".join(sentence for sentence in about_the_weeks if sentence)))
    return "\n\n".join(lines)


def with_own_products(tables: Tables, name: str) -> float | None:
    """Of the buyers with at least one own product: the share with a hit on a list."""
    rows = [row[name] for row in by_own_products(tables)[1:]]
    return divided(
        added_up([row["customer_weeks_with_a_hit"] for row in rows]),
        added_up([row["customer_weeks"] for row in rows]),
    )


def highest_and_lowest_number(tables: Tables) -> str:
    """The number of own products with the highest share of hits on "Buy again", and the lowest."""
    figures = [
        (
            int(row[BUY_AGAIN]["own_products_on_the_list"]),
            row[BUY_AGAIN]["share_of_customer_weeks_with_a_hit"],
        )
        for row in by_own_products(tables)
    ]
    known = [(number, value) for number, value in figures if value is not None]
    if len(known) < 2:
        return ""
    high = max(known, key=lambda pair: pair[1])
    low = min(known, key=lambda pair: pair[1])
    if high[1] == low[1]:
        return ""
    high_text, low_text = two_shares(high[1], low[1])

    def buyers_with(number: int) -> str:
        if number == 0:
            return "the buyers with no product of their own"
        if number == MOST_OWN_PRODUCTS:
            return f"the buyers with {number} or more own products"
        return f"the buyers with {number} own product{'' if number == 1 else 's'}"

    return (
        f'The share of buyers with a hit on "Buy again" is highest for {buyers_with(high[0])} '
        f"({high_text}) and lowest for {buyers_with(low[0])} ({low_text})."
    )


def products_in_a_week(tables: Tables) -> str:
    """How many products a buyer with one own product bought in the week, and one with twelve.

    Down a column of the table the buyers differ in more than what a list knows of them.
    This sentence says one way in which they differ, if the table shows it.
    """
    rows = by_own_products(tables)
    few, many = rows[1][BUY_AGAIN], rows[MOST_OWN_PRODUCTS][BUY_AGAIN]
    of_few = divided(few["bought_products"], few["customer_weeks"])
    of_many = divided(many["bought_products"], many["customer_weeks"])
    if of_few is None or of_many is None:
        return ""
    digits = next(
        (digits for digits in range(1, 4) if decimal(of_few, digits) != decimal(of_many, digits)),
        1,
    )
    figures = (
        f"A buyer with {MOST_OWN_PRODUCTS} or more products of their own bought "
        f"{decimal(of_many, digits)} different products in the week on average, and a buyer "
        f"with one product of their own {decimal(of_few, digits)}."
    )
    if decimal(of_many, digits) == decimal(of_few, digits) or of_many <= of_few:
        return figures
    return (
        f"{figures} A buyer who buys more products in a week gives any list more chances of a hit."
    )


def for_whom(tables: Tables) -> str:
    rows = by_own_products(tables)
    of_buyers = digits_of([row[BUY_AGAIN]["share_of_customer_weeks"] for row in rows])
    with_a_hit = digits_of(
        [row[name]["share_of_customer_weeks_with_a_hit"] for row in rows for name in LISTS]
    )
    on_the_list = digits_of(
        [row[name]["share_of_bought_products_on_the_list"] for row in rows for name in LISTS]
    )

    def figures_of(row: Row) -> list[str]:
        nobody = row["customer_weeks"] == 0
        return [
            cell(
                row["share_of_customer_weeks_with_a_hit"],
                lambda value: share(value, with_a_hit),
                nothing_to_count=nobody,
            ),
            cell(
                row["share_of_bought_products_on_the_list"],
                lambda value: share(value, on_the_list),
                nothing_to_count=nobody,
            ),
        ]

    lines = [
        wrap(
            f'"Buy again" puts a customer\'s own products on the list first, and a list has '
            f"{in_a_word(LIST_PLACES)} places. So between none and {in_a_word(LIST_PLACES)} "
            "places of a buyer's list hold products of their own, and best-sellers fill "
            "the rest. This part sorts the buyers by that number. The more own products, the "
            "more the list knows of the buyer."
        ),
        picture(
            "buyers_by_own_products",
            "Bar chart: the share of the buyers for each number of own products on their "
            f'list "Buy again", from none to {MOST_OWN_PRODUCTS} or more',
        ),
        table(
            [
                "Own products on the list",
                "Share of the buyers",
                "Best-sellers: buyers with a hit",
                "Best-sellers: bought products on the list",
                "Buy again: buyers with a hit",
                "Buy again: bought products on the list",
            ],
            [
                [
                    name_of_a_number(int(row[BUY_AGAIN]["own_products_on_the_list"])),
                    cell(
                        row[BUY_AGAIN]["share_of_customer_weeks"],
                        lambda value: share(value, of_buyers),
                    ),
                    *figures_of(row[BEST_SELLERS]),
                    *figures_of(row[BUY_AGAIN]),
                ]
                for row in rows
            ],
        ),
        sources("simple_lists_by_own_products"),
        picture(
            "hits_by_own_products",
            "Line chart: the share of the buyers with a hit for each number of own products "
            "on their list, with one line for the best-seller list and one for the list "
            '"Buy again"',
        ),
    ]
    sentences = [
        nothing_known(tables),
        "They are the buyers without a score of stage 2: "
        "[the page on the target and the features](target_and_features.md) counted the same "
        "customers in another way. In the first row of the table both lists are the "
        "best-seller list, so their figures are the same."
        if nothing_known(tables)
        else "",
    ]
    again, best = with_own_products(tables, BUY_AGAIN), with_own_products(tables, BEST_SELLERS)
    if again is not None and best is not None:
        again_text, best_text = two_shares(again, best)
        sentences.append(
            f"Among the buyers with at least one product of their own, {again_text} had a "
            f'hit on "Buy again" and {best_text} on the best-seller list.'
        )
    sentences.append(highest_and_lowest_number(tables))
    lines.append(wrap(" ".join(sentence for sentence in sentences if sentence)))
    lines.append(
        wrap(
            "Read the table along a row: there both lists are tried on the same buyers. Down "
            "a column the buyers differ in more than what a list knows of them. "
            f"{products_in_a_week(tables)}".strip()
        )
    )
    return "\n\n".join(lines)


def own_products_at_the_places(tables: Tables) -> str:
    """At how many lists the first and the last place of "Buy again" held an own product."""
    rows = by_place(tables)
    first, last = rows[0][BUY_AGAIN], rows[-1][BUY_AGAIN]
    top = divided(first["customer_weeks_with_an_own_product"], first["customer_weeks"])
    end = divided(last["customer_weeks_with_an_own_product"], last["customer_weeks"])
    if top is None or end is None:
        return ""
    top_text, end_text = two_shares(top, end)
    return (
        f'On {top_text} of the lists "Buy again" the first place held a product of the '
        f"customer's own, and on {end_text} the last place did. On the other lists a "
        "best-seller stood there. The rule of the list decides this: a place holds an own "
        "product on every list with at least that many own products."
    )


def the_places(tables: Tables) -> str:
    rows = by_place(tables)
    bought = digits_of([row[name]["share_that_bought_it"] for row in rows for name in LISTS])
    own = digits_of(
        [
            divided(
                row[BUY_AGAIN]["customer_weeks_with_an_own_product"],
                row[BUY_AGAIN]["customer_weeks"],
            )
            for row in rows
        ]
    )
    again = digits_of([row[BUY_AGAIN]["share_of_own_products_bought"] for row in rows])

    def figures_of(row: dict[str, Row]) -> list[str]:
        mine = row[BUY_AGAIN]
        return [
            str(int(mine["place"])),
            cell(row[BEST_SELLERS]["share_that_bought_it"], lambda value: share(value, bought)),
            cell(mine["share_that_bought_it"], lambda value: share(value, bought)),
            cell(
                divided(mine["customer_weeks_with_an_own_product"], mine["customer_weeks"])
                if mine["customer_weeks_with_an_own_product"] is not None
                else None,
                lambda value: share(value, own),
                nothing_to_count=mine["customer_weeks"] == 0,
            ),
            cell(
                mine["share_of_own_products_bought"],
                lambda value: share(value, again),
                nothing_to_count=mine["customer_weeks_with_an_own_product"] == 0,
            ),
        ]

    lines = [
        wrap(
            "The first place of a list is meant to be the best guess. This part asks, for "
            "each place of each list, how many of the buyers bought the product that stood "
            "there. If the order of a list is worth anything, the first place is bought "
            "more often than the last."
        ),
        picture(
            "hits_by_place",
            f"Line chart: for each place of a list from 1 to {LIST_PLACES}, the share of the "
            "buyers who bought the product at that place, with one line for the best-seller "
            'list and one for the list "Buy again"',
        ),
        table(
            [
                "Place",
                "Best-sellers: buyers who bought it",
                "Buy again: buyers who bought it",
                "Buy again: lists with an own product here",
                "Buy again: own products bought again",
            ],
            [figures_of(row) for row in rows],
        ),
        sources("simple_lists_by_place"),
    ]
    sentences = [first_and_last_place(tables), own_products_at_the_places(tables)]
    lines.append(wrap(" ".join(sentence for sentence in sentences if sentence)))
    lines.append(
        wrap(
            "The last column looks only at the places that held an own product, and asks "
            "how many of those products the customer bought again in the week. "
            f"{bought_again_at_the_top(tables)}".strip()
        )
    )
    lines.append(
        picture(
            "own_products_bought_again",
            'Bar chart: for each place of the list "Buy again", the share of the own '
            "products at that place that the customer bought again in the week",
        )
    )
    return "\n\n".join(lines)


def the_measure(tables: Tables) -> str:
    rows = lists(tables)
    again, best = rows[BUY_AGAIN]["map_at_12"], rows[BEST_SELLERS]["map_at_12"]
    lines = [
        wrap(
            "H&M published the data for a competition on Kaggle. It asked for "
            f"{in_a_word(LIST_PLACES)} products for each customer and judged the lists by a "
            f'measure called "mean average precision at {LIST_PLACES}". The measure also '
            "asks where on the list a hit stands. For one buyer it works like this. Go down "
            "the list. At every place where the product was bought, write down which share "
            "of the places up to there were hits: a hit at place 1 gives 1 of 1, a second "
            "hit at place 3 gives 2 of 3. Add those shares up and divide by the number of "
            f"different products that the buyer bought, or by {LIST_PLACES} if they bought "
            "more. A list with its hit at the top scores higher than a list with the same "
            "hit at the bottom. The mean over all buyers is the measure. It lies between 0 "
            "and 1."
        )
    ]
    if again is not None and best is not None:
        how = (
            "higher than" if again > best else "the same as" if close(again, best) else "lower than"
        )
        lines.append(
            wrap(
                f"Over the {LIST_WEEKS} weeks together the measure is "
                f'{decimal(again, DIGITS_OF_THE_MEASURE)} for "Buy again" and '
                f"{decimal(best, DIGITS_OF_THE_MEASURE)} for the best-seller list. The value "
                f'of "Buy again" is {how} that of the best-seller list.'
            )
        )
    lines.append(
        wrap(
            "These values cannot be set next to the leaderboard of the competition. The "
            "competition judged lists for one week that the published data does not hold: "
            "the seven days after its last day. This page judges lists for the buyers of "
            f"{LIST_WEEKS} earlier weeks. The measure is shown because it is the one that "
            "people who know the competition will ask for. The check of this page does not "
            "use it."
        )
    )
    lines.append(sources("simple_lists", "simple_lists_weekly"))
    return "\n\n".join(lines)


def cannot_say(tables: Tables) -> str:
    runs = weeks_without_channel_1(tables)
    stretches = in_words([f"from {day_text(start)} to {day_text(end)}" for start, end in runs])
    no_ordinary_year = (
        [
            "**How the lists do in an ordinary year.** Nothing was sold through sales "
            f"channel 1 {stretches}, inside the {LIST_WEEKS} weeks. "
            "[The findings page](findings.md) shows how unusual those weeks were."
        ]
        if runs
        else []
    )
    return bullets(
        [
            "**Whether a list makes anybody buy.** A hit is not an effect. Nobody was shown "
            "a list, so a hit says that the list named a product that the customer bought, "
            "not that showing it would have made them buy. That needs a test in which some "
            "customers see a list and others do not.",
            "**Anything about customers who did not buy.** Only buyers are judged, so no "
            "share on this page is a share of all customers. In most weeks most customers "
            "buy nothing, and "
            "[the page on the target and the features](target_and_features.md) says how few "
            "do.",
            "**Why a product was bought again.** The data holds no returns. A customer who "
            "buys the same product again may be changing a size, and the data cannot tell "
            "that from wanting it twice.",
            "**Whether a product could still be bought.** The data holds no stock, so a "
            "list may name a product that was sold out. It holds purchases only, never what "
            "a customer looked at.",
            "**What a product in another colour would have counted.** A product is one "
            "design in one colour. A customer who buys a design again in another colour "
            "bought another product, and that is no hit.",
            *no_ordinary_year,
            f"**How the lists do on weeks that nothing has looked at.** The {LIST_WEEKS} "
            "weeks are the weeks that stage 2 learned from. The two lists learn nothing, so "
            "that bends no figure here. The lists of the later steps do learn, and they are "
            "judged on the live weeks.",
            "**Anything about one customer.** Every figure is a total over many buyers.",
        ]
    )


def can_change() -> str:
    return bullets(
        [
            "**What counts as a product.** One design in one colour, as here, or one design "
            "in any colour.",
            f"**The week of the best-sellers.** The {in_a_word(7 * BEST_SELLER_WEEKS)} days "
            "before the week. It could be two weeks or four.",
            f'**How far "Buy again" looks back and how it orders the products.** '
            f"{BUY_AGAIN_WEEKS} weeks, the most recently bought first.",
            '**Whether best-sellers fill the list "Buy again".** Without them a customer '
            "with few own products gets a short list.",
            "**Which read-out is the main one.** The share of the buyers with at least one "
            "hit. It could be the share of the bought products on the list, or the measure "
            "of the competition.",
            f"**The weeks.** The {LIST_WEEKS} weeks before the live weeks.",
            "Each change is a new build with new figures. It is written down on "
            "[the decisions page](decisions.md) before its result is looked at.",
        ]
    )


def comes_next(tables: Tables) -> str:
    name = IN_A_SENTENCE[the_check(tables).list_to_beat]
    return wrap(
        "Step 4.2 builds lists with more effort: products that are bought together, and a "
        f"ranker that puts the candidates in order, {in_a_word(LIST_PLACES)} products for "
        "each customer. Step 4.3 then judges those lists on the live weeks, against the "
        f"list to beat of this page: {name}. Each step starts when the owner of the project "
        "asks for it. Stage 3, the question of who really needs a discount, comes after "
        "stage 4: the owner decided that order."
    )


def how_made(run: str) -> str:
    folder = SIMPLE_LISTS.folder.as_posix()
    return bullets(
        [
            "dbt makes the best-seller list of each week. `fct_best_sellers` in the dataset "
            f"`marts` holds the {in_a_word(LIST_PLACES)} products of each of the "
            f"{LIST_WEEKS} weeks. The SQL, with the rule, is in "
            "[fct_best_sellers.sql](../dbt/models/marts/fct_best_sellers.sql).",
            f'The lists "Buy again" are not stored: {in_a_word(LIST_PLACES)} rows for every '
            "buyer of every week would take more room than the project has left in "
            "BigQuery. dbt works "
            "them out inside its queries "
            "([int_buy_again_lists.sql](../dbt/models/intermediate/int_buy_again_lists.sql)) "
            "and keeps only the hits. `fct_list_hits` in `marts` holds every product that a "
            "customer bought in a week and that stood on one of their two lists. That table "
            "is about single customers, so nothing public reads it.",
            "dbt then builds four small result tables in the dataset `reporting`, which hold "
            "totals only. The SQL is in [dbt/models/reporting](../dbt/models/reporting), in "
            "the files whose names start with `simple_lists`.",
            "Five checks run at every build. One counts the pieces of every best-seller a "
            "second time, by the day where the table counts by the week. One works every "
            "hit out a second time without building a list. One sets the weekly table "
            "against the purchases and against the buyers that "
            "[the findings page](findings.md) counted. One sets the other tables against "
            "the hits and against the buyers with a score of stage 2. One counts the hits "
            "of every place again.",
            "Tests on made-up customers, who buy on days and in numbers that sit on each "
            "side of every limit, make sure that the rules do what the words say, and that "
            "no list changes when the purchases from the first day of its week on are "
            "changed ([tests/test_simple_lists.py](../tests/test_simple_lists.py)).",
            f'The job "Build the tables" runs all of this on the full data. The job "Print '
            f'the answers" then prints the result tables: [this run]({REPOSITORY}/actions/'
            f"runs/{run}). Only totals are printed, and no count of 1 to "
            f"{SMALLEST_GROUP - 1} customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            f"fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.lists_page` draws the charts and writes this "
            "page from the saved tables. A test writes the page once more and compares, so "
            "the page and the tables cannot drift apart.",
        ]
    )


# ----------------------------------------------------------------------------------------
# What has to be true of the tables before the page is written
# ----------------------------------------------------------------------------------------


def check_a_share(part: object, top: object, bottom: object, what: str) -> None:
    """Stop unless a share is one count divided by the other, wherever all three are shown."""
    if part is None or top is None or bottom is None or bottom == 0:
        return
    holds(close(float(part), top / bottom), f"A share is one figure divided by the other: {what}.")


def check_the_measure(measure: object, hits: object, buyers: object, what: str) -> None:
    """Stop unless the measure of the competition lies within its bounds.

    A buyer with a hit adds at least one part in 144 and at most 1, and a buyer without a
    hit adds nothing. So the measure lies between the share of the buyers with a hit
    divided by 144 and that share itself.
    """
    if measure is None or hits is None or buyers is None or buyers == 0:
        return
    with_a_hit = hits / buyers
    holds(
        with_a_hit / SMALLEST_PART_OF_THE_MEASURE - 1e-12 <= measure <= with_a_hit + 1e-12,
        f"The measure of the competition lies within its bounds: {what}.",
    )


def check_the_hits(row: Row, buyers: str, hits: str, what: str) -> None:
    """Stop unless the figures of one row about its hits fit each other."""
    found, products = row[hits], row["bought_products"]
    on_the_list = row["bought_products_on_the_list"]
    if row[buyers] is not None and found is not None:
        holds(found <= row[buyers], f"No more buyers have a hit than there are: {what}.")
    if found is not None and on_the_list is not None:
        holds(
            found <= on_the_list <= LIST_PLACES * found,
            f"The bought products on the list fit the buyers with a hit: {what}.",
        )
    if products is not None and on_the_list is not None:
        holds(on_the_list <= products, f"No more products are on the list than bought: {what}.")
    if row[buyers] is not None and products is not None:
        holds(products >= row[buyers], f"Every buyer bought at least one product: {what}.")


def check_the_lists(tables: Tables) -> None:
    """Stop unless the table of the two lists is what the page takes it to be."""
    rows = tables["simple_lists"]
    holds(
        [str(row["list_name"]) for row in sorted(rows, key=lambda row: row["list_order"])]
        == list(LISTS),
        "The table of the lists has one row for each list, in the order of the page.",
    )
    best, again = lists(tables)[BEST_SELLERS], lists(tables)[BUY_AGAIN]
    for column in ("weeks", "customer_weeks", "bought_products"):
        holds(best[column] == again[column], f"Both lists are tried on the same buyers: {column}.")
    holds(again["weeks"] == LIST_WEEKS, f"The lists are tried on {LIST_WEEKS} weeks.")
    for name in LISTS:
        row = lists(tables)[name]
        check_the_hits(row, "customer_weeks", "customer_weeks_with_a_hit", name)
        check_a_share(
            row["share_of_customer_weeks_with_a_hit"],
            row["customer_weeks_with_a_hit"],
            row["customer_weeks"],
            f"the buyers with a hit of {name}",
        )
        check_a_share(
            row["share_of_bought_products_on_the_list"],
            row["bought_products_on_the_list"],
            row["bought_products"],
            f"the bought products on the list of {name}",
        )
        check_the_measure(
            row["map_at_12"], row["customer_weeks_with_a_hit"], row["customer_weeks"], name
        )
        holds(0 <= row["weeks_ahead"] <= row["weeks"], f"A list is ahead in 0 to 40 weeks: {name}.")
    holds(
        best["weeks_ahead"] + again["weeks_ahead"] <= again["weeks"],
        "In no week are both lists ahead.",
    )
    check = the_check(tables)
    by_the_rule = the_list_to_beat(check.best_sellers_found, check.buy_again_found)
    holds(
        by_the_rule is None or by_the_rule == check.list_to_beat,
        "The list to beat is the one that the rule names.",
    )


def check_the_weeks(tables: Tables) -> None:
    """Stop unless the weekly table fits the table of the lists and the weekly sales."""
    the_weeks = weeks(tables)
    holds(
        all(set(week) == set(LISTS) for week in the_weeks),
        "Every week has one row for each list.",
    )
    holds(
        [week[BUY_AGAIN]["week_start"] for week in the_weeks] == list(THE_WEEKS),
        f"The weeks of the lists are the {LIST_WEEKS} weeks before the live weeks.",
    )
    sales = {week["week_start"]: week for week in tables["kpi_weekly"]}
    for week in the_weeks:
        best, again = week[BEST_SELLERS], week[BUY_AGAIN]
        start = again["week_start"]
        what = f"the week from {day_text(start)}"
        holds(
            again["last_day"] == start + timedelta(days=6) == best["last_day"],
            f"A week has seven days: {what}.",
        )
        for column in ("buying_customers", "bought_products"):
            holds(best[column] == again[column], f"Both lists have the same buyers in {what}.")
        holds(start in sales, f"The weekly sales know {what}.")
        if again["buying_customers"] is not None and sales[start]["buying_customers"] is not None:
            holds(
                again["buying_customers"] == sales[start]["buying_customers"],
                f"The buyers are the buyers of the weekly sales in {what}.",
            )
        for name in LISTS:
            row = week[name]
            check_the_hits(row, "buying_customers", "customers_with_a_hit", f"{name}, {what}")
            check_a_share(
                row["share_of_customers_with_a_hit"],
                row["customers_with_a_hit"],
                row["buying_customers"],
                f"the buyers with a hit of {name} in {what}",
            )
            check_a_share(
                row["share_of_bought_products_on_the_list"],
                row["bought_products_on_the_list"],
                row["bought_products"],
                f"the bought products on the list of {name} in {what}",
            )
            check_the_measure(
                row["map_at_12"],
                row["customers_with_a_hit"],
                row["buying_customers"],
                f"{name}, {what}",
            )
    # The weeks add up to the row of each list, wherever no week is left empty.
    for name in LISTS:
        total = lists(tables)[name]
        for of_the_weeks, of_the_list in (
            ("buying_customers", "customer_weeks"),
            ("customers_with_a_hit", "customer_weeks_with_a_hit"),
            ("bought_products", "bought_products"),
            ("bought_products_on_the_list", "bought_products_on_the_list"),
        ):
            together = added_up([week[name][of_the_weeks] for week in the_weeks])
            if together is not None and total[of_the_list] is not None:
                holds(
                    together == total[of_the_list],
                    f"The weeks add up to all weeks together: {of_the_list} of {name}.",
                )
        other = BEST_SELLERS if name == BUY_AGAIN else BUY_AGAIN
        hits = [
            (week[name]["customers_with_a_hit"], week[other]["customers_with_a_hit"])
            for week in the_weeks
        ]
        if all(mine is not None and theirs is not None for mine, theirs in hits):
            holds(
                sum(1 for mine, theirs in hits if mine > theirs) == total["weeks_ahead"],
                f"The weeks in which a list is ahead are counted from the weeks: {name}.",
            )


def check_the_numbers(tables: Tables) -> None:
    """Stop unless the table by the number of own products fits the others."""
    rows = by_own_products(tables)
    holds(
        all(set(row) == set(LISTS) for row in rows)
        and [row[BUY_AGAIN]["own_products_on_the_list"] for row in rows]
        == list(range(MOST_OWN_PRODUCTS + 1)),
        "The buyers are sorted by 0 to 12 own products, with one row for each list.",
    )
    for row in rows:
        best, again = row[BEST_SELLERS], row[BUY_AGAIN]
        what = f"{name_of_a_number(int(again['own_products_on_the_list']))} own products"
        for column in ("customer_weeks", "share_of_customer_weeks", "bought_products"):
            holds(best[column] == again[column], f"Both lists have the same buyers: {what}.")
        for name in LISTS:
            check_the_hits(row[name], "customer_weeks", "customer_weeks_with_a_hit", what)
            check_a_share(
                row[name]["share_of_customer_weeks_with_a_hit"],
                row[name]["customer_weeks_with_a_hit"],
                row[name]["customer_weeks"],
                f"the buyers with a hit of {name}, {what}",
            )
            check_a_share(
                row[name]["share_of_bought_products_on_the_list"],
                row[name]["bought_products_on_the_list"],
                row[name]["bought_products"],
                f"the bought products on the list of {name}, {what}",
            )
            check_a_share(
                row[name]["share_of_customer_weeks"],
                row[name]["customer_weeks"],
                lists(tables)[name]["customer_weeks"],
                f"the buyers of {name}, {what}",
            )
            check_the_measure(
                row[name]["map_at_12"],
                row[name]["customer_weeks_with_a_hit"],
                row[name]["customer_weeks"],
                f"{name}, {what}",
            )
    # A buyer without an own product gets the best-seller list from both lists.
    nothing_known_of = rows[0]
    for column in ("customer_weeks_with_a_hit", "bought_products_on_the_list", "map_at_12"):
        holds(
            nothing_known_of[BEST_SELLERS][column] == nothing_known_of[BUY_AGAIN][column],
            f"For buyers without an own product the two lists are the same list: {column}.",
        )
    for name in LISTS:
        total = lists(tables)[name]
        for column in (
            "customer_weeks",
            "customer_weeks_with_a_hit",
            "bought_products",
            "bought_products_on_the_list",
        ):
            together = added_up([row[name][column] for row in rows])
            if together is not None and total[column] is not None:
                holds(
                    together == total[column],
                    f"The numbers of own products add up to all buyers: {column} of {name}.",
                )
    # The buyers with an own product are the buyers who had a score in stage 2: both mean a
    # purchase in the 52 weeks before the week.
    scored = [week for week in tables["target_weekly"] if week["week_start"] in THE_WEEKS]
    holds(len(scored) == LIST_WEEKS, "The table of the target knows every week of the lists.")
    with_a_score = added_up([week["scored_customers_who_bought"] for week in scored])
    without_one = added_up([week["buying_customers_not_scored"] for week in scored])
    with_own = added_up([row[BUY_AGAIN]["customer_weeks"] for row in rows[1:]])
    without_own = rows[0][BUY_AGAIN]["customer_weeks"]
    if with_a_score is not None and with_own is not None:
        holds(
            with_a_score == with_own,
            "The buyers with an own product are the buyers with a score of stage 2.",
        )
    if without_one is not None and without_own is not None:
        holds(
            without_one == without_own,
            "The buyers without an own product are the buyers without a score of stage 2.",
        )


def check_the_places(tables: Tables) -> None:
    """Stop unless the table by the place on the list fits the others."""
    rows = by_place(tables)
    holds(
        all(set(row) == set(LISTS) for row in rows)
        and [row[BUY_AGAIN]["place"] for row in rows] == list(range(1, LIST_PLACES + 1)),
        "The table of the places has the places 1 to 12, with one row for each list.",
    )
    numbers = by_own_products(tables)
    before = None
    for row in rows:
        best, again = row[BEST_SELLERS], row[BUY_AGAIN]
        place = int(again["place"])
        what = f"place {place}"
        for name in LISTS:
            holds(
                row[name]["customer_weeks"] == lists(tables)[name]["customer_weeks"],
                f"Every buyer has a list of each kind: {name}, {what}.",
            )
            check_a_share(
                row[name]["share_that_bought_it"],
                row[name]["customer_weeks_that_bought_it"],
                row[name]["customer_weeks"],
                f"the buyers who bought the product of {name} at {what}",
            )
        holds(
            best["customer_weeks_with_an_own_product"] is None
            and best["customer_weeks_that_bought_an_own_product"] is None
            and best["share_of_own_products_bought"] is None,
            f"The best-seller list does not ask for own products: {what}.",
        )
        with_own = again["customer_weeks_with_an_own_product"]
        bought_own = again["customer_weeks_that_bought_an_own_product"]
        check_a_share(
            again["share_of_own_products_bought"],
            bought_own,
            with_own,
            f"the own products bought again at {what}",
        )
        if with_own is not None and bought_own is not None:
            holds(bought_own <= with_own, f"No more own products were bought than stood at {what}.")
        if bought_own is not None and again["customer_weeks_that_bought_it"] is not None:
            holds(
                bought_own <= again["customer_weeks_that_bought_it"],
                f"The own products bought at {what} are among the products bought there.",
            )
        if with_own is not None and again["customer_weeks"] is not None:
            holds(with_own <= again["customer_weeks"], f"No more lists than buyers: {what}.")
        # A place holds an own product on every list with at least that many own products.
        that_many = added_up([number[BUY_AGAIN]["customer_weeks"] for number in numbers[place:]])
        if with_own is not None and that_many is not None:
            holds(
                with_own == that_many,
                f"An own product stands at {what} on the lists with that many own products.",
            )
        if with_own is not None and before is not None:
            holds(with_own <= before, f"Fewer lists hold an own product further down: {what}.")
        before = with_own if with_own is not None else before
    for name in LISTS:
        together = added_up([row[name]["customer_weeks_that_bought_it"] for row in rows])
        on_the_list = lists(tables)[name]["bought_products_on_the_list"]
        if together is not None and on_the_list is not None:
            holds(
                together == on_the_list,
                f"The places add up to the bought products on the list: {name}.",
            )


def check_the_tables(tables: Tables) -> None:
    """Stop unless the tables are what the sentences of the page take them to be."""
    check_the_lists(tables)
    check_the_weeks(tables)
    check_the_numbers(tables)
    check_the_places(tables)


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds the three sets of saved result tables."""
    check_the_tables(tables)
    blocks = [
        '# Two simple lists of products: best-sellers and "Buy again"',
        "<!-- This page is written by src/retail/reports/lists_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            "Stage 4 of the project asks what to show each customer: "
            f"{in_a_word(LIST_PLACES)} products for a customer and a week. This page is "
            "step 4.1, the first step of that stage, and it builds no model. It makes the "
            "two simplest lists that a retailer could show a customer, and counts how often "
            "a customer bought a product that stood on their list."
        ),
        wrap(
            "The two lists are the yardstick of the stage. A list that a later step builds "
            "with more effort has to find more buyers than the better of these two. If it "
            "does not, the effort was not worth it."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## The two lists",
        the_two_lists(),
        "## What the two lists found",
        what_they_found(tables),
        '## The check: does "Buy again" find more buyers than the best-sellers?',
        the_check_in_words(tables),
        "## For whom the lists work",
        for_whom(tables),
        "## Which places of a list are right",
        the_places(tables),
        "## The measure of the competition",
        the_measure(tables),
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
    """The three sets of saved result tables together, and the run they come from."""
    tables: Tables = {}
    runs = set()
    for table_set in (BUSINESS_QUESTIONS, TARGET_AND_FEATURES, SIMPLE_LISTS):
        saved, run = saved_answers(table_set)
        tables.update(saved)
        runs.add(run)
    if len(runs) != 1:
        raise AnswersError("The sets of saved tables do not come from the same run.")
    return tables, runs.pop()


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = lists_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {lists_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
