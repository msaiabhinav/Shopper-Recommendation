"""The second look at the test of the models: BigQuery has the last word.

No test here reaches BigQuery. A stand-in plays its client, and the saved copies of the
result tables play its tables. So a second look through the stand-in has to give exactly
the outcomes that the saved copies gave, and every difference in these tests is one that
the stand-in was told to make: a query that it calls invalid, a query that it answers
like another one, an error that says nothing about a query.

The saved records are the real ones of the test of the models. Each test that saves a
second look works in a copy of their folder, so the repository keeps none of it.

Every test starts from the records as they were before BigQuery had the last word. Since
the real second look, its lines lie in the folder of the records, and the code takes no
second look where one is saved. So the copy that these tests start from leaves those
lines out, and this file passes before the real second look and after it, whatever
BigQuery gave.
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from google.api_core.exceptions import (
    BadRequest,
    Forbidden,
    GoogleAPICallError,
    NotFound,
    ServiceUnavailable,
)

from retail.assistant import bench, guard, judged, last_word, questions, score, tables
from retail.reports import assistant_page
from retail.reports.findings import FindingsError

ROOT = Path(__file__).parents[1]
JOB_FILE = ROOT / ".github" / "workflows" / "second_look.yml"
SIDE_BRANCH = "claude/stage-6"
# A moment at which the second look may run, and one at which it may not: the minute
# before the owner asked for the run, on 31 Dec 2026.
IN_JANUARY = datetime(2027, 1, 1, 14, tzinfo=UTC)
TOO_EARLY = datetime(2026, 12, 31, 17, 42, tzinfo=UTC)
A_RUN = "1234"

SETS = questions.load()
LISTED = tables.load()
# The different known queries: of the questions of the test and of the practice questions.
KNOWN_QUERIES = len({one.sql for asked in SETS.values() for one in asked if one.has_an_answer})
MIB = 1024**2


# ----------------------------------------------------------------------------------------
# A stand-in for BigQuery
# ----------------------------------------------------------------------------------------


class Field:
    """A column of an answer, as BigQuery names it."""

    def __init__(self, name: str) -> None:
        self.name = name


class Row:
    def __init__(self, values: tuple) -> None:
        self._values = values

    def values(self) -> tuple:
        return self._values


class Rows:
    """The rows of an answer. They can break off while they are read."""

    def __init__(self, names, rows, breaks_with=None) -> None:
        self.schema = [Field(name) for name in names]
        self._rows = rows
        self._breaks_with = breaks_with

    def __iter__(self):
        if self._breaks_with is not None:
            raise self._breaks_with
        return iter([Row(tuple(row)) for row in self._rows])


class TableOfBigQuery:
    def __init__(self, project: str, dataset_id: str, table_id: str) -> None:
        self.project, self.dataset_id, self.table_id = project, dataset_id, table_id


class Job:
    statement_type = "SELECT"

    def __init__(self, client: StandIn, sql: str) -> None:
        self._client, self._sql = client, sql
        read = guard.check(sql, LISTED).tables
        self.referenced_tables = [
            TableOfBigQuery(client.project, tables.SCHEMA, name) for name in read
        ]
        counted = 200 * MIB if sql in client.too_large else 10 * MIB * len(read)
        self.total_bytes_processed = counted
        self.total_bytes_billed = counted

    def result(self, max_results=None) -> Rows:
        client = self._client
        client.asked("result")
        if self._sql in client.long_answers:
            return Rows(["n"], [(number,) for number in range(max_results)])
        cursor = client.database.execute(client.answers_as.get(self._sql, self._sql))
        names = [column[0] for column in cursor.description]
        return Rows(names, cursor.fetchmany(max_results), client.breaks_rows_with)


def invalid_query() -> BadRequest:
    """What BigQuery answers to a query that it cannot read. Its words quote the query."""
    said = "Syntax error: Unexpected keyword in a-made-up-project at [1:8] near 424242"
    return BadRequest(said, errors=[{"reason": last_word.INVALID_QUERY, "message": said}])


class StandIn:
    """BigQuery's client, played by the saved copies of the result tables."""

    project = "a-made-up-project"

    def __init__(
        self,
        invalid=(),
        answers_as=None,
        too_large=(),
        long_answers=(),
        problem=None,
        at_call=None,
        breaks_rows_with=None,
    ) -> None:
        self.database = bench.bench(LISTED)
        # The queries that it calls invalid, at the trial already.
        self.invalid = set(invalid)
        # A query that is answered with the answer of another one.
        self.answers_as = dict(answers_as or {})
        # Queries that would read more than the assistant allows, and queries whose
        # answer is longer than the assistant shows.
        self.too_large = set(too_large)
        self.long_answers = set(long_answers)
        # An error that says nothing about a query, and the call at which it comes.
        self.problem, self.at_call = problem, at_call
        self.breaks_rows_with = breaks_rows_with
        self.calls = 0
        self.trials: list[str] = []
        self.runs: list[str] = []

    def asked(self, what: str) -> None:
        self.calls += 1
        if self.problem is not None and self.calls == self.at_call:
            raise self.problem

    def query(self, sql: str, job_config) -> Job:
        dry = bool(job_config.dry_run)
        (self.trials if dry else self.runs).append(sql)
        self.asked("trial" if dry else "run")
        if sql in self.invalid:
            raise invalid_query()
        return Job(self, sql)


class NeverAsked:
    """A client that may not be asked anything."""

    project = "a-made-up-project"

    def query(self, sql: str, job_config) -> Job:
        raise AssertionError("BigQuery was asked, and it may not be.")


