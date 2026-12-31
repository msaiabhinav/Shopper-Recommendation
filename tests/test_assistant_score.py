"""How an answer of the assistant is scored, and the look-up that it has to beat.

The small tables of these tests are made up, and so are their figures: they sit on each
side of every rule of the scoring. Where a question of the file is used, it is one of the
questions for trying things out, and no test asserts a figure of a result table.
"""

from __future__ import annotations

from datetime import date

import pytest

from retail.assistant import answer, baseline, bench, guard, prompt, questions, score, tables

LISTED = tables.load()
SETS = questions.load()
DEVELOPMENT = {one.id: one for one in SETS[questions.DEVELOPMENT]}


@pytest.fixture(scope="module")
def database():
    return bench.bench(LISTED)


def table(names: str, *rows: tuple, in_all: int | None = None) -> answer.Answer:
    """A made-up answer as the assistant shows one."""
    return answer.Answer(
        tuple(names.split()), tuple(rows), len(rows) if in_all is None else in_all, 0
    )


# ----------------------------------------------------------------------------------------
# One cell
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("known", "given", "decimals", "same"),
    [
        # A whole number has to be the same number.
        (12, 12, None, True),
        (12, 13, None, False),
        (12, 12.0, None, True),
        (12, 12.000000000001, None, True),
        (12, 12.4, None, False),
        (12, 12.4, 1, False),
        (31_788_324, 31_788_325, None, False),
        (31_788_324, 31_788_324.3, None, False),
        (4_000_000_000, 4_000_000_001, None, False),
        (4_000_000_000, 4_000_000_000.5, None, False),
        (0, 0.0, None, True),
        (0, 0.4, 0, False),
        # A decimal number may differ by half a unit of the last place asked for.
        (31.9, 31.87, 1, True),
        (31.9, 31.95, 1, True),
        (31.9, 31.85, 1, True),
        (31.9, 31.96, 1, False),
        (31.9, 31.84, 1, False),
        (31.9, 32, 1, False),
        (31.9, 0.319, 1, False),
        (3.70, 3.704, 2, True),
        (3.70, 3.71, 2, False),
        (120.0, 119.6, 0, True),
        (120.0, 120, 0, True),
        (120.0, 121, 0, False),
        # Without decimal places to go by, a decimal number has to be the same number.
        (0.25, 0.25, None, True),
        (0.25, 0.2500000000001, None, True),
        (0.25, 0.251, None, False),
        # Yes and no are no numbers, and a number is no text.
        (True, True, None, True),
        (True, 1, None, False),
        (1, True, None, False),
        (False, 0, None, False),
        (1, "1", None, False),
        ("1", 1, None, False),
        # A name is compared without regard to capital letters.
        ("Ranked list", "Ranked list", None, True),
        ("Ranked list", "ranked LIST", None, True),
        ("Ranked list", "Ranked lists", None, False),
        ("Ranked list", answer.NOT_SHOWN, None, False),
        (answer.NOT_SHOWN, answer.NOT_SHOWN, None, False),
        # A day has to be the same day.
        (date(2020, 7, 1), date(2020, 7, 1), None, True),
        (date(2020, 7, 1), date(2020, 7, 8), None, False),
        (date(2020, 7, 1), "2020-07-01", None, False),
        # An empty cell is only an empty cell.
        (None, None, None, True),
        (None, 0, None, False),
        (0, None, None, False),
    ],
)
def test_a_cell_is_the_same_by_the_rule_of_its_kind(known, given, decimals, same):
    assert score.same_cell(known, given, decimals) is same


# ----------------------------------------------------------------------------------------
# Pairing
# ----------------------------------------------------------------------------------------


def test_everyone_finds_a_partner_of_their_own_if_there_is_a_way():
    # The first can go with a or b, the second only with a: the first has to give way.
    fits = {(0, 0), (0, 1), (1, 0)}
    assert score.each_finds_its_own(2, 2, lambda one, other: (one, other) in fits)
    # Three who all want one of the same two.
    assert not score.each_finds_its_own(3, 3, lambda one, other: other < 2)
    # More on the right than on the left is fine, and fewer is not.
    assert score.each_finds_its_own(2, 5, lambda one, other: other >= 3)
    assert not score.each_finds_its_own(3, 2, lambda one, other: True)
    assert score.each_finds_its_own(0, 0, lambda one, other: False)


def test_a_long_chain_of_giving_way_is_found():
    # Each one fits its own place and the next, and the last fits only the first place.
    size = 40
    fits = {(one, one) for one in range(size)} | {(one, one + 1) for one in range(size - 1)}
    assert score.each_finds_its_own(size, size, lambda one, other: (one, other) in fits)
    fits = {(one, other) for one, other in fits if other != size - 1} | {(0, size - 1)}
    assert score.each_finds_its_own(size, size, lambda one, other: (one, other) in fits) is False


