"""The second look at the test of the models: BigQuery has the last word.

The test of the models was first scored on the saved copies of the result tables, with
the local database DuckDB (judged.py). BigQuery's result is the reference of this
project, so the rules of the test give BigQuery the last word: a job runs every known
query and every query that a model or the look-up wrote in BigQuery as well, the same
code scores what BigQuery gives, and where an outcome differs, BigQuery's counts.

    python -m retail.assistant.last_word --look

is that job. It holds the key for BigQuery, and no AI model runs in it. A query reaches
BigQuery as it does in the assistant: through the safety checks, and through the trial
of the assistant's own second half (run_query.py). The job prints one line for each
answer. It prints no row of an answer, no figure of one and no word of BigQuery.

    uv run python -m retail.assistant.last_word --log the_log.txt --run 1234

saves the lines of the job's log in `reports/model_test/bigquery`. From then on the
outcomes of the second look are the scores of the test: judged.py writes the saved
outcome from them, and the page of the step is written from them.

The rules of the second look were written down before this file was:
`docs/decisions.md`, "Step 6.3: the second look". In short:

- A query of a model or of the look-up that BigQuery does not run shows no answer, as
  in the assistant.
- If BigQuery does not run a known query, the known answer of the saved copies stands
  for that question.
- Anything else that goes wrong stops the job, and nothing is scored.
"""

from __future__ import annotations

import argparse
import json
import sys
import traceback
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import duckdb
from google.api_core.exceptions import BadRequest, GoogleAPICallError

from retail.assistant import (
    baseline,
    bench,
    guard,
    judged,
    model_test,
    questions,
    run_query,
    score,
    tables,
)

# Where the lines of the second look are kept, inside the folder of the test.
FOLDER_NAME = "bigquery"
LINES_FILE = "outcomes.txt"
SOURCE_FILE = "source.json"

WHAT = (
    "The second look at the test of the models: what became of every answer when BigQuery "
    "ran the queries."
)

# How a line is printed, and how the end of the lines is marked.
OUTCOME = "OUTCOME "
END = "END OF OUTCOMES | {outcomes} outcomes | fingerprint {fingerprint}"
# The line that the job prints in front of its lines: what it looked at.
LOOKED_AT = "The second look at the saved records and queries with the fingerprint {fingerprint}."
# GitHub hides each line of a saved key in its public logs and prints this in its place. The
# key for BigQuery is saved as several lines, and two of them hold a single brace. So GitHub
# hides every brace in the log of this job, the two around each line of the job included.
HIDDEN = "***"

# The second look does not run before this moment. At first it was the first midnight of
# January 2027 on the west coast of the United States, where BigQuery counts its months.
# On 31 Dec 2026 the owner asked for the last steps to be quick, and Claude read that as
# "on this day". So the moment is the minute of the owner's words: docs/decisions.md has
# the change, which was made before the job ran.
NOT_BEFORE = datetime(2026, 12, 31, 17, 43, tzinfo=UTC)

# The most that the whole second look may read in BigQuery, counted before it starts:
# BigQuery counts at least ten megabytes for each table that a query reads.
LEAST_COUNTED_FOR_A_TABLE = 10 * 1024**2
MOST_IN_ALL = 8 * 1024**3

# Whether BigQuery ran the query of an answer.
RAN = "ran"
NO_QUERY = "no query"
NOT_RUN = "not run"
GIVEN = (RAN, NO_QUERY, NOT_RUN)

# Where the known answer of a question comes from. "none": the right outcome is no answer.
FROM_BIGQUERY = "bigquery"
FROM_THE_SAVED_COPIES = "saved copies"
NONE = "none"
KNOWN = (FROM_BIGQUERY, FROM_THE_SAVED_COPIES, NONE)

# The reason that BigQuery gives for a query that it cannot read or cannot work out.
INVALID_QUERY = "invalidQuery"

# Why BigQuery did not run a query: the three kinds that the rules name.
CALLED_INVALID = "BigQuery calls the query invalid"
STOPPED_BY_THE_TRIAL = "the trial stopped the query"
CANNOT_BE_SHOWN = "the answer is one that the assistant cannot show"
KINDS_OF_REFUSAL = (CALLED_INVALID, STOPPED_BY_THE_TRIAL, CANNOT_BE_SHOWN)


