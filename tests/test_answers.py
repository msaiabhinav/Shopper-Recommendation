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
    DISCOUNT_SCORE,
    FINAL_LIST,
    JUDGED_LISTS,
    MARKDOWN_CHECK,
    MAX_EXAMPLES,
    MAX_ROWS,
    MODEL_COMPARISON,
    PLACES_OF_A_LIST,
    RANKED_LISTS,
    REPLAY,
    RESULT_TABLES,
    SIMPLE_LISTS,
    SMALLEST_GROUP,
    TABLE_SETS,
    TARGET_AND_FEATURES,
    VOUCHER_RULE,
    VOUCHER_TEST,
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
    """A small table with the key columns of a real result table and two made-up rows.

    A table of the example customers of step 4.3 also gets the neutral label of each
    example, and the columns with the words of a product if it has any. One of those words
    looks like a number, and it has to stay a word on its way through a log and a file.
    """
    names = [*table.keys, "pieces", "share_of_pieces"]
    rows = [(*[2 for _ in table.keys], 30, 0.3), (*[1 for _ in table.keys], 70, 0.7)]
    if table.shows_examples:
        names = [*names, "example_label", *table.names_products]
        rows = [
            (*rows[0], "Customer B", *("Made-up word" for _ in table.names_products)),
            (*rows[1], "Customer A", *("1984" for _ in table.names_products)),
        ]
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
    # Nor do the ten tables of step 4.3, on the judgement on the live weeks. Eight of them
    # hold totals, and the last two show the example customers.
    assert {table.question for table in JUDGED_LISTS.tables} == {None}
    assert [table.name.startswith("judged_lists") for table in JUDGED_LISTS.tables] == [
        *[True] * 8,
        False,
        False,
    ]
    assert [table.name for table in JUDGED_LISTS.tables[8:]] == [
        "customer_examples",
        "customer_example_lists",
    ]
    assert len(JUDGED_LISTS.tables) == 10
    # Nor do the three tables of step 3.1, on the voucher test, which is another company's
    # data. Their names start with "discount", after the question of stage 3.
    assert {table.question for table in VOUCHER_TEST.tables} == {None}
    assert [table.name for table in VOUCHER_TEST.tables] == [
        "discount_readout",
        "discount_effect",
        "discount_balance",
    ]
    assert not any(table.shows_examples for table in VOUCHER_TEST.tables)
    # Nor do the six tables of step 3.3, on the discount score for H&M's customers. The
    # two pass lines of its test come first.
    assert {table.question for table in DISCOUNT_SCORE.tables} == {None}
    assert [table.name for table in DISCOUNT_SCORE.tables] == [
        "discount_score_lines",
        "discount_score",
        "discount_score_weekly",
        "discount_score_by_band",
        "discount_score_by_group",
        "discount_score_by_note",
    ]
    assert not any(table.shows_examples for table in DISCOUNT_SCORE.tables)
    # No table of the voucher test has a name that starts like the tables of the score:
    # the two are different data, and their tables are told apart by their names.
    assert not any(table.name.startswith("discount_score") for table in VOUCHER_TEST.tables)
    # Nor do the six tables of step 5.1, on the final list. They hold totals of the list:
    # the list itself, with a row for each customer, is no result table and is never
    # printed.
    assert {table.question for table in FINAL_LIST.tables} == {None}
    assert [table.name for table in FINAL_LIST.tables] == [
        "final_list_totals",
        "final_list_by_group",
        "final_list_by_note",
        "final_list_by_knowledge",
        "final_list_by_source",
        "final_list_models",
    ]
    assert not any(table.shows_examples for table in FINAL_LIST.tables)
    assert not any(table.names_products for table in FINAL_LIST.tables)
    # Nor do the six tables of step 3.2, on the yes or no rule that is tried on the voucher
    # test. They read the voucher test and nothing of H&M's, and their names start with
    # "voucher_", which no other result table does.
    assert {table.question for table in VOUCHER_RULE.tables} == {None}
    assert [table.name for table in VOUCHER_RULE.tables] == [
        "voucher_rule",
        "voucher_rule_check",
        "voucher_rule_by_tenth",
        "voucher_rule_model",
        "voucher_same_facts",
        "voucher_effect_within_facts",
    ]
    assert not any(table.shows_examples for table in VOUCHER_RULE.tables)
    assert not any(table.names_products for table in VOUCHER_RULE.tables)
    assert [table.name for table in RESULT_TABLES if table.name.startswith("voucher_")] == [
        table.name for table in VOUCHER_RULE.tables
    ]
    assert len(RESULT_TABLES) == 78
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
        JUDGED_LISTS,
        VOUCHER_TEST,
        DISCOUNT_SCORE,
        FINAL_LIST,
        VOUCHER_RULE,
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
# The tables of the example customers of step 4.3
# ----------------------------------------------------------------------------------------

