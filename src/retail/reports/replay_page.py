"""Write the page of step 2.3: the replay of the live weeks.

    uv run python -m retail.reports.replay_page

draws the charts (replay_charts.py) and writes docs/replay.md. Both are made from the saved
result tables in reports/replay, reports/model_comparison, reports/target_and_features and
reports/business_questions (collect_answers.py), and from nothing else.

The rules are not made here. What is replayed, with which model, and what counts as holding
up was written down in docs/decisions.md before the replay ran on real data. This file reads
the result off the tables by those rules and puts it into plain words. The verdict is worked
out in one place, the function "holds_up", from the buyers that the model and the two simple
rules found in the live weeks.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "found more buyers" or "the forecast was too high". Each such
claim is either tested against the tables before the sentence is written (the function
"holds" of findings.py), or the sentence is chosen by what the tables say. This file was
written before the replay had run on the full data, so it has a sentence for either outcome:
the page can say "holds up" and it can say "did not hold up", and the tables decide which.

The live weeks. This is the one page that shows what happened in the last 12 weeks of the
data. The pages of steps 2.1 and 2.2 stay as they are: they describe how the model was
built, and it was built without these weeks.
"""

from __future__ import annotations

import math
import sys
from datetime import timedelta
from pathlib import Path

from retail.propensity.plan import (
    LIVE_WEEKS,
    ROWS_FOR_SLOWER_METHODS,
    WEEKS_TO_WIN,
    the_plan,
)
from retail.reports import model_charts, model_page, replay_charts, target_charts
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    MODEL_COMPARISON,
    REPLAY,
    SMALLEST_GROUP,
    TABLE_SETS,
    TARGET_AND_FEATURES,
    AnswersError,
)
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.findings import (
    REPOSITORY,
    FindingsError,
    bullets,
    change,
    decimal,
    holds,
    in_a_row,
    share,
    table,
    total,
    whole,
    wrap,
)
from retail.reports.markdown_page import in_a_word
from retail.reports.model_charts import (
    A_BLEND,
    A_RULE,
    BY_CHANCE,
    MODEL,
    NAME_OF_RULE,
    RULES,
    buyers,
    found,
    judging_weeks,
    share_found,
)
from retail.reports.model_page import (
    from_to,
    learned_from_fewer,
    members,
    more_or_fewer,
    of_kind,
    other_rule,
    points,
    quoted,
    the_best,
)
from retail.reports.replay_charts import (
    all_buyers,
    expected_buyers,
    is_without_channel_1,
    live_weeks,
    rule_to_beat,
    sales_of_the_live_weeks,
    share_of_all_found,
    share_of_pieces,
    share_of_spend,
)
from retail.reports.target_page import WHAT_HAPPENED

PAGE = Path("docs/replay.md")
# The commit that holds the rules of this step and the code that carries them out. It was
# pushed before the replay ran on real data, and nothing about what happened in a live week
# had been looked at before it.
RULES_COMMIT = "101cc8c6b871d689d34647ae8b23b748a5a0a809"
# The run of GitHub's checks in which the replay first ran on real data: on the sample, a
# tenth of the customers. Its log shows counts and times only, and nobody looked at the
# tables of the sample.
FIRST_TRIAL = "52001105199"
# The run of "Build the tables" in which the replay ran on the full data.
FIRST_BUILD = "52002484830"
# The commits between the rules and that run, each with what it changed. None changed a rule.
COMMITS_BETWEEN: tuple[tuple[str, str], ...] = ()
# The commit that holds the code of this page, with a sentence for either outcome. It was
# pushed while the replay was still running on the full data, before any result was printed.
PAGE_CODE_COMMIT = "168e84f432b039ac0833d3731d7b331d17c0e206"

# The two ways in which the page can open its verdict. A test makes sure that the pages
# typed by hand use the same words.
# How far the spend of a week may lie from the spend that step 1.2 counted, for each piece
# sold: a billionth of a price unit. The check in dbt uses the same limit.
ROUNDING_OF_A_PRICE = 1e-9
HOLDS_UP = "The model holds up in the replay"
DID_NOT_HOLD_UP = "The model did not hold up in the replay"

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{replay_charts.FOLDER.as_posix()}/{name}.png)"


def sources(*names: str) -> str:
    """The line under a part of the page: where its numbers and its SQL are."""
    folders = {
        result_table.name: table_set.folder.as_posix()
        for table_set in TABLE_SETS
        for result_table in table_set.tables
    }
    files = [f"[{name}.csv](../{folders[name]}/{name}.csv)" for name in names]
    queries = [f"[{name}.sql](../dbt/models/reporting/{name}.sql)" for name in names]
    return wrap(f"The numbers: {in_words(files)}. The SQL: {in_words(queries)}.")


def model_row(tables: Tables) -> Row:
    """The one row about the model of the replay: what it learned from and what it scored."""
    rows = tables["replay_model"]
    holds(len(rows) == 1, "The replay has one model.")
    return rows[0]


def weeks_before(tables: Tables) -> Rows:
    """The weeks that the model of the replay learned from, as step 2.1 counted them."""
    model = model_row(tables)
    return [
        week
        for week in target_charts.weeks_to_learn_from(tables)
        if model["first_training_week"] <= week["week_start"] <= model["last_training_week"]
    ]


def chance_among_all(weeks: Rows) -> float:
    """The share of all buyers that a tenth of the scored customers would hold by chance.

    A tenth picked by chance holds a tenth of the buyers with a score. The buyers without a
    score stand in no line, so of all buyers it is a little less than a tenth.
    """
    return BY_CHANCE * buyers(weeks) / all_buyers(weeks)


def more_than(model_found: int, rule_found: int) -> str:
    """The buyers the model found, set against the rule's own count: "3.7% more"."""
    counted = (
        f"The model found {whole(model_found)} buyers where the rule found {whole(rule_found)}"
    )
    if model_found == rule_found:
        return f"{counted}: exactly as many."
    if rule_found == 0:
        return f"{counted}."
    ahead = abs(model_found / rule_found - 1)
    return f"{counted}: {share(ahead)} {more_or_fewer(model_found - rule_found)}."