class LastWordError(Exception):
    """The second look cannot be taken, saved or read. The text says why."""


class BrokeOff(Exception):
    """BigQuery did not answer, for a reason that says nothing about a query."""


# ----------------------------------------------------------------------------------------
# BigQuery in the place of the bench
# ----------------------------------------------------------------------------------------


def reason_of(problem: GoogleAPICallError) -> str:
    """The reason that BigQuery gives for an error, if it is a plain word."""
    try:
        errors = list(getattr(problem, "errors", None) or [])
    except TypeError:
        errors = []
    first = errors[0] if errors else None
    reason = first.get("reason") if isinstance(first, Mapping) else None
    if isinstance(reason, str) and reason.isascii() and reason.isalnum() and len(reason) <= 40:
        return reason
    return "unknown"


class _Rows:
    """The rows of an answer, read to their end."""

    def __init__(self, schema: Sequence[object], rows: Sequence[object]) -> None:
        self.schema = schema
        self._rows = rows

    def __iter__(self):
        return iter(self._rows)


class _CarefulJob:
    """A job of BigQuery, as the careful client hands it out."""

    def __init__(self, job: object, client: Careful) -> None:
        self._job = job
        self._client = client

    def __getattr__(self, name: str) -> object:
        return getattr(self._job, name)

    def result(self, **wanted: object) -> _Rows:
        # The rows are read to their end here, so that a failure on the way is sorted
        # like every other one and is never taken for an answer that cannot be shown.
        try:
            found = self._job.result(**wanted)
            return _Rows(found.schema, list(found))
        except GoogleAPICallError as problem:
            raise self._client.sorted_out(problem) from None


class Careful:
    """BigQuery's client with one difference: only a refusal of a query itself comes back.

    The second half of the assistant (run_query.py) reports every error of BigQuery as
    "no answer". That is right for one question of one person. In the second look it
    would be wrong: an allowance that is used up would turn every answer of the test
    into none. So an error passes only if BigQuery calls the query itself invalid.
    Everything else stops the job.
    """

    def __init__(self, client: object) -> None:
        self._client = client
        # Whether the last error that passed was a refusal of the query itself.
        self.called_invalid = False

    @property
    def project(self) -> object:
        return self._client.project

    def sorted_out(self, problem: GoogleAPICallError) -> Exception:
        """The error to pass on: the same one for an invalid query, or the end of the job."""
        if isinstance(problem, BadRequest) and reason_of(problem) == INVALID_QUERY:
            self.called_invalid = True
            return problem
        return BrokeOff(
            f"BigQuery did not answer, and the reason says nothing about a query: "
            f"{reason_of(problem)} ({type(problem).__name__})."
        )

    def query(self, sql: str, job_config: object) -> _CarefulJob:
        try:
            return _CarefulJob(self._client.query(sql, job_config=job_config), self)
        except GoogleAPICallError as problem:
            raise self.sorted_out(problem) from None


class _Cursor:
    """An answer of BigQuery in the form that bench.run reads."""

    def __init__(self, names: Sequence[str], rows: Sequence[tuple]) -> None:
        self.description = [(name,) for name in names]
        self._rows = list(rows)

    def fetchmany(self, most: int) -> list[tuple]:
        return self._rows[:most]


