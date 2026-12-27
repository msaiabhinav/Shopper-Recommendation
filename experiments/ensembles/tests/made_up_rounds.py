"""Three made-up rounds for the tests of the page. Every number here is invented.

The counts are large, as on the full data, so that every table passes the rule on small
groups. How good a line is here says nothing about any model: each line gets a made-up
strength, and a little noise that depends only on its place in the list.
"""

from __future__ import annotations

from datetime import date

from experiments.ensembles import tables
from experiments.ensembles.plan import (
    A_COMBINATION,
    A_RULE,
    STACK,
    Line,
    code_and_seed,
    the_lines,
    the_rounds,
)
from experiments.ensembles.report import Rounds, Row, as_scored

# What each single model finds in the top tenth of a made-up week.
STRENGTH = {
    "N3": 21_500,
    "N2": 21_440,
    "XG": 21_460,
    "LG": 21_430,
    "GB": 21_380,
    "RF": 21_330,
    "ET": 21_300,
    "LR": 21_250,
}
RULES = {"Bought most often": 20_800, "Bought most recently": 15_400}
SCORED = 980_000
BUYERS = 61_000
TODAY = date(2026, 12, 27)


def noise(order: int, number: int, week: int, width: int = 21) -> int:
    """A small made-up difference, the same every time for the same line, round and week."""
    return (order * 7919 + number * 104_729 + week * 1_299_709) % width - width // 2


def found_by(line: Line, number: int, week: int) -> int:
    """The made-up count of buyers that a line has in its top tenth in one week."""
    if line.kind == A_RULE:
        return RULES[line.name] + noise(line.order, number, week)
    strengths = [STRENGTH[code_and_seed(model)[0]] for model in line.members]
    found = sum(strengths) // len(strengths) + noise(line.order, number, week)
    if line.kind == A_COMBINATION:
        # A made-up gain for answering together, the same for every combination.
        found += 12
    return found


def made_up_tables(number: int, more: dict[str, int] | None = None) -> dict[str, list[Row]]:
    """The five tables of one made-up round, each row by the names of its columns.

    more gives some lines, by their names, extra buyers in every week of the round.
    """
    more = more or {}
    the_round = the_rounds()[number]
    lines = the_lines()
    weeks = the_round.scored
    of_lines = [
        {
            "line_order": line.order,
            "kind": line.kind,
            "way": line.way,
            "line_name": line.name,
            "models": " ".join(line.members) or None,
            "how_many_models": len(line.members),
            "gives_a_chance": line.gives_a_chance,
        }
        for line in lines
    ]
    of_weeks = [
        {
            "week_start": week,
            "scored_customers": SCORED + 1_000 * place,
            "scored_customers_who_bought": BUYERS + 100 * place,
            "buying_customers": BUYERS + 100 * place + 7_000,
            "customers_in_top_tenth": (SCORED + 1_000 * place) // 10,
        }
        for place, week in enumerate(weeks)
    ]
    weekly = []
    for line in lines:
        for place, week in enumerate(weeks):
            found = found_by(line, number, place) + more.get(line.name, 0)
            weekly.append(
                {
                    "line_order": line.order,
                    "week_start": week,
                    "top_tenth_customers_who_bought": found,
                    "area_under_the_curve_in_millionths": 760_000 + line.order,
                    "log_loss_in_millionths": (
                        195_000 + line.order + 10 * number if line.gives_a_chance else None
                    ),
                    "sum_of_scores_in_millionths": (
                        (BUYERS + 400 + line.order) * 1_000_000 + 250_000
                        if line.gives_a_chance
                        else None
                    ),
                    "top_tenth_sum_of_scores_in_millionths": (
                        (found - 2_000 + 3 * line.order) * 1_000_000 + 250_000
                        if line.gives_a_chance
                        else None
                    ),
                }
            )
    weights = []
    for line in lines:
        if line.way == STACK:
            names = (tables.STARTING_POINT, *line.members)
            for place, name in enumerate(names):
                weights.append(
                    {
                        "line_order": line.order,
                        "input_order": place,
                        "input_name": name,
                        "weight_in_millionths": -250_000 if place == 0 else 1_100_000 // place,
                    }
                )
    learned = sum(SCORED + 1_000 * place for place in range(len(the_round.learn)))
    practice = sum(SCORED + 1_000 * place for place in range(the_round.practice_weeks))
    about = {
        "round_number": number,
        "round_name": the_round.name,
        "run_on": TODAY,
        "first_week_learned_from": the_round.learn[0],
        "last_week_learned_from": the_round.learn[-1],
        "weeks_learned_from": len(the_round.learn),
        "customer_weeks_learned_from": learned,
        "customer_weeks_learned_from_that_bought": learned // 15,
        "first_practice_week": the_round.practice[0],
        "practice_weeks": the_round.practice_weeks,
        "practice_customer_weeks": practice,
        "practice_customer_weeks_that_bought": practice // 15,
        "first_scored_week": weeks[0],
        "last_scored_week": weeks[-1],
        "scored_weeks": len(weeks),
        "scored_customer_weeks": sum(week["scored_customers"] for week in of_weeks),
        "scored_customer_weeks_that_bought": sum(
            week["scored_customers_who_bought"] for week in of_weeks
        ),
        "lines": len(lines),
        "minutes_the_job_took": 90 + 20 * number,
        **{
            f"version_of_{library.replace('-', '_')}": f"{library} 1.2.{place}"
            for place, library in enumerate(tables.LIBRARIES)
        },
    }
    made = {
        tables.LINES: of_lines,
        tables.WEEKS: of_weeks,
        tables.WEEKLY: weekly,
        tables.WEIGHTS: weights,
        tables.RUN: [about],
    }
    # Every made-up table has to pass the rules of a real one.
    checked = tables.check_all({name: tables.as_rows(name, rows) for name, rows in made.items()})
    return {
        name: [dict(zip(tables.COLUMNS[name], row, strict=True)) for row in rows]
        for name, rows in checked.items()
    }


