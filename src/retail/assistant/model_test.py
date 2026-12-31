"""The test of the models: one model answers the questions with known answers.

    python -m retail.assistant.model_test --model qwen3-4b --sets selection judging \\
        --folder "$RUNNER_TEMP/model" --out records.json

The job runs on a machine without a key of any kind. The model picks the tables for
every question first, and writes the queries afterwards. The order has a plain reason:
the program that runs the model remembers the start of the text it read last, and the
list of all tables is long. Each query is checked and tried out exactly as in the
assistant (ask.py), with one second try.

**The job does not score.** It keeps what the model wrote for each question, as one
record, and prints the records. Whether an answer is right is worked out afterwards, from
the records and the saved result tables (score.py), by rules that were written down
before this job ran on a test question.

A record holds text of a model: what it wrote when it picked the tables, and the queries
it wrote. That text is plain letters of a set length, and it is the result of the test, so
it is printed. It holds no row of data: the model never sees one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from retail.ai import local, setting
from retail.assistant import ask, bench, questions, tables

# How a record is printed, and how the end of the records is marked.
RECORD = "RECORD "
END = "END OF RECORDS | {records} records | fingerprint {fingerprint}"


class RecordsError(Exception):
    """The records of a job cannot be read."""


@dataclass(frozen=True)
class Record:
    """What a model made of one question."""

    id: str
    picked: tuple[str, ...]
    # The query that passed the checks and ran, or nothing.
    sql: str
    # Why there is no query, or nothing.
    refusal: str
    written: tuple[str, ...]
    reasons: tuple[str, ...]
    # How long the model took for this question, in whole seconds.
    seconds: int
    # What the model wrote when it picked the tables, as plain text. The records of the
    # first two practice runs were made before this part existed: they have None here.
    pick: str | None = None


def answers_of(
    asked: Sequence[questions.Question],
    listed: Mapping[str, tables.Table],
    ask_the_model: ask.Asker,
    try_out: ask.TryOut,
    say: Callable[[str], None] = print,
    clock: Callable[[], float] = time.monotonic,
) -> list[Record]:
    """Let the model answer every question: first all picks, then all queries."""
    picked = {}
    pick_texts = {}
    seconds = {}
    # The questions for which the server of the model sent no answer that can be used. It
    # is a matter of the one request, so the job goes on, as the assistant would for the
    # next person. A server that does not answer at all stops the job.
    without_a_reply = set()
    for place, one in enumerate(asked, start=1):
        started = clock()
        try:
            picked[one.id], pick_texts[one.id] = ask.pick_and_text(
                ask.tidy_question(one.question), listed, ask_the_model
            )
        except setting.NoUsableAnswer:
            picked[one.id], pick_texts[one.id] = (), ""
            without_a_reply.add(one.id)
        seconds[one.id] = clock() - started
        say(f"Picked for question {place} of {len(asked)}.")
    drafts = {}
    # Questions on the same tables follow each other, so the model reads about a table once.
    in_turn = sorted(asked, key=lambda one: (picked[one.id], one.id))
    for place, one in enumerate(in_turn, start=1):
        started = clock()
        question = ask.tidy_question(one.question)
        if one.id in without_a_reply:
            drafts[one.id] = ask.Draft(question, (), "", ask.NO_REPLY)
        else:
            drafts[one.id] = ask.write(question, picked[one.id], listed, ask_the_model, try_out)
        seconds[one.id] += clock() - started
        say(f"Wrote for question {place} of {len(asked)}.")
    return [
        Record(
            id=one.id,
            picked=drafts[one.id].picked,
            sql=drafts[one.id].sql,
            refusal=drafts[one.id].refusal,
            written=drafts[one.id].written,
            reasons=drafts[one.id].reasons,
            seconds=round(seconds[one.id]),
            pick=pick_texts[one.id],
        )
        for one in asked
    ]


def as_line(record: Record) -> str:
    """A record as one line of plain characters."""
    content = asdict(record)
    if content["pick"] is None:
        # A record of before this part existed is written as it was written then.
        del content["pick"]
    return json.dumps(content, ensure_ascii=True, sort_keys=True)


def fingerprint(lines: Sequence[str]) -> str:
    """A short code of the records, to see that none is missing or cut."""
    return hashlib.sha256("\n".join(lines).encode("ascii")).hexdigest()[:16]


def printed(records: Sequence[Record]) -> list[str]:
    """The lines that the job prints: every record, and the end with its fingerprint."""
    lines = [as_line(record) for record in records]
    return [RECORD + line for line in lines] + [
        END.format(records=len(lines), fingerprint=fingerprint(lines))
    ]


def _texts(value: object, most: int) -> tuple[str, ...]:
    if not isinstance(value, list) or len(value) > most:
        raise RecordsError("A record holds a list that it cannot hold.")
    if not all(isinstance(text, str) and text.isascii() for text in value):
        raise RecordsError("A record holds a list with more than plain text.")
    return tuple(value)


def from_line(line: str) -> Record:
    """The record that one line holds. The line is read as text from outside."""
    try:
        content = json.loads(line)
        parts = sorted(Record.__annotations__)
        earlier = sorted(set(parts) - {"pick"})
        if not isinstance(content, dict) or sorted(content) not in (parts, earlier):
            raise RecordsError("A record does not have the parts of a record.")
        for part in ("id", "sql", "refusal", "pick"):
            if part not in content:
                continue
            if not isinstance(content[part], str) or not content[part].isascii():
                raise RecordsError(f"A record has a part {part} that is no plain text.")
        if len(content.get("pick", "")) > ask.MOST_CHARACTERS_OF_A_PICK:
            raise RecordsError("A record holds more of a pick than a record can hold.")
        if not isinstance(content["seconds"], int) or isinstance(content["seconds"], bool):
            raise RecordsError("A record has a time that is no whole number.")
        return Record(
            id=content["id"],
            picked=_texts(content["picked"], 2),
            sql=content["sql"],
            refusal=content["refusal"],
            written=_texts(content["written"], ask.TRIES),
            reasons=_texts(content["reasons"], ask.TRIES),
            seconds=content["seconds"],
            pick=content.get("pick"),
        )
    except ValueError:
        raise RecordsError("A record is no line of the kind that the job prints.") from None


def from_log(log: str) -> list[Record]:
    """The records in the log of a job. Stops unless every record is there, as printed."""
    lines = []
    ends = []
    for line in log.splitlines():
        if RECORD in line:
            lines.append(line.split(RECORD, 1)[1].strip())
        elif "END OF RECORDS | " in line:
            ends.append(line[line.index("END OF RECORDS | ") :].strip())
    if len(ends) != 1:
        raise RecordsError("The log does not hold the end of the records exactly once.")
    if ends[0] != END.format(records=len(lines), fingerprint=fingerprint(lines)):
        raise RecordsError("The records of the log are not the ones that the job printed.")
    records = [from_line(line) for line in lines]
    if len({record.id for record in records}) != len(records):
        raise RecordsError("The log holds two records of one question.")
    return records


def said_first(model_name: str, set_names: Sequence[str], round_number: int | None = None) -> str:
    """The line that a job prints in front of its records: who answered what, and when.

    The test has several rounds, and the records of a round are saved by that line: a log
    that says "Round 2" cannot be saved as the log of round 1, or of another model.
    """
    line = f"The model: {model_name}. The sets: {', '.join(set_names)}."
    return line if round_number is None else f"{line} Round {round_number} of the test."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Let a model answer the test questions.")
    parser.add_argument("--model", required=True, help="one of the models of retail.ai.local")
    parser.add_argument(
        "--sets", nargs="+", required=True, choices=questions.SETS, help="the sets of questions"
    )
    parser.add_argument("--folder", type=Path, required=True, help="where the model is kept")
    parser.add_argument("--out", type=Path, required=True, help="where to write the records")
    parser.add_argument(
        "--round", type=int, choices=range(1, 10), help="which round of the test this job is"
    )
    arguments = parser.parse_args(argv)

    sets = questions.load()
    asked = [one for name in arguments.sets for one in sets[name]]
    listed = tables.load()
    database = bench.bench(listed)
    model = local.model_of(arguments.model)
    started = time.monotonic()
    with local.start(model, arguments.folder) as server:
        records = answers_of(
            asked,
            listed,
            ask.asker_of(local.setting_of(model, server.port)),
            lambda checked: bench.run(database, checked),
        )
    lines = printed(records)
    arguments.out.write_text("\n".join(lines) + "\n", encoding="ascii")
    print(said_first(model.name, arguments.sets, arguments.round))
    for line in lines:
        print(line)
    print(f"Done after {(time.monotonic() - started) / 60:.0f} minutes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
