"""The case study at the top of the front page is typed by hand.

Stage 7 put a short case study into README.md: the problem, what was built, one table with
every question that was put to a test, what did not work, and how the project was built. A
figure that is typed by hand can be wrong. So these tests compare the part with what code
wrote: every verdict with the table of the tests, every figure with the page of its step,
and the count of the tests with the rows of the table itself.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
FRONT_PAGE = ROOT / "README.md"
HEADING = "## The case in short"
# Every number of a cell: 12, 34.2%, 0.37, 992,532.
NUMBER = re.compile(r"[0-9]+(?:[.,][0-9]+)*%?")
# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
LINK = re.compile(r"\]\((docs/[a-z_]+\.md)#[a-z-]+\)")
# The steps of the table, in the order of the three questions of the project.
STEPS = ("1.3", "2.2", "2.3", "2B.1", "2B.2", "4.1", "4.2", "4.3", "3.1", "3.2", "3.3", "6.3")
# The two tests whose row in the table of the tests follows in January 2027.
ROW_STILL_TO_COME = ("3.2", "6.3")
IN_WORDS = {1: "one", 3: "three", 8: "eight", 12: "twelve"}


def in_one_line(text: str) -> str:
    return " ".join(text.split())


def the_case() -> str:
    """The case study: from its heading to the next heading of the front page."""
    text = FRONT_PAGE.read_text(encoding="utf-8")
    assert text.count(f"\n{HEADING}\n") == 1
    return text.split(f"\n{HEADING}\n")[1].split("\n## ")[0]


def rows_of_the_table() -> list[dict[str, str]]:
    """The rows of the one table of the case study, by the names of its columns."""
    lines = [line for line in the_case().splitlines() if line.startswith("|")]
    names = [cell.strip() for cell in lines[0].strip("|").split("|")]
    assert names == ["Step", "Question", "What came out", "Verdict"]
    assert set(lines[1].replace("|", "").split()) == {"---"}
    rows = []
    for line in lines[2:]:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        assert len(cells) == len(names), line
        rows.append(dict(zip(names, cells, strict=True)))
    return rows


def the_table_of_the_tests() -> dict[str, dict[str, str]]:
    """The rows that code wrote for the dashboard, by step. Each file is read by itself."""
    found = {}
    for name in ("project_tests.csv", "project_tests_voucher.csv"):
        with (ROOT / "dbt" / "seeds" / name).open(newline="", encoding="utf-8") as file:
            for row in csv.DictReader(file):
                found[row["step"]] = row
    return found


def outcome_of(verdict: str) -> str:
    """The bold words that a verdict starts with, in small letters."""
    found = re.match(r"\*\*([A-Za-z ]+)\*\*", verdict)
    assert found, verdict
    return found.group(1).lower()


def test_the_table_has_one_row_for_each_test_in_the_order_of_the_three_questions():
    assert tuple(row["Step"] for row in rows_of_the_table()) == STEPS


def test_every_verdict_is_the_outcome_that_the_table_of_the_tests_holds():
    written_by_code = the_table_of_the_tests()
    rows = {row["Step"]: row for row in rows_of_the_table()}

    assert set(STEPS) - set(written_by_code) == set(ROW_STILL_TO_COME)
    for step, test in written_by_code.items():
        assert outcome_of(rows[step]["Verdict"]) == test["outcome"], step
        assert LINK.findall(rows[step]["Question"]) == [f"docs/{test['page']}"], step


def test_every_number_of_a_row_is_one_that_code_wrote_for_that_test():
    written_by_code = the_table_of_the_tests()

    for row in rows_of_the_table():
        if row["Step"] in ROW_STILL_TO_COME:
            continue
        test = written_by_code[row["Step"]]
        known = set(NUMBER.findall(test["result"] + " " + test["what_had_to_hold"]))
        typed = set(NUMBER.findall(row["What came out"]))
        assert typed, row["Step"]
        assert sorted(typed - known) == [], row["Step"]


def test_every_figure_of_a_row_stands_on_the_page_that_the_row_leads_to():
    for row in rows_of_the_table():
        (page,) = LINK.findall(row["Question"])
        on_the_page = (ROOT / page).read_text(encoding="utf-8")
        for number in NUMBER.findall(row["What came out"]):
            if "%" in number or "." in number or "," in number:
                assert number in on_the_page, (row["Step"], number)


def test_the_rule_for_vouchers_has_the_verdict_of_its_page():
    row = {row["Step"]: row for row in rows_of_the_table()}["3.2"]
    page = in_one_line((ROOT / "docs" / "voucher_rule.md").read_text(encoding="utf-8"))
    front_page = in_one_line(FRONT_PAGE.read_text(encoding="utf-8"))

    assert "- **The test cannot tell the rule from a random choice.**" in page
    assert row["Verdict"] == "**Failed**: the test cannot tell the rule from a random choice"
    # Only "The rule finds the customers for whom a voucher does more" counts as passed.
    assert "By the rule that was set in advance it counts as failed." in front_page
    assert "0.07 percentage points" in page
    assert "−0.27 to 0.41" in page
    assert "−0.27 to 0.41 that holds zero" in row["What came out"]


def test_the_assistant_has_the_outcome_of_its_saved_test():
    row = {row["Step"]: row for row in rows_of_the_table()}["6.3"]
    outcome = json.loads(
        (ROOT / "reports" / "model_test" / "result.json").read_text(encoding="utf-8")
    )

    assert outcome["verdict"] == "The assistant passes its test"
    assert row["What came out"] == (
        f"{outcome['right']} right answers of {outcome['questions']}, "
        f"against {outcome['right_of_the_look_up']} for a look-up without a model"
    )
    assert outcome_of(row["Verdict"]) == "passed"
    # The scores were worked out on saved copies of the tables, and the row has to say so.
    assert "on saved copies of the tables" in row["Verdict"]
    assert "BigQuery has the last word in January 2027" in row["Verdict"]


def test_the_count_of_the_tests_is_the_count_of_the_rows():
    outcomes = [outcome_of(row["Verdict"]) for row in rows_of_the_table()]
    passed = outcomes.count("passed")
    with_a_caution = outcomes.count("passed with a caution")
    failed = outcomes.count("failed")

    assert passed + with_a_caution + failed == len(outcomes) == len(STEPS)
    assert (
        f"Of these {IN_WORDS[len(outcomes)]} tests, {IN_WORDS[passed]} passed, "
        f"{IN_WORDS[with_a_caution]} passed with a caution and {IN_WORDS[failed]} failed."
    ) in in_one_line(the_case())
    assert "That count is no score" in in_one_line(the_case())


def test_every_figure_outside_the_table_stands_on_a_page_that_code_writes():
    outside = "\n".join(line for line in the_case().splitlines() if not line.startswith("|"))
    pages = ("model_comparison.md", "judged_lists.md", "final_list.md")
    written_by_code = set()
    for page in pages:
        written_by_code |= set(FIGURE.findall((ROOT / "docs" / page).read_text(encoding="utf-8")))

    figures = set(FIGURE.findall(outside))

    assert figures == {"34.2%", "33.0%", "88.2%", "992,532"}
    assert sorted(figures - written_by_code) == []


def test_the_two_rounded_counts_follow_from_the_counts_of_the_raw_data():
    said = in_one_line(the_case())
    raw_data = (ROOT / "docs" / "raw_data.md").read_text(encoding="utf-8")
    purchases, customers = 31_788_324, 1_371_980

    assert f"{purchases:,}" in raw_data
    assert f"{customers:,}" in raw_data
    assert f"{purchases / 1_000_000:.1f} million purchases" in said
    assert f"{customers / 1_000_000:.2f} million customers" in said


def test_the_number_of_checks_is_the_one_that_the_page_of_the_result_tables_names():
    assert "855 in all" in (ROOT / "docs" / "result_tables.md").read_text(encoding="utf-8")
    assert "with 855 automatic checks" in in_one_line(the_case())


def test_the_case_says_what_the_project_cannot_say():
    said = in_one_line(the_case())

    for sentence in (
        "Nobody was shown a list and nobody was offered a discount.",
        "a hit is not an effect",
        "nothing in H&M's data can show that a discount works",
        "The project itself runs no test and sends nothing to anybody.",
        "it proves a method and says nothing about H&M's",
        "Lazada (the paper DESCN, KDD 2022)",
        "keeps them apart from H&M's data",
        "The score was not changed afterwards to make it pass.",
        "never as a finding that a discount is needed",
        "a simple order of the customers by who responds at all came out ahead of it",
    ):
        assert sentence in said, sentence
    # The discount answer is a yes or a no: the case names no size of a discount.
    assert "percent off" not in said
    for sign in ("$", "€", "£"):
        assert sign not in said


def test_the_case_says_who_did_what():
    said = in_one_line(the_case())

    for sentence in (
        "The owner of this repository set the goal, chose the data and the tools",
        "An AI coding assistant, Claude, wrote the code, the SQL and the pages",
        "Each of those is recorded as Claude's, with the note that the owner can change it",
        "[decisions.md](docs/decisions.md) says who decided what",
    ):
        assert sentence in said, sentence


def test_the_front_page_leads_to_the_case_and_the_case_leads_on():
    front_page = FRONT_PAGE.read_text(encoding="utf-8")

    assert "[The case in short](#the-case-in-short)" in front_page.split(f"\n{HEADING}\n")[0]
    assert "[Findings so far](#findings-so-far)" in the_case()
    assert "(docs/walkthroughs/stage_7.md)" in the_case()
    assert (ROOT / "docs" / "walkthroughs" / "stage_7.md").is_file()
