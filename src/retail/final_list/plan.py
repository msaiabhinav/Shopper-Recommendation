"""The week of the final list, and what its two models learn from (step 5.1).

The final list is made for one week: the week from 23 Sep 2020, the first week after the
data ends. Its first day is the cut-off date of everything on the list.

Nobody can ever say who bought in that week, so nothing about the list can be judged. What
is known about how well its parts work comes from the 12 live weeks before it, on which the
purchase model (step 2.3), the ranked list (step 4.3) and the discount score (step 3.3) were
tried.

Both models learn once more before the list is made, with the settings that were fixed in
steps 2.2 and 4.2. They learn from the 40 weeks before the week of the list. Step 2.3 and
step 4.3 did the same for the live weeks: there the models learned from the 40 weeks before
the first live week. So the models of the list have as many weeks behind them as the models
that were judged, and they know the newest purchases.

Every rule here was written down before a list was made from the real data
(docs/decisions.md, "Step 5.1"). dbt/dbt_project.yml holds the same number of weeks as
"final_models_learn_from_weeks", and a test makes sure that the two agree.
"""

from __future__ import annotations

from datetime import date, timedelta

from retail.propensity.plan import LAST_DAY_OF_DATA

# Both models learn from this many weeks before the week of the list.
LEARNS_FROM_WEEKS = 40
# A customer is on the list if they bought in this many weeks before the week of the list:
# the rule of step 2.1 for who gets a score of the purchase model.
ON_THE_LIST_WEEKS = 52
# The lists of products are made for this many customers at a time, so that the job needs
# no more memory than the job of the live lists did. The lists do not depend on it.
CUSTOMERS_AT_A_TIME = 100_000


def the_final_week() -> date:
    """The week of the list, named by its first day: the day after the data ends."""
    return LAST_DAY_OF_DATA + timedelta(days=1)


def weeks_to_learn_from() -> tuple[date, ...]:
    """The weeks that both models learn from, each named by its first day, the oldest first."""
    final = the_final_week()
    return tuple(final - timedelta(weeks=before) for before in range(LEARNS_FROM_WEEKS, 0, -1))