def how_far_off(expected: int, bought: int) -> str:
    """A forecast set against what happened: "12.3% too high", "4.0% too low"."""
    if expected == bought:
        return "exactly right"
    if expected > bought:
        return f"{share(expected / bought - 1)} too high"
    return f"{share(1 - expected / bought)} too low"


def set_against(now: float, then: float, more: str, fewer: str, same: str) -> str:
    """Words for how one share stands against another, by the digits that the page shows."""
    if share(now) == share(then):
        return same
    return more if now > then else fewer


def live_without_channel_1(tables: Tables, weeks: Rows) -> Rows:
    return [week for week in weeks if is_without_channel_1(tables, week)]


def its_models(tables: Tables) -> list[str]:
    """The single models behind the model of the replay: itself, or the members of a blend."""
    best = the_best(tables)
    return members(best) if best["kind"] == A_BLEND else [best["candidate"]]


# ----------------------------------------------------------------------------------------
# The verdict
# ----------------------------------------------------------------------------------------


def weeks_won(tables: Tables) -> Rows:
    """The live weeks in which the model found more buyers than the rule to beat."""
    rule = rule_to_beat(tables)
    return [week for week in live_weeks(tables) if found([week], MODEL) > found([week], rule)]


def finds_more(tables: Tables) -> bool:
    """The first condition: more buyers found over all live weeks together."""
    weeks = live_weeks(tables)
    return found(weeks, MODEL) > found(weeks, rule_to_beat(tables))


def wins_enough_weeks(tables: Tables) -> bool:
    """The second condition: more buyers found in at least 10 of the 12 weeks."""
    return len(weeks_won(tables)) >= WEEKS_TO_WIN


def holds_up(tables: Tables) -> bool:
    """True if the model holds up in the replay, by the two conditions set in advance.

    The verdict counts buyers. A count of buyers is the same whether a share is stated of
    all buyers or of the buyers with a score, so the verdict does not depend on that choice.
    """
    return finds_more(tables) and wins_enough_weeks(tables)


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def verdict_in_words(tables: Tables) -> str:
    """The verdict as one paragraph: what was asked for and what came out."""
    weeks = live_weeks(tables)
    rule = rule_to_beat(tables)
    model_found, rule_found = found(weeks, MODEL), found(weeks, rule)
    everybody = all_buyers(weeks)
    difference = model_found - rule_found
    won = len(weeks_won(tables))
    together = (
        f"Over the {len(weeks)} live weeks together the model found "
        f"{share(model_found / everybody)} of all buyers in its top tenth of the customers, "
        f'and the rule "{NAME_OF_RULE[rule]}" found {share(rule_found / everybody)}'
    )
    if difference == 0:
        together += ": exactly as many buyers."
    else:
        together += (
            f": {whole(abs(difference))} {more_or_fewer(difference)} of {whole(everybody)} buyers."
        )
    with_a_score = (
        f"Counted among the buyers with a score, which is the measure of step 2.2, that is "
        f"{share(share_found(weeks, MODEL))} for the model and "
        f"{share(share_found(weeks, rule))} for the rule."
    )
    by_week = (
        f"The model found more than the rule in {won} of the {len(weeks)} weeks, and at "
        f"least {WEEKS_TO_WIN} were asked for."
    )
    if holds_up(tables):
        opening = f"**{HOLDS_UP}.** Both conditions that were set in advance hold."
    elif finds_more(tables):
        opening = (
            f"**{DID_NOT_HOLD_UP}**, by the conditions that were set in advance. It found "
            f"more buyers over all weeks together, but not in enough single weeks."
        )
    elif wins_enough_weeks(tables):
        opening = (
            f"**{DID_NOT_HOLD_UP}**, by the conditions that were set in advance. It found "
            f"more buyers in enough single weeks, but not over all weeks together."
        )
    else:
        opening = (
            f"**{DID_NOT_HOLD_UP}.** Neither of the two conditions that were set in advance holds."
        )
    return wrap(f"{opening} {together} {with_a_score} {by_week}")


def then_and_now(tables: Tables) -> str:
    """The judging weeks of step 2.2 and the live weeks in two sentences, by one measure."""
    judging, live = judging_weeks(tables), live_weeks(tables)
    rule_then, rule_now = model_charts.rule_to_beat(tables), rule_to_beat(tables)
    then = share_found(judging, MODEL) - share_found(judging, rule_then)
    now = share_found(live, MODEL) - share_found(live, rule_now)
    return (
        f"In the {len(judging)} judging weeks the model found "
        f"{share(share_found(judging, MODEL))} of the buyers with a score and the rule "
        f'"{NAME_OF_RULE[rule_then]}" {share(share_found(judging, rule_then))}, a difference '
        f"of {points(then)} points. In the {len(live)} live weeks the model found "
        f"{share(share_found(live, MODEL))} and the rule "
        f'"{NAME_OF_RULE[rule_now]}" {share(share_found(live, rule_now))}, a difference of '
        f"{points(now)} points."
    )


