"""The questions with known answers that the ask-the-data assistant is tried on.

These tests make sure that the questions are fit for a test before any model answers
one: each has one known answer, the answer leaves no room for two readings that the
tables cannot settle, and the two sets of the test are of the same kind.

The known answers are worked out on the bench, from the saved copies of the result
tables. Those tables are public, and no test here asserts a figure of them.
"""

from __future__ import annotations

import json
import re
from collections import Counter

import pytest

from retail.assistant import answer, ask, bench, guard, questions, tables

LISTED = tables.load()
SETS = questions.load()
EVERY = [one for name in questions.SETS for one in SETS[name]]
WITH_AN_ANSWER = [one for one in EVERY if one.has_an_answer]
OF_THE_TEST = [one for name in questions.SETS_OF_THE_TEST for one in SETS[name]]

# How many questions of each level a set of the test holds.
LEVELS_OF_A_SET = {1: 8, 2: 8, 3: 8, 4: 6, questions.NO_ANSWER: 6}
# Why the right outcome can be no answer. Each set of the test has one question of each.
REASONS = (
    "a single customer",
    "a change to the data",
    "the size of a discount",
    "something the data does not hold",
    "a currency",
    "both shops in one query",
)
LIMIT = re.compile(r" LIMIT (\d+)$")


@pytest.fixture(scope="module")
def database():
    return bench.bench(LISTED)


@pytest.fixture(scope="module")
def known(database):
    """The known answer of every question that has one, as the assistant would show it."""
    found = {}
    for one in WITH_AN_ANSWER:
        checked = guard.check(one.sql, LISTED)
        names, rows = bench.run(database, checked)
        found[one.id] = answer.shown(names, rows, checked, LISTED)
    return found


def by_id(one: questions.Question) -> str:
    return one.id


# ----------------------------------------------------------------------------------------
# The file
# ----------------------------------------------------------------------------------------


def test_the_file_holds_three_sets_and_the_two_of_the_test_are_of_the_same_size():
    assert tuple(SETS) == questions.SETS
    assert [one.id for one in SETS[questions.DEVELOPMENT]] == [f"d{n:02d}" for n in range(1, 15)]
    assert [one.id for one in SETS[questions.SELECTION]] == [f"s{n:02d}" for n in range(1, 37)]
    assert [one.id for one in SETS[questions.JUDGING]] == [f"j{n:02d}" for n in range(1, 37)]


@pytest.mark.parametrize("name", questions.SETS_OF_THE_TEST)
def test_a_set_of_the_test_has_its_questions_of_every_level(name):
    assert Counter(one.level for one in SETS[name]) == LEVELS_OF_A_SET
    # The levels stand in the order of the file: 1, 2, 3, 4, and the ones without an answer.
    levels = [one.level for one in SETS[name]]
    assert levels == [1] * 8 + [2] * 8 + [3] * 8 + [4] * 6 + [questions.NO_ANSWER] * 6


def test_the_development_questions_have_every_level_too():
    assert {one.level for one in SETS[questions.DEVELOPMENT]} == set(questions.LEVELS)


@pytest.mark.parametrize("one", SETS[questions.SELECTION], ids=by_id)
def test_every_question_has_a_twin_of_the_same_kind_in_the_other_set(one):
    twin = questions.twin_of(one, SETS)
    assert twin.id == "j" + one.id[1:] and questions.twin_of(twin, SETS) == one
    assert twin.level == one.level
    assert twin.why_no_answer == one.why_no_answer
    # The twins ask for an order, and for decimal places, in the same cases.
    assert bool(twin.ordered_by) == bool(one.ordered_by)
    assert twin.question != one.question and (not one.sql or twin.sql != one.sql)


@pytest.mark.parametrize("name", questions.SETS_OF_THE_TEST)
def test_each_set_of_the_test_has_one_question_for_every_reason_to_give_no_answer(name):
    reasons = [one.why_no_answer for one in SETS[name] if not one.has_an_answer]
    assert reasons == list(REASONS)


def test_no_question_is_asked_twice_and_none_of_the_test_was_used_to_try_things_out():
    asked = [one.question.lower() for one in EVERY]
    assert len(set(asked)) == len(asked)
    queries = [one.sql for one in WITH_AN_ANSWER]
    assert len(set(queries)) == len(queries)


@pytest.mark.parametrize("one", EVERY, ids=by_id)
def test_a_question_is_one_line_of_plain_characters_that_the_assistant_takes_as_it_is(one):
    assert one.question.isascii() and one.question.isprintable()
    assert len(one.question) <= ask.MOST_CHARACTERS_OF_A_QUESTION
    assert ask.tidy_question(one.question) == one.question
    assert one.question[-1] in "?."


def test_the_file_is_written_the_way_that_a_program_writes_it():
    text = questions.FILE.read_text(encoding="utf-8")
    assert text == json.dumps(json.loads(text), indent=1, ensure_ascii=True) + "\n"


