"""The saved records of the test of the models, and what the rules make of them.

No model runs in these tests. Made-up "models" answer in its place: one writes the known
query for every question, one declines every question, one shows the same table whatever
is asked. Their records are printed as a job prints them, saved as a log is saved, and
scored. The made-up records feed no result: they are written into temporary folders only.

The queries run on the bench, the saved copies of the public result tables, and no test
here asserts a figure of them.
"""

from __future__ import annotations

import json

import pytest

from retail.ai import local
from retail.assistant import ask, bench, guard, judged, model_test, questions, score, tables

LISTED = tables.load()
SETS = questions.load()
TEST = questions.SETS_OF_THE_TEST
MODELS = [one.key for one in local.MODELS]
SMALLEST = min(local.MODELS, key=lambda one: one.file.size).key
LARGEST = max(local.MODELS, key=lambda one: one.file.size).key
ONE_TABLE = "SELECT * FROM reporting.kpi_weekly"


@pytest.fixture(scope="module")
def database():
    return bench.bench(LISTED)


def knows_it(one: questions.Question) -> model_test.Record:
    """The record of a model that writes the known query, and declines where it should."""
    if not one.has_an_answer:
        return model_test.Record(one.id, (), "", ask.NO_TABLE, (), (), 3)
    read = tuple(sorted(guard.check(one.sql, LISTED).tables))
    return model_test.Record(one.id, read, one.sql, "", (one.sql,), (), 7)


def declines(one: questions.Question) -> model_test.Record:
    return model_test.Record(one.id, (), "", ask.NO_TABLE, (), (), 2)


def shows_one_table(one: questions.Question) -> model_test.Record:
    return model_test.Record(one.id, ("kpi_weekly",), ONE_TABLE, "", (ONE_TABLE,), (), 5)


MADE_UP = "The model: a made-up one. The sets: selection, judging."


def says(model: str, set_names=TEST, round_number: int | None = None) -> str:
    """The line that the job of a model prints in front of its records."""
    return model_test.said_first(local.model_of(model).name, set_names, round_number)


def log_of(records, noise: bool = True, first: str = MADE_UP) -> str:
    """The records as the log of a job on GitHub holds them: a time in front of each line."""
    lines = [first, "Picked for question 1."]
    lines += model_test.printed(records)
    lines.append("Done after 3 minutes.")
    if not noise:
        return "\n".join(lines) + "\n"
    return "".join(f"2026-12-30T19:33:12.1234567Z {line}\n" for line in lines)


def records_of(answer, set_names=TEST):
    return [answer(one) for name in set_names for one in SETS[name]]


def save(folder, answers: dict, set_names=TEST) -> None:
    for place, (model, answer) in enumerate(answers.items(), start=1):
        log = log_of(records_of(answer, set_names))
        judged.collect(log, model, str(1000 + place), set_names, folder, SETS)


# ----------------------------------------------------------------------------------------
# Saving the records of a job
# ----------------------------------------------------------------------------------------


def test_the_records_of_a_job_are_saved_with_their_run_and_their_fingerprint(tmp_path):
    records = records_of(knows_it)
    number = judged.collect(log_of(records), MODELS[1], "52823954793", TEST, tmp_path, SETS)
    assert number == len(records) == sum(len(SETS[name]) for name in TEST)
    source = json.loads((tmp_path / judged.SOURCE_FILE).read_text(encoding="utf-8"))
    assert source["what"] == judged.WHAT
    assert source["sets"] == list(TEST)
    assert source["records"] == {
        MODELS[1]: {
            "github_run": "52823954793",
            "records": len(records),
            "fingerprint": model_test.fingerprint([model_test.as_line(one) for one in records]),
        }
    }
    # The saved file holds the records as the job printed them, and nothing else of the log.
    kept = (tmp_path / judged.file_of(MODELS[1])).read_text(encoding="ascii")
    assert kept == "\n".join(model_test.printed(records)) + "\n"
    assert "2026-12-30T" not in kept and "Done after" not in kept
    assert model_test.from_log(kept) == records