# Step 4.3 shows the ranked lists of a few example customers, with the products by name. A
# row of such a table is about one customer, so it is the one kind of table that is not a
# table of totals. It passes only if it says what it is, and then it has rules of its own.
EXAMPLES = ResultTable(
    "made_up_examples", "Made-up examples", ("example_order",), shows_examples=True
)
EXAMPLE_LISTS = ResultTable(
    "made_up_example_lists",
    "The made-up lists of the made-up examples",
    ("example_order", "place"),
    shows_examples=True,
    names_products=("product_name",),
)
LIST_NAMES = [
    "example_order",
    "example_label",
    "place",
    "product_name",
    "source_name",
    "was_bought",
]
LIST_ROWS = [
    (1, "Customer A", 1, "Made-up jumper", "Bought before", True),
    (1, "Customer A", 2, "1984", "Best-sellers", False),
    (2, "Customer B", 1, "Tee (2-pack) + socks!", "Bought together", False),
    (2, "Customer B", 2, None, "Best-sellers", False),
]


def list_with(change) -> tuple[list[str], list[tuple]]:
    names, rows = list(LIST_NAMES), [list(row) for row in LIST_ROWS]
    change(names, rows)
    return names, [tuple(row) for row in rows]


def test_a_table_of_examples_passes_as_what_it_is():
    check_table(EXAMPLE_LISTS, LIST_NAMES, LIST_ROWS, SMALLEST_GROUP)
    # A table of examples without names of products passes too.
    names, rows = list_with(lambda names, rows: names.__setitem__(3, "group_name"))
    rows = [row for row in rows if row[3] is not None and "(" not in row[3]]
    check_table(EXAMPLES, names, [(row[0] * 10 + row[2], *row[1:]) for row in rows], SMALLEST_GROUP)
    # The retailer's names hold characters that a plain label may not have. They are fine.
    for name in (
        "Écru T-shirt",
        "Jeans 5-pkt (1)",
        "PE - CLARA SCARF",
        "A|B",
        "50% wool",
        "X" * 80,
    ):
        names, rows = list_with(lambda names, rows, name=name: rows[0].__setitem__(3, name))
        check_table(EXAMPLE_LISTS, names, rows, SMALLEST_GROUP)


def test_only_a_table_that_says_so_may_show_examples_or_name_products():
    as_totals = ResultTable("made_up_totals", "Made-up totals", ("example_order", "place"))
    # The same rows in a table of totals: the name of a product is refused.
    with pytest.raises(AnswersError, match="product_name would name a single customer or product"):
        check_table(as_totals, LIST_NAMES, LIST_ROWS, SMALLEST_GROUP)
    # And in a table of examples that does not say that it names products.
    only_examples = ResultTable(
        "made_up_examples", "Made-up examples", ("example_order", "place"), shows_examples=True
    )
    with pytest.raises(AnswersError, match="product_name would name a single customer or product"):
        check_table(only_examples, LIST_NAMES, LIST_ROWS, SMALLEST_GROUP)
    # A table cannot say that it names products without saying that it shows examples.
    with pytest.raises(ValueError, match="only a table of examples may name products"):
        ResultTable("made_up", "Made-up", ("place",), names_products=("product_name",))
    # Of the real tables, two show examples, and one of them names products.
    assert [table.name for table in RESULT_TABLES if table.shows_examples] == [
        "customer_examples",
        "customer_example_lists",
    ]
    assert {
        table.name: table.names_products for table in RESULT_TABLES if table.names_products
    } == {"customer_example_lists": ("product_name", "product_type", "colour")}
    assert MAX_EXAMPLES == 6 and PLACES_OF_A_LIST == 12


