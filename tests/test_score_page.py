"""The page of the discount score is written by code, whatever the tables say.

The page of step 3.3, first half (docs/discount_score.md) says how the discount score of
H&M's customers is put together, how many customers get a yes, and whether the score passes
its test: two pass lines that were written down before a score was worked out for any
customer of the real data. Nobody knew the answer before the tables had been built from the
full data. So the code that writes the page has a sentence for every outcome, and these
tests try each of them. They were written before any result was printed.

Two kinds of made-up tables are used here.

The first are the result tables of the made-up world that all tests share
(tests/conftest.py): a few hundred made-up customers who buy by chance. Many of its counts
are 1 to 9 customers, so its tables leave much empty, and the page has to cope with that.

The second is a small world of this file: kinds of customers who are alike. A kind has its
two parts of the score, and so many of its customers buy in a week, so many pieces each.
The six result tables are counted from those customers by the second calculation of
tests/test_discount_score.py, which was checked against what dbt builds. Every count in the
ordinary weeks of that world is nobody or at least ten customers, as it is likely to be in
the real data, so every sentence of the page can be written. Some tests change the
customers of a week, to bring about an outcome, or change a number in a copy of the tables,
to see that the page then refuses to be written.

Every number that is written out in this file is made up or changed on purpose. None is a
result, and none is kept.

That is true of everything up to the last part of the file. The last part was added after
the tables had been printed. It tests the real page: the saved tables, the page as the code
writes it from them, the verdict worked out a second time from the single weeks, the cells
that the rule on small groups leaves empty, and the pages typed by hand that repeat a figure
of the step. The figures written out there are results, and each is compared with the saved
tables. Two numbers that can be worked out from the saved tables are never written, there
or anywhere else.
"""

from __future__ import annotations

import copy
import re
import shutil
import struct
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import timedelta
from fractions import Fraction
from pathlib import Path

import duckdb
import pytest
from test_discount_score import WEEKS, expected_tables
from test_result_tables import built_table

from retail.reports import (
    charts,
    groups_charts,
    judged_charts,
    lists_charts,
    markdown_charts,
    model_charts,
    moves_charts,
    ranked_charts,
    replay_charts,
    score_charts,
    score_page,
    target_charts,
    voucher_charts,
)
from retail.reports.answers import (
    CUSTOMER_GROUPS,
    DISCOUNT_SCORE,
    REPLAY,
    SMALLEST_GROUP,
    AnswersError,
    check_table,
)
from retail.reports.collect_answers import SOURCE_FILE, saved_answers
from retail.reports.customer_groups import GROUPS
from retail.reports.discount_score import (
    ALL_SCORED,
    ANSWER_NO,
    ANSWER_YES,
    BOUGHT_ANYWAY,
    DOES_NOT_PASS,
    LINES,
    LIVE_WEEKS,
    NO_BY_THE_SCORE,
    NOTE_SENTENCES,
    NOTES,
    PART_IS_HIGH_FROM,
    PASSES,
    REDUCED_SHARE_LATER,
    RULES,
    STEADY_WEEKS_LATER,
    WEEKS_NEEDED,
    WHO,
    YES_BY_THE_SCORE,
    YES_FROM_SCORE,
    the_check,
)
from retail.reports.findings import FindingsError, share, whole
from retail.reports.groups_charts import NOT_SHOWN

ROOT = Path(__file__).parents[1]
PNG_START = b"\x89PNG\r\n\x1a\n"
# A run on GitHub has a number. The made-up tables come from no run.
NO_RUN = "1"

HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## How the score is put together",
    "## The test, week by week",
    "## Next to a simple rule: part 2 alone",
    "## How steady the answer is",
    "## The score in bands of ten points",
    "## The answers by customer group",
    "## The four notes",
    "## What this page cannot say",
    "## What the owner of the project can change",
    "## What comes next",
    "## How this page is made",
]

Tables = dict[str, list[dict]]


def in_one_line(text: str) -> str:
    return " ".join(text.split())


# ----------------------------------------------------------------------------------------
# The small made-up world
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Kind:
    """Made-up customers who are alike in a week.

    The first `buyers` of them buy in the week, each so many pieces of products with a
    regular price, of which so many are reduced. `group` is the number of their customer
    group of step 2B.1, which counts for the first live week only.
    """

    customers: int
    part_1: int
    part_2: int
    buyers: int = 0
    pieces: int = 2
    reduced: int = 1
    group: int = 2
    pieces_last_52: int = 12


# A world says which kinds of customers have a score in each live week, by the number of
# the week from 0 on. The customers of a kind keep their numbers from week to week: if a
# kind has fewer customers in a later week, those with the highest numbers have left.
World = Callable[[int], list[Kind]]

LIKELY, COMBO, SOMETHING_NEW, YES, SURE_YES = range(5)


def ordinary(week: int) -> list[Kind]:
    """A week in which both pass lines hold and the score is ahead of the simple rule.

    1,000 scored customers, 350 of them with a yes. 127 buy in the week, 25 of them with a
    yes. The buyers with a yes pay a reduced price for every piece.
    """
    return [
        # Likely to buy, at regular prices: a score of 8, a no, the third note.
        Kind(300, 20, 40, buyers=60, pieces=3, reduced=1, group=1),
        # Likely to buy, at reduced prices: a score of 24, a no, the second note.
        Kind(200, 30, 80, buyers=30, pieces=2, reduced=1, group=2),
        # Unlikely to buy, and little at reduced prices: a score of 18, the fourth note.
        Kind(150, 60, 30, buyers=12, pieces=2, reduced=0, group=3),
        # Unlikely to buy, at reduced prices: a score of 60, a yes.
        Kind(250, 80, 75, buyers=15, pieces=2, reduced=2, group=6),
        # Very unlikely to buy, nearly all at reduced prices: a score of 85, a yes.
        Kind(100, 95, 90, buyers=10, pieces=2, reduced=2, group=6),
    ]


def changed(world: World, changes: dict[int, dict], weeks: set[int] | None = None) -> World:
    """A world in which some kinds are other ones, in all weeks or in the weeks named."""

    def other(week: int) -> list[Kind]:
        kinds = world(week)
        if weeks is not None and week not in weeks:
            return kinds
        return [replace(kind, **changes.get(place, {})) for place, kind in enumerate(kinds)]

    return other


def first_line_fails(world: World, weeks: set[int]) -> World:
    """In these weeks the customers with a yes buy more often than customers in general."""
    return changed(world, {YES: {"buyers": 100}}, weeks)


def second_line_fails(world: World, weeks: set[int]) -> World:
    """In these weeks the buyers with a yes pay the regular price for every piece."""
    return changed(world, {YES: {"reduced": 0}, SURE_YES: {"reduced": 0}}, weeks)


def customer_weeks_of(world: World) -> tuple[list[dict], dict[int, dict]]:
    """Every scored customer of every live week, and the customer group of each customer.

    The rows have the form of the step that dbt does not store, int_discount_customer_weeks,
    as tests/test_discount_score.py works it out a second time.
    """
    rows, groups = [], {}
    for number, week in enumerate(WEEKS):
        answered = []
        for place, kind in enumerate(world(number), start=1):
            product = kind.part_1 * kind.part_2
            is_yes = product >= 100 * YES_FROM_SCORE
            if is_yes:
                note = 1
            elif kind.part_2 >= PART_IS_HIGH_FROM:
                note = 2
            elif kind.part_1 < PART_IS_HIGH_FROM:
                note = 3
            else:
                note = 4
            for customer in range(1, kind.customers + 1):
                key = 10_000 * place + customer
                bought = customer <= kind.buyers
                answered.append(
                    {
                        "week_start": week,
                        "customer_key": key,
                        "pieces_last_52": kind.pieces_last_52,
                        "part_1": kind.part_1,
                        "part_2": kind.part_2,
                        "discount_score": product // 100,
                        "is_yes": is_yes,
                        "note_order": note,
                        "bought": bought,
                        "priced_pieces": kind.pieces if bought else 0,
                        "reduced_pieces": kind.reduced if bought else 0,
                    }
                )
                if number == 0:
                    groups[key] = {"group_order": kind.group}
        # The simple rule: as many customers as the score gives a yes, by part 2 alone.
        how_many = sum(1 for row in answered if row["is_yes"])
        line = sorted(
            answered,
            key=lambda row: (-row["part_2"], -row["pieces_last_52"], row["customer_key"]),
        )
        picked = {row["customer_key"] for row in line[:how_many]}
        for row in answered:
            row["is_yes_by_part_2_alone"] = row["customer_key"] in picked
        rows += answered
    return rows, groups


def tables_of(world: World, smallest_group: int = SMALLEST_GROUP) -> Tables:
    """The six tables of the step for a made-up world, and the two of earlier steps that the
    page compares them with: the weeks of the replay and the customer groups."""
    rows, groups = customer_weeks_of(world)
    tables = expected_tables(rows, groups, smallest_group)
    tables["replay_weekly"] = [
        {
            "week_start": week,
            "scored_customers": sum(1 for row in rows if row["week_start"] == week),
            "scored_customers_who_bought": sum(
                1 for row in rows if row["week_start"] == week and row["bought"]
            ),
        }
        for week in WEEKS
    ]
    tables["customer_groups_and_the_model"] = [
        {
            "group_order": order,
            "customer_group": name,
            "scored_customers": sum(
                1 for group in groups.values() if group["group_order"] == order
            ),
        }
        for order, name in enumerate(GROUPS, start=1)
    ]
    return tables


def page_of(world: World, smallest_group: int = SMALLEST_GROUP) -> str:
    """The page of a made-up world, in one line, after the checks of the page."""
    tables = tables_of(world, smallest_group)
    score_page.check_the_tables(tables)
    return in_one_line(score_page.render(tables, NO_RUN))


@pytest.fixture(scope="module")
def plain() -> Tables:
    return tables_of(ordinary)


@pytest.fixture(scope="module")
def plain_page(plain) -> str:
    score_page.check_the_tables(plain)
    return score_page.render(plain, NO_RUN)


# ----------------------------------------------------------------------------------------
# The made-up world is what its comments say
# ----------------------------------------------------------------------------------------


def test_the_ordinary_week_is_what_its_comment_says(plain):
    week = plain["discount_score_weekly"][0]
    assert week["scored_customers"] == 1_000
    assert week["yes_customers"] == 350
    assert week["scored_customers_who_bought"] == 127
    assert week["yes_customers_who_bought"] == 25
    assert week["yes_reduced_share"] == 1.0
    assert week["bought_anyway_holds"] is True
    assert week["reduced_share_later_holds"] is True
    # The simple rule picks 100 + 200 + 50 customers, and 10 + 30 + 15 of them buy.
    assert week["part_2_alone_customers_who_bought"] == 55
    check = the_check(plain)
    assert check.passes
    assert [line.weeks_that_hold for line in check.lines] == [LIVE_WEEKS, LIVE_WEEKS]
    # No count of this world is a count of 1 to 9 customers, so nothing is left empty but
    # the look into a later week for the weeks that have none.
    assert tables_of(ordinary, smallest_group=1) == plain


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def test_the_page_has_its_parts_and_a_picture_for_every_chart(plain_page):
    assert [line for line in plain_page.splitlines() if line.startswith("## ")] == HEADINGS
    assert plain_page.count("![") == len(score_charts.CHARTS) == 5
    assert plain_page.startswith("# The discount score: who gets a yes, and does the score pass")
    assert "Do not change this page by hand." in plain_page


def test_every_picture_has_words_for_readers_who_cannot_see_it(plain_page):
    words = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", plain_page)
    assert sorted(Path(target).stem for _, target in words) == sorted(
        chart.__name__ for chart in score_charts.CHARTS
    )
    for said, target in words:
        assert len(said) > 40
        assert target.startswith(f"../{score_charts.FOLDER.as_posix()}/")


def test_the_page_says_whose_project_it_is_and_what_the_score_is_not(plain_page):
    text = in_one_line(plain_page)
    # A personal project on public data, and H&M has no part in it.
    assert "This is a personal project on the data that H&M published for a competition" in text
    assert "H&M has no part in it." in text
    # Nothing is ever sent to anybody, and the page cannot be read as a plan to send.
    assert "The project sends nothing to anybody" in text
    assert "no customer was offered a discount" in text
    assert "e-mail" not in text.lower() and "we send" not in text.lower()
    # The answer is yes or no. No percentage off and no amount is named.
    assert f'"{ANSWER_YES}" or "{ANSWER_NO}"' in text
    assert not re.search(r"[0-9]+ ?% (off|discount)", text)
    assert "never a percentage and never an amount" in text
    assert "a person decides that" in text
    # The score is no chance, and "reduced" is a guess.
    assert "**The score is not the chance that a discount works.**" in text
    assert 'And "reduced" is a guess' in text
    assert "It is no chance, and no percentage of anything." in text
    # Totals only, and nothing public reads the tables about single customers.
    assert "Both are about single customers, so nothing public reads them." in text
    assert "customer_key" not in text
    # The data holds purchases only.
    assert "browsing" not in text.lower() and "app activity" not in text.lower()
    # The test of the other shop is named with its paper, and no result of it is repeated.
    assert "[DESCN (Zhong and others, KDD 2022)](https://arxiv.org/abs/2207.09920)" in text
    assert "says nothing about a single customer of H&M" in text
    assert "extra responses" not in text
    # No commit is named but the two that the page knows.
    assert set(re.findall(r"[0-9a-f]{40,}", plain_page)) <= {
        score_page.RULES_COMMIT,
        score_page.PAGE_CODE_COMMIT,
    }


