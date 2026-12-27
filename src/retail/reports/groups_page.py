"""Write the page of step 2B.1: the customer groups and a profile of each.

    uv run python -m retail.reports.groups_page

draws the charts (groups_charts.py) and writes docs/customer_groups.md. Both are made from the
saved result tables in reports/customer_groups, reports/replay and
reports/business_questions (collect_answers.py), and from nothing else.

The rules are not made here. Which groups there are, the rule of each, the four limits, what
the profile shows and the check on the groups were written down in docs/decisions.md and in
customer_groups.py before any group was counted. This file reads the result off the tables
by those rules and puts it into plain words. The check is worked out in one place, the
function "the_check" of customer_groups.py.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "highest" or "more than". Each such claim is either tested
against the tables before the sentence is written (the function "holds" of findings.py), or
the sentence is chosen by what the tables say. This file was written before the tables had
been printed, so it has a sentence for either outcome of the check: the page can say that
the groups tell the customers apart and it can say that they do not, and the tables decide
which.

Figures that the tables leave empty. No page of the project shows a count of 1 to 9
customers, so the tables leave such a count empty, together with the figures that rest on
it. The page then writes "not shown" in a table and leaves out a sentence that would need
the figure. A cell of a table is left blank where there is nothing to count: a group that
bought nothing has no average price.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Sequence
from datetime import date, timedelta
from pathlib import Path

from retail.reports import charts, groups_charts
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    CUSTOMER_GROUPS,
    REPLAY,
    SMALLEST_GROUP,
    TABLE_SETS,
    AnswersError,
)
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.customer_groups import (
    BACK,
    FREQUENT,
    FREQUENT_FROM_WEEKS,
    GONE,
    GROUPS,
    LOOKS_BACK_WEEKS,
    NEW,
    NEW_WITHIN_WEEKS,
    NO_PURCHASE_YET,
    OCCASIONAL,
    ORDER_OF_THE_CHECK,
    RECENT_WEEKS,
    REGULAR,
    REGULAR_FROM_WEEKS,
    RULES,
    SLIPPING_AWAY,
    THE_GROUPS_DO_NOT_TELL_APART,
    THE_GROUPS_TELL_APART,
    the_check,
)
from retail.reports.findings import (
    REPOSITORY,
    FindingsError,
    bullets,
    decimal,
    holds,
    index,
    one,
    share,
    whole,
    wrap,
)
from retail.reports.findings import table as table_of_figures
from retail.reports.groups_charts import (
    DAY,
    GROUPS_WITH_A_SCORE,
    NOT_SHOWN,
    WEEKS_AFTERWARDS,
    age_groups,
    by_age_group,
    by_index_group,
    first_day_before,
    groups,
    groups_and_the_model,
    index_groups,
    last_day_afterwards,
)
from retail.reports.markdown_page import in_a_word
from retail.reports.model_charts import MOST_OFTEN, NAME_OF_RULE
from retail.reports.replay_charts import rule_to_beat
from retail.reports.replay_page import how_far_off

PAGE = Path("docs/customer_groups.md")
# The commit that holds the rules of this step and the code that carries them out. It was
# pushed before the tables of the step were built from real data.
RULES_COMMIT = "306b776ce479a5ee0391a65eec3de2ecb15bd411"
# The run of GitHub's checks in which the tables were first built from real data: on the
# sample, a tenth of the customers. Its log shows counts only, the check of the result
# tables prints no number, and nobody looked at the tables of the sample.
FIRST_TRIAL = "52031254641"
# The run of "Build the tables" in which the tables were built from the full data.
FIRST_BUILD = "52032611694"
# The commits between the rules and that run, each with what it changed. None changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The commit that holds the code of this page, with a sentence for either outcome of the
# check. It was pushed after the tables had been built from the full data and before the job
# that prints them was started, so before any result was known.
PAGE_CODE_COMMIT = "2794315ef7fbce25bb8b3c1fc77851eb660a6485"
# The heading on the decisions page under which everything is listed that was changed on
# this page after the result was known. A test makes sure that the heading is there.
WHAT_HAPPENED = "What happened when the groups were counted"

# The first day with a purchase in the data. dbt/dbt_project.yml holds the same day, and a
# test makes sure that the two agree.
FIRST_DAY_OF_DATA = date(2018, 9, 20)
# The age groups that the page adds up to "under 30" and to "50 and older", by their place
# in the order of the age groups. The last place is "Age not known".
UNDER_30 = (1, 2, 3)
FROM_50 = (6, 7, 8)
# The names that the age groups at those places have to carry. The page stops if they do not.
NAMES_UNDER_30 = ("16 to 19", "20 to 24", "25 to 29")
NAMES_FROM_50 = ("50 to 59", "60 to 69", "70 and older")
# How close two figures of the tables have to be to count as the same: the tables hold
# shares as decimal numbers, and the last digits of a division can differ.
CLOSE = 1e-9
# What a sentence about the highest or the lowest group adds when the figure of some group
# is not shown.
AMONG_THE_SHOWN = ", among the groups whose figure is shown"
# What the page says under a table in which a figure is "not shown".
WHY_NOT_SHOWN = (
    f'A figure that is "{NOT_SHOWN}" rests on a count of 1 to {SMALLEST_GROUP - 1} customers. '
    "No page of this project shows a count that small, and a figure that is worked out from "
    "it is left out with it."
)

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{groups_charts.FOLDER.as_posix()}/{name}.png)"


def sources(*names: str) -> str:
    """The line under a part of the page: where its numbers and its SQL are."""
    folders = {
        result_table.name: table_set.folder.as_posix()
        for table_set in TABLE_SETS
        for result_table in table_set.tables
    }
    files = [f"[{name}.csv](../{folders[name]}/{name}.csv)" for name in names]
    queries = [f"[{name}.sql](../dbt/models/reporting/{name}.sql)" for name in names]
    return wrap(f"The numbers: {in_words(files)}. The SQL: {in_words(queries)}.")


def by_name(rows: Rows) -> dict[str, Row]:
    """Rows with one row per customer group, by the name of the group."""
    return {str(row["customer_group"]): row for row in rows}


def table(header: Sequence[str], rows: Sequence[Sequence[str]], words: int = 1) -> str:
    """A table of the page. If a cell says "not shown", a line under it says what that means."""
    text = table_of_figures(header, rows, words)
    return f"{text}\n\n{wrap(WHY_NOT_SHOWN)}" if f"| {NOT_SHOWN} |" in text else text


def is_more(count: int | None, other: int | None) -> bool:
    """Whether one count of customers is larger than another, as far as the tables say.

    A count that is not shown stands for fewer than ten customers. So a count of ten or
    more is larger than it. Of a count that is not shown, nobody can say that it is larger
    than another one.
    """
    if count is None:
        return False
    return count > (SMALLEST_GROUP - 1 if other is None else other)


def cell(value: object, as_text: Callable, nothing_to_count: bool = False) -> str:
    """A figure in a table of the page.

    "not shown" where the tables leave it empty because it rests on a count of 1 to 9
    customers. Blank where there is nothing to count, such as the average price of a group
    that bought nothing.
    """
    if value is None:
        return "" if nothing_to_count else NOT_SHOWN
    return as_text(value)


def divided(top: object, bottom: object) -> float | None:
    """One figure divided by another, or nothing if one is not shown or there is none."""
    if top is None or bottom is None or bottom == 0:
        return None
    return top / bottom


def close(one_figure: float, other: float) -> bool:
    return abs(one_figure - other) <= CLOSE * max(1.0, abs(one_figure), abs(other))


def all_customers(tables: Tables) -> int | None:
    """How many customers the eight groups hold together, if every count is shown."""
    counts = [row["customers"] for row in groups(tables)]
    return None if None in counts else sum(counts)


def highest_and_lowest(
    figures: Sequence[tuple[str, float | None]],
) -> tuple[tuple[str, float], tuple[str, float]] | None:
    """The group with the highest figure and the group with the lowest, each with its figure.

    Nothing if fewer than two figures are shown, or if the highest and the lowest are the
    same number. Of two groups with the same figure, the one that comes first on the page
    is named.
    """
    known = [(name, figure) for name, figure in figures if figure is not None]
    if len(known) < 2:
        return None
    highest = max(known, key=lambda pair: pair[1])
    lowest = min(known, key=lambda pair: pair[1])
    return None if highest[1] == lowest[1] else (highest, lowest)


def among_the_shown(figures: Sequence[tuple[str, float | None]]) -> str:
    """The words that a sentence about the highest or the lowest group needs, or none.

    A figure that rests on a count of 1 to 9 customers is not shown. It can be lower or
    higher than every figure that is shown, so the sentence says which groups it speaks of.
    """
    return AMONG_THE_SHOWN if any(figure is None for _, figure in figures) else ""


def from_highest_to_lowest(
    what: str, figures: Sequence[tuple[str, float | None]], as_text: Callable
) -> str:
    """A sentence that names the group with the highest figure and the one with the lowest.

    "figures" holds every group that has something to count, and nothing as the figure of
    a group whose figure the tables do not show. With such a group the sentence says that
    it speaks of the groups that are shown. No sentence if the tables do not show two
    figures that read differently on the page.
    """
    found = highest_and_lowest(figures)
    if found is None:
        return ""
    (high_name, high), (low_name, low) = found
    if as_text(high) == as_text(low):
        return ""
    return (
        f'{what} is highest in the group "{high_name}" ({as_text(high)}) and lowest in the '
        f'group "{low_name}" ({as_text(low)}){among_the_shown(figures)}.'
    )


def digits_that_tell_apart(shares: Sequence[float]) -> int:
    """How many digits after the point it takes to write neighbours that differ differently.

    Two shares that are not the same number should not read as the same on the page. One
    digit is the rule, and more are used only if two neighbours would look alike.
    """
    for digits in range(1, 7):
        written = [share(value, digits) for value in shares]
        if all(
            first != second or before == after
            for first, second, before, after in zip(
                written, written[1:], shares, shares[1:], strict=False
            )
        ):
            return digits
    return 6


def whole_months_between(first: date, last: date) -> int:
    """The whole months from one day to a later one: 20 Sep 2018 to 1 Apr 2020 is 18."""
    months = 12 * (last.year - first.year) + last.month - first.month
    return months - 1 if last.day < first.day else months


def without_channel_1(tables: Tables) -> list[tuple[date, date]]:
    """The runs of weeks in the 52 weeks before the day with no sales through channel 1."""
    return [
        (start, end)
        for start, end in charts.weeks_without_channel_1(charts.full_weeks(tables))
        if first_day_before() <= start and end < DAY
    ]


def the_week(tables: Tables) -> Row:
    """The week of the replay that starts on the day of the groups."""
    return one(tables["replay_weekly"], "week_start", DAY)


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def verdict_in_words(tables: Tables) -> str:
    """The check as one paragraph: what was asked for and what came out."""
    check = the_check(tables)
    rows = by_name(groups(tables))
    asked = (
        f"The share of customers who bought in the {WEEKS_AFTERWARDS} weeks from the day of "
        f"the groups"
    )
    known = [(name, value) for name, value in check.shares if value is not None]
    digits = digits_that_tell_apart([value for _, value in known])
    read = ", ".join(f"{name} {share(value, digits)}" for name, value in known)
    if check.holds:
        return wrap(
            f"**{THE_GROUPS_TELL_APART}.** {asked} falls from group to group in the order "
            f"that was set in advance: {read}."
        )
    before, after = check.first_break
    values = dict(check.shares)
    missing = [name for name in (before, after) if values[name] is None]
    if missing and rows[missing[0]]["customers"] == 0:
        reason = (
            f'the group "{missing[0]}" has no customer, so it has no such share, and the '
            f"order cannot be read."
        )
    elif missing:
        reason = (
            f'the share of the group "{missing[0]}" rests on a count of 1 to '
            f"{SMALLEST_GROUP - 1} customers and is not shown, so the order cannot be read."
        )
    else:
        reason = (
            f'the share of the group "{after}" ({share(values[after], digits)}) is not '
            f'lower than the share of the group "{before}" ({share(values[before], digits)}).'
        )
    shown = f" The shares that the tables show: {read}." if known else ""
    return wrap(
        f"**{THE_GROUPS_DO_NOT_TELL_APART}**, by the check that was set in advance. {asked} "
        f"should fall from group to group in the order {in_words(list(ORDER_OF_THE_CHECK))}. "
        f"It does not: {reason}{shown}"
    )


def sizes_in_short(tables: Tables) -> str:
    everybody = all_customers(tables)
    of_whom = "the customers" if everybody is None else f"the {whole(everybody)} customers"
    sizes = ", ".join(
        f"{row['customer_group']} {cell(row['share_of_customers'], share)}"
        for row in groups(tables)
    )
    return (
        f"**Every customer of the customer file is in exactly one group.** Of {of_whom} of "
        f"the file, as they stood on {day_text(DAY)}: {sizes}."
    )


def worth_in_short(tables: Tables) -> str:
    """The most frequent and the least frequent buyers: how many they are, what they spent."""
    rows = by_name(groups(tables))
    sentences = []
    for name, opening in (
        (FREQUENT, f"**The {FREQUENT} customers are"),
        (OCCASIONAL, f"The {OCCASIONAL} customers are"),
    ):
        row = rows[name]
        if row["share_of_customers"] is None or not row["customers"]:
            continue
        sentence = (
            f"{opening} {share(row['share_of_customers'])} of all customers and stand for "
            f"{share(row['share_of_spend_last_52'])} of all that was spent in the "
            f"{LOOKS_BACK_WEEKS} weeks before the day of the groups."
        )
        sentences.append(sentence + ("**" if name == FREQUENT else ""))
    return " ".join(sentences)


def not_buying_in_short(tables: Tables) -> str:
    """The customers of the file who did not buy in the 52 weeks, and the ones slipping away."""
    rows = by_name(groups(tables))
    gone, none_yet, slipping = (
        rows[name]["share_of_customers"] for name in (GONE, NO_PURCHASE_YET, SLIPPING_AWAY)
    )
    if gone is None or none_yet is None:
        return ""
    text = (
        f"**{share(gone + none_yet)} of the customers of the file did not buy in the "
        f"{LOOKS_BACK_WEEKS} weeks before the day of the groups.** {share(gone)} are {GONE}: "
        f"they bought before those weeks. {share(none_yet)} are in the group "
        f'"{NO_PURCHASE_YET}".'
    )
    if slipping is not None:
        text += (
            f" Another {share(slipping)} are {SLIPPING_AWAY}: they bought in those weeks, "
            f"but not in the last {RECENT_WEEKS} of them."
        )
    return text


def new_and_back_in_short(tables: Tables) -> str:
    said = new_and_back(tables)
    return f"**{NEW} and {BACK} customers were given no place in advance.** {said}" if said else ""


def new_and_back(tables: Tables) -> str:
    """What the two groups without a set place did in the weeks afterwards."""
    rows = by_name(groups(tables))
    sentences = []
    for name in (NEW, BACK):
        row = rows[name]
        if row["share_who_bought_afterwards"] is None:
            continue
        sentences.append(
            f"Of the {name} customers, {share(row['share_who_bought_afterwards'])} bought "
            f"again in the {WEEKS_AFTERWARDS} weeks from the day of the groups."
        )
    return " ".join(sentences)


def more_in_the_model(tables: Tables) -> list[str]:
    """The groups with more customers in the model's top tenth than in the rule's.

    A group counts as well if its count in the rule's top tenth is not shown and the model's
    top tenth holds ten or more of its customers: a count that is not shown is smaller.
    """
    return [
        str(row["customer_group"])
        for row in groups_and_the_model(tables)
        if is_more(row["customers_in_top_tenth_by_model"], row["customers_in_top_tenth_by_rule"])
    ]


def no_purchase_yet_in_words(tables: Tables) -> str:
    """How to read what the group "No purchase yet" did in the weeks afterwards.

    The customer file is one list for the whole time of the data. Whoever is in it without a
    purchase before the day of the groups either bought after that day or has no purchase in
    the data at all. So the share of that group who bought afterwards is no finding about
    customers who have not bought yet: it says how the file is made up. The page says so
    wherever the tables show that somebody of the group bought afterwards.
    """
    row = by_name(groups(tables))[NO_PURCHASE_YET]
    customers, bought = row["customers"], row["customers_who_bought_afterwards"]
    if not customers or not bought:
        return ""
    never = customers - bought
    # A count of 1 to 9 customers is not written out here either.
    counts = never == 0 or never >= SMALLEST_GROUP
    everybody = all_customers(tables)
    did = f", as {whole(bought)} of the {whole(customers)} customers of that group did"
    did_not = f", like the other {whole(never)}" if never else ""
    in_the_file = (
        ""
        if everybody is None
        else f" Of all {whole(everybody)} customers of the file, "
        f"{share((everybody - never) / everybody)} have a purchase somewhere in the data."
    )
    return (
        f'**The share of "{NO_PURCHASE_YET}" is no finding about customers who have not '
        f"bought yet.** The customer file is one list for the whole time of the data: it also "
        f"holds the customers who first bought after the day of the groups. So a customer "
        f"of the file who had not bought before that day either bought in the "
        f"{WEEKS_AFTERWARDS} weeks afterwards{did if counts else ''}, or has no purchase in "
        f"the data at all{did_not if counts else ''}.{in_the_file if counts else ''} The "
        f"share of that group says how the customer file is made up. It does not say what "
        f"somebody who has not bought yet will do, and the data does not say whether the "
        f"retailer already knew these customers on the day of the groups."
    )


def top_tenths_in_words(tables: Tables, bold: str = "") -> str:
    """Which groups the two top tenths are made of, in one or two sentences.

    "bold" is the mark that sets the first sentence in bold, for the list at the top.
    """
    row = by_name(groups_and_the_model(tables))[FREQUENT]
    by_model, by_rule = row["share_of_top_tenth_by_model"], row["share_of_top_tenth_by_rule"]
    if by_model is None or by_rule is None:
        return ""
    text = (
        f"{bold}For the week from {day_text(DAY)}, {share(by_model)} of the customers in the "
        f"model's top tenth are {FREQUENT} customers.{bold} In the top tenth of the simple "
        f'rule "{NAME_OF_RULE[MOST_OFTEN]}" it is {share(by_rule)}.'
    )
    more = more_in_the_model(tables)
    if more:
        names = in_words([f'"{name}"' for name in more])
        text += (
            f" The model puts more customers of the {'group' if len(more) == 1 else 'groups'} "
            f"{names} in its top tenth than the rule does."
        )
    return text


def one_day_only(tables: Tables) -> str:
    """The caution that belongs to every reading of the groups."""
    text = (
        "**The groups are a picture of one day, drawn from purchases alone.** The data holds "
        f"no purchase before {day_text(FIRST_DAY_OF_DATA)}, so a {NEW} customer is one "
        f"without a purchase for at least "
        f"{whole_months_between(FIRST_DAY_OF_DATA, DAY - timedelta(weeks=NEW_WITHIN_WEEKS))} "
        f"months, and may have bought before that."
    )
    runs = without_channel_1(tables)
    if runs:
        stretches = in_words([f"{day_text(start)} to {day_text(end)}" for start, end in runs])
        text += (
            f" And the {LOOKS_BACK_WEEKS} weeks before the day hold weeks in which nothing "
            f"was sold through sales channel 1: {stretches}. A customer who buys through "
            f"that channel could not buy in them."
        )
    return text


def in_short(tables: Tables) -> str:
    check = wrap(verdict_in_words(tables), first="- ", rest="  ")
    items = [
        sizes_in_short(tables),
        worth_in_short(tables),
        not_buying_in_short(tables),
        new_and_back_in_short(tables),
        top_tenths_in_words(tables, bold="**"),
        one_day_only(tables),
    ]
    return check + "\n" + bullets([item for item in items if item])


def rules_first() -> str:
    lines = [
        wrap(
            "Which groups there are, the rule of each, the four limits, what the profile "
            "shows and the check on the groups were written down before any group was "
            'counted: on [the decisions page](decisions.md), under "Step 2B.1", and in the '
            f"code of [this commit]({REPOSITORY}/commit/{RULES_COMMIT}). After that commit "
            f"the tables were first built on a tenth of the customers, in "
            f"[these checks]({REPOSITORY}/actions/runs/{FIRST_TRIAL}). Their log shows counts "
            f"only, and nobody looked at the tables of that trial. Then the tables were "
            f"built once from the full data, in "
            f"[this run]({REPOSITORY}/actions/runs/{FIRST_BUILD}). No rule, limit, read-out "
            "or check was changed because of a result."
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
    lines.append(
        wrap(
            "The code that writes this page was pushed before any result was printed, in "
            f"[this commit]({REPOSITORY}/commit/{PAGE_CODE_COMMIT}). By then the tables had "
            "been built from the full data, and the job that prints them had not been "
            "started. The code has a sentence for either outcome of the check, and tests "
            "write the page from made-up tables for each of them. This paragraph was added "
            "afterwards, because a commit cannot name itself. Whatever else was changed on "
            "this page after the result was known is listed on "
            f'[the decisions page](decisions.md), under "{WHAT_HAPPENED}".'
        )
    )
    return "\n\n".join(lines)


def the_groups(tables: Tables) -> str:
    rows = groups(tables)
    everybody = all_customers(tables)
    lines = [
        wrap(
            f"The day of the groups is {day_text(DAY)}, a Wednesday and the first day of a "
            f"week of the project. It is a cut-off date: a group is worked out from purchases "
            f"before that day and from nothing after. "
            f'"The last {LOOKS_BACK_WEEKS} weeks" are the {LOOKS_BACK_WEEKS} weeks before it, '
            f"from {day_text(first_day_before())} to {day_text(DAY - timedelta(days=1))}. The "
            f"first rule that fits gives the group, in this order: {NO_PURCHASE_YET}, {GONE}, "
            f"{SLIPPING_AWAY}, {NEW}, {BACK}, and then {FREQUENT}, {REGULAR} or {OCCASIONAL} "
            f"by the number of weeks with a purchase."
        ),
        table(
            ["Group", "Rule", "Customers", "Share of all customers"],
            [
                [
                    str(row["customer_group"]),
                    RULES[str(row["customer_group"])],
                    cell(row["customers"], whole),
                    cell(row["share_of_customers"], share),
                ]
                for row in rows
            ],
            words=2,
        ),
    ]
    if everybody is not None:
        lines.append(
            wrap(
                f"Together the {in_a_word(len(rows))} groups hold {whole(everybody)} "
                f"customers: every customer of the customer file, each of them once."
            )
        )
    lines.append(
        wrap(
            f"The four limits are round numbers of the calendar. {FREQUENT_FROM_WEEKS} weeks "
            f"out of {LOOKS_BACK_WEEKS} is about once a month, {REGULAR_FROM_WEEKS} weeks is "
            f"about once a quarter, {RECENT_WEEKS} weeks is half a year and "
            f"{NEW_WITHIN_WEEKS} weeks is a quarter. How often a customer bought decides "
            f"between {FREQUENT}, {REGULAR} and {OCCASIONAL}, not how much: what each group "
            f"bought and spent is a read-out further down, not a rule."
        )
    )
    lines.append(
        wrap(
            f"What a group can mean in this data. The purchases start on "
            f"{day_text(FIRST_DAY_OF_DATA)}. So a {NEW} customer did not buy for at least "
            f"{whole_months_between(FIRST_DAY_OF_DATA, DAY - timedelta(weeks=NEW_WITHIN_WEEKS))} "
            f"months before their first purchase, and may have bought before that. A {GONE} "
            f"customer bought between {day_text(FIRST_DAY_OF_DATA)} and "
            f"{day_text(first_day_before() - timedelta(days=1))} and not since. A customer in "
            f'"{NO_PURCHASE_YET}" is in the customer file without a purchase before the day '
            f"of the groups. The file is one list for the whole time of the data, so that "
            f"group also holds whoever first bought after that day: the part on what each "
            f"group did next says what follows from that."
        )
    )
    lines.append(sources("customer_groups"))
    return "\n\n".join(lines)


def size_and_worth(tables: Tables) -> str:
    rows = groups(tables)
    per_customer = [
        (
            row,
            divided(row["customer_weeks_with_purchase"], row["customers"]),
            divided(row["pieces_last_52"], row["customers"]),
            divided(row["pieces_channel_2_last_52"], row["pieces_last_52"]),
            divided(row["customers_with_fashion_news"], row["customers"]),
        )
        for row in rows
    ]
    lines = [
        wrap(
            f"The worth of a group is what its customers bought in the {LOOKS_BACK_WEEKS} "
            f"weeks before the day of the groups, from {day_text(first_day_before())} to "
            f"{day_text(DAY - timedelta(days=1))}. Sales are given as shares, because the "
            f"prices in the data are scaled numbers and no currency."
        ),
        table(
            [
                "Group",
                "Customers",
                "Share of all customers",
                "Share of all pieces",
                "Share of all that was spent",
            ],
            [
                [
                    str(row["customer_group"]),
                    cell(row["customers"], whole),
                    cell(row["share_of_customers"], share),
                    cell(row["share_of_pieces_last_52"], share),
                    cell(row["share_of_spend_last_52"], share),
                ]
                for row in rows
            ],
        ),
    ]
    worth = worth_in_short(tables).replace("**", "")
    without = [
        str(row["customer_group"])
        for row in rows
        if row["customer_group"] in (GONE, NO_PURCHASE_YET) and row["pieces_last_52"] == 0
    ]
    if without:
        worth += (
            f" {in_words(without)} bought nothing in those weeks: that is their rule, so "
            f"their shares of the pieces and of the spend are zero."
        )
    if worth.strip():
        lines.append(wrap(worth.strip()))
    lines.append(
        picture(
            "customers_and_spend_by_group",
            f"Two panels of bars with one bar for each of the {in_a_word(len(rows))} customer "
            f"groups, on one scale. The left panel shows each group's share of all customers "
            f"on {day_text(DAY)}, the right panel its share of all that was spent in the "
            f"{LOOKS_BACK_WEEKS} weeks before. The table above holds every number.",
        )
    )
    lines.append(
        wrap(
            f"How the customers of each group bought in those {LOOKS_BACK_WEEKS} weeks. The "
            f"price of a piece is an index: 100 is the average price of all pieces sold in "
            f"the {LOOKS_BACK_WEEKS} weeks. The fashion news is the newsletter of the "
            f"customer file: a customer counts if they get it regularly or monthly."
        )
    )
    lines.append(
        table(
            [
                "Group",
                "Weeks with a purchase, per customer",
                "Pieces per customer",
                "Price of a piece (all pieces = 100)",
                "Pieces through sales channel 2",
                "Customers who get the fashion news",
            ],
            [
                [
                    str(row["customer_group"]),
                    cell(weeks, decimal, nothing_to_count=row["customers"] == 0),
                    cell(pieces, decimal, nothing_to_count=row["customers"] == 0),
                    cell(
                        row["price_index_last_52"],
                        index,
                        nothing_to_count=row["pieces_last_52"] == 0,
                    ),
                    cell(channel_2, share, nothing_to_count=row["pieces_last_52"] == 0),
                    cell(
                        fashion_news,
                        share,
                        nothing_to_count=row["customers"] == 0,
                    ),
                ]
                for row, weeks, pieces, channel_2, fashion_news in per_customer
            ],
        )
    )
    reading = [
        from_highest_to_lowest(
            "The average price of a piece",
            [
                (str(row["customer_group"]), row["price_index_last_52"])
                for row in rows
                if row["pieces_last_52"] != 0
            ],
            lambda number: f"index {index(number)}",
        ),
        from_highest_to_lowest(
            "The share of pieces that came through sales channel 2",
            [
                (str(row["customer_group"]), channel_2)
                for row, _, _, channel_2, _ in per_customer
                if row["pieces_last_52"] != 0
            ],
            share,
        ),
        from_highest_to_lowest(
            "The share of customers who get the fashion news",
            [
                (str(row["customer_group"]), news)
                for row, _, _, _, news in per_customer
                if row["customers"] != 0
            ],
            share,
        ),
    ]
    reading = [sentence for sentence in reading if sentence]
    if reading:
        lines.append(wrap(" ".join(reading)))
    lines.append(
        wrap(
            "A blank cell means that there is nothing to count: a group that bought nothing "
            "in those weeks has no average price. The data numbers the two sales channels "
            "and does not name them."
        )
    )
    lines.append(sources("customer_groups"))
    return "\n\n".join(lines)


def did_next(tables: Tables) -> str:
    rows = groups(tables)
    lines = [
        wrap(
            f"The weeks after the day of the groups are the {WEEKS_AFTERWARDS} weeks from "
            f"{day_text(DAY)} to {day_text(last_day_afterwards())}, the last weeks of the "
            f"data. No group was drawn from them. So they can show whether groups that are "
            f"drawn from past purchases differ in what the customers do next."
        ),
        table(
            [
                "Group",
                "Customers",
                f"Bought in the {WEEKS_AFTERWARDS} weeks afterwards",
                "Share of the group",
                "Share of all pieces sold in those weeks",
            ],
            [
                [
                    str(row["customer_group"]),
                    cell(row["customers"], whole),
                    cell(row["customers_who_bought_afterwards"], whole),
                    cell(
                        row["share_who_bought_afterwards"],
                        share,
                        nothing_to_count=row["customers"] == 0,
                    ),
                    cell(row["share_of_pieces_afterwards"], share),
                ]
                for row in rows
            ],
        ),
        wrap(
            f"The check was set in advance. The groups tell the customers apart if the share "
            f"of customers who buy in those weeks falls from group to group in this order: "
            f"{in_words(list(ORDER_OF_THE_CHECK))}. Each share has to be lower than the one "
            f"before it. {NEW} and {BACK} have no place that was set in advance, and nobody "
            f'in "{NO_PURCHASE_YET}" had bought before.'
        ),
        verdict_in_words(tables),
    ]
    more = [new_and_back(tables)]
    first_time = by_name(rows)[NO_PURCHASE_YET]["share_who_bought_afterwards"]
    if first_time is not None:
        more.append(
            f'Of the customers in "{NO_PURCHASE_YET}", {share(first_time)} bought in those '
            f"weeks: their first purchase in the data."
        )
    pieces_afterwards = [
        (str(row["customer_group"]), row["share_of_pieces_afterwards"]) for row in rows
    ]
    largest = highest_and_lowest(pieces_afterwards)
    if largest is not None:
        (name, pieces), _ = largest
        more.append(
            f'The customers of the group "{name}" bought the largest share of the pieces '
            f"that were sold in those weeks{among_the_shown(pieces_afterwards)}: "
            f"{share(pieces)}."
        )
    more = [sentence for sentence in more if sentence]
    if more:
        lines.append(wrap(" ".join(more)))
    not_yet = no_purchase_yet_in_words(tables)
    if not_yet:
        lines.append(wrap(not_yet))
    lines.append(
        picture(
            "bought_afterwards_by_group",
            f"Bars from left to right, one for each of the {in_a_word(len(rows))} customer "
            f"groups: the share of the group's customers who bought at least once from "
            f"{day_text(DAY)} to {day_text(last_day_afterwards())}. The five groups of the "
            f"check are dark, the groups without a place set in advance are light. The table "
            f"above holds every number.",
        )
    )
    lines.append(sources("customer_groups"))
    return "\n\n".join(lines)


def share_of_ages(tables: Tables, name: str, places: Sequence[int]) -> float | None:
    """The share of a group's customers in some age groups, if the tables show their counts."""
    cells = [
        row
        for row in tables["customer_groups_by_age_group"]
        if row["customer_group"] == name and row["age_group_order"] in places
    ]
    counts = [row["customers"] for row in cells]
    everybody = by_name(groups(tables))[name]["customers"]
    if None in counts or len(counts) != len(places):
        return None
    return divided(sum(counts), everybody)


