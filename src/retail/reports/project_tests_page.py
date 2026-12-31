"""Write the page that sets every test of the project side by side (step 5.2).

    uv run python -m retail.reports.project_tests_page

The page is docs/project_tests.md. It is written from the same rows as the two small tables
that dbt loads into BigQuery for the dashboard: retail.reports.project_tests asks the check
of every step for its verdict, on the saved result tables, and this file turns those rows
into a page. So the page brings no figure and no verdict of its own.

The page was first written for ten tests. The tests of steps 3.2 and 6.3 got their rows
afterwards, and the sentences that count the tests, that name the tests on another shop's
data and that say what is no test were changed with them. docs/decisions.md lists each
change.

Every sentence that depends on an outcome is written for every outcome: a test that passed,
one that failed, one that passed with a caution, and none of a kind at all.
tests/test_project_tests.py writes the page once more and compares, so the page and the
saved tables cannot drift apart. docs/decisions.md, "Step 5.2", has the rules.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

from retail.reports.charts import in_words
from retail.reports.discount_score import LIVE_WEEKS
from retail.reports.findings import REPOSITORY, bullets, holds, table, wrap
from retail.reports.project_tests import (
    COLUMNS,
    FAILED,
    NUMBER_OF_TESTS,
    PASSED,
    PASSED_WITH_A_CAUTION,
    PROBLEMS,
    SEED_OF_H_AND_M,
    SEED_OF_THE_VOUCHER_TEST,
    STEP_OF_THE_ASSISTANT,
    STEPS_ADDED_LATER,
    STEPS_ON_THE_VOUCHER_SHOP,
    ProjectTest,
    in_their_order,
    saved_tests,
)
from retail.reports.voucher_page import PAPER

PAGE = Path("docs/project_tests.md")

# The two tables in BigQuery, named after their files.
TABLE_OF_H_AND_M = SEED_OF_H_AND_M.stem
TABLE_OF_THE_VOUCHER_TEST = SEED_OF_THE_VOUCHER_TEST.stem

# What each column of the two tables holds, in the words of this page. dbt/seeds/seeds.yml
# says the same at greater length, and BigQuery shows those words next to the columns.
WHAT_A_COLUMN_HOLDS = {
    "test_order": "the place of the test among all of them, in the order of the steps",
    "step": "the step of the design that ran the test",
    "part": "the part of the project that the step belongs to",
    "test": "what was tested, in a few words",
    "judged_on": "the weeks, the days, the customers or the questions that the test was judged on",
    "what_had_to_hold": "the rule of the test, as it was written down before the result",
    "result": "what came out, with the shares and the numbers of weeks or of answers of the page",
    "conditions": "how many things had to hold",
    "conditions_that_hold": "how many of them hold",
    "outcome": f'"{PASSED}", "{FAILED}" or "{PASSED_WITH_A_CAUTION}"',
    "verdict": "the verdict in the words of the page of the step",
    "caution": "the caution that goes with the verdict, and nothing where there is none",
    "page": "the page of the step, in the folder docs",
}

# Small numbers as words, for the sentences that count the tests.
WORDS = (
    "no",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
)


def in_a_word(number: int) -> str:
    """A small number as a word: 2 as "two", and 0 as "no"."""
    return WORDS[number] if 0 <= number < len(WORDS) else str(number)


def tests_in_words(number: int) -> str:
    """ "one test" or "three tests"."""
    return f"{in_a_word(number)} {'test' if number == 1 else 'tests'}"


def with_outcome(tests: Sequence[ProjectTest], outcome: str) -> list[ProjectTest]:
    return [row for row in tests if row.outcome == outcome]


def link_to(row: ProjectTest) -> str:
    """The page of a step as a link. The pages lie next to each other in docs."""
    return f"[{row.page}]({row.page})"


def named(row: ProjectTest) -> str:
    """A test as a sentence names it: its number, its name and its step."""
    return f"test {row.test_order}, {lower_first(row.test)} (step {row.step})"


def lower_first(text: str) -> str:
    """The name of a test inside a sentence. A name that starts with a name keeps its capital."""
    first, _, rest = text.partition(" ")
    return text if first in ("Buy",) else f"{first.lower()} {rest}".strip()


def conditions_in_words(row: ProjectTest) -> str:
    """ "2 of the 4 conditions hold", in the words that fit the numbers."""
    if row.conditions == 1:
        return f"The one condition {'holds' if row.conditions_that_hold else 'does not hold'}."
    if row.conditions_that_hold == row.conditions:
        every = "Both" if row.conditions == 2 else f"All {in_a_word(row.conditions)}"
        return f"{every} conditions hold."
    return (
        f"{in_a_word(row.conditions_that_hold).capitalize()} of the "
        f"{in_a_word(row.conditions)} conditions "
        f"{'holds' if row.conditions_that_hold == 1 else 'hold'}."
    )


def on_the_voucher_shop(tests: Sequence[ProjectTest]) -> list[ProjectTest]:
    """The tests on the data of another shop: the voucher test, and the rule made from it."""
    return [row for row in tests if row.step in STEPS_ON_THE_VOUCHER_SHOP]


def of_the_assistant(tests: Sequence[ProjectTest]) -> list[ProjectTest]:
    """The test that is on no shop's data: the one of the ask-the-data assistant."""
    return [row for row in tests if row.step == STEP_OF_THE_ASSISTANT]


