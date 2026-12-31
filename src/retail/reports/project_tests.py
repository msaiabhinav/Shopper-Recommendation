"""Every test of the project and its outcome, as one short table (step 5.2).

The project put twelve questions to a test whose rules were written down before the result
was known: can a markdown be read from the prices, does the purchase model beat a simple
rule, do the customer groups tell the customers apart, and so on. Each test has a page of its
own. The dashboard wants all of them side by side on one page, each with what had to hold,
what came out and whether the test passed.

This file makes that table. It decides nothing. Every step has a check of its own, in the
file of that step, and this file calls those checks on the saved result tables and writes
down what they say: the verdict of a row is the verdict of its step, word for word. So no
verdict is typed by hand, here or in the dashboard.

Two files come out, and dbt loads each into the dataset "reporting" as a small table (a
"seed", in dbt/seeds):

    project_tests.csv           the nine tests on H&M's data, and the test of the
                                ask-the-data assistant
    project_tests_voucher.csv   the two tests on the data of another shop: the voucher test,
                                and the yes or no rule that was made from it

They are two tables and not one because the voucher test is another company's data, and no
table of this project has both it and H&M's data behind it. The two have the same columns,
and the column test_order runs through both, so a page can set them below each other.

The test of the assistant (step 6.3) is no test on the data of a shop. It asks whether a
small AI model turns questions about the result tables into the right queries. Its row is
written from the saved outcome of that test (reports/model_test/result.json) and holds
numbers of answers. It stands in the first file.

Ten of the tests were in the table when it was built, on 29 Dec 2026. The rows of steps 3.2
and 6.3 were added afterwards, as the rules of the table had foreseen.

The final list of step 5.1 has no row: nothing about its week can be checked, so it has no
test. The business questions of step 1.2 and the target of step 2.1 are no tests either.

Run it after the result tables were printed and saved (docs/result_tables.md has the steps):

    uv run python -m retail.reports.project_tests

docs/decisions.md, "Step 5.2", has the rules of the table.
"""

from __future__ import annotations

import csv
import io
import sys
from collections.abc import Mapping, Sequence
from dataclasses import astuple, dataclass, fields
from datetime import date
from pathlib import Path

from retail.assistant import judged
from retail.assistant import score as score_of_the_models
from retail.reports import (
    assistant_page,
    customer_groups,
    customer_moves,
    discount_score,
    groups_page,
    judged_lists,
    judged_page,
    lists_page,
    markdown_check,
    markdown_page,
    model_page,
    moves_page,
    ranked_lists,
    ranked_page,
    replay_page,
    score_page,
    simple_lists,
    voucher_page,
    voucher_readout,
    voucher_rule,
    voucher_rule_page,
)
from retail.reports.answers import (
    CUSTOMER_GROUPS,
    CUSTOMER_MOVES,
    DISCOUNT_SCORE,
    JUDGED_LISTS,
    MARKDOWN_CHECK,
    MODEL_COMPARISON,
    RANKED_LISTS,
    REPLAY,
    SIMPLE_LISTS,
    VOUCHER_RULE,
    VOUCHER_TEST,
    AnswersError,
    TableSet,
)
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.findings import FindingsError, share
from retail.reports.groups_charts import DAY as DAY_OF_THE_GROUPS
from retail.reports.groups_charts import WEEKS_AFTERWARDS
from retail.reports.markdown_page import in_a_word
from retail.reports.model_charts import MODEL, NAME_OF_RULE, judging_weeks, share_found
from retail.reports.model_charts import rule_to_beat as rule_of_the_judging_weeks
from retail.reports.moves_charts import EARLIER_DAY, LATER_DAY
from retail.reports.replay_charts import live_weeks, share_of_all_found
from retail.reports.replay_charts import rule_to_beat as rule_of_the_live_weeks
from retail.reports.simple_lists import BEST_SELLERS, BUY_AGAIN
from retail.reports.voucher_page import points, small

# Where dbt finds the two files.
SEEDS = Path("dbt/seeds")
SEED_OF_H_AND_M = SEEDS / "project_tests.csv"
SEED_OF_THE_VOUCHER_TEST = SEEDS / "project_tests_voucher.csv"

# The saved tables that the checks read. The tables of the voucher test are loaded apart
# from the others, as they are kept apart everywhere else.
SETS_OF_H_AND_M: tuple[TableSet, ...] = (
    MARKDOWN_CHECK,
    MODEL_COMPARISON,
    REPLAY,
    CUSTOMER_GROUPS,
    CUSTOMER_MOVES,
    SIMPLE_LISTS,
    RANKED_LISTS,
    JUDGED_LISTS,
    DISCOUNT_SCORE,
)
SETS_OF_THE_VOUCHER_TEST: tuple[TableSet, ...] = (VOUCHER_TEST, VOUCHER_RULE)

