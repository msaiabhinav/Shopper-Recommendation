"""The page on the comparison of the models is written by code, whatever the tables say.

The page of step 2.2 (docs/model_comparison.md) says which model is the best and whether it
beats a simple rule. Nobody knows that before the models have learned from the full data. So
the code that writes the page has a sentence for either outcome, and these tests try each of
them.

They write the page from the result tables of the made-up world (tests/conftest.py): a few
hundred made-up customers who buy by chance, with the models of step 2.2 trained on them.
Some tests change a number in a copy of those tables, to bring about an outcome or to see
that the page then refuses to be written. Every number here is made up or changed on
purpose. None is a result, and none is kept.

The live weeks. The last weeks of the data stay unseen until the replay of step 2.3. One
test changes the sales of those weeks and then takes them away, and the page and its charts
have to come out the same.

The last part of this file is about the real page. The models learned from the full data
once, the job "Print the answers" printed the five result tables, and they are saved in
reports/model_comparison. Those tests write the page once more from the saved tables and
compare it with docs/model_comparison.md, work out the verdict a second time, and make sure
that the few pages typed by hand repeat the same verdict and the same figures.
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

from retail.propensity import candidates as the_candidates
from retail.propensity import compare_models, measure
from retail.propensity.inputs import FIRST_FEATURES, GROUPS, INPUTS
from retail.propensity.plan import A_BLEND_NEEDS_ONE_MORE_BUYER_IN, WEEKS_TO_WIN
from retail.reports import (
    charts,
    findings,
    markdown_charts,
    model_charts,
    model_page,
    target_charts,
)
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    MODEL_COMPARISON,
    TARGET_AND_FEATURES,
    AnswersError,
    as_csv,
    from_csv,
)
from retail.reports.collect_answers import SOURCE_FILE, saved_answers
from retail.reports.model_charts import MODEL, MOST_OFTEN, MOST_RECENT

ROOT = Path(__file__).parents[1]
PNG_START = b"\x89PNG\r\n\x1a\n"
# A run on GitHub has a number. The tables of the made-up world come from no run.
NO_RUN = "1"

HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## Three sets of weeks",
    "## The inputs: what a model is given",
    "## The models that were compared",
    "## The measure: buyers found in the top tenth",
    "## The comparison, on the selection weeks",
    "## The best model against the simple rule, on the judging weeks",
    "## Fewer customers or more: other cuts of the line",
    "## What the best model leans on",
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
        for table_set in (BUSINESS_QUESTIONS, TARGET_AND_FEATURES, MODEL_COMPARISON):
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
    return in_one_line(model_page.render(tables, NO_RUN))


def width_and_height(picture: Path) -> tuple[int, int]:
    """The size of a PNG picture in dots. It is written right after the start of the file."""
    start = picture.read_bytes()[:24]
    assert start[:8] == PNG_START, f"{picture.name} is not a PNG picture"
    return struct.unpack(">II", start[16:24])


# ----------------------------------------------------------------------------------------
# Changing the made-up tables, as dbt would have built them
# ----------------------------------------------------------------------------------------


def give(tables: dict, order: str, found_by_week: list[int]) -> None:
    """Let one order of the customers find these buyers in its top tenth, week by week.

    The table by week and the table of the cuts are changed together, so that they still
    agree with each other.
    """
    weeks = model_charts.judging_weeks(tables)
    for week, number in zip(weeks, found_by_week, strict=True):
        assert 0 <= number <= week["customers_in_top_tenth"]
        assert number <= week["scored_customers_who_bought"]
        week[f"top_tenth_customers_who_bought_{order}"] = number
        week[f"share_of_buyers_found_{order}"] = number / week["scored_customers_who_bought"]
    tenth = findings.one(tables["propensity_lift"], "top_percent", model_charts.TOP_TENTH)
    tenth[f"customer_weeks_that_bought_{order}"] = sum(found_by_week)
    tenth[f"share_of_buyers_found_{order}"] = sum(found_by_week) / model_charts.buyers(weeks)


def give_in_selection(tables: dict, candidate: str, found: int) -> None:
    """Let one candidate find this many buyers in its top tenth, over the selection weeks."""
    row = model_page.named(tables, candidate)
    row["top_tenth_customer_weeks_that_bought"] = found
    row["share_of_buyers_found"] = found / row["customer_weeks_that_bought"]


def name_the_best(tables: dict, candidate: str) -> None:
    for row in tables["propensity_contest"]:
        row["is_the_best"] = row["candidate"] == candidate
    tables["propensity_model"][0]["model"] = candidate


def level_field(tables: dict, found: int = 20) -> None:
    """Every model and blend finds equally many buyers, so that a test can lift one above."""
    for row in tables["propensity_contest"]:
        if row["kind"] != model_charts.A_RULE:
            give_in_selection(tables, row["candidate"], found)
    name_the_best(tables, model_charts.candidates(tables)[0]["candidate"])


# ----------------------------------------------------------------------------------------
# The page as a whole
# ----------------------------------------------------------------------------------------


def test_the_page_can_be_written_from_the_tables_of_the_made_up_world(made_up):
    page = model_page.render(made_up, NO_RUN)
    assert page.startswith("# Who is likely to buy: many models compared")
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    assert page.endswith("\n") and not page.endswith("\n\n")
    # Written twice, it is the same page.
    assert model_page.render(made_up, NO_RUN) == page
    # No line of text is longer than the others of the repository. Tables and pictures are.
    for line in page.splitlines():
        if not line.startswith(("|", "![", "<!--", "     ")) and "](" not in line:
            assert len(line) <= findings.WIDTH


def test_the_made_up_tables_have_the_parts_that_the_tests_change(made_up):
    kinds = [row["kind"] for row in model_charts.candidates(made_up)]
    singles = len(the_candidates.CANDIDATES)
    blends = len(the_candidates.BLENDS)
    assert kinds == (
        [model_charts.A_MODEL] * singles
        + [model_charts.A_BLEND] * blends
        + [model_charts.A_RULE] * len(measure.SIMPLE_RULES)
    )
    weeks = model_charts.judging_weeks(made_up)
    assert len(weeks) == 12
    # Enough buyers and enough room in the top tenth for the numbers that the tests give.
    assert min(week["scored_customers_who_bought"] for week in weeks) >= 12
    assert min(week["customers_in_top_tenth"] for week in weeks) >= 12
    assert model_page.without_channel_1(made_up, weeks)
    assert len(model_page.without_channel_1(made_up, weeks)) < len(weeks)


def test_the_words_of_the_page_are_the_words_of_the_job():
    """The job writes what a row is in words. The page looks for exactly those words."""
    assert model_charts.A_MODEL == the_candidates.A_MODEL
    assert model_charts.A_BLEND == the_candidates.A_BLEND
    assert model_charts.A_RULE == the_candidates.A_RULE
    assert model_charts.ONE_INPUT == compare_models.ONE_INPUT
    assert model_charts.A_GROUP_OF_INPUTS == compare_models.A_GROUP_OF_INPUTS
    assert model_charts.NAME_OF_RULE == {
        MOST_OFTEN: measure.MOST_OFTEN,
        MOST_RECENT: measure.MOST_RECENT,
    }
    assert tuple(model_charts.NAME_OF_RULE.values()) == measure.SIMPLE_RULES
    assert model_charts.RULES == (MOST_OFTEN, MOST_RECENT)


def test_the_candidates_that_the_page_names_are_candidates_of_the_job():
    by_name = {candidate.name: candidate for candidate in the_candidates.CANDIDATES}
    first = by_name[model_page.AS_FIRST_DESIGNED]
    with_all = by_name[model_page.SAME_WITH_ALL_INPUTS]
    # The model of the first design and its twin differ in their inputs and in nothing else.
    assert first.how_many_inputs == len(FIRST_FEATURES)
    assert with_all.how_many_inputs == len(INPUTS)
    assert first.settings == with_all.settings
    assert first.family == with_all.family == the_candidates.LIGHTGBM
    for _, plain, larger in model_page.PLAIN_AND_LARGER:
        assert by_name[plain].family == by_name[larger].family
        assert plain != larger
    # The page says that the models that learn from a part of the rows are built with
    # scikit-learn.
    slower = {
        candidate.family
        for candidate in the_candidates.CANDIDATES
        if not candidate.learns_from_every_row
    }
    assert slower == {
        the_candidates.LOGISTIC,
        the_candidates.POLYNOMIAL,
        the_candidates.TREE,
        the_candidates.FOREST,
        the_candidates.BOOSTING_SKLEARN,
    }


def test_the_inputs_on_the_page_are_the_inputs_of_the_job(made_up):
    page = model_page.render(made_up, NO_RUN)
    part = page[page.index("## The inputs") : page.index("## The models that were compared")]
    rows = re.findall(r"^\| ([^|]+) \| [^|]+ \| ([0-9]+) \|$", part, flags=re.M)
    assert [name for name, _ in rows] == list(GROUPS.values())
    assert sum(int(number) for _, number in rows) == len(INPUTS)
    for group, title in GROUPS.items():
        number = sum(one_input.group == group for one_input in INPUTS)
        assert (title, str(number)) in rows
    assert f"So a model is given {len(INPUTS)} numbers" in in_one_line(part)


def test_the_page_says_whose_project_it_is_and_what_the_data_holds(made_up):
    page = model_page.render(made_up, NO_RUN)
    start = in_one_line(page[: page.index("## In short")])
    assert "personal project" in start
    assert "H&M has no part in it" in start
    text = in_one_line(page)
    # The data holds purchases only, and the two sales channels have numbers, not names.
    assert not re.search(r"\b(clicks?|visits?|browsing|app activity|sessions?)\b", text)
    assert "channel 1" in text
    assert not re.search(r"\b(online|offline|in store|in-store|web ?shop|e-commerce)\b", text)
    # No currency, and no id of a customer: the one long code is the commit of the rules.
    assert not re.search(r"[$€£¥]|\b(USD|EUR|SEK|dollars?|euros?|kronor)\b", page)
    assert re.findall(r"[0-9a-f]{40,}", page) == [model_page.RULES_COMMIT]
    assert "customer_id" not in page and "customer_key" not in page
    # The discount answer is not a matter of this page, and no percentage off is named.
    assert "discount" not in text.lower()


def test_every_picture_has_words_for_readers_who_cannot_see_it(made_up):
    page = model_page.render(made_up, NO_RUN)
    words = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", page)
    assert [Path(target).stem for _, target in words] == [
        chart.__name__ for chart in model_charts.CHARTS
    ]
    for said, target in words:
        assert len(said) > 40
        assert target.startswith(f"../{model_charts.FOLDER.as_posix()}/")


def test_the_rules_of_the_page_are_those_of_the_decisions_page():
    assert re.fullmatch(r"[0-9a-f]{40}", model_page.RULES_COMMIT)
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    assert "**Step 2.2: more features, a comparison of many models" in decisions
    assert f"at least {WEEKS_TO_WIN} of the 12 weeks" in decisions
    assert "(decisions.md)" in model_page.rules_first()


def test_tables_from_two_runs_are_refused(monkeypatch):
    def from_two_runs(table_set, folder=None):
        return {}, "1" if table_set is MODEL_COMPARISON else "2"

    monkeypatch.setattr(model_page, "saved_answers", from_two_runs)
    with pytest.raises(AnswersError, match="do not come from the same run"):
        model_page.saved_tables()


# ----------------------------------------------------------------------------------------
# The verdict: every outcome has its sentence
# ----------------------------------------------------------------------------------------

# What each order finds in the twelve judging weeks, and what the page then has to say:
# the best model, "Bought most often", "Bought most recently", the verdict, words of the
# page, and the rule that is the one to beat.
VERDICTS = {
    "more buyers in every week": (
        [4] * 12,
        [3] * 12,
        [2] * 12,
        True,
        "**The best model beats the simple rule.** Both conditions that were set in advance hold.",
        MOST_OFTEN,
    ),
    "more buyers in exactly ten weeks": (
        [4] * 10 + [3, 3],
        [3] * 12,
        [2] * 12,
        True,
        "It found more than the rule in 10 of the 12 weeks, and at least 10 were asked for.",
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
        "**The best model does not beat the simple rule.** Neither of the two conditions "
        "that were set in advance holds.",
        MOST_OFTEN,
    ),
    "exactly as many buyers": (
        [3] * 12,
        [3] * 12,
        [2] * 12,
        False,
        ": exactly as many. It found more than the rule in 0 of the 12 weeks",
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
    model, most_often, most_recent, beats, words, rule = VERDICTS[outcome]
    give(changed, MODEL, model)
    give(changed, MOST_OFTEN, most_often)
    give(changed, MOST_RECENT, most_recent)
    assert model_charts.rule_to_beat(changed) == rule
    assert model_page.verdict(changed) is beats

    # Worked out here a second time, straight from the numbers that were given.
    of_rule = {MOST_OFTEN: most_often, MOST_RECENT: most_recent}[rule]
    weeks_won = sum(mine > theirs for mine, theirs in zip(model, of_rule, strict=True))
    assert len(model_page.weeks_won(changed)) == weeks_won
    assert beats == (sum(model) > sum(of_rule) and weeks_won >= WEEKS_TO_WIN)

    page = page_of(changed)
    said = in_one_line(model_page.verdict_in_words(changed))
    assert words in said
    # The verdict stands twice on the page, in the same words: in short and in its part.
    assert page.count(said) == 2
    assert ("**The best model beats the simple rule.**" in page) is beats
    assert ("**The best model does not beat the simple rule" in page) is not beats
    assert f"in {weeks_won} of the 12 weeks, and at least {WEEKS_TO_WIN} were asked for" in said
    buyers = model_charts.buyers(model_charts.judging_weeks(changed))
    assert f"found {findings.share(sum(model) / buyers)} of the buyers" in said
    assert "The rule to beat is the better of the two simple rules over the judging" in page
    assert f'That is "{model_charts.NAME_OF_RULE[rule]}" with' in page


def test_the_verdict_does_not_depend_on_the_selection_weeks(changed):
    """Only the judging weeks decide. What a candidate found before them does not."""
    before = model_page.verdict(changed)
    for row in changed["propensity_contest"]:
        row["top_tenth_customer_weeks_that_bought"] = 0
        row["share_of_buyers_found"] = 0.0
    assert model_page.verdict(changed) is before


def test_the_weeks_without_channel_1_are_shown_apart_and_decide_nothing(changed):
    weeks = model_charts.judging_weeks(changed)
    unusual = model_page.without_channel_1(changed, weeks)
    usual = [week for week in weeks if week not in unusual]
    page = page_of(changed)
    model = findings.share(model_charts.share_found(usual, MODEL))
    rule = findings.share(model_charts.share_found(usual, model_charts.rule_to_beat(changed)))
    assert f"over the other {len(usual)}, the model found {model} and the rule {rule}" in page
    # A mark in the table for each of those weeks, and for no other.
    table = re.findall(
        r"^\| ([0-9]+ [A-Z][a-z]+ 20[0-9]{2})( \*)? \|",
        model_page.render(changed, NO_RUN),
        flags=re.M,
    )
    marked = [day for day, mark in table if mark]
    assert marked == [charts.day_text(week["week_start"]) for week in unusual]


def test_the_lead_over_the_rule_is_also_given_in_whole_buyers(changed):
    """Two shares that are close say little. The buyers behind them say how close."""
    give(changed, MOST_OFTEN, [3] * 12)
    give(changed, MOST_RECENT, [2] * 12)
    for model, words in (
        ([4] * 12, "The model found 48 buyers where the rule found 36: 33.3% more."),
        ([2] * 12, "The model found 24 buyers where the rule found 36: 33.3% fewer."),
        ([3] * 12, "The model found 36 buyers where the rule found 36: exactly as many."),
    ):
        give(changed, MODEL, model)
        # In short and in the part on the judging weeks.
        assert page_of(changed).count(words) == 2
    # A rule that found nobody has nothing to set the model against.
    give(changed, MOST_OFTEN, [0] * 12)
    give(changed, MOST_RECENT, [0] * 12)
    weeks = model_charts.judging_weeks(changed)
    assert model_page.more_than_the_rule(changed, weeks) == (
        "The model found 36 buyers where the rule found 0."
    )


def test_the_page_says_that_a_difference_is_worked_out_before_rounding(made_up):
    part = in_one_line(model_page.against_the_rule(made_up))
    assert (
        "A difference in the last column is worked out before the shares are rounded, so it "
        "can be 0.1 away from the difference of the two rounded shares next to it." in part
    )


def test_the_page_names_the_first_cut_that_holds_half_of_the_buyers(changed):
    weeks = model_charts.judging_weeks(changed)
    buyers = model_charts.buyers(weeks)
    assert buyers > 24, "the made-up world has too few buyers for this test"
    give(changed, MODEL, [1] * 12)
    give(changed, MOST_OFTEN, [1] * 12)
    give(changed, MOST_RECENT, [0] * 12)

    def let_find(order: str, percent: int, found: int) -> None:
        row = findings.one(changed["propensity_lift"], "top_percent", percent)
        row[f"customer_weeks_that_bought_{order}"] = found
        row[f"share_of_buyers_found_{order}"] = found / buyers

    for row in model_charts.cuts(changed):
        percent = row["top_percent"]
        if percent < model_charts.TOP_TENTH:
            for order in (MODEL, MOST_OFTEN, MOST_RECENT):
                let_find(order, percent, 0)
        elif percent > model_charts.TOP_TENTH:
            # The model has every buyer from 15 percent on, and the rule from 20 percent on.
            let_find(MODEL, percent, buyers)
            let_find(MOST_OFTEN, percent, 12 if percent == 15 else buyers)
            let_find(MOST_RECENT, percent, buyers if percent == 100 else 0)
    part = in_one_line(model_page.other_cuts(changed))
    assert (
        "The first cut of the table that holds at least half of the buyers is the one at 15 "
        "percent for the model and the one at 20 percent for the rule." in part
    )
    assert "The line of each week was cut at 13 places" in part

    let_find(MOST_OFTEN, 15, buyers)
    part = in_one_line(model_page.other_cuts(changed))
    assert (
        "For the model and for the rule alike, the first cut of the table that holds at least "
        "half of the buyers is the one at 15 percent." in part
    )


# ----------------------------------------------------------------------------------------
# The comparison: which one is the best, and what the page says about it
# ----------------------------------------------------------------------------------------


def test_a_single_model_is_the_best_when_no_blend_finds_more(changed):
    level_field(changed)
    best = the_candidates.CANDIDATES[4].name
    give_in_selection(changed, best, 25)
    name_the_best(changed, best)
    text = in_one_line(model_page.the_comparison(changed))
    buyers = model_page.named(changed, best)["customer_weeks_that_bought"]
    assert f'The best single model is "{best}": it found 25 of the {buyers} buyers.' in text
    assert "No blend found more buyers." in text
    assert "found 20: 5 fewer. So **the best model is the single model**." in text
    page = page_of(changed)
    assert f'**The best of 13 models and 3 blends is "{best}"**' in page
    assert f"In the selection weeks it found 25 of the {buyers} buyers in its top tenth" in page

    # A blend that is level with the best single model adds nothing: the single model stays.
    blend = the_candidates.BLENDS[2].name
    give_in_selection(changed, blend, 25)
    text = in_one_line(model_page.the_comparison(changed))
    assert f'The best blend, "{blend}", found 25: exactly as many.' in text
    assert "No blend found more buyers" not in text
    assert "So **the best model is the single model**." in text


def test_of_two_models_that_are_level_the_earlier_one_is_the_best(changed):
    level_field(changed)
    first, second = (the_candidates.CANDIDATES[place].name for place in (2, 9))
    give_in_selection(changed, first, 25)
    give_in_selection(changed, second, 25)
    name_the_best(changed, first)
    assert f'The best single model is "{first}"' in in_one_line(model_page.the_comparison(changed))
    # The table marks the later one: the page refuses that.
    name_the_best(changed, second)
    with pytest.raises(findings.FindingsError, match="the one that the written rule names"):
        model_page.the_comparison(changed)


def test_a_blend_is_the_best_only_if_it_adds_one_buyer_in_a_thousand(changed):
    level_field(changed)
    single = the_candidates.CANDIDATES[7].name
    blend = the_candidates.BLENDS[1].name
    # More buyers than the made-up world has, so that one in a thousand is more than one.
    for row in changed["propensity_contest"]:
        row["customer_weeks_that_bought"] = 5 * A_BLEND_NEEDS_ONE_MORE_BUYER_IN
        row["customer_weeks_in_top_tenth"] = 5 * A_BLEND_NEEDS_ONE_MORE_BUYER_IN
        row["customer_weeks"] = 50 * A_BLEND_NEEDS_ONE_MORE_BUYER_IN
    give_in_selection(changed, single, 1_000)

    # Four more buyers of 5,000 are less than one in a thousand: the single model stays.
    give_in_selection(changed, blend, 1_004)
    name_the_best(changed, single)
    text = in_one_line(model_page.the_comparison(changed))
    assert f'The best blend, "{blend}", found 1,004: 4 more, which is 0.8 more for every' in text
    assert "A blend has to add at least one for every 1,000, because" in text
    assert "It does not, so **the best model is the single model**." in text
    name_the_best(changed, blend)
    with pytest.raises(findings.FindingsError, match="the one that the written rule names"):
        model_page.the_comparison(changed)

    # Five more are exactly one in a thousand: the blend is the best.
    give_in_selection(changed, blend, 1_005)
    text = in_one_line(model_page.the_comparison(changed))
    assert "found 1,005: 5 more, which is 1.0 more for every 1,000 buyers." in text
    assert "It does, so **the best model is the blend**." in text
    name_the_best(changed, single)
    with pytest.raises(findings.FindingsError, match="the one that the written rule names"):
        model_page.the_comparison(changed)


def test_the_page_says_so_when_the_best_model_is_a_blend(changed):
    level_field(changed)
    blend = model_page.named(changed, the_candidates.BLENDS[0].name)
    give_in_selection(changed, blend["candidate"], 30)
    name_the_best(changed, blend["candidate"])
    page = page_of(changed)
    members = model_page.quoted(model_page.members(blend))
    assert len(model_page.members(blend)) == 2
    assert (
        f'**The best of 13 models and 3 blends is a blend**: "{blend["candidate"]}", the '
        f"average of {members}." in page
    )
    assert "Each model of the blend learned from every one of them." in page
    assert f'This was measured with "{blend["candidate"]}" as it stood in the comparison' in page


def test_the_page_says_whether_the_new_features_helped(changed):
    level_field(changed)
    first, with_all = model_page.AS_FIRST_DESIGNED, model_page.SAME_WITH_ALL_INPUTS
    buyers = model_page.named(changed, first)["customer_weeks_that_bought"]

    # In short the page counts the buyers, and so does the part on the comparison.
    counted = f"LightGBM found 20 of the {buyers} buyers of the selection weeks from the 16"
    give_in_selection(changed, with_all, 26)
    name_the_best(changed, with_all)
    page = page_of(changed)
    assert f"**The new features helped.** With the same settings, {counted}" in page
    assert f"and 26 from all {len(INPUTS)} inputs: 6 more, " in page
    assert f"The first found 20 of the {buyers} buyers (" in page
    assert re.search(r"and the second 26 \([0-9.]+%\): 6 more\.", page)

    give_in_selection(changed, first, 29)
    name_the_best(changed, first)
    page = page_of(changed)
    assert "**The new features did not help.**" in page
    assert f"and 26 from all {len(INPUTS)} inputs: 3 fewer." in page
    assert re.search(r"and the second 26 \([0-9.]+%\): 3 fewer\.", page)

    give_in_selection(changed, with_all, 29)
    page = page_of(changed)
    assert "**The new features did not help.**" in page
    assert f"and 29 from all {len(INPUTS)} inputs: exactly as many." in page
    assert "): exactly as many. The new inputs added nothing here." in page


def test_the_page_says_what_a_larger_setting_found(changed):
    level_field(changed)
    kinds = model_page.PLAIN_AND_LARGER
    assert [kind for kind, _, _ in kinds] == ["LightGBM", "XGBoost", "the neural network"]
    # More for the first kind, fewer for the second, as many for the third.
    give_in_selection(changed, kinds[0][2], 23)
    give_in_selection(changed, kinds[1][2], 16)
    name_the_best(changed, kinds[0][2])
    text = in_one_line(model_page.the_comparison(changed))
    assert (
        "Set against the plain setting of its kind, the larger one found 3 more buyers for "
        "LightGBM, 4 fewer buyers for XGBoost and as many buyers for the neural network. So it "
        "found more buyers for one of the three kinds." in text
    )


def test_the_table_of_the_comparison_gives_the_buyers_that_each_candidate_found(changed):
    """Shares that are rounded can look alike. The whole buyers give the order."""
    part = model_page.the_comparison(changed)
    lines = [line for line in part.splitlines() if line.startswith("| ")]
    # The first line names the columns, and the second one is the rule under it.
    header, rows = lines[0], lines[2:]
    assert header.startswith("| Candidate | Kind | Buyers found in the top tenth | Share of the")
    assert len(rows) == len(model_charts.candidates(changed))
    found = [int(line.split(" | ")[2].replace(",", "")) for line in rows]
    assert found == sorted(found, reverse=True)
    assert sorted(found) == sorted(
        row["top_tenth_customer_weeks_that_bought"] for row in model_charts.candidates(changed)
    )
    assert "The column with the buyers found gives their order." in in_one_line(part)


def test_the_page_counts_the_models_that_found_more_than_the_better_rule(changed):
    level_field(changed, found=20)
    rules = [row for row in changed["propensity_contest"] if row["kind"] == model_charts.A_RULE]
    for row, found in zip(rules, (19, 12), strict=True):
        give_in_selection(changed, row["candidate"], found)
    text = in_one_line(model_page.the_comparison(changed))
    assert "Every model and every blend found more buyers than the better rule." in text

    # As many as the rule is not more than the rule.
    give_in_selection(changed, rules[1]["candidate"], 20)
    text = in_one_line(model_page.the_comparison(changed))
    assert "No model and no blend found more buyers than the better rule." in text

    give_in_selection(changed, rules[1]["candidate"], 12)
    low = [the_candidates.CANDIDATES[place].name for place in (5, 6)]
    for name in low:
        give_in_selection(changed, name, 19)
    text = in_one_line(model_page.the_comparison(changed))
    assert "14 of the 16 models and blends found more buyers than the better rule." in text
    # A name can hold a comma, so each one stands in quotation marks.
    assert f'These did not: "{low[0]}" and "{low[1]}".' in text


def test_the_page_says_which_models_learned_from_a_part_of_the_rows(changed, monkeypatch):
    """The made-up world is too small for that. So the limit is lowered for this test."""
    page = page_of(changed)
    rows = model_page.rows_of_training(changed)
    assert f"Every model learned from all {findings.whole(rows)} customer-weeks" in page
    assert "learned from a part of the rows" not in page

    limit = 1_000
    assert limit < rows
    monkeypatch.setattr(model_page, "ROWS_FOR_SLOWER_METHODS", limit)
    slower = [
        candidate.name
        for candidate in the_candidates.CANDIDATES
        if not candidate.learns_from_every_row
    ]
    assert len(slower) == 6
    for name in slower:
        model_page.named(changed, name)["customer_weeks_learned_from"] = limit
    page = page_of(changed)
    assert (
        f"7 of the 13 models learned from all {findings.whole(rows)} customer-weeks of the "
        f"training weeks: the ones of the kinds LightGBM, XGBoost and Neural network. The "
        f"other six are built with scikit-learn" in page
    )
    assert "They learned from 1,000 customer-weeks drawn by chance" in page
    assert "six of the models learned from a part of the rows" in page

    # The best model is one of them: it learned once more from as many rows.
    level_field(changed)
    give_in_selection(changed, slower[4], 30)
    name_the_best(changed, slower[4])
    with pytest.raises(findings.FindingsError, match="as it had learned before"):
        model_page.render(changed, NO_RUN)
    changed["propensity_model"][0]["customer_weeks_learned_from"] = limit
    assert "It learned from 1,000 of them, drawn by chance." in page_of(changed)

    # A blend with one of them among its models.
    blend = model_page.named(changed, the_candidates.BLENDS[2].name)
    blend["member_3"] = slower[4]
    give_in_selection(changed, blend["candidate"], 40)
    name_the_best(changed, blend["candidate"])
    changed["propensity_model"][0]["customer_weeks_learned_from"] = changed["propensity_model"][0][
        "training_customer_weeks"
    ]
    assert (
        f'Each model of the blend learned as it had before: "{slower[4]}" from 1,000 of them, '
        f"drawn by chance, and the rest from every one." in page_of(changed)
    )


def test_what_the_model_leans_on_is_read_from_the_table(changed, tmp_path):
    groups = model_charts.leans_on(changed, model_charts.A_GROUP_OF_INPUTS)
    inputs = model_charts.leans_on(changed, model_charts.ONE_INPUT)
    assert len(groups) > 1 and len(inputs) > model_charts.INPUTS_SHOWN
    # From the one that loses the most buyers down.
    assert [model_charts.lost(row) for row in groups] == sorted(
        (model_charts.lost(row) for row in groups), reverse=True
    )
    page = page_of(changed)
    most = groups[0]["input_name"]
    assert f'**The best model leans most on the group of inputs "{most}"**' in page
    part = model_page.what_it_leans_on(changed)
    shown = re.findall(r"^\| `([a-z0-9_]+)` \|", part, flags=re.M)
    assert shown == [
        row["input_name"].replace(" ", "_") for row in inputs[: model_charts.INPUTS_SHOWN]
    ]
    assert set(shown) <= {one_input.name for one_input in INPUTS}

    # Without an input the model may find a buyer more, by chance. That is a minus.
    last = groups[-1]
    last["top_tenth_customer_weeks_that_bought_when_shuffled"] = (
        last["top_tenth_customer_weeks_that_bought"] + 1
    )
    assert model_charts.share_lost_as_text(last).startswith(findings.MINUS)
    assert f"| {last['input_name']} |" in model_page.what_it_leans_on(changed)

    # Nothing is lost with any group shuffled: the page says so.
    for row in groups:
        row["top_tenth_customer_weeks_that_bought_when_shuffled"] = row[
            "top_tenth_customer_weeks_that_bought"
        ]
    assert "**The best model leans on no single group of inputs**" in page_of(changed)
    # The two charts can still be drawn: their scale never shrinks to nothing.
    for row in inputs:
        row["top_tenth_customer_weeks_that_bought_when_shuffled"] = row[
            "top_tenth_customer_weeks_that_bought"
        ]
    assert model_charts.largest_share_lost(changed) == 0.01
    assert model_charts.leans_on_groups(changed, tmp_path).exists()
    assert model_charts.leans_on_inputs(changed, tmp_path).exists()


def test_the_page_says_among_which_customers_the_inputs_were_shuffled(changed, monkeypatch):
    """The job takes every customer, or one in so many if there are more than a million rows.

    The made-up world is far smaller than a million rows. So the limit is lowered here.
    """
    rows = changed["propensity_feature_importance"]
    parts = model_charts.parts_of_the_plan(changed)
    in_selection = findings.total(parts["selection"], "scored_customers")
    assert {row["customer_weeks"] for row in rows} == {in_selection}
    part = in_one_line(model_page.what_it_leans_on(changed))
    assert f"on all {findings.whole(in_selection)} customer-weeks of the selection weeks." in part

    # A table that counts other customers than the selection weeks hold is refused.
    for row in rows:
        row["customer_weeks"] = in_selection - 1
    with pytest.raises(findings.FindingsError, match="among all customers of the selection"):
        model_page.what_it_leans_on(changed)

    # With a limit of a third of the rows and a little more, the job takes one in three.
    limit = in_selection // 3 + 5
    monkeypatch.setattr(model_page, "ROWS_FOR_IMPORTANCE", limit)
    with pytest.raises(findings.FindingsError, match="shuffled among the same customers"):
        model_page.what_it_leans_on(changed)
    # One customer in four is within the limit, but it is not what the job takes.
    for row in rows:
        row["customer_weeks"] = in_selection // 4
    with pytest.raises(findings.FindingsError, match="one customer in so many"):
        model_page.what_it_leans_on(changed)
    for row in rows:
        row["customer_weeks"] = in_selection // 3
    part = in_one_line(model_page.what_it_leans_on(changed))
    assert (
        f"on one customer in three of the selection weeks, picked by customer number: "
        f"{findings.whole(in_selection // 3)} customer-weeks." in part
    )


def test_small_differences_are_written_plainly():
    assert model_page.points(0.0231) == "+2.3"
    assert model_page.points(-0.0449) == f"{findings.MINUS}4.5"
    assert model_page.points(0.0) == "0.0"
    assert model_page.points(-0.0004) == "0.0"
    assert model_page.quoted(["a"]) == '"a"'
    assert model_page.quoted(["a, b", "c"]) == '"a, b" and "c"'
    assert model_page.quoted(["a", "b", "c"]) == '"a", "b" and "c"'


# ----------------------------------------------------------------------------------------
# A sentence that is no longer true stops the page
# ----------------------------------------------------------------------------------------

# What is changed in a copy of the made-up tables, and the sentence that then stops the
# page: the table, how its row is found, what is done to the row, and words of the sentence.
CHANGES = {
    "the comparison counts other customers than the selection weeks hold": (
        "propensity_contest",
        lambda row: row["candidate_order"] == 1,
        lambda row: row.update(customer_weeks=row["customer_weeks"] + 1),
        "The comparison counts the customers of the selection weeks",
    ),
    "one candidate was measured on other customers": (
        "propensity_contest",
        lambda row: row["candidate_order"] == 5,
        lambda row: row.update(customer_weeks_that_bought=row["customer_weeks_that_bought"] - 1),
        "Every candidate was measured on the same customers",
    ),
    "a row of the comparison is of no known kind": (
        "propensity_contest",
        lambda row: row["candidate_order"] == 3,
        lambda row: row.update(kind="Something else"),
        "is a model, a blend or a simple rule",
    ),
    "no candidate is marked as the best": (
        "propensity_contest",
        lambda row: row["is_the_best"],
        lambda row: row.update(is_the_best=False),
        "exactly one row with is_the_best",
    ),
    "another model gave the scores": (
        "propensity_model",
        lambda row: True,
        lambda row: row.update(model="Random forest"),
        "The best model is the one that scored",
    ),
    "a model learned from a number of rows that no rule gives": (
        "propensity_contest",
        lambda row: row["candidate_order"] == 2,
        lambda row: row.update(customer_weeks_learned_from=row["customer_weeks_learned_from"] - 7),
        "from every row or from the rows drawn for the slower methods",
    ),
    "the best model learned from fewer weeks": (
        "propensity_model",
        lambda row: True,
        lambda row: row.update(training_customer_weeks=row["training_customer_weeks"] - 1),
        "learned from the training and the selection weeks",
    ),
    "the weeks that were scored begin a week later": (
        "propensity_model",
        lambda row: True,
        lambda row: row.update(first_scored_week=row["first_scored_week"] + timedelta(days=7)),
        "The weeks of the tables are the weeks of the plan",
    ),
    "a judging week counts other customers than step 2.1 counted": (
        "propensity_lift_weekly",
        lambda row: row["week_start"].isoformat() == "2020-05-13",
        lambda row: row.update(scored_customers=row["scored_customers"] + 1),
        "count the customers that step 2.1 counted",
    ),
    "a week does not begin on a Wednesday": (
        "propensity_lift_weekly",
        lambda row: row["week_start"].isoformat() == "2020-05-13",
        lambda row: row.update(week_start=row["week_start"] + timedelta(days=1)),
        "A week runs from Wednesday to Tuesday",
    ),
    "the table says what happened in a live week": (
        "target_weekly",
        lambda row: row["week_start"].isoformat() == "2020-07-01",
        lambda row: row.update(scored_customers_who_bought=17),
        "nothing about what happened in a live week",
    ),
    "the cut at ten percent is not the top tenth of the weeks": (
        "propensity_lift",
        lambda row: row["top_percent"] == 10,
        lambda row: row.update(
            customer_weeks_that_bought_model=row["customer_weeks_that_bought_model"] + 1
        ),
        "The cut at ten percent is the top tenth of the judging weeks",
    ),
    "the whole line does not hold every buyer": (
        "propensity_lift",
        lambda row: row["top_percent"] == 100,
        lambda row: row.update(
            customer_weeks_that_bought_model=row["customer_weeks_that_bought_model"] - 1
        ),
        "The whole line holds every buyer",
    ),
    "one input was shuffled among other customers": (
        "propensity_feature_importance",
        lambda row: row["input_name"] == "pieces last 13",
        lambda row: row.update(customer_weeks=row["customer_weeks"] - 1),
        "Every input was shuffled among the same customers",
    ),
    "the table names an input that the job does not have": (
        "propensity_feature_importance",
        lambda row: row["input_name"] == "pieces last 13",
        lambda row: row.update(input_name="colour of the last piece"),
        "Every input of the table is an input of the job",
    ),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_sentence_that_is_no_longer_true_stops_the_page(changed, change):
    table, is_the_row, change_it, sentence = CHANGES[change]
    rows = [row for row in changed[table] if is_the_row(row)]
    assert len(rows) == 1
    before = dict(rows[0])
    change_it(rows[0])
    assert rows[0] != before and set(rows[0]) == set(before)
    with pytest.raises(findings.FindingsError, match=sentence):
        model_page.render(changed, NO_RUN)


# ----------------------------------------------------------------------------------------
# The live weeks, and the charts
# ----------------------------------------------------------------------------------------


def test_the_page_and_its_charts_do_not_use_what_happened_in_the_live_weeks(
    made_up, changed, tmp_path
):
    """The findings page has the sales of every week, also of the live weeks.

    Here those sales are changed, and then taken away. The page and every chart have to come
    out the same, to the last character and the last dot.
    """
    live = {week["week_start"] for week in target_charts.live_weeks(made_up)}
    rows = [week for week in changed["kpi_weekly"] if week["week_start"] in live]
    assert len(rows) == len(live) > 0
    for week in rows:
        for column, value in week.items():
            if isinstance(value, bool) or not isinstance(value, int | float):
                continue
            # Nothing sold through channel 1, as in the weeks that the charts mark.
            week[column] = 0 if column == "pieces_channel_1" else value * 3 + 1
    without = copy.deepcopy(made_up)
    without["kpi_weekly"] = [
        week for week in without["kpi_weekly"] if week["week_start"] not in live
    ]

    drawn = model_charts.draw_all(made_up, tmp_path / "as_built")
    for name, other in (("changed", changed), ("without", without)):
        assert model_page.render(other, NO_RUN) == model_page.render(made_up, NO_RUN)
        again = model_charts.draw_all(other, tmp_path / name)
        assert [path.name for path in again] == [path.name for path in drawn]
        for picture, same_picture in zip(drawn, again, strict=True):
            assert picture.read_bytes() == same_picture.read_bytes()


def test_the_result_tables_of_this_page_hold_no_live_week(made_up):
    live = {week["week_start"] for week in target_charts.live_weeks(made_up)}
    assert live
    days = [
        value
        for table in MODEL_COMPARISON.tables
        for row in made_up[table.name]
        for column, value in row.items()
        if column.endswith(("_week", "week_start", "last_day"))
    ]
    assert days and all(day < min(live) for day in days)


def test_every_chart_can_be_drawn(made_up, tmp_path):
    drawn = model_charts.draw_all(made_up, tmp_path)
    assert [path.stem for path in drawn] == [chart.__name__ for chart in model_charts.CHARTS]
    for path in drawn:
        width, height = width_and_height(path)
        assert width == round(charts.WIDTH * charts.DPI)
        assert 400 < height < 1600


@pytest.mark.parametrize("outcome", ["more buyers in every week", "fewer buyers in every week"])
def test_the_charts_can_be_drawn_for_either_outcome(changed, tmp_path, outcome):
    model, most_often, most_recent, *_ = VERDICTS[outcome]
    give(changed, MODEL, model)
    give(changed, MOST_OFTEN, most_often)
    give(changed, MOST_RECENT, most_recent)
    assert len(model_charts.draw_all(changed, tmp_path)) == len(model_charts.CHARTS)


def test_the_charts_of_the_pages_do_not_share_a_folder_or_a_name():
    folders = [charts.FOLDER, markdown_charts.FOLDER, target_charts.FOLDER, model_charts.FOLDER]
    assert len(set(folders)) == 4
    assert model_charts.FOLDER.parent == MODEL_COMPARISON.folder
    names = {chart.__name__ for chart in model_charts.CHARTS}
    assert len(names) == len(model_charts.CHARTS)
    for other in (charts, markdown_charts, target_charts):
        assert not names & {chart.__name__ for chart in other.CHARTS}


# ----------------------------------------------------------------------------------------
# The page in the repository, and the saved tables it is written from
# ----------------------------------------------------------------------------------------

PAGE = ROOT / model_page.PAGE
SAVED = ROOT / MODEL_COMPARISON.folder
CHARTS = ROOT / model_charts.FOLDER


@pytest.fixture(scope="module")
def saved() -> tuple[dict, str]:
    """All three sets of saved tables together, as the page reads them, and their run."""
    comparison, run = saved_answers(MODEL_COMPARISON, SAVED)
    target, target_run = saved_answers(TARGET_AND_FEATURES, ROOT / TARGET_AND_FEATURES.folder)
    business, business_run = saved_answers(BUSINESS_QUESTIONS, ROOT / BUSINESS_QUESTIONS.folder)
    assert run == target_run == business_run, "the saved tables come from different runs"
    return {**business, **target, **comparison}, run


@pytest.fixture(scope="module")
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_the_saved_tables_are_complete_and_unchanged(saved):
    tables, run = saved
    assert run.isdigit()
    names = [table.name for table in MODEL_COMPARISON.tables]
    assert names == [
        "propensity_contest",
        "propensity_model",
        "propensity_lift_weekly",
        "propensity_lift",
        "propensity_feature_importance",
    ]
    assert set(tables) >= set(names)
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{name}.csv" for name in names)])


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(MODEL_COMPARISON, folder)[1].isdigit()

    file = folder / "propensity_lift.csv"
    text = file.read_text(encoding="utf-8")
    assert text.count("\n100,") == 1
    file.write_text(text.replace("\n100,", "\n100,1"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"propensity_lift\.csv was changed"):
        saved_answers(MODEL_COMPARISON, folder)


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, page):
    """If this fails, run: uv run python -m retail.reports.model_page"""
    tables, run = saved
    assert model_page.render(tables, run) == page


def test_the_verdict_on_the_page_is_the_verdict_of_the_saved_tables(saved, page):
    """Worked out here a second time, straight from the table by week."""
    tables, _ = saved
    weeks = sorted(tables["propensity_lift_weekly"], key=lambda week: week["week_start"])
    assert len(weeks) == 12
    found = {
        order: [week[f"top_tenth_customers_who_bought_{order}"] for week in weeks]
        for order in (MODEL, MOST_OFTEN, MOST_RECENT)
    }
    rule = MOST_OFTEN if sum(found[MOST_OFTEN]) >= sum(found[MOST_RECENT]) else MOST_RECENT
    weeks_won = sum(mine > theirs for mine, theirs in zip(found[MODEL], found[rule], strict=True))
    beats = sum(found[MODEL]) > sum(found[rule]) and weeks_won >= WEEKS_TO_WIN
    assert model_charts.rule_to_beat(tables) == rule
    assert model_page.verdict(tables) is beats
    text = in_one_line(page)
    assert ("**The best model beats the simple rule.**" in text) is beats
    assert ("**The best model does not beat the simple rule" in text) is not beats
    assert f"in {weeks_won} of the 12 weeks, and at least {WEEKS_TO_WIN} were asked for" in text
    buyers = sum(week["scored_customers_who_bought"] for week in weeks)
    for order in (MODEL, rule):
        assert findings.share(sum(found[order]) / buyers) in text


def test_the_saved_tables_agree_with_each_other(saved):
    """The checks in dbt make sure of this in BigQuery. Here it is seen on the saved copies."""
    tables, _ = saved
    weeks = model_charts.judging_weeks(tables)
    orders = (MODEL, MOST_OFTEN, MOST_RECENT)
    for week in weeks:
        for order in orders:
            assert week[f"share_of_buyers_found_{order}"] == pytest.approx(
                week[f"top_tenth_customers_who_bought_{order}"]
                / week["scored_customers_who_bought"],
                rel=1e-12,
            )
    cuts = model_charts.cuts(tables)
    assert [cut["top_percent"] for cut in cuts] == [1, 2, 3, 4, 5, 10, 15, 20, 25, 30, 40, 50, 100]
    for order in orders:
        counts = [cut[f"customer_weeks_that_bought_{order}"] for cut in cuts]
        # A longer piece of the line never holds fewer buyers.
        assert counts == sorted(counts)
        assert counts[-1] == model_charts.buyers(weeks)
        tenth = findings.one(cuts, "top_percent", 10)
        assert tenth[f"customer_weeks_that_bought_{order}"] == model_charts.found(weeks, order)
    assert [cut["customer_weeks"] for cut in cuts] == sorted(cut["customer_weeks"] for cut in cuts)
    assert cuts[-1]["customer_weeks"] == sum(week["scored_customers"] for week in weeks)

    rows = model_charts.candidates(tables)
    assert [row["candidate_order"] for row in rows] == list(range(1, len(rows) + 1))
    assert [row["candidate"] for row in rows] == [
        *(candidate.name for candidate in the_candidates.CANDIDATES),
        *(blend.name for blend in the_candidates.BLENDS),
        *measure.SIMPLE_RULES,
    ]
    for row in rows:
        assert row["share_of_buyers_found"] == pytest.approx(
            row["top_tenth_customer_weeks_that_bought"] / row["customer_weeks_that_bought"],
            rel=1e-12,
        )
        assert row["lowest_weekly_share"] <= row["share_of_buyers_found"]
        assert row["share_of_buyers_found"] <= row["highest_weekly_share"]
    # The best one, by the written rule, worked out here once more.
    found = {row["candidate"]: row["top_tenth_customer_weeks_that_bought"] for row in rows}
    buyers = rows[0]["customer_weeks_that_bought"]
    assert the_candidates.the_best(found, buyers) == model_page.the_best(tables)["candidate"]
    # The members of each blend are the best ones of their kinds.
    for blend in the_candidates.BLENDS:
        members = [candidate.name for candidate in the_candidates.members_of(blend, found)]
        assert model_page.members(model_page.named(tables, blend.name)) == members


def test_the_saved_tables_hold_no_live_week(saved):
    tables, _ = saved
    live = {week["week_start"] for week in target_charts.live_weeks(tables)}
    assert len(live) == 12
    days = [
        value
        for table in MODEL_COMPARISON.tables
        for row in tables[table.name]
        for column, value in row.items()
        if column.endswith(("_week", "week_start", "last_day"))
    ]
    assert days and all(day < min(live) for day in days)


def test_the_real_page_and_its_charts_do_not_use_the_live_weeks(saved, tmp_path):
    tables, run = saved
    live = {week["week_start"] for week in target_charts.live_weeks(tables)}
    changed = copy.deepcopy(tables)
    rows = [week for week in changed["kpi_weekly"] if week["week_start"] in live]
    assert len(rows) == len(live) > 0
    for week in rows:
        for column, value in week.items():
            if isinstance(value, bool) or not isinstance(value, int | float):
                continue
            week[column] = 0 if column == "pieces_channel_1" else value * 3 + 1
    without = copy.deepcopy(tables)
    without["kpi_weekly"] = [
        week for week in without["kpi_weekly"] if week["week_start"] not in live
    ]
    drawn = model_charts.draw_all(tables, tmp_path / "as_saved")
    for name, other in (("changed", changed), ("without", without)):
        assert model_page.render(other, run) == model_page.render(tables, run)
        again = model_charts.draw_all(other, tmp_path / name)
        for picture, same_picture in zip(drawn, again, strict=True):
            assert picture.read_bytes() == same_picture.read_bytes()


def test_every_chart_of_the_page_is_in_the_repository(saved, tmp_path, page):
    drawn = model_charts.draw_all(saved[0], tmp_path)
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
    for table in MODEL_COMPARISON.tables:
        assert f"/{table.name}.csv)" in page and f"/{table.name}.sql)" in page


def test_the_page_says_that_the_rules_came_first(page):
    assert f"/commit/{model_page.RULES_COMMIT})" in page
    for run in (model_page.FIRST_TRIAL, model_page.FIRST_BUILD):
        assert run.isdigit()
        assert f"/actions/runs/{run})" in page
    assert model_page.FIRST_TRIAL != model_page.FIRST_BUILD
    for commit, _ in model_page.COMMITS_BETWEEN:
        assert re.fullmatch(r"[0-9a-f]{40}", commit)
        assert f"/commit/{commit})" in page
    text = in_one_line(page)
    assert "No week, feature, model, setting or rule was changed because of a result." in text


# ----------------------------------------------------------------------------------------
# The pages that are typed by hand
# ----------------------------------------------------------------------------------------

# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
THE_VERDICT = {
    True: "The best model beats the simple rule",
    False: "The best model does not beat the simple rule",
}


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def part_of(text: str, start: str, end: str) -> str:
    """The piece of a page from some words up to other words that follow them."""
    assert text.count(start) == 1, f"the words {start!r} do not stand on the page exactly once"
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def what_the_pages_typed_by_hand_say() -> dict[str, str]:
    """The pieces of four pages that repeat results of this step, by the name of the page."""
    readme = text_of("README.md")
    return {
        # The piece ends where the front page turns to the replay of step 2.3, which
        # tests/test_replay_page.py reads.
        "README.md": part_of(readme, "**The best model", "**The model "),
        "CLAUDE.md": part_of(text_of("CLAUDE.md"), "- Done: step 2.2", "- The rules of step 2.2"),
        # The piece ends where the rules of the next step begin. Those are not results of
        # this step, and tests/test_replay_page.py reads them.
        "docs/decisions.md": part_of(
            text_of("docs/decisions.md"),
            "**What happened when the models were compared.**",
            "**Step 2.3: the replay of the live weeks.**",
        ),
    }


def test_the_pages_typed_by_hand_repeat_the_verdict_of_the_saved_tables(saved):
    """Nobody may type a result that the saved tables do not hold. So these pieces of the
    front page, of the status and of the decisions page are compared with the tables."""
    tables, _ = saved
    beats = model_page.verdict(tables)
    weeks = model_charts.judging_weeks(tables)
    rule = model_charts.rule_to_beat(tables)
    of_model = findings.share(model_charts.share_found(weeks, MODEL))
    of_rule = findings.share(model_charts.share_found(weeks, rule))
    won = f"in {len(model_page.weeks_won(tables))} of the {len(weeks)} weeks"
    best = model_page.the_best(tables)["candidate"]
    for name, part in what_the_pages_typed_by_hand_say().items():
        assert THE_VERDICT[beats] in part, f"{name} does not give the verdict"
        assert THE_VERDICT[not beats] not in part, f"{name} gives the wrong verdict"
        assert of_model in part and of_rule in part, f"{name} does not give the two shares"
        assert won in part, f"{name} does not say in how many weeks the model was ahead"
    for name in ("CLAUDE.md", "docs/decisions.md"):
        assert f'"{best}"' in what_the_pages_typed_by_hand_say()[name]
        assert f'"{model_charts.NAME_OF_RULE[rule]}"' in what_the_pages_typed_by_hand_say()[name]
    # The front page has the two shares in its table of findings as well.
    row = part_of(text_of("README.md"), "| The best of 13 models finds", " |")
    assert f"**{of_model}**" in row and f"A simple rule finds {of_rule}." in row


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
        result_tables, "## The tables of the model comparison", "## The tables of the replay"
    )
    for table in MODEL_COMPARISON.tables:
        assert re.search(rf"\| `{table.name}` \| [^|]+ \| {len(tables[table.name])} \|", part)
    model = model_page.model_row(tables)
    scores = findings.whole(model["scored_customer_weeks"])
    assert re.search(rf"\| `propensity_scores` \| [^|]+ \| {scores} \|", part)
    assert f"/actions/runs/{model_page.FIRST_BUILD})" in part
    # The smallest count of customer-weeks in the five tables, as the page gives it.
    people = [
        value
        for table in MODEL_COMPARISON.tables
        for row in tables[table.name]
        for column, value in row.items()
        if "customer" in column and isinstance(value, int) and not isinstance(value, bool)
    ]
    smallest = findings.whole(min(people))
    assert f"The smallest count in the five tables is {smallest} customer-weeks." in part
    # The run that printed the saved tables is named where the page compares the builds.
    assert f"/actions/runs/{saved[1]})" in result_tables


def test_the_status_names_the_page_and_keeps_the_figures_of_this_step_together():
    status = text_of("CLAUDE.md")
    done = part_of(status, "- Done: step 2.2", "- Found in step 2.2")
    assert "`docs/model_comparison.md` is the page of the step" in done
    # The test of step 2.1 reads the status up to here, so the two parts must stay apart.
    assert status.index("Found in step 2.1") < status.index("Done: step 2.2")
    assert status.index("Found in step 2.2") < status.index("for step 2.3")