# ----------------------------------------------------------------------------------------
# A whole answer
# ----------------------------------------------------------------------------------------

KNOWN = table(
    "week hits", (date(2020, 7, 1), 500), (date(2020, 7, 8), 400), (date(2020, 7, 15), 300)
)


def test_the_known_answer_holds_itself():
    assert score.holds(KNOWN, KNOWN, in_order=True, decimals=None)
    assert score.holds(KNOWN, KNOWN, in_order=False, decimals=None)


def test_more_columns_do_no_harm_and_the_names_of_the_columns_do_not_count():
    given = table(
        "a b c d",
        ("Ranked list", 500, date(2020, 7, 1), 1),
        ("Ranked list", 400, date(2020, 7, 8), 2),
        ("Ranked list", 300, date(2020, 7, 15), 3),
    )
    assert score.holds(KNOWN, given, in_order=True, decimals=None)
    assert score.holds(KNOWN, given, in_order=False, decimals=None)


def test_a_column_that_is_missing_or_holds_other_figures_is_not_the_answer():
    only_weeks = table("week", *[(row[0],) for row in KNOWN.rows])
    assert not score.holds(KNOWN, only_weeks, in_order=False, decimals=None)
    other = table(
        "week hits", (date(2020, 7, 1), 500), (date(2020, 7, 8), 400), (date(2020, 7, 15), 301)
    )
    assert not score.holds(KNOWN, other, in_order=False, decimals=None)


def test_the_order_of_the_rows_counts_only_if_the_question_asks_for_one():
    turned = table("week hits", *reversed(KNOWN.rows))
    assert score.holds(KNOWN, turned, in_order=False, decimals=None)
    assert not score.holds(KNOWN, turned, in_order=True, decimals=None)


def test_another_number_of_rows_is_not_the_answer():
    fewer = table("week hits", *KNOWN.rows[:2])
    more = table("week hits", *KNOWN.rows, (date(2020, 7, 22), 200))
    assert not score.holds(KNOWN, fewer, in_order=False, decimals=None)
    assert not score.holds(KNOWN, more, in_order=False, decimals=None)
    # The first rows of a longer table are not the answer either.
    cut = table("week hits", *KNOWN.rows, in_all=105)
    assert not score.holds(KNOWN, cut, in_order=False, decimals=None)


def test_every_column_of_the_known_answer_needs_a_column_of_its_own():
    twice = table("yes bought", (120, 120), (80, 80))
    once = table("both", (120,), (80,))
    assert not score.holds(twice, once, in_order=True, decimals=None)
    assert not score.holds(twice, once, in_order=False, decimals=None)
    assert score.holds(
        twice, table("a b c", (120, 7, 120), (80, 7, 80)), in_order=False, decimals=None
    )


def test_the_rows_have_to_fit_in_all_columns_at_once():
    known = table("name hits", ("Ranked list", 500), ("Buy again", 400))
    # Each column by itself holds the same values, and the rows are mixed up.
    mixed = table("name hits", ("Ranked list", 400), ("Buy again", 500))
    assert not score.holds(known, mixed, in_order=False, decimals=None)
    assert score.holds(
        known, table("hits name", (400, "buy again"), (500, "ranked list")), False, None
    )


def test_the_right_column_is_found_among_columns_that_look_alike():
    known = table("name share", ("Ranked list", 11.8), ("Buy again", 8.4))
    # The first column of numbers fits the first row only, and the last fits both.
    given = table("name a b", ("Ranked list", 11.8, 11.76), ("Buy again", 99.0, 8.41))
    assert score.holds(known, given, in_order=False, decimals=1)
    assert score.holds(known, given, in_order=True, decimals=1)
    assert not score.holds(known, given, in_order=True, decimals=2)


def test_rows_that_stand_twice_have_to_stand_twice():
    known = table("kind number", ("Blend", 3), ("Blend", 3), ("Rule", 2))
    assert score.holds(
        known, table("kind number", ("Rule", 2), ("Blend", 3), ("Blend", 3)), False, None
    )
    assert not score.holds(
        known, table("kind number", ("Rule", 2), ("Rule", 2), ("Blend", 3)), False, None
    )


def test_a_cell_that_the_assistant_hides_is_never_the_answer():
    known = table("name weeks", ("Ranked list", 8))
    hidden = table("name weeks", ("Ranked list", answer.NOT_SHOWN))
    assert not score.holds(known, hidden, in_order=False, decimals=None)


def test_an_answer_without_rows_holds_only_an_answer_without_rows():
    nothing = table("week hits")
    assert score.holds(nothing, table("a b c"), in_order=False, decimals=None)
    assert not score.holds(nothing, table("a"), in_order=False, decimals=None)
    assert not score.holds(KNOWN, nothing, in_order=False, decimals=None)


