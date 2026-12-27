"""The single models of the experiment, the stacks and the cascades: how each one learns.

Seven of the eight models of the pool are candidates of step 2.2. They learn here through
the very code of step 2.2 (src/retail/propensity/candidates.py), with every setting they have
there. None of that code is copied or changed, so "XGBoost, 500 trees" in this experiment is
the same model as in the comparison of the product.

Three things are new here:

    Extra trees   one more kind of tree ensemble, with the settings of the random forest
    a stack       a small logistic regression that weighs the scores of several models
    a cascade     a model of step 2.2 that is given the score of another model as one more
                  input

No setting of them was tried out on real data before it was written here.
"""

from __future__ import annotations

import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression

from experiments.ensembles.plan import BOOSTING, BY_CODE, NETWORK, code_and_seed, seed_value
from retail.propensity import candidates
from retail.propensity.candidates import (
    CANDIDATES,
    THREADS,
    FromScikitLearn,
    Model,
    rows_to_learn_from,
    trained,
)
from retail.propensity.measure import in_millionths

CANDIDATE_BY_NAME = {candidate.name: candidate for candidate in CANDIDATES}
# Extra trees learns from the very rows that the random forest learns from.
THE_FOREST = CANDIDATE_BY_NAME["Random forest"]


@contextmanager
def another_start(number: int) -> Iterator[None]:
    """Let the code of step 2.2 draw from another random start for a while.

    Every model of step 2.2 takes what it draws by chance from one number, SEED, and its code
    reads that number each time a model learns. Inside this block the number is another one.
    Start 1 is the number of step 2.2 itself, so nothing changes for it. The number is put
    back at the end, whatever happens in between.
    """
    before = candidates.SEED
    candidates.SEED = seed_value(number)
    try:
        yield
    finally:
        candidates.SEED = before


def train_extra_trees(inputs: np.ndarray, bought: np.ndarray) -> FromScikitLearn:
    """Extra trees, with the settings of the random forest of step 2.2.

    A random forest looks for the best value to ask about at each question of a tree. Extra
    trees draws that value by chance, so its trees differ more from each other.
    """
    model = ExtraTreesClassifier(
        n_estimators=200,
        # Each tree is grown on a tenth of the rows, drawn by chance, as in the forest.
        bootstrap=True,
        max_samples=0.1,
        max_features="sqrt",
        min_samples_leaf=100,
        n_jobs=THREADS,
        random_state=candidates.SEED,
    )
    model.fit(inputs, bought)
    # As for the forest: for scoring, the rows are split among the processor cores, not the
    # trees, so the answers of the trees are always added up in the same order.
    model.set_params(n_jobs=1)
    return FromScikitLearn(model, threads=THREADS)


def learn(model: str, inputs: np.ndarray, bought: np.ndarray) -> tuple[Model, int]:
    """Let one single model learn. Returns the model and the number of rows it learned from.

    model is a code of the pool, such as "XG", or a code with a random start, such as "XG.2".
    """
    code, start = code_and_seed(model)
    member = BY_CODE[code]
    if member.candidate is None:
        if start != 1:
            raise ValueError("Extra trees has one random start only.")
        chosen = rows_to_learn_from(THE_FOREST, len(inputs))
        if chosen is not None:
            inputs, bought = inputs[chosen], bought[chosen]
        return train_extra_trees(inputs, bought), len(inputs)
    candidate = CANDIDATE_BY_NAME[member.candidate]
    if start != 1 and not candidate.learns_from_every_row:
        # The rows that a slower method learns from are drawn from the same number. Another
        # start would give it other rows, and that is not what a start means here.
        raise ValueError(f"{member.name} has one random start only.")
    with another_start(start):
        return trained(candidate, inputs, bought)


# ----------------------------------------------------------------------------------------
# A stack
# ----------------------------------------------------------------------------------------


def as_evidence(chance: np.ndarray) -> np.ndarray:
    """A chance as the number that a logistic regression adds up: the logarithm of its odds.

    A chance of exactly 0 or 1 has no such number, so it is moved a millionth inwards.
    """
    inside = np.clip(chance.astype(np.float64), 1e-6, 1 - 1e-6)
    return np.log(inside) - np.log1p(-inside)


@dataclass
class Stack:
    """A logistic regression on the scores of several models."""

    members: tuple[str, ...]
    regression: LogisticRegression

    def chance(self, chances: dict[str, np.ndarray]) -> np.ndarray:
        given = np.column_stack([as_evidence(chances[member]) for member in self.members])
        return self.regression.predict_proba(given)[:, 1].astype(np.float32)

    @property
    def starting_point(self) -> float:
        """What the regression adds before it looks at any model."""
        return float(self.regression.intercept_[0])

    @property
    def weights(self) -> tuple[float, ...]:
        """The weight of each model, in the order of members."""
        return tuple(float(weight) for weight in self.regression.coef_[0])


def learn_stack(
    members: tuple[str, ...], chances: dict[str, np.ndarray], bought: np.ndarray
) -> Stack:
    """Learn how much weight the score of each model gets.

    chances holds, for each model, the chances it gave to rows it had not learned from: the
    practice weeks. bought says who of them bought.
    """
    given = np.column_stack([as_evidence(chances[member]) for member in members])
    # The same method and settings as the logistic regression of step 2.2.
    regression = LogisticRegression(solver="newton-cholesky", max_iter=100)
    with warnings.catch_warnings():
        # If the weights are still moving after 100 rounds, the stack is used as it is.
        warnings.simplefilter("ignore", ConvergenceWarning)
        regression.fit(given, bought)
    return Stack(tuple(members), regression)


# ----------------------------------------------------------------------------------------
# A cascade
# ----------------------------------------------------------------------------------------


def with_the_score(inputs: np.ndarray, chance: np.ndarray) -> np.ndarray:
    """The inputs of every row and, as one more input, the score another model gave the row.

    The score is the chance in whole millionths, as measure.py writes a score. Like every
    other input it is a number from 0 upwards, which the scale of the network needs.
    """
    wider = np.empty((len(inputs), inputs.shape[1] + 1), dtype=np.float32)
    wider[:, :-1] = inputs
    wider[:, -1] = in_millionths(chance)
    return wider


@dataclass
class Cascade:
    """A model that was given the score of another model as one more input."""

    first: str
    second: str
    model: Model

    def chance(self, inputs: np.ndarray, chance_of_first: np.ndarray) -> np.ndarray:
        return self.model.chance(with_the_score(inputs, chance_of_first))


def learn_cascade(
    first: str, second: str, inputs: np.ndarray, chance_of_first: np.ndarray, bought: np.ndarray
) -> Cascade:
    """Let the second model learn from rows that carry the score of the first one.

    chance_of_first has to come from a model that had not learned from these rows.
    Otherwise the second model would learn to trust a score more than it deserves.
    """
    if second not in (NETWORK, BOOSTING):
        raise ValueError("Only the network and XGBoost take one more input as they are.")
    candidate = CANDIDATE_BY_NAME[BY_CODE[second].candidate]
    model = candidate.train(with_the_score(inputs, chance_of_first), bought)
    return Cascade(first, second, model)