def in_short(tables: Tables) -> str:
    weeks = live_weeks(tables)
    rule = rule_to_beat(tables)
    everybody = all_buyers(weeks)
    scored = total(weeks, "scored_customers")
    in_top = total(weeks, "customers_in_top_tenth")
    model_found, rule_found = found(weeks, MODEL), found(weeks, rule)
    expected, bought = expected_buyers(weeks), buyers(weeks)
    not_scored = total(weeks, "buying_customers_not_scored")
    if expected > bought:
        forecast = "**The model expected more buyers than there were.**"
    elif expected < bought:
        forecast = "**The model expected fewer buyers than there were.**"
    else:
        forecast = "**The model expected exactly as many buyers as there were.**"
    items = [
        verdict_in_words(tables).replace("\n", " "),
        f"A tenth of the scored customers picked by chance would hold {share(BY_CHANCE, 0)} "
        f"of the buyers with a score, which is {share(chance_among_all(weeks))} of all "
        f"buyers of these weeks. The rule finds "
        f"{decimal(share_found(weeks, rule) / BY_CHANCE, 1)} times as many as chance, and "
        f"the model {decimal(share_found(weeks, MODEL) / BY_CHANCE, 1)} times. "
        f"{more_than(model_found, rule_found)}",
        f"**Step 2.2 next to the replay, by the measure of step 2.2.** {then_and_now(tables)}",
        f"**What the top tenth is worth.** Of all scored customers of the live weeks, "
        f"{share(bought / scored)} bought in their week. Of the customers in the model's top "
        f"tenth, {share(model_found / in_top)} did: "
        f"{decimal((model_found / in_top) / (bought / scored), 1)} times as many. These "
        f"customers bought {share(share_of_pieces(weeks, MODEL))} of all pieces sold in the "
        f"live weeks, and {share(share_of_spend(weeks, MODEL))} of everything spent in them "
        f"was theirs.",
        f"{forecast} The scores of a week, added up, are the number of buyers that the "
        f"model expects among the scored customers. Over the {len(weeks)} live weeks that "
        f"was {whole(expected)}, and {whole(bought)} bought: the forecast was "
        f"{how_far_off(expected, bought)}.",
        f"**{share(not_scored / everybody)} of the buyers of the live weeks had no score.** "
        f"They are new customers, or customers back after more than a year. They stand in "
        f"no line, so no list that is made from past purchases can hold them. That is why "
        f"the share of all buyers is lower than the share of the buyers with a score.",
    ]
    unusual = live_without_channel_1(tables, weeks)
    if unusual:
        usual = [week for week in weeks if week not in unusual]
        items.append(
            f"{in_a_word(len(unusual)).capitalize()} of the {len(weeks)} live weeks "
            f"{'is a week' if len(unusual) == 1 else 'are weeks'} in which nothing was sold "
            f"through sales channel 1. Without {'it' if len(unusual) == 1 else 'them'} the "
            f"model found {share(share_of_all_found(usual, MODEL))} of all buyers and the "
            f"rule {share(share_of_all_found(usual, rule))}."
        )
    return bullets(items)


def rules_first() -> str:
    lines = [
        wrap(
            "What is replayed, with which model, and what counts as holding up was written "
            "down before the replay ran on real data: on "
            '[the decisions page](decisions.md), under "Step 2.3", and in the code of '
            f"[this commit]({REPOSITORY}/commit/{RULES_COMMIT}). After that commit the job "
            f"was first tried on a tenth of the customers, in "
            f"[these checks]({REPOSITORY}/actions/runs/{FIRST_TRIAL}). Their log shows counts "
            f"and times only, and nobody looked at the tables of that trial. Then the replay "
            f"ran once on the full data, in "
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
            "The code that writes this page was pushed before any result was printed as "
            f"well, in [this commit]({REPOSITORY}/commit/{PAGE_CODE_COMMIT}), while the "
            "replay was still running on the full data. It has a sentence for either "
            "outcome, and tests write the page from made-up tables for each of them. This "
            "paragraph was added afterwards, because a commit cannot name itself. Whatever "
            "else was changed on this page after the result was known is listed on "
            '[the decisions page](decisions.md), under "What happened in the replay".'
        )
    )
    return "\n\n".join(lines)


def what_was_replayed(tables: Tables) -> str:
    plan = the_plan()
    weeks = live_weeks(tables)
    model = model_row(tables)
    best = the_best(tables)
    before = weeks_before(tables)
    of_step_2_1 = target_charts.live_weeks(tables)
    days_before = list(plan.weeks_to_learn_from + plan.judging_weeks)
    live_days = [plan.first_live_week + timedelta(weeks=number) for number in range(LIVE_WEEKS)]
    holds(
        [week["week_start"] for week in weeks] == live_days and in_a_row(weeks),
        "The weeks of the replay are the live weeks of the plan.",
    )
    holds(
        [week["week_start"] for week in before] == days_before
        and model["training_weeks"] == len(before),
        "The model learned from every week before the live weeks, and from no other.",
    )
    holds(
        model["first_scored_week"] == live_days[0]
        and model["last_scored_week"] == live_days[-1]
        and model["scored_weeks"] == len(weeks)
        and model["scored_customer_weeks"] == total(weeks, "scored_customers"),
        "The model gave a score to every scored customer of every live week.",
    )
    holds(
        model["training_customer_weeks"] == total(before, "scored_customers")
        and model["training_customer_weeks_that_bought"]
        == total(before, "scored_customers_who_bought"),
        "The weeks that the model learned from count the customers that step 2.1 counted.",
    )
    holds(
        [week["week_start"] for week in of_step_2_1] == live_days
        and all(
            week["scored_customers"] == counted["scored_customers"]
            for week, counted in zip(weeks, of_step_2_1, strict=True)
        ),
        "The live weeks count the scored customers that step 2.1 counted.",
    )
    holds(
        all(week[column] is None for week in of_step_2_1 for column in WHAT_HAPPENED),
        "The table of step 2.1 still says nothing about what happened in a live week.",
    )
    holds(
        model["model"] == best["candidate"]
        and model["models_in_the_blend"] == len(its_models(tables)),
        "The model of the replay is the best model of the comparison.",
    )

    # How the model learned once more. Each model learned as it had learned in the
    # comparison: from every row, or from the rows drawn by chance for a slower method.
    slower = [row["candidate"] for row in learned_from_fewer(tables)]
    slower_ones = [name for name in its_models(tables) if name in slower]
    holds(
        model["customer_weeks_learned_from"]
        == (
            ROWS_FOR_SLOWER_METHODS
            if len(slower_ones) == len(its_models(tables))
            else model["training_customer_weeks"]
        ),
        "The model learned once more as it had learned before: from every row, or from the "
        "rows drawn for a slower method.",
    )
    drawn = f"{whole(ROWS_FOR_SLOWER_METHODS)} of these customer-weeks, drawn by chance"
    if best["kind"] != A_BLEND:
        learned = (
            f"It learned from {drawn}." if slower_ones else "It learned from every one of them."
        )
        which = f'"{best["candidate"]}"'
    else:
        which = f'the blend "{best["candidate"]}", the average of {quoted(its_models(tables))}'
        if not slower_ones:
            learned = "Each model of the blend learned from every one of them."
        elif len(slower_ones) == len(its_models(tables)):
            learned = f"Each model of the blend learned from {drawn}."
        else:
            learned = (
                f"Each model of the blend learned as it had before: {quoted(slower_ones)} "
                f"from {drawn}, and the rest from every one."
            )
    weeks_old = (model["last_scored_week"] - model["last_training_week"]).days // 7

    def row(name: str, some_weeks: Rows, rows: int, bought: int) -> list[str]:
        return [
            name,
            str(len(some_weeks)),
            day_text(some_weeks[0]["week_start"]),
            day_text(some_weeks[-1]["last_day"]),
            whole(rows),
            f"{whole(bought)} ({share(bought / rows)})",
        ]

    return "\n\n".join(
        [
            wrap(
                "A replay treats past weeks as if they were still to come. For each of the "
                f"last {len(weeks)} weeks of the data, the model was given only what was "
                "known before the week began, and it gave every customer a score: the chance "
                "that the customer buys in that week. Then, and only then, it was read who "
                "bought."
            ),
            table(
                [
                    "",
                    "Weeks",
                    "From",
                    "To",
                    "Customer-weeks",
                    "Of them with a purchase in the week",
                ],
                [
                    row(
                        "The weeks the model learned from",
                        before,
                        model["training_customer_weeks"],
                        model["training_customer_weeks_that_bought"],
                    ),
                    row(
                        "The live weeks, which it scored",
                        weeks,
                        model["scored_customer_weeks"],
                        buyers(weeks),
                    ),
                ],
            ),
            wrap(
                'A row of the data is a "customer-week": one customer who gets a score in '
                "one week. A customer gets a score if they bought in the 52 weeks before the "
                "week, as [step 2.1](target_and_features.md) set it."
            ),
            wrap(
                f"**The model** is the best model of [step 2.2](model_comparison.md), "
                f"{which}, with the same settings. The replay job reads its name from the "
                f"tables of the comparison. It compares no models and tunes nothing. The "
                f"model learned once more, from all {len(before)} weeks before the live "
                f"weeks: the training, selection and judging weeks of step 2.2 together, "
                f"{whole(model['training_customer_weeks'])} customer-weeks. {learned} Then "
                f"it gave a score to every scored customer of all {len(weeks)} live weeks, "
                f"{whole(model['scored_customer_weeks'])} scores in all."
            ),
            wrap(
                f"**It was not trained again as the weeks went by.** In the last live week, "
                f"the newest week it had learned from was {weeks_old} weeks old. The "
                f"features are fresh in every week: they are counted from the purchases up "
                f"to the day before the week begins."
            ),
            wrap(
                f"**A score first, then what happened.** The job reads the features of the "
                f"live weeks without the answers. It gives all the scores and works out a "
                f"short code from them, `{model['scores_fingerprint']}`. Only then does it "
                f"read who bought. Tests on made-up rows take the answers of the live weeks "
                f"away, and then turn them round, and the scores come out the same to the "
                f"last digit."
            ),
            sources("replay_model", "replay_weekly"),
        ]
    )


