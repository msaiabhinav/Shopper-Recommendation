"""The first half of an answer: an AI model writes the query for a question.

This half runs on a machine that holds no key of any kind: no key for BigQuery, and no
right to change the repository. It needs none. The model sees the question and the
description of the result tables (tables.json), and what it writes is checked here:

1. The model picks the tables, then writes one query (prompt.py).
2. The safety checks decide whether the query may run (guard.py).
3. The query is tried on the bench, the saved public copies of the result tables in
   DuckDB (bench.py).
4. If the checks or the bench say no, the model is told the reason and writes the query
   once more. There is one second try, and no third.

What comes out is a draft: the question and a query that passed, or the reason why
there is none. The second half (run_query.py) takes the draft as text from outside,
checks it all over again, and only then lets BigQuery answer.

    python -m retail.assistant.ask --model qwen3-4b --question-variable QUESTION \\
        --folder "$RUNNER_TEMP/model" --out draft.json

The log shows how many tables were picked, how long it took, and the reasons of the
checks. A reason can name a table, a column or a function of the query, in plain letters.
The log shows no other text of a model.
"""

from __future__ import annotations

import argparse
import json
import os
import time
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
from pathlib import Path

from retail.ai import local, setting
from retail.assistant import bench, guard, prompt, tables
from retail.reports.answers import PLAIN_NAME

# A question is one or two sentences.
MOST_CHARACTERS_OF_A_QUESTION = 300
# How often the model may write the query: once, and once more with the reason.
TRIES = 2
# How much of a text of the model is kept for the record, how much of what it wrote when
# it picked the tables, and how much of a reason.
MOST_CHARACTERS_KEPT = 2000
MOST_CHARACTERS_OF_A_PICK = 400
MOST_CHARACTERS_OF_A_REASON = 700
# A model whose answer names no table is asked once more. Both answers are kept then, each
# cut so that the two fit into what a record holds of a pick, with this between them.
ASKED_AGAIN = " [asked again] "
MOST_CHARACTERS_OF_ONE_PICK = 180
# A draft is a small file. A larger one is not read.
MOST_CHARACTERS_OF_A_DRAFT = 20_000
# The parts of a draft, as as_text writes them.
PARTS_OF_A_DRAFT = ("draft", "model", "question", "picked", "sql", "refusal", "written", "reasons")

NO_TABLE = "The model found no table that can answer the question."
BOTH_SHOPS = (
    "The question needs tables of the retailer and of the voucher test of another shop. "
    "The assistant never reads the two together."
)
NO_QUERY = "The model says that the tables cannot answer the question."
NO_REPLY = "The model gave no answer that can be used."
MAY_NOT_RUN = "The query that the model wrote may not run. "
DOES_NOT_RUN = "The query that the model wrote does not run. "

# Asks the model: what it is told, and how many tokens it may write. Returns its text.
Asker = Callable[[prompt.Messages, int], str]
# Tries a checked query out and stops with a BenchError if it does not run.
TryOut = Callable[[guard.Checked], object]


class AskError(Exception):
    """The question cannot be put to the model, or a draft cannot be read."""


@dataclass(frozen=True)
class Draft:
    """What the first half hands on."""

    question: str
    # The tables that the model picked.
    picked: tuple[str, ...]
    # The query that passed the checks and ran on the bench, or nothing.
    sql: str
    # Why there is no query, or nothing.
    refusal: str
    # Every query that the model wrote, as plain text, and why the earlier ones could
    # not be used.
    written: tuple[str, ...] = ()
    reasons: tuple[str, ...] = ()


def plain_text(text: str, most: int = MOST_CHARACTERS_KEPT) -> str:
    """A text of a model for the record: printable characters only, and not too long."""
    kept = "".join(c if c.isascii() and c.isprintable() else " " for c in str(text))
    return " ".join(kept.split())[:most]


def tidy_question(text: str) -> str:
    """The question as one line. Stops if there is none or if it is too long."""
    if any(ord(c) < 32 and c not in "\n\r\t" for c in text):
        raise AskError("The question holds a character that cannot be shown.")
    question = " ".join(text.split())
    if not question:
        raise AskError("There is no question.")
    if len(question) > MOST_CHARACTERS_OF_A_QUESTION:
        raise AskError(
            f"The question is longer than {MOST_CHARACTERS_OF_A_QUESTION} characters. "
            "Ask one thing at a time."
        )
    if not all(c.isprintable() for c in question):
        raise AskError("The question holds a character that cannot be shown.")
    return question