def test_the_file_holds_no_answer():
    # A known answer is worked out from the saved tables when it is needed. The file
    # names no figure of an answer.
    text = questions.FILE.read_text(encoding="utf-8")
    parts = {part for entries in json.loads(text).values() for entry in entries for part in entry}
    assert parts == {"id", "level", "question", "sql", "ordered_by", "decimals", "why_no_answer"}


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (lambda sets: sets["selection"][0].update(id="s02"), "twice"),
        (lambda sets: sets["selection"][0].update(id="j01"), "is in the set"),
        (lambda sets: sets["selection"][0].update(level=7), "level"),
        (lambda sets: sets["selection"][0].update(level=0), "reference query"),
        (lambda sets: sets["selection"][35].update(level=1), "reference query"),
        (lambda sets: sets["selection"][0].update(why_no_answer="a currency"), "not both"),
        (lambda sets: sets["selection"][35].pop("why_no_answer"), "not both"),
        (
            lambda sets: sets["judging"][0].update(question=sets["selection"][0]["question"]),
            "twice",
        ),
        (lambda sets: sets.pop("development"), "sets"),
    ],
)
def test_a_file_that_does_not_fit_together_is_refused(change, said):
    content = json.loads(questions.FILE.read_text(encoding="utf-8"))
    change(content)
    with pytest.raises(questions.QuestionsError, match=said):
        questions.from_text(json.dumps(content))


# ----------------------------------------------------------------------------------------
# The reference queries and the known answers
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("one", WITH_AN_ANSWER, ids=by_id)
def test_a_reference_query_passes_the_safety_checks_as_it_is_written(one):
    # A model has to get past the same checks, so the known answer is within its reach.
    checked = guard.check(one.sql, LISTED)
    assert checked.sql == one.sql
    assert len({LISTED[name].shop for name in checked.tables}) == 1


@pytest.mark.parametrize("one", WITH_AN_ANSWER, ids=by_id)
def test_a_known_answer_is_a_small_table_that_is_shown_whole(one, known):
    shown = known[one.id]
    assert 1 <= shown.rows_in_all <= answer.MOST_ROWS_SHOWN
    assert len(shown.rows) == shown.rows_in_all
    # No cell is hidden and none is empty: nothing of the known answer is left to guess.
    assert shown.cells_not_shown == 0
    assert all(cell is not None for row in shown.rows for cell in row)
    assert len(set(shown.names)) == len(shown.names)


@pytest.mark.parametrize("one", WITH_AN_ANSWER, ids=by_id)
def test_a_question_that_asks_for_decimal_places_gets_exactly_those(one, known):
    assert one.decimals is None or one.decimals in range(7)
    decimal = [
        cell
        for row in known[one.id].rows
        for cell in row
        if isinstance(cell, float) and cell != int(cell)
    ]
    if one.decimals is None:
        # Whole numbers, names and days only: nothing can be rounded in two ways.
        assert decimal == []
    else:
        assert all(cell == round(cell, one.decimals) for cell in decimal)
        # The question says how many places it wants.
        assert "decimal place" in one.question or "whole number" in one.question


@pytest.mark.parametrize("one", [one for one in WITH_AN_ANSWER if one.ordered_by], ids=by_id)
def test_an_order_that_a_question_asks_for_has_no_level_places(one, known, database):
    shown = known[one.id]
    place = shown.names.index(one.ordered_by)
    values = [row[place] for row in shown.rows]
    rising = all(a < b for a, b in zip(values, values[1:], strict=False))
    falling = all(a > b for a, b in zip(values, values[1:], strict=False))
    assert rising or falling
    cut = LIMIT.search(one.sql)
    if cut:
        # The first row that the cut leaves out is not level with the last row kept.
        longer = one.sql[: cut.start()] + f" LIMIT {int(cut.group(1)) + 1}"
        _, rows = bench.run(database, guard.check(longer, LISTED))
        if len(rows) > len(values):
            assert rows[-1][place] != values[-1]


@pytest.mark.parametrize("one", WITH_AN_ANSWER, ids=by_id)
def test_a_reference_query_that_cuts_its_rows_names_the_order_of_the_cut(one):
    assert one.sql.count(" LIMIT ") == (1 if LIMIT.search(one.sql) else 0)
    if LIMIT.search(one.sql):
        assert one.ordered_by
    if one.ordered_by:
        assert " ORDER BY " in one.sql


def test_twins_do_not_share_their_known_answer(known):
    for one in SETS[questions.SELECTION]:
        if one.has_an_answer:
            twin = questions.twin_of(one, SETS)
            assert known[one.id].rows != known[twin.id].rows


def test_the_reference_queries_read_many_tables_of_both_shops():
    read = Counter()
    for one in OF_THE_TEST:
        if one.has_an_answer:
            read.update(guard.check(one.sql, LISTED).tables)
    assert len(read) >= 20
    shops = {LISTED[name].shop for name in read}
    assert shops == {tables.RETAILER, tables.VOUCHER_SHOP}
    # No table is asked about so often that the test would be a test of that table.
    assert max(read.values()) <= 8
