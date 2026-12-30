"""Save the printed result tables in this repository, as small CSV files.

The "Print the answers" job on GitHub prints each result table as CSV text between two marker
lines (export_answers.py). This file reads that text out of a saved copy of the job's log and
writes one file per table. The tables that belong together share a folder: the answers to the
ten business questions go into reports/business_questions, the tables of the markdown check
into reports/markdown_check, the tables on the target and the features of stage 2 into
reports/target_and_features, the tables of the model comparison into reports/model_comparison,
the tables of the replay into reports/replay, the tables of the customer groups into
reports/customer_groups, the tables of the moves between the groups into
reports/customer_moves, the tables of the two simple lists of products into
reports/simple_lists, the tables of the ranked list into reports/ranked_lists, the tables
of the judgement on the live weeks into reports/judged_lists, the tables of the read-out of
the voucher test into reports/voucher_test, the tables of the discount score into
reports/discount_score, the totals of the final list into reports/final_list and the tables
of the yes or no rule for vouchers into reports/voucher_rule (answers.py lists the fourteen
sets).

    uv run python -m retail.reports.collect_answers --log the_log.txt --run 1234567890

It is careful in three ways. Every table of the fixed list has to be in the log exactly once.
The fingerprint printed next to each table has to fit the text that arrived, so a copy that
was cut or changed on the way is refused. And every table has to pass the rules in answers.py
once more before it is written.

Each folder also gets a file "source.json". It says which run on GitHub the numbers come from,
and holds the fingerprint of every file. The saved tables are read back through saved_answers,
which compares the two. So a number that someone changes by hand in a CSV file is noticed.

Before the files are replaced, every table is compared with the copy saved before, and the
result is printed. The data does not change from one build to the next, so a count must not
change either, unless the SQL was changed on purpose. Only a sum of decimal numbers may differ
in its last digits: BigQuery adds the numbers in another order on every build.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    REPORTS,
    RESULT_TABLES,
    SMALLEST_GROUP,
    TABLE_SETS,
    AnswersError,
    TableSet,
    check_table,
    fingerprint,
    from_csv,
)

# Where the answers to the ten business questions are saved. The findings page reads them.
FOLDER = BUSINESS_QUESTIONS.folder
SOURCE_FILE = "source.json"

# GitHub puts the time in front of every line of a log, such as 2026-12-25T18:00:00.1234567Z.
TIME_IN_FRONT = re.compile(r"^\ufeff?[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.]+Z ")
BEGIN = re.compile(r"BEGIN TABLE ([a-z0-9_]+) \| ([0-9]+) rows \| fingerprint ([0-9a-f]{32})")
END = re.compile(r"END TABLE ([a-z0-9_]+)")
# The number of a run on GitHub. It is the last part of the address of the run's page.
RUN_NUMBER = re.compile(r"[0-9]{1,20}")
# Two decimal numbers that differ by less than this part of their size differ only in their
# last digits. A billionth is the tolerance that the checks in dbt use for sums as well.
LAST_DIGITS = 1e-9
CHANGED = "CHANGED"


def tables_in_log(log: str) -> dict[str, str]:
    """The CSV text of every result table in a log, by the name of the table."""
    found: dict[str, str] = {}
    name, expected_rows, expected_print, lines = None, 0, "", []
    for raw_line in log.splitlines():
        line = TIME_IN_FRONT.sub("", raw_line)
        begin, end = BEGIN.fullmatch(line), END.fullmatch(line)
        if begin:
            if name is not None:
                raise AnswersError(f"The table {name} has no end in the log.")
            name, expected_rows, expected_print = begin[1], int(begin[2]), begin[3]
            lines = []
        elif end:
            if end[1] != name:
                raise AnswersError(f"The log ends the table {end[1]} without starting it.")
            text = "".join(one + "\n" for one in lines)
            if fingerprint(text) != expected_print:
                raise AnswersError(f"The table {name} did not arrive as it was printed.")
            # The first line holds the names of the columns.
            if len(lines) - 1 != expected_rows:
                raise AnswersError(f"The table {name} has another number of rows than it says.")
            if name in found:
                raise AnswersError(f"The table {name} is in the log twice.")
            found[name] = text
            name = None
        elif name is not None:
            lines.append(line)
    if name is not None:
        raise AnswersError(f"The table {name} has no end in the log.")
    return found


def compared(before: str, now: str) -> str:
    """A few words on how a newly printed table differs from the copy saved before."""
    if before == now:
        return "the same in every digit"
    (old_names, old_rows), (new_names, new_rows) = from_csv(before), from_csv(now)
    if old_names != new_names:
        return f"{CHANGED}: it has other columns"
    if len(old_rows) != len(new_rows):
        return f"{CHANGED}: it has {len(new_rows)} rows, and had {len(old_rows)}"
    last_digits, changed = 0, []
    for number, (old_row, new_row) in enumerate(zip(old_rows, new_rows, strict=True), start=1):
        for name, old, new in zip(old_names, old_row, new_row, strict=True):
            if type(old) is type(new) and old == new:
                continue
            both_decimal = isinstance(old, float) and isinstance(new, float)
            if both_decimal and math.isclose(old, new, rel_tol=LAST_DIGITS, abs_tol=0.0):
                last_digits += 1
            else:
                changed.append(f"row {number}, column {name}")
    if changed:
        values = "1 value differs" if len(changed) == 1 else f"{len(changed)} values differ"
        return f"{CHANGED}: {values}, the first in {changed[0]}"
    numbers = "1 decimal number" if last_digits == 1 else f"{last_digits} decimal numbers"
    return f"the same, but for the last digits of {numbers}"


def changes(log: str, reports: Path) -> list[str]:
    """How each table in a log differs from the copy saved before: one line per table.

    Call this before collect, which replaces the saved copies.
    """
    found = tables_in_log(log)
    lines = []
    for table_set in TABLE_SETS:
        for table in table_set.tables:
            file = reports / table_set.name / f"{table.name}.csv"
            if table.name not in found:
                continue
            if not file.exists():
                lines.append(f"{table.name}: saved for the first time")
                continue
            before = file.read_text(encoding="utf-8")
            lines.append(f"{table.name}: {compared(before, found[table.name])}")
    return lines


def collect(log: str, run: str, reports: Path, smallest_group: int = SMALLEST_GROUP) -> list[str]:
    """Check every table in the log and write the files. Return the names of the tables.

    reports is the folder that holds one folder for each set of tables.
    """
    if not RUN_NUMBER.fullmatch(run):
        raise AnswersError("The number of the run on GitHub has to be a plain number.")
    found = tables_in_log(log)
    wanted = [table.name for table in RESULT_TABLES]
    missing = [name for name in wanted if name not in found]
    if missing:
        raise AnswersError(f"The log does not hold the table {missing[0]}.")
    unknown = sorted(set(found) - set(wanted))
    if unknown:
        raise AnswersError(f"The log holds a table that is not on the list: {unknown[0]}.")

    for table in RESULT_TABLES:
        names, rows = from_csv(found[table.name], table.names_products)
        check_table(table, names, rows, smallest_group)

    # Nothing is written before every table has passed.
    for table_set in TABLE_SETS:
        folder = reports / table_set.name
        folder.mkdir(parents=True, exist_ok=True)
        for old_file in folder.glob("*.csv"):
            old_file.unlink()
        names = [table.name for table in table_set.tables]
        for name in names:
            (folder / f"{name}.csv").write_text(found[name], encoding="utf-8", newline="")
        source = {
            "what": f"{table_set.what}, as BigQuery held them.",
            "github_run": run,
            "tables": {
                name: {
                    "rows": found[name].count("\n") - 1,
                    "fingerprint": fingerprint(found[name]),
                }
                for name in names
            },
        }
        (folder / SOURCE_FILE).write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
    return wanted


def saved_answers(
    table_set: TableSet = BUSINESS_QUESTIONS, folder: Path | None = None
) -> tuple[dict[str, list[dict[str, object]]], str]:
    """The saved tables of one set, and the number of the run on GitHub they come from.

    Each table is a list of rows, and each row gives its values by the name of the column.
    A file that no longer fits its fingerprint in source.json is refused: someone changed it.
    Without a folder, the tables are read from where collect puts them.
    """
    folder = table_set.folder if folder is None else folder
    try:
        source = json.loads((folder / SOURCE_FILE).read_text(encoding="utf-8"))
        texts = {
            table.name: (folder / f"{table.name}.csv").read_text(encoding="utf-8")
            for table in table_set.tables
        }
    except FileNotFoundError as problem:
        raise AnswersError(
            f"{problem.filename} is missing. Save the answers first: see collect_answers.py."
        ) from None
    tables = {}
    for table in table_set.tables:
        text = texts[table.name]
        if fingerprint(text) != source["tables"][table.name]["fingerprint"]:
            raise AnswersError(f"{table.name}.csv was changed after it was saved.")
        names, rows = from_csv(text, table.names_products)
        check_table(table, names, rows, SMALLEST_GROUP)
        tables[table.name] = [dict(zip(names, row, strict=True)) for row in rows]
    return tables, source["github_run"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Save the printed result tables as CSV files.")
    parser.add_argument("--log", type=Path, required=True, help="a saved copy of the job's log")
    parser.add_argument("--run", required=True, help="the number of the run on GitHub")
    parser.add_argument(
        "--reports",
        type=Path,
        default=REPORTS,
        help="the folder that holds one folder for each set of tables (default: reports)",
    )
    args = parser.parse_args(argv)
    try:
        log = args.log.read_text(encoding="utf-8")
        compared_with_before = changes(log, args.reports)
        names = collect(log, args.run, args.reports)
    except AnswersError as problem:
        print(f"Stopped: {problem}")
        return 1
    folders = ", ".join(str(args.reports / table_set.name) for table_set in TABLE_SETS)
    print(f"Saved {len(names)} tables in {folders}.")
    print("Compared with the tables that were saved before:")
    for line in compared_with_before:
        print(f"  {line}")
    if any(CHANGED in line for line in compared_with_before):
        print(
            "A table changed. The data is the same as before, so a changed count needs a "
            "reason, such as SQL that was changed on purpose. Find it before the tables are "
            "committed."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
