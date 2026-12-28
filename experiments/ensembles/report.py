"""Write the page of the results, RESULTS.md, and its charts, from the saved tables.

    uv run python -m experiments.ensembles.report

The three rounds print their tables into the logs of GitHub, and collect.py saves them below
"results". This file reads those saved tables and nothing else from the experiment. It names
the best single model and the best combination by the rule of plan.py, works out whether the
combination earns its place, and writes every sentence, table and chart of the page from the
saved counts. Nobody types a result into RESULTS.md.

Before a sentence is written, the code makes sure that the saved tables support it. If they
do not, the page is not written and the reason is printed.

This file was written and pushed before the experiment had printed any result on the full
data. So the page says what it would have said for any outcome: a combination that earns its
place, one that does not, or one that does on some weeks only.

One passage came later, after rounds 1 and 2 had been read and before anything of round 3
had been: how firm the first place among the single models is (among_the_single_models,
which_single_is_first and the_single_models_in_words). README.md says why. It is written for
every outcome as well, and it changes no rule and no verdict. Three small things were mended
after all three rounds had been read, and README.md lists them too.
"""

from __future__ import annotations

import statistics
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from scipy.stats import spearmanr

from experiments.ensembles import tables
from experiments.ensembles.collect import RESULTS
from experiments.ensembles.plan import (
    A_COMBINATION,
    A_MODEL,
    A_RULE,
    BAG,
    BOOSTING,
    BOOSTING_PERCENT,
    BY_CODE,
    CASCADE,
    CHANCES,
    NETWORK,
    ONE_MORE_BUYER_IN,
    PLACES,
    POOL,
    SEEDS,
    STACK,
    WAYS,
    WEIGHTED,
    Line,
    code_and_seed,
    earns_its_place,
    the_best_combination,
    the_best_single,
    the_lines,
    the_rounds,
    the_seeds_of,
)
from retail.reports.answers import MODEL_COMPARISON, REPLAY, AnswersError
from retail.reports.charts import day_text, in_words
from retail.reports.findings import (
    MINUS,
    FindingsError,
    bullets,
    holds,
    section,
    share,
    table,
    whole,
    wrap,
)

HERE = Path(__file__).parent
PAGE = HERE / "RESULTS.md"
CHARTS = HERE / "charts"
REPOSITORY = "https://github.com/msaiabhinav/Shopper-Recommendation"

# How a single model is called in a sentence. The names of the tables have commas in them,
# which reads badly in a list.
IN_A_SENTENCE = {
    "N3": "the network with 3 layers",
    "N2": "the network with 2 layers",
    "XG": "XGBoost",
    "LG": "LightGBM",
    "GB": "the gradient boosting of scikit-learn",
    "RF": "the random forest",
    "ET": "extra trees",
    "LR": "logistic regression",
}
TREE_ENSEMBLES = tuple(member.code for member in POOL if member.is_a_tree_ensemble)
# How many combinations the tables of the page list.
SHOWN = 10
# How many of the best combinations of one round are looked for among the best of another.
AMONG_THE_BEST = 50

Row = dict[str, object]


# ----------------------------------------------------------------------------------------
# The saved tables of a round
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Scored:
    """What one round counted: every line, week by week."""

    number: int
    name: str
    weeks: tuple[date, ...]
    # For each week, its row of the table of the weeks.
    of_week: dict[date, Row]
    # For each line, by its order, its row of every week.
    weekly: dict[int, dict[date, Row]]
    # For each stack, by the order of its line: the starting point, then a weight per model.
    weights: dict[int, list[Row]]
    # The one row about the round, and where the saved tables came from.
    about: Row
    source: Row

    @property
    def buyers(self) -> int:
        """The scored customers who bought, added up over the weeks of the round."""
        return sum(week["scored_customers_who_bought"] for week in self.of_week.values())

    @property
    def scored(self) -> int:
        return sum(week["scored_customers"] for week in self.of_week.values())

    def found(self, line: Line) -> int:
        """The buyers in the top tenth of a line, added up over the weeks of the round."""
        return sum(
            row["top_tenth_customers_who_bought"] for row in self.weekly[line.order].values()
        )

    def found_in(self, line: Line, week: date) -> int:
        return self.weekly[line.order][week]["top_tenth_customers_who_bought"]

    def all_found(self) -> dict[int, int]:
        """The buyers found by every line, by the order of the line."""
        return {line.order: self.found(line) for line in the_lines()}

    def log_loss(self, line: Line) -> float | None:
        """How far the chances of a line are from what happened. Lower is better.

        The mean over all scored customers of the round, as step 2.2 works it out: the
        value of each week counts with the scored customers of the week.
        """
        if not line.gives_a_chance:
            return None
        weighted = sum(
            row["log_loss_in_millionths"] * self.of_week[week]["scored_customers"]
            for week, row in self.weekly[line.order].items()
        )
        return weighted / self.scored / 1_000_000

    def expected_in_top_tenth(self, line: Line) -> int | None:
        """The buyers that the chances of a line expect in its top tenth, in whole buyers."""
        if not line.gives_a_chance:
            return None
        millionths = sum(
            row["top_tenth_sum_of_scores_in_millionths"] for row in self.weekly[line.order].values()
        )
        return (millionths + 500_000) // 1_000_000

    def expected(self, line: Line) -> int | None:
        """The buyers that the chances of a line expect among all scored customers."""
        if not line.gives_a_chance:
            return None
        millionths = sum(
            row["sum_of_scores_in_millionths"] for row in self.weekly[line.order].values()
        )
        return (millionths + 500_000) // 1_000_000


Rounds = dict[int, Scored]


def as_scored(number: int, saved: dict[str, list[Row]], source: Row) -> Scored:
    """The saved tables of one round, after they were compared with the plan."""
    the_round = the_rounds()[number]
    lines = the_lines()
    told = [
        (row["line_order"], row["kind"], row["way"], row["line_name"], row["models"] or "")
        for row in saved[tables.LINES]
    ]
    planned = [
        (line.order, line.kind, line.way, line.name, " ".join(line.members)) for line in lines
    ]
    holds(told == planned, f"Round {number} measured the {len(lines)} lines of the plan.")
    (about,) = saved[tables.RUN]
    holds(about["round_number"] == number, f"The tables in the folder of round {number} are its.")
    of_week = {row["week_start"]: row for row in saved[tables.WEEKS]}
    holds(
        tuple(sorted(of_week)) == the_round.scored,
        f"Round {number} scored the {len(the_round.scored)} weeks of the plan.",
    )
    weekly: dict[int, dict[date, Row]] = {line.order: {} for line in lines}
    for row in saved[tables.WEEKLY]:
        weekly[row["line_order"]][row["week_start"]] = row
    holds(
        all(tuple(sorted(rows)) == the_round.scored for rows in weekly.values()),
        f"Round {number} has a count for every line in every week.",
    )
    weights: dict[int, list[Row]] = {}
    for row in saved[tables.WEIGHTS]:
        weights.setdefault(row["line_order"], []).append(row)
    stacks = [line for line in lines if line.way == STACK]
    holds(
        all(
            [row["input_name"] for row in weights.get(line.order, [])][1:] == list(line.members)
            for line in stacks
        ),
        f"Round {number} has the weights of every stack.",
    )
    return Scored(number, the_round.name, the_round.scored, of_week, weekly, weights, about, source)


def read(results: Path = RESULTS, smallest_group: int | None = None) -> Rounds:
    """The saved tables of all three rounds."""
    found = {}
    for number, the_round in the_rounds().items():
        more = {} if smallest_group is None else {"smallest_group": smallest_group}
        saved, source = tables.saved(results / the_round.folder, **more)
        found[number] = as_scored(number, saved, source)
    return found


# ----------------------------------------------------------------------------------------
# The lines, by what they are
# ----------------------------------------------------------------------------------------


def line_named(name: str) -> Line:
    (found,) = [line for line in the_lines() if line.name == name]
    return found


def lines_of(way: str) -> list[Line]:
    return [line for line in the_lines() if line.way == way]


def combinations() -> list[Line]:
    return [line for line in the_lines() if line.kind == A_COMBINATION]


def single(model: str) -> Line:
    """The line of one single model: "N3", or "N3.2" for its second random start."""
    (found,) = [line for line in the_lines() if line.kind == A_MODEL and line.members == (model,)]
    return found


def average_of(way: str, models: tuple[str, ...]) -> Line:
    """The plain average of a set of models of the pool, of chances or of places."""
    (found,) = [line for line in lines_of(way) if set(line.members) == set(models)]
    return found


def weighted(percent_of_boosting: int) -> Line:
    """The line that gives XGBoost this share of the weight and the network the rest."""
    if percent_of_boosting == 0:
        return single(NETWORK)
    if percent_of_boosting == 100:
        return single(BOOSTING)
    if percent_of_boosting == 50:
        return average_of(CHANCES, (NETWORK, BOOSTING))
    (found,) = [line for line in lines_of(WEIGHTED) if line.percent[0] == percent_of_boosting]
    return found


def shares_of_boosting() -> tuple[int, ...]:
    """Every share of XGBoost that was tried with the network, from none to all."""
    return tuple(sorted({0, 50, 100, *BOOSTING_PERCENT}))


