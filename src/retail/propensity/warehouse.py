"""How the job of step 2.2 reads the features from the warehouse and writes its scores back.

The job runs on a machine of GitHub, and the features are in BigQuery: about a million
customers in each of 40 weeks, with 30 numbers each. Two things make reading them slow in the
plain way: BigQuery hands out a table row by row as text, and Python then has to unpack more
than a billion single values.

So the query packs the rows before they travel. For each week, the customers are put in
groups of ten thousand, by their customer number. Each group becomes one row, and each
feature becomes one long piece of text in it: the values of the group's customers, in the
order of their customer number, with commas between them. NumPy reads such a text in one go.
The job needs no extra permission for this: it is an ordinary query.

Two warehouses can be read and written this way: BigQuery, where the real data is, and the
local test bench, a DuckDB file that the tests fill with made-up rows. The SQL of the queries
is the same for both.

What the job writes goes into the dataset "ml" ("sample_ml" for the tenth of the customers
that GitHub checks on every change). Only this job writes there, and dbt reads it
(dbt/models/ml/sources.yml).
"""

from __future__ import annotations

import os
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from typing import Protocol

import numpy as np
import pyarrow
import pyarrow.parquet

from retail.propensity.inputs import SQL_FEATURES

# The customers of a week travel in groups of this many customer numbers.
CUSTOMERS_IN_A_GROUP = 10_000

# What a column of a table of the job may hold.
WHOLE_NUMBER = pyarrow.int64()
TEXT = pyarrow.string()
DAY = pyarrow.date32()
YES_OR_NO = pyarrow.bool_()
Column = np.ndarray | list

ML = "ml"
WHAT_ML_HOLDS = (
    "What the likely-buyer job of step 2.2 writes: the scores of the customers, how the "
    "models compared, and what the best model looks at. Only that job writes here."
)


class Warehouse(Protocol):
    """A place that holds the clean tables and takes the tables of the job."""

    # The names of the datasets with the clean tables and with the tables of the job.
    marts: str
    ml: str

    def ask(self, query: str) -> list[tuple]:
        """Run a query with a small answer and return its rows."""

    def packed(self, query: str, take: Callable[[tuple], None]) -> None:
        """Run a query with a large answer and give each of its rows to take, in any order.

        take may be called from several threads at once, so it has to cope with that.
        """

    def write(self, table: str, what_it_holds: str, rows: pyarrow.Table) -> None:
        """Replace a table of the job with these rows."""

    def tables_of_the_job(self) -> set[str]:
        """The names of the tables that the dataset of the job holds."""

    def code_of(self, query_about_rows: str) -> str:
        """A short code worked out from every value of every row of a query."""


def day(value: date) -> str:
    """A day as both BigQuery and DuckDB read it in a query."""
    return f"cast('{value.isoformat()}' as date)"


def group_of_customer(marts_alias: str = "features") -> str:
    return f"cast(floor({marts_alias}.customer_key / {CUSTOMERS_IN_A_GROUP}) as int64)"


def query_for_counts(marts: str, first_week: date, last_week: date) -> str:
    """How many customers with a score each group of each week holds."""
    return f"""
        select
            features.week_start,
            {group_of_customer()} as customer_group,
            count(*) as customers
        from {marts}.features_customer_week as features
        where features.week_start between {day(first_week)} and {day(last_week)}
        group by 1, 2
    """


def query_for_packed_rows(marts: str, first_week: date, last_week: date, answers: bool) -> str:
    """The features of the scored customers of some weeks, one packed row per group.

    With answers, each group also carries whether its customers bought in the week. The job
    asks for answers only for the weeks to learn from. The query for the judging weeks does
    not touch the table of the answers at all.
    """

    def packed(value: str) -> str:
        return f"string_agg(cast({value} as string), ',' order by features.customer_key)"

    columns = [f"{packed('features.customer_key')} as customer_keys"]
    columns += [f"{packed(f'features.{name}')} as {name}" for name in SQL_FEATURES]
    join = ""
    if answers:
        columns.append(f"{packed('case when labels.bought then 1 else 0 end')} as bought")
        join = f"""
        inner join {marts}.labels_customer_week as labels
            on features.customer_key = labels.customer_key
            and features.week_start = labels.week_start"""
    separator = ",\n            "
    return f"""
        select
            features.week_start,
            {group_of_customer()} as customer_group,
            count(*) as customers,
            {separator.join(columns)}
        from {marts}.features_customer_week as features{join}
        where features.week_start between {day(first_week)} and {day(last_week)}
        group by 1, 2
    """


