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


def log_of(records, noise: bool = True) -> str:
    """The records as the log of a job on GitHub holds them: a time in front of each line."""
    lines = ["The model: a made-up one. The sets: selection, judging.", "Picked for question 1."]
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
    practice = log_of(records_of(knows_it, (questions.DEVELOPMENT,)))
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
    # The same log is no log of the test.
    assert judged.main(arguments) == 1
    assert not (folder / judged.SOURCE_FILE).exists()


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
# The outcome in a few lines
# ----------------------------------------------------------------------------------------


def test_the_outcome_is_written_from_the_records_and_read_back(tmp_path, database, capsys):
    save(tmp_path, {MODELS[0]: declines, MODELS[1]: knows_it})
    found = judged.results(tmp_path, SETS, LISTED, database)
    content = judged.result_of(found)
    assert content == {
        "what": content["what"],
        "chosen": MODELS[1],
        "questions": len(SETS[questions.JUDGING]),
        "right": len(SETS[questions.JUDGING]),
        "right_of_the_look_up": found.total(judged.LOOK_UP, questions.JUDGING).right,
        "verdict": score.PASSED,
    }
    assert judged.main(["--result", "--folder", str(tmp_path)]) == 0
    assert f"Wrote {tmp_path / judged.RESULT_FILE}." in capsys.readouterr().out
    assert judged.result(tmp_path) == content
    text = (tmp_path / judged.RESULT_FILE).read_text(encoding="utf-8")
    assert text == json.dumps(content, indent=2) + "\n"


def test_a_practice_run_has_no_outcome(tmp_path, database):
    practice = (questions.DEVELOPMENT,)
    save(tmp_path, {MODELS[0]: knows_it}, practice)
    found = judged.results(tmp_path, SETS, LISTED, database)
    assert found.set_names == practice
    total = found.total(MODELS[0], questions.DEVELOPMENT)
    assert total.right == total.questions == len(SETS[questions.DEVELOPMENT])
    with pytest.raises(judged.JudgedError, match="not the records of the test"):
        judged.result_of(found)
    assert judged.main(["--result", "--folder", str(tmp_path)]) == 1
    assert not (tmp_path / judged.RESULT_FILE).exists()
