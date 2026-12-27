"""The single models, the stacks and the cascades. Every number here is made up."""

from __future__ import annotations

import numpy as np
import pytest

from experiments.ensembles import members
from experiments.ensembles.members import (
    CANDIDATE_BY_NAME,
    THE_FOREST,
    another_start,
    as_evidence,
    learn,
    learn_cascade,
    learn_stack,
    with_the_score,
)
from experiments.ensembles.plan import POOL, seed_value
from retail.propensity import candidates
from retail.propensity.candidates import rows_to_learn_from, trained
from retail.propensity.inputs import INPUTS
from retail.propensity.measure import area_under_the_curve, in_millionths
from retail.propensity.plan import SEED

# Enough made-up rows for every model to grow a few trees or take a few steps.
ROWS = 20_000


@pytest.fixture(scope="module")
def made_up() -> tuple[np.ndarray, np.ndarray]:
    """Rows of 55 made-up inputs. Who "bought" leans on the first two of them."""
    dice = np.random.default_rng(20261227)
    inputs = dice.integers(0, 40, size=(ROWS, len(INPUTS))).astype(np.float32)
    lean = (inputs[:, 0] + inputs[:, 1]) / 80
    bought = (dice.random(ROWS) < 0.1 + 0.6 * lean).astype(np.uint8)
    return inputs, bought


def test_another_start_changes_the_seed_of_step_2_2_and_puts_it_back():
    assert candidates.SEED == SEED
    with another_start(1):
        assert candidates.SEED == SEED
    with another_start(3):
        assert candidates.SEED == seed_value(3) == SEED + 2
    assert candidates.SEED == SEED
    # Also when something goes wrong inside.
    with pytest.raises(RuntimeError), another_start(4):
        raise RuntimeError("stopped half way")
    assert candidates.SEED == SEED


@pytest.mark.parametrize("code", ["N3", "XG", "LG", "RF", "LR"])
def test_a_model_of_the_pool_is_the_candidate_of_step_2_2(made_up, code):
    inputs, bought = made_up
    name = {member.code: member.candidate for member in POOL}[code]
    here, learned_from = learn(code, inputs, bought)
    there, _ = trained(CANDIDATE_BY_NAME[name], inputs, bought)
    assert here.chance(inputs).tolist() == there.chance(inputs).tolist()
    assert learned_from == len(inputs)


@pytest.mark.parametrize("code", ["N3", "XG"])
def test_another_start_gives_another_model_and_the_same_one_each_time(made_up, code):
    inputs, bought = made_up
    first = learn(code, inputs, bought)[0].chance(inputs)
    second = learn(f"{code}.2", inputs, bought)[0].chance(inputs)
    again = learn(f"{code}.2", inputs, bought)[0].chance(inputs)
    assert second.tolist() == again.tolist()
    assert second.tolist() != first.tolist()
    # Both have learned from the same rows, so both tell buyers from the others better
    # than a coin does.
    for chance in (first, second):
        assert area_under_the_curve(in_millionths(chance), bought) > 0.52
    assert candidates.SEED == SEED


@pytest.mark.parametrize("model", ["RF.2", "LR.2", "GB.3", "ET.2"])
def test_a_slower_method_has_one_start_only(made_up, model):
    inputs, bought = made_up
    with pytest.raises(ValueError, match="one random start only"):
        learn(model, inputs, bought)
    assert candidates.SEED == SEED


def test_extra_trees_learns_from_the_rows_of_the_forest(made_up, monkeypatch):
    inputs, bought = made_up
    model, learned_from = learn("ET", inputs, bought)
    chance = model.chance(inputs)
    assert learned_from == len(inputs)
    assert chance.shape == (len(inputs),) and 0 <= chance.min() <= chance.max() <= 1
    assert learn("ET", inputs, bought)[0].chance(inputs).tolist() == chance.tolist()
    # It tells buyers from the others better than a coin.
    assert area_under_the_curve(in_millionths(chance), bought) > 0.6

    # With more rows than a slower method takes, it gets the very rows of the forest.
    monkeypatch.setattr(candidates, "ROWS_FOR_SLOWER_METHODS", 5_000)
    chosen = rows_to_learn_from(THE_FOREST, len(inputs))
    assert len(chosen) == 5_000
    few, learned_from = learn("ET", inputs, bought)
    assert learned_from == 5_000
    expected = members.train_extra_trees(inputs[chosen], bought[chosen])
    assert few.chance(inputs).tolist() == expected.chance(inputs).tolist()
    assert few.chance(inputs).tolist() != chance.tolist()