def no_label(names, rows):
    names[1] = "label_of_the_example"


def a_customer_key(names, rows):
    names[4] = "customer_key"


def the_number_of_a_product(names, rows):
    names[4] = "article_id"


def another_name_of_a_product(names, rows):
    names[4] = "prod_name"


def a_label_with_a_number(names, rows):
    rows[0][1] = "Customer 4711"


def a_label_with_a_name(names, rows):
    rows[0][1] = "Anna"


def a_seventh_letter(names, rows):
    rows[0][1] = "Customer G"


def no_label_at_all(names, rows):
    rows[0][1] = None


def seven_examples(names, rows):
    rows[:] = [
        [number, f"Customer {letter}", 1, "Made-up jumper", "Best-sellers", False]
        for number, letter in enumerate("ABCDEFG", start=1)
    ]


def thirteen_places(names, rows):
    rows[:] = [
        [number, f"Customer {letter}", place, "Made-up jumper", "Best-sellers", False]
        for number, letter in enumerate("ABCDEF", start=1)
        for place in range(1, PLACES_OF_A_LIST + 2)
    ]


def a_name_with_a_line_break(names, rows):
    rows[0][3] = "Made-up\njumper"


def a_name_with_a_tab(names, rows):
    rows[0][3] = "Made-up\tjumper"


def a_name_with_blanks_at_its_ends(names, rows):
    rows[0][3] = " Made-up jumper "


def an_empty_name(names, rows):
    rows[0][3] = ""


def a_name_that_is_too_long(names, rows):
    rows[0][3] = "X" * 81


def a_name_that_is_an_id(names, rows):
    rows[0][3] = "0123456789abcdef" * 4


def a_name_that_is_a_number(names, rows):
    rows[0][3] = 1984


def a_source_that_is_a_sentence(names, rows):
    rows[0][4] = "Text with a line\nbreak"


def two_rows_at_one_place(names, rows):
    rows[1][2] = rows[0][2]


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (no_label, "needs the column example_label"),
        (a_customer_key, "customer_key would name a single customer or product"),
        (the_number_of_a_product, "article_id would name a single customer or product"),
        (another_name_of_a_product, "prod_name would name a single customer or product"),
        (a_label_with_a_number, "a label that is not a neutral one"),
        (a_label_with_a_name, "a label that is not a neutral one"),
        (a_seventh_letter, "a label that is not a neutral one"),
        (no_label_at_all, "a label that is not a neutral one"),
        (seven_examples, "more than 6 example customers"),
        (thirteen_places, "more rows than the lists of the example customers can have"),
        (a_name_with_a_line_break, "holds a name that cannot be shown"),
        (a_name_with_a_tab, "holds a name that cannot be shown"),
        (a_name_with_blanks_at_its_ends, "holds a name that cannot be shown"),
        (an_empty_name, "holds a name that cannot be shown"),
        (a_name_that_is_too_long, "holds a name that cannot be shown"),
        (a_name_that_is_an_id, "holds a name that cannot be shown"),
        (a_name_that_is_a_number, "holds a name that cannot be shown"),
        # The rules for totals stay in force in a table of examples.
        (a_source_that_is_a_sentence, "not a plain label"),
        (two_rows_at_one_place, "same key"),
        (no_rows, "empty"),
    ],
)
def test_a_table_of_examples_that_breaks_a_rule_is_refused(change, reason):
    names, rows = list_with(change)
    with pytest.raises(AnswersError, match=reason):
        check_table(EXAMPLE_LISTS, names, rows, SMALLEST_GROUP)


