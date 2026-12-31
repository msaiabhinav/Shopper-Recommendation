"""The first job of the weekly run: where the replay stands, and whether the tables are whole.

    python -m retail.brief.numbers

The job runs on a machine that holds the key for BigQuery. No model runs there.

It does three things.

1. It reads where the replay stood after the last weekly run (ops.replay_state) and works
   out where it stands in this real week.
2. It reads the result tables that a brief shows, as BigQuery holds them, and compares each
   with the copy that is saved in this repository. The figures of a brief come from those
   saved copies. If a table differs, somebody built the tables anew and did not save the new
   print. Then the run stops: the replay does not move, and no brief is written.
3. If every table is the same, it moves the replay, adds a line to the run log (ops.run_log)
   and tells the next jobs where the replay stands and whether the brief of that place is
   still to be written.

The job reads whole small tables and loads single rows. BigQuery counts neither as a query,
so a weekly run uses nothing of the free allowance.

The log shows counts, days and the names of tables. It shows no row of a table.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from retail.brief import figures, state, weeks, write
from retail.brief.weeks import Place
from retail.reports.answers import (
    SMALLEST_GROUP,
    AnswersError,
    Columns,
    Rows,
    as_csv,
    check_table,
    in_order,
)
from retail.reports.collect_answers import compared

# The dataset of the result tables.
REPORTING = "reporting"

# What the next jobs are told about the brief of the place. They write one only if it is
# still to be written.
TO_WRITE = "to write"
WRITTEN = "written"
NOT_NOW = "not now"

# Something that reads one result table by its name.
Reader = Callable[[str], tuple[Columns, Rows]]


class NumbersError(Exception):
    """The weekly run cannot go on. The text says why."""


@dataclass(frozen=True)
class Weekly:
    """What the first job of a weekly run found."""

    place: Place
    moved: bool
    # The tables that differ from their saved copies, each with a few words on how.
    changed: tuple[tuple[str, str], ...]
    compared: int
    brief: str

    @property
    def outputs(self) -> dict[str, str]:
        """What the next jobs are told."""
        return {
            "cycle": str(self.place.cycle),
            "position": str(self.place.position),
            "real_week": self.place.real_week.isoformat(),
            "brief": self.brief,
        }


def differences(read: Reader, root: Path = Path()) -> list[tuple[str, str | None]]:
    """Each table that a brief shows, and how BigQuery's table differs from the saved copy.

    Nothing at all stands for "the same in every digit". The tables are compared as the text
    in which they are saved, so nothing is rounded away.
    """
    found: list[tuple[str, str | None]] = []
    for name, table_set in figures.TABLES.items():
        (table,) = (one for one in table_set.tables if one.name == name)
        names, rows = read(name)
        check_table(table, names, rows, SMALLEST_GROUP)
        now = as_csv(names, in_order(table, names, rows))
        try:
            before = (root / table_set.folder / f"{name}.csv").read_text(encoding="utf-8")
        except OSError:
            raise NumbersError(f"The saved copy of {name} is missing.") from None
        found.append((name, None if before == now else compared(before, now)))
    return found


def position_in_words(place: Place) -> str:
    return (
        f"round {place.cycle}, week {place.position} of {weeks.POSITIONS}: the week from "
        f"{figures.day(place.week)}"
    )


def weekly(
    store: state.Store,
    read: Reader,
    now: datetime,
    run: state.Run,
    root: Path = Path(),
    say: Callable[[str], None] = print,
) -> Weekly:
    """Do the work of the first job. Returns what it found. Stops if the run cannot go on."""
    try:
        before = state.last_place(store)
        place, moves = state.where_next(store, now)
    except state.StateError as problem:
        raise NumbersError(f"The state of the replay cannot be used. {problem}") from None
    if before is None:
        say("The replay has not moved yet.")
    else:
        say(
            f"The replay stood at {position_in_words(before)}, since the real week from "
            f"{figures.day(before.real_week)}."
        )
    say(f"This real week began on {figures.day(place.real_week)}.")

    try:
        found = differences(read, root)
        # The figures of the place are worked out here as well, so that the replay does not
        # move to a place whose brief could not be written.
        figures.figures_of(place.position, figures.saved_tables(root))
    except (AnswersError, figures.FiguresError) as problem:
        raise NumbersError(f"The tables of the brief cannot be used. {problem}") from None
    changed = tuple((name, how) for name, how in found if how is not None)
    say(f"Compared {len(found)} result tables in BigQuery with their saved copies.")
    for name, how in found:
        say(f"  {name}: {how or 'the same in every digit'}")

    if changed:
        state.log_the_run(
            store, now, run, place, False, len(found), len(changed), state.TABLES_CHANGED
        )
        say(
            f"{len(changed)} of the tables differ. The replay does not move, and no brief is "
            "written. Print the answers and save them (docs/result_tables.md), then start "
            "this job again."
        )
        return Weekly(place, False, changed, len(found), NOT_NOW)

    if moves:
        state.record_the_move(store, now, run, place)
        say(f"The replay moves to {position_in_words(place)}.")
    else:
        say(f"The replay moved in this real week already. It stays at {position_in_words(place)}.")
    state.log_the_run(
        store,
        now,
        run,
        place,
        moves,
        len(found),
        0,
        state.MOVED if moves else state.NOT_MOVED,
    )
    there = (root / write.file_of(place)).exists()
    say(
        "The brief of this place is written already."
        if there
        else "The brief of this place is still to be written."
    )
    return Weekly(place, moves, (), len(found), WRITTEN if there else TO_WRITE)


def run_of(environment: dict[str, str] | os._Environ[str]) -> state.Run:
    """The run on GitHub that is at work, as GitHub names it in the environment."""
    try:
        return state.Run(environment.get("GITHUB_RUN_ID", ""), environment.get("GITHUB_SHA", ""))
    except state.StateError:
        raise NumbersError("This job runs on GitHub, which names the run and its commit.") from None


def main() -> int:
    # The tools of Google are loaded here, so that the tests need none of them.
    from google.cloud import bigquery

    from retail.ingest.load_raw import LOCATION
    from retail.reports.export_answers import bigquery_reader

    try:
        run = run_of(os.environ)
        client = bigquery.Client(location=LOCATION)
        store = state.InBigQuery(client)
        store.make_ready(LOCATION)
        found = weekly(store, bigquery_reader(client, REPORTING), datetime.now(UTC), run)
    except (NumbersError, state.StateError) as problem:
        print(f"Stopped: {problem}")
        return 1
    outputs = os.environ.get("GITHUB_OUTPUT")
    if outputs:
        with open(outputs, "a", encoding="utf-8") as file:
            for name, value in found.outputs.items():
                file.write(f"{name}={value}\n")
    return 1 if found.changed else 0


if __name__ == "__main__":
    sys.exit(main())
