"""The answers to the ten business questions: where they are, and what may be made public.

dbt builds one small result table for each answer, in the dataset "reporting" (the SQL is in
dbt/models/reporting). This file names those tables and holds the rules that a table must pass
before a single number of it is printed.

Why rules. This repository and the logs of its GitHub jobs are public, and H&M's rules do not
allow passing the data on. A result table is a table of totals, and totals may be shown. The
rules make sure that it really is one: few rows, no column that names a customer or a product,
no text that looks like an id, and no count of fewer than ten customers. A count of nobody at
all is fine.

The same rules are applied twice: when a GitHub job prints the tables (export_answers.py), and
when the printed tables are saved in this repository (collect_answers.py).
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from dataclasses import dataclass
from datetime import date

# The largest result table has one row per week: 105. More rows than this would be a list of
# data, not a table of totals.
MAX_ROWS = 120
# A count of fewer customers than this is too close to a single person. The same number is
# "smallest_group" in dbt/dbt_project.yml, where the SQL leaves such a figure empty.
SMALLEST_GROUP = 10
# Columns with one of these words in their name count people, or the days and weeks on which
# people bought.
COUNTS_OF_PEOPLE = ("customers", "shopping_days", "customer_weeks", "came_back")
# A customer id is a code of 64 characters. Nothing that long and of that kind is a total.
LOOKS_LIKE_AN_ID = re.compile(r"[0-9a-f]{40,}")
# A label names a group, such as "Both channels" or "Garment Upper body".
PLAIN_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 /&:,.\-]{0,59}")
# A column name as dbt writes it.
PLAIN_NAME = re.compile(r"[a-z][a-z0-9_]{0,59}")
# Columns that would name one customer, one product or one home.
FORBIDDEN_ENDINGS = ("_id", "_key", "_code")
FORBIDDEN_NAMES = frozenset({"age", "postal_code", "customer", "article", "prod_name"})


class AnswersError(Exception):
    """A result table is missing, damaged, or not safe to make public."""


@dataclass(frozen=True)
class ResultTable:
    """One result table: its name, which question it answers, and what names one row."""

    name: str
    question: int
    title: str
    keys: tuple[str, ...]


RESULT_TABLES: tuple[ResultTable, ...] = (
    ResultTable("kpi_weekly", 1, "Sales week by week, in total and by channel", ("week_start",)),
    ResultTable("sales_year_on_year", 2, "The second year next to the first", ("period_order",)),
    ResultTable(
        "customers_by_channel_use",
        3,
        "Customers by the sales channels they used",
        ("channel_use_order",),
    ),
    ResultTable("return_rates", 4, "How many customers come back, and how soon", ("within_weeks",)),
    ResultTable(
        "spend_by_customer_percentile",
        5,
        "Spend by hundredth of the customers, best first",
        ("percentile",),
    ),
    ResultTable(
        "customers_across_years", 6, "Customers kept, lost and new in year 2", ("group_order",)
    ),
    ResultTable("customers_by_age_group", 7, "Customers by age group", ("age_group_order",)),
    ResultTable("baskets_by_size", 8, "Shopping days by number of pieces", ("basket_size_order",)),
    ResultTable("baskets_by_channel", 8, "Shopping days by sales channel", ("channel_use_order",)),
    ResultTable(
        "baskets_by_channel_and_size",
        8,
        "Shopping days by sales channel and number of pieces",
        ("channel_use_order", "basket_size_order"),
    ),
    ResultTable("sales_by_index_group", 9, "Sales by index group", ("index_group_name",)),
    ResultTable("sales_by_product_group", 9, "Sales by product group", ("product_group_name",)),
    ResultTable(
        "sales_by_index_and_product_group",
        9,
        "Sales by index group and product group",
        ("index_group_name", "product_group_name"),
    ),
    ResultTable("range_newness_weekly", 10, "How new the range is, week by week", ("week_start",)),
)

# One table as it is read: the names of its columns, and its rows.
Columns = list[str]
Rows = list[tuple]


def check_table(table: ResultTable, names: Columns, rows: Rows, smallest_group: int) -> None:
    """Stop with an AnswersError unless the table is a table of totals that may be shown."""

    def stop(reason: str) -> AnswersError:
        return AnswersError(f"{table.name}: {reason} It is not printed.")

    if not rows:
        raise stop("the table is empty.")
    if len(rows) > MAX_ROWS:
        raise stop(f"more than {MAX_ROWS} rows. That is a list of data, not a table of totals.")
    for name in names:
        if not PLAIN_NAME.fullmatch(name):
            raise stop("a column has a name in an unusual form.")
        if name.endswith(FORBIDDEN_ENDINGS) or name in FORBIDDEN_NAMES:
            raise stop(f"the column {name} would name a single customer or product.")
    missing = [key for key in table.keys if key not in names]
    if missing:
        raise stop(f"the column {missing[0]} is missing.")

    key_places = [names.index(key) for key in table.keys]
    seen = set()
    for row in rows:
        if len(row) != len(names):
            raise stop("a row does not have one value for each column.")
        key = tuple(row[place] for place in key_places)
        if None in key or key in seen:
            raise stop("two rows have the same key, or a key is empty.")
        seen.add(key)
        for name, value in zip(names, row, strict=True):
            # bool comes first: Python counts True and False as whole numbers too.
            if value is None or isinstance(value, bool | date):
                continue
            if isinstance(value, int):
                counts_people = any(word in name for word in COUNTS_OF_PEOPLE)
                if counts_people and 0 < value < smallest_group:
                    raise stop(f"a row counts fewer than {smallest_group} customers.")
            elif isinstance(value, float):
                if not math.isfinite(value):
                    raise stop(f"the column {name} holds a number that is not finite.")
            elif isinstance(value, str):
                if LOOKS_LIKE_AN_ID.search(value) or not PLAIN_LABEL.fullmatch(value):
                    raise stop(f"the column {name} holds text that is not a plain label.")
            else:
                raise stop(f"the column {name} holds a kind of value this job does not know.")


def in_order(table: ResultTable, names: Columns, rows: Rows) -> Rows:
    """The rows sorted by the table's key, so that the same table always prints the same."""
    key_places = [names.index(key) for key in table.keys]
    return sorted(rows, key=lambda row: tuple(row[place] for place in key_places))


def cell_as_text(value: object) -> str:
    """One value as it is written into a CSV file. cell_from_text reads it back."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        # repr writes as many digits as it takes to get exactly the same number back.
        return repr(value)
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def cell_from_text(text: str) -> object:
    """The value that cell_as_text wrote: nothing, yes or no, a number, a day or a label."""
    if text == "":
        return None
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"-?[0-9]+", text):
        return int(text)
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return date.fromisoformat(text)
    try:
        return float(text)
    except ValueError:
        return text


def as_csv(names: Columns, rows: Rows) -> str:
    """The table as CSV text: a line of column names, then one line per row."""
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(names)
    writer.writerows([cell_as_text(value) for value in row] for row in rows)
    return text.getvalue()


def from_csv(text: str) -> tuple[Columns, Rows]:
    """The column names and rows that as_csv wrote."""
    lines = list(csv.reader(io.StringIO(text)))
    if not lines:
        raise AnswersError("A table has no line of column names.")
    return lines[0], [tuple(cell_from_text(cell) for cell in line) for line in lines[1:]]


def fingerprint(text: str) -> str:
    """A short code worked out from the text. One changed character gives another code.

    It is the first half of a SHA-256 hash. Half is plenty to notice a damaged copy, and it
    cannot be mistaken for a customer id, which is as long as a whole hash.
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]
