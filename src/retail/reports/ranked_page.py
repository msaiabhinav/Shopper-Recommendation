"""Write the page of step 4.2: a ranked list of products, set against two simple lists.

    uv run python -m retail.reports.ranked_page

draws the charts (ranked_charts.py) and writes docs/ranked_lists.md. Both are made from the
saved result tables in reports/ranked_lists, reports/simple_lists,
reports/business_questions and reports/target_and_features (collect_answers.py), and from
nothing else.

The rules are not made here. The three sources, what the model is told, its settings, the
weeks, what the page reads out and the check were written down in docs/decisions.md, in
ranked_lists.py and in src/retail/recommend/plan.py before any ranked list was made from
the real data. This file reads the result off the tables by those rules and puts it into
plain words. The check is worked out in one place, the function "the_check" of
ranked_lists.py.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "more" or "highest". Each such claim is either tested against
the tables before the sentence is written (the function "holds" of findings.py), or the
sentence is chosen by what the tables say. This file was written before the tables had been
printed, so it has a sentence for either outcome of the check: the page can say that the
ranked list finds more buyers than the list to beat and it can say that it does not, and
the tables decide which.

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
from datetime import date, timedelta
from pathlib import Path

from retail.recommend.plan import (
    ONE_IN,
    OWN_PRODUCTS_AT_MOST,
    OWN_WEEKS,
    TOGETHER_PRODUCTS_AT_MOST,
    TOGETHER_WEEKS,
    TREES,
    WEEKS_TO_WIN,
)
from retail.reports import charts, ranked_charts
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    RANKED_LISTS,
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
    may_be_written,
    not_zero,
    two_shares,
    weeks_in_words,
)
from retail.reports.markdown_page import in_a_word
from retail.reports.ranked_charts import (
    FIRST_LIVE_DAY,
    FIRST_WEEK,
    LAST_DAY,
    LAST_DAY_OF_THE_MODEL,
    NAME_OF_AN_INPUT,
    THE_WEEKS,
    WEEKS_OF_THE_MODEL,
    by_own_products,
    by_place,
    by_source,
    inputs,
    lists,
    weeks,
)
from retail.reports.ranked_lists import (
    BOUGHT_BEFORE,
    BOUGHT_TOGETHER,
    FROM_THE_BEST_SELLERS,
    LIST_WEEKS,
    LISTS,
    RANKED_LIST,
    RULES,
    SOURCES,
    STAGES,
    WEEKS_TO_LEARN_FROM,
    RankedCheck,
    the_check,
)
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN, LIST_PLACES

PAGE = Path("docs/ranked_lists.md")
# The commit that holds the rules of this step and the code that carries them out. It was
# pushed before a ranked list was made from real data.
RULES_COMMIT = "3b9b9ab97d7de0ceb33c3022a2fa4ccbf238034e"
# The run of GitHub's checks in which the lists were first made from real data: on the
# sample, a tenth of the customers. Its log shows counts only, the check of the result
# tables prints no number, and nobody looked at the tables of the sample.
FIRST_TRIAL = "52201931089"
# The run of "Build the tables" in which the lists were made from the full data.
FIRST_BUILD = "52203931645"
# The commits between the rules and that run, each with what it changed. None changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The commit that holds the code of this page, with a sentence for either outcome of the
# check. A commit cannot name itself, so the name is filled in afterwards, and the paragraph
# that needs it is written only once it is there.
PAGE_CODE_COMMIT = "8babc3001ecee69e2d929461c140cdcccc6a3731"
# The heading on the decisions page under which everything is listed that was changed on
# this page after the result was known. A test makes sure that the heading is there.
WHAT_HAPPENED = "What happened when the ranked lists were made"

# How a sentence names each of the three lists.
IN_A_SENTENCE = {
    BEST_SELLERS: "the best-seller list",
    BUY_AGAIN: '"Buy again"',
    RANKED_LIST: "the ranked list",
}
# How a sentence says that a product stood on a buyer's list of each kind.
OF_THEIR_LIST = {
    BEST_SELLERS: "of the best-seller list",
    BUY_AGAIN: 'of their "Buy again" list',
    RANKED_LIST: "of their ranked list",
}
# How the heading of the check names the list to beat.
IN_A_HEADING = {BEST_SELLERS: "the best-sellers", BUY_AGAIN: '"Buy again"'}
# The most candidates that the three sources can bring for one customer and one week.
MOST_CANDIDATES = OWN_PRODUCTS_AT_MOST + TOGETHER_PRODUCTS_AT_MOST + LIST_PLACES
# How a sentence names the products of each source of the ranked list.
OF_A_SOURCE = {
    BOUGHT_BEFORE: "products that the customer had bought before",
    BOUGHT_TOGETHER: 'products from "Bought together"',
    FROM_THE_BEST_SELLERS: "best-sellers that the customer had not bought",
}

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{ranked_charts.FOLDER.as_posix()}/{name}.png)"


def written_apart(shares: Sequence[float]) -> list[str]:
    """Shares that are set next to each other, written so that different ones read differently."""
    digits = digits_that_tell_apart(sorted(shares))
    return [share(value, digits) for value in shares]


def counted(count: int, what: str) -> str:
    """A count with what is counted: "1 row", "3 rows"."""
    return f"{count} {what}" if count == 1 else f"{count} {what}s"


def the_two_counts(check: RankedCheck) -> tuple[int, int] | None:
    """The buyers with a hit of the ranked list and of the list to beat, if both are shown."""
    if check.ranked_found is None or check.to_beat_found is None:
        return None
    return check.ranked_found, check.to_beat_found


def the_model(tables: Tables) -> Row:
    """The one row of the table about the model."""
    return tables["ranked_lists_model"][0]


def weeks_of_step_4_1(tables: Tables) -> dict[object, dict[str, Row]]:
    """The weekly rows of the two simple lists as step 4.1 saved them, by week and list."""
    found: dict[object, dict[str, Row]] = {}
    for row in tables["simple_lists_weekly"]:
        found.setdefault(row["week_start"], {})[str(row["list_name"])] = row
    return found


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
        f"{check.weeks} weeks."
    )
    if ranked is None or to_beat is None:
        return ahead
    ranked_text, to_beat_text = two_shares(ranked, to_beat)
    return (
        f"Over the {check.weeks} weeks together, {ranked_text} of the buyers bought at least "
        f"one product of their ranked list, and {to_beat_text} bought one "
        f"{OF_THEIR_LIST[check.list_to_beat]}. {ahead}"
    )


def why_not(check: RankedCheck) -> str:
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
            f"Over all weeks together the ranked list and {name} found equally many buyers, "
            "and the check asks for more on the side of the ranked list."
        )
    elif counts[0] < counts[1]:
        reasons.append(f"Over all weeks together the ranked list found fewer buyers than {name}.")
    if not check.ahead_in_enough_weeks:
        reasons.append(
            "The check asks for more buyers on the side of the ranked list in at least "
            f"{WEEKS_TO_WIN} of the {check.weeks} weeks."
        )
    return " ".join(reasons)


def verdict_in_words(tables: Tables) -> str:
    """The answer to the check, in bold, with the figures that it rests on."""
    check = the_check(tables)
    start = f"**{check.verdict}**, by the check that was written down in advance."
    if check.holds:
        return f"{start} {figures_of_the_check(tables)}"
    return f"{start} {figures_of_the_check(tables)} {why_not(check)}"


def what_the_answer_means(tables: Tables) -> str:
    """What follows from the answer. Both sentences were written before it was known."""
    check = the_check(tables)
    if check.holds:
        return (
            "So on these weeks the effort finds more buyers than a list that is made by one "
            "rule. That is a first look and not the judgement: the judgement is step 4.3, "
            "on the live weeks."
        )
    return (
        "So on these weeks the effort does not find more buyers than a list that is made by "
        f"one rule, and {IN_A_SENTENCE[check.list_to_beat]} stays the list to beat. Step 4.3 "
        "still tries all lists on the live weeks."
    )


def how_much_more(tables: Tables) -> str:
    """How many more buyers one list found than the other, if that may be written."""
    check = the_check(tables)
    counts = the_two_counts(check)
    if counts is None:
        return ""
    ranked, to_beat = counts
    name = IN_A_SENTENCE[check.list_to_beat]
    if ranked == to_beat:
        return f"The ranked list and {name} found equally many buyers."
    more = abs(ranked - to_beat)
    if not may_be_written(more):
        return ""
    least = min(ranked, to_beat)
    as_a_share = f", which is {not_zero(more / least)} more" if least else ""
    if ranked > to_beat:
        return f"The ranked list found {whole(more)} more buyers than {name}{as_a_share}."
    return f"{at_the_start(name)} found {whole(more)} more buyers than the ranked list{as_a_share}."


# ----------------------------------------------------------------------------------------
# The sentences of the list at the top
# ----------------------------------------------------------------------------------------


def what_the_lists_cover(tables: Tables) -> str:
    """The share of all bought products that stood on a list, for each of the three lists."""
    rows = lists(tables)
    figures = [rows[name]["share_of_bought_products_on_the_list"] for name in LISTS]
    if any(figure is None for figure in figures):
        return ""
    best, again, ranked = written_apart(figures)
    return (
        f"Of all the products that the buyers bought, {ranked} stood on their ranked list, "
        f'{again} on their "Buy again" list and {best} on the best-seller list.'
    )


def of_the_sources(tables: Tables) -> dict[str, tuple[int | None, int | None]]:
    """For each source, over all places: the products it put on a list, and those bought.

    A total is empty if the table leaves one of its parts empty.
    """
    rows = by_source(tables)
    return {
        name: (
            added_up([row[name]["customer_weeks_with_the_source"] for row in rows]),
            added_up([row[name]["customer_weeks_that_bought_it"] for row in rows]),
        )
        for name in SOURCES
    }


def products_by_source(tables: Tables) -> dict[str, float] | None:
    """Each source's share of all the products on the ranked lists, if it can be told."""
    on_the_lists = [of_the_sources(tables)[name][0] for name in SOURCES]
    if any(count is None for count in on_the_lists) or not sum(on_the_lists):
        return None
    return {
        name: count / sum(on_the_lists) for name, count in zip(SOURCES, on_the_lists, strict=True)
    }


