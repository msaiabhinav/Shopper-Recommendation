"""The way of the result tables from BigQuery into this repository, and the rules on that way.

A result table may be printed in a public log only if it is a small table of totals. These
tests feed the code tables that break one rule each, and tables that break none. Every
table here is made up for the test. None of them is a result.
"""

from __future__ import annotations

from datetime import date

import pytest
import yaml
from local_bench import DBT_PROJECT

from retail.reports import collect_answers, export_answers
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    MARKDOWN_CHECK,
    MAX_ROWS,
    RESULT_TABLES,
    SMALLEST_GROUP,
    TABLE_SETS,
    AnswersError,
    ResultTable,
    as_csv,
    cell_as_text,
    cell_from_text,
    check_table,
    fingerprint,
    from_csv,
    in_order,
)

A_TABLE = ResultTable("made_up_table", "A made-up table", ("group_order",), 1)
NAMES = ["group_order", "group_name", "customers", "share_of_customers", "first_day", "is_full"]
ROWS = [
    (2, "Made-up group B", 40, 0.4, date(2019, 1, 2), False),
    (1, "Made-up group A", 60, 0.6, date(2018, 9, 26), True),
]


def made_up_rows(table: ResultTable) -> tuple[list[str], list[tuple]]:
    """A small table with the key columns of a real result table and two made-up rows."""
    names = [*table.keys, "pieces", "share_of_pieces"]
    rows = [(*[2 for _ in table.keys], 30, 0.3), (*[1 for _ in table.keys], 70, 0.7)]
    return names, rows


def read_made_up(name: str) -> tuple[list[str], list[tuple]]:
    return made_up_rows(next(table for table in RESULT_TABLES if table.name == name))


# ----------------------------------------------------------------------------------------
# The list of result tables
# ----------------------------------------------------------------------------------------


def test_every_question_has_a_result_table():
    assert {table.question for table in BUSINESS_QUESTIONS.tables} == set(range(1, 11))
    # The tables of the markdown check answer none of the ten questions.
    assert {table.question for table in MARKDOWN_CHECK.tables} == {None}
    assert all(table.name.startswith("markdown_") for table in MARKDOWN_CHECK.tables)


def test_every_table_is_in_one_set_and_every_set_has_its_own_folder():
    names = [table.name for table in RESULT_TABLES]
    assert len(names) == len(set(names))
    assert len(names) == sum(len(table_set.tables) for table_set in TABLE_SETS)
    folders = [table_set.folder for table_set in TABLE_SETS]
    assert len(folders) == len(set(folders))
    assert BUSINESS_QUESTIONS.folder == collect_answers.FOLDER


def test_the_list_is_the_list_of_the_sql_files():
    sql_files = {file.stem for file in (DBT_PROJECT / "models" / "reporting").glob("*.sql")}
    assert sql_files == {table.name for table in RESULT_TABLES}


# ----------------------------------------------------------------------------------------
# The rules
# ----------------------------------------------------------------------------------------


def test_a_table_of_totals_passes():
    check_table(A_TABLE, NAMES, ROWS, SMALLEST_GROUP)


def broken(change) -> tuple[list[str], list[tuple]]:
    names, rows = list(NAMES), [list(row) for row in ROWS]
    change(names, rows)
    return names, [tuple(row) for row in rows]


def too_many_rows(names, rows):
    rows[:] = [[number, "Made-up group", 50, 0.5, None, True] for number in range(MAX_ROWS + 1)]


def a_customer_column(names, rows):
    names[1] = "customer_key"


def an_exact_age(names, rows):
    names[1] = "age"


def an_id(names, rows):
    rows[0][1] = "0123456789abcdef" * 4


def a_sentence(names, rows):
    rows[0][1] = "Text with a line\nbreak"


def a_small_group(names, rows):
    rows[0][2] = SMALLEST_GROUP - 1


def no_key(names, rows):
    names[0] = "another_order"


def the_same_key_twice(names, rows):
    rows[1][0] = rows[0][0]


def an_empty_key(names, rows):
    rows[0][0] = None


def not_a_number(names, rows):
    rows[0][3] = float("nan")


def an_unknown_kind_of_value(names, rows):
    rows[0][3] = b"bytes"


def a_short_row(names, rows):
    rows[0].pop()


