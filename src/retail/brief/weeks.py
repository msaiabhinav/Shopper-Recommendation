"""The weeks of the replay, and where the replay stands in a real week.

The design treats the last 12 weeks of the data as live weeks: "The weekly job moves forward
one week of history per real week and starts over when the data ends." The replay has one
week more than those 12: the week after the data ends, for which the final list of step 5.1
was made. So it has 13 places. After the thirteenth it starts over at the first.

A week of the project runs from Wednesday to Tuesday and is named by its first day. A real
week is counted in the same way, so that one real week moves the replay by one week.

Nothing here reads a table. The weeks come from the plans of steps 2.2 and 5.1.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from retail.final_list.plan import the_final_week
from retail.propensity.plan import LIVE_WEEKS, the_plan

# date.weekday() counts from Monday, which is 0.
WEDNESDAY = 2


class WeeksError(Exception):
    """The replay cannot be moved. The text says why."""


def replay_weeks() -> tuple[date, ...]:
    """The weeks of the replay in order, each named by its first day.

    First the 12 live weeks, then the week of the final list.
    """
    first = the_plan().first_live_week
    live = tuple(first + timedelta(weeks=number) for number in range(LIVE_WEEKS))
    final = the_final_week()
    if final != live[-1] + timedelta(weeks=1):
        raise WeeksError("The week of the final list does not follow the last live week.")
    return (*live, final)


POSITIONS = len(replay_weeks())


def real_week(day: date) -> date:
    """The Wednesday with which the real week of a day began."""
    return day - timedelta(days=(day.weekday() - WEDNESDAY) % 7)


@dataclass(frozen=True)
class Place:
    """Where the replay stands: which time round, at which week, since which real week."""

    cycle: int
    position: int
    real_week: date

    def __post_init__(self) -> None:
        if self.cycle < 1 or not 1 <= self.position <= POSITIONS:
            raise WeeksError(f"The replay has no place {self.position} in round {self.cycle}.")
        if real_week(self.real_week) != self.real_week:
            raise WeeksError("A real week is named by its first day, a Wednesday.")

    @property
    def week(self) -> date:
        """The week of the data that the replay stands at."""
        return replay_weeks()[self.position - 1]

    @property
    def week_before(self) -> date | None:
        """The week of the data before it, or nothing at the first place of the replay."""
        return None if self.position == 1 else replay_weeks()[self.position - 2]

    @property
    def on_the_final_list(self) -> bool:
        """True for the week after the data ends, the week of the final list."""
        return self.position == POSITIONS


def after(last: Place | None, today: date) -> tuple[Place, bool]:
    """Where the replay stands in the real week of `today`, and whether it moved to get there.

    It moves by one week of the data for one real week, and by no more than one, however
    many real weeks went by: a week without a run is not made up for. A second run in the
    same real week moves nothing, so a late or repeated run gives the same brief.
    """
    now = real_week(today)
    if last is None:
        return Place(1, 1, now), True
    if now < last.real_week:
        raise WeeksError("The replay was last moved in a later real week than this one.")
    if now == last.real_week:
        return last, False
    if last.position == POSITIONS:
        return Place(last.cycle + 1, 1, now), True
    return Place(last.cycle, last.position + 1, now), True