def looked(records: Path, tmp_path: Path, **says) -> tuple[Path, StandIn, list[str]]:
    """Take a second look through the stand-in and save it in a copy of the records."""
    folder = tmp_path / "model_test"
    shutil.copytree(records, folder)
    client = StandIn(**says)
    said: list[str] = []
    rows = last_word.take(client, folder, say=said.append, now=lambda: IN_JANUARY)
    log = [*said, *rows]
    last_word.collect("\n".join(log), A_RUN, folder)
    return folder, client, log


def the_look(folder: Path) -> last_word.Look:
    """The saved second look of a folder, next to the scores on the saved copies."""
    rounds, look = last_word.that_count(folder)
    assert look is not None and rounds is look.rounds
    return look


@pytest.fixture(scope="module")
def records(tmp_path_factory) -> Path:
    """The saved records as they were before BigQuery had the last word.

    A copy of their folder without the lines of the real second look, and with the saved
    outcome that belongs to that state. Every second look of these tests starts here.
    """
    folder = tmp_path_factory.mktemp("records") / "model_test"
    shutil.copytree(judged.FOLDER, folder, ignore=shutil.ignore_patterns(last_word.FOLDER_NAME))
    assert judged.main(["--result", "--folder", str(folder)]) == 0
    assert not last_word.is_saved(folder)
    return folder


@pytest.fixture(scope="module")
def on_the_saved_copies(records) -> judged.Rounds:
    return judged.all_rounds(records)


@pytest.fixture(scope="module")
def unchanged(records, tmp_path_factory) -> tuple[Path, StandIn, list[str]]:
    """A second look in which BigQuery answers exactly as the saved copies do."""
    return looked(records, tmp_path_factory.mktemp("unchanged"))


def answers_of(rounds: judged.Rounds, model: str, set_name: str, outcome: str, with_a_query=True):
    """The queries of a model's answers with one outcome, in round 1, by question."""
    records = {
        record.id: record for record in judged.saved(judged.round_folder(1), SETS).records[model]
    }
    found = {}
    for one in rounds.rounds[0].scored[model, set_name]:
        if one.outcome == outcome and bool(records[one.id].sql) == with_a_query:
            found[one.id] = records[one.id].sql
    return found


def lines_of(look: last_word.Look, candidate: str, id: str) -> list[last_word.Line]:
    return [
        line
        for line in look.lines
        if (line.candidate, line.id) == (candidate, id) and line.unit.startswith(judged.ROUND)
    ]


# ----------------------------------------------------------------------------------------
# A BigQuery that answers like the saved copies changes nothing
# ----------------------------------------------------------------------------------------


def test_a_bigquery_that_answers_like_the_saved_copies_changes_no_outcome(
    unchanged, on_the_saved_copies
):
    folder, client, _ = unchanged
    look = the_look(folder)
    assert look.run == A_RUN
    assert look.differences == ()
    assert (look.queries_not_run, look.known_queries_not_run) == (0, 0)
    assert look.rounds.chosen == on_the_saved_copies.chosen
    assert look.rounds.check == on_the_saved_copies.check
    for candidate in on_the_saved_copies.candidates:
        for set_name in questions.SETS_OF_THE_TEST:
            assert look.rounds.total(candidate, set_name) == on_the_saved_copies.total(
                candidate, set_name
            )
    # One line for each answer: three rounds and five practice runs, with four models and
    # the look-up in each.
    in_the_rounds = judged.ROUNDS * 5 * sum(len(SETS[name]) for name in questions.SETS_OF_THE_TEST)
    in_practice = len(judged.practice_runs()) * 5 * len(SETS[questions.DEVELOPMENT])
    assert len(look.lines) == in_the_rounds + in_practice
    assert {line.given for line in look.lines} == {last_word.RAN, last_word.NO_QUERY}
    assert {line.known for line in look.lines} == {last_word.FROM_BIGQUERY, last_word.NONE}


def test_every_different_query_is_put_to_bigquery_once_and_tried_first(unchanged):
    _, client, _ = unchanged
    assert len(client.trials) == len(set(client.trials))
    # Every query passed its trial here, so each was run right after it was tried.
    assert client.runs == client.trials
    asked = last_word.everything_asked(judged.FOLDER, SETS, LISTED)
    assert set(client.trials) == set(last_word.queries_of(asked))
    # The rules name the numbers: 306 queries for the rounds and 100 more for practice.
    of_the_rounds = [one for one in asked if one.unit.startswith(judged.ROUND)]
    assert len(last_word.queries_of(of_the_rounds)) == 306
    assert len(client.trials) == 406
    assert last_word.would_count_at_least(asked, LISTED) < 5 * 1024**3


def test_the_log_holds_lines_and_counts_and_nothing_of_an_answer(unchanged):
    _, _, log = unchanged
    allowed = (
        r"The second look at the saved records and queries with the fingerprint [0-9a-f]{16}\.",
        r"[0-9,]+ answers and [0-9,]+ different queries\. BigQuery counts at least "
        r"[0-9.]+ GiB for them\.",
        r"BigQuery was asked [0-9,]+ different queries\. It ran [0-9,]+ of them and did not "
        r"run [0-9,]+\.",
        r"Not run because [a-zA-Z ]+: [0-9,]+\.",
        r"BigQuery counts [0-9.]+ GiB for the second look\.",
        r"END OF OUTCOMES \| [0-9]+ outcomes \| fingerprint [0-9a-f]{16}",
    )
    for row in log:
        if row.startswith(last_word.OUTCOME):
            line = last_word.from_text(row.removeprefix(last_word.OUTCOME))
            assert last_word.OUTCOME + last_word.as_text(line) == row
        else:
            assert any(re.fullmatch(pattern, row) for pattern in allowed), row
    # A line says where an answer belongs and what became of it, in words of a short list.
    first = next(row for row in log if row.startswith(last_word.OUTCOME))
    line = json.loads(first.removeprefix(last_word.OUTCOME))
    assert sorted(line) == [
        "answered",
        "candidate",
        "given",
        "id",
        "known",
        "outcome",
        "set_name",
        "tables",
        "unit",
    ]


