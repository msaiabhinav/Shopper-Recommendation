"""Load the three H&M files into BigQuery and count them.

The "Load raw data" job on GitHub runs this after it has downloaded the files from Kaggle:

    uv run python -m retail.ingest.load_raw --folder <folder that holds the .csv files>

For each file it

1. checks the column names and counts the rows in the file,
2. loads the file into the dataset `raw`, exactly as delivered, every column as text,
3. loads the rows of about one customer in ten into the dataset `raw_sample`,
4. counts the rows in BigQuery and compares them with the file and with the published figure.

Loading a table again replaces it, so the job can be run as often as needed.

It prints counts, never rows. The log of a public repository is public, and H&M's rules do not
allow passing the data on.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from pathlib import Path

from google.api_core.exceptions import GoogleAPICallError
from google.cloud import bigquery

from retail.ingest.raw_files import (
    RAW_FILES,
    FileCount,
    LoadResult,
    RawFile,
    RawFileError,
    check_columns,
    count_rows,
    format_report,
    sample_share_problem,
)

# Where the data lives. dbt/profiles.yml names the same location.
LOCATION = "US"
RAW = "raw"
SAMPLE = "raw_sample"
DATASETS = {
    RAW: "The three H&M files exactly as Kaggle delivers them, every column as text. "
    "Only the load job writes here.",
    SAMPLE: "The same three tables for about one customer in ten. The checks that run on "
    "every change use them. Only the load job writes here.",
}
# One query may read at most 10 GiB, the same limit dbt has. Counting rows reads almost nothing.
MAX_BYTES_PER_QUERY = 10 * 1024**3
ONE_HOUR = 3600


class LoadError(Exception):
    """BigQuery is not set up the way the load job needs."""


def without_quoted_text(message: str) -> str:
    """Hide everything between quotes. BigQuery sometimes quotes a value from the file."""
    return re.sub(r"\"[^\"]*\"|'[^']*'", '"..."', message)


def ensure_dataset(client: bigquery.Client, name: str) -> None:
    """Create the dataset if it is missing, and make sure it keeps its tables."""
    wanted = bigquery.Dataset(f"{client.project}.{name}")
    wanted.location = LOCATION
    wanted.description = DATASETS[name]
    dataset = client.create_dataset(wanted, exists_ok=True)
    if dataset.location != LOCATION:
        raise LoadError(f"The dataset {name} is in {dataset.location}, not in {LOCATION}.")
    if dataset.default_table_expiration_ms or dataset.default_partition_expiration_ms:
        raise LoadError(
            f"The dataset {name} deletes its tables after a set time. BigQuery does that when "
            "a dataset is created without billing. Run the Check access job (docs/setup.md), "
            "then delete this dataset and load again."
        )
    print(f"Dataset {name}: ready in {LOCATION}. Its tables are kept until someone deletes them.")


def load_file(
    client: bigquery.Client,
    raw_file: RawFile,
    path: Path,
    dataset: str,
    has_line_breaks_in_values: bool,
) -> tuple[int, int]:
    """Send one file to BigQuery as a table.

    Returns the number of rows BigQuery says it wrote, and the size of the table in bytes.
    """
    one_in_ten = "" if dataset == RAW else " Rows of about one customer in ten."
    if dataset == SAMPLE and raw_file.customer_column is None:
        one_in_ten = " Every row, because this table is not about customers."
    config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.CSV,
        # Every column is loaded as text. Nothing is rounded, and leading zeros stay.
        # The clean tables that dbt builds later give each column its proper type.
        schema=[bigquery.SchemaField(name, "STRING") for name in raw_file.columns],
        skip_leading_rows=1,  # the header line
        allow_quoted_newlines=has_line_breaks_in_values,
        max_bad_records=0,  # one unreadable row fails the whole load
        encoding="UTF-8",
        # Replace the table if it is already there.
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        destination_table_description=(
            f"H&M {raw_file.holds}: {raw_file.file_name} from Kaggle, as delivered, "
            f"every column as text.{one_in_ten}"
        ),
    )
    table_id = f"{client.project}.{dataset}.{raw_file.table}"
    started = time.monotonic()
    with path.open("rb") as source:
        job = client.load_table_from_file(source, table_id, job_config=config)
    try:
        job.result(timeout=ONE_HOUR)
    except GoogleAPICallError as problem:
        for error in job.errors or [{"reason": "error", "message": str(problem)}]:
            reason = without_quoted_text(str(error.get("message", "")))
            print(f"  BigQuery: {error.get('reason')}: {reason}")
        # "from None" keeps BigQuery's own wording, which may quote a value, out of the log.
        raise LoadError(
            f"BigQuery could not load {dataset}.{raw_file.table}. Its reasons are above."
        ) from None
    if job.output_rows is None:
        raise LoadError(f"BigQuery did not say how many rows it wrote to {table_id}.")
    table = client.get_table(table_id)
    if table.expires is not None:
        raise LoadError(f"The table {dataset}.{raw_file.table} is set to be deleted later.")
    seconds = time.monotonic() - started
    print(
        f"  {dataset}.{raw_file.table}: {job.output_rows:,} rows loaded "
        f"from {path.stat().st_size:,} bytes in {seconds:.0f} seconds"
    )
    return job.output_rows, table.num_bytes or 0


def count_table(client: bigquery.Client, dataset: str, table: str) -> int:
    """Ask BigQuery how many rows the finished table has."""
    config = bigquery.QueryJobConfig(
        maximum_bytes_billed=MAX_BYTES_PER_QUERY,
        use_query_cache=False,  # a fresh count, not a remembered one
    )
    query = f"select count(*) as row_count from `{client.project}.{dataset}.{table}`"
    rows = client.query(query, job_config=config).result(timeout=ONE_HOUR)
    return next(iter(rows)).row_count


def load_one(
    client: bigquery.Client, raw_file: RawFile, folder: Path
) -> tuple[FileCount, list[LoadResult]]:
    """Count one file, load it into `raw` and its sample into `raw_sample`, and count again."""
    path = folder / raw_file.file_name
    print(f"\n{raw_file.file_name} ({raw_file.holds})")

    started = time.monotonic()
    if raw_file.customer_column is None:
        # A table that is not about customers goes into the sample whole: the same file again.
        sample_path = path
        count = count_rows(raw_file, path)
    else:
        sample_path = folder / "sample" / raw_file.file_name
        count = count_rows(raw_file, path, sample_path)
    seconds = time.monotonic() - started
    print(
        f"  the file has {count.rows:,} rows, "
        f"{count.sample_rows:,} of them for the sample (counted in {seconds:.0f} seconds)"
    )

    results = []
    for dataset, file_path, rows_in_file, published in (
        (RAW, path, count.rows, raw_file.published_rows),
        (SAMPLE, sample_path, count.sample_rows, None),
    ):
        loaded, stored_bytes = load_file(
            client, raw_file, file_path, dataset, count.has_line_breaks_in_values
        )
        results.append(
            LoadResult(
                table=f"{dataset}.{raw_file.table}",
                rows_in_file=rows_in_file,
                rows_loaded=loaded,
                rows_in_table=count_table(client, dataset, raw_file.table),
                published_rows=published,
                stored_bytes=stored_bytes,
            )
        )
    return count, results


def run(folder: Path, chosen: list[RawFile], client: bigquery.Client | None = None) -> int:
    """Load the chosen files. Return 0 when every count is equal, otherwise 1."""
    # Look at every file's first line before anything is loaded, so a wrong file stops the job
    # at once and not after the largest table has been sent.
    for raw_file in chosen:
        path = folder / raw_file.file_name
        if not path.is_file():
            raise RawFileError(f"{raw_file.file_name} is not in the folder {folder}.")
        check_columns(raw_file, path)

    client = client or bigquery.Client(location=LOCATION)
    print(f"Google Cloud project: {client.project}")
    for name in DATASETS:
        ensure_dataset(client, name)

    results: list[LoadResult] = []
    problems: list[str] = []
    for raw_file in chosen:
        count, loaded = load_one(client, raw_file, folder)
        results += loaded
        share_problem = sample_share_problem(raw_file, count)
        if share_problem:
            problems.append(share_problem)
    problems += [problem for result in results for problem in result.problems()]

    report = format_report(results)
    print("\n" + report + "\n")
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        # GitHub shows this file on the page of the run.
        with open(summary_file, "a", encoding="utf-8") as summary:
            summary.write("## Rows loaded into BigQuery\n\n" + report + "\n")

    if problems:
        print("The counts are NOT equal:")
        for problem in problems:
            print(f"  {problem}")
        return 1
    print("Every count is equal.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load the H&M files into BigQuery and count.")
    parser.add_argument("--folder", type=Path, required=True, help="where the .csv files are")
    parser.add_argument(
        "--only",
        choices=[raw_file.table for raw_file in RAW_FILES],
        help="load one table only; without this all three are loaded",
    )
    args = parser.parse_args(argv)
    chosen = [raw_file for raw_file in RAW_FILES if args.only in (None, raw_file.table)]
    try:
        return run(args.folder, chosen)
    except (RawFileError, LoadError) as problem:
        print(f"Stopped: {problem}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