def in_a_sentence(model: str) -> str:
    """ "the network with 3 layers", or "... from its random start 2"."""
    code, start = code_and_seed(model)
    return IN_A_SENTENCE[code] if start == 1 else f"{IN_A_SENTENCE[code]} from random start {start}"


def what_it_is(line: Line) -> str:
    """A combination in plain words."""
    models = [in_a_sentence(model) for model in line.members]
    if line.way == CHANCES:
        return f"the average of the chances of {in_words(models)}"
    if line.way == PLACES:
        return f"the average of the places that {in_words(models)} give a customer"
    if line.way == WEIGHTED:
        first, second = line.percent
        return (
            f"an average of chances with {first} percent of the weight on {models[0]} and "
            f"{second} percent on {models[1]}"
        )
    if line.way == BAG:
        parts = []
        for group in line.groups:
            code, _ = code_and_seed(group[0])
            parts.append(
                IN_A_SENTENCE[code]
                if len(group) == 1
                else f"{IN_A_SENTENCE[code]} from {len(group)} random starts"
            )
        return f"the average of the chances of {in_words(parts)}"
    if line.way == STACK:
        return f"a stack of {in_words(models)}, in which a small model sets the weights"
    if line.way == CASCADE:
        return f"{models[1]}, given the score of {models[0]} as one more input"
    raise FindingsError(f"{line.name} is no combination.")


# ----------------------------------------------------------------------------------------
# How numbers are written
# ----------------------------------------------------------------------------------------


def per_thousand(more: float, buyers: int) -> float:
    """A difference in buyers, for every 1,000 buyers of the weeks."""
    return 1000 * more / buyers


def signed(number: float, digits: int = 1) -> str:
    """+0.2, 0.0 or a minus sign and 1.3."""
    text = f"{number:+,.{digits}f}"
    if float(text.replace(",", "")) == 0:
        return f"{0:.{digits}f}"
    return text.replace("-", MINUS)


def plain(number: float, digits: int = 2) -> str:
    """A number that can be below nothing, with a real minus sign and without a plus sign."""
    return f"{number:.{digits}f}".replace("-", MINUS)


def lead(found: int, to_beat: int, buyers: int) -> str:
    """A count set against the count to beat, per 1,000 buyers, with its sign."""
    return signed(per_thousand(found - to_beat, buyers))


def more_or_fewer(found: int, to_beat: int) -> str:
    """ "79 more", "12 fewer" or "exactly as many"."""
    if found == to_beat:
        return "exactly as many"
    return f"{whole(abs(found - to_beat))} {'more' if found > to_beat else 'fewer'}"


def for_every_thousand(found: int, to_beat: int, buyers: int) -> str:
    """ "79 more, which is 0.2 for every 1,000 buyers"."""
    if found == to_beat:
        return "exactly as many"
    size = abs(per_thousand(found - to_beat, buyers))
    return f"{more_or_fewer(found, to_beat)}, which is {size:.1f} for every 1,000 buyers"


def round_by_round(rounds: Rounds, one: Line, other: Line, per_1000: bool = False) -> str:
    """ "131 more buyers on the selection weeks, 144 more on the judging weeks and ..."

    How many more buyers one line found than another, in each round. With per_1000 the
    difference for every 1,000 buyers of the round stands in brackets behind each count.
    """
    parts = []
    for scored in rounds.values():
        found, to_beat = scored.found(one), scored.found(other)
        part = more_or_fewer(found, to_beat)
        if not parts:
            part += " buyers"
        part += f" on the {scored.name.lower()}"
        if per_1000 and found != to_beat:
            size = abs(per_thousand(found - to_beat, scored.buyers))
            part += f" ({size:.1f} for every 1,000 buyers)" if len(parts) == 0 else f" ({size:.1f})"
        parts.append(part)
    return in_words(parts)


def needed(buyers: int) -> int:
    """The fewest buyers more that earn a combination its place: one for every 1,000."""
    return -(-buyers // ONE_MORE_BUYER_IN)


def how_far_off(expected: int, bought: int) -> str:
    """A forecast set against what happened: "12.3% too high", "4.0% too low"."""
    if expected == bought:
        return "exactly right"
    if expected > bought:
        return f"{share(expected / bought - 1)} too high"
    return f"{share(1 - expected / bought)} too low"


def place_among(found: dict[int, int], line: Line, others: list[Line]) -> int:
    """The place of a line among others: one more than how many found more buyers."""
    return 1 + sum(1 for other in others if found[other.order] > found[line.order])


def weeks_between(scored: Scored) -> str:
    return f"{day_text(scored.weeks[0])} to {day_text(last_day(scored))}"


def last_day(scored: Scored) -> date:
    from datetime import timedelta

    return scored.weeks[-1] + timedelta(days=6)


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](charts/{name}.png)"


def numbers_of(*names: str) -> str:
    """The line under a section: where its numbers are."""
    files = []
    for the_round in the_rounds().values():
        files += [f"[{name}.csv](results/{the_round.folder}/{name}.csv)" for name in names]
    return wrap(f"The numbers, one file for each round: {in_words(files)}.")


# ----------------------------------------------------------------------------------------
# The outcome: who is the best, and does the best combination earn its place?
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Outcome:
    """What the rule of plan.py names, and what follows from it in each round."""

    single: Line
    combination: Line
    # For each round, whether the combination earned its place in it.
    earned: dict[int, bool]

    @property
    def verdict(self) -> bool:
        """True only if the combination earned its place in every round."""
        return all(self.earned.values())


def outcome_of(rounds: Rounds) -> Outcome:
    """Name the two lines on the selection weeks, and judge them in all three rounds."""
    on_selection = rounds[1].all_found()
    best_single = the_best_single(on_selection)
    best_combination = the_best_combination(on_selection)
    earned = {
        number: earns_its_place(
            scored.found(best_combination), scored.found(best_single), scored.buyers
        )
        for number, scored in rounds.items()
    }
    return Outcome(best_single, best_combination, earned)


def the_better_rule(scored: Scored) -> Line:
    """The simple rule that found more buyers in the round. The first one if they are level."""
    rules = [line for line in the_lines() if line.kind == A_RULE]
    return max(rules, key=scored.found)


def weeks_ahead(scored: Scored, line: Line, of: Line) -> int:
    """In how many weeks of the round a line found more buyers than another."""
    return sum(
        1 for week in scored.weeks if scored.found_in(line, week) > scored.found_in(of, week)
    )


def spread_of_starts(scored: Scored, code: str) -> int:
    """How far the random starts of one model lie apart in a round, in buyers."""
    found = [scored.found(single(model)) for model in the_seeds_of(code)]
    return max(found) - min(found)


def the_pool() -> list[Line]:
    """The single models of the pool, each from the random start of step 2.2."""
    return [single(member.code) for member in POOL]


def the_next_single(scored: Scored, outcome: Outcome) -> Line:
    """The single model of the pool that found the most buyers in a round, after the one to beat.

    If several are level, it is the one that comes first in the list.
    """
    others = [line for line in the_pool() if line != outcome.single]
    return max(others, key=scored.found)


def ahead_of_the_single(scored: Scored, outcome: Outcome) -> list[Line]:
    """The single models of the pool that found more buyers in a round than the one to beat.

    The one with the most buyers comes first.
    """
    to_beat = scored.found(outcome.single)
    ahead = [line for line in the_pool() if scored.found(line) > to_beat]
    return sorted(ahead, key=lambda line: (-scored.found(line), line.order))


def starts_behind_the_next(scored: Scored, outcome: Outcome) -> int | None:
    """From how many of its random starts the single model to beat found fewer buyers in a
    round than the next single model. None if it was trained from one start only."""
    code = outcome.single.members[0]
    if code not in SEEDS:
        return None
    to_reach = scored.found(the_next_single(scored, outcome))
    return sum(1 for model in the_seeds_of(code) if scored.found(single(model)) < to_reach)


def the_first_place_is_firm(rounds: Rounds, outcome: Outcome) -> bool:
    """Whether the single model to beat stands clearly first among the single models.

    It does if it found the most buyers of the pool in the later rounds as well, and if no
    other random start would have put it behind the next single model on the selection
    weeks. For a model with one start only, its lead there has to be larger than what lies
    between the random starts of the network.
    """
    first = rounds[1]
    if any(ahead_of_the_single(scored, outcome) for scored in rounds.values()):
        return False
    behind = starts_behind_the_next(first, outcome)
    if behind is not None:
        return behind == 0
    lead_there = first.found(outcome.single) - first.found(the_next_single(first, outcome))
    return lead_there > spread_of_starts(first, NETWORK)


HEADLINE_YES = "A combination of models earns its place"
HEADLINE_NO = "No combination of models earns its place"


def round_words(numbers: list[int], rounds: Rounds) -> str:
    """ "the selection weeks and the live weeks"."""
    return in_words([f"the {rounds[number].name.lower()}" for number in numbers])


