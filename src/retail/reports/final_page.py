"""Write the page of step 5.1: the final list.

    uv run python -m retail.reports.final_page

draws the charts (final_charts.py) and writes docs/final_list.md. Both are made from the
saved result tables in reports/final_list, reports/replay, reports/judged_lists,
reports/discount_score, reports/customer_moves and reports/business_questions
(collect_answers.py), and from nothing else.

The final list has one row for each customer for the week from 23 Sep 2020, the first week
after the data ends. It brings the three answers of the project together: where a customer
stands in the order of the purchase model, the discount score with its yes or no and its
note, and twelve products to show. The list itself is about single customers, so it is not
public. This page shows its six tables of totals.

The step has no test and no verdict. The data ends on the day before the week of the list,
so nothing on the list can be set against what customers did. What speaks for the list is
what three earlier steps found on the 12 weeks before it. So this page repeats the verdicts
of those steps in their own words, each worked out once more from the saved tables of its
step, and sets the totals of the list next to the same totals of the weeks that were tested.
It draws no conclusion from a difference between the two.

The rules are not made here. Who is on the list, what a row holds and what the tables of
totals show was written down in docs/decisions.md before a list was made for any customer
of the real data. This file reads the totals off the tables and puts them into plain words.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "more often" or "within". Each such claim is either tested
against the tables before the sentence is written (the function "holds" of findings.py), or
the sentence is chosen by what the tables say. This file was written before the tables had
been built from the full data, so it has a sentence for every outcome: the share of the
list lies within what the tested weeks showed, below it or above it, and each of the three
earlier tests passed or did not. The tables decide which.

Before the page is written, the six tables are compared with each other, with the customer
groups that step 2B.2 counted for the same day, and with the models that were judged in
steps 2.3 and 4.3. The weekly sales of step 1.2 say in which weeks nothing was sold through
sales channel 1.

Figures that the tables leave empty. No page of the project shows a count of 1 to 9
customers, so the tables leave such a count empty, together with the figures that rest on
it. The page then writes "not shown" in a table and leaves out a sentence that would need
the figure. It never works such a count out from the figures around it: a sum with a part
that is not shown is not written. The real list holds many thousands of customers in almost
every cell, so this matters most for the made-up tables of the tests.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

from retail.final_list.plan import weeks_to_learn_from
from retail.reports import (
    discount_score,
    final_charts,
    judged_lists,
    judged_page,
    replay_page,
    score_charts,
    score_page,
)
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    CUSTOMER_MOVES,
    DISCOUNT_SCORE,
    FINAL_LIST,
    JUDGED_LISTS,
    REPLAY,
    SMALLEST_GROUP,
    AnswersError,
)
from retail.reports.charts import day_text, in_words, weeks_without_channel_1
from retail.reports.collect_answers import saved_answers
from retail.reports.customer_groups import GONE, NO_PURCHASE_YET
from retail.reports.discount_score import (
    ALL_SCORED,
    LIVE_WEEKS,
    NOTE_RULES,
    NOTE_SENTENCES,
    YES_BY_THE_SCORE,
)
from retail.reports.final_charts import (
    by_group,
    by_knowledge,
    by_note,
    by_source,
    models,
    share_of_the_yes,
    tested_groups,
    tested_notes,
    tested_sources,
    tested_weeks,
    totals,
)
from retail.reports.final_list import (
    ANSWER_NO,
    ANSWER_YES,
    CHANCE_HIGH,
    CHANCE_LOW,
    GROUPS,
    KNOWLEDGE,
    KNOWN_HIGH_FROM_PIECES,
    KNOWN_MEDIUM_FROM_PIECES,
    LEARNS_FROM_WEEKS,
    LIST_PLACES,
    NOTES,
    ON_THE_LIST_WEEKS,
    PART_IS_HIGH_FROM,
    PARTS_OF_THE_LINE,
    SOURCES,
    THE_WEEK,
    TOP_PARTS,
    YES_FROM_SCORE,
)
from retail.reports.findings import (
    REPOSITORY,
    FindingsError,
    bullets,
    holds,
    share,
    whole,
    wrap,
)
from retail.reports.findings import table as table_of_words
from retail.reports.groups_charts import NOT_SHOWN
from retail.reports.groups_page import sources, table
from retail.reports.markdown_check import REDUCED_AT_MOST_PERCENT
from retail.reports.markdown_page import in_a_word
from retail.reports.model_charts import MODEL, NAME_OF_RULE, found
from retail.reports.ranked_page import weeks_inside
from retail.reports.replay_charts import live_weeks, rule_to_beat, share_of_all_found
from retail.reports.score_page import (
    added_up,
    at_most,
    count,
    digits_for,
    fits,
    one_of,
    part,
    same,
)

PAGE = Path("docs/final_list.md")
# The commit that holds the rules of this step, the two jobs and the SQL that carry them
# out. It was pushed before a list was made for any customer of the real data.
RULES_COMMIT = "e943900e2922e4ede511c87aad6e9ab6a84052f8"
# The run of GitHub's checks in which the two jobs and the tables were first tried in
# BigQuery: on the sample, a tenth of the customers. Its log shows counts only, and nobody
# looked at the tables of the sample.
FIRST_TRIAL = "52437583855"
# The run of "Build the final list" in which the list was built from the full data.
FIRST_BUILD = "52441501931"
# The commits between the rules and that run, each with what it changed. None changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The commit that holds the code of this page, with a sentence for every outcome. It was
# pushed before any total of the list was printed. A commit cannot name itself, so this
# line is filled in afterwards, and the page says so.
PAGE_CODE_COMMIT = "06ba2a0d56e641889dff2b37d5852f68777b3966"
# The heading under which docs/decisions.md lists what happened in the build and whatever
# was changed on this page after the totals were known.
WHAT_HAPPENED = "What happened when the final list was built"

# The days of the list.
LAST_DAY_OF_THE_WEEK = THE_WEEK + timedelta(days=6)
LAST_DAY_OF_THE_DATA = THE_WEEK - timedelta(days=1)
# The weeks that both models of the list learned from, each named by its first day.
LEARNED_FROM = weeks_to_learn_from()

# Where a share of the list lies, set against the same share of each single tested week.
WITHIN = "within"
BELOW = "below"
ABOVE = "above"

# The three levels of "how much we know", as the tables of the page name them.
LEVELS = (
    f"**{KNOWLEDGE[0]}**: {KNOWN_HIGH_FROM_PIECES} pieces or more",
    f"**{KNOWLEDGE[1]}**: {KNOWN_MEDIUM_FROM_PIECES} to {KNOWN_HIGH_FROM_PIECES - 1} pieces",
    f"**{KNOWLEDGE[2]}**: 1 to {KNOWN_MEDIUM_FROM_PIECES - 1} pieces",
)
# What each source of a product is, in the words of a sentence.
BOUGHT_BEFORE, BOUGHT_TOGETHER, BEST_SELLERS = SOURCES

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{final_charts.FOLDER.as_posix()}/{name}.png)"


def told_apart(*shares: float) -> list[str]:
    """Shares as text, with as many digits as it takes to read different ones differently."""
    digits = digits_for(*shares)
    return [share(value, digits) for value in shares]


def from_to(first_week: date, last_week: date) -> str:
    """A run of weeks by its first and its last day: "18 Dec 2019 to 22 Sep 2020"."""
    return f"{day_text(first_week)} to {day_text(last_week + timedelta(days=6))}"


def top_tenth_of(customers: int) -> int:
    """How many customers stand in the first ten of 100 equal parts of a line.

    The customers are dealt out to 100 parts. If they cannot be divided by 100, the first
    parts get one customer more.
    """
    each, left_over = divmod(customers, PARTS_OF_THE_LINE)
    return TOP_PARTS * each + min(left_over, TOP_PARTS)


def lies(value: float, of_the_weeks: Sequence[float]) -> str:
    """Where a share of the list lies, set against the same share of each tested week."""
    if value < min(of_the_weeks):
        return BELOW
    if value > max(of_the_weeks):
        return ABOVE
    return WITHIN


def quoted(names: Sequence[str]) -> str:
    """Names in quotation marks, as a list in words."""
    return in_words([f'"{name}"' for name in names])


def first_tested_day(tables: Tables) -> str:
    """The first day of the first live week, on which step 3.3 counted the customer groups."""
    return day_text(tested_weeks(tables)[0]["week_start"])


def the_live_weeks(tables: Tables) -> str:
    """The live weeks by their first and their last day."""
    weeks = tested_weeks(tables)
    return from_to(weeks[0]["week_start"], weeks[-1]["week_start"])


def later_groups(tables: Tables) -> dict[str, object]:
    """The size of each customer group on the later day of step 2B.2, by the group's name.

    That day is the first day of the week of the list. The table of the moves repeats the
    size of a later group in every row of the group.
    """
    sizes: dict[str, set] = {}
    for row in tables["customer_moves"]:
        sizes.setdefault(str(row["later_group"]), set()).add(row["customers_of_the_later_group"])
    holds(
        all(len(found) == 1 for found in sizes.values()),
        "The table of the moves gives each later group one size.",
    )
    return {name: next(iter(found)) for name, found in sizes.items()}


# ----------------------------------------------------------------------------------------
# The three tests on earlier weeks
# ----------------------------------------------------------------------------------------


def verdict_of_the_replay(tables: Tables) -> str:
    """The verdict of step 2.3 on the order of the customers, in the words of its page."""
    return replay_page.HOLDS_UP if replay_page.holds_up(tables) else replay_page.DID_NOT_HOLD_UP


def what_a_yes_says(tables: Tables) -> str:
    """What the test of step 3.3 lets a yes say, by the pass lines that hold."""
    check = discount_score.the_check(tables)
    first, second = check.lines
    if check.passes:
        return (
            f"The discount score passed its test on the {LIVE_WEEKS} live weeks: both pass "
            "lines hold. A yes says that a customer seldom buys on their own and, when "
            "they buy, pays a reduced price for more of their pieces than a customer with "
            "a no."
        )
    if first.holds:
        return (
            "**The discount score passed one of its two pass lines and missed the other.** "
            "A yes says reliably that a customer seldom buys on their own. It does not say "
            "reliably that the customer buys at reduced prices when they buy."
        )
    if second.holds:
        return (
            "**The discount score passed one of its two pass lines and missed the other.** "
            "A yes says reliably that a customer who buys pays a reduced price for more of "
            "their pieces than a customer with a no. It does not say reliably that the "
            "customer seldom buys on their own."
        )
    return (
        "**The discount score missed both of its pass lines.** By its test, a yes says "
        "nothing reliable: neither that a customer seldom buys on their own, nor that the "
        "customer buys at reduced prices when they buy."
    )


def a_yes_is_a_hint(tables: Tables) -> str:
    """What a yes is, whatever its test said: a hint for a person, and no finding."""
    opening = "Even so, a yes" if discount_score.the_check(tables).passes else "So a yes"
    return (
        f"{opening} is a hint for a person of the marketing team to look at a customer, "
        "and no finding that a discount is needed. Nothing in H&M's data can show that a "
        "discount works."
    )


def how_the_build_went_on(tables: Tables) -> str:
    """Why the list holds a score that did not pass its test. Nothing if the score passed."""
    if discount_score.the_check(tables).passes:
        return ""
    return (
        "Step 3.3 ended with a question to the owner of the project: how to go on with a "
        "score that did not pass its test. Until the owner chooses another way, the score, "
        "the answer and the notes stay as they were tested, and every place that shows "
        "them says what the test found. [The decisions page](decisions.md) records this "
        f'under "{score_page.WHAT_HAPPENED}".'
    )


def three_tests_table(tables: Tables) -> str:
    lists = judged_lists.the_check(tables)
    score = discount_score.the_check(tables)
    return table_of_words(
        ["Part of the list", "Tested in", "On whom", "What the test said"],
        [
            [
                "The order of the customers",
                "[Step 2.3](replay.md)",
                f"Every customer with a score, in each of the {LIVE_WEEKS} live weeks",
                f"**{verdict_of_the_replay(tables)}**",
            ],
            [
                f"The {in_a_word(LIST_PLACES)} products",
                "[Step 4.3](judged_lists.md)",
                f"The customers who bought in one of the {lists.weeks} live weeks, and nobody else",
                f"**{lists.verdict}**",
            ],
            [
                "The discount score and its yes or no",
                "[Step 3.3](discount_score.md)",
                f"Every customer with a score, in each of the {LIVE_WEEKS} live weeks. "
                "The second pass line rests on those of them who bought",
                f"**{score.verdict}**",
            ],
        ],
        words=4,
    )


def not_judged_themselves() -> str:
    return (
        "**Neither model of the list was itself judged.** Both models learned once more "
        f"before the list was made, from the {LEARNS_FROM_WEEKS} weeks before its week, "
        f"{from_to(LEARNED_FROM[0], LEARNED_FROM[-1])}, with the settings of steps 2.2 and "
        f"4.2. The models that were judged had learned from the {LEARNS_FROM_WEEKS} weeks "
        "before the live weeks, so they knew nothing of the summer of 2020. A list for the "
        "week after that summer should know the newest purchases and the newest products. "
        "The price of it: each model of the list is made by a recipe that was judged on "
        "other weeks, and nobody can judge what the recipe gave this time."
    )


def how_far_the_tests_reach(tables: Tables) -> str:
    return bullets(
        [
            "**The order is an order, and no chance.** Step 2.3 judged the scores of the "
            "purchase model as an order of the customers, and found them less sure as "
            "chances. So the list shows a place and a word, and never a percentage.",
            "**The products were judged on buyers only.** In the live weeks a list was "
            "made for the customers who bought in a week, because only for them can a "
            "list be set against what was bought. On the final list everybody has their "
            "products, also the many customers who will not buy in the week. For them a "
            "list was never judged, and cannot be. And a product of a list that was "
            "bought was never an effect of the list: nobody was shown one.",
            f"{what_a_yes_says(tables)} {a_yes_is_a_hint(tables)}",
        ]
    )


def the_three_tests(tables: Tables) -> str:
    return "\n\n".join(
        [
            wrap(
                "Each part of the list was tested before, on the last "
                f"{LIVE_WEEKS} weeks of the data, {the_live_weeks(tables)}. The project "
                "calls them the live weeks. The table gives the verdict of each test in "
                "the words of its page, and the three paragraphs below it give the "
                "figures behind each verdict. All of them are worked out once more from "
                "the saved tables of those steps."
            ),
            three_tests_table(tables),
            replay_page.verdict_in_words(tables),
            wrap(judged_page.verdict_in_words(tables)),
            score_page.verdict_in_words(tables),
            wrap(not_judged_themselves()),
            wrap("How far the three tests reach for the list:"),
            how_far_the_tests_reach(tables),
            sources("replay_weekly", "judged_lists", "discount_score_weekly", "discount_score"),
        ]
    )


# ----------------------------------------------------------------------------------------
# In short
# ----------------------------------------------------------------------------------------

NO_TEST = (
    "**The list has no test and no verdict.** The data ends on "
    f"{day_text(LAST_DAY_OF_THE_DATA)}, the day before the week of the list. So nothing on "
    "the list can be set against what customers did, and this page does not say how good "
    "the list is. It says what the list holds, and what three earlier steps found on weeks "
    "that could be checked."
)

WHAT_IT_IS_NOT = (
    "**What the list is not.** It is no forecast that was checked, no chance of anything "
    "and no advice for today: the data ends in September 2020, after a year that was no "
    "ordinary one. And nothing is sent to anybody. The list is a table for a person to "
    "read, and a note on it is a suggestion to that person."
)


def largest_group(tables: Tables) -> tuple[str, float] | None:
    """The customer group with the most customers on the list, and its share of the list."""
    known = [group for group in by_group(tables) if group["customers"]]
    if not known:
        return None
    largest = max(known, key=lambda group: group["customers"])
    return str(largest["customer_group"]), float(largest["share_of_customers"])


def who_in_short(tables: Tables) -> str:
    text = (
        f"**{whole(totals(tables)['customers'])} customers are on the list**: everybody "
        f"who bought at least one piece in the {ON_THE_LIST_WEEKS} weeks before "
        f"{day_text(THE_WEEK)}."
    )
    largest = largest_group(tables)
    if largest:
        name, of_the_list = largest
        text += f' The largest customer group among them is "{name}", with {share(of_the_list)}.'
    return (
        f"{text} Their number and the size of each group were known before the list was "
        "built, from the tables of earlier steps."
    )


def three_tests_in_short(tables: Tables) -> str:
    return (
        f"**What speaks for the list is three tests on the {LIVE_WEEKS} weeks before it.** "
        f'On the order of the customers, [step 2.3](replay.md) said: "'
        f'{verdict_of_the_replay(tables)}". On the {in_a_word(LIST_PLACES)} products, '
        f'[step 4.3](judged_lists.md) said: "{judged_lists.the_check(tables).verdict}", '
        f"judged on buyers only. On the discount score, [step 3.3](discount_score.md) "
        f'said: "{discount_score.the_check(tables).verdict}". The two models of the list '
        "learned once more from newer weeks, so neither of them was itself judged."
    )


def order_in_short(tables: Tables) -> str:
    row = totals(tables)
    text = (
        "**The order.** The purchase model puts the customers of the list in a line, the "
        "likeliest buyer first, and the list shows the place of each customer."
    )
    if row["customers_in_top_tenth"] is not None:
        text += (
            f" {whole(row['customers_in_top_tenth'])} customers stand in the top tenth of "
            "the line, which is a tenth by the rule."
        )
    return (
        f"{text} The chance of buying is a word and never a percentage: "
        f'"{CHANCE_HIGH}" for the upper half of the line, and "{CHANCE_LOW}" for the rest.'
    )


def how_many_have_a_yes(tables: Tables) -> str:
    """How many customers of the list have a yes, as the opening of a paragraph."""
    row = totals(tables)
    if row["customers_with_a_yes"] is None:
        return (
            f'**How many customers have the answer "{ANSWER_YES}" is not shown**: it is a '
            f"count of 1 to {SMALLEST_GROUP - 1} customers."
        )
    if row["customers_with_a_yes"] == 0:
        return f'**No customer of the list has the answer "{ANSWER_YES}".**'
    return (
        f'**{whole(row["customers_with_a_yes"])} customers have the answer "{ANSWER_YES}"**, '
        f"{share(row['share_with_a_yes'])} of the list."
    )


def discount_in_short(tables: Tables) -> str:
    return f"{how_many_have_a_yes(tables)} {what_a_yes_says(tables)} {a_yes_is_a_hint(tables)}"


def shares_of_the_tested_weeks(tables: Tables) -> list[object]:
    """The share of the scored customers with a yes, for each live week of step 3.3."""
    return [week["share_of_scored_customers_with_a_yes"] for week in tested_weeks(tables)]


def yes_next_to_the_live_weeks(tables: Tables) -> str | None:
    """The share with a yes on the list, set against the live weeks of the test."""
    on_the_list = totals(tables)["share_with_a_yes"]
    of_all_weeks = score_charts.totals(tables)[YES_BY_THE_SCORE]["share_of_scored_customer_weeks"]
    single = shares_of_the_tested_weeks(tables)
    if on_the_list is None or of_all_weeks is None or None in single:
        return None
    here, there, low, high = told_apart(on_the_list, of_all_weeks, min(single), max(single))
    where = {
        WITHIN: "So the share of the list lies within what the single weeks of the test showed.",
        BELOW: "So the share of the list lies below that of every single week of the test.",
        ABOVE: "So the share of the list lies above that of every single week of the test.",
    }[lies(on_the_list, single)]
    return (
        f"On the list, {here} of the customers have a yes. In the {LIVE_WEEKS} live weeks "
        f"of the test it was {there} of the scored customers over all weeks together, "
        f"and from {low} to {high} in a single week. {where}"
    )


NO_CAUSE = (
    "No cause is named for a difference, and none is looked for: the week of the list is "
    "another week, the model behind its order learned from other weeks, and the customer "
    "groups are those of another day."
)


def knowledge_shares(tables: Tables) -> tuple[list[object], list[object]]:
    """The share at each level of knowledge: of all customers, and of those with a yes."""
    rows = by_knowledge(tables)
    return (
        [row["share_of_customers"] for row in rows],
        [share_of_the_yes(row, tables) for row in rows],
    )


def low_level_in_words(tables: Tables) -> str | None:
    """Whether a customer with a yes has the lowest level more often than the list at large."""
    of_all, of_the_yes = knowledge_shares(tables)
    if of_all[-1] is None or of_the_yes[-1] is None:
        return None
    yes_text, all_text = told_apart(of_the_yes[-1], of_all[-1])
    lowest = KNOWLEDGE[-1]
    if of_the_yes[-1] > of_all[-1]:
        return (
            f'A customer with a yes has the level "{lowest}" more often than a customer '
            f"of the list in general: {yes_text} against {all_text}."
        )
    if of_the_yes[-1] < of_all[-1]:
        return (
            f'A customer with a yes has the level "{lowest}" less often than a customer '
            f"of the list in general: {yes_text} against {all_text}."
        )
    return (
        f'A customer with a yes has the level "{lowest}" as often as a customer of the '
        f"list in general: {yes_text}."
    )


def products_in_short(tables: Tables) -> str:
    return (
        f"**Every customer of the list has up to {in_a_word(LIST_PLACES)} products.** "
        f"{how_full_the_lists_are(tables)}"
    )


def in_short(tables: Tables) -> str:
    items = [
        NO_TEST,
        who_in_short(tables),
        three_tests_in_short(tables),
        order_in_short(tables),
        discount_in_short(tables),
    ]
    next_to = yes_next_to_the_live_weeks(tables)
    if next_to:
        items.append(f"**Next to the weeks that were tested.** {next_to} {NO_CAUSE}")
    low_level = low_level_in_words(tables)
    if low_level:
        items.append(
            "**How much is known.** The second part of the discount score is a share of "
            f"the pieces that a customer bought, and a share of few pieces says little. "
            f"{low_level}"
        )
    items += [products_in_short(tables), WHAT_IT_IS_NOT]
    return bullets(items)


# ----------------------------------------------------------------------------------------
# The rules, and what a row of the list holds
# ----------------------------------------------------------------------------------------

KNOWN_BEFORE = (
    "**Much of the list was known before it was built, and the rules said so.** The number "
    "of customers on the list and the size of each customer group follow from the table of "
    f"[step 2B.2](customer_moves.md), which gave every customer a group on "
    f"{day_text(THE_WEEK)}. The top tenth is a tenth by its rule. So these numbers are no "
    "results. What nobody knew before the build: how many customers have a yes, which "
    "notes the customers get, how much is known about the customers with a yes, and what "
    "the lists of products are made of."
)


def rules_first() -> str:
    lines = [
        wrap(
            "Who is on the list, what a row of it holds and what the tables of totals show "
            "was written down before a list was made for any customer of the real data: on "
            '[the decisions page](decisions.md#during-stage-5), under "Step 5.1", and in '
            f"the code of [this commit]({REPOSITORY}/commit/{RULES_COMMIT}). After that "
            "commit the two jobs and the tables were first tried on a tenth of the "
            f"customers, in [these checks]({REPOSITORY}/actions/runs/{FIRST_TRIAL}). Their "
            "log shows counts only, and nobody looked at the tables of that trial. Then the "
            "list was built once from the full data, in "
            f"[this run]({REPOSITORY}/actions/runs/{FIRST_BUILD}). No rule, limit, word or "
            "note was changed because of a total."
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
    lines.append(wrap(KNOWN_BEFORE))
    if PAGE_CODE_COMMIT:
        lines.append(
            wrap(
                "The code that writes this page was pushed before any total of the list "
                f"was printed, in [this commit]({REPOSITORY}/commit/{PAGE_CODE_COMMIT}). It "
                "has a sentence for every outcome, and tests write the page from made-up "
                "tables for each of them. This paragraph was added afterwards, because a "
                "commit cannot name itself. Whatever else was changed on this page after "
                "the totals were known is listed on [the decisions page](decisions.md), "
                f'under "{WHAT_HAPPENED}".'
            )
        )
    return "\n\n".join(lines)


def what_a_row_holds() -> str:
    day = day_text(THE_WEEK)
    columns = [
        [
            "Customer group",
            "One of the groups of the project, such as Frequent or Slipping away",
            f"The rules of [step 2B.1](customer_groups.md), for {day}, as "
            "[step 2B.2](customer_moves.md) worked them out for its later day",
        ],
        [
            f"What they bought in the {ON_THE_LIST_WEEKS} weeks before",
            "Four counts: the weeks with a purchase, the different products, the pieces, "
            "and the pieces at a reduced price",
            f"The purchases before {day}",
        ],
        [
            "Place",
            "The customer's number in the line of the purchase model, from 1 for the "
            "likeliest buyer",
            "The best model of [step 2.2](model_comparison.md), which learned once more "
            f"from the {LEARNS_FROM_WEEKS} weeks before the week of the list",
        ],
        [
            "Top tenth",
            f"Whether the customer stands in the first {in_a_word(TOP_PARTS)} of "
            f"{PARTS_OF_THE_LINE} equal parts of that line",
            "The line and the tenth of steps 2.2 and 2.3",
        ],
        [
            "Chance of buying",
            f'"{CHANCE_HIGH}" or "{CHANCE_LOW}", and never a percentage',
            f'"{CHANCE_HIGH}" for a part 1 below {PART_IS_HIGH_FROM}, which is the upper '
            "half of the line",
        ],
        [
            "Part 1 and part 2",
            "Two whole numbers from 0 to 100: how unlikely the customer is to buy in the "
            "week on their own, and how much of what they bought was bought at a reduced "
            "price",
            "The unchanged rules of [step 3.3](discount_score.md). A piece counts as "
            f"reduced if it cost {REDUCED_AT_MOST_PERCENT} percent of its product's regular "
            "price or less",
        ],
        [
            "Discount score",
            "Part 1 times part 2, divided by 100: a number from 0 to 100, and no percentage "
            "of anything",
            "The same rules",
        ],
        [
            "Discount answer",
            f'"{ANSWER_YES}" from a score of {YES_FROM_SCORE} on, and "{ANSWER_NO}" below '
            "it. Never an amount: how large a discount is stays the decision of a person",
            "The same rules",
        ],
        [
            "Note",
            "One of four hints for the marketing team, in words",
            "The table below",
        ],
        [
            "How much we know",
            f'"{KNOWLEDGE[0]}", "{KNOWLEDGE[1]}" or "{KNOWLEDGE[2]}": on how many pieces '
            "part 2 rests",
            f'"{KNOWLEDGE[0]}" from {KNOWN_HIGH_FROM_PIECES} pieces in the '
            f'{ON_THE_LIST_WEEKS} weeks, "{KNOWLEDGE[1]}" from {KNOWN_MEDIUM_FROM_PIECES} '
            f'to {KNOWN_HIGH_FROM_PIECES - 1}, and "{KNOWLEDGE[2]}" from 1 to '
            f"{KNOWN_MEDIUM_FROM_PIECES - 1}",
        ],
        [
            f"Up to {in_a_word(LIST_PLACES)} products",
            "Each by its name, its type and its colour group, with the source it comes from",
            "The unchanged rules of the ranked list of [step 4.2](ranked_lists.md), made "
            "for everybody on the list",
        ],
    ]
    return "\n\n".join(
        [
            wrap(
                "The list has one row for each customer. A row is made of what was known "
                f"on the morning of {day}, and of nothing later. The list is about single "
                "customers, so it is not public, and neither is any row of it. This is "
                "what a row holds:"
            ),
            table_of_words(["", "What it says", "Where it comes from"], columns, words=3),
            wrap(
                "**The notes.** Every customer of the list has exactly one note, by the "
                'first rule that fits. "Their 12 products" are the products of the same '
                "row. A note is a hint in words for a person. No note was ever tested: "
                "the data holds nobody who was shown a combo or something new, so nothing "
                "in it can say what either would do."
            ),
            table_of_words(
                ["", "The note", "Who gets it"],
                [
                    [str(number), sentence, rule]
                    for number, (sentence, rule) in enumerate(
                        zip(NOTE_SENTENCES, NOTE_RULES, strict=True), start=1
                    )
                ],
                words=3,
            ),
        ]
    )


# ----------------------------------------------------------------------------------------
# Who is on the list
# ----------------------------------------------------------------------------------------


def who_table(tables: Tables) -> str:
    rows = [
        [
            str(group["customer_group"]),
            count(group["customers"]),
            part(group["share_of_customers"]),
        ]
        for group in by_group(tables)
    ]
    # A sum with a part that is not shown is not written.
    if added_up(by_group(tables), "customers") is not None:
        rows.append(["**All groups**", count(totals(tables)["customers"]), share(1.0)])
    return table(["Customer group", "Customers of the list", "Share of the list"], rows)


def not_on_the_list(tables: Tables) -> str | None:
    """How many customers of the customer file are not on the list, by their group."""
    sizes = later_groups(tables)
    gone, none_yet = sizes.get(GONE), sizes.get(NO_PURCHASE_YET)
    if gone is None or none_yet is None:
        return None
    return (
        f"The other {whole(gone + none_yet)} customers of the customer file are not on the "
        f'list. On {day_text(THE_WEEK)}, {whole(gone)} of them are in the group "{GONE}": '
        f"their last purchase lies more than {ON_THE_LIST_WEEKS} weeks back. The other "
        f'{whole(none_yet)} are in the group "{NO_PURCHASE_YET}": the data holds no '
        "purchase of theirs."
    )


def who_is_on_the_list(tables: Tables) -> str:
    # Two groups have nobody on the list by its rule, and the checks of the page make sure
    # of that. Any other group without a customer is named on its own.
    by_the_rule = (GONE, NO_PURCHASE_YET)
    nobody_else = [
        str(group["customer_group"])
        for group in by_group(tables)
        if group["customers"] == 0 and group["customer_group"] not in by_the_rule
    ]
    blocks = [
        wrap(
            "On the list is every customer who bought at least one piece in the "
            f"{ON_THE_LIST_WEEKS} weeks before {day_text(THE_WEEK)}. That is the rule of "
            "[step 2.1](target_and_features.md) for who gets a score of the purchase "
            "model: the model knows a customer only by their purchases of those weeks. "
            "The group of a customer is the one that the rules of "
            "[step 2B.1](customer_groups.md) give on that day."
        ),
        wrap(
            f"{quoted(by_the_rule)} have nobody on the list. That follows from the rules "
            "and is no finding: a customer of these groups has not bought in the "
            f"{ON_THE_LIST_WEEKS} weeks before the week."
        ),
    ]
    if nobody_else:
        one = len(nobody_else) == 1
        blocks.append(
            wrap(
                f"The {'group' if one else 'groups'} {quoted(nobody_else)} "
                f"{'has' if one else 'have'} nobody on the list either: no customer is in "
                f"{'that group' if one else 'those groups'} on {day_text(THE_WEEK)}."
            )
        )
    others = not_on_the_list(tables)
    if others:
        blocks.append(wrap(others))
    blocks += [
        picture(
            "who_is_on_the_list",
            "One bar for each of the eight customer groups: the share of the customers of "
            f"the final list who are in the group on {day_text(THE_WEEK)}.",
        ),
        who_table(tables),
        wrap(
            "These sizes are no results of this step: the table of step 2B.2 shows them "
            "for its later day, which is the first day of the week of the list. Before the "
            "page is written, the two are compared."
        ),
        sources("final_list_by_group", "customer_moves"),
    ]
    return "\n\n".join(blocks)


# ----------------------------------------------------------------------------------------
# The order of the purchase model
# ----------------------------------------------------------------------------------------


def in_both(tables: Tables) -> str:
    """Whether a customer can be in the top tenth and have a yes, as the totals show it."""
    row = totals(tables)
    top, yes, looked_up = (
        row["customers_in_top_tenth"],
        row["customers_with_a_yes"],
        row["customers_to_look_up"],
    )
    if None in (top, yes, looked_up):
        return ""
    if looked_up == top + yes:
        return (
            f" Nobody is in both: a yes needs a part 1 of {YES_FROM_SCORE} or more, which "
            "is the lower half of the line."
        )
    return " Some customers are in both."


def upper_half_in_words(high: int, customers: int) -> str:
    """How the number of customers with the word "high" follows from the rule.

    Part 1 is below 50 for the upper half of the line. Customers with the same score of the
    model share a part 1, so where such customers stand at the middle of the line, all of
    them are on the upper side, and the number is more than half.
    """
    if 2 * high == customers:
        return "it is exactly half of the list"
    if 2 * high == customers - 1:
        return (
            "it is half of the list, rounded down, because the list has an odd number of customers"
        )
    return (
        "it is more than half of the list, because customers with the same score of the "
        "model share a part 1, and some of them stand at the middle of the line"
    )


def the_order(tables: Tables) -> str:
    row = totals(tables)
    blocks = [
        wrap(
            "The purchase model gave every customer of the list a score for the week. The "
            "customers stand in a line, the highest score first. The list shows the place "
            "of a customer in that line and never the score itself: "
            "[step 2.3](replay.md) judged the scores as an order of the customers, and "
            "found them less sure as chances."
        )
    ]
    if row["customers_in_top_tenth"] is not None:
        blocks.append(
            wrap(
                f"**The top tenth: {whole(row['customers_in_top_tenth'])} customers.** It "
                f"is the first {in_a_word(TOP_PARTS)} of {PARTS_OF_THE_LINE} equal parts "
                "of the line, as in steps 2.2 and 2.3. The number follows from the rule, "
                "so it says nothing about the customers."
            )
        )
    if row["customers_with_a_high_chance"] is not None:
        blocks.append(
            wrap(
                f'**The word "{CHANCE_HIGH}": {whole(row["customers_with_a_high_chance"])} '
                f"customers, {share(row['share_with_a_high_chance'])} of the list.** A "
                f'customer has "{CHANCE_HIGH}" if their part 1 is below '
                f'{PART_IS_HIGH_FROM}, and "{CHANCE_LOW}" otherwise. That is the upper '
                "half of the line, so this number follows from the rule as well: "
                f"{upper_half_in_words(row['customers_with_a_high_chance'], row['customers'])}"
                ". A word for a half is coarse on purpose: the order is what was judged, "
                "and nothing finer than an order is claimed."
            )
        )
    # The two views hold the top tenth and the customers with a yes. Where one of those two
    # counts is not shown, the number of the views is not written either: next to the other
    # count it would hand the reader the one that is left out.
    numbers_of_the_views = (
        row["customers_in_top_tenth"],
        row["customers_with_a_yes"],
        row["customers_to_look_up"],
    )
    heading = (
        "**The customers to look up.**"
        if None in numbers_of_the_views
        else f"**The customers to look up: {whole(row['customers_to_look_up'])}.**"
    )
    blocks.append(
        wrap(
            f"{heading} Two views hold the customers that a person would look at first: "
            f"those in the top tenth, and those with a yes.{in_both(tables)} The two views "
            "are about single customers, so they are not public."
        )
    )
    blocks.append(sources("final_list_totals"))
    return "\n\n".join(blocks)


# ----------------------------------------------------------------------------------------
# The discount answer
# ----------------------------------------------------------------------------------------


def most_of_the_yes(rows: Rows, name: str, yes: str, of_all: object) -> tuple[str, float] | None:
    """The group that holds the most customers with a yes, and its share of all of them.

    Nothing if nobody has a yes, or if the count of all customers with a yes is not shown.
    A group whose count is not shown holds fewer than ten of them, so it cannot be the one
    with the most as long as another group shows ten or more.
    """
    known = [row for row in rows if row[yes]]
    if not known or not of_all:
        return None
    most = max(known, key=lambda row: row[yes])
    return str(most[name]), most[yes] / of_all


def highest_share(rows: Rows, name: str, column: str) -> tuple[str, float] | None:
    """The group with the highest share with a yes, among the groups whose share is shown.

    Nothing if no group shows a share above zero: then no group stands out.
    """
    known = [row for row in rows if row[column]]
    if not known:
        return None
    highest = max(known, key=lambda row: row[column])
    return str(highest[name]), float(highest[column])


def answer_table(tables: Tables) -> str:
    then = {str(group["customer_group"]): group for group in tested_groups(tables)}
    rows = []
    for group in by_group(tables):
        tested = then[str(group["customer_group"])]
        rows.append(
            [
                str(group["customer_group"]),
                count(group["customers"]),
                count(group["customers_with_a_yes"]),
                part(group["share_with_a_yes"], group["customers"] == 0),
                count(tested["scored_customers"]),
                count(tested["yes_customers"]),
                part(
                    tested["share_of_scored_customers_with_a_yes"],
                    tested["scored_customers"] == 0,
                ),
            ]
        )
    # The table has no row for all groups together. A total under a column with a part
    # that is not shown would hand the reader that part.
    day = first_tested_day(tables)
    return table(
        [
            "Customer group",
            "On the list",
            "With a yes",
            "Share of the group",
            f"Week from {day}: scored customers",
            "With a yes",
            "Share of the group",
        ],
        rows,
    )


def where_the_yes_are(tables: Tables) -> list[str]:
    """Which group holds most of the customers with a yes, on the list and in the test."""
    sentences = []
    on_the_list = most_of_the_yes(
        by_group(tables),
        "customer_group",
        "customers_with_a_yes",
        totals(tables)["customers_with_a_yes"],
    )
    if on_the_list:
        name, of_them = on_the_list
        sentences.append(
            f'Of the customers of the list with a yes, {share(of_them)} are in the group "{name}".'
        )
    in_the_test = most_of_the_yes(
        tested_groups(tables),
        "customer_group",
        "yes_customers",
        tested_weeks(tables)[0]["yes_customers"],
    )
    if in_the_test:
        name, of_them = in_the_test
        sentences.append(
            f"In the week from {first_tested_day(tables)} of the test, {share(of_them)} of "
            f'the customers with a yes were in the group "{name}".'
        )
    return sentences


def groups_without_a_yes(tables: Tables) -> str | None:
    """The groups of the list with customers of whom nobody has a yes."""
    names = [
        str(group["customer_group"])
        for group in by_group(tables)
        if group["customers"] != 0 and group["customers_with_a_yes"] == 0
    ]
    if not names:
        return None
    return (
        f"No customer of the {'group' if len(names) == 1 else 'groups'} {quoted(names)} "
        "has a yes on the list."
    )


def the_discount_answer(tables: Tables) -> str:
    day = first_tested_day(tables)
    blocks = [
        wrap(f"{how_many_have_a_yes(tables)} {what_a_yes_says(tables)} {a_yes_is_a_hint(tables)}"),
        wrap(
            "The score on the list is the score that was tested in "
            "[step 3.3](discount_score.md): both parts, the line of "
            f"{YES_FROM_SCORE} and the notes follow its unchanged rules, with the prices as "
            f"they were known on the morning of {day_text(THE_WEEK)}. The answer is never "
            "a percentage and never an amount."
        ),
    ]
    went_on = how_the_build_went_on(tables)
    if went_on:
        blocks.append(wrap(went_on))
    next_to = yes_next_to_the_live_weeks(tables)
    if next_to:
        blocks.append(wrap(f"**Next to the weeks that were tested.** {next_to} {NO_CAUSE}"))
    blocks.append(
        wrap(
            f"**By customer group.** Step 3.3 counted the answers by customer group for "
            f"one week, the week from {day}, with the groups of that day. The table and "
            "the chart set the list next to that week. The two are not the same groups of "
            "the same people: a customer can stand in another group twelve weeks later."
        )
    )
    in_words_of_the_groups = where_the_yes_are(tables)
    highest_on_the_list = highest_share(by_group(tables), "customer_group", "share_with_a_yes")
    if highest_on_the_list:
        name, of_the_group = highest_on_the_list
        in_words_of_the_groups.append(
            f'On the list, the share with a yes is highest in the group "{name}": '
            f"{share(of_the_group)} of its customers, among the groups whose share is shown."
        )
    without = groups_without_a_yes(tables)
    if without:
        in_words_of_the_groups.append(without)
    if in_words_of_the_groups:
        blocks.append(wrap(" ".join(in_words_of_the_groups)))
    blocks += [
        picture(
            "yes_on_the_list_by_group",
            "Two panels of bars with one row for each of the eight customer groups: the "
            "share of the group's customers whose answer is yes, on the final list and in "
            f"the week from {day} of the test of step 3.3.",
        ),
        answer_table(tables),
        sources(
            "final_list_totals",
            "final_list_by_group",
            "discount_score_by_group",
            "discount_score_weekly",
        ),
    ]
    return "\n\n".join(blocks)


# ----------------------------------------------------------------------------------------
# The four notes
# ----------------------------------------------------------------------------------------


def weekly_shares_of_the_notes(tables: Tables) -> dict[int, list[object]]:
    """The share of each note in each live week of step 3.3, by the number of the note."""
    return {
        number: [
            row["share_of_scored_customers"]
            for row in score_charts.notes(tables)
            if row["note_order"] == number
        ]
        for number in range(1, len(NOTES) + 1)
    }


def note_table(tables: Tables) -> str:
    weekly = weekly_shares_of_the_notes(tables)
    lines = []
    for note, (_, of_all_weeks) in zip(by_note(tables), tested_notes(tables), strict=True):
        of_the_weeks = weekly[note["note_order"]]
        # The lowest and the highest share of a week are named only if the share of every
        # week is shown: a week that is left out could be either of them.
        complete = bool(of_the_weeks) and None not in of_the_weeks
        lines.append(
            (
                note,
                note["share_of_customers"],
                of_all_weeks,
                min(of_the_weeks) if complete else None,
                max(of_the_weeks) if complete else None,
            )
        )
    # As many digits as it takes to tell the shares of a row apart, in every row.
    digits = max(
        digits_for(*[float(value) for value in line[1:] if value is not None]) for line in lines
    )

    def as_text(value: object) -> str:
        return NOT_SHOWN if value is None else share(float(value), digits)

    rows = [
        [
            str(note["note_order"]),
            NOTE_SENTENCES[note["note_order"] - 1],
            count(note["customers"]),
            as_text(on_the_list),
            as_text(of_all_weeks),
            as_text(lowest),
            as_text(highest),
        ]
        for note, on_the_list, of_all_weeks, lowest, highest in lines
    ]
    return table(
        [
            "",
            "The note",
            "Customers of the list",
            "Share of the list",
            f"The {LIVE_WEEKS} live weeks: share of all",
            "Lowest share of a week",
            "Highest share of a week",
        ],
        rows,
        words=2,
    )


def notes_next_to_the_weeks(tables: Tables) -> str:
    """Where the share of each note on the list lies, set against the single live weeks."""
    weekly = weekly_shares_of_the_notes(tables)
    found: dict[str, list[str]] = {WITHIN: [], BELOW: [], ABOVE: []}
    unknown = []
    for note in by_note(tables):
        name = NOTES[note["note_order"] - 1]
        of_the_weeks = weekly[note["note_order"]]
        if note["share_of_customers"] is None or not of_the_weeks or None in of_the_weeks:
            unknown.append(name)
        else:
            found[lies(note["share_of_customers"], of_the_weeks)].append(name)
    if len(found[WITHIN]) == len(NOTES):
        return (
            f"For each of the {in_a_word(len(NOTES))} notes, the share of the list lies "
            "within what the single live weeks of the test showed."
        )
    sentences = []
    for where in (ABOVE, BELOW):
        if found[where]:
            sentences.append(
                f"The share of the {'note' if len(found[where]) == 1 else 'notes'} "
                f"{quoted(found[where])} on the list lies {where} that of every single "
                "live week of the test."
            )
    if found[WITHIN]:
        sentences.append(
            f"For the {'note' if len(found[WITHIN]) == 1 else 'notes'} "
            f"{quoted(found[WITHIN])} it lies within what the single live weeks showed."
        )
    if unknown:
        sentences.append(
            f"For the {'note' if len(unknown) == 1 else 'notes'} {quoted(unknown)} the two "
            "cannot be set side by side, because a figure is not shown."
        )
    return " ".join(sentences)


def the_notes(tables: Tables) -> str:
    return "\n\n".join(
        [
            wrap(
                "Every customer of the list has exactly one note. The first note is the "
                "note of a yes, so it counts the customers with a yes once more. The "
                f"table sets the list next to the {LIVE_WEEKS} live weeks of step 3.3: "
                "the share of each note over all those weeks together, where a customer "
                "with a score in three weeks counts three times, and the lowest and the "
                "highest share of a single week."
            ),
            wrap(f"{notes_next_to_the_weeks(tables)} {NO_CAUSE}"),
            picture(
                "notes_of_the_list",
                f"Two panels of bars with one row for each of the {in_a_word(len(NOTES))} "
                "notes: the share of the customers who get the note, on the final list "
                f"and over the {LIVE_WEEKS} live weeks of step 3.3 together.",
            ),
            note_table(tables),
            wrap(
                "The notes say what a person of the marketing team might try, in words. "
                "They are not results: this project shows nobody anything and sends "
                "nothing to anybody, so no note has been tried on a customer. And the "
                "notes follow from the discount score. "
                f"{what_a_yes_says(tables)}"
            ),
            sources("final_list_by_note", "discount_score_by_note"),
        ]
    )


# ----------------------------------------------------------------------------------------
# How much is known
# ----------------------------------------------------------------------------------------


def knowledge_table(tables: Tables) -> str:
    nobody_has_a_yes = totals(tables)["customers_with_a_yes"] == 0
    rows = [
        [
            LEVELS[KNOWLEDGE.index(str(level["how_much_we_know"]))],
            count(level["customers"]),
            part(level["share_of_customers"]),
            count(level["customers_with_a_yes"]),
            part(level["share_with_a_yes"], level["customers"] == 0),
            part(share_of_the_yes(level, tables), nobody_has_a_yes),
        ]
        for level in by_knowledge(tables)
    ]
    return table(
        [
            "How much we know",
            "Customers of the list",
            "Share of the list",
            "With a yes",
            "Share of the level with a yes",
            "Share of all customers with a yes",
        ],
        rows,
    )


def levels_in_words(shares: Sequence[object]) -> str | None:
    """The three shares of a line of the levels, as a part of a sentence."""
    if None in shares:
        return None
    high, medium, low = (share(float(value)) for value in shares)
    return (
        f'{high} have the level "{KNOWLEDGE[0]}", {medium} the level "{KNOWLEDGE[1]}" and '
        f'{low} the level "{KNOWLEDGE[2]}"'
    )


def most_common_level(tables: Tables) -> str | None:
    """Which level most customers with a yes have, and whether it is more than half."""
    _, of_the_yes = knowledge_shares(tables)
    if None in of_the_yes:
        return None
    highest = max(of_the_yes)
    at_the_top = [
        name for name, value in zip(KNOWLEDGE, of_the_yes, strict=True) if value == highest
    ]
    if len(at_the_top) != 1:
        return None
    if highest > 0.5:
        return f'So more than half of the customers with a yes have the level "{at_the_top[0]}".'
    return (
        f'So the level "{at_the_top[0]}" is the most common one among the customers with '
        "a yes, and it holds no more than half of them."
    )


def what_the_levels_cannot_show(tables: Tables) -> str:
    """What the table by level can and cannot say, by what the test of step 3.3 found."""
    second = discount_score.the_check(tables).reduced_share_later
    opening = (
        "This table is a new look, and it was written down on the decisions page before it "
        "was taken. It has no pass line and tests nothing."
    )
    if second.holds:
        return (
            f"{opening} It shows on how many pieces the part 2 of a customer rests, for "
            "the week of the list and for no other."
        )
    return (
        f"{opening} Step 3.3 had left one thing unlooked at when its second pass line was "
        "missed: on how many pieces the part 2 of the customers with a yes rests. The "
        "table shows that for the week of the list. It cannot show why the second pass "
        "line was missed: it is about another week, and it says nothing about what these "
        "customers paid later."
    )


def how_much_is_known(tables: Tables) -> str:
    of_all, of_the_yes = knowledge_shares(tables)
    blocks = [
        wrap(
            "Part 2 of the discount score is a share of the pieces that a customer bought "
            f"in the {ON_THE_LIST_WEEKS} weeks before the week, pulled towards the average "
            "of all customers of the list. A share of two pieces says little about a "
            "customer. So the list tells its reader on how many pieces part 2 rests, in "
            "three levels."
        )
    ]
    sentences = []
    everybody = levels_in_words(of_all)
    if everybody:
        sentences.append(f"Of all customers of the list, {everybody}.")
    with_a_yes = levels_in_words(of_the_yes)
    if with_a_yes:
        sentences.append(f"Of the customers with a yes, {with_a_yes}.")
        most_common = most_common_level(tables)
        if most_common:
            sentences.append(most_common)
    low_level = low_level_in_words(tables)
    if low_level:
        sentences.append(low_level)
    if sentences:
        blocks.append(wrap(" ".join(sentences)))
    blocks += [
        picture(
            "how_much_is_known",
            "Two panels of bars with one row for each of the three levels of how much is "
            "known about a customer: the share of all customers of the final list at the "
            "level, and the share of the customers with a yes at the level.",
        ),
        knowledge_table(tables),
        wrap(what_the_levels_cannot_show(tables)),
        sources("final_list_by_knowledge", "final_list_totals"),
    ]
    return "\n\n".join(blocks)


# ----------------------------------------------------------------------------------------
# The twelve products
# ----------------------------------------------------------------------------------------


def how_full_the_lists_are(tables: Tables) -> str:
    row = totals(tables)
    places = LIST_PLACES * row["customers"]
    if row["products_on_the_lists"] == places:
        return (
            f"Every list is full: the lists hold {whole(row['products_on_the_lists'])} "
            f"products, {in_a_word(LIST_PLACES)} for each customer, and "
            f"{whole(row['different_products'])} different products stand on at least one "
            "list."
        )
    return (
        f"Not every list is full: the lists hold {whole(row['products_on_the_lists'])} "
        f"products in {whole(places)} places, and {whole(row['different_products'])} "
        "different products stand on at least one list."
    )


def products_by_source(rows: list[dict[str, Row]], column: str) -> list[float] | None:
    """Of all products of some lists: the share that comes from each source.

    Nothing if a count of a place is not shown, or if the lists hold no product at all.
    """
    counts = [[row[name][column] for row in rows] for name in SOURCES]
    if any(None in of_a_source for of_a_source in counts):
        return None
    of_all = sum(sum(of_a_source) for of_a_source in counts)
    if not of_all:
        return None
    return [sum(of_a_source) / of_all for of_a_source in counts]


def sources_in_words(tables: Tables) -> list[str]:
    """What the lists are made of over all places, on the list and in the live weeks."""
    sentences = []
    on_the_list = products_by_source(by_source(tables), "customers_with_the_source")
    if on_the_list:
        before, together, best = (share(value) for value in on_the_list)
        sentences.append(
            f"Of all products on the lists, {before} are products that the customer had "
            f"bought in the {ON_THE_LIST_WEEKS} weeks before, {together} come from "
            f'"{BOUGHT_TOGETHER}" and {best} are best-sellers that the customer had not '
            "bought."
        )
    in_the_live_weeks = products_by_source(tested_sources(tables), "customer_weeks_with_the_source")
    if in_the_live_weeks:
        before, together, best = (share(value) for value in in_the_live_weeks)
        sentences.append(f"On the lists of the live weeks it was {before}, {together} and {best}.")
    return sentences


def first_and_last_place(tables: Tables) -> list[str]:
    """How often the first and the last place hold a product that was bought before."""
    sentences = []
    on_the_list = [row[BOUGHT_BEFORE]["share_of_customers"] for row in by_source(tables)]
    if on_the_list[0] is not None and on_the_list[-1] is not None:
        sentences.append(
            "The first place of a list holds a product bought before on "
            f"{share(on_the_list[0])} of the lists, and the last place on "
            f"{share(on_the_list[-1])}."
        )
    in_the_live_weeks = [
        row[BOUGHT_BEFORE]["share_of_customer_weeks"] for row in tested_sources(tables)
    ]
    if in_the_live_weeks[0] is not None and in_the_live_weeks[-1] is not None:
        sentences.append(
            f"On the lists of the live weeks it was {share(in_the_live_weeks[0])} and "
            f"{share(in_the_live_weeks[-1])}."
        )
    return sentences


def source_table(tables: Tables) -> str:
    rows = [
        [
            str(place),
            *[part(on_the_list[name]["share_of_customers"]) for name in SOURCES],
            *[part(in_the_live_weeks[name]["share_of_customer_weeks"]) for name in SOURCES],
        ]
        for place, (on_the_list, in_the_live_weeks) in enumerate(
            zip(by_source(tables), tested_sources(tables), strict=True), start=1
        )
    ]
    return table(
        [
            "Place",
            *[f"The list: {name}" for name in SOURCES],
            *[f"Live weeks: {name}" for name in SOURCES],
        ],
        rows,
    )


def the_products(tables: Tables) -> str:
    lists = judged_lists.the_check(tables)
    blocks = [
        wrap(
            f"Every customer of the list has up to {in_a_word(LIST_PLACES)} products, in "
            "the order in which the product model puts them. They are made by the "
            "unchanged rules of the ranked list of [step 4.2](ranked_lists.md), for the "
            f"week from {day_text(THE_WEEK)}. {how_full_the_lists_are(tables)}"
        ),
        wrap(
            "**One thing is new.** In steps 4.2 and 4.3 a list was made only for the "
            "customers who bought in a week, because only for them can a list be set "
            "against what was bought. Nobody knows who buys in the week of the list, so "
            f'here everybody has one. The verdict of step 4.3, "{lists.verdict}", is a '
            "verdict on the lists of buyers."
        ),
        wrap(
            "**Where the products come from.** A product of a list comes from one of "
            f'three sources, by the one rule of steps 4.2 and 4.3. "{BOUGHT_BEFORE}": the '
            f"customer bought the product in the {ON_THE_LIST_WEEKS} weeks before the "
            f'week. "{BEST_SELLERS}": they did not, and it is one of the '
            f'{in_a_word(LIST_PLACES)} best-sellers of the week before. "{BOUGHT_TOGETHER}"'
            ": neither of the two, so other customers bought it on the same day as a "
            "product of this customer."
        ),
    ]
    in_words_of_the_sources = sources_in_words(tables) + first_and_last_place(tables)
    if in_words_of_the_sources:
        blocks.append(wrap(" ".join(in_words_of_the_sources)))
    blocks += [
        wrap(
            "The two kinds of lists are not alike, so no conclusion is drawn from a "
            "difference between them: the lists of the live weeks belong to the buyers of "
            "a week, and the lists of the final list to everybody who bought in the "
            f"{ON_THE_LIST_WEEKS} weeks before."
        ),
        picture(
            "sources_of_the_lists",
            "Three small charts, one for each source of a product, with two lines over "
            f"the places 1 to {LIST_PLACES} of a list: the share of the lists whose "
            "product at the place comes from the source, for the final list and for the "
            f"lists of the {LIVE_WEEKS} live weeks of step 4.3.",
        ),
        source_table(tables),
        wrap(
            "No product is named on this page. The names stand on the list itself, which "
            "is not public."
        ),
        sources("final_list_totals", "final_list_by_source", "judged_lists_by_source"),
    ]
    return "\n\n".join(blocks)


# ----------------------------------------------------------------------------------------
# The two models behind the list
# ----------------------------------------------------------------------------------------


def with_its_share(top: object, bottom: object) -> str:
    """A count with its share of another count in brackets: "725,778 (0.6%)"."""
    of_them = one_of(top, bottom)
    return whole(top) if of_them is None else f"{whole(top)} ({share(of_them)})"


def models_table(tables: Tables) -> str:
    row = models(tables)
    judged_order = tables["replay_model"][0]
    judged_lists_model = tables["judged_lists_model"][0]
    rows = [
        ["**The purchase model**", str(row["purchase_model"]), str(judged_order["model"])],
        [
            "The weeks it learned from",
            from_to(
                row["purchase_model_first_training_week"],
                row["purchase_model_last_training_week"],
            ),
            from_to(judged_order["first_training_week"], judged_order["last_training_week"]),
        ],
        [
            "Scored customers of those weeks, counted once for each week",
            whole(row["purchase_model_customer_weeks"]),
            whole(judged_order["training_customer_weeks"]),
        ],
        [
            "Of them bought in their week",
            with_its_share(
                row["purchase_model_customer_weeks_that_bought"],
                row["purchase_model_customer_weeks"],
            ),
            with_its_share(
                judged_order["training_customer_weeks_that_bought"],
                judged_order["training_customer_weeks"],
            ),
        ],
        [
            "Scores it gave",
            f"{whole(row['scored_customers'])}, one for each customer of the list",
            f"{whole(judged_order['scored_customer_weeks'])}, over "
            f"{judged_order['scored_weeks']} weeks",
        ],
        ["**The product model**", str(row["product_model"]), str(judged_lists_model["model"])],
        [
            "The weeks it learned from",
            from_to(
                row["product_model_first_training_week"],
                row["product_model_last_training_week"],
            ),
            from_to(
                judged_lists_model["first_training_week"],
                judged_lists_model["last_training_week"],
            ),
        ],
        [
            "Buyers of those weeks, counted once for each week",
            whole(row["product_model_customer_weeks"]),
            whole(judged_lists_model["training_customer_weeks"]),
        ],
        [
            "Their candidates",
            whole(row["product_model_candidates"]),
            whole(judged_lists_model["training_candidates"]),
        ],
        [
            "Of them bought in the week",
            with_its_share(row["product_model_candidates_bought"], row["product_model_candidates"]),
            with_its_share(
                judged_lists_model["training_candidates_bought"],
                judged_lists_model["training_candidates"],
            ),
        ],
        [
            "Candidates it learned from",
            whole(row["product_model_candidates_learned_from"]),
            whole(judged_lists_model["candidates_learned_from"]),
        ],
        [
            "Lists it made",
            f"{whole(row['customers_with_a_list'])}, one for each customer of the list",
            f"{whole(judged_lists_model['customer_weeks_with_a_list'])}, one for each "
            f"buyer of each of {judged_lists_model['list_weeks']} weeks",
        ],
        [
            "Candidates those lists were picked from",
            whole(row["candidates_of_the_lists"]),
            whole(judged_lists_model["candidates_of_the_lists"]),
        ],
    ]
    return table_of_words(["", "The model of the list", "The model that was judged"], rows, words=3)


def the_models(tables: Tables) -> str:
    return "\n\n".join(
        [
            wrap(
                "Two models stand behind the list. The purchase model puts the customers "
                "in order: it is the model that the comparison of "
                "[step 2.2](model_comparison.md) named, and the job reads its name and "
                "compares nothing. The product model puts the candidates of a customer in "
                "order: it is the model of the ranked list of "
                "[step 4.2](ranked_lists.md). Both learned once more for the list, each "
                "once, with the settings of its step, and neither was tuned, compared or "
                "changed."
            ),
            wrap(not_judged_themselves()),
            models_table(tables),
            wrap(
                "The table sets each model of the list next to the model of the same kind "
                "that was judged on the live weeks. The two columns count other weeks, so "
                "their figures differ, and nothing is read from a difference."
            ),
            sources("final_list_models", "replay_model", "judged_lists_model"),
        ]
    )


# ----------------------------------------------------------------------------------------
# The parts at the end of the page
# ----------------------------------------------------------------------------------------


def buyers_without_a_score(tables: Tables) -> str:
    """How many buyers of the live weeks had no score, as a sentence, if the tables say so."""
    weeks = live_weeks(tables)
    without = added_up(weeks, "buying_customers_not_scored")
    everybody = added_up(weeks, "buying_customers")
    if without is None or not everybody:
        return ""
    return (
        f" In the live weeks {share(without / everybody)} of the buyers had no score, so "
        "they would not have stood on a list of their week."
    )


def no_ordinary_year(tables: Tables) -> str:
    """The weeks without sales through channel 1 that both models learned from, as a sentence."""
    all_weeks = sorted(tables["kpi_weekly"], key=lambda week: week["week_start"])
    runs = weeks_without_channel_1(all_weeks)
    inside = weeks_inside(LEARNED_FROM, runs)
    if not inside:
        return ""
    reached = [(start, end) for start, end in runs if weeks_inside(LEARNED_FROM, [(start, end)])]
    stretches = in_words([f"from {day_text(start)} to {day_text(end)}" for start, end in reached])
    return (
        f" Nothing was sold through sales channel 1 {stretches}, and "
        f"{in_a_word(len(inside))} of the {LEARNS_FROM_WEEKS} weeks that the two models "
        f"learned from {'lies' if len(inside) == 1 else 'lie'} in that time."
    )


def lead_of_the_model(tables: Tables) -> str:
    """The order of the model next to the simple rule in the live weeks, in a few words."""
    weeks = live_weeks(tables)
    by_model, by_rule = found(weeks, MODEL), found(weeks, rule_to_beat(tables))
    if by_model > by_rule:
        if 2 * by_rule > by_model:
            return "the model is ahead, and a rule without a model gets most of the way"
        return "the model is ahead of a rule without a model"
    if by_model == by_rule:
        return "the model and a rule without a model found equally many buyers"
    return "a rule without a model found more buyers than the model"


def cannot_say(tables: Tables) -> str:
    weeks = live_weeks(tables)
    rule = rule_to_beat(tables)
    model_found, rule_found = told_apart(
        share_of_all_found(weeks, MODEL), share_of_all_found(weeks, rule)
    )
    return bullets(
        [
            "**How good the list is.** Nothing about its week can be checked: the data "
            f"ends on {day_text(LAST_DAY_OF_THE_DATA)}. Whoever reads the list reads what "
            "a method gives, and the method was tested on other weeks.",
            "**How good its two models are.** Neither model of the list was itself judged. "
            "Each is made by a recipe that was judged on the live weeks, with the same "
            "settings and as many weeks to learn from.",
            "**A chance of buying.** The order is an order and no chance. In the live "
            f"weeks the top tenth of the order held {model_found} of all buyers, and the "
            f'top tenth of the simple rule "{NAME_OF_RULE[rule]}" {rule_found}: '
            f"{lead_of_the_model(tables)}.",
            "**What a list of products does.** The ranked list was judged on buyers only, "
            "and a product of a list that was bought was never an effect of the list, "
            "because nobody was shown one.",
            f"**Whether a discount works.** {what_a_yes_says(tables)} H&M's data holds "
            "purchases only and never says who was offered a discount, so nothing in it "
            'can show what a discount changes. And "reduced" is a guess: the '
            "[markdown check](markdown_check.md) of step 1.3 asked whether a reduced price "
            'can be read from the prices, and its answer was "no".',
            "**Whether the notes help.** No note is tested. The data holds nobody who was "
            "shown a combo or something new.",
            "**Anything for today.** The data ends in September 2020, after a year that "
            f"was no ordinary one.{no_ordinary_year(tables)} The list shows a method and "
            "is no advice for today.",
            f"**Anything about customers who are not on it.** A customer without a "
            f"purchase in the {ON_THE_LIST_WEEKS} weeks before the week is not on the "
            "list, and neither is somebody who buys for the first time in the week."
            f"{buyers_without_a_score(tables)}",
            "**Anything about a single customer.** Every figure of this page is a total. "
            "The list itself, its views and the tables of the two jobs are not public.",
        ]
    )


def can_change() -> str:
    return "\n\n".join(
        [
            wrap(
                "These are choices that a reader may reasonably make otherwise. Each change "
                "is a new build with new figures, and it is written down on "
                "[the decisions page](decisions.md) before its totals are looked at."
            ),
            bullets(
                [
                    "The week of the list.",
                    f"Who is on it: today everybody who bought in the {ON_THE_LIST_WEEKS} "
                    "weeks before.",
                    "What the two models learn from, and whether they learn once more at "
                    "all. The other way is to keep the two models of the live weeks, which "
                    "were judged and know nothing of the summer of 2020.",
                    "Which customers the two look-up views hold.",
                    f'The two limits of "how much we know", {KNOWN_HIGH_FROM_PIECES} and '
                    f"{KNOWN_MEDIUM_FROM_PIECES} pieces, and the words of the list.",
                    "What the tables of totals show.",
                    "The discount score itself: keep it and say what its test found, "
                    "change it and test it again on other weeks, or leave out the yes or "
                    "no. The list is stored as facts, and the score, the answer and the "
                    "note follow from them in a view, so another way changes that view and "
                    "no list is made again.",
                ]
            ),
        ]
    )


def comes_next() -> str:
    return wrap(
        "Step 5.2: the small tables of totals that the dashboard still lacks. The dashboard "
        "itself reads only tables of totals, never the list. The owner of the project "
        "starts each step."
    )


def how_made(run: str) -> str:
    folder = FINAL_LIST.folder.as_posix()
    return bullets(
        [
            "Two jobs run before dbt builds the list. The first lets the purchase model "
            f"learn from the {LEARNS_FROM_WEEKS} weeks before the week of the list and "
            "writes one score for each customer of the list. The second makes the "
            "products of each customer by the program of step 4.2. Their logs show counts "
            "and times, never the name of a model and nothing about how good a list is.",
            "dbt stores the list in `marts.fct_final_list`, one row for each customer, "
            "with facts only: the group, what the customer bought, the place, the two "
            "parts of the discount score and the sources of the products. The view "
            "`marts.final_list` adds what follows from the facts: the score, the answer, "
            "the note, the word for the chance of buying and how much is known. All of "
            "these are about single customers, so nothing public reads them.",
            "dbt then builds six small result tables in the dataset `reporting`, which "
            "hold totals only. The SQL is in "
            "[dbt/models/reporting](../dbt/models/reporting), in the files whose names "
            "start with `final_list`.",
            "Thirteen checks run at every build. They count the list a second time, from "
            "the purchases themselves or from the tables of the two jobs: who is on it, "
            "what each customer bought before the week, the regular prices, the order, "
            "the top tenth, both parts, the group, the source of every product, the "
            "answers that follow in the view, the look-up views, the six tables of totals "
            "and what the two models learned from. A build fails if anything on the list "
            "uses a purchase or a price from the first day of its week or later.",
            "Tests on made-up customers who stand on each side of every limit work the "
            "whole list and all six result tables out a second time in plain Python, add "
            "purchases from the first day of the week on and expect the same list, and "
            "make the SQL and the jobs look ahead on purpose to see the guards fail "
            "([tests/test_final_list.py](../tests/test_final_list.py)).",
            'The job "Build the final list" builds the list from the full data. The job '
            '"Print the answers" then prints the result tables: '
            f"[this run]({REPOSITORY}/actions/runs/{run}). Only totals are printed, and no "
            f"count of 1 to {SMALLEST_GROUP - 1} customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            "fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.final_page` draws the charts and writes this "
            "page from the saved tables. Before it writes, it compares the six tables with "
            "each other, with the customer groups of step 2B.2 and with the models that "
            "were judged in steps 2.3 and 4.3. A test writes the page once more and "
            "compares, so the page and the tables cannot drift apart.",
        ]
    )


# ----------------------------------------------------------------------------------------
# What has to be true of the tables before the page is written
# ----------------------------------------------------------------------------------------


def check_the_totals(tables: Tables) -> None:
    rows = tables["final_list_totals"]
    holds(
        len(rows) == 1 and rows[0]["week_start"] == THE_WEEK,
        f"The list is made for one week, the week from {day_text(THE_WEEK)}.",
    )
    row = rows[0]
    customers = row["customers"]
    holds(
        customers is not None and customers > 0,
        "The number of customers of the list is shown, and the list is not empty.",
    )
    top, high, yes, looked_up = (
        row["customers_in_top_tenth"],
        row["customers_with_a_high_chance"],
        row["customers_with_a_yes"],
        row["customers_to_look_up"],
    )
    holds(
        same(top, top_tenth_of(customers)),
        f"The top tenth is the first {TOP_PARTS} of {PARTS_OF_THE_LINE} equal parts of the line.",
    )
    holds(
        high is None or customers - 1 <= 2 * high <= 2 * customers,
        f'At least the upper half of the line has the word "{CHANCE_HIGH}".',
    )
    holds(
        at_most(yes, customers)
        and at_most(top, looked_up)
        and at_most(yes, looked_up)
        and at_most(looked_up, customers)
        and (None in (top, yes, looked_up) or looked_up <= top + yes),
        "The look-up views hold the top tenth and the customers with a yes, and nobody else.",
    )
    holds(
        fits(row["share_with_a_high_chance"], high, customers)
        and fits(row["share_with_a_yes"], yes, customers),
        "Each share of the totals is one of its counts divided by the customers of the list.",
    )
    products, different = row["products_on_the_lists"], row["different_products"]
    holds(
        products is not None
        and different is not None
        and 0 <= different <= products <= LIST_PLACES * customers
        and (products == 0) == (different == 0),
        f"No list holds more than {LIST_PLACES} products, and the different products are "
        "products of the lists.",
    )


def check_the_groups(tables: Tables) -> None:
    rows = by_group(tables)
    row = totals(tables)
    holds(
        [group["customer_group"] for group in rows] == list(GROUPS)
        and [group["group_order"] for group in rows] == list(range(1, len(GROUPS) + 1)),
        "The list is shown for the eight customer groups of step 2B.1.",
    )
    holds(
        same(added_up(rows, "customers"), row["customers"])
        and same(added_up(rows, "customers_with_a_yes"), row["customers_with_a_yes"]),
        "The groups add up to the customers of the list, and to its customers with a yes.",
    )
    holds(
        all(
            at_most(group["customers_with_a_yes"], group["customers"])
            and fits(group["share_of_customers"], group["customers"], row["customers"])
            and fits(group["share_with_a_yes"], group["customers_with_a_yes"], group["customers"])
            for group in rows
        ),
        "Each share of a customer group is one of its counts divided by another.",
    )
    holds(
        all(
            group["customers"] == 0
            for group in rows
            if group["customer_group"] in (GONE, NO_PURCHASE_YET)
        ),
        f"A customer who had not bought in the {ON_THE_LIST_WEEKS} weeks before the week "
        "is not on the list.",
    )
    of_step_2b2 = later_groups(tables)
    holds(
        all(
            group["customer_group"] in of_step_2b2
            and same(group["customers"], of_step_2b2[group["customer_group"]])
            for group in rows
            if group["customer_group"] not in (GONE, NO_PURCHASE_YET)
        ),
        "Each customer group of the list has the customers that step 2B.2 counted for the "
        "same day.",
    )


def check_the_notes(tables: Tables) -> None:
    rows = by_note(tables)
    row = totals(tables)
    holds(
        [note["note_order"] for note in rows] == list(range(1, len(NOTES) + 1))
        and all(note["note"] == NOTES[note["note_order"] - 1] for note in rows),
        "The list has its four notes.",
    )
    holds(
        same(added_up(rows, "customers"), row["customers"]),
        "Every customer of the list has exactly one note.",
    )
    holds(
        same(rows[0]["customers"], row["customers_with_a_yes"]),
        "The first note is the note of the customers with a yes.",
    )
    holds(
        all(fits(note["share_of_customers"], note["customers"], row["customers"]) for note in rows),
        "The share of a note is its customers divided by the customers of the list.",
    )


def check_the_levels(tables: Tables) -> None:
    rows = by_knowledge(tables)
    row = totals(tables)
    holds(
        [level["how_much_we_know"] for level in rows] == list(KNOWLEDGE)
        and [level["knowledge_order"] for level in rows] == list(range(1, len(KNOWLEDGE) + 1)),
        'The list has its three levels of "how much we know".',
    )
    holds(
        same(added_up(rows, "customers"), row["customers"])
        and same(added_up(rows, "customers_with_a_yes"), row["customers_with_a_yes"]),
        "The three levels add up to the customers of the list, and to its customers with a yes.",
    )
    holds(
        all(
            at_most(level["customers_with_a_yes"], level["customers"])
            and fits(level["share_of_customers"], level["customers"], row["customers"])
            and fits(level["share_with_a_yes"], level["customers_with_a_yes"], level["customers"])
            for level in rows
        ),
        "Each share of a level is one of its counts divided by another.",
    )


def check_the_sources(tables: Tables) -> None:
    rows = tables["final_list_by_source"]
    row = totals(tables)
    holds(
        sorted((source["source_order"], source["place"]) for source in rows)
        == [
            (order, place)
            for order in range(1, len(SOURCES) + 1)
            for place in range(1, LIST_PLACES + 1)
        ]
        and all(source["source_name"] == SOURCES[source["source_order"] - 1] for source in rows),
        f"Each of the three sources has its {LIST_PLACES} places.",
    )
    holds(
        all(source["customers"] == row["customers"] for source in rows),
        "Every customer of the list has a list of products.",
    )
    holds(
        all(
            at_most(source["customers_with_the_source"], source["customers"])
            and fits(
                source["share_of_customers"],
                source["customers_with_the_source"],
                source["customers"],
            )
            for source in rows
        ),
        "The share of a source at a place is its customers divided by the customers with a list.",
    )
    at_a_place = [
        added_up(list(place.values()), "customers_with_the_source") for place in by_source(tables)
    ]
    holds(
        all(at_most(products, row["customers"]) for products in at_a_place),
        "A place of a list holds one product, from one source.",
    )
    holds(
        all(
            at_most(later, earlier)
            for earlier, later in zip(at_a_place, at_a_place[1:], strict=False)
        ),
        "A list is filled from its first place on, so no place holds more products than "
        "the place before it.",
    )
    holds(
        None in at_a_place or sum(at_a_place) == row["products_on_the_lists"],
        "The places add up to the products on the lists.",
    )


def check_the_models(tables: Tables) -> None:
    holds(
        len(tables["final_list_models"]) == 1
        and len(tables["replay_model"]) == 1
        and len(tables["judged_lists_model"]) == 1,
        "The table of the models has one row, and so has each table of a judged model.",
    )
    row = models(tables)
    holds(
        row["week_start"] == THE_WEEK
        and all(
            row[f"{model}_first_training_week"] == LEARNED_FROM[0]
            and row[f"{model}_last_training_week"] == LEARNED_FROM[-1]
            and row[f"{model}_training_weeks"] == len(LEARNED_FROM) == LEARNS_FROM_WEEKS
            for model in ("purchase_model", "product_model")
        ),
        f"Both models learned from the {LEARNS_FROM_WEEKS} weeks before the week of the list.",
    )
    holds(
        row["scored_customers"] == totals(tables)["customers"] == row["customers_with_a_list"],
        "Every customer of the list has a score of the purchase model and a list of products.",
    )
    holds(
        row["purchase_model"] == tables["replay_model"][0]["model"],
        "The purchase model of the list is the model that was judged in the replay of step 2.3.",
    )
    holds(
        row["product_model"] == tables["judged_lists_model"][0]["model"],
        "The product model of the list is of the kind that was judged in step 4.3.",
    )
    first_live_week = tested_weeks(tables)[0]["week_start"]
    holds(
        all(
            judged["training_weeks"] == LEARNS_FROM_WEEKS
            and judged["first_training_week"] + timedelta(weeks=LEARNS_FROM_WEEKS)
            == judged["last_training_week"] + timedelta(weeks=1)
            == first_live_week
            for judged in (tables["replay_model"][0], tables["judged_lists_model"][0])
        ),
        f"The two models that were judged learned from the {LEARNS_FROM_WEEKS} weeks before "
        "the live weeks.",
    )
    weeks_that_bought = row["purchase_model_customer_weeks_that_bought"]
    bought, learned_from = (
        row["product_model_candidates_bought"],
        row["product_model_candidates_learned_from"],
    )
    holds(
        0 <= weeks_that_bought <= row["purchase_model_customer_weeks"]
        and 0 <= bought <= learned_from <= row["product_model_candidates"],
        "What a model learned from is a part of what its weeks hold.",
    )
    holds(
        totals(tables)["products_on_the_lists"] <= row["candidates_of_the_lists"],
        "Every product on a list was picked from the candidates of the lists.",
    )


def check_the_tested_weeks(tables: Tables) -> None:
    """The tables of the earlier steps have the rows that this page reads."""
    weeks = tested_weeks(tables)
    holds(
        len(weeks) == LIVE_WEEKS
        and all(
            later["week_start"] - earlier["week_start"] == timedelta(days=7)
            for earlier, later in zip(weeks, weeks[1:], strict=False)
        )
        and weeks[-1]["week_start"] + timedelta(days=7) == THE_WEEK,
        f"The discount score was tested on the {LIVE_WEEKS} weeks before the week of the list.",
    )
    holds(
        [week["week_start"] for week in live_weeks(tables)]
        == [week["week_start"] for week in weeks],
        "The replay of step 2.3 has the same live weeks.",
    )
    holds(
        [group["customer_group"] for group in tested_groups(tables)] == list(GROUPS),
        "Step 3.3 counted the answers for the eight customer groups.",
    )
    holds(
        [(row["week_start"], row["note_order"]) for row in score_charts.notes(tables)]
        == [(week["week_start"], number) for week in weeks for number in range(1, len(NOTES) + 1)],
        "Step 3.3 counted the four notes of every live week.",
    )
    holds(
        set(score_charts.totals(tables)) >= {ALL_SCORED, YES_BY_THE_SCORE},
        "Step 3.3 counted the customers with a yes over all live weeks.",
    )
    places = tested_sources(tables)
    holds(
        len(places) == LIST_PLACES and all(set(place) == set(SOURCES) for place in places),
        f"Step 4.3 counted the three sources at each of the {LIST_PLACES} places.",
    )
    holds(
        set(LEARNED_FROM) <= {week["week_start"] for week in tables["kpi_weekly"]},
        "The weekly sales of step 1.2 hold every week that the two models learned from.",
    )


def check_the_tables(tables: Tables) -> None:
    """Stop unless the tables fit together, and fit the tables of the steps before."""
    try:
        discount_score.the_check(tables)
        judged_lists.the_check(tables)
    except (discount_score.ScoreError, ValueError) as problem:
        raise FindingsError(str(problem)) from None
    check_the_totals(tables)
    check_the_groups(tables)
    check_the_notes(tables)
    check_the_levels(tables)
    check_the_sources(tables)
    check_the_models(tables)
    check_the_tested_weeks(tables)


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds all six sets of saved result tables."""
    check_the_tables(tables)
    day = day_text(THE_WEEK)
    blocks = [
        "# The final list: one row for each customer, for the week after the data ends",
        "<!-- This page is written by src/retail/reports/final_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            "For a fashion retailer, this project asks three questions: who is likely to "
            "buy, what to show them, and who really needs a discount. Stages 2, 4 and 3 "
            "answered them one by one, each on weeks that could be checked. This page is "
            "step 5.1. It puts the three answers into one table, the final list, for the "
            f"week from {day} to {day_text(LAST_DAY_OF_THE_WEEK)}, the first week after "
            "the data ends. The list has one row for each customer who bought in the "
            f"{ON_THE_LIST_WEEKS} weeks before: where the customer stands in the order of "
            "the purchase model, their discount score with its yes or no and a note, and "
            f"{in_a_word(LIST_PLACES)} products to show them. It is the table that a "
            "person of the retailer's marketing team would read."
        ),
        wrap(
            "**The list has no test and no verdict.** The data ends on the day before its "
            "week, so nothing on it can ever be set against what customers did. What "
            "speaks for the list is what the earlier steps found on weeks that could be "
            "checked, and this page says how far that reaches."
        ),
        wrap(
            "The list is about single customers, so it is not public. This page shows "
            "totals only. It is a personal project on the data that H&M published for a "
            "competition on Kaggle, and H&M has no part in it. The project sends nothing "
            "to anybody: the list is a table for a person to read, and a note on it is a "
            "suggestion to that person."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## What a row of the list holds",
        what_a_row_holds(),
        "## What speaks for the list: three tests on earlier weeks",
        the_three_tests(tables),
        "## Who is on the list",
        who_is_on_the_list(tables),
        "## The order of the purchase model",
        the_order(tables),
        "## The discount answer",
        the_discount_answer(tables),
        "## The four notes",
        the_notes(tables),
        "## How much is known about a customer",
        how_much_is_known(tables),
        f"## The {in_a_word(LIST_PLACES)} products",
        the_products(tables),
        "## The two models behind the list",
        the_models(tables),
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


# The sets of saved tables that the page reads: the list, and the steps it is set next to.
TABLE_SETS_OF_THE_PAGE = (
    FINAL_LIST,
    BUSINESS_QUESTIONS,
    REPLAY,
    JUDGED_LISTS,
    DISCOUNT_SCORE,
    CUSTOMER_MOVES,
)


def saved_tables() -> tuple[Tables, str]:
    """All six sets of saved result tables together, and the run they come from."""
    tables: Tables = {}
    runs = set()
    for table_set in TABLE_SETS_OF_THE_PAGE:
        found, run = saved_answers(table_set)
        tables.update(found)
        runs.add(run)
    if len(runs) != 1:
        raise AnswersError("The six sets of saved tables do not come from the same run.")
    return tables, runs.pop()


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = final_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {final_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
