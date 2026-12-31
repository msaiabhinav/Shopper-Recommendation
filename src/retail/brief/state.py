"""Where the replay stands, kept in BigQuery between one weekly run and the next.

The design gives the weekly job a dataset of its own, `ops`, with two tables:

    ops.replay_state   one row for each time the replay moved: the real week, the round of
                       the replay, the place in it and the week of the data at that place
    ops.run_log        one row for each weekly run: when it ran and what came of it

Rows are only ever added. Nothing is changed or deleted, so the two tables are also the
history of the replay. The place where the replay stands is the row of the latest real week.

Both tables are tiny. They are written with load jobs and read whole, and BigQuery counts
neither as a query: a weekly run reads no data that would count against the free allowance.

The weekly job writes `ops` and nothing else. dbt does not build it: it holds no result, and
no page reads it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Protocol

from retail.brief import weeks
from retail.brief.weeks import Place

DATASET = "ops"
WHAT_THE_DATASET_IS = (
    "The weekly job of stage 6: where the replay of the last weeks of the data stands, and "
    "a line for each weekly run. Written by the job, never by hand."
)
REPLAY_STATE = "replay_state"
RUN_LOG = "run_log"

# The columns of the two tables, each with its kind of value, by the names under which
# BigQuery itself lists the kinds of a table.
Columns = tuple[tuple[str, str], ...]
STATE_COLUMNS: Columns = (
    ("moved_at", "TIMESTAMP"),
    ("real_week", "DATE"),
    ("cycle", "INTEGER"),
    ("position", "INTEGER"),
    ("week_start", "DATE"),
    ("github_run", "STRING"),
    ("commit_id", "STRING"),
)
LOG_COLUMNS: Columns = (
    ("ran_at", "TIMESTAMP"),
    ("real_week", "DATE"),
    ("cycle", "INTEGER"),
    ("position", "INTEGER"),
    ("week_start", "DATE"),
    ("moved", "BOOLEAN"),
    ("tables_compared", "INTEGER"),
    ("tables_changed", "INTEGER"),
    ("outcome", "STRING"),
    ("github_run", "STRING"),
    ("commit_id", "STRING"),
)

# What a weekly run can come to, as the run log names it.
MOVED = "the replay moved"
NOT_MOVED = "the replay had moved in this real week already"
TABLES_CHANGED = "a result table differs from its saved copy"
OUTCOMES = (MOVED, NOT_MOVED, TABLES_CHANGED)

Row = Mapping[str, object]


class StateError(Exception):
    """The state of the replay cannot be read or written. The text says why."""


class Store(Protocol):
    """Where the two tables are kept. BigQuery in a weekly run, a stand-in in the tests."""

    def rows(self, table: str) -> list[dict[str, object]]:
        """Every row of a table, or no row if the table does not exist yet."""

    def append(self, table: str, columns: Columns, row: Row) -> None:
        """Add one row to a table, and create the table if it does not exist yet."""


@dataclass(frozen=True)
class Run:
    """Which run on GitHub is at work: its number and the commit that it runs."""

    github_run: str
    commit_id: str

    def __post_init__(self) -> None:
        if not self.github_run.isdigit():
            raise StateError("A run on GitHub is named by its number.")
        if not (len(self.commit_id) == 40 and set(self.commit_id) <= set("0123456789abcdef")):
            raise StateError("A commit is named by its 40 characters.")


def _day(value: object, what: str) -> date:
    if isinstance(value, datetime) or not isinstance(value, date):
        raise StateError(f"A row of the state has a {what} that is no day.")
    return value


def _whole(value: object, what: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise StateError(f"A row of the state has a {what} that is no whole number.")
    return value


def place_of(row: Row) -> Place:
    """The place that one row of the state holds. Stops if the row does not fit together."""
    try:
        place = Place(
            _whole(row.get("cycle"), "round"),
            _whole(row.get("position"), "place"),
            _day(row.get("real_week"), "real week"),
        )
    except weeks.WeeksError as problem:
        raise StateError(f"A row of the state cannot be used. {problem}") from None
    if _day(row.get("week_start"), "week") != place.week:
        raise StateError("A row of the state names another week than its place has.")
    return place


def history(store: Store) -> list[Place]:
    """Every place that the replay stood at, the earliest real week first.

    The rows have to tell one story: the replay starts at its first place, and every row
    follows from the one before, one real week or more later. Anything else means that
    somebody changed the table by hand, and the weekly run stops.
    """
    places = sorted((place_of(row) for row in store.rows(REPLAY_STATE)), key=_by_real_week)
    before: Place | None = None
    for place in places:
        if before is not None and place.real_week == before.real_week:
            raise StateError("The state holds two rows of one real week.")
        expected, _ = weeks.after(before, place.real_week)
        if place != expected:
            raise StateError("The rows of the state do not follow from each other.")
        before = place
    return places


def _by_real_week(place: Place) -> date:
    return place.real_week


def last_place(store: Store) -> Place | None:
    """Where the replay stands, or nothing if it has never moved."""
    places = history(store)
    return places[-1] if places else None


def as_text(moment: datetime) -> str:
    """A moment as BigQuery reads it, in world time."""
    if moment.tzinfo is None:
        raise StateError("A moment needs its time zone.")
    return moment.astimezone(UTC).strftime("%Y-%m-%d %H:%M:%S+00:00")


def where_next(store: Store, now: datetime) -> tuple[Place, bool]:
    """Where the replay stands in the real week of `now`, and whether it has to move there.

    The real week is counted by the day in world time. Nothing is written here. A second
    run in the same real week finds the place that the first run moved to, so a late or
    repeated run comes to the same place.
    """
    try:
        return weeks.after(last_place(store), now.astimezone(UTC).date())
    except weeks.WeeksError as problem:
        raise StateError(str(problem)) from None


def record_the_move(store: Store, now: datetime, run: Run, place: Place) -> None:
    """Add the row that says that the replay moved to a place. where_next names the place."""
    expected, moves = where_next(store, now)
    if not moves or place != expected:
        raise StateError("The replay does not move to this place now.")
    store.append(
        REPLAY_STATE,
        STATE_COLUMNS,
        {
            "moved_at": as_text(now),
            "real_week": place.real_week.isoformat(),
            "cycle": place.cycle,
            "position": place.position,
            "week_start": place.week.isoformat(),
            "github_run": run.github_run,
            "commit_id": run.commit_id,
        },
    )


def log_the_run(
    store: Store,
    now: datetime,
    run: Run,
    place: Place,
    moved: bool,
    tables_compared: int,
    tables_changed: int,
    outcome: str,
) -> None:
    """Add the line of one weekly run to the run log."""
    if outcome not in OUTCOMES:
        raise StateError("The run log does not know this outcome.")
    store.append(
        RUN_LOG,
        LOG_COLUMNS,
        {
            "ran_at": as_text(now),
            "real_week": place.real_week.isoformat(),
            "cycle": place.cycle,
            "position": place.position,
            "week_start": place.week.isoformat(),
            "moved": moved,
            "tables_compared": tables_compared,
            "tables_changed": tables_changed,
            "outcome": outcome,
            "github_run": run.github_run,
            "commit_id": run.commit_id,
        },
    )


class InMemory:
    """A store that keeps its rows in memory, as BigQuery would hand them back.

    The tests use it, and so does a dry run of the weekly job, which changes nothing.
    """

    def __init__(self, tables: Mapping[str, Sequence[Row]] | None = None) -> None:
        self.tables: dict[str, list[dict[str, object]]] = {
            name: [dict(row) for row in rows] for name, rows in (tables or {}).items()
        }

    def rows(self, table: str) -> list[dict[str, object]]:
        return [dict(row) for row in self.tables.get(table, [])]

    def append(self, table: str, columns: Columns, row: Row) -> None:
        if tuple(row) != tuple(name for name, _ in columns):
            raise StateError(f"A row for {table} does not have the columns of the table.")
        kept: dict[str, object] = {}
        for name, kind in columns:
            value = row[name]
            if kind == "DATE":
                value = date.fromisoformat(str(value))
            elif kind == "TIMESTAMP":
                value = datetime.fromisoformat(str(value))
            kept[name] = value
        self.tables.setdefault(table, []).append(kept)


class InBigQuery:
    """The two tables in BigQuery. Reading them whole and loading a row are no queries."""

    def __init__(self, client: object, dataset: str = DATASET) -> None:
        self.client = client
        self.dataset = dataset

    def _address(self, table: str) -> str:
        return f"{self.client.project}.{self.dataset}.{table}"  # type: ignore[attr-defined]

    def make_ready(self, location: str) -> None:
        """Create the dataset if it is missing. It has to keep its tables."""
        from google.api_core.exceptions import GoogleAPICallError
        from google.cloud import bigquery

        wanted = bigquery.Dataset(f"{self.client.project}.{self.dataset}")  # type: ignore[attr-defined]
        wanted.location = location
        wanted.description = WHAT_THE_DATASET_IS
        try:
            dataset = self.client.create_dataset(wanted, exists_ok=True)  # type: ignore[attr-defined]
        except GoogleAPICallError as problem:
            raise self._said(problem) from None
        if dataset.location != location:
            raise StateError(f"The dataset {self.dataset} is not in {location}.")
        if dataset.default_table_expiration_ms or dataset.default_partition_expiration_ms:
            raise StateError(f"The dataset {self.dataset} deletes its tables after a set time.")

    def _said(self, problem: Exception) -> StateError:
        """BigQuery's own words, without quoted text and without the name of the project."""
        from retail.ingest.load_raw import without_quoted_text

        said = without_quoted_text(str(getattr(problem, "message", problem)))
        said = said.replace(str(self.client.project), "(the project)")  # type: ignore[attr-defined]
        return StateError(f"BigQuery said: {said}")

    def rows(self, table: str) -> list[dict[str, object]]:
        from google.api_core.exceptions import GoogleAPICallError, NotFound

        try:
            found = self.client.list_rows(self._address(table))  # type: ignore[attr-defined]
            return [dict(row.items()) for row in found]
        except NotFound:
            return []
        except GoogleAPICallError as problem:
            raise self._said(problem) from None

    def append(self, table: str, columns: Columns, row: Row) -> None:
        from google.api_core.exceptions import GoogleAPICallError
        from google.cloud import bigquery

        if tuple(row) != tuple(name for name, _ in columns):
            raise StateError(f"A row for {table} does not have the columns of the table.")
        config = bigquery.LoadJobConfig(
            schema=[bigquery.SchemaField(name, kind, mode="REQUIRED") for name, kind in columns],
            source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
            write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
            create_disposition=bigquery.CreateDisposition.CREATE_IF_NEEDED,
        )
        try:
            job = self.client.load_table_from_json(  # type: ignore[attr-defined]
                [dict(row)], self._address(table), job_config=config
            )
            job.result()
        except GoogleAPICallError as problem:
            raise self._said(problem) from None