def verdict_in_words(rounds: Rounds, outcome: Outcome) -> str:
    """The first sentences of the page."""
    yes = [number for number, earned in outcome.earned.items() if earned]
    no = [number for number, earned in outcome.earned.items() if not earned]
    bar = (
        f"The bar was set before the experiment ran: one more buyer found for every "
        f"{whole(ONE_MORE_BUYER_IN)} buyers than the best single model, in all three rounds."
    )
    if outcome.verdict:
        return wrap(
            f"**{HEADLINE_YES}.** The best of the {len(combinations())} combinations found "
            f"more buyers than the best single model in every round, and each time by "
            f"enough to pay for the extra work. {bar}"
        )
    if not yes:
        ahead = [
            number
            for number, scored in rounds.items()
            if scored.found(outcome.combination) > scored.found(outcome.single)
        ]
        if len(ahead) == len(rounds):
            how = (
                f"The best of the {len(combinations())} combinations found a few more "
                "buyers than the best single model in every round, but never enough to "
                "pay for the extra work."
            )
        elif ahead:
            how = (
                f"The best of the {len(combinations())} combinations found a few more "
                f"buyers than the best single model on {round_words(ahead, rounds)}, and "
                "not enough to pay for the extra work. In the other weeks it found no "
                "more than the single model."
            )
        else:
            how = (
                f"The best of the {len(combinations())} combinations found no more buyers "
                "than the best single model in any round."
            )
        return wrap(f"**{HEADLINE_NO}.** {how} {bar}")
    return wrap(
        f"**{HEADLINE_NO}.** The best of the {len(combinations())} combinations cleared "
        f"the bar on {round_words(yes, rounds)}, but not on {round_words(no, rounds)}. "
        f"{bar} So by the rule the answer is no."
    )


# ----------------------------------------------------------------------------------------
# The sections of the page
# ----------------------------------------------------------------------------------------


def which_single_is_first(rounds: Rounds, outcome: Outcome) -> str:
    """One fact of the short answer: whether the single model to beat stayed first."""
    best = outcome.single
    later = [rounds[number] for number in rounds if number != 1]
    others = len(POOL) - 1
    counts = [len(ahead_of_the_single(scored, outcome)) for scored in later]
    if not any(counts):
        where = in_words([f"on the {scored.name.lower()}" for scored in later])
        stayed = f"It found the most buyers of the {len(POOL)} single models again {where}."
    else:
        parts = [
            f"on the {scored.name.lower()} {count if count else 'none'}"
            + ("" if place else f" of the other {others} single models found more buyers than it")
            for place, (scored, count) in enumerate(zip(later, counts, strict=True))
        ]
        stayed = f"It did not stay first: {', and '.join(parts)}."
    return (
        f'**Which single model is first:** "{best.name}" was named on the selection '
        f"weeks. {stayed} Section 2 has the counts."
    )


def in_short(rounds: Rounds, outcome: Outcome) -> str:
    first = rounds[1]
    best, combo = outcome.single, outcome.combination
    rule = the_better_rule(first)
    holds(
        first.found(best) > first.found(rule),
        "The best single model found more buyers than the simple rule on the selection weeks.",
    )
    facts = [
        f'**The single model to beat** is "{best.name}". Of the {len(POOL)} single models '
        f"it found the most buyers in its top tenth of the customers on the selection "
        f"weeks: {whole(first.found(best))} of {whole(first.buyers)}, which is "
        f"{share(first.found(best) / first.buyers)}.",
        f'**The best combination** on the selection weeks is "{combo.name}": '
        f"{what_it_is(combo)}. It found {whole(first.found(combo))} buyers: "
        f"{for_every_thousand(first.found(combo), first.found(best), first.buyers)}. To "
        f"earn its place it needed {whole(needed(first.buyers))} more.",
    ]
    for number in (2, 3):
        scored = rounds[number]
        facts.append(
            f"**On the {scored.name.lower()}**, with every model trained anew, the same "
            f"combination found {whole(scored.found(combo))} buyers and the same single "
            f"model {whole(scored.found(best))}: "
            f"{for_every_thousand(scored.found(combo), scored.found(best), scored.buyers)}. "
            f"The bar was {whole(needed(scored.buyers))} more."
        )
    step_to_model = first.found(best) - first.found(rule)
    step_to_combo = first.found(combo) - first.found(best)
    facts.append(
        f'**For scale:** the simple rule "{rule.name}", which needs no model, found '
        f"{whole(first.found(rule))} buyers on the selection weeks. From the rule to the "
        f"best single model it is {whole(step_to_model)} buyers more, "
        f"{per_thousand(step_to_model, first.buyers):.1f} for every 1,000 buyers. From the "
        f"single model to the best combination it is "
        f"{for_every_thousand(first.found(combo), first.found(best), first.buyers)}."
        if step_to_combo
        else f'**For scale:** the simple rule "{rule.name}", which needs no model, found '
        f"{whole(first.found(rule))} buyers on the selection weeks, and the best single "
        f"model {whole(step_to_model)} more."
    )
    spread = spread_of_starts(first, NETWORK)
    facts.append(
        f"**How much is luck:** {SEEDS[NETWORK]} trainings of the network that differ "
        f"only in their random start lie up to {whole(spread)} buyers apart on the "
        f"selection weeks, {per_thousand(spread, first.buyers):.1f} for every 1,000 "
        "buyers. A lead of that size or smaller can be chance."
    )
    facts.append(which_single_is_first(rounds, outcome))

    def row(scored: Scored) -> list[str]:
        the_rule = the_better_rule(scored)
        found_single, found_combo = scored.found(best), scored.found(combo)
        return [
            scored.name,
            whole(scored.buyers),
            whole(scored.found(the_rule)),
            whole(found_single),
            whole(found_combo),
            signed(found_combo - found_single, 0),
            lead(found_combo, found_single, scored.buyers),
            f"{weeks_ahead(scored, combo, best)} of {len(scored.weeks)}",
            "yes" if outcome.earned[scored.number] else "no",
        ]

    return section(
        "## The answer in short",
        verdict_in_words(rounds, outcome),
        bullets(facts),
        table(
            [
                "Round",
                "Buyers with a score",
                "Simple rule",
                "Best single model",
                "Best combination",
                "Buyers more",
                "For every 1,000 buyers",
                "Weeks ahead",
                "Earned its place",
            ],
            [row(scored) for scored in rounds.values()],
        ),
        wrap(
            "Each count is the buyers that a line had in its top tenth of the customers, "
            'added up over the weeks of the round. "Simple rule" is the better of the '
            'two rules of step 2.2 in that round. "Weeks ahead" says in how many weeks '
            "the combination found more buyers than the single model. A combination "
            f"earns its place from +{1000 / ONE_MORE_BUYER_IN:.1f} for every 1,000 buyers on."
        ),
        picture(
            "week_by_week",
            "Line chart over the 32 scored weeks: the share of the week's buyers found in "
            "the top tenth by the simple rule, the best single model and the best "
            "combination.",
        ),
        picture(
            "lead_week_by_week",
            "Line chart over the 32 scored weeks: how many more buyers the best combination "
            "found than the best single model, for every 1,000 buyers of the week.",
        ),
        numbers_of(tables.WEEKLY, tables.WEEKS),
    )


def what_was_tried(rounds: Rounds) -> str:
    codes = table(["Code", "Model"], [[member.code, member.name] for member in POOL], words=2)
    ways = table(
        ["Way", "Combinations"],
        [[way, str(len(lines_of(way)))] for way in WAYS],
    )

    def row(scored: Scored) -> list[str]:
        about = scored.about
        return [
            str(scored.number),
            f"{about['weeks_learned_from']} weeks, {whole(about['customer_weeks_learned_from'])} "
            "customer-weeks",
            f"the last {about['practice_weeks']}",
            f"{scored.name}, {weeks_between(scored)}",
            whole(scored.scored),
            whole(scored.buyers),
        ]

    return section(
        "## What was tried",
        wrap(
            "[README.md](README.md) has the rules, all written before the experiment ran "
            f"on real data. In short: {len(POOL)} single models, {len(combinations())} "
            f"combinations of them in {len(WAYS)} ways, and three rounds in the order of "
            "time. In each round every model learns anew from the weeks before the "
            "scored weeks and never from a scored week. The measure is the one of step "
            "2.2: the buyers with a score who stand in the top tenth of the line of "
            "their week."
        ),
        codes,
        ways,
        table(
            [
                "Round",
                "Learns from",
                "Practice weeks",
                "Scores",
                "Customer-weeks scored",
                "Of them bought",
            ],
            [row(scored) for scored in rounds.values()],
            words=4,
        ),
        wrap(
            "A customer-week is one customer in one week. The names of the combinations "
            'use the codes: "Chances: N3 XG" is the average of the chances of the network '
            "with 3 layers and XGBoost."
        ),
    )


# -- 1. The same counts as the product -----------------------------------------------------


@dataclass(frozen=True)
class Compared:
    """One count of the experiment next to the count that the product saved."""

    where: str
    what: str
    here: int
    there: int
    # For a blend of step 2.2: the name of the same average in the experiment.
    same_as: str = ""
    # True for the count of a line that is a network or holds one.
    of_a_network: bool = False


