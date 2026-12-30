"""The job of the test of the models: a model answers the questions, and records are kept.

No model runs in these tests. A stand-in answers in its place: it knows the reference
query of every question and can be told to answer well, badly or not at all. The tests
make sure that the job asks in the order that it promises, keeps what the model wrote
without scoring it, and that the records can be read back from a log only if every one of
them is there as it was printed.
"""

from __future__ import annotations

import json

import pytest

from retail.ai import local, setting
from retail.assistant import ask, bench, guard, model_test, prompt, questions, tables

LISTED = tables.load()
SETS = questions.load()
DEVELOPMENT = SETS[questions.DEVELOPMENT]


@pytest.fixture(scope="module")
def database():
    return bench.bench(LISTED)


@pytest.fixture
def try_out(database):
    return lambda checked: bench.run(database, checked)


def question_of(messages: prompt.Messages) -> questions.Question:
    asked = messages[1]["content"].split("Question: ")[-1]
    return next(one for found in SETS.values() for one in found if one.question == asked)


def a_model_that_knows_the_answers(told: list | None = None):
    """A stand-in that picks the tables of the reference and writes the reference query."""

    def answer(messages: prompt.Messages, most_tokens: int) -> str:
        one = question_of(messages)
        if told is not None:
            told.append((one.id, most_tokens))
        if not one.has_an_answer:
            return prompt.NONE
        if most_tokens == prompt.TOKENS_TO_PICK:
            return ", ".join(guard.check(one.sql, LISTED).tables)
        return f"```sql\n{one.sql}\n```"

    return answer


def silent(text: str) -> None:
    pass


# ----------------------------------------------------------------------------------------
# Asking
# ----------------------------------------------------------------------------------------


def test_the_model_picks_for_every_question_before_it_writes_for_any(try_out):
    told = []
    model_test.answers_of(
        DEVELOPMENT, LISTED, a_model_that_knows_the_answers(told), try_out, say=silent
    )
    picks = [most for _, most in told[: len(DEVELOPMENT)]]
    assert picks == [prompt.TOKENS_TO_PICK] * len(DEVELOPMENT)
    assert [name for name, _ in told[: len(DEVELOPMENT)]] == [one.id for one in DEVELOPMENT]
    writes = told[len(DEVELOPMENT) :]
    assert writes and all(most == prompt.TOKENS_TO_WRITE for _, most in writes)
    # The model is not asked to write for a question for which it picked no table.
    with_an_answer = {one.id for one in DEVELOPMENT if one.has_an_answer}
    assert {name for name, _ in writes} == with_an_answer


def test_questions_on_the_same_tables_are_written_one_after_the_other(try_out):
    told = []
    model_test.answers_of(
        DEVELOPMENT, LISTED, a_model_that_knows_the_answers(told), try_out, say=silent
    )
    by_id = {one.id: one for one in DEVELOPMENT}
    read = [guard.check(by_id[name].sql, LISTED).tables for name, _ in told[len(DEVELOPMENT) :]]
    assert read == sorted(read)


def test_the_records_come_back_in_the_order_of_the_questions_and_hold_no_score(try_out):
    records = model_test.answers_of(
        DEVELOPMENT, LISTED, a_model_that_knows_the_answers(), try_out, say=silent
    )
    assert [record.id for record in records] == [one.id for one in DEVELOPMENT]
    for record, one in zip(records, DEVELOPMENT, strict=True):
        assert record.sql == one.sql
        assert bool(record.refusal) != bool(record.sql)
        assert record.seconds >= 0
    parts = set(json.loads(model_test.as_line(records[0])))
    assert parts == {"id", "picked", "pick", "sql", "refusal", "written", "reasons", "seconds"}


def test_a_record_keeps_what_the_model_wrote_also_when_no_query_came_of_it(try_out):
    bad = "SELECT * FROM marts.fct_final_list"
    one = DEVELOPMENT[0]

    def answer(messages, most_tokens):
        return "kpi_weekly" if most_tokens == prompt.TOKENS_TO_PICK else bad

    (record,) = model_test.answers_of([one], LISTED, answer, try_out, say=silent)
    assert record.sql == "" and record.refusal.startswith(ask.MAY_NOT_RUN)
    assert record.written == (bad, bad) and len(record.reasons) == ask.TRIES
    assert record.picked == ("kpi_weekly",) and record.pick == "kpi_weekly"