class InBigQuery:
    """BigQuery in the place of the bench: score.py asks it as it asks the bench.

    Each different query is put to BigQuery once, however many answers it belongs to.
    A known query that BigQuery does not run is answered from the saved copies, as the
    rules say.
    """

    def __init__(
        self,
        client: object,
        listed: Mapping[str, tables.Table],
        saved_copies: duckdb.DuckDBPyConnection,
        known_queries: Sequence[str],
    ) -> None:
        self.client = Careful(client)
        self.listed = listed
        self.saved_copies = saved_copies
        self.known_queries = frozenset(known_queries)
        # What BigQuery made of each query: its answer, or the kind of the refusal.
        self.found: dict[str, tuple[list[str], list[tuple]] | str] = {}
        # The bytes that BigQuery counted for all answers together.
        self.counted = 0

    def _put(self, checked: guard.Checked) -> tuple[list[str], list[tuple]] | str:
        """Put one query to BigQuery, as the second half of the assistant does."""
        self.client.called_invalid = False
        try:
            run_query.trial(self.client, checked)
        except run_query.RunError:
            return CALLED_INVALID if self.client.called_invalid else STOPPED_BY_THE_TRIAL
        try:
            names, rows, counted = run_query.answer_of(self.client, checked)
        except (run_query.RunError, bench.BenchError):
            return CALLED_INVALID if self.client.called_invalid else CANNOT_BE_SHOWN
        self.counted += counted
        return names, rows

    def asked(self, sql: str) -> tuple[list[str], list[tuple]] | str:
        """What BigQuery made of a query. It is asked only the first time."""
        if sql not in self.found:
            try:
                checked = guard.check(sql, self.listed)
            except guard.Refused as refused:
                raise LastWordError(f"A saved query does not pass the checks: {refused}") from None
            if checked.sql != sql:
                raise LastWordError("A saved query is not written as the checks write it.")
            self.found[sql] = self._put(checked)
        return self.found[sql]

    def runs(self, sql: str) -> bool:
        """Whether BigQuery runs a query and gives an answer that can be shown."""
        return not isinstance(self.asked(sql), str)

    def execute(self, sql: str) -> object:
        """What bench.run calls. The answer of BigQuery, in the form of an answer of the bench."""
        found = self.asked(sql)
        if not isinstance(found, str):
            return _Cursor(*found)
        if sql in self.known_queries:
            return self.saved_copies.execute(sql)
        # The code below never hands a query that did not run to the scoring as a query.
        raise duckdb.Error("BigQuery did not run this query.")

    def refusals(self) -> dict[str, int]:
        """How many different queries BigQuery did not run, by the kind of the refusal."""
        kinds = [found for found in self.found.values() if isinstance(found, str)]
        return {kind: kinds.count(kind) for kind in KINDS_OF_REFUSAL}


# ----------------------------------------------------------------------------------------
# The second look
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Line:
    """What the second look found for one answer."""

    # Where the answer belongs: "round_1", or "practice_1" for a practice run.
    unit: str
    # The key of a model, or the look-up.
    candidate: str
    set_name: str
    id: str
    outcome: str
    # Whether an answer was shown.
    answered: bool
    # Whether the right tables were picked. None for a question that must get no answer.
    tables: bool | None
    # Whether BigQuery ran the query of the answer.
    given: str
    # Where the known answer comes from.
    known: str


@dataclass(frozen=True)
class Asked:
    """One answer that the second look goes through: the question, and what was made of it."""

    unit: str
    candidate: str
    set_name: str
    question: questions.Question
    sql: str
    picked: tuple[str, ...]


def units(folder: Path = judged.FOLDER) -> list[tuple[str, Path]]:
    """The folders with saved records that the second look goes through, in their order."""
    rounds = [
        (f"{judged.ROUND}{number}", judged.round_folder(number, folder))
        for number in range(1, judged.ROUNDS + 1)
    ]
    practice = [
        (f"{judged.PRACTICE}{number}", judged.practice_folder(number, folder))
        for number in judged.practice_runs(folder)
    ]
    return rounds + practice


def everything_asked(
    folder: Path,
    sets: Mapping[str, Sequence[questions.Question]],
    listed: Mapping[str, tables.Table],
) -> list[Asked]:
    """Every answer of the rounds and of the practice runs, in the order of the lines.

    The order is the one in which judged.py scores: unit by unit, set by set, the models
    in the order of the list and the look-up last, and the questions in their order.
    """
    found = []
    for unit, where in units(folder):
        try:
            saved = judged.saved(where, sets)
        except judged.JudgedError as problem:
            raise LastWordError(f"{unit}: {problem}") from None
        for set_name in saved.set_names:
            for model, records in saved.records.items():
                by_id = {record.id: record for record in records}
                for one in sets[set_name]:
                    record = by_id[one.id]
                    found.append(Asked(unit, model, set_name, one, record.sql, record.picked))
            for one in sets[set_name]:
                picked, sql = baseline.query_of(one.question, listed)
                found.append(Asked(unit, judged.LOOK_UP, set_name, one, sql, picked))
    return found