def check_the_rows(tests: Sequence[ProjectTest]) -> None:
    """The page is written only from rows that are whole: every test once, in its order."""
    holds(
        [row.test_order for row in tests] == list(range(1, NUMBER_OF_TESTS + 1)),
        f"The page shows all {NUMBER_OF_TESTS} tests, each once and in the order of the steps.",
    )
    holds(
        sorted(row.step for row in on_the_voucher_shop(tests)) == sorted(STEPS_ON_THE_VOUCHER_SHOP),
        "Two of the tests are on the data of another shop: the voucher test, and the yes or "
        "no rule that was made from it.",
    )
    holds(
        len(of_the_assistant(tests)) == 1,
        "One of the tests is the test of the ask-the-data assistant.",
    )
    holds(
        len({row.page for row in tests}) == len(tests),
        "Every test has a page of its own.",
    )


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def counted(tests: Sequence[ProjectTest]) -> str:
    """ "Seven tests passed, one passed with a caution and two failed." """
    passed = len(with_outcome(tests, PASSED))
    cautioned = len(with_outcome(tests, PASSED_WITH_A_CAUTION))
    failed = len(with_outcome(tests, FAILED))
    if not failed:
        with_a_caution = f", {in_a_word(cautioned)} of them with a caution" if cautioned else ""
        return f"All {in_a_word(len(tests))} tests passed{with_a_caution}."
    if failed == len(tests):
        return f"All {in_a_word(len(tests))} tests failed."
    parts = [f"{tests_in_words(passed)} passed"] if passed else []
    if cautioned:
        parts.append(f"{in_a_word(cautioned)} passed with a caution")
    parts.append(f"{in_a_word(failed)} failed")
    return f"{in_words(parts).capitalize()}."


def in_short(tests: Sequence[ProjectTest]) -> str:
    failed = with_outcome(tests, FAILED)
    cautioned = with_outcome(tests, PASSED_WITH_A_CAUTION)
    items = [
        f"**The project put {in_a_word(len(tests))} questions to a test.** {counted(tests)} "
        "Each rule was written down before its result was known, and the verdict of each "
        "test is the verdict of its own page: this page only sets them side by side."
    ]
    items += [
        f"**Failed: {named(row)}.** {row.result} The verdict of its page: "
        f'"{row.verdict}". {link_to(row)} has the figures.'
        for row in failed
    ]
    if not failed:
        items.append(
            "**No test failed.** That is the outcome of these rules on this data, and no "
            "proof that nothing could have failed: the page of each step says what its "
            "test cannot say."
        )
    items += [
        f"**Passed with a caution: {named(row)}.** {row.result} And the caution that goes "
        f"with it: {lower_first(row.caution)}"
        for row in cautioned
    ]
    items.append(
        "**A test that failed is shown like one that passed.** The table holds every test "
        "that had a rule set in advance, and leaves none out because of how it ended. A "
        "test that failed is a result as well: it says that something does not hold, and "
        "the steps after it had to know that."
    )
    items.append(
        "**The final list has no row.** Nothing about its week can be checked, so it has no "
        "test and no verdict ([final_list.md](final_list.md)). What speaks for it are three "
        "of the tests below: the replay of step 2.3, the judgement of the ranked list of "
        "step 4.3, and the test of the discount score of step 3.3."
    )
    return bullets(items)