def test_the_saved_outcome_and_the_page_stay_as_they_are_until_the_second_look_is_saved(
    records,
):
    rounds, look = last_word.that_count(records)
    assert look is None
    assert judged.result_of(rounds) == judged.result(records)
    found = assistant_page.material(records)
    assert found.second_look is None and found.on_the_saved_copies is None
    page = assistant_page.render(found)
    assert "**That has not happened yet.**" in flat(page)
    if not last_word.is_saved():
        # Until the real second look is saved, that is the state of the repository.
        assert judged.result() == judged.result(records)
        assert page == (ROOT / assistant_page.PAGE).read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def the_real_one() -> assistant_page.Material | None:
    """What the page is written from since the real second look. None as long as there is none."""
    return assistant_page.material() if last_word.is_saved() else None


def test_once_the_real_second_look_is_saved_the_outcome_and_the_page_are_bigquerys(the_real_one):
    """The repository after the real second look. Until then there is nothing to hold."""
    if the_real_one is None:
        return
    found, look = the_real_one, the_real_one.second_look
    assert look is not None and found.rounds is look.rounds
    assert judged.result() == judged.result_of(found.rounds, look.run)
    assistant_page.check_the_material(found)
    page = assistant_page.render(found)
    assert page == (ROOT / assistant_page.PAGE).read_text(encoding="utf-8")
    assert f"BigQuery had the last word in [run {look.run}]" in flat(page)
    assert "has not happened yet" not in flat(page)


def right_answers(rounds: judged.Rounds, model: str, set_name: str) -> int:
    """The right answers of a model to one set of questions, over the three rounds together."""
    return sum(
        one.outcome == score.RIGHT for unit in rounds.rounds for one in unit.scored[model, set_name]
    )


def test_the_pages_typed_by_hand_tell_what_the_real_second_look_showed(the_real_one):
    """What changed, for whom, and what the queries that BigQuery did not run have in common."""
    if the_real_one is None:
        return
    rounds, look = the_real_one.rounds, the_real_one.second_look
    before = the_real_one.on_the_saved_copies

    # Each query that BigQuery did not run names a column "group", and none with that name ran.
    asked = last_word.everything_asked(judged.FOLDER, SETS, LISTED)
    assert len(asked) == len(look.lines)
    not_run = {
        one.sql
        for one, line in zip(asked, look.lines, strict=True)
        if line.given == last_word.NOT_RUN
    }
    names_it = {one.sql for one in asked if re.search(r"(?i)\bas\s+group\b", one.sql or "")}
    assert len(not_run) == look.queries_not_run == 5
    assert not_run == names_it

    # Four answers changed, each in all three rounds, and none of them of the chosen model.
    changed = [one for one in look.differences if one.unit.startswith(judged.ROUND)]
    assert {one.in_bigquery for one in changed} == {score.NO_ANSWER}
    assert {one.given for one in changed} == {last_word.NOT_RUN}
    answers = {(assistant_page.name_of(one.candidate), one.set_name, one.id) for one in changed}
    assert len(changed) == judged.ROUNDS * len(answers) == 12
    of = [name for name, _, _ in sorted(answers)]
    assert (len(of), of.count("Qwen3 4B"), of.count("Qwen2.5 Coder 7B")) == (4, 3, 1)
    assert rounds.chosen not in {one.candidate for one in changed}

    # The scores that moved, on the saved copies and in BigQuery.
    moved = {
        (assistant_page.name_of(model), set_name): (then, now)
        for model in {one.candidate for one in look.lines}
        for set_name in (questions.SELECTION, questions.JUDGING)
        if (then := right_answers(before, model, set_name))
        != (now := right_answers(rounds, model, set_name))
    }
    coder = moved.pop(("Qwen2.5 Coder 7B", questions.SELECTION))
    selection = moved.pop(("Qwen3 4B", questions.SELECTION))
    judging = moved.pop(("Qwen3 4B", questions.JUDGING))
    assert moved == {}
    best = right_answers(rounds, rounds.chosen, questions.SELECTION)

    def says(name: str, *sentences: str) -> None:
        page = flat((ROOT / name).read_text(encoding="utf-8"))
        assert [sentence for sentence in sentences if sentence not in page] == [], name

    says(
        "docs/decisions.md",
        f"**Each of the {len(not_run)} names a column `group`.**",
        "No query with that name ran.",
        "The 12 are four answers in each of the three rounds, three of Qwen3 4B and one of "
        'Qwen2.5 Coder 7B, and each became "no answer". None is an answer of the model that the '
        "test chose.",
        f"So Qwen2.5 Coder 7B has {coder[1]} right answers to the selection questions, where the "
        f"saved copies gave {coder[0]}. Qwen3 4B has {selection[1]}, where they gave "
        f"{selection[0]}, and {judging[1]} to the judging questions, where they gave "
        f"{judging[0]}. No other number of right answers changed.",
        f"Qwen2.5 Coder 7B had given {coder[0] // judged.ROUNDS} right answers in each round and "
        f"{coder[0]} in all, one question of 36 behind, and Qwen3 4B {judging[0]} to the judging "
        "questions.",
    )
    assert best - coder[0] == judged.ROUNDS
    says(
        "CLAUDE.md",
        f"**Each of the {len(not_run)} names a column `group`**",
        f"On the saved copies it had been {best} against {coder[0]}, one question.",
        "The 12 changed outcomes are answers of Qwen3 4B and of Qwen2.5 Coder 7B, and none of "
        "the chosen model.",
    )
    says(
        "docs/walkthroughs/stage_6.md",
        "None of them is an answer of the chosen model.",
        "All the changed outcomes come from queries that name a column `group`.",
    )
    says(
        "docs/improvements.md",
        "it refused five of the queries. Each of them names a column `group`",
    )


