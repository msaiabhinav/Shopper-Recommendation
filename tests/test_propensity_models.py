"""The parts of the comparison of step 2.2: the inputs, the measure, the network, the models.

Every number in this file is made up. Nothing here is a customer, a purchase or a result. The
tests answer these questions before a model is trained on real data:

1. Are the 55 inputs of a model worked out correctly from the 30 features? The tricks with
   binary digits are compared with the same figures counted one digit at a time.
2. Does Python cut a line of customers exactly as the SQL of the result tables does, also
   when many customers have the same score?
3. Does the neural network work out its directions correctly? They are compared with
   directions measured by trying small changes. Does it learn, and is every unit on when it
   scores?
4. Does every model of the list learn something, and the same thing on a second run?
5. Does the rule that names the best model do what the decisions page says?

tests/test_propensity_job.py tests the job that puts these parts together.
"""

from __future__ import annotations

import random

import duckdb
import numpy as np
import pyarrow
import pytest
import yaml
from local_bench import DBT_PROJECT

from retail.propensity import candidates as models
from retail.propensity import inputs as features
from retail.propensity import measure, network
from retail.propensity.candidates import BLENDS, CANDIDATES, Blend, the_best
from retail.propensity.inputs import INPUT_NAMES, INPUTS, SQL_FEATURES, model_inputs
from retail.propensity.measure import MOST_OFTEN, MOST_RECENT, SIMPLE_RULES
from retail.reports.answers import PLAIN_LABEL

# ----------------------------------------------------------------------------------------
# The inputs
# ----------------------------------------------------------------------------------------


def test_the_features_of_the_list_are_the_columns_of_the_view():
    described = yaml.safe_load((DBT_PROJECT / "models/marts/marts.yml").read_text(encoding="utf-8"))
    view = next(model for model in described["models"] if model["name"] == "features_customer_week")
    columns = [column["name"] for column in view["columns"]]
    assert columns[:2] == ["customer_key", "week_start"]
    assert tuple(columns[2:]) == SQL_FEATURES
    assert len(features.FIRST_FEATURES) == 16 and len(features.MORE_FEATURES) == 14


def test_a_model_gets_55_inputs_in_eight_groups():
    assert len(INPUTS) == 55 and len(set(INPUT_NAMES)) == 55
    by_source = [one.source for one in INPUTS]
    assert by_source.count(features.STEP_2_1) == 16
    assert by_source.count(features.STEP_2_2) == 13
    assert by_source.count(features.WORKED_OUT) == 26
    # The 16 features of step 2.1 come first, in the order of the view. The spend is in price
    # units, so its name loses the word for the billionths.
    assert INPUT_NAMES[:16] == tuple(features.spend_name(name) for name in features.FIRST_FEATURES)
    assert features.HOW_MANY_FIRST == 16
    # The digits of the weeks are not an input themselves. The rhythm is read from them.
    assert features.BITS not in INPUT_NAMES
    assert {one.group for one in INPUTS} == set(features.GROUPS)
    assert all(one.says and len(one.says) < 90 for one in INPUTS)
    assert all(PLAIN_LABEL.fullmatch(title) for title in features.GROUPS.values())


def test_no_input_is_one_that_was_ruled_out():
    """docs/decisions.md: no reduced prices, nothing from the customer file, not the time of
    the year, and not which products were bought.

    How many different products a customer bought is an input. Which ones they were is not:
    no input names a kind of product.
    """
    ruled_out = {
        "reduced",
        "markdown",
        "discount",
        "age",
        "club",
        "news",
        "postal",
        "month",
        "season",
        "calendar",
        "garment",
        "colour",
        "group",
        "index",
        "department",
    }
    for name in INPUT_NAMES:
        assert not ruled_out & set(name.split("_")), name