def fingerprint_of(asked: Sequence[Asked]) -> str:
    """A short code of everything that the second look goes through.

    It covers the saved queries, the known queries and the queries of the look-up. The
    job prints it, and the lines of a job are saved only where the same code comes out.
    """
    parts = [
        json.dumps(
            [one.unit, one.candidate, one.set_name, one.question.id, one.sql, one.question.sql],
            ensure_ascii=True,
        )
        for one in asked
    ]
    return model_test.fingerprint(parts)


def queries_of(asked: Sequence[Asked]) -> list[str]:
    """The different queries of the second look, the known ones included, in a set order."""
    return sorted(
        {one.sql for one in asked if one.sql} | {one.question.sql for one in asked} - {""}
    )


def would_count_at_least(asked: Sequence[Asked], listed: Mapping[str, tables.Table]) -> int:
    """The least that BigQuery counts for the whole second look, in bytes."""
    read = 0
    for sql in queries_of(asked):
        try:
            read += len(guard.check(sql, listed).tables)
        except guard.Refused as refused:
            raise LastWordError(f"A saved query does not pass the checks: {refused}") from None
    return read * LEAST_COUNTED_FOR_A_TABLE


def looked_at(one: Asked, listed: Mapping[str, tables.Table], in_bigquery: InBigQuery) -> Line:
    """Score one answer by what BigQuery gives, with the code that scored it before."""
    if not one.sql:
        given = NO_QUERY
    elif in_bigquery.runs(one.sql):
        given = RAN
    else:
        given = NOT_RUN
    if not one.question.has_an_answer:
        known = NONE
    elif in_bigquery.runs(one.question.sql):
        known = FROM_BIGQUERY
    else:
        known = FROM_THE_SAVED_COPIES
    # A query that BigQuery does not run shows no answer, as in the assistant.
    shown = one.sql if given == RAN else ""
    try:
        found = score.scored(one.question, shown, one.picked, listed, in_bigquery)
    except score.ScoreError as problem:
        raise LastWordError(
            f"{one.unit}, {one.candidate}, question {one.question.id}: {problem}"
        ) from None
    return Line(
        unit=one.unit,
        candidate=one.candidate,
        set_name=one.set_name,
        id=one.question.id,
        outcome=found.outcome,
        answered=found.answered,
        tables=found.picked_the_right_tables,
        given=given,
        known=known,
    )


def look(
    asked: Sequence[Asked], listed: Mapping[str, tables.Table], in_bigquery: InBigQuery
) -> list[Line]:
    """The second look: every answer, scored by what BigQuery gives."""
    return [looked_at(one, listed, in_bigquery) for one in asked]


# ----------------------------------------------------------------------------------------
# The lines: printed, read and saved
# ----------------------------------------------------------------------------------------


def as_text(line: Line) -> str:
    """A line as plain characters."""
    return json.dumps(asdict(line), ensure_ascii=True, sort_keys=True)


def printed(lines: Sequence[Line]) -> list[str]:
    """What the job prints: every line, and the end with the fingerprint."""
    texts = [as_text(line) for line in lines]
    return [OUTCOME + text for text in texts] + [
        END.format(outcomes=len(texts), fingerprint=model_test.fingerprint(texts))
    ]


def from_text(text: str) -> Line:
    """The line that a text holds. The text is read as text from outside."""
    try:
        content = json.loads(text)
    except ValueError:
        raise LastWordError("A line is no line of the kind that the job prints.") from None
    if not isinstance(content, dict) or sorted(content) != sorted(Line.__annotations__):
        raise LastWordError("A line does not have the parts of a line.")
    for part in ("unit", "candidate", "set_name", "id", "outcome", "given", "known"):
        value = content[part]
        if not isinstance(value, str) or not value.isascii() or len(value) > 60:
            raise LastWordError(f"A line has a part {part} that is no short plain text.")
    if content["outcome"] not in score.OUTCOMES:
        raise LastWordError("A line has an outcome that is none.")
    if content["given"] not in GIVEN or content["known"] not in KNOWN:
        raise LastWordError("A line says something about BigQuery that no line says.")
    if not isinstance(content["answered"], bool):
        raise LastWordError("A line does not say whether an answer was shown.")
    if content["tables"] is not None and not isinstance(content["tables"], bool):
        raise LastWordError("A line does not say plainly whether the right tables were picked.")
    return Line(**content)