# ----------------------------------------------------------------------------------------
# A query that BigQuery does not run
# ----------------------------------------------------------------------------------------


def test_a_query_that_bigquery_calls_invalid_shows_no_answer(
    records, tmp_path, on_the_saved_copies
):
    chosen = on_the_saved_copies.chosen
    right = answers_of(on_the_saved_copies, chosen, questions.JUDGING, score.RIGHT)
    id, sql = next(iter(right.items()))
    folder, client, log = looked(records, tmp_path, invalid={sql})
    look = the_look(folder)
    assert sql in client.trials and sql not in client.runs
    lines = lines_of(look, chosen, id)
    assert len(lines) == judged.ROUNDS
    for line in lines:
        assert (line.outcome, line.answered, line.given) == (
            score.NO_ANSWER,
            False,
            last_word.NOT_RUN,
        )
    changed = [one for one in look.differences if (one.candidate, one.id) == (chosen, id)]
    assert len(changed) == judged.ROUNDS
    assert {(one.on_the_saved_copies, one.in_bigquery) for one in changed} == {
        (score.RIGHT, score.NO_ANSWER)
    }
    assert look.queries_not_run == 1 and look.known_queries_not_run == 0
    assert "Not run because BigQuery calls the query invalid: 1." in log
    # BigQuery's own words quote the query and name the project. None of them is printed.
    assert not [row for row in log if "Syntax" in row or "made-up" in row or "424242" in row]
    # The chosen model has three right answers fewer, and the look-up as many as before.
    now, then = look.rounds.check, on_the_saved_copies.check
    assert (now.right, now.right_of_the_look_up) == (then.right - 3, then.right_of_the_look_up)


def test_no_answer_is_the_right_outcome_where_a_question_has_to_be_declined(
    records, tmp_path, on_the_saved_copies
):
    # Some model answered a question that has to be declined: that was a wrong outcome.
    found = {}
    for model in on_the_saved_copies.models:
        for set_name in questions.SETS_OF_THE_TEST:
            declined = {one.id for one in SETS[set_name] if not one.has_an_answer}
            wrong = answers_of(on_the_saved_copies, model, set_name, score.WRONG)
            found |= {(model, id): sql for id, sql in wrong.items() if id in declined}
    assert found, "no model answered a question that has to be declined"
    (model, id), sql = next(iter(found.items()))
    folder, _, _ = looked(records, tmp_path, invalid={sql})
    look = the_look(folder)
    line = lines_of(look, model, id)[0]
    assert (line.outcome, line.answered, line.known) == (score.RIGHT, False, last_word.NONE)


def test_the_trial_can_stop_a_query_and_an_answer_can_be_one_that_is_not_shown(
    records, tmp_path, on_the_saved_copies
):
    chosen = on_the_saved_copies.chosen
    right = list(answers_of(on_the_saved_copies, chosen, questions.JUDGING, score.RIGHT).items())
    (first, too_large), (second, long_answer) = right[0], right[1]
    assert too_large != long_answer
    folder, client, log = looked(
        records, tmp_path, too_large={too_large}, long_answers={long_answer}
    )
    look = the_look(folder)
    assert too_large not in client.runs and long_answer in client.runs
    for id in (first, second):
        assert {line.outcome for line in lines_of(look, chosen, id)} == {score.NO_ANSWER}
    assert "Not run because the trial stopped the query: 1." in log
    assert "Not run because the answer is one that the assistant cannot show: 1." in log
    assert "Not run because BigQuery calls the query invalid: 0." in log


def test_a_known_query_that_bigquery_does_not_run_keeps_the_known_answer_of_the_saved_copies(
    records, tmp_path, on_the_saved_copies
):
    asked = last_word.everything_asked(judged.FOLDER, SETS, LISTED)
    written = {one.sql for one in asked}
    # A known query that no model wrote word for word, so that only the known answer is
    # touched.
    one = next(
        one for one in SETS[questions.JUDGING] if one.has_an_answer and one.sql not in written
    )
    folder, client, _ = looked(records, tmp_path, invalid={one.sql})
    look = the_look(folder)
    assert look.known_queries_not_run == 1 and look.queries_not_run == 0
    assert look.differences == ()
    for line in look.lines:
        expected = last_word.FROM_THE_SAVED_COPIES if line.id == one.id else None
        if line.id == one.id and line.unit.startswith(judged.ROUND):
            assert line.known == expected
    assert look.rounds.check == on_the_saved_copies.check


def test_an_answer_that_differs_in_bigquery_changes_the_outcome(
    records, tmp_path, on_the_saved_copies
):
    chosen = on_the_saved_copies.chosen
    right = list(answers_of(on_the_saved_copies, chosen, questions.JUDGING, score.RIGHT).items())
    known = {one.id: one.sql for one in SETS[questions.JUDGING]}
    # A right answer whose query is not the known query, answered like another question.
    id, sql = next((id, sql) for id, sql in right if sql != known[id])
    other = next(other for other_id, other in right if other_id != id and other != sql)
    folder, _, _ = looked(records, tmp_path, answers_as={sql: other})
    look = the_look(folder)
    changed = [one for one in look.differences if (one.candidate, one.id) == (chosen, id)]
    assert {(one.on_the_saved_copies, one.in_bigquery, one.given) for one in changed} == {
        (score.RIGHT, score.WRONG, last_word.RAN)
    }


