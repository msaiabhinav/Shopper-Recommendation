"""The plan of step 2.2: which weeks do what, and the numbers that were fixed in advance.

Step 2.2 compares many models and then tries the best one against a simple rule. To keep that
fair, the 40 weeks to learn from are split in three, in the order of time:

    20 training weeks    every model of the comparison learns from them
     8 selection weeks   the models have not seen them. The model that finds the most buyers
                         in these weeks is the best one.
    12 judging weeks     only the best model is tried on them, once, against a simple rule.
                         Nothing about these weeks is used to build or to pick a model.

After them come the 12 live weeks of the design. The job of this step never reads them.

Everything in this file was written down before a model was trained for the first time
(docs/decisions.md, "Step 2.2"). A number here is a rule of the comparison. Changing one after
a result is known is a new decision of the owner, and the page of the step has to say so.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

# The same day and the same numbers as in dbt/dbt_project.yml. A test makes sure that the two
# agree (tests/test_propensity_plan.py).
LAST_DAY_OF_DATA = date(2020, 9, 22)
PREDICTED_WEEKS = 52
LIVE_WEEKS = 12
JUDGING_WEEKS = 12
SELECTION_WEEKS = 8

# Wherever this step draws something by chance, it starts from this number: which rows a slower
# method learns from, the starting weights of the neural network, which units it switches off.
# So a second run draws exactly the same. The number is the day the rules were written.
SEED = 20261226

# The methods of scikit-learn work through all rows at once and get slow on 20 million of
# them. They learn from this many customer-weeks, drawn by chance from the training weeks.
# LightGBM, XGBoost and the neural network learn from every row.
ROWS_FOR_SLOWER_METHODS = 2_000_000

# The line of customers of a week is cut into this many parts of equal size, like "ntile(100)"
# in the SQL. The top tenth are the first ten parts.
PARTS = 100
TOP_PARTS = 10

# A blend of several models is the best one only if it finds at least one buyer more for
# every 1000 buyers than the best single model does: 0.1 percentage points of the buyers.
# Several models cost several times the work in every week of the replay, so a blend has to
# earn its place.
A_BLEND_NEEDS_ONE_MORE_BUYER_IN = 1000

# How much the best model leans on a feature is measured on at most this many customer-weeks
# of the selection weeks. If there are more, every k-th customer is taken.
ROWS_FOR_IMPORTANCE = 1_000_000

# The best model beats the simple rule if it finds more buyers over all judging weeks together
# and in at least this many of the 12 single weeks.
WEEKS_TO_WIN = 10


@dataclass(frozen=True)
class Plan:
    """The weeks of the plan, each named by its first day, a Wednesday."""

    training_weeks: tuple[date, ...]
    selection_weeks: tuple[date, ...]
    judging_weeks: tuple[date, ...]

    @property
    def weeks_to_learn_from(self) -> tuple[date, ...]:
        """The weeks whose answers the job may read: training and selection weeks."""
        return self.training_weeks + self.selection_weeks

    @property
    def first_live_week(self) -> date:
        """The first week that the job must never read."""
        return self.judging_weeks[-1] + timedelta(days=7)


def the_plan() -> Plan:
    """The weeks of year 2 before the live weeks, split in three."""
    day_after_the_data = LAST_DAY_OF_DATA + timedelta(days=1)
    # The first predicted week begins 52 weeks before the day after the data, the next one
    # 51 weeks before it, and so on.
    weeks = [
        day_after_the_data - timedelta(weeks=before)
        for before in range(PREDICTED_WEEKS, LIVE_WEEKS, -1)
    ]
    judging = weeks[-JUDGING_WEEKS:]
    selection = weeks[-JUDGING_WEEKS - SELECTION_WEEKS : -JUDGING_WEEKS]
    training = weeks[: -JUDGING_WEEKS - SELECTION_WEEKS]
    return Plan(tuple(training), tuple(selection), tuple(judging))


def customers_in_top_tenth(customers: int) -> int:
    """How many customers the first ten of 100 equal parts of a line hold.

    This is how "ntile(100)" in SQL cuts a line: every part gets the same number of
    customers, and if the customers cannot be divided by 100, the first parts get one more.
    """
    each, left_over = divmod(customers, PARTS)
    return TOP_PARTS * each + min(left_over, TOP_PARTS)
