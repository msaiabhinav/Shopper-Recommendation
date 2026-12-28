"""Print the result tables, as BigQuery holds them.

These are the answers to the ten business questions, the tables of the markdown check and
the tables of every later step (answers.py lists them). The "Print the answers" job on
GitHub runs this file after "Build the tables" has built the result tables from the full
data:

    uv run python -m retail.reports.export_answers

Each result table is printed twice. Once as a table for people, on the page of the run. And
once as CSV text between two marker lines, with a fingerprint of the text. collect_answers.py
reads that text out of the log, checks the fingerprint and saves the table in this repository.
The charts and the pages with the results are made from those saved tables.

The log of a public repository is public. So every table has to pass the rules in answers.py
first: it must be a small table of totals. Two tables of step 4.3 show a few example
customers under neutral labels instead, with the products of their lists by name, and have
rules of their own there. If one table fails, nothing at all is printed.

The checks that GitHub runs on every change use the same code on the sample, with
"--check-only". That reads the tables and applies the rules, but prints no number: a number
from the sample is not a result.

Reading a whole small table this way is not a query, so BigQuery counts no data for it.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable
from datetime import date

from google.api_core.exceptions import GoogleAPICallError, NotFound
from google.cloud import bigquery

from retail.ingest.load_raw import LOCATION, without_quoted_text
from retail.reports.answers import (
    MAX_ROWS,
    RESULT_TABLES,
    SMALLEST_GROUP,
    TABLE_SETS,
    AnswersError,
    Columns,
    ResultTable,
    Rows,
    as_csv,
    check_table,
    fingerprint,
    in_order,
)

# The two marker lines around the CSV text of one table. collect_answers.py looks for them.
BEGIN = "BEGIN TABLE {name} | {rows} rows | fingerprint {fingerprint}"
END = "END TABLE {name}"

# Something that reads one result table by its name.
Reader = Callable[[str], tuple[Columns, Rows]]


def bigquery_reader(client: bigquery.Client, dataset: str) -> Reader:
    """Read result tables from one dataset in BigQuery."""

    def read(name: str) -> tuple[Columns, Rows]:
        try:
            # One row more than allowed is enough to see that a table is too long.
            found = client.list_rows(f"{client.project}.{dataset}.{name}", max_results=MAX_ROWS + 1)
            names = [field.name for field in found.schema]
            rows = [tuple(row.values()) for row in found]
        except NotFound:
            raise AnswersError(
                f"The table {dataset}.{name} does not exist. dbt has to build it first."
            ) from None
        except GoogleAPICallError as problem:
            raise AnswersError(without_quoted_text(str(problem.message))) from None
        return names, rows

    return read


def read_all(read: Reader, smallest_group: int) -> list[tuple[ResultTable, Columns, Rows]]:
    """Every result table, checked and in a fixed order of rows."""
    tables = []
    for table in RESULT_TABLES:
        names, rows = read(table.name)
        check_table(table, names, rows, smallest_group)
        tables.append((table, names, in_order(table, names, rows)))
    return tables


# Characters that Markdown reads as a mark and not as text. A plain label has none of them.
# The name of a product can have one, so each gets a backslash in front, which tells
# Markdown to show it as it is.
MARKS_OF_MARKDOWN = str.maketrans({mark: "\\" + mark for mark in "\\`*_[]<>~#"})


def for_people(value: object) -> str:
    """One value in the table on the page of the run. Long numbers are shortened here only."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return f"{value:,.4f}"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, date):
        return value.isoformat()
    # A bar would end the cell of the table.
    return str(value).replace("|", "/").translate(MARKS_OF_MARKDOWN)


def as_markdown(table: ResultTable, names: Columns, rows: Rows) -> str:
    """A Markdown table. GitHub shows it as a real table on the page of the run."""
    heading = f"Question {table.question}: {table.title}" if table.question else table.title
    lines = [
        f"### {heading}",
        "",
        f"Table `{table.name}`",
        "",
        "| " + " | ".join(name.replace("_", " ") for name in names) + " |",
        "|" + " ---: |" * len(names),
    ]
    lines += ["| " + " | ".join(for_people(value) for value in row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def as_log_text(table: ResultTable, names: Columns, rows: Rows) -> str:
    """The CSV text of one table between its two marker lines."""
    text = as_csv(names, rows)
    begin = BEGIN.format(name=table.name, rows=len(rows), fingerprint=fingerprint(text))
    return f"{begin}\n{text}{END.format(name=table.name)}\n"


def what_they_are(tables: list[tuple[ResultTable, Columns, Rows]]) -> str:
    """One sentence on the tables that passed: how many hold totals, how many examples."""
    examples = sum(1 for table, _, _ in tables if table.shows_examples)
    totals = len(tables) - examples
    if examples == 0:
        return f"All {totals} result tables are tables of totals."
    return (
        f"{totals} result tables are tables of totals, and {examples} show a few example "
        "customers under neutral labels."
    )


def run(read: Reader, check_only: bool, smallest_group: int = SMALLEST_GROUP) -> int:
    """Read and check every table first. Only then print, so it is all or nothing."""
    tables = read_all(read, smallest_group)
    if check_only:
        for table, names, rows in tables:
            print(f"{table.name}: {len(rows)} rows and {len(names)} columns. Safe to print.")
        print(f"{what_they_are(tables)} No number was printed.")
        return 0

    for table, names, rows in tables:
        print(as_log_text(table, names, rows))
    print(f"Printed {len(tables)} result tables.")
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        # GitHub shows this file on the page of the run.
        with open(summary_file, "a", encoding="utf-8") as summary:
            summary.write(
                "Sales are in the data's own price units, which are not a currency. The two "
                "sales channels keep their numbers. Long numbers are shortened here. The log "
                "holds them in full.\n\n"
            )
            for table_set in TABLE_SETS:
                summary.write(f"## {table_set.what}\n\n")
                for table, names, rows in tables:
                    if table in table_set.tables:
                        summary.write(as_markdown(table, names, rows) + "\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the result tables.")
    parser.add_argument(
        "--dataset",
        default="reporting",
        help="the dataset that holds the result tables (default: reporting)",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="read the tables and apply the rules, but print no number",
    )
    args = parser.parse_args(argv)
    try:
        client = bigquery.Client(location=LOCATION)
        print(f"Google Cloud project: {client.project}")
        return run(bigquery_reader(client, args.dataset), args.check_only)
    except AnswersError as problem:
        print(f"Stopped: {problem}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
