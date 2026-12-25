"""Download the files of the coupon test (MT-LIFT) from the authors' Google Drive link.

Google Drive answers a request for a large file with a small web page first. The page says that
the file is too large to be scanned for viruses, and it holds a form with a "Download anyway"
button. This job reads that form and sends it, as a browser does after the click.

The answer is an archive. Only the two files of the test, train.csv and test.csv, are taken out
of it. Everything else in the archive is left alone.

The "Check the coupon test" job on GitHub runs this:

    uv run python -m retail.discount.fetch_coupon_test --folder <an empty folder>

It prints what kind of answer came back and the names and sizes of the files. It prints nothing
from inside the files, because the log on GitHub is public and the files are another company's
data. It says plainly who it is: it does not pretend to be a browser.
"""

from __future__ import annotations

import argparse
import http.client
import subprocess
import sys
import tarfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from pathlib import Path, PurePosixPath
from typing import BinaryIO

from retail.discount.coupon_test import FILE_NAMES

# The file that the authors link from https://github.com/MTDJDSP/MT-LIFT.
DRIVE_FILE_ID = "1dslFa9EGrVVoO_040ZYM16cIH-SKDuss"
START_ADDRESS = "https://drive.usercontent.google.com/download?id={file_id}&export=download"
# A form is only sent to Google Drive's own addresses, never to an address the page names.
DOWNLOAD_HOSTS = ("drive.usercontent.google.com", "drive.google.com")
# The machine of the job has 14 GB of disk. Files larger than this are refused.
MOST_BYTES = 10 * 1024**3
SECONDS_TO_WAIT = 120
TRIES_TO_CONNECT = 3
ONE_MIB = 1024 * 1024
# The names this job writes into the folder. After a failure they are removed again.
ARCHIVE_NAME = "download"

# One answer from Google: the status, the address it came from in the end, and its content.
Opened = tuple[int, str, BinaryIO]
OpenUrl = Callable[[str], Opened]


class FetchError(Exception):
    """The files could not be fetched or are not what this job expects."""


def safe_text(text: str, most: int = 100) -> str:
    """Keep letters, digits, spaces and a few marks, so that a title or a name can be printed."""
    spaced = "".join(" " if c.isspace() else c for c in text)
    kept = "".join(c for c in spaced if c.isascii() and (c.isalnum() or c in " .,()-_"))
    return " ".join(kept.split())[:most]


def without_question(address: str) -> str:
    """The address without what follows the question mark, which can hold one-time codes."""
    parts = urllib.parse.urlsplit(address)
    return f"{parts.scheme}://{parts.netloc}{parts.path}"


# What kind of file is this?
#
# Every kind of file starts with a few fixed bytes. They are checked here, not the file name,
# because Google Drive does not send a name that could be trusted.

SIGNATURES = (
    (b"PK\x03\x04", "zip"),
    (b"PK\x05\x06", "zip"),
    (b"\x1f\x8b", "gzip"),
    (b"7z\xbc\xaf\x27\x1c", "7z"),
    (b"Rar!\x1a\x07", "rar"),
)


def kind_of(path: Path) -> str:
    """One of: zip, gzip, tar, 7z, rar, web page, other."""
    with path.open("rb") as source:
        start = source.read(512)
    for signature, kind in SIGNATURES:
        if start.startswith(signature):
            return kind
    if start[257:262] == b"ustar":
        return "tar"
    text = start.lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if text.startswith((b"<!doctype html", b"<html")):
        return "web page"
    return "other"


# The web page with the "Download anyway" button


@dataclass
class Page:
    """What this job needs from a web page of Google Drive."""

    title: str = ""
    form_address: str | None = None
    fields: dict[str, str] = field(default_factory=dict)