def unpacked(text: str, kind: type = np.int64) -> np.ndarray:
    """The whole numbers of one packed piece of text."""
    return np.fromstring(text, dtype=kind, sep=",")


def as_table(columns: dict[str, Column], kinds: dict[str, pyarrow.DataType]) -> pyarrow.Table:
    """The columns as one table of the kind that both warehouses can load.

    kinds names every column of the table and what it holds, in the order of the table. The
    kind is stated and not guessed from the values: a column that happens to be empty in
    every row would otherwise have no kind at all.
    """
    if list(columns) != list(kinds):
        raise ValueError("The columns are not the ones that the table is declared with.")
    return pyarrow.table(
        {name: pyarrow.array(values, type=kinds[name]) for name, values in columns.items()}
    )


# ----------------------------------------------------------------------------------------
# The local test bench
# ----------------------------------------------------------------------------------------


class TestBench:
    """A DuckDB file with the tables that dbt built from made-up rows."""

    # pytest must not take this class for a set of tests because of its name.
    __test__ = False

    marts = "marts"
    ml = ML

    def __init__(self, database: Path):
        import duckdb

        self.connection = duckdb.connect(str(database))

    def close(self) -> None:
        self.connection.close()

    def ask(self, query: str) -> list[tuple]:
        return self.connection.execute(query).fetchall()

    def packed(self, query: str, take: Callable[[tuple], None]) -> None:
        for row in self.ask(query):
            take(row)

    def write(self, table: str, what_it_holds: str, rows: pyarrow.Table) -> None:
        self.connection.execute(f"create schema if not exists {self.ml}")
        self.connection.register("incoming", rows)
        self.connection.execute(
            f"create or replace table {self.ml}.{table} as select * from incoming"
        )
        self.connection.unregister("incoming")

    def tables_of_the_job(self) -> set[str]:
        found = self.ask(
            f"select table_name from information_schema.tables where table_schema = '{self.ml}'"
        )
        return {name for (name,) in found}

    def code_of(self, query_about_rows: str) -> str:
        # hash() turns a whole row into one number. bit_xor mixes the numbers of all rows
        # into one, and the order of the rows does not matter for it.
        ((rows, code),) = self.ask(
            f"select count(*), bit_xor(hash(checked)) from ({query_about_rows}) as checked"
        )
        return f"{rows}-{code}"


# ----------------------------------------------------------------------------------------
# BigQuery
# ----------------------------------------------------------------------------------------

# One query may read at most 10 GiB, the same limit dbt has.
MAX_BYTES_PER_QUERY = 10 * 1024**3
ONE_HOUR = 3600
# Rows of a packed answer are fetched a few at a time: one of them is about a megabyte.
PACKED_ROWS_AT_A_TIME = 4
DOWNLOADS_AT_ONCE = 4


