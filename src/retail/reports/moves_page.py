"""Write the page of step 2B.2: how customers move between the groups over a year.

    uv run python -m retail.reports.moves_page

draws the charts (moves_charts.py) and writes docs/customer_moves.md. Both are made from the
saved result tables in reports/customer_moves and reports/business_questions
(collect_answers.py), and from nothing else.

The rules are not made here. The two days, the groups of each day, what the page reads out
and the check were written down in docs/decisions.md and in customer_moves.py before any
move was counted. This file reads the result off the tables by those rules and puts it into
plain words. The check is worked out in one place, the function "the_check" of
customer_moves.py.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "highest" or "fewer". Each such claim is either tested against
the tables before the sentence is written (the function "holds" of findings.py), or the
sentence is chosen by what the tables say. This file was written before the tables had been
printed, so it has a sentence for either outcome of the check: the page can say that the
order of the groups lasts a year and it can say that it does not, and the tables decide
which.

Figures that the tables leave empty. No page of the project shows a count of 1 to 9
customers, so the tables leave such a count empty, together with the figures that rest on
it. The page then writes "not shown" in a table and leaves out a sentence that would need
the figure. It never works such a count out from the figures around it. A cell of a table is
left blank where there is nothing to count: a group without any customer has no shares.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

from retail.reports import charts, moves_charts
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    CUSTOMER_MOVES,
    SMALLEST_GROUP,
    AnswersError,
)
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.customer_groups import (
    BACK,
    FREQUENT,
    FREQUENT_FROM_WEEKS,
    GONE,
    LOOKS_BACK_WEEKS,
    NEW,
    NEW_WITHIN_WEEKS,
    NO_PURCHASE_YET,
    OCCASIONAL,
    RECENT_WEEKS,
    REGULAR,
    REGULAR_FROM_WEEKS,
    RULES,
    SLIPPING_AWAY,
)
from retail.reports.customer_moves import (
    EARLIER_GROUP_ORDER,
    EARLIER_GROUPS,
    GONE_OR_NO_PURCHASE_YET,
    LATER_GROUPS,
    NEW_OR_BACK,
    ON_BOTH_DAYS,
    ORDER_OF_FREQUENT,
    ORDER_OF_GONE,
    RULES_OF_THE_PAIRS,
    THE_ORDER_DOES_NOT_LAST,
    THE_ORDER_LASTS,
    WEEKS_APART,
    OrderOfShares,
    the_check,
)
from retail.reports.findings import (
    REPOSITORY,
    FindingsError,
    bullets,
    decimal,
    holds,
    one,
    share,
    whole,
    wrap,
)
from retail.reports.groups_charts import DAY as DAY_OF_STEP_2B1
from retail.reports.groups_charts import NOT_SHOWN
from retail.reports.groups_page import (
    FIRST_DAY_OF_DATA,
    cell,
    close,
    digits_that_tell_apart,
    from_highest_to_lowest,
    sources,
    table,
)
from retail.reports.markdown_page import in_a_word
from retail.reports.moves_charts import (
    BOUGHT_IN_YEAR_1,
    EARLIER_DAY,
    LATER_DAY,
    SAME_ON_THE_LATER_DAY,
    all_customers,
    earlier_groups,
    pairs,
    per_customer,
    share_on_the_later_day,
    size_of_the_later_group,
)

PAGE = Path("docs/customer_moves.md")
# The commit that holds the rules of this step and the code that carries them out. It was
# pushed before the tables of the step were built from real data.
RULES_COMMIT = "ac1228cbac0fb03d2d61752d7f71b605afa16f34"
# The run of GitHub's checks in which the tables were first built from real data: on the
# sample, a tenth of the customers. Its log shows counts only, the check of the result
# tables prints no number, and nobody looked at the tables of the sample.
FIRST_TRIAL = "52129348327"
# The run of "Build the tables" in which the tables were built from the full data.
FIRST_BUILD = "52130591000"
# The commits between the rules and that run, each with what it changed. None changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The commit that holds the code of this page, with a sentence for either outcome of the
# check. A commit cannot name itself, so the name is filled in afterwards, and the paragraph
# that needs it is written only once it is there.
PAGE_CODE_COMMIT = "c5c1314b4a05d518e9365294aac8f3cd9b35a7ca"
# The heading on the decisions page under which everything is listed that was changed on
# this page after the result was known. A test makes sure that the heading is there.
WHAT_HAPPENED = "What happened when the moves were counted"

# The first and the last day of each of the two years. Year 1 is the 52 weeks before the
# earlier day, and year 2 the 52 weeks between the two days.
FIRST_DAY_OF_YEAR_1 = EARLIER_DAY - timedelta(weeks=LOOKS_BACK_WEEKS)
LAST_DAY_OF_YEAR_1 = EARLIER_DAY - timedelta(days=1)
LAST_DAY_OF_YEAR_2 = LATER_DAY - timedelta(days=1)
# The groups of the later day whose customers bought in year 2: all but the last two.
BOUGHT_IN_YEAR_2 = tuple(name for name in LATER_GROUPS if name not in (GONE, NO_PURCHASE_YET))
# The pairs of an earlier and a later group that cannot happen. A customer of an earlier
# group that bought in year 1 has a purchase from before the 52 weeks of the later day. So
# a year later they are neither "New" nor in "No purchase yet".
CANNOT_HAPPEN = tuple(
    (earlier, later) for earlier in BOUGHT_IN_YEAR_1 for later in (NEW, NO_PURCHASE_YET)
)
# The name of the row of the yearly sales of step 1.2 that holds the whole year.
WHOLE_YEAR = "Whole year"
# The places of the three groups of question 6 of step 1.2 in their table.
KEPT, LOST, NEW_IN_YEAR_2 = 1, 2, 3

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{moves_charts.FOLDER.as_posix()}/{name}.png)"


def by_name(tables: Tables) -> dict[str, Row]:
    """The rows of the groups of the earlier day, by the name of the group."""
    return {str(row["earlier_group"]): row for row in earlier_groups(tables)}


def added_up(counts: Sequence[object]) -> int | None:
    """Counts added up, or nothing if one of them is not shown.

    A count that is not shown stands for 1 to 9 customers. A sum that left it out would be
    wrong, and a sum that is shown next to its other parts would give the count away.
    """
    return None if any(count is None for count in counts) else sum(counts)


def later_sizes(tables: Tables, earlier_name: str) -> int | None:
    """How many customers are, on the later day, in what the earlier day calls one group."""
    return added_up(
        [size_of_the_later_group(tables, name) for name in SAME_ON_THE_LATER_DAY[earlier_name]]
    )


def moved(tables: Tables, earlier: Sequence[str], later: Sequence[str]) -> int | None:
    """How many customers went from some groups of the earlier day to some of the later day."""
    rows = pairs(tables)
    return added_up([rows[before, after]["customers"] for before in earlier for after in later])


def without_channel_1(tables: Tables) -> list[tuple[date, date]]:
    """The runs of weeks of year 2 in which nothing was sold through sales channel 1."""
    return [
        (start, end)
        for start, end in charts.weeks_without_channel_1(charts.full_weeks(tables))
        if EARLIER_DAY <= start and end < LATER_DAY
    ]


def change_in_pieces(tables: Tables) -> float:
    """How many more pieces year 2 sold than year 1, as a share. Below zero: fewer."""
    return one(tables["sales_year_on_year"], "period_name", WHOLE_YEAR)["change_in_pieces"]


def pieces_of_year_2_in_words(tables: Tables) -> str:
    """One sentence that sets the pieces of year 2 against those of year 1."""
    change = change_in_pieces(tables)
    if change < 0:
        return f"Year 2 sold {share(-change)} fewer pieces than year 1."
    if change > 0:
        return f"Year 2 sold {share(change)} more pieces than year 1."
    return "Year 2 sold as many pieces as year 1."


def weeks_in_words(weeks: float, other: float) -> tuple[str, str]:
    """Two numbers of weeks per customer, written so that two that differ read differently."""
    for digits in (1, 2, 3):
        written = decimal(weeks, digits), decimal(other, digits)
        if written[0] != written[1] or weeks == other:
            return written
    return decimal(weeks, 3), decimal(other, 3)


def weeks_of(row: Row) -> tuple[float | None, float | None]:
    """In how many weeks a customer of a group bought, in year 1 and in year 2."""
    return (
        per_customer(row, "customer_weeks_with_purchase_year_1"),
        per_customer(row, "customer_weeks_with_purchase_year_2"),
    )


# ----------------------------------------------------------------------------------------
# The check in words
# ----------------------------------------------------------------------------------------


def what_is_asked(order: OrderOfShares) -> str:
    return f"The share of customers who are {order.later_group} a year later"


def read_out(order: OrderOfShares, digits: int) -> str:
    """The shares of one order of the check that the tables show, in that order."""
    return ", ".join(
        f"{name} {share(value, digits)}" for name, value in order.shares if value is not None
    )


def digits_of(order: OrderOfShares) -> int:
    return digits_that_tell_apart([value for _, value in order.shares if value is not None])


def why_not(tables: Tables, order: OrderOfShares) -> str:
    """Why one order of the check does not hold: the first two neighbours out of order."""
    before, after = order.first_break
    values = dict(order.shares)
    sizes = by_name(tables)
    digits = digits_of(order)
    missing = [name for name in (before, after) if values[name] is None]
    if missing and sizes[missing[0]]["customers"] == 0:
        return (
            f'the group "{missing[0]}" has no customer, so it has no such share, and the '
            f"order cannot be read."
        )
    if missing:
        return (
            f'the share of the group "{missing[0]}" rests on a count of 1 to '
            f"{SMALLEST_GROUP - 1} customers and is not shown, so the order cannot be read."
        )
    return (
        f'the share of the group "{after}" ({share(values[after], digits)}) is not '
        f"{'higher' if order.rises else 'lower'} than the share of the group "
        f'"{before}" ({share(values[before], digits)}).'
    )


def one_order_in_words(tables: Tables, order: OrderOfShares) -> str:
    """One of the two orders of the check, when the check as a whole does not hold."""
    names = in_words([name for name, _ in order.shares])
    way = "rise" if order.rises else "fall"
    read = read_out(order, digits_of(order))
    if order.holds:
        return (
            f"{what_is_asked(order)} does {way} from group to group in the order {names}: {read}."
        )
    shown = f" The shares that the tables show: {read}." if read else ""
    return (
        f"{what_is_asked(order)} should {way} from group to group in the order {names}. It "
        f"does not: {why_not(tables, order)}{shown}"
    )


def verdict_in_words(tables: Tables) -> str:
    """The check as one paragraph: what was asked for and what came out."""
    check = the_check(tables)
    if check.holds:
        return wrap(
            f"**{THE_ORDER_LASTS}.** Both parts of the check hold. "
            f"{what_is_asked(check.gone)} rises from group to group in the order that was "
            f"set in advance: {read_out(check.gone, digits_of(check.gone))}. And the share "
            f"who are {check.frequent.later_group} a year later falls: "
            f"{read_out(check.frequent, digits_of(check.frequent))}."
        )
    return wrap(
        f"**{THE_ORDER_DOES_NOT_LAST}**, by the check that was set in advance. "
        f"{one_order_in_words(tables, check.gone)} "
        f"{one_order_in_words(tables, check.frequent)}"
    )


# ----------------------------------------------------------------------------------------
# The list at the top
# ----------------------------------------------------------------------------------------


def staying(tables: Tables) -> str:
    """The share of each group that both days have who are in the same group on both days."""
    rows = pairs(tables)
    known = [
        (name, rows[name, name]["share_of_the_earlier_group"])
        for name in ON_BOTH_DAYS
        if rows[name, name]["share_of_the_earlier_group"] is not None
    ]
    if not known:
        return ""
    digits = 1
    return (
        "The share of the customers of a group who are in the same group a year later: "
        + ", ".join(f"{name} {share(value, digits)}" for name, value in known)
        + "."
    )


def staying_in_short(tables: Tables) -> str:
    said = staying(tables)
    return f"**How many customers stay where they were.** {said}" if said else ""


def not_buying_for_a_year(tables: Tables) -> str:
    """How many of the customers who bought in year 1 are Gone a year later."""
    sizes = by_name(tables)
    bought = added_up([sizes[name]["customers"] for name in BOUGHT_IN_YEAR_1])
    gone = moved(tables, BOUGHT_IN_YEAR_1, [GONE])
    if not bought or gone is None:
        return ""
    return (
        f"**{share(gone / bought)} of the customers who bought in year 1 are {GONE} a year "
        f"later**: {whole(gone)} of {whole(bought)} customers did not buy once in year 2."
    )


def came_from(tables: Tables, later: str) -> list[tuple[str, float]] | None:
    """Where the customers of one group of the later day stood a year before: each group of
    the earlier day with its share. Nothing if a share is not shown or the group is empty."""
    rows = pairs(tables)
    shares = [(name, rows[name, later]["share_of_the_later_group"]) for name in EARLIER_GROUPS]
    return None if any(value is None for _, value in shares) else shares


def frequent_came_from(tables: Tables) -> str:
    shares = came_from(tables, FREQUENT)
    if shares is None:
        return ""
    read = ", ".join(f"{name} {share(value)}" for name, value in shares)
    return (
        f"**Where the {FREQUENT} customers of {day_text(LATER_DAY)} stood a year before:** {read}."
    )


def went_to(tables: Tables, earlier: str) -> list[tuple[str, float]] | None:
    """Where the customers of one group of the earlier day stand a year later: each group of
    the later day that can hold them, with its share. Nothing if a share is not shown."""
    rows = pairs(tables)
    shares = [
        (name, rows[earlier, name]["share_of_the_earlier_group"])
        for name in LATER_GROUPS
        if (earlier, name) not in CANNOT_HAPPEN
    ]
    return None if any(value is None for _, value in shares) else shares


def just_arrived(tables: Tables) -> str:
    shares = went_to(tables, NEW_OR_BACK)
    if shares is None:
        return ""
    read = ", ".join(f"{name} {share(value)}" for name, value in shares)
    return (
        f'**What became of the customers who had just arrived.** Of the customers in "'
        f'{NEW_OR_BACK}" on {day_text(EARLIER_DAY)}, a year later: {read}.'
    )


def not_in_year_1(tables: Tables) -> str:
    """How much of year 2's sales came from customers who had not bought in year 1."""
    row = by_name(tables)[GONE_OR_NO_PURCHASE_YET]
    pieces, spend = row["share_of_pieces_year_2"], row["share_of_spend_year_2"]
    if pieces is None or spend is None:
        return ""
    return (
        f"Customers who did not buy in year 1 brought {share(pieces)} of the pieces and "
        f"{share(spend)} of the spend of year 2."
    )