def test_the_limits_are_said_where_the_result_is_said(plain_page):
    text = in_one_line(plain_page)
    cannot = text[text.index("## What this page cannot say") : text.index("## What the owner")]
    for limit in (
        "**Whether a discount works.**",
        '**What "reduced" really is.**',
        "**Whether a customer with a very high score can be won at all.**",
        "**More than a habit.**",
        "**Much about the customers with a yes who do not buy.**",
        "**Anything about another time of the year.**",
        "**Whether the notes help.**",
        "**Anything about a single customer.**",
    ):
        assert limit in cannot, limit
    assert "one summer of a year that was no ordinary one" in cannot
    assert "They were looked at before as well" in cannot
    assert "two of its four conditions failed" in cannot


# ----------------------------------------------------------------------------------------
# The rules of the page
# ----------------------------------------------------------------------------------------


def test_the_rules_of_the_page_are_those_of_the_decisions_page(plain_page):
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    start = decisions.index("**Step 3.3, first half: the discount score for H&M's customers")
    rules = decisions[start : decisions.index("### During stage 5", start)]
    page = in_one_line(plain_page)
    # Written down before any score of a real customer.
    assert "before a discount score was worked out for any customer of the real data" in rules
    assert "before a discount score was worked out for any customer of the real data" in page
    # The two parts, word for word.
    for formula in (
        "100 times the number of customers who stand above this one, divided by the number of "
        "all other scored customers of the week, rounded down",
        "100 times (reduced pieces + 10 times the average share), divided by (pieces + 10), "
        "rounded down",
    ):
        assert formula in rules, formula
        assert formula in page, formula
    # The score, the line of the answer and the two answers.
    assert f"the answer is yes from a score of {YES_FROM_SCORE} on" in rules
    assert f'"{ANSWER_YES}"' in rules and f'"{ANSWER_NO}"' in rules
    assert f'The answer is yes, "{ANSWER_YES}", from a score of {YES_FROM_SCORE} on' in page
    # The four notes, word for word, and who gets each: by the first rule that fits.
    for sentence in NOTE_SENTENCES:
        assert f'"{sentence}"' in rules, sentence
        assert sentence in page, sentence
    assert "**Every scored customer gets one of four notes, by the first rule that fits.**" in rules
    for who, said_in_the_rules in zip(
        score_page.WHO_GETS_A_NOTE,
        (
            "One, the answer is yes:",
            f"Two, the answer is no and part 2 is {PART_IS_HIGH_FROM} or more:",
            f"Three, the answer is no and both parts are below {PART_IS_HIGH_FROM}:",
            f"Four, the answer is no, part 2 is below {PART_IS_HIGH_FROM} and part 1 is "
            f"{PART_IS_HIGH_FROM} or more:",
        ),
        strict=True,
    ):
        assert said_in_the_rules in rules, said_in_the_rules
        # The page gives the same rule, in the same order of words but for "One," and a comma.
        rule = said_in_the_rules.split(", ", 1)[1].rstrip(":")
        rule = rule[0].upper() + rule[1:]
        assert who.replace(", and ", " and ", 1).startswith(rule), (who, rule)
        assert f"| {who} |" in plain_page, who
    # The two pass lines, their weeks, and the two things the page can say.
    assert f"at least {WEEKS_NEEDED} of the {LIVE_WEEKS} weeks" in rules
    assert f"at least {WEEKS_NEEDED} of the {LIVE_WEEKS} weeks" in page
    assert f'"{PASSES}"' in rules and f'"{DOES_NOT_PASS}"' in rules
    assert "Equal shares do not hold" in rules
    assert "cannot be judged, and it does not count as a week in which the line holds" in rules
    # The first line was foreseeable, and both pages say so.
    assert "The first pass line below was foreseeable, and that is said here plainly." in rules
    assert "**The first pass line was foreseeable, and the rules said so before the" in page
    # What the score is not.
    assert "It is not the chance that a discount works." in rules
    # What the owner can change.
    assert (
        "the line of 50, the 10 of the pull, the two parts and how they are put together, the "
        '95 percent and the tenth behind "reduced", the notes, the two pass lines and their '
        '10 of 12 weeks, the simple rule, the four weeks of "steady", and what the other '
        "read-outs show"
    ) in rules
    for choice in (
        f"The line of {YES_FROM_SCORE} from which the answer is yes.",
        "The two parts, and that they are multiplied.",
        f"The two pass lines, and the {WEEKS_NEEDED} of {LIVE_WEEKS} weeks that each needs.",
        f'The {STEADY_WEEKS_LATER} weeks of "steady".',
    ):
        assert choice in page, choice
    # The test is worked out in one place.
    assert score_page.the_check is the_check
    # Every rule in plain words stands in the table of the page.
    for name, rule in RULES.items():
        assert f"| **{name}** | {rule} |" in plain_page, name


def test_the_page_says_that_the_rules_came_first(plain_page):
    text = in_one_line(plain_page)
    part = text[text.index("## The rules were written first") : text.index("## How the score")]
    assert "No rule, limit, note or pass line was changed because of a result." in part
    assert "nobody looked at the tables of that trial" in part
    assert "(decisions.md#during-stage-3)" in part
    assert f"/commit/{score_page.RULES_COMMIT})" in part
    assert f"/actions/runs/{score_page.FIRST_TRIAL})" in part
    assert f"/actions/runs/{score_page.FIRST_BUILD})" in part
    # The commit with the code of the page is named once it is known, and only then.
    assert ("The code that writes this page was pushed before" in part) == bool(
        score_page.PAGE_CODE_COMMIT
    )


def test_the_sentences_about_the_commits_are_written_when_there_is_something_to_say(
    monkeypatch, plain
):
    def page() -> str:
        return in_one_line(score_page.render(plain, NO_RUN))

    # As the code of the page was pushed: it could not name its own commit.
    monkeypatch.setattr(score_page, "PAGE_CODE_COMMIT", "")
    monkeypatch.setattr(score_page, "COMMITS_BETWEEN", ())
    assert "The code that writes this page was pushed before" not in page()
    assert "between the rules and that run" not in page()
    monkeypatch.setattr(score_page, "PAGE_CODE_COMMIT", "c" * 40)
    text = page()
    assert (
        "The code that writes this page was pushed before any result was printed as well, in "
        f"[this commit]({score_page.REPOSITORY}/commit/{'c' * 40})."
    ) in text
    assert "This paragraph was added afterwards, because a commit cannot name itself." in text
    assert score_page.WHAT_HAPPENED == "What happened when the discount score was built"
    assert f'on [the decisions page](decisions.md), under "{score_page.WHAT_HAPPENED}".' in text
    # A commit between the rules and the build is named with what it changed.
    monkeypatch.setattr(score_page, "COMMITS_BETWEEN", (("b" * 40, "A word was mended."),))
    text = page()
    assert "One commit lies between the rules and that run. None of them changed a rule:" in text
    assert f"[{'b' * 7}]({score_page.REPOSITORY}/commit/{'b' * 40}): A word was mended." in text
    monkeypatch.setattr(
        score_page, "COMMITS_BETWEEN", (("b" * 40, "A word."), ("d" * 40, "Another word."))
    )
    assert "Two commits lie between the rules and that run." in page()


def test_the_page_names_the_commit_of_the_rules_and_the_two_runs():
    """They were known when the code of the page was pushed: the build had been started."""
    assert re.fullmatch(r"[0-9a-f]{40}", score_page.RULES_COMMIT)
    assert re.fullmatch(r"[0-9]+", score_page.FIRST_TRIAL)
    assert re.fullmatch(r"[0-9]+", score_page.FIRST_BUILD)
    assert score_page.FIRST_TRIAL != score_page.FIRST_BUILD
    assert score_page.PAGE_CODE_COMMIT != score_page.RULES_COMMIT


# ----------------------------------------------------------------------------------------
# The verdict, for every outcome
# ----------------------------------------------------------------------------------------


FIRST_FAILS = (
    f'**{DOES_NOT_PASS}.** The first pass line, "{BOUGHT_ANYWAY}", does not hold in enough '
    f"weeks. The second one does."
)
SECOND_FAILS = (
    f'**{DOES_NOT_PASS}.** The second pass line, "{REDUCED_SHARE_LATER}", does not hold in '
    f"enough weeks. The first one does."
)
BOTH_FAIL = (
    f"**{DOES_NOT_PASS}.** Neither of the two pass lines that were set in advance holds in "
    f"enough weeks."
)
BOTH_HOLD = (
    f"**{PASSES}.** Both pass lines that were set in advance hold in at least {WEEKS_NEEDED} "
    f"of the {LIVE_WEEKS} live weeks."
)
AS_FORESEEN = "The first line holds, and that is no new finding."
NOT_AS_FORESEEN = "The first line does not hold in enough weeks all the same."
THE_LIST_IS_NEXT = "The final list: one row for each customer for the week after the data ends"
THE_OWNER_IS_ASKED = "the owner of the project is asked how to go on"


@pytest.mark.parametrize(
    ("first_fails_in", "second_fails_in", "opening"),
    [
        (0, 0, BOTH_HOLD),
        # Ten of the twelve weeks are just enough, for each line.
        (2, 2, BOTH_HOLD),
        (3, 0, FIRST_FAILS),
        (0, 3, SECOND_FAILS),
        (3, 3, BOTH_FAIL),
        (12, 12, BOTH_FAIL),
    ],
)
def test_the_verdict_follows_the_weeks(first_fails_in, second_fails_in, opening):
    # The weeks in which a line fails are not the same weeks for the two lines.
    first = set(range(first_fails_in))
    second = set(range(LIVE_WEEKS - second_fails_in, LIVE_WEEKS))
    world = second_line_fails(first_line_fails(ordinary, first), second)
    tables = tables_of(world)
    check = the_check(tables)
    assert [line.weeks_that_hold for line in check.lines] == [
        LIVE_WEEKS - first_fails_in,
        LIVE_WEEKS - second_fails_in,
    ]
    passes = first_fails_in <= LIVE_WEEKS - WEEKS_NEEDED >= second_fails_in
    assert check.passes == passes
    page = page_of(world)
    # The verdict stands in the short part and under the two tables of the test.
    assert page.count(opening) == 2
    for other in {BOTH_HOLD, FIRST_FAILS, SECOND_FAILS, BOTH_FAIL} - {opening}:
        assert other not in page
    assert (
        f'"{BOUGHT_ANYWAY}": in {LIVE_WEEKS - first_fails_in} of the {LIVE_WEEKS} weeks a '
        f"smaller share of the customers with a yes bought in the week"
    ) in page
    assert (
        f'"{REDUCED_SHARE_LATER}": in {LIVE_WEEKS - second_fails_in} of the {LIVE_WEEKS} '
        f"weeks the customers with a yes who bought paid a reduced price for a larger share"
    ) in page
    # Whether the first line came out as foreseen.
    first_holds = first_fails_in <= LIVE_WEEKS - WEEKS_NEEDED
    assert (AS_FORESEEN in page) == first_holds
    assert (NOT_AS_FORESEEN in page) == (not first_holds)
    assert (
        "That was not expected. In too many weeks the customers with a yes bought as often "
        "as the scored customers in general, or more often." in page
    ) == (not first_holds)
    # What comes next depends on the verdict, and on nothing else.
    assert (THE_LIST_IS_NEXT in page) == passes
    assert (THE_OWNER_IS_ASKED in page) == (not passes)
    assert "could not be judged" not in page
    # The words of a week in the two tables of the test.
    assert page.count("| does not hold |") == first_fails_in + second_fails_in
    assert page.count("| holds |") == 2 * LIVE_WEEKS - first_fails_in - second_fails_in


def test_the_second_line_is_said_to_rest_on_the_smaller_group_only_if_it_does():
    said = "so the second line rests on the smaller of the two groups."
    counts = (
        "Only customers who bought in a week show what they paid. Over the 12 weeks that was "
        "300 times a customer with a yes, with 600 pieces that could be compared, and 1,224 "
        "times a customer with a no, with 3,168 pieces."
    )
    page = page_of(ordinary)
    assert f"{counts} A yes needs a customer who is unlikely to buy, {said}" in page
    # Where more customers with a yes buy than customers with a no, nothing of it is said.
    many = first_line_fails(ordinary, set(range(LIVE_WEEKS)))
    page = page_of(many)
    assert "that was 1,320 times a customer with a yes" in page
    assert "and 1,224 times a customer with a no" in page
    assert said not in page
    # And where a count of all weeks together is not shown, the paragraph is left out: here
    # five customers with a yes buy in the first week, and none in any other week.
    nobody = changed(ordinary, {YES: {"buyers": 0}, SURE_YES: {"buyers": 0}})
    few = changed(nobody, {YES: {"buyers": 3}, SURE_YES: {"buyers": 2}}, weeks={0})
    tables = tables_of(few)
    assert tables["discount_score"][1]["customer_weeks_that_bought"] is None
    assert "Only customers who bought in a week show what they paid. Over the" not in page_of(few)


def test_equal_shares_do_not_hold():
    """A week in which the customers with a yes buy exactly as often as everybody."""
    # 350 customers with a yes and 650 with a no: 35 and 65 buyers are 10 percent of each.
    level = changed(
        ordinary,
        {
            LIKELY: {"buyers": 35},
            COMBO: {"buyers": 20},
            SOMETHING_NEW: {"buyers": 10},
            YES: {"buyers": 25},
            SURE_YES: {"buyers": 10},
        },
        weeks={0},
    )
    tables = tables_of(level)
    week = tables["discount_score_weekly"][0]
    assert week["share_of_yes_customers_who_bought"] == week["share_of_scored_customers_who_bought"]
    assert week["bought_anyway_holds"] is False
    assert the_check(tables).bought_anyway.weeks_that_hold == LIVE_WEEKS - 1
    page = page_of(level)
    assert "| 1 Jul 2020 | 1,000 | 350 | 35.0% | 10.0% | 10.0% | does not hold |" in page