def the_read_out(tables: Tables) -> str:
    weeks = live_weeks(tables)
    rule = rule_to_beat(tables)
    other = other_rule(rule)
    rule_then = model_charts.rule_to_beat(tables)
    everybody = all_buyers(weeks)
    unusual = live_without_channel_1(tables, weeks)
    usual = [week for week in weeks if week not in unusual]
    sales = sales_of_the_live_weeks(tables)
    # The spend of the replay is added up from prices rounded to a billionth of a price
    # unit, and the spend of step 1.2 from the prices as they are. So the two may differ by
    # a billionth for each piece and no more: the limit of the check in dbt
    # (dbt/tests/replay_tables_add_up.sql).
    holds(
        len(sales) == len(weeks)
        and all(
            week["buying_customers"] == sold["buying_customers"]
            and week["pieces"] == sold["pieces"]
            and abs(week["spend"] - sold["spend"]) <= week["pieces"] * ROUNDING_OF_A_PRICE
            for week, sold in zip(weeks, sales, strict=True)
        ),
        "The live weeks count the buyers, the pieces and the spend that step 1.2 counted.",
    )
    holds(
        all(
            week["buying_customers"] > 0
            and 0 < week["scored_customers_who_bought"] <= week["buying_customers"]
            and week["buying_customers_not_scored"]
            == week["buying_customers"] - week["scored_customers_who_bought"]
            for week in weeks
        ),
        "Customers with a score bought in every live week.",
    )
    holds(
        all(
            math.isclose(
                week[f"share_of_all_buyers_found_{order}"],
                found([week], order) / week["buying_customers"],
                rel_tol=1e-9,
            )
            and math.isclose(
                week[f"share_of_scored_buyers_found_{order}"],
                found([week], order) / week["scored_customers_who_bought"],
                rel_tol=1e-9,
            )
            for week in weeks
            for order in (MODEL, *RULES)
        ),
        "Each share of a week is its buyers in the top tenth divided by its buyers.",
    )

    def table_row(week: Row) -> list[str]:
        mark = " *" if week in unusual else ""
        return [
            day_text(week["week_start"]) + mark,
            whole(week["buying_customers"]),
            whole(week["scored_customers_who_bought"]),
            share(week["share_of_all_buyers_found_model"]),
            share(week["share_of_scored_buyers_found_model"]),
            share(week[f"share_of_all_buyers_found_{rule}"]),
            share(week[f"share_of_scored_buyers_found_{rule}"]),
            points(
                week["share_of_all_buyers_found_model"] - week[f"share_of_all_buyers_found_{rule}"]
            ),
        ]

    rows = [table_row(week) for week in weeks]
    rows.append(
        [
            f"**All {len(weeks)} weeks**",
            whole(everybody),
            whole(buyers(weeks)),
            f"**{share(share_of_all_found(weeks, MODEL))}**",
            share(share_found(weeks, MODEL)),
            f"**{share(share_of_all_found(weeks, rule))}**",
            share(share_found(weeks, rule)),
            points(share_of_all_found(weeks, MODEL) - share_of_all_found(weeks, rule)),
        ]
    )
    if rule == rule_then:
        same_rule = "It was the rule to beat in the judging weeks of step 2.2 as well."
    else:
        same_rule = (
            f'In the judging weeks of step 2.2 the rule to beat was "{NAME_OF_RULE[rule_then]}".'
        )
    blocks = [
        wrap(
            "In each live week the scored customers stand in a line, the one with the "
            "highest score first, and the line is cut into 100 parts of equal size. The top "
            "tenth are the first ten parts, as in step 2.2. The read-out answers what a "
            "marketing team asks: if we can reach only this tenth of our customers, how many "
            "of next week's buyers are among them?"
        ),
        wrap(
            "The owner of the project decided that the answer is given in two ways. First "
            "as a share of **all** customers who bought in the week. That is what a "
            "marketing team sees in its sales. Next to it as a share of the **buyers with a "
            "score**, which is the measure of step 2.2. The two differ by the buyers without "
            "a score: new customers, and customers back after more than a year."
        ),
        verdict_in_words(tables),
        wrap(
            f"The rule to beat is the better of the two simple rules over the live weeks. "
            f'That is "{NAME_OF_RULE[rule]}" with {share(share_of_all_found(weeks, rule))} '
            f'of all buyers. {same_rule} The other rule, "{NAME_OF_RULE[other]}", found '
            f"{share(share_of_all_found(weeks, other))}. A tenth of the scored customers "
            f"picked by chance would hold {share(BY_CHANCE, 0)} of the buyers with a score, "
            f"which is {share(chance_among_all(weeks))} of all buyers of these weeks. So "
            f"the rule finds {decimal(share_found(weeks, rule) / BY_CHANCE, 1)} times as "
            f"many as chance and the model "
            f"{decimal(share_found(weeks, MODEL) / BY_CHANCE, 1)} times. "
            f"{more_than(found(weeks, MODEL), found(weeks, rule))}"
        ),
        picture(
            "live_buyers_found_by_week",
            f"Two lines over the {len(weeks)} live weeks from {from_to(weeks)}: the share of "
            f"all buyers of each week that the model found in its top tenth, and the share "
            f'that the simple rule "{NAME_OF_RULE[rule]}" found. Over all weeks together '
            f"the model found {share(share_of_all_found(weeks, MODEL))} and the rule "
            f"{share(share_of_all_found(weeks, rule))}."
            + (
                " A grey band marks the weeks in which nothing was sold through sales channel 1."
                if unusual
                else ""
            ),
        ),
        table(
            [
                "Week from",
                "All buyers",
                "Of them with a score",
                "The model: of all buyers",
                "The model: of the buyers with a score",
                "The rule: of all buyers",
                "The rule: of the buyers with a score",
                "Model minus rule, in points of all buyers",
            ],
            rows,
        ),
        wrap(
            f'"The rule" in this table is the rule to beat, "{NAME_OF_RULE[rule]}". A '
            f"difference in the last column is worked out before the shares are rounded, so "
            f"it can be 0.1 away from the difference of the two rounded shares."
        ),
    ]
    if unusual:
        blocks.append(
            wrap(
                f"\\* Nothing was sold through sales channel 1 in this week. Without "
                f"{'this week' if len(unusual) == 1 else f'these {in_a_word(len(unusual))} weeks'}"
                f", over the other {len(usual)}, the model found "
                f"{share(share_of_all_found(usual, MODEL))} of all buyers and the rule "
                f"{share(share_of_all_found(usual, rule))}."
            )
        )
    blocks.append(sources("replay_weekly"))
    return "\n\n".join(blocks)