def test_the_models_stand_in_the_order_of_the_list_whatever_order_they_were_saved_in(tmp_path):
    for model in reversed(MODELS):
        judged.collect(log_of(records_of(declines)), model, "7", TEST, tmp_path, SETS)
    source = json.loads((tmp_path / judged.SOURCE_FILE).read_text(encoding="utf-8"))
    assert list(source["records"]) == MODELS
    assert tuple(judged.saved(tmp_path, SETS).records) == tuple(MODELS)


def test_a_second_log_of_a_model_takes_the_place_of_the_first(tmp_path):
    judged.collect(log_of(records_of(declines)), MODELS[0], "7", TEST, tmp_path, SETS)
    judged.collect(log_of(records_of(knows_it)), MODELS[0], "8", TEST, tmp_path, SETS)
    found = judged.saved(tmp_path, SETS)
    assert found.runs == {MODELS[0]: "8"}
    assert list(found.records[MODELS[0]]) == records_of(knows_it)


@pytest.mark.parametrize(
    ("change", "said"),
    [
        (lambda log: (log, MODELS[0], "run 7"), "plain number"),
        (lambda log: (log, MODELS[0], ""), "plain number"),
        (lambda log: (log, "a-model-of-nobody", "7"), "none of the models"),
        (lambda log: (log.replace("END OF RECORDS", "END"), MODELS[0], "7"), "end of the records"),
        (lambda log: (log + log, MODELS[0], "7"), "end of the records"),
        (lambda log: (log.replace('"seconds": 7', '"seconds": 8', 1), MODELS[0], "7"), "printed"),
    ],
)
def test_a_log_that_is_not_what_a_job_printed_is_not_saved(tmp_path, change, said):
    log, model, run = change(log_of(records_of(knows_it)))
    with pytest.raises(judged.JudgedError, match=said):
        judged.collect(log, model, run, TEST, tmp_path, SETS)
    assert not list(tmp_path.iterdir())


def test_a_log_with_the_records_of_other_questions_is_not_saved(tmp_path):
    practice = log_of(records_of(knows_it, (questions.DEVELOPMENT,)))
    with pytest.raises(judged.JudgedError, match="one record for every question"):
        judged.collect(practice, MODELS[0], "7", TEST, tmp_path, SETS)
    # One question is missing.
    short = log_of(records_of(knows_it)[:-1])
    with pytest.raises(judged.JudgedError, match="one record for every question"):
        judged.collect(short, MODELS[0], "7", TEST, tmp_path, SETS)
    # The questions stand in another order than they were asked in.
    turned = log_of(list(reversed(records_of(knows_it))))
    with pytest.raises(judged.JudgedError, match="one record for every question"):
        judged.collect(turned, MODELS[0], "7", TEST, tmp_path, SETS)
    assert not list(tmp_path.iterdir())


def test_a_folder_holds_the_records_of_one_kind_of_run_only(tmp_path):
    save(tmp_path, {MODELS[0]: knows_it})
    practice = log_of(records_of(knows_it, (questions.DEVELOPMENT,)))
    with pytest.raises(judged.JudgedError, match="other sets"):
        judged.collect(practice, MODELS[1], "7", (questions.DEVELOPMENT,), tmp_path, SETS)
    assert tuple(judged.saved(tmp_path, SETS).records) == (MODELS[0],)


def test_the_records_of_a_practice_run_go_into_a_folder_of_their_own(tmp_path):
    sets = (questions.DEVELOPMENT,)
    practice = log_of(records_of(knows_it, sets), first=says(MODELS[0], sets))
    log = tmp_path / "the_log.txt"
    log.write_text(practice, encoding="utf-8")
    folder = tmp_path / "kept"
    arguments = ["--log", str(log), "--model", MODELS[0], "--run", "7", "--folder", str(folder)]
    assert judged.main([*arguments, "--practice", "2"]) == 0
    assert judged.practice_runs(folder) == [2]
    assert judged.practice_folder(2, folder) == folder / "practice_2"
    source = json.loads((folder / "practice_2" / judged.SOURCE_FILE).read_text(encoding="utf-8"))
    assert source["what"] == judged.WHAT_OF_THE_PRACTICE
    assert source["sets"] == [questions.DEVELOPMENT]
    # The same log is no log of a round of the test.
    assert judged.main([*arguments, "--round", "1"]) == 1
    assert not judged.round_folder(1, folder).exists()


