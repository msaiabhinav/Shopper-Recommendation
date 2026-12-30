"""Where the replay stands, kept between one weekly run and the next (step 6.1).

Nothing here reaches BigQuery. A store in memory stands in for it, and a stand-in for
Google's client shows what would be sent there.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone

import pytest
from google.api_core.exceptions import Forbidden, NotFound
from google.cloud import bigquery

from retail.brief import state, weeks
from retail.brief.weeks import Place

RUN = state.Run("52900000001", "0123456789abcdef0123456789abcdef01234567")
# Wednesday 30 Dec 2026, in the evening in world time.
NOW = datetime(2026, 12, 30, 22, 40, tzinfo=UTC)
FIRST_REAL_WEEK = date(2026, 12, 30)
WEEK = timedelta(weeks=1)


def moved(store, now, run=RUN) -> Place:
    """What a weekly run does: find the place of the real week and move there if need be."""
    place, moves = state.where_next(store, now)
    if moves:
        state.record_the_move(store, now, run, place)
    return place


def test_the_dataset_and_its_tables_are_the_ones_of_the_design():
    assert (state.DATASET, state.REPLAY_STATE, state.RUN_LOG) == ("ops", "replay_state", "run_log")
    assert [name for name, _ in state.STATE_COLUMNS] == [
        "moved_at",
        "real_week",
        "cycle",
        "position",
        "week_start",
        "github_run",
        "commit_id",
    ]
    assert [name for name, _ in state.LOG_COLUMNS][5:9] == [
        "moved",
        "tables_compared",
        "tables_changed",
        "outcome",
    ]
    kinds = {kind for _, kind in (*state.STATE_COLUMNS, *state.LOG_COLUMNS)}
    assert kinds == {"TIMESTAMP", "DATE", "INTEGER", "STRING", "BOOLEAN"}


def test_a_replay_that_never_moved_starts_at_its_first_place():
    store = state.InMemory()

    assert state.last_place(store) is None
    assert state.history(store) == []
    assert state.where_next(store, NOW) == (Place(1, 1, FIRST_REAL_WEEK), True)
    # Asking where the replay stands writes nothing.
    assert store.tables == {}


def test_a_move_is_one_row_and_a_second_run_in_the_real_week_moves_nothing():
    store = state.InMemory()

    place = moved(store, NOW)

    assert place == Place(1, 1, FIRST_REAL_WEEK) == state.last_place(store)
    assert store.tables[state.REPLAY_STATE] == [
        {
            "moved_at": NOW,
            "real_week": FIRST_REAL_WEEK,
            "cycle": 1,
            "position": 1,
            "week_start": date(2020, 7, 1),
            "github_run": RUN.github_run,
            "commit_id": RUN.commit_id,
        }
    ]
    for later in (NOW + timedelta(hours=1), NOW + timedelta(days=5)):
        assert state.where_next(store, later) == (place, False)
        assert moved(store, later) == place
    assert len(store.tables[state.REPLAY_STATE]) == 1
    with pytest.raises(state.StateError, match="does not move to this place now"):
        state.record_the_move(store, NOW, RUN, place)
    with pytest.raises(state.StateError, match="does not move to this place now"):
        state.record_the_move(store, NOW + WEEK, RUN, Place(1, 3, FIRST_REAL_WEEK + WEEK))


def test_the_replay_moves_by_one_week_for_each_real_week_and_starts_over():
    store = state.InMemory()

    places = [moved(store, NOW + number * WEEK) for number in range(2 * weeks.POSITIONS + 2)]

    assert [(place.cycle, place.position) for place in places] == [
        *[(1, position) for position in range(1, weeks.POSITIONS + 1)],
        *[(2, position) for position in range(1, weeks.POSITIONS + 1)],
        (3, 1),
        (3, 2),
    ]
    assert [place.real_week for place in places] == [
        FIRST_REAL_WEEK + number * WEEK for number in range(len(places))
    ]
    assert places[12].on_the_final_list and places[13].week == date(2020, 7, 1)
    assert state.history(store) == places


def test_a_real_week_without_a_run_is_not_made_up_for():
    store = state.InMemory()
    moved(store, NOW)

    after_a_gap = moved(store, NOW + 4 * WEEK)

    assert after_a_gap == Place(1, 2, FIRST_REAL_WEEK + 4 * WEEK)
    assert state.history(store) == [Place(1, 1, FIRST_REAL_WEEK), after_a_gap]


def test_the_real_week_is_counted_by_the_day_in_world_time():
    eastern = timezone(timedelta(hours=-5))
    tuesday_evening_in_new_york = datetime(2026, 12, 29, 23, 30, tzinfo=eastern)
    tuesday_afternoon_in_new_york = datetime(2026, 12, 29, 15, 0, tzinfo=eastern)

    assert state.where_next(state.InMemory(), tuesday_evening_in_new_york)[0].real_week == date(
        2026, 12, 30
    )
    assert state.where_next(state.InMemory(), tuesday_afternoon_in_new_york)[0].real_week == date(
        2026, 12, 23
    )


def test_a_run_in_an_earlier_real_week_than_the_last_move_stops():
    store = state.InMemory()
    moved(store, NOW)

    with pytest.raises(state.StateError, match="later real week"):
        state.where_next(store, NOW - WEEK)


def row_of(place: Place, **changed: object) -> dict[str, object]:
    row: dict[str, object] = {
        "moved_at": NOW,
        "real_week": place.real_week,
        "cycle": place.cycle,
        "position": place.position,
        "week_start": place.week,
        "github_run": RUN.github_run,
        "commit_id": RUN.commit_id,
    }
    row.update(changed)
    return row


FIRST = Place(1, 1, FIRST_REAL_WEEK)
SECOND = Place(1, 2, FIRST_REAL_WEEK + WEEK)


@pytest.mark.parametrize(
    ("rows", "said"),
    [
        ([row_of(FIRST), row_of(FIRST)], "two rows of one real week"),
        ([row_of(FIRST), row_of(Place(1, 3, SECOND.real_week))], "do not follow"),
        ([row_of(Place(1, 2, FIRST_REAL_WEEK))], "do not follow"),
        ([row_of(Place(2, 1, FIRST_REAL_WEEK))], "do not follow"),
        ([row_of(FIRST), row_of(Place(2, 1, SECOND.real_week))], "do not follow"),
        ([row_of(FIRST, week_start=date(2020, 7, 8))], "another week than its place"),
        ([row_of(FIRST, real_week=date(2026, 12, 31))], "cannot be used"),
        ([row_of(FIRST, position=weeks.POSITIONS + 1)], "cannot be used"),
        ([row_of(FIRST, cycle=0)], "cannot be used"),
        ([row_of(FIRST, position="1")], "no whole number"),
        ([row_of(FIRST, cycle=True)], "no whole number"),
        ([row_of(FIRST, real_week="2026-12-30")], "no day"),
        ([row_of(FIRST, real_week=NOW)], "no day"),
        ([row_of(FIRST, week_start=None)], "no day"),
        ([{"real_week": FIRST_REAL_WEEK}], "no whole number"),
    ],
)
def test_a_state_that_does_not_tell_one_story_stops_the_run(rows, said):
    store = state.InMemory({state.REPLAY_STATE: rows})

    with pytest.raises(state.StateError, match=said):
        state.history(store)
    with pytest.raises(state.StateError, match=said):
        state.where_next(store, NOW + 3 * WEEK)


def test_the_rows_of_the_state_may_come_in_any_order():
    store = state.InMemory({state.REPLAY_STATE: [row_of(SECOND), row_of(FIRST)]})

    assert state.history(store) == [FIRST, SECOND]
    assert state.last_place(store) == SECOND


def test_every_run_gets_a_line_in_the_run_log():
    store = state.InMemory()
    place = moved(store, NOW)

    state.log_the_run(store, NOW, RUN, place, True, 8, 0, state.MOVED)
    state.log_the_run(store, NOW + timedelta(hours=2), RUN, place, False, 8, 0, state.NOT_MOVED)
    state.log_the_run(store, NOW + WEEK, RUN, SECOND, False, 8, 2, state.TABLES_CHANGED)

    log = store.tables[state.RUN_LOG]
    assert [tuple(row) for row in log] == [tuple(name for name, _ in state.LOG_COLUMNS)] * 3
    assert [(row["moved"], row["tables_changed"], row["outcome"]) for row in log] == [
        (True, 0, state.MOVED),
        (False, 0, state.NOT_MOVED),
        (False, 2, state.TABLES_CHANGED),
    ]
    assert log[2]["week_start"] == date(2020, 7, 8) and log[2]["real_week"] == SECOND.real_week
    # The run log is no part of the state: the replay stands where it stood.
    assert state.last_place(store) == place
    with pytest.raises(state.StateError, match="does not know this outcome"):
        state.log_the_run(store, NOW, RUN, place, True, 8, 0, "all went well")


@pytest.mark.parametrize(
    ("number", "commit"),
    [
        ("", RUN.commit_id),
        ("the latest", RUN.commit_id),
        ("12", "0123abc"),
        ("12", "G" * 40),
        ("12", ""),
    ],
)
def test_a_run_is_named_by_its_number_and_its_commit(number, commit):
    with pytest.raises(state.StateError):
        state.Run(number, commit)


def test_a_moment_is_written_in_world_time_and_needs_its_time_zone():
    eastern = timezone(timedelta(hours=-5))

    assert state.as_text(datetime(2026, 12, 30, 18, 0, 5, tzinfo=eastern)) == (
        "2026-12-30 23:00:05+00:00"
    )
    with pytest.raises(state.StateError, match="time zone"):
        state.as_text(datetime(2026, 12, 30, 18, 0))


def test_a_row_has_to_have_the_columns_of_its_table():
    store = state.InMemory()

    with pytest.raises(state.StateError, match="does not have the columns"):
        store.append(state.REPLAY_STATE, state.STATE_COLUMNS, {"cycle": 1})
    assert store.tables == {}


# ----------------------------------------------------------------------------------------
# What would be sent to BigQuery
# ----------------------------------------------------------------------------------------

PROJECT = "a-project-of-the-test"


class Job:
    def result(self):
        return self


class Client:
    """Stands in for Google's client. It keeps what it is asked to do."""

    project = PROJECT

    def __init__(self, tables=None, problem=None, location="US", expires=None) -> None:
        self.tables = dict(tables or {})
        self.problem = problem
        self.location = location
        self.expires = expires
        self.created: list[bigquery.Dataset] = []
        self.loaded: list[tuple[list[dict], str, bigquery.LoadJobConfig]] = []

    def create_dataset(self, wanted, exists_ok):
        if self.problem is not None:
            raise self.problem
        assert exists_ok is True
        self.created.append(wanted)
        answer = bigquery.Dataset(wanted.reference)
        answer.location = self.location
        answer.default_table_expiration_ms = self.expires
        return answer

    def list_rows(self, address):
        if self.problem is not None:
            raise self.problem
        if address not in self.tables:
            raise NotFound(f"Not found: Table {address}")
        return list(self.tables[address])

    def load_table_from_json(self, rows, address, job_config):
        if self.problem is not None:
            raise self.problem
        self.loaded.append((rows, address, job_config))
        return Job()


