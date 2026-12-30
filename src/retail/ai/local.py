"""A small open AI model that runs inside the GitHub job itself.

The design asks for a model behind one setting: an address, a model name and a key
(setting.py). A hosted model service needs a key that only the owner can create. So the
project fetches a small open model and runs it on the machine of the job. The setting then
points at an address on that same machine, and no key is needed. A hosted model can take
its place later by changing the setting.

Two things are fetched, and nothing else:

1. The program that runs a model: llama.cpp, an open program under the MIT licence, from
   the release page of its own repository on GitHub. One build is named here, with its
   size and its fingerprint.
2. One model file, from the repository that the publisher of the model keeps on Hugging
   Face. Every model is named here with its publisher, the exact revision of the
   repository, its size, its fingerprint and its licence.

A fingerprint (SHA-256) is a short code worked out from every byte of a file: if one byte
differs, the code differs. A download whose size or fingerprint differs from what is
written here is not used, and the job stops. So the job runs exactly the files that were
looked at when this list was written, and no newer ones.

The model runs on a machine that holds no key of the project: neither the Google key nor
a right to change the repository. What it writes is text, and other code checks that text
before anything is done with it. The server listens only on the machine itself
(127.0.0.1), so nothing outside the job can talk to it.

The files exist only in the folder that the job is given, which is the temporary disk of
its run. Nothing is kept in an artifact or a cache.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import tarfile
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

from retail.ai.setting import Setting

ONE_MIB = 1024 * 1024
SECONDS_TO_CONNECT = 120
TRIES_TO_CONNECT = 3
# How long a model may take to be read from the disk before the job gives up.
SECONDS_TO_LOAD = 600
PORT = 8080


class LocalModelError(Exception):
    """A download is not the expected file, or the model server did not start."""


@dataclass(frozen=True)
class Download:
    """One file to fetch: where it is, how large it is, and its fingerprint."""

    address: str
    name: str
    size: int
    sha256: str


# The program: llama.cpp, build b13368 of 16 Dec 2026, the build that its stable release
# v1.2.0 names. The file is the one for Linux machines with ordinary processors. The
# fingerprint is the one that GitHub shows for the file on the release page.
PROGRAM = Download(
    address=(
        "https://github.com/ggml-org/llama.cpp/releases/download/b13368/"
        "llama-b13368-bin-ubuntu-x64.tar.gz"
    ),
    name="llama-b13368-bin-ubuntu-x64.tar.gz",
    size=24_501_903,
    sha256="20bc773e5520fd593df1cd7f51d9845f4b7e565296fbda940db739727358ba83",
)
PROGRAM_NAME = "llama.cpp, build b13368"
PROGRAM_LICENCE = "MIT"
SERVER = "llama-server"
# What comes out of the program's archive may take at most this much of the job's disk.
MOST_BYTES_UNPACKED = 2 * 1024 * ONE_MIB


@dataclass(frozen=True)
class LocalModel:
    """One open model that the job can fetch and run."""

    # The word for the command line, and the name for tables and pages.
    key: str
    name: str
    publisher: str
    # The repository on Hugging Face, and the exact state of it that is fetched.
    repository: str
    revision: str
    file: Download
    licence: str
    licence_address: str
    # More fields for every request to this model (see Setting.extra).
    extra: dict[str, object] = field(default_factory=dict)


def _file_of(repository: str, revision: str, name: str, size: int, sha256: str) -> Download:
    return Download(
        address=f"https://huggingface.co/{repository}/resolve/{revision}/{name}",
        name=name,
        size=size,
        sha256=sha256,
    )


def _model(
    key: str,
    name: str,
    publisher: str,
    repository: str,
    revision: str,
    file_name: str,
    size: int,
    sha256: str,
    licence: str,
    licence_address: str,
) -> LocalModel:
    return LocalModel(
        key=key,
        name=name,
        publisher=publisher,
        repository=repository,
        revision=revision,
        file=_file_of(repository, revision, file_name, size, sha256),
        licence=licence,
        licence_address=licence_address,
        # Several of these models can write their thinking down before they answer. That
        # takes long on a small machine, so it is switched off. A model without that
        # switch takes no notice of the field.
        extra={"chat_template_kwargs": {"enable_thinking": False}},
    )


# The models. Each is the 4-bit file ("Q4_K_M") that its publisher provides: about a
# quarter of the full size, at a small loss of quality. Sizes and fingerprints are those
# that Hugging Face shows for the file at the revision named.
MODELS = (
    _model(
        key="nemotron-3.5-bolt-e4b",
        name="Nemotron 3.5 Bolt E4B",
        publisher="NVIDIA",
        repository="nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB",
        revision="f42033d1f1cbbb6c01610ee05d33644e7a611f49",
        file_name="Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf",
        size=6_180_446_624,
        sha256="813360d24b7a366bd376f6ad479d4064d33c00568a9ca69eee514832f31f6514",
        licence="OpenMDW-1.1",
        licence_address="https://openmdw.ai/license/1-1/",
    ),
    _model(
        key="qwen3-4b",
        name="Qwen3 4B",
        publisher="Alibaba",
        repository="Qwen/Qwen3-4B-GGUF",
        revision="bc640142c66e1fdd12af0bd68f40445458f3869b",
        file_name="Qwen3-4B-Q4_K_M.gguf",
        size=2_497_280_256,
        sha256="7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5",
        licence="Apache-2.0",
        licence_address="https://www.apache.org/licenses/LICENSE-2.0",
    ),
    _model(
        key="granite-4.2-3b",
        name="Granite 4.2 3B",
        publisher="IBM",
        repository="ibm-granite/granite-4.2-3b-GGUF",
        revision="c40945d71cd90f249a56985e8155551a9188dc30",
        file_name="granite-4.2-3b-Q4_K_M.gguf",
        size=2_244_011_552,
        sha256="e0406663965846ae22a403456eb826ccce5f450840491f71952f18a7cb78e7d5",
        licence="Apache-2.0",
        licence_address="https://www.apache.org/licenses/LICENSE-2.0",
    ),
    _model(
        key="qwen2.5-coder-7b",
        name="Qwen2.5 Coder 7B",
        publisher="Alibaba",
        repository="Qwen/Qwen2.5-Coder-7B-Instruct-GGUF",
        revision="13fb94bfda8c8cf22497dc57b78f391a9acb426a",
        file_name="qwen2.5-coder-7b-instruct-q4_k_m.gguf",
        size=4_683_073_536,
        sha256="509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c",
        licence="Apache-2.0",
        licence_address="https://www.apache.org/licenses/LICENSE-2.0",
    ),
)


def model_of(key: str) -> LocalModel:
    """The model with this word for the command line."""
    for model in MODELS:
        if model.key == key:
            return model
    known = ", ".join(model.key for model in MODELS)
    raise LocalModelError(f"No model is called {key!r}. Known are: {known}.")


# Fetching a file

# One answer from the web: the status and the content.
Opened = tuple[int, BinaryIO]
OpenUrl = Callable[[str], Opened]


def open_plainly() -> OpenUrl:
    """A way to open an address that says who is asking and tries a few times."""
    opener = urllib.request.build_opener()
    # Say what this is: it does not pretend to be a browser.
    opener.addheaders = [("User-Agent", "Python-urllib (a job of a learning project)")]

    def open_url(address: str) -> Opened:
        for tries_left in reversed(range(TRIES_TO_CONNECT)):
            try:
                answer = opener.open(address, timeout=SECONDS_TO_CONNECT)
            except urllib.error.HTTPError as refused:
                return refused.code, refused
            except urllib.error.URLError:
                if not tries_left:
                    raise
            else:
                return answer.status, answer
        raise AssertionError("unreachable")

    return open_url


def fetch(
    download: Download,
    folder: Path,
    open_url: OpenUrl | None = None,
    say: Callable[[str], None] = print,
) -> Path:
    """Download one file into the folder, and stop unless it is the expected file.

    The size and the fingerprint are worked out while the file is written. A download
    that grows larger than the expected file is stopped at once.
    """
    open_url = open_url or open_plainly()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / download.name
    started = time.monotonic()
    status, content = open_url(download.address)
    fingerprint = hashlib.sha256()
    size = 0
    with content, target.open("wb") as out:
        if status == 200:
            while chunk := content.read(ONE_MIB):
                size += len(chunk)
                if size > download.size:
                    break
                fingerprint.update(chunk)
                out.write(chunk)
    if status != 200:
        target.unlink(missing_ok=True)
        raise LocalModelError(
            f"The download of {download.name} answered with status {status}, not with the file."
        )
    if size != download.size or fingerprint.hexdigest() != download.sha256:
        target.unlink(missing_ok=True)
        raise LocalModelError(
            f"The download is not the expected file {download.name}: its size or its "
            "fingerprint differs. It was removed and nothing was started."
        )
    seconds = time.monotonic() - started
    say(f"Fetched {download.name}: {size:,} bytes in {seconds:.0f} s, fingerprint as expected.")
    return target


def unpack_program(archive: Path, folder: Path) -> Path:
    """Take the program out of its archive and return where the model server is.

    An entry of an archive carries its own path. Python's "data" filter refuses every
    entry that would be written outside the folder, every link that points outside it and
    every special file.
    """
    target = folder / "program"
    target.mkdir(parents=True, exist_ok=True)
    try:
        with tarfile.open(archive) as opened:
            members = opened.getmembers()
            if sum(member.size for member in members) > MOST_BYTES_UNPACKED:
                raise LocalModelError("The archive of the program is larger than expected.")
            opened.extractall(target, filter="data")
    except (tarfile.TarError, OSError) as failed:
        raise LocalModelError(
            f"The archive of the program could not be unpacked: {type(failed).__name__}."
        ) from None
    servers = sorted(path for path in target.rglob(SERVER) if path.is_file())
    if len(servers) != 1:
        raise LocalModelError(
            f"The archive holds {len(servers)} files called {SERVER}, and one was expected."
        )
    return servers[0]


# Running the model


def address_of(port: int = PORT) -> str:
    """Where the model server of this machine answers questions."""
    return f"http://127.0.0.1:{port}/v1/chat/completions"


def setting_of(model: LocalModel, port: int = PORT) -> Setting:
    """The setting for a model that runs on this machine. It needs no key."""
    return Setting(address=address_of(port), model=model.key, extra=dict(model.extra))


def is_ready(port: int = PORT) -> bool:
    """Whether the model server says that the model is loaded."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5) as answer:
            return answer.status == 200
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        return False


