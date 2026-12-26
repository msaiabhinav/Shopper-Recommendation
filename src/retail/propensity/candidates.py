"""The models that are compared in step 2.2, with every setting.

The owner asked for many kinds of models, so that the best one can be found. This file lists
them. A model in this list is called a candidate. Every candidate is given the same customers
and the same weeks, and is measured the same way (measure.py).

The kinds, from the simplest to the most involved:

    Logistic regression     adds up the inputs, each with a weight, and turns the sum into a
                            chance. The weights are what it learns.
    Polynomial regression   the same, but it is also given the square of each of the 16
                            first features and the product of every two of them. So it can
                            learn that two things matter together, such as "bought recently
                            and often". The answer here is yes or no, so this is a logistic
                            regression with those terms, not a straight line through numbers.
    Decision tree           asks one question after the other, such as "was the last
                            purchase less than 20 days ago?", and ends in a group of
                            customers. The chance is the share of that group that bought.
    Random forest           many decision trees, each grown on other rows drawn by chance and
                            allowed to look at only some inputs at each question. Their
                            answers are averaged.
    Gradient boosting       many small trees, one after the other. Each new tree corrects
                            what the trees before it got wrong. Three libraries build such
                            models: scikit-learn, LightGBM and XGBoost.
    Neural network          layers of units with ReLU and dropout (network.py).
    Blend                   the average of the chances of two or three of the models above.
                            Different kinds of models make different mistakes, so an average
                            can be better than each of them.

A random forest, gradient boosting and a blend are all "ensembles": many models that answer
together.

No setting was tried out on real data before it was written here. Each family has one plain
setting, and LightGBM, XGBoost and the neural network have a second one that learns more
slowly or is larger. The settings are rules of the comparison: they were pushed before
anything was trained (docs/decisions.md, "Step 2.2").
"""

from __future__ import annotations

import warnings
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Protocol

import lightgbm
import numpy as np
import xgboost
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

from retail.propensity.inputs import HOW_MANY_FIRST, INPUTS, Scale, scale_of
from retail.propensity.network import Network, train_network
from retail.propensity.plan import (
    A_BLEND_NEEDS_ONE_MORE_BUYER_IN,
    ROWS_FOR_SLOWER_METHODS,
    SEED,
)

# The machines of GitHub have four processor cores. LightGBM and XGBoost give the same model
# on every run only if they always work with the same number of them.
THREADS = 4
# Scores are worked out for this many rows at a time, so that no step needs much memory.
ROWS_AT_A_TIME = 250_000

# The families of models, and the three kinds they are grouped into for the blends.
LOGISTIC = "Logistic regression"
POLYNOMIAL = "Polynomial regression"
TREE = "Decision tree"
FOREST = "Random forest"
BOOSTING_SKLEARN = "Gradient boosting"
LIGHTGBM = "LightGBM"
XGBOOST = "XGBoost"
NETWORK = "Neural network"
BLEND = "Blend"
SIMPLE_RULE = "Simple rule"
BOOSTING_FAMILIES = (BOOSTING_SKLEARN, LIGHTGBM, XGBOOST)

# What a row of the result table is.
A_MODEL = "A single model"
A_BLEND = "A blend of models"
A_RULE = "A simple rule"


class Model(Protocol):
    """Anything that has learned and can now give every row of inputs a chance to buy."""

    def chance(self, inputs: np.ndarray) -> np.ndarray: ...


def in_pieces(
    chance_of: Callable[[np.ndarray], np.ndarray], inputs: np.ndarray, threads: int = 1
) -> np.ndarray:
    """Work out the chance for all rows, a piece at a time. The pieces keep their order."""
    pieces = [
        inputs[start : start + ROWS_AT_A_TIME] for start in range(0, len(inputs), ROWS_AT_A_TIME)
    ]
    if threads > 1 and len(pieces) > 1:
        with ThreadPoolExecutor(max_workers=threads) as workers:
            answers = list(workers.map(chance_of, pieces))
    else:
        answers = [chance_of(piece) for piece in pieces]
    if not answers:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate([np.asarray(answer, dtype=np.float32) for answer in answers])


