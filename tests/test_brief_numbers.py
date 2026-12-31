"""The first job of the weekly run: where the replay stands, and the tables (step 6.1).

Nothing here reaches BigQuery. A store in memory stands in for the state, and the saved
copies of the result tables stand in for the tables that BigQuery holds.
"""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta

import pytest
from brief_bench import ROOT, a_copy_of_the_saved_tables, reader_of_saved_copies

from retail.brief import figures, numbers, state, weeks, write
from retail.brief.weeks import Place
from retail.reports.answers import from_csv

RUN = state.Run("52900000001", "0123456789abcdef0123456789abcdef01234567")
NOW = datetime(2026, 12, 30, 22, 40, tzinfo=UTC)
FIRST_REAL_WEEK = date(2026, 12, 30)
WEEK = timedelta(weeks=1)
TABLES = len(figures.TABLES)
# Where the tests of this file run, unless a test names another folder.
WHERE: dict[str, object] = {}


@pytest.fixture(autouse=True, scope="module")
def a_folder_that_holds_no_brief(tmp_path_factory):
    """The tests run in a copy of the saved tables, a folder that holds no brief.

    What the first job tells the next jobs depends on whether the brief of a place is
    written. The repository itself gets a new brief in every real week, so a test that ran
    in it would change its answer with the weeks.
    """
    WHERE["root"] = a_copy_of_the_saved_tables(tmp_path_factory.mktemp("no_brief"))
    yield
    WHERE.clear()


def weekly(store, now=NOW, read=None, root=None):
    said: list[str] = []
    found = numbers.weekly(
        store, read or reader_of_saved_copies(), now, RUN, root or WHERE["root"], said.append
    )
    return found, said


def changed_reader(table: str, column: str, change):
    """Stands in for a BigQuery in which one value of one table is another one."""
    plain = reader_of_saved_copies()

    def read(name: str):
        names, rows = plain(name)
        if name != table:
            return names, rows
        place = names.index(column)
        first = list(rows[0])
        first[place] = change(first[place])
        return names, [tuple(first), *rows[1:]]

    return read


def test_the_brief_reads_eight_tables_and_each_has_a_saved_copy():
    assert TABLES == 8
    for name, table_set in figures.TABLES.items():
        assert (ROOT / table_set.folder / f"{name}.csv").is_file()
        assert name in {table.name for table in table_set.tables}


def test_the_first_run_moves_the_replay_to_its_first_place():
    store = state.InMemory()

    found, said = weekly(store)

    assert found == numbers.Weekly(Place(1, 1, FIRST_REAL_WEEK), True, (), TABLES, numbers.TO_WRITE)
    assert found.outputs == {
        "cycle": "1",
        "position": "1",
        "real_week": "2026-12-30",
        "brief": "to write",
    }
    assert state.last_place(store) == found.place
    (line,) = store.tables[state.RUN_LOG]
    assert (line["moved"], line["tables_compared"], line["tables_changed"], line["outcome"]) == (
        True,
        TABLES,
        0,
        state.MOVED,
    )
    assert said[0] == "The replay has not moved yet."
    assert "This real week began on 30 Dec 2026." in said
    assert f"Compared {TABLES} result tables in BigQuery with their saved copies." in said
    assert "The replay moves to round 1, week 1 of 13: the week from 1 Jul 2020." in said
    assert said[-1] == "The brief of this place is still to be written."


def test_a_second_run_in_the_same_real_week_comes_to_the_same_place():
    store = state.InMemory()
    first, _ = weekly(store)

    second, said = weekly(store, NOW + timedelta(days=3))

    assert second == numbers.Weekly(first.place, False, (), TABLES, numbers.TO_WRITE)
    assert second.outputs == first.outputs
    assert len(store.tables[state.REPLAY_STATE]) == 1
    assert [line["outcome"] for line in store.tables[state.RUN_LOG]] == [
        state.MOVED,
        state.NOT_MOVED,
    ]
    assert said[0] == (
        "The replay stood at round 1, week 1 of 13: the week from 1 Jul 2020, since the real "
        "week from 30 Dec 2026."
    )
    assert (
        "The replay moved in this real week already. It stays at round 1, week 1 of 13: the "
        "week from 1 Jul 2020." in said
    )