def with_its_braces(text: str) -> str:
    """A line with the two braces around it that GitHub hides in the log of the job.

    This does not decide whether the line is the one that the job printed. The fingerprint
    of all lines does, and the job worked it out before GitHub hid anything.
    """
    inside = text.removeprefix(HIDDEN).removesuffix(HIDDEN)
    return "{" + inside + "}" if text == HIDDEN + inside + HIDDEN else text


def from_log(log: str) -> list[Line]:
    """The lines in the log of the job. Stops unless every line is there, as printed."""
    texts = []
    ends = []
    for row in log.splitlines():
        if OUTCOME in row:
            texts.append(with_its_braces(row.split(OUTCOME, 1)[1].strip()))
        elif "END OF OUTCOMES | " in row:
            ends.append(row[row.index("END OF OUTCOMES | ") :].strip())
    if len(ends) != 1:
        raise LastWordError("The log does not hold the end of the lines exactly once.")
    if ends[0] != END.format(outcomes=len(texts), fingerprint=model_test.fingerprint(texts)):
        raise LastWordError("The lines of the log are not the ones that the job printed.")
    return [from_text(text) for text in texts]


def fit(lines: Sequence[Line], asked: Sequence[Asked]) -> None:
    """Stop unless the lines are the lines of these answers, one for each and in order.

    A line also has to fit its answer: an answer without a query has no query that
    BigQuery could run, a question that must get no answer has no known answer, and an
    answer is shown only if BigQuery ran its query.
    """
    if len(lines) != len(asked):
        raise LastWordError(
            f"The second look has {len(lines)} lines, and the saved records hold "
            f"{len(asked)} answers."
        )
    for line, one in zip(lines, asked, strict=True):
        where = f"{one.unit}, {one.candidate}, question {one.question.id}"
        if (line.unit, line.candidate, line.set_name, line.id) != (
            one.unit,
            one.candidate,
            one.set_name,
            one.question.id,
        ):
            raise LastWordError(f"The line of {where} stands at another place.")
        if (line.given == NO_QUERY) != (not one.sql):
            raise LastWordError(
                f"{where}: the line and the record differ on whether there is a query."
            )
        if (line.known == NONE) != (not one.question.has_an_answer):
            raise LastWordError(f"{where}: the line and the question differ on the known answer.")
        if line.answered != (line.given == RAN):
            raise LastWordError(f"{where}: an answer is shown exactly if BigQuery ran its query.")
        if (line.tables is None) != (not one.question.has_an_answer):
            raise LastWordError(f"{where}: the line and the question differ on the tables.")
        if one.question.has_an_answer:
            fits = (line.outcome == score.NO_ANSWER) == (not line.answered)
        else:
            fits = line.outcome == (score.WRONG if line.answered else score.RIGHT)
        if not fits:
            raise LastWordError(f"{where}: the outcome does not fit what was shown.")


def folder_of(folder: Path = judged.FOLDER) -> Path:
    """Where the lines of the second look are kept."""
    return folder / FOLDER_NAME


def collect(
    log: str,
    run: str,
    folder: Path = judged.FOLDER,
    sets: Mapping[str, Sequence[questions.Question]] | None = None,
    listed: Mapping[str, tables.Table] | None = None,
) -> int:
    """Save the lines of the second look from the log of its job. Returns how many there are."""
    if is_saved(folder):
        # The second look is one run, and whatever it gives stands.
        raise LastWordError(
            "A second look is saved already. It is one run, and its lines are not written over."
        )
    if not judged.RUN_NUMBER.fullmatch(run):
        raise LastWordError("The number of the run on GitHub has to be a plain number.")
    sets = questions.load() if sets is None else sets
    listed = tables.load() if listed is None else listed
    asked = everything_asked(folder, sets, listed)
    fingerprint = fingerprint_of(asked)
    expected = LOOKED_AT.format(fingerprint=fingerprint)
    if not any(row.rstrip().endswith(expected) for row in log.splitlines()):
        raise LastWordError(f"The log does not hold the line: {expected}")
    lines = from_log(log)
    fit(lines, asked)
    rows = printed(lines)
    where = folder_of(folder)
    where.mkdir(parents=True, exist_ok=True)
    source = {
        "what": WHAT,
        "github_run": run,
        "looked_at": fingerprint,
        "outcomes": len(lines),
        "fingerprint": model_test.fingerprint([as_text(line) for line in lines]),
    }
    (where / LINES_FILE).write_text("\n".join(rows) + "\n", encoding="ascii")
    (where / SOURCE_FILE).write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
    return len(lines)


