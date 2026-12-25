"""The three H&M files: what they hold, and the checks made before they are loaded.

Nothing in this file talks to BigQuery. That keeps it easy to test.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable, Iterator
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path


class RawFileError(Exception):
    """A file from Kaggle is not what the load job expects."""


@dataclass(frozen=True)
class RawFile:
    """One file from Kaggle, and the table it becomes in BigQuery."""

    table: str
    holds: str
    columns: tuple[str, ...]
    # The number of rows other people report for this file. docs/raw_data.md names the sources.
    published_rows: int
    # The column that says whose row it is. It decides which rows go into the sample.
    # None means the table is not about customers, so the sample keeps every row.
    customer_column: str | None = None

    @property
    def file_name(self) -> str:
        return f"{self.table}.csv"


ARTICLES = RawFile(
    table="articles",
    holds="products",
    columns=(
        "article_id",
        "product_code",
        "prod_name",
        "product_type_no",
        "product_type_name",
        "product_group_name",
        "graphical_appearance_no",
        "graphical_appearance_name",
        "colour_group_code",
        "colour_group_name",
        "perceived_colour_value_id",
        "perceived_colour_value_name",
        "perceived_colour_master_id",
        "perceived_colour_master_name",
        "department_no",
        "department_name",
        "index_code",
        "index_name",
        "index_group_no",
        "index_group_name",
        "section_no",
        "section_name",
        "garment_group_no",
        "garment_group_name",
        "detail_desc",
    ),
    published_rows=105_542,
)

CUSTOMERS = RawFile(
    table="customers",
    holds="customers",
    columns=(
        "customer_id",
        "FN",
        "Active",
        "club_member_status",
        "fashion_news_frequency",
        "age",
        "postal_code",
    ),
    published_rows=1_371_980,
    customer_column="customer_id",
)

TRANSACTIONS = RawFile(
    table="transactions_train",
    holds="purchases",
    columns=("t_dat", "customer_id", "article_id", "price", "sales_channel_id"),
    published_rows=31_788_324,
    customer_column="customer_id",
)

RAW_FILES = (ARTICLES, CUSTOMERS, TRANSACTIONS)


# The sample
#
# The checks that run on every change use about a tenth of the customers. That keeps them quick
# and cheap. A customer id is a long random-looking code written with 16 characters: 0 to 9 and
# a to f. The sample keeps the customers whose id starts with 00, 01, 02 and so on up to 19.
# That is 26 of the 256 possible two-character beginnings, so about one customer in ten.
# A customer is in the sample with every purchase they made, or not in it at all.
#
# The same rule in SQL: substr(customer_id, 1, 2) < '1a'
SAMPLE_IDS_START_BELOW = "1a"
SAMPLE_SHARE_EXPECTED = 26 / 256
# The real share may differ a little from the expected one. Far outside this range means the
# ids are not the random-looking codes the rule relies on, and the job stops.
SAMPLE_SHARE_ALLOWED = (0.095, 0.108)


def in_sample(customer_id: str) -> bool:
    """True when this customer belongs to the one-in-ten sample. A missing id never does."""
    return bool(customer_id) and customer_id[:2] < SAMPLE_IDS_START_BELOW


@dataclass(frozen=True)
class FileCount:
    """What one pass over a file found."""

    rows: int  # the header line is not counted
    sample_rows: int  # rows that belong to the sample
    has_line_breaks_in_values: bool  # BigQuery must be told about these before it reads the file


_LOOKS_LIKE_A_COLUMN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,39}")


def _require_columns(raw_file: RawFile, file_name: str, first_row: list[str] | None) -> None:
    if first_row is None:
        raise RawFileError(f"{file_name} is empty.")
    if tuple(first_row) == raw_file.columns:
        return
    # The log on GitHub is public. If the first line is not a header it is a row of data, so
    # anything that does not look like a column name is left out of the message.
    found = [
        name if _LOOKS_LIKE_A_COLUMN_NAME.fullmatch(name) else "(not a column name)"
        for name in first_row
    ]
    raise RawFileError(
        f"{file_name} does not have the columns this job expects.\n"
        f"  expected {len(raw_file.columns)}: {', '.join(raw_file.columns)}\n"
        f"  found {len(found)}: {', '.join(found)}"
    )


def _open_for_reading(path: Path):
    # "utf-8-sig" reads plain UTF-8 and also skips the invisible mark some programs put at the
    # start of a file. newline="" hands every line over exactly as it is in the file.
    return path.open(encoding="utf-8-sig", newline="")


def check_columns(raw_file: RawFile, path: Path) -> None:
    """Stop if the first line of the file is not the expected list of column names."""
    with _open_for_reading(path) as source:
        first_row = next(csv.reader(source), None)
    _require_columns(raw_file, path.name, first_row)


def _remember(lines: Iterable[str], seen: list[str]) -> Iterator[str]:
    """Hand lines to the CSV reader and keep the ones that make up the row it is reading."""
    for line in lines:
        seen.append(line)
        yield line


def count_rows(raw_file: RawFile, path: Path, sample_path: Path | None = None) -> FileCount:
    """Read the whole file once. Count its rows and, if a path is given, write the sample file.

    Every row must have exactly one value per column. A row that does not stops the job, and the
    message names the row number, never its content.

    The sample file gets the header and the rows of the sampled customers, copied character for
    character from the original file.
    """
    values_per_row = len(raw_file.columns)
    id_position = (
        None
        if raw_file.customer_column is None
        else raw_file.columns.index(raw_file.customer_column)
    )
    rows = 0
    sample_rows = 0
    has_line_breaks_in_values = False
    seen: list[str] = []  # the lines of the row being read; usually exactly one

    with ExitStack() as stack:
        source = stack.enter_context(_open_for_reading(path))
        sample = None
        if sample_path is not None:
            sample_path.parent.mkdir(parents=True, exist_ok=True)
            sample = stack.enter_context(sample_path.open("w", encoding="utf-8", newline=""))

        reader = csv.reader(_remember(source, seen))
        _require_columns(raw_file, path.name, next(reader, None))
        if sample is not None:
            sample.writelines(seen)
        seen.clear()

        for row in reader:
            rows += 1
            if len(row) != values_per_row:
                raise RawFileError(
                    f"{path.name}: row {rows:,} has {len(row)} values, expected {values_per_row}."
                )
            if len(seen) > 1:
                has_line_breaks_in_values = True
            if id_position is None or in_sample(row[id_position]):
                sample_rows += 1
                if sample is not None:
                    sample.writelines(seen)
            seen.clear()

    return FileCount(rows, sample_rows, has_line_breaks_in_values)


@dataclass(frozen=True)
class LoadResult:
    """The row counts of one loaded table, from every place they can be counted."""

    table: str  # dataset and table, such as raw.customers
    rows_in_file: int
    rows_loaded: int  # what BigQuery's load job says it wrote
    rows_in_table: int  # what a count query on the finished table returns
    published_rows: int | None = None  # None for the sample tables
    stored_bytes: int = 0  # the size BigQuery reports for the table

    def problems(self) -> list[str]:
        found = []
        if self.rows_loaded != self.rows_in_file:
            found.append(
                f"{self.table}: BigQuery loaded {self.rows_loaded:,} rows, "
                f"the file has {self.rows_in_file:,}."
            )
        if self.rows_in_table != self.rows_in_file:
            found.append(
                f"{self.table}: the table has {self.rows_in_table:,} rows, "
                f"the file has {self.rows_in_file:,}."
            )
        if self.published_rows is not None and self.rows_in_file != self.published_rows:
            found.append(
                f"{self.table}: the file has {self.rows_in_file:,} rows, "
                f"the published figure is {self.published_rows:,}."
            )
        return found


def sample_share_problem(raw_file: RawFile, count: FileCount) -> str | None:
    """Say so if the sample is not about a tenth of a table that is sampled by customer."""
    if raw_file.customer_column is None or count.rows == 0:
        return None
    share = count.sample_rows / count.rows
    lowest, highest = SAMPLE_SHARE_ALLOWED
    if lowest <= share <= highest:
        return None
    return (
        f"{raw_file.file_name}: the sample holds {share:.2%} of the rows. "
        f"About {SAMPLE_SHARE_EXPECTED:.2%} was expected."
    )


def readable_size(size_in_bytes: int) -> str:
    """A size in the units of BigQuery's price list, where 1 GiB is 1,024 MiB."""
    mib = size_in_bytes / 1024**2
    return f"{mib / 1024:.2f} GiB" if mib >= 1024 else f"{mib:.1f} MiB"