def for_a_marketing_team(tables: Tables) -> str:
    weeks = live_weeks(tables)
    rule = rule_to_beat(tables)
    scored = total(weeks, "scored_customers")
    in_top = total(weeks, "customers_in_top_tenth")
    bought = buyers(weeks)
    tenths = [week["customers_in_top_tenth"] for week in weeks]
    how_many = (
        whole(tenths[0])
        if min(tenths) == max(tenths)
        else f"between {whole(min(tenths))} and {whole(max(tenths))}"
    )
    holds(
        all(
            0 <= week[f"top_tenth_pieces_{order}"] <= week["pieces"]
            and 0 <= week[f"top_tenth_spend_{order}"] <= week["spend"] * (1 + 1e-9)
            for week in weeks
            for order in (MODEL, *RULES)
        )
        and all(week["pieces"] > 0 and week["spend"] > 0 for week in weeks),
        "A top tenth bought no more than was sold in its week.",
    )
    pieces = {order: share_of_pieces(weeks, order) for order in (MODEL, rule)}
    spend = {order: share_of_spend(weeks, order) for order in (MODEL, rule)}
    by_pieces = set_against(pieces[MODEL], pieces[rule], "more than", "less than", "as much as")
    by_spend = set_against(spend[MODEL], spend[rule], "more than", "less than", "as much as")
    if by_pieces == by_spend:
        against_the_rule = (
            f"By pieces and by spend alike, the model's top tenth stands for {by_pieces} "
            f"the rule's."
        )
    else:
        against_the_rule = (
            f"By pieces the model's top tenth stands for {by_pieces} the rule's, and by "
            f"spend for {by_spend} the rule's."
        )
    return "\n\n".join(
        [
            wrap(
                f"The top tenth of a live week holds {how_many} customers. Two more "
                f"read-outs say what reaching them is worth. Neither is part of the verdict."
            ),
            wrap(
                f"**How many of them buy.** Of all scored customers of the live weeks, "
                f"{share(bought / scored)} bought in their week. Of the customers in the "
                f"model's top tenth, {share(found(weeks, MODEL) / in_top)} did, and of those "
                f"in the rule's top tenth, {share(found(weeks, rule) / in_top)}. So a "
                f"customer in the model's top tenth was "
                f"{decimal((found(weeks, MODEL) / in_top) / (bought / scored), 1)} times as "
                f"likely to buy as a scored customer picked by chance."
            ),
            wrap(
                f"**How much of the week's sales they stand for.** The customers of the "
                f"model's top tenth bought {share(pieces[MODEL])} of all pieces sold in the "
                f"live weeks, and {share(spend[MODEL])} of everything spent in them was "
                f"theirs. For the top tenth of the rule "
                f'"{NAME_OF_RULE[rule]}" it is {share(pieces[rule])} of the pieces and '
                f"{share(spend[rule])} of the spend. {against_the_rule} "
                f'"All" means every customer, with or without a score. Sales are given as '
                f"shares, because the prices in the data are scaled numbers and no currency."
            ),
            picture(
                "what_the_top_tenth_stands_for",
                f"Three pairs of bars for the {len(weeks)} live weeks together. The top "
                f"tenth of the model holds {share(share_of_all_found(weeks, MODEL))} of all "
                f"buyers, {share(pieces[MODEL])} of all pieces sold and "
                f"{share(spend[MODEL])} of all that was spent. The top tenth of the simple "
                f'rule "{NAME_OF_RULE[rule]}" holds '
                f"{share(share_of_all_found(weeks, rule))}, {share(pieces[rule])} and "
                f"{share(spend[rule])}.",
            ),
            sources("replay_weekly"),
        ]
    )


