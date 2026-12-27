"""The plan of the ensemble experiment: which models answer together, and how that is judged.

The owner asked on 27 Dec 2026 to try many combinations of models: XGBoost together with the
neural network, ensembles of trees, and other combinations, each one on its own. Step 2.2
tried three blends, and none of them earned its place (docs/model_comparison.md). This
experiment tries a few hundred combinations, in six different ways.

It is a side experiment. It reads the same features and answers as step 2.2 and uses the same
measure, but it changes nothing in the product: it writes nothing into the warehouse, and the
best model of the product stays what the comparison of step 2.2 named.

An "ensemble" is several models that answer together. The six ways to let them:

    Average of chances   every model gives a customer a chance to buy, and the chances are
                         averaged. This is what a blend of step 2.2 does.
    Average of places    every model puts the customers of a week in a line. A customer's
                         place in each line is averaged, not the chance. That helps when two
                         models agree on the order but not on the size of the chances.
    Weighted average     an average of chances in which one model counts for more.
    Seed bag             the very same model, trained several times from another random
                         start each time, and the chances averaged. It shows two things: how
                         much of a difference is luck, and whether averaging the luck away
                         helps.
    Stack                a small logistic regression learns how much weight each model's
                         score gets.
    Cascade              one model is given the score of another model as a 56th input.

The single models are seven of step 2.2, with the settings they had there, and one new kind
of tree ensemble, "Extra trees".

Three rounds, in the order of time, with the weeks of step 2.2 and step 2.3:

    round 1   learn from the 20 training weeks, score the 8 selection weeks
    round 2   learn from those 28 weeks, score the 12 judging weeks
    round 3   learn from those 40 weeks, score the 12 live weeks

A stack and a cascade have to learn something from scores, and a model's score for a row it
has learned from is too sure of itself. So every round begins with a practice: the single
models learn from all but the last weeks of the weeks to learn from, and score those last
weeks, the practice weeks. A stack learns its weights from the scores of the practice weeks,
and the second model of a cascade learns from the practice weeks. Then the single models learn
once more, from all weeks of the round. Nothing in a round is learned from a week that is
scored in it, or from a later one.

Everything in this file was written down before the experiment ran on real data for the
first time (README.md, "The rules"). Changing a model, a combination, a week, the measure or
the rule that names the best one after a result is known would be a new experiment, and its
page would have to say so.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from itertools import combinations

from retail.propensity.measure import SIMPLE_RULES
from retail.propensity.plan import (
    A_BLEND_NEEDS_ONE_MORE_BUYER_IN,
    LIVE_WEEKS,
    SEED,
    SELECTION_WEEKS,
    the_plan,
)

# ----------------------------------------------------------------------------------------
# The single models
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Member:
    """One single model that a combination can hold."""

    # Two characters. The name of a combination lists the codes of its models.
    code: str
    name: str
    # The candidate of step 2.2 whose settings it has (src/retail/propensity/candidates.py).
    # Nothing for a model that step 2.2 did not have.
    candidate: str | None
    # True for a model that is itself many trees answering together.
    is_a_tree_ensemble: bool = False


EXTRA_TREES = "Extra trees"

# The pool: the better model of each kind that step 2.2 compared, both networks, and one new
# kind of tree ensemble. The order is the order of the list of lines below.
POOL: tuple[Member, ...] = (
    Member("N3", "Neural network, 3 layers", "Neural network, 3 layers"),
    Member("N2", "Neural network, 2 layers", "Neural network, 2 layers"),
    Member("XG", "XGBoost, 500 trees", "XGBoost, 500 trees", is_a_tree_ensemble=True),
    Member("LG", "LightGBM, 500 trees", "LightGBM, 500 trees", is_a_tree_ensemble=True),
    Member(
        "GB",
        "Gradient boosting, scikit-learn",
        "Gradient boosting, scikit-learn",
        is_a_tree_ensemble=True,
    ),
    Member("RF", "Random forest", "Random forest", is_a_tree_ensemble=True),
    # New here. Like the random forest, but each question of a tree is asked at a value
    # drawn by chance. It gets the settings of the forest (members.py).
    Member("ET", EXTRA_TREES, None, is_a_tree_ensemble=True),
    Member("LR", "Logistic regression", "Logistic regression"),
)
BY_CODE = {member.code: member for member in POOL}

# The two models that the owner named: the network that step 2.2 found best, and XGBoost.
NETWORK = "N3"
BOOSTING = "XG"

# How many times a model is trained, each time from another random start. The first start is
# the one of step 2.2, so the first model is the model of the product.
SEEDS = {NETWORK: 5, BOOSTING: 3}


def seed_value(number: int) -> int:
    """The number a random start is drawn from. Start 1 is the seed of step 2.2."""
    return SEED + number - 1


def with_seed(code: str, number: int) -> str:
    """How a model from another random start is written: "N3.2" is the second start of N3."""
    return code if number == 1 else f"{code}.{number}"


def code_and_seed(model: str) -> tuple[str, int]:
    """The code of the pool and the number of the random start of "N3" or "N3.2"."""
    code, _, number = model.partition(".")
    return code, int(number) if number else 1


def the_seeds_of(code: str) -> tuple[str, ...]:
    """Every start of a model, the first one first."""
    return tuple(with_seed(code, number) for number in range(1, SEEDS[code] + 1))


def single_models() -> tuple[str, ...]:
    """Every single model that is trained in a round: the pool, then the other starts."""
    more = [
        with_seed(code, number) for code, starts in SEEDS.items() for number in range(2, starts + 1)
    ]
    return tuple(member.code for member in POOL) + tuple(more)


# ----------------------------------------------------------------------------------------
# The lines of customers
#
# Every rule, model and combination puts the scored customers of a week in a line, best
# first. So each of them is called a line here.
# ----------------------------------------------------------------------------------------

A_RULE = "A simple rule"
A_MODEL = "A single model"
A_COMBINATION = "A combination"

SIMPLE_RULE = "Simple rule"
SINGLE = "Single model"
CHANCES = "Average of chances"
PLACES = "Average of places"
WEIGHTED = "Weighted average"
BAG = "Seed bag"
STACK = "Stack"
CASCADE = "Cascade"
WAYS = (CHANCES, PLACES, WEIGHTED, BAG, STACK, CASCADE)

# The weight of XGBoost in a weighted average with the network, in percent. The network gets
# the rest. 50 percent is the plain average of the two, which is among the averages already.
BOOSTING_PERCENT = (10, 20, 30, 40, 60, 70, 80, 90)

# The models of each stack.
STACKS: tuple[tuple[str, ...], ...] = (
    ("N3", "XG"),
    ("N3", "XG", "LG"),
    # The three kinds of boosting.
    ("XG", "LG", "GB"),
    # Every tree ensemble.
    ("XG", "LG", "GB", "RF", "ET"),
    tuple(member.code for member in POOL),
)

# The two cascades: the second model is given the score of the first one as a 56th input.
CASCADES: tuple[tuple[str, str], ...] = ((BOOSTING, NETWORK), (NETWORK, BOOSTING))


@dataclass(frozen=True)
class Line:
    """One way to put the scored customers of a week in a line."""

    order: int
    kind: str
    way: str
    name: str
    # The single models behind the line, in groups. The chances of the models of a group
    # are averaged first, and then the averages of the groups. For a stack and a cascade
    # each model is a group of its own. A simple rule has no model.
    groups: tuple[tuple[str, ...], ...] = ()
    # For a weighted average: the weight of each group, in percent.
    percent: tuple[int, ...] = ()

    @property
    def members(self) -> tuple[str, ...]:
        """Every single model behind the line."""
        return tuple(model for group in self.groups for model in group)

    @property
    def gives_a_chance(self) -> bool:
        """True if the score of the line can be read as a chance to buy.

        A simple rule and an average of places give an order of the customers and no chance.
        """
        return self.way not in (SIMPLE_RULE, PLACES)


def _each_alone(codes: tuple[str, ...]) -> tuple[tuple[str, ...], ...]:
    return tuple((code,) for code in codes)


def _name_of_single(model: str) -> str:
    code, number = code_and_seed(model)
    name = BY_CODE[code].name
    return name if number == 1 else f"{name}, start {number}"


def the_lines() -> tuple[Line, ...]:
    """Every line of the experiment, in a fixed order: rules, single models, combinations."""
    made: list[tuple[str, str, str, tuple[tuple[str, ...], ...], tuple[int, ...]]] = []

    def add(kind, way, name, groups=(), percent=()):
        made.append((kind, way, name, groups, percent))

    for rule in SIMPLE_RULES:
        add(A_RULE, SIMPLE_RULE, rule)
    for model in single_models():
        add(A_MODEL, SINGLE, _name_of_single(model), ((model,),))

    # Every set of two or more models of the pool, averaged in two ways.
    pool = tuple(member.code for member in POOL)
    sets = [chosen for size in range(2, len(pool) + 1) for chosen in combinations(pool, size)]
    for way, word in ((CHANCES, "Chances"), (PLACES, "Places")):
        for chosen in sets:
            add(A_COMBINATION, way, f"{word}: {' '.join(chosen)}", _each_alone(chosen))

    for share in BOOSTING_PERCENT:
        add(
            A_COMBINATION,
            WEIGHTED,
            f"Weighted: {share} percent {BOOSTING}, {100 - share} percent {NETWORK}",
            ((BOOSTING,), (NETWORK,)),
            (share, 100 - share),
        )

    for code, starts in SEEDS.items():
        for how_many in range(2, starts + 1):
            add(
                A_COMBINATION,
                BAG,
                f"Bag: {code} from {how_many} starts",
                (the_seeds_of(code)[:how_many],),
            )
    bags = tuple(the_seeds_of(code) for code in SEEDS)
    said = ", ".join(f"{code} from {starts} starts" for code, starts in SEEDS.items())
    add(A_COMBINATION, BAG, f"Bags: {said}", bags)
    add(A_COMBINATION, BAG, f"Bags: {said}, and LG", (*bags, ("LG",)))

    for chosen in STACKS:
        add(A_COMBINATION, STACK, f"Stack: {' '.join(chosen)}", _each_alone(chosen))
    for first, second in CASCADES:
        add(
            A_COMBINATION,
            CASCADE,
            f"Cascade: {second} with the score of {first}",
            ((first,), (second,)),
        )
    return tuple(Line(order, *parts) for order, parts in enumerate(made, start=1))


# ----------------------------------------------------------------------------------------
# The three rounds
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Round:
    """One round: the weeks to learn from, and the later weeks that are scored."""

    number: int
    # What step 2.2 and step 2.3 call the weeks that are scored.
    name: str
    # The folder below "results" that holds the saved tables of the round.
    folder: str
    # Every week a model may learn from, each named by its first day, a Wednesday.
    learn: tuple[date, ...]
    # How many of the last weeks to learn from are the practice weeks.
    practice_weeks: int
    scored: tuple[date, ...]

    @property
    def before_the_practice(self) -> tuple[date, ...]:
        return self.learn[: -self.practice_weeks]

    @property
    def practice(self) -> tuple[date, ...]:
        return self.learn[-self.practice_weeks :]


def the_rounds() -> dict[int, Round]:
    """The three rounds, by their number."""
    plan = the_plan()
    live = tuple(plan.first_live_week + timedelta(weeks=number) for number in range(LIVE_WEEKS))
    training, selection, judging = plan.training_weeks, plan.selection_weeks, plan.judging_weeks
    return {
        # The practice of round 1 takes as many weeks as the selection weeks: the last 8 of
        # the training weeks. In the later rounds the practice weeks are the weeks that the
        # round before scored.
        1: Round(1, "Selection weeks", "round_1_selection", training, SELECTION_WEEKS, selection),
        2: Round(
            2, "Judging weeks", "round_2_judging", training + selection, len(selection), judging
        ),
        3: Round(
            3, "Live weeks", "round_3_live", training + selection + judging, len(judging), live
        ),
    }


# ----------------------------------------------------------------------------------------
# How the best combination is named, and when it earns its place
#
# The measure is the one of step 2.2: the buyers with a score who stand in the top tenth of
# the line of their week, added up over the weeks of a round.
# ----------------------------------------------------------------------------------------

# The rule of step 2.2 for a blend: several models cost several times the work, so a
# combination earns its place only if it finds at least one buyer more for every 1000 buyers
# than the single model does.
ONE_MORE_BUYER_IN = A_BLEND_NEEDS_ONE_MORE_BUYER_IN


def the_best_single(found: dict[int, int]) -> Line:
    """The single model that the combinations have to beat.

    found holds, for every line by its order, the buyers found over the selection weeks.
    It is the model of the pool that found the most, with the random start of step 2.2. The
    other starts do not count here: picking the luckiest start would be no fair bar. On a
    tie the model that comes first in the list wins.
    """
    pool = {member.code for member in POOL}
    singles = [line for line in the_lines() if line.kind == A_MODEL and line.members[0] in pool]
    # max returns the first of several that are level, and the list is in its order.
    return max(singles, key=lambda line: found[line.order])


def the_best_combination(found: dict[int, int]) -> Line:
    """The combination that found the most buyers over the selection weeks.

    On a tie the one with fewer single models wins, because it is less work in every week.
    If that is level too, the one that comes first in the list wins.
    """
    combos = [line for line in the_lines() if line.kind == A_COMBINATION]
    return min(combos, key=lambda line: (-found[line.order], len(line.members), line.order))


def earns_its_place(found_by_combination: int, found_by_single: int, buyers: int) -> bool:
    """True if the combination found at least one buyer more for every 1000 buyers.

    buyers is how many scored customers bought in the weeks. Counted in whole buyers, as
    step 2.2 counts it for its blends.
    """
    return (found_by_combination - found_by_single) * ONE_MORE_BUYER_IN >= buyers