def the_table(tests: Sequence[ProjectTest]) -> str:
    header = ["No.", "Step", "Part of the project", "Test", "Outcome", "Holds", "Page of the step"]
    rows = [
        [
            str(row.test_order),
            row.step,
            row.part,
            row.test,
            f"**{row.outcome}**",
            f"{row.conditions_that_hold} of {row.conditions}",
            link_to(row),
        ]
        for row in tests
    ]
    return "\n\n".join(
        [
            table(header, rows, words=len(header)),
            wrap(
                '"Holds" says how many of the things that had to hold do hold. A test passes '
                "only if all of them hold. The words of the three outcomes: "
                f'"{PASSED}" means that everything held that had to hold. "{FAILED}" means '
                f'that something did not. "{PASSED_WITH_A_CAUTION}" is a pass whose own page '
                "carries a caution about the result, which stands below with the test."
            ),
        ]
    )


def one_test(row: ProjectTest) -> str:
    """Everything the table holds about one test, under a heading of its own."""
    items = [
        f"**Part of the project:** {row.part}.",
        f"**Judged on:** {row.judged_on}.",
        f"**What had to hold:** {row.what_had_to_hold}",
        f"**What came out:** {row.result}",
        f"**Outcome:** {row.outcome}. {conditions_in_words(row)} The verdict of the page: "
        f'"{row.verdict}".',
    ]
    if row.caution:
        items.append(f"**The caution:** {row.caution}")
    items.append(f"**The page of the step:** {link_to(row)}.")
    return "\n\n".join([f"### {row.test_order}. {row.test} (step {row.step})", bullets(items)])


def test_by_test(tests: Sequence[ProjectTest]) -> str:
    return "\n\n".join(one_test(row) for row in tests)


def no_tests() -> str:
    return bullets(
        [
            "**The final list of step 5.1.** The data ends on the day before the week of the "
            "list, so nothing on it can be set against what customers did. Its page says "
            "how far the tests of earlier weeks reach ([final_list.md](final_list.md)).",
            "**The ten business questions of step 1.2 and the target of step 2.1.** They "
            "describe the data: nothing had to hold, so nothing could fail "
            "([findings.md](findings.md), [target_and_features.md](target_and_features.md)).",
            "**What a page shows without a line.** Several pages hold read-outs that decide "
            'nothing, and say so: the second question of step 4.3, whether "Buy again" is '
            'still ahead of the best-sellers on the live weeks, the simple rule "part 2 '
            'alone" next to the discount score, and the look at how much is known about the '
            "customers with a yes.",
            "**The design of a test and the weekly brief.** The second half of step 3.3 is a "
            "design on paper: the project runs no test, so nothing was judged "
            "([retailer_test.md](retailer_test.md)). The trial of the weekly brief of step "
            "6.2 has no pass line and no verdict: it shows what a small model wrote for each "
            "week of the replay, and a reading by hand that decides nothing "
            "([weekly_brief.md](weekly_brief.md)).",
        ]
    )


