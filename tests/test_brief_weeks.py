"""The weeks of the replay of the weekly brief, and how the replay moves (step 6.1)."""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from retail.brief import weeks
from retail.final_list.plan import the_final_week
from retail.propensity.plan import LAST_DAY_OF_DATA, the_plan

WEDNESDAY = date(2027, 1, 6)


def test_the_replay_has_the_12_live_weeks_and_the_week_of_the_final_list():
    replay = weeks.replay_weeks()

    assert weeks.POSITIONS == len(replay) == 13
    assert replay[0] == the_plan().first_live_week == date(2020, 7, 1)
    assert replay[-1] == the_final_week() == date(2020, 9, 23)
    # The last live week ends with the data, and the week of the final list begins after it.
    assert replay[11] + timedelta(days=6) == LAST_DAY_OF_DATA
    assert replay[12] == LAST_DAY_OF_DATA + timedelta(days=1)
    for earlier, later in zip(replay, replay[1:], strict=False):
        assert later - earlier == timedelta(weeks=1)
    assert {week.weekday() for week in replay} == {weeks.WEDNESDAY}


@pytest.mark.parametrize("days_on", range(7))
def test_a_real_week_runs_from_wednesday_to_tuesday(days_on):
    assert WEDNESDAY.weekday() == weeks.WEDNESDAY
    assert weeks.real_week(WEDNESDAY + timedelta(days=days_on)) == WEDNESDAY
    assert weeks.real_week(WEDNESDAY - timedelta(days=1)) == WEDNESDAY - timedelta(weeks=1)


def test_a_place_knows_its_week_and_the_week_before():
    first = weeks.Place(1, 1, WEDNESDAY)
    second = weeks.Place(1, 2, WEDNESDAY)
    last = weeks.Place(3, 13, WEDNESDAY)

    assert (first.week, first.week_before) == (date(2020, 7, 1), None)
    assert (second.week, second.week_before) == (date(2020, 7, 8), date(2020, 7, 1))
    assert (last.week, last.week_before) == (date(2020, 9, 23), date(2020, 9, 16))
    assert [first.on_the_final_list, second.on_the_final_list, last.on_the_final_list] == [
        False,
        False,
        True,
    ]


@pytest.mark.parametrize(
    ("cycle", "position", "real_week"),
    [
        (0, 1, WEDNESDAY),
        (1, 0, WEDNESDAY),
        (1, 14, WEDNESDAY),
        (1, 1, WEDNESDAY + timedelta(days=1)),
    ],
)
def test_a_place_that_the_replay_does_not_have_is_refused(cycle, position, real_week):
    with pytest.raises(weeks.WeeksError):
        weeks.Place(cycle, position, real_week)


def test_the_first_run_starts_the_replay_at_its_first_week():
    place, moved = weeks.after(None, WEDNESDAY + timedelta(days=3))

    assert place == weeks.Place(1, 1, WEDNESDAY)
    assert moved


@pytest.mark.parametrize("days_on", range(7))
def test_a_second_run_in_the_same_real_week_moves_nothing(days_on):
    last = weeks.Place(2, 5, WEDNESDAY)

    assert weeks.after(last, WEDNESDAY + timedelta(days=days_on)) == (last, False)


def test_the_replay_moves_by_one_week_for_one_real_week():
    last = weeks.Place(2, 5, WEDNESDAY)

    place, moved = weeks.after(last, WEDNESDAY + timedelta(weeks=1))

    assert place == weeks.Place(2, 6, WEDNESDAY + timedelta(weeks=1))
    assert moved


def test_real_weeks_without_a_run_are_not_made_up_for():
    last = weeks.Place(2, 5, WEDNESDAY)

    place, moved = weeks.after(last, WEDNESDAY + timedelta(weeks=4, days=2))

    assert place == weeks.Place(2, 6, WEDNESDAY + timedelta(weeks=4))
    assert moved


def test_after_the_week_of_the_final_list_the_replay_starts_over():
    last = weeks.Place(2, 13, WEDNESDAY)

    place, moved = weeks.after(last, WEDNESDAY + timedelta(weeks=1))

    assert place == weeks.Place(3, 1, WEDNESDAY + timedelta(weeks=1))
    assert moved


def test_a_run_cannot_lie_before_the_last_move():
    last = weeks.Place(2, 5, WEDNESDAY)

    with pytest.raises(weeks.WeeksError, match="later real week"):
        weeks.after(last, WEDNESDAY - timedelta(days=1))


def test_thirty_real_weeks_go_round_the_replay_more_than_twice():
    place = None
    seen = []
    for number in range(30):
        # Two runs in every real week: the second one changes nothing.
        for day in (
            WEDNESDAY + timedelta(weeks=number),
            WEDNESDAY + timedelta(weeks=number, days=5),
        ):
            place, _ = weeks.after(place, day)
        seen.append((place.cycle, place.position))

    assert seen[:13] == [(1, position) for position in range(1, 14)]
    assert seen[13:26] == [(2, position) for position in range(1, 14)]
    assert seen[26:] == [(3, position) for position in range(1, 5)]