# The single models that are networks, by their code.
NETWORKS = frozenset(member.code for member in POOL if member.name.startswith("Neural network"))


def holds_a_network(line: Line) -> bool:
    return any(code_and_seed(model)[0] in NETWORKS for model in line.members)


def compared_with_the_product(rounds: Rounds, product: dict[str, list[Row]]) -> list[Compared]:
    """Every count that both the experiment and the saved tables of the product hold."""
    found: list[Compared] = []
    contest = product["propensity_contest"]
    first = rounds[1]
    code_of = {member.name: member.code for member in POOL}
    (some_row,) = contest[:1]
    found.append(
        Compared(first.name, "Customer-weeks scored", first.scored, some_row["customer_weeks"])
    )
    found.append(
        Compared(
            first.name, "Customer-weeks that bought", first.buyers,
            some_row["customer_weeks_that_bought"],
        )
    )  # fmt: skip
    by_name = {line.name: line for line in the_lines() if line.kind != A_COMBINATION}
    for row in contest:
        members = [row[f"member_{place}"] for place in (1, 2, 3) if row[f"member_{place}"]]
        if row["candidate"] in by_name:
            line, same_as = by_name[row["candidate"]], ""
        elif members and all(member in code_of for member in members):
            line = average_of(CHANCES, tuple(code_of[member] for member in members))
            same_as = line.name
        else:
            # A candidate of step 2.2 that the experiment does not train.
            continue
        found.append(
            Compared(
                first.name,
                row["candidate"],
                first.found(line),
                row["top_tenth_customer_weeks_that_bought"],
                same_as,
                holds_a_network(line),
            )
        )
    (model,) = product["propensity_model"]
    holds(
        model["model"] in by_name,
        "The best model of step 2.2 is one of the single models of the experiment.",
    )
    the_model = by_name[model["model"]]
    columns = {
        "model": the_model,
        "most_often": by_name["Bought most often"],
        "most_recent": by_name["Bought most recently"],
    }
    for scored, weekly, forecast in (
        (rounds[2], product["propensity_lift_weekly"], False),
        (rounds[3], product["replay_weekly"], True),
    ):
        by_week = {row["week_start"]: row for row in weekly}
        holds(
            tuple(sorted(by_week)) == scored.weeks,
            f"The saved tables of the product hold the {scored.name.lower()}.",
        )
        found.append(
            Compared(
                scored.name, "Customer-weeks scored", scored.scored,
                sum(row["scored_customers"] for row in weekly),
            )
        )  # fmt: skip
        found.append(
            Compared(
                scored.name, "Customer-weeks that bought", scored.buyers,
                sum(row["scored_customers_who_bought"] for row in weekly),
            )
        )  # fmt: skip
        for column, line in columns.items():
            found.append(
                Compared(
                    scored.name,
                    line.name,
                    scored.found(line),
                    sum(row[f"top_tenth_customers_who_bought_{column}"] for row in weekly),
                    of_a_network=holds_a_network(line),
                )
            )
        if forecast:
            found.append(
                Compared(
                    scored.name,
                    f"{the_model.name}: buyers it expected",
                    sum(
                        (scored.weekly[the_model.order][week]["sum_of_scores_in_millionths"]
                         + 500_000) // 1_000_000
                        for week in scored.weeks
                    ),
                    sum(row["scored_customers_expected_to_buy"] for row in weekly),
                    of_a_network=holds_a_network(the_model),
                )
            )  # fmt: skip
            found.append(
                Compared(
                    scored.name,
                    f"{the_model.name}: buyers it expected in its top tenth",
                    sum(
                        (scored.weekly[the_model.order][week][
                            "top_tenth_sum_of_scores_in_millionths"] + 500_000) // 1_000_000
                        for week in scored.weeks
                    ),
                    sum(row["top_tenth_customers_expected_to_buy"] for row in weekly),
                    of_a_network=holds_a_network(the_model),
                )
            )  # fmt: skip
    return found


def why_a_count_differs(same: list[Compared], differ: list[Compared]) -> str:
    """What the page says when both read the same data and a model still counts differently."""
    without_a_network = [one for one in same if not one.of_a_network]
    if all(one.of_a_network for one in differ) and without_a_network:
        return (
            "Every count that differs is of a line with a network in it, and all "
            f"{len(without_a_network)} counts without a network are the same. A network "
            "can end a little elsewhere when it learns on another kind of processor: "
            "[README.md](README.md) says why. The product does not say which processor "
            "its run had, so this is the likely reason and not a measured one. "
        )
    return (
        "Where a model comes out a little different on a second training, its count "
        "shows how much of it is settled by the machine and by chance. "
    )


def counts_like_the_product(rounds: Rounds, product: dict[str, list[Row]]) -> str:
    compared = compared_with_the_product(rounds, product)
    same = [one for one in compared if one.here == one.there]
    differ = [one for one in compared if one.here != one.there]
    if not differ:
        said = (
            f"**All {len(compared)} counts are the same.** The experiment trains every "
            "model anew, on another machine, and reads the data through the code of the "
            "product. That it arrives at the very counts of step 2.2 and step 2.3 says "
            "that it reads, learns and counts as the product does."
        )
    else:
        largest = max(differ, key=lambda one: abs(one.here - one.there))
        rows_that_bought = {"Customer-weeks scored", "Customer-weeks that bought"}
        said = (
            f"**{len(same)} of the {len(compared)} counts are the same, and "
            f"{len(differ)} {'differs' if len(differ) == 1 else 'differ'}.** The largest "
            "difference is "
            f"{whole(abs(largest.here - largest.there))}: {largest.what}, "
            f"{largest.where.lower()}. "
            + (
                "The counts of the customers and of the buyers themselves differ, so the "
                "two did not read the same data. "
                if any(one.what in rows_that_bought for one in differ)
                else "The scored customers and the buyers are the same in both, so the "
                "two read the same data. The experiment trains every model anew, on "
                "another machine. " + why_a_count_differs(same, differ)
            )
            + "The table shows every count as it is."
        )
    blends = [f'"{one.what}" is "{one.same_as}"' for one in compared if one.same_as]
    names = {member.name for member in POOL}
    shared = [one for one in compared if one.where == rounds[1].name and one.what in names]
    return section(
        "## 1. Does the experiment count like the product?",
        wrap(
            f"{len(shared)} of the single models, the two simple rules and {len(blends)} "
            "of the averages are also in step 2.2, and the best model of step 2.2 was "
            "scored on the judging weeks and on the live weeks by the product. So the "
            "counts of the experiment can be set next to the saved counts of the product."
        ),
        wrap(said),
        table(
            ["Weeks", "What is counted", "The experiment", "The product", "Difference"],
            [
                [
                    one.where,
                    one.what,
                    whole(one.here),
                    whole(one.there),
                    signed(one.here - one.there, 0),
                ]
                for one in compared
            ],
            words=2,
        ),
        wrap(
            f"A blend of step 2.2 is an average of chances here: {in_words(blends)}. The "
            "counts of the product: "
            "[propensity_contest.csv](../../reports/model_comparison/propensity_contest.csv), "
            "[propensity_lift_weekly.csv]"
            "(../../reports/model_comparison/propensity_lift_weekly.csv) and "
            "[replay_weekly.csv](../../reports/replay/replay_weekly.csv)."
        ),
    )


# -- 2. Luck ---------------------------------------------------------------------------------


def ahead_in_words(scored: Scored, outcome: Outcome) -> str:
    """ "on the judging weeks "LightGBM, 500 trees" found 394 more buyers than it and ..."

    Which single models found more buyers in a round than the single model to beat, or
    that none did.
    """
    to_beat = scored.found(outcome.single)
    where = f"on the {scored.name.lower()}"
    ahead = ahead_of_the_single(scored, outcome)
    if not ahead:
        return f"{where} it found the most buyers of the {len(POOL)} single models again"
    parts = [
        f'"{line.name}" found {whole(scored.found(line) - to_beat)} more buyers than it'
        if place == 0
        else f'"{line.name}" {whole(scored.found(line) - to_beat)} more'
        for place, line in enumerate(ahead)
    ]
    return f"{where} {in_words(parts)}"