def test_a_week_that_cannot_be_judged_is_named_as_such():
    """In three weeks only five customers with a yes buy. That count is not shown, so neither
    line can be judged in those weeks, and they do not count as weeks in which a line holds."""
    few = changed(ordinary, {YES: {"buyers": 3}, SURE_YES: {"buyers": 2}}, weeks={1, 5, 9})
    tables = tables_of(few)
    check = the_check(tables)
    assert [(line.weeks_that_hold, line.weeks_not_judged) for line in check.lines] == [
        (9, 3),
        (9, 3),
    ]
    assert not check.passes
    page = page_of(few)
    assert page.count(BOTH_FAIL) == 2
    assert (
        page.count(
            "Three weeks could not be judged, because a count that the line needs is not shown. "
            "They do not count as a week in which the line holds."
        )
        == 4
    )
    assert page.count("| not judged |") == 6
    assert NOT_AS_FORESEEN in page
    assert (
        f"That was not expected. Only 9 of the {LIVE_WEEKS} weeks could be judged, which is "
        f"fewer than the {WEEKS_NEEDED} that the line needs."
    ) in page
    # With every count shown, the same weeks hold, and the score passes.
    shown = tables_of(few, smallest_group=1)
    assert the_check(shown).passes
    assert "could not be judged" not in in_one_line(score_page.render(shown, NO_RUN))


def test_one_week_that_cannot_be_judged_is_said_in_the_singular():
    few = changed(ordinary, {YES: {"buyers": 3}, SURE_YES: {"buyers": 2}}, weeks={4})
    page = page_of(few)
    assert "One week could not be judged, because a count that the line needs is not shown." in page
    assert "It does not count as a week in which the line holds." in page
    assert page.count(BOTH_HOLD) == 2


def test_a_week_without_a_customer_with_a_yes():
    """In one week no customer reaches the line of the answer. Nobody is a count that may be
    shown, so the week is judged, and neither line holds in it."""
    nobody = changed(ordinary, {YES: {"part_2": 40}, SURE_YES: {"part_2": 40}}, weeks={2})
    tables = tables_of(nobody)
    week = tables["discount_score_weekly"][2]
    assert week["yes_customers"] == 0
    assert week["bought_anyway_holds"] is False and week["reduced_share_later_holds"] is False
    page = page_of(nobody)
    # The share of nobody is left blank, and it is not called "not shown".
    assert "| 15 Jul 2020 | 1,000 | 0 | 0.0% | 12.7% | | does not hold |" in page
    assert "In a single week between 0 and 350 customers have a yes." in page
    assert page.count(BOTH_HOLD) == 2
    score_charts.bought_by_week(tables, Path("/tmp"))  # a line with a gap can be drawn


# ----------------------------------------------------------------------------------------
# Next to the simple rule
# ----------------------------------------------------------------------------------------


def test_the_score_is_ahead_of_the_simple_rule_by_both_measures(plain_page):
    page = in_one_line(plain_page)
    assert (
        "Fewer of the customers that the score picks bought in their week: 7.1%, against "
        "15.7% of the customers of the simple rule. By the first measure the score is ahead"
    ) in page
    assert (
        "When they bought, the customers of the score paid a reduced price for a larger "
        "share of their pieces: 100.0%, against 72.7%. By the second measure the score is "
        "ahead as well."
    ) in page
    assert (
        f"Week by week: in {LIVE_WEEKS} of the {LIVE_WEEKS} weeks, fewer customers of the "
        f"score bought in the week than customers of the simple rule. In {LIVE_WEEKS} of the "
        f"{LIVE_WEEKS} weeks, the buyers among the customers of the score paid a reduced "
        f"price for a larger share of their pieces"
    ) in page
    assert "| Yes by part 2 alone | 4,200 | 660 | 15.7% | 1,320 | 72.7% |" in page


def test_the_simple_rule_is_ahead_in_what_its_customers_pay():
    """The customers that only the simple rule picks pay a reduced price for every piece,
    and the larger kind of customers with a yes for half of theirs."""
    world = changed(ordinary, {COMBO: {"reduced": 2}, YES: {"reduced": 1}})
    page = page_of(world)
    assert (
        "When they bought, the customers of the simple rule paid a reduced price for a "
        "larger share of their pieces: 86.4%, against 70.0% for the customers of the score. "
        "By the second measure the simple rule is ahead, as a rule that picks by reduced "
        "prices alone can be expected to be."
    ) in page
    assert "By the first measure the score is ahead" in page
    # The score still passes its test: the simple rule has no pass line.
    assert page.count(BOTH_HOLD) == 2
    assert f"In 0 of the {LIVE_WEEKS} weeks, the buyers among the customers of the score" in page


def test_the_simple_rule_picks_the_very_customers_of_the_score():
    """With a part 2 below that of the customers with a yes, nobody else is picked."""
    world = changed(ordinary, {COMBO: {"part_2": 70}})
    tables = tables_of(world)
    by_name = {row["who"]: row for row in tables["discount_score"]}
    assert by_name["Yes by part 2 alone"] | {"who": "", "who_order": 0} == by_name[
        "Yes by the score"
    ] | {"who": "", "who_order": 0}
    page = page_of(world)
    assert (
        "As many of the customers of each bought in their week: 7.1%. By the first measure "
        "neither is ahead."
    ) in page
    assert (
        "When they bought, the customers of each paid a reduced price for the same share of "
        "their pieces: 100.0%. By the second measure neither is ahead."
    ) in page
    assert f"Week by week: in 0 of the {LIVE_WEEKS} weeks, fewer customers of the score" in page


def test_the_simple_rule_is_ahead_in_who_buys_anyway():
    """A world in which some customers with a yes buy often and have a low part 2, so the
    simple rule passes them by."""

    def world(week: int) -> list[Kind]:
        return [
            Kind(300, 20, 40, buyers=60, pieces=3, reduced=1, group=1),
            Kind(200, 30, 80, buyers=0, group=2),
            Kind(150, 60, 30, buyers=12, pieces=2, reduced=0, group=3),
            Kind(200, 80, 75, buyers=10, pieces=2, reduced=2, group=6),
            Kind(100, 95, 90, buyers=10, pieces=2, reduced=2, group=6),
            Kind(50, 100, 55, buyers=12, pieces=2, reduced=2, group=6),
        ]

    page = page_of(world)
    assert (
        "More of the customers that the score picks bought in their week: 9.1%, against "
        "5.7% of the customers of the simple rule. By the first measure the simple rule is "
        "ahead."
    ) in page
    assert "By the second measure the score is ahead." not in page
    assert "neither is ahead" in page  # all buyers of both paid a reduced price
    assert page.count(BOTH_HOLD) == 2


def test_weeks_that_cannot_be_compared_with_the_simple_rule_are_left_out():
    """Where a count of a week is not shown, the week is not counted for either side."""
    few = changed(ordinary, {YES: {"buyers": 3}, SURE_YES: {"buyers": 2}}, weeks={1, 5, 9})
    page = page_of(few)
    assert (
        "Week by week: in 9 of the 9 weeks in which both counts are shown, fewer customers "
        "of the score bought in the week"
    ) in page
    assert "In 9 of the 9 weeks in which both can be compared, the buyers among" in page
    # If no week can be compared, the page names no number of weeks.
    never = changed(ordinary, {YES: {"buyers": 3}, SURE_YES: {"buyers": 2}})
    page = page_of(never)
    assert (
        "Week by week, the buyers of the two cannot be set side by side: in every week a "
        "count that the comparison needs is not shown."
    ) in page
    assert "What the buyers of the two paid cannot be set side by side in any single week" in page
    assert "of the 0 weeks" not in page


# ----------------------------------------------------------------------------------------
# Steady
# ----------------------------------------------------------------------------------------


def moving(week: int) -> list[Kind]:
    """The ordinary world with customers who leave and customers whose answer changes.

    From the fifth week on, 20 of the customers with the surest yes have no score any more.
    And 40 more customers have a yes in the first six weeks and a no afterwards.
    """
    kinds = ordinary(week)
    if week >= 4:
        kinds[SURE_YES] = replace(kinds[SURE_YES], customers=80)
    kinds.append(Kind(40, 85 if week < 6 else 40, 60, buyers=0, group=6))
    return kinds


def test_the_page_says_how_steady_the_answer_is(plain_page):
    page = in_one_line(plain_page)
    weeks = LIVE_WEEKS - STEADY_WEEKS_LATER
    assert (
        f"Of the customers with a yes in one of the first {weeks} live weeks, 100.0% still "
        f"had a yes {STEADY_WEEKS_LATER} weeks later. 0.0% had a no then, and 0.0% had no "
        f"score any more"
    ) in page
    assert "| 1 Jul 2020 | 29 Jul 2020 | 350 | 350 | 100.0% | 0 | 0 |" in page
    # The last four live weeks have no later week, so the table has eight rows.
    part = page[page.index("## How steady the answer is") : page.index("## The score in bands")]
    assert part.count("| 350 | 350 | 100.0% | 0 | 0 |") == weeks
    assert "| 19 Aug 2020 | 16 Sep 2020 |" in part
    assert "| 26 Aug 2020 | 23 Sep 2020 |" not in part


def test_customers_who_leave_and_answers_that_change_are_counted():
    tables = tables_of(moving)
    rows = tables["discount_score_weekly"]
    counted = [
        (
            week["yes_customers"],
            week["yes_customers_still_yes_later"],
            week["yes_customers_with_a_no_later"],
            week["yes_customers_without_a_score_later"],
        )
        for week in rows[: LIVE_WEEKS - STEADY_WEEKS_LATER]
    ]
    assert counted == [
        (390, 370, 0, 20),
        (390, 370, 0, 20),
        (390, 330, 40, 20),
        (390, 330, 40, 20),
        (370, 330, 40, 0),
        (370, 330, 40, 0),
        (330, 330, 0, 0),
        (330, 330, 0, 0),
    ]
    page = page_of(moving)
    assert (
        f"{share(2_720 / 2_960)} still had a yes {STEADY_WEEKS_LATER} weeks later. "
        f"{share(160 / 2_960)} had a no then, and {share(80 / 2_960)} had no score any more"
    ) in page
    assert "| 15 Jul 2020 | 12 Aug 2020 | 390 | 330 | 84.6% | 40 | 20 |" in page


def test_a_count_of_steady_that_is_not_shown_is_not_added_up():
    """Five customers leave. The count is not shown, and no sentence adds the weeks up."""

    def world(week: int) -> list[Kind]:
        kinds = ordinary(week)
        if week >= 4:
            kinds[SURE_YES] = replace(kinds[SURE_YES], customers=95, buyers=10)
        return kinds

    tables = tables_of(world)
    assert tables["discount_score_weekly"][0]["yes_customers_without_a_score_later"] is None
    assert score_page.steady_in_words(tables) is None
    page = page_of(world)
    assert "**How steady the answer is.**" not in page
    assert "| 1 Jul 2020 | 29 Jul 2020 | 350 | 345 | 98.6% | 0 | not shown |" in page
    # With every count shown, the sentence is written.
    assert score_page.steady_in_words(tables_of(world, smallest_group=1)) is not None


# ----------------------------------------------------------------------------------------
# The bands, the groups and the notes
# ----------------------------------------------------------------------------------------


def test_the_bands_of_the_ordinary_world(plain_page):
    page = in_one_line(plain_page)
    assert (
        'Most scores lie in the band "0 to 9": 30.0% of all. A score is low if either part is low'
    ) in page
    assert (
        'The share that bought in their week is highest in the band "0 to 9", 20.0%, and '
        'lowest in the band "60 to 69", 6.0%. That is what the way the score is built leads '
        "one to expect"
    ) in page
    assert "| 0 to 9 | no | 3,600 | 30.0% | 720 | 20.0% |" in page
    assert "| 60 to 69 | yes | 3,000 | 25.0% | 180 | 6.0% |" in page
    # A band that nobody is in has a count of nobody and no share of buyers.
    assert "| 90 to 100 | yes | 0 | 0.0% | 0 | |" in page


def test_the_page_says_so_if_a_high_score_buys_most():
    world = first_line_fails(ordinary, set(range(LIVE_WEEKS)))
    page = page_of(world)
    assert (
        'The share that bought in their week is highest in the band "60 to 69", 40.0%, and '
        'lowest in the band "10 to 19", 8.0%. The way the score is built leads one to expect '
        "the opposite"
    ) in page
    assert "That is what the way the score is built leads one to expect" not in page


def test_why_a_score_is_low_is_said_only_if_most_scores_are_low():
    world = changed(ordinary, {YES: {"customers": 400}})
    page = page_of(world)
    assert 'Most scores lie in the band "60 to 69": 34.8% of all.' in page
    assert "A score is low if either part is low" not in page


def test_the_groups_of_the_ordinary_world(plain_page):
    page = in_one_line(plain_page)
    assert (
        "Gone and No purchase yet have no scored customer. That follows from the rules and "
        "is no finding"
    ) in page
    # A group that the made-up world leaves empty is named apart: no rule empties it.
    assert "New and Back have no scored customer in these tables." in page
    assert (
        'The share of scored customers with a yes is highest in the group "Slipping away", '
        '100.0%, and lowest in the group "Frequent", 0.0%. A group that buys often is a '
        "group of likely buyers"
    ) in page
    assert "| Frequent | 300 | 0 | 0.0% | 0.0% |" in page
    assert "| Slipping away | 350 | 350 | 100.0% | 100.0% |" in page
    assert "| Gone | 0 | 0 | | 0.0% |" in page
    assert "for the week from 1 Jul 2020 only" in page


