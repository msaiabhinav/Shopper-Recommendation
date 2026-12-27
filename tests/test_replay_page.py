"""The page on the replay of the live weeks is written by code, whatever the tables say.

The page of step 2.3 (docs/replay.md) says whether the best model of step 2.2 holds up in
the last 12 weeks of the data, which had no part in building it. Nobody knew that before the
replay had run on the full data. So the code that writes the page has a sentence for either
outcome, and these tests try each of them. They were written before that run.

They write the page from the result tables of the made-up world (tests/conftest.py): a few
hundred made-up customers who buy by chance, with the models of step 2.2 trained on them and
the replay of step 2.3 run on its last weeks. Some tests change a number in a copy of those
tables, to bring about an outcome or to see that the page then refuses to be written. Every
number here is made up or changed on purpose. None is a result, and none is kept.
"""

from __future__ import annotations

import copy
import re
import shutil
import struct
from datetime import timedelta
from pathlib import Path

import duckdb
import pytest

from retail.propensity.plan import LIVE_WEEKS, WEEKS_TO_WIN
from retail.reports import (
    charts,
    findings,
    markdown_charts,
    model_charts,
    model_page,
    replay_charts,
    replay_page,
    target_charts,
)
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    MODEL_COMPARISON,
    REPLAY,
    TARGET_AND_FEATURES,
    AnswersError,
    as_csv,
    from_csv,
)
from retail.reports.collect_answers import SOURCE_FILE, saved_answers
from retail.reports.findings import FindingsError
from retail.reports.markdown_page import in_a_word
from retail.reports.model_charts import MODEL, MOST_OFTEN, MOST_RECENT

ROOT = Path(__file__).parents[1]
PNG_START = b"\x89PNG\r\n\x1a\n"
# A run on GitHub has a number. The tables of the made-up world come from no run.
NO_RUN = "1"
ORDERS = (MODEL, MOST_OFTEN, MOST_RECENT)

HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## What was replayed",
    "## The read-out: next week's buyers found in the top tenth",
    "## What the top tenth is worth to a marketing team",
    "## The forecast: how many buyers the model expected",
    "## Buyers without a score",
    "## The judging weeks of step 2.2 next to the live weeks",
    "## What this page cannot say",
    "## What the owner of the project can change",
    "## What comes next",
    "## How this page is made",
]


@pytest.fixture(scope="module")
def made_up(built_world) -> dict:
    """The result tables of the made-up world, read as the saved tables are read."""
    tables = {}
    with duckdb.connect(str(built_world[0]), read_only=True) as connection:
        for table_set in (BUSINESS_QUESTIONS, TARGET_AND_FEATURES, MODEL_COMPARISON, REPLAY):
            for table in table_set.tables:
                answer = connection.execute(f"select * from reporting.{table.name}")
                names = [column[0] for column in answer.description]
                # Written as text and read back, as a saved table is.
                names, rows = from_csv(as_csv(names, answer.fetchall()))
                tables[table.name] = [dict(zip(names, row, strict=True)) for row in rows]
    return tables


@pytest.fixture
def changed(made_up) -> dict:
    """A copy of the made-up tables that a test may change."""
    return copy.deepcopy(made_up)


def in_one_line(text: str) -> str:
    return " ".join(text.split())


def page_of(tables: dict) -> str:
    return in_one_line(replay_page.render(tables, NO_RUN))


def width_and_height(picture: Path) -> tuple[int, int]:
    """The size of a PNG picture in dots. It is written right after the start of the file."""
    start = picture.read_bytes()[:24]
    assert start[:8] == PNG_START, f"{picture.name} is not a PNG picture"
    return struct.unpack(">II", start[16:24])


# ----------------------------------------------------------------------------------------
# Changing the made-up tables, as dbt would have built them
# ----------------------------------------------------------------------------------------


def give(tables: dict, order: str, found_by_week: list[int]) -> None:
    """Let one order of the customers find these buyers in its top tenth, live week by week.

    The two shares of each week are changed with the count, so that the table still agrees
    with itself.
    """
    weeks = replay_charts.live_weeks(tables)
    for week, number in zip(weeks, found_by_week, strict=True):
        assert 0 <= number <= week["customers_in_top_tenth"]
        assert number <= week["scored_customers_who_bought"]
        week[f"top_tenth_customers_who_bought_{order}"] = number
        week[f"share_of_all_buyers_found_{order}"] = number / week["buying_customers"]
        week[f"share_of_scored_buyers_found_{order}"] = number / week["scored_customers_who_bought"]


def give_in_judging(tables: dict, order: str, found_by_week: list[int]) -> None:
    """The same for the judging weeks of step 2.2, in the tables of the comparison."""
    weeks = model_charts.judging_weeks(tables)
    for week, number in zip(weeks, found_by_week, strict=True):
        assert (
            0 <= number <= min(week["customers_in_top_tenth"], week["scored_customers_who_bought"])
        )
        week[f"top_tenth_customers_who_bought_{order}"] = number
        week[f"share_of_buyers_found_{order}"] = number / week["scored_customers_who_bought"]


def expect(tables: dict, expected_by_week: list[int]) -> None:
    """Let the model expect this many buyers among the scored customers, week by week."""
    for week, number in zip(replay_charts.live_weeks(tables), expected_by_week, strict=True):
        week["scored_customers_expected_to_buy"] = number


def name_the_best(tables: dict, candidate: str) -> None:
    """Another candidate is the best model of the comparison, and the replay followed."""
    for row in tables["propensity_contest"]:
        row["is_the_best"] = row["candidate"] == candidate
    tables["propensity_model"][0]["model"] = candidate
    best = model_page.the_best(tables)
    model = tables["replay_model"][0]
    model["model"] = candidate
    model["models_in_the_blend"] = len(replay_page.its_models(tables))
    assert best["candidate"] == candidate


def without_channel_1(tables: dict, how_many: int) -> list:
    """Nothing is sold through sales channel 1 in the first live weeks. Their first days."""
    sales = replay_charts.sales_of_the_live_weeks(tables)[:how_many]
    for week in sales:
        week["pieces_channel_1"] = 0
    return [week["week_start"] for week in sales]


# ----------------------------------------------------------------------------------------
# The page as a whole
# ----------------------------------------------------------------------------------------


def test_the_page_can_be_written_from_the_tables_of_the_made_up_world(made_up):
    page = replay_page.render(made_up, NO_RUN)
    assert page.startswith("# The replay: does the model hold up in weeks it had never seen?")
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    assert page.endswith("\n") and not page.endswith("\n\n")
    # Written twice, it is the same page.
    assert replay_page.render(made_up, NO_RUN) == page
    # No line of text is longer than the others of the repository. Tables and pictures are.
    for line in page.splitlines():
        if not line.startswith(("|", "![", "<!--", "     ")) and "](" not in line:
            assert len(line) <= findings.WIDTH
    assert "None" not in page and "nan" not in page


def test_the_made_up_tables_have_the_parts_that_the_tests_change(made_up):
    weeks = replay_charts.live_weeks(made_up)
    assert len(weeks) == LIVE_WEEKS == 12
    # Enough buyers and enough room in the top tenth for the numbers that the tests give.
    assert min(week["scored_customers_who_bought"] for week in weeks) >= 12
    assert min(week["customers_in_top_tenth"] for week in weeks) >= 12
    # Some buyers have no score, so the two shares of the read-out differ.
    assert sum(week["buying_customers_not_scored"] for week in weeks) > 0
    # No live week of the made-up world is without sales through channel 1. A test adds one.
    assert not replay_page.live_without_channel_1(made_up, weeks)
    assert model_page.without_channel_1(made_up, model_charts.judging_weeks(made_up))
    assert len(made_up["replay_model"]) == 1