class _PageReader(HTMLParser):
    """Finds the title, the first form and the hidden values in that form."""

    def __init__(self) -> None:
        super().__init__()
        self.page = Page()
        self._in_title = False
        self._in_form = False
        self._form_done = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "form" and not self._form_done:
            self._in_form = True
            self.page.form_address = values.get("action", "")
        elif tag == "input" and self._in_form and values.get("name"):
            if values.get("type", "").lower() == "hidden":
                self.page.fields[values["name"]] = values.get("value", "")

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self._in_title = False
        elif tag == "form" and self._in_form:
            self._in_form = False
            self._form_done = True

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.page.title += data


def read_page(path: Path) -> Page:
    """Read the title and the form of a web page. A page is small, so it is read whole."""
    reader = _PageReader()
    reader.feed(path.read_bytes()[: 4 * ONE_MIB].decode("utf-8", errors="replace"))
    reader.page.title = safe_text(reader.page.title)
    return reader.page


def confirmed_address(page: Page) -> str | None:
    """The address that the "Download anyway" button leads to, or None if there is no such form."""
    if not page.form_address or "id" not in page.fields:
        return None
    parts = urllib.parse.urlsplit(page.form_address)
    if parts.scheme != "https" or parts.hostname not in DOWNLOAD_HOSTS:
        raise FetchError(
            "The page from Google Drive holds a form that leads away from Google Drive. "
            "It was not sent."
        )
    return without_question(page.form_address) + "?" + urllib.parse.urlencode(page.fields)


# Asking Google Drive


