"""Write every result page of the project again, with one command.

    uv run python -m retail.reports.every_page

Code writes the result pages from the saved result tables in `reports/`. Each page has a
command of its own, and after a new print of the tables all of them have to run, in a fixed
order: the fourteen result pages first, then the two files of the table of the tests, then
the page of that table, and then the page of the test design. The last two are the pages of
stage 6. They read no result table: the page of the assistant is written from the saved
records of the test of the models, and the page of the weekly brief from the saved records
of its trial. This module runs all of them one after the other and stops at the first one
that reports a problem.

It reads nothing in BigQuery and needs no account and no key, so a fresh clone of the
repository can run it. If the saved tables are the ones that the pages were written from,
every page comes out as it is in the repository.

The saved tables themselves are not fetched here. After a new print, run
`python -m retail.reports.collect_answers` first: `docs/result_tables.md` has the steps.
"""

from __future__ import annotations

import importlib
import sys

# The commands, in the order in which they have to run. The first fourteen write the result
# pages. `project_tests` writes the two files of the table of the tests from the saved
# tables, so it runs before the page of that table.
IN_THIS_ORDER = (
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
    "project_tests",
    "project_tests_page",
    "retailer_test_page",
    "assistant_page",
    "brief_page",
)


def main() -> int:
    for name in IN_THIS_ORDER:
        print(f"python -m retail.reports.{name}")
        command = importlib.import_module(f"retail.reports.{name}")
        if command.main() != 0:
            print(f"Stopped at retail.reports.{name}. The commands after it did not run.")
            return 1
    print(f"All {len(IN_THIS_ORDER)} commands ran to their end.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
