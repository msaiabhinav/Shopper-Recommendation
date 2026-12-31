"""The records of the test of the models, saved, and what the rules make of them.

The job of the test prints what each model wrote for each question (model_test.py). A
saved copy of a job's log goes in here, and the records of that model are written to a
small file in `reports/model_test`:

    uv run python -m retail.assistant.judged --log the_log.txt --model qwen3-4b \\
        --run 1234 --round 1

**The test has three rounds.** Every model answers every question of the test three
times, in three jobs on three machines, because the same question does not always get
the same answer on another machine. The records of each round are kept in a folder of
their own, `round_1` to `round_3`, and what counts is all three together.

The records of a practice run, on the questions for trying things out, go into a folder
of their own next to them: `--practice 1` for the first practice run, `--practice 2` for
the second. They decide nothing.

From the saved records, this file works out everything that the rules of the test ask
for (`docs/decisions.md`, "Step 6.3"): what became of every question for every model and
for the look-up without a model, which model the selection questions name, and the check
of the step on the judging questions. Nothing of that is saved by hand, and the page of
the step is written from here.

    uv run python -m retail.assistant.judged --result

writes the outcome into `reports/model_test/result.json`, one small file that the
assistant and the weekly brief read to know which model was chosen. A test makes sure
that the file says what the records give.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import duckdb

from retail.ai import local
from retail.assistant import baseline, bench, model_test, questions, score, tables
from retail.reports.answers import REPORTS

FOLDER = REPORTS / "model_test"
PRACTICE = "practice_"
# Every model answers the questions of the test this many times, each time in a job of
# its own. The folders of the rounds are called round_1, round_2 and so on.
ROUNDS = 3
ROUND = "round_"
SOURCE_FILE = "source.json"
RESULT_FILE = "result.json"
RUN_NUMBER = re.compile(r"[0-9]{1,20}")

# What the look-up without a model is called among the candidates.
LOOK_UP = "look-up"

WHAT = "The test of the models of the ask-the-data assistant: what each model wrote."
WHAT_OF_THE_PRACTICE = "A practice run on the questions for trying things out. It decides nothing."


class JudgedError(Exception):
    """The saved records are not as they have to be. The text says why."""


def file_of(model: str) -> str:
    return f"records_{model}.txt"


def round_folder(number: int, folder: Path = FOLDER) -> Path:
    """Where the records of one round of the test are kept."""
    return folder / f"{ROUND}{number}"


def practice_folder(number: int, folder: Path = FOLDER) -> Path:
    """Where the records of a practice run are kept."""
    return folder / f"{PRACTICE}{number}"


def practice_runs(folder: Path = FOLDER) -> list[int]:
    """The practice runs that have saved records, in their order."""
    return sorted(
        int(found.name.removeprefix(PRACTICE))
        for found in folder.glob(f"{PRACTICE}[1-9]")
        if (found / SOURCE_FILE).exists()
    )


def ids_of(set_names: Sequence[str], sets: Mapping[str, Sequence[questions.Question]]) -> list:
    return [one.id for name in set_names for one in sets[name]]


def listed_model(key: str) -> local.LocalModel:
    """The model with this key, if it is one of the list."""
    for one in local.MODELS:
        if one.key == key:
            return one
    raise JudgedError(f"{key} is none of the models of the list.")


def is_the_log_of(
    log: str, model: str, set_names: Sequence[str], round_number: int | None = None
) -> None:
    """Stop unless the log itself says that it is the log of this model, sets and round.

    A job prints that line in front of its records (model_test.said_first). Twelve logs
    of one run look alike, and this keeps one from being saved in the place of another.
    """
    expected = model_test.said_first(listed_model(model).name, set_names, round_number)
    if not any(line.rstrip().endswith(expected) for line in log.splitlines()):
        raise JudgedError(f"The log does not hold the line: {expected}")


def collect(
    log: str,
    model: str,
    run: str,
    set_names: Sequence[str],
    folder: Path,
    sets: Mapping[str, Sequence[questions.Question]] | None = None,
) -> int:
    """Save the records of one model from the log of its job. Returns how many there are."""
    if not RUN_NUMBER.fullmatch(run):
        raise JudgedError("The number of the run on GitHub has to be a plain number.")
    listed_model(model)
    sets = questions.load() if sets is None else sets
    try:
        records = model_test.from_log(log)
    except model_test.RecordsError as problem:
        raise JudgedError(str(problem)) from None
    if [record.id for record in records] != ids_of(set_names, sets):
        raise JudgedError("The log does not hold one record for every question that was asked.")
    lines = model_test.printed(records)
    folder.mkdir(parents=True, exist_ok=True)
    source_file = folder / SOURCE_FILE
    source = (
        json.loads(source_file.read_text(encoding="utf-8"))
        if source_file.exists()
        else {
            "what": WHAT_OF_THE_PRACTICE if folder.name.startswith(PRACTICE) else WHAT,
            "records": {},
        }
    )
    if source.get("sets", list(set_names)) != list(set_names):
        raise JudgedError("The folder holds records of other sets of questions.")
    source["sets"] = list(set_names)
    source["records"][model] = {
        "github_run": run,
        "records": len(records),
        "fingerprint": model_test.fingerprint([model_test.as_line(one) for one in records]),
    }
    # The models stand in the order of the list, whatever order they were saved in.
    source["records"] = {
        one.key: source["records"][one.key] for one in local.MODELS if one.key in source["records"]
    }
    (folder / file_of(model)).write_text("\n".join(lines) + "\n", encoding="ascii")
    source_file.write_text(json.dumps(source, indent=2) + "\n", encoding="utf-8")
    return len(records)


@dataclass(frozen=True)
class Saved:
    """The saved records of a folder."""

    set_names: tuple[str, ...]
    # The records of every model that has some, by the key of the model.
    records: Mapping[str, tuple[model_test.Record, ...]]
    # The run on GitHub that each model's records come from.
    runs: Mapping[str, str]


def saved(
    folder: Path = FOLDER, sets: Mapping[str, Sequence[questions.Question]] | None = None
) -> Saved:
    """The saved records of a folder. A file that was changed after it was saved is refused."""
    sets = questions.load() if sets is None else sets
    try:
        source = json.loads((folder / SOURCE_FILE).read_text(encoding="utf-8"))
        texts = {
            model: (folder / file_of(model)).read_text(encoding="ascii")
            for model in source["records"]
        }
    except FileNotFoundError as problem:
        raise JudgedError(
            f"{problem.filename} is missing. Save the records first: see judged.py."
        ) from None
    set_names = tuple(source["sets"])
    wanted = ids_of(set_names, sets)
    records = {}
    for model, text in texts.items():
        try:
            found = model_test.from_log(text)
        except model_test.RecordsError as problem:
            raise JudgedError(f"{file_of(model)}: {problem}") from None
        fingerprint = model_test.fingerprint([model_test.as_line(one) for one in found])
        if fingerprint != source["records"][model]["fingerprint"]:
            raise JudgedError(f"{file_of(model)} was changed after it was saved.")
        if [record.id for record in found] != wanted:
            raise JudgedError(f"{file_of(model)} does not hold one record for every question.")
        records[model] = tuple(found)
    runs = {model: source["records"][model]["github_run"] for model in records}
    return Saved(set_names, records, runs)


@dataclass(frozen=True)
class Results:
    """What the rules make of the saved records."""

    set_names: tuple[str, ...]
    # The models with records, in the order of the list of models.
    models: tuple[str, ...]
    runs: Mapping[str, str]
    # What became of every question, by candidate and by set of questions. The candidates
    # are the models and the look-up without a model.
    scored: Mapping[tuple[str, str], tuple[score.Scored, ...]]
    # How long each model took for the questions of a set, in seconds.
    seconds: Mapping[tuple[str, str], int]

    @property
    def candidates(self) -> tuple[str, ...]:
        return (*self.models, LOOK_UP)

    def total(self, candidate: str, set_name: str, level: int | None = None) -> score.Total:
        """How a candidate did on a set of questions, or on one level of it."""
        found = self.scored[candidate, set_name]
        return score.total_of([one for one in found if level is None or one.level == level])

    @property
    def chosen(self) -> str:
        """The model that the selection questions name."""
        sizes = {one.key: one.file.size for one in local.MODELS}
        return score.chosen(
            {model: self.total(model, questions.SELECTION) for model in self.models}, sizes
        )

    @property
    def check(self) -> score.Check:
        """The check of the step: the chosen model on the judging questions."""
        return score.the_check(
            self.total(self.chosen, questions.JUDGING), self.total(LOOK_UP, questions.JUDGING)
        )


def results(
    folder: Path = FOLDER,
    sets: Mapping[str, Sequence[questions.Question]] | None = None,
    listed: Mapping[str, tables.Table] | None = None,
    database: duckdb.DuckDBPyConnection | None = None,
) -> Results:
    """Score the saved records of a folder, and the look-up next to them."""
    sets = questions.load() if sets is None else sets
    listed = tables.load() if listed is None else listed
    database = bench.bench(listed) if database is None else database
    found = saved(folder, sets)
    scored = {}
    seconds = {}
    for name in found.set_names:
        asked = sets[name]
        for model, records in found.records.items():
            by_id = {record.id: record for record in records}
            try:
                scored[model, name] = tuple(
                    score.scored(one, by_id[one.id].sql, by_id[one.id].picked, listed, database)
                    for one in asked
                )
            except score.ScoreError as problem:
                raise JudgedError(f"{file_of(model)}: {problem}") from None
            seconds[model, name] = sum(by_id[one.id].seconds for one in asked)
        looked_up = []
        for one in asked:
            picked, sql = baseline.query_of(one.question, listed)
            looked_up.append(score.scored(one, sql, picked, listed, database))
        scored[LOOK_UP, name] = tuple(looked_up)
    return Results(found.set_names, tuple(found.records), found.runs, scored, seconds)


@dataclass(frozen=True)
class Rounds:
    """The rounds of the test, and what the rules make of all of them together.

    A question that is asked in three rounds counts three times: once for each answer
    that it got. The look-up without a model gives the same answer every time, and it is
    counted in every round as well, so that both are counted alike.
    """

    rounds: tuple[Results, ...]

    @property
    def models(self) -> tuple[str, ...]:
        return self.rounds[0].models

    @property
    def candidates(self) -> tuple[str, ...]:
        return self.rounds[0].candidates

    def total(self, candidate: str, set_name: str, level: int | None = None) -> score.Total:
        """How a candidate did on a set of questions over all rounds, or on one level of it."""
        return score.together([one.total(candidate, set_name, level) for one in self.rounds])

    def seconds(self, model: str, set_name: str) -> int:
        """How long a model took for the questions of a set, over all rounds."""
        return sum(one.seconds[model, set_name] for one in self.rounds)

    @property
    def chosen(self) -> str:
        """The model that the selection questions name, over all rounds."""
        sizes = {one.key: one.file.size for one in local.MODELS}
        return score.chosen(
            {model: self.total(model, questions.SELECTION) for model in self.models}, sizes
        )

    @property
    def check(self) -> score.Check:
        """The check of the step: the chosen model on the judging questions, over all rounds."""
        return score.the_check(
            self.total(self.chosen, questions.JUDGING), self.total(LOOK_UP, questions.JUDGING)
        )


def all_rounds(
    folder: Path = FOLDER,
    sets: Mapping[str, Sequence[questions.Question]] | None = None,
    listed: Mapping[str, tables.Table] | None = None,
    database: duckdb.DuckDBPyConnection | None = None,
) -> Rounds:
    """Score the saved records of every round of the test. Stops unless all are there."""
    sets = questions.load() if sets is None else sets
    listed = tables.load() if listed is None else listed
    database = bench.bench(listed) if database is None else database
    found = []
    for number in range(1, ROUNDS + 1):
        one = results(round_folder(number, folder), sets, listed, database)
        if one.set_names != questions.SETS_OF_THE_TEST:
            raise JudgedError(f"Round {number} does not hold the records of the test.")
        if found and one.models != found[0].models:
            raise JudgedError(f"Round {number} holds the records of other models than round 1.")
        found.append(one)
    return Rounds(tuple(found))


# What the saved outcome says once BigQuery has had the last word (last_word.py).
SCORED_IN_BIGQUERY = "in BigQuery"


def result_of(found: Rounds, second_look: str = "") -> dict[str, object]:
    """The outcome of the test in a few lines, for the code that needs only that.

    `second_look` is the number of the run in which BigQuery had the last word, if the
    rounds are scored by BigQuery's outcomes. Until then the outcome says nothing of it.
    """
    check = found.check
    outcome: dict[str, object] = {
        "what": "The outcome of the test of the models, worked out from the saved records.",
        "rounds": len(found.rounds),
        "chosen": found.chosen,
        "questions": check.questions,
        "right": check.right,
        "right_of_the_look_up": check.right_of_the_look_up,
        "verdict": check.verdict,
    }
    if second_look:
        outcome["scored"] = SCORED_IN_BIGQUERY
        outcome["second_look"] = second_look
    return outcome


def result(folder: Path = FOLDER) -> dict[str, object]:
    """The saved outcome of the test."""
    try:
        return json.loads((folder / RESULT_FILE).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise JudgedError(
            "The test of the models has no saved outcome yet: see judged.py."
        ) from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Save and score the records of the model test.")
    parser.add_argument("--log", type=Path, help="a saved copy of the log of one job")
    parser.add_argument("--model", help="the model of that job, by its key")
    parser.add_argument("--run", help="the number of the run on GitHub")
    parser.add_argument(
        "--round", type=int, choices=range(1, ROUNDS + 1), help="which round the log is of"
    )
    parser.add_argument(
        "--practice", type=int, choices=range(1, 10), help="which practice run the log is of"
    )
    parser.add_argument("--result", action="store_true", help="write the outcome of the test")
    parser.add_argument("--folder", type=Path, default=FOLDER, help="where the records are kept")
    arguments = parser.parse_args(argv)
    try:
        if arguments.log:
            if not (arguments.model and arguments.run):
                raise JudgedError("A log needs the model of its job and the number of the run.")
            if bool(arguments.round) == bool(arguments.practice):
                raise JudgedError(
                    "A log is the log of one round of the test or of one practice run: "
                    "give --round or --practice."
                )
            if arguments.practice:
                folder = practice_folder(arguments.practice, arguments.folder)
                set_names = (questions.DEVELOPMENT,)
            else:
                folder = round_folder(arguments.round, arguments.folder)
                set_names = questions.SETS_OF_THE_TEST
            log = arguments.log.read_text(encoding="utf-8")
            is_the_log_of(log, arguments.model, set_names, arguments.round)
            number = collect(log, arguments.model, arguments.run, set_names, folder)
            print(f"Saved {number} records of {arguments.model} in {folder}.")
        if arguments.result:
            # Loaded here, because last_word.py builds on this file. Until BigQuery has
            # had the last word, the outcomes on the saved copies count.
            from retail.assistant import last_word

            try:
                rounds, look = last_word.that_count(arguments.folder)
            except last_word.LastWordError as problem:
                raise JudgedError(f"The second look: {problem}") from None
            content = result_of(rounds, look.run if look else "")
            (arguments.folder / RESULT_FILE).write_text(
                json.dumps(content, indent=2) + "\n", encoding="utf-8"
            )
            print(f"Wrote {arguments.folder / RESULT_FILE}.")
    except JudgedError as problem:
        print(f"Stopped: {problem}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
