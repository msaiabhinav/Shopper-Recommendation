"""The voucher test: what its two files hold, and the checks made before they are loaded.

The discount question needs a real test in which a shop gave a discount to some customers by
chance. H&M's data holds no such test. So the project reads the results of one that another
shop published: Lazada, an online shop in Southeast Asia, released them in 2022 together
with the research paper "DESCN" (docs/data_card.md has the source, the terms and what the
authors say about the files). The project only reads these results. It sends nothing to
anybody.

The authors' archive holds two files with the same 86 columns:

    full_testset.csv    the random part: chance decided who got a voucher
    full_trainset.csv   the targeted part: the shop chose who got a voucher

This file knows their columns, the fingerprints and the counts that the authors publish, and
how to count a file. Nothing in it talks to BigQuery or to the network. That keeps it easy
to test. load_voucher_test.py is the job that uses it.

The files are another company's data. So the same care holds as for H&M's files: nothing
from inside a file is ever printed, only counts.
"""

from __future__ import annotations

import csv
import hashlib
import re
import zipfile
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from retail.reports.answers import SMALLEST_GROUP


class VoucherTestError(Exception):
    """The archive or one of its files is not what this project expects."""


# The archive
#
# The authors link their archive from https://github.com/kailiang-zhong/DESCN, on Google
# Drive, Baidu and Dropbox, and they publish its MD5 fingerprint there. The project fetches
# a copy that the maintainer of the Python library scikit-uplift keeps on GitHub. That page
# says the copy equals the authors' archive byte for byte, and it publishes a second
# fingerprint (SHA-256). A fingerprint is a short code worked out from every byte of a
# file: if one byte differs, the code differs. The job checks both, so it does not have to
# trust the copy.
@dataclass(frozen=True)
class Archive:
    """Where the archive is fetched from, and the two fingerprints that are published for it."""

    address: str
    name: str
    # The authors' fingerprint, from their own page.
    md5: str
    # The fingerprint that the page of the copy on GitHub publishes.
    sha256: str


ARCHIVE = Archive(
    address=(
        "https://github.com/maks-sh/scikit-uplift-data/releases/download/lazada-v1/"
        "lzd_data_public.zip"
    ),
    name="lzd_data_public.zip",
    md5="545bb0eae05cca58f0d813a990ed9cba",
    sha256="a657288e9a54539008004b321fcf986737e94aeea8468b9d70b96f6a974e73db",
)
ONE_MIB = 1024 * 1024
# The archive has about 100 MB. A download that is far larger is not this archive.
MOST_BYTES_OF_THE_ARCHIVE = 300 * ONE_MIB
# What comes out of the archive may take at most this much of the job's disk.
MOST_BYTES_UNPACKED = 6 * 1024 * ONE_MIB


# The columns
#
# Both files have the same 86 columns. The authors name them and say nothing more about them.
#
#   data_id    the number of the row
#   label      1 if the customer responded, 0 if not. The authors do not say what counts as
#              a response.
#   is_treat   1 if the customer got a voucher, 0 if not
#   f0 to f82  83 facts about the customer, as numbers without names. What a fact means and
#              when it was measured is not published.
ROW_NUMBER = "data_id"
RESPONDED = "label"
GOT_VOUCHER = "is_treat"
FACTS = tuple(f"f{number}" for number in range(83))
COLUMNS = (ROW_NUMBER, RESPONDED, GOT_VOUCHER, *FACTS)
# How the files may write "no" and "yes" in the two columns that hold nothing else.
NO_OR_YES = {"0": 0, "1": 1, "0.0": 0, "1.0": 1}
# A number as a file writes it: digits, perhaps a minus sign, a decimal point or an exponent.
PLAIN_NUMBER = r"-?[0-9]+(?:\.[0-9]+)?(?:[eE][-+]?[0-9]+)?"
_ONE_PLAIN_NUMBER = re.compile(PLAIN_NUMBER)
# All 83 facts of a row at once, with a character between them that no number contains. One
# look at the whole row is much quicker than 83 looks, and almost every row passes it.
_BETWEEN = "\x1f"
_ALL_PLAIN_NUMBERS = re.compile(_BETWEEN.join([PLAIN_NUMBER] * len(FACTS)))
_LOOKS_LIKE_A_COLUMN_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,39}")


