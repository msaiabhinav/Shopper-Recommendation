"""The load job from start to finish, with a stand-in for BigQuery.

The stand-in keeps the uploaded rows in memory, so these tests need no key and cost nothing.
The real run happens on GitHub. The rows here are made up and feed no result.
"""

import csv
import io
import re
from dataclasses import replace
from types import SimpleNamespace

import pytest
from google.cloud import bigquery

from retail.ingest import load_raw
from retail.ingest.raw_files import ARTICLES, CUSTOMERS, TRANSACTIONS, RawFileError

# 20 made-up customer ids. Two of them start with 00 to 19, so the sample is exactly a tenth.
IDS = [f"{number:02x}" + "0" * 62 for number in (0x00, 0x19, *range(0x1A, 0x2C))]


class FakeBigQuery:
    """Behaves like the few parts of BigQuery's client that the load job uses."""

    project = "made-up-project"

    def __init__(self, rows_lost=0, table_expiry_days=None):
        self.rows_lost = rows_lost
        self.table_expiry_days = table_expiry_days
        self.tables = {}
        self.configs = {}

    def create_dataset(self, dataset, exists_ok=False):
        if self.table_expiry_days:
            dataset.default_table_expiration_ms = self.table_expiry_days * 24 * 60 * 60 * 1000
        return dataset

    def load_table_from_file(self, source, table_id, job_config):
        text = io.StringIO(source.read().decode("utf-8"), newline="")
        rows = list(csv.reader(text))[job_config.skip_leading_rows :]
        self.tables[table_id] = rows[: len(rows) - self.rows_lost]
        self.configs[table_id] = job_config
        return SimpleNamespace(
            result=lambda timeout: None, output_rows=len(self.tables[table_id]), errors=None
        )

    def get_table(self, table_id):
        # Pretend every row takes 1,024 bytes.
        return SimpleNamespace(expires=None, num_bytes=1024 * len(self.tables[table_id]))

    def query(self, sql, job_config):
        assert job_config.maximum_bytes_billed == 10 * 1024**3
        table_id = re.search(r"`([^`]+)`", sql).group(1)
        answer = [SimpleNamespace(row_count=len(self.tables[table_id]))]
        return SimpleNamespace(result=lambda timeout: answer)


@pytest.fixture
def folder(tmp_path):
    """Three tiny files with the real column names and made-up rows."""
    products = ["0000000001", "0000000002", "0000000003"]
    files = {
        ARTICLES: [[product] + ["x"] * 24 for product in products],
        CUSTOMERS: [[customer_id] + [""] * 6 for customer_id in IDS],
        TRANSACTIONS: [["2000-01-01", customer_id, products[0], "0.5", "1"] for customer_id in IDS],
    }
    for raw_file, rows in files.items():
        with (tmp_path / raw_file.file_name).open("w", encoding="utf-8", newline="") as target:
            csv.writer(target, lineterminator="\n").writerows([raw_file.columns, *rows])
    return tmp_path


# The same three descriptions, with the row counts of the tiny files as the published figures.
TINY = [
    replace(ARTICLES, published_rows=3),
    replace(CUSTOMERS, published_rows=20),
    replace(TRANSACTIONS, published_rows=20),
]


def test_all_three_files_are_loaded_counted_and_reported(folder, tmp_path, monkeypatch, capsys):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    fake = FakeBigQuery()

    assert load_raw.run(folder, TINY, client=fake) == 0

    rows = {table_id: len(rows) for table_id, rows in fake.tables.items()}
    assert rows == {
        "made-up-project.raw.articles": 3,
        "made-up-project.raw_sample.articles": 3,
        "made-up-project.raw.customers": 20,
        "made-up-project.raw_sample.customers": 2,
        "made-up-project.raw.transactions_train": 20,
        "made-up-project.raw_sample.transactions_train": 2,
    }
    # The sample holds the customers whose ids start with 00 and 19, with their purchases.
    sampled = {row[0] for row in fake.tables["made-up-project.raw_sample.customers"]}
    assert sampled == {IDS[0], IDS[1]}
    buyers = {row[1] for row in fake.tables["made-up-project.raw_sample.transactions_train"]}
    assert buyers == sampled

    printed = capsys.readouterr().out
    assert "Every count is equal." in printed
    assert "| `raw.transactions_train` | 20 | 20 | 20 | 20 | all equal | 0.0 MiB |" in printed
    assert "| `raw_sample.customers` | 2 | 2 | 2 |  | all equal | 0.0 MiB |" in summary.read_text()
    assert "- `raw_sample.customers` holds 10.00% of the rows of `raw.customers`." in printed
    assert "- `raw_sample.articles` holds 100.00% of the rows of `raw.articles`." in printed
    # Counts only: no customer id may appear in what the job prints.
    assert not any(customer_id in printed for customer_id in IDS)


