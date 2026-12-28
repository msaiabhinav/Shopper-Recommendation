"""The checks on the two files of the voucher test, on made-up rows.

Every row in this file is made up. The rows only have the form of the real files: the same
86 columns, and 0 or 1 in the two columns of the groups. They feed no result, no chart and
no example of the project. The real files are fetched and counted by a job on GitHub.
"""

from __future__ import annotations

import csv
import hashlib
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from retail.discount import voucher_test
from retail.discount.voucher_test import (
    ARCHIVE,
    COLUMNS,
    FACTS,
    PARTS,
    RANDOM_PART,
    TARGETED_PART,
    Published,
    VoucherTestError,
)


def made_up_row(number: int, got_voucher: int, responded: int, facts: list[str] | None = None):
    """One row in the order of the authors' list of columns. Every fact is a made-up number."""
    facts = facts or [f"{(number * 7 + place) % 13 / 10}" for place in range(len(FACTS))]
    return [str(number), str(responded), str(got_voucher), *facts]


def made_up_rows(
    with_voucher: int, with_voucher_responded: int, without: int, without_responded: int
) -> list[list[str]]:
    """Rows with the given numbers of customers in the four groups."""
    groups = [(1, 1)] * with_voucher_responded + [(1, 0)] * (with_voucher - with_voucher_responded)
    groups += [(0, 1)] * without_responded + [(0, 0)] * (without - without_responded)
    return [
        made_up_row(number, voucher, responded)
        for number, (voucher, responded) in enumerate(groups)
    ]


def write_file(path: Path, rows: list[list[str]], columns: tuple[str, ...] = COLUMNS) -> Path:
    """A file with the given header. The rows are written in the order of that header."""
    place = {name: COLUMNS.index(name) for name in COLUMNS}
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target, lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            writer.writerow([row[place[name]] for name in columns if name in place])
    return path


def test_the_columns_are_the_86_that_the_authors_list():
    assert len(COLUMNS) == 86
    assert COLUMNS[:3] == ("data_id", "label", "is_treat")
    assert FACTS[0] == "f0" and FACTS[-1] == "f82" and len(set(FACTS)) == 83
    # The random part is loaded whole, the targeted part with three columns only.
    assert RANDOM_PART.loaded_whole and RANDOM_PART.loaded == COLUMNS
    assert not TARGETED_PART.loaded_whole
    assert TARGETED_PART.loaded == ("data_id", "label", "is_treat")


def test_the_published_figures_are_those_of_the_authors_page():
    """The authors publish four counts for each file, and each share rounded to two places."""
    random, targeted = RANDOM_PART.published, TARGETED_PART.published
    assert (random.rows, targeted.rows) == (181_669, 926_669)
    shares = [
        round(100 * responded / customers, 2)
        for responded, customers in (
            (random.with_voucher_responded, random.with_voucher),
            (random.without_voucher_responded, random.without_voucher),
            (targeted.with_voucher_responded, targeted.with_voucher),
            (targeted.without_voucher_responded, targeted.without_voucher),
        )
    ]
    assert shares == [3.70, 3.33, 5.66, 0.94]
    # The names of the files as the authors' archive has them.
    assert [part.file_name for part in PARTS] == ["full_testset.csv", "full_trainset.csv"]
    assert ARCHIVE.name == "lzd_data_public.zip"
    assert ARCHIVE.address.startswith("https://github.com/") and ARCHIVE.address.endswith(".zip")
    for fingerprint in (ARCHIVE.md5, *(part.md5 for part in PARTS)):
        assert len(fingerprint) == 32 and set(fingerprint) <= set("0123456789abcdef")
    assert len(ARCHIVE.sha256) == 64


def test_a_file_is_counted_by_its_four_groups(tmp_path):
    path = write_file(tmp_path / "full_testset.csv", made_up_rows(30, 12, 20, 5))
    count = voucher_test.count_part(RANDOM_PART, path)
    assert count.columns == COLUMNS
    assert count.rows == 50
    assert (count.with_voucher, count.with_voucher_responded) == (30, 12)
    assert (count.without_voucher, count.without_voucher_responded) == (20, 5)
    assert count.row_numbers_seen_before == 0
    assert count.not_plain_numbers == {} and count.empty_values == {}