def digit_by_digit(bits: int) -> dict[str, int]:
    """The rhythm of a customer, read from the binary digits one at a time.

    Week 1 is the week before the cut-off date. It is the lowest digit.
    """
    weeks = [week for week in range(1, 53) if (bits >> (week - 1)) & 1]
    second_last = weeks[1] if len(weeks) > 1 else 53
    current_run = 0
    while current_run + 1 in weeks:
        current_run += 1
    longest_run, run = 0, 0
    for week in range(1, 53):
        run = run + 1 if week in weeks else 0
        longest_run = max(longest_run, run)
    breaks = [later - earlier - 1 for earlier, later in zip(weeks, weeks[1:], strict=False)]
    return {
        "weeks_since_second_last_purchase_week": second_last,
        "current_run_of_weeks": current_run,
        "weeks_with_purchase_last_2": sum(1 for week in weeks if week <= 2),
        "weeks_with_purchase_last_8": sum(1 for week in weeks if week <= 8),
        "longest_run_of_weeks": longest_run,
        "gap_between_last_two_purchase_weeks": second_last - weeks[0],
        "longest_break_in_weeks": max(breaks, default=0),
        "bought_in_the_same_week_a_year_ago": int(52 in weeks),
        "weeks_with_purchase_in_the_quarter_a_year_ago": sum(1 for week in weeks if week >= 40),
    }


def made_up_digits() -> list[int]:
    dice = random.Random(20261226)
    digits = [1, 2, 3, 2**51, 2**52 - 1, 2**51 + 1, 0b1010101, 2**39, 2**40, 0b11 << 50]
    # Customers who buy in few weeks, in about half of them, and in nearly all.
    for chance in (0.03, 0.2, 0.5, 0.9):
        for _ in range(300):
            bits = sum(2**place for place in range(52) if dice.random() < chance)
            digits.append(bits or 1)
    return digits


def test_the_rhythm_is_read_correctly_from_the_binary_digits():
    digits = made_up_digits()
    found = features.rhythm_from_bits(np.array(digits, dtype=np.int64))
    for place, bits in enumerate(digits):
        expected = digit_by_digit(bits)
        assert {name: int(values[place]) for name, values in found.items()} == expected, bits
    # The helpers on their own: the first and the last week with a purchase.
    as_array = np.array(digits, dtype=np.int64)
    assert features.week_of_lowest_digit(as_array).tolist() == [
        min(week for week in range(1, 53) if (bits >> (week - 1)) & 1) for bits in digits
    ]
    assert features.week_of_highest_digit(as_array).tolist() == [
        max(week for week in range(1, 53) if (bits >> (week - 1)) & 1) for bits in digits
    ]
    assert features.how_many_digits_are_1(as_array).tolist() == [
        bin(bits).count("1") for bits in digits
    ]


@pytest.mark.parametrize("digits", [[0], [2**52], [-1]])
def test_digits_outside_the_52_weeks_are_refused(digits):
    with pytest.raises(ValueError, match="1 to 52 binary digits"):
        features.rhythm_from_bits(np.array(digits, dtype=np.int64))


