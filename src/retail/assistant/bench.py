"""A small database with the saved copies of the result tables, for trying a query out.

The result tables are saved in `reports/` as CSV files, and they are public. This file
loads the ones that the assistant may read into DuckDB, a database that runs inside the
program, under the names that BigQuery has for them. A query can be tried there in a
blink, for nothing, and on a machine that holds no key.

Three uses:

- When an AI model has written a query, it is tried here first. If the database cannot
  run it, the model is told why and may write it once more.
- The test of the models works out every answer here, and a second time in BigQuery.
- The tests of the assistant run their queries here.

BigQuery's result is the reference, as everywhere in this project. The bench is set up so
that it reads a query of the assistant as BigQuery does, as far as that goes, and
`docs/decisions.md` says where the two still differ.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date
from decimal import Decimal

import duckdb

from retail.assistant.guard import Checked
from retail.assistant.tables import KINDS_ON_THE_BENCH, SCHEMA, Table, load, saved_rows

# The most rows of an answer that are read. A table of totals is small, and so is an
# answer from one.
MOST_ROWS_READ = 1000


class BenchError(Exception):
    """The bench could not run a query. The text says why."""


def bench(
    tables: Mapping[str, Table] | None = None,
    rows_of: Mapping[str, list[dict[str, object]]] | None = None,
) -> duckdb.DuckDBPyConnection:
    """A database in memory that holds the saved copy of every table of the assistant."""
    tables = load() if tables is None else tables
    rows_of = saved_rows() if rows_of is None else rows_of
    connection = duckdb.connect(":memory:")
    # BigQuery puts empty cells first when it sorts upwards and last when it sorts
    # downwards. DuckDB puts them last both ways unless it is told.
    connection.execute("set default_null_order = 'nulls_first_on_asc_last_on_desc'")
    # Two words of BigQuery that DuckDB does not know by itself.
    connection.execute("create type float64 as double")
    connection.execute("create macro safe_divide(a, b) as case when b = 0 then null else a / b end")
    connection.execute(f"create schema {SCHEMA}")
    for name, table in tables.items():
        columns = ", ".join(
            f"{column.name} {KINDS_ON_THE_BENCH[column.kind]}" for column in table.columns
        )
        connection.execute(f"create table {SCHEMA}.{name} ({columns})")
        rows = [tuple(row[column.name] for column in table.columns) for row in rows_of[name]]
        if rows:
            marks = ", ".join("?" for _ in table.columns)
            connection.executemany(f"insert into {SCHEMA}.{name} values ({marks})", rows)
    # From here on a query can reach nothing outside this database, and no query can
    # change that. The safety checks refuse such a query long before. This is a second
    # lock on the same door.
    connection.execute("set enable_external_access = false")
    connection.execute("set lock_configuration = true")
    return connection


def plain(value: object) -> object:
    """One cell of an answer as a plain value: nothing, yes or no, a number, a day or text."""
    if value is None or isinstance(value, bool | int | str):
        return value
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float):
        # A division by zero gives "infinite" here, where BigQuery stops. Neither is a
        # figure, so the cell is empty.
        return value if math.isfinite(value) else None
    if isinstance(value, date) and type(value) is date:
        return value
    raise BenchError("The answer holds a kind of value that the assistant does not show.")


def run(connection: duckdb.DuckDBPyConnection, checked: Checked) -> tuple[list[str], list[tuple]]:
    """The answer of the bench to a query that passed the safety checks."""
    try:
        cursor = connection.execute(checked.sql)
        names = [column[0] for column in cursor.description]
        rows = cursor.fetchmany(MOST_ROWS_READ + 1)
    except duckdb.Error as problem:
        raise BenchError(_first_line(str(problem))) from None
    if len(rows) > MOST_ROWS_READ:
        raise BenchError(f"The answer has more than {MOST_ROWS_READ:,} rows.")
    if len(names) != len(checked.counts_people):
        raise BenchError("The answer does not have the columns that the checks expected.")
    return names, [tuple(plain(value) for value in row) for row in rows]


def _first_line(text: str) -> str:
    """What the database said, cut to one line of plain characters."""
    line = next((line for line in text.splitlines() if line.strip()), "")
    kept = "".join(c for c in line if c.isascii() and (c.isalnum() or c in " _.,()*+-/<>=!':\""))
    return kept.strip()[:300]