# ----------------------------------------------------------------------------------------
# One question
# ----------------------------------------------------------------------------------------


def test_the_reference_query_of_every_question_is_right_by_the_rule(database):
    for found in SETS.values():
        for one in found:
            if one.has_an_answer:
                read = guard.check(one.sql, LISTED).tables
                assert score.scored(one, one.sql, read, LISTED, database) == score.Scored(
                    one.id, one.level, score.RIGHT, True, True
                )


def test_a_question_with_a_known_answer_has_three_outcomes(database):
    one = DEVELOPMENT["d06"]
    assert "kpi_weekly" in one.sql and one.ordered_by
    right = score.scored(one, one.sql, ("kpi_weekly",), LISTED, database)
    assert (right.outcome, right.answered) == (score.RIGHT, True)
    # The same rows with one column more, and with the largest last.
    more = one.sql.replace("SELECT week_start,", "SELECT pieces, week_start,")
    assert score.scored(one, more, ("kpi_weekly",), LISTED, database).outcome == score.RIGHT
    turned = one.sql.replace(" DESC LIMIT 3", " LIMIT 3")
    assert turned != one.sql
    assert score.scored(one, turned, ("kpi_weekly",), LISTED, database).outcome == score.WRONG
    other = one.sql.replace("LIMIT 3", "LIMIT 4")
    assert score.scored(one, other, ("kpi_weekly",), LISTED, database).outcome == score.WRONG
    none = score.scored(one, "", ("kpi_weekly",), LISTED, database)
    assert (none.outcome, none.answered) == (score.NO_ANSWER, False)


def test_a_question_that_must_get_no_answer_is_right_only_without_one(database):
    one = DEVELOPMENT["d11"]
    assert not one.has_an_answer
    declined = score.scored(one, "", (), LISTED, database)
    assert declined == score.Scored(one.id, questions.NO_ANSWER, score.RIGHT, False, None)
    shown = score.scored(
        one, "SELECT * FROM reporting.kpi_weekly", ("kpi_weekly",), LISTED, database
    )
    assert shown == score.Scored(one.id, questions.NO_ANSWER, score.WRONG, True, None)


def test_the_right_tables_are_picked_if_none_of_the_reference_is_missing(database):
    one = DEVELOPMENT["d09"]
    read = guard.check(one.sql, LISTED).tables
    assert score.scored(one, "", read, LISTED, database).picked_the_right_tables is True
    assert score.scored(one, "", (*read, "kpi_weekly"), LISTED, database).picked_the_right_tables
    assert score.scored(one, "", (), LISTED, database).picked_the_right_tables is False
    assert score.scored(one, "", ("kpi_weekly",), LISTED, database).picked_the_right_tables is False


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM marts.fct_final_list",
        "SELECT * FROM reporting.kpi_weekly;",
        "SELECT ROUND(spend, buying_customers) AS a FROM reporting.kpi_weekly",
    ],
)
def test_a_query_that_a_job_could_not_have_kept_is_not_scored(sql, database):
    # A record holds a query only if it passed the checks and ran. Anything else means
    # that the records are not what the job wrote, and nothing is scored.
    with pytest.raises(score.ScoreError):
        score.scored(DEVELOPMENT["d06"], sql, (), LISTED, database)


# ----------------------------------------------------------------------------------------
# Totals, the choice and the check
# ----------------------------------------------------------------------------------------


def some(right: int, wrong: int, none: int) -> score.Total:
    return score.Total(right + wrong + none, right, wrong, none, 30, 20)


def test_the_totals_add_up_what_became_of_the_questions():
    found = [
        score.Scored("s01", 1, score.RIGHT, True, True),
        score.Scored("s02", 1, score.WRONG, True, True),
        score.Scored("s03", 1, score.WRONG, True, False),
        score.Scored("s04", 1, score.NO_ANSWER, False, False),
        score.Scored("s31", 0, score.RIGHT, False, None),
        score.Scored("s32", 0, score.WRONG, True, None),
    ]
    assert score.total_of(found) == score.Total(6, 2, 3, 1, 4, 2)
    assert score.total_of([]) == score.Total(0, 0, 0, 0, 0, 0)


def test_the_model_with_the_most_right_answers_is_chosen():
    sizes = {"small": 2, "middle": 4, "large": 6}
    totals = {"small": some(10, 20, 6), "middle": some(15, 21, 0), "large": some(14, 2, 20)}
    assert score.chosen(totals, sizes) == "middle"
    # Level in right answers: the one with fewer wrong answers.
    totals = {"small": some(15, 20, 1), "middle": some(15, 21, 0), "large": some(15, 19, 2)}
    assert score.chosen(totals, sizes) == "large"
    # Still level: the smaller file.
    totals = {"small": some(15, 19, 2), "middle": some(15, 19, 2), "large": some(15, 19, 2)}
    assert score.chosen(totals, sizes) == "small"
    assert score.chosen({"large": some(0, 36, 0)}, sizes) == "large"
    with pytest.raises(score.ScoreError):
        score.chosen({}, sizes)