# Two made-up customer-weeks, written out by hand. The first bought in the weeks 2, 9, 20 and
# 30 before the cut-off date, the second only once, 52 weeks before it.
BY_HAND = {
    "days_since_last_purchase": [10, 360],
    "weeks_since_first_purchase": [30, 52],
    "weeks_with_purchase_last_4": [1, 0],
    "shopping_days_last_4": [1, 0],
    "pieces_last_4": [2, 0],
    "spend_in_billionths_last_4": [50_000_000, 0],
    "weeks_with_purchase_last_13": [2, 0],
    "shopping_days_last_13": [3, 0],
    "pieces_last_13": [5, 0],
    "spend_in_billionths_last_13": [125_000_000, 0],
    "weeks_with_purchase_last_52": [4, 1],
    "shopping_days_last_52": [5, 1],
    "pieces_last_52": [10, 3],
    "spend_in_billionths_last_52": [250_000_000, 60_000_000],
    "pieces_channel_2_last_52": [4, 0],
    "weeks_with_purchase_a_year_ago": [0, 1],
    "weeks_with_purchase_last_26": [3, 0],
    "shopping_days_last_26": [4, 0],
    "pieces_last_26": [8, 0],
    "spend_in_billionths_last_26": [200_000_000, 0],
    "pieces_channel_2_last_4": [1, 0],
    "pieces_channel_2_last_13": [2, 0],
    "weeks_with_channel_1_last_52": [3, 1],
    "weeks_with_channel_2_last_52": [2, 0],
    "different_articles_by_week_last_52": [8, 2],
    "most_pieces_in_a_week_last_52": [4, 3],
    "pieces_in_last_purchase_week": [2, 3],
    "spend_in_billionths_in_last_purchase_week": [50_000_000, 60_000_000],
    "pieces_channel_2_in_last_purchase_week": [1, 0],
    "purchase_weeks_as_bits": [2**1 + 2**8 + 2**19 + 2**29, 2**51],
}
WORKED_OUT_BY_HAND = {
    "weeks_since_second_last_purchase_week": [9, 53],
    "current_run_of_weeks": [0, 0],
    "weeks_with_purchase_last_2": [1, 0],
    "weeks_with_purchase_last_8": [1, 0],
    "longest_run_of_weeks": [1, 1],
    "gap_between_last_two_purchase_weeks": [7, 1],
    # Between the weeks 9 and 20 lie ten weeks without a purchase.
    "longest_break_in_weeks": [10, 0],
    "typical_wait_in_weeks": [13, 52],
    "waited_against_typical_wait": [10 * 4 / 364, 360 / 364],
    "waited_against_last_gap": [10 / 49, 360 / 7],
    "share_of_purchase_weeks_in_last_4": [0.25, 0],
    "share_of_purchase_weeks_in_last_13": [0.5, 0],
    "share_of_pieces_in_last_13": [0.5, 0],
    "share_of_spend_in_last_13": [0.5, 0],
    "pieces_per_shopping_day": [2, 3],
    "spend_per_piece": [0.025, 0.02],
    "spend_per_shopping_day": [0.05, 0.06],
    "shopping_days_per_purchase_week": [1.25, 1],
    "pieces_per_different_product": [1.25, 1.5],
    "share_of_pieces_in_largest_week": [0.4, 1],
    "spend_per_piece_in_last_purchase_week": [0.025, 0.02],
    "share_of_pieces_through_channel_2": [0.4, 0],
    "share_through_channel_2_in_last_purchase_week": [0.5, 0],
    "uses_both_channels": [1, 0],
    "bought_in_the_same_week_a_year_ago": [0, 1],
    "weeks_with_purchase_in_the_quarter_a_year_ago": [0, 1],
}


def test_the_inputs_of_two_customer_weeks_written_out_by_hand():
    assert tuple(BY_HAND) == SQL_FEATURES
    matrix = model_inputs({name: np.array(values) for name, values in BY_HAND.items()})
    assert matrix.shape == (2, 55) and matrix.dtype == np.float32
    assert np.isfinite(matrix).all()
    expected = dict(WORKED_OUT_BY_HAND)
    for name, values in BY_HAND.items():
        if name == features.BITS:
            continue
        # A feature is passed on as it is. Only the spend changes: from billionths to units.
        in_units = [value / 1e9 for value in values] if "billionths" in name else values
        expected[features.spend_name(name)] = in_units
    assert set(expected) == set(INPUT_NAMES)
    for name, values in expected.items():
        assert matrix[:, features.place_of(name)] == pytest.approx(values, rel=1e-6), name


def made_up_matrix(rows: int, seed: int = 7) -> np.ndarray:
    """Whole numbers of very different sizes, as counts and spends are. Nothing real."""
    dice = np.random.default_rng(seed)
    sizes = dice.choice([3.0, 40.0, 500.0], size=len(INPUTS))
    return dice.gamma(1.5, sizes, size=(rows, len(INPUTS))).round().astype(np.float32)


def test_one_scale_for_all_inputs():
    matrix = made_up_matrix(5000)
    matrix[:, 3] = 4.0  # an input that is the same in every row
    scale = features.scale_of(matrix)
    scaled = scale(matrix)
    assert scaled.dtype == np.float32
    assert scaled.mean(axis=0) == pytest.approx(np.zeros(55), abs=1e-3)
    usual = np.ones(55)
    usual[3] = 0.0
    assert scaled.std(axis=0) == pytest.approx(usual, abs=1e-3)
    # Measured a few rows at a time, the scale is the same.
    in_pieces = features.scale_of(matrix, rows_at_a_time=777)
    assert in_pieces.average == pytest.approx(scale.average, rel=1e-5)
    assert in_pieces.distance == pytest.approx(scale.distance, rel=1e-5)


