"""A trial: does one open model start on the machine of a GitHub job, and how fast is it?

    uv run python -m retail.ai.try_model --model <a word from local.py> --folder <a folder>

The trial fetches the program and the model, checks both, starts the model and asks it a
few questions of the kinds that stage 6 needs: pick the right table, write one SQL query,
sum up a few figures. It prints how long each answer took and what the model wrote.

Everything the model is shown comes from files of this public repository: the
descriptions of the result tables and a few figures that stand on the result pages. The
trial reads nothing in BigQuery and needs no key. It decides nothing: which model is used
is decided later, by a test whose rules are written down first.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

import yaml

from retail.ai.local import LocalModelError, model_of, setting_of, start
from retail.ai.setting import ModelError, Reply, ask

RESULT_TABLES = Path("dbt/models/reporting/reporting.yml")


def machine() -> str:
    """The size of this machine, in one line."""
    memory = "?"
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                memory = f"{int(line.split()[1]) / 1024 / 1024:.1f} GiB"
    except OSError:
        pass
    disk = shutil.disk_usage(".")
    return (
        f"This machine: {os.cpu_count()} processors, {memory} of memory, "
        f"{disk.free / 1024**3:.0f} GiB of free disk."
    )


def first_sentence(text: str) -> str:
    """What a table holds, in one sentence: the first one that is more than a label."""
    sentences = " ".join(text.split()).split(". ")
    while len(sentences) > 1 and len(sentences[0]) < 40:
        sentences = sentences[1:]
    return sentences[0].rstrip(".") + "."


def tables() -> dict[str, dict]:
    return {model["name"]: model for model in yaml.safe_load(RESULT_TABLES.read_text())["models"]}


def list_of_tables(all_tables: dict[str, dict]) -> str:
    return "\n".join(
        f"- {name}: {first_sentence(table.get('description', ''))}"
        for name, table in all_tables.items()
        if not name.startswith("customer_example")
    )


def details_of(name: str, table: dict) -> str:
    lines = [f"Table reporting.{name}", " ".join(table.get("description", "").split()), "Columns:"]
    for column in table.get("columns", []):
        lines.append(f"- {column['name']}: {' '.join(column.get('description', '').split())}")
    return "\n".join(lines)


PICK = (
    "You help people find figures in the result tables of a retail project. Below is a "
    "list of tables, each with a short description. The user asks a question. Answer with "
    "the name of the one table that holds the answer, or with two names separated by a "
    "comma if two tables are needed. Write nothing else.\n\nTables:\n{tables}"
)

WRITE = (
    "You write one SQL query for Google BigQuery that answers the user's question from the "
    "table below. Rules: write a single SELECT statement and nothing else, with no comment "
    "and no explanation. Name the table as reporting.<table>. Use only columns that the "
    "table has. A share is stored as a number between 0 and 1: show it as a percentage "
    "with one decimal, as ROUND(100 * share, 1). Write a date as DATE '2020-07-08'.\n\n"
    "{details}"
)

SUM_UP = (
    "You write the opening lines of a weekly brief for the marketing team of a fashion "
    "retailer. Below are the figures of one week. Write three plain sentences that say "
    "what the figures show. Use only numbers that stand below, exactly as they are "
    "written. Do not give advice and do not explain causes."
)

FIGURES = (
    "Week from 8 Jul 2020 to 14 Jul 2020.\n"
    "Customers with a score: 987,651.\n"
    "Share of all buyers of the week whom the model found in its top tenth: 31.6%.\n"
    "Share of all buyers whom the simple rule 'Bought most often' found: 30.9%.\n"
    "Share of buyers who bought a product of their ranked list: 11.3%.\n"
    "Share of buyers who bought a product of their 'Buy again' list: 8.1%.\n"
    "Share of buyers who bought a product of the best-seller list: 4.1%."
)


def show(what: str, reply: Reply) -> None:
    timings = reply.timings
    speed = ""
    if timings:
        read = timings.get("prompt_per_second")
        written = timings.get("predicted_per_second")
        new = timings.get("prompt_n")
        if isinstance(read, int | float) and isinstance(written, int | float):
            speed = f", read {new} new tokens at {read:.0f}/s, wrote at {written:.1f}/s"
    print(
        f"\n== {what}: {reply.seconds:.1f} s, read {reply.tokens_read} tokens, wrote "
        f"{reply.tokens_written}{speed}, stopped because '{reply.stopped_because}'"
    )
    print(reply.text[:1500])


def trial(model_key: str, folder: Path, threads: list[int]) -> None:
    print(machine())
    model = model_of(model_key)
    setting = setting_of(model)
    all_tables = tables()
    pick = PICK.format(tables=list_of_tables(all_tables))
    write = WRITE.format(details=details_of("replay_weekly", all_tables["replay_weekly"]))
    server = start(model, folder)
    for count in threads:
        server.threads = count
        print(f"\n#### With {count} threads")
        with server:
            show(
                "A first word",
                ask(setting, [{"role": "user", "content": "Answer with one word: ready"}], 20),
            )
            for question in (
                "In which weeks did the ranked list of products find the most buyers?",
                "How many customers of the final list have the answer 'give a discount'?",
                "Did the second year sell more pieces than the first?",
            ):
                show(
                    f"Pick a table for: {question}",
                    ask(
                        setting,
                        [
                            {"role": "system", "content": pick},
                            {"role": "user", "content": question},
                        ],
                        40,
                    ),
                )
            for question in (
                "In the week from 8 Jul 2020, what share of all buyers did the model find "
                "in its top tenth, and what share did the rule 'Bought most often' find?",
                "In how many of the live weeks did the model find a larger share of all "
                "buyers than the rule 'Bought most often'?",
                "Which three weeks had the most buying customers? Show the week and the "
                "number of buying customers.",
            ):
                show(
                    f"Write SQL for: {question}",
                    ask(
                        setting,
                        [
                            {"role": "system", "content": write},
                            {"role": "user", "content": question},
                        ],
                        300,
                    ),
                )
            show(
                "Sum up a week",
                ask(
                    setting,
                    [
                        {"role": "system", "content": SUM_UP},
                        {"role": "user", "content": FIGURES},
                    ],
                    200,
                ),
            )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", required=True)
    parser.add_argument("--folder", required=True, type=Path)
    parser.add_argument("--threads", default="4,2")
    arguments = parser.parse_args(argv)
    try:
        trial(
            arguments.model,
            arguments.folder,
            [int(count) for count in arguments.threads.split(",")],
        )
    except (LocalModelError, ModelError) as stopped:
        print(f"Stopped: {stopped}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