def source_of(number: int) -> Row:
    return {"round": number, "github_run": "1234", "github_job": str(5000 + number)}


def made_up_rounds(more: dict[int, dict[str, int]] | None = None) -> Rounds:
    """Three made-up rounds, as the page reads them."""
    more = more or {}
    return {
        number: as_scored(number, made_up_tables(number, more.get(number)), source_of(number))
        for number in the_rounds()
    }


def the_product_agrees_with(rounds: Rounds) -> dict[str, list[Row]]:
    """Made-up saved tables of the product that hold the very counts of the made-up rounds."""
    from experiments.ensembles.plan import CHANCES, POOL
    from experiments.ensembles.report import average_of

    lines = {line.name: line for line in the_lines()}
    first = rounds[1]

    def contest_row(candidate: str, line: Line, members: tuple[str, ...] = ()) -> Row:
        names = [*members, None, None, None][:3]
        return {
            "candidate": candidate,
            "member_1": names[0],
            "member_2": names[1],
            "member_3": names[2],
            "customer_weeks": first.scored,
            "customer_weeks_that_bought": first.buyers,
            "top_tenth_customer_weeks_that_bought": first.found(line),
        }

    name_of = {member.code: member.name for member in POOL}
    contest = [contest_row(member.name, lines[member.name]) for member in POOL if member.candidate]
    # A candidate that the experiment does not train: it is left out of the comparison.
    contest.append(contest_row("Decision tree, 6 levels", lines["Random forest"]))
    for blend, codes in (
        ("Blend: boosting and network", ("XG", "N3")),
        ("Blend: three kinds of boosting", ("GB", "LG", "XG")),
    ):
        contest.append(
            contest_row(blend, average_of(CHANCES, codes), tuple(name_of[code] for code in codes))
        )
    contest += [contest_row(rule, lines[rule]) for rule in RULES]

    def weekly_rows(scored, forecast: bool) -> list[Row]:
        model = lines["Neural network, 3 layers"]
        rows = []
        for week in scored.weeks:
            row = {
                "week_start": week,
                "scored_customers": scored.of_week[week]["scored_customers"],
                "scored_customers_who_bought": scored.of_week[week]["scored_customers_who_bought"],
                "top_tenth_customers_who_bought_model": scored.found_in(model, week),
                "top_tenth_customers_who_bought_most_often": scored.found_in(
                    lines["Bought most often"], week
                ),
                "top_tenth_customers_who_bought_most_recent": scored.found_in(
                    lines["Bought most recently"], week
                ),
            }
            if forecast:
                of_model = scored.weekly[model.order][week]
                row["scored_customers_expected_to_buy"] = (
                    of_model["sum_of_scores_in_millionths"] + 500_000
                ) // 1_000_000
                row["top_tenth_customers_expected_to_buy"] = (
                    of_model["top_tenth_sum_of_scores_in_millionths"] + 500_000
                ) // 1_000_000
            rows.append(row)
        return rows

    return {
        "propensity_contest": contest,
        "propensity_model": [
            {
                "model": "Neural network, 3 layers",
                **{
                    f"version_of_{library.replace('-', '_')}": f"{library} 1.2.{place}"
                    for place, library in enumerate(tables.LIBRARIES)
                },
            }
        ],
        "propensity_lift_weekly": weekly_rows(rounds[2], forecast=False),
        "replay_weekly": weekly_rows(rounds[3], forecast=True),
    }