def test_the_page_says_whose_project_it_is_and_what_the_data_holds(made_up):
    page = replay_page.render(made_up, NO_RUN)
    start = in_one_line(page[: page.index("## In short")])
    assert "personal project" in start
    assert "H&M has no part in it" in start
    text = in_one_line(page)
    # The data holds purchases only, and the two sales channels have numbers, not names.
    assert not re.search(r"\b(clicks?|visits?|browsing|app activity|sessions?)\b", text)
    assert not re.search(r"\b(online|offline|in store|in-store|web ?shop|e-commerce)\b", text)
    # No currency, and no id of a customer: the only long codes are the commit of the rules
    # and the commit of the code that writes the page.
    assert not re.search(r"[$€£¥]|\b(USD|EUR|SEK|dollars?|euros?|kronor)\b", page)
    assert re.findall(r"[0-9a-f]{40,}", page) == [
        replay_page.RULES_COMMIT,
        replay_page.PAGE_CODE_COMMIT,
    ]
    assert "customer_id" not in page and "customer_key" not in page
    # Sales are given as shares. The page says why.
    assert "the prices in the data are scaled numbers and no currency" in text
    # The discount answer is yes or no for each customer. No percentage off is named here.
    assert not re.search(r"[0-9]+ ?% (off|discount)", text)


def test_the_page_says_what_was_known_about_the_live_weeks_before(made_up):
    """The page may not claim more than is true: the sales of every week were public."""
    start = in_one_line(replay_page.render(made_up, NO_RUN))
    assert (
        "Until this step the project had looked at two things about these weeks: how much "
        "was sold in each of them, which step 1.2 showed for every week of the data, and "
        "how many customers get a score." in start
    )
    assert "no model had learned from these weeks" in start


def test_every_picture_has_words_for_readers_who_cannot_see_it(made_up):
    page = replay_page.render(made_up, NO_RUN)
    words = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", page)
    assert [Path(target).stem for _, target in words] == [
        chart.__name__ for chart in replay_charts.CHARTS
    ]
    for said, target in words:
        assert len(said) > 40
        assert target.startswith(f"../{replay_charts.FOLDER.as_posix()}/")


def test_the_rules_of_the_page_are_those_of_the_decisions_page():
    assert re.fullmatch(r"[0-9a-f]{40}", replay_page.RULES_COMMIT)
    assert re.fullmatch(r"[0-9a-f]{40}", replay_page.PAGE_CODE_COMMIT)
    assert replay_page.PAGE_CODE_COMMIT != replay_page.RULES_COMMIT
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    rules = decisions[decisions.index("**Step 2.3: the replay of the live weeks.**") :]
    assert f"in at least {WEEKS_TO_WIN} of the 12 weeks" in rules
    assert "The model holds up if two things are true." in rules
    assert "the page says that the model did not hold up in the replay" in rules
    assert "**The read-out shows both shares, all buyers first.**" in rules
    # The page uses the words of the rules for its verdict.
    assert replay_page.HOLDS_UP == "The model holds up in the replay"
    assert replay_page.DID_NOT_HOLD_UP == "The model did not hold up in the replay"
    assert "(decisions.md)" in replay_page.rules_first()
    assert f"at least {WEEKS_TO_WIN} of the {LIVE_WEEKS} weeks" in in_one_line(
        replay_page.can_change()
    )


def test_tables_from_two_runs_are_refused(monkeypatch):
    def from_two_runs(table_set, folder=None):
        return {}, "1" if table_set is REPLAY else "2"

    monkeypatch.setattr(replay_page, "saved_answers", from_two_runs)
    with pytest.raises(AnswersError, match="do not come from the same run"):
        replay_page.saved_tables()


# ----------------------------------------------------------------------------------------
# The verdict: every outcome has its sentence
# ----------------------------------------------------------------------------------------

# What each order finds in the twelve live weeks, and what the page then has to say: the
# model, "Bought most often", "Bought most recently", the verdict, words of the page, and
# the rule that is the one to beat.
VERDICTS = {
    "more buyers in every week": (
        [4] * 12,
        [3] * 12,
        [2] * 12,
        True,
        "**The model holds up in the replay.** Both conditions that were set in advance hold.",
        MOST_OFTEN,
    ),
    "more buyers in exactly ten weeks": (
        [4] * 10 + [3, 3],
        [3] * 12,
        [2] * 12,
        True,
        "The model found more than the rule in 10 of the 12 weeks, and at least 10 were asked",
        MOST_OFTEN,
    ),
    "more buyers, but in nine weeks only": (
        [9] * 9 + [3, 3, 3],
        [3] * 12,
        [2] * 12,
        False,
        "It found more buyers over all weeks together, but not in enough single weeks.",
        MOST_OFTEN,
    ),
    "ten weeks, but fewer buyers together": (
        [4] * 10 + [0, 0],
        [3] * 10 + [12, 12],
        [2] * 12,
        False,
        "It found more buyers in enough single weeks, but not over all weeks together.",
        MOST_OFTEN,
    ),
    "fewer buyers in every week": (
        [2] * 12,
        [3] * 12,
        [2] * 12,
        False,
        "**The model did not hold up in the replay.** Neither of the two conditions that "
        "were set in advance holds.",
        MOST_OFTEN,
    ),
    "exactly as many buyers": (
        [3] * 12,
        [3] * 12,
        [2] * 12,
        False,
        ": exactly as many buyers. Counted among the buyers with a score",
        MOST_OFTEN,
    ),
    "the other rule is the better one": (
        [6] * 12,
        [3] * 12,
        [5] * 12,
        True,
        'and the rule "Bought most recently" found',
        MOST_RECENT,
    ),
    "the two rules are level": (
        [6] * 12,
        [5] * 12,
        [5] * 12,
        True,
        'and the rule "Bought most often" found',
        MOST_OFTEN,
    ),
}


@pytest.mark.parametrize("outcome", VERDICTS)
def test_the_verdict_follows_the_two_conditions_that_were_set_in_advance(changed, outcome):
    model, most_often, most_recent, holds_up, words, rule = VERDICTS[outcome]
    give(changed, MODEL, model)
    give(changed, MOST_OFTEN, most_often)
    give(changed, MOST_RECENT, most_recent)
    assert replay_charts.rule_to_beat(changed) == rule
    assert replay_page.holds_up(changed) is holds_up

    # Worked out here a second time, straight from the numbers that were given.
    of_rule = {MOST_OFTEN: most_often, MOST_RECENT: most_recent}[rule]
    weeks_won = sum(mine > theirs for mine, theirs in zip(model, of_rule, strict=True))
    assert len(replay_page.weeks_won(changed)) == weeks_won
    assert holds_up == (sum(model) > sum(of_rule) and weeks_won >= WEEKS_TO_WIN)

    page = page_of(changed)
    said = in_one_line(replay_page.verdict_in_words(changed))
    assert words in said
    # The verdict stands twice on the page, in the same words: in short and in its part.
    assert page.count(said) == 2
    assert ("**The model holds up in the replay.**" in page) is holds_up
    assert ("**The model did not hold up in the replay" in page) is not holds_up
    assert f"in {weeks_won} of the 12 weeks, and at least {WEEKS_TO_WIN} were asked for" in said
    assert "The rule to beat is the better of the two simple rules over the live weeks" in page
    assert f'That is "{model_charts.NAME_OF_RULE[rule]}" with' in page