def who_is_in(tables: Tables) -> str:
    rows = by_age_group(tables)
    names = [str(row["customer_group"]) for row in groups(tables)]
    columns = age_groups(tables)
    body = [
        [name]
        + [
            cell(
                rows[name, column]["share_of_group"],
                share,
                nothing_to_count=rows[name, column]["customers"] == 0,
            )
            for column in columns
        ]
        for name in names
    ]
    counts = [[rows[name, column]["customers"] for name in names] for column in columns]
    everybody = all_customers(tables)
    whole_file = everybody is not None and all(None not in column for column in counts)
    if whole_file:
        body.append(
            ["All customers"] + [share(sum(column) / everybody) for column in counts]
            if everybody
            else ["All customers"] + [""] * len(columns)
        )
    lines = [
        wrap(
            "The age is the one in the customer file, in the age groups of "
            "[question 7 of the findings](findings.md). Each row is one customer group: the "
            "share of its customers in each age group. A row adds up to 100%."
        ),
        table(["Group", *columns], body),
    ]
    if whole_file:
        lines.append(
            wrap(
                'The last row, "All customers", is the whole customer file: the row to set '
                "a group against."
            )
        )
    sizes = by_name(groups(tables))
    with_customers = [name for name in names if sizes[name]["customers"] != 0]
    reading = [
        from_highest_to_lowest(
            "The share of customers under 30",
            [(name, share_of_ages(tables, name, UNDER_30)) for name in with_customers],
            share,
        ),
        from_highest_to_lowest(
            "The share of customers of 50 and older",
            [(name, share_of_ages(tables, name, FROM_50)) for name in with_customers],
            share,
        ),
    ]
    reading = [sentence for sentence in reading if sentence]
    if reading:
        lines.append(wrap(" ".join(reading)))
    lines.append(
        picture(
            "age_groups_by_group",
            f"A grid with a row for each of the {in_a_word(len(names))} customer groups and a "
            f"column for each of the {in_a_word(len(columns))} age groups, from "
            f"{columns[0]} to {columns[-1]}. Each cell holds the share of the group's "
            f"customers in that age group, and the darker the cell, the larger the share. "
            f"The table above holds every number.",
        )
    )
    lines.append(sources("customer_groups_by_age_group"))
    return "\n\n".join(lines)


