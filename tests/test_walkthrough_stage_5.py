"""The walkthrough of stage 5 is typed by hand.

What it says about the final list has to stand on the page of the list, which code writes
from the saved tables. What it says about the tests has to be what the table of the tests
holds. And it has to say plainly where the dashboard stands: it is not finished, and nothing
about a single customer is public.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
WALKTHROUGH = ROOT / "docs" / "walkthroughs" / "stage_5.md"
# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
# The steps that had been put to a test when step 5.2 was built.
TESTED_BY_THEN = ("1.3", "2.2", "2.3", "2B.1", "2B.2", "3.1", "3.3", "4.1", "4.2", "4.3")
IN_WORDS = {0: "No", 1: "One", 2: "Two", 3: "Three", 7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten"}


def in_one_line(text: str) -> str:
    return " ".join(text.split())


def part_of(text: str, heading: str) -> str:
    """One part of the walkthrough: from its heading to the next heading of the same level."""
    assert text.count(f"\n{heading}\n") == 1, heading
    rest = text.split(f"\n{heading}\n")[1]
    return rest.split("\n## ")[0]


def outcomes_by_then() -> list[str]:
    found = []
    for name in ("project_tests.csv", "project_tests_voucher.csv"):
        with (ROOT / "dbt" / "seeds" / name).open(newline="", encoding="utf-8") as file:
            found += [
                row["outcome"] for row in csv.DictReader(file) if row["step"] in TESTED_BY_THEN
            ]
    return found


def test_every_figure_about_the_final_list_stands_on_the_page_of_the_list():
    text = WALKTHROUGH.read_text(encoding="utf-8")
    on_the_page = set(FIGURE.findall((ROOT / "docs" / "final_list.md").read_text(encoding="utf-8")))

    figures = set(FIGURE.findall(part_of(text, "## Step 5.1: the final list")))

    assert len(figures) >= 20
    assert sorted(figures - on_the_page) == []


def test_the_walkthrough_says_what_the_final_list_is_not():
    said = in_one_line(WALKTHROUGH.read_text(encoding="utf-8"))

    for sentence in (
        "**The list has no test and no verdict.**",
        "neither of them was itself judged",
        "The discount score passed one of its two pass lines and missed the other.",
        "**A yes is a hint, and no finding.**",
        "nothing in H&M's data can show that a discount works",
        "The chance of buying is a word and never a percentage",
        "**Nothing is sent to anybody.**",
        "The list is about single customers, so it is never public.",
        "The number is written on no page.",
    ):
        assert sentence in said, sentence


def test_the_outcomes_of_the_tests_are_those_of_the_table_of_the_tests():
    said = in_one_line(WALKTHROUGH.read_text(encoding="utf-8"))
    outcomes = outcomes_by_then()

    assert len(outcomes) == len(TESTED_BY_THEN) == 10
    passed = outcomes.count("passed")
    cautioned = outcomes.count("passed with a caution")
    failed = outcomes.count("failed")
    assert passed + cautioned + failed == 10
    assert "the project had put ten questions to a test" in said
    assert (
        f"{IN_WORDS[passed]} tests passed, {IN_WORDS[cautioned].lower()} passed with a "
        f"caution and {IN_WORDS[failed].lower()} failed."
    ) in said
    assert "**The step brings no result of its own.**" in said
    assert "nothing reads the two tables together" in said
    assert "the number of tests that passed is no score of the project" in said


def test_the_walkthrough_says_where_the_dashboard_stands():
    text = WALKTHROUGH.read_text(encoding="utf-8")
    said = in_one_line(text)
    part = in_one_line(part_of(text, "## Where the dashboard and the look-up page stand"))

    assert "**The dashboard is not finished.**" in said
    assert "on 30 Dec 2026 the owner set it aside for now" in said
    assert "It is not published" in part
    assert "this repository holds no picture of it" in part
    assert "Only small result tables." in part
    assert "it never loads the final list or the tables behind it" in part
    assert "It uses only what is already public about them." in part
    # Nothing about a single example customer stands on this page.
    for label in "ABCDEF":
        assert f"Customer {label} " not in said.replace('"Customer A" to "Customer F"', "")
    # No figure of the dashboard stands here: nothing in this repository could back it.
    assert FIGURE.findall(part) == []