def no_rows(names, rows):
    rows.clear()


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (too_many_rows, "list of data"),
        (a_customer_column, "single customer or product"),
        (an_exact_age, "single customer or product"),
        (an_id, "not a plain label"),
        (a_sentence, "not a plain label"),
        (a_small_group, "fewer than 10 customers"),
        (no_key, "is missing"),
        (the_same_key_twice, "same key"),
        (an_empty_key, "same key"),
        (not_a_number, "not finite"),
        (an_unknown_kind_of_value, "does not know"),
        (a_short_row, "one value for each column"),
        (no_rows, "empty"),
    ],
)
def test_a_table_that_breaks_a_rule_is_refused(change, reason):
    names, rows = broken(change)
    with pytest.raises(AnswersError, match=reason):
        check_table(A_TABLE, names, rows, SMALLEST_GROUP)


@pytest.mark.parametrize("name", ["shopping_days", "customer_weeks", "came_back"])
def test_days_and_weeks_of_customers_count_as_customers(name):
    names, rows = broken(lambda names, rows: names.__setitem__(2, name))
    check_table(A_TABLE, names, rows, SMALLEST_GROUP)
    rows[0] = (*rows[0][:2], SMALLEST_GROUP - 1, *rows[0][3:])
    with pytest.raises(AnswersError, match="fewer than 10 customers"):
        check_table(A_TABLE, names, rows, SMALLEST_GROUP)


def test_the_sql_and_the_rules_use_the_same_smallest_group():
    project = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))
    assert project["vars"]["smallest_group"] == SMALLEST_GROUP


def test_a_group_of_no_customers_is_not_a_small_group():
    # Nobody at all is a total like any other. It says nothing about a person.
    names, rows = broken(lambda names, rows: rows[0].__setitem__(2, 0))
    check_table(A_TABLE, names, rows, SMALLEST_GROUP)


def test_the_labels_of_the_data_are_plain_labels():
    # Group names of this form occur in H&M's product table (docs/data_card.md).
    names, rows = broken(lambda names, rows: rows[0].__setitem__(1, "Socks & Tights"))
    check_table(A_TABLE, names, rows, SMALLEST_GROUP)
    names, rows = broken(lambda names, rows: rows[0].__setitem__(1, "Underwear/nightwear"))
    check_table(A_TABLE, names, rows, SMALLEST_GROUP)


# ----------------------------------------------------------------------------------------
# Writing a table as text and reading it back
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        False,
        0,
        -3,
        31788324,
        0.1,
        1 / 3,
        1e-07,
        2.0,
        date(2020, 9, 22),
        "6 to 9 pieces",
    ],
)
def test_a_value_comes_back_exactly(value):
    back = cell_from_text(cell_as_text(value))
    assert back == value and type(back) is type(value)


def test_a_table_comes_back_exactly():
    rows = in_order(A_TABLE, NAMES, ROWS)
    assert [row[0] for row in rows] == [1, 2]
    text = as_csv(NAMES, rows)
    assert text.splitlines()[0] == ",".join(NAMES)
    assert from_csv(text) == (NAMES, rows)


def test_one_changed_character_changes_the_fingerprint():
    text = as_csv(NAMES, ROWS)
    assert len(fingerprint(text)) == 32
    assert fingerprint(text) != fingerprint(text.replace("0.4", "0.5"))


# ----------------------------------------------------------------------------------------
# Printing in the job, and saving from the log
# ----------------------------------------------------------------------------------------


def printed_log(capsys, **options) -> str:
    assert export_answers.run(read_made_up, check_only=False, **options) == 0
    return capsys.readouterr().out


def as_github_shows_it(log: str) -> str:
    """GitHub puts the time in front of every line."""
    return "".join(f"2026-12-25T18:00:00.1234567Z {line}\r\n" for line in log.splitlines())


def test_the_printed_tables_are_saved_as_files(capsys, tmp_path):
    log = as_github_shows_it(printed_log(capsys))
    names = collect_answers.collect(log, "123456", tmp_path)
    assert names == [table.name for table in RESULT_TABLES]
    # Each set of tables gets a folder of its own, with a file per table and source.json.
    assert sorted(folder.name for folder in tmp_path.iterdir()) == sorted(
        table_set.name for table_set in TABLE_SETS
    )
    for table_set in TABLE_SETS:
        folder = tmp_path / table_set.name
        assert sorted(file.name for file in folder.iterdir()) == sorted(
            [f"{table.name}.csv" for table in table_set.tables] + ["source.json"]
        )
        for table in table_set.tables:
            saved = from_csv((folder / f"{table.name}.csv").read_text(encoding="utf-8"))
            names_made_up, rows_made_up = made_up_rows(table)
            assert saved == (names_made_up, in_order(table, names_made_up, rows_made_up))


