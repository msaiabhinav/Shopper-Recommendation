"""The result tables that the ask-the-data assistant may read, and what it is told about them.

The assistant answers a question from the small result tables of `reporting`. This file
says which of them it may read. It keeps a description of each in one file, tables.json,
which is the only thing about the data that an AI model is ever shown: the names of the
tables and columns, what each means, the labels that a column holds, and the first and
the last day of a column of days. No model is shown a row of figures.

The description is put together by code, from two things that are in the repository
anyway: the words that dbt keeps for every table and column
(dbt/models/reporting/reporting.yml) and the saved copies of the result tables (reports/).
`python -m retail.assistant.tables` writes it anew, and a test fails when the file is not
what the code writes.

Which tables are not on the list, and why:

- The two tables of the example customers of step 4.3. A row of them is about one
  customer, and the assistant answers from tables of totals only.
- Five tables of totals that leave a small count empty, where that count could be worked
  out from other public figures. `docs/decisions.md` names those numbers under steps 2B.1,
  3.3 and 5.1 and says that they are never written anywhere. An assistant that can add
  and take away would write them on request, so it does not get these tables.

Everything else is on the list: 71 tables. Some of them have empty cells too. Each of
those was looked at, and EMPTY_CELLS says what its empty cells are. A test fails when
the number of empty cells of a table changes, so that a new one is looked at as well.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from retail.reports import answers
from retail.reports.collect_answers import saved_answers

# The dataset of the result tables, as a query names it.
SCHEMA = "reporting"
# Whose customers a table is about. A query never reads tables of both.
RETAILER = "the retailer"
VOUCHER_SHOP = "the voucher shop"
# The sets of saved tables that are built on the voucher test, another company's data.
SETS_OF_THE_VOUCHER_SHOP = ("voucher_test", "voucher_rule")

CATALOGUE = Path(__file__).with_name("tables.json")
DESCRIPTIONS = Path("dbt/models/reporting/reporting.yml")

# The tables that the assistant does not get, each with the reason.
NOT_FOR_THE_ASSISTANT: dict[str, str] = {
    "customer_examples": "A row is about one example customer.",
    "customer_example_lists": "A row is about one example customer.",
    "customer_groups_by_index_group": (
        "A hidden small count of step 2B.1 could be worked out with it."
    ),
    "customer_groups_and_the_model": (
        "A hidden small count of step 2B.1 could be worked out with it."
    ),
    "discount_score_by_band": "A hidden small count of step 3.3 could be worked out with it.",
    "discount_score_by_group": "A hidden small count of step 3.3 could be worked out with it.",
    "final_list_by_group": "A hidden small count of step 5.1 could be worked out with it.",
}

# The listed tables with empty cells: how many, and what they are. None of them hides a
# count of people that other public figures would give away.
EMPTY_CELLS: dict[str, tuple[int, str]] = {
    "kpi_weekly": (
        11,
        "The split by sales channel of the week from 29 Apr 2020, and the year, week and "
        "quarter of the six days before year 1. The pieces of a channel in that week can "
        "be worked out from other totals, as the decisions page says of the public "
        "tables. Its customers cannot: no other table counts the customers of a channel "
        "in a week.",
    ),
    "customers_across_years": (
        2,
        "A share that does not exist: lost customers are no customers of year 2, and new "
        "ones are none of year 1.",
    ),
    "markdown_weekly": (2, "The year and the week of the six days before year 1."),
    "target_weekly": (
        60,
        "What happened in the 12 live weeks. It is left out on purpose, so that the page of "
        "step 2.1 stays free of it. The replay tables show those weeks.",
    ),
    "propensity_contest": (
        53,
        "Cells that do not apply to a row: the members of a blend in the rows of single "
        "models and rules, what was learned from in the rows of blends and rules, and the "
        "log loss of a rule.",
    ),
    "customer_groups": (
        2,
        "The price index of two groups that bought nothing in the 52 weeks before the day.",
    ),
    "simple_lists_by_place": (
        36,
        "The three columns about own products, in the rows of the best-seller list, which "
        "has no own products.",
    ),
    "ranked_lists": (1, "The list to beat is not ahead of itself."),
    "judged_lists": (1, "The list to beat is not ahead of itself."),
    "discount_balance": (2, "The fact with one value only, which is not compared."),
    "discount_score_weekly": (
        16,
        "The four columns about four weeks later, in the last four live weeks, which have "
        "no week four weeks later.",
    ),
}

# What a column holds, by the name that BigQuery has for it.
KINDS = {int: "INT64", float: "FLOAT64", date: "DATE", str: "STRING", bool: "BOOL"}
# The same kinds as the test bench calls them.
KINDS_ON_THE_BENCH = {
    "INT64": "BIGINT",
    "FLOAT64": "DOUBLE",
    "DATE": "DATE",
    "STRING": "VARCHAR",
    "BOOL": "BOOLEAN",
}
# A column of labels has few of them. More would be a list of data.
MOST_LABELS = 100


class TablesError(Exception):
    """The description of the tables cannot be made or read."""


@dataclass(frozen=True)
class Column:
    """One column of a result table."""

    name: str
    kind: str
    description: str
    # For a column of labels: every label it holds, in the order of the table.
    labels: tuple[str, ...] = ()
    # For a column of days: the first and the last day it holds, written as 2020-07-01.
    first: str = ""
    last: str = ""


@dataclass(frozen=True)
class Table:
    """One result table that the assistant may read."""

    name: str
    shop: str
    title: str
    description: str
    rows: int
    columns: tuple[Column, ...]

    def column(self, name: str) -> Column:
        for column in self.columns:
            if column.name == name:
                return column
        raise KeyError(name)


def _one_paragraph(text: str) -> str:
    return " ".join(str(text).split())


def _descriptions(file: Path) -> dict[str, dict]:
    """What dbt says about each result table and its columns."""
    # PyYAML comes with dbt. Only this function needs it: a job that asks the assistant
    # reads tables.json and nothing of dbt.
    import yaml

    models = yaml.safe_load(file.read_text(encoding="utf-8"))["models"]
    return {
        model["name"]: {
            "description": _one_paragraph(model.get("description", "")),
            "columns": {
                column["name"]: _one_paragraph(column.get("description", ""))
                for column in model.get("columns", [])
            },
        }
        for model in models
    }


def listed() -> list[tuple[answers.TableSet, answers.ResultTable]]:
    """The result tables that the assistant may read, each with the set it belongs to."""
    return [
        (table_set, table)
        for table_set in answers.TABLE_SETS
        for table in table_set.tables
        if table.name not in NOT_FOR_THE_ASSISTANT
    ]


def saved_rows() -> dict[str, list[dict[str, object]]]:
    """The saved copy of every listed table: its rows, each with its values by column."""
    rows = {}
    for table_set in answers.TABLE_SETS:
        tables, _ = saved_answers(table_set)
        for table in table_set.tables:
            if table.name not in NOT_FOR_THE_ASSISTANT:
                rows[table.name] = tables[table.name]
    return rows


def empty_cells(rows: list[dict[str, object]]) -> int:
    return sum(value is None for row in rows for value in row.values())


def build(descriptions: Path = DESCRIPTIONS) -> list[Table]:
    """The description of every listed table, from dbt's words and the saved tables."""
    words = _descriptions(descriptions)
    rows_of = saved_rows()
    tables = []
    for table_set, table in listed():
        if table.shows_examples:
            raise TablesError(f"{table.name} is a table of examples and may not be listed.")
        rows = rows_of[table.name]
        said = words.get(table.name)
        if said is None or not said["description"]:
            raise TablesError(f"{table.name} has no description in {descriptions}.")
        expected = EMPTY_CELLS.get(table.name, (0, ""))[0]
        if empty_cells(rows) != expected:
            raise TablesError(
                f"{table.name} has {empty_cells(rows)} empty cells, and {expected} were looked "
                "at. Look at the new ones before the assistant may read the table: could a "
                "hidden count be worked out? Then change EMPTY_CELLS or take the table off "
                "the list."
            )
        columns = []
        for name in rows[0]:
            values = [row[name] for row in rows if row[name] is not None]
            kinds = {KINDS[type(value)] for value in values}
            if len(kinds) != 1:
                raise TablesError(f"{table.name}.{name} holds values of more than one kind.")
            (kind,) = kinds
            if not said["columns"].get(name):
                raise TablesError(f"{table.name}.{name} has no description in {descriptions}.")
            labels = tuple(dict.fromkeys(values)) if kind == "STRING" else ()
            if len(labels) > MOST_LABELS:
                raise TablesError(f"{table.name}.{name} holds more than {MOST_LABELS} labels.")
            days = sorted(values) if kind == "DATE" else []
            columns.append(
                Column(
                    name,
                    kind,
                    said["columns"][name],
                    labels,
                    first=days[0].isoformat() if days else "",
                    last=days[-1].isoformat() if days else "",
                )
            )
        tables.append(
            Table(
                name=table.name,
                shop=VOUCHER_SHOP if table_set.name in SETS_OF_THE_VOUCHER_SHOP else RETAILER,
                title=table.title,
                description=said["description"],
                rows=len(rows),
                columns=tuple(columns),
            )
        )
    return tables