def test_the_read_out_gives_both_shares_and_all_buyers_first(changed):
    """The owner's choice of 26 Dec 2026: the share of all buyers, and next to it the share
    of the buyers with a score."""
    give(changed, MODEL, [6] * 12)
    give(changed, MOST_OFTEN, [4] * 12)
    give(changed, MOST_RECENT, [2] * 12)
    weeks = replay_charts.live_weeks(changed)
    everybody = sum(week["buying_customers"] for week in weeks)
    with_a_score = sum(week["scored_customers_who_bought"] for week in weeks)
    assert everybody > with_a_score
    of_all = findings.share(72 / everybody)
    of_scored = findings.share(72 / with_a_score)
    assert of_all != of_scored
    said = in_one_line(replay_page.verdict_in_words(changed))
    assert f"the model found {of_all} of all buyers in its top tenth of the customers" in said
    assert f"that is {of_scored} for the model" in said
    assert said.index("of all buyers") < said.index("the buyers with a score")
    assert f"{findings.whole(24)} more of {findings.whole(everybody)} buyers" in said
    # In the table by week the share of all buyers stands first as well, in bold.
    page = replay_page.render(changed, NO_RUN)
    header = next(line for line in page.splitlines() if line.startswith("| Week from | All"))
    assert header.index("The model: of all buyers") < header.index(
        "The model: of the buyers with a score"
    )
    last = next(line for line in page.splitlines() if line.startswith("| **All 12 weeks**"))
    cells = [cell.strip() for cell in last.strip("|").split("|")]
    assert cells[1:5] == [
        findings.whole(everybody),
        findings.whole(with_a_score),
        f"**{of_all}**",
        of_scored,
    ]
    # What chance would find is given for both shares.
    chance = findings.share(0.1 * with_a_score / everybody)
    assert (
        f"would hold 10% of the buyers with a score, which is {chance} of all buyers of "
        f"these weeks" in in_one_line(page)
    )


def test_the_verdict_counts_buyers_so_it_is_the_same_for_both_shares(changed):
    """More buyers without a score lower the share of all buyers, for the model and for the
    rule alike. The verdict, the rule to beat and the weeks that were won stay as they are."""
    give(changed, MODEL, [4] * 10 + [3, 3])
    give(changed, MOST_OFTEN, [3] * 12)
    give(changed, MOST_RECENT, [2] * 12)
    before = (
        replay_page.holds_up(changed),
        replay_charts.rule_to_beat(changed),
        len(replay_page.weeks_won(changed)),
    )
    weeks = replay_charts.live_weeks(changed)
    share_before = replay_charts.share_of_all_found(weeks, MODEL)
    sales = replay_charts.sales_of_the_live_weeks(changed)
    for week, sold in zip(weeks, sales, strict=True):
        week["buying_customers"] += 50
        week["buying_customers_not_scored"] += 50
        sold["buying_customers"] += 50
        for order in ORDERS:
            week[f"share_of_all_buyers_found_{order}"] = (
                week[f"top_tenth_customers_who_bought_{order}"] / week["buying_customers"]
            )
    assert replay_charts.share_of_all_found(weeks, MODEL) < share_before
    after = (
        replay_page.holds_up(changed),
        replay_charts.rule_to_beat(changed),
        len(replay_page.weeks_won(changed)),
    )
    assert after == before == (True, MOST_OFTEN, 10)
    assert "**The model holds up in the replay.**" in page_of(changed)


def test_the_verdict_does_not_depend_on_the_judging_weeks(changed):
    """Only the live weeks decide here. What step 2.2 found before them does not."""
    before = replay_page.holds_up(changed)
    said = replay_page.verdict_in_words(changed)
    for order in ORDERS:
        give_in_judging(changed, order, [0] * 12)
    assert replay_page.holds_up(changed) is before
    assert replay_page.verdict_in_words(changed) == said


def test_the_page_says_so_when_the_rule_to_beat_is_another_one_than_in_step_2_2(changed):
    give_in_judging(changed, MODEL, [6] * 12)
    give_in_judging(changed, MOST_OFTEN, [5] * 12)
    give_in_judging(changed, MOST_RECENT, [4] * 12)
    give(changed, MODEL, [6] * 12)
    give(changed, MOST_OFTEN, [5] * 12)
    give(changed, MOST_RECENT, [4] * 12)
    same = page_of(changed)
    assert "It was the rule to beat in the judging weeks of step 2.2 as well." in same
    assert "The rule found" in same and "which is another rule" not in same

    give(changed, MOST_OFTEN, [3] * 12)
    other = page_of(changed)
    assert replay_charts.rule_to_beat(changed) == MOST_RECENT
    assert model_charts.rule_to_beat(changed) == MOST_OFTEN
    assert 'In the judging weeks of step 2.2 the rule to beat was "Bought most often".' in other
    assert "The rule to beat, which is another rule in the live weeks, found" in other
    assert 'the rule "Bought most often"' in replay_page.then_and_now(
        changed
    ) and 'the rule "Bought most recently"' in replay_page.then_and_now(changed)
    # The key of the chart with both parts names both rules then.
    assert replay_charts.name_of_the_rule([MOST_OFTEN, MOST_OFTEN]) == (
        'The simple rule "Bought most often"'
    )
    assert replay_charts.name_of_the_rule([MOST_OFTEN, MOST_RECENT]) == (
        'The simple rule to beat: "Bought most often" in the judging weeks, '
        '"Bought most recently" in the live weeks'
    )


# What the model and the rule find in the judging weeks and in the live weeks, each as one
# number for every week, and the words that the page then has to say.
THEN_AND_NOW = {
    "the model found more and its lead grew": (
        (5, 4),
        (8, 5),
        "The model found a larger share of the buyers with a score in the live weeks than in",
        "The rule found a larger share than before",
        "The difference between the two grew from",
    ),
    "the model found less and its lead shrank": (
        (8, 4),
        (5, 4),
        "The model found a smaller share of the buyers with a score in the live weeks than",
        None,
        "The difference between the two shrank from",
    ),
    "the rule found less": (
        (8, 6),
        (8, 3),
        None,
        "The rule found a smaller share than before",
        "The difference between the two grew from",
    ),
}


@pytest.mark.parametrize("outcome", THEN_AND_NOW)
def test_the_page_sets_the_live_weeks_against_the_judging_weeks(changed, outcome):
    (model_then, rule_then), (model_now, rule_now), the_model, the_rule, the_lead = THEN_AND_NOW[
        outcome
    ]
    give_in_judging(changed, MODEL, [model_then] * 12)
    give_in_judging(changed, MOST_OFTEN, [rule_then] * 12)
    give_in_judging(changed, MOST_RECENT, [1] * 12)
    give(changed, MODEL, [model_now] * 12)
    give(changed, MOST_OFTEN, [rule_now] * 12)
    give(changed, MOST_RECENT, [1] * 12)
    page = page_of(changed)
    for words in (the_model, the_rule, the_lead):
        if words:
            assert words in page
    judging = model_charts.judging_weeks(changed)
    live = replay_charts.live_weeks(changed)
    then = model_charts.share_found(judging, MODEL) - model_charts.share_found(judging, MOST_OFTEN)
    now = model_charts.share_found(live, MODEL) - model_charts.share_found(live, MOST_OFTEN)
    assert f"from {model_page.points(then)} to {model_page.points(now)} points" in page
    # The same two differences stand in the short form at the top of the page.
    assert f"a difference of {model_page.points(then)} points. In the 12 live weeks" in page
    assert f"a difference of {model_page.points(now)} points." in page


