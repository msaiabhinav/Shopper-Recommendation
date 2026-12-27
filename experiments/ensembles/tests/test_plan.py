"""The plan of the experiment: the lines, the rounds and the rule that names the best."""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
from itertools import combinations

import pytest

from experiments.ensembles import plan
from experiments.ensembles.plan import (
    A_COMBINATION,
    A_MODEL,
    A_RULE,
    BAG,
    BOOSTING,
    CASCADE,
    CHANCES,
    NETWORK,
    PLACES,
    POOL,
    SIMPLE_RULE,
    SINGLE,
    STACK,
    WEIGHTED,
    Line,
    code_and_seed,
    earns_its_place,
    seed_value,
    single_models,
    the_best_combination,
    the_best_single,
    the_lines,
    the_rounds,
    the_seeds_of,
    with_seed,
)
from retail.propensity import candidates
from retail.propensity.measure import SIMPLE_RULES
from retail.propensity.plan import SEED, the_plan
from retail.replay.live_weeks import live_weeks_of
from retail.reports.answers import PLAIN_LABEL

LINES = the_lines()


def test_the_list_has_the_lines_that_the_plan_describes():
    assert [line.order for line in LINES] == list(range(1, len(LINES) + 1))
    assert Counter(line.way for line in LINES) == {
        SIMPLE_RULE: 2,
        SINGLE: 14,
        CHANCES: 247,
        PLACES: 247,
        WEIGHTED: 8,
        BAG: 8,
        STACK: 5,
        CASCADE: 2,
    }
    assert Counter(line.kind for line in LINES) == {A_RULE: 2, A_MODEL: 14, A_COMBINATION: 517}
    # The rules come first, then the single models, then the combinations.
    assert [line.kind for line in LINES] == sorted(
        (line.kind for line in LINES), key=[A_RULE, A_MODEL, A_COMBINATION].index
    )
    assert the_lines() == LINES


def test_every_line_has_a_name_of_its_own_that_a_public_table_may_show():
    names = [line.name for line in LINES]
    assert len(set(names)) == len(names)
    for name in names:
        assert PLAIN_LABEL.fullmatch(name), name
    for line in LINES:
        assert PLAIN_LABEL.fullmatch(line.way) and PLAIN_LABEL.fullmatch(line.kind)
        if line.members:
            assert PLAIN_LABEL.fullmatch(" ".join(line.members))


def test_the_words_for_a_rule_and_a_model_are_the_ones_of_the_product():
    assert (A_RULE, A_MODEL) == (candidates.A_RULE, candidates.A_MODEL)
    assert tuple(line.name for line in LINES if line.kind == A_RULE) == SIMPLE_RULES
    assert plan.ONE_MORE_BUYER_IN == 1000


def test_seven_models_of_the_pool_are_candidates_of_step_2_2_and_one_is_new():
    known = {candidate.name for candidate in candidates.CANDIDATES}
    assert [member.candidate for member in POOL if member.candidate not in known] == [None]
    assert [member.name for member in POOL if member.candidate is None] == ["Extra trees"]
    for member in POOL:
        assert member.candidate in (None, member.name)
        assert len(member.code) == 2
    assert len({member.code for member in POOL}) == len(POOL) == 8
    assert [member.code for member in POOL if member.is_a_tree_ensemble] == [
        "XG",
        "LG",
        "GB",
        "RF",
        "ET",
    ]
    assert (NETWORK, BOOSTING) == ("N3", "XG")


def test_the_first_random_start_is_the_one_of_step_2_2():
    assert seed_value(1) == SEED
    assert [seed_value(number) for number in (2, 5)] == [SEED + 1, SEED + 4]
    assert with_seed("N3", 1) == "N3" and with_seed("N3", 3) == "N3.3"
    assert code_and_seed("N3") == ("N3", 1) and code_and_seed("XG.3") == ("XG", 3)
    assert the_seeds_of("N3") == ("N3", "N3.2", "N3.3", "N3.4", "N3.5")
    assert the_seeds_of("XG") == ("XG", "XG.2", "XG.3")
    assert single_models() == (
        *(member.code for member in POOL),
        "N3.2",
        "N3.3",
        "N3.4",
        "N3.5",
        "XG.2",
        "XG.3",
    )
    singles = [line for line in LINES if line.kind == A_MODEL]
    assert tuple(line.members[0] for line in singles) == single_models()
    assert singles[0].name == "Neural network, 3 layers"
    assert singles[-1].name == "XGBoost, 500 trees, start 3"


