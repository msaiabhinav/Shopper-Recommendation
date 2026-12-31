"""The walkthrough of stage 7 is typed by hand.

It looks back at the whole project. So every figure of that look has to stand on a page
that code writes from the saved tables, the count of the tests has to be the one of the
case study on the front page, and the walkthrough has to say plainly what is still open.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
WALKTHROUGH = ROOT / "docs" / "walkthroughs" / "stage_7.md"
# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
# The pages that code writes, and the page with the counts of the raw data, which a test
# compares with the counts that the load job printed.
PAGES_WITH_THE_FIGURES = (
    "raw_data.md",
    "findings.md",
    "markdown_check.md",
    "target_and_features.md",
    "model_comparison.md",
    "replay.md",
    "customer_groups.md",
    "customer_moves.md",
    "simple_lists.md",
    "ranked_lists.md",
    "judged_lists.md",
    "voucher_test.md",
    "voucher_rule.md",
    "discount_score.md",
    "final_list.md",
    "ask_the_data.md",
)


def in_one_line(text: str) -> str:
    return " ".join(text.split())


def part_of(text: str, heading: str) -> str:
    """One part of the walkthrough: from its heading to the next heading of the same level."""
    assert text.count(f"\n{heading}\n") == 1, heading
    rest = text.split(f"\n{heading}\n")[1]
    return rest.split("\n## ")[0]


def test_every_figure_of_the_look_back_stands_on_a_page_of_its_step():
    text = WALKTHROUGH.read_text(encoding="utf-8")
    on_the_pages = set()
    for page in PAGES_WITH_THE_FIGURES:
        on_the_pages |= set(FIGURE.findall((ROOT / "docs" / page).read_text(encoding="utf-8")))

    figures = set(FIGURE.findall(part_of(text, "## The project in one page")))

    assert len(figures) >= 25
    assert sorted(figures - on_the_pages) == []
    # Outside the look back the walkthrough names no figure at all.
    assert set(FIGURE.findall(text)) == figures


def test_the_count_of_the_tests_is_the_one_of_the_case_study():
    said = in_one_line(WALKTHROUGH.read_text(encoding="utf-8"))
    front_page = in_one_line((ROOT / "README.md").read_text(encoding="utf-8"))

    assert (
        "Of these twelve tests, eight passed, one passed with a caution and three failed."
    ) in front_page
    assert (
        "**Twelve questions were put to a test.** Eight tests passed, one passed with a "
        "caution and three failed. That count is no score"
    ) in said
    assert "one table with the twelve questions that were put to a test" in said
    assert "Three of the twelve tests failed." in said


def test_the_walkthrough_says_what_the_stage_and_the_project_are_not():
    said = in_one_line(WALKTHROUGH.read_text(encoding="utf-8"))

    for sentence in (
        "**It adds no result.**",
        "**The build is not complete with it.**",
        "**Nothing is sent to anybody.**",
        "H&M has no part in it",
        "The project itself runs no test.",
        "It passed one of its two pass lines and missed the other.",
        "could not be told from a random choice, and a simple order of the customers came "
        "out ahead of it",
        "So a yes is a hint for a person, and no finding that a discount is needed.",
        "so the list has no test and no verdict",
        "So every answer shows its query.",
        "**Nothing was read in BigQuery.**",
    ):
        assert sentence in said, sentence


def test_the_walkthrough_goes_through_the_eight_lines_of_the_design():
    text = WALKTHROUGH.read_text(encoding="utf-8")
    design = in_one_line((ROOT / "docs" / "design.md").read_text(encoding="utf-8"))
    part = part_of(text, "## The design's list of how results are verified, line by line")
    # The first two lines of the table are its head and the line under the head.
    rows = [line for line in part.splitlines() if line.startswith("| ")][2:]

    assert len(rows) == 8
    for row in rows:
        line_of_the_design, where_it_stands = (cell.strip() for cell in row.strip("|").split("|"))
        # Each row starts with words of the design itself.
        assert line_of_the_design.split(". ")[0].rstrip(".") in design, line_of_the_design
        assert where_it_stands.startswith(("**Holds", "**Open.**")), where_it_stands
    stands = [row.strip("|").split("|")[1].strip() for row in rows]
    # The line on the app is open: the dashboard is set aside, and nothing here checks it.
    assert [stand.startswith("**Open.**") for stand in stands].count(True) == 1
    assert "**Holds in part.**" in stands[-1]
    assert "python -m retail.reports.every_page" in text


def test_the_walkthrough_says_what_is_still_open():
    text = WALKTHROUGH.read_text(encoding="utf-8")
    still_open = in_one_line(part_of(text, "## What is still open"))

    for sentence in (
        "**The four things that had waited for January 2027.**",
        "The code of stage 6 moved from its side branch to `main` on 31 Dec 2026",
        "the weekly run is on its schedule since then",
        "its first scheduled run is due on Wednesday 6 Jan 2027",
        "its eleventh and twelfth row",
        "BigQuery had the last word on the scores of the test of the models on 31 Dec 2026.",
        "the owner has set the dashboard aside for now",
        "Before about 24 Mar 2027 the owner has to activate the full account",
    ):
        assert sentence in still_open, sentence


def test_the_walkthrough_leads_to_every_other_walkthrough_and_to_the_case_study():
    text = WALKTHROUGH.read_text(encoding="utf-8")

    for stage in ("0", "1", "2", "2b", "3", "4", "5", "6"):
        assert f"](stage_{stage}.md)" in text, stage
        assert (ROOT / "docs" / "walkthroughs" / f"stage_{stage}.md").is_file(), stage
    assert "](../../README.md#the-case-in-short)" in text
    assert "](../decisions.md#during-stage-7)" in text
    assert "\n### During stage 7\n" in (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8")
