"""A small neural network with ReLU and dropout, written out in NumPy.

A neural network is made of layers of simple units. A unit adds up the numbers it is given,
each multiplied by a weight, and passes the sum on to the next layer. The last unit turns its
sum into a chance between 0 and 1: the chance that the customer buys in the week.

    ReLU      the rule by which a unit passes its sum on: as it is if it is above zero, and
              as zero otherwise. Without such a rule, layers of sums would be no more than
              one large sum, and the network could learn nothing that a logistic regression
              cannot.
    dropout   while the network learns, a share of the units is switched off in every step,
              chosen by chance each time. The network cannot lean on a single unit then, so
              it learns less by heart. For scoring, every unit is on.

How it learns. The network is shown a few thousand customer-weeks at a time, a batch. It
works out a chance for each of them and measures how far the chances are from what happened
(the log loss). Then it works out, for every weight, in which direction a small change would
make that distance smaller, and changes every weight a little in that direction. The method
that decides how large each change is, is called Adam. One pass means that every row was
shown once.

Why it is written out here. The usual library for neural networks, PyTorch, is large, and
its standard package for Linux brings along the software for graphics cards. This project
runs on machines without one. A network of this size needs a hundred lines. Tests compare
the directions it works out with directions measured by trying small changes
(tests/test_propensity_models.py).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np

# The settings of Adam, as its authors proposed them.
SLOW_AVERAGE, SLOWER_AVERAGE, TINY = 0.9, 0.999, 1e-8


def relu(sums: np.ndarray) -> np.ndarray:
    """Pass a sum on as it is if it is above zero, and as zero otherwise."""
    return np.maximum(sums, 0)


def chance_from(sums: np.ndarray) -> np.ndarray:
    """Turn any number into a chance between 0 and 1. 0 becomes one half."""
    # The same curve written in two ways, so that a large number never overflows.
    out = np.empty_like(sums)
    above = sums >= 0
    out[above] = 1 / (1 + np.exp(-sums[above]))
    grown = np.exp(sums[~above])
    out[~above] = grown / (1 + grown)
    return out


@dataclass
class Network:
    """The weights of a network: one table of weights and one row of offsets per layer."""

    weights: list[np.ndarray]
    offsets: list[np.ndarray]

    def sums(self, inputs: np.ndarray) -> np.ndarray:
        """The sum of the last unit for every row. Every unit is on."""
        passed_on = inputs
        for weights, offsets in zip(self.weights[:-1], self.offsets[:-1], strict=True):
            passed_on = relu(passed_on @ weights + offsets)
        return (passed_on @ self.weights[-1] + self.offsets[-1])[:, 0]

    def chance(self, inputs: np.ndarray) -> np.ndarray:
        """The chance to buy for every row of inputs."""
        return chance_from(self.sums(inputs))


def new_network(
    inputs: int,
    hidden: tuple[int, ...],
    share_who_bought: float,
    dice: np.random.Generator,
    kind=np.float32,
) -> Network:
    """A network that has not learned anything yet.

    The weights start as small numbers drawn by chance, larger where a unit has few inputs.
    This way the sums neither die out nor blow up on their way through the layers. The
    offset of the last unit starts where the chance equals the share of customers who buy, so
    the network starts from "everybody is average" and not from "one in two buys".
    """
    sizes = [inputs, *hidden, 1]
    weights = [
        (dice.standard_normal((before, after)) * np.sqrt(2 / before)).astype(kind)
        for before, after in zip(sizes[:-1], sizes[1:], strict=True)
    ]
    offsets = [np.zeros(after, dtype=kind) for after in sizes[1:]]
    offsets[-1][:] = np.log(share_who_bought / (1 - share_who_bought))
    return Network(weights, offsets)


def loss_and_directions(
    network: Network,
    inputs: np.ndarray,
    bought: np.ndarray,
    switched_on: list[np.ndarray] | None = None,
) -> tuple[float, list[np.ndarray], list[np.ndarray]]:
    """The log loss of a batch and, for every weight and offset, how the loss changes with it.

    switched_on holds, for each hidden layer, a table that is 0 where a unit is switched off
    for a row and above 1 where it is on. A unit that is on passes on a little more, so that
    the next layer gets as much in total as it will get when every unit is on.
    """
    # Forwards: from the inputs to the chance. What each layer passed on is kept.
    passed_on = [inputs]
    for layer, (weights, offsets) in enumerate(
        zip(network.weights[:-1], network.offsets[:-1], strict=True)
    ):
        out = relu(passed_on[-1] @ weights + offsets)
        if switched_on is not None:
            out = out * switched_on[layer]
        passed_on.append(out)
    sums = (passed_on[-1] @ network.weights[-1] + network.offsets[-1])[:, 0]
    chance = chance_from(sums)
    # log(1 + e^sum) - bought * sum is the log loss of one row, written so that it cannot
    # overflow.
    loss = float(np.mean(np.logaddexp(0, sums) - bought * sums))

    # Backwards: from the chance to the inputs. "blame" says how the loss changes with the
    # sum of each unit. For the last unit it is simply the chance minus what happened.
    blame = ((chance - bought) / len(bought))[:, None].astype(inputs.dtype)
    for_weights: list[np.ndarray] = [None] * len(network.weights)
    for_offsets: list[np.ndarray] = [None] * len(network.weights)
    for layer in range(len(network.weights) - 1, -1, -1):
        for_weights[layer] = passed_on[layer].T @ blame
        for_offsets[layer] = blame.sum(axis=0)
        if layer > 0:
            blame = blame @ network.weights[layer].T
            # A unit that passed on zero has no part in the result: by ReLU, or switched off.
            blame = blame * (passed_on[layer] > 0)
            if switched_on is not None:
                blame = blame * switched_on[layer - 1]
    return loss, for_weights, for_offsets


def train_network(
    rows: int,
    batch_of: Callable[[np.ndarray], tuple[np.ndarray, np.ndarray]],
    inputs: int,
    hidden: tuple[int, ...],
    dropout: float,
    passes: int,
    batch_size: int,
    learning_rate: float,
    share_who_bought: float,
    seed: int,
) -> Network:
    """Let a new network learn from the rows, a batch at a time.

    batch_of is given the numbers of some rows and returns their inputs, already on the one
    scale, and whether each of them bought. So the rows can stay where they are, and only
    one batch at a time is copied.
    """
    dice = np.random.default_rng(seed)
    network = new_network(inputs, hidden, share_who_bought, dice)
    tables = network.weights + network.offsets
    # Adam keeps two running averages for every weight: of the directions and of their
    # squares. A weight whose direction keeps pointing the same way is changed faster.
    average = [np.zeros_like(table) for table in tables]
    average_of_squares = [np.zeros_like(table) for table in tables]
    keep = 1 - dropout
    step = 0
    for _ in range(passes):
        # Every pass shows the rows in a new order, drawn by chance.
        order = dice.permutation(rows)
        for start in range(0, rows, batch_size):
            # Sorted, the rows of a batch are read from memory front to back, which is faster.
            chosen = np.sort(order[start : start + batch_size])
            x, y = batch_of(chosen)
            switched_on = None
            if dropout > 0:
                switched_on = [
                    (dice.random((len(chosen), units), dtype=np.float32) < keep).astype(np.float32)
                    / np.float32(keep)
                    for units in hidden
                ]
            _, for_weights, for_offsets = loss_and_directions(network, x, y, switched_on)
            step += 1
            # The running averages start at zero. This makes up for that in the first steps.
            rate = learning_rate * np.sqrt(1 - SLOWER_AVERAGE**step) / (1 - SLOW_AVERAGE**step)
            for place, direction in enumerate(for_weights + for_offsets):
                average[place] += (1 - SLOW_AVERAGE) * (direction - average[place])
                average_of_squares[place] += (1 - SLOWER_AVERAGE) * (
                    direction**2 - average_of_squares[place]
                )
                tables[place] -= (
                    rate * average[place] / (np.sqrt(average_of_squares[place]) + TINY)
                ).astype(tables[place].dtype)
    return network