def test_the_page_says_so_when_both_parts_came_out_the_same(changed):
    """The same share is called the same, by the digits that the page shows."""
    judging = model_charts.judging_weeks(changed)
    live = replay_charts.live_weeks(changed)
    # Every week of both parts gets the same number of buyers with a score.
    for week in judging:
        week["scored_customers_who_bought"] = 20
    sales = replay_charts.sales_of_the_live_weeks(changed)
    for week, sold in zip(live, sales, strict=True):
        week["scored_customers_who_bought"] = 20
        week["buying_customers"] = 22
        week["buying_customers_not_scored"] = 2
        sold["buying_customers"] = 22
    of_step_2_1 = {week["week_start"]: week for week in target_charts.weeks_to_learn_from(changed)}
    for week in judging:
        of_step_2_1[week["week_start"]]["scored_customers_who_bought"] = 20
    model = changed["replay_model"][0]
    model["training_customer_weeks_that_bought"] = sum(
        week["scored_customers_who_bought"] for week in replay_page.weeks_before(changed)
    )
    for order, number in ((MODEL, 8), (MOST_OFTEN, 6), (MOST_RECENT, 1)):
        give_in_judging(changed, order, [number] * 12)
        give(changed, order, [number] * 12)
    page = page_of(changed)
    assert (
        "The model found the same share of the buyers with a score in the live weeks as in "
        "the judging weeks: 40.0% against 40.0%." in page
    )
    assert "The rule found the same share as before: 30.0% against 30.0%." in page
    assert "The difference between the two is +10.0 points in both parts." in page


# ----------------------------------------------------------------------------------------
# The read-outs in business terms
# ----------------------------------------------------------------------------------------


def test_the_page_says_what_the_top_tenth_is_worth(changed):
    give(changed, MODEL, [6] * 12)
    give(changed, MOST_OFTEN, [4] * 12)
    give(changed, MOST_RECENT, [2] * 12)
    weeks = replay_charts.live_weeks(changed)
    scored = sum(week["scored_customers"] for week in weeks)
    bought = sum(week["scored_customers_who_bought"] for week in weeks)
    in_top = sum(week["customers_in_top_tenth"] for week in weeks)
    page = page_of(changed)
    assert (
        f"Of all scored customers of the live weeks, {findings.share(bought / scored)} "
        f"bought in their week. Of the customers in the model's top tenth, "
        f"{findings.share(72 / in_top)} did, and of those in the rule's top tenth, "
        f"{findings.share(48 / in_top)}." in page
    )
    times = findings.decimal((72 / in_top) / (bought / scored), 1)
    assert f"was {times} times as likely to buy as a scored customer picked by chance" in page
    # The pieces and the spend of the top tenth, worked out here from the table by week.
    pieces = sum(week["top_tenth_pieces_model"] for week in weeks) / sum(
        week["pieces"] for week in weeks
    )
    spend = sum(week["top_tenth_spend_model"] for week in weeks) / sum(
        week["spend"] for week in weeks
    )
    assert (
        f"bought {findings.share(pieces)} of all pieces sold in the live weeks, and "
        f"{findings.share(spend)} of everything spent in them was theirs" in page
    )
    assert "Neither is part of the verdict." in page


# The pieces and the spend of the model's top tenth, as a multiple of the rule's, and the
# sentence that the page then has to say.
PIECES_AND_SPEND = {
    "more of both": (
        2.0,
        2.0,
        "By pieces and by spend alike, the model's top tenth stands for more than the rule's.",
    ),
    "less of both": (
        0.5,
        0.5,
        "By pieces and by spend alike, the model's top tenth stands for less than the rule's.",
    ),
    "as much of both": (
        1.0,
        1.0,
        "By pieces and by spend alike, the model's top tenth stands for as much as the rule's.",
    ),
    "more pieces, less spend": (
        2.0,
        0.5,
        "By pieces the model's top tenth stands for more "
        "than the rule's, and by spend for less than the rule's.",
    ),
}


@pytest.mark.parametrize("outcome", PIECES_AND_SPEND)
def test_the_page_sets_the_sales_of_the_two_top_tenths_against_each_other(changed, outcome):
    pieces, spend, words = PIECES_AND_SPEND[outcome]
    for week in replay_charts.live_weeks(changed):
        # A tenth of the week for the rule, so that the model's multiple still fits in.
        week["top_tenth_pieces_most_often"] = week["pieces"] // 10
        week["top_tenth_spend_most_often"] = week["spend"] / 10
        week["top_tenth_pieces_model"] = int(week["top_tenth_pieces_most_often"] * pieces)
        week["top_tenth_spend_model"] = week["top_tenth_spend_most_often"] * spend
    give(changed, MODEL, [6] * 12)
    give(changed, MOST_OFTEN, [5] * 12)
    give(changed, MOST_RECENT, [1] * 12)
    assert words in page_of(changed)


FORECASTS = {
    "too high in every week": (
        +5,
        "**The model expected more buyers than there were.**",
        "Of the 12 weeks, it was too high in 12.",
        "too high",
    ),
    "too low in every week": (
        -5,
        "**The model expected fewer buyers than there were.**",
        "Of the 12 weeks, it was too low in 12.",
        "too low",
    ),
    "exactly right in every week": (
        0,
        "**The model expected exactly as many buyers as there were.**",
        "Of the 12 weeks, it was exactly right in 12.",
        "exactly right",
    ),
}


@pytest.mark.parametrize("outcome", FORECASTS)
def test_the_forecast_can_be_too_high_too_low_or_right(changed, outcome):
    more, opening, by_week, how_far = FORECASTS[outcome]
    weeks = replay_charts.live_weeks(changed)
    bought = [week["scored_customers_who_bought"] for week in weeks]
    expect(changed, [number + more for number in bought])
    page = page_of(changed)
    assert opening in page and by_week in page
    expected = sum(bought) + 12 * more
    if more:
        off = findings.share(abs(expected / sum(bought) - 1))
        assert f"and {findings.whole(sum(bought))} bought: the forecast was {off} {how_far}" in page
    else:
        assert f"bought: the forecast was {how_far}" in page
    # The table by week gives the same in its last row.
    text = replay_page.render(changed, NO_RUN)
    table = text[text.index("| Week from | Scored customers | Expected to buy") :]
    last = next(line for line in table.splitlines() if line.startswith("| **All 12 weeks**"))
    cells = [cell.strip() for cell in last.strip("|").split("|")]
    assert cells[2:5] == [
        f"**{findings.whole(expected)}**",
        f"**{findings.whole(sum(bought))}**",
        findings.change(expected / sum(bought) - 1),
    ]


def test_a_forecast_that_is_too_high_in_some_weeks_and_too_low_in_others(changed):
    weeks = replay_charts.live_weeks(changed)
    bought = [week["scored_customers_who_bought"] for week in weeks]
    more = [3] * 7 + [-2] * 4 + [0]
    expect(changed, [number + extra for number, extra in zip(bought, more, strict=True)])
    page = page_of(changed)
    assert "Of the 12 weeks, it was too high in 7, too low in 4 and exactly right in 1." in page
    # The week that was furthest off, as a share of its buyers, is named.
    furthest = max(
        weeks,
        key=lambda week: abs(
            week["scored_customers_expected_to_buy"] / week["scored_customers_who_bought"] - 1
        ),
    )
    assert f"It was furthest off in the week from {charts.day_text(furthest['week_start'])}" in page


