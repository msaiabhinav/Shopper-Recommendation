"""How the scores of several models become one line of customers, and how a line is measured.

A line is measured exactly as step 2.2 measures one (src/retail/propensity/measure.py): the
score becomes a whole number of millionths, customers with the same score stand in the order
of their customer number, and the top tenth are the first ten of 100 equal parts of the line.
So a count made here and a count of the product are the same kind of count.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import numpy as np
from scipy.stats import rankdata

from experiments.ensembles.members import Stack
from experiments.ensembles.plan import BAG, CASCADE, CHANCES, PLACES, SINGLE, STACK, WEIGHTED, Line
from retail.propensity.candidates import blended
from retail.propensity.measure import area_under_the_curve, in_millionths, log_loss, top_tenth


def places_in_the_line(chance: np.ndarray, starts: np.ndarray) -> np.ndarray:
    """For every customer of every week: the place in the line of the week, from 0 to 1.

    The customers of a week are put in a line by their chance. The one with the highest
    chance gets nearly 1 and the one with the lowest nearly 0, whatever the chances are.
    Customers with the same chance share the average of their places. starts holds the row
    at which each week begins, and one more number: the row after the last week.
    """
    places = np.empty(len(chance), dtype=np.float32)
    for start, end in zip(starts[:-1], starts[1:], strict=True):
        of_week = chance[start:end]
        if len(of_week):
            places[start:end] = (rankdata(of_week) - 0.5) / len(of_week)
    return places


def averaged(line: Line, of_model: dict[str, np.ndarray]) -> np.ndarray:
    """The average of the groups of a line, each group averaged first.

    of_model holds one number per row for each single model: its chances, or its places.
    The averaging is the one of a blend of step 2.2 (candidates.blended).
    """
    of_groups = [blended([of_model[model] for model in group]) for group in line.groups]
    if not line.percent:
        return blended(of_groups)
    total = np.zeros(len(of_groups[0]), dtype=np.float64)
    for share, values in zip(line.percent, of_groups, strict=True):
        total += values.astype(np.float64) * share
    return (total / 100).astype(np.float32)


def the_score(
    line: Line,
    chances: dict[str, np.ndarray],
    places: dict[str, np.ndarray],
    stacks: dict[int, Stack],
    cascades: dict[int, np.ndarray],
) -> np.ndarray:
    """The number that a single model or a combination sorts the customers by, for every row.

    chances and places hold one number per row for each single model. stacks holds the
    stacks by the order of their line, with the weights they have learned. cascades holds
    the chances that each cascade gave, by the order of its line.
    """
    if line.way == SINGLE:
        return chances[line.members[0]]
    if line.way in (CHANCES, WEIGHTED, BAG):
        return averaged(line, chances)
    if line.way == PLACES:
        return averaged(line, places)
    if line.way == STACK:
        return stacks[line.order].chance(chances)
    if line.way == CASCADE:
        return cascades[line.order]
    raise ValueError(f"A line of the kind {line.way} has no score of this sort.")


@dataclass(frozen=True)
class Measured:
    """What one line achieved in one week."""

    line_order: int
    week_start: date
    top_tenth_customers_who_bought: int
    area_under_the_curve: float | None
    # Only for a line whose score is a chance.
    log_loss: float | None
    # The chances of all scored customers added up: the buyers that the line expects.
    sum_of_scores_in_millionths: int | None
    top_tenth_sum_of_scores_in_millionths: int | None


def measured_by_week(
    line: Line,
    score: np.ndarray,
    weeks: tuple[date, ...],
    starts: np.ndarray,
    bought: np.ndarray,
) -> list[Measured]:
    """Measure one line in every week.

    score holds one number per row, and a higher one stands further in front. For a simple
    rule it is the whole number of the rule. For everything else it is a number between 0
    and 1, which becomes a whole number of millionths here.
    """
    rows = []
    for number, week in enumerate(weeks):
        of_week = slice(int(starts[number]), int(starts[number + 1]))
        answers = bought[of_week]
        values = score[of_week]
        whole = values if np.issubdtype(values.dtype, np.integer) else in_millionths(values)
        chosen = top_tenth(whole)
        chance = line.gives_a_chance
        rows.append(
            Measured(
                line_order=line.order,
                week_start=week,
                top_tenth_customers_who_bought=int(answers[chosen].sum()),
                area_under_the_curve=area_under_the_curve(whole, answers),
                log_loss=log_loss(values, answers) if chance else None,
                sum_of_scores_in_millionths=int(whole.sum(dtype=np.int64)) if chance else None,
                top_tenth_sum_of_scores_in_millionths=(
                    int(whole[chosen].sum(dtype=np.int64)) if chance else None
                ),
            )
        )
    return rows
