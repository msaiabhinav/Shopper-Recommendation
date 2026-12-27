"""One round of the ensemble experiment.

    uv run python -m experiments.ensembles.job --target bigquery --round 1

plan.py says what a round is, which single models there are and which combinations. What
the job does in a round, in this order:

1. It reads the features of the scored customers for the weeks to learn from, with the answer
   to "did the customer buy in the week?".
2. The practice. The eight models of the pool learn from the weeks before the practice weeks
   and give every customer of the practice weeks a chance. From those chances and the
   answers of the practice weeks, each stack learns its weights.
3. Every single model learns once more, now from all weeks to learn from: the eight models
   of the pool, and the network and XGBoost from further random starts.
4. The second model of each cascade learns from the practice weeks, with the score that the
   first model gave in the practice as one more input. This comes after step 3 only to
   save memory: the practice weeks are set aside, and the other weeks to learn from are
   let go before the cascades learn.
5. It reads the features of the weeks to score, without the answers. Every single model and
   every cascade gives each scored customer a chance. From here on nothing learns any more:
   a combination is a sum of these chances, with weights that are fixed.
6. Only now it reads who bought in the scored weeks.
7. It builds every line of the plan and counts the buyers in the top tenth of each line,
   week by week, as step 2.2 counts them.
8. It prints five small tables of totals (tables.py), after each has passed the rules on
   what a public log may show.

The job writes nothing into the warehouse. It reads the views "features_customer_week" and
"labels_customer_week" and the table "fct_customer_week", which dbt builds, through the code
of the product (src/retail/propensity, src/retail/replay). It changes none of that code.

One file is written, and it is deleted before the round ends. While the models learn, the
inputs of the weeks to learn from lie in a temporary file on the disk of the machine and not
in its memory. The largest round learns from 39 million customer-weeks: their inputs take
8 GiB, and XGBoost needs another 6 GiB while it learns from them. That is more than the
16 GiB of a machine of GitHub. From a file, the machine can put a part of the inputs out of
its memory whenever a model needs the room, and read it again later. The numbers are the
same, so every model comes out the same. The file never leaves the machine, and the
machine is thrown away after the job.

Before the tables, the log shows how many rows were read, how long each part took and how
much memory was in use. On a tenth of the customers ("--target bigquery_sample") the job is
a trial: it does everything and prints no table, because a number from the sample is not a
result.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import os
import resource
import shutil
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info

from experiments.ensembles import tables
from experiments.ensembles.combine import Measured, measured_by_week, places_in_the_line, the_score
from experiments.ensembles.members import Cascade, Stack, learn, learn_cascade, learn_stack
from experiments.ensembles.plan import (
    A_RULE,
    BY_CODE,
    CASCADE,
    POOL,
    STACK,
    Line,
    Round,
    code_and_seed,
    single_models,
    the_lines,
    the_rounds,
)
from retail.propensity.candidates import THREADS, Model
from retail.propensity.compare_models import CustomerWeeks, JobError, read_customer_weeks
from retail.propensity.inputs import place_of
from retail.propensity.measure import MILLION, rule_score
from retail.propensity.plan import customers_in_top_tenth
from retail.propensity.warehouse import Warehouse, the_warehouse
from retail.replay.live_weeks import Scored, read_what_happened
from retail.reports.answers import SMALLEST_GROUP, AnswersError, Rows

GIB = 1024**3


def memory_in_use() -> float | None:
    """The memory that the job holds right now, in GiB. Nothing where it cannot be read.

    Only memory of its own counts: the pages of the temporary file that the machine keeps
    in memory for speed do not, because it can drop them at any time.
    """
    try:
        with open("/proc/self/status", encoding="ascii") as status:
            for line in status:
                if line.startswith("RssAnon:"):
                    return int(line.split()[1]) * 1024 / GIB
    except OSError:
        pass
    return None


class MemoryWatch:
    """Looks a few times a second how much memory the job holds, and keeps the most."""

    def __init__(self) -> None:
        self.most = 0.0
        self._watching = threading.Event()

    def start(self) -> None:
        if memory_in_use() is None or self._watching.is_set():
            return
        self._watching.set()
        threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self) -> None:
        while self._watching.is_set():
            self.most = max(self.most, memory_in_use() or 0.0)
            time.sleep(0.2)


WATCH = MemoryWatch()


def most_memory_so_far() -> str:
    """The most memory that the job has held at one time, in GiB."""
    now = memory_in_use()
    if now is None:
        # No such read-out on this machine. Then the figure of the system, which also
        # counts the pages of the temporary file. Linux counts it in blocks of 1024 bytes.
        return f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2:.1f} GiB"
    WATCH.most = max(WATCH.most, now)
    return f"{WATCH.most:.1f} GiB"


def this_machine() -> str:
    """The processor, the cores and the memory of the machine, for the log.

    The last part matters when two runs are compared. A network multiplies tables of
    numbers through a library that has routines of its own for each kind of processor,
    and they round the last digit of a sum differently. So the same network, trained on
    another kind of processor, can end a little elsewhere.
    """
    processor = "a processor without a name"
    try:
        with open("/proc/cpuinfo", encoding="ascii", errors="replace") as about:
            for line in about:
                if line.startswith("model name"):
                    processor = line.partition(":")[2].strip()
                    break
    except OSError:
        pass
    try:
        memory = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / GIB
    except (ValueError, OSError):
        memory = 0.0
    try:
        libraries = threadpool_info()
    except Exception:  # noqa: BLE001 - a line of the log must never stop a round
        libraries = []
    routines = sorted(
        {str(library["architecture"]) for library in libraries if library.get("architecture")}
    )
    return (
        f"This machine: {processor}, {os.cpu_count()} cores, {memory:.1f} GiB of memory. "
        "The library that multiplies tables of numbers uses its routines for "
        f"{' and '.join(routines) or 'unknown'} processors."
    )


# ----------------------------------------------------------------------------------------
# The inputs of the weeks to learn from, in a file and not in memory
# ----------------------------------------------------------------------------------------

ROWS_AT_A_TIME_TO_DISK = 1_000_000
# How much room the disk has to keep free after the file is written, in GiB.
ROOM_TO_SPARE = 2.0


def on_disk(rows: CustomerWeeks, folder: Path, say: Callable[[str], None]) -> CustomerWeeks:
    """The same rows, with their inputs in a file in the folder and not in memory.

    The file is opened so that it reads like the table of inputs it was written from, with
    the very same numbers. The machine keeps as much of it in memory as it has room for.
    If the disk is too small for the file, the rows are handed back as they are.
    """
    started = time.monotonic()
    size = rows.inputs.nbytes / GIB
    free = shutil.disk_usage(folder).free / GIB
    if free < size + ROOM_TO_SPARE:
        say(
            f"The disk of this machine has {free:.1f} GiB free, too little for the inputs "
            f"of the weeks to learn from ({size:.1f} GiB). They stay in memory."
        )
        return rows
    path = folder / "inputs_of_the_weeks_to_learn_from"
    with path.open("wb") as file:
        for start in range(0, len(rows), ROWS_AT_A_TIME_TO_DISK):
            rows.inputs[start : start + ROWS_AT_A_TIME_TO_DISK].tofile(file)
    # "c": the file is only read. A library that wants to write into its rows gets a
    # copy of its own in memory, and the file stays as it is.
    inputs = np.memmap(path, dtype=rows.inputs.dtype, mode="c", shape=rows.inputs.shape)
    say(
        f"The inputs of the weeks to learn from lie in a temporary file on this machine "
        f"while the models learn: {size:.1f} GiB, written in "
        f"{time.monotonic() - started:.0f} seconds. The disk had {free:.1f} GiB free."
    )
    return replace(rows, inputs=inputs)


def name_of(model: str) -> str:
    """How a single model is called in the log: "XGBoost, 500 trees, start 2"."""
    code, start = code_and_seed(model)
    return BY_CODE[code].name if start == 1 else f"{BY_CODE[code].name}, start {start}"


# ----------------------------------------------------------------------------------------
# Everything that learns
# ----------------------------------------------------------------------------------------


@dataclass
class Learned:
    """What a round has learned. After this, chances are worked out and nothing learns."""

    # Every single model, by its code, after it has learned from all weeks to learn from.
    models: dict[str, Model]
    # The stacks and the cascades, by the order of their line.
    stacks: dict[int, Stack]
    cascades: dict[int, Cascade]
    # How many customer-weeks there were to learn from, for the table about the round.
    facts: dict[str, int]


# The models that need the most memory while they learn: several GiB next to the rows.
NEED_THE_MOST_MEMORY = ("LG", "XG")


def in_the_order_they_learn(models: tuple[str, ...]) -> list[str]:
    """The models, with the ones that need the most memory last.

    Which model learns first changes no model: each one learns on its own, from its own
    random start. But while LightGBM or XGBoost learns, the machine may put a part of the
    inputs out of its memory. The models that pick their rows by chance, all over the
    weeks, are done by then. And a network begins by reading every row once, in order,
    which brings the inputs back into memory for the models after it.
    """
    return sorted(models, key=lambda model: code_and_seed(model)[0] in NEED_THE_MOST_MEMORY)


@dataclass
class SetAside:
    """What the second model of a cascade learns from: the practice weeks, on their own.

    These are copies. They do not hold on to the other weeks to learn from, so those can be
    let go before the cascades learn.
    """

    inputs: np.ndarray
    bought: np.ndarray
    # The chance that the first model of each cascade gave in the practice, by its code.
    chance_of_first: dict[str, np.ndarray]


def learn_from_the_weeks(
    rows: CustomerWeeks, the_round: Round, lines: tuple[Line, ...], say: Callable[[str], None]
) -> tuple[Learned, SetAside]:
    """The practice, the stacks, and then every single model on all weeks.

    rows holds the weeks to learn from and nothing later. Together with learn_the_cascades
    this function is the only place of the job in which anything learns. It returns what
    was learned, still without the cascades, and what the cascades will learn from.
    """
    inputs, bought = rows.inputs, rows.bought
    # The row at which the practice weeks begin.
    cut = int(rows.starts[len(the_round.before_the_practice)])
    in_practice = len(rows) - cut
    say(
        f"The practice: the {len(POOL)} models of the pool learn from the "
        f"{len(the_round.before_the_practice)} weeks before the practice weeks "
        f"({cut:,} customer-weeks) and score the {the_round.practice_weeks} practice weeks "
        f"({in_practice:,})."
    )
    practice: dict[str, np.ndarray] = {}
    for code in in_the_order_they_learn(tuple(member.code for member in POOL)):
        started = time.monotonic()
        model, learned_from = learn(code, inputs[:cut], bought[:cut])
        learned = time.monotonic()
        practice[code] = model.chance(inputs[cut:])
        say(
            f"  {name_of(code)}: learned from {learned_from:,} customer-weeks in "
            f"{learned - started:.0f} seconds, scored {in_practice:,} in "
            f"{time.monotonic() - learned:.0f} seconds"
        )
        del model

    started = time.monotonic()
    stacks = {
        line.order: learn_stack(line.members, practice, bought[cut:])
        for line in lines
        if line.way == STACK
    }
    say(
        f"  {len(stacks)} stacks learned their weights from the practice weeks in "
        f"{time.monotonic() - started:.0f} seconds"
    )
    # From here on only the cascades need a chance of the practice: the one of their first
    # model. The others are let go.
    firsts = {line.members[0] for line in lines if line.way == CASCADE}
    practice = {code: practice[code] for code in sorted(firsts)}

    say(
        f"The round: {len(single_models())} single models learn from all "
        f"{len(the_round.learn)} weeks to learn from ({len(rows):,} customer-weeks). "
        f"Most memory in use so far: {most_memory_so_far()}."
    )
    learned: dict[str, Model] = {}
    for model in in_the_order_they_learn(single_models()):
        started = time.monotonic()
        learned[model], learned_from = learn(model, inputs, bought)
        say(
            f"  {name_of(model)}: learned from {learned_from:,} customer-weeks in "
            f"{time.monotonic() - started:.0f} seconds"
        )
    # Back in the order of the plan.
    models = {model: learned[model] for model in single_models()}
    facts = {
        "customer_weeks_learned_from": len(rows),
        "customer_weeks_learned_from_that_bought": int(bought.sum()),
        "practice_customer_weeks": in_practice,
        "practice_customer_weeks_that_bought": int(bought[cut:].sum()),
    }
    # np.array makes plain copies in memory, also of rows that lie in the file.
    aside = SetAside(np.array(inputs[cut:]), np.array(bought[cut:]), practice)
    return Learned(models, stacks, {}, facts), aside


def learn_the_cascades(
    aside: SetAside, lines: tuple[Line, ...], say: Callable[[str], None]
) -> dict[int, Cascade]:
    """The second model of each cascade learns from the practice weeks.

    Each row carries, as one more input, the chance that the first model gave it in the
    practice. That model had not learned from the practice weeks.
    """
    say(
        f"The cascades: the second model of each learns from the practice weeks "
        f"({len(aside.bought):,} customer-weeks). Most memory in use so far: "
        f"{most_memory_so_far()}."
    )
    cascades = {}
    for line in lines:
        if line.way != CASCADE:
            continue
        started = time.monotonic()
        first, second = line.members
        cascades[line.order] = learn_cascade(
            first, second, aside.inputs, aside.chance_of_first[first], aside.bought
        )
        say(
            f"  {line.name}: learned from {len(aside.bought):,} customer-weeks in "
            f"{time.monotonic() - started:.0f} seconds"
        )
    return cascades


# ----------------------------------------------------------------------------------------
# Chances first, then what happened
# ----------------------------------------------------------------------------------------


@dataclass
class Chances:
    """The scored weeks after every single model and cascade has given its chances.

    Nothing in here was made with an answer of a scored week: the rows carry none.
    """

    # The scored customers of the weeks with their features. No answers.
    rows: CustomerWeeks
    # The chance that each single model gives each row, by the code of the model.
    of_models: dict[str, np.ndarray]
    # The chance that each cascade gives each row, by the order of its line.
    of_cascades: dict[int, np.ndarray]
    # The stacks with the weights they learned in the practice, by the order of their line.
    stacks: dict[int, Stack]
    facts: dict[str, int]


def learn_and_score(
    warehouse: Warehouse, the_round: Round, lines: tuple[Line, ...], say: Callable[[str], None]
) -> Chances:
    """Everything up to the point at which the chances are fixed.

    This function reads the answers of the weeks to learn from and never an answer of a
    scored week: the query for the scored weeks does not touch the table of the answers.
    """
    WATCH.start()
    rows = read_customer_weeks(warehouse, the_round.learn, answers=True, say=say)
    # On a machine of GitHub this is a folder on its disk.
    with tempfile.TemporaryDirectory(dir=os.environ.get("RUNNER_TEMP")) as folder:
        rows = on_disk(rows, Path(folder), say)
        learned, aside = learn_from_the_weeks(rows, the_round, lines, say)
        # The rows to learn from are not needed any more, and their file is deleted here.
        # Only the practice weeks, which were set aside, stay for the cascades. Then the
        # weeks to score take their place.
        del rows
    learned.cascades = learn_the_cascades(aside, lines, say)
    del aside
    say(f"Everything has learned. Most memory in use so far: {most_memory_so_far()}.")

    to_score = read_customer_weeks(warehouse, the_round.scored, answers=False, say=say)
    started = time.monotonic()
    of_models = {code: model.chance(to_score.inputs) for code, model in learned.models.items()}
    of_cascades = {
        order: cascade.chance(to_score.inputs, of_models[cascade.first])
        for order, cascade in learned.cascades.items()
    }
    say(
        f"{len(of_models)} single models and {len(of_cascades)} cascades scored "
        f"{len(to_score):,} customer-weeks in {time.monotonic() - started:.0f} seconds. "
        "Their chances are fixed now."
    )
    return Chances(to_score, of_models, of_cascades, learned.stacks, learned.facts)


def measure_everything(
    lines: tuple[Line, ...], chances: Chances, bought: np.ndarray, say: Callable[[str], None]
) -> list[Measured]:
    """Build every line and count the buyers in its top tenth, week by week.

    Nothing learns here. A combination is worked out from the chances that were fixed
    before the answers were read, with weights that were fixed before as well.
    """
    started = time.monotonic()
    rows = chances.rows
    places = {
        member.code: places_in_the_line(chances.of_models[member.code], rows.starts)
        for member in POOL
    }
    weeks_with_purchase = rows.inputs[:, place_of("weeks_with_purchase_last_52")]
    days_since_last = rows.inputs[:, place_of("days_since_last_purchase")]

    def one(line: Line) -> list[Measured]:
        if line.kind == A_RULE:
            score = rule_score(line.name, weeks_with_purchase, days_since_last)
        else:
            score = the_score(line, chances.of_models, places, chances.stacks, chances.of_cascades)
        return measured_by_week(line, score, rows.weeks, rows.starts, bought)

    # Several lines at a time. The sorting inside leaves the other cores free to work.
    with ThreadPoolExecutor(max_workers=THREADS) as workers:
        measured = [row for of_line in workers.map(one, lines) for row in of_line]
    say(
        f"Measured {len(lines)} lines in {len(rows.weeks)} weeks in "
        f"{time.monotonic() - started:.0f} seconds"
    )
    return measured


# ----------------------------------------------------------------------------------------
# The tables
# ----------------------------------------------------------------------------------------


def millionths(value: float | None) -> int | None:
    return None if value is None else int(round(value * MILLION))


def tables_of(
    the_round: Round,
    lines: tuple[Line, ...],
    chances: Chances,
    bought: np.ndarray,
    buying_customers: dict[date, int],
    measured: list[Measured],
    minutes: int,
    today: date,
) -> dict[str, Rows]:
    """The five tables of a round, as rows in the order of their columns."""
    rows, facts = chances.rows, chances.facts
    of_lines = [
        {
            "line_order": line.order,
            "kind": line.kind,
            "way": line.way,
            "line_name": line.name,
            "models": " ".join(line.members) or None,
            "how_many_models": len(line.members),
            "gives_a_chance": line.gives_a_chance,
        }
        for line in lines
    ]
    of_weeks = []
    for number, week in enumerate(rows.weeks):
        answers = bought[rows.of_week(number)]
        of_weeks.append(
            {
                "week_start": week,
                "scored_customers": len(answers),
                "scored_customers_who_bought": int(answers.sum()),
                "buying_customers": buying_customers[week],
                "customers_in_top_tenth": customers_in_top_tenth(len(answers)),
            }
        )
    weekly = [
        {
            "line_order": one.line_order,
            "week_start": one.week_start,
            "top_tenth_customers_who_bought": one.top_tenth_customers_who_bought,
            "area_under_the_curve_in_millionths": millionths(one.area_under_the_curve),
            "log_loss_in_millionths": millionths(one.log_loss),
            "sum_of_scores_in_millionths": one.sum_of_scores_in_millionths,
            "top_tenth_sum_of_scores_in_millionths": one.top_tenth_sum_of_scores_in_millionths,
        }
        for one in measured
    ]
    weights = []
    for order, stack in chances.stacks.items():
        numbers = (stack.starting_point, *stack.weights)
        names = (tables.STARTING_POINT, *stack.members)
        for place, (name, number) in enumerate(zip(names, numbers, strict=True)):
            weights.append(
                {
                    "line_order": order,
                    "input_order": place,
                    "input_name": name,
                    "weight_in_millionths": millionths(number),
                }
            )
    about_the_round = {
        "round_number": the_round.number,
        "round_name": the_round.name,
        "run_on": today,
        "first_week_learned_from": the_round.learn[0],
        "last_week_learned_from": the_round.learn[-1],
        "weeks_learned_from": len(the_round.learn),
        "customer_weeks_learned_from": facts["customer_weeks_learned_from"],
        "customer_weeks_learned_from_that_bought": facts["customer_weeks_learned_from_that_bought"],
        "first_practice_week": the_round.practice[0],
        "practice_weeks": the_round.practice_weeks,
        "practice_customer_weeks": facts["practice_customer_weeks"],
        "practice_customer_weeks_that_bought": facts["practice_customer_weeks_that_bought"],
        "first_scored_week": the_round.scored[0],
        "last_scored_week": the_round.scored[-1],
        "scored_weeks": len(the_round.scored),
        "scored_customer_weeks": len(rows),
        "scored_customer_weeks_that_bought": int(bought.sum()),
        "lines": len(lines),
        "minutes_the_job_took": minutes,
        # The name stands in front, so that a version like 2.5 is never read as a number.
        **{
            f"version_of_{library.replace('-', '_')}": (
                f"{library} {importlib.metadata.version(library)}"
            )
            for library in tables.LIBRARIES
        },
    }
    return {
        tables.LINES: tables.as_rows(tables.LINES, of_lines),
        tables.WEEKS: tables.as_rows(tables.WEEKS, of_weeks),
        tables.WEEKLY: tables.as_rows(tables.WEEKLY, weekly),
        tables.WEIGHTS: tables.as_rows(tables.WEIGHTS, weights),
        tables.RUN: tables.as_rows(tables.RUN, [about_the_round]),
    }


# ----------------------------------------------------------------------------------------
# The whole job
# ----------------------------------------------------------------------------------------


def count_and_tabulate(
    warehouse: Warehouse,
    the_round: Round,
    lines: tuple[Line, ...],
    chances: Chances,
    started: float,
    say: Callable[[str], None] = print,
    today: date | None = None,
) -> dict[str, Rows]:
    """Read who bought in the scored weeks, measure every line, and fill the five tables.

    started is the moment the round began, as time.monotonic gave it.
    """
    say("Only now the job reads who bought in the scored weeks.")
    # The reader of the replay of step 2.3. It wants the scored rows in the form of the
    # replay, and it uses their weeks and their customers. It calls every week a live
    # week, which is right only in round 3, so its line of the log is put right.
    happened = read_what_happened(
        warehouse,
        Scored(the_round.scored, chances.rows, np.zeros(0, dtype=np.int32), "", {}),
        lambda line: say(line.replace(" live weeks", " scored weeks")),
    )
    measured = measure_everything(lines, chances, happened.bought, say)
    minutes = int(round((time.monotonic() - started) / 60))
    say(
        f"The round took {minutes} minutes. Most memory in use at one time: {most_memory_so_far()}."
    )
    return tables_of(
        the_round,
        lines,
        chances,
        happened.bought,
        happened.buying_customers,
        measured,
        minutes,
        today or date.today(),
    )


def work_out(
    warehouse: Warehouse,
    number: int,
    say: Callable[[str], None] = print,
    today: date | None = None,
) -> dict[str, Rows]:
    """Do one round and return its five tables, unchecked."""
    started = time.monotonic()
    the_round = the_rounds()[number]
    lines = the_lines()
    say(
        f"Round {number}: learn from {len(the_round.learn)} weeks, {the_round.learn[0]} to "
        f"{the_round.learn[-1]}. The last {the_round.practice_weeks} of them are the "
        f"practice weeks. Then score {len(the_round.scored)} weeks, {the_round.scored[0]} to "
        f"{the_round.scored[-1]}, and measure {len(lines)} lines."
    )
    say(this_machine())
    chances = learn_and_score(warehouse, the_round, lines, say)
    return count_and_tabulate(warehouse, the_round, lines, chances, started, say, today)


def run(
    warehouse: Warehouse,
    number: int,
    say: Callable[[str], None] = print,
    show: bool = True,
    smallest_group: int = SMALLEST_GROUP,
    today: date | None = None,
) -> int:
    """Do one round, check its tables, and print them if show says so. All or nothing."""
    checked = tables.check_all(work_out(warehouse, number, say, today), smallest_group)
    if not show:
        for name, rows in checked.items():
            say(f"{name}: {len(rows)} rows and {len(tables.COLUMNS[name])} columns. Safe to print.")
        say(
            f"All {len(checked)} tables are tables of totals. No number was printed: a number "
            "from a tenth of the customers is not a result."
        )
        return 0
    for name, rows in checked.items():
        say(tables.as_log_text(name, rows))
    say(f"Printed {len(checked)} tables of round {number}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="One round of the ensemble experiment.")
    parser.add_argument(
        "--target",
        required=True,
        choices=["bigquery", "bigquery_sample", "test_bench"],
        help="the warehouse, by its name in dbt/profiles.yml",
    )
    parser.add_argument(
        "--round",
        required=True,
        type=int,
        choices=sorted(the_rounds()),
        help="1 scores the selection weeks, 2 the judging weeks, 3 the live weeks",
    )
    args = parser.parse_args(argv)
    try:
        warehouse = the_warehouse(args.target)
        # Only the full data gives a result that may be shown.
        code = run(warehouse, args.round, show=args.target == "bigquery")
    except (JobError, AnswersError) as problem:
        print(f"Stopped: {problem}")
        return 1
    read = getattr(warehouse, "bytes_read", None)
    if read is not None:
        print(f"BigQuery read {read / 1024**3:.2f} GiB for this round.")
    return code


if __name__ == "__main__":
    sys.exit(main())
