"""A look-up without a model: the simple way that the assistant has to beat.

Somebody who has no assistant looks for the table whose description fits the question,
and reads it. This file does the same, in the plainest way: it counts the words that a
question shares with the line of each table, and shows the table with the most. A word
that stands in the lines of many tables counts for little, and a word that stands in
few counts for much.

The look-up reads the same lines that a model picks from (prompt.line_of), so the two
start from the same description of the tables. It shows the best table whole. It never
declines: if any table shares a word with the question, a table is shown.

Its answer is scored by the same rule as the answer of a model (score.py). So it is
right where the known answer is a whole table, and it is wrong where a question must
get no answer.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping

from retail.assistant import prompt
from retail.assistant.tables import SCHEMA, Table

WORD = re.compile(r"[a-z0-9]+")
# A model may pick this many tables, and so may the look-up. It shows the first.
MOST_PICKED = prompt.MOST_PICKED


def words_of(text: str) -> frozenset[str]:
    """The words of a text, in small letters. A plural "s" is taken off."""
    found = set()
    for word in WORD.findall(text.lower().replace("_", " ")):
        found.add(word[:-1] if len(word) > 3 and word.endswith("s") else word)
    return frozenset(found)


def weights_of(listed: Mapping[str, Table]) -> tuple[dict[str, frozenset[str]], dict[str, int]]:
    """The words of the line of every table, and what a word counts for.

    A word counts for the logarithm of "all tables divided by the tables that have it",
    in thousandths and as a whole number. So a word of every table counts for nothing,
    and sums of weights are whole numbers, which add up the same in any order.
    """
    lines = {name: words_of(prompt.line_of(table)) for name, table in listed.items()}
    tables_with: dict[str, int] = {}
    for words in lines.values():
        for word in words:
            tables_with[word] = tables_with.get(word, 0) + 1
    weights = {
        word: round(1000 * math.log(len(lines) / number)) for word, number in tables_with.items()
    }
    return lines, weights


def picked(question: str, listed: Mapping[str, Table]) -> tuple[str, ...]:
    """The tables whose lines share the most with the question, the best first.

    Tables that are level stay in the order of the list. A table that shares no word
    that counts is not picked.
    """
    lines, weights = weights_of(listed)
    asked = words_of(question)
    points = {name: sum(weights[word] for word in asked & words) for name, words in lines.items()}
    best = sorted((name for name in listed if points[name] > 0), key=lambda name: -points[name])
    return tuple(best[:MOST_PICKED])


def query_of(question: str, listed: Mapping[str, Table]) -> tuple[tuple[str, ...], str]:
    """What the look-up makes of a question: the tables it picked, and its query."""
    found = picked(question, listed)
    return found, f"SELECT * FROM {SCHEMA}.{found[0]}" if found else ""