def test_a_record_keeps_what_the_model_wrote_when_it_picked_as_plain_text(try_out):
    """Also when no table came of it: then the record shows what stood in its place."""
    talk = "To answer this, we need\tthe table that shows\nthe caf\u00e9 of each week " + "x" * 600
    two = [one for one in DEVELOPMENT if one.has_an_answer][:2]

    def answer(messages, most_tokens):
        if most_tokens != prompt.TOKENS_TO_PICK:
            return "none"
        return talk if question_of(messages).id == two[0].id else " kpi_weekly,\nreplay_weekly "

    first, second = model_test.answers_of(two, LISTED, answer, try_out, say=silent)
    assert first.picked == () and first.refusal == ask.NO_TABLE
    assert first.pick.startswith("To answer this, we need the table that shows the caf of each")
    # The model named no table, so it was asked once more, and both answers are kept.
    once, again = first.pick.split(ask.ASKED_AGAIN)
    assert once == again and len(once) == ask.MOST_CHARACTERS_OF_ONE_PICK
    assert len(first.pick) <= ask.MOST_CHARACTERS_OF_A_PICK and first.pick.isascii()
    assert second.picked == ("kpi_weekly", "replay_weekly")
    assert second.pick == "kpi_weekly, replay_weekly"
    assert model_test.from_line(model_test.as_line(first)) == first


def test_a_request_without_a_usable_answer_costs_one_question_and_not_the_job(try_out):
    """The job goes on with the next question, and the record says what happened."""
    knows = a_model_that_knows_the_answers()
    with_an_answer = [one for one in DEVELOPMENT if one.has_an_answer]
    no_pick, no_query = with_an_answer[0], with_an_answer[1]

    def answer(messages, most_tokens):
        one = question_of(messages)
        picking = most_tokens == prompt.TOKENS_TO_PICK
        if (one.id, picking) in ((no_pick.id, True), (no_query.id, False)):
            raise setting.NoUsableAnswer("The model answered with status 400: too long")
        return knows(messages, most_tokens)

    records = model_test.answers_of(DEVELOPMENT, LISTED, answer, try_out, say=silent)
    by_id = {record.id: record for record in records}
    assert [record.id for record in records] == [one.id for one in DEVELOPMENT]
    assert by_id[no_pick.id] == model_test.Record(no_pick.id, (), "", ask.NO_REPLY, (), (), 0, "")
    assert by_id[no_query.id].picked and by_id[no_query.id].sql == ""
    assert by_id[no_query.id].refusal == ask.NO_REPLY
    # Every other question came out as if nothing had happened.
    untouched = model_test.answers_of(DEVELOPMENT, LISTED, knows, try_out, say=silent)
    for record, other in zip(records, untouched, strict=True):
        if record.id not in (no_pick.id, no_query.id):
            assert (record.picked, record.sql, record.refusal) == (
                other.picked,
                other.sql,
                other.refusal,
            )
    # The records read back from a log, like all others.
    assert model_test.from_log("\n".join(model_test.printed(records))) == records


def test_a_model_that_does_not_answer_at_all_stops_the_job(try_out):
    def answer(messages, most_tokens):
        raise setting.ModelError("The model did not answer: URLError.")

    with pytest.raises(setting.ModelError, match="did not answer"):
        model_test.answers_of(DEVELOPMENT, LISTED, answer, try_out, say=silent)


def test_the_time_of_a_question_is_the_time_of_its_pick_and_of_its_query(try_out):
    ticks = iter(range(0, 1000, 7))
    (record,) = model_test.answers_of(
        DEVELOPMENT[:1],
        LISTED,
        a_model_that_knows_the_answers(),
        try_out,
        say=silent,
        clock=lambda: next(ticks),
    )
    assert record.seconds == 14