def test_nothing_is_said_about_buying_often_if_another_group_has_the_fewest_yes_answers():
    world = changed(ordinary, {LIKELY: {"group": 6}, YES: {"group": 1}, SURE_YES: {"group": 1}})
    page = page_of(world)
    assert (
        'highest in the group "Frequent", 100.0%, and lowest in the group "Regular", 0.0%.'
    ) in page
    assert "A group that buys often is a group of likely buyers" not in page


def test_a_group_that_is_too_small_to_be_shown():
    def world(week: int) -> list[Kind]:
        return [*ordinary(week), Kind(5, 80, 75, buyers=0, group=4)]

    tables = tables_of(world)
    new = tables["discount_score_by_group"][3]
    assert new["customer_group"] == "New" and new["scored_customers"] is None
    page = page_of(world)
    assert "| New | not shown | not shown | not shown | not shown |" in page
    assert ", 0.0%, among the figures that are shown." in page
    assert "Back has no scored customer in these tables." in page


def test_the_notes_of_the_ordinary_world(plain_page):
    page = in_one_line(plain_page)
    for row in (
        f"| 1 | {NOTE_SENTENCES[0]} | 4,200 | 35.0% | 35.0% | 35.0% |",
        f"| 2 | {NOTE_SENTENCES[1]} | 2,400 | 20.0% | 20.0% | 20.0% |",
        f"| 3 | {NOTE_SENTENCES[2]} | 3,600 | 30.0% | 30.0% | 30.0% |",
        f"| 4 | {NOTE_SENTENCES[3]} | 1,800 | 15.0% | 15.0% | 15.0% |",
    ):
        assert row in page, row
    assert "no note has been tried on a customer" in page


def test_the_share_of_a_note_moves_with_the_weeks():
    world = changed(ordinary, {SOMETHING_NEW: {"customers": 400}}, weeks={3})
    page = page_of(world)
    # 150 of 1,000 in eleven weeks and 400 of 1,250 in one.
    assert f"| 4 | {NOTE_SENTENCES[3]} | 2,050 | {share(2_050 / 12_250)} | 15.0% | 32.0% |" in page


def test_a_note_with_a_week_that_is_not_shown_names_no_lowest_and_no_highest_share():
    """In one week only five customers get the fourth note. That week could be the lowest,
    so the page names neither end, and it does not add the weeks up."""
    world = changed(ordinary, {SOMETHING_NEW: {"customers": 5, "buyers": 0}}, weeks={3})
    tables = tables_of(world)
    assert tables["discount_score_by_note"][4 * 3 + 3]["customers"] is None
    page = page_of(world)
    assert f"| 4 | {NOTE_SENTENCES[3]} | not shown | not shown | not shown | not shown |" in page
    assert f"| 3 | {NOTE_SENTENCES[2]} | 3,600 |" in page


# ----------------------------------------------------------------------------------------
# No count of 1 to 9 customers is written, and none is worked out
# ----------------------------------------------------------------------------------------


def cells_of_the_tables(page: str) -> list[tuple[str, list[str]]]:
    """Every row of every table of a page, with the first cell of the head of its table."""
    rows, head = [], None
    for line in page.splitlines():
        if not line.startswith("|"):
            head = None
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if head is None:
            head = cells
            continue
        if set(line) <= set("|-: "):
            continue
        rows.append((head[1] if len(head) > 1 else "", cells))
    return rows


def small_world(week: int) -> list[Kind]:
    """A world with counts of 1 to 9 customers in many places."""
    kinds = ordinary(week)
    # Seven buyers with a yes in every second week.
    if week % 2:
        kinds[YES] = replace(kinds[YES], buyers=4)
        kinds[SURE_YES] = replace(kinds[SURE_YES], buyers=3)
    # Six customers in the highest band, three of them buyers, in a group of their own.
    kinds.append(Kind(6, 100, 95, buyers=3 if week == 0 else 0, pieces=20, reduced=20, group=5))
    # Four customers leave after the fourth week.
    if week >= 4:
        kinds[COMBO] = replace(kinds[COMBO], customers=196)
    return kinds


def test_no_count_of_one_to_nine_customers_stands_in_a_table_of_the_page():
    tables = tables_of(small_world)
    score_page.check_the_tables(tables)
    page = score_page.render(tables, NO_RUN)
    assert "not shown" in page
    for head, cells in cells_of_the_tables(page):
        # The tables of the rules and of the notes number their rows in the first cell.
        if head in ("The rule", "The note"):
            cells = cells[1:]
        for cell in cells:
            if re.fullmatch(r"[0-9][0-9,]*", cell):
                assert not 1 <= int(cell.replace(",", "")) <= 9, (head, cells)
    # The same world with every count shown does hold such counts, so the test can fail.
    shown = score_page.render(tables_of(small_world, smallest_group=1), NO_RUN)
    assert any(
        re.fullmatch(r"[1-9]", cell)
        for head, cells in cells_of_the_tables(shown)
        if head not in ("The rule", "The note")
        for cell in cells
    )


def test_a_sum_with_a_part_that_is_not_shown_is_not_written():
    tables = tables_of(small_world)
    rows = tables["discount_score_weekly"]
    assert score_page.added_up(rows, "yes_customers_who_bought") is None
    assert score_page.added_up(rows, "scored_customers") == sum(
        week["scored_customers"] for week in rows
    )
    assert score_page.one_of(None, 5) is None and score_page.one_of(5, None) is None
    assert score_page.one_of(5, 0) is None
    # The highest band holds six customer-weeks in every week, 72 in all: that is shown.
    # In the first week it is a group of six customers, and that is not.
    assert tables["discount_score_by_band"][-1]["customer_weeks"] == 72
    assert tables["discount_score_by_group"][4]["scored_customers"] is None
    page = in_one_line(score_page.render(tables, NO_RUN))
    assert "| Back | not shown | not shown | not shown | not shown |" in page
    # The three buyers of the highest band are not shown, and no share is worked out.
    assert "| 90 to 100 | yes | 72 | 0.6% | not shown | not shown |" in page


# ----------------------------------------------------------------------------------------
# A figure that was changed by hand stops the page
# ----------------------------------------------------------------------------------------


def plus(amount: float) -> Callable[[object], object]:
    return lambda value: value + amount


def turned_round(value: object) -> object:
    return not value


def other_words(value: object) -> object:
    return f"{value} x"


WEEKLY, LINES_TABLE, TOTALS, BANDS, BY_GROUP, BY_NOTE = (
    "discount_score_weekly",
    "discount_score_lines",
    "discount_score",
    "discount_score_by_band",
    "discount_score_by_group",
    "discount_score_by_note",
)

# A table, the place of a row in it, a column, and what is done to the figure.
CHANGES = [
    (WEEKLY, 0, "week_start", plus(timedelta(days=1))),
    (WEEKLY, 0, "last_day", plus(timedelta(days=1))),
    (WEEKLY, 0, "scored_customers", plus(1)),
    (WEEKLY, 0, "scored_customers_who_bought", plus(1)),
    (WEEKLY, 0, "share_of_scored_customers_who_bought", plus(0.01)),
    (WEEKLY, 0, "yes_customers", plus(1)),
    (WEEKLY, 0, "share_of_scored_customers_with_a_yes", plus(0.01)),
    (WEEKLY, 0, "yes_customers_who_bought", plus(1)),
    (WEEKLY, 0, "share_of_yes_customers_who_bought", plus(0.01)),
    (WEEKLY, 0, "bought_anyway_holds", turned_round),
    (WEEKLY, 0, "yes_pieces", plus(1)),
    (WEEKLY, 0, "yes_reduced_pieces", plus(-1)),
    (WEEKLY, 0, "yes_reduced_share", plus(-0.01)),
    (WEEKLY, 0, "no_pieces", plus(1)),
    (WEEKLY, 0, "no_reduced_pieces", plus(1)),
    (WEEKLY, 0, "no_reduced_share", plus(0.01)),
    (WEEKLY, 0, "reduced_share_later_holds", turned_round),
    (WEEKLY, 0, "part_2_alone_customers_who_bought", plus(1)),
    (WEEKLY, 0, "share_of_part_2_alone_customers_who_bought", plus(0.01)),
    (WEEKLY, 0, "part_2_alone_pieces", plus(1)),
    (WEEKLY, 0, "part_2_alone_reduced_pieces", plus(1)),
    (WEEKLY, 0, "part_2_alone_reduced_share", plus(0.01)),
    (WEEKLY, 0, "yes_customers_still_yes_later", plus(-1)),
    (WEEKLY, 0, "share_of_yes_customers_still_yes_later", plus(-0.01)),
    (WEEKLY, 0, "yes_customers_with_a_no_later", plus(1)),
    (WEEKLY, 0, "yes_customers_without_a_score_later", plus(1)),
    # A week without a later live week says nothing about a later week.
    (WEEKLY, LIVE_WEEKS - 1, "yes_customers_still_yes_later", lambda value: 0),
    (LINES_TABLE, 0, "line", other_words),
    (LINES_TABLE, 0, "weeks", plus(-1)),
    (LINES_TABLE, 0, "weeks_needed", plus(-1)),
    (LINES_TABLE, 0, "weeks_that_hold", plus(-1)),
    (LINES_TABLE, 1, "weeks_not_judged", plus(1)),
    (LINES_TABLE, 1, "holds", turned_round),
    (TOTALS, 0, "who", other_words),
    (TOTALS, 0, "customer_weeks", plus(1)),
    (TOTALS, 0, "customer_weeks_that_bought", plus(1)),
    (TOTALS, 1, "customer_weeks", plus(1)),
    (TOTALS, 1, "share_of_scored_customer_weeks", plus(0.01)),
    (TOTALS, 1, "customer_weeks_that_bought", plus(1)),
    (TOTALS, 1, "share_that_bought", plus(0.01)),
    (TOTALS, 1, "pieces", plus(1)),
    (TOTALS, 1, "reduced_pieces", plus(-1)),
    (TOTALS, 1, "reduced_share", plus(-0.01)),
    (TOTALS, 2, "customer_weeks", plus(1)),
    (TOTALS, 2, "pieces", plus(1)),
    (TOTALS, 2, "reduced_pieces", plus(1)),
    (TOTALS, 3, "customer_weeks", plus(1)),
    (TOTALS, 3, "customer_weeks_that_bought", plus(1)),
    (TOTALS, 3, "pieces", plus(1)),
    (TOTALS, 3, "reduced_share", plus(0.01)),
    (BANDS, 0, "band", other_words),
    (BANDS, 0, "lowest_score", plus(1)),
    (BANDS, 0, "answer_is_yes", turned_round),
    (BANDS, 0, "customer_weeks", plus(1)),
    (BANDS, 0, "share_of_customer_weeks", plus(0.01)),
    (BANDS, 0, "customer_weeks_that_bought", plus(1)),
    (BANDS, 0, "share_that_bought", plus(0.01)),
    (BANDS, 6, "customer_weeks", plus(1)),
    (BANDS, 6, "customer_weeks_that_bought", plus(1)),
    (BY_GROUP, 0, "customer_group", other_words),
    (BY_GROUP, 0, "scored_customers", plus(1)),
    (BY_GROUP, 5, "yes_customers", plus(-1)),
    (BY_GROUP, 5, "share_of_scored_customers_with_a_yes", plus(-0.01)),
    (BY_GROUP, 5, "share_of_yes_customers", plus(-0.01)),
    # Nobody who is Gone on the day of the groups has a score in the week from that day.
    (BY_GROUP, 6, "scored_customers", plus(10)),
    (BY_NOTE, 0, "note", other_words),
    (BY_NOTE, 0, "customers", plus(1)),
    (BY_NOTE, 1, "customers", plus(1)),
    (BY_NOTE, 1, "share_of_scored_customers", plus(0.01)),
    (BY_NOTE, 5, "note_order", plus(1)),
    ("replay_weekly", 0, "scored_customers", plus(1)),
    ("replay_weekly", 0, "scored_customers_who_bought", plus(1)),
    ("customer_groups_and_the_model", 0, "scored_customers", plus(1)),
]


@pytest.mark.parametrize(
    ("table", "row", "column", "change"),
    CHANGES,
    ids=[f"{table}-{row}-{column}" for table, row, column, _ in CHANGES],
)
def test_a_figure_changed_by_hand_stops_the_page(plain, table, row, column, change):
    tables = copy.deepcopy(plain)
    before = tables[table][row][column]
    tables[table][row][column] = change(before)
    assert tables[table][row][column] != before
    with pytest.raises(FindingsError):
        score_page.check_the_tables(tables)


def test_the_unchanged_tables_pass_and_so_does_a_copy(plain):
    score_page.check_the_tables(plain)
    score_page.check_the_tables(copy.deepcopy(plain))
    assert len(CHANGES) == len({(table, row, column) for table, row, column, _ in CHANGES})


def test_a_missing_week_or_a_missing_table_stops_the_page(plain):
    tables = copy.deepcopy(plain)
    del tables[WEEKLY][-1]
    with pytest.raises(FindingsError):
        score_page.check_the_tables(tables)
    tables = copy.deepcopy(plain)
    del tables[BY_NOTE][0]
    with pytest.raises(FindingsError):
        score_page.check_the_tables(tables)
    tables = copy.deepcopy(plain)
    del tables[BANDS][0]
    with pytest.raises(FindingsError):
        score_page.check_the_tables(tables)