# ----------------------------------------------------------------------------------------
# What the rules make of the second look
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Difference:
    """An answer whose outcome in BigQuery is not its outcome on the saved copies."""

    unit: str
    candidate: str
    set_name: str
    id: str
    on_the_saved_copies: str
    in_bigquery: str
    # Whether BigQuery ran the query of the answer.
    given: str


@dataclass(frozen=True)
class Look:
    """The saved second look, and what the rules make of it."""

    # The run on GitHub that printed the lines.
    run: str
    lines: tuple[Line, ...]
    # The rounds of the test and the practice runs, by BigQuery's outcomes.
    rounds: judged.Rounds
    practice: Mapping[int, judged.Results]
    # The answers whose outcome differs from the one on the saved copies.
    differences: tuple[Difference, ...]
    # How many different queries were put to BigQuery, and how many of them it did not
    # run: of the models and the look-up, and of the known ones.
    queries: int
    queries_not_run: int
    known_queries: int
    known_queries_not_run: int


def is_saved(folder: Path = judged.FOLDER) -> bool:
    """Whether the second look has been taken and saved."""
    return (folder_of(folder) / SOURCE_FILE).exists()


def _results_of(
    lines: Sequence[Line],
    saved: judged.Saved,
    sets: Mapping[str, Sequence[questions.Question]],
) -> judged.Results:
    """The lines of one round or practice run in the form in which judged.py scores."""
    scored = {}
    seconds = {}
    for set_name in saved.set_names:
        level = {one.id: one.level for one in sets[set_name]}
        for candidate in (*saved.records, judged.LOOK_UP):
            scored[candidate, set_name] = tuple(
                score.Scored(line.id, level[line.id], line.outcome, line.answered, line.tables)
                for line in lines
                if (line.candidate, line.set_name) == (candidate, set_name)
            )
        for model, records in saved.records.items():
            by_id = {record.id: record for record in records}
            seconds[model, set_name] = sum(by_id[one.id].seconds for one in sets[set_name])
    return judged.Results(saved.set_names, tuple(saved.records), saved.runs, scored, seconds)