# ----------------------------------------------------------------------------------------
# Anything else stops the job
# ----------------------------------------------------------------------------------------

NOT_ABOUT_A_QUERY = [
    Forbidden("Quota exceeded", errors=[{"reason": "quotaExceeded"}]),
    Forbidden("Access Denied", errors=[{"reason": "accessDenied"}]),
    NotFound("Not found: Table a-made-up-project:reporting.x", errors=[{"reason": "notFound"}]),
    ServiceUnavailable("The service is unavailable"),
    BadRequest("Resources exceeded", errors=[{"reason": "resourcesExceeded"}]),
    BadRequest("A request that names no reason"),
    BadRequest("A reason in other words", errors=[{"reason": "an invalid query, they say"}]),
]


@pytest.mark.parametrize("problem", NOT_ABOUT_A_QUERY, ids=lambda problem: problem.message[:24])
@pytest.mark.parametrize("at_call", [1, 2, 3, 40])
def test_an_error_that_says_nothing_about_a_query_stops_the_job(records, problem, at_call):
    # Call 1 is a trial, call 2 starts a query, call 3 reads its rows.
    client = StandIn(problem=problem, at_call=at_call)
    said: list[str] = []
    with pytest.raises(last_word.BrokeOff) as stopped:
        last_word.take(client, records, say=said.append, now=lambda: IN_JANUARY)
    # The job says the kind of the error and BigQuery's reason, and none of its words.
    assert problem.message not in str(stopped.value)
    assert "made-up" not in str(stopped.value)
    assert not [row for row in said if row.startswith(last_word.OUTCOME)]


def test_rows_that_break_off_stop_the_job_and_are_never_taken_for_an_answer(records):
    client = StandIn(breaks_rows_with=ServiceUnavailable("The connection was lost"))
    with pytest.raises(last_word.BrokeOff):
        last_word.take(client, records, say=lambda row: None, now=lambda: IN_JANUARY)
    assert len(client.runs) == 1


def test_only_a_refusal_of_the_query_itself_comes_back():
    careful = last_word.Careful(StandIn())
    assert careful.sorted_out(invalid_query()).message.startswith("Syntax error")
    assert careful.called_invalid
    for problem in NOT_ABOUT_A_QUERY:
        assert isinstance(careful.sorted_out(problem), last_word.BrokeOff)
    # A reason is passed on only if it is one plain word.
    assert last_word.reason_of(Forbidden("x", errors=[{"reason": "quotaExceeded"}])) == (
        "quotaExceeded"
    )
    for odd in ([{"reason": "two words"}], [{"reason": "x" * 41}], [{}], ["text"], [], None):
        assert last_word.reason_of(GoogleAPICallError("x", errors=odd)) == "unknown"


def test_the_program_prints_no_word_of_an_error_that_nobody_foresaw(records, monkeypatch, capsys):
    from google.cloud import bigquery

    class Broken(StandIn):
        def query(self, sql, job_config):
            raise RuntimeError("https://example.org/projects/a-made-up-project/jobs 424242")

    monkeypatch.setattr(bigquery, "Client", lambda location: Broken())
    monkeypatch.setattr(last_word, "NOT_BEFORE", datetime(2000, 1, 1, tzinfo=UTC))
    assert last_word.main(["--look", "--folder", str(records)]) == 1
    printed = capsys.readouterr().out
    assert "Stopped by an error that was not foreseen: RuntimeError, at " in printed
    assert "made-up" not in printed and "424242" not in printed
    assert last_word.OUTCOME not in printed


# ----------------------------------------------------------------------------------------
# The job cannot start too early or read too much
# ----------------------------------------------------------------------------------------


def test_the_second_look_does_not_start_before_its_moment():
    # The moment was 1 Jan 2027, 08:00 world time, until the owner asked for the run on
    # 31 Dec 2026. The change was made before the job ran: docs/decisions.md tells it.
    assert last_word.NOT_BEFORE == datetime(2026, 12, 31, 17, 43, tzinfo=UTC)
    with pytest.raises(last_word.LastWordError, match="does not start before 31 Dec 2026"):
        last_word.take(NeverAsked(), say=lambda row: None, now=lambda: TOO_EARLY)
    # At its moment it starts: the stand-in is then asked, which it refuses to be.
    with pytest.raises(Exception) as caught:
        last_word.take(NeverAsked(), say=lambda row: None, now=lambda: last_word.NOT_BEFORE)
    assert "does not start before" not in str(caught.value)


def test_the_program_does_not_start_before_its_day(monkeypatch, capsys):
    from google.cloud import bigquery

    monkeypatch.setattr(bigquery, "Client", lambda location: NeverAsked())
    monkeypatch.setattr(last_word, "NOT_BEFORE", datetime(9999, 1, 1, tzinfo=UTC))
    assert last_word.main(["--look"]) == 1
    assert "Stopped: The second look does not start before" in capsys.readouterr().out


def test_the_second_look_does_not_start_if_it_would_read_too_much(records, monkeypatch):
    monkeypatch.setattr(last_word, "MOST_IN_ALL", 1024**3)
    with pytest.raises(last_word.LastWordError, match="would read at least"):
        last_word.take(NeverAsked(), records, say=lambda row: None, now=lambda: IN_JANUARY)