def the_forecast(tables: Tables) -> str:
    weeks = live_weeks(tables)
    model = model_row(tables)
    expected, bought = expected_buyers(weeks), buyers(weeks)
    scored = total(weeks, "scored_customers")
    top_expected = total(weeks, "top_tenth_customers_expected_to_buy")
    top_bought = found(weeks, MODEL)
    bought_before = model["training_customer_weeks_that_bought"] / model["training_customer_weeks"]

    def off(week: Row) -> float:
        """How far the forecast of a week was from what happened, as a share of the buyers."""
        return week["scored_customers_expected_to_buy"] / week["scored_customers_who_bought"] - 1

    too_high = [week for week in weeks if off(week) > 0]
    too_low = [week for week in weeks if off(week) < 0]
    right = len(weeks) - len(too_high) - len(too_low)
    by_week = [
        text
        for text, number in (
            (f"too high in {len(too_high)}", len(too_high)),
            (f"too low in {len(too_low)}", len(too_low)),
            (f"exactly right in {right}", right),
        )
        if number
    ]
    furthest = max(weeks, key=lambda week: (abs(off(week)), week["week_start"]))

    def table_row(week: Row) -> list[str]:
        return [
            day_text(week["week_start"]),
            whole(week["scored_customers"]),
            whole(week["scored_customers_expected_to_buy"]),
            whole(week["scored_customers_who_bought"]),
            change(off(week)),
            whole(week["top_tenth_customers_expected_to_buy"]),
            whole(week["top_tenth_customers_who_bought_model"]),
        ]

    rows = [table_row(week) for week in weeks]
    rows.append(
        [
            f"**All {len(weeks)} weeks**",
            whole(scored),
            f"**{whole(expected)}**",
            f"**{whole(bought)}**",
            change(expected / bought - 1),
            whole(top_expected),
            whole(top_bought),
        ]
    )
    return "\n\n".join(
        [
            wrap(
                "A score is the chance that a customer buys in the week. Add up the scores "
                "of all scored customers of a week, and the sum is the number of buyers that "
                "the model expects among them. The page of step 2.2 could not say whether "
                "these chances are right, because its measure looks only at the order of the "
                "customers. The replay can set them against what happened."
            ),
            wrap(
                f"Over the {len(weeks)} live weeks the model expected {whole(expected)} "
                f"buyers among the scored customers, and {whole(bought)} bought: the "
                f"forecast was {how_far_off(expected, bought)}. Of the {len(weeks)} weeks, "
                f"it was {in_words(by_week)}. It was furthest off in the week from "
                f"{day_text(furthest['week_start'])}, with "
                f"{whole(furthest['scored_customers_expected_to_buy'])} buyers expected and "
                f"{whole(furthest['scored_customers_who_bought'])} who bought."
            ),
            wrap(
                f"As shares of the scored customers: the model expected "
                f"{share(expected / scored)} of them to buy in their week, and "
                f"{share(bought / scored)} did. In the {model['training_weeks']} weeks that "
                f"the model had learned from, {share(bought_before)} of the scored "
                f"customers had bought in their week. The model is given nothing about the "
                f"time of the year."
            ),
            wrap(
                f"In the top tenth of the model's line the forecast was "
                f"{whole(top_expected)} buyers, and {whole(top_bought)} of these customers "
                f"bought: {how_far_off(top_expected, top_bought)}."
            ),
            wrap(
                "The order of the customers and the size of the forecast are two different "
                "things. A list can put the right customers first while the number of buyers "
                "it promises is off, and the other way round. A team that only chooses whom "
                "to reach needs the order. A team that plans how many orders to expect needs "
                "the forecast as well."
            ),
            picture(
                "expected_and_real_buyers",
                f"Two lines over the {len(weeks)} live weeks: the number of buyers that the "
                f"model expected among the scored customers of each week, and the number of "
                f"scored customers who bought. Over all weeks together {whole(expected)} "
                f"were expected and {whole(bought)} bought.",
            ),
            table(
                [
                    "Week from",
                    "Scored customers",
                    "Expected to buy",
                    "Bought",
                    "Expected against bought",
                    "Top tenth: expected to buy",
                    "Top tenth: bought",
                ],
                rows,
            ),
            sources("replay_weekly", "replay_model"),
        ]
    )


def without_a_score(tables: Tables) -> str:
    weeks = live_weeks(tables)
    everybody = all_buyers(weeks)
    not_scored = total(weeks, "buying_customers_not_scored")
    by_week = [week["buying_customers_not_scored"] / week["buying_customers"] for week in weeks]
    return "\n\n".join(
        [
            wrap(
                f"{whole(not_scored)} of the {whole(everybody)} buyers of the live weeks had "
                f"no score: {share(not_scored / everybody)}. They had not bought in the 52 "
                f"weeks before their week. They are new customers, or customers who came "
                f"back after more than a year. By week the share lay between "
                f"{share(min(by_week))} and {share(max(by_week))}. Over the weeks to learn "
                f"from it was {share(target_charts.share_without_a_score(tables))}, as "
                f"[step 2.1](target_and_features.md) found."
            ),
            wrap(
                f"These buyers stand in no line, so no list that is made from past "
                f"purchases can hold them, whether a model makes it or a simple rule. That "
                f"is the whole difference between the two shares of the read-out: the model "
                f"found {share(share_found(weeks, MODEL))} of the buyers with a score, which "
                f"is {share(share_of_all_found(weeks, MODEL))} of all buyers."
            ),
            sources("replay_weekly"),
        ]
    )