def saved_look(
    on_the_saved_copies: judged.Rounds,
    practice_on_the_saved_copies: Mapping[int, judged.Results],
    folder: Path = judged.FOLDER,
    sets: Mapping[str, Sequence[questions.Question]] | None = None,
    listed: Mapping[str, tables.Table] | None = None,
) -> Look | None:
    """The saved second look, or None if it has not been taken.

    The lines are refused if one was changed or is missing, if they were made from other
    records than the saved ones, or if an answer without a query has another outcome
    than on the saved copies: such an answer never reaches a database.
    """
    if not is_saved(folder):
        return None
    sets = questions.load() if sets is None else sets
    listed = tables.load() if listed is None else listed
    where = folder_of(folder)
    try:
        source = json.loads((where / SOURCE_FILE).read_text(encoding="utf-8"))
        text = (where / LINES_FILE).read_text(encoding="ascii")
    except FileNotFoundError as problem:
        raise LastWordError(f"{problem.filename} is missing.") from None
    lines = from_log(text)
    if model_test.fingerprint([as_text(line) for line in lines]) != source.get("fingerprint"):
        raise LastWordError(f"{LINES_FILE} was changed after it was saved.")
    asked = everything_asked(folder, sets, listed)
    if source.get("looked_at") != fingerprint_of(asked):
        raise LastWordError("The second look was taken at other records than the saved ones.")
    run = str(source.get("github_run", ""))
    if not judged.RUN_NUMBER.fullmatch(run):
        raise LastWordError("The saved second look does not name its run on GitHub.")
    fit(lines, asked)

    before = {
        f"{judged.ROUND}{number}": one
        for number, one in enumerate(on_the_saved_copies.rounds, start=1)
    } | {f"{judged.PRACTICE}{number}": one for number, one in practice_on_the_saved_copies.items()}
    by_unit: dict[str, list[Line]] = {}
    for line in lines:
        by_unit.setdefault(line.unit, []).append(line)
    if set(by_unit) != set(before):
        raise LastWordError("The second look does not cover the rounds and practice runs.")
    found = {}
    differences = []
    for unit, where_of_the_unit in units(folder):
        saved = judged.saved(where_of_the_unit, sets)
        found[unit] = _results_of(by_unit[unit], saved, sets)
        for key, scored in found[unit].scored.items():
            earlier = before[unit].scored[key]
            if [one.id for one in scored] != [one.id for one in earlier]:
                raise LastWordError(f"{unit}: the second look holds other questions.")
            given = {
                line.id: line.given
                for line in by_unit[unit]
                if (line.candidate, line.set_name) == key
            }
            for now, then in zip(scored, earlier, strict=True):
                if now.picked_the_right_tables != then.picked_the_right_tables:
                    raise LastWordError(
                        f"{unit}: the picked tables of an answer cannot depend on the database."
                    )
                if now.outcome == then.outcome:
                    continue
                if given[now.id] == NO_QUERY:
                    raise LastWordError(
                        f"{unit}: an answer without a query has another outcome than on the "
                        "saved copies."
                    )
                differences.append(
                    Difference(
                        unit, key[0], key[1], now.id, then.outcome, now.outcome, given[now.id]
                    )
                )
    rounds = judged.Rounds(
        tuple(found[f"{judged.ROUND}{number}"] for number in range(1, judged.ROUNDS + 1))
    )
    practice = {
        number: found[f"{judged.PRACTICE}{number}"] for number in practice_on_the_saved_copies
    }

    of_the_candidates = {one.sql for one in asked if one.sql}
    not_run = {one.sql for one, line in zip(asked, lines, strict=True) if line.given == NOT_RUN}
    known = {one.question.sql for one in asked if one.question.has_an_answer}
    known_not_run = {
        one.question.sql
        for one, line in zip(asked, lines, strict=True)
        if line.known == FROM_THE_SAVED_COPIES
    }
    for one, line in zip(asked, lines, strict=True):
        # BigQuery is asked once for each query, so one query cannot run here and not there.
        if one.sql and (line.given == NOT_RUN) != (one.sql in not_run):
            raise LastWordError("The second look says two things about one query.")
        if one.question.has_an_answer and (line.known == FROM_THE_SAVED_COPIES) != (
            one.question.sql in known_not_run
        ):
            raise LastWordError("The second look says two things about one known query.")
    return Look(
        run=run,
        lines=tuple(lines),
        rounds=rounds,
        practice=practice,
        differences=tuple(differences),
        queries=len(of_the_candidates),
        queries_not_run=len(not_run),
        known_queries=len(known),
        known_queries_not_run=len(known_not_run),
    )


def that_count(
    folder: Path = judged.FOLDER,
    sets: Mapping[str, Sequence[questions.Question]] | None = None,
    listed: Mapping[str, tables.Table] | None = None,
    database: duckdb.DuckDBPyConnection | None = None,
) -> tuple[judged.Rounds, Look | None]:
    """The rounds of the test by the outcomes that count, and the second look if it is saved.

    Until BigQuery has had the last word, the outcomes on the saved copies count.
    Afterwards BigQuery's do.
    """
    sets = questions.load() if sets is None else sets
    listed = tables.load() if listed is None else listed
    database = bench.bench(listed) if database is None else database
    on_the_saved_copies = judged.all_rounds(folder, sets, listed, database)
    if not is_saved(folder):
        return on_the_saved_copies, None
    practice = {
        number: judged.results(judged.practice_folder(number, folder), sets, listed, database)
        for number in judged.practice_runs(folder)
    }
    found = saved_look(on_the_saved_copies, practice, folder, sets, listed)
    assert found is not None
    return found.rounds, found


