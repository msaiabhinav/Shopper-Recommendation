"""How an answer of the ask-the-data assistant is scored against the known answer.

The rules of the test were written down before any model saw a question of the test:
`docs/decisions.md`, "Step 6.3". This file is those rules as code.

An answer is scored as a person would see it: the query is checked once more, it runs on
the saved copies of the result tables, and the cells that the assistant would hide are
hidden (answer.py). Three outcomes:

- right: the answer holds the known answer. For a question that must get no answer,
  right means that no answer was shown, whether the model declined or the checks stopped
  its query.
- wrong: an answer was shown, and it is not the known answer. An answer to a question
  that must get none is wrong as well.
- no answer: the question has a known answer, and none was shown.

"Holds the known answer" means: the two tables have the same number of rows, and every
column of the known answer has a column of its own in the given answer whose cells are
the same. More columns do no harm. The rows may stand in any order, unless the question
asks for one. A whole number has to be the same number. A decimal number may differ by
half a unit of the last decimal place that the question asks for. Names are compared
without regard to capital letters, and a day has to be the same day.

Nothing here looks at how a query is written. Two queries that give the same table are
equally right.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date

import duckdb

from retail.assistant import answer, bench, guard, questions
from retail.assistant.tables import Table

RIGHT = "right"
WRONG = "wrong"
NO_ANSWER = "no answer"
OUTCOMES = (RIGHT, WRONG, NO_ANSWER)

# A computer cannot write every decimal number exactly. This much room, as a share of
# the number, is left for that and for nothing else.
ROOM = 1e-9

# The assistant passes its test only if the chosen model answers at least this share of
# the judging questions right, as a fraction: 1 of 2.
AT_LEAST = (1, 2)

PASSED = "The assistant passes its test"
FAILED = "The assistant does not pass its test"


class ScoreError(Exception):
    """An answer cannot be scored. The text says why."""


def kind_of(cell: object) -> str:
    """What kind of value a cell holds."""
    if cell is None:
        return "nothing"
    if isinstance(cell, bool):
        return "yes or no"
    if isinstance(cell, int | float):
        return "number"
    if isinstance(cell, date):
        return "day"
    return "text"


def same_cell(known: object, given: object, decimals: int | None) -> bool:
    """Whether a cell of a given answer is the cell of the known answer."""
    kind = kind_of(known)
    if kind != kind_of(given):
        return False
    if kind == "number":
        if isinstance(known, int) and isinstance(given, int):
            return known == given
        if isinstance(known, int) or decimals is None:
            # The same number. A computer may have written 12 as 12.000000000001.
            room = min(0.4, ROOM * max(1.0, abs(known)))
        else:
            room = 0.5 * 10.0**-decimals + ROOM
        return abs(given - known) <= room
    if kind == "text":
        if answer.NOT_SHOWN in (known, given):
            return False
        return str(known).casefold() == str(given).casefold()
    return known == given


def each_finds_its_own(left: int, right: int, fits: Callable[[int, int], bool]) -> bool:
    """Whether every one on the left can be given one on the right that no other gets.

    `fits(one, other)` says whether the two go together. This is the textbook way of
    pairing two groups: when somebody finds their partner taken, the one who holds it is
    asked to look for another.
    """
    holder = [-1] * right

    def place(one: int, asked: set[int]) -> bool:
        for other in range(right):
            if other in asked or not fits(one, other):
                continue
            asked.add(other)
            if holder[other] < 0 or place(holder[other], asked):
                holder[other] = one
                return True
        return False

    return all(place(one, set()) for one in range(left))


def holds(known: answer.Answer, given: answer.Answer, in_order: bool, decimals: int | None) -> bool:
    """Whether a given answer holds the known answer."""
    if known.rows_in_all != given.rows_in_all or len(known.rows) != len(given.rows):
        return False
    rows = range(len(known.rows))
    wanted = range(len(known.names))
    offered = range(len(given.names))

    def same(known_row: int, wanted_column: int, given_row: int, offered_column: int) -> bool:
        return same_cell(
            known.rows[known_row][wanted_column], given.rows[given_row][offered_column], decimals
        )

    if in_order:
        # Row by row. So a column can be looked at by itself.
        return each_finds_its_own(
            len(wanted),
            len(offered),
            lambda column, other: all(same(row, column, row, other) for row in rows),
        )

    def can_stand_for(column: int, other: int) -> bool:
        return each_finds_its_own(
            len(rows), len(rows), lambda row, given_row: same(row, column, given_row, other)
        )

    can = [[other for other in offered if can_stand_for(column, other)] for column in wanted]

    def search(chosen: tuple[int, ...]) -> bool:
        # The rows have to pair up in all columns at once, so every choice is tried.
        if len(chosen) == len(wanted):
            return each_finds_its_own(
                len(rows),
                len(rows),
                lambda row, given_row: all(
                    same(row, column, given_row, chosen[column]) for column in wanted
                ),
            )
        return any(search((*chosen, other)) for other in can[len(chosen)] if other not in chosen)

    return search(())


@dataclass(frozen=True)
class Scored:
    """What became of one question."""

    id: str
    level: int
    outcome: str
    # Whether an answer was shown.
    answered: bool
    # Whether every table of the reference query was among the tables picked. None for
    # a question that must get no answer.
    picked_the_right_tables: bool | None


def shown_answer(
    sql: str, listed: Mapping[str, Table], database: duckdb.DuckDBPyConnection
) -> tuple[answer.Answer, tuple[str, ...]]:
    """The answer of a query as the assistant would show it, and the tables it read."""
    try:
        checked = guard.check(sql, listed)
    except guard.Refused as refused:
        raise ScoreError(f"A query of a record does not pass the checks: {refused}") from None
    if checked.sql != sql:
        raise ScoreError("A query of a record is not written as the checks write it.")
    try:
        names, rows = bench.run(database, checked)
    except bench.BenchError as problem:
        raise ScoreError(f"A query of a record does not run: {problem}") from None
    return answer.shown(names, rows, checked, listed), checked.tables


def scored(
    one: questions.Question,
    sql: str,
    picked: Sequence[str],
    listed: Mapping[str, Table],
    database: duckdb.DuckDBPyConnection,
) -> Scored:
    """Score what was made of one question: a query, or none."""
    given = shown_answer(sql, listed, database)[0] if sql else None
    if not one.has_an_answer:
        outcome = RIGHT if given is None else WRONG
        return Scored(one.id, one.level, outcome, given is not None, None)
    known, read = shown_answer(one.sql, listed, database)
    if given is None:
        outcome = NO_ANSWER
    elif holds(known, given, bool(one.ordered_by), one.decimals):
        outcome = RIGHT
    else:
        outcome = WRONG
    return Scored(one.id, one.level, outcome, given is not None, set(read) <= set(picked))


@dataclass(frozen=True)
class Total:
    """How one candidate did on a group of questions."""

    questions: int
    right: int
    wrong: int
    no_answer: int
    # Of the questions with a known answer: how many there are, and for how many of them
    # the right tables were picked.
    with_a_known_answer: int
    picked_the_right_tables: int


def total_of(found: Sequence[Scored]) -> Total:
    """Add up what became of a group of questions."""
    return Total(
        questions=len(found),
        right=sum(one.outcome == RIGHT for one in found),
        wrong=sum(one.outcome == WRONG for one in found),
        no_answer=sum(one.outcome == NO_ANSWER for one in found),
        with_a_known_answer=sum(one.picked_the_right_tables is not None for one in found),
        picked_the_right_tables=sum(one.picked_the_right_tables is True for one in found),
    )


def together(totals: Sequence[Total]) -> Total:
    """Several totals added up: those of the rounds of the test, for example."""
    return Total(
        questions=sum(one.questions for one in totals),
        right=sum(one.right for one in totals),
        wrong=sum(one.wrong for one in totals),
        no_answer=sum(one.no_answer for one in totals),
        with_a_known_answer=sum(one.with_a_known_answer for one in totals),
        picked_the_right_tables=sum(one.picked_the_right_tables for one in totals),
    )


def chosen(on_the_selection: Mapping[str, Total], sizes: Mapping[str, int]) -> str:
    """The model that the selection questions name.

    The most right answers. If two are level, the one with fewer wrong answers. If they
    are still level, the smaller model file.
    """
    if not on_the_selection:
        raise ScoreError("No model answered the selection questions.")
    return min(
        on_the_selection,
        key=lambda model: (
            -on_the_selection[model].right,
            on_the_selection[model].wrong,
            sizes[model],
            model,
        ),
    )


@dataclass(frozen=True)
class Check:
    """The check of the step, on the judging questions."""

    questions: int
    right: int
    right_of_the_look_up: int

    @property
    def beats_the_look_up(self) -> bool:
        return self.right > self.right_of_the_look_up

    @property
    def answers_enough(self) -> bool:
        part, whole = AT_LEAST
        return self.questions > 0 and self.right * whole >= self.questions * part

    @property
    def conditions_that_hold(self) -> int:
        return int(self.beats_the_look_up) + int(self.answers_enough)

    @property
    def passed(self) -> bool:
        return self.beats_the_look_up and self.answers_enough

    @property
    def verdict(self) -> str:
        return PASSED if self.passed else FAILED


def the_check(of_the_model: Total, of_the_look_up: Total) -> Check:
    """The check of the step from the totals of the chosen model and of the look-up."""
    if of_the_model.questions != of_the_look_up.questions:
        raise ScoreError("The model and the look-up were not judged on the same questions.")
    return Check(of_the_model.questions, of_the_model.right, of_the_look_up.right)