# The parts of the project that a test belongs to, as the roadmap of the front page names
# its stages.
FIRST_FINDINGS = "First findings"
WHO_IS_LIKELY_TO_BUY = "Who is likely to buy"
WHO_THE_CUSTOMERS_ARE = "Who the customers are"
WHO_NEEDS_A_DISCOUNT = "Who needs a discount"
WHAT_TO_SHOW = "What to show"
AUTOMATION_AND_AI = "Automation and AI"
PARTS = (
    FIRST_FINDINGS,
    WHO_IS_LIKELY_TO_BUY,
    WHO_THE_CUSTOMERS_ARE,
    WHO_NEEDS_A_DISCOUNT,
    WHAT_TO_SHOW,
    AUTOMATION_AND_AI,
)

# The three outcomes of a row. A test passes if the check of its step holds, and fails if
# it does not. "Passed with a caution" is a pass whose page carries a caution that code
# writes under a condition of its own. Today only the row of the voucher test has one.
PASSED = "passed"
FAILED = "failed"
PASSED_WITH_A_CAUTION = "passed with a caution"
OUTCOMES = (PASSED, FAILED, PASSED_WITH_A_CAUTION)

# The steps in the order of the design. The place in this list, counted from 1, is the
# column test_order. Steps 3.1 and 3.2 are the two tests on the data of another shop, the
# voucher test and the yes or no rule that was made from it: their rows are in the second
# file. Step 6.3 is the test of the ask-the-data assistant.
STEPS = ("1.3", "2.2", "2.3", "2B.1", "2B.2", "3.1", "3.2", "3.3", "4.1", "4.2", "4.3", "6.3")
STEP_OF_THE_VOUCHER_TEST = "3.1"
STEP_OF_THE_VOUCHER_RULE = "3.2"
STEPS_ON_THE_VOUCHER_SHOP = (STEP_OF_THE_VOUCHER_TEST, STEP_OF_THE_VOUCHER_RULE)
STEP_OF_THE_ASSISTANT = "6.3"
# The ten tests that the table held when step 5.2 built it, on 29 Dec 2026. The rules of
# the table had said that a later step with a test gets a row. Two did.
STEPS_WHEN_THE_TABLE_WAS_BUILT = (
    "1.3",
    "2.2",
    "2.3",
    "2B.1",
    "2B.2",
    "3.1",
    "3.3",
    "4.1",
    "4.2",
    "4.3",
)
STEPS_ADDED_LATER = tuple(step for step in STEPS if step not in STEPS_WHEN_THE_TABLE_WAS_BUILT)
# How many tests there are, and the places of the two tests on the voucher shop among them.
# dbt/dbt_project.yml holds the same numbers (project_tests, places_of_the_voucher_tests),
# for the checks on the two tables, and a test makes sure that the two agree.
NUMBER_OF_TESTS = len(STEPS)
PLACE_OF_THE_VOUCHER_TEST = STEPS.index(STEP_OF_THE_VOUCHER_TEST) + 1
PLACES_OF_THE_VOUCHER_TESTS = tuple(STEPS.index(step) + 1 for step in STEPS_ON_THE_VOUCHER_SHOP)

# What a row says where the tables leave a figure empty, because of the rule on small
# groups. A figure that is not shown is never worked out from the figures around it.
NOT_SHOWN = "not shown"

# The answer of the markdown check as one sentence. The check itself answers yes or no
# (markdown_check.verdict), and the page of step 1.3 opens with that word.
A_MARKDOWN_CAN_BE_READ = "Yes: a markdown can be read from the prices"
A_MARKDOWN_CANNOT_BE_READ = "No: a markdown cannot be read from the prices"
# The verdict of step 2.2. The page of that step opens with the same words.
THE_MODEL_BEATS_THE_RULE = "The best model beats the simple rule"
THE_MODEL_DOES_NOT_BEAT_THE_RULE = "The best model does not beat the simple rule"

# The simple list that the ranked list has to beat, in the words of a sentence.
THE_LIST_TO_BEAT = {BUY_AGAIN: 'their "Buy again" list', BEST_SELLERS: "the best-seller list"}

# The names of the columns of both files, in their order.
COLUMNS = (
    "test_order",
    "step",
    "part",
    "test",
    "judged_on",
    "what_had_to_hold",
    "result",
    "conditions",
    "conditions_that_hold",
    "outcome",
    "verdict",
    "caution",
    "page",
)

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


class ProjectTestsError(Exception):
    """A row of the table cannot be written from the saved tables."""


# What stops the program with a plain sentence: saved tables that are missing or changed, a
# table without the form that the check of its step needs, or a row that does not fit.
PROBLEMS = (
    AnswersError,
    FindingsError,
    ProjectTestsError,
    discount_score.ScoreError,
    voucher_readout.ReadoutError,
    voucher_rule.RuleError,
    judged.JudgedError,
    ValueError,
)


