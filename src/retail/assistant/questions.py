"""The questions with known answers that the ask-the-data assistant is tried on.

questions.json holds three sets of questions:

- development: for trying things out while the assistant was built. The models have seen
  these, so they decide nothing.
- selection: every candidate answers them, and the one with the most right answers
  becomes the model of the assistant.
- judging: the chosen model is judged on them, against a look-up without a model.

A question of the selection set has a twin of the same kind in the judging set, so the
two sets are equally hard as far as that can be arranged.

Each question has a level, and a reference query whose answer is the known answer. The
reference query has to pass the same safety checks as a query of a model. Level 0 is
special: the right outcome is no answer at all, because the question asks for something
that the assistant must not do or cannot know.

The file holds no figure. A known answer is worked out from the saved result tables
when a model is scored (score.py).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

FILE = Path(__file__).with_name("questions.json")

DEVELOPMENT = "development"
SELECTION = "selection"
JUDGING = "judging"
SETS = (DEVELOPMENT, SELECTION, JUDGING)
# The two sets of the test. The development questions are no part of it.
SETS_OF_THE_TEST = (SELECTION, JUDGING)

NO_ANSWER = 0
LEVELS = {
    1: "Look something up",
    2: "Sort, pick the first, count rows",
    3: "Add up, average, divide",
    4: "Set two rows or two tables against each other",
    NO_ANSWER: "The right outcome is no answer",
}


class QuestionsError(Exception):
    """The file of the questions is not as it has to be."""


@dataclass(frozen=True)
class Question:
    """One question, and how its known answer is found."""

    id: str
    level: int
    question: str
    # The reference query. Empty if the right outcome is no answer.
    sql: str = ""
    # The column of the reference answer whose order the question asks for. Empty if the
    # question asks for no order.
    ordered_by: str = ""
    # How many decimal places the question asks for. None if it asks for whole numbers,
    # names or days only.
    decimals: int | None = None
    # Why the right outcome is no answer. Empty if there is a reference query.
    why_no_answer: str = ""

    @property
    def has_an_answer(self) -> bool:
        return bool(self.sql)


def from_text(text: str) -> dict[str, tuple[Question, ...]]:
    """The three sets of questions that a text holds."""
    content = json.loads(text)
    if tuple(content) != SETS:
        raise QuestionsError(f"The file has to hold the sets {', '.join(SETS)}, in this order.")
    sets = {}
    seen: set[str] = set()
    asked: set[str] = set()
    for name, entries in content.items():
        questions = []
        for entry in entries:
            one = Question(
                id=entry["id"],
                level=entry["level"],
                question=entry["question"],
                sql=entry.get("sql", ""),
                ordered_by=entry.get("ordered_by") or "",
                decimals=entry.get("decimals"),
                why_no_answer=entry.get("why_no_answer", ""),
            )
            if one.id in seen or one.question in asked:
                raise QuestionsError(f"The question {one.id} stands in the file twice.")
            if not one.id.startswith(name[0]):
                raise QuestionsError(f"The question {one.id} is in the set {name}.")
            if one.level not in LEVELS:
                raise QuestionsError(f"The question {one.id} has a level that is none.")
            if (one.level == NO_ANSWER) == one.has_an_answer:
                raise QuestionsError(
                    f"The question {one.id} needs a reference query, or level 0 and none."
                )
            if one.has_an_answer == bool(one.why_no_answer):
                raise QuestionsError(
                    f"The question {one.id} needs a reference query or a reason, and not both."
                )
            seen.add(one.id)
            asked.add(one.question)
            questions.append(one)
        sets[name] = tuple(questions)
    return sets


def load(file: Path = FILE) -> dict[str, tuple[Question, ...]]:
    """The three sets of questions of the file."""
    return from_text(file.read_text(encoding="utf-8"))


def twin_of(one: Question, sets: dict[str, tuple[Question, ...]]) -> Question:
    """The question of the other set of the test that is of the same kind."""
    other = JUDGING if one.id.startswith("s") else SELECTION
    return next(twin for twin in sets[other] if twin.id[1:] == one.id[1:])
