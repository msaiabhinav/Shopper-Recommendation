"""The job that prints facts about the raw tables, with a stand-in for BigQuery.

The stand-in gives prepared answers, so these tests need no key and cost nothing. The real run
happens on GitHub. The answers here are made up and feed no result.
"""

from types import SimpleNamespace

import pytest
from google.api_core.exceptions import BadRequest

from retail.ingest import describe_raw

GIB = 1024**3


class Row:
    def __init__(self, *values):
        self._values = values

    def values(self):
        return self._values


class Answer(list):
    """What BigQuery gives back for one question: the rows, and the names of the columns."""

    def __init__(self, names, rows):
        super().__init__(Row(*row) for row in rows)
        self.schema = [SimpleNamespace(name=name) for name in names]


class FakeBigQuery:
    """Behaves like the few parts of BigQuery's client that this job uses."""

    project = "made-up-project"

    def __init__(self, answers, bytes_per_question=GIB // 2, error=None):
        self.answers = answers
        self.bytes_per_question = bytes_per_question
        self.error = error
        self.asked = []
        self.limits = []

    def query(self, sql, job_config):
        if self.error:
            raise self.error
        self.asked.append(sql)
        self.limits.append(job_config.maximum_bytes_billed)
        answer = self.answers[len(self.asked) - 1]

        def result(timeout, max_results):
            return Answer(answer.schema_names, answer.rows[:max_results])

        return SimpleNamespace(result=result, total_bytes_billed=self.bytes_per_question)


def prepared(names, rows):
    return SimpleNamespace(schema_names=names, rows=rows)


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "describe_2_second.sql").write_text("select 2", encoding="utf-8")
    (tmp_path / "describe_1_first.sql").write_text(
        "-- Title: Purchases (made up)\nselect 1", encoding="utf-8"
    )
    return tmp_path


def two_answers():
    return [
        prepared(["fact", "value"], [("Rows", "1,000"), ("First day", "2020-01-31")]),
        prepared(["calendar_month", "customers_who_bought"], [("2020-01", None)]),
    ]


def test_every_question_is_asked_in_file_order_and_printed_as_a_table(folder, capsys):
    client = FakeBigQuery(two_answers())

    assert describe_raw.run(folder, 10 * GIB, client) == 0

    assert client.asked == ["-- Title: Purchases (made up)\nselect 1", "select 2"]
    assert client.limits == [10 * GIB, 10 * GIB]
    printed = capsys.readouterr().out
    assert "### Purchases (made up)" in printed
    first = "| Fact | Value |\n| --- | --- |\n| Rows | 1,000 |\n| First day | 2020-01-31 |"
    assert first in printed
    # A file without a title line is named after the file. A missing value is shown as such.
    assert "### describe_2_second" in printed
    second = "| Calendar month | Customers who bought |\n| --- | --- |\n| 2020-01 | (none) |"
    assert second in printed
    assert "BigQuery read 1.00 GiB for these 2 answers." in printed


def test_the_tables_are_also_written_to_the_page_of_the_run(folder, tmp_path, monkeypatch):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    describe_raw.run(folder, GIB, FakeBigQuery(two_answers()))

    written = summary.read_text(encoding="utf-8")
    assert written.startswith("## Facts about the raw tables\n\n### Purchases (made up)\n")
    assert "| Rows | 1,000 |" in written
    assert "BigQuery read 1.00 GiB" in written


def test_an_answer_with_many_rows_is_not_printed(folder, capsys):
    many = prepared(["customer", "items"], [(f"row {n}", n) for n in range(400)])

    with pytest.raises(describe_raw.DescribeError, match="describe_1_first.sql: .*more than 300"):
        describe_raw.run(folder, GIB, FakeBigQuery([many]))

    assert "row 5" not in capsys.readouterr().out


def test_an_answer_that_holds_an_id_is_not_printed(folder, capsys):
    made_up_id = "ab" * 32
    leaking = prepared(["fact", "value"], [("Rows", "1,000"), ("Top customer", made_up_id)])

    with pytest.raises(describe_raw.DescribeError, match="looks like an id"):
        describe_raw.run(folder, GIB, FakeBigQuery([leaking]))

    printed = capsys.readouterr().out
    assert made_up_id not in printed
    assert "1,000" not in printed


def test_a_message_from_bigquery_is_shown_without_quoted_values(folder):
    error = BadRequest("Bad double value: 'made-up value' in column price")

    with pytest.raises(describe_raw.DescribeError) as stopped:
        describe_raw.run(folder, GIB, FakeBigQuery([], error=error))

    assert "made-up value" not in str(stopped.value)
    assert "Bad double value" in str(stopped.value)


def test_an_empty_folder_is_reported(tmp_path, capsys):
    assert describe_raw.main(["--folder", str(tmp_path)]) == 1
    assert "Run dbt compile first" in capsys.readouterr().out


def test_cells_cannot_break_the_table():
    assert describe_raw.as_text("Baby|Children\nSport") == "Baby\\|Children Sport"
    assert describe_raw.as_table(["a_b"], [["1"]]) == "| A b |\n| --- |\n| 1 |"