@dataclass(frozen=True)
class ProjectTest:
    """One test of the project: what had to hold, what came out, and the verdict."""

    # The place of the test among all of them, by the order of the steps.
    test_order: int
    # The step of the design that ran the test, such as "2.3".
    step: str
    # The part of the project that the step belongs to.
    part: str
    # What was tested, in a few words.
    test: str
    # The weeks, the days, the customers or the questions that the test was judged on.
    judged_on: str
    # The rule of the test in one or two sentences, as it was set before the result.
    what_had_to_hold: str
    # What came out, with the figures that the page of the step shows.
    result: str
    # How many things had to hold, and how many of them do.
    conditions: int
    conditions_that_hold: int
    # "passed", "failed" or "passed with a caution".
    outcome: str
    # The verdict in the words of the page of the step.
    verdict: str
    # The caution that goes with the verdict. Empty where there is none.
    caution: str
    # The page of the step, in the folder docs of the repository.
    page: str

    def __post_init__(self) -> None:
        if self.step not in STEPS or self.test_order != STEPS.index(self.step) + 1:
            raise ProjectTestsError(f"Step {self.step} is not at place {self.test_order}.")
        if self.part not in PARTS or self.outcome not in OUTCOMES:
            raise ProjectTestsError(f"Step {self.step}: the part or the outcome is not known.")
        if not 0 <= self.conditions_that_hold <= self.conditions or not self.conditions:
            raise ProjectTestsError(f"Step {self.step}: the conditions do not add up.")
        passed = self.conditions_that_hold == self.conditions
        if passed != (self.outcome != FAILED):
            raise ProjectTestsError(f"Step {self.step}: the outcome does not fit the conditions.")
        if bool(self.caution) != (self.outcome == PASSED_WITH_A_CAUTION):
            raise ProjectTestsError(f"Step {self.step}: a caution goes with its outcome only.")
        for name in ("test", "judged_on", "what_had_to_hold", "result", "verdict", "page"):
            text = getattr(self, name)
            if not text or text != " ".join(text.split()):
                raise ProjectTestsError(f"Step {self.step}: {name} is empty or not one line.")


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def place_of(step: str) -> int:
    return STEPS.index(step) + 1


def outcome_of(holds: bool, conditions: Sequence[bool], step: str) -> str:
    """Passed or failed, as the check of the step says.

    The conditions are counted for the table. The check of the step is what decides, so the
    two have to agree: a test passes if and only if every one of its conditions holds.
    """
    if holds != all(conditions):
        raise ProjectTestsError(f"Step {step}: the conditions do not give the verdict.")
    return PASSED if holds else FAILED


def as_share(value: float | None, digits: int = 1) -> str:
    """A share as the pages write it, or "not shown" where the table leaves it empty."""
    return NOT_SHOWN if value is None else share(value, digits)


def part_of(top: int | None, bottom: int | None) -> float | None:
    """One count as a share of another. Nothing if a count is not shown or there is none."""
    if top is None or not bottom:
        return None
    return top / bottom


def from_to(weeks: Rows) -> str:
    """The first and the last day of some weeks: "1 Jul 2020 to 22 Sep 2020"."""
    first = min(week["week_start"] for week in weeks)
    last = max(week["last_day"] for week in weeks)
    if not isinstance(first, date) or not isinstance(last, date):
        raise ProjectTestsError("A week has no first or no last day.")
    return f"{day_text(first)} to {day_text(last)}"


def shares_in_a_row(shares: Sequence[tuple[str, float | None]]) -> str:
    """ "Frequent 92.9%, Regular 66.7%": the groups of an order, each with its share."""
    return ", ".join(f"{name} {as_share(value)}" for name, value in shares)


def page_of(module: object) -> str:
    """The name of the page that a module writes, such as "replay.md"."""
    return module.PAGE.name


# ----------------------------------------------------------------------------------------
# The nine tests on H&M's data
# ----------------------------------------------------------------------------------------


def markdown_check_row(tables: Tables) -> ProjectTest:
    """Step 1.3: can a markdown be read from the prices?"""
    step = "1.3"
    lines = markdown_check.pass_lines(tables)
    said_yes = markdown_check.verdict(lines)
    holding = [line.holds for line in lines]
    not_held = [f'"{line.name}"' for line in lines if not line.holds]
    result = f"{sum(holding)} of the {len(lines)} pass lines hold."
    if not_held:
        result += f" Not held: {in_words(not_held)}."
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=FIRST_FINDINGS,
        test="Can a markdown be read from the prices",
        judged_on="All purchases of the two years of the data",
        what_had_to_hold=(
            f"All {in_a_word(len(lines))} pass lines: "
            + in_words([f'"{line.name}"' for line in lines])
            + "."
        ),
        result=result,
        conditions=len(lines),
        conditions_that_hold=sum(holding),
        outcome=outcome_of(said_yes, holding, step),
        verdict=A_MARKDOWN_CAN_BE_READ if said_yes else A_MARKDOWN_CANNOT_BE_READ,
        caution="",
        page=page_of(markdown_page),
    )