# ----------------------------------------------------------------------------------------
# The two regressions
# ----------------------------------------------------------------------------------------


def squares_and_products(scaled: np.ndarray) -> np.ndarray:
    """The square of each of the 16 first features and the product of every two of them.

    That is 16 squares and 120 products of two different features: 136 terms.
    """
    first = scaled[:, :HOW_MANY_FIRST]
    terms = [
        first[:, one] * first[:, other]
        for one in range(HOW_MANY_FIRST)
        for other in range(one, HOW_MANY_FIRST)
    ]
    return np.stack(terms, axis=1)


@dataclass
class Regression:
    """A logistic regression on the scaled inputs, with or without squares and products."""

    scale: Scale
    model: LogisticRegression
    # The average and the typical distance of each square and product, or nothing.
    terms: tuple[np.ndarray, np.ndarray] | None

    def prepared(self, inputs: np.ndarray) -> np.ndarray:
        scaled = self.scale(inputs)
        if self.terms is None:
            return scaled
        average, distance = self.terms
        return np.hstack([scaled, (squares_and_products(scaled) - average) / distance])

    def chance(self, inputs: np.ndarray) -> np.ndarray:
        return in_pieces(lambda piece: self.model.predict_proba(self.prepared(piece))[:, 1], inputs)


def train_regression(inputs: np.ndarray, bought: np.ndarray, with_terms: bool) -> Regression:
    scale = scale_of(inputs)
    terms = None
    if with_terms:
        made = squares_and_products(scale(inputs))
        # Averages of numbers with 4 bytes each are added up with 8 bytes, to lose nothing.
        average = made.mean(axis=0, dtype=np.float64)
        distance = made.std(axis=0, dtype=np.float64)
        distance[distance < 1e-12] = 1.0
        terms = (average.astype(np.float32), distance.astype(np.float32))
        del made
    # The library's own settings for how freely the weights may grow. "newton-cholesky" is
    # its method for many rows and few inputs: it finds the best weights in a few rounds.
    model = LogisticRegression(solver="newton-cholesky", max_iter=100)
    regression = Regression(scale, model, terms)
    with warnings.catch_warnings():
        # If the weights are still moving after 100 rounds, the model is used as it is.
        warnings.simplefilter("ignore", ConvergenceWarning)
        model.fit(regression.prepared(inputs), bought)
    return regression


# ----------------------------------------------------------------------------------------
# Trees, forests and boosting, with scikit-learn
# ----------------------------------------------------------------------------------------


@dataclass
class FromScikitLearn:
    """A model of scikit-learn that takes the inputs as they are."""

    model: object
    threads: int = 1

    def chance(self, inputs: np.ndarray) -> np.ndarray:
        return in_pieces(
            lambda piece: self.model.predict_proba(piece)[:, 1], inputs, threads=self.threads
        )


def train_tree(inputs: np.ndarray, bought: np.ndarray, levels: int) -> FromScikitLearn:
    # A group at the end of the tree holds at least 500 customer-weeks, so that its share of
    # buyers is more than chance.
    model = DecisionTreeClassifier(max_depth=levels, min_samples_leaf=500, random_state=SEED)
    return FromScikitLearn(model.fit(inputs, bought), threads=THREADS)


def train_forest(inputs: np.ndarray, bought: np.ndarray) -> FromScikitLearn:
    model = RandomForestClassifier(
        n_estimators=200,
        # Each tree is grown on a tenth of the rows, drawn by chance.
        max_samples=0.1,
        # At each question a tree may choose among about 7 of the 55 inputs.
        max_features="sqrt",
        min_samples_leaf=100,
        n_jobs=THREADS,
        random_state=SEED,
    )
    model.fit(inputs, bought)
    # For scoring, the rows are split among the processor cores, not the trees. Then the
    # answers of the trees are always added up in the same order.
    model.set_params(n_jobs=1)
    return FromScikitLearn(model, threads=THREADS)