def among_the_single_models(rounds: Rounds, outcome: Outcome) -> str:
    """How firm the first place of the single model to beat is among the single models.

    This passage was added after rounds 1 and 2 had been read and before round 3 had ended:
    README.md says why. It reports counts and changes no rule.
    """
    first = rounds[1]
    best, combo = outcome.single, outcome.combination
    next_one = the_next_single(first, outcome)
    gap = first.found(best) - first.found(next_one)
    holds(gap >= 0, "The single model to beat found the most buyers on the selection weeks.")
    sentences = [
        "The same yardstick fits the single models themselves. "
        f'"{best.name}" was named as the single model to beat on the selection weeks.'
    ]
    if gap:
        sentences.append(
            f"There it found {whole(gap)} more buyers than the next single model, "
            f'"{next_one.name}".'
        )
    else:
        sentences.append(
            f'There the next single model, "{next_one.name}", found exactly as many '
            "buyers, and the rule takes the one that comes first in the list."
        )
    behind = starts_behind_the_next(first, outcome)
    if behind is None:
        spread = spread_of_starts(first, NETWORK)
        how = "more than" if spread > gap else "less than" if spread < gap else "as many as"
        sentences.append(
            f"Between the random starts of the network lie {whole(spread)} buyers on those "
            f"weeks, which is {how} that lead."
        )
    elif behind:
        starts = SEEDS[best.members[0]]
        sentences.append(
            f"From {behind} of its {starts} random starts the same model found fewer "
            "buyers there than that next model. So which of the two comes first on those "
            "weeks hangs on the random start."
        )
    else:
        starts = SEEDS[best.members[0]]
        sentences.append(
            f"From none of its {starts} random starts did the same model find fewer "
            "buyers there than that next model."
        )
    later = [rounds[number] for number in rounds if number != 1]
    if any(ahead_of_the_single(scored, outcome) for scored in later):
        sentences.append(
            "It was not the single model with the most buyers in every round: "
            + ", and ".join(ahead_in_words(scored, outcome) for scored in later)
            + "."
        )
        parts = []
        for scored in rounds.values():
            the_most = the_best_single(scored.all_found())
            part = more_or_fewer(scored.found(combo), scored.found(the_most))
            if not parts:
                part += " buyers"
            parts.append(f"{part} on the {scored.name.lower()}")
        sentences.append(
            "Which single model finds the most buyers in a round is known only "
            "afterwards, so it is a harder bar than the one of the rule. Set against it, "
            f'the best combination, "{combo.name}", found {in_words(parts)}.'
        )
    else:
        where = in_words([f"on the {scored.name.lower()}" for scored in later])
        sentences.append(
            f"It found the most buyers of the {len(POOL)} single models again {where}."
        )
    return " ".join(sentences)


def the_luck_of_the_start(rounds: Rounds, outcome: Outcome) -> str:
    rows = []
    for code in SEEDS:
        for number, model in enumerate(the_seeds_of(code), start=1):
            line = single(model)
            cells = [BY_CODE[code].name, f"start {number}"]
            for scored in rounds.values():
                first_start = scored.found(single(code))
                cells.append(whole(scored.found(line)))
                cells.append(
                    "" if number == 1 else lead(scored.found(line), first_start, scored.buyers)
                )
            rows.append(cells)
    spreads = []
    for code in SEEDS:
        parts = [
            f"{whole(spread_of_starts(scored, code))} buyers on the {scored.name.lower()} "
            f"({per_thousand(spread_of_starts(scored, code), scored.buyers):.1f} for every "
            "1,000 buyers)"
            for scored in rounds.values()
        ]
        spreads.append(
            f"Between the best and the worst of the {SEEDS[code]} starts of "
            f"{IN_A_SENTENCE[code]} lie {in_words(parts)}."
        )
    first = rounds[1]
    gap = first.found(outcome.combination) - first.found(outcome.single)
    spread = spread_of_starts(first, NETWORK)
    if gap > spread:
        set_against = (
            f"The best combination is {whole(gap)} buyers ahead of the single model on "
            f"the selection weeks. That is more than the {whole(spread)} buyers that lie "
            "between the starts of the network, so it is more than the luck of one start."
        )
    else:
        set_against = (
            f"The best combination is {whole(max(gap, 0))} buyers ahead of the single "
            f"model on the selection weeks. Between the starts of the network alone lie "
            f"{whole(spread)} buyers. So a lead of that size is no more than what another "
            "random start of the same model can bring."
        )
    header = ["Model", "Random start"]
    for scored in rounds.values():
        header += [scored.name, "against start 1"]
    return section(
        "## 2. How much is luck? The same model from another random start",
        wrap(
            "The network draws its starting weights by chance, and XGBoost draws the rows "
            "and inputs of each tree. Train the same model again from another random "
            "start, with nothing else changed, and it finds a slightly different set of "
            "buyers. How far the starts lie apart is the yardstick for every other "
            "difference on this page: a lead that is smaller can be chance. Start 1 is "
            "the start of step 2.2."
        ),
        table(header, rows, words=2),
        wrap('"Against start 1" is the difference in buyers for every 1,000 buyers of the round.'),
        wrap(" ".join(spreads)),
        wrap(set_against),
        wrap(among_the_single_models(rounds, outcome)),
    )


# -- 3. The best combinations ------------------------------------------------------------------


def the_best_combinations(rounds: Rounds, outcome: Outcome) -> str:
    combos = combinations()
    found = {number: scored.all_found() for number, scored in rounds.items()}
    best = outcome.single
    on_selection = sorted(
        combos, key=lambda line: (-found[1][line.order], len(line.members), line.order)
    )
    holds(on_selection[0] == outcome.combination, "The best combination heads the list.")

    def row(place: int, line: Line) -> list[str]:
        cells = [str(place), line.name, str(len(line.members))]
        for number, scored in rounds.items():
            cells.append(lead(found[number][line.order], found[number][best.order], scored.buyers))
            if number > 1:
                cells.append(str(place_among(found[number], line, combos)))
        return cells

    ahead = {
        number: [line for line in combos if found[number][line.order] > found[number][best.order]]
        for number in rounds
    }
    cleared = {
        number: [
            line
            for line in combos
            if earns_its_place(found[number][line.order], found[number][best.order], scored.buyers)
        ]
        for number, scored in rounds.items()
    }
    always_ahead = [line for line in combos if all(line in ahead[number] for number in rounds)]
    always_cleared = [line for line in combos if all(line in cleared[number] for number in rounds)]
    # The same two counts against the single model that found the most buyers in the round
    # itself. These two lines were added after all three rounds had been read: README.md
    # says why.
    the_most = {number: the_best_single(found[number]) for number in rounds}
    ahead_of_the_most = {
        number: [
            line
            for line in combos
            if found[number][line.order] > found[number][the_most[number].order]
        ]
        for number in rounds
    }
    cleared_the_most = {
        number: [
            line
            for line in combos
            if earns_its_place(
                found[number][line.order], found[number][the_most[number].order], scored.buyers
            )
        ]
        for number, scored in rounds.items()
    }
    counts = table(
        ["Of the 517 combinations", *(scored.name for scored in rounds.values()), "All three"],
        [
            [
                "Found more buyers than the best single model",
                *(str(len(ahead[number])) for number in rounds),
                str(len(always_ahead)),
            ],
            [
                "Cleared the bar of one more buyer for every 1,000",
                *(str(len(cleared[number])) for number in rounds),
                str(len(always_cleared)),
            ],
            [
                "Found more buyers than the single model with the most buyers of the round",
                *(str(len(ahead_of_the_most[number])) for number in rounds),
                str(
                    sum(
                        1
                        for line in combos
                        if all(line in ahead_of_the_most[number] for number in rounds)
                    )
                ),
            ],
            [
                "Cleared the bar against that model",
                *(str(len(cleared_the_most[number])) for number in rounds),
                str(
                    sum(
                        1
                        for line in combos
                        if all(line in cleared_the_most[number] for number in rounds)
                    )
                ),
            ],
        ],
    ).replace("517", str(len(combos)))
    if all(the_most[number] == best for number in rounds):
        against_the_most = (
            "The single model to beat also found the most buyers of the single models in "
            "every round, so the last two lines of the table repeat the first two."
        )
    else:
        names = in_words(
            [
                f'"{the_most[number].name}" on the {scored.name.lower()}'
                for number, scored in rounds.items()
            ]
        )
        against_the_most = (
            "The last two lines of the table set every combination against the single "
            f"model that found the most buyers in the round itself: {names}. That model "
            "is known only afterwards, so the rule does not use it."
        )
    if always_cleared:
        fewest = min(len(line.members) for line in always_cleared)
        smallest = [line for line in always_cleared if len(line.members) == fewest]
        names = in_words([chr(34) + line.name + chr(34) for line in smallest[:SHOWN]])
        by_chance = (
            "With so many tries, some combinations clear a bar by chance in any three sets "
            "of weeks. That is why the rule names one combination in advance, on the "
            "selection weeks, and judges that one."
        )
        the_best_is_among_them = outcome.combination in always_cleared
        if len(always_cleared) == 1:
            after = f"1 combination cleared the bar in all three rounds: {names}. " + (
                "It is the best combination of the selection weeks."
                if the_best_is_among_them
                else f"It is not the best combination of the selection weeks. {by_chance}"
            )
        else:
            after = (
                f"{len(always_cleared)} combinations cleared the bar in all three rounds. "
                + (
                    f"The one with the fewest models, {fewest}, is {names}. "
                    if len(smallest) == 1
                    else f"The ones with the fewest models, {fewest}, are: {names}"
                    f"{' and others' if len(smallest) > SHOWN else ''}. "
                )
                + (
                    "The best combination of the selection weeks is one of the "
                    f"{len(always_cleared)}."
                    if the_best_is_among_them
                    else "The best combination of the selection weeks is not one of the "
                    f"{len(always_cleared)}. {by_chance}"
                )
            )
    else:
        after = "No combination cleared the bar in all three rounds."
    second, third = rounds[2], rounds[3]
    # The combination with the most buyers in each of the later rounds. If several found
    # equally many, the one that comes first in the plan.
    first_of = {
        number: max(combos, key=lambda line: (found[number][line.order], -line.order))
        for number in (2, 3)
    }
    return section(
        "## 3. The best combinations",
        wrap(
            f"The {SHOWN} combinations that found the most buyers on the selection weeks, "
            "and what became of them afterwards. Every figure is the buyers more than "
            f'the best single model, "{best.name}", for every 1,000 buyers of the round. '
            f'"Place" is the place among the {len(combos)} combinations in that round.'
        ),
        table(
            [
                "Place",
                "Combination",
                "Models",
                "Selection weeks",
                "Judging weeks",
                "Place",
                "Live weeks",
                "Place",
            ],
            [row(place, line) for place, line in enumerate(on_selection[:SHOWN], start=1)],
            words=2,
        ),
        counts,
        wrap(after),
        wrap(the_first_place_later(outcome.combination, first_of[2], first_of[3], second, third)),
        wrap(against_the_most),
        numbers_of(tables.WEEKLY, tables.LINES),
    )