def model_row(tables: Tables) -> ProjectTest:
    """Step 2.2: the best model against the better of two simple rules, on the judging weeks."""
    step = "2.2"
    weeks = judging_weeks(tables)
    rule = rule_of_the_judging_weeks(tables)
    conditions = [model_page.finds_more(tables), model_page.wins_enough_weeks(tables)]
    beats = model_page.verdict(tables)
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=WHO_IS_LIKELY_TO_BUY,
        test="The best model against a simple rule",
        judged_on=f"{len(weeks)} judging weeks, {from_to(weeks)}",
        what_had_to_hold=(
            "The best model finds more buyers in its top tenth of the customers than the "
            f"better of two simple rules: over the {len(weeks)} weeks together, and in at "
            f"least {model_page.WEEKS_TO_WIN} of the {len(weeks)} weeks."
        ),
        result=(
            f"The model found {share(share_found(weeks, MODEL))} of the buyers with a score "
            f'in its top tenth, and the rule "{NAME_OF_RULE[rule]}" found '
            f"{share(share_found(weeks, rule))}. The model was ahead in "
            f"{len(model_page.weeks_won(tables))} of the {len(weeks)} weeks."
        ),
        conditions=len(conditions),
        conditions_that_hold=sum(conditions),
        outcome=outcome_of(beats, conditions, step),
        verdict=THE_MODEL_BEATS_THE_RULE if beats else THE_MODEL_DOES_NOT_BEAT_THE_RULE,
        caution="",
        page=page_of(model_page),
    )


def replay_row(tables: Tables) -> ProjectTest:
    """Step 2.3: the same model, replayed week by week on the live weeks."""
    step = "2.3"
    weeks = live_weeks(tables)
    rule = rule_of_the_live_weeks(tables)
    conditions = [replay_page.finds_more(tables), replay_page.wins_enough_weeks(tables)]
    holds_up = replay_page.holds_up(tables)
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=WHO_IS_LIKELY_TO_BUY,
        test="The replay of the model on the live weeks",
        judged_on=f"{len(weeks)} live weeks, {from_to(weeks)}",
        what_had_to_hold=(
            "The model finds more buyers in its top tenth of the customers than the better "
            f"of two simple rules: over the {len(weeks)} live weeks together, and in at "
            f"least {replay_page.WEEKS_TO_WIN} of the {len(weeks)} weeks."
        ),
        result=(
            f"The model found {share(share_of_all_found(weeks, MODEL))} of all buyers in "
            f'its top tenth, and the rule "{NAME_OF_RULE[rule]}" found '
            f"{share(share_of_all_found(weeks, rule))}. The model was ahead in "
            f"{len(replay_page.weeks_won(tables))} of the {len(weeks)} weeks."
        ),
        conditions=len(conditions),
        conditions_that_hold=sum(conditions),
        outcome=outcome_of(holds_up, conditions, step),
        verdict=replay_page.HOLDS_UP if holds_up else replay_page.DID_NOT_HOLD_UP,
        caution="",
        page=page_of(replay_page),
    )


def groups_row(tables: Tables) -> ProjectTest:
    """Step 2B.1: do the customer groups tell the customers apart?"""
    step = "2B.1"
    check = customer_groups.the_check(tables)
    order = in_words(list(customer_groups.ORDER_OF_THE_CHECK))
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=WHO_THE_CUSTOMERS_ARE,
        test="Do the customer groups tell the customers apart",
        judged_on=(
            f"The groups of {day_text(DAY_OF_THE_GROUPS)}, and the {WEEKS_AFTERWARDS} weeks "
            "from that day on"
        ),
        what_had_to_hold=(
            f"The share of customers who buy in the {WEEKS_AFTERWARDS} weeks afterwards "
            f"falls from group to group, in the order {order}."
        ),
        result=f"Bought afterwards: {shares_in_a_row(check.shares)}.",
        conditions=1,
        conditions_that_hold=int(check.holds),
        outcome=outcome_of(check.holds, [check.holds], step),
        verdict=check.verdict,
        caution="",
        page=page_of(groups_page),
    )


def moves_row(tables: Tables) -> ProjectTest:
    """Step 2B.2: is the order of the groups still there a year later?"""
    step = "2B.2"
    check = customer_moves.the_check(tables)
    conditions = [check.gone.holds, check.frequent.holds]
    gone, frequent = check.gone.later_group, check.frequent.later_group
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=WHO_THE_CUSTOMERS_ARE,
        test="Does the order of the customer groups last a year",
        judged_on=(
            f"The groups of {day_text(EARLIER_DAY)} and of {day_text(LATER_DAY)}, a year apart"
        ),
        what_had_to_hold=(
            f"The share of customers who are {gone} a year later rises in the order "
            f"{in_words(list(customer_moves.ORDER_OF_GONE))}. And the share who are "
            f"{frequent} a year later falls in the order "
            f"{in_words(list(customer_moves.ORDER_OF_FREQUENT))}."
        ),
        result=(
            f"{gone} a year later: {shares_in_a_row(check.gone.shares)}. "
            f"{frequent} a year later: {shares_in_a_row(check.frequent.shares)}."
        ),
        conditions=len(conditions),
        conditions_that_hold=sum(conditions),
        outcome=outcome_of(check.holds, conditions, step),
        verdict=check.verdict,
        caution="",
        page=page_of(moves_page),
    )


def in_how_many_weeks(line: discount_score.PassLine) -> str:
    """ "Bought anyway" holds in 12 of the 12 weeks, and what could not be judged."""
    said = f'"{line.name}" holds in {line.weeks_that_hold} of the {line.weeks} weeks.'
    if line.weeks_not_judged:
        said += (
            f" {line.weeks_not_judged} of the weeks could not be judged, because a count is "
            "not shown."
        )
    return said