def test_the_second_look_is_one_run(unchanged):
    """Once a second look is saved, the job does not start again and nothing takes its place."""
    folder, _, log = unchanged
    assert last_word.is_saved(folder)
    with pytest.raises(last_word.LastWordError, match="has been taken"):
        last_word.take(NeverAsked(), folder, say=lambda row: None, now=lambda: IN_JANUARY)
    where = last_word.folder_of(folder)
    before = {path.name: path.read_bytes() for path in where.iterdir()}
    assert sorted(before) == sorted([last_word.LINES_FILE, last_word.SOURCE_FILE])
    with pytest.raises(last_word.LastWordError, match="is saved already"):
        last_word.collect("\n".join(log), "2", folder)
    assert {path.name: path.read_bytes() for path in where.iterdir()} == before


def test_the_program_does_not_start_once_a_second_look_is_saved(unchanged, monkeypatch, capsys):
    from google.cloud import bigquery

    folder, _, _ = unchanged
    monkeypatch.setattr(bigquery, "Client", lambda location: NeverAsked())
    monkeypatch.setattr(last_word, "NOT_BEFORE", datetime(2000, 1, 1, tzinfo=UTC))
    assert last_word.main(["--look", "--folder", str(folder)]) == 1
    assert "Stopped: The second look has been taken" in capsys.readouterr().out


# ----------------------------------------------------------------------------------------
# What is kept
# ----------------------------------------------------------------------------------------


def copy_of(saved: Path, tmp_path: Path) -> Path:
    folder = tmp_path / "copy"
    shutil.copytree(saved, folder)
    return folder


def test_the_lines_are_saved_with_their_run_and_their_fingerprints(unchanged):
    folder, _, log = unchanged
    where = last_word.folder_of(folder)
    source = json.loads((where / last_word.SOURCE_FILE).read_text(encoding="utf-8"))
    assert sorted(source) == ["fingerprint", "github_run", "looked_at", "outcomes", "what"]
    assert source["github_run"] == A_RUN
    kept = (where / last_word.LINES_FILE).read_text(encoding="ascii").splitlines()
    assert kept == [row for row in log if "OUTCOME" in row]
    assert source["outcomes"] == len(kept) - 1


def test_a_log_is_saved_only_if_it_is_whole_and_of_these_records(records, unchanged, tmp_path):
    saved, _, log = unchanged
    folder = tmp_path / "model_test"
    shutil.copytree(records, folder)

    def refused(rows: list[str], run: str = A_RUN) -> str:
        with pytest.raises(last_word.LastWordError) as stopped:
            last_word.collect("\n".join(rows), run, folder)
        assert not last_word.is_saved(folder)
        return str(stopped.value)

    outcomes = [number for number, row in enumerate(log) if row.startswith(last_word.OUTCOME)]
    assert "plain number" in refused(log, run="12a")
    assert "does not hold the line" in refused(log[1:])
    assert "exactly once" in refused(log[:-1])
    assert "exactly once" in refused([*log, log[-1]])
    without_one = [row for number, row in enumerate(log) if number != outcomes[7]]
    assert "not the ones that the job printed" in refused(without_one)
    changed = list(log)
    changed[outcomes[7]] = (
        changed[outcomes[7]].replace('"right"', '"wrong"').replace('"no answer"', '"wrong"')
    )
    assert changed != log
    assert "not the ones that the job printed" in refused(changed)
    # GitHub puts the time in front of every line of a log. That does not matter.
    stamped = [f"2027-01-01T14:00:00.0000000Z {row}" for row in log]
    assert last_word.collect("\n".join(stamped), A_RUN, folder) == len(outcomes)
    assert (last_word.folder_of(folder) / last_word.LINES_FILE).read_text(encoding="ascii") == (
        last_word.folder_of(saved) / last_word.LINES_FILE
    ).read_text(encoding="ascii")


def test_a_log_in_which_github_hid_the_braces_is_read_all_the_same(unchanged):
    # GitHub hides each line of the key for BigQuery, and two of its lines are one brace.
    _, _, log = unchanged
    hidden = [row.replace("{", "***").replace("}", "***") for row in log]
    assert hidden != log
    assert last_word.from_log("\n".join(hidden)) == last_word.from_log("\n".join(log))
    # The fingerprint is still the judge: a line that was changed is refused.
    at = next(number for number, row in enumerate(hidden) if '"right"' in row)
    changed = list(hidden)
    changed[at] = changed[at].replace('"right"', '"wrong"')
    with pytest.raises(last_word.LastWordError, match="not the ones that the job printed"):
        last_word.from_log("\n".join(changed))
    # And so is a log in which anything else was hidden.
    changed[at] = hidden[at].replace('"right"', "***")
    with pytest.raises(last_word.LastWordError, match="not the ones that the job printed"):
        last_word.from_log("\n".join(changed))


def rewritten(folder: Path, change) -> None:
    """Change the saved lines and give them a fingerprint that fits, as a forger would."""
    where = last_word.folder_of(folder)
    lines = last_word.from_log((where / last_word.LINES_FILE).read_text(encoding="ascii"))
    lines = change(lines)
    rows = last_word.printed(lines)
    (where / last_word.LINES_FILE).write_text("\n".join(rows) + "\n", encoding="ascii")
    source = json.loads((where / last_word.SOURCE_FILE).read_text(encoding="utf-8"))
    source["outcomes"] = len(lines)
    source["fingerprint"] = rows[-1].rsplit(" ", 1)[1]
    (where / last_word.SOURCE_FILE).write_text(json.dumps(source), encoding="utf-8")