def test_the_replay_goes_through_all_its_weeks_and_starts_over():
    store = state.InMemory()

    places = [weekly(store, NOW + number * WEEK)[0].place for number in range(weeks.POSITIONS + 1)]

    assert [(place.cycle, place.position) for place in places] == [
        *[(1, position) for position in range(1, weeks.POSITIONS + 1)],
        (2, 1),
    ]
    assert [line["outcome"] for line in store.tables[state.RUN_LOG]] == [state.MOVED] * len(places)


def test_the_tables_are_compared_whatever_the_order_of_their_rows():
    found = numbers.differences(reader_of_saved_copies())

    assert found == [(name, None) for name in figures.TABLES]


@pytest.mark.parametrize(
    ("table", "column", "change", "how"),
    [
        ("replay_weekly", "buying_customers", lambda value: value + 1, "CHANGED: 1 value differs"),
        (
            "final_list_totals",
            "share_with_a_yes",
            lambda value: value * (1 + 1e-12),
            "the same, but for the last digits of 1 decimal number",
        ),
        (
            "discount_score_weekly",
            "scored_customers",
            lambda value: None,
            "CHANGED: 1 value differs",
        ),
    ],
)
def test_a_table_that_differs_from_its_saved_copy_stops_the_replay(table, column, change, how):
    """Also a difference in the last digits: the brief says that the tables are the same."""
    store = state.InMemory()
    weekly(store)

    found, said = weekly(store, NOW + WEEK, changed_reader(table, column, change))

    assert [name for name, _ in found.changed] == [table]
    assert found.changed[0][1].startswith(how)
    assert not found.moved and found.brief == numbers.NOT_NOW
    assert found.outputs["brief"] == "not now"
    # The replay stands where it stood, and the run log says why.
    assert state.last_place(store) == Place(1, 1, FIRST_REAL_WEEK)
    line = store.tables[state.RUN_LOG][-1]
    assert (line["moved"], line["tables_changed"], line["outcome"]) == (
        False,
        1,
        state.TABLES_CHANGED,
    )
    assert (line["position"], line["real_week"]) == (2, FIRST_REAL_WEEK + WEEK)
    assert any(text.startswith(f"  {table}: {how}") for text in said)
    assert said[-1].startswith("1 of the tables differ. The replay does not move")
    # Once the tables are the same again, the run of that real week moves the replay.
    again, _ = weekly(store, NOW + WEEK + timedelta(hours=1))
    assert again.moved and again.place == Place(1, 2, FIRST_REAL_WEEK + WEEK)


def test_a_table_that_may_not_be_shown_stops_the_run_before_anything_is_written():
    store = state.InMemory()
    with_a_small_count = changed_reader("final_list_totals", "customers_with_a_yes", lambda _: 5)

    with pytest.raises(numbers.NumbersError, match="The tables of the brief cannot be used."):
        weekly(store, read=with_a_small_count)
    assert store.tables == {}


def test_a_saved_copy_that_is_missing_or_was_changed_stops_the_run(tmp_path):
    root = a_copy_of_the_saved_tables(tmp_path)
    file = root / figures.TABLES["replay_weekly"].folder / "replay_weekly.csv"
    good = file.read_text(encoding="utf-8")

    file.write_text(good.replace("1", "2", 1), encoding="utf-8")
    store = state.InMemory()
    with pytest.raises(numbers.NumbersError, match="was changed after it was saved"):
        weekly(store, root=root)
    file.unlink()
    with pytest.raises(numbers.NumbersError, match="The saved copy of replay_weekly is missing."):
        weekly(store, root=root)
    assert store.tables == {}
    file.write_text(good, encoding="utf-8")
    assert weekly(store, root=root)[0].moved