def hits_by_source(tables: Tables) -> dict[str, float] | None:
    """Each source's share of all the hits of the ranked list, if it can be told."""
    bought = [of_the_sources(tables)[name][1] for name in SOURCES]
    if any(count is None for count in bought) or not sum(bought):
        return None
    return {name: count / sum(bought) for name, count in zip(SOURCES, bought, strict=True)}


def where_the_products_come_from(tables: Tables) -> str:
    """The share of the products on the ranked lists that each source brought."""
    parts = products_by_source(tables)
    if parts is None:
        return ""
    before, together, best = written_apart([parts[name] for name in SOURCES])
    return (
        f"Of all the products on the ranked lists, {before} were products that the customer "
        f'had bought in the {OWN_WEEKS} weeks before, {together} came from "Bought '
        f'together" and {best} were best-sellers that the customer had not bought.'
    )


def where_the_hits_come_from(tables: Tables) -> str:
    """The share of the hits of the ranked list that fell on each source."""
    parts = hits_by_source(tables)
    if parts is None:
        return ""
    before, together, best = written_apart([parts[name] for name in SOURCES])
    return (
        f"Of the hits of the ranked list, {before} were on products that the customer had "
        f'bought before, {together} on products from "Bought together" and {best} on '
        "best-sellers that the customer had not bought."
    )


def gain_of_the_groups(tables: Tables) -> list[dict[str, object]]:
    """The groups of inputs in their order, each with its inputs, its splits and its gain."""
    groups: dict[int, dict[str, object]] = {}
    for row in inputs(tables):
        group = groups.setdefault(
            int(row["group_order"]),
            {"name": str(row["group_name"]), "inputs": 0, "splits": 0, "gain": 0},
        )
        group["inputs"] += 1
        group["splits"] += int(row["splits"])
        group["gain"] += int(row["gain"])
    return [groups[order] for order in sorted(groups)]


def the_one_on_top(figures: Sequence[tuple[str, int]]) -> tuple[str, int] | None:
    """The name with the largest figure, if exactly one name has it and it is not zero."""
    largest = max(figure for _, figure in figures)
    on_top = [(name, figure) for name, figure in figures if figure == largest]
    return on_top[0] if largest > 0 and len(on_top) == 1 else None


def what_the_model_leans_on(tables: Tables) -> str:
    """The group of inputs and the single input that the model gained the most from."""
    groups = gain_of_the_groups(tables)
    all_gain = sum(int(group["gain"]) for group in groups)
    if all_gain == 0:
        return (
            "The model made no split that helped it, so it leans on no input: it gives "
            "every candidate the same number, and the lower product number decides the order."
        )
    sentences = []
    group = the_one_on_top([(str(group["name"]), int(group["gain"])) for group in groups])
    if group is not None:
        sentences.append(
            f'The model leans most on the inputs of the group "{group[0]}": '
            f"{share(group[1] / all_gain)} of what it gained came from them."
        )
    single = the_one_on_top([(str(row["input_name"]), int(row["gain"])) for row in inputs(tables)])
    if single is not None:
        sentences.append(
            f'The single input with the largest share is "{NAME_OF_AN_INPUT[single[0]]}", '
            f"with {share(single[1] / all_gain)}."
        )
    return " ".join(sentences)


def nothing_known(tables: Tables) -> str:
    """The buyers for whom all three lists hold the same products."""
    row = by_own_products(tables)[0][RANKED_LIST]
    if row["share_of_customer_weeks"] is None:
        return ""
    return (
        f"For {share(row['share_of_customer_weeks'])} of the buyers all three lists hold "
        "the same products: the best-sellers of the week. They had not bought in the "
        f"{OWN_WEEKS} weeks before, so no source knows anything of them. The ranked list "
        "can only put the best-sellers in another order for them."
    )


def a_full_list(tables: Tables) -> str:
    """The buyers with twelve or more own products, and what the three lists found for them."""
    rows = by_own_products(tables)[MOST_OWN_PRODUCTS]
    part = rows[RANKED_LIST]["share_of_customer_weeks"]
    figures = [rows[name]["share_of_customer_weeks_with_a_hit"] for name in LISTS]
    if part is None or any(figure is None for figure in figures):
        return ""
    best, again, ranked = written_apart(figures)
    return (
        f"{share(part)} of the buyers had {in_a_word(MOST_OWN_PRODUCTS)} or more products of "
        f"their own. Of them {ranked} had a hit on the ranked list, {again} on "
        f'"Buy again" and {best} on the best-seller list.'
    )


def first_and_last_place(tables: Tables) -> str:
    """How often the first and the last place of the ranked list were bought."""
    rows = by_place(tables)
    top = rows[0][RANKED_LIST]["share_that_bought_it"]
    end = rows[-1][RANKED_LIST]["share_that_bought_it"]
    if top is None or end is None:
        return ""
    top_text, end_text = two_shares(top, end)
    if top > end:
        return (
            "The first place of the ranked list was bought more often than the last one: by "
            f"{top_text} of the buyers against {end_text}."
        )
    return (
        f"The product at the first place of the ranked list was bought by {top_text} of the "
        f"buyers and the one at the last place by {end_text}."
    )


def not_unseen() -> str:
    return (
        f"The {LIST_WEEKS} weeks are not unseen weeks. Step 4.1 tried its two lists on them, "
        "and this step was designed by somebody who knew those results. The model learned "
        "from earlier weeks only, and its settings were fixed in advance. Still, what this "
        "page shows is a first look. The judgement is step 4.3, on the live weeks."
    )