@dataclass(frozen=True)
class Published:
    """The four counts that the authors publish for one file."""

    with_voucher: int
    with_voucher_responded: int
    without_voucher: int
    without_voucher_responded: int

    @property
    def rows(self) -> int:
        return self.with_voucher + self.without_voucher


@dataclass(frozen=True)
class Part:
    """One of the two files, and the table it becomes in BigQuery."""

    table: str
    file_name: str
    # The authors' MD5 fingerprint of the file.
    md5: str
    holds: str
    # The columns that go into BigQuery.
    loaded: tuple[str, ...]
    published: Published

    @property
    def loaded_whole(self) -> bool:
        """True if every column goes into BigQuery, so the file is loaded as it is."""
        return self.loaded == COLUMNS


# The random part is what the project builds on. Chance decided who got a voucher, so the
# two groups differ in the voucher and in nothing else, apart from chance.
RANDOM_PART = Part(
    table="random_part",
    file_name="full_testset.csv",
    md5="9058fa57b984f0112a1ecf71dc52fb1e",
    holds="the random part: chance decided who got a voucher",
    loaded=COLUMNS,
    published=Published(
        with_voucher=94_682,
        with_voucher_responded=3_503,
        without_voucher=86_987,
        without_voucher_responded=2_893,
    ),
)
# In the targeted part the shop chose who got a voucher. The project uses it for one thing:
# to show what a comparison says when the groups were not made by chance. That needs the
# two columns of the groups and the row number, so the 83 facts of this part are not loaded.
TARGETED_PART = Part(
    table="targeted_part",
    file_name="full_trainset.csv",
    md5="efffc70375e700bcb91a9d41eddd7f66",
    holds="the targeted part: the shop chose who got a voucher",
    loaded=(ROW_NUMBER, RESPONDED, GOT_VOUCHER),
    published=Published(
        with_voucher=205_480,
        with_voucher_responded=11_638,
        without_voucher=721_189,
        without_voucher_responded=6_810,
    ),
)
PARTS = (RANDOM_PART, TARGETED_PART)


def shown(count: int) -> str:
    """A count as it may be printed. A count of 1 to 9 is too close to single customers."""
    return "fewer than 10" if 0 < count < SMALLEST_GROUP else f"{count:,}"


# Fingerprints


def fingerprints(path: Path) -> tuple[str, str]:
    """The MD5 and the SHA-256 fingerprint of a file, read piece by piece."""
    md5, sha256 = hashlib.md5(usedforsecurity=False), hashlib.sha256()
    with path.open("rb") as source:
        while chunk := source.read(ONE_MIB):
            md5.update(chunk)
            sha256.update(chunk)
    return md5.hexdigest(), sha256.hexdigest()


def check_archive(path: Path, archive: Archive = ARCHIVE) -> None:
    """Stop unless the archive is the one the authors published, byte for byte."""
    md5, sha256 = fingerprints(path)
    if md5 != archive.md5 or sha256 != archive.sha256:
        raise VoucherTestError(
            "The download is not the archive that the authors published: a fingerprint "
            "differs. Nothing was taken out of it."
        )


def check_file(part: Part, path: Path) -> None:
    """Stop unless the file is the one whose fingerprint the authors publish."""
    md5, _ = fingerprints(path)
    if md5 != part.md5:
        raise VoucherTestError(
            f"{part.file_name} is not the file that the authors published: its fingerprint "
            "differs. Nothing was loaded."
        )


# Taking the two files out of the archive


def unpack(archive: Path, folder: Path, parts: tuple[Part, ...] = PARTS) -> dict[str, int]:
    """Take the two files of the test out of the archive. Return their sizes in bytes.

    An entry of an archive carries its own path. A faulty archive could use that to write a
    file somewhere else. So only the two expected names are taken, each is written under
    its plain name into the folder, and everything else in the archive is left alone.
    """
    wanted = {part.file_name for part in parts}
    found: dict[str, int] = {}
    others = 0
    try:
        opened = zipfile.ZipFile(archive)
    except zipfile.BadZipFile:
        raise VoucherTestError("The download is not a zip archive.") from None
    with opened:
        for entry in opened.infolist():
            if entry.is_dir():
                continue
            name = PurePosixPath(entry.filename.replace("\\", "/")).name
            if name not in wanted:
                others += 1
                continue
            if name in found:
                raise VoucherTestError(f"The archive holds more than one file named {name}.")
            size = 0
            with opened.open(entry) as source, (folder / name).open("wb") as out:
                while chunk := source.read(ONE_MIB):
                    size += len(chunk)
                    if size + sum(found.values()) > MOST_BYTES_UNPACKED:
                        raise VoucherTestError(
                            f"The files are larger than {MOST_BYTES_UNPACKED:,} bytes. Stopped."
                        )
                    out.write(chunk)
            found[name] = size
    missing = sorted(wanted - set(found))
    if missing:
        raise VoucherTestError(f"The archive does not hold: {', '.join(missing)}.")
    print(f"The archive holds the two files. Other files in it, left alone: {others}.")
    for part in parts:
        print(f"  {part.file_name}: {found[part.file_name]:,} bytes")
    return found