# ----------------------------------------------------------------------------------------
# The measure
# ----------------------------------------------------------------------------------------


def top_tenth_in_sql(order_by: str, **columns: np.ndarray) -> set[int]:
    """The customers in the first ten of 100 parts of a line, as the result tables cut it."""
    line = pyarrow.table({name: pyarrow.array(values) for name, values in columns.items()})
    with duckdb.connect() as bench:
        bench.register("line", line)
        found = bench.execute(
            "select customer_key from (select customer_key, ntile(100) over "
            f"(order by {order_by}) as part from line) where part <= 10"
        ).fetchall()
    return {key for (key,) in found}


@pytest.mark.parametrize("customers", [1, 9, 10, 57, 100, 101, 250, 1003])
def test_python_and_sql_put_the_same_customers_in_the_top_tenth(customers):
    dice = np.random.default_rng(customers)
    # The customers come in the order of their numbers. Many of them share a score.
    customer_key = np.cumsum(dice.integers(1, 5, size=customers))
    score = dice.integers(0, 30, size=customers).astype(np.int32)
    in_python = set(customer_key[measure.top_tenth(score)].tolist())
    assert in_python == top_tenth_in_sql(
        "score desc, customer_key", customer_key=customer_key, score=score
    )
    assert len(in_python) == measure.customers_in_top_tenth(customers)


@pytest.mark.parametrize("customers", [57, 250, 1003])
def test_the_simple_rules_sort_as_their_sql_does(customers):
    dice = np.random.default_rng(customers)
    customer_key = np.cumsum(dice.integers(1, 5, size=customers))
    weeks = dice.integers(1, 53, size=customers)
    days = dice.integers(1, 365, size=customers)
    columns = {"customer_key": customer_key, "weeks": weeks, "days": days}
    often = measure.rule_score(MOST_OFTEN, weeks, days)
    assert set(customer_key[measure.top_tenth(often)].tolist()) == top_tenth_in_sql(
        "weeks desc, days, customer_key", **columns
    )
    recent = measure.rule_score(MOST_RECENT, weeks, days)
    assert set(customer_key[measure.top_tenth(recent)].tolist()) == top_tenth_in_sql(
        "days, weeks desc, customer_key", **columns
    )
    with pytest.raises(ValueError, match="no simple rule"):
        measure.rule_score("Bought most cheaply", weeks, days)
    assert SIMPLE_RULES == (MOST_OFTEN, MOST_RECENT)


def test_a_chance_becomes_a_whole_number_of_millionths():
    chance = np.array([0.0, 0.25, 0.1234564, 0.9999996, 1.0, 1.5, -0.2], dtype=np.float32)
    assert measure.in_millionths(chance).tolist() == [
        0,
        250000,
        123456,
        1000000,
        1000000,
        1000000,
        0,
    ]
    assert measure.in_millionths(chance).dtype == np.int32


def pairs_put_right(score: list[int], bought: list[int]) -> float:
    """AUC counted pair by pair: one who bought against one who did not."""
    right, pairs = 0.0, 0
    for one, did_buy in zip(score, bought, strict=True):
        for other, other_bought in zip(score, bought, strict=True):
            if did_buy and not other_bought:
                pairs += 1
                right += 1.0 if one > other else 0.5 if one == other else 0.0
    return right / pairs


def test_the_area_under_the_curve_counts_pairs():
    dice = np.random.default_rng(11)
    score = dice.integers(0, 12, size=80)
    bought = (dice.random(80) < 0.3).astype(np.uint8)
    assert measure.area_under_the_curve(score, bought) == pytest.approx(
        pairs_put_right(score.tolist(), bought.tolist())
    )
    perfect = np.array([1, 2, 3, 4])
    assert measure.area_under_the_curve(perfect, np.array([0, 0, 1, 1])) == 1.0
    assert measure.area_under_the_curve(perfect, np.array([1, 1, 0, 0])) == 0.0
    assert measure.area_under_the_curve(np.array([5, 5, 5, 5]), np.array([0, 1, 0, 1])) == 0.5
    # With nobody who bought, or nobody who did not, there is no pair to compare.
    assert measure.area_under_the_curve(perfect, np.zeros(4)) is None
    assert measure.area_under_the_curve(perfect, np.ones(4)) is None


