"""The checks on the raw files, before anything is sent to BigQuery.

The rows in these tests are made up. They only exercise the code and feed no result.
"""

from dataclasses import replace

import pytest

from retail.ingest.raw_files import (
    ARTICLES,
    CUSTOMERS,
    RAW_FILES,
    SAMPLE_SHARE_EXPECTED,
    TRANSACTIONS,
    FileCount,
    LoadResult,
    RawFile,
    RawFileError,
    check_columns,
    count_rows,
    format_report,
    in_sample,
    readable_size,
    sample_share_problem,
)

# A small stand-in for a file about customers.
NOTES = RawFile(
    table="notes",
    holds="notes",
    columns=("customer_id", "note"),
    published_rows=4,
    customer_column="customer_id",
)


def write(path, text):
    # newline="" writes the text exactly as given, on every operating system.
    path.write_text(text, encoding="utf-8", newline="")
    return path


def test_the_three_files_are_described_consistently():
    assert [raw_file.file_name for raw_file in RAW_FILES] == [
        "articles.csv",
        "customers.csv",
        "transactions_train.csv",
    ]
    assert [len(raw_file.columns) for raw_file in RAW_FILES] == [25, 7, 5]
    for raw_file in RAW_FILES:
        assert len(set(raw_file.columns)) == len(raw_file.columns)
        assert raw_file.customer_column in (None, *raw_file.columns)
    # Products are not about customers, so the sample keeps all of them.
    assert ARTICLES.customer_column is None
    assert CUSTOMERS.customer_column == TRANSACTIONS.customer_column == "customer_id"


@pytest.mark.parametrize(
    ("customer_id", "expected"),
    [
        ("00" + "f" * 62, True),
        ("0f" + "0" * 62, True),
        ("19" + "f" * 62, True),
        ("1a" + "0" * 62, False),
        ("20" + "0" * 62, False),
        ("ff" + "0" * 62, False),
        ("", False),
    ],
)
def test_the_sample_keeps_ids_that_start_with_00_to_19(customer_id, expected):
    assert in_sample(customer_id) is expected


def test_the_sample_rule_picks_about_a_tenth_of_all_possible_beginnings():
    beginnings = [f"{number:02x}" for number in range(256)]
    picked = [beginning for beginning in beginnings if in_sample(beginning + "0" * 62)]
    assert len(picked) == 26
    assert len(picked) / len(beginnings) == SAMPLE_SHARE_EXPECTED


def test_expected_columns_pass(tmp_path):
    check_columns(NOTES, write(tmp_path / "notes.csv", "customer_id,note\n00aa,x\n"))


def test_a_mark_at_the_start_of_the_file_is_ignored(tmp_path):
    check_columns(NOTES, write(tmp_path / "notes.csv", "\ufeffcustomer_id,note\n00aa,x\n"))


def test_an_empty_file_is_refused(tmp_path):
    with pytest.raises(RawFileError, match="is empty"):
        check_columns(NOTES, write(tmp_path / "notes.csv", ""))


def test_other_columns_are_refused_and_named(tmp_path):
    path = write(tmp_path / "notes.csv", "customer_id,remark\n00aa,x\n")
    with pytest.raises(RawFileError) as refused:
        check_columns(NOTES, path)
    assert "expected 2: customer_id, note" in str(refused.value)
    assert "found 2: customer_id, remark" in str(refused.value)


def test_a_first_line_of_data_is_not_repeated_in_the_message(tmp_path):
    # No header at all: the first line is a row. Its values must stay out of the public log.
    path = write(tmp_path / "notes.csv", f"{'ab' * 32},49.0\n")
    with pytest.raises(RawFileError) as refused:
        check_columns(NOTES, path)
    assert "abab" not in str(refused.value)
    assert "49.0" not in str(refused.value)
    assert "found 2: (not a column name), (not a column name)" in str(refused.value)


def test_rows_are_counted_and_the_sample_is_copied_exactly(tmp_path):
    text = (
        "customer_id,note\r\n"
        "00aa,plain\r\n"
        '19ff,"a comma, a ""quote"" and\na line break"\r\n'
        "1a00,not in the sample\r\n"
        "ff00,\r\n"
    )
    path = write(tmp_path / "notes.csv", text)
    sample_path = tmp_path / "sample" / "notes.csv"

    count = count_rows(NOTES, path, sample_path)

    assert count == FileCount(rows=4, sample_rows=2, has_line_breaks_in_values=True)
    # Read as bytes, so that no line ending is changed on the way in.
    assert sample_path.read_bytes().decode("utf-8") == (
        'customer_id,note\r\n00aa,plain\r\n19ff,"a comma, a ""quote"" and\na line break"\r\n'
    )


