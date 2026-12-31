"""The rule that decides whether GitHub builds the sample in BigQuery for a change.

GitHub's checks have a part that needs no data and a part that builds every table from a
tenth of the customers in BigQuery, "the data checks". The data checks are skipped for a
change that touches nothing they read (src/retail/which_checks.py). That saves the free
monthly allowance of BigQuery, and it must never let a change to SQL or to a job go
unchecked. These tests make sure of three things:

1. The rule itself: which files may be skipped, and that the data checks run whenever
   something is not clear.
2. That nothing which the data checks run is among the files that may be skipped. The test
   reads the job on GitHub, follows what its programs import, and compares.
3. That the job on GitHub is wired as the rule expects.

Nothing here asks GitHub anything: a stand-in answers in its place.
"""

from __future__ import annotations

import ast
import re
import subprocess
import urllib.error
from pathlib import Path

import pytest
import yaml

from retail import which_checks
from retail.which_checks import (
    DATA_CHECKS,
    RUNS_TO_LOOK_AT,
    WORKFLOW,
    changed_files,
    decide,
    last_checked_commit,
    may_be_skipped,
)

ROOT = Path(__file__).parents[1]
CHECKS = yaml.safe_load((ROOT / ".github" / "workflows" / WORKFLOW).read_text(encoding="utf-8"))
# The two commits of the made-up answers below.
CHECKED, THIS = "a" * 40, "b" * 40

# ----------------------------------------------------------------------------------------
# Which files may be skipped
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "README.md",
        "CLAUDE.md",
        "docs/decisions.md",
        "docs/charts/discount_score/by_week.png",
        "docs/walkthroughs/stage_3.md",
        "reports/discount_score/discount_score_weekly.csv",
        "reports/discount_score/source.json",
        "tests/test_discount_score.py",
        "tests/test_final_list.py",
        "tests/test_voucher_rule.py",
        "tests/local_bench.py",
        ".claude/skills/recsys-pipeline-architect/SKILL.md",
        "src/retail/reports/voucher_page.py",
        "src/retail/reports/voucher_charts.py",
        "src/retail/reports/voucher_rule_page.py",
        "src/retail/reports/voucher_rule_charts.py",
        "reports/voucher_rule/voucher_rule_check.csv",
        "src/retail/reports/charts.py",
        "src/retail/reports/findings.py",
        "src/retail/reports/collect_answers.py",
        # The weekly briefs, and the pages of stage 6 with the code that writes them.
        "briefs/2026-12-30_week-from-2020-07-01.md",
        "briefs/trial/week-from-2020-07-01.md",
        "briefs/.gitkeep",
        "docs/weekly_brief.md",
        "reports/brief_trial/read_by_hand.json",
        "reports/model_test/result.json",
        "src/retail/reports/assistant_page.py",
        "src/retail/reports/brief_page.py",
        "src/retail/reports/every_page.py",
    ],
)
def test_a_page_a_chart_a_saved_table_or_a_test_may_be_skipped(path):
    assert may_be_skipped(path)