def test_the_saved_tables_of_one_set_are_read_back(capsys, tmp_path):
    collect_answers.collect(printed_log(capsys), "123456", tmp_path)
    for table_set in TABLE_SETS:
        tables, run = collect_answers.saved_answers(table_set, tmp_path / table_set.name)
        assert run == "123456"
        assert list(tables) == [table.name for table in table_set.tables]
        first = table_set.tables[0]
        assert [row["pieces"] for row in tables[first.name]] == [70, 30]
    # A file that was changed after it was saved is refused.
    file = tmp_path / MARKDOWN_CHECK.name / f"{MARKDOWN_CHECK.tables[0].name}.csv"
    file.write_text(file.read_text(encoding="utf-8").replace("70", "71"), encoding="utf-8")
    with pytest.raises(AnswersError, match="was changed"):
        collect_answers.saved_answers(MARKDOWN_CHECK, tmp_path / MARKDOWN_CHECK.name)


def test_check_only_prints_no_number(capsys):
    assert export_answers.run(read_made_up, check_only=True) == 0
    out = capsys.readouterr().out
    assert "BEGIN TABLE" not in out and "0.3" not in out
    assert "No number was printed" in out


def test_nothing_is_printed_when_one_table_breaks_a_rule(capsys):
    def read(name):
        names, rows = read_made_up(name)
        if name == RESULT_TABLES[-1].name:
            names = [*names, "customer_id"]
            rows = [(*row, "x") for row in rows]
        return names, rows

    with pytest.raises(AnswersError):
        export_answers.run(read, check_only=False)
    assert capsys.readouterr().out == ""


def test_the_page_of_the_run_gets_tables_for_people(capsys, tmp_path, monkeypatch):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    printed_log(capsys)
    text = summary.read_text(encoding="utf-8")
    assert text.count("\n### ") == len(RESULT_TABLES)
    assert text.count("\n### Question ") == len(BUSINESS_QUESTIONS.tables)
    assert [line for line in text.splitlines() if line.startswith("## ")] == [
        f"## {table_set.what}" for table_set in TABLE_SETS
    ]
    assert "| 70 | 0.7000 |" in text


def damaged(log: str, how: str) -> str:
    first = RESULT_TABLES[0].name
    if how == "a changed number":
        return log.replace("0.3", "0.4", 1)
    if how == "a missing line":
        lines = log.splitlines(keepends=True)
        return "".join(line for place, line in enumerate(lines) if place != 2)
    if how == "a missing table":
        return log[log.index(f"END TABLE {first}") + len(f"END TABLE {first}\n") :]
    if how == "a table twice":
        end = log.index(f"END TABLE {first}") + len(f"END TABLE {first}\n")
        return log[:end] + log
    if how == "no end":
        return log.replace(f"END TABLE {first}\n", "", 1)
    if how == "an unknown table":
        text = "pieces\n"
        begin = f"BEGIN TABLE another | 0 rows | fingerprint {fingerprint(text)}"
        return f"{log}{begin}\n{text}END TABLE another\n"
    raise AssertionError(how)


@pytest.mark.parametrize(
    "how",
    [
        "a changed number",
        "a missing line",
        "a missing table",
        "a table twice",
        "no end",
        "an unknown table",
    ],
)
def test_a_damaged_log_is_refused_and_nothing_is_written(capsys, tmp_path, how):
    log = damaged(printed_log(capsys), how)
    with pytest.raises(AnswersError):
        collect_answers.collect(log, "123456", tmp_path / "answers")
    assert not (tmp_path / "answers").exists()


def test_the_run_has_to_be_a_plain_number(capsys, tmp_path):
    with pytest.raises(AnswersError, match="plain number"):
        collect_answers.collect(printed_log(capsys), "not/a/number", tmp_path)


def test_old_files_are_replaced(capsys, tmp_path):
    folder = tmp_path / BUSINESS_QUESTIONS.name
    folder.mkdir()
    (folder / "left_over.csv").write_text("old\n", encoding="utf-8")
    collect_answers.collect(printed_log(capsys), "123456", tmp_path)
    assert not (folder / "left_over.csv").exists()