def test_saved_lines_that_were_changed_are_refused(unchanged, tmp_path, on_the_saved_copies):
    saved, _, _ = unchanged

    def refused(folder: Path) -> str:
        with pytest.raises(last_word.LastWordError) as stopped:
            last_word.that_count(folder)
        return str(stopped.value)

    # A line changed by hand.
    folder = copy_of(saved, tmp_path / "a")
    file = last_word.folder_of(folder) / last_word.LINES_FILE
    text = file.read_text(encoding="ascii")
    file.write_text(text.replace('"right"', '"wrong"', 1), encoding="ascii")
    assert "not the ones that the job printed" in refused(folder)

    # Lines of other records: a record of the test is changed after the look.
    folder = copy_of(saved, tmp_path / "b")
    source = last_word.folder_of(folder) / last_word.SOURCE_FILE
    content = json.loads(source.read_text(encoding="utf-8"))
    content["looked_at"] = "0" * 16
    source.write_text(json.dumps(content), encoding="utf-8")
    assert "other records than the saved ones" in refused(folder)

    # A line is missing, and the fingerprints were made to fit.
    folder = copy_of(saved, tmp_path / "c")
    rewritten(folder, lambda lines: lines[:-1])
    assert "lines, and the saved records hold" in refused(folder)

    # An answer without a query cannot depend on the database.
    folder = copy_of(saved, tmp_path / "d")

    def other_outcome(lines):
        at = next(
            number
            for number, line in enumerate(lines)
            if line.given == last_word.NO_QUERY and line.outcome == score.NO_ANSWER
        )
        line = lines[at]
        assert line.known == last_word.FROM_BIGQUERY
        made_up = last_word.Line(**{**vars(line), "outcome": score.RIGHT})
        return [*lines[:at], made_up, *lines[at + 1 :]]

    rewritten(folder, other_outcome)
    assert "does not fit what was shown" in refused(folder)

    # Two lines that change places.
    folder = copy_of(saved, tmp_path / "e")
    rewritten(folder, lambda lines: [lines[1], lines[0], *lines[2:]])
    assert "stands at another place" in refused(folder)


def test_a_line_is_read_as_text_from_outside():
    line = last_word.Line(
        "round_1", "look-up", "judging", "j01", score.RIGHT, True, True, last_word.RAN, "bigquery"
    )
    assert last_word.from_text(last_word.as_text(line)) == line
    good = json.loads(last_word.as_text(line))
    for part, value in (
        ("outcome", "splendid"),
        ("given", "perhaps"),
        ("known", "somewhere"),
        ("answered", "yes"),
        ("tables", "yes"),
        ("unit", "x" * 61),
        ("id", 7),
    ):
        with pytest.raises(last_word.LastWordError):
            last_word.from_text(json.dumps({**good, part: value}))
    for text in ("no json", "[]", json.dumps({**good, "more": 1}), json.dumps({"unit": "x"})):
        with pytest.raises(last_word.LastWordError):
            last_word.from_text(text)


# ----------------------------------------------------------------------------------------
# What follows: the saved outcome and the page
# ----------------------------------------------------------------------------------------


def page_of(folder: Path) -> tuple[assistant_page.Material, str]:
    """Write the saved outcome of a folder anew and the page from it."""
    assert judged.main(["--result", "--folder", str(folder)]) == 0
    found = assistant_page.material(folder)
    assistant_page.check_the_material(found)
    return found, assistant_page.render(found)


def part_on_the_last_word(page: str) -> str:
    return page.split("## BigQuery has the last word")[1].split("\n## ")[0]


def flat(text: str) -> str:
    """A text without its line breaks: the page breaks its lines wherever they are full."""
    return " ".join(text.split())


def test_with_no_difference_the_page_says_that_the_scores_are_bigquerys(
    records, unchanged, tmp_path
):
    saved, _, _ = unchanged
    folder = copy_of(saved, tmp_path)
    found, page = page_of(folder)
    outcome = judged.result(folder)
    before = judged.result(records)
    assert outcome == {**before, "scored": "in BigQuery", "second_look": A_RUN}
    assert "**These scores are BigQuery's.**" in flat(page)
    assert "not one of the 1,080 outcomes of the test changed" in flat(page)
    part = flat(part_on_the_last_word(page))
    assert "**Not one of the 1,080 outcomes of the test changed**" in part
    assert "BigQuery ran every one of them." in part
    assert f"It also ran all {KNOWN_QUERIES} known queries" in part
    assert "Not one of their 350 outcomes changed." in part
    assert f"[run {A_RUN}]" in part and "has not happened yet" not in flat(page)
    assert "| Who |" not in part
    assert f"BigQuery had the last word in [run {A_RUN}]" in flat(page)
    # Every table of the page is the table of the page before the second look: no score
    # changed.
    now = assistant_page.render(assistant_page.material(records))
    assert [row for row in page.splitlines() if row.startswith("|")] == [
        row for row in now.splitlines() if row.startswith("|")
    ]
    # The saved outcome has to be BigQuery's: the old one no longer fits.
    (folder / judged.RESULT_FILE).write_text(json.dumps(before), encoding="utf-8")
    with pytest.raises(FindingsError, match="saved outcome of the test"):
        assistant_page.check_the_material(assistant_page.material(folder))


