"""Write the page of step 4.3: the three lists of products, judged on the live weeks.

    uv run python -m retail.reports.judged_page

draws the charts (judged_charts.py) and writes docs/judged_lists.md. Both are made from the
saved result tables in reports/judged_lists, reports/ranked_lists, reports/simple_lists,
reports/customer_groups, reports/replay and reports/business_questions
(collect_answers.py), and from nothing else.

The rules are not made here. The weeks, what the model learns from, the list to beat, what
the page reads out, the check and how the example customers are picked were written down in
docs/decisions.md, in judged_lists.py and in src/retail/replay/live_lists.py before any
list was made for a live week from the real data. This file reads the result off the tables
by those rules and puts it into plain words. The check is worked out in one place, the
function "the_check" of judged_lists.py.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "more" or "highest". Each such claim is either tested against
the tables before the sentence is written (the function "holds" of findings.py), or the
sentence is chosen by what the tables say. This file was written before the tables had been
printed, so it has a sentence for either outcome of the check: the page can say that the
ranked list holds up on the live weeks and it can say that it does not, and the tables
decide which.

The tables of this step have the columns of the tables of step 4.2, for other weeks. So
many sentences are those of the page of step 4.2 (ranked_page.py), written by the same
code from the tables of the live weeks. No sentence of that file is changed for this.

Figures that the tables leave empty. No page of the project shows a count of 1 to 9
customers, so the tables leave such a count empty, together with the figures that rest on
it. The page then writes "not shown" in a table and leaves out a sentence that would need
the figure. It never works such a count out from the figures around it.

The example customers. Two tables of this step are about single customers: a few examples
under neutral labels, with the products of their ranked list by name. The page shows what
those two tables hold and nothing more. Their figures are not counts of customers, so the
rule on small counts does not apply to them: the rules of the examples do, and they are
checked before the page is written.
"""

from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

from retail.recommend.plan import (
    ONE_IN,
    OWN_PRODUCTS_AT_MOST,
    OWN_WEEKS,
    TOGETHER_PRODUCTS_AT_MOST,
    TOGETHER_WEEKS,
    TREES,
)
from retail.reports import charts, judged_charts, ranked_page
from retail.reports import ranked_lists as first_look
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    CUSTOMER_GROUPS,
    JUDGED_LISTS,
    RANKED_LISTS,
    REPLAY,
    SIMPLE_LISTS,
    SMALLEST_GROUP,
    AnswersError,
)
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.customer_groups import (
    FREQUENT,
    FREQUENT_FROM_WEEKS,
    GONE,
    GROUPS,
    LOOKS_BACK_WEEKS,
    NO_PURCHASE_YET,
    OCCASIONAL,
    REGULAR,
    REGULAR_FROM_WEEKS,
)
from retail.reports.export_answers import MARKS_OF_MARKDOWN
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
from retail.reports.groups_page import cell, close, sources, table
from retail.reports.judged_charts import (
    FIRST_WEEK,
    LAST_DAY,
    LAST_DAY_OF_THE_MODEL,
    THE_WEEKS,
    WEEKS_OF_THE_MODEL,
    as_step_4_2_reads,
    by_group,
    by_own_products,
    by_place,
    by_source,
    inputs,
    lists,
    weeks,
)
from retail.reports.judged_lists import (
    EXAMPLE_GROUP_ORDERS,
    EXAMPLE_GROUPS,
    EXAMPLE_LABELS,
    LIVE_WEEKS,
    RULES,
    WEEKS_TO_WIN,
    JudgedCheck,
    the_check,
    the_simple_lists,
)
from retail.reports.lists_charts import MOST_OWN_PRODUCTS, name_of_a_number
from retail.reports.lists_page import (
    DIGITS_OF_THE_MEASURE,
    added_up,
    at_the_start,
    check_a_share,
    check_the_hits,
    check_the_measure,
    digits_of,
    divided,
    not_zero,
    two_shares,
    weeks_in_words,
)
from retail.reports.markdown_page import in_a_word
from retail.reports.ranked_charts import NAME_OF_AN_INPUT
from retail.reports.ranked_lists import (
    BOUGHT_BEFORE,
    FROM_THE_BEST_SELLERS,
    LISTS,
    RANKED_LIST,
    SOURCES,
)
from retail.reports.ranked_page import (
    IN_A_HEADING,
    IN_A_SENTENCE,
    OF_THEIR_LIST,
    counted,
    written_apart,
)
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN, LIST_PLACES

PAGE = Path("docs/judged_lists.md")
# The commit that holds the rules of this step and the code that carries them out. It was
# pushed before a list was made for a live week from real data.
RULES_COMMIT = "4479813c9ce0de76ec56ad5a56b9171fdb6d60f3"
# The run of GitHub's checks in which the lists of the live weeks were first made from real
# data: on the sample, a tenth of the customers. Its log shows counts only, the check of the
# result tables prints no number and no name, and nobody looked at the tables of the sample.
FIRST_TRIAL = "52225082456"
# The run of "Build the tables" in which the lists were made from the full data.
FIRST_BUILD = "52227527376"
# The commits between the rules and that run, each with what it changed. None changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The commit that holds the code of this page, with a sentence for either outcome of the
# check. A commit cannot name itself, so the name is filled in afterwards, and the paragraph
# that needs it is written only once it is there.
PAGE_CODE_COMMIT = "dfed1f1c3852c5799e78de0646e38102164bb3d0"
# The heading on the decisions page under which everything is listed that was changed on
# this page after the result was known. A test makes sure that the heading is there.
WHAT_HAPPENED = "What happened when the lists were judged"

# The most candidates that the three sources can bring for one customer and one week.
MOST_CANDIDATES = OWN_PRODUCTS_AT_MOST + TOGETHER_PRODUCTS_AT_MOST + LIST_PLACES
# What a table of the page says where a product has no name. The check
# dbt/tests/product_names_can_be_shown.sql keeps that from happening in the real data.
NO_NAME = "(no name)"

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{judged_charts.FOLDER.as_posix()}/{name}.png)"


def the_two_counts(check: JudgedCheck) -> tuple[int, int] | None:
    """The buyers with a hit of the ranked list and of the list to beat, if both are shown."""
    if check.ranked_found is None or check.to_beat_found is None:
        return None
    return check.ranked_found, check.to_beat_found


def the_model(tables: Tables) -> Row:
    """The one row of the table about the model behind the lists of the live weeks."""
    return tables["judged_lists_model"][0]


def model_of_the_first_look(tables: Tables) -> Row:
    """The one row of the table about the model of step 4.2."""
    return tables["ranked_lists_model"][0]


def lists_of_the_first_look(tables: Tables) -> dict[str, Row]:
    """The rows of the table ranked_lists of step 4.2, by the name of the list."""
    return {str(row["list_name"]): row for row in tables["ranked_lists"]}


def weeks_of_step_4_1(tables: Tables) -> dict[object, dict[str, Row]]:
    """The weekly rows of the two simple lists as step 4.1 saved them, by week and list."""
    return ranked_page.weeks_of_step_4_1(tables)


def name_on_the_page(value: object) -> str:
    """The name of a product, of its type or of its colour, as a table of the page shows it.

    A name is written as the retailer wrote it. A character that Markdown would read as a
    mark gets a backslash in front, and a bar, which would end the cell, becomes a slash.
    """
    if value is None:
        return NO_NAME
    return str(value).replace("|", "/").translate(MARKS_OF_MARKDOWN)


# ----------------------------------------------------------------------------------------
# The check, in words
# ----------------------------------------------------------------------------------------


def figures_of_the_check(tables: Tables) -> str:
    """The two shares and the number of weeks that the check looks at, in two sentences."""
    check = the_check(tables)
    rows = lists(tables)
    ranked = rows[RANKED_LIST]["share_of_customer_weeks_with_a_hit"]
    to_beat = rows[check.list_to_beat]["share_of_customer_weeks_with_a_hit"]
    ahead = (
        f"The ranked list had more buyers with a hit in {check.weeks_ranked_ahead} of the "
        f"{check.weeks} live weeks."
    )
    if ranked is None or to_beat is None:
        return ahead
    ranked_text, to_beat_text = two_shares(ranked, to_beat)
    return (
        f"Over the {check.weeks} live weeks together, {ranked_text} of the buyers bought at "
        f"least one product of their ranked list, and {to_beat_text} bought one "
        f"{OF_THEIR_LIST[check.list_to_beat]}. {ahead}"
    )


def why_not(check: JudgedCheck) -> str:
    """Which part of the check does not hold, in words."""
    reasons = []
    counts = the_two_counts(check)
    name = IN_A_SENTENCE[check.list_to_beat]
    if counts is None:
        reasons.append(
            "The buyers with a hit are not shown for both lists, so the first part of the "
            "check cannot be read."
        )
    elif counts[0] == counts[1]:
        reasons.append(
            f"Over all live weeks together the ranked list and {name} found equally many "
            "buyers, and the check asks for more on the side of the ranked list."
        )
    elif counts[0] < counts[1]:
        reasons.append(
            f"Over all live weeks together the ranked list found fewer buyers than {name}."
        )
    if not check.ahead_in_enough_weeks:
        reasons.append(
            "The check asks for more buyers on the side of the ranked list in at least "
            f"{WEEKS_TO_WIN} of the {check.weeks} live weeks."
        )
    return " ".join(reasons)


def verdict_in_words(tables: Tables) -> str:
    """The answer to the check, in bold, with the figures that it rests on."""
    check = the_check(tables)
    start = f"**{check.verdict}**, by the check that was written down in advance."
    if check.holds:
        return f"{start} {figures_of_the_check(tables)}"
    return f"{start} {figures_of_the_check(tables)} {why_not(check)}"


def what_the_first_look_said(tables: Tables) -> str:
    """Whether the first look of step 4.2 had passed its check, in a sentence or two."""
    check = the_check(tables)
    before = first_look.the_check(tables)
    weeks_before = f"the {before.weeks} weeks before the live weeks"
    if check.holds and before.holds:
        return f"The first look of step 4.2 had passed the same check, on {weeks_before}."
    if check.holds:
        return f"The first look of step 4.2 had not passed that check, on {weeks_before}."
    if before.holds:
        return (
            f"The first look of step 4.2 had passed the same check, on {weeks_before}. On "
            "the live weeks the ranked list did not pass it."
        )
    return f"The first look of step 4.2 had not passed that check either, on {weeks_before}."


def what_the_answer_means(tables: Tables) -> str:
    """What follows from the answer. Every sentence was written before it was known."""
    check = the_check(tables)
    name = IN_A_SENTENCE[check.list_to_beat]
    if check.holds:
        means = (
            "So on weeks that no list of products had been tried on, the effort of the "
            "ranked list still finds more buyers than a list that is made by one rule."
        )
    elif the_two_counts(check) is None:
        means = (
            "The check cannot be passed where its first part cannot be read. So this page "
            f"cannot say that the ranked list finds more buyers than {name} on the live weeks."
        )
    elif check.more_over_all_weeks:
        means = (
            "So on weeks that no list of products had been tried on, the ranked list found "
            f"more buyers than {name} over all weeks together, but it was ahead in too few "
            "of the single weeks. By the check that was fixed in advance that is not "
            "enough, so this page does not say that the ranked list holds up."
        )
    else:
        means = (
            "So on weeks that no list of products had been tried on, the effort of the "
            "ranked list does not find more buyers than a list that is made by one rule. "
            f"By this judgement {name} is the better choice of the two: it finds as many "
            "buyers or more, with less effort."
        )
    return f"{means} {what_the_first_look_said(tables)}"