@pytest.mark.parametrize("way", [CHANCES, PLACES])
def test_every_set_of_two_or_more_models_of_the_pool_is_averaged_once(way):
    pool = [member.code for member in POOL]
    expected = [chosen for size in range(2, 9) for chosen in combinations(pool, size)]
    found = [line for line in LINES if line.way == way]
    assert [line.members for line in found] == expected
    assert len(expected) == 2**8 - 8 - 1
    for line in found:
        # Each model is a group of its own: a plain average.
        assert line.groups == tuple((model,) for model in line.members)
        assert not line.percent
        assert line.gives_a_chance == (way == CHANCES)


def test_the_other_combinations():
    weighted = [line for line in LINES if line.way == WEIGHTED]
    assert [line.percent for line in weighted] == [
        (share, 100 - share) for share in (10, 20, 30, 40, 60, 70, 80, 90)
    ]
    assert {line.groups for line in weighted} == {(("XG",), ("N3",))}
    assert weighted[0].name == "Weighted: 10 percent XG, 90 percent N3"

    bags = {line.name: line.groups for line in LINES if line.way == BAG}
    assert bags == {
        "Bag: N3 from 2 starts": (("N3", "N3.2"),),
        "Bag: N3 from 3 starts": (("N3", "N3.2", "N3.3"),),
        "Bag: N3 from 4 starts": (("N3", "N3.2", "N3.3", "N3.4"),),
        "Bag: N3 from 5 starts": (("N3", "N3.2", "N3.3", "N3.4", "N3.5"),),
        "Bag: XG from 2 starts": (("XG", "XG.2"),),
        "Bag: XG from 3 starts": (("XG", "XG.2", "XG.3"),),
        "Bags: N3 from 5 starts, XG from 3 starts": (
            ("N3", "N3.2", "N3.3", "N3.4", "N3.5"),
            ("XG", "XG.2", "XG.3"),
        ),
        "Bags: N3 from 5 starts, XG from 3 starts, and LG": (
            ("N3", "N3.2", "N3.3", "N3.4", "N3.5"),
            ("XG", "XG.2", "XG.3"),
            ("LG",),
        ),
    }
    assert [line.members for line in LINES if line.way == STACK] == [
        ("N3", "XG"),
        ("N3", "XG", "LG"),
        ("XG", "LG", "GB"),
        ("XG", "LG", "GB", "RF", "ET"),
        ("N3", "N2", "XG", "LG", "GB", "RF", "ET", "LR"),
    ]
    cascades = [line for line in LINES if line.way == CASCADE]
    # The first model gives its score, the second one learns with it.
    assert [(line.name, line.members) for line in cascades] == [
        ("Cascade: N3 with the score of XG", ("XG", "N3")),
        ("Cascade: XG with the score of N3", ("N3", "XG")),
    ]
    # Every model behind a combination is one that a round trains.
    for line in LINES:
        assert set(line.members) <= set(single_models())
    # Only a rule and an average of places give an order and no chance.
    assert {line.way for line in LINES if not line.gives_a_chance} == {SIMPLE_RULE, PLACES}


def test_the_three_rounds_use_the_weeks_of_step_2_2_and_step_2_3():
    product, rounds = the_plan(), the_rounds()
    assert sorted(rounds) == [1, 2, 3]
    first, second, third = rounds[1], rounds[2], rounds[3]
    assert first.learn == product.training_weeks
    assert first.scored == product.selection_weeks
    assert second.learn == product.training_weeks + product.selection_weeks
    assert second.scored == product.judging_weeks
    assert third.learn == second.learn + product.judging_weeks
    assert third.scored == live_weeks_of(product)
    assert [(len(one.learn), len(one.scored)) for one in rounds.values()] == [
        (20, 8),
        (28, 12),
        (40, 12),
    ]
    assert [one.name for one in rounds.values()] == [
        "Selection weeks",
        "Judging weeks",
        "Live weeks",
    ]
    assert len({one.folder for one in rounds.values()}) == 3


