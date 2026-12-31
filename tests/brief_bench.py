"""What the test files of the weekly run share: stand-ins and paragraphs written by hand.

No model runs in a test and nothing reaches BigQuery. The figures come from the saved result
tables, and every paragraph here was written by hand.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from retail.brief import figures, words
from retail.reports.answers import Columns, Rows, from_csv

ROOT = Path(__file__).resolve().parents[1]

# A paragraph that the checks refuse for every week: it rounds a figure and gives advice.
WRONG = (
    "Last week the top tenth of the purchase model held 31% of the buyers, so the team should act."
)
# A paragraph that the checks refuse for its form alone.
TOO_SHORT = "Too short."


def filled_in(pattern: str, found: figures.Figures) -> str:
    """A sentence that the model is shown as a pattern, with the figures of a week in the
    place of its letters."""
    shown = {one.key: one.shown for one in found.for_the_model}
    said = pattern.split(" ")
    for place, word in enumerate(said):
        letter, mark = (word[:-1], word[-1]) if word[-1] in ".," else (word, "")
        if letter in words.LETTERS_OF_THE_PATTERN:
            said[place] = shown[words.LETTERS_OF_THE_PATTERN[letter]] + mark
    return " ".join(said)


def right_for(found: figures.Figures) -> str:
    """A paragraph that passes the checks of a week: the sentence about this week that the
    model is shown as a pattern, with the figures of the week."""
    return filled_in(words.PATTERN_OF_THIS_WEEK, found)


class Prepared:
    """Stands in for a model: gives the prepared texts one after the other.

    An entry that is an error is raised and not returned, as a server of a model does that
    sends nothing usable.
    """

    def __init__(self, *texts: str | Exception) -> None:
        self.texts = list(texts)
        self.calls: list[tuple[list[dict[str, str]], int]] = []

    def __call__(self, messages, most_tokens):
        self.calls.append(([dict(message) for message in messages], most_tokens))
        text = self.texts[len(self.calls) - 1]
        if isinstance(text, Exception):
            raise text
        return text


class Clock:
    """A clock that moves on by a fixed time whenever it is read."""

    def __init__(self, step: float = 7.4) -> None:
        self.now = 100.0
        self.step = step

    def __call__(self) -> float:
        self.now += self.step
        return self.now - self.step


def a_copy_of_the_saved_tables(root: Path) -> Path:
    """A folder that holds the saved copies of the tables that a brief reads, and no brief."""
    for table_set in dict.fromkeys(figures.TABLES.values()):
        shutil.copytree(ROOT / table_set.folder, root / table_set.folder)
    return root


def reader_of_saved_copies(root: Path = ROOT):
    """Stands in for BigQuery: reads a result table from its saved copy, the last row first."""

    def read(name: str) -> tuple[Columns, Rows]:
        text = (root / figures.TABLES[name].folder / f"{name}.csv").read_text(encoding="utf-8")
        names, rows = from_csv(text)
        return names, list(reversed(rows))

    return read