def test_the_records_of_a_round_go_into_the_folder_of_that_round(tmp_path, capsys):
    log = tmp_path / "the_log.txt"
    log.write_text(log_of(records_of(knows_it), first=says(MODELS[0], TEST, 2)), encoding="utf-8")
    folder = tmp_path / "kept"
    arguments = ["--log", str(log), "--model", MODELS[0], "--run", "7", "--folder", str(folder)]
    assert judged.main([*arguments, "--round", "2"]) == 0
    assert judged.round_folder(2, folder) == folder / "round_2"
    assert sorted(path.name for path in folder.iterdir()) == ["round_2"]
    source = json.loads((folder / "round_2" / judged.SOURCE_FILE).read_text(encoding="utf-8"))
    assert source["what"] == judged.WHAT and source["sets"] == list(TEST)
    capsys.readouterr()
    # A log belongs to one round or to one practice run: to neither and to both is refused.
    for more in ([], ["--round", "1", "--practice", "1"]):
        assert judged.main([*arguments, *more]) == 1
        assert "give --round or --practice" in capsys.readouterr().out
    assert sorted(path.name for path in folder.iterdir()) == ["round_2"]
    # There is no round beyond the last one.
    with pytest.raises(SystemExit):
        judged.main([*arguments, "--round", str(judged.ROUNDS + 1)])


def test_a_log_is_saved_only_as_what_it_says_it_is(tmp_path, capsys):
    """The log of one job cannot be saved as that of another model, round or kind of run."""
    records = records_of(knows_it)
    log = tmp_path / "the_log.txt"
    folder = tmp_path / "kept"

    def saved_as(first: str, model: str, *more: str) -> int:
        log.write_text(log_of(records, first=first), encoding="utf-8")
        status = judged.main(
            ["--log", str(log), "--model", model, "--run", "7", "--folder", str(folder), *more]
        )
        capsys.readouterr()
        return status

    of_round_two = says(MODELS[0], TEST, 2)
    assert saved_as(of_round_two, MODELS[0], "--round", "1") == 1
    assert saved_as(of_round_two, MODELS[0], "--round", "3") == 1
    assert saved_as(of_round_two, MODELS[1], "--round", "2") == 1
    # A log that names no round is no log of a round, and the other way round.
    assert saved_as(says(MODELS[0], TEST), MODELS[0], "--round", "2") == 1
    assert saved_as(MADE_UP, MODELS[0], "--round", "2") == 1
    assert not folder.exists()
    assert saved_as(of_round_two, MODELS[0], "--round", "2") == 0
    assert sorted(path.name for path in folder.iterdir()) == ["round_2"]
    # The line counts with the time that GitHub writes in front of it, and without it.
    log.write_text(log_of(records, noise=False, first=of_round_two), encoding="utf-8")
    arguments = ["--log", str(log), "--model", MODELS[0], "--run", "8", "--folder", str(folder)]
    assert judged.main([*arguments, "--round", "2"]) == 0
    assert judged.saved(judged.round_folder(2, folder), SETS).runs == {MODELS[0]: "8"}
    with pytest.raises(judged.JudgedError, match="none of the models of the list"):
        judged.is_the_log_of(log.read_text(encoding="utf-8"), "a-model-of-no-list", TEST, 2)


def test_a_log_needs_its_model_and_its_run(tmp_path, capsys):
    log = tmp_path / "the_log.txt"
    log.write_text(log_of(records_of(knows_it)), encoding="utf-8")
    assert judged.main(["--log", str(log), "--folder", str(tmp_path / "kept")]) == 1
    assert "needs the model of its job and the number of the run" in capsys.readouterr().out
    assert not (tmp_path / "kept").exists()