def cannot_say(tests: Sequence[ProjectTest]) -> str:
    voucher_tests = in_words([str(row.test_order) for row in on_the_voucher_shop(tests)])
    assistant = of_the_assistant(tests)[0]
    return bullets(
        [
            "**A pass is the pass of a rule, and no proof that something works in a shop.** "
            "The tests on H&M's data look back at purchases that were made anyway. Nobody "
            "was shown a list of products and nobody was offered a discount, so no test on "
            "that data measures what a list or a discount changes. The project sends "
            "nothing to anybody.",
            "**Each test has limits that only its own page lists.** A row of this page is a "
            "summary. Before a verdict is used, read the part of its page that says what the "
            "test cannot say.",
            f"**Three tests share the same weeks.** The tests of steps 2.3, 3.3 and 4.3 were "
            f"judged on the same {LIVE_WEEKS} live weeks, one summer of a year that was no "
            "ordinary one. They are three looks at one stretch of time, and not three "
            "independent confirmations.",
            f"**Tests {voucher_tests} are not about H&M's customers.** Both are on the data "
            f"of another shop, published with the paper [DESCN]({PAPER}) (KDD 2022): the "
            "voucher test, and the yes or no rule that was made from it and judged on its "
            "customers. They show that the method can be checked on a real test with a "
            "draw, and say nothing about how H&M's customers answer a discount.",
            f"**Test {assistant.test_order} is a test of a tool, on questions that its "
            "builder wrote.** It is on no shop's data: it counts right answers to questions "
            "about the result tables, and a few of those questions are about the result "
            "tables of the voucher shop. An answer of the assistant can be wrong, so every "
            "answer shows its query. The look-up without a model is a low bar, the models "
            "are small ones, and a larger hosted model was not tried.",
            "**The number of tests that passed is no score of the project.** The tests ask "
            "different things, and some depend on others: the ranked list was looked at "
            "first on weeks that were not unseen, and then judged on the live weeks. Count "
            "them to find your way, not to grade the work.",
        ]
    )


def the_two_tables(tests: Sequence[ProjectTest]) -> str:
    voucher_tests = on_the_voucher_shop(tests)
    apart = [row.step for row in voucher_tests + of_the_assistant(tests)]
    on_h_and_m = [row for row in tests if row.step not in apart]
    columns = [[f"`{name}`", WHAT_A_COLUMN_HOLDS[name]] for name in COLUMNS]
    return "\n\n".join(
        [
            wrap(
                "The dashboard reads tables and no pages, so the same rows are in BigQuery, "
                f"in the dataset `reporting`. `{TABLE_OF_H_AND_M}` holds the "
                f"{in_a_word(len(on_h_and_m))} tests on H&M's data and the test of the "
                "ask-the-data assistant, which is on no shop's data, and "
                f"`{TABLE_OF_THE_VOUCHER_TEST}` the {in_a_word(len(voucher_tests))} tests on "
                "the data of another shop. "
                "They are two tables because the voucher test is another company's data, "
                "which this project keeps apart from H&M's data everywhere. Both have the "
                "same columns, and the numbers of the tests run through both, so a page of "
                "the dashboard can set the rows of the two below each other."
            ),
            table(["Column", "What it holds"], columns, words=2),
            wrap(
                "The sentences in the tables hold shares, numbers of weeks and numbers of "
                "answers of a model, never a count "
                "of customers. On a build from a tenth of the customers the two tables hold "
                "the same rows as on a full build: they are loaded from two files, and not "
                "worked out from the data of that build."
            ),
        ]
    )


def can_change() -> str:
    return bullets(
        [
            "What counts as a test. Here it is a question whose rule was written down before "
            "its result, and whose verdict a check in code decides.",
            f'The three outcomes and their words, and whether "{PASSED_WITH_A_CAUTION}" is '
            "an outcome of its own.",
            "The order of the tests, the names of the parts, and the words of every sentence.",
            "Whether the two tests on the data of the voucher shop are shown next to the "
            "tests on H&M's data at all, and in which of the two tables the test of the "
            "assistant stands.",
        ]
    )


