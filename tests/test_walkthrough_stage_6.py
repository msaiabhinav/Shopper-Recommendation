"""The walkthrough of stage 6 is typed by hand.

What it says about the ask-the-data assistant has to stand on the page of the assistant,
which code writes from the saved records of the test, and it has to fit the saved outcome
of that test. What it says about the weekly brief has to fit the saved records of the
trial. And it has to say plainly what the stage is not: an answer can be wrong, a paragraph
can leave out what matters, and nothing is sent to anybody. And it has to say that
BigQuery has had the last word on the scores of the test.

The code of the stage waited on a side branch until the merge of 31 Dec 2026. This file was on
the main branch before it and needs none of it.
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parents[1]
WALKTHROUGH = ROOT / "docs" / "walkthroughs" / "stage_6.md"
THE_PAGE_OF_THE_ASSISTANT = ROOT / "docs" / "ask_the_data.md"
# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")

THE_TEST = json.loads((ROOT / "reports" / "model_test" / "result.json").read_text("utf-8"))
THE_TRIAL = ROOT / "reports" / "brief_trial"
NAME_OF = {"nemotron-3.5-bolt-e4b": "Nemotron 3.5 Bolt E4B"}

REPOSITORY = "https://github.com/msaiabhinav/Shopper-Recommendation"
# The day on which the side branch was merged, as the walkthrough writes it.
THE_DAY_OF_THE_MERGE = "31 Dec 2026"
# The test of the models, one question to the assistant, the trial of the brief, the weekly run.
THE_RUNS = ("52842884228", "52851757018", "52870065999", "52871974882")
FIRST_WEEK = date(2020, 7, 1)


def in_one_line(text: str) -> str:
    return " ".join(text.split())


def part_of(text: str, heading: str) -> str:
    """One part of the walkthrough: from its heading to the next heading of the same level."""
    assert text.count(f"\n{heading}\n") == 1, heading
    rest = text.split(f"\n{heading}\n")[1]
    return rest.split("\n## ")[0]


def row_of_the_verdict(name: str) -> dict[str, str]:
    """The row of one model in the table of the judging questions, on the page of the assistant."""
    page = THE_PAGE_OF_THE_ASSISTANT.read_text(encoding="utf-8")
    part = page.split("\n## The verdict: the judging questions\n", 1)[1].split("\n## ", 1)[0]
    lines = [line for line in part.splitlines() if line.startswith("|")]
    names = [cell.strip() for cell in lines[0].strip("|").split("|")]
    for line in lines[2:]:
        cells = [cell.strip().strip("*") for cell in line.strip("|").split("|")]
        if cells[0] == name:
            return dict(zip(names, cells, strict=True))
    raise AssertionError(f"The page of the assistant has no row for {name}.")


def paragraphs_of_the_trial() -> dict[int, str]:
    """The paragraph that each brief of the trial shows, by the place of its week."""
    outcome = json.loads((THE_TRIAL / "outcome.json").read_text(encoding="utf-8"))
    lines = (THE_TRIAL / "records.txt").read_text(encoding="utf-8").splitlines()
    records = [json.loads(line.removeprefix("RECORD ")) for line in lines if line[:7] == "RECORD "]
    return {
        week["position"]: records[week["position"] - 1]["texts"][-1]
        for week in outcome["weeks"]
        if week["shown"]
    }


def briefs_that_leave_out_the_higher_share() -> list[int]:
    """The briefs whose week before missed the second pass line of the discount score."""
    with (ROOT / "reports" / "discount_score" / "discount_score_weekly.csv").open(
        encoding="utf-8"
    ) as file:
        holds = {
            row["week_start"]: row["reduced_share_later_holds"] for row in csv.DictReader(file)
        }
    paragraphs = paragraphs_of_the_trial()
    found = []
    for position in sorted(paragraphs):
        before = (FIRST_WEEK + timedelta(weeks=position - 2)).isoformat()
        if position > 1 and holds[before] == "false" and "with a no" not in paragraphs[position]:
            found.append(position)
    return found


def test_every_figure_about_the_assistant_stands_on_a_page_that_code_writes():
    text = WALKTHROUGH.read_text(encoding="utf-8")
    on_the_pages = set()
    for name in ("ask_the_data.md", "final_list.md"):
        on_the_pages |= set(FIGURE.findall((ROOT / "docs" / name).read_text(encoding="utf-8")))

    figures = set(FIGURE.findall(part_of(text, "## Step 6.3: ask the data")))

    assert len(figures) >= 5
    assert sorted(figures - on_the_pages) == []


def test_the_walkthrough_repeats_the_outcome_of_the_test_of_the_models():
    said = in_one_line(WALKTHROUGH.read_text(encoding="utf-8"))
    name = NAME_OF[THE_TEST["chosen"]]
    right, questions = THE_TEST["right"], THE_TEST["questions"]
    row = row_of_the_verdict(name)

    assert row["All rounds"] == f"{right} of {questions}"
    assert f"**The selection questions name {name} of NVIDIA.**" in said
    assert f"**{THE_TEST['verdict']}.**" in said
    assert THE_TEST["verdict"] == "The assistant passes its test"
    assert (
        f"{right} of the {questions} answers of that model were right, which is "
        f"{100 * right / questions:.1f}%. {row['Wrong']} were wrong, and {row['No answer']} "
        "times it gave no answer."
    ) in said
    assert (
        f"The look-up gave {THE_TEST['right_of_the_look_up']} right answers of {questions}."
    ) in said
    # Both conditions of the verdict, worked out once more.
    assert right > THE_TEST["right_of_the_look_up"] and 2 * right >= questions
    assert "Both hold." in said


def test_the_walkthrough_repeats_what_the_trial_of_the_brief_gave():
    said = in_one_line(WALKTHROUGH.read_text(encoding="utf-8"))
    outcome = json.loads((THE_TRIAL / "outcome.json").read_text(encoding="utf-8"))
    reading = json.loads((THE_TRIAL / "read_by_hand.json").read_text(encoding="utf-8"))
    weeks = outcome["weeks"]
    paragraphs = paragraphs_of_the_trial()
    new = [week for week in weeks if not week["tried_before"]]
    shapes = Counter(
        " ".join(re.sub(r"[0-9][0-9,.]*[0-9]%?|[0-9]%?", "0", text).split())
        for text in paragraphs.values()
    )
    left_out = briefs_that_leave_out_the_higher_share()

    # The walkthrough says "all". After a trial with another outcome it is typed anew.
    assert len(paragraphs) == len(weeks) and all(week["paragraphs"] == 1 for week in weeks)
    assert all(entry["right"] for entry in reading["weeks"].values())
    assert len(reading["weeks"]) == len(weeks)
    for sentence in (
        f"All {len(weeks)} briefs of the trial show a paragraph of the model, each written at "
        "the first try.",
        f"On {len(new)} of the {len(weeks)} weeks the words for the model had never been "
        f"tried, and all {len(new)} briefs of those weeks show a paragraph as well.",
        f"all {len(weeks)} paragraphs say what the figures say",
        "**The trial has no pass line and no verdict.**",
        f"the {len(weeks)} paragraphs are {len(shapes)} different texts, and one of them "
        f"stands in {shapes.most_common(1)[0][1]} briefs",
        f"in {len(left_out)} briefs the paragraph gives the share of reduced pieces of the "
        "buyers with a yes and leaves out the share of the buyers with a no",
        f"In {len(left_out)} of the {len(weeks)} briefs it did.",
        "does not show that the second pass line of the discount score did not hold in the "
        "week before",
    ):
        assert sentence in said, sentence


def test_the_walkthrough_says_what_the_stage_is_not():
    text = WALKTHROUGH.read_text(encoding="utf-8")
    said = in_one_line(text)

    for sentence in (
        "**Nothing is sent to anybody.**",
        "**An answer of the assistant can be wrong, so every answer shows its query.**",
        "So about one shown answer in five was wrong.",
        "**BigQuery has had the last word.**",
        "The builder of the assistant wrote the questions",
        "The look-up is a low bar.",
        "A larger hosted model was not tried.",
        "**A model never runs on a machine that holds a key.**",
        "**A model is shown names and words, never a row.**",
        "It cannot check what a sentence means.",
        "**No model learns in the run, and no table is built anew.**",
        "**No job was started again because of what a model wrote.**",
    ):
        assert sentence in said, sentence
    # Wherever a yes of the discount score is shown, the page says what the score missed.
    assert (
        "the discount score passed one of its two pass lines and missed the other"
        in in_one_line(part_of(text, "## Step 6.3: ask the data"))
    )
    # The stage shows no example customer, and no size of a discount.
    assert "Customer A" not in said
    assert not re.search(r"[0-9] ?(?:percent|%) (?:off|discount)", said)


def test_the_walkthrough_says_where_the_code_is_and_leads_to_the_runs():
    said = in_one_line(WALKTHROUGH.read_text(encoding="utf-8"))

    assert f"**The code of the stage came to the main branch on {THE_DAY_OF_THE_MERGE}.**" in said
    assert f"are on the main branch since {THE_DAY_OF_THE_MERGE}" in said
    assert "Until then they had waited on the branch `claude/stage-6`" in said
    assert f"**The schedule began on {THE_DAY_OF_THE_MERGE}.**" in said
    assert "The first scheduled run is due on Wednesday 6 Jan 2027." in said
    assert "**BigQuery had the last word on 31 Dec 2026.**" in said
    for run in THE_RUNS:
        assert f"]({REPOSITORY}/actions/runs/{run})" in said, run
    # Since the merge the page of the weekly brief and the briefs are where plain links lead.
    assert "](../weekly_brief.md)" in said
    assert "](../../briefs/README.md)" in said
    assert (ROOT / "docs" / "weekly_brief.md").is_file()
    assert (ROOT / "briefs" / "README.md").is_file()
    assert "/blob/" not in said


def test_the_steps_are_told_in_the_order_in_which_they_were_built():
    text = WALKTHROUGH.read_text(encoding="utf-8")
    steps = re.findall(r"^\| (6\.[0-9]) \|", part_of(text, "## The three steps"), flags=re.M)
    parts = re.findall(r"^## Step (6\.[0-9]): ", text, flags=re.M)

    assert steps == parts == ["6.3", "6.2", "6.1"]
