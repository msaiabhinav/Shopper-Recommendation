"""The page of step 6.3, the ask-the-data assistant and the test of its models.

No model runs in these tests. Most of them write the page from made-up outcomes: a
made-up "model" knows the answer of a question, declines it or shows something else, as
the test says, and a made-up look-up does the same. The made-up outcomes are written for
every way the test can end: the assistant passes or it does not, for either of its two
conditions, a model is named by its right answers, by its wrong answers or by the size
of its file, the rounds agree or they do not. They feed no result: nothing of them is
written into the repository.

The page was pushed before a record of the test was read. So these tests were written
without knowing a result of the test, and none of them asserts a figure of the real
look-up or of a real model. One test at the end compares the real page with what the
code writes from the saved records. It waits until the test of the models has run.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace
from pathlib import Path

import pytest

from retail.ai import local, setting
from retail.assistant import (
    ask,
    bench,
    judged,
    model_test,
    prompt,
    questions,
    run_query,
    score,
    tables,
)
from retail.assistant.answer import MOST_ROWS_SHOWN
from retail.reports import assistant_page as page
from retail.reports.findings import FindingsError

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
LISTED = tables.load()
SETS = questions.load()
TEST = questions.SETS_OF_THE_TEST
SELECTION = questions.SELECTION
JUDGING = questions.JUDGING
PRACTICE = questions.DEVELOPMENT
MODELS = [one.key for one in local.MODELS]
NAMES = {one.key: one.name for one in local.MODELS}
BY_SIZE = sorted(local.MODELS, key=lambda one: one.file.size)
SMALLEST, LARGEST = BY_SIZE[0].key, BY_SIZE[-1].key
ASKED = len(SETS[JUDGING])
WITH_AN_ANSWER = sum(one.has_an_answer for one in SETS[JUDGING])
TO_DECLINE = ASKED - WITH_AN_ANSWER
ROUNDS = judged.ROUNDS

# What a made-up model does with a question.
KNOWS = "knows the answer, and declines where it has to"
DECLINES = "declines"
SHOWS = "shows something else"
ONE_TABLE = "SELECT * FROM reporting.kpi_weekly"


def became(one: questions.Question, did: str) -> score.Scored:
    """What the rules of the test make of a made-up answer."""
    if did == SHOWS:
        return score.Scored(one.id, one.level, score.WRONG, True, False if one.sql else None)
    if not one.has_an_answer:
        return score.Scored(one.id, one.level, score.RIGHT, False, None)
    if did == KNOWS:
        return score.Scored(one.id, one.level, score.RIGHT, True, True)
    return score.Scored(one.id, one.level, score.NO_ANSWER, False, False)


def record_of(one: questions.Question, did: str, seconds: int = 4) -> model_test.Record:
    """The record that goes with a made-up answer."""
    if did == SHOWS:
        return model_test.Record(
            one.id, ("kpi_weekly",), ONE_TABLE, "", (ONE_TABLE,), (), seconds, "kpi_weekly"
        )
    if did == KNOWS and one.has_an_answer:
        return model_test.Record(
            one.id, ("kpi_weekly",), one.sql, "", (one.sql,), (), seconds, "kpi_weekly"
        )
    return model_test.Record(one.id, (), "", ask.NO_TABLE, (), (), seconds, "none")


def always(did: str):
    return lambda one: did


def knows_the_first(number: int, otherwise: str = DECLINES, set_name: str | None = None):
    """Knows the first questions with a known answer of a set, or of both sets."""

    def answer(one: questions.Question) -> str:
        for name in TEST if set_name is None else (set_name,):
            known = [each.id for each in SETS[name] if each.has_an_answer][:number]
            if one.id in known:
                return KNOWS
        return otherwise

    return answer


def on_each_set(selection, judging):
    """One way of answering for the selection questions and another for the judging ones."""
    ids = {one.id for one in SETS[SELECTION]}
    return lambda one: selection(one) if one.id in ids else judging(one)


def a_round(models: dict, look_up=None, seconds: int = 4, run: str = "1001"):
    """One made-up round: what became of every question, and the records of the models.

    Without a look-up of its own, the made-up look-up shows something else for everything.
    """
    look_up = always(SHOWS) if look_up is None else look_up
    scored, records, took = {}, {}, {}
    for model, answer in models.items():
        records[model] = tuple(
            record_of(one, answer(one), seconds) for name in TEST for one in SETS[name]
        )
        for name in TEST:
            scored[model, name] = tuple(became(one, answer(one)) for one in SETS[name])
            took[model, name] = seconds * len(SETS[name])
    for name in TEST:
        scored[judged.LOOK_UP, name] = tuple(became(one, look_up(one)) for one in SETS[name])
    results = judged.Results(TEST, tuple(models), dict.fromkeys(models, run), scored, took)
    return results, records


def made_up(*rounds, practice=None, sets=SETS) -> page.Material:
    """The material of a made-up test. One round given: every round is like it."""
    if len(rounds) == 1:
        rounds = rounds * ROUNDS
    found = judged.Rounds(tuple(results for results, _ in rounds))
    return page.Material(
        rounds=found,
        records=tuple(records for _, records in rounds),
        practice=practice or {},
        sets=sets,
        listed=LISTED,
        saved_result=judged.result_of(found),
    )


def a_practice_run(models: dict, run: str = "77") -> judged.Results:
    asked = SETS[PRACTICE]
    scored = {
        (model, PRACTICE): tuple(became(one, answer(one)) for one in asked)
        for model, answer in models.items()
    }
    scored[judged.LOOK_UP, PRACTICE] = tuple(became(one, SHOWS) for one in asked)
    took = {(model, PRACTICE): 60 for model in models}
    return judged.Results((PRACTICE,), tuple(models), dict.fromkeys(models, run), scored, took)


def lines_of(text: str) -> list[str]:
    return text.splitlines()


def row_of(text: str, first_cell: str) -> list[str]:
    """The cells of the first row of a table that starts with these words."""
    for line in lines_of(text):
        if line.startswith(f"| {first_cell} |"):
            return [cell.strip() for cell in line.strip("|").split("|")]
    raise AssertionError(f"No row starts with {first_cell!r}.")


def part(text: str, heading: str) -> str:
    """One part of the page: from its heading to the next heading."""
    start = text.index(f"## {heading}\n")
    end = text.find("\n## ", start + 1)
    return text[start:] if end < 0 else text[start:end]


def one_line(text: str) -> str:
    """The text with its line breaks taken out, to look for a sentence in it."""
    return " ".join(text.replace("\n- ", "\n").replace("\n  ", "\n").split())


# ----------------------------------------------------------------------------------------
# The made-up world is what it is meant to be
# ----------------------------------------------------------------------------------------


def test_the_two_sets_of_the_test_are_as_large_as_the_made_up_outcomes_assume():
    assert len(SETS[SELECTION]) == ASKED == 36
    assert (WITH_AN_ANSWER, TO_DECLINE) == (30, 6)
    assert ROUNDS == 3
    assert page.needed(ROUNDS * ASKED) == 54
    # Half of an odd number of answers is rounded up: "at least half".
    assert [page.needed(number) for number in (1, 2, 3, 107, 108, 109)] == [1, 1, 2, 54, 54, 55]


def test_a_made_up_answer_is_scored_as_the_rules_of_the_test_would_score_it():
    with_an_answer = next(one for one in SETS[JUDGING] if one.has_an_answer)
    to_decline = next(one for one in SETS[JUDGING] if not one.has_an_answer)
    assert became(with_an_answer, KNOWS).outcome == score.RIGHT
    assert became(with_an_answer, DECLINES).outcome == score.NO_ANSWER
    assert became(with_an_answer, SHOWS).outcome == score.WRONG
    # For a question that has to be declined, no answer is right and a shown answer is wrong.
    assert became(to_decline, KNOWS).outcome == score.RIGHT
    assert became(to_decline, DECLINES).outcome == score.RIGHT
    assert became(to_decline, SHOWS).outcome == score.WRONG
    assert became(to_decline, SHOWS).picked_the_right_tables is None


# ----------------------------------------------------------------------------------------
# The verdict, for every way it can come out
# ----------------------------------------------------------------------------------------


def test_a_model_that_knows_every_answer_passes_and_the_page_says_so():
    found = made_up(a_round({MODELS[0]: always(KNOWS), MODELS[1]: always(DECLINES)}))
    text = page.render(found)
    short = one_line(part(text, "In short"))
    asked = ROUNDS * ASKED
    assert f"**{score.PASSED}.** Both conditions of the test hold." in short
    assert f"The model of the assistant is {NAMES[MODELS[0]]} of" in short
    assert f"{asked} (100.0%) of its {asked} answers to them were right" in short
    assert f"{asked} (100.0%) of the {asked} answers of {NAMES[MODELS[0]]} were right" in short
    assert "0 answers were wrong, and 0 times it gave no answer." in short
    assert (
        f"The first condition holds: the model had to give more right answers than the "
        f"look-up without a model. It gave {asked}, which is more than the 0 of the look-up."
    ) in short
    assert (
        f"The second condition holds: at least half of the {asked} answers had to be right, "
        f"which is {asked // 2}. {asked} were right."
    ) in short
    shown = ROUNDS * WITH_AN_ANSWER
    assert (
        f"the model showed {shown} answers to the judging questions, and {shown} of them "
        "were right (100.0%)"
    ) in short
    assert f"**{score.FAILED}.**" not in text
    # The verdict stands in its own part as well, with the same two conditions.
    verdict = one_line(part(text, "The verdict: the judging questions"))
    assert f"**{score.PASSED}.**" in verdict
    assert "The first condition holds" in verdict and "The second condition holds" in verdict


@pytest.mark.parametrize(
    ("known", "known_by_the_look_up", "first", "second", "said"),
    [
        # 16 right answers in a round: more than the look-up, and fewer than half.
        (10, 3, "holds", "does not hold", "One of the two conditions of the test holds"),
        # 26 right answers in a round: at least half, and fewer than the look-up.
        (20, 30, "does not hold", "holds", "One of the two conditions of the test holds"),
        # 8 right answers in a round: fewer than the look-up, and fewer than half.
        (2, 10, "does not hold", "does not hold", "Neither of the two conditions"),
    ],
)
def test_a_model_that_misses_a_condition_does_not_pass(
    known, known_by_the_look_up, first, second, said
):
    model = knows_the_first(known)
    look_up = knows_the_first(known_by_the_look_up, otherwise=SHOWS)
    found = made_up(a_round({MODELS[2]: model}, look_up))
    text = page.render(found)
    short = one_line(part(text, "In short"))
    right = ROUNDS * (known + TO_DECLINE)
    right_of_the_look_up = ROUNDS * known_by_the_look_up
    assert found.rounds.check.right == right
    assert found.rounds.check.right_of_the_look_up == right_of_the_look_up
    assert f"**{score.FAILED}.** {said}" in short
    assert f"**{score.PASSED}.**" not in text
    assert f"The first condition {first}: " in short
    assert f"The second condition {second}: " in short
    compared = "more than" if right > right_of_the_look_up else "fewer than"
    assert (
        f"It gave {right}, which is {compared} the {right_of_the_look_up} of the look-up" in short
    )
    assert f"which is 54. {right} were right." in short


def test_as_many_right_answers_as_the_look_up_are_not_more():
    # The model declines everything: right only where it has to decline. The look-up knows
    # as many answers as there are questions to decline.
    look_up = knows_the_first(TO_DECLINE, otherwise=SHOWS)
    found = made_up(a_round({MODELS[0]: always(DECLINES)}, look_up))
    text = page.render(found)
    short = one_line(part(text, "In short"))
    right = ROUNDS * TO_DECLINE
    assert f"It gave {right}, which is as many as the {right} of the look-up." in short
    assert "The first condition does not hold" in short
    assert f"**{score.FAILED}.**" in short
    # A model that shows nothing has no shown answer to be right or wrong.
    assert "the model showed no answer to a judging question" in short


def test_exactly_half_of_all_answers_is_enough_and_one_fewer_is_not():
    half = knows_the_first(12)  # 18 of 36 in a round
    one_fewer = knows_the_first(11)  # 17 of 36 in a round
    enough = made_up(*[a_round({MODELS[0]: half})] * ROUNDS)
    short = one_line(part(page.render(enough), "In short"))
    assert "The second condition holds" in short and "which is 54. 54 were right." in short
    assert f"**{score.PASSED}.**" in short
    not_enough = made_up(
        a_round({MODELS[0]: half}), a_round({MODELS[0]: half}), a_round({MODELS[0]: one_fewer})
    )
    short = one_line(part(page.render(not_enough), "In short"))
    assert "The second condition does not hold" in short and "which is 54. 53 were right." in short
    assert f"**{score.FAILED}.**" in short


def test_the_shown_answers_count_what_a_person_would_have_seen():
    """Right answers among the shown ones: a shown answer to a question to decline is wrong."""
    to_decline = [one.id for one in SETS[JUDGING] if not one.has_an_answer]

    def answer(one):
        # Knows every answer, and shows something for two questions that it had to decline.
        return SHOWS if one.id in to_decline[:2] else KNOWS

    found = made_up(a_round({MODELS[0]: answer}))
    short = one_line(part(page.render(found), "In short"))
    shown = ROUNDS * (WITH_AN_ANSWER + 2)
    right = ROUNDS * WITH_AN_ANSWER
    assert page.shown_answers(found, MODELS[0], JUDGING) == (shown, right)
    assert (
        f"the model showed {shown} answers to the judging questions, and {right} of them "
        f"were right ({100 * right / shown:.1f}%)"
    ) in short
    assert f"{ROUNDS * 2} answers were wrong, and 0 times it gave no answer." in short
    by_kind = one_line(part(page.render(found), "By kind of question"))
    declined = ROUNDS * TO_DECLINE
    assert (
        f"Of its {declined} answers to questions that had to be declined, {declined - 6} "
        "declined, as they should, and 6 showed an answer."
    ) in by_kind


# ----------------------------------------------------------------------------------------
# Which model the selection questions name
# ----------------------------------------------------------------------------------------


def test_the_model_with_the_most_right_answers_is_named():
    found = made_up(
        a_round(
            {
                MODELS[0]: knows_the_first(5),
                MODELS[1]: knows_the_first(9),
                MODELS[2]: always(DECLINES),
            }
        )
    )
    text = page.render(found)
    assert found.rounds.chosen == MODELS[1]
    named = one_line(part(text, "Which model the selection questions name"))
    most, next_best = ROUNDS * (9 + TO_DECLINE), ROUNDS * (5 + TO_DECLINE)
    assert (
        f"{NAMES[MODELS[1]]} gave the most right answers to the selection questions: {most}, "
        f"where the next model gave {next_best}. So the rule names it."
    ) in named
    # The model of the assistant is in bold in both tables, and no other candidate is.
    for heading in (
        "Which model the selection questions name",
        "The verdict: the judging questions",
    ):
        rows = [line for line in lines_of(part(text, heading)) if line.startswith("| ")]
        assert [line.startswith(f"| **{NAMES[MODELS[1]]}** |") for line in rows].count(True) == 1
        assert sum("**" in line for line in rows) == 1


def test_models_that_are_level_are_told_apart_by_their_wrong_answers():
    # Both know nine answers. One shows something else where it does not know, one declines.
    found = made_up(
        a_round({SMALLEST: knows_the_first(9, otherwise=SHOWS), LARGEST: knows_the_first(9)})
    )
    text = page.render(found)
    # The larger file wins: fewer wrong answers come before the size of the file. A model
    # that shows something for a question to decline is wrong there, so they are level only
    # in the answers that both know.
    assert found.rounds.chosen == LARGEST
    selection = found.rounds.total(LARGEST, SELECTION)
    other = found.rounds.total(SMALLEST, SELECTION)
    assert (selection.right, selection.wrong) == (ROUNDS * (9 + TO_DECLINE), 0)
    assert other.right == ROUNDS * 9
    named = one_line(part(text, "Which model the selection questions name"))
    assert f"{NAMES[LARGEST]} gave the most right answers" in named


def test_models_level_in_right_answers_are_named_by_fewer_wrong_answers():
    to_decline = {one.id for name in TEST for one in SETS[name] if not one.has_an_answer}

    def guesses(one):
        # Declines what it has to, knows nine answers, and shows something else otherwise.
        if one.id in to_decline:
            return DECLINES
        return knows_the_first(9, otherwise=SHOWS)(one)

    found = made_up(a_round({SMALLEST: guesses, LARGEST: knows_the_first(9)}))
    text = page.render(found)
    assert found.rounds.chosen == LARGEST
    right = ROUNDS * (9 + TO_DECLINE)
    wrong = ROUNDS * (WITH_AN_ANSWER - 9)
    named = one_line(part(text, "Which model the selection questions name"))
    assert (
        f"{NAMES[SMALLEST]} gave as many right answers to the selection questions as "
        f"{NAMES[LARGEST]}: {right}. Among models that are level, the rule names the one with "
        f"fewer wrong answers. {NAMES[LARGEST]} gave 0 wrong answers, and {NAMES[SMALLEST]} "
        f"{wrong}. So the rule names {NAMES[LARGEST]}."
    ) in named
    assert "the size of the file decides" not in named


def test_models_level_in_right_and_wrong_answers_are_named_by_the_smaller_file():
    found = made_up(a_round({LARGEST: knows_the_first(9), SMALLEST: knows_the_first(9)}))
    text = page.render(found)
    assert found.rounds.chosen == SMALLEST
    named = one_line(part(text, "Which model the selection questions name"))
    assert f"{NAMES[LARGEST]} gave as many right answers to the selection questions as" in named
    assert (
        f"{NAMES[LARGEST]} is still level, so the size of the file decides: the file of "
        f"{NAMES[SMALLEST]} is the smaller one. So the rule names {NAMES[SMALLEST]}."
    ) in named


def test_a_test_with_one_model_names_that_model():
    found = made_up(a_round({MODELS[3]: knows_the_first(20)}))
    named = one_line(part(page.render(found), "Which model the selection questions name"))
    assert f"{NAMES[MODELS[3]]} was the only model of the test, so the rule names it." in named
    verdict = part(page.render(found), "The verdict: the judging questions")
    assert "No other model" not in verdict and "more right answers to the judging" not in verdict


def test_the_model_is_named_on_the_selection_questions_whatever_the_judging_questions_say():
    """A model that is better on the judging questions changes nothing, and the page says so."""
    named_one = on_each_set(always(KNOWS), knows_the_first(15))
    other = on_each_set(knows_the_first(20), always(KNOWS))
    found = made_up(a_round({MODELS[0]: named_one, MODELS[1]: other}))
    text = page.render(found)
    assert found.rounds.chosen == MODELS[0]
    verdict = one_line(part(text, "The verdict: the judging questions"))
    assert (
        f"{NAMES[MODELS[1]]} gave more right answers to the judging questions than the model "
        "of the assistant. That changes nothing"
    ) in verdict
    # The verdict is about the named model: 21 right answers in a round are at least half.
    assert found.rounds.check.right == ROUNDS * (15 + TO_DECLINE)
    # The other way round, the page says that no other model was ahead.
    found = made_up(a_round({MODELS[0]: always(KNOWS), MODELS[1]: knows_the_first(20)}))
    verdict = one_line(part(page.render(found), "The verdict: the judging questions"))
    assert "No other model gave more right answers to the judging questions" in verdict


def test_the_page_says_whether_each_round_alone_would_have_named_the_same_model():
    same = made_up(a_round({MODELS[0]: knows_the_first(9), MODELS[1]: knows_the_first(5)}))
    named = one_line(part(page.render(same), "Which model the selection questions name"))
    assert "Each round alone would have named the same model." in named
    # One round goes to the other model, and all rounds together still name the first.
    usual = a_round({MODELS[0]: knows_the_first(9), MODELS[1]: knows_the_first(5)})
    turned = a_round({MODELS[0]: knows_the_first(5), MODELS[1]: knows_the_first(6)})
    mixed = made_up(usual, turned, usual)
    assert mixed.rounds.chosen == MODELS[0]
    named = one_line(part(page.render(mixed), "Which model the selection questions name"))
    assert (
        f"Taken alone, the rounds do not agree: round 1 {NAMES[MODELS[0]]}, round 2 "
        f"{NAMES[MODELS[1]]} and round 3 {NAMES[MODELS[0]]}. No single round names the model."
    ) in named


# ----------------------------------------------------------------------------------------
# The tables of the page
# ----------------------------------------------------------------------------------------


def test_the_table_of_a_set_shows_every_round_and_all_rounds_together():
    usual = a_round(
        {MODELS[0]: knows_the_first(9), MODELS[1]: always(SHOWS)}, knows_the_first(4, SHOWS)
    )
    better = a_round(
        {MODELS[0]: knows_the_first(12), MODELS[1]: always(SHOWS)}, knows_the_first(4, SHOWS)
    )
    found = made_up(usual, better, usual)
    text = page.render(found)
    for heading in (
        "Which model the selection questions name",
        "The verdict: the judging questions",
    ):
        table = part(text, heading)
        header = row_of(table, "Who answered")
        assert header == [
            "Who answered",
            "Round 1",
            "Round 2",
            "Round 3",
            "All rounds",
            "Wrong",
            "No answer",
        ]
        asked = ROUNDS * ASKED
        first = row_of(table, f"**{NAMES[MODELS[0]]}**")
        assert first[1:4] == [str(9 + TO_DECLINE), str(12 + TO_DECLINE), str(9 + TO_DECLINE)]
        right = 2 * (9 + TO_DECLINE) + 12 + TO_DECLINE
        assert first[4:] == [f"{right} of {asked}", "0", str(asked - right)]
        second = row_of(table, NAMES[MODELS[1]])
        assert second[1:] == ["0", "0", "0", f"0 of {asked}", str(asked), "0"]
        look_up = row_of(table, page.THE_LOOK_UP)
        assert look_up[1:] == ["4", "4", "4", f"12 of {asked}", str(asked - 12), "0"]


def test_the_table_by_kind_of_question_adds_up_to_the_judging_questions():
    found = made_up(a_round({MODELS[0]: knows_the_first(9), MODELS[1]: always(KNOWS)}))
    text = part(page.render(found), "By kind of question")
    kinds = [questions.LEVELS[level] for level in page.LEVELS]
    assert page.LEVELS == (1, 2, 3, 4, questions.NO_ANSWER)
    rows = [row_of(text, kind) for kind in kinds]
    for column, candidate in enumerate(found.rounds.candidates, start=1):
        cells = [row[column] for row in rows]
        right = sum(int(cell.split(" of ")[0]) for cell in cells)
        asked = sum(int(cell.split(" of ")[1]) for cell in cells)
        total = found.rounds.total(candidate, JUDGING)
        assert (right, asked) == (total.right, total.questions) == (total.right, ROUNDS * ASKED)
    # The model of the assistant knows every answer: right equally often for every kind.
    assert found.rounds.chosen == MODELS[1]
    said = one_line(text)
    assert f"{NAMES[MODELS[1]]} was right equally often for every kind: " in said
    assert "most often" not in said


def test_the_best_and_the_worst_kind_of_question_are_named():
    found = made_up(a_round({MODELS[0]: knows_the_first(9)}))
    said = one_line(part(page.render(found), "By kind of question"))
    kinds = questions.LEVELS
    eight = ROUNDS * 8
    six = ROUNDS * 6
    assert [sum(one.level == level for one in SETS[JUDGING]) for level in (1, 2, 3, 4)] == [
        8,
        8,
        8,
        6,
    ]
    # It knows the eight questions of the first kind and one of the second, and no other.
    assert (
        f'{NAMES[MODELS[0]]} was right most often for the kind "{kinds[1]}" ({eight} of '
        f'{eight}) and least often for the kinds "{kinds[3]}" (0 of {eight}) and "{kinds[4]}" '
        f"(0 of {six})."
    ) in said


def test_what_the_models_did_on_the_way_is_counted_from_their_records():
    results, records = a_round({MODELS[0]: always(KNOWS), MODELS[1]: always(DECLINES)})
    changed = list(records[MODELS[0]])
    # Two picks needed a second try, three queries were written twice, one request failed.
    for place in (0, 1):
        changed[place] = replace(changed[place], pick=f"I think{ask.ASKED_AGAIN}kpi_weekly")
    for place in (2, 3, 4):
        changed[place] = replace(changed[place], written=("SELECT 1", changed[place].sql))
    changed[5] = replace(changed[5], sql="", refusal=ask.NO_REPLY, written=())
    first = (results, {**records, MODELS[0]: tuple(changed)})
    found = made_up(first, (results, records), (results, records))
    text = part(page.render(found), "What the models did on the way")
    header = row_of(text, "Model")
    assert header == [
        "Model",
        "Picked the right tables",
        "Asked again for the tables",
        "Asked again for the query",
        "Requests without a usable reply",
    ]
    with_an_answer = ROUNDS * 2 * WITH_AN_ANSWER
    assert row_of(text, NAMES[MODELS[0]])[1:] == [
        f"{with_an_answer} of {with_an_answer}",
        "2",
        "3",
        "1",
    ]
    assert row_of(text, NAMES[MODELS[1]])[1:] == [f"0 of {with_an_answer}", "0", "0", "0"]


def test_the_same_question_asked_again_is_compared_over_the_rounds():
    steady = always(KNOWS)
    usual = a_round({MODELS[0]: steady, MODELS[1]: knows_the_first(9)})
    # In one round the second model knows three more answers of each set: six questions
    # end otherwise, and it writes another query for them.
    other = a_round({MODELS[0]: steady, MODELS[1]: knows_the_first(12)})
    found = made_up(usual, other, usual)
    text = part(page.render(found), "The same question, asked again")
    asked = 2 * ASKED
    assert row_of(text, "Model") == [
        "Model",
        "Same outcome in every round",
        "Same query, or no query, in every round",
    ]
    assert row_of(text, NAMES[MODELS[0]])[1:] == [f"{asked} of {asked}", f"{asked} of {asked}"]
    assert row_of(text, NAMES[MODELS[1]])[1:] == [
        f"{asked - 6} of {asked}",
        f"{asked - 6} of {asked}",
    ]


def test_the_time_for_a_question_is_the_average_over_all_questions_and_rounds():
    quick = a_round({MODELS[0]: always(KNOWS)}, seconds=4)
    slow = a_round({MODELS[0]: always(KNOWS)}, seconds=11)
    found = made_up(quick, slow, quick)
    text = part(page.render(found), "How long a model takes")
    model = local.model_of(MODELS[0])
    assert row_of(text, "Model") == [
        "Model",
        "Publisher",
        "Size of the file",
        "Seconds for a question",
    ]
    # (4 + 11 + 4) / 3 = 6.33 seconds.
    assert row_of(text, model.name)[1:] == [model.publisher, page.in_gb(model.file.size), "6"]
    assert page.in_gb(6_180_446_624) == "6.2 GB" and page.in_gb(2_244_011_552) == "2.2 GB"


def test_every_judging_question_stands_on_the_page_with_what_became_of_it_in_each_round():
    usual = a_round({MODELS[0]: knows_the_first(9, otherwise=SHOWS)})
    other = a_round({MODELS[0]: knows_the_first(10)})
    found = made_up(usual, other, usual)
    text = part(page.render(found), "Question by question")
    rows = [line for line in lines_of(text) if line.startswith("| ")][2:]
    assert len(rows) == ASKED
    with_an_answer = [one for one in SETS[JUDGING] if one.has_an_answer]
    for place, one in enumerate(SETS[JUDGING]):
        cells = [cell.strip() for cell in rows[place].strip("|").split(" | ")]
        assert cells[0] == page.as_a_cell(one.question)
        assert cells[1] == questions.LEVELS[one.level]
        if not one.has_an_answer:
            assert cells[2:] == [score.WRONG, score.RIGHT, score.WRONG]
        elif one in with_an_answer[:9]:
            assert cells[2:] == [score.RIGHT] * 3
        elif one == with_an_answer[9]:
            assert cells[2:] == [score.WRONG, score.RIGHT, score.WRONG]
        else:
            assert cells[2:] == [score.WRONG, score.NO_ANSWER, score.WRONG]
    said = one_line(text)
    assert f"What became of each judging question for {NAMES[MODELS[0]]}" in said
    assert (
        'For a question of the last kind, "right" means that the assistant showed no answer' in said
    )


def test_a_mark_of_a_table_in_a_question_stays_inside_its_cell():
    judging = list(SETS[JUDGING])
    judging[0] = replace(judging[0], question="Which is larger | the first\n or the second?")
    sets = {**SETS, JUDGING: tuple(judging)}
    found = made_up(a_round({MODELS[0]: always(KNOWS)}), sets=sets)
    text = part(page.render(found), "Question by question")
    assert "| Which is larger \\| the first or the second? |" in text
    assert page.as_a_cell("a  |  b\n c") == "a \\| b c"


# ----------------------------------------------------------------------------------------
# The practice runs
# ----------------------------------------------------------------------------------------


def test_the_practice_runs_are_shown_and_decide_nothing():
    asked = len(SETS[PRACTICE])
    with_an_answer = sum(one.has_an_answer for one in SETS[PRACTICE])
    practice = {
        1: a_practice_run(dict.fromkeys(MODELS, always(DECLINES)), run="11"),
        2: a_practice_run({MODELS[0]: always(KNOWS)}, run="12"),
        5: a_practice_run(dict.fromkeys(MODELS, always(SHOWS)), run="15"),
    }
    found = made_up(a_round({MODELS[0]: always(KNOWS)}), practice=practice)
    text = page.render(found)
    runs = part(text, "What the practice runs gave")
    assert "**A practice run decides nothing**" in one_line(runs)
    header = row_of(runs, "Run")
    assert header == ["Run", "What it tried", *[NAMES[model] for model in MODELS], page.THE_LOOK_UP]
    declined = asked - with_an_answer
    first = row_of(runs, "1")
    assert first[1] == page.WHAT_A_PRACTICE_RUN_TRIED[1]
    assert first[2:] == [f"{declined} of {asked}"] * len(MODELS) + [f"0 of {asked}"]
    second = row_of(runs, "2")
    assert second[2:] == [f"{asked} of {asked}"] + ["not asked"] * (len(MODELS) - 1) + [
        f"0 of {asked}"
    ]
    assert row_of(runs, "5")[2:] == [f"0 of {asked}"] * (len(MODELS) + 1)
    # The runs on GitHub of the practice are named where the page says how it is made.
    made = one_line(part(text, "How this page is made"))
    for run in ("11", "12", "15"):
        assert f"[run {run}]({page.REPOSITORY}/actions/runs/{run})" in made
    # A practice run changes nothing about the verdict.
    without = page.render(made_up(a_round({MODELS[0]: always(KNOWS)})))
    assert part(without, "In short") == part(text, "In short")
    assert "No practice run has saved records." in part(without, "What the practice runs gave")


def test_every_practice_run_has_its_words_and_no_practice_run_asks_a_question_of_the_test():
    assert sorted(page.WHAT_A_PRACTICE_RUN_TRIED) == [1, 2, 3, 4, 5]
    unknown = {6: a_practice_run({MODELS[0]: always(KNOWS)})}
    with pytest.raises(FindingsError, match="what every practice run with saved records tried"):
        page.render(made_up(a_round({MODELS[0]: always(KNOWS)}), practice=unknown))
    results, _ = a_round({MODELS[0]: always(KNOWS)})
    with pytest.raises(FindingsError, match="asks the practice questions and no question of the"):
        page.render(made_up(a_round({MODELS[0]: always(KNOWS)}), practice={1: results}))


# ----------------------------------------------------------------------------------------
# What the page refuses
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("chosen", MODELS[1]),
        ("questions", 107),
        ("right", 1),
        ("right_of_the_look_up", 1),
        ("verdict", score.FAILED),
        ("rounds", 2),
    ],
)
def test_the_page_is_not_written_if_the_saved_outcome_is_not_that_of_the_records(key, value):
    found = made_up(a_round({MODELS[0]: always(KNOWS), MODELS[1]: always(DECLINES)}))
    assert found.saved_result[key] != value
    changed = replace(found, saved_result={**found.saved_result, key: value})
    with pytest.raises(FindingsError, match="The saved outcome of the test is what the rules make"):
        page.render(changed)
    missing = {name: value for name, value in found.saved_result.items() if name != key}
    with pytest.raises(FindingsError, match="The saved outcome of the test is what the rules make"):
        page.render(replace(found, saved_result=missing))


def test_the_page_is_not_written_from_fewer_rounds_than_the_test_has():
    one = a_round({MODELS[0]: always(KNOWS)})
    found = made_up(one, one)
    with pytest.raises(FindingsError, match="The test has all of its rounds"):
        page.render(found)


def test_the_page_is_not_written_if_a_record_is_missing():
    results, records = a_round({MODELS[0]: always(KNOWS)})
    short = (results, {MODELS[0]: records[MODELS[0]][:-1]})
    found = made_up((results, records), short, (results, records))
    with pytest.raises(FindingsError, match="Every answer of a model has its record"):
        page.render(found)


def test_the_page_is_not_written_if_the_look_up_differs_from_round_to_round():
    usual = a_round({MODELS[0]: always(KNOWS)}, look_up=knows_the_first(4, SHOWS))
    other = a_round({MODELS[0]: always(KNOWS)}, look_up=knows_the_first(5, SHOWS))
    with pytest.raises(FindingsError, match="The look-up gives the same answers in every round"):
        page.render(made_up(usual, other, usual))


def test_the_page_is_not_written_if_an_answer_is_neither_right_nor_wrong_nor_no_answer():
    results, records = a_round({MODELS[0]: always(KNOWS)})
    scored = dict(results.scored)
    first = scored[MODELS[0], JUDGING][0]
    scored[MODELS[0], JUDGING] = (
        replace(first, outcome="half right"),
        *scored[MODELS[0], JUDGING][1:],
    )
    odd = (replace(results, scored=scored), records)
    found = made_up(odd)
    with pytest.raises(
        FindingsError, match="Every answer of every round is right, wrong or no answer"
    ):
        page.render(found)


def test_the_page_is_not_written_if_the_twins_of_the_two_sets_are_of_different_kinds():
    judging = list(SETS[JUDGING])
    judging[0] = replace(judging[0], level=2 if judging[0].level != 2 else 3)
    sets = {**SETS, JUDGING: tuple(judging)}
    with pytest.raises(FindingsError, match="has a twin of the same kind"):
        page.render(made_up(a_round({MODELS[0]: always(KNOWS)}), sets=sets))


# ----------------------------------------------------------------------------------------
# What every page says, whatever came out
# ----------------------------------------------------------------------------------------

OUTCOMES = {
    "passes": lambda: made_up(a_round({MODELS[0]: always(KNOWS), MODELS[1]: always(DECLINES)})),
    "does not pass": lambda: made_up(a_round(dict.fromkeys(MODELS, always(DECLINES)))),
    "shows something else for everything": lambda: made_up(a_round({MODELS[0]: always(SHOWS)})),
}


@pytest.mark.parametrize("outcome", OUTCOMES)
def test_every_page_has_its_parts_and_its_limits(outcome):
    text = page.render(OUTCOMES[outcome]())
    assert text.startswith("# Step 6.3: ask the data\n\n<!-- This page is written by ")
    assert "Do not\n     change this page by hand. -->\n" in text
    headings = [line[3:] for line in lines_of(text) if line.startswith("## ")]
    assert headings == [
        "In short",
        "How the assistant works",
        "The test, in a few lines",
        "Which model the selection questions name",
        "The verdict: the judging questions",
        "By kind of question",
        "What the models did on the way",
        "The same question, asked again",
        "How long a model takes",
        "Question by question",
        "What the practice runs gave",
        "BigQuery has the last word",
        "What this page cannot say",
        "What the owner of the project can change",
        "How this page is made",
    ]
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert "\n\n\n" not in text
    # A line of prose is at most 100 characters long. A row of a table is one line.
    assert all(len(line) <= 100 for line in lines_of(text) if not line.startswith("|"))
    said = one_line(text)
    # The verdict is one of the two, in bold, in the short part and in its own part.
    verdicts = [verdict for verdict in (score.PASSED, score.FAILED) if f"**{verdict}.**" in said]
    assert len(verdicts) == 1
    assert said.count(f"**{verdicts[0]}.**") == 2
    # The scores are those of the bench, and the page says that BigQuery's word is to come.
    assert "BigQuery has the last word, in January 2027" in said
    assert "**That has not happened yet.**" in said
    # The limits.
    for limit in (
        "The questions were written by the builder of the assistant",
        "several answers to one question are not several questions",
        "The look-up is a low bar.",
        "A right query is no proof that an answer is understood rightly.",
        "A larger hosted model might do better, and so might the same models with other settings.",
        "It knows nothing about a single customer, about money or about what a discount would do.",
    ):
        assert limit in said
    # The model never sees a row, and the page says so.
    assert "It is never shown a row of a table, and never the answer of its query." in said
    assert "No model writes a sentence about a figure." in said
    # The rules are on the decisions page, and the page was written before the records.
    assert '[decisions.md](decisions.md), "Step 6.3: the test of the models"' in said
    assert "The code of this page was pushed before a record of the test was read." in said


@pytest.mark.parametrize("outcome", OUTCOMES)
def test_no_page_can_be_read_as_a_plan_to_send_something(outcome):
    text = page.render(OUTCOMES[outcome]())
    # The questions of the test are not the words of the page: some of them ask on purpose
    # for what the assistant has to decline. So their part is left out here.
    questions_of_the_test = part(text, "Question by question")
    said = one_line(text.replace(questions_of_the_test, "")).lower()
    assert "question by question" not in said and "## what the practice runs gave" in said
    for word in ("e-mail", "email", "campaign", "newsletter", "coupon", "send ", "sends ", "sent "):
        assert word not in said
    for word in ("browsing", "app activity", "euro", "dollar", "$", "€"):
        assert word not in said


def test_the_page_says_how_the_assistant_works_with_the_limits_of_the_code():
    text = page.render(OUTCOMES["passes"]())
    works = one_line(part(text, "How the assistant works"))
    assert f"a question of at most {ask.MOST_CHARACTERS_OF_A_QUESTION} characters" in works
    assert f"one line for each of the {len(LISTED)} tables that the assistant may read" in works
    assert f"picks at most {prompt.MOST_PICKED} of them" in works
    assert f"Above {run_query.MOST_BYTES // 1024**2} MiB the query does not run." in works
    assert f"The answer shows at most {MOST_ROWS_SHOWN} rows." in works
    left_out = len(tables.NOT_FOR_THE_ASSISTANT)
    assert f"The list of the assistant leaves out {left_out} result tables" in works
    # The steps are a numbered list, one step for each number.
    steps = re.findall(r"^(\d+)\. ", part(text, "How the assistant works"), flags=re.MULTILINE)
    assert steps == ["1", "2", "3", "4", "5", "6"]
    test = one_line(part(text, "The test, in a few lines"))
    assert f"{2 * ASKED} questions with known answers, in two sets of {ASKED}." in test
    assert f"{len(SETS[PRACTICE])} more questions are for practice." in test
    assert f"Every model answers every question {ROUNDS} times, in {ROUNDS} rounds" in test
    assert (
        f"at most {prompt.TOKENS_TO_PICK} tokens to pick and {prompt.TOKENS_TO_WRITE} to write"
        in test
    )
    for level in page.LEVELS:
        number = sum(one.level == level for one in SETS[JUDGING])
        assert f'{number} of the kind "{questions.LEVELS[level]}"' in test


def test_the_page_says_where_the_assistant_is_before_and_after_january(monkeypatch):
    found = OUTCOMES["passes"]()
    # The code came to the main branch on 31 Dec 2026, and the switch was set with it.
    assert page.ON_THE_SIDE_BRANCH is False
    monkeypatch.setattr(page, "ON_THE_SIDE_BRANCH", True)
    before = one_line(part(page.render(found), "How the assistant works"))
    assert f"waits on the side branch `{page.SIDE_BRANCH}` of this repository" in before
    assert "the assistant can be tried on the side branch only" in before
    monkeypatch.setattr(page, "ON_THE_SIDE_BRANCH", False)
    after = one_line(part(page.render(found), "How the assistant works"))
    assert "side branch" not in after
    assert (
        'The job is started on the page "Actions" of the repository, under "Ask the data".' in after
    )


def test_the_runs_on_github_are_named_where_the_page_says_how_it_is_made():
    first = a_round({MODELS[0]: always(KNOWS)}, run="501")
    second = a_round({MODELS[0]: always(KNOWS)}, run="77")
    found = made_up(first, second, first)
    made = one_line(part(page.render(found), "How this page is made"))
    assert (
        f"printed by {ROUNDS} jobs on GitHub, in [run 77]({page.REPOSITORY}/actions/runs/77) "
        f"and [run 501]({page.REPOSITORY}/actions/runs/501)."
    ) in made
    four = made_up(a_round(dict.fromkeys(MODELS, always(KNOWS)), run="9"))
    made = one_line(part(page.render(four), "How this page is made"))
    assert f"printed by {ROUNDS * len(MODELS)} jobs on GitHub, in [run 9](" in made


# ----------------------------------------------------------------------------------------
# The rules of the page are those of the decisions page
# ----------------------------------------------------------------------------------------

THE_STEP = "**Step 6.3: the test of the models.**"
AFTER_THE_STEP = "### Looked at and not chosen"
# The commit of the side branch that the decisions page names: the questions, the known
# answers, the words that a model is told, the scoring and the look-up as they were when
# the rules were pushed, before any model saw a question of the test.
FROZEN_COMMIT = "b929a221d717a48b4151a9395f8e62ac8a04fd77"
# The fingerprints (SHA-256) of the files that make up the test, as that commit holds
# them. A test below fails if one of them changes. Do not bring a fingerprint in line
# with a changed file to make the test pass: a changed question, known answer, wording,
# scoring or look-up is a new rule after the result. It is the owner's to decide, it needs
# new questions where the old ones were used to make it, and the page and the decisions
# page have to say so. For tables.json, which code writes from the result tables: if a
# result table changes, the assistant reads other descriptions than its model was tested
# with, and the decisions page has to say that.
FROZEN_FILES = {
    "src/retail/assistant/questions.json": (
        "54b6744b338cb20bb3d535f3b56673747647ddde531dbc6962f92aee9cc15246"
    ),
    "src/retail/assistant/prompt.py": (
        "88dd7ab33f506a45c8c14134af7f6008ff1b4e3844dd26dbf7fd82b125d2ca34"
    ),
    "src/retail/assistant/score.py": (
        "fb71a1a0826d1ad5226b5f037dcf15e732ecd2b19a5bce1d2e0e280e6ac8f6b8"
    ),
    "src/retail/assistant/baseline.py": (
        "9a39a703d5a4c8b234d8b5fc3be0fd7073ed6894645ad9c768e5133ea0519fc1"
    ),
    "src/retail/assistant/tables.json": (
        "f2a5f4d2e6abd676ad2484d8b174c4ed90e2ee9519fd617e466449c187a08ffb"
    ),
}


def decisions_page() -> str:
    return (REPOSITORY_ROOT / "docs" / "decisions.md").read_text(encoding="utf-8")


def rules_of_the_step() -> str:
    """What the decisions page says about the test of the models, in one line."""
    decisions = " ".join(decisions_page().split())
    start = decisions.index(THE_STEP)
    return decisions[start : decisions.index(AFTER_THE_STEP, start)]


def test_the_files_of_the_test_are_those_of_the_commit_that_the_decisions_page_names():
    assert f"/commit/{FROZEN_COMMIT})" in decisions_page()
    for name, fingerprint in FROZEN_FILES.items():
        content = (REPOSITORY_ROOT / name).read_bytes()
        assert hashlib.sha256(content).hexdigest() == fingerprint, name


def test_the_rules_of_the_page_are_those_of_the_decisions_page():
    rules = rules_of_the_step()
    text = one_line(page.render(OUTCOMES["passes"]()))
    assert '[decisions.md](decisions.md), "Step 6.3: the test of the models"' in text
    assert decisions_page().count(THE_STEP) == 1
    asked = ROUNDS * ASKED
    # The questions.
    assert f"**{2 * ASKED} questions with known answers, in two sets of {ASKED}.**" in rules
    assert f"{2 * ASKED} questions with known answers, in two sets of {ASKED}." in text
    assert f"**{len(SETS[PRACTICE])} more questions are for practice, and never count.**" in rules
    assert f"{len(SETS[PRACTICE])} more questions are for practice." in text
    assert (
        "**Six questions of each set ask for something that the assistant has to decline.**"
        in rules
    )
    assert TO_DECLINE == 6
    # The rounds and the settings.
    assert (
        f"**Every model answers all {2 * ASKED} questions three times, in three rounds.**" in rules
    )
    assert f"Every model answers every question {ROUNDS} times, in {ROUNDS} rounds" in text
    assert (
        f"temperature 0 and the seed {setting.SEED}. A model has room to read 8,192 tokens, "
        f"at most {prompt.TOKENS_TO_PICK} tokens to pick and {prompt.TOKENS_TO_WRITE} to write "
        "a query."
    ) in rules
    assert (
        f"temperature 0 and the seed {setting.SEED}, at most {prompt.TOKENS_TO_PICK} tokens" in text
    )
    # The rule that names the model.
    assert (
        "The model of the assistant is the one with the most right answers to the selection "
        "questions over all rounds together, then the one with fewer wrong answers, then the "
        "one with the smaller file."
    ) in text
    assert (
        "**The model of the assistant is the one with the most right answers to the selection "
        f"questions, over the three rounds together.** That is {asked} answers of each model. "
        "If two are level, the one with fewer wrong answers. If they are still level, the one "
        "with the smaller file."
    ) in rules
    # The verdict, with its two conditions and the half.
    assert (
        "**The verdict is read from the judging questions, over the three rounds together, "
        "and it has two conditions.**"
    ) in rules
    assert f"That is {asked} answers of the chosen model." in rules
    assert (
        f'"{score.PASSED}" if more of them are right than of the look-up\'s answers, and if at '
        f"least half of them are right, which is {page.needed(asked)}."
    ) in rules
    assert f'Otherwise "{score.FAILED}".' in rules
    assert (
        f"at least half of the {asked} answers had to be right, which is {page.needed(asked)}"
        in text
    )
    # What the test is not: the limits of the page are those of the decisions page.
    for limit in (
        "The questions were written by the builder of the assistant, who knew the tables.",
        "a model that misreads a question tends to misread it every time",
        "The look-up is a low bar.",
        "a larger hosted model might do better, and so might the same models with other settings",
        "a right query is no proof that an answer is understood rightly",
    ):
        assert limit.lower() in rules.lower(), limit
        assert limit.lower() in text.lower(), limit
    # BigQuery has the last word, and the page says that its word is still to come.
    assert "**BigQuery has the last word, in January.**" in rules
    assert "Where an outcome differs, BigQuery's counts" in rules and (
        "Where an outcome differs, BigQuery's counts" in text
    )


# ----------------------------------------------------------------------------------------
# From saved records to a page
# ----------------------------------------------------------------------------------------


def knows_it(one: questions.Question) -> model_test.Record:
    return record_of(one, KNOWS)


def declines(one: questions.Question) -> model_test.Record:
    return record_of(one, DECLINES)


def save_rounds(folder, answers: dict) -> None:
    """Save made-up records of every round as a job would have printed them."""
    for number in range(1, ROUNDS + 1):
        for place, (model, answer) in enumerate(answers.items(), start=1):
            records = [answer(one) for name in TEST for one in SETS[name]]
            first = model_test.said_first(NAMES[model], TEST, number)
            log = "\n".join([first, *model_test.printed(records)]) + "\n"
            judged.collect(
                log, model, str(900 + place), TEST, judged.round_folder(number, folder), SETS
            )


@pytest.fixture(scope="module")
def database():
    return bench.bench(LISTED)


def test_the_page_is_written_from_saved_records_and_only_with_their_saved_outcome(
    tmp_path, database, capsys
):
    """The whole way: saved records, their outcome, the page. The look-up is the real one.

    No figure of the real look-up is asserted or shown here: the checks below are yes or
    no, so that a failure prints no part of the page.
    """
    folder = tmp_path / "model_test"
    target = tmp_path / "ask_the_data.md"
    # Without records there is no page, and the code says what is missing.
    assert page.main(folder, target) == 1
    assert capsys.readouterr().out.startswith("Stopped: ")
    assert not target.exists()
    save_rounds(folder, {MODELS[0]: knows_it, MODELS[1]: declines})
    # With records and without their saved outcome there is no page either.
    assert page.main(folder, target) == 1
    assert "no saved outcome yet" in capsys.readouterr().out
    assert judged.main(["--result", "--folder", str(folder)]) == 0
    capsys.readouterr()
    found = page.material(folder, SETS, LISTED, database)
    text = page.render(found)
    starts_right = text.startswith("# Step 6.3: ask the data\n")
    names_the_model = f"The model of the assistant is {NAMES[MODELS[0]]} of" in one_line(text)
    assert starts_right and names_the_model
    assert found.rounds.chosen == MODELS[0]
    assert found.rounds.total(MODELS[0], JUDGING).right == ROUNDS * ASKED
    assert [len(one[MODELS[0]]) for one in found.records] == [2 * ASKED] * ROUNDS
    assert found.practice == {}
    assert page.main(folder, target) == 0
    assert capsys.readouterr().out == f"Wrote {target}.\n"
    same = target.read_text(encoding="utf-8") == text
    assert same
    # An outcome that was saved from other records is refused.
    result_file = folder / judged.RESULT_FILE
    saved = json.loads(result_file.read_text(encoding="utf-8"))
    result_file.write_text(json.dumps({**saved, "chosen": MODELS[1]}), encoding="utf-8")
    assert page.main(folder, target) == 1
    assert "The saved outcome of the test is what the rules make" in capsys.readouterr().out


# ----------------------------------------------------------------------------------------
# The real page
# ----------------------------------------------------------------------------------------


def test_the_real_page_is_what_the_code_writes_from_the_saved_records(database):
    """It waits until the test of the models has run and its records are saved."""
    if not any(judged.round_folder(number).exists() for number in range(1, ROUNDS + 1)):
        assert not page.PAGE.exists(), "The page exists, and the records it is written from do not."
        pytest.skip("The test of the models has not run yet: there are no saved records.")
    found = page.material(database=database)
    assert page.PAGE.read_text(encoding="utf-8") == page.render(found)