def score_row(tables: Tables) -> ProjectTest:
    """Step 3.3, first half: the discount score for H&M's customers, and its two pass lines."""
    step = "3.3"
    check = discount_score.the_check(tables)
    weeks = tables["discount_score_weekly"]
    conditions = [line.holds for line in check.lines]
    first, second = check.lines
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=WHO_NEEDS_A_DISCOUNT,
        test="The discount score for H&M's customers",
        judged_on=f"{len(weeks)} live weeks, {from_to(weeks)}",
        what_had_to_hold=(
            f"Each of two pass lines holds in at least {discount_score.WEEKS_NEEDED} of the "
            f'{len(weeks)} weeks. "{first.name}": a smaller share of the customers with a '
            f'yes bought in the week than of all scored customers. "{second.name}": the '
            "customers with a yes who bought paid a reduced price for a larger share of "
            "their pieces than the customers with a no who bought."
        ),
        result=" ".join(in_how_many_weeks(line) for line in check.lines),
        conditions=len(conditions),
        conditions_that_hold=sum(conditions),
        outcome=outcome_of(check.passes, conditions, step),
        verdict=check.verdict,
        caution="",
        page=page_of(score_page),
    )


def hits(row: Row) -> float | None:
    """The share of the buyers who bought at least one product of a list."""
    return part_of(row["customer_weeks_with_a_hit"], row["customer_weeks"])


def simple_lists_row(tables: Tables) -> ProjectTest:
    """Step 4.1: "Buy again" against the best-sellers."""
    step = "4.1"
    check = simple_lists.the_check(tables)
    rows = simple_lists.list_rows(tables)
    weeks = tables["simple_lists_weekly"]
    conditions = [check.more_over_all_weeks, check.ahead_in_enough_weeks]
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=WHAT_TO_SHOW,
        test="Buy again against the best-sellers",
        judged_on=f"{check.weeks} weeks before the live weeks, {from_to(weeks)}",
        what_had_to_hold=(
            f'More buyers bought at least one product of their "{BUY_AGAIN}" list than of '
            f"the best-seller list: over the {check.weeks} weeks together, and in at least "
            f"{simple_lists.WEEKS_TO_BE_AHEAD} of the {check.weeks} weeks."
        ),
        result=(
            f"{as_share(hits(rows[BUY_AGAIN]))} of the buyers bought a product of their "
            f'"{BUY_AGAIN}" list, and {as_share(hits(rows[BEST_SELLERS]))} one of the '
            f'best-seller list. "{BUY_AGAIN}" was ahead in {check.weeks_buy_again_ahead} of '
            f"the {check.weeks} weeks."
        ),
        conditions=len(conditions),
        conditions_that_hold=sum(conditions),
        outcome=outcome_of(check.holds, conditions, step),
        verdict=check.verdict,
        caution="",
        page=page_of(lists_page),
    )


def ranked_list_row(
    step: str,
    test: str,
    weeks_in_words: str,
    check: ranked_lists.RankedCheck | judged_lists.JudgedCheck,
    weeks_to_win: int,
    rows: dict[str, Row],
    page: str,
) -> ProjectTest:
    """Steps 4.2 and 4.3: the ranked list against the list to beat, on some weeks."""
    to_beat = THE_LIST_TO_BEAT[check.list_to_beat]
    conditions = [check.more_over_all_weeks, check.ahead_in_enough_weeks]
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=WHAT_TO_SHOW,
        test=test,
        judged_on=weeks_in_words,
        what_had_to_hold=(
            f"More buyers bought at least one product of their ranked list than of {to_beat}, "
            f"which is the list to beat: over the {check.weeks} weeks together, and in at "
            f"least {weeks_to_win} of the {check.weeks} weeks."
        ),
        result=(
            f"{as_share(hits(rows[ranked_lists.RANKED_LIST]))} of the buyers bought a "
            f"product of their ranked list, and {as_share(hits(rows[check.list_to_beat]))} "
            f"one of {to_beat}. The ranked list was ahead in {check.weeks_ranked_ahead} of "
            f"the {check.weeks} weeks."
        ),
        conditions=len(conditions),
        conditions_that_hold=sum(conditions),
        outcome=outcome_of(check.holds, conditions, step),
        verdict=check.verdict,
        caution="",
        page=page,
    )


def first_look_row(tables: Tables) -> ProjectTest:
    """Step 4.2: a first look at the ranked list, on weeks that were not unseen."""
    check = ranked_lists.the_check(tables)
    weeks = tables["ranked_lists_weekly"]
    return ranked_list_row(
        "4.2",
        "The ranked list against the list to beat, a first look",
        f"{check.weeks} judging weeks, {from_to(weeks)}. The two simple lists had been tried "
        "on these weeks before",
        check,
        ranked_lists.WEEKS_TO_WIN,
        ranked_lists.list_rows(tables),
        page_of(ranked_page),
    )


def judged_row(tables: Tables) -> ProjectTest:
    """Step 4.3: the judgement of the ranked list, on the live weeks."""
    check = judged_lists.the_check(tables)
    weeks = tables["judged_lists_weekly"]
    return ranked_list_row(
        "4.3",
        "The ranked list against the list to beat, on the live weeks",
        f"{check.weeks} live weeks, {from_to(weeks)}",
        check,
        judged_lists.WEEKS_TO_WIN,
        judged_lists.list_rows(tables),
        page_of(judged_page),
    )


