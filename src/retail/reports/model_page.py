"""Write the page of step 2.2: many models compared, and the best one against a simple rule.

    uv run python -m retail.reports.model_page

draws the charts (model_charts.py) and writes docs/model_comparison.md. Both are made from the
saved result tables in reports/model_comparison, reports/target_and_features and
reports/business_questions (collect_answers.py), and from nothing else.

The rules are not made here. Which weeks do what, which models are compared, how the best one
is named and what counts as beating the simple rule was written down in docs/decisions.md
before any model learned from real data. This file reads the result off the tables by those
rules and puts it into plain words. The verdict is worked out in one place, the function
"verdict", from the buyers that the best model and the simple rules found in the judging
weeks.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "found more buyers" or "is a blend". Each such claim is either
tested against the tables before the sentence is written (the function "holds" of
findings.py), or the sentence is chosen by what the tables say. So the page can say "beats"
and it can say "does not beat", and the tables decide which.

The live weeks. The last weeks of the data stay unseen until the replay of step 2.3. The job
of step 2.2 never reads them, so the result tables of this page hold nothing about them. The
weekly sales of the findings page are read through one function of target_charts.py, which
hands out the weeks to learn from only.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from datetime import timedelta
from pathlib import Path

from retail.propensity.inputs import (
    FIRST_FEATURES,
    GROUPS,
    INPUTS,
    SQL_FEATURES,
    WORKED_OUT,
)
from retail.propensity.plan import (
    A_BLEND_NEEDS_ONE_MORE_BUYER_IN,
    ROWS_FOR_IMPORTANCE,
    ROWS_FOR_SLOWER_METHODS,
    WEEKS_TO_WIN,
    the_plan,
)
from retail.reports import model_charts, target_charts
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    MODEL_COMPARISON,
    SMALLEST_GROUP,
    TARGET_AND_FEATURES,
    AnswersError,
)
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.findings import (
    MINUS,
    REPOSITORY,
    FindingsError,
    bullets,
    decimal,
    holds,
    in_a_row,
    one,
    share,
    table,
    total,
    whole,
    wrap,
)
from retail.reports.markdown_page import in_a_word
from retail.reports.model_charts import (
    A_BLEND,
    A_GROUP_OF_INPUTS,
    A_MODEL,
    A_RULE,
    BY_CHANCE,
    INPUTS_SHOWN,
    MODEL,
    NAME_OF_RULE,
    ONE_INPUT,
    RULES,
    TOP_TENTH,
    buyers,
    candidates,
    cuts,
    found,
    found_in_selection,
    from_most_buyers_found,
    is_without_channel_1,
    judging_weeks,
    leans_on,
    parts_of_the_plan,
    rule_to_beat,
    share_found,
    share_lost,
    share_lost_as_text,
)
from retail.reports.target_page import WHAT_HAPPENED

PAGE = Path("docs/model_comparison.md")
# The commit that holds the rules of this step and the code that carries them out, and the
# first run of "Build the tables" in which the models learned from the full data. The commit
# was pushed before that run started, and no model had learned from real data before it.
RULES_COMMIT = "1053e67876d41a7fe8102e21ffe94d86f06a4d89"
# The run of GitHub's checks in which the job first ran on real data: on the sample, a tenth
# of the customers. Its log shows counts and times only.
FIRST_TRIAL = "51974164235"
FIRST_BUILD = "51977540086"
# The commits between the two, each with what it changed. None of them changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The names of three candidates that the page compares with each other. A test makes sure
# that they are in the list of the job.
AS_FIRST_DESIGNED = "LightGBM, first 16 features"
SAME_WITH_ALL_INPUTS = "LightGBM, 100 trees"
# For each kind with two sizes: the plain setting and the larger or slower one.
PLAIN_AND_LARGER = (
    ("LightGBM", "LightGBM, 100 trees", "LightGBM, 500 trees"),
    ("XGBoost", "XGBoost, 100 trees", "XGBoost, 500 trees"),
    ("the neural network", "Neural network, 2 layers", "Neural network, 3 layers"),
)
# An input that loses less than this share of the found buyers when it is shuffled alone
# hardly matters by itself.
HARDLY_ANY = 0.001

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{model_charts.FOLDER.as_posix()}/{name}.png)"


def sources(*names: str) -> str:
    """The line under a part of the page: where its numbers and its SQL are."""
    folder = MODEL_COMPARISON.folder.as_posix()
    files = [f"[{name}.csv](../{folder}/{name}.csv)" for name in names]
    queries = [f"[{name}.sql](../dbt/models/reporting/{name}.sql)" for name in names]
    return wrap(f"The numbers: {in_words(files)}. The SQL: {in_words(queries)}.")


def points(difference: float) -> str:
    """A difference between two shares, in percentage points: 0.0231 as +2.3."""
    text = f"{100 * difference:+.1f}"
    # Nothing, or less than a twentieth of a point, has no direction.
    return "0.0" if text in ("+0.0", "-0.0") else text.replace("-", MINUS)


def quoted(names: Sequence[str]) -> str:
    """Names as a list. Each stands in quotation marks, because a name can hold a comma."""
    return in_words([f'"{name}"' for name in names])


def from_to(weeks: Rows) -> str:
    return f"{day_text(weeks[0]['week_start'])} to {day_text(weeks[-1]['last_day'])}"


def named(tables: Tables, name: str) -> Row:
    """The row of one candidate of the comparison, by its name."""
    return one(candidates(tables), "candidate", name)


def found_share(row: Row) -> float:
    """The share of the buyers of the selection weeks that a candidate found."""
    return row["share_of_buyers_found"]


def of_kind(tables: Tables, kind: str) -> Rows:
    return [row for row in candidates(tables) if row["kind"] == kind]


def the_best(tables: Tables) -> Row:
    """The candidate that the job named as the best model."""
    return one(candidates(tables), "is_the_best", True)


def members(row: Row) -> list[str]:
    """The models that a blend averages. Nothing for a single model."""
    return [row[column] for column in ("member_1", "member_2", "member_3") if row[column]]


def model_row(tables: Tables) -> Row:
    """The one row about the best model: what it learned from and what it scored."""
    rows = tables["propensity_model"]
    holds(len(rows) == 1, "There is one best model.")
    return rows[0]


def other_rule(rule: str) -> str:
    return next(other for other in RULES if other != rule)


def without_channel_1(tables: Tables, weeks: Rows) -> Rows:
    return [week for week in weeks if is_without_channel_1(tables, week)]


def more_or_fewer(difference: int) -> str:
    return "more" if difference > 0 else "fewer"


def more_than_the_rule(tables: Tables, weeks: Rows) -> str:
    """The buyers the model found, set against the rule's own count: "3.7% more"."""
    model_found, rule_found = found(weeks, MODEL), found(weeks, rule_to_beat(tables))
    counted = (
        f"The model found {whole(model_found)} buyers where the rule found {whole(rule_found)}"
    )
    if model_found == rule_found:
        return f"{counted}: exactly as many."
    if rule_found == 0:
        return f"{counted}."
    ahead = abs(model_found / rule_found - 1)
    return f"{counted}: {share(ahead)} {more_or_fewer(model_found - rule_found)}."


def rows_of_training(tables: Tables) -> int:
    """The customer-weeks of the training weeks: what a model can learn from at most."""
    return total(parts_of_the_plan(tables)["training"], "scored_customers")