def next_to_step_2_2(tables: Tables) -> str:
    judging, live = judging_weeks(tables), live_weeks(tables)
    rule_then, rule_now = model_charts.rule_to_beat(tables), rule_to_beat(tables)
    model_then = model_page.model_row(tables)
    model_now = model_row(tables)
    then = {order: share_found(judging, order) for order in (MODEL, rule_then)}
    now = {order: share_found(live, order) for order in (MODEL, rule_now)}
    lead_then, lead_now = then[MODEL] - then[rule_then], now[MODEL] - now[rule_now]
    won_then, won_now = len(model_page.weeks_won(tables)), len(weeks_won(tables))
    unusual_then = model_page.without_channel_1(tables, judging)
    unusual_now = live_without_channel_1(tables, live)

    def column(some_weeks: Rows, model: Row, shares: dict, rule: str, lead: float, won: int):
        scored = total(some_weeks, "scored_customers")
        return [
            from_to(some_weeks),
            f"{model['training_weeks']} weeks, {whole(model['training_customer_weeks'])} "
            f"customer-weeks",
            whole(scored),
            f"{whole(buyers(some_weeks))} ({share(buyers(some_weeks) / scored)})",
            share(shares[MODEL]),
            f'{share(shares[rule])} ("{NAME_OF_RULE[rule]}")',
            points(lead),
            f"{won} of {len(some_weeks)}",
        ]

    names = [
        "Weeks",
        "The model had learned from",
        "Scored customers",
        "Of them bought in their week",
        "The model: buyers with a score found in the top tenth",
        "The rule to beat",
        "Model minus rule, in points",
        "Weeks in which the model found more than the rule",
    ]
    rows = [
        list(row)
        for row in zip(
            names,
            column(judging, model_then, then, rule_then, lead_then, won_then),
            column(live, model_now, now, rule_now, lead_now, won_now),
            strict=True,
        )
    ]
    the_model = set_against(
        now[MODEL],
        then[MODEL],
        "a larger share of the buyers with a score in the live weeks than",
        "a smaller share of the buyers with a score in the live weeks than",
        "the same share of the buyers with a score in the live weeks as",
    )
    the_rule = set_against(
        now[rule_now],
        then[rule_then],
        "a larger share than before",
        "a smaller share than before",
        "the same share as before",
    )
    if points(lead_now) == points(lead_then):
        the_lead = f"The difference between the two is {points(lead_now)} points in both parts."
    else:
        the_lead = (
            f"The difference between the two "
            f"{'grew' if lead_now > lead_then else 'shrank'} from {points(lead_then)} to "
            f"{points(lead_now)} points."
        )
    which_rule = (
        "The rule"
        if rule_then == rule_now
        else "The rule to beat, which is another rule in the live weeks,"
    )
    if unusual_then and not unusual_now:
        unusual = (
            f" {in_a_word(len(unusual_then)).capitalize()} of the judging weeks were weeks "
            f"in which nothing was sold through sales channel 1, and none of the live weeks "
            f"was."
        )
    elif unusual_then or unusual_now:
        unusual = (
            f" Nothing was sold through sales channel 1 in {in_a_word(len(unusual_then))} of "
            f"the judging weeks and in {in_a_word(len(unusual_now))} of the live weeks."
        )
    else:
        unusual = ""
    marked = (
        " A short bar at the bottom marks the weeks in which nothing was sold through sales "
        "channel 1."
        if unusual_then or unusual_now
        else ""
    )
    return "\n\n".join(
        [
            wrap(
                "Step 2.2 judged the model on the 12 weeks before the live weeks. The two "
                "results can be set side by side by the measure of step 2.2, the share of "
                "the buyers with a score. The live weeks tell whether what the judging weeks "
                "said is true of later weeks as well, weeks that had no part in building the "
                "model."
            ),
            table(["", "Judging weeks, step 2.2", "Live weeks, the replay"], rows, words=3),
            wrap(
                f"The model found {the_model} in the judging weeks: {share(now[MODEL])} "
                f"against {share(then[MODEL])}. {which_rule} found {the_rule}: "
                f"{share(now[rule_now])} against {share(then[rule_then])}. {the_lead}"
            ),
            wrap(
                f"The two parts are not one test done twice. For the judging weeks the model "
                f"had learned from {model_then['training_weeks']} weeks, and for the live "
                f"weeks from {model_now['training_weeks']}.{unusual} The rule to beat is "
                f"picked anew on each part, on the weeks themselves."
            ),
            picture(
                "judging_and_live_weeks",
                f"Two lines over {len(judging)} judging weeks and {len(live)} live weeks, "
                f"from {day_text(judging[0]['week_start'])} to "
                f"{day_text(live[-1]['last_day'])}: the share of each week's buyers with a "
                f"score that the model found in its top tenth, and the share that the simple "
                f"rule to beat found. A thin line parts the judging weeks from the live "
                f"weeks, and the lines are not joined across it. In the judging weeks the "
                f"model found {share(then[MODEL])} and the rule {share(then[rule_then])}, in "
                f"the live weeks {share(now[MODEL])} and {share(now[rule_now])}.{marked}",
            ),
            sources("propensity_lift_weekly", "propensity_model", "replay_weekly", "replay_model"),
        ]
    )


def cannot_say(tables: Tables) -> str:
    weeks = live_weeks(tables)
    model = model_row(tables)
    return bullets(
        [
            "**Whether reaching these customers changes anything.** A customer at the top "
            "of the line is likely to buy. Whether they buy because of a message, or would "
            "have bought anyway, this data cannot say. Who buys because of an offer is the "
            "question of stage 3.",
            f"**How the model does at another time of the year.** The live weeks are "
            f"{len(weeks)} weeks of one summer, from {from_to(weeks)}. The weeks around "
            f"Black Friday, which sell the most, are not among them.",
            f"**Whether training again every week would find more buyers.** The model "
            f"learned once, from the {model['training_weeks']} weeks before the live weeks, "
            f"and then scored all {len(weeks)} of them. A retailer could let it learn again "
            f"each week. That was not tried.",
            "**Which differences are more than chance.** The page gives no margin of error. "
            "The table by week shows how much the shares move from week to week, and a "
            "difference smaller than that should be read with care.",
            "**Whether the chances are right for every group of customers.** The forecast "
            "was set against what happened for all scored customers and for the top tenth. "
            "Other parts of the line were not looked at.",
            "**How to reach the buyers without a score.** They are new, or back after more "
            "than a year, and nothing in their purchases tells them apart before they buy.",
            "**What a real week would add.** The replay uses weeks of the past. It leaves "
            "out everything that happens between a score and a purchase in real life: a "
            "message that is sent late, a product that is sold out, a customer who has "
            "moved.",
        ]
    )


