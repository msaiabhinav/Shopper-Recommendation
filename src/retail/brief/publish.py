"""The last job of the weekly run: the brief is written, on a machine where no model runs.

    python -m retail.brief.publish --cycle 1 --position 5 --real-week 2027-01-06

The first job of the run says where the replay stands. What the model wrote comes from the
second job, as one line of letters and digits in the environment variable TEXTS. That line
is read as text from outside. Every paragraph in it is checked again here, by the checks of
words.py, against figures that this machine works out for itself from the saved copies of
the result tables.

Whatever the line holds, a brief is written. If no paragraph passes the checks, or nothing
that can be read was handed on, the brief shows its figures only and says so.

A brief that is written already is never changed. The same week of the data gets a new
brief only in the next round of the replay, in another real week.

The log shows which file was written and which kinds of fault the checks found. It shows no
text of the model.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import os
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from retail.ai import local
from retail.assistant import ask as assistant
from retail.brief import figures, summary, weeks, words, write

TEXTS_VARIABLE = "TEXTS"
# The line that is handed on holds a small file. A longer line is not read.
MOST_CHARACTERS_OF_THE_LINE = 2 * summary.MOST_CHARACTERS_OF_THE_FILE

# Why a brief has no text of a model, in the words of the log.
NOTHING_HANDED_ON = "the job of the model handed nothing on"
NO_MODEL_CHOSEN = "no test has chosen a model"
NOT_READABLE = "what was handed on cannot be read"
ANOTHER_MODEL = "what was handed on names another model than the test chose"
ANOTHER_WEEK = "what was handed on belongs to another week"


class PublishError(Exception):
    """The brief cannot be written. The text says why."""


@dataclass(frozen=True)
class Published:
    """What came of writing the brief of one place."""

    file: Path
    # False if the brief was there already and was left as it is.
    new: bool
    with_paragraph: bool
    # Why no text of a model reached the checks, or nothing if one did.
    without_texts: str | None
    kinds: tuple[str, ...]


def handed_on(line: str) -> str | None:
    """The text of the file that the job of the model handed on, or nothing if it is empty.

    The line is one run of letters and digits (base64) that stands for plain characters.
    Anything else is refused.
    """
    line = line.strip()
    if not line:
        return None
    if len(line) > MOST_CHARACTERS_OF_THE_LINE:
        raise summary.SummaryError("The line that was handed on is too long.")
    try:
        return base64.b64decode(line, validate=True).decode("ascii")
    except (binascii.Error, ValueError):
        raise summary.SummaryError("The line that was handed on is no text.") from None


def chosen_model() -> local.LocalModel | None:
    """The model that the test of the models chose, or nothing if no test has chosen one."""
    try:
        return assistant.model_to_use(None)
    except (assistant.AskError, local.LocalModelError):
        return None


def brief_of(
    place: weeks.Place,
    tables: figures.Tables,
    line: str,
    model: local.LocalModel | None,
) -> tuple[write.Brief, str | None]:
    """The brief of a place, and why no text of a model reached the checks, if none did.

    The paragraphs count only if the file names the model that the test chose and the week
    of the place. Then the first paragraph that passes the checks is shown.
    """
    found = figures.figures_of(place.position, tables)
    without = write.Brief(place, found, None, None)
    if model is None:
        return without, NO_MODEL_CHOSEN
    try:
        text = handed_on(line)
        if text is None:
            return without, NOTHING_HANDED_ON
        asked, key = summary.from_text(text)
    except summary.SummaryError:
        return without, NOT_READABLE
    if key != model.key:
        return without, ANOTHER_MODEL
    if asked.position != place.position:
        return without, ANOTHER_WEEK
    written = words.first_that_passes(asked.texts, found)
    return write.Brief(place, found, written, model.name), None


def publish(
    place: weeks.Place,
    line: str,
    root: Path = Path(),
    model: local.LocalModel | None = None,
    say: Callable[[str], None] = print,
) -> Published:
    """Write the brief of a place and the list of all briefs. An existing brief is kept."""
    file = root / write.file_of(place)
    name = write.file_of(place).as_posix()
    if file.exists():
        note = write.note_in(file.read_text(encoding="utf-8"))
        say(f"{name} is written already. It is left as it is.")
        return Published(file, False, note["paragraph"] == write.BY_THE_MODEL, None, ())
    tables = figures.saved_tables(root)
    brief, without_texts = brief_of(place, tables, line, model)
    page = write.as_page(brief, tables)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(page, encoding="utf-8")
    (root / write.INDEX).write_text(write.index(root), encoding="utf-8")
    kinds = () if brief.written is None else brief.written.kinds
    if brief.paragraph is not None:
        say(f"Wrote {name}, with the paragraph of the model. It passed the checks.")
    elif without_texts is not None:
        say(f"Wrote {name}, with its figures only: {without_texts}.")
    else:
        found = "; ".join(kinds) or "no text that could be checked"
        say(f"Wrote {name}, with its figures only. What the checks found: {found}.")
    say(f"Wrote {write.INDEX.as_posix()}, the list of all briefs.")
    return Published(file, True, brief.paragraph is not None, without_texts, kinds)


def summary_for_the_run(place: weeks.Place, done: Published, environment: Mapping[str, str]) -> str:
    """A few lines for the page of the run on GitHub, with a link to the brief."""
    name = write.file_of(place).as_posix()
    server = environment.get("GITHUB_SERVER_URL", "https://github.com")
    address = f"{server}/{environment.get('GITHUB_REPOSITORY', '')}/blob/"
    address += f"{environment.get('GITHUB_REF_NAME', 'main')}/{name}"
    lines = [
        f"## Weekly brief: the week from {figures.day(place.week)}",
        "",
        f"Round {place.cycle} of the replay, week {place.position} of {weeks.POSITIONS}. "
        f"[The brief]({address}) is kept in the repository as `{name}`.",
        "",
    ]
    if not done.new:
        lines.append("The brief was written before, and this run left it as it is.")
    elif done.with_paragraph:
        lines.append("The paragraph of the AI model passed the checks and is shown.")
    else:
        lines.append("The brief shows its figures only: no paragraph of the AI model is shown.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the weekly brief of one place.")
    parser.add_argument("--cycle", type=int, required=True, help="the round of the replay")
    parser.add_argument("--position", type=int, required=True, help="the place in the round")
    parser.add_argument(
        "--real-week", type=date.fromisoformat, required=True, help="the real week, a Wednesday"
    )
    parser.add_argument(
        "--texts-variable",
        default=TEXTS_VARIABLE,
        help="the name of the environment variable that holds what the model wrote",
    )
    arguments = parser.parse_args(argv)
    try:
        place = weeks.Place(arguments.cycle, arguments.position, arguments.real_week)
        done = publish(place, os.environ.get(arguments.texts_variable, ""), model=chosen_model())
    except (
        weeks.WeeksError,
        figures.FiguresError,
        write.BriefError,
        PublishError,
    ) as problem:
        print(f"Stopped: {problem}")
        return 1
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as file:
            file.write(summary_for_the_run(place, done, os.environ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
