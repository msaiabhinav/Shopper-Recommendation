"""Look at the files of the coupon test and compare them with what its authors published.

The coupon test is MT-LIFT, from the food delivery app Meituan. Customers were put into five
groups at random. The file says who clicked and who ordered ("conversion"), and a number from
0 to 4 for the group. It does not say in words which group got no coupon.

The authors published a few figures about the file: its size, the share of rows with a click
and with an order, and how much higher those shares are with a coupon than without. Only one
choice of "the group without a coupon" can give exactly their figures. So this job counts every
group, tries each one as the group without a coupon, and says which one fits.

The "Check the coupon test" job on GitHub runs this after it has downloaded the files:

    uv run python -m retail.discount.coupon_test --folder <folder that holds the .csv files>

It prints totals only, never rows. The files are another company's data.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

FILE_NAMES = ("train.csv", "test.csv")
LABELS = ("click", "conversion", "treatment")
FEATURES = tuple(f"f{number}" for number in range(99))
# A click or an order is written as 0 or 1. Some programs write whole numbers as 0.0 and 1.0.
YES_OR_NO = {"0": 0, "1": 1, "0.0": 0, "1.0": 1}
# The authors describe five groups. Many more would mean this is not the column of the groups.
MOST_GROUPS = 20
_LOOKS_LIKE_A_COLUMN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,39}")
# The name of a group is printed in the report, so it has to be a short code like 0 or 4.
_LOOKS_LIKE_A_GROUP = re.compile(r"[0-9A-Za-z_.\-]{1,12}")


class CouponTestError(Exception):
    """The files are not what this job expects."""


@dataclass(frozen=True)
class Published:
    """The figures in the authors' description of the file. Shares are in percent."""

    rows: int
    click_share: float
    order_share: float
    click_uplift: float
    click_uplift_relative: float
    order_uplift: float
    order_uplift_relative: float


# From the table "The statistics of MT-LIFT" at https://github.com/MTDJDSP/MT-LIFT, read on
# 25 Dec 2026. Table 1 of the authors' paper holds the same figures.
PUBLISHED = Published(
    rows=5_541_842,
    click_share=33.49,
    order_share=6.82,
    click_uplift=13.49,
    click_uplift_relative=56.81,
    order_uplift=5.19,
    order_uplift_relative=169.23,
)
# The published figures are rounded to two decimals. Counted figures may differ this much.
ALLOWED_DIFFERENCE = 0.02
ALLOWED_DIFFERENCE_RELATIVE = 0.2


@dataclass
class Group:
    """The totals of one group, or of several groups taken together."""

    rows: int = 0
    clicks: int = 0
    orders: int = 0

    def add(self, other: Group) -> None:
        self.rows += other.rows
        self.clicks += other.clicks
        self.orders += other.orders

    @property
    def click_share(self) -> float:
        return 100 * self.clicks / self.rows

    @property
    def order_share(self) -> float:
        return 100 * self.orders / self.rows


@dataclass
class FileTotals:
    """What one pass over a file found."""

    name: str
    groups: dict[str, Group] = field(default_factory=dict)
    orders_without_click: int = 0

    @property
    def rows(self) -> int:
        return sum(group.rows for group in self.groups.values())


def _require_columns(file_name: str, first_row: list[str] | None) -> None:
    if first_row is None:
        raise CouponTestError(f"{file_name} is empty.")
    if sorted(first_row) == sorted(LABELS + FEATURES):
        return
    # The log on GitHub is public. If the first line is not a header it is a row of data, so
    # anything that does not look like a column name is left out of the message.
    unexpected = [
        name if _LOOKS_LIKE_A_COLUMN_NAME.fullmatch(name) else "(not a column name)"
        for name in first_row
        if name not in LABELS + FEATURES
    ]
    missing = [name for name in LABELS + FEATURES if name not in first_row]
    raise CouponTestError(
        f"{file_name} does not have the columns this job expects: click, conversion, "
        f"treatment and f0 to f98.\n"
        f"  columns found: {len(first_row)}\n"
        f"  missing: {', '.join(missing) or 'none'}\n"
        f"  not expected: {', '.join(unexpected[:20]) or 'none'}"
    )