def can_change() -> str:
    return bullets(
        [
            "**Which share comes first.** The owner chose the share of all buyers, with the "
            "share of the buyers with a score next to it. The verdict counts buyers, so it "
            "is the same either way.",
            "**How often the model learns again.** Once, before the live weeks. Learning "
            "again every week is closer to what a retailer would do, and it means twelve "
            "trainings in place of one.",
            f"**What counts as holding up.** More buyers than the better simple rule over "
            f"all live weeks together, and in at least {WEEKS_TO_WIN} of the {LIVE_WEEKS} "
            f"weeks.",
            "**The cut.** The top tenth of the scored customers. A team that reaches fewer "
            "customers or more would read another cut, as the page of step 2.2 shows for "
            "the judging weeks.",
            "**Which weeks are live.** The last 12 weeks of the data. They can be seen for "
            "the first time only once, so other live weeks would need data that this "
            "project has not looked at.",
        ]
    )


def comes_next() -> str:
    return wrap(
        "Stage 2 ends with this page, and "
        "[the walkthrough of stage 2](walkthroughs/stage_2.md) tells the whole stage in "
        "plain words. Stage 3 asks another question: who really needs a discount. A model "
        "of this stage says who is likely to buy. It does not say whose buying an offer "
        "changes. That takes a test in which offers were given at random, and which test the "
        "project can use is an open point on [the decisions page](decisions.md)."
    )


def how_made(tables: Tables, run: str) -> str:
    folder = REPLAY.folder.as_posix()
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
            "The replay job lets the best model of the comparison learn from the weeks "
            "before the live weeks, scores the live weeks and stores the scores in the "
            "dataset `ml`: [src/retail/replay](../src/retail/replay). It reads what "
            "happened in a live week only after all scores are fixed. Its log shows counts "
            "and times, and nothing about how good the model is.",
            f"The replay of this page ran on {day_text(model['run_on'])}, with "
            f"{in_words(versions)}. Everything that is drawn by chance starts from one "
            f"fixed number, and a test makes sure on made-up rows that two runs write the "
            f"same tables.",
            "dbt then checks the tables of the job and builds two small result tables in "
            "the dataset `reporting`, `replay_weekly` and `replay_model`. The SQL is in "
            "[dbt/models/reporting](../dbt/models/reporting). Every figure of this page is "
            "counted there, in SQL, a second time: the job counts the buyers in Python, and "
            "a check makes sure that the two agree for each of the three lines in every "
            "live week.",
            "More checks make sure that every scored customer of a live week has exactly "
            "one score, that the model learned from the weeks before the live weeks and "
            "from no other, and that the result tables add up to the weekly sales of step "
            "1.2.",
            f'The job "Build the tables" runs all of this on the full data. The job "Print '
            f'the answers" then prints the result tables: [this run]({REPOSITORY}/actions/'
            f"runs/{run}). Only totals are printed, and no count of 1 to "
            f"{SMALLEST_GROUP - 1} customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            f"fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.replay_page` draws the charts and writes this "
            "page from the saved tables. A test writes the page once more and compares, so "
            "the page and the tables cannot drift apart.",
        ]
    )


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds all four sets of saved result tables."""
    weeks = live_weeks(tables)
    holds(
        all(
            week["week_start"].weekday() == 2
            and week["last_day"] == week["week_start"] + timedelta(days=6)
            for week in weeks
        ),
        "A week runs from Wednesday to Tuesday.",
    )
    holds(
        sorted(row["candidate"] for row in of_kind(tables, A_RULE))
        == sorted(NAME_OF_RULE.values()),
        "The two simple rules of the replay are the two of the comparison.",
    )
    step_2_2 = "found that it beats" if model_page.verdict(tables) else "did not find that it beats"
    blocks = [
        "# The replay: does the model hold up in weeks it had never seen?",
        "<!-- This page is written by src/retail/reports/replay_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            f"Stage 2 of the project asks who is likely to buy. "
            f"[Step 2.1](target_and_features.md) settled what is predicted and from which "
            f"facts. [Step 2.2](model_comparison.md) compared many models, named the best "
            f"one and {step_2_2} a simple rule on the weeks it was judged on. This "
            f"page is step 2.3, the last step of the stage. It replays the last "
            f"{len(weeks)} weeks of the data, from {from_to(weeks)}, as if each of them were "
            f"the coming week: the model gave every customer a score for the week first, and "
            f"only then was it read who bought."
        ),
        wrap(
            "Until this step the project had looked at two things about these weeks: how "
            "much was sold in each of them, which step 1.2 showed for every week of the "
            "data, and how many customers get a score. Who of the scored customers bought "
            "had not been looked at, and no model had learned from these weeks."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## What was replayed",
        what_was_replayed(tables),
        "## The read-out: next week's buyers found in the top tenth",
        the_read_out(tables),
        "## What the top tenth is worth to a marketing team",
        for_a_marketing_team(tables),
        "## The forecast: how many buyers the model expected",
        the_forecast(tables),
        "## Buyers without a score",
        without_a_score(tables),
        "## The judging weeks of step 2.2 next to the live weeks",
        next_to_step_2_2(tables),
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
    """All four sets of saved result tables together, and the run they come from."""
    replay, run = saved_answers(REPLAY)
    comparison, comparison_run = saved_answers(MODEL_COMPARISON)
    target, target_run = saved_answers(TARGET_AND_FEATURES)
    business, business_run = saved_answers(BUSINESS_QUESTIONS)
    if not run == comparison_run == target_run == business_run:
        raise AnswersError("The four sets of saved tables do not come from the same run.")
    return {**business, **target, **comparison, **replay}, run


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = replay_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {replay_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