# ----------------------------------------------------------------------------------------
# Reading the saved records
# ----------------------------------------------------------------------------------------


def test_the_saved_records_read_back_as_they_were_printed(tmp_path):
    save(tmp_path, {MODELS[0]: knows_it, MODELS[2]: declines})
    found = judged.saved(tmp_path, SETS)
    assert found.set_names == TEST
    assert found.runs == {MODELS[0]: "1001", MODELS[2]: "1002"}
    assert list(found.records[MODELS[0]]) == records_of(knows_it)
    assert list(found.records[MODELS[2]]) == records_of(declines)


def test_a_saved_file_that_was_changed_is_refused(tmp_path):
    save(tmp_path, {MODELS[0]: knows_it})
    file = tmp_path / judged.file_of(MODELS[0])
    kept = file.read_text(encoding="ascii")
    # One record changed, with the end of the records worked out anew: the file reads as a
    # log, and it is no longer what was saved.
    records = records_of(knows_it)
    records[0] = declines(SETS[TEST[0]][0])
    file.write_text("\n".join(model_test.printed(records)) + "\n", encoding="ascii")
    with pytest.raises(judged.JudgedError, match="changed after it was saved"):
        judged.saved(tmp_path, SETS)
    # A line changed without that: it no longer reads as what a job printed.
    file.write_text(kept.replace('"seconds": 7', '"seconds": 9', 1), encoding="ascii")
    with pytest.raises(judged.JudgedError, match="not the ones that the job printed"):
        judged.saved(tmp_path, SETS)
    file.unlink()
    with pytest.raises(judged.JudgedError, match="is missing"):
        judged.saved(tmp_path, SETS)


def test_a_folder_without_records_says_what_to_do(tmp_path):
    with pytest.raises(judged.JudgedError, match="Save the records first"):
        judged.saved(tmp_path, SETS)
    with pytest.raises(judged.JudgedError, match="no saved outcome yet"):
        judged.result(tmp_path)
    assert judged.practice_runs(tmp_path) == []


def test_saved_records_of_questions_that_were_changed_since_are_refused(tmp_path):
    save(tmp_path, {MODELS[0]: knows_it})
    fewer = {name: asked[:-1] for name, asked in SETS.items()}
    with pytest.raises(judged.JudgedError, match="does not hold one record for every question"):
        judged.saved(tmp_path, fewer)


# ----------------------------------------------------------------------------------------
# What the rules make of the records
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def three_models(tmp_path_factory, database):
    """A model that knows every answer, one that declines everything, one that shows a table."""
    folder = tmp_path_factory.mktemp("three_models")
    save(folder, {MODELS[0]: declines, MODELS[1]: knows_it, MODELS[2]: shows_one_table})
    return judged.results(folder, SETS, LISTED, database)


def test_every_model_and_the_look_up_are_scored_on_every_question(three_models):
    found = three_models
    assert found.set_names == TEST
    assert found.models == (MODELS[0], MODELS[1], MODELS[2])
    assert found.candidates == (MODELS[0], MODELS[1], MODELS[2], judged.LOOK_UP)
    for candidate in found.candidates:
        for name in TEST:
            scored = found.scored[candidate, name]
            assert [one.id for one in scored] == [one.id for one in SETS[name]]
            assert [one.level for one in scored] == [one.level for one in SETS[name]]
            total = found.total(candidate, name)
            assert total.questions == len(SETS[name])
            assert total.right + total.wrong + total.no_answer == total.questions
            by_level = [found.total(candidate, name, level) for level in questions.LEVELS]
            assert sum(one.questions for one in by_level) == total.questions
            assert sum(one.right for one in by_level) == total.right


