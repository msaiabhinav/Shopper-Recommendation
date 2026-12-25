"""This repository is public, so it must never hold raw data or keys.

This is a safety net for the most likely mistakes. It does not replace care with keys.
"""

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
MAX_BYTES = 2_000_000
RAW_DATA_NAMES = {"transactions_train.csv", "customers.csv", "articles.csv"}
KEY_FILE_NAMES = {".env", "kaggle.json", "access_token", "secrets.toml"}
KEY_PATTERNS = {
    "private key": re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "Google API key": re.compile(rb"AIza[0-9A-Za-z_\-]{35}"),
    "GitHub token": re.compile(rb"gh[pousr]_[0-9A-Za-z]{36}|github_pat_[0-9A-Za-z_]{50,}"),
    "Kaggle key": re.compile(rb'"key"\s*:\s*"[0-9a-f]{32}"|KGAT_[0-9A-Za-z]{20,}'),
}


def find_problems(path: str, content: bytes) -> list[str]:
    name = Path(path).name
    problems = []
    if path.startswith("data/") or name in RAW_DATA_NAMES:
        problems.append(f"{path}: raw data")
    if name in KEY_FILE_NAMES:
        problems.append(f"{path}: a file that normally holds keys")
    if len(content) > MAX_BYTES:
        problems.append(f"{path}: larger than {MAX_BYTES:,} bytes")
    problems += [f"{path}: {kind}" for kind, p in KEY_PATTERNS.items() if p.search(content)]
    return problems


def test_committed_files_hold_no_raw_data_or_keys():
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True)
    paths = [p for p in listed.stdout.decode().split("\0") if p and (ROOT / p).is_file()]
    assert paths, "git listed no files, so nothing was checked"
    assert [x for p in paths for x in find_problems(p, (ROOT / p).read_bytes())] == []


def test_an_ordinary_file_passes():
    assert find_problems("src/retail/__init__.py", b'"""Python jobs."""\n') == []


@pytest.mark.parametrize(
    ("path", "content"),
    [
        ("data/sample.csv", b"article_id"),
        ("notebooks/articles.csv", b"article_id"),
        ("kaggle.json", b"{}"),
        ("app/.streamlit/secrets.toml", b""),
        ("big.bin", b"0" * (MAX_BYTES + 1)),
        ("key.txt", b"-----BEGIN " + b"PRIVATE KEY-----"),
        ("settings.py", b"AIza" + b"a" * 35),
        ("settings.py", b"ghp_" + b"a" * 36),
        ("notes.md", b'{"username": "someone", "key": "' + b"a" * 32 + b'"}'),
        ("notes.md", b"KGAT_" + b"a" * 32),
    ],
)
def test_the_check_catches_each_problem(path, content):
    assert find_problems(path, content)