def what_they_buy(tables: Tables) -> str:
    rows = by_index_group(tables)
    columns = index_groups(tables)
    names = [name for name in GROUPS if any((name, column) in rows for column in columns)]
    pieces = [[rows[name, column]["pieces_last_52"] for name in names] for column in columns]
    body = [
        [name]
        + [
            cell(
                rows[name, column]["share_of_group_pieces"],
                share,
                nothing_to_count=rows[name, column]["customers"] == 0,
            )
            for column in columns
        ]
        for name in names
    ]
    together = all(None not in column for column in pieces)
    everything = sum(sum(column) for column in pieces) if together else 0
    if together and everything:
        body.append(
            ["All of these groups"] + [share(sum(column) / everything) for column in pieces]
        )
    lines = [
        wrap(
            f"An index group is the widest sorting of the products in the data. The table "
            f"shows how the pieces that a group bought in the {LOOKS_BACK_WEEKS} weeks before "
            f"the day of the groups are spread over the index groups. Each row adds up to "
            f"100%. {GONE} and {NO_PURCHASE_YET} bought nothing in those weeks, so they have "
            f"no row."
        ),
        table(["Group", *columns], body),
    ]
    sizes = by_name(groups(tables))
    that_bought = [name for name in names if sizes[name]["pieces_last_52"] != 0]
    strongest = [
        from_highest_to_lowest(
            f"**{column}.** Its share of a group's pieces",
            [(name, rows[name, column]["share_of_group_pieces"]) for name in that_bought],
            share,
        )
        for column in columns
    ]
    strongest = [sentence for sentence in strongest if sentence]
    if strongest:
        lines.append(bullets(strongest))
    lines.append(
        picture(
            "index_groups_by_group",
            f"A grid with a row for each of the {in_a_word(len(names))} customer groups that "
            f"bought in the {LOOKS_BACK_WEEKS} weeks before {day_text(DAY)} and a column for "
            f"each of the {in_a_word(len(columns))} index groups: {in_words(columns)}. Each "
            f"cell holds the share of the group's pieces that belong to the index group, and "
            f"the darker the cell, the larger the share. The table above holds every number.",
        )
    )
    lines.append(
        wrap(
            "The second table counts customers, not pieces: the share of a group's "
            "customers who bought at least one piece of the index group in those weeks. A "
            "customer can buy from several index groups, so a row adds up to more than 100%."
        )
    )
    lines.append(
        table(
            ["Group", *columns],
            [
                [name]
                + [
                    cell(
                        rows[name, column]["share_of_group_customers"],
                        share,
                        nothing_to_count=rows[name, column]["customers"] == 0,
                    )
                    for column in columns
                ]
                for name in names
            ],
        )
    )
    lines.append(sources("customer_groups_by_index_group"))
    return "\n\n".join(lines)


