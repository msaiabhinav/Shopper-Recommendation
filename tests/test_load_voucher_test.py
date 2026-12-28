"""The job that loads the voucher test, from start to finish, with two stand-ins.

One stand-in answers in place of the web, the other in place of BigQuery. So these tests
need no network and no key, and they cost nothing. The real run happens on GitHub. Every
row here is made up and feeds no result.
"""

from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import replace

import pytest
from google.cloud import bigquery
from test_load_raw import FakeBigQuery
from test_voucher_files import made_up_rows

from retail.discount import load_voucher_test, voucher_test
from retail.discount.voucher_test import (
    ARCHIVE,
    COLUMNS,
    FACTS,
    RANDOM_PART,
    TARGETED_PART,
    Published,
    VoucherTestError,
)
from retail.ingest.load_raw import LoadError

# A value that stands in every made-up row. Nothing the job prints may hold it.
A_VALUE_FROM_INSIDE = "0.987654321"
# The targeted file has its columns in another order than the authors list them.
TURNED = (*FACTS, "is_treat", "label", "data_id")
RANDOM_GROUPS = (30, 12, 20, 15)
TARGETED_GROUPS = (40, 22, 60, 11)


def file_bytes(groups: tuple[int, int, int, int], columns: tuple[str, ...]) -> bytes:
    rows = made_up_rows(*groups)
    for row in rows:
        row[3] = A_VALUE_FROM_INSIDE
    place = {name: COLUMNS.index(name) for name in COLUMNS}
    text = io.StringIO(newline="")
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows([[row[place[name]] for name in columns] for row in rows])
    return text.getvalue().encode("utf-8")