def test_the_page_lists_each_outcome_that_changed(records, tmp_path, on_the_saved_copies):
    chosen = on_the_saved_copies.chosen
    right = answers_of(on_the_saved_copies, chosen, questions.JUDGING, score.RIGHT)
    id, sql = next(iter(right.items()))
    folder, _, _ = looked(records, tmp_path, invalid={sql})
    found, page = page_of(folder)
    look = found.second_look
    changed = len([one for one in look.differences if one.unit.startswith(judged.ROUND)])
    assert changed >= judged.ROUNDS
    as_written = part_on_the_last_word(page)
    part = flat(as_written)
    assert f"**{changed} of the 1,080 outcomes of the test changed.**" in part
    assert (
        f"{changed} of the 1,080 outcomes of the test changed. "
        "For those, BigQuery's outcomes count."
    ) in flat(page)
    assert "The model and the verdict are the same." in flat(page)
    name = assistant_page.name_of(chosen)
    question = next(one.question for one in SETS[questions.JUDGING] if one.id == id)
    row = next(row for row in as_written.splitlines() if row.startswith(f"| {name} |"))
    assert assistant_page.as_a_cell(question) in row
    assert "| Rounds 1, 2 and 3 | right | no answer | no |" in row
    assert f"BigQuery ran {look.queries - 1} of them and did not run 1." in part
    assert f"the selection questions name {name}, as they did on the saved copies" in part
    assert "The verdict is the same: the assistant passes its test." in part
    then, now = on_the_saved_copies.check, found.rounds.check
    assert now.right == then.right - judged.ROUNDS
    assert f"{then.right} of the {then.questions} answers of {name} were right" in part
    assert f"{now.right} of the {now.questions} answers of {name} are right in BigQuery" in part
    # The verdict of the page counts with BigQuery's scores.
    assert f"{now.right} of its {now.questions}" in flat(page) or f"{now.right} (" in flat(page)


def test_the_page_says_so_if_bigquerys_outcomes_name_another_model(
    records, tmp_path, on_the_saved_copies
):
    chosen = on_the_saved_copies.chosen
    right = answers_of(on_the_saved_copies, chosen, questions.SELECTION, score.RIGHT)
    folder, _, _ = looked(records, tmp_path, invalid=set(right.values()))
    found, page = page_of(folder)
    assert found.rounds.chosen != chosen
    assert judged.result(folder)["chosen"] == found.rounds.chosen
    part = flat(part_on_the_last_word(page))
    old, new = assistant_page.name_of(chosen), assistant_page.name_of(found.rounds.chosen)
    assert "**The model changed.**" in part
    assert f"On the saved copies the selection questions named {old}." in part
    assert f"By BigQuery's outcomes they name {new}" in part
    assert f"The trial of the weekly brief was written by {old}." in part
    assert "With them the selection questions name another model" in flat(page)


def test_the_page_says_so_if_bigquerys_outcomes_give_another_verdict(
    records, tmp_path, on_the_saved_copies
):
    chosen = on_the_saved_copies.chosen
    queries = set()
    for outcome in (score.RIGHT, score.WRONG):
        queries |= set(answers_of(on_the_saved_copies, chosen, questions.JUDGING, outcome).values())
    folder, _, _ = looked(records, tmp_path, invalid=queries)
    found, page = page_of(folder)
    assert found.rounds.check.verdict == score.FAILED
    assert judged.result(folder)["verdict"] == score.FAILED
    part = flat(part_on_the_last_word(page))
    assert "**The verdict changed.**" in part
    assert f'On the saved copies it was "{score.PASSED}".' in part
    assert f'By BigQuery\'s outcomes it is "{score.FAILED}".' in part
    assert "and the verdict changed." in flat(page).split("## How the assistant works")[0]


def test_the_page_says_for_how_many_known_queries_the_saved_copies_stand(records, tmp_path):
    asked = last_word.everything_asked(judged.FOLDER, SETS, LISTED)
    written = {one.sql for one in asked}
    known = [
        one.sql for one in SETS[questions.JUDGING] if one.has_an_answer and one.sql not in written
    ][:2]
    folder, _, _ = looked(records, tmp_path, invalid=set(known))
    _, page = page_of(folder)
    part = flat(part_on_the_last_word(page))
    assert f"Of the {KNOWN_QUERIES} known queries it did not run {len(known)}." in part
    assert "the known answer of the saved copies stands" in part
    assert "**Not one of the 1,080 outcomes of the test changed**" in part


# ----------------------------------------------------------------------------------------
# The job on GitHub
# ----------------------------------------------------------------------------------------


def test_the_job_holds_the_key_and_runs_no_model():
    text = JOB_FILE.read_text(encoding="utf-8")
    job = yaml.safe_load(text)
    # PyYAML reads the word "on" as "true".
    starts = job[True]
    assert "workflow_dispatch" in starts and "schedule" not in starts
    if "push" in starts:
        # A start from the side branch, by a change to this file and to nothing else.
        assert starts["push"] == {
            "branches": [SIDE_BRANCH],
            "paths": [".github/workflows/second_look.yml"],
        }
    assert set(starts) <= {"workflow_dispatch", "push"}
    assert job["permissions"] == {"contents": "read"}
    (one,) = job["jobs"].values()
    assert "permissions" not in one and one["timeout-minutes"] <= 60
    steps = one["steps"]
    commands = [step["run"] for step in steps if "run" in step]
    assert commands[-1].strip() == "uv run python -m retail.assistant.last_word --look"
    # No model is fetched or started on this machine, and nothing is kept.
    for word in ("retail.ai", "retail.assistant.ask", "llama", "huggingface", "model_test"):
        assert word not in " ".join(commands)
    used = [step["uses"] for step in steps if "uses" in step]
    assert all(re.fullmatch(r"[\w-]+/[\w-]+@[0-9a-f]{40}", action) for action in used)
    assert not [action for action in used if "cache" in action or "artifact" in action]
    assert steps[0]["with"] == {"persist-credentials": False}
    # Nothing that comes from outside is pasted into a command.
    assert "${{" not in " ".join(commands)
    assert "inputs" not in text.split("jobs:")[1]
    # The steps before the last one are those of the assistant's own second half.
    assistant = yaml.safe_load(
        (ROOT / ".github" / "workflows" / "ask_the_data.yml").read_text(encoding="utf-8")
    )["jobs"]["answer"]["steps"]
    assert steps[:-1] == assistant[:-1]
