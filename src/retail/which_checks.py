"""Decide whether GitHub has to build the sample in BigQuery for a change.

GitHub runs two kinds of checks on every change to main (.github/workflows/ci.yml). The
first kind needs no data: the code style, all tests, and whether the SQL project is valid.
The second kind, "the data checks", builds every table from a tenth of the customers in
BigQuery. Each such run reads about 13 GiB there, of the 1,024 GiB that are free in a month.

A change to a page, a chart, a saved table or a test reads nothing in BigQuery. The data
checks would build exactly the tables that the last run built, and find what the last run
found. So for such a change they are skipped. The first kind of checks runs every time.

The rule, in three steps:

1. Find the last commit of main for which the data checks ran and passed. GitHub knows
   that: this file asks it for the earlier runs of the checks.
2. List every file that differs between that commit and this one. That covers every push
   since then, also one whose checks were stopped or skipped.
3. Skip the data checks only if every one of those files is something that the data checks
   never read (MAY_BE_SKIPPED below).

Whenever something is not clear, the data checks run: no earlier run is found, GitHub does
not answer, the earlier commit is not in the history, or git fails. Skipping is the
exception, and it has to be earned.

A test reads what the data checks run and makes sure that none of it is among the files
that may be skipped (tests/test_which_checks.py).

    PYTHONPATH=src python3 -m retail.which_checks

The job on GitHub starts it like this, before the tools are installed. So this file uses
nothing but Python itself. It prints the names of files of this public repository and of
commits, and nothing else. It never prints the token it asks GitHub with.
"""

from __future__ import annotations

import fnmatch
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from collections.abc import Callable

# The file of the checks, and the name of the job in it that builds the sample in BigQuery.
# A test makes sure that the job has this name.
WORKFLOW = "ci.yml"
DATA_CHECKS = "Data checks on a tenth of the customers, in BigQuery"
# How far back the earlier runs are looked through.
RUNS_TO_LOOK_AT = 30

# What the data checks never read. A path may be skipped if it lies in one of the folders,
# is one of the files, or fits one of the patterns.
#
#   docs/, README.md, CLAUDE.md   pages and charts
#   reports/                      the saved result tables, which the pages are written from
#   tests/                        the tests. The first kind of checks runs them.
#   .claude/                      notes for the assistant that helps to build the project
#   briefs/                       the weekly briefs: pages that the weekly job writes
#                                 from saved tables of totals, for a person to read
#   the patterns                  the code that writes a page or draws its charts
#
# Everything else makes the data checks run: the SQL project in dbt/, the jobs in src/,
# the list of result tables, the tools and their versions, and the jobs on GitHub.
FOLDERS_THAT_MAY_BE_SKIPPED = ("docs/", "reports/", "tests/", ".claude/", "briefs/")
FILES_THAT_MAY_BE_SKIPPED = ("README.md", "CLAUDE.md")
PATTERNS_THAT_MAY_BE_SKIPPED = (
    "src/retail/reports/*_page.py",
    "src/retail/reports/*_charts.py",
    "src/retail/reports/charts.py",
    "src/retail/reports/findings.py",
    "src/retail/reports/collect_answers.py",
)

Ask = Callable[[str], dict]


def may_be_skipped(path: str) -> bool:
    """Whether a file is one that the data checks never read."""
    if path in FILES_THAT_MAY_BE_SKIPPED:
        return True
    if path.startswith(FOLDERS_THAT_MAY_BE_SKIPPED):
        return True
    # A pattern names a file in one folder. "*" stands for a part of a file name there, and
    # never for a path through further folders.
    return any(
        path.count("/") == pattern.count("/") and fnmatch.fnmatchcase(path, pattern)
        for pattern in PATTERNS_THAT_MAY_BE_SKIPPED
    )


def last_checked_commit(ask: Ask, repository: str, this_run: int) -> str | None:
    """The newest commit of main whose data checks ran and passed, or nothing.

    GitHub lists the runs of the checks with the newest first. A run in which the data
    checks were skipped, stopped or failed does not count, and neither does this run.
    """
    runs = ask(
        f"repos/{repository}/actions/workflows/{WORKFLOW}/runs"
        f"?branch=main&per_page={RUNS_TO_LOOK_AT}"
    )["workflow_runs"]
    for run in runs:
        if run["id"] == this_run:
            continue
        jobs = ask(f"repos/{repository}/actions/runs/{run['id']}/jobs?per_page=100")["jobs"]
        if any(job["name"] == DATA_CHECKS and job["conclusion"] == "success" for job in jobs):
            return run["head_sha"]
    return None


def changed_files(before: str, after: str, run=subprocess.run) -> list[str] | None:
    """Every file that differs between two commits, or nothing if git cannot say.

    A file that was moved is listed under its old name and under its new one. So a file
    that leaves the SQL project is not mistaken for a new page.
    """
    result = run(
        ["git", "diff", "--name-only", "--no-renames", before, after],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    return [line for line in result.stdout.splitlines() if line]


def decide(base: str | None, files: list[str] | None) -> tuple[bool, list[str]]:
    """Whether the data checks have to run, and the reasons in plain words."""
    if base is None:
        return True, ["No earlier run of the data checks was found that passed."]
    if files is None:
        return True, [f"Git could not compare this commit with {base[:7]}."]
    reads = [path for path in files if not may_be_skipped(path)]
    said = [
        f"The data checks last passed on commit {base[:7]}.",
        f"{len(files)} files differ between that commit and this one.",
    ]
    if not reads:
        return False, [*said, "None of them is read by the data checks."]
    said.append(f"{len(reads)} of them are read by the data checks:")
    said += [f"  {path}" for path in reads[:20]]
    if len(reads) > 20:
        said.append(f"  and {len(reads) - 20} more")
    return True, said


def ask_github(token: str, api: str) -> Ask:
    """A function that asks GitHub one question and returns the answer."""

    def ask(path: str) -> dict:
        request = urllib.request.Request(
            f"{api}/{path}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        with urllib.request.urlopen(request, timeout=30) as answer:
            return json.load(answer)

    return ask


def main() -> int:
    repository = os.environ.get("GITHUB_REPOSITORY", "")
    commit = os.environ.get("GITHUB_SHA", "")
    token = os.environ.get("GITHUB_TOKEN", "")
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    try:
        if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
            # Somebody started the checks by hand. That is a way to ask for all of them.
            run_them, said = True, ["The checks were started by hand."]
        else:
            this_run = int(os.environ.get("GITHUB_RUN_ID", ""))
            if not (repository and commit and token):
                raise ValueError("a setting is missing")
            base = last_checked_commit(ask_github(token, api), repository, this_run)
            files = None if base is None else changed_files(base, commit)
            run_them, said = decide(base, files)
    except (ValueError, KeyError, TypeError, OSError, urllib.error.URLError) as problem:
        # Whatever went wrong: the data checks run. The kind of problem is named, and
        # nothing of its text, which could hold an address with a token in it.
        run_them, said = True, [f"The earlier runs could not be read ({type(problem).__name__})."]

    for line in said:
        print(line)
    print("The data checks run." if run_them else "The data checks are skipped for this change.")
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as handle:
            handle.write(f"data_checks={'true' if run_them else 'false'}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