class BigQuery:
    """The warehouse of the project. sample is True for the tenth of the customers."""

    def __init__(self, sample: bool, say: Callable[[str], None] = print):
        from google.cloud import bigquery

        from retail.ingest.load_raw import LOCATION

        self.bigquery = bigquery
        self.location = LOCATION
        self.client = bigquery.Client(location=LOCATION)
        self.marts = "sample_marts" if sample else "marts"
        self.ml = f"sample_{ML}" if sample else ML
        self.say = say
        self.bytes_read = 0
        self._lock = threading.Lock()

    def _run(self, query: str):
        config = self.bigquery.QueryJobConfig(
            maximum_bytes_billed=MAX_BYTES_PER_QUERY,
            # Always a fresh answer, not one that BigQuery remembers from before.
            use_query_cache=False,
        )
        job = self.client.query(query, job_config=config)
        job.result(timeout=ONE_HOUR)
        with self._lock:
            self.bytes_read += job.total_bytes_billed or 0
        return job

    def ask(self, query: str) -> list[tuple]:
        return [tuple(row.values()) for row in self._run(query).result()]

    def packed(self, query: str, take: Callable[[tuple], None]) -> None:
        started = time.monotonic()
        job = self._run(query)
        answer = self.client.get_table(job.destination)
        rows = answer.num_rows
        self.say(f"  BigQuery packed the rows in {time.monotonic() - started:.0f} seconds")

        # Several downloads at once, each for its own stretch of the rows of the answer.
        # A row is unpacked as soon as it arrives, so the packed text never piles up.
        each = max(1, -(-rows // DOWNLOADS_AT_ONCE))
        stretches = [(start, min(each, rows - start)) for start in range(0, rows, each)]

        def fetch(stretch: tuple[int, int]) -> int:
            start, how_many = stretch
            fetched = 0
            for row in self.client.list_rows(
                answer,
                start_index=start,
                max_results=how_many,
                page_size=PACKED_ROWS_AT_A_TIME,
            ):
                take(tuple(row.values()))
                fetched += 1
            return fetched

        with ThreadPoolExecutor(max_workers=DOWNLOADS_AT_ONCE) as workers:
            fetched = sum(workers.map(fetch, stretches))
        if fetched != rows:
            raise RuntimeError("BigQuery handed out another number of rows than the answer has.")

    def write(self, table: str, what_it_holds: str, rows: pyarrow.Table) -> None:
        self._ensure_dataset()
        config = self.bigquery.LoadJobConfig(
            source_format=self.bigquery.SourceFormat.PARQUET,
            # Replace the table if it is already there.
            write_disposition=self.bigquery.WriteDisposition.WRITE_TRUNCATE,
            destination_table_description=what_it_holds,
        )
        with tempfile.TemporaryFile() as file:
            pyarrow.parquet.write_table(rows, file)
            file.seek(0)
            job = self.client.load_table_from_file(
                file, f"{self.client.project}.{self.ml}.{table}", job_config=config
            )
            job.result(timeout=ONE_HOUR)

    def _ensure_dataset(self) -> None:
        wanted = self.bigquery.Dataset(f"{self.client.project}.{self.ml}")
        wanted.location = self.location
        wanted.description = WHAT_ML_HOLDS
        dataset = self.client.create_dataset(wanted, exists_ok=True)
        if dataset.default_table_expiration_ms or dataset.default_partition_expiration_ms:
            raise RuntimeError(
                f"The dataset {self.ml} deletes its tables after a set time. BigQuery does "
                "that when a dataset is created without billing. Run the Check access job "
                "(docs/setup.md), then delete this dataset and run this job again."
            )

    def tables_of_the_job(self) -> set[str]:
        from google.api_core.exceptions import NotFound

        try:
            return {
                table.table_id
                for table in self.client.list_tables(f"{self.client.project}.{self.ml}")
            }
        except NotFound:
            return set()

    def code_of(self, query_about_rows: str) -> str:
        # format('%t', checked) writes a whole row as text. farm_fingerprint turns the text
        # into one number, and bit_xor mixes the numbers of all rows into one. The order of
        # the rows does not matter for it.
        ((rows, code),) = self.ask(
            "select count(*), bit_xor(farm_fingerprint(format('%t', checked))) "
            f"from ({query_about_rows}) as checked"
        )
        return f"{rows}-{code}"


def the_warehouse(target: str, say: Callable[[str], None] = print) -> Warehouse:
    """The warehouse that a target of dbt/profiles.yml names."""
    if target == "test_bench":
        return TestBench(Path(os.environ["RETAIL_TEST_BENCH"]))
    if target in ("bigquery", "bigquery_sample"):
        return BigQuery(sample=target == "bigquery_sample", say=say)
    raise ValueError(f"There is no target called {target}.")
