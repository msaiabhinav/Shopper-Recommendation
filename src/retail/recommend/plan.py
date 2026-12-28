"""The plan of step 4.2: the numbers of the ranked list, fixed before any list was made.

Step 4.2 builds a third list of twelve products for a customer and a week. The two simple
lists of step 4.1 follow one rule each. This one is put together in six stages, the shape of
many systems that pick "the best few things for one person":

    1  Sources    gather products that might fit the customer, from three places
    2  Hydrator   add to each of them what is known about it before the week
    3  Filter     drop what cannot be shown
    4  Scorer     a model gives each product that is left a chance of being bought
    5  Selector   the twelve with the highest chance are the list
    6  Side       the lists are written to the warehouse, and the job says what it did
       effects

pipeline.py has stages 1 to 5 and rank_products.py the sixth. The shape was made widely known
by the "For You" feed that xAI published (github.com/xai-org/x-algorithm, Apache 2.0). Nothing
of that code is used here.

Everything in this file was written down before the job ran on real data for the first time
(docs/decisions.md, "Step 4.2"). A number here is a rule of the step. Changing one after a
result is known is a new decision of the owner, and the page of the step has to say so.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from retail.propensity.plan import the_plan

# ----------------------------------------------------------------------------------------
# The list, and the same numbers as in dbt/dbt_project.yml. A test makes sure that the two
# agree (tests/test_ranked_lists.py).
# ----------------------------------------------------------------------------------------

# A list holds up to this many different products ("list_places").
LIST_PLACES = 12
# The first day with a purchase in the data ("first_day_of_data"). Days are counted from it.
FIRST_DAY_OF_DATA = date(2018, 9, 20)

# ----------------------------------------------------------------------------------------
# Stage 1: the three sources
# ----------------------------------------------------------------------------------------

# Source "Bought before": the customer's own different products of the 52 weeks before the
# week, in the order of the list "Buy again" of step 4.1 ("buy_again_weeks"). At most this
# many of them go on: twice the length of a list.
OWN_WEEKS = 52
OWN_PRODUCTS_AT_MOST = 24

# Source "Bought together": products that customers bought on the same day as one of those
# own products. A pair of products counts once for every shopping day of any customer that
# held both, in the 13 weeks before the week: one quarter, because the range changes fast.
TOGETHER_WEEKS = 13
# A pair has to be seen on at least this many shopping days. Once can be chance.
TOGETHER_AT_LEAST = 2
# Each product brings its strongest partners, at most this many: one list's worth.
PARTNERS_OF_A_PRODUCT = 12
# And at most this many products come from this source for one customer.
TOGETHER_PRODUCTS_AT_MOST = 24

# Source "Best-sellers": the best-seller list of step 4.1, the twelve products that sold the
# most pieces in the week before ("best_seller_weeks").
BEST_SELLER_WEEKS = 1

# ----------------------------------------------------------------------------------------
# Stage 3: the filter
# ----------------------------------------------------------------------------------------

# A product that sold no piece in the four weeks before the week is dropped: as far as the
# data shows, it is no longer on sale ("ranked_on_sale_weeks").
ON_SALE_WEEKS = 4

# ----------------------------------------------------------------------------------------
# Stage 4: the model
# ----------------------------------------------------------------------------------------

# The model is LightGBM, boosted trees, with these settings. They are ordinary ones and were
# not tried out against each other: this step compares one model with the simple lists, it
# does not look for the best model.
TREES = 300
LEAVES = 31
LEARNING_RATE = 0.05
# A leaf holds at least this many candidates.
SMALLEST_LEAF = 100
# Each tree is grown on this share of the rows and of the inputs, drawn by chance.
SHARE_OF_ROWS = 0.8
SHARE_OF_INPUTS = 0.8
# Wherever the step draws by chance, it starts from this number, so that a second run draws
# the same. The number is the day the rules were written.
SEED = 20261227
THREADS = 4

# The model learns from every candidate that was bought and from one in this many of the
# others. Few candidates are bought, and the others would fill the memory of the machine.
ONE_IN = 10

# ----------------------------------------------------------------------------------------
# The check
# ----------------------------------------------------------------------------------------

# The ranked list finds more buyers than the list to beat if it does so over all judging
# weeks together and in at least this many of the 12 single weeks, as in steps 2.2 and 2.3.
WEEKS_TO_WIN = 10


@dataclass(frozen=True)
class Weeks:
    """The weeks of the step, each named by its first day, a Wednesday."""

    # The model learns from the buyers of these weeks: the 28 weeks before the judging weeks.
    to_learn_from: tuple[date, ...]
    # The lists are made for the buyers of these weeks and tried on them: the 12 judging
    # weeks of stage 2. No list is made for a live week in this step.
    of_the_lists: tuple[date, ...]


def the_weeks() -> Weeks:
    """The weeks of stage 2, used in the same way: learn first, then try on later weeks."""
    plan = the_plan()
    return Weeks(plan.weeks_to_learn_from, plan.judging_weeks)


def day_number(day: date) -> int:
    """A day as a whole number: the days since the first day of the data."""
    return (day - FIRST_DAY_OF_DATA).days