def forecast_in_words(row: Row) -> str:
    """How the buyers that the model expected in a group stand against those who bought."""
    expected, bought = row["customers_expected_to_buy"], row["customers_who_bought"]
    # A group without a score has no forecast.
    if row["scored_customers"] == 0:
        return ""
    if expected is None or bought is None:
        return NOT_SHOWN
    # Nobody bought: there is nothing to set the forecast against, unless it said nobody.
    if bought == 0:
        return "exactly right" if expected == 0 else ""
    return how_far_off(expected, bought)


def the_model(tables: Tables) -> str:
    rows = groups_and_the_model(tables)
    week = the_week(tables)
    rule = f'"{NAME_OF_RULE[MOST_OFTEN]}", the customers with the most weeks with a purchase first'
    # The table sets the groups against that rule, whichever rule the replay had to beat.
    if rule_to_beat(tables) == MOST_OFTEN:
        the_rule = f"The simple rule is the one that the model had to beat in the replay: {rule}."
    else:
        the_rule = f"The simple rule is {rule}."
    lines = [
        wrap(
            f"[Step 2.3](replay.md) gave every customer who had bought in the "
            f"{LOOKS_BACK_WEEKS} weeks before a week a score for that week: how likely they "
            f"are to buy in it. This part looks at one week, the one that starts on the day "
            f"of the groups, from {day_text(week['week_start'])} to "
            f"{day_text(week['last_day'])}. {whole(week['scored_customers'])} customers have "
            f"a score for it, and the top tenth of a line of them holds "
            f"{whole(week['customers_in_top_tenth'])}. The customers of {GONE} and "
            f"{NO_PURCHASE_YET} did not buy in those {LOOKS_BACK_WEEKS} weeks, so they have "
            f"no score. {the_rule}"
        ),
        table(
            [
                "Group",
                "Customers with a score",
                "In the model's top tenth",
                "Share of the group",
                "Share of the model's top tenth",
                "In the rule's top tenth",
                "Share of the rule's top tenth",
            ],
            [
                [
                    str(row["customer_group"]),
                    cell(row["scored_customers"], whole),
                    cell(row["customers_in_top_tenth_by_model"], whole),
                    cell(
                        row["share_in_top_tenth_by_model"],
                        share,
                        nothing_to_count=row["scored_customers"] == 0,
                    ),
                    cell(row["share_of_top_tenth_by_model"], share),
                    cell(row["customers_in_top_tenth_by_rule"], whole),
                    cell(row["share_of_top_tenth_by_rule"], share),
                ]
                for row in rows
            ],
        ),
    ]
    reading = [top_tenths_in_words(tables)]
    reading.append(
        from_highest_to_lowest(
            "The share of a group that stands in the model's top tenth",
            [
                (str(row["customer_group"]), row["share_in_top_tenth_by_model"])
                for row in rows
                if row["customer_group"] in GROUPS_WITH_A_SCORE and row["scored_customers"] != 0
            ],
            share,
        )
    )
    reading = [sentence for sentence in reading if sentence]
    if reading:
        lines.append(wrap(" ".join(reading)))
    lines.append(
        picture(
            "groups_in_the_top_tenth",
            f"Two panels of bars with one bar for each of the "
            f"{in_a_word(len(GROUPS_WITH_A_SCORE))} customer groups that have a score, on one "
            f"scale. The left panel shows which share of the model's top tenth belongs to "
            f"each group, the right panel the same for the top tenth of the rule "
            f'"{NAME_OF_RULE[MOST_OFTEN]}", for the week from {day_text(DAY)}. The table '
            f"above holds every number.",
        )
    )
    lines.append(
        wrap(
            "The model also gives a forecast: the scores of a group, added up, are the "
            "number of buyers that it expects in the group. The second table sets that "
            "forecast against the customers who bought in the week. Step 2.3 did this for "
            "all scored customers together and for the top tenth, and here it is done for "
            "each group."
        )
    )
    lines.append(
        table(
            [
                "Group",
                "Customers with a score",
                "Buyers the model expected",
                "Bought in the week",
                "Share of the group that bought",
                "The forecast was",
            ],
            [
                [
                    str(row["customer_group"]),
                    cell(row["scored_customers"], whole),
                    cell(row["customers_expected_to_buy"], whole),
                    cell(row["customers_who_bought"], whole),
                    cell(
                        row["share_who_bought"],
                        share,
                        nothing_to_count=row["scored_customers"] == 0,
                    ),
                    forecast_in_words(row),
                ]
                for row in rows
            ],
        )
    )
    lines.append(
        wrap(
            "A forecast that is too low for one group and too high for another can still "
            "add up to the right number for all customers together. So a later stage that "
            "uses a score as a chance, and not only as a place in a line, should look at "
            "this table first."
        )
    )
    lines.append(sources("customer_groups_and_the_model", "replay_weekly"))
    return "\n\n".join(lines)


