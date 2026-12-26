"""How well an order of customers finds next week's buyers.

A marketing team that can reach only a tenth of its customers wants that tenth to hold as many
of next week's buyers as possible. So every model and every simple rule is measured the same
way: put the scored customers of a week in a line, best first, take the first tenth of the
line, and count how many of the week's buyers stand in it.

The line is cut exactly as the SQL of the result tables cuts it
(dbt/models/intermediate/int_customers_in_order.sql), so a count made here and a count made in
BigQuery are the same count:

    the score is a whole number of millionths, so two runs cannot differ in a last digit,
    customers with the same score stand in the order of their customer number,
    the top tenth are the first ten of 100 equal parts of the line.

Two more read-outs are worked out for each week, because people who build models ask for
them. They do not decide anything in this project.

    AUC        take one customer who bought and one who did not, by chance. How often does
               the one who bought have the higher score? 0.5 is a coin toss and 1 is perfect.
    log loss   how far the scores are from what happened, when each score is read as a
               chance. It punishes a confident wrong score hard. Lower is better.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata

from retail.propensity.plan import customers_in_top_tenth

MILLION = 1_000_000


def in_millionths(chance: np.ndarray) -> np.ndarray:
    """A chance between 0 and 1 as a whole number of millionths. 0.25 becomes 250000."""
    return np.rint(np.clip(chance, 0.0, 1.0).astype(np.float64) * MILLION).astype(np.int32)


def top_tenth(score: np.ndarray) -> np.ndarray:
    """Which customers of one week stand in the top tenth of the line. True for those.

    score holds one whole number per customer, and the customers come in the order of their
    customer number. The highest score stands first. Among customers with the same score, the
    one with the lower customer number stands first: the sort below is "stable", which means
    that it keeps customers with equal scores in the order in which they came.
    """
    line = np.argsort(-score.astype(np.int64), kind="stable")
    chosen = np.zeros(len(score), dtype=bool)
    chosen[line[: customers_in_top_tenth(len(score))]] = True
    return chosen


def area_under_the_curve(score: np.ndarray, bought: np.ndarray) -> float | None:
    """AUC: the share of pairs of one buyer and one non-buyer that the score puts right.

    A pair with equal scores counts as half right. Nothing can be said if nobody bought or
    everybody did.
    """
    buyers = int(bought.sum())
    others = len(bought) - buyers
    if buyers == 0 or others == 0:
        return None
    # The place of every customer when all are sorted by score, lowest first. Customers with
    # the same score share the average of their places.
    places = rankdata(score)
    return float((places[bought.astype(bool)].sum() - buyers * (buyers + 1) / 2) / buyers / others)


def log_loss(chance: np.ndarray, bought: np.ndarray) -> float:
    """The average of -log(the chance that the score gave to what really happened)."""
    # A chance of exactly 0 or 1 would make one wrong answer cost infinitely much.
    chance = np.clip(chance.astype(np.float64), 1e-6, 1 - 1e-6)
    happened = bought.astype(bool)
    return float(
        -(np.log(chance[happened]).sum() + np.log1p(-chance[~happened]).sum()) / len(bought)
    )


@dataclass(frozen=True)
class WeekResult:
    """What one order of customers achieved in one week."""

    scored_customers: int
    scored_customers_who_bought: int
    customers_in_top_tenth: int
    top_tenth_customers_who_bought: int
    area_under_the_curve: float | None
    log_loss: float | None


def measured(score: np.ndarray, bought: np.ndarray, chance: np.ndarray | None = None) -> WeekResult:
    """Measure one order of the customers of one week.

    score is the whole number the line is sorted by. chance is the score as a chance between
    0 and 1, if it is one: a simple rule gives an order and no chance, so it has no log loss.
    """
    chosen = top_tenth(score)
    return WeekResult(
        scored_customers=len(score),
        scored_customers_who_bought=int(bought.sum()),
        customers_in_top_tenth=int(chosen.sum()),
        top_tenth_customers_who_bought=int(bought[chosen].sum()),
        area_under_the_curve=area_under_the_curve(score, bought),
        log_loss=None if chance is None else log_loss(chance, bought),
    )


# ----------------------------------------------------------------------------------------
# The two simple rules
#
# A simple rule needs no model. It sorts the customers by two features that any retailer has.
# ----------------------------------------------------------------------------------------

MOST_OFTEN = "Bought most often"
MOST_RECENT = "Bought most recently"
SIMPLE_RULES = (MOST_OFTEN, MOST_RECENT)


def rule_score(
    rule: str, weeks_with_purchase: np.ndarray, days_since_last: np.ndarray
) -> np.ndarray:
    """One whole number per customer that sorts them as the rule says, highest first.

    "Bought most often": the most weeks with a purchase in the last 52 weeks first. Among
    customers with equally many, the most recent purchase first.

    "Bought most recently": the fewest days since the last purchase first. Among customers
    with equally many, the most weeks with a purchase first.

    The days run from 1 to 364 and the weeks from 1 to 52, so one of them can be put in front
    of the other in one number. Customers who are still level stand in the order of their
    customer number, as in top_tenth.
    """
    weeks = weeks_with_purchase.astype(np.int64)
    recent = 364 - days_since_last.astype(np.int64)
    if rule == MOST_OFTEN:
        return weeks * 1000 + recent
    if rule == MOST_RECENT:
        return recent * 1000 + weeks
    raise ValueError(f"There is no simple rule called {rule}.")