class MadeUpWorld:
    """A tiny archive with the form of the real one, and the settings that describe it."""

    def __init__(self, tmp_path, random_groups=RANDOM_GROUPS, targeted_groups=TARGETED_GROUPS):
        files = {
            "full_testset.csv": file_bytes(random_groups, COLUMNS),
            "full_trainset.csv": file_bytes(targeted_groups, TURNED),
        }
        content = io.BytesIO()
        with zipfile.ZipFile(content, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(f"lzd_data_public/{name}", data)
            archive.writestr("lzd_data_public/LICENSE", "a licence text")
        self.archive_bytes = content.getvalue()

        scratch = tmp_path / "scratch"
        scratch.mkdir()
        (scratch / "archive").write_bytes(self.archive_bytes)
        md5, sha256 = voucher_test.fingerprints(scratch / "archive")
        self.archive = replace(ARCHIVE, md5=md5, sha256=sha256)
        parts = []
        for part, groups in ((RANDOM_PART, RANDOM_GROUPS), (TARGETED_PART, TARGETED_GROUPS)):
            (scratch / part.file_name).write_bytes(files[part.file_name])
            file_md5, _ = voucher_test.fingerprints(scratch / part.file_name)
            parts.append(replace(part, md5=file_md5, published=Published(*groups)))
        self.parts = tuple(parts)
        self.folder = tmp_path / "files"
        self.status = 200
        self.asked = []

    def open_url(self, address):
        """The stand-in for the web: it answers every address with the tiny archive."""
        self.asked.append(address)
        came_from = "https://release-assets.example.com/a/long/path?code=one-time-secret"
        return self.status, came_from, io.BytesIO(self.archive_bytes)

    def run(self, client, **changed):
        settings = {"archive": self.archive, "parts": self.parts, **changed}
        return load_voucher_test.run(self.folder, client, self.open_url, **settings)


@pytest.fixture
def world(tmp_path):
    return MadeUpWorld(tmp_path)


def test_the_test_is_fetched_checked_loaded_and_reported(world, tmp_path, monkeypatch, capsys):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    fake = FakeBigQuery()

    assert world.run(fake) == 0

    # One request, to the address of the archive.
    assert world.asked == [ARCHIVE.address]
    random_table = fake.tables["made-up-project.raw_voucher_test.random_part"]
    targeted_table = fake.tables["made-up-project.raw_voucher_test.targeted_part"]
    assert set(fake.tables) == {
        "made-up-project.raw_voucher_test.random_part",
        "made-up-project.raw_voucher_test.targeted_part",
    }
    # The random part is loaded whole. Of the targeted part three columns are loaded.
    assert (len(random_table), {len(row) for row in random_table}) == (50, {86})
    assert (len(targeted_table), {len(row) for row in targeted_table}) == (100, {3})
    # The three columns hold what the file has: the row number, responded, got a voucher.
    assert [row[1:] for row in targeted_table] == (
        [["1", "1"]] * 22 + [["0", "1"]] * 18 + [["1", "0"]] * 11 + [["0", "0"]] * 49
    )
    assert [row[0] for row in targeted_table] == [str(number) for number in range(100)]

    printed = capsys.readouterr().out
    assert "Answer with status 200 from release-assets.example.com: " in printed
    assert "The archive has the two fingerprints that are published for it." in printed
    assert "The archive holds the two files. Other files in it, left alone: 1." in printed
    assert "Both files have exactly the counts that the authors publish." in printed
    assert "Every count is equal." in printed
    line = "| `full_testset.csv` | with a voucher | 30 | 12 | 30 and 12 | all equal |"
    assert line in printed and line in summary.read_text()
    line = "| `raw_voucher_test.targeted_part` | 100 | 100 | 100 | 100 | all equal | 0.1 MiB |"
    assert line in printed and line in summary.read_text()
    # Counts only: no value from inside a file, and nothing that follows the question mark
    # of an address, which can be a one-time code.
    assert A_VALUE_FROM_INSIDE not in printed + summary.read_text()
    assert "one-time-secret" not in printed and "long/path" not in printed


def test_every_column_is_loaded_as_text_under_the_name_the_file_gives_it(world):
    fake = FakeBigQuery()
    world.run(fake)
    for table_id, config in fake.configs.items():
        assert {field.field_type for field in config.schema} == {"STRING"}, table_id
        assert config.source_format == bigquery.SourceFormat.CSV
        assert config.skip_leading_rows == 1
        assert config.max_bad_records == 0
        assert config.write_disposition == bigquery.WriteDisposition.WRITE_TRUNCATE
    random_config = fake.configs["made-up-project.raw_voucher_test.random_part"]
    targeted_config = fake.configs["made-up-project.raw_voucher_test.targeted_part"]
    assert [field.name for field in random_config.schema] == list(COLUMNS)
    assert [field.name for field in targeted_config.schema] == ["data_id", "label", "is_treat"]
    assert "Chance decided who got a voucher" in random_config.destination_table_description
    assert "the shop chose who got a voucher" in targeted_config.destination_table_description
    assert "83 facts about a customer are not loaded" in (
        targeted_config.destination_table_description
    )


def test_a_file_whose_columns_stand_in_another_order_is_loaded_in_its_own_order(tmp_path):
    """The table gets the names in the order of the file, so no value changes its column."""
    world = MadeUpWorld(tmp_path)
    turned_random = file_bytes(RANDOM_GROUPS, TURNED)
    content = io.BytesIO()
    with zipfile.ZipFile(content, "w") as archive:
        archive.writestr("full_testset.csv", turned_random)
        archive.writestr("full_trainset.csv", file_bytes(TARGETED_GROUPS, TURNED))
    world.archive_bytes = content.getvalue()
    (tmp_path / "scratch" / "archive").write_bytes(world.archive_bytes)
    md5, sha256 = voucher_test.fingerprints(tmp_path / "scratch" / "archive")
    (tmp_path / "scratch" / "random").write_bytes(turned_random)
    random_md5, _ = voucher_test.fingerprints(tmp_path / "scratch" / "random")
    parts = (replace(world.parts[0], md5=random_md5), world.parts[1])
    fake = FakeBigQuery()

    assert world.run(fake, archive=replace(ARCHIVE, md5=md5, sha256=sha256), parts=parts) == 0

    config = fake.configs["made-up-project.raw_voucher_test.random_part"]
    assert [field.name for field in config.schema] == list(TURNED)
    rows = fake.tables["made-up-project.raw_voucher_test.random_part"]
    # is_treat is the 84th column of this file: 30 customers got a voucher.
    assert sum(row[83] == "1" for row in rows) == 30


def test_another_archive_than_the_published_one_is_refused(world):
    fake = FakeBigQuery()
    with pytest.raises(VoucherTestError, match="a fingerprint differs"):
        world.run(fake, archive=ARCHIVE)
    assert fake.tables == {}
    # Nothing was taken out of the archive.
    assert not (world.folder / "full_testset.csv").exists()


def test_a_file_with_another_fingerprint_is_refused(world):
    fake = FakeBigQuery()
    parts = (world.parts[0], replace(world.parts[1], md5=TARGETED_PART.md5))
    with pytest.raises(VoucherTestError, match="full_trainset.csv is not the file"):
        world.run(fake, parts=parts)
    assert fake.tables == {}


def test_counts_that_differ_from_the_published_figures_stop_the_job_before_loading(world, capsys):
    fake = FakeBigQuery()
    parts = (replace(world.parts[0], published=Published(30, 12, 20, 14)), world.parts[1])
    assert world.run(fake, parts=parts) == 1
    assert fake.tables == {}
    printed = capsys.readouterr().out
    assert "The files do NOT have the counts that the authors publish. Nothing was loaded:" in (
        printed
    )
    assert (
        "full_testset.csv: customers without a voucher who responded: the file has 15, "
        "the authors publish 14." in printed
    )
    assert "Google Cloud project" not in printed


def test_an_answer_that_is_not_the_file_stops_the_job(world):
    world.status = 404
    fake = FakeBigQuery()
    with pytest.raises(VoucherTestError, match="answered with status 404"):
        world.run(fake)
    assert fake.tables == {}


def test_a_download_that_is_too_large_is_stopped(world, monkeypatch):
    monkeypatch.setattr(load_voucher_test, "MOST_BYTES_OF_THE_ARCHIVE", 100)
    with pytest.raises(VoucherTestError, match="larger than 100 bytes"):
        world.run(FakeBigQuery())


def test_a_lost_row_fails_the_job(world, capsys):
    assert world.run(FakeBigQuery(rows_lost=1)) == 1
    printed = capsys.readouterr().out
    assert "The counts are NOT equal:" in printed
    assert "raw_voucher_test.random_part: the table has 49 rows, the file has 50." in printed


def test_a_dataset_that_deletes_its_tables_stops_the_job(world):
    fake = FakeBigQuery(table_expiry_days=60)
    with pytest.raises(LoadError, match="deletes its tables after a set time"):
        world.run(fake)
    assert fake.tables == {}


def test_the_command_leaves_no_file_behind_and_reports_a_stop_in_plain_words(
    world, monkeypatch, capsys
):
    """The command expects the real archive. The tiny one is refused, and the disk is cleaned."""
    monkeypatch.setattr(load_voucher_test, "open_plainly", lambda: world.open_url)
    assert load_voucher_test.main(["--folder", str(world.folder)]) == 1
    printed = capsys.readouterr().out
    assert "Stopped: The download is not the archive that the authors published" in printed
    assert list(world.folder.iterdir()) == []


def test_every_file_the_job_writes_is_removed_at_the_end(world):
    world.run(FakeBigQuery())
    assert sorted(path.name for path in world.folder.iterdir()) == [
        "full_testset.csv",
        "full_trainset.csv",
        "lzd_data_public.zip",
        "targeted_part_three_columns.csv",
    ]
    load_voucher_test.remove_the_files(world.folder)
    assert list(world.folder.iterdir()) == []


def test_only_the_name_of_the_machine_is_taken_from_an_address():
    address = "https://release-assets.example.com/a/long/path?code=one-time-secret#part"
    assert load_voucher_test.host_of(address) == "release-assets.example.com"
    assert load_voucher_test.host_of("not an address") == "an unknown place"


def test_the_voucher_test_has_a_dataset_of_its_own():
    """Another company's data never shares a dataset with the H&M tables."""
    from retail.ingest import load_raw

    assert load_voucher_test.DATASET == "raw_voucher_test"
    assert load_voucher_test.DATASET not in load_raw.DATASETS
    assert set(load_voucher_test.TABLE_DESCRIPTIONS) == {"random_part", "targeted_part"}