def test_the_columns_may_stand_in_another_order(tmp_path):
    """The authors list the columns but do not promise their order in the file."""
    turned = (*FACTS[::-1], "is_treat", "data_id", "label")
    path = write_file(tmp_path / "full_testset.csv", made_up_rows(30, 12, 20, 5), turned)
    count = voucher_test.count_part(RANDOM_PART, path)
    assert count.columns == turned
    assert (count.with_voucher, count.with_voucher_responded) == (30, 12)
    assert (count.without_voucher, count.without_voucher_responded) == (20, 5)


def test_no_and_yes_may_be_written_with_a_decimal_point(tmp_path):
    rows = made_up_rows(30, 12, 20, 5)
    for row in rows:
        row[1], row[2] = f"{row[1]}.0", f"{row[2]}.0"
    count = voucher_test.count_part(RANDOM_PART, write_file(tmp_path / "file.csv", rows))
    assert (count.with_voucher, count.with_voucher_responded) == (30, 12)
    assert (count.without_voucher, count.without_voucher_responded) == (20, 5)


def test_the_three_columns_of_the_targeted_part_are_written_as_the_file_has_them(tmp_path):
    rows = made_up_rows(30, 12, 20, 5)
    turned = (*FACTS, "is_treat", "label", "data_id")
    path = write_file(tmp_path / "full_trainset.csv", rows, turned)
    kept_path = tmp_path / "kept.csv"
    count = voucher_test.count_part(TARGETED_PART, path, kept_path)
    assert count.rows == 50
    with kept_path.open(encoding="utf-8", newline="") as source:
        kept = list(csv.reader(source))
    assert kept[0] == ["data_id", "label", "is_treat"]
    assert kept[1:] == [row[:3] for row in rows]


def test_values_that_are_no_plain_numbers_are_counted_by_fact(tmp_path):
    rows = made_up_rows(30, 12, 20, 5)
    # Plain numbers in every form a file may use.
    rows[0][3:6] = ["-0.5", "12", "1.5e-05"]
    rows[1][3:6] = ["3E+2", "0", "-7"]
    # And values that are none: empty, a word, a number with a space, a second point.
    rows[2][3] = ""
    rows[3][3] = ""
    rows[4][3] = "nan"
    rows[5][4] = " 1.0"
    rows[6][85] = "1.2.3"
    count = voucher_test.count_part(RANDOM_PART, write_file(tmp_path / "file.csv", rows))
    assert count.not_plain_numbers == {"f0": 3, "f1": 1, "f82": 1}
    assert count.empty_values == {"f0": 2}
    assert count.rows == 50


def test_a_row_number_that_stands_twice_is_counted(tmp_path):
    rows = made_up_rows(30, 12, 20, 5)
    rows[7][0] = rows[3][0]
    rows[8][0] = rows[3][0]
    count = voucher_test.count_part(RANDOM_PART, write_file(tmp_path / "file.csv", rows))
    assert count.row_numbers_seen_before == 2


def test_a_row_with_a_value_too_few_stops_the_count_without_showing_the_row(tmp_path):
    rows = made_up_rows(30, 12, 20, 5)
    rows[4] = rows[4][:-1]
    path = tmp_path / "file.csv"
    with path.open("w", encoding="utf-8", newline="") as target:
        csv.writer(target, lineterminator="\n").writerows([COLUMNS, *rows])
    with pytest.raises(VoucherTestError) as stopped:
        voucher_test.count_part(RANDOM_PART, path)
    assert str(stopped.value) == "file.csv: row 5 has 85 values, expected 86."


@pytest.mark.parametrize("column", [1, 2])
@pytest.mark.parametrize("value", ["2", "", "yes", "-1", "0.5"])
def test_a_group_that_is_neither_0_nor_1_stops_the_count(tmp_path, column, value):
    rows = made_up_rows(30, 12, 20, 5)
    rows[9][column] = value
    with pytest.raises(VoucherTestError) as stopped:
        voucher_test.count_part(RANDOM_PART, write_file(tmp_path / "file.csv", rows))
    assert str(stopped.value) == (
        "file.csv: row 10 holds something other than 0 or 1 in is_treat or label."
    )


def test_an_empty_file_stops_the_count(tmp_path):
    (tmp_path / "file.csv").write_text("", encoding="utf-8")
    with pytest.raises(VoucherTestError, match="file.csv is empty"):
        voucher_test.count_part(RANDOM_PART, tmp_path / "file.csv")