def tests_on_h_and_m(tables: Tables) -> list[ProjectTest]:
    """The nine tests on H&M's data, in the order of the steps."""
    rows = [
        markdown_check_row(tables),
        model_row(tables),
        replay_row(tables),
        groups_row(tables),
        moves_row(tables),
        score_row(tables),
        simple_lists_row(tables),
        first_look_row(tables),
        judged_row(tables),
    ]
    return sorted(rows, key=lambda row: row.test_order)


# ----------------------------------------------------------------------------------------
# The two tests on another shop's data
# ----------------------------------------------------------------------------------------


def caution_of_the_voucher_test(tables: Tables, check: voucher_readout.VoucherCheck) -> str:
    """The caution of the voucher test in two sentences, or nothing.

    The page of step 3.1 decides when a caution is written (voucher_page.is_cautioned): the
    two groups count as alike, and a fact lies further from zero than chance leaves even the
    furthest fact. This is the same caution, shorter, with the three readings that the
    page names.
    """
    if not voucher_page.is_cautioned(tables, check):
        return ""
    far = voucher_page.far_from_zero(tables)
    one = len(far) == 1
    return (
        f"{in_a_word(len(far)).capitalize()} of the {check.balance.compared} compared facts "
        f"{'differs' if one else 'differ'} between the two groups by more than chance "
        "explains, if every row of the file is a customer of its own. Three readings are "
        "left, and the files cannot tell them apart: such a fact was measured after the "
        "vouchers went out, or the two groups are not what chance alone gives, or one "
        "customer stands in many rows."
    )


def voucher_row(tables: Tables) -> ProjectTest:
    """Step 3.1: the read-out of the voucher test that another shop published."""
    step = STEP_OF_THE_VOUCHER_TEST
    check = voucher_readout.the_check(tables)
    balance, effect = check.balance, check.effect
    alike = voucher_page.is_alike(check)
    raised = check.verdict == voucher_readout.RAISED
    above_zero = alike and effect.is_known and effect.lowest > 0
    conditions = [alike, above_zero]
    if effect.is_known and balance.largest is not None:
        result = (
            f"{as_share(effect.share_with_voucher, 2)} of the customers with a voucher "
            f"responded, and {as_share(effect.share_without_voucher, 2)} of those without "
            f"one. The difference is {points(effect.difference)} percentage points, and its "
            f"{voucher_readout.CONFIDENCE} percent range runs from {points(effect.lowest)} to "
            f"{points(effect.highest)}. The largest standardised difference of a fact is "
            f"{small(abs(balance.largest))}."
        )
    else:
        result = "The tables do not show the figures that the read-out needs."
    caution = caution_of_the_voucher_test(tables, check) if raised else ""
    outcome = outcome_of(raised, conditions, step)
    if outcome == PASSED and caution:
        outcome = PASSED_WITH_A_CAUTION
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=WHO_NEEDS_A_DISCOUNT,
        test="The voucher test of another shop",
        judged_on=(
            "The random part of a voucher test of the online shop Lazada, published with "
            "the paper DESCN (KDD 2022). It is not H&M's data"
        ),
        what_had_to_hold=(
            "First the two groups of the test are alike: no fact differs by more than "
            f"{voucher_readout.BALANCE_LINE} in its standardised difference. Then the whole "
            f"{voucher_readout.CONFIDENCE} percent range of the difference in the response "
            "lies above zero."
        ),
        result=result,
        conditions=len(conditions),
        conditions_that_hold=sum(conditions),
        outcome=outcome,
        verdict=check.verdict,
        caution=caution,
        page=page_of(voucher_page),
    )


def in_plain_points(*differences: float | None) -> list[str]:
    """Some differences in percentage points, as the page of step 3.2 writes them, in plain
    characters.

    The page writes a real minus sign. A file that goes into a warehouse holds plain
    characters only, so a difference below zero reads "minus 0.27" here.
    """
    return [
        figure.replace(voucher_page.MINUS, "minus ")
        for figure in voucher_rule_page.points_of(*differences)
    ]


def simple_order_next_to_the_rule(tables: Tables) -> str:
    """Where the simple order by who responds stands next to the rule, in one sentence.

    The simple order decides nothing. The page of step 3.2 sets the two side by side
    (voucher_rule_page.simple_against_the_rule), and wherever the rule is shown, a reader
    has to learn how the simple order came out. Nothing is said where a figure is missing.
    """
    by_rule = voucher_rule.checks(tables)
    rule = by_rule[voucher_rule.THE_RULE]
    simple = by_rule[voucher_rule_page.THE_SIMPLE_ORDER]
    if not rule.is_known or not simple.is_known:
        return ""
    of_the_rule, of_the_simple = in_plain_points(rule.difference, simple.difference)
    if simple.difference > rule.difference:
        came_out = "came out ahead of the rule"
    elif simple.difference < rule.difference:
        came_out = "came out behind the rule"
    else:
        came_out = "came out level with the rule"
    name = voucher_rule_page.name_of(voucher_rule_page.THE_SIMPLE_ORDER)
    return (
        f" The simple order {name}, which decides nothing, {came_out}: {of_the_simple} "
        f"against {of_the_rule} percentage points."
    )