def not_an_effect() -> str:
    return (
        "A hit says that a list named a product that the customer bought. It does not say "
        "that showing the list would have made them buy it: nobody was shown a list."
    )


def in_short(tables: Tables) -> str:
    check = wrap(verdict_in_words(tables), first="- ", rest="  ")
    items = [
        how_much_more(tables),
        what_the_lists_cover(tables),
        where_the_products_come_from(tables),
        where_the_hits_come_from(tables),
        what_the_model_leans_on(tables),
        nothing_known(tables),
        a_full_list(tables),
        first_and_last_place(tables),
        not_unseen(),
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
            "The three sources, what the model is told, its settings, the weeks, what the "
            "page reads out and the check were written down before any ranked list was made "
            "from the real data: on [the decisions page](decisions.md), under "
            f'"Step 4.2", and in the code of [this commit]({REPOSITORY}/commit/{RULES_COMMIT}). '
            "After that commit the lists were first made for a tenth of the customers, in "
            f"[these checks]({REPOSITORY}/actions/runs/{FIRST_TRIAL}). Their log shows counts "
            f"only, and nobody looked at the tables of that trial.{built} No rule, limit, "
            "setting, read-out or check was changed because of a result."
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


def how_it_is_made() -> str:
    more_about = {
        "Sources": f" So a customer has at most {MOST_CANDIDATES} candidates.",
        "Hydrator": (
            f" There are {len(NAME_OF_AN_INPUT)} such numbers. The part on what the model "
            "leans on lists them."
        ),
        "Filter": " The data holds no stock, so this is the nearest thing to it.",
        "Scorer": "",
        "Selector": "",
        "Side effects": "",
    }
    stages = [
        f"**{number}. {stage}.** {RULES[stage]}{more_about[stage]}"
        for number, stage in enumerate(STAGES, start=1)
    ]
    return "\n\n".join(
        [
            wrap(
                f"A list is {in_a_word(LIST_PLACES)} products for one customer and one week, "
                "as on [the page of step 4.1](simple_lists.md). A product is one row of the "
                "products table of the data: one design in one colour or pattern. A week "
                "runs from Wednesday to Tuesday. Its first day is the cut-off date of the "
                "list: a list is made from purchases before that day and from nothing after."
            ),
            wrap(
                "The two lists of step 4.1 are made by one rule each. The ranked list is "
                f"made in {in_a_word(len(STAGES))} stages, each with one job. A candidate is "
                "a product that might be shown to a customer in a week."
            ),
            bullets(stages),
            wrap(
                f"The {in_a_word(len(STAGES))} stages are a common way to lay out a system "
                "that picks a few things out of many. The layout was popularized by xAI's "
                'open-sourced "For You" algorithm '
                "([github.com/xai-org/x-algorithm](https://github.com/xai-org/x-algorithm), "
                "Apache 2.0). Only the order of the stages is taken from there. This project "
                "copies no code."
            ),
            wrap(
                "A system of this kind has to make three choices, and they are made in the "
                "open here."
            ),
            bullets(
                [
                    "**One score.** The model gives each candidate one number. It does not "
                    "give several numbers that are mixed afterwards. The data holds "
                    "purchases and nothing else, so there is one thing to predict.",
                    "**Each product on its own.** The number of a candidate does not depend "
                    "on which other products are candidates for the same customer. So a "
                    "list can be explained by its products one at a time.",
                    "**Worked out ahead.** The lists are made once for each week, and not at "
                    "the moment a customer asks. The whole project moves in weeks.",
                ]
            ),
            wrap(
                "Stages 4 and 5 speak of a chance, because a chance is what the model is "
                "asked for. This page uses that number for one thing only: to put a "
                "customer's candidates in order. As a chance it would be too high. The "
                "model learned from every candidate that was bought but from only one in "
                f"{in_a_word(ONE_IN)} of the others. So among the candidates it learned "
                "from, the bought ones are far more common than they really are."
            ),
            wrap(
                f"Who gets a list: every customer who bought in one of the {LIST_WEEKS} weeks "
                f"from {day_text(FIRST_WEEK)} to {day_text(LAST_DAY)}, and nobody else. A "
                "customer who bought in three of those weeks gets three lists, each made "
                "from what was known before its week. This page calls a customer who bought "
                "in a week a buyer of that week. Over several weeks together, a customer who "
                "bought in three of them counts as three buyers."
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
                f"The model learned from the buyers of the {WEEKS_TO_LEARN_FROM} weeks before: "
                f"from {day_text(WEEKS_OF_THE_MODEL[0])} to {day_text(LAST_DAY_OF_THE_MODEL)}. "
                "So it is tried on weeks that it has not learned from. The two simple lists "
                f"are tried on the same buyers of the same {LIST_WEEKS} weeks, by the same "
                "read-outs. Their figures are those of step 4.1 for these weeks."
            ),
            wrap(
                f"No list is made or tried on a live week here. The live weeks start on "
                f"{day_text(FIRST_LIVE_DAY)}, and they are kept for step 4.3. Who bought in "
                "them has been looked at before, on [the page of the replay](replay.md) and "
                "on [the page on the customer groups](customer_groups.md). No list of "
                "products has been tried on them."
            ),
            wrap(
                "No product is named on this page. Its tables hold totals: how many buyers, "
                "how many hits. Products appear by name in step 4.3, with example customers."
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
        sources("ranked_lists"),
    ]
    buyers = rows[RANKED_LIST]["customer_weeks"]
    products = rows[RANKED_LIST]["bought_products"]
    if buyers is not None and products is not None:
        lines.append(
            wrap(
                f"The {LIST_WEEKS} weeks had {whole(buyers)} buyers. All three lists are "
                "tried on the same buyers, so the first column is the same for all. "
                f"Together the buyers bought {whole(products)} products. A product counts "
                "once for each buyer who bought it in a week, however many pieces they "
                "bought."
            )
        )
    lines.append(
        wrap(
            '"Buyers with a hit" is the main read-out of the step: the buyers who bought at '
            f"least one of the {in_a_word(LIST_PLACES)} products of their list. The list to "
            f"beat is {IN_A_SENTENCE[check.list_to_beat]}, as step 4.1 named it. "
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
    """In how many weeks the ranked list was ahead, behind and level with the list to beat."""
    check = the_check(tables)
    name = IN_A_SENTENCE[check.list_to_beat]
    sentences = [
        f"The ranked list had more buyers with a hit than {name} in "
        f"{check.weeks_ranked_ahead} of the {check.weeks} weeks."
    ]
    pairs = [
        (
            week[RANKED_LIST]["customers_with_a_hit"],
            week[check.list_to_beat]["customers_with_a_hit"],
        )
        for week in weeks(tables)
    ]
    if all(ranked is not None and to_beat is not None for ranked, to_beat in pairs):
        behind = sum(1 for ranked, to_beat in pairs if ranked < to_beat)
        level = sum(1 for ranked, to_beat in pairs if ranked == to_beat)
        if behind:
            sentences.append(f"{at_the_start(name)} had more in {weeks_in_words(behind)}.")
        if level:
            sentences.append(f"In {weeks_in_words(level)} the two had equally many.")
    return " ".join(sentences)


def time_without_channel_1(tables: Tables) -> list[tuple[date, date]]:
    """Each run of weeks without a sale through channel 1 that reaches into the weeks of the lists.

    Such a run can start before the first week of the lists. The chart of the weeks shows
    the part of it that lies inside them.
    """
    all_weeks = sorted(tables["kpi_weekly"], key=lambda week: week["week_start"])
    return [
        (start, end)
        for start, end in charts.weeks_without_channel_1(all_weeks)
        if start <= LAST_DAY and end >= FIRST_WEEK
    ]


def weeks_inside(the_weeks: Sequence[date], runs: Sequence[tuple[date, date]]) -> list[date]:
    """The weeks that lie in a time without a sale through channel 1."""
    return [
        week
        for week in the_weeks
        if any(start <= week and week + timedelta(days=6) <= end for start, end in runs)
    ]


def some_of_the_weeks(inside: Sequence[date], the_weeks: Sequence[date]) -> str:
    """How a sentence names some of a row of weeks: "the first three", "the last two", "three"."""
    count = len(inside)
    if count == len(the_weeks):
        return "all"
    number = in_a_word(count)
    if list(inside) == list(the_weeks[:count]):
        return "the first" if count == 1 else f"the first {number}"
    if list(inside) == list(the_weeks[-count:]):
        return "the last" if count == 1 else f"the last {number}"
    return number


def without_channel_1(tables: Tables) -> str:
    """When nothing was sold through channel 1, and which weeks of the lists lie in that time."""
    runs = time_without_channel_1(tables)
    inside = weeks_inside(THE_WEEKS, runs)
    if not inside:
        return ""
    stretches = in_words([f"from {day_text(start)} to {day_text(end)}" for start, end in runs])
    some = at_the_start(some_of_the_weeks(inside, THE_WEEKS))
    return (
        f"Nothing was sold through sales channel 1 {stretches}. {some} of the {LIST_WEEKS} "
        f"weeks {'lies' if len(inside) == 1 else 'lie'} in that time"
    )


def channel_1_in_words(tables: Tables) -> str:
    """The weeks of the lists in which nothing was sold through sales channel 1."""
    start = without_channel_1(tables)
    if not start:
        return ""
    return (
        f"{start}: the grey band in the chart. The buyers of that time bought through the "
        "other channel only, and the lists are tried on them as on all other buyers."
    )


def no_ordinary_weeks(tables: Tables) -> str:
    """What the time without sales through channel 1 means for the lists and for the model."""
    start = without_channel_1(tables)
    if not start:
        return ""
    runs = time_without_channel_1(tables)
    learned = weeks_inside(WEEKS_OF_THE_MODEL, runs)
    also = (
        f", and so {'does' if len(learned) == 1 else 'do'} "
        f"{some_of_the_weeks(learned, WEEKS_OF_THE_MODEL)} of the {WEEKS_TO_LEARN_FROM} weeks "
        "that the model learned from"
        if learned
        else ""
    )
    sentences = [
        f"**How the lists do in ordinary weeks.** {start}{also}. The buyers of that time "
        "bought through the other channel only."
    ]
    # The pairs of a week are counted on the days of the 13 weeks before it.
    reached = [
        week
        for week in THE_WEEKS
        if any(
            start_of_run < week and end >= week - timedelta(weeks=TOGETHER_WEEKS)
            for start_of_run, end in runs
        )
    ]
    if reached:
        which = "every one" if len(reached) == LIST_WEEKS else in_a_word(len(reached))
        sentences.append(
            f'The pairs of "Bought together" are counted over the {TOGETHER_WEEKS} weeks '
            f"before a week, and for {which} of the {LIST_WEEKS} weeks a part of those "
            f"{TOGETHER_WEEKS} weeks falls into that time."
        )
    sentences.append("[The findings page](findings.md) shows how unusual those weeks were.")
    return " ".join(sentences)


def the_check_in_words(tables: Tables) -> str:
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
            f"Part one: over the {check.weeks} weeks together, the ranked list found "
            f"{whole(ranked)} buyers and {name} {whole(to_beat)}. That is {how} {name}, so "
            f"part one {so}."
        )
    part_two = (
        f"Part two: the ranked list had more buyers with a hit in {check.weeks_ranked_ahead} "
        f"of the {check.weeks} weeks, and the check asks for at least {WEEKS_TO_WIN}. "
        f"So part two {'holds' if check.ahead_in_enough_weeks else 'does not hold'}."
    )
    lines = [
        wrap(
            "The question behind the check: is the ranked list worth its effort? It is if it "
            f"finds more buyers than {name}, the simple list that step 4.1 named as the "
            "list to beat. Two things have to hold, and both were fixed before any ranked "
            "list was made."
        ),
        bullets(
            [
                f"Over the {LIST_WEEKS} weeks together, more buyers bought at least one "
                f"product of their ranked list than {OF_THEIR_LIST[check.list_to_beat]}.",
                f"The same is true in at least {WEEKS_TO_WIN} of the {LIST_WEEKS} single "
                "weeks. This keeps a few strong weeks from deciding the answer alone.",
            ]
        ),
        wrap(f"{part_one} {part_two}"),
        wrap(f"**{check.verdict}.** {what_the_answer_means(tables)}"),
        picture(
            "three_lists_by_week",
            "Line chart: for each of the weeks, the share of the buyers who bought at least "
            "one product of their list, with one line for the best-seller list, one for the "
            'list "Buy again" and one for the ranked list',
        ),
        sources("ranked_lists_weekly"),
    ]
    about_the_weeks = [
        the_weeks_in_words(tables),
        highest_and_lowest_week(tables, RANKED_LIST),
        highest_and_lowest_week(tables, check.list_to_beat),
        channel_1_in_words(tables),
    ]
    lines.append(wrap(" ".join(sentence for sentence in about_the_weeks if sentence)))
    return "\n\n".join(lines)


def how_often_a_source_is_right(tables: Tables) -> str:
    """Of the products that each source put on a list: the share that was bought."""
    totals = of_the_sources(tables)
    rates = [divided(totals[name][1], totals[name][0]) for name in SOURCES]
    if any(rate is None for rate in rates):
        return ""
    before, together, best = written_apart(rates)
    return (
        f"Of the products on the ranked lists that the customer had bought before, {before} "
        f'were bought in the week. Of those from "Bought together" it was {together}, and '
        f"of the best-sellers that the customer had not bought {best}."
    )


def the_new_source(tables: Tables) -> str:
    """What "Bought together" adds: the products that neither simple list could have shown."""
    on_the_lists, _ = of_the_sources(tables)[BOUGHT_TOGETHER]
    what_it_holds = (
        '"Bought together" holds exactly the products that neither simple list could have '
        "shown: the customer had not bought them, and they were no best-sellers."
    )
    if on_the_lists is None:
        return what_it_holds
    if on_the_lists == 0:
        return (
            f"{what_it_holds} No ranked list of these weeks held such a product. So every "
            "ranked list held products that a simple list could have shown, in an order of "
            "its own."
        )
    products, hits = products_by_source(tables), hits_by_source(tables)
    if products is None or hits is None:
        return what_it_holds
    return (
        f"{what_it_holds} They are {not_zero(products[BOUGHT_TOGETHER])} of the products on "
        f"the ranked lists and {share(hits[BOUGHT_TOGETHER])} of its hits."
    )


def lists_are_full(tables: Tables) -> bool | None:
    """True if every ranked list holds a product at every place. Nothing if a count is not shown."""
    all_lists = lists(tables)[RANKED_LIST]["customer_weeks"]
    filled = [
        added_up([row[name]["customer_weeks_with_the_source"] for name in SOURCES])
        for row in by_source(tables)
    ]
    if all_lists is None or any(count is None for count in filled):
        return None
    return all(count == all_lists for count in filled)


def table_by_source(tables: Tables, column: str) -> str:
    """A table with one row for each place of the ranked list and one column for each source."""
    rows = by_source(tables)
    digits = digits_of([row[name][column] for row in rows for name in SOURCES])
    # A share of the products of a source says nothing where the source has no product.
    of_the_source = column == "share_that_bought_it"
    return table(
        ["Place", *SOURCES],
        [
            [
                str(int(row[BOUGHT_BEFORE]["place"])),
                *[
                    cell(
                        row[name][column],
                        lambda value: share(value, digits),
                        nothing_to_count=of_the_source
                        and row[name]["customer_weeks_with_the_source"] == 0,
                    )
                    for name in SOURCES
                ],
            ]
            for row in rows
        ],
    )


def where_from(tables: Tables) -> str:
    rows = by_source(tables)
    lines = [
        wrap(
            "Three sources bring the candidates, and the model decides which of them stand "
            "on the list. This part asks where the product at each place of a ranked list "
            "comes from. A product can come from several sources at once, so one rule gives "
            f'it one. "Bought before": the customer bought it in the {OWN_WEEKS} weeks '
            'before the week. If not, "Best-sellers": it is one of the '
            f'{in_a_word(LIST_PLACES)} best-sellers of the week. If neither, "Bought '
            f'together": other customers bought it in the {TOGETHER_WEEKS} weeks before, on '
            "the same day as a product that this customer bought."
        ),
        picture(
            "sources_by_place",
            "Three small line charts side by side, one for each source of the ranked list: "
            f"for each place of the list from 1 to {LIST_PLACES}, the share of the ranked "
            "lists whose product at that place comes from the source",
        ),
        wrap(
            "The same figures as a table: for each place, the share of the ranked lists "
            "whose product at that place comes from each source."
        ),
        table_by_source(tables, "share_of_customer_weeks"),
        sources("ranked_lists_by_source"),
    ]
    full = lists_are_full(tables)
    about_the_lists = [
        ""
        if full is None
        else f"Every ranked list of these weeks holds {in_a_word(LIST_PLACES)} products, so "
        "the three shares of a place add up to 100%, apart from rounding."
        if full
        else f"A list is shorter than {in_a_word(LIST_PLACES)} where a customer has fewer "
        "candidates, so the three shares of a place can add up to less than 100%.",
        where_the_products_come_from(tables),
    ]
    if any(about_the_lists):
        lines.append(wrap(" ".join(sentence for sentence in about_the_lists if sentence)))
    lines.append(
        picture(
            "bought_by_source",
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
    lines.append(table_by_source(tables, "share_that_bought_it"))
    about_the_hits = [where_the_hits_come_from(tables), how_often_a_source_is_right(tables)]
    if any(about_the_hits):
        lines.append(wrap(" ".join(sentence for sentence in about_the_hits if sentence)))
    lines.append(wrap(the_new_source(tables)))
    return "\n\n".join(lines)


def the_inputs(tables: Tables) -> str:
    rows = inputs(tables)
    groups = gain_of_the_groups(tables)
    all_splits = sum(int(row["splits"]) for row in rows)
    all_gain = sum(int(row["gain"]) for row in rows)
    of_splits = digits_of([divided(int(row["splits"]), all_splits) for row in rows])
    of_gain = digits_of([divided(int(row["gain"]), all_gain) for row in rows])

    def a_share(part: int, everything: int, digits: int) -> str:
        return cell(
            divided(part, everything),
            lambda value: share(value, digits),
            nothing_to_count=everything == 0,
        )

    lines = [
        wrap(
            f"The model is told {len(rows)} things about a candidate, all of them whole "
            "numbers that are worked out from purchases before the week. They come in "
            f"{in_a_word(len(groups))} groups. The model is made of {whole(TREES)} small "
            "trees. Each tree asks a few questions, such as whether the customer bought "
            "this product in the last 30 days, and every question splits the candidates "
            'in two by one input. Two figures say how much the model uses an input. "Splits" '
            'counts the questions that ask for it. "Gain" adds up how much better the model '
            "fitted what it learned from after each of those questions. The tables give "
            "each input's share of all splits and of all gain."
        ),
        table(
            ["Group of inputs", "Inputs", "Share of the splits", "Share of the gain"],
            [
                [
                    str(group["name"]),
                    str(group["inputs"]),
                    a_share(int(group["splits"]), all_splits, 1),
                    a_share(int(group["gain"]), all_gain, 1),
                ]
                for group in groups
            ],
        ),
        picture(
            "what_the_model_leans_on",
            f"Bar chart: for each of the {len(rows)} inputs of the model, its share of the "
            "gain, the input with the largest share first",
        ),
        table(
            ["What the model is told", "Group", "Share of the splits", "Share of the gain"],
            [
                [
                    NAME_OF_AN_INPUT[str(row["input_name"])],
                    str(row["group_name"]),
                    a_share(int(row["splits"]), all_splits, of_splits),
                    a_share(int(row["gain"]), all_gain, of_gain),
                ]
                for row in rows
            ],
            words=2,
        ),
        sources("ranked_lists_inputs"),
        wrap(
            f"{what_the_model_leans_on(tables)} A large share does not make an input a "
            "cause. It says that the model used the input much, not why customers buy. "
            "Inputs that say nearly the same thing share their gain, so a single share can "
            "look smaller than what the input knows is worth. And the places on the two "
            "simple lists are among the inputs, so the model can fall back on either list "
            "where it knows nothing better."
        ),
    ]
    return "\n\n".join(lines)


def with_own_products(tables: Tables, name: str) -> float | None:
    """Of the buyers with at least one own product: the share with a hit on a list."""
    rows = [row[name] for row in by_own_products(tables)[1:]]
    return divided(
        added_up([row["customer_weeks_with_a_hit"] for row in rows]),
        added_up([row["customer_weeks"] for row in rows]),
    )


def ahead_behind_level(
    tables: Tables, rows: Sequence[dict[str, Row]], column: str
) -> tuple[int, int, int]:
    """In how many rows the ranked list has more, fewer and as many as the list to beat.

    "column" is a count of buyers. In one row both lists are tried on the same buyers, so
    more buyers is a higher share. A row counts only if both counts are shown.
    """
    to_beat = the_check(tables).list_to_beat
    pairs = [
        (row[RANKED_LIST][column], row[to_beat][column])
        for row in rows
        if row[RANKED_LIST][column] is not None and row[to_beat][column] is not None
    ]
    more = sum(1 for ranked, other in pairs if ranked > other)
    fewer = sum(1 for ranked, other in pairs if ranked < other)
    return more, fewer, len(pairs) - more - fewer


def for_whom(tables: Tables) -> str:
    rows = by_own_products(tables)
    to_beat = IN_A_SENTENCE[the_check(tables).list_to_beat]
    of_buyers = digits_of([row[RANKED_LIST]["share_of_customer_weeks"] for row in rows])
    with_a_hit = digits_of(
        [row[name]["share_of_customer_weeks_with_a_hit"] for row in rows for name in LISTS]
    )
    lines = [
        wrap(
            "The more products of their own a buyer has, the more a list can know of them. "
            "This part sorts the buyers as the page of step 4.1 did: by how many places of "
            'their "Buy again" list hold a product of their own, from none to '
            f"{in_a_word(LIST_PLACES)}. A buyer with more own products than that counts as "
            f"{in_a_word(LIST_PLACES)}."
        ),
        picture(
            "three_lists_by_own_products",
            "Line chart: the share of the buyers with a hit for each number of own products "
            "on their list, with one line for the best-seller list, one for the list "
            '"Buy again" and one for the ranked list',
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
        sources("ranked_lists_by_own_products"),
    ]
    sentences = [nothing_known(tables)]
    if sentences[0]:
        sentences.append(
            "So in the first row of the table the three lists have the same share of buyers "
            "with a hit."
        )
    figures = [with_own_products(tables, name) for name in LISTS]
    if all(figure is not None for figure in figures):
        best, again, ranked = written_apart(figures)
        sentences.append(
            f"Among the buyers with at least one product of their own, {ranked} had a hit "
            f'on the ranked list, {again} on "Buy again" and {best} on the best-seller list.'
        )
    sentences.append(a_full_list(tables))
    if any(sentences):
        lines.append(wrap(" ".join(sentence for sentence in sentences if sentence)))
    # The rows with buyers of whom something is known, and with buyers in them at all.
    with_buyers = [row for row in rows[1:] if row[RANKED_LIST]["customer_weeks"] != 0]
    more, fewer, level = ahead_behind_level(tables, with_buyers, "customer_weeks_with_a_hit")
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


def the_places(tables: Tables) -> str:
    rows = by_place(tables)
    to_beat = IN_A_SENTENCE[the_check(tables).list_to_beat]
    bought = digits_of([row[name]["share_that_bought_it"] for row in rows for name in LISTS])
    lines = [
        wrap(
            "The first place of a list is meant to be the best guess. This part asks, for "
            "each place of each list, how many of the buyers bought the product that stood "
            "there. The model puts its candidates in order, so if that order is worth "
            "anything, the first place of the ranked list is bought more often than the last."
        ),
        picture(
            "three_lists_by_place",
            f"Line chart: for each place of a list from 1 to {LIST_PLACES}, the share of the "
            "buyers who bought the product at that place, with one line for the best-seller "
            'list, one for the list "Buy again" and one for the ranked list',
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
        sources("ranked_lists_by_place"),
    ]
    sentences = [first_and_last_place(tables)]
    more, fewer, level = ahead_behind_level(tables, rows, "customer_weeks_that_bought_it")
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
                f"Over the {LIST_WEEKS} weeks together the measure is "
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
            "the seven days after its last day. This page judges lists for the buyers of "
            f"{LIST_WEEKS} earlier weeks. The measure is shown because it is the one that "
            "people who know the competition will ask for. The check of this page does not "
            "use it."
        )
    )
    lines.append(sources("ranked_lists", "ranked_lists_weekly"))
    return "\n\n".join(lines)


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
        f"The model is {model['model']}, with {whole(int(model['trees']))} trees. It "
        f"learned from the buyers of the {int(model['training_weeks'])} weeks from "
        f"{day_text(WEEKS_OF_THE_MODEL[0])} to {day_text(LAST_DAY_OF_THE_MODEL)}: "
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
                f"those weeks. A list of {in_a_word(LIST_PLACES)} can find at most as "
                "much."
            )
        )
    if lists_made:
        lines.append(
            wrap(
                f"For the {int(model['list_weeks'])} weeks of the lists the sources "
                f"brought {whole(of_the_lists)} candidates that passed the filter, for "
                f"{whole(lists_made)} buyers: "
                f"{decimal(of_the_lists / lists_made, 1)} for a buyer on average. The job "
                f"kept up to {in_a_word(LIST_PLACES)} of them for each buyer. It did not "
                "read what was bought in those weeks, so it could not count how many of "
                "these candidates were bought."
            )
        )
    lines.append(sources("ranked_lists_model"))
    return "\n\n".join(lines)


def cannot_say(tables: Tables) -> str:
    about_the_weeks = no_ordinary_weeks(tables)
    return bullets(
        [
            "**Whether a list makes anybody buy.** A hit is not an effect. Nobody was shown "
            "a list, so a hit says that the list named a product that the customer bought, "
            "not that showing it would have made them buy. That needs a test in which some "
            "customers see a list and others do not.",
            "**How the ranked list does on weeks that nothing has looked at.** The "
            f"{LIST_WEEKS} weeks are not unseen: step 4.1 tried its two lists on them, and "
            "this step was designed with those results in mind. Step 4.3 tries the lists on "
            "the live weeks, which no list of products has been tried on.",
            "**Anything about customers who did not buy.** Only buyers get a list here and "
            "only buyers are judged, and the model learned from buyers only. So no share on "
            "this page is a share of all customers.",
            "**How likely a customer is to buy a product.** The number of the model is an "
            "order of a customer's candidates and not a chance.",
            "**That two products were bought in one basket.** The data has no order number. "
            '"Bought together" means bought by the same customer on the same day, and the '
            "data cannot tell one basket from two on a day.",
            "**Why a product was bought again.** The data holds no returns. A customer who "
            "buys the same product again may be changing a size, and the data cannot tell "
            "that from wanting it twice.",
            "**Whether a product could still be bought.** The data holds no stock. The "
            "filter drops a product that sold nothing for four weeks, and that is all it "
            "can know. The data holds purchases only, never what a customer looked at.",
            "**Why customers buy.** What the model leans on says which inputs it used, not "
            "what makes a customer buy.",
            *([about_the_weeks] if about_the_weeks else []),
            "**Anything about one customer.** Every figure is a total over many buyers.",
        ]
    )


def can_change() -> str:
    points = bullets(
        [
            "**The three sources and their limits.** How far back a customer's own products "
            "and the pairs are counted, how often a pair has to be seen, and how many "
            "products each source may bring.",
            "**The filter.** Four weeks without a sale. It could be shorter or longer.",
            "**What the model is told.** No price, nothing from the customer file and no "
            "time of the year is among the inputs.",
            "**The kind of model and its settings.** One model with fixed settings. It "
            "could be tuned, or compared with others, on weeks kept apart for that.",
            "**Whether the list gets a rule on variety.** As it is, a list may hold the "
            "same design in two colours.",
            "**Who gets a list.** Every customer who bought in the week. It could be every "
            "customer.",
            "**The weeks, and which read-out is the main one.** The lists are tried on "
            f"the {LIST_WEEKS} weeks before the live weeks, and the main read-out is the "
            "share of the buyers with a hit.",
        ]
    )
    after = wrap(
        "Each change is a new run with new figures. It is written down on "
        "[the decisions page](decisions.md) before its result is looked at."
    )
    return f"{points}\n\n{after}"


def comes_next() -> str:
    return wrap(
        "Step 4.3 judges the lists of this stage on the live weeks, against the simple "
        "lists, and shows example customers under neutral labels. No list of products has "
        "been tried on those weeks, so they can serve as the judgement. Its rules are "
        "written down before it starts, and it starts when the owner of the project asks "
        "for it. Stage 3, the question of who really needs a discount, comes after stage 4: "
        "the owner decided that order."
    )


def how_made(tables: Tables, run: str) -> str:
    folder = RANKED_LISTS.folder.as_posix()
    model = the_model(tables)
    return bullets(
        [
            "A job in Python makes the lists: `python -m retail.recommend.rank_products`. "
            "Every number of the rules is in "
            "[plan.py](../src/retail/recommend/plan.py), and the six stages are in "
            "[pipeline.py](../src/retail/recommend/pipeline.py). The job writes three "
            "tables into the dataset `ml`. `recommendations` holds the "
            f"{in_a_word(LIST_PLACES)} products of each buyer of each week. That table is "
            "about single customers, so nothing public reads it.",
            f"The job ran with {model['version_of_lightgbm']} and {model['version_of_numpy']}. "
            "Its seed is fixed and its inputs are whole numbers, so the same purchases give "
            "the same lists on every run. A short code is worked out from all lists "
            f"together: `{model['lists_fingerprint']}`. A later run that gives another "
            "code has made other lists.",
            "The job never reads what was bought in a week of the lists, and it counts no "
            "hit. dbt compares the lists with the purchases afterwards, inside its queries "
            "([int_ranked_list_hits.sql](../dbt/models/intermediate/int_ranked_list_hits.sql)). "
            "No table of hits is stored.",
            "dbt then builds seven small result tables in the dataset `reporting`, which "
            "hold totals only. The SQL is in [dbt/models/reporting](../dbt/models/reporting), "
            "in the files whose names start with `ranked_lists`.",
            "Ten checks run at every build. Every buyer of a week has exactly one list, and "
            "nobody else has one. A list holds different products without a gap. Every "
            "product of a list sold a piece in the four weeks before, and comes from one of "
            "the three sources, which SQL works out a second time. The hits of every week, "
            "every place and every source are counted again by the day. The rows of the two "
            "simple lists have to be those of step 4.1. The buyers with and without a "
            "product of their own have to be the buyers with and without a score that "
            "[the page on the target and the features](target_and_features.md) counted. And "
            "the model has to have learned from earlier weeks only.",
            "Tests on made-up customers, who buy on days and in numbers that sit on each "
            "side of every limit, work the whole job out a second time in plain Python, and "
            "make sure that no list changes when the purchases from the first day of its "
            "week on are changed "
            "([tests/test_ranked_lists.py](../tests/test_ranked_lists.py)).",
            f'The job "Build the tables" runs all of this on the full data. The job "Print '
            f'the answers" then prints the result tables: [this run]({REPOSITORY}/actions/'
            f"runs/{run}). Only totals are printed, and no count of 1 to "
            f"{SMALLEST_GROUP - 1} customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            f"fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.ranked_page` draws the charts and writes this "
            "page from the saved tables. A test writes the page once more and compares, so "
            "the page and the tables cannot drift apart.",
        ]
    )


# ----------------------------------------------------------------------------------------
# What has to be true of the tables before the page is written
# ----------------------------------------------------------------------------------------


def check_the_lists(tables: Tables) -> None:
    """Stop unless the table of the three lists is what the page takes it to be."""
    rows = tables["ranked_lists"]
    holds(
        [str(row["list_name"]) for row in sorted(rows, key=lambda row: row["list_order"])]
        == list(LISTS),
        "The table of the lists has one row for each list, in the order of the page.",
    )
    found = lists(tables)
    named = [name for name in LISTS if found[name]["is_the_list_to_beat"]]
    holds(
        len(named) == 1 and named[0] != RANKED_LIST,
        "Exactly one of the two simple lists is the list to beat.",
    )
    by_step_4_1 = [
        str(row["list_name"]) for row in tables["simple_lists"] if row["is_the_list_to_beat"]
    ]
    holds(by_step_4_1 == named, "The list to beat is the one that step 4.1 named.")
    ranked = found[RANKED_LIST]
    holds(ranked["weeks"] == LIST_WEEKS, f"The lists are tried on {LIST_WEEKS} weeks.")
    for name in LISTS:
        row = found[name]
        for column in ("weeks", "customer_weeks", "bought_products"):
            holds(
                row[column] == ranked[column],
                f"All three lists are tried on the same buyers: {column}.",
            )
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
        ahead = row["weeks_ahead_of_the_list_to_beat"]
        if row["is_the_list_to_beat"]:
            holds(ahead is None, "The list to beat is not ahead of itself.")
        else:
            holds(
                ahead is not None and 0 <= ahead <= row["weeks"],
                f"A list is ahead of the list to beat in 0 to {LIST_WEEKS} weeks: {name}.",
            )


def check_the_weeks(tables: Tables) -> None:
    """Stop unless the weekly table fits the other tables, the sales and step 4.1."""
    the_weeks = weeks(tables)
    holds(
        all(set(week) == set(LISTS) for week in the_weeks),
        "Every week has one row for each list.",
    )
    holds(
        [week[RANKED_LIST]["week_start"] for week in the_weeks] == list(THE_WEEKS),
        f"The weeks of the lists are the {LIST_WEEKS} judging weeks of stage 2.",
    )
    sales = {week["week_start"]: week for week in tables["kpi_weekly"]}
    of_step_4_1 = weeks_of_step_4_1(tables)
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
        if ranked["buying_customers"] is not None and sales[start]["buying_customers"] is not None:
            holds(
                ranked["buying_customers"] == sales[start]["buying_customers"],
                f"The buyers are the buyers of the weekly sales in {what}.",
            )
        # The rows of the two simple lists are the rows that step 4.1 saved for the week.
        holds(start in of_step_4_1, f"Step 4.1 tried its lists on {what}.")
        for name in (BEST_SELLERS, BUY_AGAIN):
            mine, saved = week[name], of_step_4_1[start][name]
            for column in (
                "buying_customers",
                "customers_with_a_hit",
                "bought_products",
                "bought_products_on_the_list",
            ):
                holds(
                    mine[column] == saved[column],
                    f"The figures of a simple list are those of step 4.1: {name}, {what}.",
                )
            if mine["map_at_12"] is not None and saved["map_at_12"] is not None:
                holds(
                    close(mine["map_at_12"], saved["map_at_12"]),
                    f"The measure of a simple list is that of step 4.1: {name}, {what}.",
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
                    f"The weeks add up to all weeks together: {of_the_list} of {name}.",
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
                f"The weeks in which a list is ahead are counted from the weeks: {name}.",
            )


def check_the_numbers(tables: Tables) -> None:
    """Stop unless the table by the number of own products fits the others."""
    rows = by_own_products(tables)
    holds(
        all(set(row) == set(LISTS) for row in rows)
        and [row[RANKED_LIST]["own_products_on_the_list"] for row in rows]
        == list(range(MOST_OWN_PRODUCTS + 1)),
        "The buyers are sorted by 0 to 12 own products, with one row for each list.",
    )
    for row in rows:
        ranked = row[RANKED_LIST]
        what = f"{name_of_a_number(int(ranked['own_products_on_the_list']))} own products"
        for name in LISTS:
            for column in ("customer_weeks", "share_of_customer_weeks", "bought_products"):
                holds(
                    row[name][column] == ranked[column],
                    f"All three lists have the same buyers: {what}.",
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
                "For buyers without an own product every list holds the best-sellers: "
                f"{column} of {name}.",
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
    with_own = added_up([row[RANKED_LIST]["customer_weeks"] for row in rows[1:]])
    without_own = rows[0][RANKED_LIST]["customer_weeks"]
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
        and [row[RANKED_LIST]["place"] for row in rows] == list(range(1, LIST_PLACES + 1)),
        "The table of the places has the places 1 to 12, with one row for each list.",
    )
    for row in rows:
        what = f"place {int(row[RANKED_LIST]['place'])}"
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
            bought_it = row[name]["customer_weeks_that_bought_it"]
            if bought_it is not None and row[name]["customer_weeks"] is not None:
                holds(
                    bought_it <= row[name]["customer_weeks"],
                    f"No more buyers bought a product than there are: {name}, {what}.",
                )
    for name in LISTS:
        together = added_up([row[name]["customer_weeks_that_bought_it"] for row in rows])
        on_the_list = lists(tables)[name]["bought_products_on_the_list"]
        if together is not None and on_the_list is not None:
            holds(
                together == on_the_list,
                f"The places add up to the bought products on the list: {name}.",
            )


def check_the_sources(tables: Tables) -> None:
    """Stop unless the table by source and place fits the other tables of the ranked list."""
    rows = by_source(tables)
    holds(
        all(set(row) == set(SOURCES) for row in rows)
        and [row[BOUGHT_BEFORE]["place"] for row in rows] == list(range(1, LIST_PLACES + 1)),
        "The table of the sources has the places 1 to 12, with one row for each source.",
    )
    holds(
        all(
            row[name]["source_order"] == SOURCES.index(name) + 1 for row in rows for name in SOURCES
        ),
        "The sources have the order of the page.",
    )
    all_lists = lists(tables)[RANKED_LIST]["customer_weeks"]
    places = by_place(tables)
    before = None
    for row, of_the_place in zip(rows, places, strict=True):
        what = f"place {int(row[BOUGHT_BEFORE]['place'])}"
        for name in SOURCES:
            mine = row[name]
            holds(
                mine["customer_weeks"] == all_lists,
                f"Every buyer has one ranked list: {name}, {what}.",
            )
            check_a_share(
                mine["share_of_customer_weeks"],
                mine["customer_weeks_with_the_source"],
                mine["customer_weeks"],
                f"the lists with a product of {name} at {what}",
            )
            check_a_share(
                mine["share_that_bought_it"],
                mine["customer_weeks_that_bought_it"],
                mine["customer_weeks_with_the_source"],
                f"the bought products of {name} at {what}",
            )
            with_it = mine["customer_weeks_with_the_source"]
            bought_it = mine["customer_weeks_that_bought_it"]
            if with_it is not None and bought_it is not None:
                holds(
                    bought_it <= with_it,
                    f"No more were bought than stood there: {name}, {what}.",
                )
        # A place of a list holds one product, from one source. And a list has no gap, so
        # fewer lists hold a product further down.
        filled = added_up([row[name]["customer_weeks_with_the_source"] for name in SOURCES])
        if filled is not None and all_lists is not None:
            holds(filled <= all_lists, f"No more products than lists stand at {what}.")
        if filled is not None and before is not None:
            holds(filled <= before, f"Fewer lists hold a product further down: {what}.")
        before = filled if filled is not None else before
        # The hits of the three sources are the hits of the place.
        bought = added_up([row[name]["customer_weeks_that_bought_it"] for name in SOURCES])
        of_the_list = of_the_place[RANKED_LIST]["customer_weeks_that_bought_it"]
        if bought is not None and of_the_list is not None:
            holds(
                bought == of_the_list,
                f"The three sources add up to the buyers who bought the product at {what}.",
            )


def check_the_inputs(tables: Tables) -> None:
    """Stop unless the table of the inputs is what the page takes it to be."""
    rows = inputs(tables)
    holds(
        [row["input_order"] for row in rows] == list(range(1, len(rows) + 1)),
        "The inputs are numbered from 1 on without a gap.",
    )
    holds(
        sorted(str(row["input_name"]) for row in rows) == sorted(NAME_OF_AN_INPUT),
        "The page has plain words for every input of the model, and for no other.",
    )
    groups: dict[int, str] = {}
    for row in rows:
        holds(
            groups.setdefault(int(row["group_order"]), str(row["group_name"]))
            == str(row["group_name"]),
            "A group of inputs has one name.",
        )
    holds(
        sorted(groups) == list(range(1, len(groups) + 1))
        and len(set(groups.values())) == len(groups),
        "The groups of inputs are numbered from 1 on, each with a name of its own.",
    )
    holds(
        [int(row["group_order"]) for row in rows]
        == sorted(int(row["group_order"]) for row in rows),
        "The inputs of a group stand together.",
    )
    all_splits = sum(int(row["splits"]) for row in rows)
    all_gain = sum(int(row["gain"]) for row in rows)
    for row in rows:
        what = str(row["input_name"])
        holds(
            row["splits"] >= 0 and row["gain"] >= 0 and (row["splits"] > 0 or row["gain"] == 0),
            f"An input has no negative figure and no gain without a split: {what}.",
        )
        check_a_share(row["share_of_splits"], row["splits"], all_splits, f"the splits on {what}")
        check_a_share(row["share_of_gain"], row["gain"], all_gain, f"the gain of {what}")
        holds(
            (row["share_of_splits"] is None) == (all_splits == 0)
            and (row["share_of_gain"] is None) == (all_gain == 0),
            f"A share is given wherever there is something to share: {what}.",
        )


def check_the_model(tables: Tables) -> None:
    """Stop unless the row about the model fits the plan and the other tables."""
    holds(len(tables["ranked_lists_model"]) == 1, "The table about the model has one row.")
    model = the_model(tables)
    holds(model["trees"] == TREES, f"The model has {TREES} trees.")
    holds(
        model["first_training_week"] == WEEKS_OF_THE_MODEL[0]
        and model["last_training_week"] == WEEKS_OF_THE_MODEL[-1]
        and model["training_weeks"] == WEEKS_TO_LEARN_FROM,
        f"The model learned from the {WEEKS_TO_LEARN_FROM} weeks before the weeks of the lists.",
    )
    holds(
        model["first_list_week"] == THE_WEEKS[0]
        and model["last_list_week"] == THE_WEEKS[-1]
        and model["list_weeks"] == LIST_WEEKS,
        f"The lists are made for the {LIST_WEEKS} judging weeks.",
    )
    holds(
        model["last_training_week"] < model["first_list_week"],
        "The model learned from weeks before the weeks of the lists.",
    )
    buyers, candidates = model["training_customer_weeks"], model["training_candidates"]
    bought, learned = model["training_candidates_bought"], model["candidates_learned_from"]
    holds(
        0 <= bought <= learned <= candidates <= MOST_CANDIDATES * buyers,
        "The model learned from some of the candidates, and from every one that was bought.",
    )
    lists_made, of_the_lists = model["customer_weeks_with_a_list"], model["candidates_of_the_lists"]
    holds(
        0 <= of_the_lists <= MOST_CANDIDATES * lists_made,
        f"A buyer has at most {MOST_CANDIDATES} candidates.",
    )
    all_lists = lists(tables)[RANKED_LIST]["customer_weeks"]
    if all_lists is not None:
        holds(lists_made == all_lists, "Every buyer of the weeks of the lists has a list.")
    on_the_lists = added_up([count for count, _ in of_the_sources(tables).values()])
    if on_the_lists is not None:
        holds(
            on_the_lists <= of_the_lists,
            "Every product on a list is one of the candidates of the lists.",
        )
    # The buyers that the model learned from are the buyers that step 4.1 counted in those
    # weeks, and they cannot have bought more candidates than products.
    saved = weeks_of_step_4_1(tables)
    holds(
        all(week in saved for week in WEEKS_OF_THE_MODEL),
        "Step 4.1 tried its lists on every week that the model learned from.",
    )
    counted = added_up([saved[week][BUY_AGAIN]["buying_customers"] for week in WEEKS_OF_THE_MODEL])
    if counted is not None:
        holds(buyers == counted, "The model learned from the buyers that step 4.1 counted.")
    all_bought = bought_in_the_weeks_of_the_model(tables)
    if all_bought is not None:
        holds(bought <= all_bought, "No more candidates were bought than products were bought.")


def check_the_tables(tables: Tables) -> None:
    """Stop unless the tables are what the sentences of the page take them to be."""
    check_the_lists(tables)
    check_the_weeks(tables)
    check_the_numbers(tables)
    check_the_places(tables)
    check_the_sources(tables)
    check_the_inputs(tables)
    check_the_model(tables)


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds the four sets of saved result tables."""
    check_the_tables(tables)
    to_beat = the_check(tables).list_to_beat
    blocks = [
        "# A ranked list of products: bought together, and a model that puts them in order",
        "<!-- This page is written by src/retail/reports/ranked_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            "Stage 4 of the project asks what to show each customer: "
            f"{in_a_word(LIST_PLACES)} products for a customer and a week. This page is "
            "step 4.2. It builds the first list of the stage that takes effort. Products "
            "come from three sources: what the customer bought before, what other customers "
            "bought together with those products, and the best-sellers of the week. A model "
            f"then decides which {in_a_word(LIST_PLACES)} of them to show."
        ),
        wrap(
            "[Step 4.1](simple_lists.md) made two lists by one rule each and named the "
            f"better one as the list to beat: {IN_A_SENTENCE[to_beat]}. This page asks "
            "whether the effort finds more buyers than that list. If it does not, the "
            "effort was not worth it, and the page says so."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## How the ranked list is made",
        how_it_is_made(),
        "## What the three lists found",
        what_they_found(tables),
        f"## The check: does the ranked list find more buyers than {IN_A_HEADING[to_beat]}?",
        the_check_in_words(tables),
        "## Where the products of the ranked list come from",
        where_from(tables),
        "## What the model leans on",
        the_inputs(tables),
        "## For whom the lists work",
        for_whom(tables),
        "## Which places of a list are right",
        the_places(tables),
        "## The measure of the competition",
        the_measure(tables),
        "## What the model learned from",
        what_it_learned_from(tables),
        "## What this page cannot say",
        cannot_say(tables),
        "## What the owner of the project can change",
        can_change(),
        "## What comes next",
        comes_next(),
        "## How this page is made",
        how_made(tables, run),
    ]
    return "\n\n".join(blocks) + "\n"


def saved_tables() -> tuple[Tables, str]:
    """The four sets of saved result tables together, and the run they come from."""
    tables: Tables = {}
    runs = set()
    for table_set in (BUSINESS_QUESTIONS, TARGET_AND_FEATURES, SIMPLE_LISTS, RANKED_LISTS):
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
    drawn = ranked_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {ranked_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