def learned_from_fewer(tables: Tables) -> Rows:
    """The models of the comparison that learned from a part of the rows, drawn by chance."""
    return [
        row
        for row in of_kind(tables, A_MODEL)
        if row["customer_weeks_learned_from"] < rows_of_training(tables)
    ]


# ----------------------------------------------------------------------------------------
# The verdict
# ----------------------------------------------------------------------------------------


def weeks_won(tables: Tables) -> Rows:
    """The judging weeks in which the best model found more buyers than the rule to beat."""
    rule = rule_to_beat(tables)
    return [week for week in judging_weeks(tables) if found([week], MODEL) > found([week], rule)]


def finds_more(tables: Tables) -> bool:
    """The first condition: more buyers found over all judging weeks together."""
    weeks = judging_weeks(tables)
    return found(weeks, MODEL) > found(weeks, rule_to_beat(tables))


def wins_enough_weeks(tables: Tables) -> bool:
    """The second condition: more buyers found in at least 10 of the 12 weeks."""
    return len(weeks_won(tables)) >= WEEKS_TO_WIN


def verdict(tables: Tables) -> bool:
    """True if the best model beats the simple rule, by the two conditions set in advance."""
    return finds_more(tables) and wins_enough_weeks(tables)


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def verdict_in_words(tables: Tables) -> str:
    """The verdict as one paragraph: what was asked for and what came out."""
    weeks = judging_weeks(tables)
    rule = rule_to_beat(tables)
    model_found, rule_found = found(weeks, MODEL), found(weeks, rule)
    all_buyers = buyers(weeks)
    difference = model_found - rule_found
    won = len(weeks_won(tables))
    together = (
        f"Over the {len(weeks)} judging weeks together the model found "
        f"{share(model_found / all_buyers)} of the buyers in its top tenth of the customers, "
        f'and the rule "{NAME_OF_RULE[rule]}" found {share(rule_found / all_buyers)}'
    )
    if difference == 0:
        together += ": exactly as many."
    else:
        together += (
            f": {points(difference / all_buyers)} points, or {whole(abs(difference))} "
            f"{more_or_fewer(difference)} of {whole(all_buyers)} buyers."
        )
    by_week = (
        f"It found more than the rule in {won} of the {len(weeks)} weeks, and at least "
        f"{WEEKS_TO_WIN} were asked for."
    )
    if verdict(tables):
        opening = (
            "**The best model beats the simple rule.** Both conditions that were set in "
            "advance hold."
        )
    elif finds_more(tables):
        opening = (
            "**The best model does not beat the simple rule**, by the conditions that were "
            "set in advance. It found more buyers over all weeks together, but not in enough "
            "single weeks."
        )
    elif wins_enough_weeks(tables):
        opening = (
            "**The best model does not beat the simple rule**, by the conditions that were "
            "set in advance. It found more buyers in enough single weeks, but not over all "
            "weeks together."
        )
    else:
        opening = (
            "**The best model does not beat the simple rule.** Neither of the two conditions "
            "that were set in advance holds."
        )
    return wrap(f"{opening} {together} {by_week}")


def in_short(tables: Tables) -> str:
    weeks = judging_weeks(tables)
    rule = rule_to_beat(tables)
    best = the_best(tables)
    models, blends = of_kind(tables, A_MODEL), of_kind(tables, A_BLEND)
    model_share, rule_share = share_found(weeks, MODEL), share_found(weeks, rule)
    first, with_all = named(tables, AS_FIRST_DESIGNED), named(tables, SAME_WITH_ALL_INPUTS)
    singles = from_most_buyers_found(models)
    groups = leans_on(tables, A_GROUP_OF_INPUTS)

    if best["kind"] == A_BLEND:
        which = (
            f"**The best of {len(models)} models and {len(blends)} blends is a blend**: "
            f'"{best["candidate"]}", the average of {quoted(members(best))}.'
        )
    else:
        which = (
            f"**The best of {len(models)} models and {len(blends)} blends is "
            f'"{best["candidate"]}"** ({best["settings"]}).'
        )
    in_selection = best["customer_weeks_that_bought"]
    which += (
        f" In the selection weeks it found {whole(found_in_selection(best))} of the "
        f"{whole(in_selection)} buyers in its top tenth of the customers: "
        f"{share(found_share(best))}."
    )

    gain = found_in_selection(with_all) - found_in_selection(first)
    counted = (
        f"With the same settings, LightGBM found {whole(found_in_selection(first))} of the "
        f"{whole(in_selection)} buyers of the selection weeks from the 16 features of step "
        f"2.1 and {whole(found_in_selection(with_all))} from all {len(INPUTS)} inputs"
    )
    if gain > 0:
        engineering = (
            f"**The new features helped.** {counted}: {whole(gain)} more, "
            f"{share(found_share(with_all))} instead of {share(found_share(first))}."
        )
    elif gain == 0:
        engineering = f"**The new features did not help.** {counted}: exactly as many."
    else:
        engineering = f"**The new features did not help.** {counted}: {whole(-gain)} fewer."

    better_rule = from_most_buyers_found(of_kind(tables, A_RULE))[0]
    spread = (
        f"**The {len(models)} models lie within "
        f"{points(found_share(singles[0]) - found_share(singles[-1])).lstrip('+')} points of "
        f"each other** on the selection weeks: from {share(found_share(singles[-1]))} for "
        f'"{singles[-1]["candidate"]}" to {share(found_share(singles[0]))} for '
        f'"{singles[0]["candidate"]}". The better simple rule, "{better_rule["candidate"]}", '
        f"found {share(found_share(better_rule))} there."
    )
    if share_lost(groups[0]) > 0:
        leans = (
            f'**The best model leans most on the group of inputs "{groups[0]["input_name"]}"**: '
            f"shuffle that group among the customers of a week, and "
            f"{share_lost_as_text(groups[0])} of the buyers it found are no longer found."
        )
    else:
        leans = (
            "**The best model leans on no single group of inputs**: shuffle any one group "
            "among the customers of a week, and it finds as many buyers as before."
        )
    unusual = without_channel_1(tables, weeks)
    usual = [week for week in weeks if week not in unusual]
    caveat = (
        f"{in_a_word(len(unusual)).capitalize()} of the {len(weeks)} judging weeks are weeks "
        f"in which nothing was sold through sales channel 1. Without them the model found "
        f"{share(share_found(usual, MODEL))} and the rule {share(share_found(usual, rule))}. "
        f"The live weeks of step 2.3 are the next test."
    )
    return bullets(
        [
            verdict_in_words(tables).replace("\n", " "),
            f"A tenth of the customers picked by chance would hold {share(BY_CHANCE, 0)} of "
            f"the buyers. The rule finds {decimal(rule_share / BY_CHANCE, 1)} times as many "
            f"as chance, and the model {decimal(model_share / BY_CHANCE, 1)} times. "
            f"{more_than_the_rule(tables, weeks)}",
            which,
            spread,
            engineering,
            leans,
            caveat,
        ]
    )