def train_boosting_sklearn(inputs: np.ndarray, bought: np.ndarray) -> FromScikitLearn:
    model = HistGradientBoostingClassifier(
        max_iter=200,
        learning_rate=0.1,
        max_leaf_nodes=31,
        min_samples_leaf=200,
        # Learn for all 200 trees. Stopping early would need rows to be set aside for it.
        early_stopping=False,
        random_state=SEED,
    )
    return FromScikitLearn(model.fit(inputs, bought))


# ----------------------------------------------------------------------------------------
# LightGBM and XGBoost
# ----------------------------------------------------------------------------------------


@dataclass
class FromLightGBM:
    booster: lightgbm.Booster
    # How many of the inputs the model was given, counted from the first.
    how_many_inputs: int

    def chance(self, inputs: np.ndarray) -> np.ndarray:
        def chance_of(piece: np.ndarray) -> np.ndarray:
            given = np.ascontiguousarray(piece[:, : self.how_many_inputs])
            return self.booster.predict(given, num_threads=THREADS)

        return in_pieces(chance_of, inputs)


def train_lightgbm(
    inputs: np.ndarray,
    bought: np.ndarray,
    trees: int,
    leaves: int,
    learning_rate: float,
    share_of_rows: float = 1.0,
    share_of_inputs: float = 1.0,
    how_many_inputs: int = len(INPUTS),
) -> FromLightGBM:
    settings = {
        "objective": "binary",
        "learning_rate": learning_rate,
        "num_leaves": leaves,
        # A leaf holds at least 1000 customer-weeks.
        "min_data_in_leaf": 1000,
        # Each tree may be grown on a share of the rows and of the inputs, drawn by chance.
        "bagging_fraction": share_of_rows,
        "bagging_freq": 1 if share_of_rows < 1 else 0,
        "feature_fraction": share_of_inputs,
        "seed": SEED,
        # The same model on every run.
        "deterministic": True,
        "force_col_wise": True,
        "num_threads": THREADS,
        "verbosity": -1,
    }
    given = np.ascontiguousarray(inputs[:, :how_many_inputs])
    rows = lightgbm.Dataset(given, label=bought, free_raw_data=True)
    booster = lightgbm.train(settings, rows, num_boost_round=trees)
    return FromLightGBM(booster, how_many_inputs)


@dataclass
class FromXGBoost:
    booster: xgboost.Booster

    def chance(self, inputs: np.ndarray) -> np.ndarray:
        return in_pieces(self.booster.inplace_predict, inputs)


def train_xgboost(
    inputs: np.ndarray, bought: np.ndarray, trees: int, **settings: float
) -> FromXGBoost:
    rows = xgboost.QuantileDMatrix(inputs, label=bought, nthread=THREADS)
    booster = xgboost.train(
        {
            "objective": "binary:logistic",
            # "hist" sorts the values of every input into a few hundred bins first. That is
            # what makes it fast on millions of rows.
            "tree_method": "hist",
            "seed": SEED,
            "nthread": THREADS,
            "verbosity": 0,
            **settings,
        },
        rows,
        num_boost_round=trees,
    )
    return FromXGBoost(booster)


# ----------------------------------------------------------------------------------------
# The neural network
# ----------------------------------------------------------------------------------------


@dataclass
class FromNetwork:
    scale: Scale
    network: Network

    def chance(self, inputs: np.ndarray) -> np.ndarray:
        return in_pieces(lambda piece: self.network.chance(self.scale(piece)), inputs)