def not_in_year_1_in_short(tables: Tables) -> str:
    said = not_in_year_1(tables)
    return f"**{said}**" if said else ""


def what_to_expect_of_frequent_buyers() -> str:
    return (
        "A part of such a fall is to be expected of any group that is picked because its "
        "customers bought often: for some of them the year was an unusually busy one, and "
        "such a year does not repeat itself. So the fall is not by itself a finding about "
        "these customers."
    )


def frequent_before_and_after(tables: Tables) -> str:
    """In how many weeks the Frequent customers bought, before and after the earlier day."""
    before, after = weeks_of(by_name(tables)[FREQUENT])
    if before is None or after is None:
        return ""
    weeks_before, weeks_after = weeks_in_words(before, after)
    figures = f"in {weeks_after} weeks per customer, after {weeks_before} in year 1"
    if after < before:
        return (
            f"**The {FREQUENT} customers of {day_text(EARLIER_DAY)} bought in fewer weeks of "
            f"year 2 than of year 1**: {figures}. {what_to_expect_of_frequent_buyers()}"
        )
    if after > before:
        return (
            f"**The {FREQUENT} customers of {day_text(EARLIER_DAY)} bought in more weeks of "
            f"year 2 than of year 1**: {figures}."
        )
    return (
        f"**The {FREQUENT} customers of {day_text(EARLIER_DAY)} bought in as many weeks of "
        f"year 2 as of year 1**: {figures}."
    )