def cannot_say(tables: Tables) -> str:
    months = whole_months_between(FIRST_DAY_OF_DATA, DAY - timedelta(weeks=NEW_WITHIN_WEEKS))
    another_day = (
        "**What the groups look like on another day.** The groups are a picture of "
        f"{day_text(DAY)}."
    )
    runs = without_channel_1(tables)
    if runs:
        stretches = in_words([f"{day_text(start)} to {day_text(end)}" for start, end in runs])
        another_day += (
            f" The {LOOKS_BACK_WEEKS} weeks before it were no usual year: nothing was sold "
            f"through sales channel 1 from {stretches}."
        )
    another_day += " How customers move between the groups over a year is the next step."
    return bullets(
        [
            "**Why a customer is in a group.** The data holds purchases and nothing else. "
            "A customer who went to buy somewhere else looks the same as one who stopped "
            "buying clothes.",
            f"**Whether a {NEW} customer is new.** The purchases start on "
            f"{day_text(FIRST_DAY_OF_DATA)}. A {NEW} customer did not buy for at least "
            f"{months} months, and may have bought before that.",
            f'**What somebody who has not bought yet will do.** The group "{NO_PURCHASE_YET}" '
            f"holds the customers of the file without a purchase before the day of the "
            f"groups. The file is one list for the whole time of the data, so what that "
            f"group did next says how the file is made up, not how such a customer behaves.",
            another_day,
            "**What to do about a group.** That the customers of a group buy again, or do "
            "not, says nothing about what a message or an offer would change. Who buys "
            "because of an offer is the question of stage 3.",
            "**Whether these are the best limits.** The four limits are round numbers of "
            "the calendar, set before any group was counted. Other limits give other "
            "groups, and this page does not say which limits a retailer should use.",
            "**Which differences are more than chance.** The page gives no margin of "
            "error. The share of a small group moves more by chance than the share of a "
            "large one.",
            "**Which sales channel is which.** The data numbers the two sales channels and "
            "does not name them.",
        ]
    )