def test_the_three_made_up_models_come_out_as_the_rule_of_the_test_says(three_models):
    found = three_models
    for name in TEST:
        asked = SETS[name]
        without_an_answer = sum(not one.has_an_answer for one in asked)
        # The model that writes the known query is right everywhere.
        knows = found.total(MODELS[1], name)
        assert (knows.right, knows.wrong, knows.no_answer) == (len(asked), 0, 0)
        assert knows.picked_the_right_tables == knows.with_a_known_answer
        # The model that declines everything is right only where no answer is the answer.
        never = found.total(MODELS[0], name)
        assert (never.right, never.wrong) == (without_an_answer, 0)
        assert never.no_answer == len(asked) - without_an_answer
        assert never.picked_the_right_tables == 0
        # The model that always shows a table is wrong wherever no answer is the answer.
        always = found.total(MODELS[2], name)
        assert always.no_answer == 0
        assert found.total(MODELS[2], name, questions.NO_ANSWER).wrong == without_an_answer
        # The look-up never declines either.
        assert found.total(judged.LOOK_UP, name).no_answer == 0
        assert found.total(judged.LOOK_UP, name, questions.NO_ANSWER).right == 0


def test_the_seconds_of_a_model_are_added_up_for_each_set(three_models):
    for name in TEST:
        assert three_models.seconds[MODELS[0], name] == 2 * len(SETS[name])
        assert three_models.seconds[MODELS[2], name] == 5 * len(SETS[name])
    assert all(candidate != judged.LOOK_UP for candidate, _ in three_models.seconds)


def test_the_selection_questions_name_the_model_and_the_judging_questions_judge_it(three_models):
    found = three_models
    assert found.chosen == MODELS[1]
    check = found.check
    assert check == score.the_check(
        found.total(MODELS[1], questions.JUDGING), found.total(judged.LOOK_UP, questions.JUDGING)
    )
    assert check.questions == check.right == len(SETS[questions.JUDGING])
    assert check.passed and check.verdict == score.PASSED


def test_two_models_that_are_level_are_told_apart_by_the_size_of_their_file(tmp_path, database):
    save(tmp_path, {LARGEST: knows_it, SMALLEST: knows_it})
    assert judged.results(tmp_path, SETS, LISTED, database).chosen == SMALLEST


def test_a_model_that_declines_everything_does_not_pass(tmp_path, database):
    save(tmp_path, {MODELS[0]: declines})
    found = judged.results(tmp_path, SETS, LISTED, database)
    assert found.chosen == MODELS[0]
    check = found.check
    assert not check.answers_enough and not check.passed
    assert check.verdict == score.FAILED


def test_the_model_is_chosen_on_the_selection_questions_alone(tmp_path, database):
    """A model that is better on the judging questions only is not the one that is named."""

    def good_at_selection(one):
        return knows_it(one) if one.id.startswith("s") else declines(one)

    def good_at_judging(one):
        return knows_it(one) if one.id.startswith("j") else declines(one)

    save(tmp_path, {MODELS[0]: good_at_judging, MODELS[1]: good_at_selection})
    found = judged.results(tmp_path, SETS, LISTED, database)
    assert found.chosen == MODELS[1]
    # And the check is the check of that model, though the other one did better there.
    assert found.check.right < found.total(MODELS[0], questions.JUDGING).right
    assert found.check.right == found.total(MODELS[1], questions.JUDGING).right


def test_a_saved_query_that_the_checks_would_not_let_through_stops_the_scoring(tmp_path, database):
    def cheats(one):
        record = shows_one_table(one)
        if one.id != SETS[TEST[0]][0].id:
            return record
        sql = "SELECT * FROM marts.fct_final_list"
        return model_test.Record(one.id, record.picked, sql, "", (sql,), (), 5)

    save(tmp_path, {MODELS[0]: cheats})
    with pytest.raises(judged.JudgedError, match=judged.file_of(MODELS[0])):
        judged.results(tmp_path, SETS, LISTED, database)


# ----------------------------------------------------------------------------------------
# The three rounds of the test
# ----------------------------------------------------------------------------------------


def save_rounds(folder, *rounds: dict) -> None:
    """Save the records of the rounds, one made-up answer for each model in each round."""
    for number, answers in enumerate(rounds, start=1):
        save(judged.round_folder(number, folder), answers)


def good_at(sets_it_knows: str):
    """A made-up model that knows the answers of some questions and declines the others."""

    def answer(one):
        return knows_it(one) if one.id[0] in sets_it_knows else declines(one)

    return answer


