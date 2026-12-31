"""The job "Ask the data" keeps the model and the key apart.

The assistant runs as a job on GitHub with two halves on two machines. These tests read
the file of the job and hold the plan in place: the machine where a model runs holds no
key, the machine with the key runs no model, and neither the question nor the draft is
ever pasted into a command.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from retail.assistant import ask

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / ".github" / "workflows" / "ask_the_data.yml"
TEXT = FILE.read_text(encoding="utf-8")
JOB = yaml.safe_load(TEXT)
# YAML reads the word "on" as "true", so that is where the triggers are.
STARTED_BY = JOB.get("on", JOB.get(True))
WRITE = JOB["jobs"]["write"]
ANSWER = JOB["jobs"]["answer"]

A_COMMIT = re.compile(r"^[\w.-]+/[\w.-]+@[0-9a-f]{40}$")


def runs(job: dict) -> list[str]:
    """The commands of a job, each as one line."""
    return [" ".join(step["run"].split()) for step in job["steps"] if "run" in step]


def everything(part: object) -> str:
    """Every value below a part of the file, as one text."""
    if isinstance(part, dict):
        return " ".join(everything(value) for value in part.values())
    if isinstance(part, list):
        return " ".join(everything(value) for value in part)
    return str(part)


def test_the_job_has_two_halves_and_the_second_waits_for_the_first():
    assert list(JOB["jobs"]) == ["write", "answer"]
    assert ANSWER["needs"] == "write"
    assert "needs" not in WRITE


def test_a_person_starts_the_job_by_hand_with_a_question():
    question = STARTED_BY["workflow_dispatch"]["inputs"]["question"]
    assert question["required"] is True
    assert question["type"] == "string"
    assert str(ask.MOST_CHARACTERS_OF_A_QUESTION) in question["description"]
    # The question is shown on the page of the run, and that page is public.
    assert "public" in question["description"]


def test_the_job_starts_by_hand_and_in_no_other_way():
    # Until 31 Dec 2026 the job had one more start, by a change to its file on the side
    # branch, with a trial question. Both were taken out when the job came to the main
    # branch: a job that asks BigQuery may not start by itself.
    assert set(STARTED_BY) == {"workflow_dispatch"}
    assert "TRIAL_QUESTION" not in JOB["env"]
    assert "TRIAL_QUESTION" not in TEXT
    assert "schedule" not in STARTED_BY
    assert "pull_request" not in STARTED_BY
    assert "pull_request_target" not in STARTED_BY


def test_the_job_may_read_the_repository_and_change_nothing():
    assert JOB["permissions"] == {"contents": "read"}
    for job in (WRITE, ANSWER):
        assert "permissions" not in job


def test_the_machine_of_the_model_holds_no_key():
    text = everything(WRITE)
    assert "secrets" not in text
    assert "GCP" not in text
    assert "google" not in text.lower()
    assert "token" not in text.lower()
    assert not [step for step in WRITE["steps"] if "auth" in step.get("uses", "")]


def test_the_machine_of_the_model_runs_the_first_half_with_the_model_that_the_test_chose():
    commands = runs(WRITE)
    first_half = [command for command in commands if "retail.assistant.ask" in command]
    assert len(first_half) == 1
    # No model is named: ask.py then takes the one of the saved outcome of the test.
    assert "--model" not in first_half[0]
    assert "run_query" not in " ".join(commands)


def test_the_machine_with_the_key_runs_no_model():
    text = " ".join(runs(ANSWER))
    assert "retail.assistant.run_query" in text
    assert "retail.assistant.ask" not in text
    assert "retail.ai" not in text
    assert "model" not in text
    assert "llama" not in everything(ANSWER).lower()


def test_the_key_is_named_only_where_bigquery_answers():
    named = [step for step in ANSWER["steps"] if "secrets." in everything(step)]
    assert [step.get("name") for step in named] == [
        "The Google secret is saved",
        "Sign in to Google Cloud",
    ]
    assert TEXT.count("secrets.") == 2


def test_nothing_that_a_person_or_a_model_wrote_is_pasted_into_a_command():
    for job in (WRITE, ANSWER):
        for command in runs(job):
            assert "${{" not in command, command
    # The question and the draft reach the code as environment variables.
    asking = next(step for step in WRITE["steps"] if "retail.assistant.ask" in step.get("run", ""))
    assert set(asking["env"]) == {"QUESTION"}
    assert asking["env"]["QUESTION"] == "${{ inputs.question }}"
    answering = next(step for step in ANSWER["steps"] if "run_query" in step.get("run", ""))
    assert answering["env"] == {"DRAFT": "${{ needs.write.outputs.draft }}"}


def test_the_draft_travels_as_letters_and_digits_only():
    handing_over = next(step for step in WRITE["steps"] if step.get("id") == "draft")
    assert "base64 -w0" in handing_over["run"]
    assert WRITE["outputs"] == {"draft": "${{ steps.draft.outputs.draft }}"}
    answering = next(step for step in ANSWER["steps"] if "run_query" in step.get("run", ""))
    assert """printf '%s' "$DRAFT" | base64 -d""" in answering["run"]


def test_nothing_is_kept_after_the_run():
    for job in (WRITE, ANSWER):
        for step in job["steps"]:
            used = step.get("uses", "")
            assert "cache" not in used
            assert "artifact" not in used
    assert "cache" not in TEXT.lower()


@pytest.mark.parametrize("job", [WRITE, ANSWER], ids=["write", "answer"])
def test_every_step_of_another_project_is_pinned_to_one_commit(job):
    used = [step["uses"] for step in job["steps"] if "uses" in step]
    assert used
    for one in used:
        assert A_COMMIT.match(one), one


@pytest.mark.parametrize("job", [WRITE, ANSWER], ids=["write", "answer"])
def test_the_copy_of_the_repository_keeps_no_way_to_write(job):
    checkout = next(step for step in job["steps"] if "checkout" in step.get("uses", ""))
    assert checkout["with"] == {"persist-credentials": False}


def test_both_halves_stop_by_themselves():
    assert WRITE["timeout-minutes"] <= 60
    assert ANSWER["timeout-minutes"] <= 20