def test_a_stack_gives_a_score_that_is_right_a_weight_of_one():
    dice = np.random.default_rng(1)
    chance = dice.uniform(0.02, 0.6, size=200_000)
    bought = (dice.random(200_000) < chance).astype(np.uint8)
    stack = learn_stack(("N3",), {"N3": chance.astype(np.float32)}, bought)
    # The chances are exactly right, so there is nothing to correct.
    assert stack.weights == pytest.approx((1.0,), abs=0.03)
    assert stack.starting_point == pytest.approx(0.0, abs=0.05)
    again = stack.chance({"N3": chance.astype(np.float32)})
    assert again.dtype == np.float32
    assert again.tolist() == pytest.approx(chance.tolist(), abs=0.02)


def test_a_stack_leans_on_the_model_that_knows_more():
    dice = np.random.default_rng(2)
    truth = dice.uniform(0.02, 0.6, size=100_000)
    bought = (dice.random(100_000) < truth).astype(np.uint8)
    chances = {
        # One model knows the chance. The other one guesses.
        "XG": truth.astype(np.float32),
        "LR": dice.uniform(0.02, 0.6, size=100_000).astype(np.float32),
    }
    stack = learn_stack(("LR", "XG"), chances, bought)
    assert stack.members == ("LR", "XG")
    guessing, knowing = stack.weights
    assert knowing > 0.9 and abs(guessing) < 0.05
    # A chance of exactly 0 or 1 does not break it.
    edges = {"LR": np.array([0.0, 1.0], dtype=np.float32), "XG": np.array([1.0, 0.0], np.float32)}
    assert np.isfinite(stack.chance(edges)).all()
    assert as_evidence(np.array([0.5], dtype=np.float32)).tolist() == [0.0]
    assert np.isfinite(as_evidence(np.array([0.0, 1.0], dtype=np.float32))).all()


def test_the_score_of_another_model_becomes_one_more_input(made_up):
    inputs, _ = made_up
    chance = np.linspace(0, 1, len(inputs)).astype(np.float32)
    wider = with_the_score(inputs, chance)
    assert wider.shape == (len(inputs), len(INPUTS) + 1)
    assert wider.dtype == np.float32
    assert wider[:, :-1].tolist() == inputs.tolist()
    assert wider[:, -1].tolist() == in_millionths(chance).tolist()
    assert wider[0, -1] == 0 and wider[-1, -1] == 1_000_000


@pytest.mark.parametrize("second", ["N3", "XG"])
def test_the_second_model_of_a_cascade_learns_from_the_score_it_is_given(second):
    dice = np.random.default_rng(4)
    # The inputs say nothing about who bought. Only the score of the first model does.
    # The network takes one step for every 4096 rows, so it needs more rows to learn.
    rows = 120_000 if second == "N3" else 20_000
    inputs = dice.integers(0, 40, size=(rows, len(INPUTS))).astype(np.float32)
    hidden = dice.uniform(0.02, 0.9, size=rows)
    bought = (dice.random(rows) < hidden).astype(np.uint8)
    first = "XG" if second == "N3" else "N3"
    cascade = learn_cascade(first, second, inputs, hidden.astype(np.float32), bought)
    assert (cascade.first, cascade.second) == (first, second)
    with_the_hint = cascade.chance(inputs, hidden.astype(np.float32))
    half = rows // 2
    alone = learn(second, inputs[:half], bought[:half])[0].chance(inputs[half:])
    assert area_under_the_curve(in_millionths(with_the_hint), bought) > 0.75
    assert area_under_the_curve(in_millionths(alone), bought[half:]) < 0.55
    # Another score for the same rows gives other chances.
    turned = cascade.chance(inputs, (1 - hidden).astype(np.float32))
    assert np.corrcoef(with_the_hint, turned)[0, 1] < 0


def test_only_the_network_and_xgboost_can_be_the_second_model(made_up):
    inputs, bought = made_up
    chance = np.full(len(inputs), 0.2, dtype=np.float32)
    with pytest.raises(ValueError, match="one more input"):
        learn_cascade("N3", "LG", inputs, chance, bought)