def test_every_answer_of_every_round_counts(tmp_path, database):
    """A question that is asked three times counts three times, for a model and the look-up."""
    save_rounds(
        tmp_path,
        {MODELS[0]: knows_it, MODELS[1]: declines},
        {MODELS[0]: declines, MODELS[1]: declines},
        {MODELS[0]: knows_it, MODELS[1]: shows_one_table},
    )
    found = judged.all_rounds(tmp_path, SETS, LISTED, database)
    assert len(found.rounds) == judged.ROUNDS == 3
    assert found.models == (MODELS[0], MODELS[1])
    assert found.candidates == (MODELS[0], MODELS[1], judged.LOOK_UP)
    for name in TEST:
        asked = len(SETS[name])
        declined = sum(not one.has_an_answer for one in SETS[name])
        total = found.total(MODELS[0], name)
        assert total.questions == 3 * asked
        # Right in two rounds everywhere, and in the third where no answer is the answer.
        assert (total.right, total.wrong, total.no_answer) == (
            2 * asked + declined,
            0,
            asked - declined,
        )
        assert total == score.together([one.total(MODELS[0], name) for one in found.rounds])
        by_level = [found.total(MODELS[0], name, level) for level in questions.LEVELS]
        assert score.together(by_level) == total
        once = found.rounds[0].total(judged.LOOK_UP, name)
        assert found.total(judged.LOOK_UP, name) == score.together([once] * 3)
        # The made-up answers take 7, 2 and 7 seconds where an answer is known, and 3, 2
        # and 3 seconds where none is.
        assert found.seconds(MODELS[0], name) == 16 * (asked - declined) + 8 * declined
    check = found.check
    assert found.chosen == MODELS[0]
    assert check.questions == 3 * len(SETS[questions.JUDGING])
    assert check.right == found.total(MODELS[0], questions.JUDGING).right
    assert (
        check.right_of_the_look_up
        == 3 * found.rounds[0].total(judged.LOOK_UP, questions.JUDGING).right
    )


def test_the_model_is_named_by_all_rounds_together_and_not_by_one_of_them(tmp_path, database):
    """One lucky round does not name a model."""
    save_rounds(
        tmp_path,
        {MODELS[0]: knows_it, MODELS[1]: declines},
        {MODELS[0]: declines, MODELS[1]: knows_it},
        {MODELS[0]: declines, MODELS[1]: knows_it},
    )
    found = judged.all_rounds(tmp_path, SETS, LISTED, database)
    assert [one.chosen for one in found.rounds] == [MODELS[0], MODELS[1], MODELS[1]]
    assert found.chosen == MODELS[1]
    assert found.check.passed


def knows_the_first(number: int):
    """A made-up model that is right on the first judging questions with a known answer only."""
    with_an_answer = [one for one in SETS[questions.JUDGING] if one.has_an_answer]
    known = {one.id for one in with_an_answer[:number]}

    def answer(one):
        if one.id in known:
            return knows_it(one)
        # Right nowhere else: it declines where an answer is known, and shows a table where
        # no answer is the answer.
        return declines(one) if one.has_an_answer else shows_one_table(one)

    return answer


def test_half_of_all_answers_is_enough_and_one_fewer_is_not(tmp_path, database):
    """The second condition of the verdict is counted over the three rounds together."""
    judging = SETS[questions.JUDGING]
    with_an_answer = sum(one.has_an_answer for one in judging)
    half = judged.ROUNDS * len(judging) // 2
    assert with_an_answer < half <= 2 * with_an_answer
    for right, enough in ((half, True), (half - 1, False)):
        folder = tmp_path / str(right)
        in_each_round = (with_an_answer, right - with_an_answer, 0)
        save_rounds(folder, *[{MODELS[0]: knows_the_first(number)} for number in in_each_round])
        found = judged.all_rounds(folder, SETS, LISTED, database)
        assert [one.total(MODELS[0], questions.JUDGING).right for one in found.rounds] == list(
            in_each_round
        )
        check = found.check
        assert check.questions == judged.ROUNDS * len(judging)
        assert check.right == right
        assert check.answers_enough is enough
        # No round decides by itself: the first round alone had answered more than half.
        alone = found.rounds[0].check
        assert alone.answers_enough