# Counting a file


@dataclass(frozen=True)
class PartCount:
    """What one pass over a file found. All of it is counts."""

    # The names of the columns, in the order of the file.
    columns: tuple[str, ...]
    rows: int
    with_voucher: int
    with_voucher_responded: int
    without_voucher: int
    without_voucher_responded: int
    # Rows whose row number stood in an earlier row of the file as well.
    row_numbers_seen_before: int
    # For every fact with at least one such value: how many of its values are not written
    # as a plain number, and how many of those are empty.
    not_plain_numbers: dict[str, int]
    empty_values: dict[str, int]


def require_columns(file_name: str, first_row: list[str] | None) -> tuple[str, ...]:
    """The column names of a file, in its own order. Stop if they are not the expected 86."""
    if first_row is None:
        raise VoucherTestError(f"{file_name} is empty.")
    if sorted(first_row) == sorted(COLUMNS):
        return tuple(first_row)
    # The log on GitHub is public. If the first line is not a header it is a row of data,
    # so anything that does not look like a column name is left out of the message.
    missing = [name for name in COLUMNS if name not in first_row]
    unexpected = [name for name in first_row if name not in COLUMNS]
    named = [name for name in unexpected if _LOOKS_LIKE_A_COLUMN_NAME.fullmatch(name)]
    raise VoucherTestError(
        f"{file_name} does not have the columns this job expects.\n"
        f"  expected {len(COLUMNS)} columns, found {len(first_row)}\n"
        f"  missing: {', '.join(missing[:10]) or 'none'}"
        f"{' and more' if len(missing) > 10 else ''}\n"
        f"  not expected: {len(unexpected)}, of them with a name that can be printed: "
        f"{', '.join(named[:10]) or 'none'}"
    )


def count_part(part: Part, path: Path, kept_path: Path | None = None) -> PartCount:
    """Read the whole file once and count it.

    Every row must have one value for each column, and the two columns of the groups may
    hold nothing but 0 and 1. A row that breaks this stops the job. The message names the
    number of the row, never its content.

    If kept_path is given, the columns that go into BigQuery (part.loaded) are written
    there, value for value as the file has them.
    """
    rows = with_voucher = with_voucher_responded = without_voucher_responded = 0
    seen_before = 0
    row_numbers: set[str] = set()
    not_plain: dict[str, int] = {}
    empty: dict[str, int] = {}

    with ExitStack() as stack:
        # "utf-8-sig" reads plain UTF-8 and also skips the invisible mark that some programs
        # put at the start of a file. newline="" hands every line over exactly as it is.
        source = stack.enter_context(path.open(encoding="utf-8-sig", newline=""))
        reader = csv.reader(source)
        columns = require_columns(path.name, next(reader, None))
        place = {name: columns.index(name) for name in COLUMNS}
        fact_places = [place[fact] for fact in FACTS]
        kept = None
        if kept_path is not None:
            target = stack.enter_context(kept_path.open("w", encoding="utf-8", newline=""))
            kept = csv.writer(target, lineterminator="\n")
            kept.writerow(part.loaded)
        kept_places = [place[name] for name in part.loaded]

        for row in reader:
            rows += 1
            if len(row) != len(columns):
                raise VoucherTestError(
                    f"{path.name}: row {rows:,} has {len(row)} values, expected {len(columns)}."
                )
            got_voucher = NO_OR_YES.get(row[place[GOT_VOUCHER]])
            responded = NO_OR_YES.get(row[place[RESPONDED]])
            if got_voucher is None or responded is None:
                raise VoucherTestError(
                    f"{path.name}: row {rows:,} holds something other than 0 or 1 in "
                    f"{GOT_VOUCHER} or {RESPONDED}."
                )
            with_voucher += got_voucher
            with_voucher_responded += got_voucher * responded
            without_voucher_responded += (1 - got_voucher) * responded

            row_number = row[place[ROW_NUMBER]]
            if row_number in row_numbers:
                seen_before += 1
            else:
                row_numbers.add(row_number)

            facts = [row[position] for position in fact_places]
            if not _ALL_PLAIN_NUMBERS.fullmatch(_BETWEEN.join(facts)):
                for fact, value in zip(FACTS, facts, strict=True):
                    if not _ONE_PLAIN_NUMBER.fullmatch(value):
                        not_plain[fact] = not_plain.get(fact, 0) + 1
                        if value == "":
                            empty[fact] = empty.get(fact, 0) + 1

            if kept is not None:
                kept.writerow([row[position] for position in kept_places])

    return PartCount(
        columns=columns,
        rows=rows,
        with_voucher=with_voucher,
        with_voucher_responded=with_voucher_responded,
        without_voucher=rows - with_voucher,
        without_voucher_responded=without_voucher_responded,
        row_numbers_seen_before=seen_before,
        not_plain_numbers=not_plain,
        empty_values=empty,
    )