def no_ordinary_year(tables: Tables) -> str:
    """What is known about year 2 that can move customers between groups."""
    sentences = []
    runs = without_channel_1(tables)
    if runs:
        stretches = in_words([f"{day_text(start)} to {day_text(end)}" for start, end in runs])
        sentences.append(f"In year 2 nothing was sold through sales channel 1 from {stretches}.")
    sentences.append(pieces_of_year_2_in_words(tables))
    return " ".join(sentences)


def what_that_year_can_do(tables: Tables) -> str:
    """What follows if year 2 was a weaker year than year 1: one sentence, or nothing."""
    if not without_channel_1(tables) and change_in_pieces(tables) >= 0:
        return ""
    return (
        " So a move to a group that buys less can come from that year and need not be a "
        "habit of the customers."
    )


def one_pair_of_years(tables: Tables) -> str:
    return (
        f"**The data holds one pair of years, and the page compares two days of it.** "
        f"{no_ordinary_year(tables)}{what_that_year_can_do(tables)}"
    )


def in_short(tables: Tables) -> str:
    check = wrap(verdict_in_words(tables), first="- ", rest="  ")
    items = [
        staying_in_short(tables),
        not_buying_for_a_year(tables),
        frequent_came_from(tables),
        just_arrived(tables),
        not_in_year_1_in_short(tables),
        frequent_before_and_after(tables),
        one_pair_of_years(tables),
    ]
    return check + "\n" + bullets([item for item in items if item])


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def rules_first() -> str:
    lines = [
        wrap(
            "The two days, the groups of each day, what the page reads out and the check "
            "were written down before any move was counted: on "
            '[the decisions page](decisions.md), under "Step 2B.2", and in the code of '
            f"[this commit]({REPOSITORY}/commit/{RULES_COMMIT}). After that commit the "
            f"tables were first built on a tenth of the customers, in "
            f"[these checks]({REPOSITORY}/actions/runs/{FIRST_TRIAL}). Their log shows counts "
            f"only, and nobody looked at the tables of that trial. Then the tables were "
            f"built once from the full data, in "
            f"[this run]({REPOSITORY}/actions/runs/{FIRST_BUILD}). No day, rule, read-out or "
            "check was changed because of a result."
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


def the_two_days() -> str:
    days_before_year_1 = (FIRST_DAY_OF_YEAR_1 - FIRST_DAY_OF_DATA).days
    weeks_after_2b1 = (LATER_DAY - DAY_OF_STEP_2B1).days // 7
    return "\n\n".join(
        [
            wrap(
                f"The earlier day is {day_text(EARLIER_DAY)} and the later day is "
                f"{day_text(LATER_DAY)}. Both are Wednesdays, the first day of a week of the "
                f"project, and they lie {WEEKS_APART} weeks apart. Each is a cut-off date: "
                f"the group of a day is worked out from purchases before that day and from "
                f"nothing after. So the group of the earlier day knows nothing of the year "
                f"that follows it."
            ),
            wrap(
                f"A group looks back {LOOKS_BACK_WEEKS} weeks from its day. The "
                f"{LOOKS_BACK_WEEKS} weeks before the earlier day run from "
                f"{day_text(FIRST_DAY_OF_YEAR_1)} to {day_text(LAST_DAY_OF_YEAR_1)}: this page "
                f"calls them year 1. The {LOOKS_BACK_WEEKS} weeks before the later day run "
                f"from {day_text(EARLIER_DAY)} to {day_text(LAST_DAY_OF_YEAR_2)}, the last day "
                f"of the data: they are year 2. The two years share no week, and they are the "
                f"two years of [the findings page](findings.md)."
            ),
            wrap(
                f"No other pair of days fits. The purchases of the data start on "
                f"{day_text(FIRST_DAY_OF_DATA)}, {in_a_word(days_before_year_1)} days before "
                f"year 1, and end on {day_text(LAST_DAY_OF_YEAR_2)}. Each of the two days "
                f"needs a full year of purchases before it, and the two have to lie a year "
                f"apart. With weeks that run from Wednesday to Tuesday, that leaves exactly "
                f"this pair. The day of [the page on the customer groups](customer_groups.md), "
                f"{day_text(DAY_OF_STEP_2B1)}, lies {weeks_after_2b1} weeks before the later "
                f"day. So the groups of the later day are counted anew, and they are not the "
                f"groups of that page."
            ),
            wrap(
                '"Over a year" is read here as: from one day to the day a year later. The '
                "page compares where a customer stood on the earlier day with where they "
                "stand on the later day. It does not follow a customer from month to month."
            ),
        ]
    )


def rule_in_words(name: str) -> str:
    """The rule of a group of the later day. This page has two days, so "the day of the
    groups" of the page on the customer groups is "the day" here."""
    return RULES[name].replace("the day of the groups", "the day")


def larger_and_smaller(tables: Tables) -> str:
    """Which groups hold more customers on the later day than on the earlier one, and which
    fewer. A group whose size is not shown on one of the days is left out."""
    sizes = by_name(tables)
    larger, smaller = [], []
    for name in EARLIER_GROUPS:
        before, after = sizes[name]["customers"], later_sizes(tables, name)
        if before is None or after is None:
            continue
        if after > before:
            larger.append(name)
        elif after < before:
            smaller.append(name)
    if not larger and not smaller:
        return ""
    parts = []
    if larger:
        parts.append(f"more customers are in {in_words(larger)} than on the earlier day")
    if smaller:
        parts.append(f"fewer are in {in_words(smaller)}")
    return f"On the later day {' and '.join(parts)}."


def the_groups(tables: Tables) -> str:
    sizes = by_name(tables)
    everybody = all_customers(tables)
    lines = [
        wrap(
            "On both days the rules are those of "
            "[the page on the customer groups](customer_groups.md), with the same four "
            f'limits. "The last {LOOKS_BACK_WEEKS} weeks" are the {LOOKS_BACK_WEEKS} weeks '
            f"before the day. The first rule that fits gives the group, in this order: "
            f"{NO_PURCHASE_YET}, {GONE}, {SLIPPING_AWAY}, {NEW}, {BACK}, and then {FREQUENT}, "
            f"{REGULAR} or {OCCASIONAL} by the number of weeks with a purchase."
        ),
        table(
            ["Group", "Rule"],
            [[name, rule_in_words(name)] for name in LATER_GROUPS],
            words=2,
        ),
        wrap(
            f"The later day has these {in_a_word(len(LATER_GROUPS))} groups. On the earlier "
            f"day two pairs of them are one group each. The rules tell {NEW} from {BACK}, "
            f'and {GONE} from "{NO_PURCHASE_YET}", by whether a customer bought before the '
            f"{LOOKS_BACK_WEEKS} weeks. Before the {LOOKS_BACK_WEEKS} weeks of the earlier "
            f"day the data holds "
            f"{in_a_word((FIRST_DAY_OF_YEAR_1 - FIRST_DAY_OF_DATA).days)} days. That is too "
            f"little to say who had been a customer before, so a group that rests on those "
            f"days would carry a name that says more than the data knows. The earlier day "
            f"has {in_a_word(len(EARLIER_GROUPS))} groups:"
        ),
        bullets(
            [
                f"**{in_words(list(ON_BOTH_DAYS))}**, with the same name and the same rule "
                f"as on the later day.",
                f"**{NEW_OR_BACK}.** {RULES_OF_THE_PAIRS[NEW_OR_BACK]}",
                f"**{GONE_OR_NO_PURCHASE_YET}.** {RULES_OF_THE_PAIRS[GONE_OR_NO_PURCHASE_YET]}",
            ]
        ),
        wrap(
            "How big each group is on the two days. For the later day the two groups of a "
            "pair are added up in this table, so that a row sets like against like."
        ),
        table(
            [
                "Group",
                f"Customers on {day_text(EARLIER_DAY)}",
                "Share of all customers",
                f"Customers on {day_text(LATER_DAY)}",
                "Share of all customers",
            ],
            [
                [
                    name,
                    cell(sizes[name]["customers"], whole),
                    cell(sizes[name]["share_of_customers"], share),
                    cell(later_sizes(tables, name), whole),
                    cell(share_on_the_later_day(tables, name), share),
                ]
                for name in EARLIER_GROUPS
            ],
        ),
    ]
    if everybody is not None:
        lines.append(
            wrap(
                f"On each of the two days the groups hold the same {whole(everybody)} "
                f"customers: every customer of the customer file, each of them once."
            )
        )
    apart = []
    for name in (NEW, BACK, GONE, NO_PURCHASE_YET):
        size = size_of_the_later_group(tables, name)
        if size is not None:
            part = f" ({share(size / everybody)})" if everybody else ""
            apart.append(f"{name} {whole(size)} customers{part}")
    if apart:
        lines.append(wrap(f"On the later day the two pairs can be told apart: {', '.join(apart)}."))
    compared = larger_and_smaller(tables)
    if compared:
        lines.append(wrap(compared))
    lines.append(
        picture(
            "groups_on_the_two_days",
            f"Two panels of bars with one bar for each of the "
            f"{in_a_word(len(EARLIER_GROUPS))} groups of the earlier day, on one scale. The "
            f"left panel shows each group's share of all customers on "
            f"{day_text(EARLIER_DAY)}, the right panel the share on {day_text(LATER_DAY)}. "
            f"The table above holds every number.",
        )
    )
    lines.append(sources("customer_moves", "customer_moves_by_earlier_group"))
    return "\n\n".join(lines)


def the_largest_part(tables: Tables) -> str:
    """For each group of the earlier day, the group of the later day that holds the largest
    part of its customers.

    A count that is not shown is smaller than every count that is shown and is not nobody.
    So the largest count that is shown is the largest of all. A group is left out if its
    size is not shown, if it has no customer, or if two later groups share the first place.
    """
    rows = pairs(tables)
    sentences = []
    for earlier in BOUGHT_IN_YEAR_1:
        of_the_group = [(later, rows[earlier, later]) for later in LATER_GROUPS]
        shown = [
            (later, row["customers"], row["share_of_the_earlier_group"])
            for later, row in of_the_group
            if row["customers"] and row["share_of_the_earlier_group"] is not None
        ]
        if not shown:
            continue
        most = max(count for _, count, _ in shown)
        first = [(later, part) for later, count, part in shown if count == most]
        if len(first) != 1:
            continue
        later, part = first[0]
        sentences.append(f"of the {earlier} customers it is {later} ({share(part)})")
    if not sentences:
        return ""
    return (
        "The group of the later day that holds the largest part of the customers of an "
        "earlier group: " + ", ".join(sentences) + "."
    )


def where_they_went(tables: Tables) -> str:
    rows = pairs(tables)
    sizes = by_name(tables)
    lines = [
        wrap(
            f"Each row of this table is one group of the earlier day, and it adds up to "
            f"100%: of the customers who were in that group on {day_text(EARLIER_DAY)}, the "
            f"share who are in each group on {day_text(LATER_DAY)}."
        ),
        table(
            [f"Group on {day_text(EARLIER_DAY)}", "Customers", *LATER_GROUPS],
            [
                [
                    earlier,
                    cell(sizes[earlier]["customers"], whole),
                    *[
                        cell(
                            rows[earlier, later]["share_of_the_earlier_group"],
                            share,
                            nothing_to_count=sizes[earlier]["customers"] == 0,
                        )
                        for later in LATER_GROUPS
                    ],
                ]
                for earlier in EARLIER_GROUPS
            ],
        ),
    ]
    reading = [staying(tables), the_largest_part(tables)]
    reading = [sentence for sentence in reading if sentence]
    if reading:
        lines.append(wrap(" ".join(reading)))
    lines.append(
        wrap(
            f"Of the {len(EARLIER_GROUPS) * len(LATER_GROUPS)} cells of the table, "
            f"{len(CANNOT_HAPPEN)} cannot hold anybody. A customer who bought in year 1 has "
            f"a purchase from before the "
            f"{LOOKS_BACK_WEEKS} weeks of the later day. So a year later they are neither "
            f'{NEW} nor in "{NO_PURCHASE_YET}".'
        )
    )
    lines.append(
        picture(
            "where_the_customers_went",
            f"A grid of cells with a row for each of the {in_a_word(len(EARLIER_GROUPS))} "
            f"groups of {day_text(EARLIER_DAY)} and a column for each of the "
            f"{in_a_word(len(LATER_GROUPS))} groups of {day_text(LATER_DAY)}. Each cell holds "
            f"the share of the row's customers who are in the column's group a year later, "
            f"and the darker the cell, the larger the share. The table above holds every "
            f"number.",
        )
    )
    lines.append(sources("customer_moves"))
    return "\n\n".join(lines)


def the_check_in_words(tables: Tables) -> str:
    rows = pairs(tables)
    lines = [
        wrap(
            f"The check was set in advance, and it has two parts. The order of the groups "
            f"lasts a year if both hold for the groups of the earlier day. One: the share of "
            f"customers who are {GONE} a year later rises from group to group in this order: "
            f"{in_words(list(ORDER_OF_GONE))}. {GONE} on the later day means that the "
            f"customer did not buy once in year 2. Two: the share of customers who are "
            f"{FREQUENT} a year later falls from group to group in this order: "
            f"{in_words(list(ORDER_OF_FREQUENT))}. Each share has to be higher, or lower, "
            f"than the one before it."
        ),
        wrap(
            f"{SLIPPING_AWAY} is left out of the second order: that group is drawn by when a "
            f"customer last bought and not by how often, so nothing said in advance whether "
            f"more of its customers or more of the {OCCASIONAL} ones would buy often a year "
            f'later. "{NEW_OR_BACK}" has no place that was set in advance, and the check '
            f'does not ask about "{GONE_OR_NO_PURCHASE_YET}".'
        ),
        verdict_in_words(tables),
    ]
    gone = rows[NEW_OR_BACK, GONE]["share_of_the_earlier_group"]
    frequent = rows[NEW_OR_BACK, FREQUENT]["share_of_the_earlier_group"]
    if gone is not None and frequent is not None:
        lines.append(
            wrap(
                f'Of the customers who were in "{NEW_OR_BACK}", {share(gone)} are {GONE} a '
                f"year later and {share(frequent)} are {FREQUENT}."
            )
        )
    lines.append(
        picture(
            "gone_and_frequent_a_year_later",
            f"Two panels of bars with one bar for each of the "
            f"{in_a_word(len(BOUGHT_IN_YEAR_1))} groups of {day_text(EARLIER_DAY)} that "
            f"bought in year 1, on one scale. The left panel shows the share of each group's "
            f"customers who are {GONE} a year later, the right panel the share who are "
            f"{FREQUENT} a year later. The groups with a place in an order of the check are "
            f"dark, the others are light. The table of the part before holds every number.",
        )
    )
    lines.append(sources("customer_moves"))
    return "\n\n".join(lines)


# The groups of the later day whose rule asks whether a customer had bought before year 2.
# The rule decides which part of such a group had not bought in year 1, and not what the
# customers did. So these groups are left out where the page compares that part.
DECIDED_BY_THEIR_RULE = (NEW, BACK)


def not_in_the_year_before(tables: Tables) -> str:
    """Which part of each buying group of the later day had not bought in year 1.

    New and Back are left out, and one more sentence says so: every New customer had no
    purchase before year 2, and every Back customer had one.
    """
    rows = pairs(tables)
    figures = [
        (name, rows[GONE_OR_NO_PURCHASE_YET, name]["share_of_the_later_group"])
        for name in BOUGHT_IN_YEAR_2
        if name not in DECIDED_BY_THEIR_RULE and size_of_the_later_group(tables, name) != 0
    ]
    compared = from_highest_to_lowest(
        "The share of a group's customers who had not bought in year 1", figures, share
    )
    if not compared:
        return ""
    return (
        f"{compared} {in_words(list(DECIDED_BY_THEIR_RULE))} are left out of that "
        f"comparison, because their rules decide it."
    )


def by_their_rules(tables: Tables) -> str:
    """What the rules alone say about where three groups of the later day came from."""
    sentences = []
    names = [name for name in (NEW, NO_PURCHASE_YET) if size_of_the_later_group(tables, name)]
    if names:
        quoted = in_words([f'"{name}"' for name in names])
        sentences.append(
            f"By the rules, every customer who is in {quoted} on the later day was in "
            f'"{GONE_OR_NO_PURCHASE_YET}" a year before: they had no purchase before year 2.'
        )
    if size_of_the_later_group(tables, BACK):
        # Back asks for a purchase before the 52 weeks of the later day, which are year 2.
        # Before year 2 the data holds year 1 and the few days before it.
        days = in_a_word((FIRST_DAY_OF_YEAR_1 - FIRST_DAY_OF_DATA).days)
        part = pairs(tables)[GONE_OR_NO_PURCHASE_YET, BACK]["share_of_the_later_group"]
        how_many = "" if part is None else f" ({share(part)} of the group)"
        sentences.append(
            f"Every {BACK} customer had bought before year 2, so the {BACK} customers who "
            f"had not bought in year 1 are those who bought in the {days} days before "
            f"it{how_many}."
        )
    return " ".join(sentences)


def where_they_came_from(tables: Tables) -> str:
    rows = pairs(tables)
    lines = [
        wrap(
            f"Each row of this table is one group of the later day, and it adds up to 100%: "
            f"of the customers who are in that group on {day_text(LATER_DAY)}, the share who "
            f"were in each group on {day_text(EARLIER_DAY)}."
        ),
        table(
            [f"Group on {day_text(LATER_DAY)}", "Customers", *EARLIER_GROUPS],
            [
                [
                    later,
                    cell(size_of_the_later_group(tables, later), whole),
                    *[
                        cell(
                            rows[earlier, later]["share_of_the_later_group"],
                            share,
                            nothing_to_count=size_of_the_later_group(tables, later) == 0,
                        )
                        for earlier in EARLIER_GROUPS
                    ],
                ]
                for later in LATER_GROUPS
            ],
        ),
    ]
    reading = [
        frequent_came_from(tables).replace("**", ""),
        not_in_the_year_before(tables),
        by_their_rules(tables),
    ]
    reading = [sentence for sentence in reading if sentence]
    if reading:
        lines.append(wrap(" ".join(reading)))
    lines.append(
        picture(
            "where_the_customers_came_from",
            f"A grid of cells with a row for each of the {in_a_word(len(EARLIER_GROUPS))} "
            f"groups of {day_text(EARLIER_DAY)} and a column for each of the "
            f"{in_a_word(len(LATER_GROUPS))} groups of {day_text(LATER_DAY)}. Each cell holds "
            f"the share of the column's customers who were in the row's group a year before, "
            f"so each column adds up to 100%. The darker the cell, the larger the share. The "
            f"table above holds every number, with rows and columns changed round.",
        )
    )
    lines.append(sources("customer_moves"))
    return "\n\n".join(lines)


def fewer_and_more_weeks(tables: Tables) -> str:
    """Which groups bought in fewer weeks of year 2 than of year 1, and which in more."""
    sizes = by_name(tables)
    fewer, more, known = [], [], 0
    for name in BOUGHT_IN_YEAR_1:
        before, after = weeks_of(sizes[name])
        if before is None or after is None:
            continue
        known += 1
        if after < before:
            fewer.append(name)
        elif after > before:
            more.append(name)
    if not fewer and not more:
        return ""
    if len(fewer) == known == len(BOUGHT_IN_YEAR_1):
        return (
            "The customers of every group that bought in year 1 bought in fewer weeks of "
            "year 2 than of year 1."
        )
    parts = []
    if fewer:
        parts.append(
            f"the customers of {in_words(fewer)} bought in fewer weeks of year 2 than of year 1"
        )
    if more:
        parts.append(f"the customers of {in_words(more)} bought in more")
    text = " and ".join(parts) + "."
    return text[0].upper() + text[1:]


def the_year_between(tables: Tables) -> str:
    rows = earlier_groups(tables)
    sizes = by_name(tables)
    lines = [
        wrap(
            f"Year 2, from {day_text(EARLIER_DAY)} to {day_text(LAST_DAY_OF_YEAR_2)}, lies "
            f"between the two days. No group of the earlier day was drawn from it. So it "
            f"shows what the customers of each group did next."
        ),
        table(
            [
                f"Group on {day_text(EARLIER_DAY)}",
                "Customers",
                "Bought in year 2",
                "Share of the group",
                "Weeks with a purchase per customer, year 1",
                "Weeks with a purchase per customer, year 2",
            ],
            [
                [
                    str(row["earlier_group"]),
                    cell(row["customers"], whole),
                    cell(row["customers_who_bought_in_year_2"], whole),
                    cell(
                        row["share_who_bought_in_year_2"],
                        share,
                        nothing_to_count=row["customers"] == 0,
                    ),
                    cell(weeks_of(row)[0], decimal, nothing_to_count=row["customers"] == 0),
                    cell(weeks_of(row)[1], decimal, nothing_to_count=row["customers"] == 0),
                ]
                for row in rows
            ],
        ),
    ]
    reading = [
        from_highest_to_lowest(
            "Among the groups that bought in year 1, the share of customers who bought at "
            "least once in year 2",
            [
                (name, sizes[name]["share_who_bought_in_year_2"])
                for name in BOUGHT_IN_YEAR_1
                if sizes[name]["customers"] != 0
            ],
            share,
        ),
        fewer_and_more_weeks(tables),
    ]
    reading = [sentence for sentence in reading if sentence]
    if reading:
        lines.append(wrap(" ".join(reading)))
    lines.append(
        wrap(
            "Read the weeks with care. A group that is picked because its customers bought "
            "often in one year will on average buy less often in the next, even if no "
            "customer changes: for some of them the year was an unusually busy one, and such "
            "a year does not repeat itself. So a fall in the weeks of the "
            f"{FREQUENT} customers is not by itself a finding about them. And the customers "
            f'of "{NEW_OR_BACK}" bought only in the last {NEW_WITHIN_WEEKS} weeks of year 1, '
            f"by their rule, and had all {LOOKS_BACK_WEEKS} weeks of year 2 to buy in: their "
            f"two figures do not measure the same length of time."
        )
    )
    lines.append(
        picture(
            "weeks_before_and_after",
            f"Two panels of bars with one bar for each of the "
            f"{in_a_word(len(EARLIER_GROUPS))} groups of {day_text(EARLIER_DAY)}, on one "
            f"scale. The left panel shows in how many weeks of year 1 a customer of the "
            f"group bought, the right panel in how many weeks of year 2. The table above "
            f"holds every number.",
        )
    )
    lines.append(
        wrap(
            "What each group was worth in the two years. Sales are given as shares, because "
            "the prices in the data are scaled numbers and no currency."
        )
    )
    lines.append(
        table(
            [
                f"Group on {day_text(EARLIER_DAY)}",
                "Share of the pieces of year 1",
                "Share of the pieces of year 2",
                "Share of the spend of year 1",
                "Share of the spend of year 2",
            ],
            [
                [
                    str(row["earlier_group"]),
                    cell(row["share_of_pieces_year_1"], share),
                    cell(row["share_of_pieces_year_2"], share),
                    cell(row["share_of_spend_year_1"], share),
                    cell(row["share_of_spend_year_2"], share),
                ]
                for row in rows
            ],
        )
    )
    worth = []
    frequent = sizes[FREQUENT]
    if None not in (frequent["share_of_spend_year_1"], frequent["share_of_spend_year_2"]):
        worth.append(
            f"The {FREQUENT} customers of the earlier day stood for "
            f"{share(frequent['share_of_spend_year_1'])} of all that was spent in year 1 and "
            f"for {share(frequent['share_of_spend_year_2'])} of all that was spent in year 2."
        )
    worth.append(not_in_year_1(tables))
    worth.append(
        f'"{GONE_OR_NO_PURCHASE_YET}" bought nothing in year 1: that is its rule, so its '
        f"shares of year 1 are zero."
    )
    worth.append(pieces_of_year_2_in_words(tables))
    lines.append(wrap(" ".join(sentence for sentence in worth if sentence)))
    lines.append(
        picture(
            "spend_before_and_after",
            f"Two panels of bars with one bar for each of the "
            f"{in_a_word(len(EARLIER_GROUPS))} groups of {day_text(EARLIER_DAY)}, on one "
            f"scale. The left panel shows each group's share of all that was spent in year "
            f"1, the right panel its share of all that was spent in year 2. The table above "
            f"holds every number.",
        )
    )
    lines.append(sources("customer_moves_by_earlier_group"))
    return "\n\n".join(lines)


def count_and_share(count: int | None, size: int | None) -> str:
    """A count of customers with its share of a group, or "not shown"."""
    if count is None:
        return f"A number of customers that is {NOT_SHOWN}"
    part = "" if not size else f" ({share(count / size)})"
    return f"{whole(count)} customers{part}"


def how_to_read_the_last_group(tables: Tables) -> str:
    row = by_name(tables)[GONE_OR_NO_PURCHASE_YET]
    size = row["customers"]
    days = in_a_word((FIRST_DAY_OF_YEAR_1 - FIRST_DAY_OF_DATA).days)
    opening = (
        "On the earlier day this group holds every customer of the customer file who did "
        "not buy in year 1"
    )
    if size is not None and row["share_of_customers"] is not None:
        opening += f": {whole(size)} customers, {share(row['share_of_customers'])} of the file"
    opening += (
        ". The file is one list for the whole time of the data, and it lists nobody who "
        "never became a customer. So the group is made up of three kinds of customers, and "
        "their group on the later day tells them apart:"
    )
    bought = moved(tables, [GONE_OR_NO_PURCHASE_YET], BOUGHT_IN_YEAR_2)
    only_before = moved(tables, [GONE_OR_NO_PURCHASE_YET], [GONE])
    never = moved(tables, [GONE_OR_NO_PURCHASE_YET], [NO_PURCHASE_YET])
    return "\n\n".join(
        [
            wrap(opening),
            bullets(
                [
                    f"{count_and_share(bought, size)} are in a group that bought in year 2. "
                    f"Their first purchase of these two years was in year 2.",
                    f"{count_and_share(only_before, size)} are {GONE} a year later. They "
                    f"bought only in the {days} days before year 1, from "
                    f"{day_text(FIRST_DAY_OF_DATA)} to "
                    f"{day_text(FIRST_DAY_OF_YEAR_1 - timedelta(days=1))}.",
                    f'{count_and_share(never, size)} are in "{NO_PURCHASE_YET}" a year '
                    f"later. They are in the file without any purchase in the data.",
                ]
            ),
            wrap(
                "So the shares of this group say how the customer file is made up. They are "
                "no finding about what people do who have not bought yet: the file knows "
                "only those of them who went on to buy. This page reads the group from the "
                "other side instead: which part of each group of the later day had not "
                "bought in the year before, and how much of the sales of year 2 came from "
                "such customers."
            ),
        ]
    )


def the_limit_of_slipping_away(tables: Tables) -> str:
    """What the weeks without sales through channel 1 mean for one group of the later day."""
    limit = LATER_DAY - timedelta(weeks=RECENT_WEEKS)
    if not any(start == limit for start, _ in without_channel_1(tables)):
        return ""
    return (
        f" The limit of {SLIPPING_AWAY} on the later day falls on the first day of such "
        f"weeks: a customer is {SLIPPING_AWAY} there if they bought in year 2 and not since "
        f"{day_text(limit)}."
    )


def cannot_say(tables: Tables) -> str:
    days = in_a_word((FIRST_DAY_OF_YEAR_1 - FIRST_DAY_OF_DATA).days)
    # The page speaks of a sales channel only if year 2 has weeks without sales through it.
    which_channel = (
        [
            "**Which sales channel is which.** The data numbers the two sales channels and "
            "does not name them."
        ]
        if without_channel_1(tables)
        else []
    )
    return bullets(
        [
            "**What a customer did between the two days.** Only two days are compared. A "
            f"customer who is {REGULAR} on both days may have stayed away for months in "
            "between.",
            "**Whether another pair of years would look the same.** The data holds one "
            f"pair, and it cannot be told what a usual year looks like. "
            f"{no_ordinary_year(tables)}{what_that_year_can_do(tables)}"
            f"{the_limit_of_slipping_away(tables)}",
            "**How much of a fall is chance.** A group that is picked because its customers "
            "bought often will on average buy less often in the year after, even if no "
            "customer changes. The page sets the weeks before next to the weeks after, and "
            "it does not say how much of the difference is that.",
            f'**Whether a customer of "{NEW_OR_BACK}" was new.** On the earlier day the data '
            f"holds {days} days from before the {LOOKS_BACK_WEEKS} weeks, so new customers "
            f"and returning ones cannot be told apart there.",
            "**What somebody who has not bought yet will do.** The customer file lists "
            f'nobody who never became a customer. So the shares of "{GONE_OR_NO_PURCHASE_YET}" '
            f"say how the file is made up.",
            "**Why a customer moved.** The data holds purchases and nothing else. A "
            "customer who went to buy somewhere else looks the same as one who stopped "
            "buying clothes.",
            "**What to do about a move.** That the customers of a group slip away says "
            "nothing about what a message or an offer would change. Who buys because of an "
            "offer is the question of stage 3.",
            "**Which differences are more than chance.** The page gives no margin of "
            "error. The share of a small group moves more by chance than the share of a "
            "large one.",
            *which_channel,
        ]
    )


def can_change() -> str:
    return bullets(
        [
            f"**The two days.** {day_text(EARLIER_DAY)} and {day_text(LATER_DAY)}. The day "
            f"of the page on the customer groups, {day_text(DAY_OF_STEP_2B1)}, could be the "
            f"later day, at the price of an earlier day with fewer weeks of purchases behind "
            f"it.",
            '**What "over a year" means.** The page compares two days a year apart. It '
            "could follow the customers from quarter to quarter instead.",
            f"**Whether the two pairs are one group each on the earlier day.** {NEW} and "
            f'{BACK}, and {GONE} and "{NO_PURCHASE_YET}".',
            "**What the page reads out.** Four read-outs: the size of each group on the two "
            "days, where the customers of each group went, where they came from, and what "
            "each group did in the year between.",
            f"**The four limits and the names of the groups.** They are those of the page "
            f"on the customer groups and change with them: {FREQUENT} from "
            f"{FREQUENT_FROM_WEEKS} weeks with a purchase among the last {LOOKS_BACK_WEEKS}, "
            f"{REGULAR} from {REGULAR_FROM_WEEKS}, {SLIPPING_AWAY} after {RECENT_WEEKS} weeks "
            f"without a purchase, and {NEW} or {BACK} within {NEW_WITHIN_WEEKS} weeks.",
            "Each change is a new build with new figures. It is written down on "
            "[the decisions page](decisions.md) before its result is looked at.",
        ]
    )


def comes_next() -> str:
    return wrap(
        "Step 2B.3 is taken up only if the owner of the project asks for it: groups found by "
        "a model, set against the groups of these two pages. Without it, stage 2B ends here. "
        "Stage 3, the question of who really needs a discount, waits behind stage 2B."
    )


def how_made(run: str) -> str:
    folder = CUSTOMER_MOVES.folder.as_posix()
    return bullets(
        [
            "dbt sorts the customers. `dim_customer_moves` in the dataset `marts` has one "
            "row for each customer of the customer file: the group on the earlier day, the "
            "group on the later day, and what the customer bought in each of the two years. "
            "The SQL, with every rule, is in "
            "[dim_customer_moves.sql](../dbt/models/marts/dim_customer_moves.sql). That "
            "table is about single customers, so nothing public reads it.",
            "dbt then builds two small result tables in the dataset `reporting`, which hold "
            "totals only: the customers of every pair of an earlier and a later group, and "
            "what each group of the earlier day did in the year between. The SQL is in "
            "[dbt/models/reporting](../dbt/models/reporting), in the files whose names start "
            "with `customer_moves`.",
            "Four checks run at every build. One works both groups of every customer out a "
            "second time, straight from the purchases and in days where the table counts in "
            "weeks. One makes sure that every customer is in the table exactly once. One "
            "counts every figure of the groups a second time and sets the pieces against "
            "the weekly sales of step 1.2. One sets the moves against question 6 of "
            "[the findings page](findings.md), which counted the customers who were kept, "
            "lost and new from year 1 to year 2 in another way.",
            "Tests on made-up customers, who buy on days that sit on each side of every "
            "limit of each of the two days, make sure that the rules do what the words say, "
            "and that no group of the earlier day changes when every purchase from that day "
            "on is removed "
            "([tests/test_customer_moves.py](../tests/test_customer_moves.py)).",
            f'The job "Build the tables" runs all of this on the full data. The job "Print '
            f'the answers" then prints the result tables: [this run]({REPOSITORY}/actions/'
            f"runs/{run}). Only totals are printed, and no count of 1 to "
            f"{SMALLEST_GROUP - 1} customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            f"fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.moves_page` draws the charts and writes this "
            "page from the saved tables. A test writes the page once more and compares, so "
            "the page and the tables cannot drift apart.",
        ]
    )


# ----------------------------------------------------------------------------------------
# What has to be true of the tables before the page is written
# ----------------------------------------------------------------------------------------


def check_the_days(tables: Tables) -> None:
    """Stop unless the calendar of the weekly sales is the one the page speaks of."""
    holds(
        EARLIER_DAY.weekday() == 2 and LATER_DAY.weekday() == 2,
        "The two days are Wednesdays.",
    )
    weeks = tables["kpi_weekly"]
    holds(
        weeks[-1]["last_day"] == LAST_DAY_OF_YEAR_2,
        "The purchases of the data end on the day before the later day.",
    )
    holds(
        weeks[0]["week_start"] <= FIRST_DAY_OF_DATA <= weeks[0]["last_day"]
        and weeks[0]["last_day"] < FIRST_DAY_OF_YEAR_1,
        "The purchases of the data start in the week before year 1.",
    )
    years = {week["week_start"]: week["data_year"] for week in weeks}
    holds(
        years.get(FIRST_DAY_OF_YEAR_1) == 1
        and years.get(EARLIER_DAY - timedelta(weeks=1)) == 1
        and years.get(EARLIER_DAY) == 2
        and years.get(LATER_DAY - timedelta(weeks=1)) == 2,
        "The 52 weeks before each of the two days are year 1 and year 2 of the weekly sales.",
    )
    holds(
        FIRST_DAY_OF_YEAR_1 - FIRST_DAY_OF_DATA < timedelta(weeks=1),
        "The data holds less than a week of purchases from before year 1.",
    )


def check_the_moves(tables: Tables) -> None:
    """Stop unless the table of moves is what the sentences of the page take it to be."""
    rows = pairs(tables)
    holds(
        len(tables["customer_moves"]) == len(EARLIER_GROUPS) * len(LATER_GROUPS)
        and all((earlier, later) in rows for earlier in EARLIER_GROUPS for later in LATER_GROUPS),
        "The table of moves has a row for every pair of an earlier and a later group.",
    )
    for (earlier, later), row in rows.items():
        holds(
            row["earlier_group_order"] == EARLIER_GROUP_ORDER[earlier]
            and row["later_group_order"] == LATER_GROUPS.index(later) + 1,
            f"A group has the number of its name: {earlier}, {later}.",
        )
    holds(
        [row["earlier_group"] for row in earlier_groups(tables)] == list(EARLIER_GROUPS),
        "The table of the groups has one row for each group of the earlier day, in order.",
    )
    sizes = by_name(tables)
    for earlier in EARLIER_GROUPS:
        of_the_group = [rows[earlier, later] for later in LATER_GROUPS]
        size = sizes[earlier]["customers"]
        holds(
            all(row["customers_of_the_earlier_group"] == size for row in of_the_group),
            f"A group of the earlier day has the same size in both tables: {earlier}.",
        )
        counts = [row["customers"] for row in of_the_group]
        if size is not None and None not in counts:
            holds(sum(counts) == size, f"The later groups add up to the earlier group: {earlier}.")
        for row in of_the_group:
            part = row["share_of_the_earlier_group"]
            if row["customers"] is None or size is None:
                holds(part is None, f"A share that rests on a hidden count is hidden: {earlier}.")
            elif size == 0:
                holds(part is None, f"A group without a customer has no shares: {earlier}.")
            else:
                holds(
                    part is not None and close(part, row["customers"] / size),
                    f"A share of an earlier group is its count: {earlier}.",
                )
    for later in LATER_GROUPS:
        of_the_group = [rows[earlier, later] for earlier in EARLIER_GROUPS]
        size = size_of_the_later_group(tables, later)
        holds(
            all(row["customers_of_the_later_group"] == size for row in of_the_group),
            f"A group of the later day has the same size in every row: {later}.",
        )
        counts = [row["customers"] for row in of_the_group]
        if size is not None and None not in counts:
            holds(sum(counts) == size, f"The earlier groups add up to the later group: {later}.")
        for row in of_the_group:
            part = row["share_of_the_later_group"]
            if row["customers"] is None or size is None:
                holds(part is None, f"A share that rests on a hidden count is hidden: {later}.")
            elif size == 0:
                holds(part is None, f"A group without a customer has no shares: {later}.")
            else:
                holds(
                    part is not None and close(part, row["customers"] / size),
                    f"A share of a later group is its count: {later}.",
                )
    for earlier, later in CANNOT_HAPPEN:
        holds(
            rows[earlier, later]["customers"] == 0,
            f"Nobody who bought in year 1 is {later} a year later: {earlier}.",
        )


def check_the_groups(tables: Tables) -> None:
    """Stop unless the table of the earlier groups is what the page takes it to be."""
    rows = earlier_groups(tables)
    holds(
        [row["earlier_group"] for row in rows] == list(EARLIER_GROUPS)
        and [row["earlier_group_order"] for row in rows]
        == [EARLIER_GROUP_ORDER[name] for name in EARLIER_GROUPS],
        "The table of the earlier groups has the six groups of the rules, each of them once.",
    )
    everybody = all_customers(tables)
    for row in rows:
        name = row["earlier_group"]
        customers = row["customers"]
        if customers is None:
            holds(
                all(row[column] is None for column in row if column not in KEYS_OF_A_GROUP),
                f"A group whose size is not shown shows no other figure: {name}.",
            )
            continue
        if everybody:
            holds(
                close(row["share_of_customers"], customers / everybody),
                f"The share of all customers is the count of the group: {name}.",
            )
        bought = row["customers_who_bought_in_year_2"]
        if bought is None:
            holds(
                all(row[column] is None for column in OF_YEAR_2),
                f"A group whose buyers of year 2 are not shown shows no figure of year 2: {name}.",
            )
        else:
            holds(bought <= customers, f"No more customers bought than the group has: {name}.")
            if customers:
                holds(
                    close(row["share_who_bought_in_year_2"], bought / customers),
                    f"The share who bought in year 2 is its count: {name}.",
                )
            # Whoever bought in year 2 is in a group that buys on the later day.
            in_buying_groups = moved(tables, [name], BOUGHT_IN_YEAR_2)
            if in_buying_groups is not None:
                holds(
                    in_buying_groups == bought,
                    f"The customers who bought in year 2 are those of the buying groups: {name}.",
                )
        if name == GONE_OR_NO_PURCHASE_YET:
            holds(
                row["pieces_year_1"] == 0 and row["customer_weeks_with_purchase_year_1"] == 0,
                f"The group that cannot have bought in year 1 did not: {name}.",
            )
        else:
            holds(
                row["customer_weeks_with_purchase_year_1"] >= customers,
                f"Every customer of a group that bought in year 1 did so in a week: {name}.",
            )
    for column in SHARES_OF_A_YEAR:
        shares = [row[column] for row in rows]
        if None not in shares and sum(shares) > 0:
            holds(
                close(sum(shares), 1.0),
                f"The shares of the groups add up to the whole: {column}.",
            )


def check_against_step_1_2(tables: Tables) -> None:
    """Stop unless the moves tell the story of question 6 of step 1.2, and of its sales."""
    across = {row["group_order"]: row["customers"] for row in tables["customers_across_years"]}
    for what, place, earlier, later in (
        ("kept", KEPT, BOUGHT_IN_YEAR_1, BOUGHT_IN_YEAR_2),
        ("lost", LOST, BOUGHT_IN_YEAR_1, (GONE,)),
        ("new", NEW_IN_YEAR_2, (GONE_OR_NO_PURCHASE_YET,), BOUGHT_IN_YEAR_2),
    ):
        counted = moved(tables, earlier, later)
        if counted is not None:
            holds(
                counted == across.get(place, 0),
                f"The customers who were {what} from year 1 to year 2 are those of question 6.",
            )
    whole_year = one(tables["sales_year_on_year"], "period_name", WHOLE_YEAR)
    for year in (1, 2):
        pieces = added_up([row[f"pieces_year_{year}"] for row in earlier_groups(tables)])
        if pieces is not None:
            holds(
                pieces == whole_year[f"pieces_year_{year}"],
                f"The pieces of the groups are the pieces of the yearly sales: year {year}.",
            )


def check_the_tables(tables: Tables) -> None:
    """Stop unless the tables are what the sentences of the page take them to be."""
    check_the_days(tables)
    check_the_moves(tables)
    check_the_groups(tables)
    check_against_step_1_2(tables)


# The columns of the table of the earlier groups that say which group a row is about.
KEYS_OF_A_GROUP = ("earlier_group_order", "earlier_group")
# Its columns that hold a group's share of a whole year. Over the groups they add up to one.
SHARES_OF_A_YEAR = (
    "share_of_pieces_year_1",
    "share_of_pieces_year_2",
    "share_of_spend_year_1",
    "share_of_spend_year_2",
)
# Its columns about year 2, which are left empty when 1 to 9 customers of a group bought in
# that year.
OF_YEAR_2 = (
    "customers_who_bought_in_year_2",
    "share_who_bought_in_year_2",
    "customer_weeks_with_purchase_year_2",
    "pieces_year_2",
    "share_of_pieces_year_2",
    "spend_year_2",
    "share_of_spend_year_2",
)


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds both sets of saved result tables."""
    check_the_tables(tables)
    blocks = [
        "# How customers move between the groups over a year",
        "<!-- This page is written by src/retail/reports/moves_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            "[The page on the customer groups](customer_groups.md) sorted every customer of "
            "the customer file into a group on one day. A group is a picture of one morning. "
            "This page is step 2B.2, the second step of stage 2B, and it asks how long the "
            "picture lasts. It sorts every customer twice, by the same rules, on two days "
            f"that lie a year apart: {day_text(EARLIER_DAY)} and {day_text(LATER_DAY)}. Then "
            "it counts how many customers went from each group to each group."
        ),
        wrap(
            "A marketing team that plans with groups needs to know this. If last year's "
            f"{FREQUENT} customers are mostly still {FREQUENT}, a group is something to "
            "build a plan on. If they are scattered over all groups, a group is a picture of "
            "one day and no more."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## The two days",
        the_two_days(),
        "## The groups on each of the two days",
        the_groups(tables),
        "## Where the customers of each group went",
        where_they_went(tables),
        "## The check: does the order of the groups last a year?",
        the_check_in_words(tables),
        "## Where the customers of each group came from",
        where_they_came_from(tables),
        "## What each group did in the year between",
        the_year_between(tables),
        f'## How to read the group "{GONE_OR_NO_PURCHASE_YET}"',
        how_to_read_the_last_group(tables),
        "## What this page cannot say",
        cannot_say(tables),
        "## What the owner of the project can change",
        can_change(),
        "## What comes next",
        comes_next(),
        "## How this page is made",
        how_made(run),
    ]
    return "\n\n".join(blocks) + "\n"


def saved_tables() -> tuple[Tables, str]:
    """Both sets of saved result tables together, and the run they come from."""
    customer_moves, run = saved_answers(CUSTOMER_MOVES)
    business, business_run = saved_answers(BUSINESS_QUESTIONS)
    if run != business_run:
        raise AnswersError("The two sets of saved tables do not come from the same run.")
    return {**business, **customer_moves}, run


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = moves_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {moves_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
