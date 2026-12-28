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
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import timedelta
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
from retail.reports.answers import CUSTOMER_GROUPS, DISCOUNT_SCORE, REPLAY, SMALLEST_GROUP
from retail.reports.customer_groups import GROUPS
from retail.reports.discount_score import (
    ANSWER_NO,
    ANSWER_YES,
    BOUGHT_ANYWAY,
    DOES_NOT_PASS,
    LIVE_WEEKS,
    NOTE_SENTENCES,
    PART_IS_HIGH_FROM,
    PASSES,
    REDUCED_SHARE_LATER,
    RULES,
    STEADY_WEEKS_LATER,
    WEEKS_NEEDED,
    YES_FROM_SCORE,
    the_check,
)
from retail.reports.findings import FindingsError, share, whole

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
    rules = decisions[start : decisions.index("### Looked at and not chosen", start)]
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