# ----------------------------------------------------------------------------------------
# The page from what dbt builds on the made-up world of all tests
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def built(built_world) -> Tables:
    """The tables that the page reads, as dbt built them on the shared made-up world."""
    database = built_world[0]
    with duckdb.connect(str(database), read_only=True) as connection:
        return {
            table.name: built_table(connection, table.name, ", ".join(table.keys))
            for table_set in (DISCOUNT_SCORE, REPLAY, CUSTOMER_GROUPS)
            for table in table_set.tables
        }


def test_the_page_is_written_from_what_dbt_builds(built):
    score_page.check_the_tables(built)
    page = score_page.render(built, NO_RUN)
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    assert page.count("![") == len(score_charts.CHARTS)
    # The world is small, so its tables leave counts empty, and the page says so.
    assert "not shown" in page
    verdict = the_check(built).verdict
    assert verdict in (PASSES, DOES_NOT_PASS)
    assert f"**{verdict}.**" in page
    for _, cells in cells_of_the_tables(page):
        for cell in cells[1:]:
            if re.fullmatch(r"[0-9][0-9,]*", cell):
                assert not 1 <= int(cell.replace(",", "")) <= 9, cells


def test_the_tables_that_dbt_builds_carry_what_the_page_reads(built):
    for table_set in (DISCOUNT_SCORE, REPLAY, CUSTOMER_GROUPS):
        for table in table_set.tables:
            assert built[table.name], table.name
    assert len(built[WEEKLY]) == LIVE_WEEKS
    assert set(tables_of(ordinary)[WEEKLY][0]) == set(built[WEEKLY][0])
    for name in (LINES_TABLE, TOTALS, BANDS, BY_GROUP, BY_NOTE):
        assert set(tables_of(ordinary)[name][0]) == set(built[name][0]), name


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "world",
    [
        ordinary,
        moving,
        small_world,
        first_line_fails(ordinary, set(range(LIVE_WEEKS))),
        changed(ordinary, {YES: {"part_2": 40}, SURE_YES: {"part_2": 40}}),
    ],
    ids=["ordinary", "moving", "small counts", "first line fails", "nobody has a yes"],
)
def test_every_chart_is_drawn_whatever_the_tables_say(world, tmp_path):
    tables = tables_of(world)
    files = score_charts.draw_all(tables, tmp_path)
    assert sorted(file.stem for file in files) == sorted(
        chart.__name__ for chart in score_charts.CHARTS
    )
    for file in files:
        content = file.read_bytes()
        assert content.startswith(PNG_START)
        # The width of a PNG picture stands in bytes 16 to 19.
        assert int.from_bytes(content[16:20], "big") == score_charts.WIDTH_IN_DOTS


def test_the_charts_are_drawn_from_what_dbt_builds(built, tmp_path):
    files = score_charts.draw_all(built, tmp_path)
    assert len(files) == len(score_charts.CHARTS)
    assert all(file.read_bytes().startswith(PNG_START) for file in files)


def test_the_charts_of_the_pages_do_not_share_a_folder_or_a_name():
    others = (
        charts,
        markdown_charts,
        target_charts,
        model_charts,
        replay_charts,
        groups_charts,
        moves_charts,
        lists_charts,
        ranked_charts,
        judged_charts,
        voucher_charts,
    )
    folders = [module.FOLDER for module in others] + [score_charts.FOLDER]
    assert len(set(folders)) == len(others) + 1
    assert score_charts.FOLDER.parent == DISCOUNT_SCORE.folder
    names = {chart.__name__ for chart in score_charts.CHARTS}
    assert len(names) == len(score_charts.CHARTS) == 5
    for other in others:
        assert not names & {chart.__name__ for chart in other.CHARTS}


def test_a_scale_of_shares_never_ends_above_all():
    assert score_charts.steps_for([0.5, 1.0]) == (40, 100, 10)
    assert score_charts.steps_for([0.031, 0.047]) == (2, 5, 1)
    assert score_charts.steps_for([0.07, 0.127]) == (4, 14, 2)
    assert score_charts.steps_for([None, None]) == (0, 10, 5)
    assert score_charts.steps_for([None, 0.2]) == (15, 25, 5)


# ----------------------------------------------------------------------------------------
# Small things
# ----------------------------------------------------------------------------------------


def test_two_equal_parts_of_71_are_just_enough_for_a_yes():
    equal = score_page.smallest_equal_parts()
    assert equal * equal >= 100 * YES_FROM_SCORE > (equal - 1) * (equal - 1)
    assert equal == 71


def test_shares_that_differ_are_never_written_as_the_same_number():
    assert score_page.side_by_side(0.12, 0.13) == ("12.0%", "13.0%")
    assert score_page.side_by_side(0.1234, 0.1236) == ("12.3%", "12.4%")
    # With one digit both would read "12.3%", so a second digit is written.
    assert score_page.side_by_side(0.1231, 0.1234) == ("12.31%", "12.34%")
    assert score_page.side_by_side(0.12311, 0.12314) == ("12.311%", "12.314%")
    # Equal shares stay equal, with one digit.
    assert score_page.side_by_side(0.5, 0.5) == ("50.0%", "50.0%")


def test_a_count_is_written_with_its_thousands(plain_page):
    assert whole(12_000) in plain_page
    assert "Over the 12 live weeks a score was given 12,000 times" in in_one_line(plain_page)
    assert "**35.0% of the scored customers have a yes.**" in plain_page
    assert "In every single week 350 customers have a yes." in in_one_line(plain_page)


# ----------------------------------------------------------------------------------------
# The page in the repository, and the saved tables it is written from
# ----------------------------------------------------------------------------------------
#
# Everything from here on was added after the tables had been printed, so these tests know
# the result. They hold three things together: the saved tables, the page that the code
# writes from them, and the pages typed by hand that repeat a figure of the step.

PAGE = ROOT / score_page.PAGE
SAVED = ROOT / DISCOUNT_SCORE.folder
CHARTS = ROOT / score_charts.FOLDER
# The page reads three sets of saved tables: its own six, the weeks of the replay of
# step 2.3 and the customer groups of step 2B.1.
TABLE_SETS = (DISCOUNT_SCORE, REPLAY, CUSTOMER_GROUPS)
# The heading on the decisions page under which everything is listed that was changed on
# the page of the step, or noticed about it, after its result was known.
WHAT_HAPPENED = score_page.WHAT_HAPPENED
# Where the part of this step ends on the decisions page: with the rules of step 3.2, which
# was built after the final list and stands in the part on stage 3 all the same.
AFTER_THE_STEP = (
    "**Step 3.2: a yes or no rule for vouchers, tried on the customers of the voucher test.**"
)
# The run that printed the tables of this step for the first time. A later step prints all
# tables again, and the saved tables then name that later run. The decisions page tells
# what happened when the discount score was built, so it keeps naming this one.
FIRST_PRINT = "52408924653"
# Where the paragraph of this step ends on the front page: at the paragraph on the final
# list of step 5.1, which was built next.
THE_NEXT_PARAGRAPH = "**The final list puts the three answers into one table.**"
ROWS_OF_THE_TABLES = {
    "discount_score_lines": 2,
    "discount_score": 4,
    "discount_score_weekly": 12,
    "discount_score_by_band": 10,
    "discount_score_by_group": 8,
    "discount_score_by_note": 48,
}
# The four columns of the weekly table that look a week up again four weeks later.
STEADY_COLUMNS = (
    "yes_customers_still_yes_later",
    "share_of_yes_customers_still_yes_later",
    "yes_customers_with_a_no_later",
    "yes_customers_without_a_score_later",
)
# The two bands whose buyers the rule on small groups does not show, and the one group
# whose customers with a yes it does not show.
BANDS_WITH_HIDDEN_BUYERS = ("80 to 89", "90 to 100")
GROUP_WITH_HIDDEN_YES = "Regular"
# A percentage, or a count with a comma: the figures that a page typed by hand may repeat
# only if they stand on the page of the step.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
# Two figures of the decisions page are no results of this step. The first is the number
# of rows of the table of what the buyers paid, which is the buyers of the live weeks
# added up and stands on the page of the replay. The second is how many GiB BigQuery reads
# for free in a month.
FROM_ELSEWHERE = {"917,354": "docs/replay.md", "1,024": "docs/result_tables.md"}


def width_and_height(picture: Path) -> tuple[int, int]:
    """The size of a PNG picture in dots. It is written right after the start of the file."""
    start = picture.read_bytes()[:24]
    assert start[:8] == PNG_START, f"{picture.name} is not a PNG picture"
    return struct.unpack(">II", start[16:24])


def percent(top: int, bottom: int) -> str:
    """A share as the pages write it, worked out here from two whole numbers."""
    return f"{100 * top / bottom:.1f}%"


def day(week: dict) -> str:
    """The first day of a week as the pages write it: 1 Jul 2020."""
    first = week["week_start"]
    return f"{first.day} {first:%b %Y}"


@pytest.fixture(scope="module")
def saved() -> tuple[Tables, str]:
    """The three sets of saved tables together, as the page reads them, and their run."""
    tables, runs = {}, set()
    for table_set in TABLE_SETS:
        answers, run = saved_answers(table_set, ROOT / table_set.folder)
        tables.update(answers)
        runs.add(run)
    assert len(runs) == 1, "the saved tables come from different runs"
    return tables, runs.pop()


@pytest.fixture(scope="module")
def real_page() -> str:
    return PAGE.read_text(encoding="utf-8")


def who(tables: Tables, name: str) -> dict:
    """One row of the table discount_score: a group of customers over all weeks."""
    return next(row for row in tables["discount_score"] if row["who"] == name)


def test_the_saved_tables_are_complete_and_unchanged(saved):
    tables, run = saved
    assert run.isdigit()
    names = [table.name for table in DISCOUNT_SCORE.tables]
    assert names == list(ROWS_OF_THE_TABLES)
    assert set(tables) >= set(names)
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{name}.csv" for name in names)])
    for name, rows in ROWS_OF_THE_TABLES.items():
        assert len(tables[name]) == rows, name
    # The rows carry the names of the project, in their order.
    assert tuple(row["line"] for row in tables["discount_score_lines"]) == LINES
    assert tuple(row["who"] for row in tables["discount_score"]) == WHO
    assert tuple(row["customer_group"] for row in tables["discount_score_by_group"]) == GROUPS
    weeks = tables["discount_score_weekly"]
    assert len(weeks) == LIVE_WEEKS
    assert [week["week_start"] for week in weeks] == [
        weeks[0]["week_start"] + timedelta(weeks=number) for number in range(LIVE_WEEKS)
    ]
    assert (day(weeks[0]), day(weeks[-1])) == ("1 Jul 2020", "16 Sep 2020")
    for week in weeks:
        notes = [
            row
            for row in tables["discount_score_by_note"]
            if row["week_start"] == week["week_start"]
        ]
        assert tuple(row["note"] for row in notes) == NOTES
        assert [row["note_order"] for row in notes] == [1, 2, 3, 4]


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(saved, tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(DISCOUNT_SCORE, folder)[1].isdigit()

    # One week more in which the second pass line is said to hold.
    held = saved[0]["discount_score_lines"][1]["weeks_that_hold"]
    file = folder / "discount_score_lines.csv"
    text = file.read_text(encoding="utf-8")
    one_line = f",{LIVE_WEEKS},{WEEKS_NEEDED},{held},0,false"
    assert text.count(one_line) == 1
    file.write_text(
        text.replace(one_line, f",{LIVE_WEEKS},{WEEKS_NEEDED},{held + 1},0,false"),
        encoding="utf-8",
    )
    with pytest.raises(AnswersError, match=r"discount_score_lines\.csv was changed"):
        saved_answers(DISCOUNT_SCORE, folder)


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, real_page):
    """If this fails, run: uv run python -m retail.reports.score_page"""
    tables, run = saved
    assert score_page.render(tables, run) == real_page
    # The code reads the same tables by itself, from where they are saved.
    its_tables, its_run = score_page.saved_tables()
    assert its_run == run
    assert {name: its_tables[name] for name in ROWS_OF_THE_TABLES} == {
        name: tables[name] for name in ROWS_OF_THE_TABLES
    }