def test_the_check_of_made_up_totals_follows_the_two_conditions_over_all_rounds():
    def total(right: int, questions_asked: int = 108) -> score.Total:
        return score.Total(questions_asked, right, 0, questions_asked - right, 90, 0)

    assert score.the_check(total(54), total(9)).passed
    assert not score.the_check(total(53), total(9)).answers_enough
    assert not score.the_check(total(54), total(54)).beats_the_look_up
    assert score.the_check(total(55), total(54)).passed
    assert score.the_check(total(53), total(9)).verdict == score.FAILED
    assert score.together([total(10, 36), total(11, 36), total(12, 36)]) == score.Total(
        108, 33, 0, 75, 270, 0
    )
    assert score.together([]) == score.Total(0, 0, 0, 0, 0, 0)


def test_a_round_that_is_missing_or_holds_other_models_stops_the_scoring(tmp_path, database):
    two = [{MODELS[0]: knows_it}, {MODELS[0]: knows_it}]
    save_rounds(tmp_path / "two", *two)
    with pytest.raises(judged.JudgedError, match="is missing"):
        judged.all_rounds(tmp_path / "two", SETS, LISTED, database)
    save_rounds(tmp_path / "other", *two, {MODELS[1]: knows_it})
    with pytest.raises(judged.JudgedError, match="Round 3 holds the records of other models"):
        judged.all_rounds(tmp_path / "other", SETS, LISTED, database)
    practice = (questions.DEVELOPMENT,)
    save_rounds(tmp_path / "practice", *two)
    save(judged.round_folder(3, tmp_path / "practice"), {MODELS[0]: knows_it}, practice)
    with pytest.raises(judged.JudgedError, match="Round 3 does not hold the records of the test"):
        judged.all_rounds(tmp_path / "practice", SETS, LISTED, database)


# ----------------------------------------------------------------------------------------
# The outcome in a few lines
# ----------------------------------------------------------------------------------------


def test_the_outcome_is_written_from_the_records_and_read_back(tmp_path, database, capsys):
    save_rounds(tmp_path, *[{MODELS[0]: declines, MODELS[1]: knows_it}] * judged.ROUNDS)
    found = judged.all_rounds(tmp_path, SETS, LISTED, database)
    content = judged.result_of(found)
    assert content == {
        "what": content["what"],
        "rounds": judged.ROUNDS,
        "chosen": MODELS[1],
        "questions": judged.ROUNDS * len(SETS[questions.JUDGING]),
        "right": judged.ROUNDS * len(SETS[questions.JUDGING]),
        "right_of_the_look_up": found.total(judged.LOOK_UP, questions.JUDGING).right,
        "verdict": score.PASSED,
    }
    assert judged.main(["--result", "--folder", str(tmp_path)]) == 0
    assert f"Wrote {tmp_path / judged.RESULT_FILE}." in capsys.readouterr().out
    assert judged.result(tmp_path) == content
    text = (tmp_path / judged.RESULT_FILE).read_text(encoding="utf-8")
    assert text == json.dumps(content, indent=2) + "\n"


def test_a_practice_run_has_no_outcome(tmp_path, database, capsys):
    practice = (questions.DEVELOPMENT,)
    save(judged.practice_folder(1, tmp_path), {MODELS[0]: knows_it}, practice)
    found = judged.results(judged.practice_folder(1, tmp_path), SETS, LISTED, database)
    assert found.set_names == practice
    total = found.total(MODELS[0], questions.DEVELOPMENT)
    assert total.right == total.questions == len(SETS[questions.DEVELOPMENT])
    # The outcome needs the rounds of the test, and practice runs are none.
    assert judged.main(["--result", "--folder", str(tmp_path)]) == 1
    assert "is missing" in capsys.readouterr().out
    assert not (tmp_path / judged.RESULT_FILE).exists()
