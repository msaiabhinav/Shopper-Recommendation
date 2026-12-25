"""Save the printed result tables in this repository, as small CSV files.

The "Print the answers" job on GitHub prints each result table as CSV text between two marker
lines (export_answers.py). This file reads that text out of a saved copy of the job's log and
writes one file per table. The tables that belong together share a folder: the answers to the
ten business questions go into reports/business_questions, and the tables of the markdown
check into reports/markdown_check (answers.py lists both sets).

    uv run python -m retail.reports.collect_answers --log the_log.txt --run 1234567890

It is careful in three ways. Every table of the fixed list has to be in the log exactly once.
The fingerprint printed next to each table has to fit the text that arrived, so a copy that
was cut or changed on the way is refused. And every table has to pass the rules in answers.py
once more before it is written.

Each folder also gets a file "source.json". It says which run on GitHub the numbers come from,
and holds the fingerprint of every file. The saved tables are read back through saved_answers,
which compares the two. So a number that someone changes by hand in a CSV file is noticed.
"""

from __future__ import annotations

import argparse
import json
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
        names, rows = from_csv(found[table.name])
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
        names, rows = from_csv(text)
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
        names = collect(args.log.read_text(encoding="utf-8"), args.run, args.reports)
    except AnswersError as problem:
        print(f"Stopped: {problem}")
        return 1
    folders = ", ".join(str(args.reports / table_set.name) for table_set in TABLE_SETS)
    print(f"Saved {len(names)} tables in {folders}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