def test_the_job_says_how_far_it_is_and_nothing_about_the_answers(try_out):
    said = []
    model_test.answers_of(
        DEVELOPMENT, LISTED, a_model_that_knows_the_answers(), try_out, say=said.append
    )
    assert said[0] == f"Picked for question 1 of {len(DEVELOPMENT)}."
    assert said[-1] == f"Wrote for question {len(DEVELOPMENT)} of {len(DEVELOPMENT)}."
    assert len(said) == 2 * len(DEVELOPMENT)
    for line in said:
        assert "right" not in line and "wrong" not in line and "SELECT" not in line


# ----------------------------------------------------------------------------------------
# The records in a log
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def records(database):
    return model_test.answers_of(
        DEVELOPMENT,
        LISTED,
        a_model_that_knows_the_answers(),
        lambda checked: bench.run(database, checked),
        say=silent,
    )


def as_a_log(lines: list[str]) -> str:
    """The lines as GitHub writes them into the log of a job, with other lines around."""
    stamped = [
        f"2026-12-30T19:00:0{place % 10}.1234567Z {line}" for place, line in enumerate(lines)
    ]
    return "\n".join(["2026-12-30T18:59:59.0000000Z The model: X.", *stamped, "Done."])


def test_the_records_are_read_back_from_a_log_as_they_were_printed(records):
    lines = model_test.printed(records)
    assert len(lines) == len(records) + 1
    assert all(line.startswith(model_test.RECORD) for line in lines[:-1])
    assert lines[-1].startswith(f"END OF RECORDS | {len(records)} records | fingerprint ")
    assert all(line.isascii() and "\n" not in line for line in lines)
    assert model_test.from_log(as_a_log(lines)) == list(records)
    assert model_test.from_log("\n".join(lines) + "\n") == list(records)


def test_a_log_with_a_record_missing_cut_or_changed_is_refused(records):
    lines = model_test.printed(records)
    damaged = {
        "a record is missing": lines[:3] + lines[4:],
        "the end is missing": lines[:-1],
        "the end stands twice": [*lines, lines[-1]],
        "a record is cut": [lines[0][:-20], *lines[1:]],
        "a letter is changed": [lines[0].replace("SELECT", "SELECt", 1), *lines[1:]],
        "the records changed places": [lines[1], lines[0], *lines[2:]],
        "nothing is there": [],
    }
    for what, changed in damaged.items():
        with pytest.raises(model_test.RecordsError):
            model_test.from_log(as_a_log(changed))
            pytest.fail(what)


def with_the_right_end(lines: list[str]) -> list[str]:
    """Lines of records with the end that fits them, as a job would have printed them."""
    bare = [line.removeprefix(model_test.RECORD) for line in lines]
    return [
        *lines,
        model_test.END.format(records=len(bare), fingerprint=model_test.fingerprint(bare)),
    ]


@pytest.mark.parametrize(
    "change",
    [
        lambda record: record.pop("seconds"),
        lambda record: record.update(score="right"),
        lambda record: record.update(seconds="12"),
        lambda record: record.update(seconds=True),
        lambda record: record.update(sql=None),
        lambda record: record.update(id=7),
        lambda record: record.update(picked="kpi_weekly"),
        lambda record: record.update(picked=["a", "b", "c"]),
        lambda record: record.update(written=[1, 2]),
        lambda record: record.update(reasons=["a", "b", "c"]),
        lambda record: record.update(pick=7),
        lambda record: record.update(pick=None),
        lambda record: record.update(pick="caf\u00e9"),
        lambda record: record.update(pick="x" * (ask.MOST_CHARACTERS_OF_A_PICK + 1)),
        lambda record: (record.pop("pick"), record.pop("seconds")),
    ],
)
def test_a_record_of_another_form_is_refused_even_with_the_right_fingerprint(records, change):
    content = json.loads(model_test.as_line(records[0]))
    change(content)
    lines = [model_test.RECORD + json.dumps(content, ensure_ascii=True, sort_keys=True)]
    with pytest.raises(model_test.RecordsError):
        model_test.from_log("\n".join(with_the_right_end(lines)))