def rules_first() -> str:
    lines = [
        wrap(
            "What is compared, how the best model is named and what counts as beating the "
            "simple rule was written down before any model learned from real data: on "
            '[the decisions page](decisions.md), under "Step 2.2", and in the code of '
            f"[this commit]({REPOSITORY}/commit/{RULES_COMMIT}). After that commit the "
            f"job was first tried on a tenth of the customers, in "
            f"[these checks]({REPOSITORY}/actions/runs/{FIRST_TRIAL}), whose log shows counts "
            f"and times only. Then the models learned from the full data, in "
            f"[this run]({REPOSITORY}/actions/runs/{FIRST_BUILD}). No week, feature, model, "
            "setting or rule was changed because of a result."
        )
    ]
    if COMMITS_BETWEEN:
        lines.append(
            wrap(
                f"{in_a_word(len(COMMITS_BETWEEN)).capitalize()} "
                f"{'commit lies' if len(COMMITS_BETWEEN) == 1 else 'commits lie'} between "
                "the rules and that run. None of them changed a rule:"
            )
        )
        lines.append(
            bullets(
                [
                    f"[{commit[:7]}]({REPOSITORY}/commit/{commit}): {what}"
                    for commit, what in COMMITS_BETWEEN
                ]
            )
        )
    lines.append(
        wrap(
            "The design of the project asked for one model, LightGBM, against a simple rule. "
            "On 26 Dec 2026 the owner of the project asked for more: engineer more features "
            "first, then try many kinds of models and find the best one. The model of the "
            "first design is one of the candidates here, exactly as it was designed, so the "
            "page can show what the wider comparison added."
        )
    )
    return "\n\n".join(lines)


def the_plan_in_words(tables: Tables) -> str:
    plan = the_plan()
    parts = parts_of_the_plan(tables)
    training, selection, judging = parts["training"], parts["selection"], parts["judging"]
    live = target_charts.live_weeks(tables)
    model = model_row(tables)
    holds(
        [week["week_start"] for week in training] == list(plan.training_weeks)
        and [week["week_start"] for week in selection] == list(plan.selection_weeks)
        and [week["week_start"] for week in judging] == list(plan.judging_weeks),
        "The weeks of the tables are the weeks of the plan.",
    )
    holds(
        bool(live) and live[0]["week_start"] == plan.first_live_week,
        "The live weeks begin right after the judging weeks.",
    )
    holds(
        all(week[column] is None for week in live for column in WHAT_HAPPENED),
        "The tables say nothing about what happened in a live week.",
    )
    holds(
        model["training_weeks"] == len(training) + len(selection)
        and model["training_customer_weeks"]
        == total(training, "scored_customers") + total(selection, "scored_customers")
        and model["training_customer_weeks_that_bought"]
        == total(training, "scored_customers_who_bought")
        + total(selection, "scored_customers_who_bought"),
        "The best model learned from the training and the selection weeks.",
    )
    first = candidates(tables)[0]
    holds(
        first["customer_weeks"] == total(selection, "scored_customers")
        and first["customer_weeks_that_bought"] == total(selection, "scored_customers_who_bought"),
        "The comparison counts the customers of the selection weeks.",
    )
    weeks = judging_weeks(tables)
    holds(
        [week["week_start"] for week in weeks] == list(plan.judging_weeks)
        and all(
            week["scored_customers"] == of_step_2_1["scored_customers"]
            and week["scored_customers_who_bought"] == of_step_2_1["scored_customers_who_bought"]
            for week, of_step_2_1 in zip(weeks, judging, strict=True)
        )
        and model["scored_customer_weeks"] == total(judging, "scored_customers"),
        "The judging weeks count the customers that step 2.1 counted.",
    )

    def row(name: str, weeks: Rows, what_for: str) -> list[str]:
        scored = total(weeks, "scored_customers")
        bought = total(weeks, "scored_customers_who_bought")
        return [
            name,
            what_for,
            str(len(weeks)),
            day_text(weeks[0]["week_start"]),
            day_text(weeks[-1]["last_day"]),
            whole(scored),
            f"{whole(bought)} ({share(bought / scored)})",
        ]

    rows = [
        row("Training weeks", training, "Every model learns from them"),
        row("Selection weeks", selection, "They pick the best model"),
        row("Judging weeks", judging, "The best model against the rule, once"),
        [
            "Live weeks",
            "The replay of step 2.3",
            str(len(live)),
            day_text(live[0]["week_start"]),
            day_text(live[-1]["last_day"]),
            whole(total(live, "scored_customers")),
            "not looked at",
        ],
    ]
    unusual_selection = without_channel_1(tables, selection)
    unusual_judging = without_channel_1(tables, judging)
    marked = (
        " A short bar at the bottom marks the weeks in which nothing was sold through sales "
        "channel 1."
        if model_charts.weeks_without_channel_1(tables)
        else ""
    )
    return "\n\n".join(
        [
            wrap(
                "A model can look good in two ways: because it has learned something, or "
                "because it was lucky in the weeks it was measured on. With many models to "
                "choose from, the one that comes out on top is partly the best and partly "
                "the luckiest. So the weeks are split in three, in the order of time. The "
                "weeks that pick the best model are not the weeks that judge it."
            ),
            wrap(
                'A row of the data is a "customer-week": one customer who gets a score in '
                "one week. A customer gets a score if they bought in the 52 weeks before the "
                "week, as [step 2.1](target_and_features.md) set it."
            ),
            table(
                [
                    "Part",
                    "What it is for",
                    "Weeks",
                    "From",
                    "To",
                    "Customer-weeks",
                    "Of them with a purchase in the week",
                ],
                rows,
                words=2,
            ),
            picture(
                "weeks_of_the_plan",
                f"A line of the share of the scored customers who bought in each week, over "
                f"the weeks from {from_to(training + selection + judging)}. Above it the "
                f"three parts: {len(training)} training weeks, {len(selection)} selection "
                f"weeks and {len(judging)} judging weeks. The live weeks after them are a "
                f"grey band without a line.{marked}",
            ),
            wrap(
                f"Both later parts hold unusual weeks. Nothing was sold through sales channel "
                f"1 in {in_a_word(len(unusual_selection))} of the {len(selection)} selection "
                f"weeks and in {in_a_word(len(unusual_judging))} of the {len(judging)} judging "
                f"weeks. The weeks were taken as they come, in the order of time."
            ),
            sources("propensity_model", "propensity_contest", "propensity_lift_weekly"),
        ]
    )


def the_inputs() -> str:
    rows = []
    for group, title in GROUPS.items():
        of_group = [one_input for one_input in INPUTS if one_input.group == group]
        rows.append(
            [
                title,
                "; ".join(one_input.says for one_input in of_group[:2]),
                str(len(of_group)),
            ]
        )
    added = len(SQL_FEATURES) - len(FIRST_FEATURES)
    worked_out = [one_input for one_input in INPUTS if one_input.source == WORKED_OUT]
    # One of the features is the list of the weeks with a purchase. It is not an input
    # itself: the inputs about the rhythm are read from it.
    holds(
        len(INPUTS) - len(worked_out) == len(SQL_FEATURES) - 1,
        "Every feature but one is an input as it is.",
    )
    return "\n\n".join(
        [
            wrap(
                f"The owner asked for feature engineering before the models. Step 2.1 had "
                f"{len(FIRST_FEATURES)} features, counted in SQL from the purchases before "
                f"the cut-off date. Step 2.2 added {added} more in SQL, so "
                f"{len(SQL_FEATURES)} in all: the same counts for the last 26 weeks, more "
                f"about the two sales channels, how many different products were bought, the "
                f"largest week, the last week with a purchase, and which of the 52 weeks had "
                f"a purchase."
            ),
            wrap(
                f"{len(INPUTS) - len(worked_out)} of the features go to a model as they "
                f"are. The last one, the list of the weeks with a purchase, is not a number "
                f"to learn from by itself. From the features the job works out "
                f"{len(worked_out)} more numbers: ratios, such as the pieces per shopping "
                f"day, and the customer's rhythm, such as the usual wait between two weeks "
                f'with a purchase and whether the customer is "due". So a model is given '
                f"{len(INPUTS)} numbers about a customer in a week. They are called its "
                f"inputs, and they fall into {in_a_word(len(GROUPS))} groups."
            ),
            table(["Group of inputs", "For example", "Inputs"], rows, words=2),
            wrap(
                "A model made of decision trees asks about one number at a time. It cannot "
                'easily ask "more than 2 pieces per shopping day?". Given that ratio as a '
                "number of its own, it can. Every input is worked out from purchases before "
                "the cut-off date only. The new features are added up from the same weeks of "
                "purchases as the first ones, so the three guards of step 2.1 watch over "
                "them too."
            ),
            wrap(
                "Still left out, as in step 2.1: a label for reduced prices, everything from "
                "the customer file such as the age, the time of the year of the week that is "
                "predicted, and which products were bought. "
                "[The decisions page](decisions.md) has the reasons."
            ),
        ]
    )