def test_every_column_is_loaded_as_text_and_the_table_is_replaced(folder):
    fake = FakeBigQuery()
    load_raw.run(folder, TINY, client=fake)
    for table_id, config in fake.configs.items():
        assert {field.field_type for field in config.schema} == {"STRING"}, table_id
        assert config.source_format == bigquery.SourceFormat.CSV
        assert config.skip_leading_rows == 1
        assert config.max_bad_records == 0
        assert config.write_disposition == bigquery.WriteDisposition.WRITE_TRUNCATE
        assert config.allow_quoted_newlines is False
    names = [field.name for field in fake.configs["made-up-project.raw.customers"].schema]
    assert names == list(CUSTOMERS.columns)


def test_a_lost_row_fails_the_job(folder, capsys):
    assert load_raw.run(folder, TINY, client=FakeBigQuery(rows_lost=1)) == 1
    printed = capsys.readouterr().out
    assert "The counts are NOT equal:" in printed
    assert "raw.articles: the table has 2 rows, the file has 3." in printed


def test_a_file_with_another_row_count_than_published_fails_the_job(folder, capsys):
    # The real descriptions expect 105,542 products and so on. The tiny files have far fewer.
    assert load_raw.run(folder, [ARTICLES], client=FakeBigQuery()) == 1
    assert "the file has 3 rows, the published figure is 105,542" in capsys.readouterr().out


def test_one_table_can_be_loaded_alone(folder):
    fake = FakeBigQuery()
    assert load_raw.run(folder, [TINY[0]], client=fake) == 0
    assert set(fake.tables) == {
        "made-up-project.raw.articles",
        "made-up-project.raw_sample.articles",
    }


def test_a_missing_file_stops_the_job_before_anything_is_loaded(folder):
    (folder / "transactions_train.csv").unlink()
    fake = FakeBigQuery()
    with pytest.raises(RawFileError, match="transactions_train.csv is not in the folder"):
        load_raw.run(folder, TINY, client=fake)
    assert fake.tables == {}


def test_wrong_columns_stop_the_job_before_anything_is_loaded(folder):
    (folder / "customers.csv").write_text("customer_id,age\n", encoding="utf-8")
    fake = FakeBigQuery()
    with pytest.raises(RawFileError, match="does not have the columns"):
        load_raw.run(folder, TINY, client=fake)
    assert fake.tables == {}


def test_a_dataset_that_deletes_its_tables_stops_the_job(folder):
    fake = FakeBigQuery(table_expiry_days=60)
    with pytest.raises(load_raw.LoadError, match="deletes its tables after a set time"):
        load_raw.run(folder, TINY, client=fake)
    assert fake.tables == {}


def test_the_command_reports_a_stop_in_plain_words(tmp_path, capsys):
    assert load_raw.main(["--folder", str(tmp_path), "--only", "articles"]) == 1
    assert "Stopped: articles.csv is not in the folder" in capsys.readouterr().out


def test_quoted_text_is_hidden_in_messages_from_bigquery():
    message = 'Could not parse \'abc\' as INT64; column_name: "price" value: "0.05"'
    assert load_raw.without_quoted_text(message) == (
        'Could not parse "..." as INT64; column_name: "..." value: "..."'
    )