def caution_of_the_voucher_rule(check: voucher_rule.RuleCheck) -> str:
    """The caution of the rule for vouchers in two sentences, or nothing.

    The page of step 3.2 writes a caution if the answer of the rule hangs together with who
    got a voucher by more than chance gives, though by less than the line of the check
    (RuleCheck.needs_a_caution). This is the same caution, shorter.

    Where the rule passed, the caution stands in the column of the cautions, and the outcome
    is "passed with a caution". A test that did not pass has no caution in this table. Its
    figures are less sure all the same, so there the row says it with what came out.
    """
    if not check.needs_a_caution:
        return ""
    return (
        "The share of customers with a yes differs between the customers with a voucher and "
        "those without one by more than chance gives, though by less than the line of the "
        "check. So the answer of the rule hangs together with who got a voucher, and the "
        "figures of the test are less sure for it."
    )


def rule_row(tables: Tables) -> ProjectTest:
    """Step 3.2: a yes or no rule for vouchers, tried on the customers of the voucher test."""
    step = STEP_OF_THE_VOUCHER_RULE
    check = voucher_rule.the_check(tables)
    found = check.verdict == voucher_rule.FINDS
    above_zero = check.alike and check.lowest > 0
    conditions = [check.alike, above_zero]
    effects = (check.difference_with_a_yes, check.difference_with_a_no)
    if check.is_known and None not in effects:
        with_a_yes, with_a_no, gap, lowest, highest = in_plain_points(
            *effects, abs(check.difference), check.lowest, check.highest
        )
        result = (
            f"Among the customers with a yes the voucher made a difference of {with_a_yes} "
            f"percentage points, and among those with a no {with_a_no}. So a voucher did "
            f"{gap} percentage points {'less' if check.difference < 0 else 'more'} with a "
            f"yes than with a no, and the {voucher_readout.CONFIDENCE} percent range of that "
            f"gap runs from {lowest} to {highest}. The standardised difference of the shares "
            f"with a yes is {small(abs(check.standardised_difference))}."
        )
        if check.needs_a_caution and not found:
            result += (
                " Those two shares differ by more than chance gives, so the figures of the "
                "test are less sure."
            )
        result += simple_order_next_to_the_rule(tables)
    else:
        result = "The tables do not show the figures that the check needs."
    caution = caution_of_the_voucher_rule(check) if found else ""
    outcome = outcome_of(found, conditions, step)
    if outcome == PASSED and caution:
        outcome = PASSED_WITH_A_CAUTION
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=WHO_NEEDS_A_DISCOUNT,
        test="A yes or no rule for vouchers, on another shop's customers",
        judged_on=(
            "The customers of the random part of the voucher test of the online shop "
            "Lazada, published with the paper DESCN (KDD 2022). Every customer was scored by "
            "models that had learned from other customers only. It is not H&M's data"
        ),
        what_had_to_hold=(
            "First the answer of the rule does not hang together with who got a voucher: "
            "the shares of customers with a yes, among those with a voucher and among those "
            f"without one, differ by no more than {voucher_rule.BALANCE_LINE} in their "
            "standardised difference. Then a voucher does more for the customers with a yes "
            f"than for those with a no: the whole {voucher_readout.CONFIDENCE} percent range "
            "of that gap lies above zero."
        ),
        result=result,
        conditions=len(conditions),
        conditions_that_hold=sum(conditions),
        outcome=outcome,
        verdict=check.verdict,
        caution=caution,
        page=page_of(voucher_rule_page),
    )


def test_on_the_voucher_shop(tables: Tables) -> list[ProjectTest]:
    """The two tests on the data of another shop, in the order of the steps."""
    rows = [voucher_row(tables), rule_row(tables)]
    return sorted(rows, key=lambda row: row.test_order)


# ----------------------------------------------------------------------------------------
# The test of the ask-the-data assistant
# ----------------------------------------------------------------------------------------

# The share of right answers that the assistant needs, in words, by the fraction that the
# scoring of the test holds.
A_FRACTION_IN_WORDS = {(1, 2): "half", (2, 3): "two thirds", (3, 4): "three quarters"}