def test_the_verdict_on_the_page_is_the_verdict_of_the_saved_tables(saved, real_page):
    """Worked out here a second time, from the single weeks and in fractions. The check of
    the step is asked only then."""
    tables, _ = saved
    weeks = tables["discount_score_weekly"]
    # The first pass line: a smaller share of the customers with a yes bought in the week
    # than of all scored customers.
    first = [
        Fraction(week["yes_customers_who_bought"], week["yes_customers"])
        < Fraction(week["scored_customers_who_bought"], week["scored_customers"])
        for week in weeks
    ]
    # The second pass line: the customers with a yes who bought paid a reduced price for a
    # larger share of their pieces than the customers with a no who bought.
    of_yes = [Fraction(week["yes_reduced_pieces"], week["yes_pieces"]) for week in weeks]
    of_no = [Fraction(week["no_reduced_pieces"], week["no_pieces"]) for week in weeks]
    second = [yes > no for yes, no in zip(of_yes, of_no, strict=True)]
    assert (sum(first), sum(second)) == (12, 8)
    assert sum(first) >= WEEKS_NEEDED > sum(second)
    assert [week["bought_anyway_holds"] for week in weeks] == first
    assert [week["reduced_share_later_holds"] for week in weeks] == second
    # In the four weeks in which the second line does not hold, the customers with a no
    # were ahead: no week is level.
    misses = [number for number, holds in enumerate(second) if not holds]
    assert [day(weeks[number]) for number in misses] == [
        "8 Jul 2020",
        "5 Aug 2020",
        "12 Aug 2020",
        "16 Sep 2020",
    ]
    assert all(of_yes[number] < of_no[number] for number in misses)
    check = the_check(tables)
    assert check.verdict == DOES_NOT_PASS and not check.passes
    assert check.bought_anyway.holds and not check.reduced_share_later.holds
    for line, row, held in zip(
        check.lines, tables["discount_score_lines"], (first, second), strict=True
    ):
        assert line.name == row["line"]
        assert line.weeks == row["weeks"] == LIVE_WEEKS
        assert row["weeks_needed"] == WEEKS_NEEDED
        assert line.weeks_that_hold == row["weeks_that_hold"] == sum(held)
        assert line.weeks_not_judged == row["weeks_not_judged"] == 0
        assert line.holds is row["holds"]
    # Over all weeks together the customers with a yes are ahead, which decides nothing.
    yes, no = who(tables, YES_BY_THE_SCORE), who(tables, NO_BY_THE_SCORE)
    assert Fraction(yes["reduced_pieces"], yes["pieces"]) > Fraction(
        no["reduced_pieces"], no["pieces"]
    )
    text = in_one_line(real_page)
    assert f"## In short - **{DOES_NOT_PASS}.**" in text
    assert text.count(f"**{DOES_NOT_PASS}.**") == 2
    assert PASSES not in text
    assert (
        '"Bought anyway": in 12 of the 12 weeks a smaller share of the customers with a yes '
        "bought in the week than of all scored customers, and at least 10 were asked for."
    ) in text
    assert (
        '"Reduced share later": in 8 of the 12 weeks the customers with a yes who bought paid '
        "a reduced price for a larger share of their pieces than the customers with a no who "
        "bought, and at least 10 were asked for."
    ) in text
    assert AS_FORESEEN in text and NOT_AS_FORESEEN not in text
    # The page says what follows from a score that does not pass: the owner is asked.
    assert THE_OWNER_IS_ASKED in text
    lines = real_page.splitlines()
    for number, week in enumerate(weeks):
        words = "holds" if second[number] else "does not hold"
        row = [line for line in lines if line.startswith(f"| {day(week)} | ")]
        assert any(line.endswith(f"| {words} |") for line in row), day(week)


def people_columns(name: str) -> list[str]:
    """The columns of a saved table that count customers, in one week or in all weeks."""
    return {
        "discount_score": ["customer_weeks", "customer_weeks_that_bought"],
        "discount_score_weekly": [
            "scored_customers",
            "scored_customers_who_bought",
            "yes_customers",
            "yes_customers_who_bought",
            "part_2_alone_customers_who_bought",
            "yes_customers_still_yes_later",
            "yes_customers_with_a_no_later",
            "yes_customers_without_a_score_later",
        ],
        "discount_score_by_band": ["customer_weeks", "customer_weeks_that_bought"],
        "discount_score_by_group": ["scored_customers", "yes_customers"],
        "discount_score_by_note": ["customers"],
        "discount_score_lines": [],
    }[name]


def empty_cells(tables: Tables) -> set[tuple[str, str, str]]:
    """Every cell of the six saved tables that holds nothing: table, row and column."""
    keys = {
        "discount_score_lines": lambda row: row["line"],
        "discount_score": lambda row: row["who"],
        "discount_score_weekly": day,
        "discount_score_by_band": lambda row: row["band"],
        "discount_score_by_group": lambda row: row["customer_group"],
        "discount_score_by_note": lambda row: f"{day(row)}, note {row['note_order']}",
    }
    return {
        (name, keys[name](row), column)
        for name in ROWS_OF_THE_TABLES
        for row in tables[name]
        for column, value in row.items()
        if value is None
    }


def test_no_saved_count_is_a_count_of_1_to_9_customers(saved):
    tables, _ = saved
    for table in DISCOUNT_SCORE.tables:
        rows = tables[table.name]
        names = list(rows[0])
        as_rows = [tuple(row[name] for name in names) for row in rows]
        check_table(table, names, as_rows, SMALLEST_GROUP)
    # Every count of customers that is shown is nobody or far from small.
    shown = [
        row[column]
        for name in ROWS_OF_THE_TABLES
        for row in tables[name]
        for column in people_columns(name)
        if row[column] is not None
    ]
    # All of them: the four groups, the weeks, the bands, the customer groups and the
    # notes, less the three counts that are hidden and the twelve that have no later week.
    assert len(shown) == 8 + 96 + 20 + 16 + 48 - 3 - 12
    assert all(count == 0 or count >= SMALLEST_GROUP for count in shown)
    # The page on the result tables gives the smallest of them.
    smallest = min(count for count in shown if count)
    assert smallest == 75
    piece = piece_of(
        text_of("docs/result_tables.md"),
        "## The tables of the discount score",
        "## How the tables are checked",
    )
    assert (
        f"Every other count of customers in the six tables is nobody or at least {smallest}"
    ) in piece


def test_the_empty_cells_are_the_ones_that_the_pages_name(saved):
    """Three counts are left empty by the rule on small groups, each with the shares that
    rest on it. The other empty cells have nothing to count."""
    tables, _ = saved
    weeks = tables["discount_score_weekly"]
    # Nothing to count: the last four live weeks have no week four weeks later in the
    # data, and two groups have no scored customer to take a share of.
    without_a_later_week = {
        ("discount_score_weekly", day(week), column)
        for week in weeks[LIVE_WEEKS - STEADY_WEEKS_LATER :]
        for column in STEADY_COLUMNS
    }
    without_a_scored_customer = {
        ("discount_score_by_group", row["customer_group"], "share_of_scored_customers_with_a_yes")
        for row in tables["discount_score_by_group"]
        if row["scored_customers"] == 0
    }
    assert {group for _, group, _ in without_a_scored_customer} == {"Gone", "No purchase yet"}
    # Left empty by the rule on small groups.
    hidden = {
        ("discount_score_by_group", GROUP_WITH_HIDDEN_YES, column)
        for column in (
            "yes_customers",
            "share_of_scored_customers_with_a_yes",
            "share_of_yes_customers",
        )
    } | {
        ("discount_score_by_band", band, column)
        for band in BANDS_WITH_HIDDEN_BUYERS
        for column in ("customer_weeks_that_bought", "share_that_bought")
    }
    assert empty_cells(tables) == without_a_later_week | without_a_scored_customer | hidden
    assert len(empty_cells(tables)) == 16 + 2 + 7
    # The two bands are the two highest ones, and both give a yes.
    bands = tables["discount_score_by_band"]
    assert tuple(row["band"] for row in bands[-2:]) == BANDS_WITH_HIDDEN_BUYERS
    assert all(row["answer_is_yes"] for row in bands[-2:])
    # The pages typed by hand name exactly these three counts, in words.
    status = piece_of(
        text_of("CLAUDE.md"), "- Found in step 3.3", "- The rules and the code of step 3.3"
    )
    decisions = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    result_tables = piece_of(
        text_of("docs/result_tables.md"),
        "## The tables of the discount score",
        "## How the tables are checked",
    )
    for name, text in (("the decisions page", decisions), ("result_tables.md", result_tables)):
        assert (
            "the Regular customers with a yes in the week from 1 Jul 2020" in text
            and 'the customers of the bands "80 to 89" and "90 to 100" who bought in their week'
            in text
        ), name
    assert (
        "how many Regular customers have a yes in the week from 1 Jul 2020, and how many "
        "customers of the two highest bands together bought in their week"
    ) in status


def test_two_numbers_can_be_worked_out_and_no_page_writes_them(saved, real_page):
    """The rule on small groups looks at each count by itself. Two numbers that the tables
    leave empty follow from the rows around them. The decisions page and the status say so
    in words, and the stricter rule that would close the gap waits for the owner. This
    test holds the gap in view. It writes neither number, and neither does any page."""
    tables, _ = saved
    # The Regular customers with a yes in the first live week: the customers with a yes of
    # that week, which the weekly table shows, less the seven other groups.
    groups = tables["discount_score_by_group"]
    others = [row["yes_customers"] for row in groups if row["customer_group"] != "Regular"]
    assert len(others) == 7 and None not in others
    regular_with_a_yes = tables["discount_score_weekly"][0]["yes_customers"] - sum(others)
    assert 0 < regular_with_a_yes < SMALLEST_GROUP
    # The buyers of the two highest bands together: the buyers with a yes over all weeks,
    # less the three other bands of a yes.
    bands = [row for row in tables["discount_score_by_band"] if row["answer_is_yes"]]
    assert [row["band"] for row in bands[-2:]] == list(BANDS_WITH_HIDDEN_BUYERS)
    of_the_others = [row["customer_weeks_that_bought"] for row in bands[:-2]]
    assert len(of_the_others) == 3 and None not in of_the_others
    buyers_of_both = who(tables, YES_BY_THE_SCORE)["customer_weeks_that_bought"] - sum(
        of_the_others
    )
    assert 0 < buyers_of_both < SMALLEST_GROUP
    # Neither band alone follows: nothing else in the tables splits the two.
    assert all(row["customer_weeks_that_bought"] is None for row in bands[-2:])
    # No table of a page shows a count of 1 to 9, and the page says "not shown" in exactly
    # the cells that rest on the three hidden counts.
    not_shown = 0
    for head, cells in cells_of_the_tables(real_page):
        if head in ("The rule", "The note"):
            cells = cells[1:]
        for cell in cells:
            not_shown += cell == NOT_SHOWN
            if re.fullmatch(r"[0-9][0-9,]*", cell):
                assert not 1 <= int(cell.replace(",", "")) <= 9, (head, cells)
    assert not_shown == 7
    for words in ("| Regular | 285,527 | not shown | not shown | not shown |",):
        assert words in real_page
    # The pages typed by hand say that the gap is there, and leave the numbers out.
    decisions = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    assert (
        "**Two numbers can be worked out from the public tables, though no table shows them.**"
    ) in decisions
    assert "Neither number is written on any page" in decisions
    status = text_of("CLAUDE.md")
    assert (
        "**Two numbers can be worked out from the public tables, though no table shows them:**"
    ) in status
    assert "Never write either number on a page." in status
    assert "No page writes either number." in text_of("docs/result_tables.md")


def test_every_chart_of_the_page_is_in_the_repository(saved, tmp_path, real_page):
    drawn = score_charts.draw_all(saved[0], tmp_path)
    names = sorted(path.name for path in drawn)
    assert len(names) == 5
    # The same pictures, no more and no fewer, are in the repository and on the page.
    assert names == sorted(path.name for path in CHARTS.iterdir())
    on_the_page = re.findall(r"\(([^)]+\.png)\)", real_page)
    assert names == sorted(Path(target).name for target in on_the_page)
    for path in drawn:
        assert width_and_height(CHARTS / path.name) == width_and_height(path)


def test_every_picture_and_every_link_of_the_page_leads_somewhere(real_page):
    targets = re.findall(r"\]\(([^)\s]+)\)", real_page)
    outside = [target for target in targets if target.startswith("https://")]
    files = [target for target in targets if target not in outside]
    assert outside and files
    for target in files:
        path, _, _ = target.partition("#")
        found = (PAGE.parent / path).resolve()
        assert found.exists(), f"The page links to {target}, which does not exist."
        assert ROOT.resolve() in found.parents
    for table in DISCOUNT_SCORE.tables:
        assert f"/{table.name}.csv)" in real_page and f"/{table.name}.sql)" in real_page
    # The page of the voucher test, and the paper behind that test.
    assert "(voucher_test.md)" in real_page
    assert "(https://arxiv.org/abs/2207.09920)" in real_page


def test_the_real_page_says_that_the_rules_came_first(saved, real_page):
    for commit in (score_page.RULES_COMMIT, score_page.PAGE_CODE_COMMIT):
        assert re.fullmatch(r"[0-9a-f]{40}", commit)
        assert real_page.count(f"/commit/{commit})") == 1
    for run in (score_page.FIRST_TRIAL, score_page.FIRST_BUILD, saved[1]):
        assert run.isdigit()
        assert f"/actions/runs/{run})" in real_page
    # No commit lies between the rules and the build, so the page names two commits: the
    # one with the rules and the one with the code of the page.
    assert score_page.COMMITS_BETWEEN == ()
    assert real_page.count("/commit/") == 2
    text = in_one_line(real_page)
    assert "No rule, limit, note or pass line was changed because of a result." in text
    assert "Their log shows counts only, and nobody looked at the tables of that trial." in text
    assert "Then the tables were built once from the full data" in text
    assert "The code that writes this page was pushed before any result was printed as well" in text
    assert "This paragraph was added afterwards, because a commit cannot name itself." in text
    # The page sends its reader to the list of what happened after the result was known,
    # so that list has to exist.
    assert f'under "{WHAT_HAPPENED}"' in text
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    assert decisions.count(f"**{WHAT_HAPPENED}.**") == 1


def test_the_real_page_has_its_parts_and_says_what_the_score_is_not(real_page):
    headings = [line for line in real_page.splitlines() if line.startswith("## ")]
    assert headings == HEADINGS
    text = in_one_line(real_page)
    assert "H&M has no part in it. The project sends nothing to anybody" in text
    assert "**The score is not the chance that a discount works.**" in text
    assert 'And "reduced" is a guess' in text
    assert "How large a discount is, is never worked out here: a person decides that." in text
    # No line is longer than the others of the project, unless it is a picture, one link or
    # one row of a table that cannot be broken.
    for line in real_page.splitlines():
        if len(line) > 100:
            assert line.startswith(("|", "![")) or " " not in line.strip(), line


