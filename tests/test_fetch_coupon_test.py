"""The download of the coupon test files, without any network.

Google Drive is replaced by a stand-in that hands out prepared answers. The web pages and the
rows in the archives are made up and feed no result.
"""

import io
import tarfile
import zipfile

import pytest

from retail.discount import fetch_coupon_test
from retail.discount.fetch_coupon_test import FetchError

WARNING_PAGE = b"""<!DOCTYPE html><html><head><title>Google Drive - Virus scan warning</title>
</head><body><p>This file is too large to scan.</p>
<form id="download-form" action="https://drive.usercontent.google.com/download" method="get">
<input type="submit" value="Download anyway"/>
<input type="hidden" name="id" value="made-up-id">
<input value="download" name="export" type="hidden">
<input type="hidden" name="confirm" value="t">
<input type="hidden" name="uuid" value="0000-made-up">
</form></body></html>"""

SIGN_IN_PAGE = b"""<html><head><title>Sign in - Google Accounts</title></head>
<body><form action="https://accounts.google.com/signin"><input type="hidden" name="continue"
value="x"></form></body></html>"""


def a_zip(entries: dict[str, bytes]) -> bytes:
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return packed.getvalue()


def a_tar_gz(entries: dict[str, bytes]) -> bytes:
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:gz") as archive:
        for name, content in entries.items():
            member = tarfile.TarInfo(name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
    return packed.getvalue()


TWO_FILES = {"MT-LIFT/train.csv": b"made-up train", "MT-LIFT/test.csv": b"made-up test"}


class StandIn:
    """Hands out the prepared answers in order and remembers what was asked."""

    def __init__(self, *answers: tuple[int, bytes]) -> None:
        self.answers = list(answers)
        self.asked: list[str] = []

    def __call__(self, address: str):
        self.asked.append(address)
        status, content = self.answers.pop(0)
        return status, address, io.BytesIO(content)


def test_the_download_button_is_followed(tmp_path, capsys):
    drive = StandIn((200, WARNING_PAGE), (200, a_zip(TWO_FILES)))

    assert fetch_coupon_test.run(tmp_path, drive) == 0

    assert len(drive.asked) == 2
    assert drive.asked[1] == (
        "https://drive.usercontent.google.com/download"
        "?id=made-up-id&export=download&confirm=t&uuid=0000-made-up"
    )
    assert (tmp_path / "train.csv").read_bytes() == b"made-up train"
    assert (tmp_path / "test.csv").read_bytes() == b"made-up test"
    assert not (tmp_path / "download").exists()
    printed = capsys.readouterr().out
    assert 'It is a web page with the title "Google Drive - Virus scan warning".' in printed
    assert "train.csv: 13 bytes" in printed
    assert "made-up" not in printed
    assert "0000" not in printed


def test_a_file_that_comes_at_once_needs_one_request(tmp_path):
    drive = StandIn((200, a_zip(TWO_FILES)))

    assert fetch_coupon_test.run(tmp_path, drive) == 0
    assert len(drive.asked) == 1


def test_a_page_without_a_download_button_stops_the_job(tmp_path, capsys):
    drive = StandIn((200, SIGN_IN_PAGE))

    with pytest.raises(FetchError, match="without a download button"):
        fetch_coupon_test.fetch(tmp_path, drive)

    assert 'the title "Sign in - Google Accounts"' in capsys.readouterr().out
    assert not (tmp_path / "download").exists()


def test_a_form_that_leads_away_from_google_drive_is_not_sent(tmp_path):
    page = WARNING_PAGE.replace(b"drive.usercontent.google.com", b"example.com")
    drive = StandIn((200, page))

    with pytest.raises(FetchError, match="leads away from Google Drive"):
        fetch_coupon_test.fetch(tmp_path, drive)

    assert len(drive.asked) == 1


def test_a_second_web_page_stops_the_job(tmp_path):
    again = b"<html><head><title>Google Drive - Quota exceeded</title></head></html>"
    drive = StandIn((200, WARNING_PAGE), (200, again))

    with pytest.raises(FetchError, match='Its title: "Google Drive - Quota exceeded"'):
        fetch_coupon_test.fetch(tmp_path, drive)


def test_an_error_status_stops_the_job(tmp_path):
    drive = StandIn((404, b"not here"))

    with pytest.raises(FetchError, match="status 404"):
        fetch_coupon_test.fetch(tmp_path, drive)


def test_only_the_two_files_leave_the_archive_and_only_into_the_folder(tmp_path):
    folder = tmp_path / "files"
    folder.mkdir()
    archive = tmp_path / "archive"
    archive.write_bytes(
        a_zip(
            {
                **TWO_FILES,
                "__MACOSX/._train.csv": b"not wanted",
                "MT-LIFT/readme.txt": b"not wanted",
                "../outside.csv": b"not wanted",
            }
        )
    )

    assert fetch_coupon_test.unpack(archive, folder) == {"train.csv": 13, "test.csv": 12}

    assert sorted(path.name for path in folder.iterdir()) == ["test.csv", "train.csv"]
    assert sorted(path.name for path in tmp_path.iterdir()) == ["archive", "files"]


def test_a_tar_archive_is_opened_too(tmp_path):
    archive = tmp_path / "archive"
    archive.write_bytes(a_tar_gz(TWO_FILES))

    assert fetch_coupon_test.unpack(archive, tmp_path) == {"train.csv": 13, "test.csv": 12}


def test_an_archive_without_one_of_the_files_stops_the_job(tmp_path):
    archive = tmp_path / "archive"
    archive.write_bytes(a_zip({"train.csv": b"made-up train"}))

    with pytest.raises(FetchError, match="does not hold: test.csv"):
        fetch_coupon_test.unpack(archive, tmp_path)


def test_two_files_with_the_same_name_stop_the_job(tmp_path):
    archive = tmp_path / "archive"
    archive.write_bytes(a_zip({"a/train.csv": b"one", "b/train.csv": b"two", "test.csv": b"x"}))

    with pytest.raises(FetchError, match="more than one file named train.csv"):
        fetch_coupon_test.unpack(archive, tmp_path)


def test_a_download_that_is_no_archive_stops_the_job(tmp_path):
    archive = tmp_path / "archive"
    archive.write_bytes(b"click,conversion,treatment\n1,0,0\n")

    with pytest.raises(FetchError, match="Its kind: other"):
        fetch_coupon_test.unpack(archive, tmp_path)


@pytest.mark.parametrize(
    ("start", "kind"),
    [
        (b"PK\x03\x04rest", "zip"),
        (b"\x1f\x8brest", "gzip"),
        (b"7z\xbc\xaf\x27\x1crest", "7z"),
        (b"Rar!\x1a\x07rest", "rar"),
        (b"\xef\xbb\xbf\n <!DOCTYPE HTML><html>", "web page"),
        (b"<html lang='en'>", "web page"),
        (b"click,conversion", "other"),
        (b"", "other"),
    ],
)
def test_the_kind_of_a_file_is_read_from_its_first_bytes(tmp_path, start, kind):
    (tmp_path / "file").write_bytes(start)

    assert fetch_coupon_test.kind_of(tmp_path / "file") == kind


def test_a_title_is_cleaned_before_it_is_printed():
    assert fetch_coupon_test.safe_text("  Sign in\n::error::<b>x</b> \u2013 Google  ") == (
        "Sign in errorbxb Google"
    )
    assert len(fetch_coupon_test.safe_text("a" * 500)) == 100


def test_what_follows_the_question_mark_is_not_printed():
    assert (
        fetch_coupon_test.without_question("https://drive.google.com/uc?id=1&uuid=secret#part")
        == "https://drive.google.com/uc"
    )


def test_a_failure_leaves_no_file_behind_and_says_so(tmp_path, monkeypatch, capsys):
    drive = StandIn((200, WARNING_PAGE), (200, a_zip({"train.csv": b"made-up train"})))
    monkeypatch.setattr(fetch_coupon_test, "open_with_cookies", lambda: drive)
    (tmp_path / "keep.txt").write_text("something else in the folder")

    assert fetch_coupon_test.main(["--folder", str(tmp_path)]) == 1

    assert "Stopped: The zip archive does not hold: test.csv." in capsys.readouterr().out
    assert [path.name for path in tmp_path.iterdir()] == ["keep.txt"]