def can_change() -> str:
    return bullets(
        [
            f"**The day of the groups.** {day_text(DAY)}, the first day of the last "
            f"{WEEKS_AFTERWARDS} weeks of the data. An earlier day leaves more weeks to see "
            f"what each group did next.",
            f"**The four limits.** {FREQUENT} from {FREQUENT_FROM_WEEKS} weeks with a purchase "
            f"among the last {LOOKS_BACK_WEEKS}, {REGULAR} from {REGULAR_FROM_WEEKS}, "
            f"{SLIPPING_AWAY} after {RECENT_WEEKS} weeks without a purchase, and {NEW} or "
            f"{BACK} within {NEW_WITHIN_WEEKS} weeks.",
            "**The names of the groups.** They are plain words for what each rule counts.",
            f"**Whether {NEW} and {BACK} are one group.** They differ only in whether the "
            f"customer had bought before the last {LOOKS_BACK_WEEKS} weeks.",
            "**What the profile shows.** Five read-outs: size and worth, what each group did "
            "next, age, index groups, and the model.",
            "Each change is a new build with new figures. It is written down on "
            "[the decisions page](decisions.md) before its result is looked at.",
        ]
    )


def comes_next() -> str:
    return wrap(
        "Step 2B.2 asks how customers move between the groups over a year: the groups of "
        "this page are a picture of one day, and a customer does not stay in one group. "
        "Step 2B.3 is taken up only if the owner of the project asks for it: groups found "
        "by a model, set against the groups of this page. Stage 3, the question of who "
        "really needs a discount, waits behind stage 2B."
    )