# The pages typed by hand
# ----------------------------------------------------------------------------------------


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def piece_of(text: str, start: str, end: str) -> str:
    """The piece of a page from some words up to other words that follow them."""
    assert text.count(start) == 1, f"the words {start!r} do not stand on the page exactly once"
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def place_of(figure: str, text: str) -> int:
    """Where a figure stands in a text for the first time, or -1 if it does not.

    It is looked for as a whole figure: 1.3% is not found in 11.3%.
    """
    found = re.search(rf"(?<![0-9.,]){re.escape(figure)}", text)
    return -1 if found is None else found.start()


def what_the_pages_typed_by_hand_say() -> dict[str, str]:
    """The pieces of three pages that repeat results of this step, by the name of the page."""
    return {
        "README.md": piece_of(text_of("README.md"), f"**{DOES_NOT_PASS}.**", THE_NEXT_PARAGRAPH),
        "CLAUDE.md": piece_of(
            text_of("CLAUDE.md"),
            "- Done: step 3.3, first half",
            "- The rules of step 3.3, first half",
        ),
        "docs/decisions.md": piece_of(
            text_of("docs/decisions.md"), f"**{WHAT_HAPPENED}.**", AFTER_THE_STEP
        ),
    }


def test_a_figure_of_this_step_is_looked_for_as_a_whole_figure():
    assert place_of("1.3%", "of them 11.3%, of all 1.3%") == len("of them 11.3%, of all ")
    assert place_of("1.3%", "of them 11.3%") == -1
    assert FIGURE.findall("1.3% of 529,250 scores, 12 of the 12 weeks, a score of 50") == [
        "1.3%",
        "529,250",
    ]


def test_the_pages_typed_by_hand_repeat_the_verdict_of_the_saved_tables(saved):
    """Nobody may type a result that the saved tables do not hold. So these pieces of the
    front page, of the status and of the decisions page are compared with the tables."""
    tables, _ = saved
    check = the_check(tables)
    assert check.verdict == DOES_NOT_PASS
    held = [f"{line.weeks_that_hold} of the {line.weeks}" for line in check.lines]
    assert held == ["12 of the 12", "8 of the 12"]
    everybody, yes, no = (
        who(tables, name) for name in (ALL_SCORED, YES_BY_THE_SCORE, NO_BY_THE_SCORE)
    )
    bought = [
        percent(row["customer_weeks_that_bought"], row["customer_weeks"])
        for row in (yes, everybody)
    ]
    reduced = [percent(row["reduced_pieces"], row["pieces"]) for row in (yes, no)]
    assert (bought, reduced) == (["1.3%", "7.0%"], ["42.6%", "38.5%"])
    for name, piece in what_the_pages_typed_by_hand_say().items():
        assert f"**{DOES_NOT_PASS}" in piece, f"{name} does not give the verdict"
        assert PASSES not in piece, f"{name} gives the wrong verdict"
        # One pass line holds and the other does not, and the page says which.
        places = [piece.index(words) for words in held]
        assert places == sorted(places), f"{name} does not give the two lines in their order"
        assert "at least 10" in piece, f"{name} does not say how many weeks were needed"
        assert "passed one of its two pass lines and missed the other" in piece, name
        # The two shares of each line, the one of the customers with a yes first.
        for shares in (bought, reduced):
            places = [place_of(value, piece) for value in shares]
            assert -1 not in places, f"{name} does not give the shares {shares}"
            assert places == sorted(places), f"{name} does not give {shares} in their order"
        # What the missed line means for a yes.
        assert "seldom buys on their own" in piece, name
        assert "does not say reliably that the customer buys at reduced prices" in piece, name
        assert "no finding that a discount is needed" in piece, name
        assert re.search(
            r"[Nn]othing (here shows what a discount does|in H&M's data "
            r"(can show|could have shown) that a discount works)",
            piece,
        ), f"{name} does not say that nothing shows what a discount does"
    pieces = what_the_pages_typed_by_hand_say()
    # The front page says that nothing is sent, and what the score is not.
    assert "the project sends nothing to anybody" in pieces["README.md"]
    assert "The score is never the chance that a discount works" in pieces["README.md"]
    assert "The score is no percentage of anything" in pieces["README.md"]
    assert "the amount of a discount stays a person's decision" in pieces["README.md"]
    # The front page has the result in its table of findings, after the voucher test.
    front_page = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    rows = [line for line in front_page if line.startswith("| Over 12 later weeks, a discount")]
    assert len(rows) == 1, "the table of findings has no row about the discount score, or several"
    share_with_a_yes = percent(yes["customer_weeks"], everybody["customer_weeks"])
    assert f"**{share_with_a_yes}**" in rows[0]
    assert place_of(bought[0], rows[0]) < place_of(bought[1], rows[0])
    assert -1 not in (place_of(bought[0], rows[0]), place_of(bought[1], rows[0]))
    assert "held in 8 of 12 weeks, and 10 were asked for" in rows[0]
    assert "The score passed one of its two tests and missed the other." in rows[0]
    assert "nothing here shows what a discount does" in rows[0]
    # The two rows about the voucher shop come first: the read-out of its test, and since
    # 29 Dec 2026 the yes or no rule that was made from it. The row about H&M's own
    # customers follows them.
    place = front_page.index(rows[0])
    assert front_page[place - 2].startswith("| In a real test that another shop")
    assert front_page[place - 1].startswith("| A yes or no rule for vouchers,"), (
        "the row about the discount score follows the two rows about the voucher shop"
    )


def test_every_figure_that_a_page_typed_by_hand_repeats_stands_on_the_page(real_page):
    on_the_page = set(FIGURE.findall(in_one_line(real_page)))
    for name, piece in what_the_pages_typed_by_hand_say().items():
        typed = set(FIGURE.findall(piece))
        assert typed, f"{name} gives no figure of the step"
        if name == "docs/decisions.md":
            # Two figures are no results of this step, and each stands where it belongs.
            assert set(FROM_ELSEWHERE) <= typed
            for figure, page in FROM_ELSEWHERE.items():
                assert place_of(figure, text_of(page)) != -1, f"{figure} is not on {page}"
            typed -= set(FROM_ELSEWHERE)
        assert typed <= on_the_page, (
            f"{name} gives {sorted(typed - on_the_page)}, which the page of the step does not"
        )


def test_the_decisions_page_lists_what_happened_after_the_result_was_known():
    """The page of the step sends its readers to that list, so each point has its line."""
    piece = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    # The runs behind the result, and the two commits that came before it.
    for run in (score_page.FIRST_TRIAL, score_page.FIRST_BUILD, FIRST_PRINT):
        assert f"/actions/runs/{run})" in piece
    for commit in (score_page.RULES_COMMIT, score_page.PAGE_CODE_COMMIT):
        assert f"/commit/{commit})" in piece
    assert "no commit lies between the rules and the run" in piece
    assert (
        "No rule, limit, note, read-out or pass line was changed after the first numbers "
        "were seen, and neither was the verdict."
    ) in piece
    leads = (
        "The logs showed counts only, and none of them is a result.",
        "The first pass line holds, as the rules had said it would.",
        "The second pass line does not hold in enough weeks.",
        "The verdict was left as the rules give it.",
        "What the missed line means for a yes.",
        "Why the second line may be weak: a reading, and no result.",
        "The owner was asked how to go on, and until the owner says otherwise the score "
        "stays as it was built.",
        "Two numbers can be worked out from the public tables, though no table shows them.",
        "Nothing on the page was changed after the result was known, apart from one "
        "paragraph: the one that names the commit with the code of the page.",
        "The customers with a yes, noticed on the page.",
        "The simple rule, noticed on the page.",
        "The four notes, noticed on the page.",
        "The older pages were written again, and only the run they name changed.",
        "What the step cost.",
        "Step 3.3, first half, ends here, and the final list comes next.",
    )
    for words in leads:
        assert f"**{words}**" in piece, words
    # Every line of that list is dated by the day on which the tables were printed.
    lines = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8").splitlines()
    start = next(n for n, line in enumerate(lines) if line.startswith(f"**{WHAT_HAPPENED}.**"))
    end = next(n for n, line in enumerate(lines) if line.startswith(AFTER_THE_STEP))
    assert start < end
    dated = [line for line in lines[start:end] if line.startswith("| ") and "Dec 2026" in line[:15]]
    assert len(dated) == len(leads) == 15
    assert all(line.startswith("| 28 Dec 2026 | **") for line in dated)
    # What Claude decided, and not the rules, is the owner's to change, and the list says so.
    for words in (leads[3], leads[6], leads[7], leads[14]):
        line = next(line for line in dated if f"**{words}**" in line)
        assert line.endswith("| Claude, the owner can change it |"), words
    # The score stays as built until the owner says otherwise, and the owner is asked again.
    how_to_go_on = next(line for line in dated if f"**{leads[6]}**" in line)
    assert "the question is put again in the report of this step, in plain words" in how_to_go_on
    assert (
        "the two parts, the score, the answer and the note stand in columns of their own"
    ) in how_to_go_on
    # The older pages: 66 tables were printed, and the six of this step were new.
    assert "All 60 older tables came out the same in every digit." in piece


def test_what_the_decisions_page_says_of_the_weeks_is_true_of_the_saved_tables(saved):
    tables, _ = saved
    piece = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    weeks = tables["discount_score_weekly"]
    # The first pass line: the lowest and the highest share of each group in a single week.
    of_yes = [percent(week["yes_customers_who_bought"], week["yes_customers"]) for week in weeks]
    of_all = [
        percent(week["scored_customers_who_bought"], week["scored_customers"]) for week in weeks
    ]
    assert (
        f"between {min(of_yes)} and {max(of_yes)} of them, against {min(of_all)} to {max(of_all)}"
    ) in piece
    # The second pass line: the weeks in which it does not hold.
    assert "It holds in 8 of the 12 weeks." in piece
    assert "It does not hold in the weeks from 8 Jul, 5 Aug, 12 Aug and 16 Sep 2020." in piece
    gaps = {
        day(week): Fraction(week["yes_reduced_pieces"], week["yes_pieces"])
        - Fraction(week["no_reduced_pieces"], week["no_pieces"])
        for week in weeks
    }
    shares = {
        day(week): (
            percent(week["yes_reduced_pieces"], week["yes_pieces"]),
            percent(week["no_reduced_pieces"], week["no_pieces"]),
        )
        for week in weeks
    }
    ahead = sorted((name for name, gap in gaps.items() if gap > 0), key=gaps.get)
    behind = sorted((name for name, gap in gaps.items() if gap < 0), key=gaps.get)
    assert (len(ahead), len(behind)) == (8, 4)
    # The two narrowest leads lie a tenth of a point apart, as the page writes them.
    assert sorted(ahead[:2]) == ["15 Jul 2020", "22 Jul 2020"]
    for name in ahead[:2]:
        assert Fraction(1, 2000) < gaps[name] < Fraction(3, 2000), name
    assert (
        "In two of the weeks in which it holds, the two shares lie a tenth of a point apart: "
        f"{shares['15 Jul 2020'][0]} against {shares['15 Jul 2020'][1]} in the week from "
        f"15 Jul 2020, and {shares['22 Jul 2020'][0]} against {shares['22 Jul 2020'][1]} in "
        "the week from 22 Jul 2020."
    ) in piece
    # The two widest leads, and the widest gap the other way.
    assert ahead[-2:] == ["9 Sep 2020", "2 Sep 2020"]
    assert (
        "The widest gaps in favour of the customers with a yes are "
        f"{shares['2 Sep 2020'][0]} against {shares['2 Sep 2020'][1]} in the week from "
        f"2 Sep 2020 and {shares['9 Sep 2020'][0]} against {shares['9 Sep 2020'][1]} in the "
        "week from 9 Sep 2020."
    ) in piece
    assert behind[0] == "16 Sep 2020"
    assert (
        "The widest gap against them is that of the last week: "
        f"{shares['16 Sep 2020'][0]} against {shares['16 Sep 2020'][1]}."
    ) in piece
    # The line rests on few customers.
    buyers = [week["yes_customers_who_bought"] for week in weeks]
    pieces = [week["yes_pieces"] for week in weeks]
    assert (
        f"in a single week between {min(buyers)} and {max(buyers)} customers with a yes "
        f"bought, with {whole(min(pieces))} to {whole(max(pieces))} pieces that could be compared"
    ) in piece
    # Over all weeks the customers with a yes are ahead, and that decides nothing.
    yes, no = who(tables, YES_BY_THE_SCORE), who(tables, NO_BY_THE_SCORE)
    assert (
        "Over all 12 weeks together the customers with a yes are ahead, with "
        f"{percent(yes['reduced_pieces'], yes['pieces'])} against "
        f"{percent(no['reduced_pieces'], no['pieces'])}."
    ) in piece
    # The rows of the two stored tables, which the log of the build showed: the scored
    # customers of the live weeks added up, and the buyers of those weeks added up.
    scored = sum(week["scored_customers"] for week in weeks)
    buying = sum(week["buying_customers"] for week in tables["replay_weekly"])
    assert scored == who(tables, ALL_SCORED)["customer_weeks"]
    assert (
        f"`fct_discount_scores` has {whole(scored)} rows and `fct_discount_outcomes` "
        f"{whole(buying)}, and the six result tables have 2, 4, 12, 10, 8 and 48 rows"
    ) in piece
    assert list(ROWS_OF_THE_TABLES.values()) == [2, 4, 12, 10, 8, 48]