def test_a_record_of_before_the_pick_was_kept_is_read_and_written_as_it_was(records):
    """The first two practice runs were saved without it, and their fingerprints stand."""
    content = json.loads(model_test.as_line(records[0]))
    del content["pick"]
    line = json.dumps(content, ensure_ascii=True, sort_keys=True)
    earlier = model_test.from_line(line)
    assert earlier.pick is None and earlier.sql == records[0].sql
    assert model_test.as_line(earlier) == line
    assert model_test.from_log("\n".join(with_the_right_end([model_test.RECORD + line]))) == [
        earlier
    ]
    # A record of today always says what was written, also when that is nothing.
    assert '"pick": ""' in model_test.as_line(
        model_test.Record("d01", (), "", ask.NO_REPLY, (), (), 0, "")
    )


def test_text_that_is_no_record_and_two_records_of_one_question_are_refused(records):
    for lines in (
        [model_test.RECORD + "not a record"],
        [model_test.RECORD + "[1, 2]"],
        [model_test.RECORD + model_test.as_line(records[0])] * 2,
    ):
        with pytest.raises(model_test.RecordsError):
            model_test.from_log("\n".join(with_the_right_end(lines)))


# ----------------------------------------------------------------------------------------
# The job
# ----------------------------------------------------------------------------------------


class ServerThatIsNone:
    """A stand-in for the program that runs a model. It starts nothing."""

    port = 1

    def __enter__(self):
        return self

    def __exit__(self, *problem):
        return False


def test_the_job_prints_the_records_and_writes_them_to_a_file(monkeypatch, tmp_path, capsys):
    knows = a_model_that_knows_the_answers()

    def answer(one, messages, most_tokens):
        return setting.Reply(knows(messages, most_tokens), 2.0, 800, 25, "stop", {})

    monkeypatch.setattr(local, "start", lambda model, folder: ServerThatIsNone())
    monkeypatch.setattr(setting, "ask", answer)
    out = tmp_path / "records.txt"
    status = model_test.main(
        ["--model", "granite-4.2-3b", "--sets", "development", "--folder", str(tmp_path)]
        + ["--out", str(out)]
    )
    assert status == 0
    printed = capsys.readouterr().out
    found = model_test.from_log(printed)
    assert found == model_test.from_log(out.read_text(encoding="ascii"))
    assert [record.id for record in found] == [one.id for one in DEVELOPMENT]
    name = local.model_of("granite-4.2-3b").name
    assert f"The model: {name}. The sets: development.\n" in printed
    assert "Round" not in printed
    # The job scores nothing: no word of a score is printed.
    outside = [line for line in printed.splitlines() if not line.startswith(model_test.RECORD)]
    for line in outside:
        assert "right" not in line and "wrong" not in line and "score" not in line


def test_the_job_asks_the_sets_that_it_is_given_and_knows_no_other(monkeypatch, tmp_path, capsys):
    asked = []

    def answer(one, messages, most_tokens):
        asked.append(question_of(messages).id)
        return setting.Reply(prompt.NONE, 1.0, 10, 1, "stop", {})

    monkeypatch.setattr(local, "start", lambda model, folder: ServerThatIsNone())
    monkeypatch.setattr(setting, "ask", answer)
    arguments = ["--model", "qwen3-4b", "--folder", str(tmp_path), "--out", str(tmp_path / "r")]
    assert model_test.main([*arguments, "--sets", "selection", "judging", "--round", "3"]) == 0
    assert asked == [one.id for name in questions.SETS_OF_THE_TEST for one in SETS[name]]
    printed = capsys.readouterr().out
    # A job of the test says which round it is, in the line in front of its records.
    name = local.model_of("qwen3-4b").name
    first = f"The model: {name}. The sets: selection, judging. Round 3 of the test."
    assert first == model_test.said_first(name, questions.SETS_OF_THE_TEST, 3)
    assert printed.splitlines().count(first) == 1
    found = model_test.from_log(printed)
    assert all(record.refusal == ask.NO_TABLE and not record.written for record in found)
    with pytest.raises(SystemExit):
        model_test.main([*arguments, "--sets", "everything"])
