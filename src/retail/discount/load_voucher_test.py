"""Fetch the voucher test, check it against its authors' figures and load it into BigQuery.

The "Load the voucher test" job on GitHub runs this:

    uv run python -m retail.discount.load_voucher_test --folder <an empty folder>

It

1. downloads one archive of about 100 MB (voucher_test.py says from where),
2. checks its two fingerprints, so that it is the archive its authors published,
3. takes the two files of the test out of it and checks the fingerprint of each,
4. counts both files and compares the groups with the figures that the authors publish,
5. loads the random part into the dataset `raw_voucher_test`, as delivered, every column
   as text, and from the targeted part the three columns that say who got a voucher and
   who responded,
6. counts the rows in BigQuery and compares them with the files.

Nothing is loaded unless every check before it passed. Loading a table again replaces it,
so the job can be run as often as needed.

The files are another company's data, and the log on GitHub is public. So the job prints
counts and never a value from inside a file. The files exist only in the folder it is
given, which is the temporary disk of the run, and the job removes them at the end. It
says plainly who it is: it does not pretend to be a browser.
"""

from __future__ import annotations

import argparse
import http.client
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from google.api_core.exceptions import GoogleAPICallError
from google.cloud import bigquery

from retail.discount.voucher_test import (
    ARCHIVE,
    MOST_BYTES_OF_THE_ARCHIVE,
    ONE_MIB,
    PARTS,
    RANDOM_PART,
    TARGETED_PART,
    Archive,
    Part,
    PartCount,
    VoucherTestError,
    check_archive,
    check_file,
    count_part,
    format_counts,
    format_values,
    problems,
    unpack,
)
from retail.ingest.load_raw import (
    LOCATION,
    ONE_HOUR,
    LoadError,
    count_table,
    without_quoted_text,
)
from retail.ingest.raw_files import LoadResult, format_report

# The voucher test has a dataset of its own. It is another company's data, so it never
# shares a table with H&M's customers.
DATASET = "raw_voucher_test"
DATASET_DESCRIPTION = (
    "The results of a voucher test that the online shop Lazada published with the research "
    "paper DESCN (KDD 2022), as delivered, every column as text. Another company's data: "
    "it is kept apart from the H&M tables. Only the job that loads the voucher test writes "
    "here."
)
TABLE_DESCRIPTIONS = {
    RANDOM_PART.table: (
        "The voucher test, random part: full_testset.csv of the Lazada data released with "
        "the paper DESCN (KDD 2022), as delivered, every column as text. Chance decided who "
        "got a voucher."
    ),
    TARGETED_PART.table: (
        "The voucher test, targeted part: three columns of full_trainset.csv of the same "
        "release, as text: the number of the row, whether the customer got a voucher and "
        "whether they responded. In this part the shop chose who got a voucher. Its 83 "
        "facts about a customer are not loaded."
    ),
}
# The file with the three columns of the targeted part, written by this job.
KEPT_NAME = "targeted_part_three_columns.csv"
SECONDS_TO_WAIT = 120
TRIES_TO_CONNECT = 3

# One answer from the web: the status, the address it came from in the end, and its content.
Opened = tuple[int, str, BinaryIO]
OpenUrl = Callable[[str], Opened]


def host_of(address: str) -> str:
    """The name of the machine in an address. The rest can hold one-time codes."""
    return urllib.parse.urlsplit(address).hostname or "an unknown place"


def open_plainly() -> OpenUrl:
    """A way to open an address that says who is asking and tries a few times."""
    opener = urllib.request.build_opener()
    # Say what this is. The default name of Python's library is kept and the project is added.
    opener.addheaders = [("User-Agent", "Python-urllib (a data check of a learning project)")]

    def open_url(address: str) -> Opened:
        for tries_left in reversed(range(TRIES_TO_CONNECT)):
            try:
                answer = opener.open(address, timeout=SECONDS_TO_WAIT)
            except urllib.error.HTTPError as refused:
                # The other side answered, with an error. Its status is worth reporting.
                return refused.code, refused.geturl() or address, refused
            except urllib.error.URLError:
                # No answer at all, for example a network hiccup. Try again a few times.
                if not tries_left:
                    raise
            else:
                return answer.status, answer.geturl(), answer
        raise AssertionError("unreachable")

    return open_url


def download(folder: Path, open_url: OpenUrl | None = None, archive: Archive = ARCHIVE) -> Path:
    """Download the archive into the folder and return where it is."""
    open_url = open_url or open_plainly()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / archive.name
    status, came_from, content = open_url(archive.address)
    size = 0
    with content, target.open("wb") as out:
        while chunk := content.read(ONE_MIB):
            size += len(chunk)
            if size > MOST_BYTES_OF_THE_ARCHIVE:
                raise VoucherTestError(
                    f"The download is larger than {MOST_BYTES_OF_THE_ARCHIVE:,} bytes. Stopped."
                )
            out.write(chunk)
    print(f"Answer with status {status} from {host_of(came_from)}: {size:,} bytes.")
    if status != 200:
        raise VoucherTestError(f"The download answered with status {status}, not with the file.")
    return target


def ensure_dataset(client: bigquery.Client) -> None:
    """Create the dataset of the voucher test if it is missing. It has to keep its tables."""
    wanted = bigquery.Dataset(f"{client.project}.{DATASET}")
    wanted.location = LOCATION
    wanted.description = DATASET_DESCRIPTION
    dataset = client.create_dataset(wanted, exists_ok=True)
    if dataset.location != LOCATION:
        raise LoadError(f"The dataset {DATASET} is in {dataset.location}, not in {LOCATION}.")
    if dataset.default_table_expiration_ms or dataset.default_partition_expiration_ms:
        raise LoadError(
            f"The dataset {DATASET} deletes its tables after a set time. BigQuery does that "
            "when a dataset is created without billing. Run the Check access job "
            "(docs/setup.md), then delete this dataset and load again."
        )
    print(
        f"Dataset {DATASET}: ready in {LOCATION}. Its tables are kept until someone deletes them."
    )


