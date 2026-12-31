"""The two jobs of the weekly brief keep the model, the key and the right to write apart.

The weekly run has three jobs on three machines. These tests read the file of the run and
hold the plan in place: the machine where a model runs holds no key and may change nothing,
the machine with the key runs no model, the machine that may write to the repository runs no
model and holds no key, and nothing that a model wrote is ever pasted into a command.

The trial of the brief has one job, which holds no key and may change nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from retail.brief import numbers, publish, summary, trial, weeks, write

ROOT = Path(__file__).resolve().parents[1]
JOBS = ROOT / ".github" / "workflows"
SIDE_BRANCH = "claude/stage-6"

WEEKLY_FILE = ".github/workflows/weekly.yml"
WEEKLY_TEXT = (ROOT / WEEKLY_FILE).read_text(encoding="utf-8")
WEEKLY = yaml.safe_load(WEEKLY_TEXT)
# YAML reads the word "on" as "true", so that is where the triggers are.
WEEKLY_STARTED_BY = WEEKLY.get("on", WEEKLY.get(True))
NUMBERS = WEEKLY["jobs"]["numbers"]
WORDS = WEEKLY["jobs"]["words"]
BRIEF = WEEKLY["jobs"]["brief"]
THE_THREE = [NUMBERS, WORDS, BRIEF]
NAMES_OF_THE_THREE = ["numbers", "words", "brief"]

TRIAL_FILE = ".github/workflows/brief_trial.yml"
TRIAL_TEXT = (ROOT / TRIAL_FILE).read_text(encoding="utf-8")
TRIAL = yaml.safe_load(TRIAL_TEXT)
TRIAL_STARTED_BY = TRIAL.get("on", TRIAL.get(True))
TRIAL_JOB = TRIAL["jobs"]["write"]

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


def step_with(job: dict, words: str) -> dict:
    """The one step of a job whose command holds some words."""
    (step,) = (step for step in job["steps"] if words in step.get("run", ""))
    return step


# ----------------------------------------------------------------------------------------
# The weekly run
# ----------------------------------------------------------------------------------------


def test_the_run_has_three_jobs_and_each_waits_for_the_ones_before_it():
    assert list(WEEKLY["jobs"]) == NAMES_OF_THE_THREE
    assert "needs" not in NUMBERS
    assert WORDS["needs"] == "numbers"
    assert BRIEF["needs"] == ["numbers", "words"]


def test_the_run_starts_on_wednesdays_and_not_at_the_full_hour():
    (schedule,) = WEEKLY_STARTED_BY["schedule"]
    minute, hour, day_of_month, month, day_of_week = schedule["cron"].split()
    # GitHub starts scheduled jobs late when it is busy, most of all at the full hour.
    assert 0 < int(minute) < 60
    assert 0 <= int(hour) < 24
    assert (day_of_month, month) == ("*", "*")
    # A week of the project begins on a Wednesday. The schedule counts the days from
    # Sunday, which is 0, and Python counts them from Monday, which is 0.
    assert int(day_of_week) == (weeks.WEDNESDAY + 1) % 7 == 3


def test_a_person_can_start_the_run_by_hand_and_nothing_else_starts_it():
    assert set(WEEKLY_STARTED_BY) <= {"schedule", "workflow_dispatch", "push"}
    assert {"schedule", "workflow_dispatch"} <= set(WEEKLY_STARTED_BY)
    # The run takes no input: nothing that a person types reaches a command.
    assert not WEEKLY_STARTED_BY["workflow_dispatch"]
    if "push" in WEEKLY_STARTED_BY:
        # Only for its trial on the side branch, when this very file changes there.
        assert WEEKLY_STARTED_BY["push"] == {"branches": [SIDE_BRANCH], "paths": [WEEKLY_FILE]}


def test_two_runs_never_work_at_the_same_time_and_none_is_broken_off():
    # A run that is broken off could have moved the replay without a brief.
    assert WEEKLY["concurrency"] == {"group": "weekly-run", "cancel-in-progress": False}


def test_only_the_last_job_may_write_to_the_repository():
    assert WEEKLY["permissions"] == {"contents": "read"}
    assert "permissions" not in NUMBERS
    assert "permissions" not in WORDS
    assert BRIEF["permissions"] == {"contents": "write"}


def test_the_machine_of_the_model_holds_no_key_and_may_change_nothing():
    text = everything(WORDS)
    assert "secrets" not in text
    assert "GCP" not in text
    assert "google" not in text.lower()
    assert "token" not in text.lower()
    assert not [step for step in WORDS["steps"] if "auth" in step.get("uses", "")]
    checkout = next(step for step in WORDS["steps"] if "checkout" in step.get("uses", ""))
    assert checkout["with"] == {"persist-credentials": False}
    assert "git " not in " ".join(runs(WORDS))


def test_the_machine_of_the_model_writes_with_the_model_that_the_test_chose():
    commands = runs(WORDS)
    writing = [command for command in commands if "retail.brief.summary" in command]
    assert len(writing) == 1
    # No model is named: summary.py then takes the one of the saved outcome of the test.
    assert "--model" not in writing[0]
    assert "retail.brief.publish" not in " ".join(commands)
    assert "retail.brief.numbers" not in " ".join(commands)


def test_the_machine_with_the_key_runs_no_model():
    text = " ".join(runs(NUMBERS))
    assert "retail.brief.numbers" in text
    assert "retail.brief.summary" not in text
    assert "retail.brief.trial" not in text
    assert "retail.ai" not in text
    assert "model" not in text
    assert "llama" not in everything(NUMBERS).lower()
    checkout = next(step for step in NUMBERS["steps"] if "checkout" in step.get("uses", ""))
    assert checkout["with"] == {"persist-credentials": False}


def test_the_key_is_named_only_where_the_replay_moves():
    named = [step for step in NUMBERS["steps"] if "secrets." in everything(step)]
    assert [step.get("name") for step in named] == [
        "The Google secret is saved",
        "Sign in to Google Cloud",
    ]
    assert WEEKLY_TEXT.count("secrets.") == 2
    for job in (WORDS, BRIEF):
        assert "secrets" not in everything(job)


def test_the_machine_that_may_write_runs_no_model_and_holds_no_key_for_bigquery():
    text = " ".join(runs(BRIEF))
    assert "retail.brief.publish" in text
    assert "retail.brief.summary" not in text
    assert "retail.brief.trial" not in text
    assert "retail.ai" not in text
    assert "model" not in text
    whole = everything(BRIEF).lower()
    assert "llama" not in whole
    assert "gcp" not in whole
    assert "google" not in whole
    assert not [step for step in BRIEF["steps"] if "auth" in step.get("uses", "")]


def test_nothing_that_a_model_wrote_is_pasted_into_a_command():
    for job in THE_THREE:
        for command in runs(job):
            assert "${{" not in command, command
    # What the model wrote reaches the code as an environment variable, and so does where
    # the replay stands.
    writing = step_with(WORDS, "retail.brief.summary")
    assert writing["env"] == {"POSITION": "${{ needs.numbers.outputs.position }}"}
    publishing = step_with(BRIEF, "retail.brief.publish")
    assert publishing["env"] == {publish.TEXTS_VARIABLE: "${{ needs.words.outputs.texts }}"}
    assert "--texts-variable" not in publishing["run"]
    assert BRIEF["env"] == {
        "CYCLE": "${{ needs.numbers.outputs.cycle }}",
        "POSITION": "${{ needs.numbers.outputs.position }}",
        "REAL_WEEK": "${{ needs.numbers.outputs.real_week }}",
    }


def test_what_the_model_wrote_travels_as_letters_and_digits_only():
    handing_over = next(step for step in WORDS["steps"] if step.get("id") == "texts")
    assert "base64 -w0" in handing_over["run"]
    assert WORDS["outputs"] == {"texts": "${{ steps.texts.outputs.texts }}"}
    # The line fits into what the last job is willing to read.
    assert 4 * (summary.MOST_CHARACTERS_OF_THE_FILE // 3 + 1) < publish.MOST_CHARACTERS_OF_THE_LINE


def test_the_first_job_tells_the_others_where_the_replay_stands():
    moving = step_with(NUMBERS, "retail.brief.numbers")
    assert moving["id"] == "replay"
    place = weeks.Place(1, 1, weeks.real_week(weeks.replay_weeks()[0]))
    told = numbers.Weekly(place, True, (), 8, numbers.TO_WRITE).outputs
    assert NUMBERS["outputs"] == {name: f"${{{{ steps.replay.outputs.{name} }}}}" for name in told}


def test_the_model_writes_only_for_a_brief_that_is_still_to_be_written():
    assert WORDS["if"] == f"${{{{ needs.numbers.outputs.brief == '{numbers.TO_WRITE}' }}}}"
    # The brief is written also when the job of the model broke off: with its figures only.
    wanted = BRIEF["if"]
    assert "!cancelled()" in wanted
    assert "needs.numbers.result == 'success'" in wanted
    assert f"needs.numbers.outputs.brief == '{numbers.TO_WRITE}'" in wanted
    assert "needs.words" not in wanted


def test_the_last_job_saves_the_folder_of_the_briefs_and_nothing_else():
    saving = step_with(BRIEF, "git push")
    script = saving["run"]
    added = re.findall(r"^\s*git add (.+)$", script, re.MULTILINE)
    assert added == [write.FOLDER.as_posix()]
    assert "git add -A" not in script
    assert "commit -a" not in script
    assert "--force" not in script
    assert 'git push --quiet origin "HEAD:$GITHUB_REF_NAME"' in script
    assert f"week $POSITION of {weeks.POSITIONS}" in script
    # The brief is saved under the name of GitHub's own helper, not under a person's.
    assert 'git config user.name "github-actions[bot]"' in script
    assert "users.noreply.github.com" in script
    # It is the last step, and the only one that speaks to the repository.
    assert BRIEF["steps"][-1] is saving
    others = [command for command in runs(BRIEF) if "git " in command]
    assert len(others) == 1


def test_only_the_copy_that_saves_the_brief_keeps_a_way_to_write():
    for job in (NUMBERS, WORDS):
        checkout = next(step for step in job["steps"] if "checkout" in step.get("uses", ""))
        assert checkout["with"] == {"persist-credentials": False}
    checkout = next(step for step in BRIEF["steps"] if "checkout" in step.get("uses", ""))
    assert "with" not in checkout


def test_nothing_is_kept_after_the_run_but_the_brief():
    for job in THE_THREE:
        for step in job["steps"]:
            used = step.get("uses", "")
            assert "cache" not in used
            assert "artifact" not in used
    assert "upload" not in WEEKLY_TEXT.lower()


@pytest.mark.parametrize("job", THE_THREE, ids=NAMES_OF_THE_THREE)
def test_every_step_of_another_project_is_pinned_to_one_commit(job):
    used = [step["uses"] for step in job["steps"] if "uses" in step]
    assert used
    for one in used:
        assert A_COMMIT.match(one), one


def test_the_three_jobs_stop_by_themselves():
    assert NUMBERS["timeout-minutes"] <= 20
    assert WORDS["timeout-minutes"] <= 60
    assert BRIEF["timeout-minutes"] <= 20


def test_the_run_uses_the_locked_tools():
    assert WEEKLY["env"] == {"UV_LOCKED": "1", "PYTHONUNBUFFERED": "1"}
    for job in THE_THREE:
        assert "uv sync" in runs(job)


# ----------------------------------------------------------------------------------------
# The trial of the brief
# ----------------------------------------------------------------------------------------


def test_the_trial_starts_only_when_its_own_file_changes_on_the_side_branch():
    assert TRIAL_STARTED_BY == {"push": {"branches": [SIDE_BRANCH], "paths": [TRIAL_FILE]}}


def test_the_trial_holds_no_key_and_may_change_nothing():
    assert list(TRIAL["jobs"]) == ["write"]
    assert TRIAL["permissions"] == {"contents": "read"}
    assert "permissions" not in TRIAL_JOB
    assert "secrets" not in TRIAL_TEXT.replace("no secrets", "")
    text = everything(TRIAL_JOB)
    assert "GCP" not in text
    assert "google" not in text.lower()
    assert "token" not in text.lower()
    checkout = next(step for step in TRIAL_JOB["steps"] if "checkout" in step.get("uses", ""))
    assert checkout["with"] == {"persist-credentials": False}
    for command in runs(TRIAL_JOB):
        assert "${{" not in command
        assert "git " not in command


def test_the_trial_asks_for_the_practice_weeks_or_for_every_week():
    (command,) = (one for one in runs(TRIAL_JOB) if "retail.brief.trial" in one)
    asked = re.search(r"--positions ((?:\d+ )+)--folder", command)
    assert asked is not None
    places = tuple(int(place) for place in asked.group(1).split())
    every_week = tuple(range(1, weeks.POSITIONS + 1))
    assert places in (trial.PRACTISED, every_week)
    # No model is named: the one that the test of the models chose writes.
    assert "--model" not in command
    assert "--log" not in command
    assert "--write" not in command


def test_a_trial_is_never_broken_off_by_the_next_one():
    assert TRIAL["concurrency"]["cancel-in-progress"] is False
    assert TRIAL_JOB["timeout-minutes"] <= 120


def test_every_step_of_the_trial_that_comes_from_another_project_is_pinned():
    used = [step["uses"] for step in TRIAL_JOB["steps"] if "uses" in step]
    assert used
    for one in used:
        assert A_COMMIT.match(one), one
        assert "cache" not in one
        assert "artifact" not in one


def test_both_files_use_the_steps_that_the_other_jobs_of_the_project_use():
    # The same two helpers at the same commits as in the job of the assistant.
    known = set()
    for job in yaml.safe_load((JOBS / "ask_the_data.yml").read_text(encoding="utf-8"))[
        "jobs"
    ].values():
        known |= {step["uses"] for step in job["steps"] if "uses" in step}
    for job in [*THE_THREE, TRIAL_JOB]:
        for step in job["steps"]:
            if "uses" in step:
                assert step["uses"] in known, step["uses"]