def test_the_page_counts_the_buyers_without_a_score(changed):
    weeks = replay_charts.live_weeks(changed)
    everybody = sum(week["buying_customers"] for week in weeks)
    not_scored = sum(week["buying_customers_not_scored"] for week in weeks)
    by_week = [week["buying_customers_not_scored"] / week["buying_customers"] for week in weeks]
    page = page_of(changed)
    share = findings.share(not_scored / everybody)
    assert f"**{share} of the buyers of the live weeks had no score.**" in page
    assert (
        f"{findings.whole(not_scored)} of the {findings.whole(everybody)} buyers of the live "
        f"weeks had no score: {share}." in page
    )
    assert (
        f"By week the share lay between {findings.share(min(by_week))} and "
        f"{findings.share(max(by_week))}." in page
    )
    before = findings.share(target_charts.share_without_a_score(changed))
    assert f"Over the weeks to learn from it was {before}" in page


# ----------------------------------------------------------------------------------------
# The model of the replay
# ----------------------------------------------------------------------------------------


def test_the_page_names_the_model_that_the_comparison_named(changed):
    best = model_page.the_best(changed)["candidate"]
    page = page_of(changed)
    assert f'**The model** is the best model of [step 2.2](model_comparison.md), "{best}"' in page
    assert "It learned from every one of them." in page
    other = next(
        row["candidate"]
        for row in model_charts.candidates(changed)
        if row["kind"] == model_charts.A_MODEL and row["candidate"] != best
    )
    name_the_best(changed, other)
    assert f'the best model of [step 2.2](model_comparison.md), "{other}"' in page_of(changed)


def test_the_page_says_so_when_the_model_is_a_blend(changed):
    blend = next(
        row for row in model_charts.candidates(changed) if row["kind"] == model_charts.A_BLEND
    )
    name_the_best(changed, blend["candidate"])
    members = model_page.members(blend)
    assert len(members) >= 2
    page = page_of(changed)
    assert f'the blend "{blend["candidate"]}", the average of {model_page.quoted(members)}' in page
    assert "Each model of the blend learned from every one of them." in page


def test_the_page_says_so_when_the_model_learned_from_a_part_of_the_rows(changed, monkeypatch):
    """A method of scikit-learn learns from two million rows drawn by chance. The made-up
    world is far smaller, so the test makes that number small."""
    best = model_page.the_best(changed)
    monkeypatch.setattr(replay_page, "ROWS_FOR_SLOWER_METHODS", 1000)
    best["customer_weeks_learned_from"] = 1000
    changed["replay_model"][0]["customer_weeks_learned_from"] = 1000
    assert [row["candidate"] for row in model_page.learned_from_fewer(changed)] == [
        best["candidate"]
    ]
    page = page_of(changed)
    assert "It learned from 1,000 of these customer-weeks, drawn by chance." in page
    assert "It learned from every one of them." not in page


def test_weeks_without_sales_through_channel_1_are_shown_apart(changed):
    give(changed, MODEL, [6] * 12)
    give(changed, MOST_OFTEN, [4] * 12)
    give(changed, MOST_RECENT, [2] * 12)
    plain = replay_page.render(changed, NO_RUN)
    assert (
        " * |" not in plain and "Nothing was sold through sales channel 1 in this week" not in plain
    )

    days = without_channel_1(changed, 2)
    page = replay_page.render(changed, NO_RUN)
    marked = [line for line in page.splitlines() if " * |" in line]
    assert [line.split("|")[1].strip() for line in marked] == [
        f"{charts.day_text(day)} *" for day in days
    ]
    text = in_one_line(page)
    assert (
        "Two of the 12 live weeks are weeks in which nothing was sold through sales channel 1."
        in text
    )
    assert (
        "\\* Nothing was sold through sales channel 1 in this week. Without these two weeks" in text
    )
    assert "A grey band marks the weeks in which nothing was sold through sales channel 1." in text
    judging = model_charts.judging_weeks(changed)
    then = in_a_word(len(model_page.without_channel_1(changed, judging)))
    assert (
        f"Nothing was sold through sales channel 1 in {then} of the judging weeks and in "
        f"two of the live weeks." in text
    )
    # The weeks decide nothing: the verdict is the same with and without the mark.
    assert replay_page.holds_up(changed) is True


# ----------------------------------------------------------------------------------------
# A sentence that is no longer true stops the page
# ----------------------------------------------------------------------------------------


def one_week_less(tables: dict) -> None:
    tables["replay_weekly"] = replay_charts.live_weeks(tables)[:-1]


def other_scored_customers(tables: dict) -> None:
    replay_charts.live_weeks(tables)[3]["scored_customers"] += 1
    tables["replay_model"][0]["scored_customer_weeks"] += 1


def another_model(tables: dict) -> None:
    tables["replay_model"][0]["model"] = "A model that the comparison does not know"


def learned_from_a_live_week(tables: dict) -> None:
    model = tables["replay_model"][0]
    model["last_training_week"] += timedelta(days=7)
    model["training_weeks"] += 1


def other_training_rows(tables: dict) -> None:
    tables["replay_model"][0]["training_customer_weeks"] += 1


def other_rows_learned_from(tables: dict) -> None:
    tables["replay_model"][0]["customer_weeks_learned_from"] -= 1


def other_buyers_than_step_1_2(tables: dict) -> None:
    week = replay_charts.live_weeks(tables)[5]
    week["buying_customers"] += 1
    week["buying_customers_not_scored"] += 1


def other_pieces_than_step_1_2(tables: dict) -> None:
    replay_charts.live_weeks(tables)[5]["pieces"] += 1


def another_spend_than_step_1_2(tables: dict) -> None:
    # Further off than the rounding of the prices can explain: two billionths for each piece.
    week = replay_charts.live_weeks(tables)[5]
    week["spend"] -= 2 * week["pieces"] * replay_page.ROUNDING_OF_A_PRICE


def a_share_that_is_not_its_count(tables: dict) -> None:
    replay_charts.live_weeks(tables)[2]["share_of_all_buyers_found_model"] += 0.01


def more_buyers_with_a_score_than_buyers(tables: dict) -> None:
    week = replay_charts.live_weeks(tables)[0]
    week["scored_customers_who_bought"] = week["buying_customers"] + 1


def a_top_tenth_that_bought_more_than_was_sold(tables: dict) -> None:
    week = replay_charts.live_weeks(tables)[7]
    week["top_tenth_pieces_most_recent"] = week["pieces"] + 1


def step_2_1_says_what_happened(tables: dict) -> None:
    target_charts.live_weeks(tables)[0]["scored_customers_who_bought"] = 12


def a_week_from_thursday(tables: dict) -> None:
    for week in replay_charts.live_weeks(tables):
        week["week_start"] += timedelta(days=1)
        week["last_day"] += timedelta(days=1)


def two_models(tables: dict) -> None:
    tables["replay_model"].append(dict(tables["replay_model"][0]))