def the_first_place_later(
    named: Line, on_second: Line, on_third: Line, second: Scored, third: Scored
) -> str:
    """Which combination found the most buyers in each of the two later rounds."""
    if on_second == named and on_third == named:
        return (
            f"The same combination also found the most buyers of all on the "
            f"{second.name.lower()} and on the {third.name.lower()}."
        )
    return (
        f"The combination that found the most buyers on the {second.name.lower()} is "
        f'"{on_second.name}", and on the {third.name.lower()} "{on_third.name}". '
        "They are named here only to show how the first place moves from one set of "
        "weeks to the next. A combination that is picked on the weeks it is judged "
        "on has luck on its side."
    )


# -- 4. XGBoost with the network ---------------------------------------------------------------


def boosting_with_the_network(rounds: Rounds) -> str:
    network, boosting = single(NETWORK), single(BOOSTING)
    shown = [
        network,
        boosting,
        average_of(CHANCES, (NETWORK, BOOSTING)),
        average_of(PLACES, (NETWORK, BOOSTING)),
        *lines_of(WEIGHTED),
        *[line for line in lines_of(STACK) if set(line.members) == {NETWORK, BOOSTING}],
        *lines_of(CASCADE),
        *[line for line in lines_of(BAG) if "LG" not in line.members],
    ]

    def row(line: Line) -> list[str]:
        cells = [line.name]
        for scored in rounds.values():
            cells.append(whole(scored.found(line)))
            cells.append(
                ""
                if line == network
                else lead(scored.found(line), scored.found(network), scored.buyers)
            )
        return cells

    header = ["Line"]
    for scored in rounds.values():
        header += [scored.name, "against the network"]

    def the_best_mix(scored: Scored) -> str:
        """Which weight of XGBoost found the most buyers in a round. Less XGBoost if level."""
        best = max(
            shares_of_boosting(), key=lambda percent: (scored.found(weighted(percent)), -percent)
        )
        ahead = more_or_fewer(scored.found(weighted(best)), scored.found(network))
        if best == 0:
            return f"on the {scored.name.lower()} no mix found more buyers than the network alone"
        if best == 100:
            return (
                f"on the {scored.name.lower()} XGBoost alone found more buyers than every "
                f"mix, {ahead} than the network alone"
            )
        return (
            f"on the {scored.name.lower()} the mix with {best} percent XGBoost found the "
            f"most buyers, {ahead} than the network alone"
        )

    said = [the_best_mix(scored) for scored in rounds.values()]
    (the_stack,) = [line for line in lines_of(STACK) if set(line.members) == {NETWORK, BOOSTING}]

    def weights_row(scored: Scored) -> list[str]:
        learned = scored.weights[the_stack.order]
        return [scored.name, *(plain(row["weight_in_millionths"] / 1_000_000) for row in learned)]

    return section(
        "## 4. XGBoost together with the network",
        wrap(
            "The owner named this pair. It was put together in every way of the "
            "experiment: as a plain average of chances and of places, with eight other "
            "weights, as a stack, as a cascade in both directions, and with each of the "
            "two trained from several random starts. Each count is the buyers found in "
            "the top tenth, and next to it stands the difference to the network alone, "
            "for every 1,000 buyers of the round."
        ),
        table(header, [row(line) for line in shown]),
        picture(
            "weight_of_boosting",
            "Line chart: buyers found for every 1,000 buyers, set against the network "
            "alone, as the weight of XGBoost in the average goes from none to all. One "
            "line for each round.",
        ),
        wrap(
            "The chart walks from the network alone, at the left, to XGBoost alone, at "
            f"the right. Read from the counts: {'; '.join(said)}."
        ),
        wrap(
            f'What the stack "{the_stack.name}" learned in the practice of each round. '
            "A weight says how strongly the score of a model moves the answer of the "
            "stack, and the starting point shifts all chances up or down:"
        ),
        table(
            ["Round", "Starting point", *(BY_CODE[code].name for code in the_stack.members)],
            [weights_row(scored) for scored in rounds.values()],
        ),
        numbers_of(tables.WEEKLY, tables.WEIGHTS),
    )


# -- 5. Ensembles of trees ---------------------------------------------------------------------


def of_trees_only(line: Line) -> bool:
    return all(code_and_seed(model)[0] in TREE_ENSEMBLES for model in line.members)


def ensembles_of_trees(rounds: Rounds, outcome: Outcome) -> str:
    first = rounds[1]
    trees = [single(code) for code in TREE_ENSEMBLES]
    best_tree = max(trees, key=first.found)
    combos = [line for line in combinations() if of_trees_only(line)]
    on_selection = sorted(
        combos, key=lambda line: (-first.found(line), len(line.members), line.order)
    )
    best_combo = on_selection[0]

    def tree_row(line: Line) -> list[str]:
        cells = [line.name]
        for scored in rounds.values():
            cells += [whole(scored.found(line)), share(scored.found(line) / scored.buyers)]
        return cells

    def combo_row(line: Line) -> list[str]:
        cells = [line.name]
        for scored in rounds.values():
            cells.append(lead(scored.found(line), scored.found(best_tree), scored.buyers))
            cells.append(lead(scored.found(line), scored.found(outcome.single), scored.buyers))
        return cells

    header_trees, header_combos = ["Tree ensemble"], ["Combination of tree ensembles"]
    for scored in rounds.values():
        header_trees += [scored.name, "Share of the buyers"]
        header_combos += [
            f"{scored.name}: against the best tree ensemble",
            "against the best model",
        ]
    forest, extra = single("RF"), single("ET")
    return section(
        "## 5. Ensembles of trees",
        wrap(
            f"Five of the single models are ensembles of trees themselves: "
            f"{in_words([BY_CODE[code].name for code in TREE_ENSEMBLES])}. First each one "
            "alone:"
        ),
        table(header_trees, [tree_row(line) for line in trees]),
        wrap(
            f'"Extra trees" is the one model that step 2.2 did not have. Set against the '
            f"random forest, whose settings it has, it found "
            f"{round_by_round(rounds, extra, forest)}."
        ),
        wrap(
            f"Then the tree ensembles together. {len(combos)} of the combinations hold "
            "tree ensembles only: every set of two or more of the five, averaged in two "
            "ways, two stacks, and XGBoost from several random starts. The best of them "
            f"on the selection weeks, set against the best tree ensemble alone, "
            f'"{best_tree.name}", and against the best single model of all, '
            f'"{outcome.single.name}". Buyers more for every 1,000 buyers:'
        ),
        table(header_combos, [combo_row(line) for line in on_selection[:SHOWN]]),
        wrap(
            f"Set against the best tree ensemble alone, the best combination of tree "
            f'ensembles, "{best_combo.name}", found '
            f"{round_by_round(rounds, best_combo, best_tree, per_1000=True)}."
        ),
        numbers_of(tables.WEEKLY),
    )


# -- 6. The six ways -----------------------------------------------------------------------------


def the_six_ways(rounds: Rounds, outcome: Outcome) -> str:
    first = rounds[1]
    best = outcome.single

    def row(way: str) -> list[str]:
        lines = lines_of(way)
        top = min(lines, key=lambda line: (-first.found(line), len(line.members), line.order))
        always = [
            line
            for line in lines
            if all(scored.found(line) > scored.found(best) for scored in rounds.values())
        ]
        return [
            way,
            top.name,
            str(len(lines)),
            str(len(always)),
            *(
                lead(scored.found(top), scored.found(best), scored.buyers)
                for scored in rounds.values()
            ),
        ]

    pairs = [(average_of(CHANCES, line.members), line) for line in lines_of(PLACES)]
    places_ahead = [
        f"{sum(1 for chances, places in pairs if scored.found(places) > scored.found(chances))} "
        f"on the {scored.name.lower()}"
        for scored in rounds.values()
    ]
    return section(
        "## 6. The six ways side by side",
        wrap(
            "For each way: its best combination on the selection weeks, how many "
            "combinations of the way were tried, and how many of them found more buyers "
            f'than the best single model, "{best.name}", in all three rounds. The last '
            "three columns are the buyers more of the best combination of the way, for "
            "every 1,000 buyers."
        ),
        table(
            [
                "Way",
                "Its best on the selection weeks",
                "Tried",
                "Ahead in all three rounds",
                *(scored.name for scored in rounds.values()),
            ],
            [row(way) for way in WAYS],
            words=2,
        ),
        picture(
            "the_six_ways",
            "Three panels, one for each round. In each, every combination is a dot in the "
            "row of its way, placed by how many more buyers it found than the best single "
            "model for every 1,000 buyers.",
        ),
        wrap(
            "An average of places uses only the order that each model gives the "
            "customers, an average of chances also how far apart the chances are. Of the "
            f"{len(pairs)} sets of models that were averaged in both ways, the average "
            f"of places found more buyers than the average of chances in "
            f"{in_words(places_ahead)}."
        ),
        numbers_of(tables.WEEKLY, tables.LINES),
    )