def test_the_dataset_is_made_ready_where_the_other_datasets_are():
    client = Client()

    state.InBigQuery(client).make_ready("US")

    (wanted,) = client.created
    assert (wanted.project, wanted.dataset_id, wanted.location) == (PROJECT, "ops", "US")
    assert wanted.description == state.WHAT_THE_DATASET_IS
    with pytest.raises(state.StateError, match="is not in US"):
        state.InBigQuery(Client(location="EU")).make_ready("US")
    with pytest.raises(state.StateError, match="deletes its tables"):
        state.InBigQuery(Client(expires=5_184_000_000)).make_ready("US")


def test_a_table_that_does_not_exist_yet_has_no_rows():
    store = state.InBigQuery(Client())

    assert store.rows(state.REPLAY_STATE) == []
    assert state.last_place(store) is None


def test_the_tables_are_read_whole_from_the_dataset_of_the_weekly_job():
    client = Client({f"{PROJECT}.ops.replay_state": [row_of(SECOND), row_of(FIRST)]})

    assert state.last_place(state.InBigQuery(client)) == SECOND


def test_a_move_is_loaded_as_one_row_that_is_added_to_the_table():
    client = Client()

    place = moved(state.InBigQuery(client), NOW)

    ((rows, address, config),) = client.loaded
    assert address == f"{PROJECT}.ops.replay_state"
    assert rows == [
        {
            "moved_at": "2026-12-30 22:40:00+00:00",
            "real_week": "2026-12-30",
            "cycle": 1,
            "position": 1,
            "week_start": "2020-07-01",
            "github_run": RUN.github_run,
            "commit_id": RUN.commit_id,
        }
    ]
    assert place == FIRST
    assert config.write_disposition == bigquery.WriteDisposition.WRITE_APPEND
    assert config.create_disposition == bigquery.CreateDisposition.CREATE_IF_NEEDED
    assert config.source_format == bigquery.SourceFormat.NEWLINE_DELIMITED_JSON
    assert [(field.name, field.field_type, field.mode) for field in config.schema] == [
        (name, kind, "REQUIRED") for name, kind in state.STATE_COLUMNS
    ]


def test_what_bigquery_says_never_reaches_the_log_with_the_name_of_the_project():
    problem = Forbidden(f"Access Denied: Table {PROJECT}:ops.replay_state: User 'somebody' no")
    store = state.InBigQuery(Client(problem=problem))

    for call in (
        lambda: store.rows(state.REPLAY_STATE),
        lambda: store.make_ready("US"),
        lambda: store.append(state.REPLAY_STATE, state.STATE_COLUMNS, row_of(FIRST)),
    ):
        with pytest.raises(state.StateError, match="^BigQuery said: ") as stopped:
            call()
        assert PROJECT not in str(stopped.value) and "somebody" not in str(stopped.value)
        assert "(the project)" in str(stopped.value)
