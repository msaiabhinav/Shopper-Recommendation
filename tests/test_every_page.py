"""One command writes every result page again.

`python -m retail.reports.every_page` runs the commands of the pages one after the other.
These tests make sure that no page is forgotten, that the order is the one the pages need,
and that the command stops at the first problem. That each page comes out as it is in the
repository is tested with each page, in the test file of that page.
"""

from __future__ import annotations

import importlib
import types
from pathlib import Path

import pytest

from retail.reports import every_page

ROOT = Path(__file__).parents[1]
REPORTS = ROOT / "src" / "retail" / "reports"
# The fourteen result pages, in the order of the steps as `CLAUDE.md` lists them.
THE_FOURTEEN = (
    "findings",
    "markdown_page",
    "target_page",
    "model_page",
    "replay_page",
    "groups_page",
    "moves_page",
    "lists_page",
    "ranked_page",
    "judged_page",
    "voucher_page",
    "score_page",
    "final_page",
    "voucher_rule_page",
)


def test_no_command_that_writes_a_page_is_forgotten():
    # Every module whose name ends in `_page` writes a page, apart from the one that runs
    # them all. `findings` writes the first page, and `project_tests` the table of the tests.
    on_disk = {path.stem for path in REPORTS.glob("*_page.py")} - {"every_page"}

    assert on_disk | {"findings", "project_tests"} == set(every_page.IN_THIS_ORDER)
    assert len(every_page.IN_THIS_ORDER) == len(set(every_page.IN_THIS_ORDER)) == 19


def test_the_commands_run_in_the_order_that_the_pages_need():
    order = every_page.IN_THIS_ORDER

    assert order[:14] == THE_FOURTEEN
    # The table of the tests is written from the saved tables before its page is written,
    # then comes the page of the test design, and last the two pages of stage 6.
    assert order[14:] == (
        "project_tests",
        "project_tests_page",
        "retailer_test_page",
        "assistant_page",
        "brief_page",
    )


@pytest.mark.parametrize("name", every_page.IN_THIS_ORDER)
def test_every_command_can_be_started_in_the_same_way(name):
    command = importlib.import_module(f"retail.reports.{name}")

    assert callable(command.main)
    assert (REPORTS / f"{name}.py").is_file()


def test_the_command_runs_them_all_and_says_so(monkeypatch, capsys):
    started = []

    def stand_in(name):
        started.append(name)
        return types.SimpleNamespace(main=lambda: 0)

    monkeypatch.setattr(every_page.importlib, "import_module", stand_in)

    assert every_page.main() == 0
    assert started == [f"retail.reports.{name}" for name in every_page.IN_THIS_ORDER]
    assert "All 19 commands ran to their end." in capsys.readouterr().out


def test_the_command_stops_at_the_first_problem(monkeypatch, capsys):
    started = []

    def stand_in(name):
        started.append(name)
        answer = 1 if name.endswith(".replay_page") else 0
        return types.SimpleNamespace(main=lambda: answer)

    monkeypatch.setattr(every_page.importlib, "import_module", stand_in)

    assert every_page.main() == 1
    assert started[-1] == "retail.reports.replay_page"
    assert len(started) == 5
    printed = capsys.readouterr().out
    assert "Stopped at retail.reports.replay_page." in printed
    assert "commands ran to their end" not in printed


def test_the_command_may_skip_the_checks_in_bigquery_like_the_pages_it_writes():
    from retail import which_checks

    assert which_checks.may_be_skipped("src/retail/reports/every_page.py")


def test_the_pages_say_how_the_command_is_started():
    command = "python -m retail.reports.every_page"

    for name in ("README.md", "CLAUDE.md", "docs/result_tables.md"):
        # A page may break the command over two lines.
        in_one_line = " ".join((ROOT / name).read_text(encoding="utf-8").split())
        assert command in in_one_line, name