def read_file(path: Path) -> FileTotals:
    """Read the whole file once and count rows, clicks and orders for every group."""
    try:
        return _count(path)
    except (UnicodeDecodeError, csv.Error) as problem:
        # Say what kind of problem it is, and nothing from inside the file.
        raise CouponTestError(
            f"{path.name} cannot be read as a table of text ({type(problem).__name__})."
        ) from None


def _count(path: Path) -> FileTotals:
    totals = FileTotals(path.name)
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        first_row = next(reader, None)
        _require_columns(path.name, first_row)
        click_at, order_at, group_at = (first_row.index(name) for name in LABELS)
        values_per_row = len(first_row)

        for number, row in enumerate(reader, start=1):
            if len(row) != values_per_row:
                raise CouponTestError(
                    f"{path.name}: row {number:,} has {len(row)} values, expected {values_per_row}."
                )
            click = YES_OR_NO.get(row[click_at])
            order = YES_OR_NO.get(row[order_at])
            if click is None or order is None:
                raise CouponTestError(
                    f"{path.name}: row {number:,} has a click or an order that is not 0 or 1."
                )
            group = totals.groups.get(row[group_at])
            if group is None:
                if not _LOOKS_LIKE_A_GROUP.fullmatch(row[group_at]):
                    raise CouponTestError(
                        f"{path.name}: row {number:,} has a value in the column treatment that "
                        "is not a short code for a group."
                    )
                if len(totals.groups) == MOST_GROUPS:
                    raise CouponTestError(
                        f"{path.name}: more than {MOST_GROUPS} different values in the column "
                        "treatment. That is not a small set of groups."
                    )
                group = totals.groups[row[group_at]] = Group()
            group.rows += 1
            group.clicks += click
            group.orders += order
            if order and not click:
                totals.orders_without_click += 1
    return totals


def together(files: list[FileTotals]) -> dict[str, Group]:
    """The groups of several files added up."""
    groups: dict[str, Group] = {}
    for totals in files:
        for name, group in totals.groups.items():
            groups.setdefault(name, Group()).add(group)
    return dict(sorted(groups.items()))


@dataclass(frozen=True)
class Comparison:
    """What the figures are if one group is taken as the group without a coupon."""

    without_coupon: str
    click_uplift: float
    click_uplift_relative: float
    order_uplift: float
    order_uplift_relative: float

    def fits(self, published: Published) -> bool:
        return (
            abs(self.click_uplift - published.click_uplift) <= ALLOWED_DIFFERENCE
            and abs(self.order_uplift - published.order_uplift) <= ALLOWED_DIFFERENCE
            and abs(self.click_uplift_relative - published.click_uplift_relative)
            <= ALLOWED_DIFFERENCE_RELATIVE
            and abs(self.order_uplift_relative - published.order_uplift_relative)
            <= ALLOWED_DIFFERENCE_RELATIVE
        )


def compare(groups: dict[str, Group]) -> list[Comparison]:
    """Take each group in turn as the one without a coupon and all others as "with a coupon".

    Uplift is the share with a coupon minus the share without, in percentage points. Relative
    uplift is that difference as a percentage of the share without a coupon.
    """
    comparisons = []
    for name, without in groups.items():
        with_coupon = Group()
        for other_name, other in groups.items():
            if other_name != name:
                with_coupon.add(other)
        if not with_coupon.rows or not without.clicks or not without.orders:
            continue
        click_uplift = with_coupon.click_share - without.click_share
        order_uplift = with_coupon.order_share - without.order_share
        comparisons.append(
            Comparison(
                without_coupon=name,
                click_uplift=click_uplift,
                click_uplift_relative=100 * click_uplift / without.click_share,
                order_uplift=order_uplift,
                order_uplift_relative=100 * order_uplift / without.order_share,
            )
        )
    return comparisons