def test_the_log_loss_punishes_a_confident_wrong_score():
    chance = np.array([0.9, 0.2, 0.5])
    bought = np.array([1, 0, 1])
    by_hand = -(np.log(0.9) + np.log(0.8) + np.log(0.5)) / 3
    assert measure.log_loss(chance, bought) == pytest.approx(by_hand)
    # A chance of exactly 0 for somebody who bought counts as one in a million, not as never.
    assert measure.log_loss(np.array([0.0]), np.array([1])) == pytest.approx(-np.log(1e-6))
    assert measure.log_loss(np.array([0.5]), np.array([1])) < measure.log_loss(
        np.array([0.1]), np.array([1])
    )


def test_one_week_is_measured():
    # 200 customers, so the top tenth holds the 20 with the highest scores: 180 to 199. Two
    # of the three who bought are among them.
    score = np.arange(200, dtype=np.int32)
    bought = np.zeros(200, dtype=np.uint8)
    bought[[199, 180, 179]] = 1
    result = measure.measured(score, bought, chance=score / 200)
    assert result.scored_customers == 200
    assert result.scored_customers_who_bought == 3
    assert result.customers_in_top_tenth == 20
    assert result.top_tenth_customers_who_bought == 2
    assert 0 < result.area_under_the_curve < 1 and result.log_loss > 0
    # A simple rule gives an order and no chance, so it has no log loss.
    assert measure.measured(score, bought).log_loss is None


# ----------------------------------------------------------------------------------------
# The neural network
# ----------------------------------------------------------------------------------------


def a_small_network(dice: np.random.Generator) -> network.Network:
    """Two hidden layers, with numbers of 8 bytes so that small changes can be measured."""
    net = network.new_network(5, (4, 3), 0.3, dice, kind=np.float64)
    # A new network has offsets of exactly zero. A unit whose inputs are all switched off
    # then sums up to exactly zero, the one point where ReLU has a kink and a small change
    # cannot measure a direction. So the offsets are moved a little away from zero.
    for offsets in net.offsets:
        offsets += dice.standard_normal(offsets.shape) * 0.1
    return net


@pytest.mark.parametrize("with_dropout", [False, True])
def test_the_directions_equal_those_measured_by_small_changes(with_dropout):
    dice = np.random.default_rng(3)
    net = a_small_network(dice)
    rows = dice.standard_normal((12, 5))
    bought = (dice.random(12) < 0.4).astype(np.float64)
    switched_on = None
    if with_dropout:
        # Half of the units are off for each row. Those that are on pass on twice as much.
        switched_on = [(dice.random((12, units)) < 0.5) * 2.0 for units in (4, 3)]
    _, for_weights, for_offsets = network.loss_and_directions(net, rows, bought, switched_on)

    step = 1e-6
    tables = net.weights + net.offsets
    worked_out = for_weights + for_offsets
    for table, directions in zip(tables, worked_out, strict=True):
        assert directions.shape == table.shape
        for place in np.ndindex(table.shape):
            kept = table[place]
            table[place] = kept + step
            above, _, _ = network.loss_and_directions(net, rows, bought, switched_on)
            table[place] = kept - step
            below, _, _ = network.loss_and_directions(net, rows, bought, switched_on)
            table[place] = kept
            assert directions[place] == pytest.approx((above - below) / (2 * step), abs=1e-7)


def test_a_new_network_starts_from_the_share_who_buy():
    net = network.new_network(55, (64, 32), 0.07, np.random.default_rng(1))
    assert [table.shape for table in net.weights] == [(55, 64), (64, 32), (32, 1)]
    assert all(table.dtype == np.float32 for table in net.weights + net.offsets)
    # With nothing to go on, the chance is the share of customers who buy.
    assert net.chance(np.zeros((3, 55), dtype=np.float32)) == pytest.approx([0.07] * 3, rel=1e-5)