def test_the_practice_weeks_are_the_last_weeks_to_learn_from():
    rounds = the_rounds()
    # In round 1 they are the last 8 training weeks. In the later rounds they are the weeks
    # that the round before scored.
    assert rounds[1].practice == rounds[1].learn[-8:]
    assert rounds[2].practice == rounds[1].scored
    assert rounds[3].practice == rounds[2].scored
    for one in rounds.values():
        assert one.before_the_practice + one.practice == one.learn
        assert len(one.practice) == one.practice_weeks
        assert len(one.before_the_practice) >= 12
        # Every week begins on a Wednesday and follows the one before. No week that is
        # scored is a week to learn from: all of them come later.
        weeks = one.learn + one.scored
        assert all(week.weekday() == 2 for week in weeks)
        assert all(
            later - earlier == timedelta(days=7)
            for earlier, later in zip(weeks, weeks[1:], strict=False)
        )
        assert max(one.learn) < min(one.scored)


def found_by(lines: dict[str, int], everybody_else: int = 0) -> dict[int, int]:
    """Buyers found for every line: the named ones as given, all others the same number."""
    by_name = {line.name: line for line in LINES}
    found = {line.order: everybody_else for line in LINES}
    for name, buyers in lines.items():
        found[by_name[name].order] = buyers
    return found


def test_the_single_model_to_beat_is_the_best_of_the_pool_with_the_first_start():
    found = found_by({"XGBoost, 500 trees": 900, "Neural network, 3 layers": 800}, 100)
    assert the_best_single(found).name == "XGBoost, 500 trees"
    # A luckier start of the same model does not raise the bar.
    found = found_by(
        {"Neural network, 3 layers": 800, "Neural network, 3 layers, start 4": 950}, 100
    )
    assert the_best_single(found).name == "Neural network, 3 layers"
    # Level: the model that comes first in the list.
    found = found_by({"Random forest": 800, "LightGBM, 500 trees": 800}, 100)
    assert the_best_single(found).name == "LightGBM, 500 trees"
    # A combination or a rule is never the single model, however many buyers it found.
    found = found_by({"Chances: N3 XG": 5000, "Bought most often": 6000, "Extra trees": 300}, 100)
    assert the_best_single(found).name == "Extra trees"


def test_the_best_combination_found_the_most_buyers_on_a_tie_with_the_fewest_models():
    found = found_by({"Places: N3 XG LG": 910, "Stack: N3 XG": 905}, 100)
    assert the_best_combination(found).name == "Places: N3 XG LG"
    # Level: fewer models.
    found = found_by({"Places: N3 XG LG": 910, "Chances: XG LG": 910, "Stack: N3 XG LG": 910})
    assert the_best_combination(found).name == "Chances: XG LG"
    # Level and equally many models: the one that comes first in the list.
    found = found_by({"Places: N3 XG": 910, "Chances: N3 LG": 910, "Stack: N3 XG": 910})
    assert the_best_combination(found).name == "Chances: N3 LG"
    # A single model or a rule is never the best combination.
    found = found_by(
        {"Neural network, 3 layers": 9999, "Bought most often": 9999, "Bag: XG from 2 starts": 5}
    )
    assert the_best_combination(found).name == "Bag: XG from 2 starts"
    assert isinstance(the_best_combination(found), Line)


def test_a_combination_earns_its_place_with_one_more_buyer_in_every_thousand():
    # The numbers of the selection weeks of step 2.2: 446,991 buyers, so 447 more are needed.
    assert earns_its_place(159_262 + 447, 159_262, 446_991)
    assert not earns_its_place(159_262 + 446, 159_262, 446_991)
    # Exactly one in a thousand is enough.
    assert earns_its_place(1_010, 1_000, 10_000)
    assert not earns_its_place(1_009, 1_000, 10_000)
    # Level or behind is never enough.
    assert not earns_its_place(1_000, 1_000, 10_000)
    assert not earns_its_place(900, 1_000, 10_000)