def the_candidates(tables: Tables) -> str:
    models, blends = of_kind(tables, A_MODEL), of_kind(tables, A_BLEND)
    rows = []
    for row in models:
        rows.append(
            [
                str(row["candidate_order"]),
                row["candidate"],
                row["settings"],
                str(row["inputs"]),
                whole(row["customer_weeks_learned_from"]),
            ]
        )
    for row in blends:
        rows.append(
            [
                str(row["candidate_order"]),
                row["candidate"],
                f"The average of {quoted(members(row))}",
                str(row["inputs"]),
                "averages, learns nothing",
            ]
        )
    all_rows = rows_of_training(tables)
    fewer = learned_from_fewer(tables)
    holds(
        all(
            row["customer_weeks_learned_from"] in (all_rows, ROWS_FOR_SLOWER_METHODS)
            for row in models
        ),
        "A model learned from every row or from the rows drawn for the slower methods.",
    )
    if fewer:
        every_row = [row for row in models if row not in fewer]
        kinds = list(dict.fromkeys(row["family"] for row in every_row))
        how_many_rows = (
            f"{len(every_row)} of the {len(models)} models learned from all "
            f"{whole(all_rows)} customer-weeks of the training weeks: the ones of the kinds "
            f"{in_words(kinds)}. The other {in_a_word(len(fewer))} are built with "
            f"scikit-learn, which holds all its rows in memory at once. They learned from "
            f"{whole(ROWS_FOR_SLOWER_METHODS)} customer-weeks drawn by chance, the same ones "
            f"for each of them."
        )
    else:
        how_many_rows = (
            f"Every model learned from all {whole(all_rows)} customer-weeks of the training weeks."
        )
    return "\n\n".join(
        [
            wrap(
                "The owner asked for many kinds of models. A model is a way to work out a "
                "score for each customer from the inputs: how likely the customer is to buy "
                "in the week."
            ),
            bullets(
                [
                    "A **logistic regression** adds up the inputs, each multiplied by a "
                    "weight, and turns the sum into a chance between 0 and 1.",
                    "A **polynomial regression** does the same and is also given squares of "
                    "features and products of two features, so that it can learn that two "
                    'things matter together, such as "bought recently and often". The answer '
                    "here is yes or no, so it is built as a logistic regression with those "
                    "extra terms.",
                    "A **decision tree** asks one question after the other, such as "
                    '"was the last purchase less than 20 days ago?", and ends in a group of '
                    "customers. Its answer is the share of that group that bought.",
                    "A **random forest** is many decision trees, each grown on other rows, "
                    "whose answers are averaged.",
                    "**Gradient boosting** builds many small trees, one after the other. "
                    "Each new tree corrects what the trees before it got wrong. LightGBM and "
                    "XGBoost are two libraries for it, and scikit-learn has a third version.",
                    "A **neural network** passes the inputs through layers of simple units. "
                    "**ReLU** is the rule by which a unit passes its sum on: as it is if it "
                    "is above zero, and as zero otherwise. **Dropout** switches a share of "
                    "the units off by chance while the network learns, so that it learns "
                    "less by heart.",
                    "An **ensemble** is several models that answer together. A random forest "
                    "and gradient boosting are ensembles of trees. A **blend** is the plain "
                    "average of the chances that two or three models of different kinds "
                    "give.",
                ]
            ),
            table(
                ["", "Candidate", "Settings", "Inputs", "Customer-weeks it learned from"],
                rows,
                words=3,
            ),
            wrap(
                f"Every setting was fixed in advance, and none was tuned. {how_many_rows} "
                f"The members of a blend are the candidates of their kind that found the "
                f"most buyers in the selection weeks. [The decisions page](decisions.md) "
                f"has every setting in full."
            ),
            wrap(
                'Two **simple rules** need no model. "Bought most often" puts the customer '
                "with the most weeks with a purchase in the last 52 weeks first. "
                '"Bought most recently" puts the customer with the fewest days since the '
                "last purchase first. A marketing team can make both lists from two numbers "
                "it already has."
            ),
        ]
    )


def the_measure() -> str:
    return wrap(
        "Every candidate is measured in the same way. In each week the scored customers "
        "stand in a line, the one with the highest score first, and the line is cut into 100 "
        "parts of equal size. The top tenth are the first ten parts. The measure is the "
        "share of the week's buyers who stand in the top tenth. It answers what a marketing "
        "team asks: if we can reach a tenth of our customers, how many of next week's buyers "
        f"are among them? A tenth picked by chance would hold {share(BY_CHANCE, 0)} of the "
        "buyers. Only buyers with a score are counted here."
    )