def how_made(run: str) -> str:
    folder = CUSTOMER_GROUPS.folder.as_posix()
    return bullets(
        [
            "dbt sorts the customers. `dim_customer_groups` in the dataset `marts` has one "
            "row for each customer of the customer file: the group and the counts that gave "
            "it. The SQL, with every rule, is in "
            "[dim_customer_groups.sql](../dbt/models/marts/dim_customer_groups.sql). That "
            "table is about single customers, so nothing public reads it.",
            "dbt then builds four small result tables in the dataset `reporting`, which "
            "hold totals only: the groups, the groups by age group, the groups by index "
            "group, and the groups next to the scores of the replay. The SQL is in "
            "[dbt/models/reporting](../dbt/models/reporting), in the files whose names "
            "start with `customer_groups`.",
            "Six checks run at every build. One works every customer's group out a second "
            "time, straight from the customer-weeks, and reads only purchases from before "
            "the day of the groups. One makes sure that every customer is in exactly one "
            "group. The others count every figure of the four result tables a second time "
            "and set them against the weekly sales of step 1.2, the age groups of question "
            "7 and the replay of step 2.3.",
            "Tests on made-up customers, who buy on days that sit on each side of every "
            "limit, make sure that the rules do what the words say, and that no group "
            "changes when every purchase from the day of the groups on is removed "
            "([tests/test_customer_groups.py](../tests/test_customer_groups.py)).",
            f'The job "Build the tables" runs all of this on the full data. The job "Print '
            f'the answers" then prints the result tables: [this run]({REPOSITORY}/actions/'
            f"runs/{run}). Only totals are printed, and no count of 1 to "
            f"{SMALLEST_GROUP - 1} customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            f"fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.groups_page` draws the charts and writes this "
            "page from the saved tables. A test writes the page once more and compares, so "
            "the page and the tables cannot drift apart.",
        ]
    )


# ----------------------------------------------------------------------------------------
# What has to be true of the tables before the page is written
# ----------------------------------------------------------------------------------------


def check_the_tables(tables: Tables) -> None:
    """Stop unless the tables are what the sentences of the page take them to be."""
    rows = groups(tables)
    with_model = groups_and_the_model(tables)
    numbers = list(range(1, len(GROUPS) + 1))
    holds(
        [row["customer_group"] for row in rows] == list(GROUPS)
        and [row["group_order"] for row in rows] == numbers,
        "The table of the groups has the eight groups of the rules, each of them once.",
    )
    holds(
        [row["customer_group"] for row in with_model] == list(GROUPS)
        and [row["group_order"] for row in with_model] == numbers,
        "The table of the groups and the model has the eight groups of the rules.",
    )
    holds(DAY.weekday() == 2, "The day of the groups is a Wednesday.")
    first_week = tables["kpi_weekly"][0]
    holds(
        first_week["week_start"] <= FIRST_DAY_OF_DATA <= first_week["last_day"],
        "The purchases of the data start in the first week of the weekly sales.",
    )
    # Whoever did not buy before the day of the groups and not in the weeks afterwards has
    # no purchase in the data at all: the page says so, and it is true only if the data
    # ends with those weeks.
    holds(
        tables["kpi_weekly"][-1]["last_day"] == last_day_afterwards(),
        "The purchases of the data end with the last of the weeks after the day of the groups.",
    )
    week = the_week(tables)
    holds(
        week["last_day"] == DAY + timedelta(days=6),
        "The week of the day of the groups is a week of the replay.",
    )

    everybody = all_customers(tables)
    for row in rows:
        name = row["customer_group"]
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
        bought = row["customers_who_bought_afterwards"]
        if bought is not None:
            holds(bought <= customers, f"No more customers bought than the group has: {name}.")
        if bought is not None and customers:
            holds(
                close(row["share_who_bought_afterwards"], bought / customers),
                f"The share who bought afterwards is its count: {name}.",
            )
        if name in (GONE, NO_PURCHASE_YET):
            holds(
                row["pieces_last_52"] == 0 and row["customer_weeks_with_purchase"] == 0,
                f"A group that cannot have bought in the 52 weeks did not: {name}.",
            )
        if row["pieces_channel_2_last_52"] is not None:
            holds(
                row["pieces_channel_2_last_52"] <= row["pieces_last_52"],
                f"The pieces through channel 2 are a part of the pieces: {name}.",
            )

    sizes = by_name(rows)
    for row in with_model:
        name = row["customer_group"]
        scored = row["scored_customers"]
        if name not in GROUPS_WITH_A_SCORE:
            holds(scored == 0, f"A group that did not buy in the 52 weeks has no score: {name}.")
        elif scored is not None and sizes[name]["customers"] is not None:
            holds(
                scored == sizes[name]["customers"],
                f"Every customer of a group that bought in the 52 weeks has a score: {name}.",
            )
    for column, of_the_week in (
        ("scored_customers", "scored_customers"),
        ("customers_in_top_tenth_by_model", "customers_in_top_tenth"),
        ("customers_in_top_tenth_by_rule", "customers_in_top_tenth"),
        ("customers_who_bought", "scored_customers_who_bought"),
    ):
        counts = [row[column] for row in with_model]
        if None not in counts:
            holds(
                sum(counts) == week[of_the_week],
                f"The groups add up to what the replay counted for the week: {column}.",
            )

    ages = age_groups(tables)
    by_age = by_age_group(tables)
    holds(
        len(tables["customer_groups_by_age_group"]) == len(GROUPS) * len(ages)
        and all((name, age) in by_age for name in GROUPS for age in ages),
        "The table by age group has a row for every pair of a group and an age group.",
    )
    places = {
        row["age_group_order"]: row["age_group"] for row in tables["customer_groups_by_age_group"]
    }
    holds(
        [places.get(place) for place in UNDER_30] == list(NAMES_UNDER_30)
        and [places.get(place) for place in FROM_50] == list(NAMES_FROM_50),
        'The age groups that the page adds up to "under 30" and to "50 and older" are those.',
    )
    for name in GROUPS:
        counts = [by_age[name, age]["customers"] for age in ages]
        if None not in counts and sizes[name]["customers"] is not None:
            holds(
                sum(counts) == sizes[name]["customers"],
                f"The age groups of a group add up to its customers: {name}.",
            )

    kinds = index_groups(tables)
    by_kind = by_index_group(tables)
    buying = [name for name in GROUPS if any((name, kind) in by_kind for kind in kinds)]
    holds(
        buying == list(GROUPS_WITH_A_SCORE)
        and len(tables["customer_groups_by_index_group"]) == len(buying) * len(kinds)
        and all((name, kind) in by_kind for name in buying for kind in kinds),
        "The table by index group has a row for every pair of a buying group and an index group.",
    )
    for name in buying:
        pieces = [by_kind[name, kind]["pieces_last_52"] for kind in kinds]
        if None not in pieces and sizes[name]["pieces_last_52"] is not None:
            holds(
                sum(pieces) == sizes[name]["pieces_last_52"],
                f"The index groups of a group add up to its pieces: {name}.",
            )


# The columns of the table of the groups that say which group a row is about.
KEYS_OF_A_GROUP = ("group_order", "customer_group")


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds all three sets of saved result tables."""
    check_the_tables(tables)
    blocks = [
        "# Who the customers are: eight groups by plain rules",
        "<!-- This page is written by src/retail/reports/groups_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            f"Stage 2 of the project asked who is likely to buy in a coming week, and ended "
            f"with [the replay](replay.md). The owner of the project then put one question in "
            f"front of everything that follows: who are the customers? This page is step "
            f"2B.1, the first step of stage 2B. It sorts every customer of the customer file "
            f"into one of {in_a_word(len(GROUPS))} groups by rules that anyone can read, as "
            f"the retailer would have seen them on the morning of {day_text(DAY)}. Then it "
            f"describes each group: how big it is and what it is worth, what it did next, who "
            f"is in it, what it buys, and what the model of stage 2 thinks of it."
        ),
        wrap(
            "A score says how likely a customer is to buy in a week. A group says what kind "
            "of customer that is, in words that a marketing team can plan with: the "
            "customers who buy all the time, the ones who have just arrived, the ones who "
            "are slipping away."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## The eight groups and their rules",
        the_groups(tables),
        "## How big each group is and what it is worth",
        size_and_worth(tables),
        "## What each group did next, and the check",
        did_next(tables),
        "## Who is in each group",
        who_is_in(tables),
        "## What each group buys",
        what_they_buy(tables),
        "## What the model thinks of each group",
        the_model(tables),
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
    """All three sets of saved result tables together, and the run they come from."""
    customer_groups, run = saved_answers(CUSTOMER_GROUPS)
    replay, replay_run = saved_answers(REPLAY)
    business, business_run = saved_answers(BUSINESS_QUESTIONS)
    if not run == replay_run == business_run:
        raise AnswersError("The three sets of saved tables do not come from the same run.")
    return {**business, **replay, **customer_groups}, run


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = groups_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {groups_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