# ----------------------------------------------------------------------------------------
# The job
# ----------------------------------------------------------------------------------------


def take(
    client: object,
    folder: Path = judged.FOLDER,
    sets: Mapping[str, Sequence[questions.Question]] | None = None,
    listed: Mapping[str, tables.Table] | None = None,
    say: Callable[[str], None] = print,
    now: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> list[str]:
    """Take the second look and return the lines to print. `client` is BigQuery's client."""
    if now() < NOT_BEFORE:
        raise LastWordError(
            "The second look does not start before 31 Dec 2026, 17:43 world time. The "
            "owner asked for it on that day."
        )
    if is_saved(folder):
        # The rules say that the second look is one run. Without this, a person could
        # start the job once more by hand as soon as its file is on the main branch.
        raise LastWordError(
            "The second look has been taken, and its lines are saved. It is one run."
        )
    sets = questions.load() if sets is None else sets
    listed = tables.load() if listed is None else listed
    asked = everything_asked(folder, sets, listed)
    least = would_count_at_least(asked, listed)
    if least > MOST_IN_ALL:
        raise LastWordError(
            f"The second look would read at least {least / 1024**3:.1f} GiB, and the limit "
            f"is {MOST_IN_ALL / 1024**3:.0f} GiB."
        )
    say(LOOKED_AT.format(fingerprint=fingerprint_of(asked)))
    say(
        f"{len(asked):,} answers and {len(queries_of(asked)):,} different queries. BigQuery "
        f"counts at least {least / 1024**3:.1f} GiB for them."
    )
    in_bigquery = InBigQuery(
        client,
        listed,
        bench.bench(listed),
        [one.question.sql for one in asked if one.question.has_an_answer],
    )
    lines = look(asked, listed, in_bigquery)
    fit(lines, asked)
    refusals = in_bigquery.refusals()
    not_run = sum(refusals.values())
    say(
        f"BigQuery was asked {len(in_bigquery.found):,} different queries. It ran "
        f"{len(in_bigquery.found) - not_run:,} of them and did not run {not_run:,}."
    )
    for kind, number in refusals.items():
        say(f"Not run because {kind}: {number:,}.")
    say(f"BigQuery counts {in_bigquery.counted / 1024**3:.2f} GiB for the second look.")
    return printed(lines)


def where_it_happened(problem: BaseException) -> str:
    """Where an error arose: files, lines and functions, and none of the error's own words."""
    frames = traceback.extract_tb(problem.__traceback__)[-6:]
    return " < ".join(
        f"{Path(frame.filename).name}:{frame.lineno} {frame.name}" for frame in reversed(frames)
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Let BigQuery have the last word on the model test."
    )
    parser.add_argument("--look", action="store_true", help="take the second look, in BigQuery")
    parser.add_argument("--log", type=Path, help="a saved copy of the log of the job")
    parser.add_argument("--run", help="the number of the run on GitHub")
    parser.add_argument("--folder", type=Path, default=judged.FOLDER, help="where the records are")
    arguments = parser.parse_args(argv)
    try:
        if arguments.look:
            # Loaded here, so that saving and reading the lines needs no key and no client.
            from google.cloud import bigquery

            from retail.ingest.load_raw import LOCATION

            for row in take(bigquery.Client(location=LOCATION), arguments.folder):
                print(row)
        if arguments.log:
            if not arguments.run:
                raise LastWordError("A log needs the number of its run on GitHub.")
            number = collect(
                arguments.log.read_text(encoding="utf-8"), arguments.run, arguments.folder
            )
            print(f"Saved {number:,} lines of the second look in {folder_of(arguments.folder)}.")
    except (LastWordError, BrokeOff, judged.JudgedError) as problem:
        print(f"Stopped: {problem}")
        return 1
    except Exception as problem:
        # The words of an error that nobody foresaw can quote a query or name the project
        # in Google Cloud, and the log of the job is public. So only its kind and the
        # place in the code are printed.
        print(
            f"Stopped by an error that was not foreseen: {type(problem).__name__}, at "
            f"{where_it_happened(problem)}."
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