def test_other_columns_stop_the_count_and_a_row_of_data_is_not_printed(tmp_path):
    # A file without a header: its first line is a row of data.
    path = tmp_path / "file.csv"
    with path.open("w", encoding="utf-8", newline="") as target:
        csv.writer(target, lineterminator="\n").writerows(made_up_rows(3, 1, 2, 1))
    with pytest.raises(VoucherTestError) as stopped:
        voucher_test.count_part(RANDOM_PART, path)
    message = str(stopped.value)
    assert "does not have the columns this job expects" in message
    assert "expected 86 columns, found 86" in message
    assert "missing: data_id, label, is_treat, f0, f1, f2, f3, f4, f5, f6 and more" in message
    # Nothing of the row itself: its values do not look like the names of columns.
    assert "not expected: 86, of them with a name that can be printed: none" in message
    assert "0.7" not in message

    # A file with one column too many, which has a proper name.
    columns = (*COLUMNS, "extra_column")
    rows = [[*row, "x"] for row in made_up_rows(3, 1, 2, 1)]
    with path.open("w", encoding="utf-8", newline="") as target:
        csv.writer(target, lineterminator="\n").writerows([columns, *rows])
    with pytest.raises(VoucherTestError) as stopped:
        voucher_test.count_part(RANDOM_PART, path)
    message = str(stopped.value)
    assert "expected 86 columns, found 87" in message
    assert "missing: none" in message
    assert "not expected: 1, of them with a name that can be printed: extra_column" in message


def test_counts_that_differ_from_the_published_figures_are_named(tmp_path):
    path = write_file(tmp_path / "full_testset.csv", made_up_rows(30, 12, 20, 5))
    count = voucher_test.count_part(RANDOM_PART, path)
    as_published = replace(RANDOM_PART, published=Published(30, 12, 20, 5))
    assert voucher_test.problems(as_published, count) == []

    other = replace(RANDOM_PART, published=Published(31, 12, 20, 15))
    assert voucher_test.problems(other, count) == [
        "full_testset.csv: rows: the file has 50, the authors publish 51.",
        "full_testset.csv: customers with a voucher: the file has 30, the authors publish 31.",
        "full_testset.csv: customers without a voucher who responded: the file has fewer "
        "than 10, the authors publish 15.",
    ]


def test_a_count_of_one_to_nine_is_never_printed():
    assert voucher_test.shown(0) == "0"
    assert voucher_test.shown(1) == "fewer than 10"
    assert voucher_test.shown(9) == "fewer than 10"
    assert voucher_test.shown(10) == "10"
    assert voucher_test.shown(94_682) == "94,682"


def test_the_report_shows_counts_and_hides_small_ones(tmp_path):
    rows = made_up_rows(30, 12, 20, 5)
    rows[2][3] = ""
    rows[7][0] = rows[3][0]
    path = write_file(tmp_path / "full_testset.csv", rows)
    part = replace(RANDOM_PART, published=Published(30, 12, 20, 15))
    counts = {part: voucher_test.count_part(part, path)}

    table = voucher_test.format_counts(counts)
    assert "| `full_testset.csv` | with a voucher | 30 | 12 | 30 and 12 | all equal |" in table
    assert (
        "| `full_testset.csv` | without a voucher | 20 | fewer than 10 | 20 and 15 | not equal |"
        in table
    )

    lines = voucher_test.format_values(counts)
    assert "- `full_testset.csv`: 50 rows and 86 columns." in lines
    assert "stood in an earlier row as well: fewer than 10." in lines
    assert "not written as a plain number: fewer than 10, of them empty: fewer than 10." in lines
    assert "    - `f0`: fewer than 10, of them empty: fewer than 10" in lines

    clean = {part: voucher_test.count_part(part, write_file(path, made_up_rows(30, 12, 20, 15)))}
    lines = voucher_test.format_values(clean)
    assert "  - Every row has a number in `data_id` of its own." in lines
    assert "  - Every value of the 83 facts is written as a plain number." in lines


# Fingerprints


def test_the_fingerprints_are_those_of_pythons_own_library(tmp_path):
    content = b"made-up content " * 200_000  # more than one piece of 1 MiB
    path = tmp_path / "file"
    path.write_bytes(content)
    assert voucher_test.fingerprints(path) == (
        hashlib.md5(content, usedforsecurity=False).hexdigest(),
        hashlib.sha256(content).hexdigest(),
    )