def pick_and_text(
    question: str, listed: Mapping[str, tables.Table], ask: Asker
) -> tuple[tuple[str, ...], str]:
    """Let the model pick the tables for a question, and keep what it wrote for the record.

    Only tables of the list count as picked. An answer that names no table of the list
    and is not the word "none" either cannot be used: the model is told once more how to
    answer, as it is for a query that cannot be used. There is one second try and no
    third. Both answers are kept then, with ASKED_AGAIN between them.
    """
    messages = prompt.to_pick(question, listed)
    answer = ask(messages, prompt.TOKENS_TO_PICK)
    picked = tuple(prompt.picked_from(answer, listed))
    if picked or prompt.declines(answer):
        return picked, plain_text(answer, MOST_CHARACTERS_OF_A_PICK)
    again = ask(prompt.to_pick_again(messages, answer), prompt.TOKENS_TO_PICK)
    picked = tuple(prompt.picked_from(again, listed))
    kept = ASKED_AGAIN.join(plain_text(one, MOST_CHARACTERS_OF_ONE_PICK) for one in (answer, again))
    return picked, kept


def pick(question: str, listed: Mapping[str, tables.Table], ask: Asker) -> tuple[str, ...]:
    """Let the model pick the tables for a question. Only tables of the list count."""
    return pick_and_text(question, listed, ask)[0]


def write(
    question: str,
    picked: tuple[str, ...],
    listed: Mapping[str, tables.Table],
    ask: Asker,
    try_out: TryOut,
) -> Draft:
    """Let the model write the query from the tables that it picked, and check it."""
    if not picked:
        return Draft(question, (), "", NO_TABLE)
    if len({listed[name].shop for name in picked}) > 1:
        return Draft(question, picked, "", BOTH_SHOPS)
    messages = prompt.to_write(question, [listed[name] for name in picked])
    written: list[str] = []
    reasons: list[str] = []
    for _ in range(TRIES):
        try:
            answer = ask(messages, prompt.TOKENS_TO_WRITE)
        except setting.NoUsableAnswer:
            return Draft(question, picked, "", NO_REPLY, tuple(written), tuple(reasons))
        query = prompt.query_from(answer)
        written.append(plain_text(answer))
        if not query:
            return Draft(question, picked, "", NO_QUERY, tuple(written), tuple(reasons))
        try:
            checked = guard.check(query, listed)
        except guard.Refused as refused:
            reason = MAY_NOT_RUN + str(refused)
        else:
            try:
                try_out(checked)
            except bench.BenchError as problem:
                reason = DOES_NOT_RUN + f"The database says: {problem}"
            else:
                return Draft(question, picked, checked.sql, "", tuple(written), tuple(reasons))
        reasons.append(plain_text(reason, MOST_CHARACTERS_OF_A_REASON))
        messages = prompt.to_write_again(messages, answer, reasons[-1])
    return Draft(question, picked, "", reasons[-1], tuple(written), tuple(reasons))


def draft(
    question: str,
    listed: Mapping[str, tables.Table],
    ask: Asker,
    try_out: TryOut,
) -> Draft:
    """Let the model pick the tables and write the query, and check what it wrote."""
    question = tidy_question(question)
    try:
        picked = pick(question, listed, ask)
    except setting.NoUsableAnswer:
        return Draft(question, (), "", NO_REPLY)
    return write(question, picked, listed, ask, try_out)


def as_text(one: Draft, model: str) -> str:
    """The draft as the text of a file that the second half reads."""
    return json.dumps({"draft": 1, "model": plain_text(model, 80), **asdict(one)}, indent=1) + "\n"


def _texts(value: object, most: int) -> tuple[str, ...]:
    """A short list of texts of a draft. Stops if the value is anything else."""
    if not isinstance(value, list) or len(value) > most:
        raise ValueError("a list that a draft cannot hold")
    if not all(isinstance(text, str) for text in value):
        raise ValueError("a list that holds more than text")
    return tuple(value)


