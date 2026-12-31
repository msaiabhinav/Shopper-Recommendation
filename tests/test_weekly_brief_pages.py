"""What the pages say about the trial of the weekly brief and about the weekly run.

Steps 6.1 and 6.2. The code of the weekly brief waited on a side branch until the merge of
31 Dec 2026, and so did its tests, the briefs and the page of the step. This file was on the
main branch before them, so it needs none of them. It reads:

- the saved records of the trial, as the job printed them: reports/brief_trial/records.txt,
- what the code worked out from them: reports/brief_trial/outcome.json,
- the reading by hand: reports/brief_trial/read_by_hand.json,
- the saved table of the weeks of the discount score.

They have to fit together, and the pages typed by hand have to repeat what they say:
README.md, CLAUDE.md and docs/decisions.md. After a new trial those three are typed anew.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest

from retail import which_checks

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "reports" / "brief_trial"
SOURCE = json.loads((FOLDER / "source.json").read_text(encoding="utf-8"))
OUTCOME = json.loads((FOLDER / "outcome.json").read_text(encoding="utf-8"))
READING = json.loads((FOLDER / "read_by_hand.json").read_text(encoding="utf-8"))

MODEL = "nemotron-3.5-bolt-e4b"
# The replay has 13 places: the 12 live weeks and the week after the data ends.
PLACES = 13
FIRST_WEEK = date(2020, 7, 1)
# The words for the model were tried on these places before the trial, in four runs.
PRACTISED = (2, 8, 13)
PRACTICE_RUNS = 4
# The model is asked once, and a second time if its first paragraph fails the checks.
MOST_TRIES = 2
MOST_CHARACTERS_OF_A_NOTE = 400

REPOSITORY = "https://github.com/msaiabhinav/Shopper-Recommendation"
THE_RUN_OF_THE_TRIAL = "52870065999"
THE_RUN_OF_THE_WEEKLY_RUN = "52871974882"
# The commit of the side branch at which the decisions page shows the list of the briefs
# as it was after the trial of the weekly run.
THE_BRANCH_AT = "aa3f759772cca99499be24cddebbbf9c9ca6981a"
THE_LIST_OF_THE_BRIEFS = f"{REPOSITORY}/blob/{THE_BRANCH_AT}/briefs/README.md"
# The day on which the side branch was merged, as the pages write it.
THE_DAY_OF_THE_MERGE = "31 Dec 2026"


def in_one_line(text: str) -> str:
    """A page as one line, without the marks of a quoted block."""
    lines = (line.removeprefix(">").strip() for line in text.splitlines())
    return " ".join(" ".join(lines).split())


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def printed_in(folder: Path) -> tuple[list[str], list[str]]:
    """The lines of a file of records, and the records among them without their mark."""
    lines = (folder / "records.txt").read_text(encoding="utf-8").splitlines()
    return lines, [line.removeprefix("RECORD ") for line in lines if line.startswith("RECORD ")]


def fingerprint(records: list[str]) -> str:
    """The fingerprint that a job prints under its records, worked out once more."""
    return hashlib.sha256("\n".join(records).encode("ascii")).hexdigest()[:16]


def week_of(position: int) -> date:
    return FIRST_WEEK + timedelta(weeks=position - 1)


RECORDS = [json.loads(record) for record in printed_in(FOLDER)[1]]
WEEKS = OUTCOME["weeks"]
SHOWN = [week for week in WEEKS if week["shown"]]
AT_THE_FIRST_TRY = [week for week in SHOWN if week["paragraphs"] == 1]
NEVER_TRIED = [week for week in WEEKS if not week["tried_before"]]
# The paragraph that a brief shows is the last one that the model wrote for its week.
PARAGRAPH_OF = {week["position"]: RECORDS[week["position"] - 1]["texts"][-1] for week in SHOWN}

with (ROOT / "reports" / "discount_score" / "discount_score_weekly.csv").open(
    encoding="utf-8"
) as file:
    SCORE_OF_THE_WEEK = {row["week_start"]: row for row in csv.DictReader(file)}


def the_week_before(position: int) -> dict[str, str]:
    """The row of the discount score for the week before the week of a brief."""
    return SCORE_OF_THE_WEEK[week_of(position - 1).isoformat()]


# The briefs whose week before missed the second pass line of the discount score: the buyers
# with a no had paid a reduced price for a larger share of their pieces than those with a yes.
THE_NO_SHARE_WAS_HIGHER = [
    position
    for position in range(2, PLACES + 1)
    if the_week_before(position)["reduced_share_later_holds"] == "false"
]


def shape_of(paragraph: str) -> str:
    """A paragraph with every number taken out, so that only its words are left."""
    return " ".join(re.sub(r"[0-9][0-9,.]*[0-9]%?|[0-9]%?", "0", paragraph).split())


SHAPES = Counter(shape_of(paragraph) for paragraph in PARAGRAPH_OF.values())
IN_THE_MOST_COMMON = SHAPES.most_common(1)[0][1]


def days(positions: list[int]) -> str:
    """The weeks of some briefs in words, such as "15 Jul, 12 Aug and 23 Sep 2020"."""
    named = [f"{week_of(position).day} {week_of(position):%b}" for position in positions]
    return f"{', '.join(named[:-1])} and {named[-1]} {week_of(positions[-1]).year}"


# ----------------------------------------------------------------------------------------
# The saved records are whole
# ----------------------------------------------------------------------------------------


def test_the_records_of_the_trial_are_saved_whole():
    lines, records = printed_in(FOLDER)

    assert len(records) == SOURCE["records"] == PLACES
    # Nothing stands in the file but the records and the line that the job printed at their end.
    assert len(lines) == len(records) + 1
    assert lines[-1] == (
        f"END OF RECORDS | {len(records)} records | fingerprint {SOURCE['fingerprint']}"
    )
    assert fingerprint(records) == SOURCE["fingerprint"]
    assert SOURCE["places"] == list(range(1, PLACES + 1))
    assert [record["position"] for record in RECORDS] == SOURCE["places"]
    assert SOURCE["model"] == MODEL
    assert SOURCE["github_run"] == THE_RUN_OF_THE_TRIAL


def test_the_records_of_the_practice_runs_are_saved_whole():
    folders = sorted(FOLDER.glob("practice_*"))
    assert [folder.name for folder in folders] == [
        f"practice_{number}" for number in range(1, PRACTICE_RUNS + 1)
    ]
    runs = set()
    for folder in folders:
        source = json.loads((folder / "source.json").read_text(encoding="utf-8"))
        lines, records = printed_in(folder)
        assert source["places"] == list(PRACTISED)
        assert len(records) == source["records"] == len(PRACTISED)
        assert [json.loads(record)["position"] for record in records] == list(PRACTISED)
        assert lines[-1] == (
            f"END OF RECORDS | {len(records)} records | fingerprint {source['fingerprint']}"
        )
        assert fingerprint(records) == source["fingerprint"]
        assert source["model"] == MODEL
        runs.add(source["github_run"])
    # Four runs, none of them the trial.
    assert len(runs) == PRACTICE_RUNS
    assert THE_RUN_OF_THE_TRIAL not in runs


def test_a_record_holds_only_what_the_model_wrote():
    """A record is text of the model and how long it took. The model is never shown a row."""
    for folder in (FOLDER, *sorted(FOLDER.glob("practice_*"))):
        for record in printed_in(folder)[1]:
            kept = json.loads(record)
            assert set(kept) == {"no_reply", "position", "seconds", "texts"}, folder
            assert len(kept["texts"]) <= MOST_TRIES
            assert all(isinstance(text, str) and text for text in kept["texts"])


def test_the_saved_outcome_fits_the_records():
    assert OUTCOME["github_run"] == SOURCE["github_run"]
    assert OUTCOME["day"] == SOURCE["day"] == READING["day"]
    assert OUTCOME["model"] == MODEL
    assert [week["position"] for week in WEEKS] == list(range(1, PLACES + 1))
    for week, record in zip(WEEKS, RECORDS, strict=True):
        assert week["week"] == week_of(week["position"]).isoformat()
        # A week of the data begins on a Wednesday.
        assert week_of(week["position"]).weekday() == 2
        assert week["tried_before"] == (week["position"] in PRACTISED)
        assert week["paragraphs"] == len(record["texts"])
        assert week["no_reply"] == record["no_reply"]
        assert week["seconds"] == record["seconds"]
        if week["shown"]:
            # The checks found nothing in the paragraph that is shown.
            assert week["paragraphs"] >= 1 and week["found_in_the_last"] == []
        else:
            assert week["no_reply"] or week["found_in_the_last"]
        if week["paragraphs"] == MOST_TRIES:
            # The model is asked again only if its first paragraph failed.
            assert week["found_in_the_first"]
    assert 1 <= len(PRACTISED) == PLACES - len(NEVER_TRIED)


def test_the_reading_by_hand_covers_exactly_the_paragraphs_that_are_shown():
    assert READING["fingerprint"] == SOURCE["fingerprint"]
    assert set(READING["weeks"]) == {week["week"] for week in SHOWN}
    for entry in READING["weeks"].values():
        assert set(entry) == {"right", "note"}
        assert isinstance(entry["right"], bool)
        note = entry["note"]
        assert note == " ".join(note.split()) and 0 < len(note) <= MOST_CHARACTERS_OF_A_NOTE
        # A note is plain words. The figures stay in the records, where a test can find them.
        assert not re.search(r"[0-9]%|[0-9],[0-9]{3}|[#*|`<>\[\]{}_~\\]", note)


# ----------------------------------------------------------------------------------------
# What the paragraphs leave out, and how alike they are
# ----------------------------------------------------------------------------------------


def test_a_paragraph_gives_the_share_of_the_buyers_with_a_yes_and_never_the_other_one():
    for position, paragraph in PARAGRAPH_OF.items():
        assert "with a no" not in paragraph
        if position == 1:
            # The replay starts with this week, so its brief has no week before.
            assert "Last week" not in paragraph
            continue
        (said,) = re.findall(r"paid a reduced price for ([0-9.]+)% of their pieces", paragraph)
        before = the_week_before(position)
        assert before["reduced_share_later_holds"] in ("true", "false")
        assert abs(float(said) - 100 * float(before["yes_reduced_share"])) <= 0.05 + 1e-9
        # The second pass line holds exactly where the share of the buyers with a yes is larger.
        yes_ahead = float(before["yes_reduced_share"]) > float(before["no_reduced_share"])
        assert yes_ahead == (before["reduced_share_later_holds"] == "true")


def test_the_reading_says_where_a_paragraph_leaves_out_the_higher_share():
    left_out = {week_of(position).isoformat() for position in THE_NO_SHARE_WAS_HIGHER}
    said = {
        week
        for week, entry in READING["weeks"].items()
        if "which was the higher one in that week" in entry["note"]
    }
    assert said == left_out & set(READING["weeks"])
    for week in said:
        assert (
            "does not show that the second pass line of the score did not hold"
            in (READING["weeks"][week]["note"])
        )


def test_the_paragraphs_are_few_different_texts():
    assert sum(SHAPES.values()) == len(SHOWN)
    assert 1 <= IN_THE_MOST_COMMON <= len(SHOWN)
    # The weeks that share the most common text follow each other without a gap.
    common = SHAPES.most_common(1)[0][0]
    together = [place for place, text in PARAGRAPH_OF.items() if shape_of(text) == common]
    assert together == list(range(together[0], together[-1] + 1))


# ----------------------------------------------------------------------------------------
# The pages typed by hand
# ----------------------------------------------------------------------------------------


def test_the_sentences_of_the_pages_fit_this_outcome():
    """The pages say "all". If a new trial gives another outcome, they are typed anew."""
    assert len(SHOWN) == len(AT_THE_FIRST_TRY) == len(WEEKS) == PLACES
    assert all(entry["right"] for entry in READING["weeks"].values())
    assert all(week["found_in_the_first"] == [] for week in WEEKS)
    assert not any(week["no_reply"] for week in WEEKS)
    assert len(SHAPES) > 1 and len(THE_NO_SHARE_WAS_HIGHER) > 1


def sentences_of_the_trial() -> dict[str, list[str]]:
    """What each page typed by hand has to say, built from the saved files."""
    weeks, new = len(WEEKS), len(NEVER_TRIED)
    seconds = [week["seconds"] for week in WEEKS]
    left_out = len(THE_NO_SHARE_WAS_HIGHER)
    texts = len(SHAPES)
    common = SHAPES.most_common(1)[0][0]
    together = [place for place, text in PARAGRAPH_OF.items() if shape_of(text) == common]
    return {
        "README.md": [
            f"In a trial the model wrote for all {weeks} weeks once.",
            f"All {weeks} paragraphs passed the checks at the first try, also in the {new} "
            "weeks on which the words for the model had never been tried.",
            f"Read by hand against the figures of their briefs, all {weeks} say what the "
            "figures say.",
            "**The trial has no pass line and no verdict**",
            f"Once their numbers are taken out, the {weeks} paragraphs are {texts} different "
            f"texts, and one of them stands in {IN_THE_MOST_COMMON} briefs",
            f"in {left_out} of the {weeks} briefs the paragraph gives the share of reduced "
            "pieces of the buyers with a yes and leaves out the higher share of the buyers "
            "with a no",
            f"all {weeks} paragraphs passed the checks at the first try",
        ],
        "docs/decisions.md": [
            f"It printed {weeks} records: a record is what the model wrote for one week.",
            f"**All {weeks} briefs of the trial show a paragraph of the model, each written "
            "at the first try.**",
            f"The words for the model had never been tried on {new} of the {weeks} weeks, and "
            f"all {new} briefs of those weeks show a paragraph as well.",
            f"The model took between {min(seconds)} and {max(seconds)} seconds for a week, "
            f"{sum(seconds)} seconds in all, on a machine of GitHub",
            "**The trial has no pass line and no verdict**",
            f"**The reading by hand: all {weeks} paragraphs say what the figures say.**",
            f"In {left_out} of the {weeks} briefs, the weeks from "
            f"{days(THE_NO_SHARE_WAS_HIGHER)}, the share of the buyers with a no was the "
            "higher one",
            f"Once their numbers are taken out, the {weeks} paragraphs are {texts} different "
            f"texts. One stands in {IN_THE_MOST_COMMON} briefs, the weeks {together[0]} to "
            f"{together[-1]}.",
        ],
        "CLAUDE.md": [
            f"**All {weeks} briefs of the trial show a paragraph of the model, each written "
            "at the first try**",
            f"The words for the model had never been tried on {new} of the {weeks} weeks",
            f"between {min(seconds)} and {max(seconds)} seconds for a week, {sum(seconds)} "
            "seconds in all",
            f"all {weeks} paragraphs say what the figures of their briefs say",
            f"In {left_out} briefs, the weeks from {days(THE_NO_SHARE_WAS_HIGHER)}, the "
            "paragraph gives the share of reduced pieces of the buyers with a yes and leaves "
            "out the share of the buyers with a no, which was the higher one",
            f"the {weeks} paragraphs are {texts} different texts, and the most common one "
            f"stands in {IN_THE_MOST_COMMON} briefs",
            "**The trial has no pass line and no verdict**",
        ],
    }


@pytest.mark.parametrize("name", ["README.md", "docs/decisions.md", "CLAUDE.md"])
def test_a_page_typed_by_hand_repeats_what_the_trial_gave(name):
    text = text_of(name)
    missing = [sentence for sentence in sentences_of_the_trial()[name] if sentence not in text]
    assert missing == []


@pytest.mark.parametrize("name", ["README.md", "docs/decisions.md", "CLAUDE.md"])
def test_a_page_says_that_nothing_is_sent_and_what_a_paragraph_cannot_show(name):
    text = text_of(name)
    assert "nothing is sent to anybody" in text
    # A paragraph that passes the checks can still leave out what a reader needs.
    assert "the second pass line of the discount score did not hold" in text


def test_the_decisions_page_tells_what_happened_in_the_trial_in_its_order():
    text = text_of("docs/decisions.md")
    part = text.split("**What happened when the brief was tried.**", 1)[1]
    part = part.split("**Step 6.1: the weekly run.**", 1)[0]
    commits = re.findall(r"/commit/([0-9a-f]{40})\)", part)
    # The words for the model, the rules, the code of the page, the start, and the records.
    assert [commit[:7] for commit in commits[:5]] == [
        "6558b50",
        "d0b058c",
        "5762190",
        "c5def49",
        "2a4b86d",
    ]
    assert f"/actions/runs/{THE_RUN_OF_THE_TRIAL})" in part
    assert "It ran to its end at the first go, so it was not started again." in part
    assert (
        "No word that the model is told, no fact and no check was changed after the first "
        "record was read."
    ) in part
    assert "**The first reading of the page showed no sentence to mend.**" in part
    # The page of the step is on the main branch since the merge, so the link is a plain one.
    assert "[the weekly brief](weekly_brief.md)" in part
    assert f"It waited on the side branch until {THE_DAY_OF_THE_MERGE}" in part


def test_the_decisions_page_tells_how_the_weekly_run_was_tried():
    text = text_of("docs/decisions.md")
    part = text.split("**What happened when the weekly run was tried.**", 1)[1]
    part = part.split("### Looked at and not chosen", 1)[0]
    commits = re.findall(r"/commit/([0-9a-f]{40})\)", part)
    # The start by a push, the brief that GitHub's bot saved, and the start taken out again.
    assert [commit[:7] for commit in commits[:3]] == ["2cc36ef", "9122678", "aa3f759"]
    assert f"/actions/runs/{THE_RUN_OF_THE_WEEKLY_RUN})" in part
    assert "All three jobs ran to their end at the first go." in part
    assert "each was the same in every digit" in part
    assert "round 1, week 1 of 13, the week from 1 Jul 2020" in part
    assert "It ran no query" in part
    assert "**The start by a push was taken out again.**" in part
    assert "No program was changed." in part
    assert f"]({THE_LIST_OF_THE_BRIEFS})" in part


def test_the_pages_name_the_two_runs_and_say_where_the_brief_is():
    front_page = text_of("README.md")
    assert "[the page of the step](docs/weekly_brief.md)" in front_page
    assert "[the briefs](briefs/README.md)" in front_page
    assert f"came to the main branch on {THE_DAY_OF_THE_MERGE}" in front_page
    assert "wait on the branch" not in front_page
    assert "The weekly run that moves the replay was tried once from end to end" in front_page
    notes = text_of("CLAUDE.md")
    assert f"run {THE_RUN_OF_THE_TRIAL}" in notes
    assert f"run {THE_RUN_OF_THE_WEEKLY_RUN}" in notes
    # The trial has had its one run. Its job starts when its file changes on the side
    # branch, so the notes say to leave that branch alone.
    assert "**Leave the branch `claude/stage-6` as it is, and push nothing to it.**" in notes
    assert (
        "**Since the merge the weekly run saves a brief on `main` every Wednesday, as a "
        "commit of GitHub's bot: fetch `main` before you commit, and never change a brief "
        "that is written.**"
    ) in notes
    # The page of the step and the list of the briefs are where the plain links lead.
    assert (ROOT / "docs" / "weekly_brief.md").is_file()
    assert (ROOT / "briefs" / "README.md").is_file()


def test_a_new_brief_does_not_start_the_data_checks():
    """The weekly run saves a brief on the main branch in every real week.

    The folder of the briefs is on the lists of which_checks.py since the merge of the side
    branch. So the next change after a new brief still skips the data checks in BigQuery,
    if it touches nothing that they read. Before the merge this test made sure that no
    brief was on the main branch.
    """
    assert which_checks.may_be_skipped("briefs/README.md")
    assert which_checks.may_be_skipped("briefs/2027-01-06_week-from-2020-07-08.md")
    assert which_checks.may_be_skipped("briefs/trial/week-from-2020-07-01.md")
