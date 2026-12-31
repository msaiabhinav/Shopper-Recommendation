"""What the pages say about the test of the models of step 6.3.

The code of the ask-the-data assistant waited on a side branch until the merge of
31 Dec 2026, and the tests of that code waited there with it. This file was on the main
branch before them, so it needs none of that code. It reads three things:

- the saved outcome of the test, reports/model_test/result.json,
- the page that code wrote from the saved records, docs/ask_the_data.md,
- the saved records themselves, as the jobs printed them.

They have to fit together, and the pages typed by hand have to repeat what they say:
README.md, CLAUDE.md and docs/decisions.md. After a new scoring those three are typed
anew. That happened once: BigQuery had the last word on 31 Dec 2026.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "reports" / "model_test"
OUTCOME = json.loads((FOLDER / "result.json").read_text(encoding="utf-8"))
PAGE = (ROOT / "docs" / "ask_the_data.md").read_text(encoding="utf-8")

# The four models of the test, by the name of their records and by the name on the pages.
NAME_OF = {
    "nemotron-3.5-bolt-e4b": "Nemotron 3.5 Bolt E4B",
    "qwen3-4b": "Qwen3 4B",
    "granite-4.2-3b": "Granite 4.2 3B",
    "qwen2.5-coder-7b": "Qwen2.5 Coder 7B",
}
THE_LOOK_UP = "The look-up without a model"
PASSED = "The assistant passes its test"
FAILED = "The assistant does not pass its test"
QUESTIONS_OF_A_SET = 36


def in_one_line(text: str) -> str:
    """A page as one line, without the marks of a quoted block."""
    lines = (line.removeprefix(">").strip() for line in text.splitlines())
    return " ".join(" ".join(lines).split())


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def table_under(heading: str) -> dict[str, dict[str, str]]:
    """The first table under a heading of the page of the step, row by row."""
    part = PAGE.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    lines = [line for line in part.splitlines() if line.startswith("|")]
    names = [cell.strip() for cell in lines[0].strip("|").split("|")]
    rows = {}
    for line in lines[2:]:
        cells = [cell.strip().strip("*") for cell in line.strip("|").split("|")]
        rows[cells[0]] = dict(zip(names[1:], cells[1:], strict=True))
    return rows


SELECTION = table_under("Which model the selection questions name")
JUDGING = table_under("The verdict: the judging questions")
BY_KIND = table_under("By kind of question")
ASKED_AGAIN = table_under("The same question, asked again")
PRACTICE = table_under("What the practice runs gave")

CHOSEN = NAME_OF[OUTCOME["chosen"]]
ASKED = int(OUTCOME["questions"])
RIGHT = int(OUTCOME["right"])
RIGHT_OF_THE_LOOK_UP = int(OUTCOME["right_of_the_look_up"])
VERDICT = OUTCOME["verdict"]


def right_of(row: dict[str, str]) -> int:
    """The right answers of a row over all rounds, from a cell such as "72 of 108"."""
    count, _, asked = row["All rounds"].partition(" of ")
    assert int(asked) == ASKED
    return int(count)


def of_a_kind(cell: str) -> tuple[int, int]:
    """A cell such as "21 of 24" as two numbers."""
    count, _, asked = cell.partition(" of ")
    return int(count), int(asked)


def share(count: int, of: int) -> str:
    return f"{100 * count / of:.1f}%"


# ----------------------------------------------------------------------------------------
# The saved outcome, the page and the records fit together
# ----------------------------------------------------------------------------------------


def test_the_outcome_names_one_of_the_four_models_and_one_of_the_two_verdicts():
    assert OUTCOME["chosen"] in NAME_OF
    assert VERDICT in (PASSED, FAILED)
    assert OUTCOME["rounds"] == 3
    assert ASKED == OUTCOME["rounds"] * QUESTIONS_OF_A_SET
    assert 0 <= RIGHT <= ASKED and 0 <= RIGHT_OF_THE_LOOK_UP <= ASKED


@pytest.mark.parametrize("table", [SELECTION, JUDGING], ids=["selection", "judging"])
def test_a_table_of_the_page_has_every_model_and_the_look_up_and_adds_up(table):
    assert set(table) == {*NAME_OF.values(), THE_LOOK_UP}
    for row in table.values():
        rounds = [int(row[f"Round {number}"]) for number in (1, 2, 3)]
        assert sum(rounds) == right_of(row)
        assert right_of(row) + int(row["Wrong"]) + int(row["No answer"]) == ASKED
    # The look-up gives the same answer every time, and it never declines.
    look_up = table[THE_LOOK_UP]
    assert len({look_up[f"Round {number}"] for number in (1, 2, 3)}) == 1
    assert look_up["No answer"] == "0"


def test_the_rule_names_the_model_of_the_outcome():
    """The most right answers to the selection questions, then the fewest wrong ones."""
    models = {who: row for who, row in SELECTION.items() if who != THE_LOOK_UP}
    best = max(right_of(row) for row in models.values())
    ahead = [who for who, row in models.items() if right_of(row) == best]
    if len(ahead) > 1:
        fewest = min(int(models[who]["Wrong"]) for who in ahead)
        ahead = [who for who in ahead if int(models[who]["Wrong"]) == fewest]
    # A third rule, the smaller file, was not needed. If it ever is, this test says so.
    assert ahead == [CHOSEN]
    assert f"| **{CHOSEN}** |" in PAGE.split("\n## Which model the selection questions name\n")[1]


def test_the_verdict_follows_from_the_judging_questions_by_the_two_conditions():
    assert right_of(JUDGING[CHOSEN]) == RIGHT
    assert right_of(JUDGING[THE_LOOK_UP]) == RIGHT_OF_THE_LOOK_UP
    passed = RIGHT > RIGHT_OF_THE_LOOK_UP and 2 * RIGHT >= ASKED
    assert VERDICT == (PASSED if passed else FAILED)
    assert f"- **{VERDICT}.**" in PAGE
    assert f"\n**{VERDICT}.**\n" in PAGE
    other = FAILED if passed else PASSED
    assert other not in PAGE


def test_the_page_says_that_bigquery_has_had_the_last_word():
    """BigQuery had the last word on 31 Dec 2026: its lines are saved, and the page says so."""
    part = PAGE.split("\n## BigQuery has the last word\n", 1)[1].split("\n## ", 1)[0]
    source = json.loads((FOLDER / "bigquery" / "source.json").read_text(encoding="utf-8"))
    assert "**The scores on this page are BigQuery's.**" in in_one_line(part)
    assert f"/actions/runs/{source['github_run']})" in part
    assert "has not happened yet" not in in_one_line(PAGE)
    assert OUTCOME["scored"] == "in BigQuery"
    assert OUTCOME["second_look"] == source["github_run"] == "53012235710"


def test_the_records_of_every_job_are_saved_whole():
    runs = set()
    for number in (1, 2, 3):
        folder = FOLDER / f"round_{number}"
        source = json.loads((folder / "source.json").read_text(encoding="utf-8"))
        assert source["sets"] == ["selection", "judging"]
        assert set(source["records"]) == set(NAME_OF)
        for model, said in source["records"].items():
            lines = (folder / f"records_{model}.txt").read_text(encoding="utf-8").splitlines()
            records = [line for line in lines if line.startswith("RECORD ")]
            assert len(records) == said["records"] == 2 * QUESTIONS_OF_A_SET
            asked = [json.loads(line.removeprefix("RECORD "))["id"] for line in records]
            assert len(set(asked)) == len(asked)
            assert lines[-1] == (
                f"END OF RECORDS | {said['records']} records | fingerprint {said['fingerprint']}"
            )
            runs.add(said["github_run"])
    # One run of twelve jobs, and the page names it.
    assert len(runs) == 1
    assert f"/actions/runs/{runs.pop()})" in PAGE


def test_no_record_holds_a_row_of_a_table():
    """A record is what a model wrote. A model is never shown a row, and no answer is kept."""
    kept = {"id", "pick", "picked", "reasons", "refusal", "seconds", "sql", "written"}
    for file in sorted(FOLDER.glob("*/records_*.txt")):
        for line in file.read_text(encoding="utf-8").splitlines():
            if line.startswith("RECORD "):
                assert set(json.loads(line.removeprefix("RECORD "))) <= kept, file


# ----------------------------------------------------------------------------------------
# The pages typed by hand
# ----------------------------------------------------------------------------------------


def sentences_of_the_outcome() -> dict[str, list[str]]:
    """What each page typed by hand has to say, built from the page of the step."""
    selection, judging = SELECTION[CHOSEN], JUDGING[CHOSEN]
    others = sorted(
        (who for who in NAME_OF.values() if who != CHOSEN),
        key=lambda who: -right_of(SELECTION[who]),
    )
    next_model = others[0]
    wrong, none = int(judging["Wrong"]), int(judging["No answer"])
    declined, to_decline = of_a_kind(BY_KIND["The right outcome is no answer"][CHOSEN])
    shown = ASKED - none - declined
    right_shown = RIGHT - declined
    added, of_added = of_a_kind(BY_KIND["Add up, average, divide"][CHOSEN])
    against, of_against = of_a_kind(
        BY_KIND["Set two rows or two tables against each other"][CHOSEN]
    )
    by_judging = sorted(
        (who for who in NAME_OF.values() if who != CHOSEN),
        key=lambda who: -right_of(JUDGING[who]),
    )
    the_others = ", ".join(f"{right_of(JUDGING[who])} for {who}" for who in by_judging[:-1])
    the_others += f" and {right_of(JUDGING[by_judging[-1]])} for {by_judging[-1]}"
    half = (ASKED + 1) // 2
    # How many questions the two best models lie apart in one round. Both came to the same
    # outcome for every question in all three rounds, so each question counts three times.
    questions_apart, rest = divmod(right_of(selection) - right_of(SELECTION[next_model]), 3)
    assert rest == 0
    apart = {1: "one question", 2: "two questions"}[questions_apart]
    return {
        "README.md": [
            f"**{VERDICT}.**",
            f"One half of the questions named the model: {CHOSEN} of NVIDIA.",
            f"On the other half, {RIGHT} of its {ASKED} answers were right, which is "
            f"{share(RIGHT, ASKED)}.",
            f"was right {RIGHT_OF_THE_LOOK_UP} times of {ASKED}",
            f"{wrong} of its answers were wrong and {none} times it gave no answer",
            f"It declined all {declined} times that it had to",
            f"was right **{RIGHT}** times of {ASKED}",
            f"A look-up without a model was right {RIGHT_OF_THE_LOOK_UP} times.",
            "On 31 Dec 2026 BigQuery had the last word",
        ],
        "docs/decisions.md": [
            f"**{VERDICT}.** The selection questions name {CHOSEN} of NVIDIA: over the three "
            f"rounds together, {right_of(selection)} of its {ASKED} answers to them were right, "
            f"and the next model gave {right_of(SELECTION[next_model])}.",
            f"{RIGHT} of the {ASKED} answers of that model were right, which is "
            f"{share(RIGHT, ASKED)}. {wrong} were wrong, and {none} times it gave no answer.",
            f"The look-up without a model gave {RIGHT_OF_THE_LOOK_UP} right answers of {ASKED}.",
            f"more right answers than the look-up, and at least {half}",
            f"In each round {CHOSEN} gave {selection['Round 1']} right answers to the "
            f"{QUESTIONS_OF_A_SET} selection questions, and {next_model} gave "
            f"{SELECTION[next_model]['Round 1']}.",
            f"So the {right_of(selection)} against {right_of(SELECTION[next_model])} is {apart} "
            f"of {QUESTIONS_OF_A_SET}, counted three times.",
            f"{RIGHT} right answers, against {the_others}.",
            f"it showed an answer {shown} times, and {right_shown} of those answers were right, "
            f"which is {share(right_shown, shown)}",
            f"{added} times of {of_added}",
            f"{against} times of {of_against}",
            f"It declined all {declined} times that it had to.",
            f"{RIGHT} of its {ASKED} answers to the judging questions were right. {VERDICT}. "
            "Read the query before you rely on the answer.",
            "**BigQuery has had the last word.**",
        ],
        "CLAUDE.md": [
            f"**{VERDICT}**, by the two conditions that were set in advance.",
            f"The selection questions name {CHOSEN} of NVIDIA: over the three rounds together, "
            f"{right_of(selection)} of its {ASKED} answers to them were right, and the next "
            f"model, {next_model}, gave {right_of(SELECTION[next_model])}.",
            f"{RIGHT} of the {ASKED} answers of that model were right, which is "
            f"{share(RIGHT, ASKED)}. {wrong} were wrong, and {none} times it gave no answer.",
            f"The look-up without a model gave {RIGHT_OF_THE_LOOK_UP} right answers of {ASKED}.",
            f"the model showed an answer {shown} times, and {right_shown} of those answers were "
            f"right, which is {share(right_shown, shown)}",
            f"In each round {CHOSEN} gave {selection['Round 1']} right answers to the "
            f"{QUESTIONS_OF_A_SET} selection questions, and {next_model} gave "
            f"{SELECTION[next_model]['Round 1']}.",
            f"{RIGHT} right answers, against {the_others}.",
            f"{added} times of {of_added}",
            f"{against} times of {of_against}",
            f"It declined all {declined} times that it had to.",
            "On 31 Dec 2026 BigQuery had the last word, in run 53012235710",
        ],
    }


@pytest.mark.parametrize("name", ["README.md", "docs/decisions.md", "CLAUDE.md"])
def test_a_page_typed_by_hand_repeats_the_outcome_of_the_test(name):
    text = text_of(name)
    missing = [sentence for sentence in sentences_of_the_outcome()[name] if sentence not in text]
    assert missing == []


def test_the_figures_that_the_sentences_are_built_from_stand_on_the_page_of_the_step():
    judging = JUDGING[CHOSEN]
    wrong, none = int(judging["Wrong"]), int(judging["No answer"])
    declined, _ = of_a_kind(BY_KIND["The right outcome is no answer"][CHOSEN])
    shown, right_shown = ASKED - none - declined, RIGHT - declined
    page = in_one_line(PAGE)
    assert (
        f"{RIGHT} ({share(RIGHT, ASKED)}) of the {ASKED} answers of {CHOSEN} were right. "
        f"{wrong} answers were wrong, and {none} times it gave no answer."
    ) in page
    assert (
        f"the model showed {shown} answers to the judging questions, and {right_shown} of them "
        f"were right ({share(right_shown, shown)})"
    ) in page


@pytest.mark.parametrize("name", ["docs/decisions.md", "CLAUDE.md"])
def test_the_pages_say_how_the_rounds_and_the_practice_runs_went(name):
    text = text_of(name)
    changed = {
        who: 2 * QUESTIONS_OF_A_SET - of_a_kind(row["Same outcome in every round"])[0]
        for who, row in ASKED_AGAIN.items()
    }
    same_query = of_a_kind(ASKED_AGAIN[CHOSEN]["Same query, or no query, in every round"])
    assert same_query == (2 * QUESTIONS_OF_A_SET, 2 * QUESTIONS_OF_A_SET)
    assert f"the very same query for each of the {same_query[1]} questions in all three" in text
    moved = [who for who in NAME_OF.values() if changed[who]]
    assert moved == ["Qwen3 4B", "Granite 4.2 3B"]
    assert (
        f"Qwen3 4B came to another outcome in some round for {changed['Qwen3 4B']} of the "
        f"{same_query[1]} questions, and Granite 4.2 3B for {changed['Granite 4.2 3B']}."
    ) in text
    first = {who: of_a_kind(PRACTICE["1"][who])[0] for who in NAME_OF.values()}
    second = {who: of_a_kind(PRACTICE["2"][who])[0] for who in NAME_OF.values()}
    assert (
        f"Nemotron 3.5 Bolt E4B answered {second['Nemotron 3.5 Bolt E4B']} of them right where "
        f"it had answered {first['Nemotron 3.5 Bolt E4B']}, Qwen2.5 Coder 7B stayed at "
        f"{second['Qwen2.5 Coder 7B']}, Qwen3 4B went from {first['Qwen3 4B']} to "
        f"{second['Qwen3 4B']} and Granite 4.2 3B from {first['Granite 4.2 3B']} to "
        f"{second['Granite 4.2 3B']}"
    ) in text
    assert first["Qwen2.5 Coder 7B"] == second["Qwen2.5 Coder 7B"]


def test_the_decisions_page_says_that_the_practice_gain_was_one_models():
    """The four models together gave as many right answers after the first change."""
    first = sum(of_a_kind(PRACTICE["1"][who])[0] for who in NAME_OF.values())
    second = sum(of_a_kind(PRACTICE["2"][who])[0] for who in NAME_OF.values())
    assert first == second
    assert (
        "the four models together gave as many right answers to the practice questions as "
        "before, and the gain was one model's"
    ) in text_of("docs/decisions.md")


def test_the_decisions_page_tells_what_happened_in_the_order_in_which_it_happened():
    text = text_of("docs/decisions.md")
    part = text.split("**What happened when the models were tested.**", 1)[1]
    part = part.split("### Looked at and not chosen", 1)[0]
    commits = re.findall(r"/commit/([0-9a-f]{40})\)", part)
    # The files of the test, the rules, the code of the page, the start, and the records.
    assert [commit[:7] for commit in commits[:5]] == [
        "b929a22",
        "710eb0c",
        "855bfcd",
        "017689b",
        "f157c28",
    ]
    assert "/actions/runs/52842884228)" in part
    assert "Every one of them ran to its end at the first go, so no job was started again." in part
    assert "Each printed 72 records, 864 in all" in part
    assert "The outcome and the page came out the same, byte for byte." in part
    assert "**The first reading of the page showed no sentence to mend.**" in part


def test_the_trial_of_the_job_showed_the_figures_of_the_final_list():
    """The one trial of the job "Ask the data" asked for two totals of the final list."""
    with (ROOT / "reports" / "final_list" / "final_list_totals.csv").open(encoding="utf-8") as file:
        (totals,) = list(csv.DictReader(file))
    customers = f"{int(totals['customers']):,}"
    with_a_yes = f"{int(totals['customers_with_a_yes']):,}"
    assert f"{customers} customers, and {with_a_yes} of them with a yes" in text_of(
        "docs/decisions.md"
    )
    assert f"it showed {customers} and {with_a_yes}" in text_of("CLAUDE.md")
    for name in ("docs/decisions.md", "CLAUDE.md"):
        assert "no test of the model" in text_of(name)


def test_the_front_page_leads_to_the_page_of_the_step_and_says_where_the_code_is():
    front_page = text_of("README.md")
    assert "[ask-the-data assistant](docs/ask_the_data.md)" in front_page
    assert "[Asking the data](docs/ask_the_data.md)" in front_page
    assert (
        "Built on 30 Dec 2026 on a side branch, and on the main branch since 31 Dec 2026."
    ) in front_page
    assert "waits on the branch" not in front_page
    if VERDICT == PASSED:
        assert "It passed its test on questions with known answers." in front_page
