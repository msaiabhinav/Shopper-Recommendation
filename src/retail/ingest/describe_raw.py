"""Ask BigQuery a list of questions about the raw tables and print the answers as small tables.

The questions are the SQL files in dbt/analyses. dbt first turns them into plain SQL, then this
job sends each one to BigQuery. The "Describe raw data" job on GitHub runs both steps:

    uv run dbt compile --project-dir dbt --profiles-dir dbt --target bigquery \
        --select "path:analyses"
    uv run python -m retail.ingest.describe_raw --folder dbt/target/compiled/retail/analyses

docs/data_card.md is written from these answers.

The log of a public repository is public, and H&M's rules do not allow passing the data on. So
this job prints totals only: an answer with many rows, or with something that looks like a
customer id, stops the job before anything is printed.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from google.api_core.exceptions import GoogleAPICallError
from google.cloud import bigquery

from retail.ingest.load_raw import LOCATION, without_quoted_text

# An answer is a table of totals. More rows than this would be a list of data, not a total.
MAX_ROWS = 300
# A customer id is a code of 64 characters. Nothing that long and of that kind is a total.
LOOKS_LIKE_A_CUSTOMER_ID = re.compile(r"[0-9a-f]{40,}")
TEN_MINUTES = 600
GIB = 1024**3


class DescribeError(Exception):
    """A question could not be answered, or its answer must not be printed."""


def title_of(sql: str, fallback: str) -> str:
    """The heading for an answer: the line "-- Title: ..." of the SQL file."""
    found = re.search(r"^-- Title: (.+)$", sql, flags=re.MULTILINE)
    return found.group(1).strip() if found else fallback


def as_text(value: object) -> str:
    """One cell of an answer, safe to put into a Markdown table."""
    if value is None:
        return "(none)"
    return str(value).replace("|", "\\|").replace("\n", " ")


def heading_of(column_name: str) -> str:
    """customers_who_bought becomes "Customers who bought"."""
    words = column_name.replace("_", " ")
    return words[:1].upper() + words[1:]


# One answer: the names of its columns, its rows, and how many bytes BigQuery counted for it.
Answer = tuple[list[str], list[list[str]], int]


def ask(client: bigquery.Client, sql: str, max_bytes: int) -> Answer:
    """Send one question to BigQuery and return its answer."""
    # BigQuery refuses a query that would read more than max_bytes, before it reads anything.
    config = bigquery.QueryJobConfig(maximum_bytes_billed=max_bytes)
    try:
        job = client.query(sql, job_config=config)
        answer = job.result(timeout=TEN_MINUTES, max_results=MAX_ROWS + 1)
        names = [field.name for field in answer.schema]
        rows = [[as_text(value) for value in row.values()] for row in answer]
    except GoogleAPICallError as problem:
        # BigQuery sometimes quotes a value from the data in its message. Hide quoted text.
        raise DescribeError(without_quoted_text(str(problem.message))) from None
    if len(rows) > MAX_ROWS:
        raise DescribeError(
            f"The answer has more than {MAX_ROWS} rows. That is a list of data, not a total, "
            "so it is not printed."
        )
    if any(LOOKS_LIKE_A_CUSTOMER_ID.search(cell) for row in rows for cell in row):
        raise DescribeError("The answer holds something that looks like an id. It is not printed.")
    return names, rows, job.total_bytes_billed or 0


def as_table(names: list[str], rows: list[list[str]]) -> str:
    """A Markdown table. GitHub shows it as a real table on the page of the run."""
    lines = [
        "| " + " | ".join(heading_of(name) for name in names) + " |",
        "|" + " --- |" * len(names),
    ]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def run(folder: Path, max_bytes: int, client: bigquery.Client | None = None) -> int:
    """Answer every question in the folder, in the order of the file names."""
    files = sorted(folder.glob("*.sql"))
    if not files:
        raise DescribeError(f"There are no .sql files in {folder}. Run dbt compile first.")
    client = client or bigquery.Client(location=LOCATION)
    print(f"Google Cloud project: {client.project}")

    parts: list[str] = []
    total_bytes = 0
    for file in files:
        sql = file.read_text(encoding="utf-8")
        try:
            names, rows, bytes_read = ask(client, sql, max_bytes)
        except DescribeError as problem:
            raise DescribeError(f"{file.name}: {problem}") from None
        total_bytes += bytes_read
        part = f"### {title_of(sql, file.stem)}\n\n{as_table(names, rows)}\n"
        print("\n" + part)
        print(f"BigQuery read {bytes_read / GIB:.2f} GiB for this answer.")
        parts.append(part)

    last_line = (
        f"BigQuery read {total_bytes / GIB:.2f} GiB for these {len(files)} answers. "
        "The first 1,024 GiB of a month are free. An answer that BigQuery still remembers "
        "from the last 24 hours reads nothing."
    )
    print("\n" + last_line)
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        # GitHub shows this file on the page of the run.
        with open(summary_file, "a", encoding="utf-8") as summary:
            summary.write("## Facts about the raw tables\n\n" + "\n".join(parts) + "\n")
            summary.write(last_line + "\n")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print facts about the raw tables in BigQuery.")
    parser.add_argument("--folder", type=Path, required=True, help="where the compiled SQL is")
    parser.add_argument(
        "--max-gib",
        type=int,
        default=10,
        help="the most data one question may read, in GiB (default: 10)",
    )
    args = parser.parse_args(argv)
    try:
        return run(args.folder, args.max_gib * GIB)
    except DescribeError as problem:
        print(f"Stopped: {problem}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