def load_table(
    client: bigquery.Client, part: Part, columns: tuple[str, ...], path: Path
) -> tuple[int, int]:
    """Send one file to BigQuery as a table.

    columns are the names of the file's columns, in the order of the file. Returns the
    number of rows BigQuery says it wrote, and the size of the table in bytes.
    """
    config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.CSV,
        # Every column is loaded as text, as for the H&M files. Nothing is rounded. The
        # clean views that dbt builds give each column its proper type.
        schema=[bigquery.SchemaField(name, "STRING") for name in columns],
        skip_leading_rows=1,  # the header line
        max_bad_records=0,  # one unreadable row fails the whole load
        encoding="UTF-8",
        # Replace the table if it is already there.
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        destination_table_description=TABLE_DESCRIPTIONS[part.table],
    )
    table_id = f"{client.project}.{DATASET}.{part.table}"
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
            f"BigQuery could not load {DATASET}.{part.table}. Its reasons are above."
        ) from None
    if job.output_rows is None:
        raise LoadError(f"BigQuery did not say how many rows it wrote to {table_id}.")
    table = client.get_table(table_id)
    if table.expires is not None:
        raise LoadError(f"The table {DATASET}.{part.table} is set to be deleted later.")
    seconds = time.monotonic() - started
    print(
        f"  {DATASET}.{part.table}: {job.output_rows:,} rows loaded "
        f"from {path.stat().st_size:,} bytes in {seconds:.0f} seconds"
    )
    return job.output_rows, table.num_bytes or 0


def count_the_files(
    folder: Path, parts: tuple[Part, ...]
) -> tuple[dict[Part, PartCount], dict[Part, Path]]:
    """Check the fingerprint of each file and count it. Returns the counts and what to load."""
    counts: dict[Part, PartCount] = {}
    to_load: dict[Part, Path] = {}
    for part in parts:
        path = folder / part.file_name
        check_file(part, path)
        started = time.monotonic()
        # The random part is loaded as it is. Of the targeted part only three columns are
        # loaded, so they are written into a file of their own while the rows are counted.
        kept_path = None if part.loaded_whole else folder / KEPT_NAME
        counts[part] = count_part(part, path, kept_path)
        to_load[part] = kept_path or path
        seconds = time.monotonic() - started
        print(
            f"{part.file_name} ({part.holds}): its fingerprint is the authors', and it has "
            f"{counts[part].rows:,} rows (counted in {seconds:.0f} seconds)"
        )
    return counts, to_load


def run(
    folder: Path,
    client: bigquery.Client | None = None,
    open_url: OpenUrl | None = None,
    archive: Archive = ARCHIVE,
    parts: tuple[Part, ...] = PARTS,
) -> int:
    """Fetch, check, count and load. Return 0 when every count is equal, otherwise 1."""
    path = download(folder, open_url, archive)
    check_archive(path, archive)
    print("The archive has the two fingerprints that are published for it.")
    unpack(path, folder, parts)
    counts, to_load = count_the_files(folder, parts)

    counted = format_counts(counts) + "\n\n" + format_values(counts)
    print("\n" + counted + "\n")
    found = [problem for part in parts for problem in problems(part, counts[part])]
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        # GitHub shows this file on the page of the run.
        with open(summary_file, "a", encoding="utf-8") as summary:
            summary.write("## The voucher test, counted in its two files\n\n" + counted + "\n\n")
    if found:
        print("The files do NOT have the counts that the authors publish. Nothing was loaded:")
        for problem in found:
            print(f"  {problem}")
        return 1
    print("Both files have exactly the counts that the authors publish.")

    client = client or bigquery.Client(location=LOCATION)
    print(f"Google Cloud project: {client.project}")
    ensure_dataset(client)
    results = []
    for part in parts:
        columns = counts[part].columns if part.loaded_whole else part.loaded
        loaded, stored_bytes = load_table(client, part, columns, to_load[part])
        results.append(
            LoadResult(
                table=f"{DATASET}.{part.table}",
                rows_in_file=counts[part].rows,
                rows_loaded=loaded,
                rows_in_table=count_table(client, DATASET, part.table),
                published_rows=part.published.rows,
                stored_bytes=stored_bytes,
            )
        )

    report = format_report(results)
    print("\n" + report + "\n")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as summary:
            summary.write("## Rows loaded into BigQuery\n\n" + report + "\n")
    found = [problem for result in results for problem in result.problems()]
    if found:
        print("The counts are NOT equal:")
        for problem in found:
            print(f"  {problem}")
        return 1
    print("Every count is equal.")
    return 0


def remove_the_files(folder: Path) -> None:
    """Leave nothing of the voucher test on the disk."""
    for name in (ARCHIVE.name, KEPT_NAME, *(part.file_name for part in PARTS)):
        (folder / name).unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch, check and load the voucher test.")
    parser.add_argument("--folder", type=Path, required=True, help="an empty folder for the files")
    args = parser.parse_args(argv)
    try:
        return run(args.folder)
    except (VoucherTestError, LoadError) as problem:
        print(f"Stopped: {problem}")
    except (OSError, http.client.HTTPException, zipfile.BadZipFile) as problem:
        # Say what kind of problem it is. Its text could hold an address with a one-time code.
        print(f"Stopped: the download or the archive failed ({type(problem).__name__}).")
    finally:
        remove_the_files(args.folder)
    return 1


if __name__ == "__main__":
    sys.exit(main())