def test_relu_and_the_curve_of_the_chance():
    assert network.relu(np.array([-2.0, 0.0, 3.0])).tolist() == [0.0, 0.0, 3.0]
    sums = np.array([-800.0, -1.0, 0.0, 1.0, 800.0])
    chance = network.chance_from(sums)
    assert chance == pytest.approx([0.0, 1 / (1 + np.e), 0.5, np.e / (1 + np.e), 1.0])
    assert np.isfinite(chance).all()


def a_made_up_pattern(rows: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Two inputs and an answer that depends on both of them together. Nothing real."""
    dice = np.random.default_rng(seed)
    inputs = dice.standard_normal((rows, 2)).astype(np.float32)
    # "Yes" in two opposite corners: no single weighted sum of the inputs can find that.
    bought = (inputs[:, 0] * inputs[:, 1] > 0).astype(np.float32)
    return inputs, bought


def learned(seed: int = 5, dropout: float = 0.1) -> network.Network:
    inputs, bought = a_made_up_pattern(4000, seed=1)
    return network.train_network(
        rows=len(inputs),
        batch_of=lambda chosen: (inputs[chosen], bought[chosen]),
        inputs=2,
        hidden=(16, 8),
        dropout=dropout,
        passes=40,
        batch_size=128,
        learning_rate=0.01,
        share_who_bought=float(bought.mean()),
        seed=seed,
    )


def test_the_network_learns_what_a_logistic_regression_cannot():
    net = learned()
    inputs, bought = a_made_up_pattern(2000, seed=2)  # rows it has not seen
    score = measure.in_millionths(net.chance(inputs))
    assert measure.area_under_the_curve(score, bought) > 0.97
    # Scoring switches no unit off: the same rows always get the same chance.
    assert np.array_equal(net.chance(inputs), net.chance(inputs))
    # And a logistic regression on the same rows is no better than a coin toss.
    plain = models.LogisticRegression().fit(*a_made_up_pattern(4000, seed=1))
    plain_score = measure.in_millionths(plain.predict_proba(inputs)[:, 1])
    assert measure.area_under_the_curve(plain_score, bought) < 0.6


def test_the_same_seed_gives_the_same_network():
    one, other, another_seed = learned(seed=5), learned(seed=5), learned(seed=6)
    for table, same in zip(one.weights + one.offsets, other.weights + other.offsets, strict=True):
        assert np.array_equal(table, same)
    assert not np.array_equal(one.weights[0], another_seed.weights[0])
    # Dropout changes what is learned, so it really is switched on while learning.
    assert not np.array_equal(one.weights[0], learned(seed=5, dropout=0.0).weights[0])


# ----------------------------------------------------------------------------------------
# The models of the list
# ----------------------------------------------------------------------------------------

EXPECTED_CANDIDATES = [
    ("Logistic regression", "Logistic regression", False, 55),
    ("Polynomial regression", "Polynomial regression", False, 55),
    ("Decision tree, 6 levels", "Decision tree", False, 55),
    ("Decision tree, 12 levels", "Decision tree", False, 55),
    ("Random forest", "Random forest", False, 55),
    ("Gradient boosting, scikit-learn", "Gradient boosting", False, 55),
    ("LightGBM, first 16 features", "LightGBM", True, 16),
    ("LightGBM, 100 trees", "LightGBM", True, 55),
    ("LightGBM, 500 trees", "LightGBM", True, 55),
    ("XGBoost, 100 trees", "XGBoost", True, 55),
    ("XGBoost, 500 trees", "XGBoost", True, 55),
    ("Neural network, 2 layers", "Neural network", True, 55),
    ("Neural network, 3 layers", "Neural network", True, 55),
]


def test_the_list_of_models_is_the_one_that_was_written_down():
    """The list and its order are rules of the comparison (docs/decisions.md)."""
    found = [
        (one.name, one.family, one.learns_from_every_row, one.how_many_inputs) for one in CANDIDATES
    ]
    assert found == EXPECTED_CANDIDATES
    assert [blend.name for blend in BLENDS] == [
        "Blend: boosting and network",
        "Blend: three kinds of boosting",
        "Blend: boosting, network, forest",
    ]
    # Every family that a blend names has a model in the list.
    families = {one.family for one in CANDIDATES}
    for blend in BLENDS:
        assert 2 <= len(blend.members) <= 3
        assert all(set(group) <= families for group in blend.members)


def test_every_name_is_a_plain_label_that_may_be_printed():
    labels = [one.name for one in CANDIDATES] + [one.settings for one in CANDIDATES]
    labels += [one.family for one in CANDIDATES]
    labels += [blend.name for blend in BLENDS] + [blend.settings for blend in BLENDS]
    labels += [*SIMPLE_RULES, models.BLEND, models.SIMPLE_RULE]
    labels += [models.A_MODEL, models.A_BLEND, models.A_RULE]
    assert all(PLAIN_LABEL.fullmatch(label) for label in labels)
    names = [one.name for one in CANDIDATES] + [blend.name for blend in BLENDS] + list(SIMPLE_RULES)
    assert len(names) == len(set(names)) == 18


def test_squares_and_products_of_the_16_first_features():
    scaled = np.random.default_rng(2).standard_normal((6, 55)).astype(np.float32)
    terms = models.squares_and_products(scaled)
    assert terms.shape == (6, 136)
    assert terms[:, 0] == pytest.approx(scaled[:, 0] ** 2)
    assert terms[:, 1] == pytest.approx(scaled[:, 0] * scaled[:, 1])
    assert terms[:, 16] == pytest.approx(scaled[:, 1] ** 2)
    assert terms[:, 135] == pytest.approx(scaled[:, 15] ** 2)


@pytest.fixture(scope="module")
def made_up_rows() -> tuple[np.ndarray, np.ndarray]:
    """6000 made-up rows of 55 numbers, and a made-up answer that depends on some of them."""
    dice = np.random.default_rng(20261226)
    inputs = made_up_matrix(6000)
    # The first input is small for those who "bought", and the second is large.
    pull = 1.5 * np.log1p(inputs[:, 1]) - 1.5 * np.log1p(inputs[:, 0])
    pull += 0.5 * np.log1p(inputs[:, 20])
    bought = (pull + dice.logistic(size=6000) > np.median(pull) + 1.0).astype(np.uint8)
    assert 0.1 < bought.mean() < 0.5
    return inputs, bought


@pytest.mark.parametrize("candidate", CANDIDATES, ids=lambda one: one.name)
def test_every_model_learns_and_learns_the_same_on_a_second_run(candidate, made_up_rows):
    inputs, bought = made_up_rows
    model, learned_from = models.trained(candidate, inputs, bought)
    assert learned_from == len(inputs)
    chance = model.chance(inputs)
    assert chance.shape == (len(inputs),) and chance.dtype == np.float32
    assert np.isfinite(chance).all() and chance.min() >= 0 and chance.max() <= 1
    # It found the pattern: far better than a coin toss, on the rows it learned from. The
    # two networks are left out here. Their settings are made for millions of rows: 4096 at
    # a time, three times over. On 6000 rows that is six small steps, too few to learn
    # anything. The test above shows on a made-up pattern that the network can learn.
    if candidate.family != models.NETWORK:
        assert measure.area_under_the_curve(measure.in_millionths(chance), bought) > 0.7
    # The same rows and the same settings give the same model, to the last digit.
    again, _ = models.trained(candidate, inputs, bought)
    assert np.array_equal(again.chance(inputs), chance)
    # The rows are scored a piece at a time. A single row gets the same chance on its own.
    assert model.chance(inputs[100:103]) == pytest.approx(chance[100:103], abs=1e-6)


def test_the_model_of_the_first_design_looks_at_the_first_16_inputs_only(made_up_rows):
    inputs, bought = made_up_rows
    first_design = next(one for one in CANDIDATES if one.how_many_inputs == 16)
    model, _ = models.trained(first_design, inputs, bought)
    changed = inputs.copy()
    changed[:, 16:] = 0
    assert np.array_equal(model.chance(changed), model.chance(inputs))


def test_the_slower_methods_learn_from_the_same_rows_drawn_by_chance(monkeypatch):
    monkeypatch.setattr(models, "ROWS_FOR_SLOWER_METHODS", 100)
    slower = [one for one in CANDIDATES if not one.learns_from_every_row]
    others = [one for one in CANDIDATES if one.learns_from_every_row]
    assert len(slower) == 6 and len(others) == 7
    drawn = [models.rows_to_learn_from(one, 1000) for one in slower]
    first = drawn[0]
    assert len(first) == 100 and len(set(first.tolist())) == 100
    assert first.min() >= 0 and first.max() < 1000 and np.all(np.diff(first) > 0)
    assert all(np.array_equal(first, rows) for rows in drawn)
    # With no more rows than the limit, and for the other methods, every row is used.
    assert all(models.rows_to_learn_from(one, 100) is None for one in slower)
    assert all(models.rows_to_learn_from(one, 1000) is None for one in others)


def test_a_blend_is_the_average_of_its_models():
    blended = models.blended([np.array([0.2, 0.4], np.float32), np.array([0.6, 0.0], np.float32)])
    assert blended == pytest.approx([0.4, 0.2]) and blended.dtype == np.float32


def test_a_blend_takes_the_best_model_of_each_kind():
    found = {one.name: 100 for one in CANDIDATES}
    found["XGBoost, 500 trees"] = 130
    found["LightGBM, 500 trees"] = 120
    found["Neural network, 3 layers"] = 110
    by_name = {blend.name: blend for blend in BLENDS}
    names = [one.name for one in models.members_of(by_name["Blend: boosting and network"], found)]
    assert names == ["XGBoost, 500 trees", "Neural network, 3 layers"]
    names = [
        one.name for one in models.members_of(by_name["Blend: three kinds of boosting"], found)
    ]
    assert names == ["Gradient boosting, scikit-learn", "LightGBM, 500 trees", "XGBoost, 500 trees"]
    names = [
        one.name for one in models.members_of(by_name["Blend: boosting, network, forest"], found)
    ]
    assert names == ["XGBoost, 500 trees", "Neural network, 3 layers", "Random forest"]
    # Level models: the one that stands earlier in the list is taken.
    level = {one.name: 100 for one in CANDIDATES}
    a_blend = Blend("Made-up blend", "Made up", ((models.LIGHTGBM, models.XGBOOST),))
    assert models.members_of(a_blend, level)[0].name == "LightGBM, first 16 features"


def found_by_all(**changed: int) -> dict[str, int]:
    found = {one.name: 400 for one in CANDIDATES}
    found.update({blend.name: 400 for blend in BLENDS})
    found.update({name.replace("_", " "): buyers for name, buyers in changed.items()})
    return found


def test_the_best_model_is_named_by_the_rule():
    # The most buyers found wins.
    found = found_by_all()
    found["Random forest"] = 450
    assert the_best(found, buyers=10_000) == "Random forest"
    # Level models: the one that stands earlier in the list, which is the simpler one.
    found["Decision tree, 6 levels"] = 450
    assert the_best(found, buyers=10_000) == "Decision tree, 6 levels"

    # A blend has to find one buyer more in every 1000 buyers than the best single model.
    # With 10,000 buyers that is ten buyers more: 459 is not enough, 460 is.
    found["Blend: three kinds of boosting"] = 459
    assert the_best(found, buyers=10_000) == "Decision tree, 6 levels"
    found["Blend: three kinds of boosting"] = 460
    assert the_best(found, buyers=10_000) == "Blend: three kinds of boosting"
    # Level blends: the one that stands earlier in the list.
    found["Blend: boosting and network"] = 460
    assert the_best(found, buyers=10_000) == "Blend: boosting and network"
    # With fewer buyers the same lead is worth more, so a smaller lead is enough.
    found["Blend: boosting and network"] = 400
    found["Blend: three kinds of boosting"] = 455
    assert the_best(found, buyers=5_000) == "Blend: three kinds of boosting"
    assert the_best(found, buyers=5_001) == "Decision tree, 6 levels"
