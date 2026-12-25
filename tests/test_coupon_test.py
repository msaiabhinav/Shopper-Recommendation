"""The check of the coupon test files, on small made-up files.

The real files are another company's data and are read only on GitHub. The rows here are made
up and feed no result.
"""

import csv

import pytest

from retail.discount import coupon_test
from retail.discount.coupon_test import FEATURES, LABELS, CouponTestError, Published

COLUMNS = (*LABELS, *FEATURES)


def write(path, rows, columns=COLUMNS):
    """Write a file with the given (click, conversion, treatment) rows and empty features."""
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.writer(target)
        writer.writerow(columns)
        for click, order, group in rows:
            values = dict.fromkeys(columns, "0.5")
            values.update(click=click, conversion=order, treatment=group)
            writer.writerow(values[name] for name in columns)


def rows_for(group, rows, clicks, orders):
    """Rows of one group: `orders` rows with click and order, the rest of `clicks` with a click."""
    return (
        [("1", "1", group)] * orders
        + [("1", "0", group)] * (clicks - orders)
        + [("0", "0", group)] * (rows - clicks)
    )


@pytest.fixture
def folder(tmp_path):
    # Group 0: 100 rows, 20 clicks, 5 orders. Groups 1 and 2 together: 200 rows, 80 clicks,
    # 30 orders. So with group 0 as "no coupon": clicks 40% against 20%, orders 15% against 5%.
    inside = tmp_path / "MT-LIFT"
    inside.mkdir()
    write(inside / "train.csv", rows_for("0", 60, 12, 3) + rows_for("1", 100, 40, 15))
    write(inside / "test.csv", rows_for("0", 40, 8, 2) + rows_for("2", 100, 40, 15))
    return tmp_path


MADE_UP = Published(
    rows=300,
    click_share=33.33,
    order_share=11.67,
    click_uplift=20.0,
    click_uplift_relative=100.0,
    order_uplift=10.0,
    order_uplift_relative=200.0,
)


def test_groups_are_counted_over_both_files(folder):
    train = coupon_test.read_file(folder / "MT-LIFT" / "train.csv")
    test = coupon_test.read_file(folder / "MT-LIFT" / "test.csv")

    groups = coupon_test.together([train, test])

    assert train.rows == 160
    assert test.rows == 140
    assert list(groups) == ["0", "1", "2"]
    assert (groups["0"].rows, groups["0"].clicks, groups["0"].orders) == (100, 20, 5)
    assert (groups["1"].rows, groups["1"].clicks, groups["1"].orders) == (100, 40, 15)


def test_only_the_group_without_a_coupon_fits_the_published_figures(folder, capsys):
    assert coupon_test.run(folder, MADE_UP) == 0

    printed = capsys.readouterr().out
    assert "| Rows | 300 | 300 | equal |" in printed
    assert "| 0 | 100 | 33.33% | 20.00% | 5.00% |" in printed
    assert "| 0 | 20.00 | 100.00% | 10.00 | 200.00% | yes |" in printed
    # Group 1 as "no coupon": the others have 60 clicks and 20 orders in 200 rows, 30% and 10%,
    # against 40% and 15% in group 1. Both shares would be lower with a coupon.
    assert "| 1 | -10.00 | -25.00% | -5.00 | -33.33% | no |" in printed
    assert "Result: group 0 is the group without a coupon." in printed
    assert "The files agree with the published figures." in printed


def test_the_job_fails_when_no_group_fits(folder, capsys):
    other = Published(
        rows=300,
        click_share=33.33,
        order_share=11.67,
        click_uplift=1.0,
        click_uplift_relative=2.0,
        order_uplift=3.0,
        order_uplift_relative=4.0,
    )

    assert coupon_test.run(folder, other) == 1

    printed = capsys.readouterr().out
    assert "Result: NOT clear. No group gives the authors' published figures." in printed
    assert "do NOT agree" in printed


