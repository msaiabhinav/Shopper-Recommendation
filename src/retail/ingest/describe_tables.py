"""Print what is stored in BigQuery: every table of the project, its rows and its size.

BigQuery stores the first 10 GiB for free. The raw tables and the clean tables share that room,
so this job adds the sizes up and says how much of the free storage is used.

The "Build the tables" job on GitHub runs it after dbt has built everything:

    uv run python -m retail.ingest.describe_tables

It asks BigQuery for the notes it keeps about each table: the name, the kind, the number of
rows and the size. It reads no row of data. So it costs nothing, and nothing from inside a
table is printed.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass

from google.api_core.exceptions import GoogleAPICallError
from google.cloud import bigquery

from retail.ingest.load_raw import LOCATION, without_quoted_text
from retail.ingest.raw_files import readable_size

GIB = 1024**3
# BigQuery stores this much for free. Above it, storage costs money every month.
FREE_STORAGE = 10 * GIB
# A name that is safe to print: letters, digits and the underscore, as dbt and the load job
# make them.
PLAIN_NAME = re.compile(r"[A-Za-z0-9_]{1,100}")


class DescribeTablesError(Exception):
    """BigQuery could not be asked."""


@dataclass(frozen=True)
class StoredTable:
    """One table or view, as BigQuery's own notes describe it."""

    dataset: str
    name: str
    kind: str  # "table" or "view"
    rows: int | None  # a view stores no rows, so it has no count
    stored_bytes: int


def plain(name: str) -> str:
    return name if PLAIN_NAME.fullmatch(name) else "(a name in another form)"


def stored_tables(client: bigquery.Client) -> list[StoredTable]:
    """Every table and view of the project, in the order of dataset and name."""
    found: list[StoredTable] = []
    try:
        datasets = sorted(client.list_datasets(), key=lambda dataset: dataset.dataset_id)
        for dataset in datasets:
            items = sorted(client.list_tables(dataset.reference), key=lambda item: item.table_id)
            for item in items:
                table = client.get_table(item.reference)
                # Only a real table stores rows. A view is a saved query.
                is_table = table.table_type == "TABLE"
                found.append(
                    StoredTable(
                        dataset=dataset.dataset_id,
                        name=table.table_id,
                        kind="table" if is_table else "view",
                        rows=table.num_rows if is_table else None,
                        stored_bytes=(table.num_bytes or 0) if is_table else 0,
                    )
                )
    except GoogleAPICallError as problem:
        raise DescribeTablesError(without_quoted_text(str(problem.message))) from None
    return found


def format_report(tables: list[StoredTable]) -> str:
    """The tables as a table in Markdown, which GitHub shows on the page of the run."""
    lines = [
        "| Dataset | Table | Kind | Rows | Size |",
        "| --- | --- | --- | ---: | ---: |",
    ]
    for table in tables:
        rows = "" if table.rows is None else f"{table.rows:,}"
        size = "stores nothing" if table.kind == "view" else readable_size(table.stored_bytes)
        lines.append(
            f"| `{plain(table.dataset)}` | `{plain(table.name)}` | {table.kind} | {rows} | {size} |"
        )

    lines.append("")
    by_dataset: dict[str, int] = {}
    for table in tables:
        by_dataset[table.dataset] = by_dataset.get(table.dataset, 0) + table.stored_bytes
    for dataset, stored in by_dataset.items():
        if stored:
            lines.append(f"- `{plain(dataset)}` takes {readable_size(stored)}.")
    total = sum(by_dataset.values())
    lines.append(
        f"- Everything together takes {readable_size(total)}. That is {total / FREE_STORAGE:.0%} "
        "of the 10 GiB that BigQuery stores for free."
    )
    return "\n".join(lines)


def run(client: bigquery.Client | None = None) -> int:
    """Print the report. Return 1 when more is stored than BigQuery keeps for free."""
    client = client or bigquery.Client(location=LOCATION)
    print(f"Google Cloud project: {client.project}")
    tables = stored_tables(client)
    if not tables:
        raise DescribeTablesError("The project holds no tables yet.")

    report = format_report(tables)
    print("\n" + report + "\n")
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        # GitHub shows this file on the page of the run.
        with open(summary_file, "a", encoding="utf-8") as summary:
            summary.write("## What is stored in BigQuery\n\n" + report + "\n")

    if sum(table.stored_bytes for table in tables) > FREE_STORAGE:
        print(
            "More than 10 GiB is stored. Storage above that costs money every month. "
            "Something has to be removed or made smaller."
        )
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the tables stored in BigQuery.")
    parser.parse_args(argv)
    try:
        return run()
    except DescribeTablesError as problem:
        print(f"Stopped: {problem}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