def how_much_more(tables: Tables) -> str:
    """How many more buyers one list found than the other, if that may be written."""
    return ranked_page.how_much_more(as_step_4_2_reads(tables))


def again_ahead_in(tables: Tables) -> int | None:
    """In how many live weeks "Buy again" had more buyers with a hit than the best-sellers.

    Nothing if a count of a week is not shown.
    """
    pairs = [
        (week[BUY_AGAIN]["customers_with_a_hit"], week[BEST_SELLERS]["customers_with_a_hit"])
        for week in weeks(tables)
    ]
    if any(again is None or best is None for again, best in pairs):
        return None
    return sum(1 for again, best in pairs if again > best)


def the_second_question(tables: Tables) -> str:
    """What the two simple lists did on the live weeks. It is no part of the check."""
    answer = the_simple_lists(tables)
    if answer is None:
        return (
            'Whether "Buy again" finds more buyers than the best-seller list on the live '
            "weeks cannot be read: the buyers with a hit are not shown for both lists."
        )
    rows = lists(tables)
    again = rows[BUY_AGAIN]["share_of_customer_weeks_with_a_hit"]
    best = rows[BEST_SELLERS]["share_of_customer_weeks_with_a_hit"]
    sentences = [f"**{answer}.**"]
    if again is not None and best is not None:
        again_text, best_text = two_shares(again, best)
        sentences.append(
            f'{again_text} of the buyers had a hit on "Buy again" and {best_text} on the '
            "best-seller list."
        )
    ahead = again_ahead_in(tables)
    if ahead is not None:
        sentences.append(
            f'"Buy again" had more buyers with a hit in {ahead} of the {LIVE_WEEKS} live weeks.'
        )
    return " ".join(sentences)


# ----------------------------------------------------------------------------------------
# The live weeks next to the first look of step 4.2
# ----------------------------------------------------------------------------------------


def how_the_shares_moved(tables: Tables) -> str:
    """For each list: was its share of buyers with a hit higher on the live weeks or lower?"""
    before, now = lists_of_the_first_look(tables), lists(tables)
    column = "share_of_customer_weeks_with_a_hit"
    moves: dict[str, list[str]] = {"higher": [], "lower": [], "the same": []}
    for name in LISTS:
        if before[name][column] is None or now[name][column] is None:
            return ""
        if close(now[name][column], before[name][column]):
            moves["the same"].append(IN_A_SENTENCE[name])
        elif now[name][column] > before[name][column]:
            moves["higher"].append(IN_A_SENTENCE[name])
        else:
            moves["lower"].append(IN_A_SENTENCE[name])
    for how, names in moves.items():
        if len(names) == len(LISTS):
            return (
                "For all three lists the share of buyers with a hit was "
                f"{how if how == 'the same' else how + ' on the live weeks than'}"
                f"{' on the live weeks as' if how == 'the same' else ''} in the first look."
            )
    parts = [f"{how} for {in_words(names)}" for how, names in moves.items() if names]
    return (
        "Set against the first look, the share of buyers with a hit on the live weeks was "
        f"{in_words(parts)}."
    )


def lead_in_words(ranked: object, to_beat: object, name: str) -> tuple[str, str] | None:
    """How the buyers with a hit of the ranked list stand to those of the list to beat.

    Two things come back: who found more, and by how much. For example "the ranked list"
    and "12.3% more buyers than the best-seller list". The share is counted from the
    smaller of the two counts, as in the sentence on how many more buyers a list found.
    Nothing comes back if a count is not shown or if one list found nobody.
    """
    if ranked is None or to_beat is None or not to_beat or not ranked:
        return None
    if ranked == to_beat:
        return f"the ranked list and {name}", "equally many buyers"
    if ranked > to_beat:
        lead = not_zero((ranked - to_beat) / to_beat)
        return "the ranked list", f"{lead} more buyers than {name}"
    lead = not_zero((to_beat - ranked) / ranked)
    return name, f"{lead} more buyers than the ranked list"


def lead_of_the_first_look(tables: Tables) -> tuple[str, str] | None:
    """The lead of the ranked list over the list to beat in the first look of step 4.2."""
    check = the_check(tables)
    before = lists_of_the_first_look(tables)
    column = "customer_weeks_with_a_hit"
    return lead_in_words(
        before[RANKED_LIST][column],
        before[check.list_to_beat][column],
        IN_A_SENTENCE[check.list_to_beat],
    )


def what_the_lead_had_been(tables: Tables) -> str:
    """One sentence for the list at the top: the lead in the first look of step 4.2."""
    then = lead_of_the_first_look(tables)
    if then is None:
        return ""
    who, how_much = then
    return f"In the first look of step 4.2 {who} had found {how_much}."


def how_the_lead_moved(tables: Tables) -> str:
    """The lead of the ranked list over the list to beat, in the first look and now."""
    check = the_check(tables)
    then = lead_of_the_first_look(tables)
    now = lead_in_words(check.ranked_found, check.to_beat_found, IN_A_SENTENCE[check.list_to_beat])
    if then is None or now is None:
        return ""
    if then[0] == now[0] and " more buyers than " in then[1] and " more buyers than " in now[1]:
        # The same list was ahead both times, so both lists are named once.
        much_now = now[1].split(" more buyers than ")[0]
        return (
            f"In the first look {then[0]} found {then[1]}, and on the live weeks {much_now} more."
        )
    return (
        f"In the first look {then[0]} found {then[1]}. On the live weeks {now[0]} found {now[1]}."
    )


def next_to_the_first_look(tables: Tables) -> str:
    before, now = lists_of_the_first_look(tables), lists(tables)
    earlier_model, model = model_of_the_first_look(tables), the_model(tables)
    column = "share_of_customer_weeks_with_a_hit"
    # The two shares of a list stand next to each other in the table, so they are written
    # with as many digits as it takes to tell them apart.
    digits = digits_of([rows[name][column] for name in LISTS for rows in (before, now)])
    first_day = min(row["week_start"] for row in tables["ranked_lists_weekly"])
    last_day = max(row["last_day"] for row in tables["ranked_lists_weekly"])
    lines = [
        wrap(
            f"[Step 4.2](ranked_lists.md) took a first look at the three lists on the "
            f"{int(before[RANKED_LIST]['weeks'])} weeks from {day_text(first_day)} to "
            f"{day_text(last_day)}, the weeks right before the live weeks. This part sets "
            "the two next to each other."
        ),
        table(
            [
                "List",
                "First look: buyers",
                "First look: with a hit",
                "Live weeks: buyers",
                "Live weeks: with a hit",
            ],
            [
                [
                    name,
                    cell(before[name]["customer_weeks"], whole),
                    cell(
                        before[name][column],
                        lambda value: share(value, digits),
                        nothing_to_count=before[name]["customer_weeks"] == 0,
                    ),
                    cell(now[name]["customer_weeks"], whole),
                    cell(
                        now[name][column],
                        lambda value: share(value, digits),
                        nothing_to_count=now[name]["customer_weeks"] == 0,
                    ),
                ]
                for name in LISTS
            ],
        ),
        sources("ranked_lists", "judged_lists"),
    ]
    sentences = [how_the_shares_moved(tables), how_the_lead_moved(tables)]
    if any(sentences):
        lines.append(wrap(" ".join(sentence for sentence in sentences if sentence)))
    lines.append(
        wrap(
            "The two columns differ in more than one thing. They are other weeks with "
            "other buyers. And the model behind the ranked lists of the live weeks had "
            f"learned from {int(model['training_weeks'])} weeks, where the model of the "
            f"first look had learned from {int(earlier_model['training_weeks'])}. So a "
            "difference between the two columns cannot be put down to one cause."
        )
    )
    return "\n\n".join(lines)


# ----------------------------------------------------------------------------------------
# The sentences of the list at the top
# ----------------------------------------------------------------------------------------


def highest_and_lowest_group(tables: Tables) -> str:
    """The customer group with the highest share of buyers with a hit on the ranked list."""
    rows = [row[RANKED_LIST] for row in by_group(tables)]
    known = [
        (str(row["customer_group"]), row["share_of_customer_weeks_with_a_hit"])
        for row in rows
        if row["share_of_customer_weeks_with_a_hit"] is not None
    ]
    if len(known) < 2:
        return ""
    high = max(known, key=lambda pair: pair[1])
    low = min(known, key=lambda pair: pair[1])
    if high[1] == low[1]:
        return ""
    highest = [name for name, value in known if value == high[1]]
    lowest = [name for name, value in known if value == low[1]]
    if len(highest) > 1 or len(lowest) > 1:
        return ""
    # A group that has buyers and whose share is not shown could be the highest or the
    # lowest. A group without buyers has no share, and nothing is hidden there.
    hidden = any(
        row["share_of_customer_weeks_with_a_hit"] is None and row["customer_weeks"] != 0
        for row in rows
    )
    among = ", among the groups whose figure is shown" if hidden else ""
    high_text, low_text = two_shares(high[1], low[1])
    return (
        f"By the customer group of {day_text(FIRST_WEEK)}, the ranked list had its largest "
        f'share of buyers with a hit in the group "{high[0]}" ({high_text}) and its '
        f'smallest in the group "{low[0]}" ({low_text}){among}.'
    )


def groups_with_buyers(tables: Tables) -> list[dict[str, Row]]:
    """The customer groups that had a buyer in a live week, or whose buyers are not shown."""
    return [row for row in by_group(tables) if row[RANKED_LIST]["customer_weeks"] != 0]


def groups_ahead(tables: Tables) -> str:
    """In how many customer groups the ranked list found more buyers than the list to beat."""
    view = as_step_4_2_reads(tables)
    more, fewer, level = ranked_page.ahead_behind_level(
        view, groups_with_buyers(tables), "customer_weeks_with_a_hit"
    )
    if not more + fewer + level:
        return ""
    to_beat = IN_A_SENTENCE[the_check(tables).list_to_beat]
    return (
        f"The ranked list found more buyers than {to_beat} in {more} of the "
        f"{more + fewer + level} customer groups whose figures are shown, and fewer in {fewer}."
        + (f" In {counted(level, 'group')} the two found equally many." if level else "")
    )


def about_the_examples(tables: Tables) -> str:
    found = len(tables["customer_examples"])
    if not found:
        return ""
    if found == 1:
        return (
            "One example customer shows what a ranked list looks like, under a neutral "
            "label and with the products by name. The example was picked by a fixed draw "
            "and not for what its list found, so it is no evidence of how good the lists "
            "are."
        )
    return (
        f"{at_the_start(in_a_word(found))} example customers show "
        "what a ranked list looks like, under neutral labels and with the products by "
        "name. They were picked by a fixed draw and not for what their lists found, so "
        "they are no evidence of how good the lists are."
    )