def format_report(results: list[LoadResult]) -> str:
    """The counts as a table in Markdown, which GitHub shows on the page of the run."""
    lines = [
        "| Table | Rows in the file | Rows BigQuery loaded | Rows counted in BigQuery "
        "| Published figure | Result | Size in BigQuery |",
        "| --- | ---: | ---: | ---: | ---: | --- | ---: |",
    ]
    for result in results:
        published = "" if result.published_rows is None else f"{result.published_rows:,}"
        verdict = "not equal" if result.problems() else "all equal"
        lines.append(
            f"| `{result.table}` | {result.rows_in_file:,} | {result.rows_loaded:,} "
            f"| {result.rows_in_table:,} | {published} | {verdict} "
            f"| {readable_size(result.stored_bytes)} |"
        )

    lines.append("")
    rows_of = {result.table: result.rows_in_table for result in results}
    for result in results:
        dataset, _, name = result.table.partition(".")
        full_rows = rows_of.get(f"raw.{name}")
        if dataset == "raw_sample" and full_rows:
            share = result.rows_in_table / full_rows
            lines.append(f"- `{result.table}` holds {share:.2%} of the rows of `raw.{name}`.")
    total = sum(result.stored_bytes for result in results)
    lines.append(
        f"- Together these tables take {readable_size(total)}. "
        "BigQuery stores the first 10 GiB of a month for free."
    )
    return "\n".join(lines)