def how_made(run: str) -> str:
    return bullets(
        [
            "Every step has a check of its own, in the code of that step, which reads the "
            "result tables and gives the verdict. `src/retail/reports/project_tests.py` asks "
            "each of those checks for its verdict, on the saved result tables, and writes "
            "one row for each test. It decides nothing itself.",
            "The check of the assistant is the one that reads no result table. Its row is "
            "written from the saved outcome of the test of the models, "
            "[result.json](../reports/model_test/result.json), which code works out from "
            "the saved records of that test.",
            f"The rows go into two files, [{SEED_OF_H_AND_M.name}]"
            f"(../{SEED_OF_H_AND_M.as_posix()}) and [{SEED_OF_THE_VOUCHER_TEST.name}]"
            f"(../{SEED_OF_THE_VOUCHER_TEST.as_posix()}), and dbt loads each into the dataset "
            '`reporting` as it is. The job "Load the table of tests" does that alone, and '
            "every build does it as well.",
            "Checks run on the two tables whenever they are loaded: every test is there "
            "once, at its place, the outcome follows from the conditions, and a caution "
            "stands next to its outcome only.",
            "A test makes sure that the two files and this page are exactly what the code "
            "writes from the saved tables, and that each verdict is the verdict of the page "
            "of its step ([tests/test_project_tests.py](../tests/test_project_tests.py)). So "
            "after a new print with another result that test fails until the files and the "
            "page are written again.",
            f"The saved tables were printed by [this run]({REPOSITORY}/actions/runs/{run}).",
            "`uv run python -m retail.reports.project_tests` writes the two files, and `uv "
            "run python -m retail.reports.project_tests_page` writes this page.",
            "The table held ten tests when it was built, on 29 Dec 2026. The rows of steps "
            f"{in_words(list(STEPS_ADDED_LATER))} were added afterwards, as its rules had "
            "foreseen for a later step that brings a test. [decisions.md](decisions.md) says "
            "when, and which sentences of this page were changed with the two rows.",
        ]
    )


def render(tests: Sequence[ProjectTest], run: str) -> str:
    """The whole page as text, from the rows of all tests in their order."""
    check_the_rows(tests)
    blocks = [
        "# Every test of the project, and what came out",
        "<!-- This page is written by src/retail/reports/project_tests_page.py from the "
        "saved\n     result tables. Change that file and run it again. Do not change this "
        "page by hand. -->",
        wrap(
            "For a fashion retailer, this project asks three questions: who is likely to "
            "buy, what to show them, and who really needs a discount. On the way it put "
            f"{in_a_word(len(tests))} questions to a test: a rule was written down, and only "
            "then was the result looked at. Each of those tests has a page of its own. This "
            "page is step 5.2. It sets them side by side: what had to hold, what came out, "
            "and whether the test passed."
        ),
        wrap(
            "**This page brings no result of its own.** Every verdict on it was reached on "
            "the page of its step, by the check of that step, and code copies it from there. "
            "The same rows are in BigQuery as two small tables, for the page of the "
            "dashboard that shows what was tested."
        ),
        wrap(
            "It is a personal project on the data that H&M published for a competition on "
            "Kaggle, and H&M has no part in it. Two of the tests are not on H&M's data: the "
            "voucher test of another shop and the yes or no rule that was made from it, "
            "which are kept apart from H&M's data here as everywhere else. And one test is "
            "on no shop's data: the test of the ask-the-data assistant, which is judged on "
            "questions about the result tables."
        ),
        "## In short",
        in_short(tests),
        f"## The {in_a_word(len(tests))} tests",
        the_table(tests),
        "## Test by test",
        test_by_test(tests),
        "## What is no test",
        no_tests(),
        "## What this page cannot say",
        cannot_say(tests),
        "## The two tables in BigQuery",
        the_two_tables(tests),
        "## What the owner of the project can change",
        can_change(),
        "## How this page is made",
        how_made(run),
    ]
    return "\n\n".join(blocks) + "\n"


def main() -> int:
    try:
        h_and_m, voucher_test, run = saved_tests()
        page = render(in_their_order(h_and_m, voucher_test), run)
    except PROBLEMS as problem:
        print(f"Stopped: {problem}")
        return 1
    PAGE.write_text(page, encoding="utf-8")
    print(f"Wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
