"""Which result tables the ask-the-data assistant may read, and what it is told about them.

The description of the tables, tables.json, is written by code from dbt's words and from
the saved result tables. These tests make sure that the file is what the code writes, that
no table about single customers is on the list, that no table from which a hidden small
count could be worked out is on it, and that every empty cell of a listed table was
looked at.
"""

from __future__ import annotations

import json
from datetime import date

import pytest

from retail.assistant import tables
from retail.assistant.guard import INSIDE_QUOTES, counts_people
from retail.reports import answers

LISTED = tables.load()


def test_the_description_is_what_the_code_writes():
    """After a new print of the result tables, write the file anew and commit it."""
    assert tables.CATALOGUE.read_text(encoding="utf-8") == tables.as_text(tables.build()), (
        "tables.json is out of date. Run: uv run python -m retail.assistant.tables"
    )


def test_the_file_reads_back_as_it_was_written():
    built = tables.build()
    assert list(tables.from_text(tables.as_text(built)).values()) == built


def test_every_result_table_is_listed_or_has_a_reason():
    every = {table.name for table in answers.RESULT_TABLES}
    assert set(LISTED) | set(tables.NOT_FOR_THE_ASSISTANT) == every
    assert not set(LISTED) & set(tables.NOT_FOR_THE_ASSISTANT)
    assert len(every) == 78
    assert len(LISTED) == 71


def test_no_table_of_examples_is_listed():
    """A table of examples is about single customers. The assistant reads totals only."""
    examples = {table.name for table in answers.RESULT_TABLES if table.shows_examples}
    assert examples == {"customer_examples", "customer_example_lists"}
    assert examples <= set(tables.NOT_FOR_THE_ASSISTANT)
    for table in LISTED.values():
        assert "example" not in table.name
        for column in table.columns:
            assert column.name != answers.EXAMPLE_LABEL_COLUMN
            assert not column.name.endswith(answers.FORBIDDEN_ENDINGS)
            assert column.name not in answers.FORBIDDEN_NAMES


def test_the_tables_with_a_number_that_could_be_worked_out_are_not_listed():
    """The five tables behind the hidden numbers of steps 2B.1, 3.3 and 5.1.

    docs/decisions.md says of each that a small count can be worked out from it, with
    other public figures. Each of them leaves a count of people empty.
    """
    behind = {
        "customer_groups_by_index_group",
        "customer_groups_and_the_model",
        "discount_score_by_band",
        "discount_score_by_group",
        "final_list_by_group",
    }
    assert behind <= set(tables.NOT_FOR_THE_ASSISTANT)
    for name in behind:
        assert "could be worked out" in tables.NOT_FOR_THE_ASSISTANT[name]


def test_every_empty_cell_of_a_listed_table_was_looked_at():
    rows_of = tables.saved_rows()
    counted = {name: tables.empty_cells(rows) for name, rows in rows_of.items()}
    assert {name: count for name, count in counted.items() if count} == {
        name: count for name, (count, _) in tables.EMPTY_CELLS.items()
    }
    for _, reason in tables.EMPTY_CELLS.values():
        assert len(reason) > 20


def test_a_new_empty_cell_stops_the_description(monkeypatch):
    """A cell that a later build leaves empty has to be looked at by a person first."""
    rows_of = tables.saved_rows()
    changed = {name: [dict(row) for row in rows] for name, rows in rows_of.items()}
    changed["final_list_by_note"][0]["customers"] = None
    monkeypatch.setattr(tables, "saved_rows", lambda: changed)
    with pytest.raises(tables.TablesError, match="final_list_by_note has 1 empty cells"):
        tables.build()


def test_no_listed_table_leaves_a_count_of_people_empty_without_a_reason():
    """An empty count of people is either explained or the table is off the list."""
    rows_of = tables.saved_rows()
    with_an_empty_count = set()
    for name, table in LISTED.items():
        for column in table.columns:
            if counts_people(column.name, column.kind):
                if any(row[column.name] is None for row in rows_of[name]):
                    with_an_empty_count.add(name)
    # Each of these is explained in EMPTY_CELLS: the split by channel of one week, the
    # live weeks that step 2.1 leaves out, rows that a column does not apply to, and the
    # weeks that have no week four weeks later.
    assert with_an_empty_count == {
        "kpi_weekly",
        "target_weekly",
        "propensity_contest",
        "simple_lists_by_place",
        "discount_score_weekly",
    }
    assert with_an_empty_count <= set(tables.EMPTY_CELLS)