# -- 7. More models ------------------------------------------------------------------------------


def more_models(rounds: Rounds, outcome: Outcome) -> str:
    best = outcome.single
    averages = lines_of(CHANCES)
    sizes = sorted({len(line.members) for line in averages})

    def cells_of(lines: list[Line]) -> list[str]:
        cells = [str(len(lines))]
        for scored in rounds.values():
            found = [scored.found(line) for line in lines]
            middle = statistics.median(found)
            cells.append(signed(per_thousand(middle - scored.found(best), scored.buyers)))
            cells.append(lead(max(found), scored.found(best), scored.buyers))
        return cells

    header = ["Combinations"]
    for scored in rounds.values():
        header += [f"{scored.name}: the middle one", "the best one"]
    with_network = [line for line in averages if NETWORK in line.members]
    without = [line for line in averages if NETWORK not in line.members]
    return section(
        "## 7. Do more models find more buyers?",
        wrap(
            f'The {len(averages)} averages of chances, by how many models they hold. "The '
            'middle one" is the combination in the middle of its row when they are put '
            "in order: half found more and half found fewer. All figures are buyers more "
            f'than the best single model, "{best.name}", for every 1,000 buyers.'
        ),
        table(
            ["Models in the average", *header],
            [
                [str(size), *cells_of([line for line in averages if len(line.members) == size])]
                for size in sizes
            ],
        ),
        wrap("And the same averages by whether the network with 3 layers is one of their models:"),
        table(
            ["Averages of chances", *header],
            [
                ["With the network with 3 layers", *cells_of(with_network)],
                ["Without it", *cells_of(without)],
            ],
        ),
        numbers_of(tables.WEEKLY, tables.LINES),
    )


# -- 8. Does a lead carry over? ------------------------------------------------------------------


def carries_over(rounds: Rounds, outcome: Outcome) -> str:
    combos = combinations()
    found = {number: [scored.found(line) for line in combos] for number, scored in rounds.items()}

    def agreement(one: int, other: int) -> float:
        return float(spearmanr(found[one], found[other]).statistic)

    def among_the_best(one: int, other: int) -> int:
        def best_of(number: int) -> set[int]:
            order = sorted(range(len(combos)), key=lambda place: (-found[number][place], place))
            return set(order[:AMONG_THE_BEST])

        return len(best_of(one) & best_of(other))

    all_found = {number: scored.all_found() for number, scored in rounds.items()}
    places = [
        f"place {place_among(all_found[number], outcome.combination, combos)} on the "
        f"{rounds[number].name.lower()}"
        for number in (2, 3)
    ]
    return section(
        "## 8. Does a lead on the selection weeks carry over?",
        wrap(
            "If a combination were truly better, it would be ahead again on later weeks. "
            "If its lead were luck, its place on the selection weeks would say little "
            f"about its place afterwards. The best combination of the selection weeks, "
            f'"{outcome.combination.name}", stands at {in_words(places)}, of '
            f"{len(combos)}."
        ),
        picture(
            "carries_over",
            "Two scatter charts. Each dot is one combination: its lead over the best "
            "single model on the selection weeks, set against its lead on the judging "
            "weeks in the left chart and on the live weeks in the right chart.",
        ),
        table(
            [
                "Two rounds",
                "How well the two orders agree",
                f"Of the {AMONG_THE_BEST} best in one, in the {AMONG_THE_BEST} best of the other",
            ],
            [
                [
                    f"{rounds[one].name} and {rounds[other].name.lower()}",
                    f"{agreement(one, other):.2f}",
                    str(among_the_best(one, other)),
                ]
                for one, other in ((1, 2), (1, 3), (2, 3))
            ],
        ),
        wrap(
            f'"How well the two orders agree" puts the {len(combos)} combinations in '
            "order by the buyers they found, once for each of the two rounds, and "
            "compares the two orders. 1.00 means the very same order, 0.00 means that "
            "one order says nothing about the other. Much of what the orders agree on is "
            "which models a combination holds: a combination of weak models stays behind "
            "in every round. It says less about the small differences at the top."
        ),
        numbers_of(tables.WEEKLY),
    )


# -- 9. Chances ----------------------------------------------------------------------------------


def as_chances(rounds: Rounds, outcome: Outcome) -> str:
    chance_lines = [line for line in the_lines() if line.gives_a_chance]
    shown: list[Line] = []
    for line in (
        outcome.single,
        single(NETWORK),
        single(BOOSTING),
        average_of(CHANCES, (NETWORK, BOOSTING)),
        *[line for line in lines_of(STACK) if set(line.members) == {NETWORK, BOOSTING}],
        lines_of(STACK)[-1],
        [line for line in lines_of(BAG) if line.members == the_seeds_of(NETWORK)][0],
        *lines_of(CASCADE),
        outcome.combination,
    ):
        if line.gives_a_chance and line not in shown:
            shown.append(line)

    def loss_row(line: Line) -> list[str]:
        return [line.name, *(f"{scored.log_loss(line):.4f}" for scored in rounds.values())]

    def forecast_row(line: Line) -> list[str]:
        cells = [line.name]
        for scored in rounds.values():
            cells.append(how_far_off(scored.expected(line), scored.buyers))
            cells.append(how_far_off(scored.expected_in_top_tenth(line), scored.found(line)))
        return cells

    lowest = [
        f'"{min(chance_lines, key=lambda line: (scored.log_loss(line), line.order)).name}" '
        f"on the {scored.name.lower()}"
        for scored in rounds.values()
    ]
    header = ["Line"]
    for scored in rounds.values():
        header += [f"{scored.name}: all scored customers", "its top tenth"]
    no_chance = (
        f' The best combination, "{outcome.combination.name}", is not in the tables: an '
        "average of places gives an order of the customers and no chance."
        if not outcome.combination.gives_a_chance
        else ""
    )
    return section(
        "## 9. Are the combined scores better as chances?",
        wrap(
            "Up to here a score was used only to put the customers in order. A score can "
            "also be read as a chance: 0.2 should mean that one in five such customers "
            "buys. Step 2.3 found that the scores of the network are good as an order "
            "and less sure as chances, above all in the top tenth. Two read-outs say how "
            "good the chances of a line are. The log loss measures how far the chances "
            "are from what happened, customer by customer, and lower is better. The "
            "forecast adds the chances up: that is how many buyers the line expected, "
            "and it is set against the buyers there were." + no_chance
        ),
        wrap("The log loss:"),
        table(
            ["Line", *(scored.name for scored in rounds.values())],
            [loss_row(line) for line in shown],
        ),
        wrap(
            f"Of all {len(chance_lines)} lines that give a chance, the lowest log loss has "
            f"{in_words(lowest)}."
        ),
        wrap("The forecast, set against what happened:"),
        table(header, [forecast_row(line) for line in shown]),
        wrap(
            "A stack learns its weights and its starting point from scores for weeks "
            "that its models had not learned from. So it can put right chances that are "
            "too high or too low as a whole, which a plain average cannot."
        ),
        numbers_of(tables.WEEKLY),
    )


# -- What it means ---------------------------------------------------------------------------------


def single_models_past_the_bar(rounds: Rounds, outcome: Outcome) -> list[tuple[Scored, Line]]:
    """The single models that were ahead of the one to beat in a later round by as much as
    the experiment asks of a combination. Each with its round, the earliest round first."""
    best = outcome.single
    return [
        (scored, line)
        for number, scored in rounds.items()
        if number != 1
        for line in ahead_of_the_single(scored, outcome)
        if earns_its_place(scored.found(line), scored.found(best), scored.buyers)
    ]