def format_report(files: list[FileTotals], published: Published = PUBLISHED) -> tuple[str, bool]:
    """The report as Markdown, and whether the files agree with the published figures."""
    groups = together(files)
    everyone = Group()
    for group in groups.values():
        everyone.add(group)
    if not everyone.rows:
        raise CouponTestError("The files hold column names and no rows.")
    comparisons = compare(groups)
    fitting = [comparison for comparison in comparisons if comparison.fits(published)]
    same_size = everyone.rows == published.rows
    same_shares = (
        abs(everyone.click_share - published.click_share) <= ALLOWED_DIFFERENCE
        and abs(everyone.order_share - published.order_share) <= ALLOWED_DIFFERENCE
    )

    lines = [
        "### The files",
        "",
        "| File | Rows | Orders without a click |",
        "| --- | ---: | ---: |",
    ]
    lines += [f"| {f.name} | {f.rows:,} | {f.orders_without_click:,} |" for f in files]
    lines += [
        "",
        "### The whole test against the published figures",
        "",
        "| Figure | Counted | Published | Result |",
        "| --- | ---: | ---: | --- |",
        f"| Rows | {everyone.rows:,} | {published.rows:,} | {_same(same_size)} |",
        f"| Share of rows with a click | {everyone.click_share:.2f}% "
        f"| {published.click_share:.2f}% | {_same(same_shares)} |",
        f"| Share of rows with an order | {everyone.order_share:.2f}% "
        f"| {published.order_share:.2f}% | {_same(same_shares)} |",
        "",
        "### The groups",
        "",
        "| Group (treatment) | Rows | Share of all rows | With a click | With an order |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    lines += [
        f"| {name} | {group.rows:,} | {100 * group.rows / everyone.rows:.2f}% "
        f"| {group.click_share:.2f}% | {group.order_share:.2f}% |"
        for name, group in groups.items()
    ]
    lines += [
        "",
        "### Which group got no coupon",
        "",
        "Each row takes one group as the group without a coupon and all others as the groups "
        "with a coupon.",
        "",
        '| Group taken as "no coupon" | Click uplift | Relative | Order uplift | Relative '
        "| Fits the published figures |",
        "| --- | ---: | ---: | ---: | ---: | --- |",
    ]
    lines += [
        f"| {c.without_coupon} | {c.click_uplift:.2f} | {c.click_uplift_relative:.2f}% "
        f"| {c.order_uplift:.2f} | {c.order_uplift_relative:.2f}% "
        f"| {'yes' if c.fits(published) else 'no'} |"
        for c in comparisons
    ]
    lines.append(
        f"| Published | {published.click_uplift:.2f} | {published.click_uplift_relative:.2f}% "
        f"| {published.order_uplift:.2f} | {published.order_uplift_relative:.2f}% | |"
    )
    lines.append("")
    if len(fitting) == 1:
        lines.append(
            f"Result: group {fitting[0].without_coupon} is the group without a coupon. It is "
            "the only choice that gives the authors' published figures."
        )
    elif fitting:
        names = ", ".join(comparison.without_coupon for comparison in fitting)
        lines.append(f"Result: NOT clear. More than one group fits the published figures: {names}.")
    else:
        lines.append("Result: NOT clear. No group gives the authors' published figures.")
    return "\n".join(lines), same_size and same_shares and len(fitting) == 1


def _same(equal: bool) -> str:
    return "equal" if equal else "NOT equal"


def run(folder: Path, published: Published = PUBLISHED) -> int:
    """Check the files in the folder. Return 0 when they agree with the published figures."""
    files = []
    for name in FILE_NAMES:
        found = sorted(folder.rglob(name))
        if len(found) != 1:
            raise CouponTestError(
                f"Expected one file named {name} in {folder}, found {len(found)}."
            )
        print(f"Reading {name} ...")
        files.append(read_file(found[0]))

    report, agrees = format_report(files, published)
    print("\n" + report + "\n")
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        # GitHub shows this file on the page of the run.
        with open(summary_file, "a", encoding="utf-8") as summary:
            summary.write("## The coupon test (MT-LIFT)\n\n" + report + "\n")
    if not agrees:
        print("The files do NOT agree with the published figures in every point. See above.")
        return 1
    print("The files agree with the published figures.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compare the coupon test with its description.")
    parser.add_argument("--folder", type=Path, required=True, help="where the .csv files are")
    args = parser.parse_args(argv)
    try:
        return run(args.folder)
    except CouponTestError as problem:
        print(f"Stopped: {problem}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