def test_no_listed_table_shows_a_small_count_of_people():
    rows_of = tables.saved_rows()
    for name, table in LISTED.items():
        for column in table.columns:
            if counts_people(column.name, column.kind):
                for row in rows_of[name]:
                    value = row[column.name]
                    assert value is None or value == 0 or value >= answers.SMALLEST_GROUP


def test_the_two_shops_are_told_apart_by_the_set_of_a_table():
    of_the_voucher_shop = {
        table.name
        for table_set in answers.TABLE_SETS
        if table_set.name in tables.SETS_OF_THE_VOUCHER_SHOP
        for table in table_set.tables
    }
    assert of_the_voucher_shop == {
        "discount_readout",
        "discount_effect",
        "discount_balance",
        "voucher_rule",
        "voucher_rule_check",
        "voucher_rule_by_tenth",
        "voucher_rule_model",
        "voucher_same_facts",
        "voucher_effect_within_facts",
    }
    for name, table in LISTED.items():
        expected = tables.VOUCHER_SHOP if name in of_the_voucher_shop else tables.RETAILER
        assert table.shop == expected


def test_every_table_and_column_is_described_in_plain_characters():
    for table in LISTED.values():
        assert answers.PLAIN_NAME.fullmatch(table.name)
        assert table.title and table.description and table.rows >= 1
        assert table.rows <= answers.MAX_ROWS
        names = [column.name for column in table.columns]
        assert len(names) == len(set(names))
        for column in table.columns:
            assert answers.PLAIN_NAME.fullmatch(column.name)
            assert column.kind in tables.KINDS_ON_THE_BENCH
            assert column.description
            assert bool(column.labels) == (column.kind == "STRING")


def test_every_label_can_be_written_in_a_query():
    """The checks allow a small set of characters inside quotes. Every label fits it."""
    for table in LISTED.values():
        for column in table.columns:
            for label in column.labels:
                assert set(label) <= INSIDE_QUOTES, (table.name, column.name, label)
                assert answers.PLAIN_LABEL.fullmatch(label)
                assert not answers.LOOKS_LIKE_AN_ID.search(label)


def test_a_file_that_lists_another_table_is_refused():
    content = json.loads(tables.CATALOGUE.read_text(encoding="utf-8"))
    content["tables"][0]["name"] = "customer_examples"
    with pytest.raises(tables.TablesError, match="not for the assistant"):
        tables.from_text(json.dumps(content))
    content = json.loads(tables.CATALOGUE.read_text(encoding="utf-8"))
    content["schema"] = "marts"
    with pytest.raises(tables.TablesError, match="another dataset"):
        tables.from_text(json.dumps(content))
    content = json.loads(tables.CATALOGUE.read_text(encoding="utf-8"))
    content["tables"][0]["shop"] = "somebody"
    with pytest.raises(tables.TablesError, match="whose customers"):
        tables.from_text(json.dumps(content))


def test_the_description_holds_no_row_of_figures():
    """A model is shown names, words, labels and days. No number of a table is among them."""
    content = json.loads(tables.CATALOGUE.read_text(encoding="utf-8"))
    for entry in content["tables"]:
        assert set(entry) == {"name", "shop", "title", "description", "rows", "columns"}
        for column in entry["columns"]:
            assert set(column) <= {"name", "kind", "description", "labels", "first", "last"}
            for label in column.get("labels", []):
                assert isinstance(label, str)
            # Only a column of days says which days it holds: the first and the last.
            assert ("first" in column) == ("last" in column) == (column["kind"] == "DATE")


def test_a_column_of_days_says_its_first_and_its_last_day():
    """The days are those of the saved table, so a model can tell which weeks a table holds."""
    days = 0
    rows_of = tables.saved_rows()
    for table in LISTED.values():
        rows = rows_of[table.name]
        for column in table.columns:
            if column.kind != "DATE":
                assert (column.first, column.last) == ("", "")
                continue
            held = sorted(row[column.name] for row in rows if row[column.name] is not None)
            assert (column.first, column.last) == (held[0].isoformat(), held[-1].isoformat())
            assert date.fromisoformat(column.first) <= date.fromisoformat(column.last)
            days += 1
    assert days >= 20
