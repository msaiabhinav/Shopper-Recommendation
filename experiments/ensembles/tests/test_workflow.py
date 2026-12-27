"""The GitHub job of the experiment: it reads, prints totals, and keeps nothing."""

from __future__ import annotations

import re
from pathlib import Path

import yaml

from experiments.ensembles.plan import the_rounds

ROOT = Path(__file__).parents[3]
WORKFLOWS = ROOT / ".github" / "workflows"
FILE = WORKFLOWS / "ensemble_experiment.yml"
REQUEST = ROOT / "experiments" / "ensembles" / "run_request.txt"


def workflow() -> dict:
    return yaml.safe_load(FILE.read_text(encoding="utf-8"))


def steps_of(job: dict) -> list[dict]:
    return job["steps"]


def test_the_job_may_read_the_repository_and_nothing_more():
    found = workflow()
    assert found["permissions"] == {"contents": "read"}
    assert set(found["jobs"]) == {"tests", "round"}
    for job in found["jobs"].values():
        assert "permissions" not in job
        for step in steps_of(job):
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step["with"] == {"persist-credentials": False}


def test_every_action_is_one_that_the_product_uses_at_the_same_version():
    def actions_in(text: str) -> set[str]:
        return set(re.findall(r"uses: (\S+)", text))

    of_the_product = set()
    for file in WORKFLOWS.glob("*.yml"):
        if file != FILE:
            of_the_product |= actions_in(file.read_text(encoding="utf-8"))
    mine = actions_in(FILE.read_text(encoding="utf-8"))
    assert mine and mine <= of_the_product
    # Each is named by the code of one exact version, not by a name that can move.
    for action in mine:
        assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", action), action


def test_the_job_keeps_no_data_and_writes_through_no_other_tool():
    text = FILE.read_text(encoding="utf-8")
    for word in ("upload-artifact", "actions/cache", "dbt build", "dbt run", "git push"):
        assert word not in text, word
    commands = [
        step["run"]
        for job in workflow()["jobs"].values()
        for step in steps_of(job)
        if "run" in step
    ]
    # The only program of the project that the job starts is the job of the experiment.
    started = [line.strip() for command in commands for line in command.splitlines()]
    assert [line for line in started if line.startswith("uv run python")] == [
        'uv run python -m experiments.ensembles.job --target "$TARGET" --round "$ROUND"'
    ]


def test_the_key_is_handed_only_to_the_rounds_and_only_after_the_tests():
    found = workflow()
    assert "secrets." not in yaml.safe_dump(found["jobs"]["tests"])
    rounds = found["jobs"]["round"]
    assert rounds["needs"] == "tests"
    assert rounds["strategy"]["matrix"]["round"] == sorted(the_rounds())
    assert rounds["strategy"]["fail-fast"] is False
    # GitHub stops a job after 360 minutes whatever the workflow says.
    assert rounds["timeout-minutes"] <= 350
    last = steps_of(rounds)[-1]
    assert last["env"] == {
        "TARGET": "${{ needs.tests.outputs.target }}",
        "ROUND": "${{ matrix.round }}",
    }
    # The tests of the experiment run first, on made-up rows.
    assert steps_of(found["jobs"]["tests"])[-1]["run"] == (
        "uv run pytest experiments/ensembles/tests"
    )


def test_the_job_starts_by_hand_or_by_a_change_to_the_request():
    # YAML reads the word "on" as "true".
    starts = workflow()[True]
    assert set(starts) == {"workflow_dispatch", "push"}
    assert starts["push"]["paths"] == ["experiments/ensembles/run_request.txt"]
    assert "main" not in starts["push"]["branches"]
    assert starts["workflow_dispatch"]["inputs"]["data"]["options"] == ["sample", "full"]
    assert starts["workflow_dispatch"]["inputs"]["data"]["default"] == "sample"
    asked = steps_of(workflow()["jobs"]["tests"])[1]
    # The two words lead to the two targets, and the sample is the one that prints nothing.
    assert 'sample) echo "target=bigquery_sample"' in asked["run"]
    assert 'full) echo "target=bigquery"' in asked["run"]
    assert asked["env"] == {"BY_HAND": "${{ inputs.data }}"}
    assert REQUEST.read_text(encoding="utf-8").split()[0] in ("sample", "full")