def the_comparison(tables: Tables) -> str:
    rows = from_most_buyers_found(candidates(tables))
    models, blends, rules = (of_kind(tables, kind) for kind in (A_MODEL, A_BLEND, A_RULE))
    best = the_best(tables)
    first_row = candidates(tables)[0]
    all_buyers = first_row["customer_weeks_that_bought"]
    holds(
        all(
            row["customer_weeks"] == first_row["customer_weeks"]
            and row["customer_weeks_that_bought"] == all_buyers
            and row["customer_weeks_in_top_tenth"] == first_row["customer_weeks_in_top_tenth"]
            for row in rows
        ),
        "Every candidate was measured on the same customers.",
    )
    best_single = from_most_buyers_found(models)[0]
    best_blend = from_most_buyers_found(blends)[0]
    more = found_in_selection(best_blend) - found_in_selection(best_single)
    more_per_thousand = more * A_BLEND_NEEDS_ONE_MORE_BUYER_IN / all_buyers
    # Counted in whole buyers, exactly as the job and the SQL check count it.
    blend_earns_its_place = more * A_BLEND_NEEDS_ONE_MORE_BUYER_IN >= all_buyers
    holds(
        best["candidate"] == (best_blend if blend_earns_its_place else best_single)["candidate"],
        "The best model is the one that the written rule names.",
    )
    the_single = (
        f'The best single model is "{best_single["candidate"]}": it found '
        f"{whole(found_in_selection(best_single))} of the {whole(all_buyers)} buyers."
    )
    the_blend = (
        f'The best blend, "{best_blend["candidate"]}", found '
        f"{whole(found_in_selection(best_blend))}"
    )
    a_blend_needs = (
        f"{whole(abs(more))} more, which is {decimal(more_per_thousand, 1)} more for every "
        f"{whole(A_BLEND_NEEDS_ONE_MORE_BUYER_IN)} buyers. A blend has to add at least one "
        f"for every {whole(A_BLEND_NEEDS_ONE_MORE_BUYER_IN)}, because it costs the work of "
        f"all its members."
    )
    if blend_earns_its_place:
        how_named = (
            f"{the_single} {the_blend}: {a_blend_needs} It does, so **the best model is the "
            f"blend**."
        )
    elif more > 0:
        how_named = (
            f"{the_single} {the_blend}: {a_blend_needs} It does not, so **the best model is "
            f"the single model**."
        )
    elif more == 0:
        how_named = (
            f"{the_single} {the_blend}: exactly as many. So **the best model is the single model**."
        )
    else:
        how_named = (
            f"{the_single} No blend found more buyers. {the_blend}: {whole(-more)} fewer. So "
            f"**the best model is the single model**."
        )

    better_rule = from_most_buyers_found(rules)[0]
    above_the_rule = [
        row for row in models + blends if found_in_selection(row) > found_in_selection(better_rule)
    ]
    if len(above_the_rule) == len(models + blends):
        against_rules = "Every model and every blend found more buyers than the better rule."
    elif not above_the_rule:
        against_rules = "No model and no blend found more buyers than the better rule."
    else:
        below = [row["candidate"] for row in models + blends if row not in above_the_rule]
        against_rules = (
            f"{len(above_the_rule)} of the {len(models + blends)} models and blends found "
            f"more buyers than the better rule. These did not: {quoted(below)}."
        )
    rules_text = (
        " and ".join(f'"{row["candidate"]}" {share(found_share(row))}' for row in rules)
        + f". {against_rules}"
    )

    first, with_all = named(tables, AS_FIRST_DESIGNED), named(tables, SAME_WITH_ALL_INPUTS)
    gain = found_in_selection(with_all) - found_in_selection(first)
    if gain == 0:
        what_engineering_added = "exactly as many. The new inputs added nothing here"
    else:
        what_engineering_added = f"{whole(abs(gain))} {more_or_fewer(gain)}"

    def with_the_larger_setting(kind: str, plain: str, larger: str) -> str:
        """What the larger setting of a kind found, set against its plain setting."""
        difference = found_in_selection(named(tables, larger)) - found_in_selection(
            named(tables, plain)
        )
        if difference == 0:
            return f"as many buyers for {kind}"
        return f"{whole(abs(difference))} {more_or_fewer(difference)} buyers for {kind}"

    sizes = in_words(
        [with_the_larger_setting(kind, plain, larger) for kind, plain, larger in PLAIN_AND_LARGER]
    )
    larger_found_more = sum(
        found_in_selection(named(tables, larger)) > found_in_selection(named(tables, plain))
        for _, plain, larger in PLAIN_AND_LARGER
    )
    by_area = max(
        models + blends, key=lambda row: (row["area_under_the_curve"], -row["candidate_order"])
    )

    def table_row(row: Row) -> list[str]:
        name = f"**{row['candidate']}**" if row["is_the_best"] else row["candidate"]
        return [
            name,
            row["kind"],
            whole(found_in_selection(row)),
            share(found_share(row)),
            share(row["lowest_weekly_share"]),
            share(row["highest_weekly_share"]),
            decimal(row["area_under_the_curve"], 3),
            "" if row["log_loss"] is None else decimal(row["log_loss"], 4),
        ]

    return "\n\n".join(
        [
            wrap(
                f"Every model learned from the training weeks and then put the scored "
                f"customers of each selection week in a line. Those weeks hold "
                f"{whole(first_row['customer_weeks'])} customer-weeks, and in "
                f"{whole(all_buyers)} of them the customer bought: "
                f"{share(all_buyers / first_row['customer_weeks'])}. The top tenth of all "
                f"weeks together are {whole(first_row['customer_weeks_in_top_tenth'])} "
                f"customer-weeks."
            ),
            picture(
                "buyers_found_by_candidate",
                f"Bars for {len(models)} models, {len(blends)} blends and {len(rules)} simple "
                f"rules, from the one that found the most buyers in its top tenth down. The "
                f'longest bar is "{rows[0]["candidate"]}" with {share(found_share(rows[0]))}, '
                f'the shortest "{rows[-1]["candidate"]}" with {share(found_share(rows[-1]))}. '
                f"A dashed line marks the {share(BY_CHANCE, 0)} that chance would find.",
            ),
            table(
                [
                    "Candidate",
                    "Kind",
                    "Buyers found in the top tenth",
                    "Share of the buyers",
                    "Lowest week",
                    "Highest week",
                    "Area under the curve",
                    "Log loss",
                ],
                [table_row(row) for row in rows],
                words=2,
            ),
            bullets(
                [
                    f"**Which one is the best.** {how_named}",
                    f"**Against the simple rules.** On the selection weeks the rules found: "
                    f"{rules_text}",
                    f"**What the feature engineering added.** "
                    f'"{first["candidate"]}" is the model as it was first designed: LightGBM '
                    f"with the {first['inputs']} features of step 2.1. "
                    f'"{with_all["candidate"]}" has the same settings and all '
                    f"{with_all['inputs']} inputs. The first found "
                    f"{whole(found_in_selection(first))} of the {whole(all_buyers)} buyers "
                    f"({share(found_share(first))}) and the second "
                    f"{whole(found_in_selection(with_all))} ({share(found_share(with_all))}): "
                    f"{what_engineering_added}.",
                    f"**Does a larger setting help?** Set against the plain setting of "
                    f"its kind, the larger one found {sizes}. So it found more buyers for "
                    f"{in_a_word(larger_found_more)} of the "
                    f"{in_a_word(len(PLAIN_AND_LARGER))} kinds.",
                    f"**Two more figures, which decide nothing.** The area under the curve "
                    f"is the chance that a buyer picked at random has a higher score than a "
                    f"customer picked at random who did not buy. One half is what chance "
                    f"gives. The log loss says how far the chances that a model gives are "
                    f"from what happened, and smaller is better. A simple rule gives an "
                    f"order and no chance, so it has no log loss. By the area under the "
                    f'curve the first of the models and blends is "{by_area["candidate"]}" '
                    f"with {decimal(by_area['area_under_the_curve'], 3)}.",
                ]
            ),
            wrap(
                "Several candidates show the same share, because a share is rounded to a "
                "tenth of a percent. The column with the buyers found gives their order. "
                '"Lowest week" and "highest week" are the smallest and the largest share '
                "that a candidate found in a single selection week. They show how much the "
                "measure moves from week to week, next to the differences between the "
                "candidates."
            ),
            sources("propensity_contest"),
        ]
    )