def test_a_count_of_few_customers_is_refused_in_a_table_of_examples_too():
    names = ["example_order", "example_label", "customers"]
    rows = [(1, "Customer A", SMALLEST_GROUP), (2, "Customer B", SMALLEST_GROUP - 1)]
    check_table(EXAMPLES, names, rows[:1], SMALLEST_GROUP)
    with pytest.raises(AnswersError, match="fewer than 10 customers"):
        check_table(EXAMPLES, names, rows, SMALLEST_GROUP)


def test_the_name_of_a_product_stays_a_name_on_its_way_through_a_file():
    names = ["place", "product_name", "pieces"]
    rows = [
        (1, "1984", 12),
        (2, "2020-09-22", 3),
        (3, "true", 0),
        (4, "0.5", 7),
        (5, None, 1),
        (6, 'Tee "Classic", 2-pack', 4),
    ]
    text = as_csv(names, rows)
    assert from_csv(text, ("product_name",)) == (names, rows)
    # Read without that word, the names would become a number, a day, a yes and a decimal.
    plain = [row[1] for row in from_csv(text)[1]]
    assert plain[:4] == [1984, date(2020, 9, 22), True, 0.5]
    # The other columns are read as before, and a column that is not there changes nothing.
    assert [row[2] for row in from_csv(text, ("product_name",))[1]] == [12, 3, 0, 7, 1, 4]
    assert from_csv(text, ("another_column",)) == from_csv(text)


def test_the_closing_line_of_the_check_says_what_the_tables_are():
    totals = [(A_TABLE, NAMES, ROWS)] * 3
    assert export_answers.what_they_are(totals) == "All 3 result tables are tables of totals."
    with_examples = [*totals, (EXAMPLES, [], []), (EXAMPLE_LISTS, [], [])]
    assert export_answers.what_they_are(with_examples) == (
        "3 result tables are tables of totals, and 2 show a few example customers under "
        "neutral labels."
    )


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
            file = (folder / f"{table.name}.csv").read_text(encoding="utf-8")
            saved = from_csv(file, table.names_products)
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
    # The name of a product that looks like a number comes back from its file as a name.
    tables, _ = collect_answers.saved_answers(JUDGED_LISTS, tmp_path / JUDGED_LISTS.name)
    assert [row["product_name"] for row in tables["customer_example_lists"]] == [
        "1984",
        "Made-up word",
    ]
    assert [row["example_label"] for row in tables["customer_examples"]] == [
        "Customer A",
        "Customer B",
    ]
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
    # The last line says how many tables hold totals, and that two show examples.
    assert out.splitlines()[-1] == (
        "76 result tables are tables of totals, and 2 show a few example customers under "
        "neutral labels. No number was printed."
    )
    # Nothing of a table of examples is printed in this mode either: no label and no name.
    assert "Customer A" not in out and "1984" not in out and "Made-up word" not in out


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
    # The tables of the examples are there too, with the label and the words of a product.
    assert "| Customer A | 1984 | 1984 | 1984 |" in text


def test_a_name_cannot_break_the_table_on_the_page_of_the_run():
    # A bar would end the cell, and Markdown would read the other marks as bold, as a link
    # or as a tag. A plain label is shown as it is.
    assert export_answers.for_people("A|B *new* <b>_x_ [1] `y` ~z~ #1 \\") == (
        "A/B \\*new\\* \\<b\\>\\_x\\_ \\[1\\] \\`y\\` \\~z\\~ \\#1 \\\\"
    )
    assert export_answers.for_people("Garment Upper body") == "Garment Upper body"
    assert export_answers.for_people("Divided & Kids: 2-pack, 50/50.") == (
        "Divided & Kids: 2-pack, 50/50."
    )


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