def from_text(text: str) -> tuple[Draft, str]:
    """The draft that a file holds, and the name of the model that wrote it.

    The file comes from a machine on which a model ran, so it is read as text from
    outside: every part has to have the form that as_text gives it. The query is not
    judged here. The safety checks judge it once more where it is used.
    """
    try:
        if len(text) > MOST_CHARACTERS_OF_A_DRAFT:
            raise ValueError("a file that is too long for a draft")
        content = json.loads(text)
        if not isinstance(content, dict) or content.get("draft") != 1:
            raise ValueError("another kind of file")
        if sorted(content) != sorted(PARTS_OF_A_DRAFT):
            raise ValueError("other parts than a draft has")
        for part in ("model", "question", "sql", "refusal"):
            if not isinstance(content[part], str):
                raise ValueError(f"a {part} that is no text")
        picked = _texts(content["picked"], prompt.MOST_PICKED)
        if not all(PLAIN_NAME.fullmatch(name) for name in picked):
            raise ValueError("a picked table whose name is no name of a table")
        one = Draft(
            question=tidy_question(content["question"]),
            picked=picked,
            sql=content["sql"],
            refusal=plain_text(content["refusal"], MOST_CHARACTERS_OF_A_REASON),
            written=tuple(plain_text(text) for text in _texts(content["written"], TRIES)),
            reasons=tuple(
                plain_text(text, MOST_CHARACTERS_OF_A_REASON)
                for text in _texts(content["reasons"], TRIES)
            ),
        )
        model = plain_text(content["model"], 80)
    except (KeyError, TypeError, ValueError, RecursionError, AskError) as problem:
        raise AskError(f"The draft cannot be read: {plain_text(str(problem), 200)}") from None
    if bool(one.sql) == bool(one.refusal):
        raise AskError("The draft cannot be read: it needs a query or a reason, and not both.")
    return one, model


def asker_of(one: setting.Setting, say: Callable[[str], None] = print) -> Asker:
    """A way to ask the model behind a setting, which says how long each answer took."""

    def ask(messages: prompt.Messages, most_tokens: int) -> str:
        reply = setting.ask(one, messages, most_tokens)
        said = (
            f"The model answered after {reply.seconds:.1f} s: it read {reply.tokens_read} "
            f"tokens and wrote {reply.tokens_written}."
        )
        if reply.stopped_because == "length":
            said += " It ran out of room."
        if reply.thinking:
            said += f" {reply.thinking} characters of it were thinking and are left out."
        say(said)
        return reply.text

    return ask


def model_to_use(given: str | None) -> local.LocalModel:
    """The model that was asked for, or else the one that the test of the models chose."""
    if given:
        return local.model_of(given)
    # judged.py reads the records of the test, which this module helps to make. So it is
    # fetched here and not at the top of the file, where the two would wait for each other.
    from retail.assistant import judged

    try:
        chosen = str(judged.result(judged.FOLDER)["chosen"])
    except (judged.JudgedError, KeyError) as problem:
        raise AskError(f"No model was named, and no test has chosen one. {problem}") from None
    return local.model_of(chosen)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Let an AI model write the query for a question.")
    parser.add_argument(
        "--model",
        help="one of the models of retail.ai.local. Left out: the one that the test chose",
    )
    parser.add_argument(
        "--question-variable",
        default="QUESTION",
        help="the name of the environment variable that holds the question",
    )
    parser.add_argument("--folder", type=Path, required=True, help="where the model is kept")
    parser.add_argument("--out", type=Path, required=True, help="where to write the draft")
    arguments = parser.parse_args(argv)

    question = tidy_question(os.environ.get(arguments.question_variable, ""))
    listed = tables.load()
    database = bench.bench(listed)
    model = model_to_use(arguments.model)
    started = time.monotonic()
    with local.start(model, arguments.folder) as server:
        one = draft(
            question,
            listed,
            asker_of(local.setting_of(model, server.port)),
            lambda checked: bench.run(database, checked),
        )
    arguments.out.write_text(as_text(one, model.name), encoding="utf-8")
    print(f"The model picked {len(one.picked)} tables and wrote {len(one.written)} times.")
    for reason in one.reasons:
        print(f"A query could not be used: {reason}")
    print("A query passed the checks." if one.sql else f"There is no query: {one.refusal}")
    print(f"Done after {time.monotonic() - started:.0f} s.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