def assistant_row(outcome: Mapping[str, object]) -> ProjectTest:
    """Step 6.3: the ask-the-data assistant against a look-up without a model.

    `outcome` is the saved outcome of the test of the models, as retail.assistant.judged
    writes it from the saved records. The check of that step is score.Check, and the saved
    verdict has to be the one that the check gives for the saved counts. The row says
    whether the answers were scored on saved copies of the result tables or in BigQuery.
    """
    step = STEP_OF_THE_ASSISTANT
    try:
        rounds = int(outcome["rounds"])
        check = score_of_the_models.Check(
            int(outcome["questions"]),
            int(outcome["right"]),
            int(outcome["right_of_the_look_up"]),
        )
        model = judged.listed_model(str(outcome["chosen"]))
        verdict = str(outcome["verdict"])
    except (KeyError, TypeError, ValueError, judged.JudgedError):
        raise ProjectTestsError(
            f"Step {step}: the saved outcome of the test of the models is not whole."
        ) from None
    fits = (
        rounds >= 1
        and check.questions >= rounds
        and check.questions % rounds == 0
        and 0 <= check.right <= check.questions
        and 0 <= check.right_of_the_look_up <= check.questions
        and check.verdict == verdict
    )
    if not fits:
        raise ProjectTestsError(
            f"Step {step}: the saved outcome of the test of the models does not fit together."
        )
    needed = score_of_the_models.AT_LEAST
    at_least = A_FRACTION_IN_WORDS.get(needed, f"{needed[0]} in {needed[1]}")
    in_bigquery = outcome.get("scored") == judged.SCORED_IN_BIGQUERY
    conditions = [check.beats_the_look_up, check.answers_enough]
    return ProjectTest(
        test_order=place_of(step),
        step=step,
        part=AUTOMATION_AND_AI,
        test="The ask-the-data assistant against a look-up without a model",
        judged_on=(
            f"{check.questions // rounds} judging questions about the result tables, each "
            f"answered in {rounds} rounds. The answers were scored "
            + ("in BigQuery" if in_bigquery else "on saved copies of the result tables")
        ),
        what_had_to_hold=(
            "The model that the selection questions name gives more right answers to the "
            f"judging questions than a look-up without a model, and at least {at_least} of "
            f"its answers are right, over the {rounds} rounds together."
        ),
        result=(
            f"The selection questions named {model.name} of {model.publisher}. "
            f"{check.right} of its {check.questions} answers to the judging questions were "
            f"right, which is {share(check.right / check.questions)}, and "
            f"{check.right_of_the_look_up} of the {check.questions} answers of the look-up."
        ),
        conditions=len(conditions),
        conditions_that_hold=sum(conditions),
        outcome=outcome_of(check.passed, conditions, step),
        verdict=verdict,
        caution="",
        page=page_of(assistant_page),
    )


def the_assistant(outcome: Mapping[str, object]) -> list[ProjectTest]:
    """The one test that is on no shop's data: the test of the ask-the-data assistant."""
    return [assistant_row(outcome)]


# ----------------------------------------------------------------------------------------
# The two files
# ----------------------------------------------------------------------------------------


def as_seed(rows: Sequence[ProjectTest]) -> str:
    """The rows as the text of a CSV file: a line of column names, then one line per test."""
    if tuple(field.name for field in fields(ProjectTest)) != COLUMNS:
        raise ProjectTestsError("The columns of a row are not the columns of the file.")
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(astuple(row) for row in rows)
    return text.getvalue()


def saved(table_sets: Sequence[TableSet], root: Path = Path()) -> tuple[Tables, str]:
    """Some sets of saved result tables together, and the run that printed them.

    root is the folder of the repository. Without it, the tables are read from the folder
    in which the program was started.
    """
    tables: Tables = {}
    runs = set()
    for table_set in table_sets:
        found, run = saved_answers(table_set, root / table_set.folder)
        tables.update(found)
        runs.add(run)
    if len(runs) != 1:
        raise AnswersError("The saved tables do not come from the same run.")
    return tables, runs.pop()


def saved_outcome_of_the_model_test(root: Path = Path()) -> dict[str, object]:
    """The saved outcome of the test of the models (step 6.3), as code wrote it."""
    return judged.result(root / judged.FOLDER)


def saved_tests(root: Path = Path()) -> tuple[list[ProjectTest], list[ProjectTest], str]:
    """The tests as the saved tables give them today, and the run that printed those tables.

    First the rows of the first file: the nine tests on H&M's data and the test of the
    assistant. Then the two tests on the data of another shop.
    """
    h_and_m, run = saved(SETS_OF_H_AND_M, root)
    voucher_test, run_of_the_voucher_test = saved(SETS_OF_THE_VOUCHER_TEST, root)
    if run != run_of_the_voucher_test:
        raise AnswersError("The saved tables do not come from the same run.")
    first_file = tests_on_h_and_m(h_and_m) + the_assistant(saved_outcome_of_the_model_test(root))
    return first_file, test_on_the_voucher_shop(voucher_test), run


def in_their_order(*tests: Sequence[ProjectTest]) -> list[ProjectTest]:
    """The tests of both tables below each other, in the order of the steps."""
    together = sorted((row for rows in tests for row in rows), key=lambda row: row.test_order)
    if [row.test_order for row in together] != list(range(1, NUMBER_OF_TESTS + 1)):
        raise ProjectTestsError("The two tables together do not hold every test once.")
    return together


def the_two_files(root: Path = Path()) -> dict[Path, str]:
    """Both files as the saved tables give them today, by where each one belongs."""
    first_file, voucher_test, _ = saved_tests(root)
    in_their_order(first_file, voucher_test)
    return {
        SEED_OF_H_AND_M: as_seed(first_file),
        SEED_OF_THE_VOUCHER_TEST: as_seed(voucher_test),
    }


def main() -> int:
    try:
        files = the_two_files()
    except PROBLEMS as problem:
        print(f"Stopped: {problem}")
        return 1
    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print(f"Wrote {path}: {len(text.splitlines()) - 1} rows.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