def open_with_cookies() -> OpenUrl:
    """A way to open addresses that keeps cookies between requests, as a browser does."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    # Say what this is. The default name of Python's library is kept and the project is added.
    opener.addheaders = [("User-Agent", "Python-urllib (a data check of a learning project)")]

    def open_url(address: str) -> Opened:
        for tries_left in reversed(range(TRIES_TO_CONNECT)):
            try:
                answer = opener.open(address, timeout=SECONDS_TO_WAIT)
            except urllib.error.HTTPError as refused:
                # Google answered, with an error page. Its status and title are worth reporting.
                return refused.code, refused.geturl() or address, refused
            except urllib.error.URLError:
                # No answer at all, for example a network hiccup. Try again a few times.
                if not tries_left:
                    raise
            else:
                return answer.status, answer.geturl(), answer
        raise AssertionError("unreachable")

    return open_url


def _save(open_url: OpenUrl, address: str, target: Path) -> tuple[int, str, str, int]:
    """Save one answer to the disk. Return its status, address, kind and size."""
    status, came_from, content = open_url(address)
    size = 0
    with content, target.open("wb") as out:
        while chunk := content.read(ONE_MIB):
            size += len(chunk)
            if size > MOST_BYTES:
                raise FetchError(f"The download is larger than {MOST_BYTES:,} bytes. Stopped.")
            out.write(chunk)
    kind = kind_of(target)
    print(
        f"Google answered with status {status} from {without_question(came_from)}: "
        f"{kind}, {size:,} bytes."
    )
    return status, came_from, kind, size


def fetch(folder: Path, open_url: OpenUrl | None = None, file_id: str = DRIVE_FILE_ID) -> Path:
    """Download the archive into the folder and return where it is."""
    open_url = open_url or open_with_cookies()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ARCHIVE_NAME

    status, _, kind, _ = _save(open_url, START_ADDRESS.format(file_id=file_id), target)
    if kind == "web page":
        page = read_page(target)
        print(f'It is a web page with the title "{page.title}".')
        address = confirmed_address(page)
        if address is None:
            target.unlink()
            raise FetchError(
                "Google Drive sent a web page without a download button. The title above says "
                "why: the file may have moved, may need a signed-in account, or may have been "
                "fetched by too many people today."
            )
        print('The page has a "Download anyway" button. Sending its form.')
        status, _, kind, _ = _save(open_url, address, target)
        if kind == "web page":
            title = read_page(target).title
            target.unlink()
            raise FetchError(f'Google Drive sent a web page again. Its title: "{title}".')
    if status != 200:
        target.unlink()
        raise FetchError(f"Google Drive answered with status {status}, not with the file.")
    return target


# Taking the two files out of the archive


def _wanted(name_in_archive: str) -> str | None:
    """train.csv or test.csv if this entry of the archive is one of them, whatever its folder."""
    name = PurePosixPath(name_in_archive.replace("\\", "/")).name
    return name if name in FILE_NAMES else None


def _keep(source: BinaryIO, name: str, folder: Path, found: dict[str, int]) -> None:
    if name in found:
        raise FetchError(f"The archive holds more than one file named {name}.")
    size = 0
    # The file is written under its plain name, so an entry cannot place it outside the folder.
    with (folder / name).open("wb") as out:
        while chunk := source.read(ONE_MIB):
            size += len(chunk)
            if size + sum(found.values()) > MOST_BYTES:
                raise FetchError(f"The files are larger than {MOST_BYTES:,} bytes. Stopped.")
            out.write(chunk)
    found[name] = size


def unpack(archive: Path, folder: Path) -> dict[str, int]:
    """Take train.csv and test.csv out of the archive. Return their sizes in bytes."""
    kind = kind_of(archive)
    found: dict[str, int] = {}
    others = 0
    if kind == "zip":
        with zipfile.ZipFile(archive) as opened:
            for entry in opened.infolist():
                name = None if entry.is_dir() else _wanted(entry.filename)
                if name is None:
                    others += not entry.is_dir()
                    continue
                with opened.open(entry) as source:
                    _keep(source, name, folder, found)
    elif kind in ("gzip", "tar"):
        try:
            opened_tar = tarfile.open(archive, "r:*")
        except tarfile.ReadError:
            raise FetchError("The download is packed with gzip but is not a tar archive.") from None
        with opened_tar:
            for member in opened_tar:
                name = _wanted(member.name) if member.isfile() else None
                if name is None:
                    others += member.isfile()
                    continue
                source = opened_tar.extractfile(member)
                if source is not None:
                    with source:
                        _keep(source, name, folder, found)
    elif kind in ("7z", "rar"):
        # Python cannot open these. The machines of GitHub have the program 7z, which can.
        # "e" takes files out without their folders, and only the two named files are taken.
        done = subprocess.run(
            ["7z", "e", "-y", "-bd", f"-o{folder}", str(archive), *FILE_NAMES, "-r"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
        if done.returncode != 0:
            raise FetchError(f"The program 7z could not unpack the {kind} archive.")
        found = {n: (folder / n).stat().st_size for n in FILE_NAMES if (folder / n).is_file()}
    else:
        raise FetchError(f"The download is not an archive this job can open. Its kind: {kind}.")

    missing = [name for name in FILE_NAMES if name not in found]
    if missing:
        raise FetchError(f"The {kind} archive does not hold: {', '.join(missing)}.")
    print(f"The {kind} archive holds the two files. Other files in it, left alone: {others}.")
    for name in FILE_NAMES:
        print(f"  {name}: {found[name]:,} bytes")
    return found


def run(folder: Path, open_url: OpenUrl | None = None) -> int:
    archive = fetch(folder, open_url)
    try:
        unpack(archive, folder)
    finally:
        archive.unlink(missing_ok=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download the files of the coupon test.")
    parser.add_argument("--folder", type=Path, required=True, help="an empty folder for the files")
    args = parser.parse_args(argv)
    try:
        return run(args.folder)
    except FetchError as problem:
        print(f"Stopped: {problem}")
    except (OSError, http.client.HTTPException, zipfile.BadZipFile, tarfile.TarError) as problem:
        # Say what kind of problem it is. Its text could hold an address with a one-time code.
        print(f"Stopped: the download or the archive failed ({type(problem).__name__}).")
    # Leave no half-written file behind.
    for name in (ARCHIVE_NAME, *FILE_NAMES):
        (args.folder / name).unlink(missing_ok=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
