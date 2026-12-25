"""The job that prints what is stored in BigQuery, with a stand-in for BigQuery.

The stand-in gives prepared notes about made-up tables, so these tests need no key and cost
nothing. The real run happens on GitHub.
"""

from types import SimpleNamespace

from google.api_core.exceptions import Forbidden

from retail.ingest import describe_tables
from retail.ingest.describe_tables import StoredTable

MIB = 1024**2
GIB = 1024**3


class FakeBigQuery:
    """Behaves like the three parts of BigQuery's client that this job uses."""

    project = "made-up-project"

    def __init__(self, datasets, error=None):
        # datasets: {"raw": [("articles", "TABLE", 4, 36 * MIB), ...], ...}
        self.datasets = datasets
        self.error = error

    def list_datasets(self):
        if self.error:
            raise self.error
        # BigQuery gives no promise about the order, so the stand-in gives them backwards.
        return [
            SimpleNamespace(dataset_id=name, reference=name) for name in reversed(self.datasets)
        ]

    def list_tables(self, dataset):
        return [
            SimpleNamespace(table_id=name, reference=(dataset, name))
            for name, _, _, _ in reversed(self.datasets[dataset])
        ]

    def get_table(self, reference):
        dataset, wanted = reference
        for name, kind, rows, size in self.datasets[dataset]:
            if name == wanted:
                return SimpleNamespace(
                    table_id=name, table_type=kind, num_rows=rows, num_bytes=size
                )
        raise AssertionError("the job asked for a table that was not listed")


MADE_UP = {
    "marts": [("dim_articles", "TABLE", 4, 30 * MIB), ("fct_purchases", "TABLE", 741, 2 * GIB)],
    "raw": [("articles", "TABLE", 4, 36 * MIB)],
    "staging": [("stg_articles", "VIEW", 0, 0)],
}


def test_tables_come_in_the_order_of_dataset_and_name():
    tables = describe_tables.stored_tables(FakeBigQuery(MADE_UP))
    assert [(table.dataset, table.name) for table in tables] == [
        ("marts", "dim_articles"),
        ("marts", "fct_purchases"),
        ("raw", "articles"),
        ("staging", "stg_articles"),
    ]


def test_a_view_stores_nothing_and_has_no_row_count():
    view = describe_tables.stored_tables(FakeBigQuery(MADE_UP))[-1]
    assert view == StoredTable("staging", "stg_articles", "view", None, 0)


def test_the_report_adds_up_the_sizes(capsys):
    assert describe_tables.run(FakeBigQuery(MADE_UP)) == 0
    printed = capsys.readouterr().out
    assert "| `marts` | `fct_purchases` | table | 741 | 2.00 GiB |" in printed
    assert "| `staging` | `stg_articles` | view |  | stores nothing |" in printed
    assert "- `marts` takes 2.03 GiB." in printed
    assert "- `raw` takes 36.0 MiB." in printed
    assert "`staging` takes" not in printed
    assert "Everything together takes 2.06 GiB. That is 21% of the 10 GiB" in printed


def test_the_report_is_also_written_for_the_page_of_the_run(tmp_path, monkeypatch):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    describe_tables.run(FakeBigQuery(MADE_UP))
    assert summary.read_text(encoding="utf-8").startswith("## What is stored in BigQuery\n\n|")


def test_more_than_the_free_storage_fails_the_job(capsys):
    too_much = {"marts": [("fct_purchases", "TABLE", 741, 11 * GIB)]}
    assert describe_tables.run(FakeBigQuery(too_much)) == 1
    assert "More than 10 GiB is stored." in capsys.readouterr().out


def test_a_name_in_another_form_is_not_printed():
    odd = {"raw": [("articles|<b>", "TABLE", 4, MIB)]}
    report = describe_tables.format_report(describe_tables.stored_tables(FakeBigQuery(odd)))
    assert "articles|" not in report
    assert "(a name in another form)" in report


def test_an_empty_project_stops_the_job(monkeypatch, capsys):
    monkeypatch.setattr(describe_tables.bigquery, "Client", lambda location: FakeBigQuery({}))
    assert describe_tables.main([]) == 1
    assert "Stopped: The project holds no tables yet." in capsys.readouterr().out


def test_a_refusal_by_bigquery_stops_the_job_without_quoted_text(monkeypatch, capsys):
    refusal = Forbidden('Access denied for "secret-thing"')
    fake = FakeBigQuery(MADE_UP, error=refusal)
    monkeypatch.setattr(describe_tables.bigquery, "Client", lambda location: fake)
    assert describe_tables.main([]) == 1
    printed = capsys.readouterr().out
    assert printed.startswith("Google Cloud project: made-up-project\nStopped: ")
    assert "secret-thing" not in printed
