"""The second half of the ask-the-data assistant: BigQuery answers, and what is shown.

No test here talks to BigQuery. A stand-in answers in its place: it runs the query on
the bench, the saved copies of the result tables in DuckDB, and says about a trial run
what BigQuery would say. Other stand-ins say something else on purpose, and the half
that holds the key has to stop each time before a query runs.

Those tables are public, and no test here asserts a figure of them.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal

import pytest
from google.api_core.exceptions import BadRequest, Forbidden, NotFound

from retail.ai import local
from retail.assistant import answer, ask, bench, guard, judged, run_query, score, tables
from retail.reports import (
    discount_score,
    markdown_check,
    voucher_page,
    voucher_readout,
    voucher_rule,
)
from retail.reports.answers import SMALLEST_GROUP, TABLE_SETS
from retail.reports.project_tests import saved

LISTED = tables.load()
MODEL = local.MODELS[0].name
QUESTION = "How many customers have each note on the final list?"
GOOD = "SELECT note, customers FROM reporting.final_list_by_note ORDER BY note_order"
PROJECT = "a-made-up-project"


@pytest.fixture(scope="module")
def database():
    return bench.bench(LISTED)


def a_draft(sql: str = GOOD, refusal: str = "", question: str = QUESTION) -> ask.Draft:
    return ask.Draft(question, ("final_list_by_note",), sql, refusal, (sql,) if sql else (), ())


# ----------------------------------------------------------------------------------------
# A stand-in for BigQuery
# ----------------------------------------------------------------------------------------


class Named:
    def __init__(self, name):
        self.name = name


class Row:
    def __init__(self, cells):
        self.cells = tuple(cells)

    def values(self):
        return self.cells


class Rows:
    def __init__(self, names, rows):
        self.schema = [Named(name) for name in names]
        self.rows = [Row(row) for row in rows]

    def __iter__(self):
        return iter(self.rows)


class TableOfBigQuery:
    def __init__(self, project, dataset, name):
        self.project, self.dataset_id, self.table_id = project, dataset, name


class Job:
    def __init__(self, client, sql, trial):
        self.client, self.sql, self.trial = client, sql, trial
        self.statement_type = client.statement_type
        read = guard.check(sql, LISTED).tables if client.reads is None else client.reads
        self.referenced_tables = [
            TableOfBigQuery(client.reads_project, client.reads_dataset, name) for name in read
        ]
        self.total_bytes_processed = client.would_read
        # BigQuery counts at least ten megabytes for each table that a query reads.
        least = 10 * 1024**2 * len(read)
        self.total_bytes_billed = None if trial else max(client.would_read, least)

    def result(self, max_results=None):
        assert not self.trial, "A trial run has no rows."
        self.client.asked_for.append(max_results)
        if self.client.problem_of_the_run is not None:
            raise self.client.problem_of_the_run
        if self.client.gives is not None:
            names, rows = self.client.gives
        else:
            found = self.client.database.execute(self.sql)
            names = [column[0] for column in found.description]
            rows = found.fetchall()
        return Rows(names, rows[:max_results])


class BigQueryThatIsNone:
    """A stand-in for BigQuery. It answers from the bench and keeps what it was asked."""

    project = PROJECT

    def __init__(self, database, **says):
        self.database = database
        self.statement_type = says.pop("statement_type", "SELECT")
        # The tables that a trial run names, if not those of the query.
        self.reads = says.pop("reads", None)
        self.reads_project = says.pop("reads_project", PROJECT)
        self.reads_dataset = says.pop("reads_dataset", "reporting")
        self.would_read = says.pop("would_read", 10 * 1024**2)
        # Rows to give in place of the answer of the bench.
        self.gives = says.pop("gives", None)
        self.problem_of_the_trial = says.pop("problem_of_the_trial", None)
        self.problem_of_the_run = says.pop("problem_of_the_run", None)
        assert not says
        self.trials: list[str] = []
        self.runs: list[str] = []
        self.limits: list[int] = []
        self.asked_for: list[int | None] = []

    def query(self, sql, job_config):
        if job_config.dry_run:
            self.trials.append(sql)
            assert job_config.use_query_cache is False
            if self.problem_of_the_trial is not None:
                raise self.problem_of_the_trial
        else:
            self.runs.append(sql)
            self.limits.append(job_config.maximum_bytes_billed)
            assert job_config.use_legacy_sql is False
        return Job(self, sql, bool(job_config.dry_run))


class NeverAsked:
    """A stand-in for BigQuery that may not be asked anything."""

    project = PROJECT

    def query(self, sql, job_config):
        raise AssertionError("BigQuery was asked.")


def outside_the_fences(report: str) -> str:
    """The text of a report that stands in no code fence."""
    kept, inside = [], False
    for line in report.split("\n"):
        if line.startswith("```"):
            inside = not inside
        elif not inside:
            kept.append(line)
    assert not inside, "A code fence is left open."
    return "\n".join(kept)


# ----------------------------------------------------------------------------------------
# The whole way
# ----------------------------------------------------------------------------------------


def test_a_good_draft_is_answered_with_the_table_the_query_and_the_cautions(database, capsys):
    client = BigQueryThatIsNone(database)
    report = run_query.answered(a_draft(), MODEL, client, LISTED)
    # One trial, then one run, with the limit on what the run may read.
    assert client.trials == [GOOD] and client.runs == [GOOD]
    assert client.limits == [run_query.MOST_BYTES]
    assert client.asked_for == [bench.MOST_ROWS_READ + 1]
    assert report.startswith("## Ask the data\n\n**The question**\n\n```text\n" + QUESTION)
    assert "**The answer**, from BigQuery\n\n| note | customers |\n| --- | --- |\n" in report
    for label in LISTED["final_list_by_note"].column("note").labels:
        assert f"| {label} | " in report
    assert f"```sql\n{GOOD}\n```" in report
    assert f"The model: {MODEL}." in report
    for sentence in (
        answer.OF_THE_DISCOUNT_SCORE,
        answer.OF_THE_FINAL_LIST,
        answer.ALWAYS,
        answer.WHERE_TO_READ_MORE,
    ):
        assert f"- {sentence}" in report
    assert "There is no answer" not in report
    assert capsys.readouterr().out == (
        "BigQuery counts 10 MiB for this answer. It counts at least 10 MiB for each table "
        "that a query reads.\n"
    )


def test_from_the_question_to_the_answer(database):
    # Both halves in a row, with a stand-in for the model and one for BigQuery.
    left = ["final_list_by_note", f"```sql\n{GOOD};\n```"]
    first = ask.draft(
        QUESTION,
        LISTED,
        lambda messages, most_tokens: left.pop(0),
        lambda checked: bench.run(database, checked),
    )
    one, model = ask.from_text(ask.as_text(first, MODEL))
    client = BigQueryThatIsNone(database)
    report = run_query.answered(one, model, client, LISTED)
    assert client.runs == [GOOD] and "**The answer**, from BigQuery" in report


def test_a_draft_without_a_query_is_reported_and_bigquery_is_not_asked():
    for client in (None, NeverAsked()):
        report = run_query.answered(a_draft("", ask.NO_TABLE), MODEL, client, LISTED)
        assert f"**There is no answer.** The reason:\n\n```text\n{ask.NO_TABLE}\n```" in report
        assert run_query.WHAT_THE_ASSISTANT_IS in report
        assert "The answer**, from BigQuery" not in report and "```sql" not in report


# ----------------------------------------------------------------------------------------
# The draft is text from outside
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM marts.fct_final_list",
        "SELECT * FROM reporting.customer_examples",
        "SELECT * FROM reporting.final_list_by_group",
        "DELETE FROM reporting.final_list_by_note WHERE note_order = 1",
        "DROP TABLE reporting.final_list_by_note",
        "SELECT session_user() AS who FROM reporting.final_list_by_note",
        "SELECT a.customers FROM reporting.final_list_by_note AS a "
        "JOIN reporting.discount_readout AS b ON a.customers = b.customers",
        "SELECT note FROM reporting.final_list_by_note -- and more",
        "not a query at all",
    ],
)
def test_a_query_that_the_checks_refuse_never_reaches_bigquery(sql):
    report = run_query.answered(a_draft(sql), MODEL, NeverAsked(), LISTED)
    assert "**There is no answer.** The reason:" in report
    assert "The query of the draft did not pass the checks here: " in report
    assert "The answer**, from BigQuery" not in report


@pytest.mark.parametrize("sql", [GOOD + ";", f"`{GOOD}`".replace("`SELECT", "SELECT`", 1)])
def test_a_query_that_is_not_written_as_the_checks_write_it_never_reaches_bigquery(sql):
    # The first half hands on the query as the checks wrote it. Anything else is not from it.
    report = run_query.answered(a_draft(sql), MODEL, NeverAsked(), LISTED)
    assert "The query of the draft is not written as the checks write it." in report


def test_the_checked_query_stays_the_same_when_it_is_checked_again():
    for sql in (GOOD, GOOD + ";", f"  {GOOD}\n", GOOD.replace("reporting.", "`reporting`.")):
        once = guard.check(sql, LISTED)
        assert run_query.checked_once_more(a_draft(once.sql), LISTED) == once


def test_whatever_a_draft_says_stands_in_a_code_fence():
    odd = "See [the answer](https://example.org) <img src=x> ``` **now** | a | b |"
    for draft in (
        a_draft("", odd),
        a_draft("", odd, question=odd),
        a_draft("SELECT 1 AS " + "a" * 70 + " FROM reporting.final_list_by_note"),
    ):
        report = run_query.answered(draft, odd, NeverAsked(), LISTED)
        outside = outside_the_fences(report)
        for mark in ("https://", "<img", "](", "**now**"):
            assert mark not in outside
        # A fence cannot be closed from inside.
        assert report.count("```") % 2 == 0 and "`````" not in report


@pytest.mark.parametrize("name", ["", "A model", "[x](https://example.org)", MODEL + " ", "<b>"])
def test_a_model_is_named_only_if_this_project_knows_it(name, database):
    report = run_query.answered(a_draft(), name, BigQueryThatIsNone(database), LISTED)
    assert "The model: its name is not known here." in report
    if name.strip():
        assert name.strip() not in outside_the_fences(report).replace(MODEL, "")


def test_every_model_of_the_project_is_named(database):
    for model in local.MODELS:
        report = run_query.answered(a_draft(), model.name, BigQueryThatIsNone(database), LISTED)
        assert f"The model: {model.name}." in report


# ----------------------------------------------------------------------------------------
# What BigQuery says in the trial
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("says", "reason"),
    [
        ({"statement_type": "INSERT"}, "BigQuery does not read the query as a SELECT statement."),
        ({"statement_type": "SCRIPT"}, "BigQuery does not read the query as a SELECT statement."),
        ({"statement_type": None}, "BigQuery does not read the query as a SELECT statement."),
        (
            {"reads": ("final_list_by_note", "final_list_by_group")},
            "BigQuery says that the query reads other tables than the checks found.",
        ),
        (
            {"reads": ("final_list_totals",)},
            "BigQuery says that the query reads other tables than the checks found.",
        ),
        ({"reads": ()}, "BigQuery says that the query reads other tables than the checks found."),
        (
            {"reads_dataset": "marts"},
            "BigQuery says that the query reads outside the result tables.",
        ),
        (
            {"reads_dataset": "sample_reporting"},
            "BigQuery says that the query reads outside the result tables.",
        ),
        (
            {"reads_project": "another-project"},
            "BigQuery says that the query reads outside the result tables.",
        ),
        ({"would_read": run_query.MOST_BYTES + 1}, "MiB, and the limit is 100 MiB."),
    ],
)
def test_the_query_does_not_run_if_the_trial_says_something_else(says, reason, database):
    client = BigQueryThatIsNone(database, **says)
    report = run_query.answered(a_draft(), MODEL, client, LISTED)
    assert client.trials == [GOOD] and client.runs == []
    assert "**There is no answer.** The reason:" in report and reason in report


def test_a_query_at_the_limit_of_what_it_may_read_runs(database):
    client = BigQueryThatIsNone(database, would_read=run_query.MOST_BYTES)
    assert "**The answer**" in run_query.answered(a_draft(), MODEL, client, LISTED)
    assert client.runs == [GOOD]


@pytest.mark.parametrize("when", ["problem_of_the_trial", "problem_of_the_run"])
@pytest.mark.parametrize(
    "problem",
    [
        BadRequest(f"Unrecognized name: 'a secret word' in {PROJECT}.reporting.x at [1:8]"),
        NotFound(f'Not found: Table {PROJECT}:reporting.final_list_by_note "another secret"'),
        Forbidden(f"Access Denied: Project {PROJECT}: User does not have permission"),
    ],
)
def test_an_error_of_bigquery_is_reported_without_the_project_and_without_quotes(
    when, problem, database
):
    client = BigQueryThatIsNone(database, **{when: problem})
    report = run_query.answered(a_draft(), MODEL, client, LISTED)
    assert "**There is no answer.** The reason:\n\n```text\nBigQuery says: " in report
    assert PROJECT not in report and "secret" not in report
    assert "(the project)" in report
    assert client.runs == ([] if when == "problem_of_the_trial" else [GOOD])


# ----------------------------------------------------------------------------------------
# What BigQuery answers
# ----------------------------------------------------------------------------------------


def test_an_answer_with_too_many_rows_is_not_shown(database):
    many = (["customers"], [(100 + row,) for row in range(bench.MOST_ROWS_READ + 5)])
    client = BigQueryThatIsNone(database, gives=many)
    report = run_query.answered(a_draft(), MODEL, client, LISTED)
    assert "The answer has more than 1,000 rows." in report
    assert "The answer**, from BigQuery" not in report


def test_an_answer_with_other_columns_than_expected_is_not_shown(database):
    client = BigQueryThatIsNone(database, gives=(["note"], [("Show something new",)]))
    report = run_query.answered(a_draft(), MODEL, client, LISTED)
    assert "The answer does not have the columns that the checks expected." in report


@pytest.mark.parametrize(
    "value", [b"bytes", datetime(2020, 7, 1, 12, 0), {"a": 1}, [1, 2], 5j, object()]
)
def test_an_answer_with_a_kind_of_value_that_no_result_table_has_is_not_shown(value, database):
    client = BigQueryThatIsNone(
        database, gives=(["note", "customers"], [("Show something", value)])
    )
    report = run_query.answered(a_draft(), MODEL, client, LISTED)
    assert "**There is no answer.** The reason:" in report


def test_values_of_bigquery_become_plain_values(database):
    gives = (
        ["note", "customers"],
        [("Show something new", Decimal("12.5")), ("Show their 12 products", float("nan"))],
    )
    client = BigQueryThatIsNone(database, gives=gives)
    report = run_query.answered(a_draft(), MODEL, client, LISTED)
    assert "| Show something new | 12.5 |" in report
    assert "| Show their 12 products |  |" in report


# ----------------------------------------------------------------------------------------
# What is shown of an answer
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("value", [1, 5, 9, -1, -9, 3.0, -7.0, Decimal("4"), Decimal("-2.0")])
def test_a_whole_number_from_1_to_9_is_a_small_count(value):
    assert answer.is_a_small_count(value)


@pytest.mark.parametrize(
    "value",
    [0, 10, -10, 250, 0.5, 2.5, 9.99, -0.1, 0.0, Decimal("2.5"), True, False, None, "5", "few"]
    + [float("nan"), float("inf"), date(2020, 7, 1)],
)
def test_other_values_are_no_small_count(value):
    assert not answer.is_a_small_count(value)


def test_the_smallest_group_is_the_one_of_the_project():
    assert SMALLEST_GROUP == 10
    assert answer.is_a_small_count(SMALLEST_GROUP - 1)
    assert not answer.is_a_small_count(SMALLEST_GROUP)


def shown_of(database, sql: str) -> answer.Answer:
    checked = guard.check(sql, LISTED)
    names, rows = bench.run(database, checked)
    return answer.shown(names, rows, checked, LISTED)


def test_a_small_count_of_people_that_a_query_works_out_is_not_shown(database):
    # No listed table holds a small count. A query can still work one out, here on purpose.
    one = shown_of(
        database,
        "SELECT note, customers - customers + 3 AS few, customers - customers AS nobody, "
        "customers - customers + 10 AS ten, note_order, share_of_customers "
        "FROM reporting.final_list_by_note ORDER BY note_order",
    )
    assert one.names == ("note", "few", "nobody", "ten", "note_order", "share_of_customers")
    assert [row[1] for row in one.rows] == [answer.NOT_SHOWN] * 4
    # A count of nobody is fine, and so is a count of ten.
    assert [row[2] for row in one.rows] == [0] * 4
    assert [row[3] for row in one.rows] == [10] * 4
    # A small number that counts no people stays: the place of a note in its order.
    assert [row[4] for row in one.rows] == [1, 2, 3, 4]
    assert all(isinstance(row[5], float) for row in one.rows)
    assert one.cells_not_shown == 4 and one.rows_in_all == 4
    text = answer.as_markdown(one)
    assert text.count(f"| {answer.NOT_SHOWN} |") == 4
    assert '4 cells are "not shown": a count of fewer than 10 people is never shown' in text


@pytest.mark.parametrize(
    "worked_out",
    [
        "customers - customers + 3",
        "3 + customers - customers",
        "-(customers - customers + 3)",
        "(customers - customers + 3) * 2",
        "ABS(customers - customers - 3)",
        "MOD(customers, customers) + 3",
        "IF(customers > 0, 3, customers)",
        "IFNULL(NULLIF(customers, customers), 3)",
        "COALESCE(NULLIF(customers, customers), 3)",
        "CASE WHEN customers > 0 THEN customers - customers + 3 ELSE 0 END",
        "GREATEST(customers - customers, 3)",
        "LEAST(customers, 3)",
        "ROUND(customers - customers + 3)",
        "FLOOR(customers - customers + 3)",
        "CEIL(customers - customers + 3)",
        "CAST(customers - customers + 3 AS FLOAT64)",
    ],
)
def test_a_small_count_is_followed_through_what_a_query_does_with_it(worked_out, database):
    one = shown_of(database, f"SELECT {worked_out} AS few FROM reporting.final_list_by_note")
    assert [row[0] for row in one.rows] == [answer.NOT_SHOWN] * 4


@pytest.mark.parametrize(
    "summed",
    [
        "SUM(customers - customers + 1)",
        "MIN(customers - customers + 3)",
        "MAX(customers - customers + 3)",
        "AVG(customers - customers + 3)",
    ],
)
def test_a_small_count_is_followed_through_a_total(summed, database):
    one = shown_of(database, f"SELECT {summed} AS few FROM reporting.final_list_by_note")
    assert one.rows == ((answer.NOT_SHOWN,),)


def test_a_small_count_is_followed_through_queries_inside_queries(database):
    one = shown_of(
        database,
        "WITH a AS (SELECT note_order, customers - customers + 3 AS few "
        "FROM reporting.final_list_by_note), b AS (SELECT few + 1 AS more FROM a) "
        "SELECT more, (SELECT MAX(few) FROM a) AS most FROM b",
    )
    assert set(one.rows) == {(answer.NOT_SHOWN, answer.NOT_SHOWN)}


def test_a_share_and_a_number_of_rows_are_shown_as_they_are(database):
    one = shown_of(
        database,
        "SELECT COUNT(*) AS notes, COUNT(customers) AS filled, "
        "ROUND(100 * MIN(customers) / SUM(customers), 1) AS smallest_share "
        "FROM reporting.final_list_by_note",
    )
    # Four rows are no four people, and a share is no count.
    assert one.rows[0][:2] == (4, 4) and one.cells_not_shown == 0


def test_text_is_shown_only_if_it_is_a_label_of_the_tables_that_were_read(database):
    checked = guard.check(GOOD, LISTED)
    rows = [
        ("Show something new", 100),
        ("show something new", 100),
        ("SHOW SOMETHING NEW", 100),
        ("Frequent", 100),  # a label of another table
        ("Somebody's name", 100),
        ("", 100),
        (None, 100),
    ]
    one = answer.shown(["note", "customers"], rows, checked, LISTED)
    assert [row[0] for row in one.rows] == [
        "Show something new",
        "show something new",
        "SHOW SOMETHING NEW",
        answer.NOT_SHOWN,
        answer.NOT_SHOWN,
        answer.NOT_SHOWN,
        None,
    ]
    assert one.cells_not_shown == 3


def test_labels_keep_their_letters_when_a_query_changes_them(database):
    one = shown_of(
        database,
        "SELECT LOWER(note) AS small, UPPER(note) AS large, MIN(note) AS first_note "
        "FROM reporting.final_list_by_note GROUP BY note",
    )
    assert one.cells_not_shown == 0
    assert all(row[0] == row[0].lower() and row[1] == row[1].upper() for row in one.rows)


def test_a_value_of_no_known_kind_is_not_shown():
    checked = guard.check(GOOD, LISTED)
    rows = [("Show something new", datetime(2020, 7, 1, 8, 30)), ("Show something new", b"x")]
    one = answer.shown(["note", "customers"], rows, checked, LISTED)
    assert [row[1] for row in one.rows] == [answer.NOT_SHOWN] * 2


def test_days_and_yes_or_no_are_shown(database):
    one = shown_of(
        database,
        "SELECT week_start, customers > 10 AS many FROM reporting.final_list_totals",
    )
    assert one.rows == ((date(2020, 9, 23), True),)
    assert answer.as_markdown(one).endswith("| 2020-09-23 | yes |")


def test_a_column_without_a_plain_name_gets_a_number(database):
    one = shown_of(
        database,
        "SELECT COUNT(*), MAX(note_order), note FROM reporting.final_list_by_note GROUP BY note",
    )
    assert one.names == ("column_1", "column_2", "note")
    checked = guard.check(GOOD, LISTED)
    odd = answer.shown(["f0_", "a | b"], [("Show something new", 100)], checked, LISTED)
    assert odd.names == ("f0_", "column_2")


def test_a_long_answer_is_cut_and_says_so(database):
    one = shown_of(database, "SELECT week_start, pieces FROM reporting.kpi_weekly")
    assert one.rows_in_all == LISTED["kpi_weekly"].rows > answer.MOST_ROWS_SHOWN
    assert len(one.rows) == answer.MOST_ROWS_SHOWN
    text = answer.as_markdown(one)
    # The line under the names of the columns, and then the rows.
    assert text.count("\n| ") == 1 + answer.MOST_ROWS_SHOWN
    assert f"These are the first 50 of {one.rows_in_all:,} rows." in text


def test_an_answer_without_rows_says_so(database):
    one = shown_of(database, "SELECT note FROM reporting.final_list_by_note WHERE note_order > 9")
    assert one.rows == () and answer.as_markdown(one) == "The query found no rows."


def test_the_answer_and_the_checks_have_to_agree_on_the_columns():
    checked = guard.check(GOOD, LISTED)
    with pytest.raises(ValueError):
        answer.shown(["note"], [("Show something new",)], checked, LISTED)


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (None, ""),
        (True, "yes"),
        (False, "no"),
        (0, "0"),
        (1234567, "1,234,567"),
        (-1234, "-1,234"),
        (3.0, "3"),
        (0.5, "0.5"),
        (0.1183, "0.1183"),
        (100 * 0.118, "11.8"),
        (1234.5, "1,234.5"),
        (-0.25, "-0.25"),
        (0.0000001, "0"),
        (date(2020, 7, 8), "2020-07-08"),
        ("Buy again", "Buy again"),
        (answer.NOT_SHOWN, "not shown"),
    ],
)
def test_a_cell_is_written_for_a_person(value, text):
    assert answer.cell_as_text(value) == text


# ----------------------------------------------------------------------------------------
# The cautions
# ----------------------------------------------------------------------------------------


def cautions_of(*names: str) -> list[str]:
    read = " JOIN ".join(
        f"reporting.{name} AS t{place}" + (f" ON t{place}.x = t1.x" if place > 1 else "")
        for place, name in enumerate(names, start=1)
    )
    del read  # The checks are not asked: the cautions look at the names of the tables only.
    return answer.cautions(guard.Checked("", tuple(names), ()), LISTED)


def test_every_table_of_the_assistant_has_its_cautions():
    for name, table in LISTED.items():
        said = cautions_of(name)
        assert said[-1] == answer.WHERE_TO_READ_MORE
        if table.shop == tables.VOUCHER_SHOP:
            # Another company's data: the paper is named, and H&M's sentence is not said.
            assert said[0] == answer.OF_THE_VOUCHER_TEST and "DESCN (KDD 2022)" in said[0]
            assert answer.ALWAYS not in said and answer.ALWAYS_OF_THE_VOUCHER_SHOP in said
            assert answer.OF_THE_DISCOUNT_SCORE not in said
        else:
            assert answer.ALWAYS in said and answer.OF_THE_VOUCHER_TEST not in said
            assert answer.OF_THE_VOUCHER_RULE not in said


@pytest.mark.parametrize(
    ("start", "sentences"),
    [
        ("discount_score", [answer.OF_THE_DISCOUNT_SCORE, answer.OF_REDUCED_PRICES]),
        (
            "final_list",
            [answer.OF_THE_DISCOUNT_SCORE, answer.OF_THE_FINAL_LIST, answer.OF_THE_SCORES],
        ),
        ("voucher_rule", [answer.OF_THE_VOUCHER_TEST, answer.OF_THE_VOUCHER_RULE]),
        ("voucher_", [answer.OF_THE_VOUCHER_TEST]),
        ("discount_readout", [answer.OF_THE_VOUCHER_TEST]),
        ("discount_effect", [answer.OF_THE_VOUCHER_TEST]),
        ("discount_balance", [answer.OF_THE_VOUCHER_TEST]),
        ("simple_lists", [answer.OF_THE_LISTS]),
        ("ranked_lists", [answer.OF_THE_LISTS]),
        ("judged_lists", [answer.OF_THE_LISTS]),
        ("markdown_", [answer.OF_REDUCED_PRICES]),
        ("propensity_", [answer.OF_THE_SCORES]),
        ("replay_", [answer.OF_THE_SCORES]),
    ],
)
def test_the_tables_of_a_step_carry_the_cautions_of_that_step(start, sentences):
    names = [name for name in LISTED if name.startswith(start)]
    assert names, start
    for name in names:
        said = cautions_of(name)
        for sentence in sentences:
            assert sentence in said, (name, sentence)


def test_the_tables_of_the_voucher_test_are_never_taken_for_tables_of_the_discount_score():
    # Both families have names that start with "discount". The shop decides, not the name.
    for name in ("discount_readout", "discount_effect", "discount_balance"):
        assert LISTED[name].shop == tables.VOUCHER_SHOP
        assert answer.OF_THE_DISCOUNT_SCORE not in cautions_of(name)
        assert answer.OF_REDUCED_PRICES not in cautions_of(name)
    for name in LISTED:
        if name.startswith("discount_score"):
            assert LISTED[name].shop == tables.RETAILER


def test_a_query_on_two_tables_carries_the_cautions_of_both():
    said = cautions_of("judged_lists_weekly", "discount_score_weekly")
    assert answer.OF_THE_LISTS in said and answer.OF_THE_DISCOUNT_SCORE in said
    assert len(said) == len(set(said))


def test_the_cautions_say_what_the_saved_tables_of_the_project_say():
    # Each caution repeats a verdict. If a new build gives another verdict, the sentence
    # has to be written anew, and this test says so.
    sets = {table_set.name: table_set for table_set in TABLE_SETS}
    found, _ = saved([sets[name] for name in ("markdown_check", "discount_score")])
    score = discount_score.the_check(found)
    assert score.bought_anyway.holds and not score.reduced_share_later.holds
    assert "passed one of its two pass lines and missed the other" in answer.OF_THE_DISCOUNT_SCORE
    assert not markdown_check.verdict(markdown_check.pass_lines(found))
    assert "cannot be read from the prices reliably" in answer.OF_REDUCED_PRICES

    found, _ = saved([sets[name] for name in ("voucher_test", "voucher_rule")])
    voucher_test = voucher_readout.the_check(found)
    assert voucher_page.is_cautioned(found, voucher_test)
    assert len(voucher_page.far_from_zero(found)) == 3
    assert "Three facts differ between the two groups" in answer.OF_THE_VOUCHER_TEST
    by_rule = voucher_rule.checks(found)
    assert by_rule[voucher_rule.THE_RULE].verdict == voucher_rule.CANNOT_TELL
    assert by_rule[voucher_rule.LIKELY_TO_RESPOND].passed
    assert "cannot tell the yes or no rule for vouchers from a random choice" in (
        answer.OF_THE_VOUCHER_RULE
    )
    assert "the simple order by who responds came out ahead" in answer.OF_THE_VOUCHER_RULE


def test_no_caution_can_be_read_as_a_plan_to_send_something_or_names_an_amount():
    sentences = [
        value
        for name, value in vars(answer).items()
        if name.isupper() and isinstance(value, str) and " " in value
    ] + [run_query.WHAT_THE_ASSISTANT_IS]
    sentences += [run_query.about_the_model(MODEL, outcome) for outcome in OUTCOMES_OF_THE_TEST]
    assert len(sentences) >= 11 + len(OUTCOMES_OF_THE_TEST)
    for sentence in sentences:
        small = sentence.lower()
        for word in ("e-mail", "email", "campaign", "coupon", "browsing", "$", "%", "dollar"):
            assert word not in small, sentence
        if "sent" in small or "send" in small:
            assert "nothing is sent to anybody" in small
        assert sentence.isascii() and "|" not in sentence and "`" not in sentence


# ----------------------------------------------------------------------------------------
# Every answer says how its model did in the test of the models
# ----------------------------------------------------------------------------------------

CHOSEN = local.MODELS[0].key


def outcome_of(verdict: str = score.PASSED, right: int = 60, chosen: str = CHOSEN) -> dict:
    """A made-up outcome of the test of the models, as judged.py saves it."""
    return {
        "what": "The outcome of the test of the models, worked out from the saved records.",
        "rounds": 3,
        "chosen": chosen,
        "questions": 108,
        "right": right,
        "right_of_the_look_up": 12,
        "verdict": verdict,
    }


OUTCOMES_OF_THE_TEST = [
    None,
    outcome_of(score.PASSED),
    outcome_of(score.FAILED, right=40),
    outcome_of(chosen=local.MODELS[1].key),
]


def test_an_answer_says_what_the_test_found_whether_the_assistant_passed_or_not():
    passed = run_query.about_the_model(MODEL, outcome_of(score.PASSED, right=60))
    assert passed == (
        "The model that wrote the query was tested on questions with known answers: 60 of its "
        f"108 answers to the judging questions were right. {score.PASSED}. "
        "Read the query before you rely on the answer."
    )
    failed = run_query.about_the_model(MODEL, outcome_of(score.FAILED, right=40))
    assert "40 of its 108 answers to the judging questions were right" in failed
    assert f"{score.FAILED}. {run_query.READ_THE_QUERY}" in failed
    assert score.PASSED not in failed


def test_an_answer_of_another_model_than_the_chosen_one_says_so():
    other = outcome_of(chosen=local.MODELS[1].key)
    assert run_query.about_the_model(MODEL, other) == (
        f"{run_query.NOT_THE_CHOSEN_ONE} {run_query.READ_THE_QUERY}"
    )
    # The name of the model comes from the draft. A name that nobody knows is no chosen one.
    assert run_query.about_the_model("a model of nobody", outcome_of()) == (
        f"{run_query.NOT_THE_CHOSEN_ONE} {run_query.READ_THE_QUERY}"
    )


@pytest.mark.parametrize(
    "outcome",
    [
        None,
        {},
        {"chosen": CHOSEN},
        {**outcome_of(), "right": "many"},
        {**outcome_of(), "chosen": "a-model-of-nobody"},
    ],
)
def test_without_a_saved_outcome_that_can_be_read_an_answer_says_that_its_model_is_untested(
    outcome,
):
    assert run_query.about_the_model(MODEL, outcome) == (
        f"{run_query.NOT_TESTED} {run_query.READ_THE_QUERY}"
    )


def test_what_the_test_found_stands_first_among_the_things_to_keep_in_mind(database):
    client = BigQueryThatIsNone(database)
    report = run_query.answered(a_draft(), MODEL, client, LISTED, outcome_of(score.FAILED, 40))
    kept_in_mind = report.split("**What to keep in mind**")[1].strip().splitlines()
    assert kept_in_mind[0] == "- " + run_query.about_the_model(MODEL, outcome_of(score.FAILED, 40))
    checked = guard.check(GOOD, LISTED)
    assert kept_in_mind[1:] == [f"- {one}" for one in answer.cautions(checked, LISTED)]
    # An answer that is not shown says why, and nothing about the model.
    nothing = run_query.answered(a_draft("", ask.NO_QUERY), MODEL, None, LISTED, outcome_of())
    assert "judging questions" not in nothing and run_query.READ_THE_QUERY not in nothing


def test_the_job_reads_the_saved_outcome_of_the_test(database, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(run_query.bigquery, "Client", lambda location: BigQueryThatIsNone(database))
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    draft = tmp_path / "draft.json"
    draft.write_text(ask.as_text(a_draft(), MODEL), encoding="utf-8")
    # No saved outcome: the answer says that its model is untested.
    monkeypatch.setattr(judged, "FOLDER", tmp_path / "no_test_yet")
    assert run_query.main(["--draft", str(draft)]) == 0
    assert f"- {run_query.NOT_TESTED} {run_query.READ_THE_QUERY}" in capsys.readouterr().out
    # A saved outcome: the answer says what the test found.
    folder = tmp_path / "model_test"
    folder.mkdir()
    saved = outcome_of(score.FAILED, right=40)
    (folder / judged.RESULT_FILE).write_text(json.dumps(saved), encoding="utf-8")
    monkeypatch.setattr(judged, "FOLDER", folder)
    assert run_query.main(["--draft", str(draft)]) == 0
    printed = capsys.readouterr().out
    assert "- " + run_query.about_the_model(MODEL, saved) in printed
    assert run_query.NOT_TESTED not in printed


# ----------------------------------------------------------------------------------------
# The job
# ----------------------------------------------------------------------------------------


def test_the_job_writes_the_answer_into_the_log_and_into_the_summary(
    database, monkeypatch, tmp_path, capsys
):
    clients = []

    def a_client(location):
        assert location == "US"
        clients.append(BigQueryThatIsNone(database))
        return clients[-1]

    monkeypatch.setattr(run_query.bigquery, "Client", a_client)
    summary = tmp_path / "summary.md"
    summary.write_text("What stood there before.\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    draft = tmp_path / "draft.json"
    draft.write_text(ask.as_text(a_draft(), MODEL), encoding="utf-8")
    assert run_query.main(["--draft", str(draft)]) == 0
    printed = capsys.readouterr().out
    written = summary.read_text(encoding="utf-8")
    assert written.startswith("What stood there before.\n## Ask the data\n")
    assert written.split("What stood there before.\n")[1] in printed
    assert len(clients) == 1 and clients[0].runs == [GOOD]


def test_the_job_asks_for_no_key_if_the_draft_holds_no_query(monkeypatch, tmp_path, capsys):
    def never(location):
        raise AssertionError("A client for BigQuery was made.")

    monkeypatch.setattr(run_query.bigquery, "Client", never)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    draft = tmp_path / "draft.json"
    draft.write_text(ask.as_text(a_draft("", ask.NO_QUERY), MODEL), encoding="utf-8")
    assert run_query.main(["--draft", str(draft)]) == 0
    assert ask.NO_QUERY in capsys.readouterr().out


def test_the_job_stops_on_a_file_that_is_no_draft(monkeypatch, tmp_path):
    monkeypatch.setattr(run_query.bigquery, "Client", lambda location: NeverAsked())
    draft = tmp_path / "draft.json"
    draft.write_text('{"draft": 1, "sql": "SELECT 1"}', encoding="utf-8")
    with pytest.raises(ask.AskError):
        run_query.main(["--draft", str(draft)])