def the_single_models_in_words(rounds: Rounds, outcome: Outcome) -> str:
    """What the experiment says about the first place among the single models.

    Added after rounds 1 and 2 had been read and before round 3 had ended: README.md says
    why.
    """
    first = rounds[1]
    best = outcome.single
    behind = starts_behind_the_next(first, outcome)
    if the_first_place_is_firm(rounds, outcome):
        more = (
            ""
            if behind is None
            else ", and on the selection weeks none of its "
            f"{SEEDS[best.members[0]]} random starts fell behind the next single model"
        )
        return (
            f'The first place among the single models held. "{best.name}" found the most '
            f"buyers of the {len(POOL)} single models in all three rounds{more}."
        )
    reasons = []
    if behind:
        reasons.append(
            f"from {behind} of its {SEEDS[best.members[0]]} random starts it found fewer "
            "buyers there than the next single model"
        )
    elif behind is None:
        lead_there = first.found(best) - first.found(the_next_single(first, outcome))
        if lead_there <= spread_of_starts(first, NETWORK):
            reasons.append(
                "its lead there was no larger than what lies between the random starts of "
                "the network"
            )
    later = [rounds[number] for number in rounds if number != 1]
    later_ahead = [scored.number for scored in later if ahead_of_the_single(scored, outcome)]
    if later_ahead:
        reasons.append(
            f"other single models found more buyers than it on {round_words(later_ahead, rounds)}"
        )
    holds(bool(reasons), "The page says why the first place among the single models is not firm.")
    text = (
        f'The first place among the single models is not firm. "{best.name}" was named on '
        f"the selection weeks, but {in_words(reasons)}. So this experiment does not show "
        "that it is better than the next single models."
    )
    cleared = single_models_past_the_bar(rounds, outcome)
    if not cleared:
        return (
            f"{text} It gives no reason to change the model of the product either: in no "
            "round was another single model ahead of it by one buyer for every "
            f"{whole(ONE_MORE_BUYER_IN)}, the bar of this experiment."
        )
    scored, line = cleared[0]
    more = scored.found(line) - scored.found(best)
    return (
        f'{text} On the {scored.name.lower()} "{line.name}" found {whole(more)} more '
        f"buyers than it, {per_thousand(more, scored.buyers):.1f} for every 1,000 buyers. "
        "That is as much as this experiment asks of a combination. Whether it changes the "
        "model of the product is for the owner to decide: the rule of step 2.2 named its "
        "best model on the selection weeks."
    )


def what_it_means(rounds: Rounds, outcome: Outcome) -> str:
    combo = outcome.combination
    models = len(set(combo.members))
    if outcome.verdict:
        first = (
            f'By the rule that was set in advance, "{combo.name}" is worth its extra '
            f"work: it found one more buyer or more for every {whole(ONE_MORE_BUYER_IN)} "
            "in all three rounds. Whether the product uses it is the owner's decision. "
            f"It would mean training and scoring {models} models every week where one "
            "does the work now, and it would change the design of the product. Until the "
            "owner decides, the best model of step 2.2 stays."
        )
    elif single_models_past_the_bar(rounds, outcome):
        # Mended after all three rounds had been read: the next point leaves the choice of
        # the single model to the owner, so this one may not say that the model stays.
        first = (
            "By the rule that was set in advance, no combination is worth its extra "
            f'work: "{combo.name}" would mean training and scoring {models} models every '
            "week where one does the work now, and it did not find one more buyer for "
            f"every {whole(ONE_MORE_BUYER_IN)} in all three rounds. So no combination "
            "goes into the product. Which single model the product uses is another "
            "question, and the next point is about it."
        )
    else:
        first = (
            "For the product nothing changes. By the rule that was set in advance, no "
            f'combination is worth its extra work: "{combo.name}" would mean training '
            f"and scoring {models} models every week where one does the work now, and it "
            "did not find one more buyer for every "
            f"{whole(ONE_MORE_BUYER_IN)} in all three rounds. The best model of step 2.2 "
            "stays."
        )
    if outcome.verdict:
        why = (
            "A combination helps when its models make different mistakes. That this one "
            "cleared the bar says that its models do not only repeat each other. Which "
            "buyers one model finds and another misses was not looked at here."
        )
    else:
        why = (
            "A likely reason, which this experiment did not measure: every single model "
            "learns from the same inputs about the same purchases, so the models mostly "
            "agree on who is likely to buy. Step 2.2 found them within a point of each "
            "other. Putting together models that agree adds little. A combination helps "
            "most when its models make different mistakes, and that needs different "
            "information more than a different kind of model."
        )
    return section(
        "## What this means, and what it cannot say",
        bullets(
            [
                first,
                the_single_models_in_words(rounds, outcome),
                why,
                f"The experiment tried {len(combinations())} combinations. The one that "
                "comes out first on some weeks is partly the best and partly the "
                "luckiest. That is why it was named on the selection weeks only and had "
                "to show itself again on the judging weeks and on the live weeks.",
                "The judging weeks and the live weeks were not untouched. Step 2.2 and "
                "step 2.3 had already shown how the network and the simple rule did in "
                "them. No combination of this experiment was tried on them before its "
                "rules were written down.",
                "All of it is one year of data, from February to September 2020, with "
                "five weeks in which nothing was sold through one of the two channels. "
                "Another year could give other small differences.",
                "The measure counts buyers in the top tenth. It says nothing about what "
                "a customer bought or spent, and nothing about whether a message or a "
                "discount would have changed anything.",
                "Every count on this page is a count of buyers with a score. In each "
                "week some buyers have no score, because they had not bought in the 52 "
                "weeks before. No model and no combination can find them.",
            ]
        ),
    )


def how_made(rounds: Rounds, product: dict[str, list[Row]]) -> str:
    def row(scored: Scored) -> list[str]:
        source, about = scored.source, scored.about
        run, job = source["github_run"], source["github_job"]
        return [
            f"{scored.number}, {scored.name.lower()}",
            f"[{run}]({REPOSITORY}/actions/runs/{run})",
            f"[{job}]({REPOSITORY}/actions/runs/{run}/job/{job})",
            day_text(about["run_on"]),
            str(about["minutes_the_job_took"]),
            whole(about["customer_weeks_learned_from"]),
            whole(about["practice_customer_weeks"]),
        ]

    versions = sorted(
        {
            scored.about[f"version_of_{library.replace('-', '_')}"]
            for scored in rounds.values()
            for library in tables.LIBRARIES
        }
    )
    (model,) = product["propensity_model"]
    of_the_product = sorted(
        model[f"version_of_{library.replace('-', '_')}"] for library in tables.LIBRARIES
    )
    return section(
        "## How this page was made",
        wrap(
            "Each round ran as a job of its own on GitHub, read the full data in "
            "BigQuery, wrote nothing into the warehouse, and printed five small tables "
            "of totals into its log. `collect.py` saved those tables below "
            "[results](results), and `report.py` wrote this page and its charts from "
            "them. Nobody typed a figure into it. A test writes the page once more from "
            "the saved tables and compares."
        ),
        wrap(
            "The code of the page was written and pushed before the first round had "
            "printed its tables. One passage came later, after rounds 1 and 2 had been "
            "read and before anything of round 3 had been: how firm the first place among "
            "the single models is. It stands at the end of section 2, in one line of the "
            'short answer and in one line of "What this means". Three small things were '
            "mended after all three rounds had been read: two more lines in the table of "
            'section 3, the end of the first point of "What this means", and the words of '
            "the last chart. [README.md](README.md) says why, for each of them. None "
            "changes a rule, a count or the verdict."
        ),
        table(
            [
                "Round",
                "Run on GitHub",
                "Job",
                "Day",
                "Minutes",
                "Customer-weeks learned from",
                "Of them in the practice weeks",
            ],
            [row(scored) for scored in rounds.values()],
        ),
        wrap(
            f"The libraries of every round: {in_words(versions)}. "
            + (
                "They are the versions that the comparison of step 2.2 ran with."
                if versions == of_the_product
                else "The comparison of step 2.2 ran with "
                f"{in_words(of_the_product)}, so not with the very same versions."
            )
        ),
    )


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def render(rounds: Rounds, product: dict[str, list[Row]]) -> str:
    """The whole page as text."""
    outcome = outcome_of(rounds)
    return (
        section(
            "# Ensembles: the results",
            wrap(
                "Do several models together find more of next week's buyers than the "
                "best single model? This page answers the side experiment that the owner "
                "asked for on 27 Dec 2026. [README.md](README.md) says what was tried "
                "and by which rules. The experiment changes nothing in the product."
            ),
            in_short(rounds, outcome),
            what_was_tried(rounds),
            counts_like_the_product(rounds, product),
            the_luck_of_the_start(rounds, outcome),
            the_best_combinations(rounds, outcome),
            boosting_with_the_network(rounds),
            ensembles_of_trees(rounds, outcome),
            the_six_ways(rounds, outcome),
            more_models(rounds, outcome),
            carries_over(rounds, outcome),
            as_chances(rounds, outcome),
            what_it_means(rounds, outcome),
            how_made(rounds, product),
        )
        + "\n"
    )


def the_tables_of_the_product() -> dict[str, list[Row]]:
    """The saved tables of step 2.2 and step 2.3 that the experiment is compared with."""
    from retail.reports.collect_answers import saved_answers

    comparison, _ = saved_answers(MODEL_COMPARISON)
    replay, _ = saved_answers(REPLAY)
    return {**comparison, **replay}


def main() -> int:
    from experiments.ensembles import report_charts

    try:
        rounds = read()
        text = render(rounds, the_tables_of_the_product())
        drawn = report_charts.draw_all(rounds, outcome_of(rounds), CHARTS)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    PAGE.write_text(text, encoding="utf-8")
    print(f"Wrote {PAGE} and {len(drawn)} charts in {CHARTS}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
