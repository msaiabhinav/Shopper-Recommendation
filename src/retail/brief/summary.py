"""The opening paragraph of a brief, written by an AI model on a machine that holds no key.

    python -m retail.brief.summary --position 5 --folder "$RUNNER_TEMP/model" --out texts.json

This is the one part of a brief that a model writes. The machine on which it runs has no
key for BigQuery and no right to change the repository, and it needs neither: the figures
of the week come from the copies of the result tables that are saved in the repository.

The model is shown those figures (words.py) and writes a paragraph. Code checks it here,
and if it fails, the model is told why and writes once more. There is no third try.

What comes out is a small file with what the model wrote: one paragraph, or two if the
first was refused. **The file decides nothing.** The job that writes the brief (publish.py)
reads it as text from outside and checks every paragraph again, on a machine where no
model runs.

The log shows how long the model took and which kinds of fault the checks found. It shows
no text of the model.
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from retail.ai import local, setting
from retail.assistant import ask as assistant
from retail.brief import figures, weeks, words

# How much of a text of the model is kept. A paragraph of 80 words has about 500 characters,
# so a text that is cut here was far too long to pass in any case.
MOST_CHARACTERS = 1500
# The file that is handed on is small. A larger one is not read. Two texts of the greatest
# length fit into it whatever they hold: a character that is not plain is written as up to
# twelve plain ones.
MOST_CHARACTERS_OF_THE_FILE = 40_000
PARTS_OF_THE_FILE = ("brief_texts", "model", "position", "texts", "no_reply", "seconds")

Clock = Callable[[], float]


class SummaryError(Exception):
    """The texts of a model cannot be read. The text says why."""


@dataclass(frozen=True)
class Asked:
    """What came of asking the model for the paragraph of one week.

    texts holds what the model wrote, in order: one paragraph, or two if the checks refused
    the first. no_reply says that the server of the model sent no answer that can be used.
    """

    position: int
    texts: tuple[str, ...]
    seconds: int
    no_reply: bool = False

    def __post_init__(self) -> None:
        if not 1 <= self.position <= weeks.POSITIONS:
            raise SummaryError(f"The replay has no place {self.position}.")
        if len(self.texts) > words.TRIES:
            raise SummaryError("A model writes a paragraph at most twice.")
        if any(len(text) > MOST_CHARACTERS for text in self.texts):
            raise SummaryError("A text of the model is longer than what is kept of one.")


def kept(text: str) -> str:
    """A text of the model as it is kept and checked: without the space around it, and cut."""
    return words.tidy(words.tidy(text)[:MOST_CHARACTERS])


def asked_for(
    position: int,
    tables: figures.Tables,
    ask: words.Asker,
    say: Callable[[str], None] = print,
    clock: Clock = time.monotonic,
) -> Asked:
    """Ask the model for the paragraph of one week, check it, and ask once more if it fails.

    Every text is checked in the form in which it is kept, so the job that writes the brief
    checks the very same characters.
    """
    found = figures.figures_of(position, tables)
    texts: list[str] = []

    def keeping(messages: words.Messages, most_tokens: int) -> str:
        texts.append(kept(ask(messages, most_tokens)))
        return texts[-1]

    started = clock()
    no_reply = False
    try:
        written = words.write(found, keeping)
    except setting.NoUsableAnswer:
        no_reply = True
        say(f"Place {position}: the model gave no answer that can be used.")
    else:
        for number, one in enumerate(written.tries, start=1):
            if one.problems:
                kinds = "; ".join(dict.fromkeys(problem.kind for problem in one.problems))
                say(f"Place {position}: paragraph {number} did not pass the checks: {kinds}.")
            else:
                say(f"Place {position}: paragraph {number} passed the checks.")
    return Asked(position, tuple(texts), round(clock() - started), no_reply)


def as_text(asked: Asked, model: str) -> str:
    """What the model wrote for one week, as the text of the file that is handed on."""
    content = {
        "brief_texts": 1,
        "model": model,
        "position": asked.position,
        "texts": list(asked.texts),
        "no_reply": asked.no_reply,
        "seconds": asked.seconds,
    }
    return json.dumps(content, ensure_ascii=True, indent=1) + "\n"


def texts_of(value: object) -> tuple[str, ...]:
    """The paragraphs of a file or of a record. Stops if the value is anything else."""
    if not isinstance(value, list) or len(value) > words.TRIES:
        raise SummaryError("more paragraphs than a model may write")
    if not all(isinstance(text, str) and len(text) <= MOST_CHARACTERS for text in value):
        raise SummaryError("a paragraph that is no text, or is longer than what is kept")
    return tuple(value)


def whole_number(value: object, what: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise SummaryError(f"a {what} that is no whole number")
    return value


def from_content(content: Mapping[str, object]) -> Asked:
    """What a file or a record says that the model wrote, read as text from outside."""
    if not isinstance(content.get("no_reply"), bool):
        raise SummaryError("no word on whether the model replied")
    return Asked(
        position=whole_number(content.get("position"), "place"),
        texts=texts_of(content.get("texts")),
        seconds=whole_number(content.get("seconds"), "time"),
        no_reply=bool(content["no_reply"]),
    )


def from_text(text: str) -> tuple[Asked, str]:
    """What the handed-on file holds, and the model that it names.

    The file comes from a machine on which a model ran. So it is read as text from outside:
    every part has to have the form that as_text gives it. The paragraphs are not judged
    here. The checks of words.py judge them once more where the brief is written.
    """
    try:
        if len(text) > MOST_CHARACTERS_OF_THE_FILE:
            raise SummaryError("a file that is too long")
        content = json.loads(text)
        if not isinstance(content, dict) or content.get("brief_texts") != 1:
            raise SummaryError("another kind of file")
        if sorted(content) != sorted(PARTS_OF_THE_FILE):
            raise SummaryError("other parts than the file of a brief has")
        model = content["model"]
        if not isinstance(model, str) or model not in {one.key for one in local.MODELS}:
            raise SummaryError("a model that the project does not know")
        return from_content(content), model
    except (ValueError, RecursionError, SummaryError) as problem:
        said = assistant.plain_text(str(problem), 200)
        raise SummaryError(f"The texts of the model cannot be read: {said}") from None


def positions_of(values: Sequence[int]) -> tuple[int, ...]:
    """The places that were asked for, each once and in order."""
    places = tuple(dict.fromkeys(values))
    for place in places:
        if not 1 <= place <= weeks.POSITIONS:
            raise SummaryError(f"The replay has no place {place}.")
    return places


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Let an AI model write the opening paragraph of one weekly brief."
    )
    parser.add_argument(
        "--position", type=int, required=True, help="the place of the replay, from 1 on"
    )
    parser.add_argument(
        "--model",
        help="one of the models of retail.ai.local. Left out: the one that the test chose",
    )
    parser.add_argument("--folder", type=Path, required=True, help="where the model is kept")
    parser.add_argument("--out", type=Path, required=True, help="where to write the texts")
    arguments = parser.parse_args(argv)

    (position,) = positions_of([arguments.position])
    tables = figures.saved_tables()
    model = assistant.model_to_use(arguments.model)
    started = time.monotonic()
    with local.start(model, arguments.folder) as server:
        asked = asked_for(
            position, tables, assistant.asker_of(local.setting_of(model, server.port))
        )
    arguments.out.write_text(as_text(asked, model.key), encoding="ascii")
    print(f"The model wrote {len(asked.texts)} times for place {position}.")
    print(f"Done after {time.monotonic() - started:.0f} s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