def test_what_the_status_says_in_words_is_true_of_the_saved_tables(saved):
    """The status is typed by hand and long. Each of its statements about the score is
    worked out here from the saved tables."""
    tables, _ = saved
    status = text_of("CLAUDE.md")
    found = piece_of(status, "- Found in step 3.3", "- The rules and the code of step 3.3")
    weeks = tables["discount_score_weekly"]
    everybody, yes, no, simple = (who(tables, name) for name in WHO)
    # How many scores, and how many of them are a yes.
    with_a_yes = [week["yes_customers"] for week in weeks]
    shares_with_a_yes = [percent(week["yes_customers"], week["scored_customers"]) for week in weeks]
    assert sum(with_a_yes) == yes["customer_weeks"] == simple["customer_weeks"]
    assert (
        f"over the 12 live weeks a score was given {whole(everybody['customer_weeks'])} times, "
        "where a customer with a score in three weeks counts three times. "
        f"{whole(yes['customer_weeks'])} of those scores are 50 or more, so "
        f"{percent(yes['customer_weeks'], everybody['customer_weeks'])} have a yes. In a "
        f"single week between {whole(min(with_a_yes))} and {whole(max(with_a_yes))} customers "
        "have a yes, and their share falls over the summer, from "
        f"{shares_with_a_yes[0]} in the week from {day(weeks[0])} to {shares_with_a_yes[-1]} in "
        f"the week from {day(weeks[-1])}."
    ) in found
    # "Falls over the summer": the last four weeks all lie below the first four.
    exact = [Fraction(week["yes_customers"], week["scored_customers"]) for week in weeks]
    assert max(exact[-4:]) < min(exact[:4])
    # The second pass line, week by week.
    assert (
        "it does not hold in the weeks from 8 Jul, 5 Aug, 12 Aug and 16 Sep 2020. In two of "
        "the 8 weeks in which it holds, the two shares lie a tenth of a point apart: 47.4% "
        "against 47.3% in the week from 15 Jul 2020, and 42.9% against 42.8% in the week from "
        "22 Jul 2020."
    ) in found
    buyers = [week["yes_customers_who_bought"] for week in weeks]
    assert (
        f"Over the 12 weeks, {whole(yes['customer_weeks_that_bought'])} times a customer with "
        f"a yes bought, with {whole(yes['pieces'])} pieces that could be compared, against "
        f"{whole(no['customer_weeks_that_bought'])} times a customer with a no, with "
        f"{whole(no['pieces'])} pieces. In a single week {min(buyers)} to {max(buyers)} "
        "customers with a yes bought."
    ) in found
    # The simple rule.
    assert (
        f"{percent(simple['customer_weeks_that_bought'], simple['customer_weeks'])} of its "
        "customers bought in their week, and they paid a reduced price for "
        f"{percent(simple['reduced_pieces'], simple['pieces'])} of their pieces, against "
        f"{percent(everybody['reduced_pieces'], everybody['pieces'])} for all scored customers."
    ) in found
    paid_more = sum(
        Fraction(week["part_2_alone_reduced_pieces"], week["part_2_alone_pieces"])
        > Fraction(week["yes_reduced_pieces"], week["yes_pieces"])
        for week in weeks
    )
    bought_more = sum(
        week["part_2_alone_customers_who_bought"] > week["yes_customers_who_bought"]
        for week in weeks
    )
    assert (paid_more, bought_more) == (12, 12)
    assert (
        "It was ahead of the score in what its customers paid in 12 of the 12 weeks, and "
        "behind it in who buys anyway in 12 of the 12 weeks"
    ) in found
    # What is a reading and what is a guess is marked as such.
    assert "Claude's reading of that, which the page does not state:" in found
    assert "A guess at why, and no result:" in found
    # Steady.
    first_weeks = weeks[: LIVE_WEEKS - STEADY_WEEKS_LATER]
    looked_up = sum(week["yes_customers"] for week in first_weeks)
    still, a_no, no_score = (
        sum(week[column] for week in first_weeks)
        for column in (STEADY_COLUMNS[0], STEADY_COLUMNS[2], STEADY_COLUMNS[3])
    )
    assert still + a_no + no_score == looked_up
    assert (
        f"of the customers with a yes in one of the first {len(first_weeks)} live weeks, "
        f"{percent(still, looked_up)} still had a yes {STEADY_WEEKS_LATER} weeks later, "
        f"{percent(a_no, looked_up)} had a no then and {percent(no_score, looked_up)} had no "
        "score any more."
    ) in found
    # The bands.
    bands = tables["discount_score_by_band"]
    lowest, fifties = bands[0], bands[5]
    assert (lowest["band"], fifties["band"]) == ("0 to 9", "50 to 59")
    assert (
        f"{percent(lowest['customer_weeks'], everybody['customer_weeks'])} of all scores lie in "
        'the band "0 to 9", and '
        f"{percent(lowest['customer_weeks_that_bought'], lowest['customer_weeks'])} of those "
        "customers bought in their week."
    ) in found
    shown = [
        (row["band"], Fraction(row["customer_weeks_that_bought"], row["customer_weeks"]))
        for row in bands
        if row["customer_weeks_that_bought"] is not None
    ]
    assert [share for _, share in shown] == sorted((share for _, share in shown), reverse=True)
    last_band, last_share = shown[-1]
    assert (
        "Among the figures that are shown, the share that bought falls from band to band, "
        f'down to {100 * float(last_share):.1f}% in the band "{last_band}".'
    ) in found
    assert (
        f"{whole(fifties['customer_weeks'])} of the {whole(yes['customer_weeks'])} scores with "
        'a yes lie in the band "50 to 59".'
    ) in found
    # By customer group, for the first live week.
    groups = {row["customer_group"]: row for row in tables["discount_score_by_group"]}
    first_week = weeks[0]["yes_customers"]

    def of_the_group(name: str) -> str:
        return percent(groups[name]["yes_customers"], groups[name]["scored_customers"])

    assert (
        f"{percent(groups['Slipping away']['yes_customers'], first_week)} of the customers "
        "with a yes are in the group Slipping away, where "
        f"{of_the_group('Slipping away')} of the scored customers have a yes. In the group "
        f"Occasional it is {of_the_group('Occasional')}, in New {of_the_group('New')} and in "
        f'Back {of_the_group("Back")}. No Frequent customer has a yes. Gone and "No purchase '
        'yet" have no scored customer, by the rules.'
    ) in found
    assert groups["Frequent"]["yes_customers"] == 0 < groups["Frequent"]["scored_customers"]
    assert groups["Gone"]["scored_customers"] == groups["No purchase yet"]["scored_customers"] == 0
    # The notes.
    notes = tables["discount_score_by_note"]
    by_note = {
        order: [row for row in notes if row["note_order"] == order] for order in (1, 2, 3, 4)
    }
    over_all_weeks = [
        percent(sum(row["customers"] for row in rows), everybody["customer_weeks"])
        for rows in by_note.values()
    ]
    assert (
        f"{over_all_weeks[0]} of the scores have the first note, {over_all_weeks[1]} the "
        f"second, {over_all_weeks[2]} the third and {over_all_weeks[3]} the fourth."
    ) in found
    scored = {week["week_start"]: week["scored_customers"] for week in weeks}
    moves = {}
    for order, rows in by_note.items():
        exact = [Fraction(row["customers"], scored[row["week_start"]]) for row in rows]
        moves[order] = (max(exact) - min(exact), min(exact), max(exact))
    assert max(moves, key=lambda order: moves[order][0]) == 3
    assert (
        "the third note moves most, from "
        f"{100 * float(moves[3][1]):.1f}% to {100 * float(moves[3][2]):.1f}%."
    ) in found
    # The note of a yes is the yes: the first note counts the customers with a yes.
    assert [row["customers"] for row in by_note[1]] == with_a_yes


def test_the_status_names_the_page_and_keeps_the_parts_of_this_step_in_order():
    status = text_of("CLAUDE.md")
    done = piece_of(status, "- Done: step 3.3, first half", "- **Say this wherever")
    assert "`docs/discount_score.md` is the page of the step, with five charts." in done
    assert "The final list of step 5.1 was built next." in done
    assert (
        status.index("- Done: step 3.3, first half")
        < status.index("- **Say this wherever the discount score")
        < status.index("- Decided by Claude on 28 Dec 2026, and the owner can change it")
        < status.index("- Found in step 3.3")
        < status.index("- The rules and the code of step 3.3, first half")
        < status.index("- The rules of step 3.3, first half:")
        < status.index("- What the score is not")
        < status.index("- The SQL of step 3.3, first half:")
    )
    assert "In progress: step 3.3" not in status
    # Who decided what: the owner asked for the score, and Claude decided to go on with it
    # as built until the owner says otherwise.
    decided = piece_of(
        status,
        "- Decided by Claude on 28 Dec 2026, and the owner can change it",
        "- Found in step 3.3",
    )
    assert "The report of the step asks the owner again, in plain words" in decided
    assert "If the owner chooses another way, do that first." in decided
    assert "Do not change the score, a limit or a pass line to make the score pass" in decided
    # What has to be said wherever the score is shown.
    say_this = piece_of(status, "- **Say this wherever the discount score", "- Decided by Claude")
    assert "the score passed one of its two pass lines and missed the other" in say_this
    assert "nothing in H&M's data can show that a discount works" in say_this
    # Of the other steps of the stage, step 3.2 is done since 29 Dec 2026, and the second
    # half of step 3.3 since 30 Dec 2026. The two halves have a line each.
    assert status.count("Done: step 3.2") == 1
    assert status.count("Done: step 3.3, first half") == 1
    assert status.count("Done: step 3.3, second half") == 1
    assert status.count("Done: step 3.3") == 2
    assert status.index("- Done: step 3.3, first half") < status.index(
        "- Done: step 3.3, second half"
    )


def test_the_page_on_the_result_tables_describes_the_saved_tables(saved):
    tables, run = saved
    result_tables = text_of("docs/result_tables.md")
    piece = piece_of(
        result_tables, "## The tables of the discount score", "## How the tables are checked"
    )
    for name, rows in ROWS_OF_THE_TABLES.items():
        assert re.search(rf"\| `{name}` \| [^|]+ \| {rows} \|", piece), name
    assert f"/actions/runs/{score_page.FIRST_BUILD})" in piece
    assert "(discount_score.md)" in piece
    # The verdict, with the weeks of each line.
    check = the_check(tables)
    assert (
        f"**{check.verdict}.** It passed one of its two pass lines and missed the other." in piece
    )
    assert (
        f'"{BOUGHT_ANYWAY}" holds in {check.bought_anyway.weeks_that_hold} of the 12 weeks and '
        f'"{REDUCED_SHARE_LATER}" in {check.reduced_share_later.weeks_that_hold}, where each '
        f"needs at least {WEEKS_NEEDED}."
    ) in piece
    # The run that printed the saved tables is named where the page compares the builds.
    assert f"/actions/runs/{run})" in result_tables
    assert "all 66 tables were printed" in result_tables
    # This part is the last one about tables of a step, after the part of step 3.1.
    assert result_tables.index("## The tables of the voucher test") < result_tables.index(
        "## The tables of the discount score"
    )
    # The page that is written by code is one of twelve, and the page says how to write it.
    assert "uv run python -m retail.reports.score_page" in result_tables
    assert "`score_page.py` for [discount_score.md](discount_score.md)" in result_tables


def test_the_front_page_leads_to_the_page_of_the_step(real_page):
    front_page = text_of("README.md")
    assert front_page.count("(docs/discount_score.md)") >= 3
    # The chart of the second pass line, with the words of the page for readers who cannot
    # see it, leads to the part of the page on the test.
    words = re.search(
        r"!\[([^\]]+)\]\(\.\./reports/discount_score/charts/reduced_share_by_week\.png\)", real_page
    )
    assert words is not None
    assert (
        f"[![{words.group(1)}](reports/discount_score/charts/reduced_share_by_week.png)]"
        "(docs/discount_score.md#the-test-week-by-week)"
    ) in (ROOT / "README.md").read_text(encoding="utf-8")
    assert "## The test, week by week" in HEADINGS
    # The roadmap says what is done of the stage and what comes next, and the status block
    # at the top says that the score missed one of its two pass lines.
    lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    stage = [line for line in lines if line.startswith("| 3. Who needs a discount")]
    assert len(stage) == 1
    assert "Done on 30 Dec 2026, apart from one row in the table of all tests" in stage[0]
    assert "Done as well: a discount score for each of H&M's own customers" in stage[0]
    assert "It passed one of its two pass lines and missed the other" in stage[0]
    # The yes or no rule on the customers of the voucher shop is done since 29 Dec 2026,
    # and the design of a test on one page since 30 Dec 2026, which closed the stage.
    assert "Done as well: a yes or no rule for vouchers" in stage[0]
    assert "Done as well: [the design of the test](docs/retailer_test.md)" in stage[0]
    assert "In progress" not in stage[0] and "Still to come" not in stage[0]
    at_the_top = in_one_line(" ".join(line[1:] for line in lines if line.startswith(">")))
    assert (
        "The score passed one and missed the other, and every place that shows the score says so."
    ) in at_the_top
    assert "The dashboard is still to come." in at_the_top
    assert "**A missed pass line is reported as missed.**" in front_page


def test_the_list_of_ideas_gives_no_figure_of_the_step():
    """The list of ideas is typed by hand and no test compares figures on it with the saved
    tables. So what it says of the score is said in words."""
    ideas = text_of("docs/improvements.md")
    piece = ideas[ideas.index("Noted in step 3.3, the discount score:") :]
    assert FIGURE.findall(piece) == []
    # Where a changed score could be tested, and what would have to be said of those weeks.
    assert "The 12 judging weeks of step 2.2, 8 Apr to 30 Jun 2020, could." in piece
    assert "It is the owner's to decide." in piece
    assert "(decisions.md)" in piece
