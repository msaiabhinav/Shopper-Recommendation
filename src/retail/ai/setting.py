"""The AI model of the project, behind one setting: an address, a model name and a key.

Two features of stage 6 let an AI model write. The weekly brief asks it for a short summary
of figures that code worked out, and the ask-the-data assistant asks it for one SQL query.
Both talk to the model through this file and through nothing else. So the model can be
swapped by changing the setting, and no other code has to change.

The setting has three parts, as the design names them:

    address   where the model answers, for example http://127.0.0.1:8080/v1/chat/completions
    model     the name of the model at that address
    key       the NAME of an environment variable that holds the key, or nothing

The model that the project uses runs inside the GitHub job itself (local.py), at an address
on the job's own machine, and needs no key. A model of a hosted service answers at another
address and needs a key. The key itself never stands in this repository, in a log or in a
message: the owner saves it as a secret on GitHub, the job hands it over in an environment
variable, and this file reads it from there and sends it only to the address of the
setting.

The request is the plain "chat completions" form that almost every model service and every
local model server understands: a list of messages goes in, one message comes back. The
answer is asked for with temperature 0 and a fixed seed, so that the same question gives
the same answer as far as the model allows.

Nothing in this file knows what the question is about. What a model may be told, and what
is done with its answer, is decided by the code of the brief and of the assistant. An
answer of a model is text from outside: it is checked before anything is done with it.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

# The same seed for every question, so that a run can be repeated.
SEED = 20261230
# A model on a small machine can need minutes for a long question.
SECONDS_TO_WAIT = 1800


class ModelError(Exception):
    """The model did not give an answer that can be used."""


class NoUsableAnswer(ModelError):
    """The server of the model answered, and what it sent is no answer to the request.

    That happens, for example, when a request is longer than the model can read. It is a
    matter of this one request, and the next request may well be answered. A server that
    does not answer at all is another matter: that raises a plain ModelError.
    """


@dataclass(frozen=True)
class Setting:
    """Where the model answers, what it is called there, and where its key is found."""

    address: str
    model: str
    # The name of the environment variable with the key. Empty if the address needs no key.
    key_variable: str = ""
    # More fields for the request, if the server of the model needs any. The local server
    # is told here that the model should answer at once, without writing its thinking down.
    extra: Mapping[str, object] = field(default_factory=dict)


@dataclass(frozen=True)
class Reply:
    """One answer of the model, and how long it took."""

    text: str
    seconds: float
    # How much the model read and wrote, counted in its own units ("tokens"), if it says so.
    tokens_read: int | None
    tokens_written: int | None
    # Why the model stopped writing: "stop" if it was done, "length" if it ran out of room.
    stopped_because: str
    # What the server says about its own speed, if it says anything. Shown in trials only.
    timings: Mapping[str, object] = field(default_factory=dict)
    # How many characters of thinking came with the answer and are left out of the text.
    thinking: int = 0


# One request to the address: the headers and the body go in, the status and the answer
# come back. Tests put a stand-in here, so they never talk to a model.
Post = Callable[[str, dict[str, str], bytes], tuple[int, bytes]]


def post_plainly(address: str, headers: dict[str, str], body: bytes) -> tuple[int, bytes]:
    """Send one request and return the status and the answer, also when it is an error."""
    request = urllib.request.Request(address, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=SECONDS_TO_WAIT) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as refused:
        return refused.code, refused.read()
    except (urllib.error.URLError, TimeoutError, ConnectionError) as failed:
        raise ModelError(f"The model did not answer: {type(failed).__name__}.") from None


def key_of(setting: Setting) -> str:
    """The key of the setting, read from the environment. Empty if no key is needed."""
    if not setting.key_variable:
        return ""
    key = os.environ.get(setting.key_variable, "").strip()
    if not key:
        raise ModelError(
            f"The setting names the environment variable {setting.key_variable} for the "
            "key, and it is empty."
        )
    return key


_THINKING = re.compile(r"<think>.*?</think>", re.DOTALL)
_START_OF_THINKING = "<think>"
_END_OF_THINKING = "</think>"


def without_thinking(text: str) -> str:
    """The answer without the part in which some models write their thinking down.

    Thinking stands between <think> and </think>. A model that runs out of room while it
    thinks leaves the block open: then nothing after <think> is an answer. And a server
    can give the start of the block to the model and hand on only its end: then nothing
    before </think> is an answer.
    """
    text = _THINKING.sub("", text)
    if _END_OF_THINKING in text:
        text = text.rsplit(_END_OF_THINKING, 1)[1]
    if _START_OF_THINKING in text:
        text = text.split(_START_OF_THINKING, 1)[0]
    return text.strip()


def ask(
    setting: Setting,
    messages: list[dict[str, str]],
    most_tokens: int,
    post: Post = post_plainly,
) -> Reply:
    """Ask the model one question and return its answer.

    `messages` is the conversation so far, each message with a "role" ("system", "user" or
    "assistant") and its "content". `most_tokens` is the most that the model may write.
    """
    key = key_of(setting)
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    asked = {
        "model": setting.model,
        "messages": messages,
        "temperature": 0,
        "seed": SEED,
        "max_tokens": most_tokens,
        "stream": False,
        **setting.extra,
    }
    started = time.monotonic()
    status, content = post(setting.address, headers, json.dumps(asked).encode("utf-8"))
    seconds = time.monotonic() - started

    def shown(raw: bytes) -> str:
        # An error is shown in part, and never with the key in it.
        text = raw[:300].decode("utf-8", errors="replace")
        return text.replace(key, "<the key>") if key else text

    if status != 200:
        raise NoUsableAnswer(f"The model answered with status {status}: {shown(content)}")
    try:
        answer = json.loads(content)
        choice = answer["choices"][0]
        text = choice["message"].get("content") or ""
        # Some servers keep the thinking of a model apart from its answer.
        apart = choice["message"].get("reasoning_content") or ""
        stopped_because = str(choice.get("finish_reason") or "")
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise NoUsableAnswer(
            f"The answer of the model has another form: {shown(content)}"
        ) from None
    if not isinstance(text, str) or not isinstance(apart, str):
        raise NoUsableAnswer("The answer of the model is not text.")
    kept = without_thinking(text)
    usage = answer.get("usage") if isinstance(answer, dict) else None
    usage = usage if isinstance(usage, dict) else {}
    timings = answer.get("timings") if isinstance(answer, dict) else None

    def count(name: str) -> int | None:
        value = usage.get(name)
        return value if isinstance(value, int) and not isinstance(value, bool) else None

    return Reply(
        text=kept,
        seconds=seconds,
        tokens_read=count("prompt_tokens"),
        tokens_written=count("completion_tokens"),
        stopped_because=stopped_because,
        timings=timings if isinstance(timings, dict) else {},
        thinking=len(apart.strip()) + len(text.strip()) - len(kept),
    )