def test_the_job_fails_when_the_size_differs(folder, capsys):
    more_rows = Published(**{**MADE_UP.__dict__, "rows": 301})

    assert coupon_test.run(folder, more_rows) == 1
    assert "| Rows | 300 | 301 | NOT equal |" in capsys.readouterr().out


def test_the_report_is_also_written_to_the_page_of_the_run(folder, tmp_path, monkeypatch):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    coupon_test.run(folder, MADE_UP)

    assert summary.read_text(encoding="utf-8").startswith("## The coupon test (MT-LIFT)\n\n")


def test_an_order_without_a_click_is_counted(tmp_path):
    write(tmp_path / "train.csv", [("0", "1", "0"), ("1", "1", "0"), ("0", "0", "1")])

    assert coupon_test.read_file(tmp_path / "train.csv").orders_without_click == 1


def test_whole_numbers_written_with_a_point_are_read(tmp_path):
    write(tmp_path / "train.csv", [("1.0", "0.0", "3")])

    totals = coupon_test.read_file(tmp_path / "train.csv")

    assert (totals.groups["3"].clicks, totals.groups["3"].orders) == (1, 0)


def test_a_file_with_other_columns_is_refused_without_showing_its_content(tmp_path):
    path = tmp_path / "train.csv"
    path.write_text("0.25,made-up value,1\n0.5,another value,0\n", encoding="utf-8")

    with pytest.raises(CouponTestError) as stopped:
        coupon_test.read_file(path)

    assert "made-up value" not in str(stopped.value)
    assert "missing: click, conversion, treatment, f0" in str(stopped.value)


def test_a_label_that_is_not_0_or_1_stops_the_job(tmp_path):
    write(tmp_path / "train.csv", [("1", "0", "0"), ("2", "0", "0")])

    with pytest.raises(CouponTestError, match="row 2 has a click or an order that is not 0 or 1"):
        coupon_test.read_file(tmp_path / "train.csv")


def test_a_row_with_too_few_values_stops_the_job(tmp_path):
    write(tmp_path / "train.csv", [("1", "0", "0")])
    with (tmp_path / "train.csv").open("a", encoding="utf-8") as target:
        target.write("1,0\n")

    with pytest.raises(CouponTestError, match="row 2 has 2 values, expected 102"):
        coupon_test.read_file(tmp_path / "train.csv")


def test_too_many_groups_stop_the_job(tmp_path):
    write(tmp_path / "train.csv", [("0", "0", str(number)) for number in range(21)])

    with pytest.raises(CouponTestError, match="more than 20 different values"):
        coupon_test.read_file(tmp_path / "train.csv")


def test_a_group_name_that_is_not_a_short_code_stops_the_job(tmp_path):
    write(tmp_path / "train.csv", [("1", "0", "a made-up long value, not a group")])

    with pytest.raises(CouponTestError) as stopped:
        coupon_test.read_file(tmp_path / "train.csv")

    assert "is not a short code for a group" in str(stopped.value)
    assert "made-up" not in str(stopped.value)


def test_files_without_rows_stop_the_job(tmp_path, capsys):
    write(tmp_path / "train.csv", [])
    write(tmp_path / "test.csv", [])

    assert coupon_test.main(["--folder", str(tmp_path)]) == 1
    assert "The files hold column names and no rows." in capsys.readouterr().out


def test_a_file_that_is_not_text_is_refused_without_showing_its_content(tmp_path):
    (tmp_path / "train.csv").write_bytes(b"click,conversion\n\xff\xfe made-up bytes\n")

    with pytest.raises(CouponTestError) as stopped:
        coupon_test.read_file(tmp_path / "train.csv")

    assert "cannot be read as a table of text" in str(stopped.value)
    assert "made-up" not in str(stopped.value)


def test_a_missing_file_is_reported(tmp_path, capsys):
    assert coupon_test.main(["--folder", str(tmp_path)]) == 1
    assert "Expected one file named train.csv" in capsys.readouterr().out