def test_a_file_without_line_breaks_in_values_says_so(tmp_path):
    path = write(tmp_path / "notes.csv", "customer_id,note\n00aa,x\nff00,y")
    assert count_rows(NOTES, path) == FileCount(
        rows=2, sample_rows=1, has_line_breaks_in_values=False
    )


def test_a_table_that_is_not_about_customers_goes_into_the_sample_whole(tmp_path):
    things = replace(NOTES, customer_column=None)
    path = write(tmp_path / "notes.csv", "customer_id,note\nff00,x\nee00,y\n")
    assert count_rows(things, path).sample_rows == 2


def test_a_row_with_too_few_values_stops_the_count_without_showing_the_row(tmp_path):
    path = write(tmp_path / "notes.csv", "customer_id,note\n00aa,x\nsecretvalue\n")
    with pytest.raises(RawFileError) as refused:
        count_rows(NOTES, path)
    assert "row 2 has 1 values, expected 2" in str(refused.value)
    assert "secretvalue" not in str(refused.value)


def test_an_empty_line_stops_the_count(tmp_path):
    path = write(tmp_path / "notes.csv", "customer_id,note\n00aa,x\n\nff00,y\n")
    with pytest.raises(RawFileError, match="row 2 has 0 values"):
        count_rows(NOTES, path)


def test_equal_counts_are_no_problem():
    result = LoadResult("raw.notes", 4, 4, 4, published_rows=4)
    assert result.problems() == []


def test_each_unequal_count_is_reported():
    result = LoadResult("raw.notes", 4, 3, 2, published_rows=5)
    assert result.problems() == [
        "raw.notes: BigQuery loaded 3 rows, the file has 4.",
        "raw.notes: the table has 2 rows, the file has 4.",
        "raw.notes: the file has 4 rows, the published figure is 5.",
    ]


def test_a_sample_table_has_no_published_figure():
    assert LoadResult("raw_sample.notes", 2, 2, 2).problems() == []


def test_the_report_is_a_table_with_one_line_per_table_and_two_notes():
    report = format_report(
        [
            LoadResult(
                "raw.notes", 1234, 1234, 1234, published_rows=1234, stored_bytes=3 * 1024**3
            ),
            LoadResult("raw_sample.notes", 120, 120, 119, stored_bytes=512 * 1024**2),
        ]
    )
    assert report.splitlines()[2:] == [
        "| `raw.notes` | 1,234 | 1,234 | 1,234 | 1,234 | all equal | 3.00 GiB |",
        "| `raw_sample.notes` | 120 | 120 | 119 |  | not equal | 512.0 MiB |",
        "",
        "- `raw_sample.notes` holds 9.64% of the rows of `raw.notes`.",
        "- Together these tables take 3.50 GiB. "
        "BigQuery stores the first 10 GiB of a month for free.",
    ]


@pytest.mark.parametrize(
    ("size_in_bytes", "expected"),
    [(0, "0.0 MiB"), (36_127_865, "34.5 MiB"), (1024**3, "1.00 GiB"), (3_700_000_000, "3.45 GiB")],
)
def test_sizes_are_shown_in_the_units_of_the_price_list(size_in_bytes, expected):
    assert readable_size(size_in_bytes) == expected


@pytest.mark.parametrize(("sample_rows", "is_a_problem"), [(100, False), (125, True), (62, True)])
def test_a_sample_far_from_a_tenth_is_a_problem(sample_rows, is_a_problem):
    count = FileCount(rows=1000, sample_rows=sample_rows, has_line_breaks_in_values=False)
    assert (sample_share_problem(NOTES, count) is not None) is is_a_problem


def test_a_table_that_is_not_sampled_by_customer_has_no_share_to_check():
    count = FileCount(rows=1000, sample_rows=1000, has_line_breaks_in_values=False)
    assert sample_share_problem(replace(NOTES, customer_column=None), count) is None