def against_the_rule(tables: Tables) -> str:
    weeks = judging_weeks(tables)
    rule = rule_to_beat(tables)
    other = other_rule(rule)
    model = model_row(tables)
    best = the_best(tables)
    holds(model["model"] == best["candidate"], "The best model is the one that scored.")
    holds(
        model["scored_weeks"] == len(weeks) and in_a_row(weeks),
        "The best model scored every judging week.",
    )
    all_buyers = buyers(weeks)
    in_top = total(weeks, "customers_in_top_tenth")
    scored = total(weeks, "scored_customers")
    unusual = without_channel_1(tables, weeks)
    usual = [week for week in weeks if week not in unusual]

    # How the best model learned once more. A blend has several models, and each of them
    # learned as it had learned in the comparison: from every row, or from the rows drawn by
    # chance for a slower method. The table holds the largest number of rows of them.
    slower = [row["candidate"] for row in learned_from_fewer(tables)]
    its_models = members(best) if best["kind"] == A_BLEND else [best["candidate"]]
    slower_ones = [name for name in its_models if name in slower]
    holds(
        model["customer_weeks_learned_from"]
        == (
            ROWS_FOR_SLOWER_METHODS
            if len(slower_ones) == len(its_models)
            else model["training_customer_weeks"]
        ),
        "The best model learned once more as it had learned before: from every row, or from "
        "the rows drawn for a slower method.",
    )
    drawn = f"{whole(ROWS_FOR_SLOWER_METHODS)} of them, drawn by chance"
    if best["kind"] != A_BLEND:
        learned = (
            f"It learned from {drawn}." if slower_ones else "It learned from every one of them."
        )
    elif not slower_ones:
        learned = "Each model of the blend learned from every one of them."
    elif len(slower_ones) == len(its_models):
        learned = f"Each model of the blend learned from {drawn}."
    else:
        learned = (
            f"Each model of the blend learned as it had before: {quoted(slower_ones)} from "
            f"{drawn}, and the rest from every one."
        )

    def table_row(week: Row) -> list[str]:
        mark = " *" if week in unusual else ""
        return [
            day_text(week["week_start"]) + mark,
            whole(week["scored_customers"]),
            whole(week["scored_customers_who_bought"]),
            share(week["share_of_buyers_found_model"]),
            share(week["share_of_buyers_found_most_often"]),
            share(week["share_of_buyers_found_most_recent"]),
            points(week["share_of_buyers_found_model"] - week[f"share_of_buyers_found_{rule}"]),
        ]

    rows = [table_row(week) for week in weeks]
    rows.append(
        [
            f"**All {len(weeks)} weeks**",
            whole(scored),
            whole(all_buyers),
            f"**{share(share_found(weeks, MODEL))}**",
            share(share_found(weeks, "most_often")),
            share(share_found(weeks, "most_recent")),
            points(share_found(weeks, MODEL) - share_found(weeks, rule)),
        ]
    )
    blocks = [
        wrap(
            f'The best model, "{best["candidate"]}", then learned once more, with the same '
            f"settings, from the training and the selection weeks together: "
            f"{whole(model['training_customer_weeks'])} customer-weeks from "
            f"{day_text(model['first_training_week'])} on. {learned} Then it gave a score to "
            f"every scored customer of the {len(weeks)} judging weeks, "
            f"{whole(model['scored_customer_weeks'])} scores in all. The job that did this "
            f"never read what happened in a judging week. That was counted afterwards, in "
            f"SQL, for the model and for the two simple rules in the same way."
        ),
        verdict_in_words(tables),
        wrap(
            f"The rule to beat is the better of the two simple rules over the judging weeks. "
            f'That is "{NAME_OF_RULE[rule]}" with {share(share_found(weeks, rule))}. The '
            f'other one, "{NAME_OF_RULE[other]}", found {share(share_found(weeks, other))}. '
            f"A tenth of the customers picked by chance would hold {share(BY_CHANCE, 0)} of "
            f"the buyers, so the rule finds "
            f"{decimal(share_found(weeks, rule) / BY_CHANCE, 1)} times as many as chance and "
            f"the model {decimal(share_found(weeks, MODEL) / BY_CHANCE, 1)} times. "
            f"{more_than_the_rule(tables, weeks)}"
        ),
        wrap(
            f"What that means for a marketing team: of all scored customers of these weeks, "
            f"{share(all_buyers / scored)} bought in their week. Of the customers in the "
            f"model's top tenth, {share(found(weeks, MODEL) / in_top)} did, and of those in "
            f"the rule's top tenth, {share(found(weeks, rule) / in_top)}."
        ),
        picture(
            "buyers_found_by_week",
            f"Two lines over the {len(weeks)} judging weeks from {from_to(weeks)}: the share "
            f"of each week's buyers that the best model found in its top tenth, and the "
            f'share that the simple rule "{NAME_OF_RULE[rule]}" found. Over all weeks '
            f"together the model found {share(share_found(weeks, MODEL))} and the rule "
            f"{share(share_found(weeks, rule))}."
            + (
                " A grey band marks the weeks in which nothing was sold through sales channel 1."
                if unusual
                else ""
            ),
        ),
        table(
            [
                "Week from",
                "Scored customers",
                "Of them bought",
                "Best model",
                "Bought most often",
                "Bought most recently",
                "Model minus the rule to beat, in points",
            ],
            rows,
        ),
        wrap(
            "A difference in the last column is worked out before the shares are rounded, so "
            "it can be 0.1 away from the difference of the two rounded shares next to it."
        ),
    ]
    if unusual:
        blocks.append(
            wrap(
                f"\\* Nothing was sold through sales channel 1 in this week. Without these "
                f"{in_a_word(len(unusual))} weeks, over the other {len(usual)}, the model "
                f"found {share(share_found(usual, MODEL))} and the rule "
                f"{share(share_found(usual, rule))}: "
                f"{points(share_found(usual, MODEL) - share_found(usual, rule))} points. In "
                f"the {in_a_word(len(unusual))} weeks themselves the model found "
                f"{share(share_found(unusual, MODEL))} and the rule "
                f"{share(share_found(unusual, rule))}."
            )
        )
    blocks.append(sources("propensity_lift_weekly", "propensity_model"))
    return "\n\n".join(blocks)


def other_cuts(tables: Tables) -> str:
    rows = cuts(tables)
    weeks = judging_weeks(tables)
    rule = rule_to_beat(tables)
    other = other_rule(rule)
    tenth = one(rows, "top_percent", TOP_TENTH)
    holds(
        tenth["customer_weeks_that_bought_model"] == found(weeks, MODEL)
        and tenth[f"customer_weeks_that_bought_{rule}"] == found(weeks, rule)
        and tenth["customer_weeks"] == total(weeks, "customers_in_top_tenth"),
        "The cut at ten percent is the top tenth of the judging weeks.",
    )
    whole_line = rows[-1]
    holds(
        whole_line["top_percent"] == 100
        and whole_line["customer_weeks_that_bought_model"] == buyers(weeks),
        "The whole line holds every buyer.",
    )
    first = rows[0]

    def half(order: str) -> int:
        """The smallest cut that holds at least half of the buyers."""
        return next(
            row["top_percent"]
            for row in rows
            if 2 * row[f"customer_weeks_that_bought_{order}"] >= buyers(weeks)
        )

    if half(MODEL) == half(rule):
        where_half_is = (
            f"For the model and for the rule alike, the first cut of the table that holds at "
            f"least half of the buyers is the one at {half(MODEL)} percent."
        )
    else:
        where_half_is = (
            f"The first cut of the table that holds at least half of the buyers is the one at "
            f"{half(MODEL)} percent for the model and the one at {half(rule)} percent for the "
            f"rule."
        )

    return "\n\n".join(
        [
            wrap(
                f"The top tenth is one cut of the line. A marketing team may reach fewer "
                f"customers or more. The line of each week was cut at {len(rows)} places, and "
                f"the chart shows for each of them how many of the buyers stand before it, "
                f"with straight lines from one cut to the next. The further a line runs above "
                f"the dashed one, the better the order."
            ),
            picture(
                "buyers_found_by_cut",
                f"Two curves that rise from the lower left to the upper right, above a "
                f"dashed straight line for customers picked by chance: the buyers found by "
                f'the best model and by the simple rule "{NAME_OF_RULE[rule]}" when the '
                f"first 1 to 100 percent of the customers are reached. At 10 percent the "
                f"model finds {share(tenth['share_of_buyers_found_model'])} and the rule "
                f"{share(tenth[f'share_of_buyers_found_{rule}'])}.",
            ),
            table(
                [
                    "The first … of the customers",
                    "Customer-weeks",
                    "Best model",
                    NAME_OF_RULE[rule],
                    NAME_OF_RULE[other],
                    "By chance",
                ],
                [
                    [
                        f"{row['top_percent']}%",
                        whole(row["customer_weeks"]),
                        share(row["share_of_buyers_found_model"]),
                        share(row[f"share_of_buyers_found_{rule}"]),
                        share(row[f"share_of_buyers_found_{other}"]),
                        f"{row['top_percent']}%",
                    ]
                    for row in rows
                ],
            ),
            wrap(
                f"The first {first['top_percent']} percent of the model's line hold "
                f"{share(first['share_of_buyers_found_model'])} of the buyers, which is "
                f"{decimal(100 * first['share_of_buyers_found_model'] / first['top_percent'], 1)} "
                f"times what chance would find. For the rule it is "
                f"{share(first[f'share_of_buyers_found_{rule}'])}. {where_half_is}"
            ),
            sources("propensity_lift"),
        ]
    )