def train_neural_network(
    inputs: np.ndarray, bought: np.ndarray, hidden: tuple[int, ...], dropout: float
) -> FromNetwork:
    scale = scale_of(inputs)

    def batch_of(chosen: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return scale(inputs[chosen]), bought[chosen].astype(np.float32)

    network = train_network(
        rows=len(inputs),
        batch_of=batch_of,
        inputs=inputs.shape[1],
        hidden=hidden,
        dropout=dropout,
        # Every row is shown three times, 4096 rows at a time.
        passes=3,
        batch_size=4096,
        learning_rate=0.001,
        share_who_bought=float(bought.mean()),
        seed=SEED,
    )
    return FromNetwork(scale, network)


# ----------------------------------------------------------------------------------------
# The list
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Candidate:
    """One model of the comparison."""

    name: str
    family: str
    # Its settings in plain words, for the result table.
    settings: str
    # Given the inputs and the answers of the rows to learn from, it returns the model.
    train: Callable[[np.ndarray, np.ndarray], Model]
    # False for the slower methods, which learn from rows drawn by chance.
    learns_from_every_row: bool = True
    how_many_inputs: int = len(INPUTS)


CANDIDATES: tuple[Candidate, ...] = (
    Candidate(
        "Logistic regression",
        LOGISTIC,
        "55 inputs on one scale",
        lambda inputs, bought: train_regression(inputs, bought, with_terms=False),
        learns_from_every_row=False,
    ),
    Candidate(
        "Polynomial regression",
        POLYNOMIAL,
        "55 inputs, 136 squares and products",
        lambda inputs, bought: train_regression(inputs, bought, with_terms=True),
        learns_from_every_row=False,
    ),
    Candidate(
        "Decision tree, 6 levels",
        TREE,
        "Up to 6 questions in a row",
        lambda inputs, bought: train_tree(inputs, bought, levels=6),
        learns_from_every_row=False,
    ),
    Candidate(
        "Decision tree, 12 levels",
        TREE,
        "Up to 12 questions in a row",
        lambda inputs, bought: train_tree(inputs, bought, levels=12),
        learns_from_every_row=False,
    ),
    Candidate(
        "Random forest",
        FOREST,
        "200 trees, each on a tenth of the rows",
        train_forest,
        learns_from_every_row=False,
    ),
    Candidate(
        "Gradient boosting, scikit-learn",
        BOOSTING_SKLEARN,
        "200 trees of 31 leaves, learning rate 0.1",
        train_boosting_sklearn,
        learns_from_every_row=False,
    ),
    Candidate(
        "LightGBM, first 16 features",
        LIGHTGBM,
        "100 trees of 31 leaves, learning rate 0.1",
        lambda inputs, bought: train_lightgbm(
            inputs, bought, trees=100, leaves=31, learning_rate=0.1, how_many_inputs=HOW_MANY_FIRST
        ),
        how_many_inputs=HOW_MANY_FIRST,
    ),
    Candidate(
        "LightGBM, 100 trees",
        LIGHTGBM,
        "100 trees of 31 leaves, learning rate 0.1",
        lambda inputs, bought: train_lightgbm(
            inputs, bought, trees=100, leaves=31, learning_rate=0.1
        ),
    ),
    Candidate(
        "LightGBM, 500 trees",
        LIGHTGBM,
        "500 trees of 63 leaves, learning rate 0.05",
        lambda inputs, bought: train_lightgbm(
            inputs,
            bought,
            trees=500,
            leaves=63,
            learning_rate=0.05,
            share_of_rows=0.8,
            share_of_inputs=0.8,
        ),
    ),
    Candidate(
        "XGBoost, 100 trees",
        XGBOOST,
        "100 trees of 6 levels, learning rate 0.3",
        lambda inputs, bought: train_xgboost(inputs, bought, trees=100, eta=0.3, max_depth=6),
    ),
    Candidate(
        "XGBoost, 500 trees",
        XGBOOST,
        "500 trees of 6 levels, learning rate 0.05",
        lambda inputs, bought: train_xgboost(
            inputs,
            bought,
            trees=500,
            eta=0.05,
            max_depth=6,
            subsample=0.8,
            colsample_bytree=0.8,
            min_child_weight=100,
        ),
    ),
    Candidate(
        "Neural network, 2 layers",
        NETWORK,
        "64 and 32 units, dropout 0.1",
        lambda inputs, bought: train_neural_network(inputs, bought, hidden=(64, 32), dropout=0.1),
    ),
    Candidate(
        "Neural network, 3 layers",
        NETWORK,
        "256, 128 and 64 units, dropout 0.3",
        lambda inputs, bought: train_neural_network(
            inputs, bought, hidden=(256, 128, 64), dropout=0.3
        ),
    ),
)


@dataclass(frozen=True)
class Blend:
    """The average of the chances of two or three models.

    Each member is the best candidate of some families: the one that found the most buyers in
    the selection weeks. members names those families, one group for each member.
    """

    name: str
    settings: str
    members: tuple[tuple[str, ...], ...]


BLENDS: tuple[Blend, ...] = (
    Blend(
        "Blend: boosting and network",
        "Best boosting model and best network",
        (BOOSTING_FAMILIES, (NETWORK,)),
    ),
    Blend(
        "Blend: three kinds of boosting",
        "scikit-learn, best LightGBM, best XGBoost",
        ((BOOSTING_SKLEARN,), (LIGHTGBM,), (XGBOOST,)),
    ),
    Blend(
        "Blend: boosting, network, forest",
        "Best boosting model, best network, forest",
        (BOOSTING_FAMILIES, (NETWORK,), (FOREST,)),
    ),
)


def rows_to_learn_from(candidate: Candidate, rows: int) -> np.ndarray | None:
    """Which rows a candidate learns from: every row (None), or rows drawn by chance.

    Every slower method gets the very same rows, so none of them is luckier than another.
    """
    if candidate.learns_from_every_row or rows <= ROWS_FOR_SLOWER_METHODS:
        return None
    dice = np.random.default_rng(SEED)
    return np.sort(dice.choice(rows, size=ROWS_FOR_SLOWER_METHODS, replace=False))


def trained(candidate: Candidate, inputs: np.ndarray, bought: np.ndarray) -> tuple[Model, int]:
    """Let a candidate learn. Returns the model and the number of rows it learned from."""
    chosen = rows_to_learn_from(candidate, len(inputs))
    if chosen is not None:
        inputs, bought = inputs[chosen], bought[chosen]
    return candidate.train(inputs, bought), len(inputs)


def members_of(blend: Blend, found: dict[str, int]) -> tuple[Candidate, ...]:
    """The candidates that a blend averages: the best one of each group of families.

    found says how many buyers each candidate found in the top tenth over the selection
    weeks. If two candidates found equally many, the one that comes first in the list wins.
    """
    chosen = []
    for families in blend.members:
        of_these = [candidate for candidate in CANDIDATES if candidate.family in families]
        chosen.append(max(of_these, key=lambda candidate: found[candidate.name]))
    return tuple(chosen)


def blended(chances: Sequence[np.ndarray]) -> np.ndarray:
    """The average of the chances that several models give to the same rows."""
    total = np.zeros(len(chances[0]), dtype=np.float64)
    for chance in chances:
        total += chance
    return (total / len(chances)).astype(np.float32)


def the_best(found: dict[str, int], buyers: int) -> str:
    """The name of the best candidate: the one that found the most buyers in the top tenth.

    found holds every single model and every blend with the buyers it found over the
    selection weeks, and buyers is how many scored customers bought in those weeks. On a tie
    the candidate that comes first in the list wins: the list runs from simple to involved.

    A blend is the best one only if it found at least 0.1 percentage points more of the
    buyers than the best single model. Otherwise the best single model is.
    """
    singles = [candidate.name for candidate in CANDIDATES]
    blends = [blend.name for blend in BLENDS]
    # max returns the first of several that are level, and the lists are in their order.
    best_single = max(singles, key=lambda name: found[name])
    best_blend = max(blends, key=lambda name: found[name])
    # Counted in whole buyers, so that the SQL check can do exactly the same sum.
    if (found[best_blend] - found[best_single]) * A_BLEND_NEEDS_ONE_MORE_BUYER_IN >= buyers:
        return best_blend
    return best_single