def one_summer() -> str:
    return (
        f"The live weeks are {LIVE_WEEKS} weeks of one summer, in a year that was no "
        "ordinary one. Who bought in them had been looked at before this step, though no "
        "list of products had been made for them or tried on them."
    )


def not_an_effect() -> str:
    return (
        "A hit says that a list named a product that the customer bought. It does not say "
        "that showing the list would have made them buy it: nobody was shown a list."
    )


def in_short(tables: Tables) -> str:
    view = as_step_4_2_reads(tables)
    check = wrap(verdict_in_words(tables), first="- ", rest="  ")
    more = how_much_more(tables)
    items = [
        # What the lead had been in the first look is said only next to the lead of now.
        f"{more} {what_the_lead_had_been(tables)}".strip() if more else "",
        the_second_question(tables),
        ranked_page.what_the_lists_cover(view),
        ranked_page.where_the_products_come_from(view),
        ranked_page.where_the_hits_come_from(view),
        ranked_page.what_the_model_leans_on(view),
        highest_and_lowest_group(tables),
        ranked_page.nothing_known(view),
        ranked_page.a_full_list(view),
        ranked_page.first_and_last_place(view),
        about_the_examples(tables),
        one_summer(),
        not_an_effect(),
    ]
    return check + "\n" + bullets([item for item in items if item])


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def rules_first() -> str:
    built = (
        f" Then the lists were made once from the full data, in "
        f"[this run]({REPOSITORY}/actions/runs/{FIRST_BUILD})."
        if FIRST_BUILD
        else ""
    )
    lines = [
        wrap(
            "The weeks, what the model learns from, the list to beat, what the page reads "
            "out, the check and how the example customers are picked were written down "
            "before any list was made for a live week from the real data: on "
            '[the decisions page](decisions.md), under "Step 4.3", and in the code of '
            f"[this commit]({REPOSITORY}/commit/{RULES_COMMIT}). One thing had been the "
            "choice of the owner of the project before that: whether the model learns "
            "once more before the judgement. After that commit the lists were first made "
            f"for a tenth of the customers, in [these checks]({REPOSITORY}/actions/runs/"
            f"{FIRST_TRIAL}). Their log shows counts only, and nobody looked at the tables "
            f"of that trial.{built} No rule, read-out or check was changed because of a "
            "result, and neither was the draw of the examples or what is shown of them."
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


def how_it_was_made(tables: Tables) -> str:
    model = the_model(tables)
    earlier_model = model_of_the_first_look(tables)
    rules = [f"**{name}.** {rule}" for name, rule in RULES.items()]
    return "\n\n".join(
        [
            wrap(
                f"A list is {in_a_word(LIST_PLACES)} products for one customer and one week. "
                "A product is one row of the products table of the data: one design in one "
                "colour or pattern. A week runs from Wednesday to Tuesday. Its first day is "
                "the cut-off date of the list: a list is made from purchases before that "
                "day and from nothing after. [The page of step 4.1](simple_lists.md) says "
                "how the two simple lists are made, and "
                "[the page of step 4.2](ranked_lists.md) how the ranked list is made, in "
                "six stages. This step changes none of those rules. It only makes the "
                "lists for other weeks."
            ),
            bullets(rules),
            wrap(
                f"Who gets a list: every customer who bought in one of the {LIVE_WEEKS} "
                f"weeks from {day_text(FIRST_WEEK)} to {day_text(LAST_DAY)}, and nobody "
                "else. A customer who bought in three of those weeks gets three lists, "
                "each made from what was known before its week. This page calls a customer "
                "who bought in a week a buyer of that week. Over several weeks together, a "
                "customer who bought in three of them counts as three buyers."
            ),
            wrap(
                "A list can only be tried on a customer who buys something in the week: "
                "where nothing is bought, no list can be right or wrong. So each list is set "
                "against what the customer bought in the seven days of the week. A product "
                "that stood on the list and was bought is a hit. It counts once, however "
                "many pieces were bought. That is no look ahead: the job that makes the "
                "lists knows who bought in a week, and never what they bought in it. The "
                "hits are counted afterwards, in SQL."
            ),
            wrap(
                "What the model had learned from. The model of the ranked list is the one "
                "of step 4.2: the same kind, the same inputs, the same settings. For the "
                f"first look it had learned from {int(earlier_model['training_weeks'])} "
                "weeks. Before the judgement it learned once more, from the buyers of all "
                f"{int(model['training_weeks'])} weeks before the live weeks: from "
                f"{day_text(WEEKS_OF_THE_MODEL[0])} to {day_text(LAST_DAY_OF_THE_MODEL)}. "
                "The owner of the project chose that, before any list was made. The other "
                "way would have been to keep the model of the first look as it was. The "
                "model learned once and was not trained again as the live weeks went by. "
                "So a list of a later live week can use what a customer bought in an "
                "earlier live week, but the model behind it has learned from no live week."
            ),
            wrap(
                "What was known of the live weeks before. Who bought in them had been "
                "looked at: on [the page of the replay](replay.md), on "
                "[the page on the customer groups](customer_groups.md) and on "
                "[the page on how customers move between the groups](customer_moves.md). "
                "What they bought had been counted in totals on "
                "[the findings page](findings.md). Before this step, no list of products "
                "had been made for a live week or tried on one, in the full data or in the "
                "tenth of the customers that the code is tried on."
            ),
        ]
    )


def what_they_found(tables: Tables) -> str:
    rows = lists(tables)
    check = the_check(tables)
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
        sources("judged_lists"),
    ]
    buyers = rows[RANKED_LIST]["customer_weeks"]
    products = rows[RANKED_LIST]["bought_products"]
    if buyers is not None and products is not None:
        lines.append(
            wrap(
                f"The {LIVE_WEEKS} live weeks had {whole(buyers)} buyers. All three lists "
                "are tried on the same buyers, so the first column is the same for all. "
                f"Together the buyers bought {whole(products)} products. A product counts "
                "once for each buyer who bought it in a week, however many pieces they "
                "bought."
            )
        )
    lines.append(
        wrap(
            '"Buyers with a hit" is the main read-out: the buyers who bought at least one '
            f"of the {in_a_word(LIST_PLACES)} products of their list. The list to beat is "
            f"{IN_A_SENTENCE[check.list_to_beat]}, as step 4.1 named it from its 40 weeks. "
            f"It was not chosen anew on the live weeks. {how_much_more(tables)}".strip()
        )
    )
    covered = ranked_page.what_the_lists_cover(as_step_4_2_reads(tables))
    if covered:
        lines.append(
            wrap(
                f'"On the list" asks how much of what was bought the lists name. {covered} '
                f"A list has {in_a_word(LIST_PLACES)} places, and the buyers choose from the "
                "whole range of products."
            )
        )
    return "\n\n".join(lines)


def table_of_the_weeks(tables: Tables) -> str:
    """One row for each live week: its buyers, and the share with a hit on each list."""
    the_weeks = weeks(tables)
    with_a_hit = digits_of(
        [week[name]["share_of_customers_with_a_hit"] for week in the_weeks for name in LISTS]
    )
    return table(
        ["Week from", "Buyers", *[f"{name}: buyers with a hit" for name in LISTS]],
        [
            [
                day_text(week[RANKED_LIST]["week_start"]),
                cell(week[RANKED_LIST]["buying_customers"], whole),
                *[
                    cell(
                        week[name]["share_of_customers_with_a_hit"],
                        lambda value: share(value, with_a_hit),
                        nothing_to_count=week[name]["buying_customers"] == 0,
                    )
                    for name in LISTS
                ],
            ]
            for week in the_weeks
        ],
    )


def the_check_in_words(tables: Tables) -> str:
    view = as_step_4_2_reads(tables)
    check = the_check(tables)
    counts = the_two_counts(check)
    name = IN_A_SENTENCE[check.list_to_beat]
    if counts is None:
        part_one = "Part one cannot be read: the buyers with a hit are not shown for both lists."
    else:
        ranked, to_beat = counts
        how = (
            "more than" if ranked > to_beat else "as many as" if ranked == to_beat else "fewer than"
        )
        so = "holds" if check.more_over_all_weeks else "does not hold"
        part_one = (
            f"Part one: over the {check.weeks} live weeks together, the ranked list found "
            f"{whole(ranked)} buyers and {name} {whole(to_beat)}. That is {how} {name}, so "
            f"part one {so}."
        )
    part_two = (
        f"Part two: the ranked list had more buyers with a hit in {check.weeks_ranked_ahead} "
        f"of the {check.weeks} live weeks, and the check asks for at least {WEEKS_TO_WIN}. "
        f"So part two {'holds' if check.ahead_in_enough_weeks else 'does not hold'}."
    )
    lines = [
        wrap(
            "The question behind the check: does the ranked list hold up on weeks that no "
            f"list of products had been tried on? It does if it finds more buyers than {name}, "
            "the simple list that step 4.1 named as the list to beat. Two things have to "
            "hold, and both were fixed before any list was made for a live week. They are "
            "the two parts of the check of step 4.2."
        ),
        bullets(
            [
                f"Over the {LIVE_WEEKS} live weeks together, more buyers bought at least one "
                f"product of their ranked list than {OF_THEIR_LIST[check.list_to_beat]}.",
                f"The same is true in at least {WEEKS_TO_WIN} of the {LIVE_WEEKS} single "
                "weeks. This keeps a few strong weeks from deciding the answer alone.",
            ]
        ),
        wrap(f"{part_one} {part_two}"),
        wrap(f"**{check.verdict}.** {what_the_answer_means(tables)}"),
        picture(
            "judged_lists_by_week",
            "Line chart: for each of the live weeks, the share of the buyers who bought at "
            "least one product of their list, with one line for the best-seller list, one "
            'for the list "Buy again" and one for the ranked list',
        ),
        table_of_the_weeks(tables),
        sources("judged_lists_weekly"),
    ]
    about_the_weeks = [
        ranked_page.the_weeks_in_words(view),
        ranked_page.highest_and_lowest_week(view, RANKED_LIST),
        ranked_page.highest_and_lowest_week(view, check.list_to_beat),
    ]
    lines.append(wrap(" ".join(sentence for sentence in about_the_weeks if sentence)))
    lines.append(
        wrap(
            "A second question was written down with the rules, and it is no part of the "
            'check. Step 4.1 found on its 40 weeks that "Buy again" finds more buyers than '
            f"the best-seller list. Is that so on the live weeks as well? "
            f"{the_second_question(tables)}"
        )
    )
    return "\n\n".join(lines)


def where_from(tables: Tables) -> str:
    view = as_step_4_2_reads(tables)
    rows = by_source(tables)
    lines = [
        wrap(
            "Three sources bring the candidates of a ranked list, and the model decides "
            "which of them stand on it. This part asks where the product at each place of a "
            "ranked list of the live weeks comes from. A product can come from several "
            'sources at once, so one rule gives it one, as on the page of step 4.2. "Bought '
            f'before": the customer bought it in the {OWN_WEEKS} weeks before the week. If '
            f'not, "Best-sellers": it is one of the {in_a_word(LIST_PLACES)} best-sellers '
            'of the week. If neither, "Bought together": other customers bought it in the '
            f"{TOGETHER_WEEKS} weeks before, on the same day as a product that this "
            "customer bought."
        ),
        picture(
            "judged_sources_by_place",
            "Three small line charts side by side, one for each source of the ranked list: "
            f"for each place of the list from 1 to {LIST_PLACES}, the share of the ranked "
            "lists of the live weeks whose product at that place comes from the source",
        ),
        wrap(
            "The same figures as a table: for each place, the share of the ranked lists "
            "whose product at that place comes from each source."
        ),
        ranked_page.table_by_source(view, "share_of_customer_weeks"),
        sources("judged_lists_by_source"),
    ]
    full = ranked_page.lists_are_full(view)
    about_the_lists = [
        ""
        if full is None
        else f"Every ranked list of the live weeks holds {in_a_word(LIST_PLACES)} products, "
        "so the three shares of a place add up to 100%, apart from rounding."
        if full
        else f"A list is shorter than {in_a_word(LIST_PLACES)} where a customer has fewer "
        "candidates, so the three shares of a place can add up to less than 100%.",
        ranked_page.where_the_products_come_from(view),
    ]
    if any(about_the_lists):
        lines.append(wrap(" ".join(sentence for sentence in about_the_lists if sentence)))
    lines.append(
        picture(
            "judged_bought_by_source",
            "Three small line charts side by side, one for each source of the ranked list: "
            f"for each place of the list from 1 to {LIST_PLACES}, the share of the products "
            "of that source at that place that the customer bought in the week",
        )
    )
    no_product = any(
        row[name]["customer_weeks_with_the_source"] == 0 for row in rows for name in SOURCES
    )
    lines.append(
        wrap(
            "This chart and the table under it look only at the products that a source put "
            "at a place, and ask how many of them the customer bought in the week."
            + (
                " A cell is blank where no list has a product of the source at the place."
                if no_product
                else ""
            )
        )
    )
    lines.append(ranked_page.table_by_source(view, "share_that_bought_it"))
    about_the_hits = [
        ranked_page.where_the_hits_come_from(view),
        ranked_page.how_often_a_source_is_right(view),
    ]
    if any(about_the_hits):
        lines.append(wrap(" ".join(sentence for sentence in about_the_hits if sentence)))
    lines.append(wrap(ranked_page.the_new_source(view)))
    return "\n\n".join(lines)


def on_top_of(tables: Tables) -> tuple[str | None, str | None]:
    """The group of inputs and the single input that a model gained the most from.

    "tables" are read as step 4.2 reads them, so this works for the model of the first look
    and for the model of the live weeks. Nothing where no group or input is alone on top.
    """
    groups = ranked_page.gain_of_the_groups(tables)
    group = ranked_page.the_one_on_top(
        [(str(group["name"]), int(group["gain"])) for group in groups]
    )
    single = ranked_page.the_one_on_top(
        [(str(row["input_name"]), int(row["gain"])) for row in tables["ranked_lists_inputs"]]
    )
    return (
        group[0] if group is not None else None,
        single[0] if single is not None else None,
    )


def same_as_the_first_look(tables: Tables) -> str:
    """Whether the two models lean most on the same group of inputs and the same input."""
    now, before = on_top_of(as_step_4_2_reads(tables)), on_top_of(tables)
    if None in now or None in before:
        return ""
    same_group, same_input = now[0] == before[0], now[1] == before[1]
    if same_group and same_input:
        return (
            "The model of the first look leaned most on the same group of inputs and on "
            "the same single input."
        )
    if same_group:
        return (
            "The model of the first look leaned most on the same group of inputs. Its "
            f'single input with the largest share was "{NAME_OF_AN_INPUT[before[1]]}".'
        )
    return (
        f'The model of the first look leaned most on the group "{before[0]}", and its '
        f'single input with the largest share was "{NAME_OF_AN_INPUT[before[1]]}".'
    )


def the_inputs(tables: Tables) -> str:
    view = as_step_4_2_reads(tables)
    rows = inputs(tables)
    groups = ranked_page.gain_of_the_groups(view)
    all_splits = sum(int(row["splits"]) for row in rows)
    all_gain = sum(int(row["gain"]) for row in rows)

    def a_share(part: int, everything: int) -> str:
        return cell(
            divided(part, everything),
            lambda value: share(value, 1),
            nothing_to_count=everything == 0,
        )

    lines = [
        wrap(
            f"The model is told {len(rows)} things about a candidate, all of them whole "
            "numbers that are worked out from purchases before the week. They are the "
            f"inputs of step 4.2, in {in_a_word(len(groups))} groups, and "
            "[the page of step 4.2](ranked_lists.md) lists every one. The model that made "
            "the lists of the live weeks had learned from more weeks than the model of the "
            'first look, so what it leans on is read out anew here. "Splits" counts the '
            'questions of its trees that ask for an input. "Gain" adds up how much better '
            "the model fitted what it learned from after each of those questions."
        ),
        table(
            ["Group of inputs", "Inputs", "Share of the splits", "Share of the gain"],
            [
                [
                    str(group["name"]),
                    str(group["inputs"]),
                    a_share(int(group["splits"]), all_splits),
                    a_share(int(group["gain"]), all_gain),
                ]
                for group in groups
            ],
        ),
        picture(
            "what_the_judged_model_leans_on",
            f"Bar chart: for each of the {len(rows)} inputs of the model behind the lists "
            "of the live weeks, its share of the gain, the input with the largest share "
            "first",
        ),
        sources("judged_lists_inputs"),
    ]
    sentences = [
        ranked_page.what_the_model_leans_on(view),
        same_as_the_first_look(tables),
        "A large share does not make an input a cause. It says that the model used the "
        "input much, not why customers buy.",
    ]
    lines.append(wrap(" ".join(sentence for sentence in sentences if sentence)))
    return "\n\n".join(lines)


def for_whom(tables: Tables) -> str:
    view = as_step_4_2_reads(tables)
    rows = by_own_products(tables)
    to_beat = IN_A_SENTENCE[the_check(tables).list_to_beat]
    of_buyers = digits_of([row[RANKED_LIST]["share_of_customer_weeks"] for row in rows])
    with_a_hit = digits_of(
        [row[name]["share_of_customer_weeks_with_a_hit"] for row in rows for name in LISTS]
    )
    lines = [
        wrap(
            "The more products of their own a buyer has, the more a list can know of them. "
            "This part sorts the buyers of the live weeks as the pages of steps 4.1 and 4.2 "
            'did: by how many places of their "Buy again" list hold a product of their '
            f"own, from none to {in_a_word(LIST_PLACES)}. A buyer with more own products "
            f"than that counts as {in_a_word(LIST_PLACES)}."
        ),
        picture(
            "judged_lists_by_own_products",
            "Line chart: the share of the buyers of the live weeks with a hit for each "
            "number of own products on their list, with one line for the best-seller list, "
            'one for the list "Buy again" and one for the ranked list',
        ),
        table(
            [
                "Own products on the list",
                "Share of the buyers",
                *[f"{name}: buyers with a hit" for name in LISTS],
            ],
            [
                [
                    name_of_a_number(int(row[RANKED_LIST]["own_products_on_the_list"])),
                    cell(
                        row[RANKED_LIST]["share_of_customer_weeks"],
                        lambda value: share(value, of_buyers),
                    ),
                    *[
                        cell(
                            row[name]["share_of_customer_weeks_with_a_hit"],
                            lambda value: share(value, with_a_hit),
                            nothing_to_count=row[name]["customer_weeks"] == 0,
                        )
                        for name in LISTS
                    ],
                ]
                for row in rows
            ],
        ),
        sources("judged_lists_by_own_products"),
    ]
    sentences = [ranked_page.nothing_known(view)]
    if sentences[0]:
        sentences.append(
            "So in the first row of the table the three lists have the same share of buyers "
            "with a hit."
        )
    figures = [ranked_page.with_own_products(view, name) for name in LISTS]
    if all(figure is not None for figure in figures):
        best, again, ranked = written_apart(figures)
        sentences.append(
            f"Among the buyers with at least one product of their own, {ranked} had a hit "
            f'on the ranked list, {again} on "Buy again" and {best} on the best-seller list.'
        )
    sentences.append(ranked_page.a_full_list(view))
    if any(sentences):
        lines.append(wrap(" ".join(sentence for sentence in sentences if sentence)))
    # The rows with buyers of whom something is known, and with buyers in them at all.
    with_buyers = [row for row in rows[1:] if row[RANKED_LIST]["customer_weeks"] != 0]
    more, fewer, level = ranked_page.ahead_behind_level(
        view, with_buyers, "customer_weeks_with_a_hit"
    )
    if more + fewer + level:
        lines.append(
            wrap(
                "Read the table along a row: there the three lists are tried on the same "
                "buyers. Leaving out the first row, the ranked list has a higher share of "
                f"buyers with a hit than {to_beat} in {more} of the {more + fewer + level} "
                f"rows whose figures are shown, and a lower one in {fewer}."
                + (f" In {counted(level, 'row')} the two are the same." if level else "")
            )
        )
    return "\n\n".join(lines)


def nothing_bought_before(tables: Tables) -> str:
    """What the three lists hold for the two groups that had bought nothing in the year before."""
    return (
        f'A customer who was "{GONE}" or in "{NO_PURCHASE_YET}" on {day_text(FIRST_WEEK)} '
        f"had bought nothing in the {LOOKS_BACK_WEEKS} weeks before that day. In their "
        "first week as a buyer all three lists hold the best-sellers of the week for them. "
        "The lists can differ for them only in a later live week, once they have bought."
    )


def by_customer_group(tables: Tables) -> str:
    rows = by_group(tables)
    of_buyers = digits_of([row[RANKED_LIST]["share_of_customer_weeks"] for row in rows])
    with_a_hit = digits_of(
        [row[name]["share_of_customer_weeks_with_a_hit"] for row in rows for name in LISTS]
    )
    lines = [
        wrap(
            "This read-out is new in this step. [Step 2B.1](customer_groups.md) sorted "
            f"every customer into one of {in_a_word(len(GROUPS))} groups, by plain rules, as "
            f"the retailer would have seen them on {day_text(FIRST_WEEK)}: the first day of "
            "the first live week. That day is the cut-off date of the groups, so a group "
            "says nothing about what a customer did in a live week. This part sorts the "
            "buyers of the live weeks by that group and asks what each list found for them."
        ),
        picture(
            "judged_lists_by_group",
            f"Dot chart with one row for each of the {in_a_word(len(GROUPS))} customer "
            "groups: the share of the buyers of the live weeks with a hit, with one dot for "
            'the best-seller list, one for the list "Buy again" and one for the ranked list',
        ),
        table(
            [
                f"Group on {day_text(FIRST_WEEK)}",
                "Buyers",
                "Share of the buyers",
                *[f"{name}: buyers with a hit" for name in LISTS],
            ],
            [
                [
                    str(row[RANKED_LIST]["customer_group"]),
                    cell(row[RANKED_LIST]["customer_weeks"], whole),
                    cell(
                        row[RANKED_LIST]["share_of_customer_weeks"],
                        lambda value: share(value, of_buyers),
                    ),
                    *[
                        cell(
                            row[name]["share_of_customer_weeks_with_a_hit"],
                            lambda value: share(value, with_a_hit),
                            nothing_to_count=row[name]["customer_weeks"] == 0,
                        )
                        for name in LISTS
                    ],
                ]
                for row in rows
            ],
        ),
        sources("judged_lists_by_group"),
    ]
    sentences = [highest_and_lowest_group(tables), groups_ahead(tables)]
    if any(sentences):
        lines.append(wrap(" ".join(sentence for sentence in sentences if sentence)))
    lines.append(
        wrap(
            f"How to read the table. The group is the one of {day_text(FIRST_WEEK)} for all "
            f"{LIVE_WEEKS} weeks, so by the last live week it is {LIVE_WEEKS - 1} weeks old. "
            "A buyer "
            "counts once for each live week in which they bought, under the same group "
            f"each time. {nothing_bought_before(tables)} The groups differ in more than "
            "their name: a group whose customers buy more products in a week has more "
            "chances of a hit. So a share of one group is set against the other lists in "
            "the same row first, and against another group with care."
        )
    )
    return "\n\n".join(lines)


def the_places(tables: Tables) -> str:
    view = as_step_4_2_reads(tables)
    rows = by_place(tables)
    to_beat = IN_A_SENTENCE[the_check(tables).list_to_beat]
    bought = digits_of([row[name]["share_that_bought_it"] for row in rows for name in LISTS])
    lines = [
        wrap(
            "The first place of a list is meant to be the best guess. This part asks, for "
            "each place of each list, how many of the buyers of the live weeks bought the "
            "product that stood there. If the order of the model is worth anything, the "
            "first place of the ranked list is bought more often than the last."
        ),
        picture(
            "judged_lists_by_place",
            f"Line chart: for each place of a list from 1 to {LIST_PLACES}, the share of the "
            "buyers of the live weeks who bought the product at that place, with one line "
            'for the best-seller list, one for the list "Buy again" and one for the ranked '
            "list",
        ),
        table(
            ["Place", *[f"{name}: buyers who bought it" for name in LISTS]],
            [
                [
                    str(int(row[RANKED_LIST]["place"])),
                    *[
                        cell(row[name]["share_that_bought_it"], lambda value: share(value, bought))
                        for name in LISTS
                    ],
                ]
                for row in rows
            ],
        ),
        sources("judged_lists_by_place"),
    ]
    sentences = [ranked_page.first_and_last_place(view)]
    more, fewer, level = ranked_page.ahead_behind_level(view, rows, "customer_weeks_that_bought_it")
    if more + fewer + level:
        sentences.append(
            "The product of the ranked list was bought by more buyers than the product at "
            f"the same place of {to_beat} at {more} of the {more + fewer + level} places "
            f"whose figures are shown, and by fewer at {fewer}."
            + (
                f" At {counted(level, 'place')} the two were bought by equally many."
                if level
                else ""
            )
        )
    if any(sentences):
        lines.append(wrap(" ".join(sentence for sentence in sentences if sentence)))
    return "\n\n".join(lines)


def the_measure(tables: Tables) -> str:
    rows = lists(tables)
    check = the_check(tables)
    figures = {name: rows[name]["map_at_12"] for name in LISTS}
    lines = [
        wrap(
            "H&M published the data for a competition on Kaggle, which judged lists of "
            f'{in_a_word(LIST_PLACES)} products by a measure called "mean average precision '
            f'at {LIST_PLACES}". The measure also asks where on the list a hit stands: a '
            "list with its hit at the top scores higher than a list with the same hit at "
            "the bottom. [The page of step 4.1](simple_lists.md) says how it is worked out. "
            "It lies between 0 and 1."
        )
    ]
    if all(figure is not None for figure in figures.values()):
        ranked, to_beat = figures[RANKED_LIST], figures[check.list_to_beat]
        how = (
            "the same as"
            if close(ranked, to_beat)
            else "higher than"
            if ranked > to_beat
            else "lower than"
        )
        lines.append(
            wrap(
                f"Over the {LIVE_WEEKS} live weeks together the measure is "
                f"{decimal(figures[RANKED_LIST], DIGITS_OF_THE_MEASURE)} for the ranked list, "
                f'{decimal(figures[BUY_AGAIN], DIGITS_OF_THE_MEASURE)} for "Buy again" and '
                f"{decimal(figures[BEST_SELLERS], DIGITS_OF_THE_MEASURE)} for the best-seller "
                f"list. The value of the ranked list is {how} that of "
                f"{IN_A_SENTENCE[check.list_to_beat]}."
            )
        )
    lines.append(
        wrap(
            "These values cannot be set next to the leaderboard of the competition. The "
            "competition judged lists for one week that the published data does not hold: "
            "the seven days after its last day. The live weeks are the last "
            f"{LIVE_WEEKS} weeks that the data does hold, so they are as close to that week "
            "as this data comes, and still they are other weeks. The measure is shown "
            "because it is the one that people who know the competition will ask for. The "
            "check of this page does not use it."
        )
    )
    lines.append(sources("judged_lists", "judged_lists_weekly"))
    return "\n\n".join(lines)


def buyers_of_the_weeks_of_the_model(tables: Tables) -> int | None:
    """The buyers of the weeks of the model, as step 4.1 counted them."""
    saved = weeks_of_step_4_1(tables)
    if any(week not in saved for week in WEEKS_OF_THE_MODEL):
        return None
    return added_up([saved[week][BUY_AGAIN]["buying_customers"] for week in WEEKS_OF_THE_MODEL])


def bought_in_the_weeks_of_the_model(tables: Tables) -> int | None:
    """The products that the buyers of the weeks of the model bought, as step 4.1 counted them."""
    saved = weeks_of_step_4_1(tables)
    if any(week not in saved for week in WEEKS_OF_THE_MODEL):
        return None
    return added_up([saved[week][BUY_AGAIN]["bought_products"] for week in WEEKS_OF_THE_MODEL])


def what_it_learned_from(tables: Tables) -> str:
    model = the_model(tables)
    buyers = int(model["training_customer_weeks"])
    candidates = int(model["training_candidates"])
    bought = int(model["training_candidates_bought"])
    learned = int(model["candidates_learned_from"])
    lists_made = int(model["customer_weeks_with_a_list"])
    of_the_lists = int(model["candidates_of_the_lists"])
    first = [
        f"The model is {model['model']}, with {whole(int(model['trees']))} trees. Before "
        f"the judgement it learned from the buyers of the {int(model['training_weeks'])} "
        f"weeks from {day_text(WEEKS_OF_THE_MODEL[0])} to {day_text(LAST_DAY_OF_THE_MODEL)}: "
        f"{whole(buyers)} buyers."
    ]
    if buyers:
        first.append(
            f"For them the three sources brought {whole(candidates)} candidates that passed "
            f"the filter, {decimal(candidates / buyers, 1)} for a buyer on average."
        )
    if candidates:
        first.append(
            f"{whole(bought)} of the candidates were bought in their week, which is "
            f"{not_zero(bought / candidates) if bought else share(0.0)} of them."
        )
    first.append(
        f"The model learned from {whole(learned)} candidates: every one that was bought, and "
        f"one in {in_a_word(ONE_IN)} of the others, drawn in a fixed way."
    )
    lines = [wrap(" ".join(first))]
    all_bought = bought_in_the_weeks_of_the_model(tables)
    if all_bought:
        lines.append(
            wrap(
                f"The buyers of those {int(model['training_weeks'])} weeks bought "
                f"{whole(all_bought)} products in all, as "
                "[the page of step 4.1](simple_lists.md) counted them. "
                f"{share(bought / all_bought)} of them were among the candidates. No list "
                "can show a product that is not a candidate. So however long a list was, "
                "it could not have found more than that share of the bought products in "
                "those weeks. The sources set that ceiling, and the model cannot lift it."
            )
        )
    if lists_made:
        lines.append(
            wrap(
                f"For the {int(model['list_weeks'])} live weeks the sources brought "
                f"{whole(of_the_lists)} candidates that passed the filter, for "
                f"{whole(lists_made)} buyers: "
                f"{decimal(of_the_lists / lists_made, 1)} for a buyer on average. The job "
                f"kept up to {in_a_word(LIST_PLACES)} of them for each buyer. It did not "
                "read what was bought in those weeks, so it could not count how many of "
                "these candidates were bought."
            )
        )
    lines.append(sources("judged_lists_model"))
    return "\n\n".join(lines)


# ----------------------------------------------------------------------------------------
# The example customers
# ----------------------------------------------------------------------------------------


def examples(tables: Tables) -> Rows:
    """The example customers in their order: "Customer A" first."""
    return sorted(tables["customer_examples"], key=lambda row: row["example_order"])


def lists_of_the_examples(tables: Tables) -> dict[int, Rows]:
    """The ranked list of each example customer, by the number of the example, top place first."""
    found: dict[int, Rows] = {}
    for row in sorted(tables["customer_example_lists"], key=lambda row: row["place"]):
        found.setdefault(int(row["example_order"]), []).append(row)
    return found


def groups_without_an_example(tables: Tables) -> list[str]:
    """The groups of the draw for which no customer was found."""
    found = {int(row["example_order"]) for row in tables["customer_examples"]}
    return [group for order, group in enumerate(EXAMPLE_GROUPS, start=1) if order not in found]


def an_example_without_a_hit(tables: Tables) -> str:
    """How ordinary an example without a hit is: said only if most buyers had no hit."""
    with_a_hit = lists(tables)[RANKED_LIST]["share_of_customer_weeks_with_a_hit"]
    if with_a_hit is None or with_a_hit >= 0.5:
        return ""
    return (
        f" Over the {LIVE_WEEKS} live weeks together, {share(1 - with_a_hit)} of the buyers "
        "had no hit on their ranked list. So an example without a hit is the ordinary case."
    )


def about_one_example(example: Row, their_list: Rows) -> str:
    """What the tables say about one example customer, in a few sentences."""
    label = str(example["example_label"])
    weeks_before = int(example["weeks_with_a_purchase_before"])
    products_before = int(example["products_bought_before"])
    bought = int(example["products_bought_in_the_week"])
    hits = int(example["ranked_list_hits"])
    sentences = [
        f'{label} was in the group "{example["customer_group"]}" on '
        f"{day_text(example['week_start'])}."
    ]
    if products_before == 0:
        sentences.append(
            f"They had bought nothing in the {LOOKS_BACK_WEEKS} weeks before, so no source "
            "knew anything of them, and their ranked list holds best-sellers of the week only."
        )
    else:
        sentences.append(
            f"In the {LOOKS_BACK_WEEKS} weeks before, they had bought "
            f"{counted(products_before, 'different product')}, in "
            f"{weeks_in_words(weeks_before)}."
        )
    sentences.append(f"In the week of the list they bought {counted(bought, 'product')}.")
    if hits == 0:
        sentences.append(
            "It did not stand on their ranked list."
            if bought == 1
            else "None of them stood on their ranked list."
        )
    elif hits == bought == 1:
        sentences.append("It stood on their ranked list: the last column marks it.")
    elif hits == bought:
        sentences.append(
            f"All {in_a_word(hits)} stood on their ranked list: the last column marks them."
        )
    else:
        sentences.append(
            f"{at_the_start(in_a_word(hits))} of them stood on their ranked list: the last "
            f"column marks {'it' if hits == 1 else 'them'}."
        )
    if len(their_list) < LIST_PLACES:
        sentences.append(
            f"Their list has {counted(len(their_list), 'product')}: the sources brought no "
            "more candidates that passed the filter."
        )
    return " ".join(sentences)


def list_of_an_example(their_list: Rows) -> str:
    """The ranked list of one example customer as a table, with the products by name."""
    header = ["Place", "Product", "Type", "Colour", "Where it comes from", "Bought in the week"]
    lines = [
        "| " + " | ".join(header) + " |",
        "| ---: | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in their_list:
        cells = [
            str(int(row["place"])),
            name_on_the_page(row["product_name"]),
            name_on_the_page(row["product_type"]),
            name_on_the_page(row["colour"]),
            str(row["source_name"]),
            "yes" if row["was_bought"] else "",
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def as_a_reader_sees_it(row: Row) -> tuple[str, ...]:
    """What a row of an example's list shows of its product: the name, the type, the colour.

    Markdown shows several blanks in a row as one, so they count as one here too.
    """
    return tuple(
        " ".join(name_on_the_page(row[column]).split())
        for column in ("product_name", "product_type", "colour")
    )


def examples_with_rows_that_look_the_same(tables: Tables) -> list[str]:
    """The labels of the examples whose list has two rows that show the same words."""
    their_lists = lists_of_the_examples(tables)
    found = []
    for example in examples(tables):
        their_list = their_lists.get(int(example["example_order"]), [])
        shown = [as_a_reader_sees_it(row) for row in their_list]
        if len(set(shown)) < len(shown):
            found.append(str(example["example_label"]))
    return found


def rows_that_look_the_same(tables: Tables) -> str:
    """Says why two rows of a list can look the same, where any do.

    A list shows three things of a product, and two different products can agree in all
    three. Without a word on it, a reader would take such rows for one product that stands
    on the list twice. The first reading of the real page showed that this happens, and the
    paragraph was added then: docs/decisions.md lists it under WHAT_HAPPENED.
    """
    labels = examples_with_rows_that_look_the_same(tables)
    if not labels:
        return ""
    where = "the list" if len(labels) == 1 else "the lists"
    return (
        "Some rows of a list look the same: they show the same name, type and colour group. "
        f"That is so on {where} of {in_words(labels)}. They are different products all the "
        "same. A product is one row of the products table, and that table holds more of a "
        "product than these three things, such as the pattern of the fabric. So two of its "
        "rows can agree in all three. A check at every build makes sure that no ranked list "
        "holds a product twice."
    )


def the_examples(tables: Tables) -> str:
    rows = examples(tables)
    their_lists = lists_of_the_examples(tables)
    missing = groups_without_an_example(tables)
    groups_of_the_draw = in_words(list(EXAMPLE_GROUPS))
    the_week = f"the week from {day_text(FIRST_WEEK)}, the first live week"
    if not rows:
        shown = (
            f"This part has no customer to show: nobody of the groups of the draw bought in "
            f"{the_week}."
        )
    elif len(rows) == 1:
        shown = (
            "This part shows one customer, under a neutral label, with the products of "
            f"their ranked list for {the_week}."
        )
    else:
        shown = (
            f"This part shows {in_a_word(len(rows))} customers, each under a neutral "
            f"label, with the products of their ranked list for {the_week}."
        )
    lines = [
        wrap(
            "The design of the project asks for a few example customers, so that a reader "
            "can see what a ranked list looks like. A share of buyers with a hit cannot "
            f"show that. {shown}"
        ),
        wrap(
            "**How they were picked.** One customer from each of "
            f"{in_a_word(len(EXAMPLE_GROUPS))} customer groups of "
            f"[step 2B.1](customer_groups.md): {groups_of_the_draw}. Among the buyers of "
            "that week, every customer gets a code that is worked out from their customer "
            "number and from nothing else. The customer with the lowest code of a group is "
            "its example. The draw looks at nothing that a customer bought and at nothing "
            "that a list found. So no example was picked because its list looks good."
            + an_example_without_a_hit(tables)
        ),
        wrap(
            "**What is shown, and what is not.** A label says nothing about the customer. "
            "Shown are the customer's group, three counts of what they bought, how many "
            "hits each list had, and the products of their ranked list by name, type and "
            "colour group, with where each product comes from and whether the customer "
            "bought it in that week. Not shown: a customer number or an id, anything from "
            "the customer file such as an age or a postal code, a product number, a "
            "picture, a price, a date of a purchase or a row of the purchases. These are "
            "the only public tables of the project about single customers, and the only "
            "ones that name a product. [The decisions page](decisions.md) says why they "
            "are there."
        ),
        wrap(
            "**What an example is not.** It is one customer in one week. It shows what a "
            "list looks like. It is no evidence of how good the lists are: the parts above "
            "hold that, for all buyers."
        ),
    ]
    if not rows:
        return "\n\n".join(lines)
    if missing:
        lines.append(
            wrap(
                f"No customer of the {'group' if len(missing) == 1 else 'groups'} "
                f"{in_words(missing)} bought in that week, so "
                f"{'it has' if len(missing) == 1 else 'they have'} no example."
            )
        )
    lines.append(
        table(
            [
                "Example",
                f"Group on {day_text(FIRST_WEEK)}",
                f"Weeks with a purchase in the {LOOKS_BACK_WEEKS} weeks before",
                "Different products bought in those weeks",
                "Products bought in the week of the list",
                "Of them on the best-seller list",
                'On their "Buy again" list',
                "On their ranked list",
            ],
            [
                [
                    str(row["example_label"]),
                    str(row["customer_group"]),
                    str(int(row["weeks_with_a_purchase_before"])),
                    str(int(row["products_bought_before"])),
                    str(int(row["products_bought_in_the_week"])),
                    str(int(row["best_seller_hits"])),
                    str(int(row["buy_again_hits"])),
                    str(int(row["ranked_list_hits"])),
                ]
                for row in rows
            ],
            words=2,
        )
    )
    lines.append(sources("customer_examples"))
    follow = "The lists follow, one for each example." if len(rows) > 1 else "The list follows."
    lines.append(
        wrap(
            f'{follow} "Where it comes from" is the source '
            'of the product, by the rule of the part on the sources above: "Bought before" '
            f"says that the customer bought the product at some time in the {OWN_WEEKS} "
            'weeks before the week. "Bought in the week" marks a hit.'
        )
    )
    look_the_same = rows_that_look_the_same(tables)
    if look_the_same:
        lines.append(wrap(look_the_same))
    for row in rows:
        their_list = their_lists.get(int(row["example_order"]), [])
        lines.append(f"### {row['example_label']}")
        lines.append(wrap(about_one_example(row, their_list)))
        if their_list:
            lines.append(list_of_an_example(their_list))
    lines.append(sources("customer_example_lists"))
    return "\n\n".join(lines)


# ----------------------------------------------------------------------------------------
# What the page cannot say, and what comes next
# ----------------------------------------------------------------------------------------


def time_without_channel_1(tables: Tables) -> list:
    """Each run of weeks in which nothing was sold through sales channel 1, in all the data."""
    all_weeks = sorted(tables["kpi_weekly"], key=lambda week: week["week_start"])
    return charts.weeks_without_channel_1(all_weeks)


def no_ordinary_weeks(tables: Tables) -> str:
    """What the time without sales through channel 1 means for the model and for the lists."""
    runs = time_without_channel_1(tables)
    learned = ranked_page.weeks_inside(WEEKS_OF_THE_MODEL, runs)
    # The pairs of a week are counted on the days of the 13 weeks before it.
    reached = [
        week
        for week in THE_WEEKS
        if any(
            start < week and end >= week - timedelta(weeks=TOGETHER_WEEKS) for start, end in runs
        )
    ]
    judged = ranked_page.weeks_inside(THE_WEEKS, runs)
    if not learned and not reached and not judged:
        return ""
    stretches = in_words([f"from {day_text(start)} to {day_text(end)}" for start, end in runs])
    sentences = [
        "**How the lists do in an ordinary year.** The live weeks are "
        f"{LIVE_WEEKS} weeks of one summer. Nothing was sold through sales channel 1 "
        f"{stretches}."
    ]
    if judged:
        some = at_the_start(ranked_page.some_of_the_weeks(judged, THE_WEEKS))
        sentences.append(
            f"{some} of the {LIVE_WEEKS} live weeks {'lies' if len(judged) == 1 else 'lie'} "
            "in that time."
        )
    if learned:
        some = at_the_start(ranked_page.some_of_the_weeks(learned, WEEKS_OF_THE_MODEL))
        sentences.append(
            f"{some} of the {len(WEEKS_OF_THE_MODEL)} weeks that the model learned from "
            f"{'lies' if len(learned) == 1 else 'lie'} in that time."
        )
    if reached:
        some = ranked_page.some_of_the_weeks(reached, THE_WEEKS)
        sentences.append(
            f'The pairs of "Bought together" are counted over the {TOGETHER_WEEKS} weeks '
            f"before a week, and for {some} of the {LIVE_WEEKS} live weeks a part of those "
            f"{TOGETHER_WEEKS} weeks falls into that time."
        )
    sentences.append("[The findings page](findings.md) shows how unusual that year was.")
    return " ".join(sentences)


def cannot_say(tables: Tables) -> str:
    about_the_year = no_ordinary_weeks(tables)
    return bullets(
        [
            "**Whether a list makes anybody buy.** A hit is not an effect. Nobody was shown "
            "a list, so a hit says that the list named a product that the customer bought, "
            "not that showing it would have made them buy. That needs a test in which some "
            "customers see a list and others do not.",
            "**Anything about customers who did not buy.** Only buyers get a list here and "
            "only buyers are judged, and the model learned from buyers only. So no share on "
            "this page is a share of all customers.",
            about_the_year
            or f"**How the lists do in an ordinary year.** The live weeks are {LIVE_WEEKS} "
            "weeks of one summer, in a year that was no ordinary one. "
            "[The findings page](findings.md) shows how unusual that year was.",
            "**How the lists do on weeks that nothing was known of.** No list of products "
            "had been tried on the live weeks, but who bought in them had been looked at "
            "in earlier steps, and this step was designed by somebody who knew that. The "
            "rules were fixed before any list was made, and that is the guard there is.",
            "**How a list would do that is kept up to date.** The model learned once, "
            "before the live weeks. By the last live week it had learned nothing from the "
            f"{LIVE_WEEKS - 1} weeks before, and the customer group of a buyer was "
            f"{LIVE_WEEKS - 1} weeks old.",
            "**How likely a customer is to buy a product.** The number of the model is an "
            "order of a customer's candidates and not a chance.",
            "**That two products were bought in one basket.** The data has no order number. "
            '"Bought together" means bought by the same customer on the same day.',
            "**Whether a product could still be bought, or was sent back.** The data holds "
            "no stock and no returns. It holds purchases only, never what a customer "
            "looked at.",
            "**Anything about customers from the examples.** An example is one customer in "
            "one week, picked by a draw. Every other figure of the page is a total over "
            "many buyers.",
        ]
    )


def can_change() -> str:
    points = bullets(
        [
            "**What the model learns from before the judgement.** The owner chose all "
            f"{len(WEEKS_OF_THE_MODEL)} weeks before the live weeks. The other way was the "
            "model of the first look as it was.",
            "**Who gets a list.** Every customer who bought in the week. It could be every "
            "customer.",
            "**Which read-out is the main one.** The share of the buyers with a hit. It "
            "could be the share of the bought products that stood on the list.",
            "**The customer groups of the new read-out.** They are the groups of step "
            f"2B.1, as of {day_text(FIRST_WEEK)}.",
            "**Everything about the example customers.** How many there are, which groups "
            "they come from, how they are drawn and what is shown of them. Less can be "
            "shown at any time.",
            "**The rules of the lists themselves.** They are those of steps 4.1 and 4.2, "
            "and the pages of those steps say what the owner can change there.",
        ]
    )
    after = wrap(
        "Each change is a new run with new figures. It is written down on "
        "[the decisions page](decisions.md) before its result is looked at."
    )
    return f"{points}\n\n{after}"


def comes_next() -> str:
    return wrap(
        "Stage 4 ends with this step. [The walkthrough of stage 4](walkthroughs/stage_4.md) "
        "sums up its three steps. Stage 3, the question of who really needs a discount, is "
        "on hold: the owner of the project decided that the product suggestions come first "
        "and the discount part later. What is built next is the owner's choice."
    )


def how_made(tables: Tables, run: str) -> str:
    folder = JUDGED_LISTS.folder.as_posix()
    model = the_model(tables)
    return bullets(
        [
            "A job in Python makes the ranked lists of the live weeks: `python -m "
            "retail.replay.live_lists`. Its whole program is "
            "[live_lists.py](../src/retail/replay/live_lists.py). It calls the program of "
            "step 4.2 with other weeks and changes none of its files. The job writes three "
            "tables into the dataset `ml`. `replay_recommendations` holds the "
            f"{in_a_word(LIST_PLACES)} products of each buyer of each live week. That table "
            "is about single customers, so nothing public reads it.",
            f"The job ran with {model['version_of_lightgbm']} and {model['version_of_numpy']}. "
            "Its seed is fixed and its inputs are whole numbers, so the same purchases give "
            "the same lists on every run. A short code is worked out from all lists "
            f"together: `{model['lists_fingerprint']}`. A later run that gives another "
            "code has made other lists.",
            "The job never reads what was bought in the week of a list, and it counts no "
            "hit. dbt makes the two simple lists of the live weeks and compares all three "
            "with the purchases afterwards, inside its queries (the files of "
            "[dbt/models/intermediate](../dbt/models/intermediate) whose names start with "
            "`int_judged`). No table of hits is stored.",
            "dbt then builds ten small result tables in the dataset `reporting`. Eight hold "
            "totals only: the SQL is in [dbt/models/reporting](../dbt/models/reporting), in "
            "the files whose names start with `judged_lists`. Two show the example "
            "customers: `customer_examples` and `customer_example_lists`.",
            "Fifteen checks run at every build. Twelve do for the live weeks what the "
            "checks of steps 4.1 and 4.2 do for their weeks: every buyer has exactly one "
            "list of each kind, a list holds different products that were on sale and come "
            "from the three sources, the hits are counted again by the day, and the model "
            "has learned from earlier weeks only. One counts the table by customer group a "
            "second time. One does the draw of the examples a second time. And one makes "
            "sure that every product has a name that can be shown.",
            "Tests on made-up customers work the whole job out a second time in plain "
            "Python, and make sure that no list changes when the purchases from the first "
            "day of its week on are changed "
            "([tests/test_judged_lists.py](../tests/test_judged_lists.py)).",
            f'The job "Build the tables" runs all of this on the full data. The job "Print '
            f'the answers" then prints the result tables: [this run]({REPOSITORY}/actions/'
            f"runs/{run}). It prints totals, with no count of 1 to {SMALLEST_GROUP - 1} "
            "customers, and the two tables of the examples. It lets a product be named in "
            "a table of examples only, and such a table needs a neutral label in every row.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            f"fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.judged_page` draws the charts and writes this "
            "page from the saved tables. A test writes the page once more and compares, so "
            "the page and the tables cannot drift apart.",
        ]
    )


# ----------------------------------------------------------------------------------------
# What has to be true of the tables before the page is written
# ----------------------------------------------------------------------------------------


def check_the_weeks(tables: Tables) -> None:
    """Stop unless the weekly table fits the other tables, the sales and the replay."""
    the_weeks = weeks(tables)
    holds(
        all(set(week) == set(LISTS) for week in the_weeks),
        "Every live week has one row for each list.",
    )
    holds(
        [week[RANKED_LIST]["week_start"] for week in the_weeks] == list(THE_WEEKS),
        f"The weeks of the lists are the {LIVE_WEEKS} live weeks.",
    )
    sales = {week["week_start"]: week for week in tables["kpi_weekly"]}
    replay = {week["week_start"]: week for week in tables["replay_weekly"]}
    for week in the_weeks:
        ranked = week[RANKED_LIST]
        start = ranked["week_start"]
        what = f"the week from {day_text(start)}"
        for name in LISTS:
            row = week[name]
            holds(row["last_day"] == start + timedelta(days=6), f"A week has seven days: {what}.")
            for column in ("buying_customers", "bought_products"):
                holds(
                    row[column] == ranked[column],
                    f"All three lists have the same buyers in {what}.",
                )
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
        holds(start in sales, f"The weekly sales know {what}.")
        holds(start in replay, f"The replay of step 2.3 knows {what}.")
        buyers = ranked["buying_customers"]
        if buyers is not None and sales[start]["buying_customers"] is not None:
            holds(
                buyers == sales[start]["buying_customers"],
                f"The buyers are the buyers of the weekly sales in {what}.",
            )
        if buyers is not None and replay[start]["buying_customers"] is not None:
            holds(
                buyers == replay[start]["buying_customers"],
                f"The buyers are the buyers that the replay of step 2.3 counted in {what}.",
            )
    # The weeks add up to the row of each list, wherever no week is left empty.
    to_beat = the_check(tables).list_to_beat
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
                    f"The live weeks add up to all weeks together: {of_the_list} of {name}.",
                )
        if name == to_beat:
            continue
        hits = [
            (week[name]["customers_with_a_hit"], week[to_beat]["customers_with_a_hit"])
            for week in the_weeks
        ]
        if all(mine is not None and theirs is not None for mine, theirs in hits):
            holds(
                sum(1 for mine, theirs in hits if mine > theirs)
                == total["weeks_ahead_of_the_list_to_beat"],
                f"The weeks in which a list is ahead are counted from the live weeks: {name}.",
            )


def check_the_numbers(tables: Tables) -> None:
    """Stop unless the table by the number of own products fits the others."""
    rows = by_own_products(tables)
    holds(
        all(set(row) == set(LISTS) for row in rows)
        and [row[RANKED_LIST]["own_products_on_the_list"] for row in rows]
        == list(range(MOST_OWN_PRODUCTS + 1)),
        "The buyers of the live weeks are sorted by 0 to 12 own products, with one row for "
        "each list.",
    )
    for row in rows:
        ranked = row[RANKED_LIST]
        what = f"{name_of_a_number(int(ranked['own_products_on_the_list']))} own products"
        for name in LISTS:
            for column in ("customer_weeks", "share_of_customer_weeks", "bought_products"):
                holds(
                    row[name][column] == ranked[column],
                    f"All three lists have the same buyers in the live weeks: {what}.",
                )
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
    # A buyer without an own product has the week's best-sellers on all three lists. The
    # ranked list may hold them in another order, so only its measure may differ.
    nothing_known_of = rows[0]
    for name in (BUY_AGAIN, RANKED_LIST):
        for column in ("customer_weeks_with_a_hit", "bought_products_on_the_list"):
            holds(
                nothing_known_of[BEST_SELLERS][column] == nothing_known_of[name][column],
                "For buyers of the live weeks without an own product every list holds the "
                f"best-sellers: {column} of {name}.",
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
                    "The numbers of own products add up to all buyers of the live weeks: "
                    f"{column} of {name}.",
                )
    # The buyers with an own product are the buyers who had a score in the replay of
    # step 2.3: both mean a purchase in the 52 weeks before the week.
    scored = [week for week in tables["replay_weekly"] if week["week_start"] in THE_WEEKS]
    holds(len(scored) == LIVE_WEEKS, "The table of the replay knows every live week.")
    with_a_score = added_up([week["scored_customers_who_bought"] for week in scored])
    without_one = added_up([week["buying_customers_not_scored"] for week in scored])
    with_own = added_up([row[RANKED_LIST]["customer_weeks"] for row in rows[1:]])
    without_own = rows[0][RANKED_LIST]["customer_weeks"]
    if with_a_score is not None and with_own is not None:
        holds(
            with_a_score == with_own,
            "The buyers with an own product are the buyers with a score of the replay.",
        )
    if without_one is not None and without_own is not None:
        holds(
            without_one == without_own,
            "The buyers without an own product are the buyers without a score of the replay.",
        )


def check_the_groups(tables: Tables) -> None:
    """Stop unless the table by customer group fits the others and the groups of step 2B.1."""
    rows = by_group(tables)
    holds(
        all(set(row) == set(LISTS) for row in rows)
        and [str(row[RANKED_LIST]["customer_group"]) for row in rows] == list(GROUPS)
        and [row[RANKED_LIST]["group_order"] for row in rows] == list(range(1, len(GROUPS) + 1)),
        "The buyers of the live weeks are sorted by the customer groups of step 2B.1, in "
        "their order, with one row for each list.",
    )
    of_step_2b_1 = {str(row["customer_group"]): row for row in tables["customer_groups"]}
    holds(
        set(of_step_2b_1) == set(GROUPS),
        "The table of step 2B.1 has the same customer groups.",
    )
    for row in rows:
        ranked = row[RANKED_LIST]
        group = str(ranked["customer_group"])
        what = f"the group {group}"
        for name in LISTS:
            holds(
                str(row[name]["customer_group"]) == group,
                f"A number of a group has one name: {what}.",
            )
            for column in ("customer_weeks", "share_of_customer_weeks", "bought_products"):
                holds(
                    row[name][column] == ranked[column],
                    f"All three lists have the same buyers in a customer group: {what}.",
                )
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
        # A customer who bought in the live weeks is a buyer in one to twelve of them.
        buyers = ranked["customer_weeks"]
        customers = of_step_2b_1[group]["customers_who_bought_afterwards"]
        if buyers is not None and customers is not None:
            holds(
                customers <= buyers <= LIVE_WEEKS * customers,
                "The buyers of a customer group fit the customers of the group who bought "
                f"in the live weeks, as step 2B.1 counted them: {what}.",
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
                    "The customer groups add up to all buyers of the live weeks: "
                    f"{column} of {name}.",
                )


def check_the_model(tables: Tables) -> None:
    """Stop unless the row about the model fits the rules and the other tables."""
    holds(len(tables["judged_lists_model"]) == 1, "The table about the model has one row.")
    model = the_model(tables)
    holds(model["trees"] == TREES, f"The model behind the live lists has {TREES} trees.")
    holds(
        model["first_training_week"] == WEEKS_OF_THE_MODEL[0]
        and model["last_training_week"] == WEEKS_OF_THE_MODEL[-1]
        and model["training_weeks"] == len(WEEKS_OF_THE_MODEL),
        f"The model learned from the {len(WEEKS_OF_THE_MODEL)} weeks before the live weeks.",
    )
    holds(
        model["first_list_week"] == THE_WEEKS[0]
        and model["last_list_week"] == THE_WEEKS[-1]
        and model["list_weeks"] == LIVE_WEEKS,
        f"The lists are made for the {LIVE_WEEKS} live weeks.",
    )
    holds(
        model["last_training_week"] < model["first_list_week"],
        "The model learned from weeks before the live weeks.",
    )
    buyers, candidates = model["training_customer_weeks"], model["training_candidates"]
    bought, learned = model["training_candidates_bought"], model["candidates_learned_from"]
    holds(
        0 <= bought <= learned <= candidates <= MOST_CANDIDATES * buyers,
        "The model behind the live lists learned from some of the candidates, and from "
        "every one that was bought.",
    )
    lists_made, of_the_lists = model["customer_weeks_with_a_list"], model["candidates_of_the_lists"]
    holds(
        0 <= of_the_lists <= MOST_CANDIDATES * lists_made,
        f"A buyer of a live week has at most {MOST_CANDIDATES} candidates.",
    )
    all_lists = lists(tables)[RANKED_LIST]["customer_weeks"]
    if all_lists is not None:
        holds(lists_made == all_lists, "Every buyer of the live weeks has a list.")
    view = as_step_4_2_reads(tables)
    on_the_lists = added_up([count for count, _ in ranked_page.of_the_sources(view).values()])
    if on_the_lists is not None:
        holds(
            on_the_lists <= of_the_lists,
            "Every product on a list of a live week is one of the candidates of the lists.",
        )
    # The buyers that the model learned from are the buyers that step 4.1 counted in those
    # weeks, and they cannot have bought more candidates than products.
    saved = weeks_of_step_4_1(tables)
    holds(
        all(week in saved for week in WEEKS_OF_THE_MODEL),
        "Step 4.1 tried its lists on every week that the model of the live lists learned from.",
    )
    counted_before = buyers_of_the_weeks_of_the_model(tables)
    if counted_before is not None:
        holds(
            buyers == counted_before,
            "The model of the live lists learned from the buyers that step 4.1 counted.",
        )
    all_bought = bought_in_the_weeks_of_the_model(tables)
    if all_bought is not None:
        holds(
            bought <= all_bought,
            "No more candidates were bought than products were bought in the weeks of the "
            "model of the live lists.",
        )


def check_the_first_look(tables: Tables) -> None:
    """Stop unless the tables of step 4.2 are the first look that the page takes them to be."""
    before = lists_of_the_first_look(tables)
    holds(set(before) == set(LISTS), "The first look of step 4.2 tried the same three lists.")
    holds(
        first_look.the_check(tables).list_to_beat == the_check(tables).list_to_beat,
        "The list to beat is the one of the first look of step 4.2.",
    )
    holds(
        max(row["last_day"] for row in tables["ranked_lists_weekly"]) < FIRST_WEEK,
        "The weeks of the first look of step 4.2 lie before the live weeks.",
    )
    holds(len(tables["ranked_lists_model"]) == 1, "The table about the first model has one row.")
    earlier, model = model_of_the_first_look(tables), the_model(tables)
    holds(
        earlier["first_training_week"] == model["first_training_week"]
        and earlier["last_training_week"] < model["last_training_week"]
        and earlier["training_weeks"] < model["training_weeks"],
        "The model of the live lists learned from the weeks of the first model and from "
        "more weeks after them.",
    )
    holds(
        earlier["model"] == model["model"] and earlier["trees"] == model["trees"],
        "The model of the live lists is of the kind of the first model.",
    )
    holds(
        sorted(str(row["input_name"]) for row in tables["ranked_lists_inputs"])
        == sorted(str(row["input_name"]) for row in tables["judged_lists_inputs"]),
        "The model of the live lists is told what the first model was told.",
    )


def check_the_examples(tables: Tables) -> None:
    """Stop unless the two tables of the example customers are what the page takes them to be."""
    rows = examples(tables)
    orders = [int(row["example_order"]) for row in rows]
    holds(
        len(set(orders)) == len(orders)
        and all(1 <= order <= len(EXAMPLE_GROUPS) for order in orders),
        f"There are at most {len(EXAMPLE_GROUPS)} example customers, each with a number of "
        "its own.",
    )
    their_lists = lists_of_the_examples(tables)
    holds(
        set(their_lists) <= set(orders),
        "Every list of an example belongs to an example customer.",
    )
    for row in rows:
        order = int(row["example_order"])
        label = EXAMPLE_LABELS[order - 1]
        holds(
            row["example_label"] == label,
            f"An example customer has the neutral label of its number: {label}.",
        )
        holds(
            row["customer_group"] == EXAMPLE_GROUPS[order - 1]
            and row["group_order"] == EXAMPLE_GROUP_ORDERS[order - 1],
            f"An example customer comes from the group of its number: {label}.",
        )
        holds(
            row["week_start"] == FIRST_WEEK,
            f"An example customer is a buyer of the first live week: {label}.",
        )
        bought = int(row["products_bought_in_the_week"])
        holds(bought >= 1, f"An example customer bought in the week of the list: {label}.")
        for column in ("best_seller_hits", "buy_again_hits", "ranked_list_hits"):
            holds(
                0 <= int(row[column]) <= min(bought, LIST_PLACES),
                f"An example has no more hits than products bought or places: {label}.",
            )
        # What the customer bought before fits the rule of the group, as far as it shows.
        weeks_before = int(row["weeks_with_a_purchase_before"])
        products_before = int(row["products_bought_before"])
        group = str(row["customer_group"])
        fits = {
            FREQUENT: weeks_before >= FREQUENT_FROM_WEEKS,
            REGULAR: REGULAR_FROM_WEEKS <= weeks_before < FREQUENT_FROM_WEEKS,
            OCCASIONAL: 1 <= weeks_before < REGULAR_FROM_WEEKS,
            GONE: weeks_before == 0,
        }.get(group, weeks_before >= 1)
        holds(
            fits and (weeks_before == 0) == (products_before == 0),
            f"What an example customer bought before fits the group: {label}.",
        )
        their_list = their_lists.get(order, [])
        holds(
            [int(place["place"]) for place in their_list] == list(range(1, len(their_list) + 1))
            and 1 <= len(their_list) <= LIST_PLACES,
            f"The list of an example has the places from 1 on without a gap: {label}.",
        )
        holds(
            all(place["example_label"] == label for place in their_list),
            f"The list of an example carries the label of the example: {label}.",
        )
        holds(
            all(
                place["source_name"] in SOURCES
                and place["source_order"] == SOURCES.index(str(place["source_name"])) + 1
                for place in their_list
            ),
            f"Every product on the list of an example has one of the three sources: {label}.",
        )
        holds(
            sum(1 for place in their_list if place["was_bought"]) == int(row["ranked_list_hits"]),
            f"The hits of an example are the products that its list marks as bought: {label}.",
        )
        own = sum(1 for place in their_list if place["source_name"] == BOUGHT_BEFORE)
        holds(
            own <= products_before,
            "No more products of an example are bought before than the customer bought "
            f"before: {label}.",
        )
        if products_before == 0:
            holds(
                all(place["source_name"] == FROM_THE_BEST_SELLERS for place in their_list)
                and row["best_seller_hits"] == row["buy_again_hits"] == row["ranked_list_hits"],
                "An example who bought nothing before has the best-sellers on every list: "
                f"{label}.",
            )


def check_the_tables(tables: Tables) -> None:
    """Stop unless the tables are what the sentences of the page take them to be."""
    # Four tables are read exactly as step 4.2 reads its own, so its checks do for them.
    view = as_step_4_2_reads(tables)
    ranked_page.check_the_lists(view)
    check_the_weeks(tables)
    check_the_numbers(tables)
    check_the_groups(tables)
    ranked_page.check_the_places(view)
    ranked_page.check_the_sources(view)
    ranked_page.check_the_inputs(view)
    check_the_model(tables)
    check_the_first_look(tables)
    check_the_examples(tables)


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds the six sets of saved result tables."""
    check_the_tables(tables)
    to_beat = the_check(tables).list_to_beat
    blocks = [
        "# The judgement: three lists of products on the live weeks, with example customers",
        "<!-- This page is written by src/retail/reports/judged_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            "Stage 4 of the project asks what to show each customer: "
            f"{in_a_word(LIST_PLACES)} products for a customer and a week. "
            "[Step 4.1](simple_lists.md) made two lists by one rule each, the best-sellers "
            'and "Buy again". [Step 4.2](ranked_lists.md) built a third list with more '
            "effort, the ranked list, and took a first look at it on weeks that the two "
            "simple lists had been tried on before. This page is step 4.3, the judgement. "
            f"All three lists are made for the customers who bought in the {LIVE_WEEKS} "
            "live weeks, the last weeks of the data, on which no list of products had been "
            "tried."
        ),
        wrap(
            "The page asks whether the ranked list holds up there: does it still find more "
            f"buyers than {IN_A_SENTENCE[to_beat]}, the simple list that step 4.1 named as "
            "the list to beat? If it does not, the page says so. The page also shows what a "
            "ranked list looks like, for a few example customers under neutral labels."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## How the judgement was made",
        how_it_was_made(tables),
        "## What the three lists found",
        what_they_found(tables),
        f"## The check: does the ranked list still find more buyers than {IN_A_HEADING[to_beat]}?",
        the_check_in_words(tables),
        "## The live weeks next to the first look",
        next_to_the_first_look(tables),
        "## Where the products of the ranked list come from",
        where_from(tables),
        "## What the model leans on",
        the_inputs(tables),
        "## For whom the lists work",
        for_whom(tables),
        "## The lists by customer group",
        by_customer_group(tables),
        "## Which places of a list are right",
        the_places(tables),
        "## The measure of the competition",
        the_measure(tables),
        "## What the model had learned from",
        what_it_learned_from(tables),
        "## The example customers",
        the_examples(tables),
        "## What the judgement cannot say",
        cannot_say(tables),
        "## What the owner of the project can change",
        can_change(),
        "## What comes next",
        comes_next(),
        "## How this page is made",
        how_made(tables, run),
    ]
    return "\n\n".join(blocks) + "\n"


# The sets of saved tables that the page reads.
TABLE_SETS_OF_THE_PAGE = (
    BUSINESS_QUESTIONS,
    REPLAY,
    CUSTOMER_GROUPS,
    SIMPLE_LISTS,
    RANKED_LISTS,
    JUDGED_LISTS,
)


def saved_tables() -> tuple[Tables, str]:
    """The six sets of saved result tables together, and the run they come from."""
    tables: Tables = {}
    runs = set()
    for table_set in TABLE_SETS_OF_THE_PAGE:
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
    drawn = judged_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {judged_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