@pytest.mark.parametrize(
    "path",
    [
        # The SQL project.
        "dbt/models/marts/fct_discount_scores.sql",
        "dbt/models/marts/fct_final_list.sql",
        "dbt/models/reporting/reporting.yml",
        "dbt/tests/discount_scores_follow_their_rule.sql",
        "dbt/macros/discount_score.sql",
        "dbt/macros/final_list.sql",
        "dbt/macros/voucher_rule.sql",
        "dbt/models/marts/dim_voucher_customers.sql",
        "dbt/models/reporting/voucher_rule_check.sql",
        "dbt/dbt_project.yml",
        "dbt/profiles.yml",
        # The jobs, the rules of the tables that may be printed, and the settings of a step.
        "src/retail/replay/live_lists.py",
        "src/retail/final_list/order_customers.py",
        "src/retail/final_list/list_products.py",
        "src/retail/final_list/plan.py",
        "src/retail/discount/learn_voucher_rule.py",
        "src/retail/discount/rule_plan.py",
        "src/retail/propensity/plan.py",
        "src/retail/recommend/pipeline.py",
        "src/retail/ingest/load_raw.py",
        "src/retail/reports/answers.py",
        "src/retail/reports/export_answers.py",
        "src/retail/reports/discount_score.py",
        "src/retail/reports/final_list.py",
        "src/retail/reports/voucher_readout.py",
        # The check of step 3.2 is no page, though its name starts like one of the pages.
        "src/retail/reports/voucher_rule.py",
        "src/retail/which_checks.py",
        "src/retail/__init__.py",
        # The tools, and the jobs on GitHub.
        "pyproject.toml",
        "uv.lock",
        ".github/workflows/ci.yml",
        ".github/workflows/build_tables.yml",
        ".github/workflows/build_final_list.yml",
        ".github/workflows/build_discount_tables.yml",
        ".gitignore",
        # The code and the jobs of stage 6: the assistant, the models and the weekly brief.
        "src/retail/assistant/ask.py",
        "src/retail/assistant/guard.py",
        "src/retail/assistant/questions.json",
        "src/retail/assistant/tables.json",
        "src/retail/ai/local.py",
        "src/retail/brief/words.py",
        "src/retail/brief/publish.py",
        ".github/workflows/weekly.yml",
        ".github/workflows/ask_the_data.yml",
        # A folder that only sounds like the folder of the briefs.
        "src/retail/brief/briefs/page.md",
        "more/briefs/page.md",
        # Names that only look like something that may be skipped.
        "src/retail/replay/some_page.py",
        "src/retail/reports/deeper/some_page.py",
        "src/retail/reports/page.py",
        "src/retail/reports/charts.py.orig",
        "dbt/docs/overview.md",
        "docs",
        "README.md.sql",
        "more/README.md",
        "more/docs/page.md",
    ],
)
def test_everything_else_makes_the_data_checks_run(path):
    assert not may_be_skipped(path)


