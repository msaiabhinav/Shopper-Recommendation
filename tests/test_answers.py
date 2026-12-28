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
    CUSTOMER_GROUPS,
    CUSTOMER_MOVES,
    MARKDOWN_CHECK,
    MAX_ROWS,
    MODEL_COMPARISON,
    RANKED_LISTS,
    REPLAY,
    RESULT_TABLES,
    SIMPLE_LISTS,
    SMALLEST_GROUP,
    TABLE_SETS,
    TARGET_AND_FEATURES,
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
    # Nor do the two tables on the target and the features of stage 2.
    assert {table.question for table in TARGET_AND_FEATURES.tables} == {None}
    assert all(table.name.startswith("target_") for table in TARGET_AND_FEATURES.tables)
    # Nor do the five tables of step 2.2, on the comparison of the models.
    assert {table.question for table in MODEL_COMPARISON.tables} == {None}
    assert all(table.name.startswith("propensity_") for table in MODEL_COMPARISON.tables)
    assert len(MODEL_COMPARISON.tables) == 5
    # Nor do the two tables of step 2.3, on the replay of the live weeks.
    assert {table.question for table in REPLAY.tables} == {None}
    assert all(table.name.startswith("replay_") for table in REPLAY.tables)
    assert len(REPLAY.tables) == 2
    # Nor do the four tables of step 2B.1, on the customer groups.
    assert {table.question for table in CUSTOMER_GROUPS.tables} == {None}
    assert all(table.name.startswith("customer_groups") for table in CUSTOMER_GROUPS.tables)
    assert len(CUSTOMER_GROUPS.tables) == 4
    # Nor do the two tables of step 2B.2, on the moves between the customer groups.
    assert {table.question for table in CUSTOMER_MOVES.tables} == {None}
    assert all(table.name.startswith("customer_moves") for table in CUSTOMER_MOVES.tables)
    assert len(CUSTOMER_MOVES.tables) == 2
    # Nor do the four tables of step 4.1, on the two simple lists of products.
    assert {table.question for table in SIMPLE_LISTS.tables} == {None}
    assert all(table.name.startswith("simple_lists") for table in SIMPLE_LISTS.tables)
    assert len(SIMPLE_LISTS.tables) == 4
    # Nor do the seven tables of step 4.2, on the ranked list.
    assert {table.question for table in RANKED_LISTS.tables} == {None}
    assert all(table.name.startswith("ranked_lists") for table in RANKED_LISTS.tables)
    assert len(RANKED_LISTS.tables) == 7
    assert TABLE_SETS == (
        BUSINESS_QUESTIONS,
        MARKDOWN_CHECK,
        TARGET_AND_FEATURES,
        MODEL_COMPARISON,
        REPLAY,
        CUSTOMER_GROUPS,
        CUSTOMER_MOVES,
        SIMPLE_LISTS,
        RANKED_LISTS,
    )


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


# ----------------------------------------------------------------------------------------
# A second print is compared with the tables saved before
# ----------------------------------------------------------------------------------------

SAVED_BEFORE = "group,customers,spend,name,is_full\n1,70,10.5,A,true\n2,30,0.3,B,false\n"


def test_the_same_table_is_the_same_in_every_digit():
    assert collect_answers.compared(SAVED_BEFORE, SAVED_BEFORE) == "the same in every digit"


def test_a_sum_that_was_added_in_another_order_differs_only_in_its_last_digits():
    # 0.1 + 0.2 as a computer adds it. It is not exactly 0.3.
    assert repr(0.1 + 0.2) == "0.30000000000000004"
    now = SAVED_BEFORE.replace("0.3,", "0.30000000000000004,")
    assert collect_answers.compared(SAVED_BEFORE, now) == (
        "the same, but for the last digits of 1 decimal number"
    )


@pytest.mark.parametrize(
    ("before", "now", "what"),
    [
        ("1,70,", "1,71,", "1 value differs, the first in row 1, column customers"),
        ("0.3,", "0.3001,", "1 value differs, the first in row 2, column spend"),
        (",B,", ",C,", "1 value differs, the first in row 2, column name"),
        ("true", "false", "1 value differs, the first in row 1, column is_full"),
        ("10.5,", ",", "1 value differs, the first in row 1, column spend"),
        # A whole number is not a decimal number that happens to be whole.
        ("1,70,", "1,70.0,", "1 value differs, the first in row 1, column customers"),
        ("2,30,0.3,B,false\n", "", "it has 1 rows, and had 2"),
        ("customers", "pieces", "it has other columns"),
    ],
)
def test_any_other_difference_is_a_change(before, now, what):
    assert before in SAVED_BEFORE
    changed = SAVED_BEFORE.replace(before, now)
    assert collect_answers.compared(SAVED_BEFORE, changed) == f"CHANGED: {what}"


def test_several_changes_are_counted():
    now = SAVED_BEFORE.replace("1,70,", "1,71,").replace("2,30,", "2,29,")
    assert collect_answers.compared(SAVED_BEFORE, now) == (
        "CHANGED: 2 values differ, the first in row 1, column customers"
    )


def test_a_second_print_is_compared_before_the_files_are_replaced(capsys, tmp_path):
    log = as_github_shows_it(printed_log(capsys))
    first_time = collect_answers.changes(log, tmp_path)
    assert first_time == [f"{table.name}: saved for the first time" for table in RESULT_TABLES]

    collect_answers.collect(log, "123456", tmp_path)
    again = collect_answers.changes(log, tmp_path)
    assert again == [f"{table.name}: the same in every digit" for table in RESULT_TABLES]

    # A count in one saved table is not what the log holds.
    changed = RESULT_TABLES[0]
    file = tmp_path / BUSINESS_QUESTIONS.name / f"{changed.name}.csv"
    text = file.read_text(encoding="utf-8")
    assert text.count(",70,") == 1
    file.write_text(text.replace(",70,", ",77,"), encoding="utf-8")
    lines = collect_answers.changes(log, tmp_path)
    assert lines[0].startswith(f"{changed.name}: CHANGED: 1 value differs, the first in row ")
    assert lines[1:] == again[1:]


def test_saving_from_the_command_line_prints_the_comparison(capsys, tmp_path):
    log_file = tmp_path / "log.txt"
    log_file.write_text(as_github_shows_it(printed_log(capsys)), encoding="utf-8")
    reports = tmp_path / "reports"
    options = ["--log", str(log_file), "--run", "123456", "--reports", str(reports)]
    assert collect_answers.main(options) == 0
    first = capsys.readouterr().out
    assert f"Saved {len(RESULT_TABLES)} tables" in first
    assert first.count("saved for the first time") == len(RESULT_TABLES)
    assert "A table changed" not in first

    file = reports / MARKDOWN_CHECK.name / f"{MARKDOWN_CHECK.tables[0].name}.csv"
    text = file.read_text(encoding="utf-8")
    assert text.count(",70,") == 1
    file.write_text(text.replace(",70,", ",77,"), encoding="utf-8")
    assert collect_answers.main(options) == 0
    second = capsys.readouterr().out
    assert second.count("the same in every digit") == len(RESULT_TABLES) - 1
    assert second.count("CHANGED") == 1 and "A table changed" in second
    # The files now hold what the log holds again.
    assert ",70," in file.read_text(encoding="utf-8")