def what_it_leans_on(tables: Tables) -> str:
    groups = leans_on(tables, A_GROUP_OF_INPUTS)
    inputs = leans_on(tables, ONE_INPUT)
    said = {one_input.name.replace("_", " "): one_input for one_input in INPUTS}
    holds(
        all(row["input_name"] in said for row in inputs),
        "Every input of the table is an input of the job.",
    )
    first = groups[0]
    holds(
        first["customer_weeks"] <= ROWS_FOR_IMPORTANCE
        and all(
            row["customer_weeks"] == first["customer_weeks"]
            and row["top_tenth_customer_weeks_that_bought"]
            == first["top_tenth_customer_weeks_that_bought"]
            for row in groups + inputs
        ),
        "Every input was shuffled among the same customers.",
    )
    in_group = {
        row["input_name"]: sum(other["group_name"] == row["input_name"] for other in inputs)
        for row in groups
    }
    # The job takes every customer of the selection weeks, or every second, third and so
    # on by customer number, so that at most a million rows are scored again and again.
    in_selection = total(parts_of_the_plan(tables)["selection"], "scored_customers")
    every = -(-in_selection // ROWS_FOR_IMPORTANCE)
    if every == 1:
        holds(
            first["customer_weeks"] == in_selection,
            "The inputs were shuffled among all customers of the selection weeks.",
        )
        measured_on = f"all {whole(in_selection)} customer-weeks of the selection weeks"
    else:
        holds(
            abs(first["customer_weeks"] * every - in_selection) < in_selection / 100,
            "The inputs were shuffled among one customer in so many of the selection weeks.",
        )
        measured_on = (
            f"one customer in {in_a_word(every)} of the selection weeks, picked by customer "
            f"number: {whole(first['customer_weeks'])} customer-weeks"
        )
    shown = inputs[:INPUTS_SHOWN]
    hardly = [row for row in inputs if share_lost(row) < HARDLY_ANY]
    best = the_best(tables)
    if len(groups) > 1:
        order = (
            f'The model leans most on the group "{first["input_name"]}": with that group '
            f"shuffled, {share_lost_as_text(first)} of the buyers it found are no longer found. "
            f'Then comes "{groups[1]["input_name"]}" with {share_lost_as_text(groups[1])}. The '
            f'group that matters least is "{groups[-1]["input_name"]}" with '
            f"{share_lost_as_text(groups[-1])}."
        )
    else:
        order = (
            f'The model has inputs of one group only, "{first["input_name"]}": with that '
            f"group shuffled, {share_lost_as_text(first)} of the buyers it found are no longer "
            f"found."
        )
    return "\n\n".join(
        [
            wrap(
                "Which inputs does the best model need? One way to find out works for every "
                "kind of model: shuffle the values of one input among the customers of a "
                "week, so that each customer gets somebody else's value, and count the "
                "buyers that the model no longer finds in its top tenth. If nothing changes, "
                "the model does not lean on that input. Several inputs say similar things, "
                "such as the pieces and the spend, so one of them can be shuffled with "
                "little loss. That is why each group of inputs is also shuffled as a whole."
            ),
            wrap(
                f'This was measured with "{best["candidate"]}" as it stood in the '
                f"comparison, on {measured_on}. There it found "
                f"{whole(first['top_tenth_customer_weeks_that_bought'])} of "
                f"{whole(first['customer_weeks_that_bought'])} buyers in its top tenth. The "
                f"judging weeks were not used for this."
            ),
            picture(
                "leans_on_groups",
                f"Bars for the {in_a_word(len(groups))} groups of inputs: the share of the "
                f"found buyers that is lost when a group is shuffled. The longest bar is "
                f'"{first["input_name"]}" with {share_lost_as_text(first)}.',
            ),
            table(
                ["Group of inputs", "Inputs in it", "Found buyers lost when it is shuffled"],
                [
                    [row["input_name"], str(in_group[row["input_name"]]), share_lost_as_text(row)]
                    for row in groups
                ],
            ),
            wrap(order),
            picture(
                "leans_on_inputs",
                f"Bars for the {len(shown)} single inputs that matter most, on the same "
                f'scale. The longest bar is "{shown[0]["input_name"].capitalize()}" with '
                f"{share_lost_as_text(shown[0])}.",
            ),
            table(
                ["Input", "What it says", "Group", "Found buyers lost when it is shuffled"],
                [
                    [
                        f"`{row['input_name'].replace(' ', '_')}`",
                        said[row["input_name"]].says,
                        row["group_name"],
                        share_lost_as_text(row),
                    ]
                    for row in shown
                ],
                words=3,
            ),
            wrap(
                f"Shuffled alone, the input that matters most is "
                f"`{shown[0]['input_name'].replace(' ', '_')}`: {share_lost_as_text(shown[0])} "
                f"of the found buyers are lost. {len(hardly)} of the {len(inputs)} inputs "
                f"lose less than {share(HARDLY_ANY)} when they are shuffled alone. That does "
                f"not make them useless: the model has other inputs that say much the same, "
                f"and it falls back on those."
            ),
            sources("propensity_feature_importance"),
        ]
    )


def cannot_say(tables: Tables) -> str:
    weeks = judging_weeks(tables)
    unusual = without_channel_1(tables, weeks)
    unusual_weeks = (
        f", and in {in_a_word(len(unusual))} of them nothing was sold through sales channel 1"
        if unusual
        else ""
    )
    part_of_the_rows = (
        f", and {in_a_word(len(learned_from_fewer(tables)))} of the models learned from a "
        f"part of the rows"
        if learned_from_fewer(tables)
        else ""
    )
    return bullets(
        [
            f"**How the model does in other weeks.** It was judged on {len(weeks)} weeks, "
            f"from {from_to(weeks)}{unusual_weeks}. Other times of the year may look "
            f"different. The replay of the live weeks in step 2.3 is the next test, on weeks "
            f"that nothing has looked at.",
            f"**Anything about buyers without a score.** A customer who has not bought for a "
            f"year, or never, gets no score and stands in no line. Over the weeks to learn "
            f"from, {share(target_charts.share_without_a_score(tables))} of a week's buyers "
            f"were such customers, as [step 2.1](target_and_features.md) found. Counting "
            f"them would lower the shares of the model and of the rule alike, so it would "
            f"not change which of the two finds more.",
            "**Whether the chances themselves are right.** The measure looks only at the "
            "order of the customers. Whether 20 of 100 customers with a chance of 20 percent "
            "really buy was not checked.",
            f"**What a tuned model could do.** Every setting was fixed in advance"
            f"{part_of_the_rows}. A search for better settings might find more buyers. It "
            f"would need weeks of its own to search on.",
            "**Which differences are more than chance.** The page gives no margin of error. "
            "The lowest and the highest week of each candidate show how much the measure "
            "moves from week to week, and a difference smaller than that should be read "
            "with care.",
            "**Whether reaching these customers changes anything.** A customer at the top "
            "of the line is likely to buy. Whether they buy because of a message, or would "
            "have bought anyway, this data cannot say. Who buys because of an offer is the "
            "question of stage 3.",
        ]
    )


def can_change() -> str:
    return bullets(
        [
            "**The split of the weeks.** 20 weeks to learn from, 8 to pick the best model "
            "and 12 to judge it. More weeks to judge would leave fewer to learn from.",
            "**The models and their settings.** Any candidate can be taken out, changed or "
            "added, and settings can be searched for. That is a new comparison with a new "
            "result.",
            f"**How the best model is named.** By the buyers in the top tenth, with a blend "
            f"only if it adds one buyer in {whole(A_BLEND_NEEDS_ONE_MORE_BUYER_IN)}. Another "
            f"cut than the top tenth would suit a team that reaches fewer customers or more.",
            f"**What counts as beating the rule.** More buyers over all judging weeks "
            f"together and in at least {WEEKS_TO_WIN} of the 12 weeks.",
            "**What is left out of the inputs.** The age and the club status from the "
            "customer file, the time of the year, and which kinds of products were bought.",
            "**Who gets a score.** Only customers who bought in the 52 weeks before.",
        ]
    )


def comes_next() -> str:
    # This part names the page of the next step and says nothing about its result: this
    # page describes how the model was built, and it was built without the live weeks.
    return wrap(
        "Step 2.3 replays the 12 live weeks one after the other, as if each were the coming "
        "week: the best model scores the customers, and only then is it counted who bought. "
        "The read-out is written in business terms. Before that step the owner of the "
        'project decided how "buyers found" is counted there: as a share of all buyers of a '
        "week first, and as a share of the buyers with a score next to it. [The page of the "
        "replay](replay.md) has what came out."
    )


def how_made(tables: Tables, run: str) -> str:
    folder = MODEL_COMPARISON.folder.as_posix()
    model = model_row(tables)
    versions = [
        model[column]
        for column in (
            "version_of_numpy",
            "version_of_scipy",
            "version_of_scikit_learn",
            "version_of_lightgbm",
            "version_of_xgboost_cpu",
        )
    ]
    return bullets(
        [
            "dbt builds the features and the answers as two views in the dataset `marts`. "
            "The SQL is in [dbt/models/marts](../dbt/models/marts).",
            "The likely-buyer job compares the models, names the best one and stores its "
            "scores in the dataset `ml`: "
            "[src/retail/propensity](../src/retail/propensity). It never reads what "
            "happened in a judging week, and it never reads a live week. Its log shows "
            "counts and times, and nothing about how good a model is.",
            f"The models of this page were trained on {day_text(model['run_on'])}, with "
            f"{in_words(versions)}. Everything that is drawn by chance starts from one "
            f"fixed number, and a test makes sure on made-up rows that two runs write the "
            f"same tables.",
            "dbt then checks the tables of the job and builds five small result tables in "
            "the dataset `reporting`. Their names start with `propensity_`, and the SQL is "
            "in [dbt/models/reporting](../dbt/models/reporting). How the best model and the "
            "simple rules did in the judging weeks is counted there.",
            "Checks make sure that every scored customer of a judging week has exactly one "
            "score, that the best model had learned only from earlier weeks, that the job "
            "and the SQL count the same buyers for the simple rules, and that the best "
            "model is the one that the written rule names.",
            f'The job "Build the tables" runs all of this on the full data. The job "Print '
            f'the answers" then prints the result tables: [this run]({REPOSITORY}/actions/'
            f"runs/{run}). Only totals are printed, and no count of 1 to "
            f"{SMALLEST_GROUP - 1} customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            f"fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.model_page` draws the charts and writes this "
            "page from the saved tables. A test writes the page once more and compares, so "
            "the page and the tables cannot drift apart.",
        ]
    )


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds all three sets of saved result tables."""
    weeks = judging_weeks(tables)
    models, blends, rules = (of_kind(tables, kind) for kind in (A_MODEL, A_BLEND, A_RULE))
    holds(
        len(models) + len(blends) + len(rules) == len(candidates(tables)),
        "Every row of the comparison is a model, a blend or a simple rule.",
    )
    holds(
        sorted(row["candidate"] for row in rules) == sorted(NAME_OF_RULE.values()),
        "The two simple rules of the comparison are the two of the judging weeks.",
    )
    holds(
        all(
            week["week_start"].weekday() == 2
            and week["last_day"] == week["week_start"] + timedelta(days=6)
            for week in weeks
        ),
        "A week runs from Wednesday to Tuesday.",
    )
    parts = parts_of_the_plan(tables)
    blocks = [
        "# Who is likely to buy: many models compared, and the best one against a simple rule",
        "<!-- This page is written by src/retail/reports/model_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            f"Stage 2 of the project asks who is likely to buy. "
            f"[Step 2.1](target_and_features.md) settled what is predicted and from which "
            f"facts. This page is step 2.2. It compares {len(models)} models of many kinds "
            f"and {len(blends)} blends of them, names the best one, and then tries that one "
            f"against a simple rule that needs no model. The models learned from "
            f"{whole(total(parts['training'], 'scored_customers'))} rows, one for each "
            f"customer who gets a score in each of {len(parts['training'])} weeks. They were "
            f"compared on {whole(total(parts['selection'], 'scored_customers'))} rows of "
            f"{len(parts['selection'])} later weeks, and the best one was judged on "
            f"{whole(total(parts['judging'], 'scored_customers'))} rows of the "
            f"{len(parts['judging'])} weeks after those."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## Three sets of weeks",
        the_plan_in_words(tables),
        "## The inputs: what a model is given",
        the_inputs(),
        "## The models that were compared",
        the_candidates(tables),
        "## The measure: buyers found in the top tenth",
        the_measure(),
        "## The comparison, on the selection weeks",
        the_comparison(tables),
        "## The best model against the simple rule, on the judging weeks",
        against_the_rule(tables),
        "## Fewer customers or more: other cuts of the line",
        other_cuts(tables),
        "## What the best model leans on",
        what_it_leans_on(tables),
        "## What this page cannot say",
        cannot_say(tables),
        "## What the owner of the project can change",
        can_change(),
        "## What comes next",
        comes_next(),
        "## How this page is made",
        how_made(tables, run),
    ]
    return "\n\n".join(blocks) + "\n"


def saved_tables() -> tuple[Tables, str]:
    """All three sets of saved result tables together, and the run they come from."""
    comparison, run = saved_answers(MODEL_COMPARISON)
    target, target_run = saved_answers(TARGET_AND_FEATURES)
    business, business_run = saved_answers(BUSINESS_QUESTIONS)
    if not run == target_run == business_run:
        raise AnswersError("The three sets of saved tables do not come from the same run.")
    return {**business, **target, **comparison}, run


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = model_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {model_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