def test_an_archive_with_another_fingerprint_is_refused(tmp_path):
    path = tmp_path / "archive.zip"
    path.write_bytes(b"made-up content")
    md5, sha256 = voucher_test.fingerprints(path)
    voucher_test.check_archive(path, replace(ARCHIVE, md5=md5, sha256=sha256))
    for wrong in (replace(ARCHIVE, md5=md5), replace(ARCHIVE, sha256=sha256), ARCHIVE):
        with pytest.raises(VoucherTestError, match="a fingerprint differs"):
            voucher_test.check_archive(path, wrong)


def test_a_file_with_another_fingerprint_is_refused(tmp_path):
    path = tmp_path / "full_testset.csv"
    path.write_bytes(b"made-up content")
    md5, _ = voucher_test.fingerprints(path)
    voucher_test.check_file(replace(RANDOM_PART, md5=md5), path)
    with pytest.raises(VoucherTestError, match="full_testset.csv is not the file"):
        voucher_test.check_file(RANDOM_PART, path)


# Taking the two files out of the archive


def make_archive(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return path


def test_only_the_two_files_are_taken_out_of_the_archive(tmp_path, capsys):
    archive = make_archive(
        tmp_path / "archive.zip",
        {
            "lzd_data_public/": b"",
            "lzd_data_public/full_trainset.csv": b"targeted",
            "lzd_data_public/full_testset.csv": b"random part",
            "lzd_data_public/LICENSE": b"a licence text",
            "__MACOSX/lzd_data_public/._full_testset.csv": b"not the file",
        },
    )
    folder = tmp_path / "out"
    folder.mkdir()
    assert voucher_test.unpack(archive, folder) == {
        "full_trainset.csv": 8,
        "full_testset.csv": 11,
    }
    assert sorted(path.name for path in folder.iterdir()) == [
        "full_testset.csv",
        "full_trainset.csv",
    ]
    assert (folder / "full_testset.csv").read_bytes() == b"random part"
    printed = capsys.readouterr().out
    assert "Other files in it, left alone: 2." in printed
    assert "  full_testset.csv: 11 bytes" in printed
    assert "random part" not in printed


def test_an_entry_cannot_place_its_file_outside_the_folder(tmp_path):
    archive = make_archive(
        tmp_path / "archive.zip",
        {"../../outside/full_testset.csv": b"a", "C:\\somewhere\\full_trainset.csv": b"b"},
    )
    folder = tmp_path / "deep" / "out"
    folder.mkdir(parents=True)
    voucher_test.unpack(archive, folder)
    assert sorted(path.name for path in folder.iterdir()) == [
        "full_testset.csv",
        "full_trainset.csv",
    ]
    assert not (tmp_path / "outside").exists()


def test_an_archive_with_a_file_twice_or_without_a_file_is_refused(tmp_path):
    twice = make_archive(
        tmp_path / "twice.zip",
        {"a/full_testset.csv": b"1", "b/full_testset.csv": b"2", "full_trainset.csv": b"3"},
    )
    with pytest.raises(VoucherTestError, match="more than one file named full_testset.csv"):
        voucher_test.unpack(twice, tmp_path)
    without = make_archive(tmp_path / "without.zip", {"full_testset.csv": b"1"})
    with pytest.raises(VoucherTestError, match="does not hold: full_trainset.csv"):
        voucher_test.unpack(without, tmp_path)


def test_something_that_is_no_archive_is_refused(tmp_path):
    path = tmp_path / "page.html"
    path.write_text("<html>Sign in</html>", encoding="utf-8")
    with pytest.raises(VoucherTestError, match="not a zip archive"):
        voucher_test.unpack(path, tmp_path)


def test_files_that_are_too_large_are_refused(tmp_path, monkeypatch):
    archive = make_archive(
        tmp_path / "archive.zip",
        {"full_testset.csv": b"1" * 600, "full_trainset.csv": b"2" * 600},
    )
    monkeypatch.setattr(voucher_test, "MOST_BYTES_UNPACKED", 1_000)
    with pytest.raises(VoucherTestError, match="larger than 1,000 bytes"):
        voucher_test.unpack(archive, tmp_path)
