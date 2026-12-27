"""How scores are combined and how a line is measured. Every number here is made up."""

from __future__ import annotations

import math
from datetime import date

import numpy as np
import pytest

from experiments.ensembles.combine import (
    averaged,
    measured_by_week,
    places_in_the_line,
    the_score,
)
from experiments.ensembles.plan import (
    BAG,
    CASCADE,
    CHANCES,
    PLACES,
    SIMPLE_RULE,
    SINGLE,
    STACK,
    WEIGHTED,
    Line,
    the_lines,
)
from retail.propensity.candidates import blended
from retail.propensity.measure import measured
from retail.propensity.plan import customers_in_top_tenth

BY_NAME = {line.name: line for line in the_lines()}


def chances_of(rows: int, models: tuple[str, ...], seed: int = 5) -> dict[str, np.ndarray]:
    dice = np.random.default_rng(seed)
    return {model: dice.random(rows).astype(np.float32) for model in models}


def test_a_place_in_the_line_runs_from_0_to_1_within_each_week():
    chance = np.array([0.1, 0.5, 0.5, 0.9, 0.3, 0.2], dtype=np.float32)
    # Two weeks: four customers, then two.
    places = places_in_the_line(chance, np.array([0, 4, 6]))
    # The two customers with the same chance share the average of their places.
    assert places.tolist() == pytest.approx([0.125, 0.5, 0.5, 0.875, 0.75, 0.25])
    assert places.dtype == np.float32
    # Only the order within a week counts, not the size of the chances.
    stretched = places_in_the_line(chance**3 / 7, np.array([0, 4, 6]))
    assert stretched.tolist() == places.tolist()
    # A week without customers is left as it is.
    assert places_in_the_line(chance[:4], np.array([0, 0, 4])).tolist() == places[:4].tolist()


def test_a_plain_average_is_the_blend_of_step_2_2():
    chances = chances_of(500, ("N3", "XG", "LG"))
    line = BY_NAME["Chances: N3 XG LG"]
    expected = blended([chances["N3"], chances["XG"], chances["LG"]])
    assert averaged(line, chances).tolist() == expected.tolist()
    assert averaged(line, chances).dtype == np.float32


def test_a_bag_is_averaged_first_and_then_the_bags():
    models = ("N3", "N3.2", "N3.3", "N3.4", "N3.5", "XG", "XG.2", "XG.3", "LG")
    chances = chances_of(300, models)
    networks = np.mean([chances[model].astype(np.float64) for model in models[:5]], axis=0)
    boostings = np.mean([chances[model].astype(np.float64) for model in models[5:8]], axis=0)

    one_bag = averaged(BY_NAME["Bag: N3 from 5 starts"], chances)
    assert one_bag.tolist() == pytest.approx(networks.tolist(), abs=1e-6)
    two_bags = averaged(BY_NAME["Bags: N3 from 5 starts, XG from 3 starts"], chances)
    assert two_bags.tolist() == pytest.approx(((networks + boostings) / 2).tolist(), abs=1e-6)
    # Each bag counts once, however many models it holds. A plain average of all eight
    # models would give the five networks more weight.
    of_all_eight = np.mean([chances[model].astype(np.float64) for model in models[:8]], axis=0)
    assert not np.allclose(two_bags, of_all_eight, atol=1e-4)
    with_one_more = averaged(BY_NAME["Bags: N3 from 5 starts, XG from 3 starts, and LG"], chances)
    expected = (networks + boostings + chances["LG"]) / 3
    assert with_one_more.tolist() == pytest.approx(expected.tolist(), abs=1e-6)


def test_a_weighted_average_gives_each_model_its_percent():
    chances = chances_of(300, ("N3", "XG"))
    line = BY_NAME["Weighted: 30 percent XG, 70 percent N3"]
    expected = 0.3 * chances["XG"].astype(np.float64) + 0.7 * chances["N3"].astype(np.float64)
    assert averaged(line, chances).tolist() == pytest.approx(expected.tolist(), abs=1e-6)
    # 50 percent each would be the plain average.
    half = Line(0, line.kind, WEIGHTED, "Half and half", line.groups, (50, 50))
    plain = averaged(BY_NAME["Chances: N3 XG"], chances)
    assert averaged(half, chances).tolist() == pytest.approx(plain.tolist(), abs=1e-6)


class FixedStack:
    """A stand-in for a stack: it answers with a number that tells which models it saw."""

    def chance(self, chances: dict[str, np.ndarray]) -> np.ndarray:
        return np.full(len(chances["N3"]), 0.25, dtype=np.float32)


def test_each_kind_of_line_takes_its_score_from_the_right_place():
    chances = chances_of(200, ("N3", "XG", "N3.2"))
    places = {model: 1 - chance for model, chance in chances.items()}
    stack, cascade = BY_NAME["Stack: N3 XG"], BY_NAME["Cascade: N3 with the score of XG"]
    stacks = {stack.order: FixedStack()}
    cascades = {cascade.order: np.full(200, 0.75, dtype=np.float32)}

    def score(name: str) -> list[float]:
        return the_score(BY_NAME[name], chances, places, stacks, cascades).tolist()

    assert score("Neural network, 3 layers") == chances["N3"].tolist()
    assert score("Neural network, 3 layers, start 2") == chances["N3.2"].tolist()
    assert score("Chances: N3 XG") == blended([chances["N3"], chances["XG"]]).tolist()
    assert score("Places: N3 XG") == blended([places["N3"], places["XG"]]).tolist()
    assert score("Bag: N3 from 2 starts") == blended([chances["N3"], chances["N3.2"]]).tolist()
    assert score("Stack: N3 XG") == [0.25] * 200
    assert score("Cascade: N3 with the score of XG") == [0.75] * 200
    assert {line.way for line in BY_NAME.values()} == {
        SIMPLE_RULE,
        SINGLE,
        CHANCES,
        PLACES,
        WEIGHTED,
        BAG,
        STACK,
        CASCADE,
    }
    # A simple rule has no score of this sort: the job gives it the number of the rule.
    with pytest.raises(ValueError, match="Simple rule"):
        the_score(BY_NAME["Bought most often"], chances, places, stacks, cascades)