CHANGES = {
    "a live week is missing": (one_week_less, "The weeks of the replay are the live weeks"),
    "other scored customers than step 2.1 counted": (
        other_scored_customers,
        "The live weeks count the scored customers that step 2.1 counted.",
    ),
    "the model is not the best one of the comparison": (
        another_model,
        "The model of the replay is the best model of the comparison.",
    ),
    "the model learned from a live week": (
        learned_from_a_live_week,
        "The model learned from every week before the live weeks, and from no other.",
    ),
    "other rows to learn from than step 2.1 counted": (
        other_training_rows,
        "The weeks that the model learned from count the customers that step 2.1 counted.",
    ),
    "the model learned from other rows than before": (
        other_rows_learned_from,
        "The model learned once more as it had learned before",
    ),
    "other buyers than step 1.2 counted": (
        other_buyers_than_step_1_2,
        "The live weeks count the buyers, the pieces and the spend that step 1.2 counted.",
    ),
    "other pieces than step 1.2 counted": (
        other_pieces_than_step_1_2,
        "The live weeks count the buyers, the pieces and the spend that step 1.2 counted.",
    ),
    "another spend than step 1.2 counted": (
        another_spend_than_step_1_2,
        "The live weeks count the buyers, the pieces and the spend that step 1.2 counted.",
    ),
    "a share that is not its count": (
        a_share_that_is_not_its_count,
        "Each share of a week is its buyers in the top tenth divided by its buyers.",
    ),
    "more buyers with a score than buyers": (
        more_buyers_with_a_score_than_buyers,
        "Customers with a score bought in every live week.",
    ),
    "a top tenth that bought more than was sold": (
        a_top_tenth_that_bought_more_than_was_sold,
        "A top tenth bought no more than was sold in its week.",
    ),
    "the table of step 2.1 says what happened in a live week": (
        step_2_1_says_what_happened,
        "The table of step 2.1 still says nothing about what happened in a live week.",
    ),
    "a week does not start on a Wednesday": (
        a_week_from_thursday,
        "A week runs from Wednesday to Tuesday.",
    ),
    "two models": (two_models, "The replay has one model."),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_sentence_that_is_no_longer_true_stops_the_page(changed, change):
    break_it, sentence = CHANGES[change]
    replay_page.render(changed, NO_RUN)
    break_it(changed)
    with pytest.raises(FindingsError, match=re.escape(sentence)):
        replay_page.render(changed, NO_RUN)


def test_a_spend_that_differs_by_the_rounding_of_the_prices_is_the_same_spend(changed):
    """The replay adds the spend up from prices rounded to a billionth of a price unit, and
    step 1.2 from the prices as they are. On the real data the two differ in their last
    digits, and the made-up prices are too round to show that. So this test makes them
    differ: by half a billionth for each piece, which is as far as rounding can take them."""
    before = page_of(changed)
    for week in replay_charts.live_weeks(changed):
        week["spend"] -= 0.5 * week["pieces"] * replay_page.ROUNDING_OF_A_PRICE
    assert page_of(changed) == before
    # The limit is the one of the check in dbt, which looks at the real tables at every build.
    check = (ROOT / "dbt" / "tests" / "replay_tables_add_up.sql").read_text(encoding="utf-8")
    assert "abs(weekly.spend - weekly.all_spend) > weekly.pieces * 0.000000001" in check
    assert replay_page.ROUNDING_OF_A_PRICE == 0.000000001


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def test_every_chart_can_be_drawn(made_up, tmp_path):
    drawn = replay_charts.draw_all(made_up, tmp_path)
    assert [path.stem for path in drawn] == [chart.__name__ for chart in replay_charts.CHARTS]
    for path in drawn:
        width, height = width_and_height(path)
        assert width == round(charts.WIDTH * charts.DPI)
        assert 400 < height < 1600
    # Drawn twice from the same tables, a picture is the same file.
    again = replay_charts.draw_all(made_up, tmp_path / "again")
    for picture, same_picture in zip(drawn, again, strict=True):
        assert picture.read_bytes() == same_picture.read_bytes()


@pytest.mark.parametrize(
    "outcome",
    ["more buyers in every week", "fewer buyers in every week", "the other rule is the better one"],
)
def test_the_charts_can_be_drawn_for_either_outcome(changed, tmp_path, outcome):
    model, most_often, most_recent, *_ = VERDICTS[outcome]
    give(changed, MODEL, model)
    give(changed, MOST_OFTEN, most_often)
    give(changed, MOST_RECENT, most_recent)
    without_channel_1(changed, 1)
    assert len(replay_charts.draw_all(changed, tmp_path)) == len(replay_charts.CHARTS)


def test_a_scale_from_zero_has_round_steps():
    assert replay_charts.steps_up_to(75_000) == [0, 20_000, 40_000, 60_000, 80_000]
    assert replay_charts.steps_up_to(60_000) == [0, 10_000, 20_000, 30_000, 40_000, 50_000, 60_000]
    assert replay_charts.steps_up_to(61_000) == [0, 20_000, 40_000, 60_000, 80_000]
    assert replay_charts.steps_up_to(32) == [0, 10, 20, 30, 40]
    assert replay_charts.steps_up_to(1) == [0, 1]
    for highest in (3, 17, 99, 1_234, 98_765, 1_000_000):
        steps = replay_charts.steps_up_to(highest)
        assert steps[0] == 0 and steps[-2] < highest <= steps[-1]
        assert 2 <= len(steps) <= 7


def test_the_charts_of_the_pages_do_not_share_a_folder_or_a_name():
    folders = [
        charts.FOLDER,
        markdown_charts.FOLDER,
        target_charts.FOLDER,
        model_charts.FOLDER,
        replay_charts.FOLDER,
    ]
    assert len(set(folders)) == 5
    assert replay_charts.FOLDER.parent == REPLAY.folder
    names = {chart.__name__ for chart in replay_charts.CHARTS}
    assert len(names) == len(replay_charts.CHARTS)
    for other in (charts, markdown_charts, target_charts, model_charts):
        assert not names & {chart.__name__ for chart in other.CHARTS}


def test_the_page_of_step_2_2_does_not_read_the_tables_of_the_replay(made_up):
    """That page describes how the model was built, without the live weeks. It is written
    from the same tables with and without the replay."""
    of_the_replay = {table.name for table in REPLAY.tables}
    without = {name: rows for name, rows in made_up.items() if name not in of_the_replay}
    assert len(without) == len(made_up) - len(REPLAY.tables)
    assert model_page.render(without, NO_RUN) == model_page.render(made_up, NO_RUN)


# ----------------------------------------------------------------------------------------
# The page in the repository, and the saved tables it is written from
# ----------------------------------------------------------------------------------------

PAGE = ROOT / replay_page.PAGE
SAVED = ROOT / REPLAY.folder
CHARTS = ROOT / replay_charts.FOLDER


@pytest.fixture(scope="module")
def saved() -> tuple[dict, str]:
    """All four sets of saved tables together, as the page reads them, and their run."""
    replay, run = saved_answers(REPLAY, SAVED)
    comparison, comparison_run = saved_answers(MODEL_COMPARISON, ROOT / MODEL_COMPARISON.folder)
    target, target_run = saved_answers(TARGET_AND_FEATURES, ROOT / TARGET_AND_FEATURES.folder)
    business, business_run = saved_answers(BUSINESS_QUESTIONS, ROOT / BUSINESS_QUESTIONS.folder)
    assert run == comparison_run == target_run == business_run, (
        "the saved tables come from different runs"
    )
    return {**business, **target, **comparison, **replay}, run


@pytest.fixture(scope="module")
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_the_saved_tables_are_complete_and_unchanged(saved):
    tables, run = saved
    assert run.isdigit()
    names = [table.name for table in REPLAY.tables]
    assert names == ["replay_weekly", "replay_model"]
    assert set(tables) >= set(names)
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{name}.csv" for name in names)])


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(REPLAY, folder)[1].isdigit()

    file = folder / "replay_weekly.csv"
    text = file.read_text(encoding="utf-8")
    first_week = "\n2020-07-01,2020-07-07,"
    assert text.count(first_week) == 1
    file.write_text(text.replace(first_week, first_week + "1"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"replay_weekly\.csv was changed"):
        saved_answers(REPLAY, folder)


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, page):
    """If this fails, run: uv run python -m retail.reports.replay_page"""
    tables, run = saved
    assert replay_page.render(tables, run) == page


def test_the_verdict_on_the_page_is_the_verdict_of_the_saved_tables(saved, page):
    """Worked out here a second time, straight from the table by week."""
    tables, _ = saved
    weeks = sorted(tables["replay_weekly"], key=lambda week: week["week_start"])
    assert len(weeks) == 12
    found = {
        order: [week[f"top_tenth_customers_who_bought_{order}"] for week in weeks]
        for order in ORDERS
    }
    rule = MOST_OFTEN if sum(found[MOST_OFTEN]) >= sum(found[MOST_RECENT]) else MOST_RECENT
    weeks_won = sum(mine > theirs for mine, theirs in zip(found[MODEL], found[rule], strict=True))
    holds_up = sum(found[MODEL]) > sum(found[rule]) and weeks_won >= WEEKS_TO_WIN
    assert replay_charts.rule_to_beat(tables) == rule
    assert replay_page.holds_up(tables) is holds_up
    text = in_one_line(page)
    assert ("**The model holds up in the replay.**" in text) is holds_up
    assert ("**The model did not hold up in the replay" in text) is not holds_up
    assert f"in {weeks_won} of the 12 weeks, and at least {WEEKS_TO_WIN} were asked for" in text
    # Both shares, and the share of all buyers first.
    everybody = sum(week["buying_customers"] for week in weeks)
    with_a_score = sum(week["scored_customers_who_bought"] for week in weeks)
    for order in (MODEL, rule):
        assert findings.share(sum(found[order]) / everybody) in text
        assert findings.share(sum(found[order]) / with_a_score) in text
    assert (
        f"the model found {findings.share(sum(found[MODEL]) / everybody)} of all buyers in "
        f"its top tenth of the customers" in text
    )


def test_the_saved_tables_agree_with_each_other(saved):
    """The checks in dbt make sure of this in BigQuery. Here it is seen on the saved copies."""
    tables, _ = saved
    weeks = replay_charts.live_weeks(tables)
    sales = {week["week_start"]: week for week in tables["kpi_weekly"]}
    of_step_2_1 = {week["week_start"]: week for week in tables["target_weekly"]}
    for week in weeks:
        sold, counted = sales[week["week_start"]], of_step_2_1[week["week_start"]]
        assert counted["is_live_week"]
        assert week["scored_customers"] == counted["scored_customers"]
        assert week["buying_customers"] == sold["buying_customers"]
        assert week["pieces"] == sold["pieces"]
        # The spend of the replay is added up from prices rounded to a billionth of a price
        # unit, so each piece may be a billionth away from the spend of step 1.2 and no more.
        assert abs(week["spend"] - sold["spend"]) <= (
            week["pieces"] * replay_page.ROUNDING_OF_A_PRICE
        )
        assert week["buying_customers_not_scored"] == (
            week["buying_customers"] - week["scored_customers_who_bought"]
        )
        assert 0 < week["scored_customers_who_bought"] <= week["scored_customers"]
        # The top tenth is a tenth of the line, to within one customer in each of ten parts.
        assert abs(week["customers_in_top_tenth"] - week["scored_customers"] / 10) <= 10
        assert 0 < week["top_tenth_customers_expected_to_buy"] <= week["customers_in_top_tenth"]
        assert (
            week["top_tenth_customers_expected_to_buy"] <= week["scored_customers_expected_to_buy"]
        )
        assert week["scored_customers_expected_to_buy"] <= week["scored_customers"]
        for order in ORDERS:
            in_top = week[f"top_tenth_customers_who_bought_{order}"]
            assert (
                0
                <= in_top
                <= min(week["customers_in_top_tenth"], week["scored_customers_who_bought"])
            )
            assert week[f"share_of_all_buyers_found_{order}"] == pytest.approx(
                in_top / week["buying_customers"], rel=1e-12
            )
            assert week[f"share_of_scored_buyers_found_{order}"] == pytest.approx(
                in_top / week["scored_customers_who_bought"], rel=1e-12
            )
            assert week[f"share_of_pieces_{order}"] == pytest.approx(
                week[f"top_tenth_pieces_{order}"] / week["pieces"], rel=1e-12
            )
            assert week[f"share_of_spend_{order}"] == pytest.approx(
                week[f"top_tenth_spend_{order}"] / week["spend"], rel=1e-9
            )
            assert 0 < week[f"top_tenth_pieces_{order}"] < week["pieces"]
    model = replay_page.model_row(tables)
    before = replay_page.weeks_before(tables)
    assert len(before) == model["training_weeks"] == 40
    assert model["training_customer_weeks"] == sum(week["scored_customers"] for week in before)
    assert model["training_customer_weeks_that_bought"] == sum(
        week["scored_customers_who_bought"] for week in before
    )
    assert model["scored_weeks"] == len(weeks) == 12
    assert model["scored_customer_weeks"] == sum(week["scored_customers"] for week in weeks)
    assert model["model"] == model_page.the_best(tables)["candidate"]
    assert re.fullmatch(r"scores-[0-9a-f]{16}", model["scores_fingerprint"])
    # The same libraries as in the comparison: the model of the replay is the same recipe.
    of_the_comparison = model_page.model_row(tables)
    for column in model:
        if column.startswith("version_of_"):
            assert model[column] == of_the_comparison[column]


def test_the_saved_tables_of_the_replay_hold_the_live_weeks_and_no_other(saved):
    tables, _ = saved
    live = [week["week_start"] for week in target_charts.live_weeks(tables)]
    assert len(live) == 12
    assert [week["week_start"] for week in replay_charts.live_weeks(tables)] == live
    model = replay_page.model_row(tables)
    assert (model["first_scored_week"], model["last_scored_week"]) == (live[0], live[-1])
    assert model["last_training_week"] == live[0] - timedelta(days=7)
    # The table of step 2.1 still keeps what happened in a live week empty.
    for week in target_charts.live_weeks(tables):
        assert week["scored_customers_who_bought"] is None
        assert week["buying_customers"] is None


def test_every_chart_of_the_page_is_in_the_repository(saved, tmp_path, page):
    drawn = replay_charts.draw_all(saved[0], tmp_path)
    names = sorted(path.name for path in drawn)
    # The same pictures, no more and no fewer, are in the repository and on the page.
    assert names == sorted(path.name for path in CHARTS.iterdir())
    assert names == sorted(Path(target).name for target in re.findall(r"\(([^)]+\.png)\)", page))
    for path in drawn:
        assert width_and_height(CHARTS / path.name) == width_and_height(path)


def test_every_picture_and_every_link_of_the_page_leads_somewhere(page):
    targets = re.findall(r"\]\(([^)\s]+)\)", page)
    outside = [target for target in targets if target.startswith("https://")]
    files = [target for target in targets if target not in outside]
    assert outside and files
    for target in files:
        path, _, _ = target.partition("#")
        found = (PAGE.parent / path).resolve()
        assert found.exists(), f"The page links to {target}, which does not exist."
        assert ROOT.resolve() in found.parents
    for table in REPLAY.tables:
        assert f"/{table.name}.csv)" in page and f"/{table.name}.sql)" in page


def test_the_page_says_that_the_rules_came_first(page):
    assert f"/commit/{replay_page.RULES_COMMIT})" in page
    assert f"/commit/{replay_page.PAGE_CODE_COMMIT})" in page
    for run in (replay_page.FIRST_TRIAL, replay_page.FIRST_BUILD):
        assert run.isdigit()
        assert f"/actions/runs/{run})" in page
    assert replay_page.FIRST_TRIAL != replay_page.FIRST_BUILD
    for commit, _ in replay_page.COMMITS_BETWEEN:
        assert re.fullmatch(r"[0-9a-f]{40}", commit)
        assert f"/commit/{commit})" in page
    text = in_one_line(page)
    assert "No week, feature, model, setting or rule was changed because of a result." in text
    assert "nobody looked at the tables of that trial" in text
    # The page sends its reader to the list of what was changed after the result was known,
    # so that list has to exist.
    assert 'under "What happened in the replay"' in text
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    assert decisions.count("**What happened in the replay.**") == 1


# ----------------------------------------------------------------------------------------
# The pages that are typed by hand
# ----------------------------------------------------------------------------------------

# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
THE_VERDICT = {True: replay_page.HOLDS_UP, False: replay_page.DID_NOT_HOLD_UP}


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def part_of(text: str, start: str, end: str) -> str:
    """The piece of a page from some words up to other words that follow them."""
    assert text.count(start) == 1, f"the words {start!r} do not stand on the page exactly once"
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def what_the_pages_typed_by_hand_say() -> dict[str, str]:
    """The pieces of five pages that repeat results of this step, by the name of the page."""
    return {
        # The piece ends where the front page turns to the customer groups of step 2B.1,
        # which tests/test_groups_page.py reads.
        "README.md": part_of(text_of("README.md"), "**The model ", "**The groups "),
        "CLAUDE.md": part_of(text_of("CLAUDE.md"), "- Done: step 2.3", "- The rules of step 2.3"),
        # The piece ends where the decisions of the next stage begin. Those are not results
        # of this step.
        "docs/decisions.md": part_of(
            text_of("docs/decisions.md"),
            "**What happened in the replay.**",
            "### During stage 2B",
        ),
        "docs/walkthroughs/stage_2.md": part_of(
            text_of("docs/walkthroughs/stage_2.md"),
            "## The replay: twelve weeks the model had never seen",
            "## What was decided",
        ),
    }


def test_the_pages_typed_by_hand_repeat_the_verdict_of_the_saved_tables(saved):
    """Nobody may type a result that the saved tables do not hold. So these pieces of the
    front page, of the status, of the decisions page and of the walkthrough are compared
    with the tables."""
    tables, _ = saved
    holds_up = replay_page.holds_up(tables)
    weeks = replay_charts.live_weeks(tables)
    rule = replay_charts.rule_to_beat(tables)
    of_model = findings.share(replay_charts.share_of_all_found(weeks, MODEL))
    of_rule = findings.share(replay_charts.share_of_all_found(weeks, rule))
    scored_model = findings.share(model_charts.share_found(weeks, MODEL))
    scored_rule = findings.share(model_charts.share_found(weeks, rule))
    won = f"in {len(replay_page.weeks_won(tables))} of the {len(weeks)} weeks"
    for name, part in what_the_pages_typed_by_hand_say().items():
        assert THE_VERDICT[holds_up] in part, f"{name} does not give the verdict"
        assert THE_VERDICT[not holds_up] not in part, f"{name} gives the wrong verdict"
        assert of_model in part and of_rule in part, f"{name} does not give the two shares"
        # All buyers first, and the buyers with a score next to them.
        assert scored_model in part and scored_rule in part, (
            f"{name} does not give the shares of the buyers with a score"
        )
        assert part.index(of_model) < part.index(scored_model), (
            f"{name} does not put the share of all buyers first"
        )
        assert won in part, f"{name} does not say in how many weeks the model was ahead"
        assert f'"{model_charts.NAME_OF_RULE[rule]}"' in part, f"{name} does not name the rule"
    # The front page has the share of all buyers in its table of findings as well.
    front_page = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    rows = [line for line in front_page if line.startswith("| Replayed on 12 ")]
    assert len(rows) == 1, "the table of findings has no row about the replay, or several"
    assert f"**{of_model}**" in rows[0] and of_rule in rows[0]


def test_every_figure_that_a_page_typed_by_hand_repeats_stands_on_the_page(page):
    """The page of the step is written by code from the saved tables. A figure that only a
    page typed by hand has is a typing mistake, or a result that nobody can trace."""
    on_the_page = set(FIGURE.findall(page))
    for name, part in what_the_pages_typed_by_hand_say().items():
        figures = set(FIGURE.findall(part))
        assert len(figures) >= 3, f"{name} names hardly any figure"
        assert sorted(figures - on_the_page) == [], f"{name} has figures that the page lacks"


def test_the_page_on_the_result_tables_describes_the_saved_tables(saved):
    tables, _ = saved
    result_tables = text_of("docs/result_tables.md")
    part = part_of(
        result_tables, "## The tables of the replay", "## The tables of the customer groups"
    )
    for table in REPLAY.tables:
        assert re.search(rf"\| `{table.name}` \| [^|]+ \| {len(tables[table.name])} \|", part)
    model = replay_page.model_row(tables)
    scores = findings.whole(model["scored_customer_weeks"])
    assert re.search(rf"\| `replay_scores` \| [^|]+ \| {scores} \|", part)
    assert re.search(r"\| `evaluation_weekly` \| [^|]+ \| 36 \|", part)
    assert f"/actions/runs/{replay_page.FIRST_BUILD})" in part
    # The smallest count of customers in the two tables, as the page gives it.
    people = [
        value
        for table in REPLAY.tables
        for row in tables[table.name]
        for column, value in row.items()
        if "customer" in column and isinstance(value, int) and not isinstance(value, bool)
    ]
    smallest = findings.whole(min(people))
    assert f"The smallest count in the two tables is {smallest} customers." in part
    # The run that printed the saved tables is named where the page compares the builds.
    assert f"/actions/runs/{saved[1]})" in result_tables


def test_the_status_names_the_page_and_keeps_the_figures_of_this_step_together():
    status = text_of("CLAUDE.md")
    done = part_of(status, "- Done: step 2.3", "- Found in step 2.3")
    assert "`docs/replay.md` is the page of the step" in done
    assert "`docs/walkthroughs/stage_2.md` is the walkthrough" in done
    # The test of step 2.2 reads the status up to the rules of step 2.2, so the parts of
    # the two steps must stay apart and in order.
    assert status.index("Done: step 2.2") < status.index("Done: step 2.3")
    assert status.index("Found in step 2.3") < status.index("The rules of step 2.3")


def test_the_walkthrough_of_stage_2_gives_the_verdicts_of_both_steps(saved):
    tables, _ = saved
    walkthrough = text_of("docs/walkthroughs/stage_2.md")
    assert THE_VERDICT[replay_page.holds_up(tables)].lower() in walkthrough.lower()
    step_2_2 = (
        "The best model beats the simple rule"
        if model_page.verdict(tables)
        else "The best model does not beat the simple rule"
    )
    assert step_2_2.lower() in walkthrough.lower()
    for page_of_a_step in ("target_and_features.md", "model_comparison.md", "replay.md"):
        assert f"(../{page_of_a_step})" in walkthrough