class Server:
    """The model server, running for as long as the `with` block lasts.

    What the server prints goes into a file in the folder, not into the log of the job:
    it is long, and nobody needs it unless the server fails. Then its last lines are shown.
    """

    def __init__(
        self,
        server: Path,
        model_file: Path,
        folder: Path,
        port: int = PORT,
        context: int = 8192,
        threads: int | None = None,
        say: Callable[[str], None] = print,
    ) -> None:
        self.server = server
        self.model_file = model_file
        self.log = folder / "server.log"
        self.port = port
        self.context = context
        self.threads = threads or os.cpu_count() or 2
        self.say = say
        self.process: subprocess.Popen | None = None

    def command(self) -> list[str]:
        return [
            str(self.server),
            "--model",
            str(self.model_file),
            "--host",
            "127.0.0.1",
            "--port",
            str(self.port),
            "--ctx-size",
            str(self.context),
            "--threads",
            str(self.threads),
            # One question at a time: the answers then come in the order they were asked.
            "--parallel",
            "1",
            "--jinja",
        ]

    def last_lines(self, lines: int = 25) -> str:
        try:
            text = self.log.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        return "\n".join(text.splitlines()[-lines:])

    def __enter__(self) -> Server:
        started = time.monotonic()
        # The libraries of the program lie next to it.
        environment = {**os.environ, "LD_LIBRARY_PATH": str(self.server.parent)}
        with self.log.open("wb") as log:
            self.process = subprocess.Popen(
                self.command(), stdout=log, stderr=subprocess.STDOUT, env=environment
            )
        while not is_ready(self.port):
            if self.process.poll() is not None:
                raise LocalModelError(
                    "The model server stopped before the model was loaded. Its last "
                    f"lines:\n{self.last_lines()}"
                )
            if time.monotonic() - started > SECONDS_TO_LOAD:
                self.stop()
                raise LocalModelError(
                    f"The model was not loaded after {SECONDS_TO_LOAD} s. The last lines "
                    f"of the server:\n{self.last_lines()}"
                )
            time.sleep(1)
        self.say(f"The model is loaded and answers after {time.monotonic() - started:.0f} s.")
        return self

    def stop(self) -> None:
        if self.process is None or self.process.poll() is not None:
            return
        self.process.terminate()
        try:
            self.process.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=20)

    def __exit__(self, *_: object) -> None:
        self.stop()


def start(model: LocalModel, folder: Path, say: Callable[[str], None] = print, **how) -> Server:
    """Fetch the program and the model, check both, and return the server, not yet started."""
    say(
        f"The model is {model.name} by {model.publisher}, under the licence {model.licence}. "
        f"The program is {PROGRAM_NAME}, under the licence {PROGRAM_LICENCE}."
    )
    archive = fetch(PROGRAM, folder, say=say)
    server = unpack_program(archive, folder)
    model_file = fetch(model.file, folder, say=say)
    return Server(server, model_file, folder, say=say, **how)