def as_text(tables: list[Table]) -> str:
    """The description as the text of tables.json."""
    content = {
        "about": (
            "What the ask-the-data assistant is told about the result tables. Code writes "
            "this file: python -m retail.assistant.tables. Never change it by hand."
        ),
        "schema": SCHEMA,
        "tables": [
            {
                "name": table.name,
                "shop": table.shop,
                "title": table.title,
                "description": table.description,
                "rows": table.rows,
                "columns": [
                    {
                        "name": column.name,
                        "kind": column.kind,
                        "description": column.description,
                        **({"labels": list(column.labels)} if column.labels else {}),
                        **({"first": column.first, "last": column.last} if column.first else {}),
                    }
                    for column in table.columns
                ],
            }
            for table in tables
        ],
    }
    return json.dumps(content, indent=1, ensure_ascii=True) + "\n"


def from_text(text: str) -> dict[str, Table]:
    """The tables that a text of tables.json describes, by name."""
    content = json.loads(text)
    if content.get("schema") != SCHEMA:
        raise TablesError("tables.json is about another dataset.")
    tables = {}
    for entry in content["tables"]:
        if entry["name"] in NOT_FOR_THE_ASSISTANT:
            raise TablesError(f"tables.json lists {entry['name']}, which is not for the assistant.")
        if entry["shop"] not in (RETAILER, VOUCHER_SHOP):
            raise TablesError(f"tables.json does not say whose customers {entry['name']} is about.")
        tables[entry["name"]] = Table(
            name=entry["name"],
            shop=entry["shop"],
            title=entry["title"],
            description=entry["description"],
            rows=entry["rows"],
            columns=tuple(
                Column(
                    column["name"],
                    column["kind"],
                    column["description"],
                    tuple(column.get("labels", ())),
                    column.get("first", ""),
                    column.get("last", ""),
                )
                for column in entry["columns"]
            ),
        )
    return tables


def load(file: Path = CATALOGUE) -> dict[str, Table]:
    """The tables that the assistant may read, by name."""
    return from_text(file.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Write the description of the result tables that the assistant may read."
    )
    parser.add_argument("--file", type=Path, default=CATALOGUE, help="where to write it")
    arguments = parser.parse_args(argv)
    tables = build()
    arguments.file.write_text(as_text(tables), encoding="utf-8")
    columns = sum(len(table.columns) for table in tables)
    print(f"Wrote {arguments.file}: {len(tables)} tables with {columns} columns.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