def test_what_may_be_skipped_in_this_repository_is_what_the_rule_means():
    """Every file of the repository that may be skipped is a page, a saved table, a test,
    a note, or code in the folder of the pages."""
    listed = subprocess.run(
        ["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    skipped = [path for path in listed if may_be_skipped(path)]
    assert len(skipped) > 100
    for path in skipped:
        assert path.startswith(
            ("docs/", "reports/", "tests/", ".claude/", "briefs/", "src/retail/reports/")
        ) or path in ("README.md", "CLAUDE.md"), path
    # No SQL, no job on GitHub and no list of tools is among them.
    assert not [path for path in skipped if path.startswith(("dbt/", ".github/"))]
    assert not [path for path in skipped if path.endswith((".sql", ".toml", ".lock", ".yml"))]
    # The code that may be skipped writes pages and charts, and all of it is still there.
    code = sorted(path for path in skipped if path.startswith("src/"))
    assert all(
        re.fullmatch(
            r"src/retail/reports/([a-z_]+_(page|charts)|charts|findings|collect_answers)\.py", path
        )
        for path in code
    )
    assert {"src/retail/reports/charts.py", "src/retail/reports/findings.py"} <= set(code)
    for pattern in which_checks.PATTERNS_THAT_MAY_BE_SKIPPED:
        assert list(ROOT.glob(pattern)), f"nothing fits {pattern}"


# ----------------------------------------------------------------------------------------
# The decision
# ----------------------------------------------------------------------------------------


def test_a_change_to_pages_alone_skips_the_data_checks():
    run_them, said = decide(CHECKED, ["docs/discount_score.md", "README.md", "tests/test_pages.py"])
    assert not run_them
    assert said == [
        "The data checks last passed on commit aaaaaaa.",
        "3 files differ between that commit and this one.",
        "None of them is read by the data checks.",
    ]


def test_one_file_of_the_sql_project_among_many_pages_makes_them_run():
    pages = [f"docs/page_{number}.md" for number in range(40)]
    run_them, said = decide(CHECKED, [*pages, "dbt/models/marts/fct_purchases.sql"])
    assert run_them
    assert "1 of them are read by the data checks:" in said
    assert "  dbt/models/marts/fct_purchases.sql" in said


def test_a_long_list_of_files_is_cut_in_the_log():
    files = [f"dbt/models/reporting/table_{number}.sql" for number in range(25)]
    run_them, said = decide(CHECKED, files)
    assert run_them
    assert sum(1 for line in said if line.startswith("  dbt/")) == 20
    assert said[-1] == "  and 5 more"


def test_no_difference_at_all_skips_them():
    assert decide(CHECKED, []) == (
        False,
        [
            "The data checks last passed on commit aaaaaaa.",
            "0 files differ between that commit and this one.",
            "None of them is read by the data checks.",
        ],
    )


def test_they_run_whenever_something_is_not_clear():
    # No earlier run that passed.
    assert decide(None, None) == (
        True,
        ["No earlier run of the data checks was found that passed."],
    )
    assert decide(None, ["docs/page.md"])[0] is True
    # Git cannot compare the two commits.
    assert decide(CHECKED, None) == (True, ["Git could not compare this commit with aaaaaaa."])


# ----------------------------------------------------------------------------------------
# The last commit whose data checks passed
# ----------------------------------------------------------------------------------------


def made_up_github(runs: list[tuple[int, str, str | None]]):
    """A stand-in for GitHub: runs of the checks, the newest first.

    Each run has its number, its commit, and how the data checks ended in it. None means
    that the run had no such job, as a run on a pull request has none.
    """
    asked = []

    def ask(path: str) -> dict:
        asked.append(path)
        if path.startswith("repos/someone/project/actions/workflows/"):
            assert path == (
                f"repos/someone/project/actions/workflows/{WORKFLOW}/runs"
                f"?branch=main&per_page={RUNS_TO_LOOK_AT}"
            )
            return {"workflow_runs": [{"id": number, "head_sha": sha} for number, sha, _ in runs]}
        found = re.fullmatch(r"repos/someone/project/actions/runs/(\d+)/jobs\?per_page=100", path)
        assert found, path
        ended = {number: how for number, _, how in runs}[int(found[1])]
        jobs = [{"name": "Code style, tests, SQL project", "conclusion": "success"}]
        if ended is not None:
            jobs.append({"name": DATA_CHECKS, "conclusion": ended})
        return {"jobs": jobs}

    return ask, asked


def test_the_newest_run_whose_data_checks_passed_gives_the_commit():
    ask, asked = made_up_github(
        [
            (9, THIS, None),
            (8, "8" * 40, "skipped"),
            (7, "7" * 40, "cancelled"),
            (6, "6" * 40, "failure"),
            (5, "5" * 40, None),
            (4, CHECKED, "success"),
            (3, "3" * 40, "success"),
        ]
    )
    assert last_checked_commit(ask, "someone/project", this_run=9) == CHECKED
    # It stops asking at the first run that counts, and never asks about itself.
    assert [path for path in asked if "/jobs" in path] == [
        f"repos/someone/project/actions/runs/{number}/jobs?per_page=100"
        for number in (8, 7, 6, 5, 4)
    ]


def test_a_run_does_not_count_itself():
    """This run's own data checks have not run yet. An earlier attempt of the same run,
    which GitHub lists under the same number, must not make it skip itself."""
    ask, _ = made_up_github([(9, THIS, "success"), (4, CHECKED, "success")])
    assert last_checked_commit(ask, "someone/project", this_run=9) == CHECKED


def test_without_a_run_that_passed_there_is_no_commit():
    ask, _ = made_up_github([(9, THIS, None), (8, "8" * 40, "skipped"), (7, "7" * 40, "failure")])
    assert last_checked_commit(ask, "someone/project", this_run=9) is None
    ask, _ = made_up_github([])
    assert last_checked_commit(ask, "someone/project", this_run=9) is None


# ----------------------------------------------------------------------------------------
# The files that differ between two commits
# ----------------------------------------------------------------------------------------


def git(folder: Path, *words: str) -> str:
    return subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *words],
        cwd=folder,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


@pytest.fixture
def made_up_repository(tmp_path, monkeypatch):
    """A small repository with three commits, and the names of the commits."""
    git(tmp_path, "init", "--quiet")
    (tmp_path / "dbt").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "dbt" / "table.sql").write_text("select 1\n" * 30, encoding="utf-8")
    (tmp_path / "docs" / "page.md").write_text("A page.\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "--quiet", "-m", "first")
    first = git(tmp_path, "rev-parse", "HEAD")
    (tmp_path / "docs" / "page.md").write_text("A page, changed.\n", encoding="utf-8")
    git(tmp_path, "commit", "--quiet", "-am", "second")
    second = git(tmp_path, "rev-parse", "HEAD")
    # A file leaves the SQL project and turns up among the pages, unchanged.
    git(tmp_path, "mv", "dbt/table.sql", "docs/table.sql")
    git(tmp_path, "commit", "--quiet", "-m", "third")
    third = git(tmp_path, "rev-parse", "HEAD")
    monkeypatch.chdir(tmp_path)
    return first, second, third


def test_the_files_between_two_commits_are_listed(made_up_repository):
    first, second, third = made_up_repository
    assert changed_files(first, second) == ["docs/page.md"]
    assert changed_files(second, second) == []
    # Several pushes are covered at once.
    assert set(changed_files(first, third)) == {"docs/page.md", "dbt/table.sql", "docs/table.sql"}


def test_a_moved_file_is_listed_under_its_old_name_too(made_up_repository):
    """Otherwise a file that leaves the SQL project would look like a new page."""
    _, second, third = made_up_repository
    files = changed_files(second, third)
    assert sorted(files) == ["dbt/table.sql", "docs/table.sql"]
    assert decide(second, files)[0] is True


def test_a_commit_that_git_does_not_know_gives_no_list(made_up_repository):
    first, _, _ = made_up_repository
    assert changed_files("c" * 40, first) is None
    assert decide("c" * 40, changed_files("c" * 40, first))[0] is True


# ----------------------------------------------------------------------------------------
# The whole program, as the job on GitHub starts it
# ----------------------------------------------------------------------------------------

TOKEN = "made-up-token-that-must-never-be-printed"


@pytest.fixture
def as_on_github(tmp_path, monkeypatch):
    """The settings that GitHub hands to a job, with a file for what the job says back."""
    output = tmp_path / "output.txt"
    monkeypatch.setenv("GITHUB_REPOSITORY", "someone/project")
    monkeypatch.setenv("GITHUB_SHA", THIS)
    monkeypatch.setenv("GITHUB_RUN_ID", "9")
    monkeypatch.setenv("GITHUB_TOKEN", TOKEN)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.delenv("GITHUB_API_URL", raising=False)
    return output


def run_the_program(monkeypatch, runs, files) -> None:
    ask, _ = made_up_github(runs)
    monkeypatch.setattr(which_checks, "ask_github", lambda token, api: ask)
    monkeypatch.setattr(which_checks, "changed_files", lambda before, after: files)
    assert which_checks.main() == 0


def test_the_program_skips_the_data_checks_for_pages(as_on_github, monkeypatch, capsys):
    run_the_program(monkeypatch, [(9, THIS, None), (4, CHECKED, "success")], ["docs/page.md"])
    assert as_on_github.read_text(encoding="utf-8") == "data_checks=false\n"
    printed = capsys.readouterr().out
    assert printed.endswith("The data checks are skipped for this change.\n")
    assert TOKEN not in printed


def test_the_program_runs_the_data_checks_for_sql(as_on_github, monkeypatch, capsys):
    run_the_program(
        monkeypatch, [(9, THIS, None), (4, CHECKED, "success")], ["docs/page.md", "dbt/a.sql"]
    )
    assert as_on_github.read_text(encoding="utf-8") == "data_checks=true\n"
    printed = capsys.readouterr().out
    assert "  dbt/a.sql" in printed and printed.endswith("The data checks run.\n")
    assert TOKEN not in printed


def test_the_program_runs_them_when_started_by_hand(as_on_github, monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    run_the_program(monkeypatch, [(9, THIS, None), (4, CHECKED, "success")], ["docs/page.md"])
    assert as_on_github.read_text(encoding="utf-8") == "data_checks=true\n"
    assert "The checks were started by hand." in capsys.readouterr().out


@pytest.mark.parametrize(
    "problem",
    [
        urllib.error.URLError("no answer"),
        urllib.error.HTTPError(f"https://example.com/?token={TOKEN}", 403, "no", None, None),
        TimeoutError("too slow"),
        KeyError("workflow_runs"),
        ValueError("not JSON"),
    ],
)
def test_the_program_runs_them_when_github_does_not_answer(
    as_on_github, monkeypatch, capsys, problem
):
    def ask(path: str) -> dict:
        raise problem

    monkeypatch.setattr(which_checks, "ask_github", lambda token, api: ask)
    assert which_checks.main() == 0
    assert as_on_github.read_text(encoding="utf-8") == "data_checks=true\n"
    printed = capsys.readouterr().out
    assert "The earlier runs could not be read" in printed
    # Nothing of the problem's own text is printed: it could hold an address with a token.
    assert TOKEN not in printed and "example.com" not in printed


@pytest.mark.parametrize(
    "missing", ["GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_TOKEN", "GITHUB_RUN_ID"]
)
def test_the_program_runs_them_when_a_setting_is_missing(
    as_on_github, monkeypatch, capsys, missing
):
    monkeypatch.delenv(missing)
    run_the_program(monkeypatch, [(9, THIS, None), (4, CHECKED, "success")], ["docs/page.md"])
    assert as_on_github.read_text(encoding="utf-8") == "data_checks=true\n"
    assert TOKEN not in capsys.readouterr().out


def test_the_program_asks_github_with_the_token_and_prints_none_of_it(monkeypatch):
    """The question goes to GitHub's own address, with the token in a header."""
    sent = {}

    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *problem):
            return False

        def read(self, *size):
            return b'{"workflow_runs": []}'

    def urlopen(request, timeout):
        sent["address"] = request.full_url
        sent["headers"] = dict(request.header_items())
        sent["timeout"] = timeout
        return Answer()

    monkeypatch.setattr(which_checks.urllib.request, "urlopen", urlopen)
    ask = which_checks.ask_github(TOKEN, "https://api.github.com")
    assert ask("repos/someone/project/actions/runs/1/jobs") == {"workflow_runs": []}
    assert sent["address"] == "https://api.github.com/repos/someone/project/actions/runs/1/jobs"
    assert sent["headers"]["Authorization"] == f"Bearer {TOKEN}"
    assert TOKEN not in sent["address"] and sent["timeout"] == 30


# ----------------------------------------------------------------------------------------
# The job on GitHub
# ----------------------------------------------------------------------------------------


def test_the_data_checks_have_the_name_that_the_rule_looks_for():
    assert CHECKS["jobs"]["sample"]["name"] == DATA_CHECKS
    assert (ROOT / ".github" / "workflows" / WORKFLOW).is_file()


def test_the_data_checks_wait_for_the_decision():
    sample = CHECKS["jobs"]["sample"]
    assert sample["needs"] == ["checks", "changes"]
    assert sample["if"] == (
        "github.event_name != 'pull_request' && needs.changes.outputs.data_checks == 'true'"
    )
    changes = CHECKS["jobs"]["changes"]
    assert changes["if"] == "github.event_name != 'pull_request'"
    assert changes["outputs"] == {"data_checks": "${{ steps.decide.outputs.data_checks }}"}
    # It may read the earlier runs and the files, and change nothing.
    assert changes["permissions"] == {"contents": "read", "actions": "read"}
    checkout, decide_step = changes["steps"]
    # The whole history, so that this commit can be compared with an earlier one.
    assert checkout["with"] == {"persist-credentials": False, "fetch-depth": 0}
    assert decide_step["id"] == "decide"
    assert decide_step["env"] == {"GITHUB_TOKEN": "${{ github.token }}"}
    assert decide_step["run"].strip() == "PYTHONPATH=src python3 -m retail.which_checks"
    # The tests run on every change, whatever the decision.
    assert "needs" not in CHECKS["jobs"]["checks"] and "if" not in CHECKS["jobs"]["checks"]
    # A hand-started run is a way to ask for all checks. True is how YAML reads "on".
    assert "workflow_dispatch" in CHECKS[True]


def test_the_program_needs_nothing_but_python():
    """The job starts it before the tools are installed."""
    tree = ast.parse((ROOT / "src" / "retail" / "which_checks.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {name.name.split(".")[0] for name in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module.split(".")[0])
    assert imported <= {
        "__future__",
        "collections",
        "fnmatch",
        "json",
        "os",
        "subprocess",
        "sys",
        "urllib",
    }


def file_of(module: str) -> Path | None:
    """The file of a module of this project, or nothing for a module from elsewhere."""
    path = ROOT / "src" / Path(*module.split("."))
    if path.with_suffix(".py").is_file():
        return path.with_suffix(".py")
    if (path / "__init__.py").is_file():
        return path / "__init__.py"
    return None


def everything_imported_by(module: str) -> set[Path]:
    """The file of a module and of every module of this project that it imports, and so on."""
    found: set[Path] = set()
    waiting = [module]
    while waiting:
        name = waiting.pop()
        # A module brings the packages above it along.
        parts = name.split(".")
        for length in range(1, len(parts) + 1):
            path = file_of(".".join(parts[:length]))
            if path is None or path in found:
                continue
            found.add(path)
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    waiting += [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    assert node.level == 0, f"{path} imports by a relative name"
                    waiting.append(node.module)
                    # "from retail.recommend import rank_products" names a module too.
                    waiting += [f"{node.module}.{alias.name}" for alias in node.names]
    return found


def programs_of(job: dict) -> tuple[set[str], set[str]]:
    """The Python programs that a job starts, and the other tools that it starts."""
    programs, tools = set(), set()
    for step in job["steps"]:
        for line in step.get("run", "").splitlines():
            words = line.split()
            if not words:
                continue
            assert words[:2] == ["uv", "sync"] or words[:2] == ["uv", "run"], line
            if words[:4] == ["uv", "run", "python", "-m"]:
                programs.add(words[4])
            elif words[:2] == ["uv", "run"] and not words[2].startswith("--"):
                tools.add(words[2])
            else:
                tools.add("uv sync")
    return programs, tools


def test_nothing_that_the_data_checks_run_may_be_skipped():
    """Follow every program of the data checks through what it imports."""
    programs, tools = programs_of(CHECKS["jobs"]["sample"])
    assert programs == {
        "retail.propensity.compare_models",
        "retail.replay.live_weeks",
        "retail.recommend.rank_products",
        "retail.replay.live_lists",
        "retail.final_list.order_customers",
        "retail.final_list.list_products",
        "retail.discount.learn_voucher_rule",
        "retail.reports.export_answers",
    }
    read = set()
    for program in programs:
        files = everything_imported_by(program)
        assert len(files) >= 3, program
        read |= {path.relative_to(ROOT).as_posix() for path in files}
    assert "src/retail/reports/answers.py" in read and "src/retail/propensity/plan.py" in read
    assert [path for path in sorted(read) if may_be_skipped(path)] == []
    # The other tools: dbt reads the SQL project, and uv the list of tools and versions.
    assert tools == {"dbt", "uv sync"}
    for path in ("dbt/dbt_project.yml", "dbt/profiles.yml", "pyproject.toml", "uv.lock"):
        assert (ROOT / path).is_file() and not may_be_skipped(path)
    for path in (ROOT / "dbt").rglob("*"):
        if path.is_file() and "target" not in path.parts and "logs" not in path.parts:
            assert not may_be_skipped(path.relative_to(ROOT).as_posix())
    # And the job itself.
    assert not may_be_skipped(f".github/workflows/{WORKFLOW}")


def test_the_code_of_the_pages_is_run_by_no_job_of_the_data_checks():
    """The other way round: what may be skipped in src is imported by none of them."""
    programs, _ = programs_of(CHECKS["jobs"]["sample"])
    read = set().union(*(everything_imported_by(program) for program in programs))
    pages = [
        path
        for path in (ROOT / "src").rglob("*.py")
        if may_be_skipped(path.relative_to(ROOT).as_posix())
    ]
    assert len(pages) >= 20
    assert not read & set(pages)