def test_a_state_that_was_changed_by_hand_stops_the_run():
    row = {
        "moved_at": NOW,
        "real_week": FIRST_REAL_WEEK,
        "cycle": 1,
        "position": 5,
        "week_start": date(2020, 7, 29),
        "github_run": RUN.github_run,
        "commit_id": RUN.commit_id,
    }
    store = state.InMemory({state.REPLAY_STATE: [row]})

    with pytest.raises(numbers.NumbersError, match="The state of the replay cannot be used."):
        weekly(store, NOW + WEEK)
    assert state.RUN_LOG not in store.tables and len(store.tables[state.REPLAY_STATE]) == 1


def test_the_next_jobs_are_told_when_the_brief_of_the_place_is_written_already(tmp_path):
    root = a_copy_of_the_saved_tables(tmp_path)
    store = state.InMemory()
    first, _ = weekly(store, root=root)
    brief = root / write.file_of(first.place)
    brief.parent.mkdir(parents=True)
    brief.write_text("A brief.\n", encoding="utf-8")

    again, said = weekly(store, NOW + timedelta(hours=1), root=root)

    assert again.brief == numbers.WRITTEN and again.outputs["brief"] == "written"
    assert said[-1] == "The brief of this place is written already."
    # The brief of the next real week has another name, so it is still to be written.
    later, _ = weekly(store, NOW + WEEK, root=root)
    assert later.brief == numbers.TO_WRITE


LINES = (
    r"The replay has not moved yet\.",
    r"The replay stood at round \d+, week \d+ of 13: the week from \d+ \w{3} 2020, since the "
    r"real week from \d+ \w{3} 20\d\d\.",
    r"This real week began on \d+ \w{3} 20\d\d\.",
    r"Compared 8 result tables in BigQuery with their saved copies\.",
    r"  [a-z_]+: the same in every digit",
    r"The replay moves to round \d+, week \d+ of 13: the week from \d+ \w{3} 2020\.",
    r"The replay moved in this real week already\. It stays at round \d+, week \d+ of 13: the "
    r"week from \d+ \w{3} 2020\.",
    r"The brief of this place is (written already|still to be written)\.",
)


def test_the_log_shows_places_days_and_names_of_tables_and_no_row_of_a_table():
    store = state.InMemory()
    said: list[str] = []
    for number in (0, 0, 1, 2, 14):
        said += weekly(store, NOW + number * WEEK)[1]

    for line in said:
        assert any(re.fullmatch(pattern, line) for pattern in LINES), line
    # No figure of a table is in the log: here, two of the final list and one of the replay.
    saved = figures.saved_tables()
    for number in (
        saved["final_list_totals"][0]["customers"],
        saved["final_list_totals"][0]["customers_with_a_yes"],
        saved["replay_weekly"][0]["buying_customers"],
    ):
        assert number > 1000
        assert not any(str(number) in line or f"{number:,}" in line for line in said)


def test_a_difference_is_said_in_a_few_words_that_hold_no_value_of_the_table():
    read = changed_reader("replay_weekly", "buying_customers", lambda value: value + 1)
    names, rows = from_csv(
        (ROOT / figures.TABLES["replay_weekly"].folder / "replay_weekly.csv").read_text("utf-8")
    )
    buyers = {row[names.index("buying_customers")] for row in rows}

    _, said = weekly(state.InMemory(), read=read)

    (line,) = [text for text in said if "CHANGED" in text]
    assert re.fullmatch(
        r"  replay_weekly: CHANGED: 1 value differs, the first in row \d+, column buying_customers",
        line,
    )
    assert not any(str(value) in line or str(value + 1) in line for value in buyers)


def test_the_job_knows_its_run_from_what_github_says():
    environment = {"GITHUB_RUN_ID": "77", "GITHUB_SHA": "ab" * 20}

    assert numbers.run_of(environment) == state.Run("77", "ab" * 20)
    for broken in ({}, {"GITHUB_RUN_ID": "77"}, {"GITHUB_RUN_ID": "x", "GITHUB_SHA": "ab" * 20}):
        with pytest.raises(numbers.NumbersError, match="runs on GitHub"):
            numbers.run_of(broken)