def problems(part: Part, count: PartCount) -> list[str]:
    """Where the counts of a file differ from the figures that the authors publish."""
    published = part.published
    pairs = (
        ("rows", count.rows, published.rows),
        ("customers with a voucher", count.with_voucher, published.with_voucher),
        (
            "customers with a voucher who responded",
            count.with_voucher_responded,
            published.with_voucher_responded,
        ),
        ("customers without a voucher", count.without_voucher, published.without_voucher),
        (
            "customers without a voucher who responded",
            count.without_voucher_responded,
            published.without_voucher_responded,
        ),
    )
    return [
        f"{part.file_name}: {what}: the file has {shown(in_file)}, "
        f"the authors publish {published_figure:,}."
        for what, in_file, published_figure in pairs
        if in_file != published_figure
    ]


def format_counts(counts: dict[Part, PartCount]) -> str:
    """The groups of the two files next to the authors' figures, as a table in Markdown."""
    lines = [
        "| File | Group | Customers in the file | Of them responded | The authors publish "
        "| Result |",
        "| --- | --- | ---: | ---: | --- | --- |",
    ]
    for part, count in counts.items():
        published = part.published
        for group, customers, responded, published_customers, published_responded in (
            (
                "with a voucher",
                count.with_voucher,
                count.with_voucher_responded,
                published.with_voucher,
                published.with_voucher_responded,
            ),
            (
                "without a voucher",
                count.without_voucher,
                count.without_voucher_responded,
                published.without_voucher,
                published.without_voucher_responded,
            ),
        ):
            equal = (customers, responded) == (published_customers, published_responded)
            lines.append(
                f"| `{part.file_name}` | {group} | {shown(customers)} | {shown(responded)} "
                f"| {published_customers:,} and {published_responded:,} "
                f"| {'all equal' if equal else 'not equal'} |"
            )
    return "\n".join(lines)


def format_values(counts: dict[Part, PartCount]) -> str:
    """What the pass over the files found about the values, in a few plain lines."""
    lines = []
    for part, count in counts.items():
        lines.append(f"- `{part.file_name}`: {count.rows:,} rows and {len(count.columns)} columns.")
        if count.row_numbers_seen_before:
            lines.append(
                f"  - Rows whose number in `{ROW_NUMBER}` stood in an earlier row as well: "
                f"{shown(count.row_numbers_seen_before)}."
            )
        else:
            lines.append(f"  - Every row has a number in `{ROW_NUMBER}` of its own.")
        if not count.not_plain_numbers:
            lines.append("  - Every value of the 83 facts is written as a plain number.")
            continue
        total = sum(count.not_plain_numbers.values())
        empty = sum(count.empty_values.values())
        lines.append(
            f"  - Values of the 83 facts that are not written as a plain number: "
            f"{shown(total)}, of them empty: {shown(empty)}. By fact:"
        )
        for fact in FACTS:
            if fact in count.not_plain_numbers:
                lines.append(
                    f"    - `{fact}`: {shown(count.not_plain_numbers[fact])}, "
                    f"of them empty: {shown(count.empty_values.get(fact, 0))}"
                )
    return "\n".join(lines)