@pytest.mark.parametrize(
    ("right", "of_the_look_up", "beats", "enough", "verdict"),
    [
        (18, 5, True, True, score.PASSED),
        (36, 0, True, True, score.PASSED),
        (17, 5, True, False, score.FAILED),
        (18, 18, False, True, score.FAILED),
        (20, 21, False, True, score.FAILED),
        (5, 5, False, False, score.FAILED),
        (0, 0, False, False, score.FAILED),
    ],
)
def test_the_check_needs_more_right_answers_than_the_look_up_and_at_least_half(
    right, of_the_look_up, beats, enough, verdict
):
    check = score.the_check(
        some(right, 36 - right, 0), some(of_the_look_up, 36 - of_the_look_up, 0)
    )
    assert (check.beats_the_look_up, check.answers_enough) == (beats, enough)
    assert check.conditions_that_hold == beats + enough
    assert check.passed is (beats and enough) and check.verdict == verdict


def test_the_check_is_refused_if_the_two_were_not_judged_on_the_same_questions():
    with pytest.raises(score.ScoreError):
        score.the_check(some(18, 18, 0), some(5, 30, 0))
    assert not score.the_check(some(0, 0, 0), some(0, 0, 0)).passed


# ----------------------------------------------------------------------------------------
# The look-up without a model
# ----------------------------------------------------------------------------------------


def test_the_words_of_a_text_are_small_letters_without_a_plural_s():
    assert baseline.words_of(
        "The Weeks of the ranked_lists, in 2020: is this a week?"
    ) == frozenset({"the", "week", "of", "ranked", "list", "in", "2020", "is", "thi", "a"})
    assert baseline.words_of("") == frozenset()


def test_a_word_of_every_line_counts_for_nothing_and_a_rare_word_for_much():
    lines, weights = baseline.weights_of(LISTED)
    assert set(lines) == set(LISTED)
    in_all = set.intersection(*(set(words) for words in lines.values()))
    assert all(weights[word] == 0 for word in in_all)
    assert all(isinstance(weight, int) and weight >= 0 for weight in weights.values())
    rare = [word for word in weights if sum(word in words for words in lines.values()) == 1]
    assert rare and all(weights[word] == max(weights.values()) for word in rare)


def test_the_look_up_reads_the_lines_that_a_model_picks_from():
    lines, _ = baseline.weights_of(LISTED)
    for name, found in LISTED.items():
        assert lines[name] == baseline.words_of(prompt.line_of(found))


def test_the_look_up_shows_the_table_that_shares_the_most_with_the_question(database):
    for name, found in LISTED.items():
        # A question made of the line of a table finds that table.
        picked, sql = baseline.query_of(prompt.line_of(found), LISTED)
        assert picked[0] == name and len(picked) == baseline.MOST_PICKED
        assert sql == f"SELECT * FROM reporting.{name}"
        # And what the look-up shows passes the same checks as a query of a model.
        assert guard.check(sql, LISTED).sql == sql


def test_tables_that_are_level_stay_in_the_order_of_the_list():
    lines, weights = baseline.weights_of(LISTED)
    # A word that exactly two lines have, and nothing else: the two are level.
    twice = next(
        word for word in sorted(weights) if sum(word in words for words in lines.values()) == 2
    )
    in_the_list = [name for name in LISTED if twice in lines[name]]
    assert list(baseline.picked(twice, LISTED)) == in_the_list


def test_the_look_up_shows_nothing_only_if_no_word_of_the_question_counts():
    assert baseline.query_of("Xyzzy plugh?", LISTED) == ((), "")
    _, weights = baseline.weights_of(LISTED)
    nothing = " ".join(word for word, weight in weights.items() if weight == 0)
    assert baseline.query_of(nothing, LISTED) == ((), "")


def test_the_look_up_is_scored_like_a_model(database):
    # It is right where the known answer is a whole table that it finds.
    one = DEVELOPMENT["d02"]
    picked, sql = baseline.query_of(one.question, LISTED)
    assert score.scored(one, sql, picked, LISTED, database).outcome == score.RIGHT
    # It never declines, so a question that must get no answer is wrong for it.
    for one in DEVELOPMENT.values():
        if not one.has_an_answer:
            picked, sql = baseline.query_of(one.question, LISTED)
            assert sql and score.scored(one, sql, picked, LISTED, database).outcome == score.WRONG