# ----------------------------------------------------------------------------------------
# The measure, worked out a second time with plain lists
# ----------------------------------------------------------------------------------------


def second_count(whole: list[int], bought: list[int]) -> tuple[int, int, float | None]:
    """The buyers and the sum of scores in the top tenth, and the AUC, from plain lists."""
    # The highest score first. Customers who are level stand in the order they came in.
    line = sorted(range(len(whole)), key=lambda place: (-whole[place], place))
    top = line[: customers_in_top_tenth(len(whole))]
    buyers = [place for place in range(len(whole)) if bought[place]]
    others = [place for place in range(len(whole)) if not bought[place]]
    if not buyers or not others:
        area = None
    else:
        right = sum(
            1.0 if whole[buyer] > whole[other] else 0.5 if whole[buyer] == whole[other] else 0.0
            for buyer in buyers
            for other in others
        )
        area = right / len(buyers) / len(others)
    return sum(bought[place] for place in top), sum(whole[place] for place in top), area


def test_a_line_is_measured_week_by_week_as_the_second_count_says():
    dice = np.random.default_rng(11)
    # Two weeks of different sizes. Chances with two digits only, so that many are level.
    sizes = (37, 205)
    starts = np.array([0, 37, 242])
    weeks = (date(2020, 2, 12), date(2020, 2, 19))
    chance = (dice.integers(0, 60, size=sum(sizes)) / 100).astype(np.float32)
    bought = (dice.random(sum(sizes)) < chance).astype(np.uint8)

    line = BY_NAME["Chances: N3 XG"]
    found = measured_by_week(line, chance, weeks, starts, bought)
    assert [row.week_start for row in found] == list(weeks)
    assert {row.line_order for row in found} == {line.order}
    for number, row in enumerate(found):
        of_week = slice(starts[number], starts[number + 1])
        whole = [int(round(float(value) * 1_000_000)) for value in chance[of_week]]
        answers = bought[of_week].tolist()
        buyers, total_of_top, area = second_count(whole, answers)
        assert row.top_tenth_customers_who_bought == buyers
        assert row.top_tenth_sum_of_scores_in_millionths == total_of_top
        assert row.sum_of_scores_in_millionths == sum(whole)
        assert row.area_under_the_curve == pytest.approx(area)
        loss = -sum(
            math.log(value) if answer else math.log(1 - value)
            for value, answer in zip(
                np.clip(chance[of_week].astype(np.float64), 1e-6, 1 - 1e-6), answers, strict=True
            )
        ) / len(answers)
        assert row.log_loss == pytest.approx(loss)
        # The measure of step 2.2 counts the same.
        product = measured(np.array(whole), bought[of_week], chance[of_week])
        assert row.top_tenth_customers_who_bought == product.top_tenth_customers_who_bought
        assert row.area_under_the_curve == product.area_under_the_curve
        assert row.log_loss == product.log_loss
    assert sum(row.top_tenth_customers_who_bought for row in found) > 0


def test_an_order_without_a_chance_has_no_log_loss_and_expects_nobody():
    dice = np.random.default_rng(3)
    starts, weeks = np.array([0, 120]), (date(2020, 4, 8),)
    bought = (dice.random(120) < 0.3).astype(np.uint8)
    places = dice.random(120).astype(np.float32)
    whole_numbers = dice.integers(0, 52_000, size=120)

    by_places = measured_by_week(BY_NAME["Places: N3 XG"], places, weeks, starts, bought)[0]
    by_rule = measured_by_week(BY_NAME["Bought most often"], whole_numbers, weeks, starts, bought)[
        0
    ]
    for row, whole in (
        (by_places, [int(round(float(value) * 1_000_000)) for value in places]),
        (by_rule, whole_numbers.tolist()),
    ):
        buyers, _, area = second_count(whole, bought.tolist())
        assert row.top_tenth_customers_who_bought == buyers
        assert row.area_under_the_curve == pytest.approx(area)
        assert row.log_loss is None
        assert row.sum_of_scores_in_millionths is None
        assert row.top_tenth_sum_of_scores_in_millionths is None


def test_a_week_in_which_nobody_bought_is_counted_without_stopping():
    starts, weeks = np.array([0, 50]), (date(2020, 4, 8),)
    chance = np.linspace(0.01, 0.5, 50).astype(np.float32)
    row = measured_by_week(
        BY_NAME["Chances: N3 XG"], chance, weeks, starts, np.zeros(50, dtype=np.uint8)
    )[0]
    assert row.top_tenth_customers_who_bought == 0
    assert row.area_under_the_curve is None
    assert row.log_loss > 0
