"""Write the page of step 2.1: what the model of stage 2 predicts, and from which facts.

    uv run python -m retail.reports.target_page

draws the charts (target_charts.py) and writes docs/target_and_features.md. Both are made from
the saved result tables in reports/target_and_features and reports/business_questions
(collect_answers.py), and from nothing else.

The rules are not made here. What is predicted, for whom and from which features was written
down in docs/decisions.md before the tables of this page were built from the full data for
the first time. This file puts those rules into plain words and adds the first figures.

As on the other pages of results, no result is typed by hand. A sentence also says things
that are not numbers, such as "the highest week" or "falls from group to group". Each such
claim is tested against the tables before the sentence is written (the function "holds" of
findings.py). If the tables one day no longer support a sentence, this file stops, names the
sentence and writes nothing. Then a person has to look at the numbers and write the sentence
anew.

The live weeks. The last weeks of the data are kept for judging the model, so nothing about
what happened in them may be looked at yet. The result tables leave those figures empty, and
this file reads the sales of the findings page only for the weeks to learn from. A test
changes the saved sales of the live weeks and makes sure that the page stays the same.
"""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

from retail.propensity.inputs import FIRST_FEATURES, MORE_FEATURES
from retail.reports import findings, target_charts
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    SMALLEST_GROUP,
    TARGET_AND_FEATURES,
    AnswersError,
)
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.findings import (
    REPOSITORY,
    FindingsError,
    black_friday,
    bullets,
    holds,
    in_a_row,
    one,
    share,
    table,
    total,
    week_from,
    whole,
    wrap,
)
from retail.reports.markdown_page import in_a_word
from retail.reports.target_charts import (
    DAYS_SINCE_LAST_PURCHASE,
    WEEKS_A_YEAR_AGO,
    WEEKS_WITH_PURCHASE,
    bought,
    groups,
    live_weeks,
    share_who_bought,
    share_without_a_score,
    weeks_to_learn_from,
    without_a_score,
)

PAGE = Path("docs/target_and_features.md")
# The commit that holds the rules of this step, and the first run of "Build the tables" that
# built the two tables of this page from the full data. The commit was pushed before that run
# started, and the tables did not exist before it.
RULES_COMMIT = "943ea2b9ab50214b7da726960977c75f55511708"
FIRST_BUILD = "51875589164"
# One more commit lies between the two. It gave a step of one check another name, because
# BigQuery could not read the first one. It changed no rule and no table.
NAME_COMMIT = "bcb60ca7dfb13d85e0203633f04c3571f407c848"
# A feature looks back this many weeks from its cut-off date, and so many weeks are predicted.
LOOKS_BACK_WEEKS = 52
# The three stretches of time, in weeks, for which purchases are counted.
STRETCHES = (4, 13, 52)
# What is counted for each stretch, as the columns of features_customer_week begin.
COUNTED_FOR_EACH_STRETCH = (
    "weeks_with_purchase",
    "shopping_days",
    "pieces",
    "spend_in_billionths",
)
# The first question of the findings page, for a link to it. Its answer is not worked out
# here, because it reads the sales of every week, also of the live weeks. A test follows the
# link to the heading.
QUESTION_1 = "How do sales move from week to week through the year?"
# The columns of target_weekly that say what happened in a week. They are empty for a live week.
WHAT_HAPPENED = (
    "scored_customers_who_bought",
    "share_of_scored_who_bought",
    "buying_customers",
    "buying_customers_not_scored",
    "share_of_buyers_scored",
)

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{target_charts.FOLDER.as_posix()}/{name}.png)"


def sources(*names: str) -> str:
    """The line under a part of the page: where its numbers and its SQL are."""
    folder = TARGET_AND_FEATURES.folder.as_posix()
    files = [f"[{name}.csv](../{folder}/{name}.csv)" for name in names]
    queries = [f"[{name}.sql](../dbt/models/reporting/{name}.sql)" for name in names]
    return wrap(f"The numbers: {in_words(files)}. The SQL: {in_words(queries)}.")


def feature_names() -> list[str]:
    """The features of step 2.1, in the order of the columns of features_customer_week.

    Step 2.2 added more columns behind them (MORE_FEATURES). This page describes the
    features of its own step and says that more were added.
    """
    names = ["days_since_last_purchase", "weeks_since_first_purchase"]
    names += [f"{what}_last_{weeks}" for weeks in STRETCHES for what in COUNTED_FOR_EACH_STRETCH]
    names += ["pieces_channel_2_last_52", "weeks_with_purchase_a_year_ago"]
    holds(tuple(names) == FIRST_FEATURES, "The features of this page are those of step 2.1.")
    return names


def scored(week: Row) -> int:
    return week["scored_customers"]


def from_to(weeks: Rows) -> str:
    """The days that a run of weeks covers: "from 1 Jul 2020 to 22 Sep 2020"."""
    return f"from {day_text(weeks[0]['week_start'])} to {day_text(weeks[-1]['last_day'])}"


def holds_black_friday(week: Row) -> bool:
    return week["week_start"] <= black_friday(week["week_start"].year) <= week["last_day"]


def weeks_without_channel_1(tables: Tables) -> Rows:
    """The weeks to learn from in which nothing was sold through channel 1, in order."""
    runs = target_charts.weeks_without_channel_1(tables)
    holds(len(runs) == 1, "The weeks without sales through channel 1 are one run of weeks.")
    start, end = runs[0]
    weeks = [week for week in weeks_to_learn_from(tables) if start <= week["week_start"] <= end]
    holds(
        all(
            week["week_start"].year == 2020 and week["week_start"].month in (3, 4) for week in weeks
        ),
        "The weeks without sales through channel 1 are in spring 2020.",
    )
    return weeks


def black_friday_week(tables: Tables) -> Row:
    """The one week to learn from that holds a Black Friday."""
    found = [week for week in weeks_to_learn_from(tables) if holds_black_friday(week)]
    holds(len(found) == 1, "Exactly one week to learn from holds a Black Friday.")
    return found[0]


def part_of(rows: Rows, some: Rows, column: str) -> float:
    """A few groups of a feature as a share of all its groups, in one column."""
    return total(some, column) / total(rows, column)


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def in_short(tables: Tables) -> str:
    weeks = target_charts.weeks(tables)
    to_learn_from, live = weeks_to_learn_from(tables), live_weeks(tables)
    fewest, most = min(weeks, key=scored), max(weeks, key=scored)
    lowest, highest = min(to_learn_from, key=bought), max(to_learn_from, key=bought)
    days = groups(tables, DAYS_SINCE_LAST_PURCHASE)
    holds(
        holds_black_friday(highest),
        "The week in which the largest share of the scored customers bought holds Black Friday.",
    )
    holds(
        days[0]["band_name"] == "1 to 7 days" and days[-1]["band_name"] == "183 to 364 days",
        "The groups of the days since the last purchase run from 1 to 7 days to 183 to 364 days.",
    )
    return bullets(
        [
            "**What is predicted.** Whether a customer buys at least one piece in a week. A "
            "week runs from Wednesday to Tuesday, and the answer is yes or no.",
            f"**What a model may know.** How recently, how often and how much the customer "
            f"bought in the {LOOKS_BACK_WEEKS} weeks before that week: {len(feature_names())} "
            f"numbers, called features. Nothing from the first day of the week on is used.",
            f"**Who gets a score.** Every customer who bought in the {LOOKS_BACK_WEEKS} weeks "
            f"before the week. That is between {whole(scored(fewest))} and "
            f"{whole(scored(most))} customers a week.",
            f'**"Yes" is rare.** Over the {len(to_learn_from)} weeks to learn from, '
            f"{share(share_who_bought(tables))} of the scored customers bought in their week. "
            f"It was {share(bought(lowest))} in the lowest week and {share(bought(highest))} "
            f"in the highest, the week with Black Friday.",
            f"**Some buyers cannot be found.** {share(share_without_a_score(tables))} of a "
            f"week's buyers had no score, because they had not bought in the "
            f"{LOOKS_BACK_WEEKS} weeks before. No model that is built on purchases can find "
            f"them.",
            f"**The features say a lot before any model.** Of the customers whose last "
            f"purchase was 1 to 7 days ago, {share(days[0]['share_that_bought'])} bought in "
            f"the following week. Of those whose last purchase was 183 to 364 days ago, "
            f"{share(days[-1]['share_that_bought'])} did.",
            "**No feature looks ahead.** Three guards make sure of it. One of them counts "
            "every row a second time at every build, straight from the purchases before the "
            "cut-off date.",
            f"**The last {len(live)} weeks stay unseen.** They are kept for judging the model. "
            f"About them this page says only how many customers get a score.",
        ]
    )


def rules_first() -> str:
    return wrap(
        f"What is predicted, for whom and from which features was written down before the two "
        f"tables of this page were built from the full data. [This commit]({REPOSITORY}/commit/"
        f"{RULES_COMMIT}) holds the rules, and [this run]({REPOSITORY}/actions/runs/"
        f"{FIRST_BUILD}) built the tables from the full data for the first time, after it. One "
        f"more [commit]({REPOSITORY}/commit/{NAME_COMMIT}) lies between the two. It gave a step "
        f"of one check another name, because BigQuery could not read the first one, and it "
        f"changed no rule. The order matters. Somebody who sees the numbers first can choose "
        f"the target and the features that make a model look good. No rule was changed after "
        f"the first numbers were seen. [decisions.md](decisions.md#during-stage-2) has every "
        f"rule with its reason."
    )


def what_is_predicted(tables: Tables) -> str:
    weeks = target_charts.weeks(tables)
    to_learn_from, live = weeks_to_learn_from(tables), live_weeks(tables)
    first = weeks[0]
    cut_off = first["week_start"]
    year = one(tables["sales_year_on_year"], "period_name", "Whole year")
    holds(
        cut_off == year["first_day_year_2"]
        and cut_off - timedelta(weeks=LOOKS_BACK_WEEKS) == year["first_day_year_1"],
        "The first week that is predicted is the first week of year 2, and the 52 weeks before "
        "it are year 1.",
    )
    example = table(
        ["For the week from " + day_text(cut_off), "From", "To"],
        [
            [
                "The purchases that the features may use",
                day_text(cut_off - timedelta(weeks=LOOKS_BACK_WEEKS)),
                day_text(cut_off - timedelta(days=1)),
            ],
            ["The cut-off date", day_text(cut_off), ""],
            ["The week that is predicted", day_text(cut_off), day_text(first["last_day"])],
        ],
        words=3,
    )
    return "\n\n".join(
        [
            wrap(
                "For one customer and one week: does the customer buy at least one piece in "
                "that week? The answer is yes or no. This is the **target**: what the model "
                "has to predict. The weeks are the ones of every other table of the project. "
                "They run from Wednesday to Tuesday and are named by their first day."
            ),
            wrap(
                "The first day of the week is its **cut-off date**. A **feature** is a fact "
                "about a customer that the model is given. A feature may use every purchase "
                "up to the day before the cut-off date, and nothing from the cut-off date on. "
                "That is what the retailer knows on the morning of that day: what was bought "
                "until the evening before."
            ),
            example,
            "### The weeks",
            bullets(
                [
                    f"**{len(weeks)} weeks are predicted:** the weeks of year 2, "
                    f"{from_to(weeks)}. Each of them has {LOOKS_BACK_WEEKS} full weeks of data "
                    f"before it. So every customer is described from a stretch of the same "
                    f"length, whichever week is predicted.",
                    f"**The first {len(to_learn_from)} are the weeks to learn from,** "
                    f"{from_to(to_learn_from)}. Every figure on this page about buying comes "
                    f"from them.",
                    f"**The last {len(live)} are the live weeks,** {from_to(live)}. In step "
                    f"2.3 the model is judged on them one by one, as if they were happening "
                    f"now. A week that was looked at while the model was built is no fair test "
                    f"any more. So the result tables leave empty what happened in a live week. "
                    f"This page and its table only say how many customers get a score in "
                    f"them, which is known on the cut-off date of each week. For a later live "
                    f"week that number counts purchases of the live weeks before it too. So it "
                    f"shows whether the number of customers with a purchase in the last year "
                    f"went up or down, and nothing about how many of the scored customers "
                    f"bought.",
                    "**A piece that was returned later counts as bought.** The data holds no "
                    "returns.",
                ]
            ),
        ]
    )


def who_gets_a_score(tables: Tables) -> str:
    weeks = target_charts.weeks(tables)
    to_learn_from = weeks_to_learn_from(tables)
    fewest, most = min(weeks, key=scored), max(weeks, key=scored)
    ever = total(tables["customers_by_channel_use"], "customers")
    kept, lost = (one(tables["customers_across_years"], "group_order", number) for number in (1, 2))
    question_6 = findings.question_6(tables).question
    holds(
        kept["customer_group"].startswith("Kept") and lost["customer_group"].startswith("Lost"),
        "The first two groups of question 6 are the kept and the lost customers.",
    )
    holds(
        scored(weeks[0]) == kept["customers"] + lost["customers"],
        "The customers scored in the first week are the customers who bought in year 1.",
    )
    holds(scored(most) < ever, "In no week does every customer who ever bought get a score.")

    lowest = min(to_learn_from, key=without_a_score)
    highest = max(to_learn_from, key=without_a_score)
    closed = weeks_without_channel_1(tables)
    by_share = sorted(to_learn_from, key=without_a_score, reverse=True)
    holds(
        sorted(by_share[: len(closed)], key=lambda week: week["week_start"]) == closed,
        "The weeks with the largest share of buyers without a score are the weeks without "
        "sales through channel 1.",
    )
    with_black_friday = black_friday_week(tables)
    march = date(closed[0]["week_start"].year, 3, 1)
    before_march = [week for week in to_learn_from if week["week_start"] < march]
    holds(
        max(before_march, key=without_a_score) == with_black_friday,
        "Of the weeks that start before March 2020, the week with Black Friday has the largest "
        "share of buyers without a score.",
    )
    near_a_tenth = [week for week in to_learn_from if 0.08 <= without_a_score(week) <= 0.12]
    holds(
        2 * len(near_a_tenth) > len(to_learn_from) and highest["week_start"].month == 4,
        "In most weeks about a tenth of the buyers had no score, and the highest week is in April.",
    )
    buyers = total(to_learn_from, "buying_customers")
    not_scored = total(to_learn_from, "buying_customers_not_scored")
    return "\n\n".join(
        [
            wrap(
                f"A customer has a row for a week if they bought at least one piece in the "
                f"{LOOKS_BACK_WEEKS} weeks before its cut-off date. Everybody else has no row "
                f"for that week and gets no score. Purchases are all that is known about a "
                f"customer on a given day. The customer file has no dates, so it cannot say "
                f"whether somebody who first buys later was already a customer on the cut-off "
                f"date."
            ),
            bullets(
                [
                    f"The number of scored customers lies between {whole(scored(fewest))}, in "
                    f"the week from {week_from(fewest)}, and {whole(scored(most))}, in the week "
                    f"from {week_from(most)}. The data holds {whole(ever)} customers who bought "
                    f"at least once.",
                    f"In the first week these are exactly the customers who bought in year 1: "
                    f"the kept and the lost customers of [question 6](findings.md#"
                    f"{findings.anchor(6, question_6)}) on the findings page, added up.",
                    f"Over all {len(weeks)} weeks that makes "
                    f"{whole(total(weeks, 'scored_customers'))} rows, one for each scored "
                    f"customer in each week. This page calls such a row a **customer-week**. "
                    f"{whole(total(to_learn_from, 'scored_customers'))} of them are in the "
                    f"{len(to_learn_from)} weeks to learn from.",
                ]
            ),
            "### Some buyers have no score",
            picture(
                "buyers_without_a_score_by_week",
                f"Line chart of the share of a week's buyers who had no score, for the "
                f"{len(to_learn_from)} weeks to learn from. In most weeks it is near 10 "
                f"percent. It rises to {share(without_a_score(highest), 0)} in April "
                f"{highest['week_start'].year}, in the weeks without sales through channel 1, "
                f"and falls back. The live weeks are a grey band without a line.",
            ),
            wrap(
                f"A customer who buys in a week without having bought in the "
                f"{LOOKS_BACK_WEEKS} weeks before has no row for that week. They are new, or "
                f"they are back after more than a year. Counted week by week, the "
                f"{len(to_learn_from)} weeks to learn from have {whole(buyers)} buyers, and "
                f"{whole(not_scored)} of them had no score: "
                f"{share(share_without_a_score(tables))}. A customer who buys in several weeks "
                f"is counted in each of them."
            ),
            bullets(
                [
                    f"The share was lowest in the week from {week_from(lowest)} with "
                    f"{share(without_a_score(lowest))}, and highest in the week from "
                    f"{week_from(highest)} with {share(without_a_score(highest))}.",
                    f"The {in_a_word(len(closed))} highest weeks are the "
                    f"{in_a_word(len(closed))} weeks of spring 2020 in which nothing was sold "
                    f"through channel 1, {from_to(closed)}. In them between "
                    f"{share(min(without_a_score(week) for week in closed))} and "
                    f"{share(max(without_a_score(week) for week in closed))} of the buyers had "
                    f"no score.",
                    f"Before March {march.year} the highest week was the week with Black "
                    f"Friday, with {share(without_a_score(with_black_friday))}.",
                ]
            ),
            "**What it means.**",
            bullets(
                [
                    f"No model that is built on purchases can find these buyers, however good "
                    f"it is. Over the {len(to_learn_from)} weeks it can find "
                    f"{share(1 - share_without_a_score(tables))} of the buyers at best.",
                    "The design reads a model out as the share of next week's buyers that are "
                    "among the tenth of the customers it puts first. That share can count all "
                    "buyers of the week, or only the buyers with a score, and the two differ. "
                    "Step 2.3 has to say which one it shows.",
                ]
            ),
            sources("target_weekly"),
        ]
    )


def how_often_yes(tables: Tables) -> str:
    to_learn_from = weeks_to_learn_from(tables)
    over_all_weeks = share_who_bought(tables)
    by_share = sorted(to_learn_from, key=bought, reverse=True)
    highest, second, third, fourth = by_share[:4]
    lowest = by_share[-1]
    closed = weeks_without_channel_1(tables)
    holds(holds_black_friday(highest), "The highest week is the week with Black Friday.")
    holds(
        [second, third] == to_learn_from[-2:]
        and all(
            week["week_start"].month == week["last_day"].month == 6 for week in (second, third)
        ),
        "The second and the third highest week are the last two weeks of June.",
    )
    holds(
        (fourth["last_day"].month, fourth["last_day"].day) == (12, 24),
        "The fourth highest week is the week that ends on 24 December.",
    )
    holds(
        lowest["week_start"] + timedelta(days=7) == closed[0]["week_start"],
        "The lowest week is the week before the weeks without sales through channel 1.",
    )
    holds(
        all(bought(week) < over_all_weeks for week in closed),
        "In every week without sales through channel 1 the share of buyers is below the share "
        "of all weeks together.",
    )
    ordinary = [week for week in to_learn_from if 0.05 <= bought(week) <= 0.08]
    holds(
        2 * len(ordinary) > len(to_learn_from),
        "In most weeks between 5 and 8 percent of the scored customers bought.",
    )
    one_in = round(1 / over_all_weeks)
    holds(abs(1 / over_all_weeks - one_in) < 0.25, f"About one scored customer in {one_in} buys.")
    # The pieces sold in each week to learn from, as the findings page counts them.
    sales = target_charts.sales_of_the_weeks_to_learn_from(tables)
    holds(
        [week["week_start"] for week in sales] == [week["week_start"] for week in to_learn_from],
        "The weekly sales of the findings page hold every week to learn from.",
    )
    most_pieces = sorted(sales, key=lambda week: week["pieces"], reverse=True)[:3]
    holds(
        sorted(week["week_start"] for week in most_pieces)
        == sorted(week["week_start"] for week in (highest, second, third)),
        "The three weeks with the largest share of buyers are the three weeks with the most "
        "pieces sold.",
    )
    times = bought(highest) / bought(lowest)
    holds(
        times > 2.5,
        "The highest week has more than two and a half times the share of the lowest.",
    )
    return "\n\n".join(
        [
            picture(
                "share_who_bought_by_week",
                f"Line chart of the share of the scored customers who bought in the week, for "
                f"the {len(to_learn_from)} weeks to learn from. Most weeks lie between 5 and 8 "
                f"percent. The highest point is {share(bought(highest), 0)} in the week with "
                f"Black Friday, and the last two weeks of June 2020 reach "
                f"{share(bought(second), 0)}. The live weeks are a grey band without a line.",
            ),
            wrap(
                f"The {len(to_learn_from)} weeks to learn from hold "
                f"{whole(total(to_learn_from, 'scored_customers'))} customer-weeks, and "
                f"{whole(total(to_learn_from, 'scored_customers_who_bought'))} of them are a "
                f"yes: {share(over_all_weeks)}. So in a week about one scored customer in "
                f"{one_in} buys."
            ),
            bullets(
                [
                    f"**The share follows the calendar.** The highest week is the week with "
                    f"Black Friday, with {share(bought(highest))}. Then come the last two weeks "
                    f"of June 2020, with {share(bought(second))} and {share(bought(third))}, "
                    f"and the week before Christmas, with {share(bought(fourth))}. The first "
                    f"three are also the three of these {len(to_learn_from)} weeks in which "
                    f"the most pieces were sold. The "
                    f"[findings page](findings.md#{findings.anchor(1, QUESTION_1)}) follows "
                    f"the sales through the year.",
                    f"**The lowest week is the week from {week_from(lowest)},** with "
                    f"{share(bought(lowest))}. It is the week before the "
                    f"{in_a_word(len(closed))} weeks in which nothing was sold through channel "
                    f"1. In those weeks the share was between "
                    f"{share(min(bought(week) for week in closed))} and "
                    f"{share(max(bought(week) for week in closed))}.",
                    f"**The highest week has {times:.1f} times the share of the lowest.**",
                ]
            ),
            "**What it means.**",
            bullets(
                [
                    f"**Counting right answers is no way to judge a model.** A model that says "
                    f"no for everybody is right for {share(1 - over_all_weeks)} of the "
                    f"customer-weeks and finds not one buyer. So a model is judged by how many "
                    f"of a week's buyers are among the customers it puts first.",
                    "**A model is compared week by week.** The share of buyers changes a lot "
                    "from week to week, so a number of buyers found says little without its "
                    "week. The model and the simple rule it has to beat are therefore compared "
                    "in the same week, on the same customers.",
                    f"**The weeks to learn from hold an unusual spring.** "
                    f"{in_a_word(len(closed)).capitalize()} of the {len(to_learn_from)} weeks "
                    f"are the weeks without sales through channel 1. A model learns from them "
                    f"as from any other week, and a result that rests on them says so.",
                ]
            ),
            sources("target_weekly"),
        ]
    )


def the_features() -> str:
    names = feature_names()
    last_4, last_13, last_52 = (f"`_last_{weeks}`" for weeks in STRETCHES)
    holds(STRETCHES == (4, 13, 52), "The features count the last 4, 13 and 52 weeks.")

    def of_each_stretch(what: str) -> str:
        return f"`{what}_last_{STRETCHES[0]}`, {last_13}, {last_52}"

    feature_table = table(
        ["Feature", "What it says about the customer", "Values"],
        [
            [
                "`days_since_last_purchase`",
                "Days from the last day with a purchase to the cut-off date",
                "1 to 364",
            ],
            [
                "`weeks_since_first_purchase`",
                f"Weeks from the first purchase of the {LOOKS_BACK_WEEKS} weeks to the cut-off "
                f"date",
                f"1 to {LOOKS_BACK_WEEKS}",
            ],
            [
                of_each_stretch("weeks_with_purchase"),
                "In how many of the last 4, 13 and 52 weeks the customer bought",
                "0 to 4, 0 to 13, 1 to 52",
            ],
            [
                of_each_stretch("shopping_days"),
                "On how many days of those weeks",
                "0 to 28, 0 to 91, 1 to 364",
            ],
            [
                of_each_stretch("pieces"),
                "How many pieces in those weeks",
                "0 or more, and at least 1 in the 52 weeks",
            ],
            [
                of_each_stretch("spend_in_billionths"),
                "What the pieces cost together, in billionths of a price unit",
                "0 or more, and more than 0 in the 52 weeks",
            ],
            [
                "`pieces_channel_2_last_52`",
                f"How many of the pieces of the {LOOKS_BACK_WEEKS} weeks came through sales "
                f"channel 2",
                "0 to all of them",
            ],
            [
                "`weeks_with_purchase_a_year_ago`",
                "In how many of four weeks a year ago the customer bought: the week a year "
                "before the week that is predicted, and the three after it",
                "0 to 4",
            ],
        ],
        words=3,
    )
    return "\n\n".join(
        [
            wrap(
                f"Every feature is counted from the customer's own purchases in the "
                f"{LOOKS_BACK_WEEKS} weeks before the cut-off date, and from nothing else. A "
                f"feature that looked back to the start of the data would see one year of "
                f"purchases in September 2019 and two years in September 2020. The same number "
                f"would then mean different things in different weeks."
            ),
            feature_table,
            wrap(
                f"That makes {len(names)} features. The names with {last_4}, {last_13} and "
                f"{last_52} at the end are three columns each."
            ),
            wrap(
                f"**Added on 26 Dec 2026.** The owner of the project asked for more features "
                f"before the models of step 2.2 are compared. The view now holds "
                f"{len(MORE_FEATURES)} more columns behind these, so "
                f"{len(names) + len(MORE_FEATURES)} features in all. "
                f"[decisions.md](decisions.md#during-stage-2) lists the new ones and gives the "
                f"reasons. They follow the rules of this page: whole numbers, counted from the "
                f"{LOOKS_BACK_WEEKS} weeks before the cut-off date, behind the same three "
                f"guards. The numbers and the charts of this page stay as they are: its first "
                f"look uses three of the {len(names)} features above."
            ),
            bullets(
                [
                    "**How recently, how often, how much.** These are the plainest things a "
                    "retailer knows about a customer.",
                    "**Three stretches of time side by side.** The last 4, 13 and 52 weeks "
                    "together show whether a customer buys more or less than before.",
                    "**A year ago.** Step 1.2 found that sales follow the time of the year. So "
                    "one feature asks whether the customer bought at this time a year ago.",
                    "**Whole numbers only.** Spend is added up as whole billionths of a price "
                    "unit. A sum of decimal numbers changes in its last digits from one build "
                    "to the next, as step 1.3 found. A model sorts and cuts customers by their "
                    "features, so the same customer could fall on another side of a cut. Whole "
                    "numbers come out the same every time.",
                    "**Two views.** `features_customer_week` holds the features and "
                    "`labels_customer_week` the answer, one row per customer and week each. "
                    "They are views: BigQuery stores nothing for them and works the rows out "
                    "from `fct_customer_week` when they are read. [erd.md]"
                    "(erd.md#the-features-and-the-labels-of-stage-2) shows how they connect.",
                ]
            ),
            "### What is not used",
            bullets(
                [
                    "**No label for reduced prices.** The [markdown check](markdown_check.md) "
                    "found that a markdown cannot be read from the prices. The owner of the "
                    "project decided that no such label goes into a model of stage 2.",
                    "**Nothing from the customer file:** not the age, the club status, the "
                    "newsletter or the two flags. The file is one list without a date. A value "
                    "in it may describe the customer at the end of the data, which is after "
                    "every cut-off date, and no check could prove otherwise.",
                    "**Not the time of the year of the week that is predicted.** Each week of "
                    "the year occurs only once in the weeks to learn from, so a model could "
                    "only learn that one week by heart.",
                    "**Not which products were bought.** What a customer buys is the question "
                    "of stage 4.",
                ]
            ),
        ]
    )


def guards(tables: Tables) -> str:
    rows = total(target_charts.weeks(tables), "scored_customers")
    return "\n\n".join(
        [
            wrap(
                "A feature that uses a purchase from the week it predicts, or from a later "
                "week, has seen the future. A model that is built on it looks better than it "
                "is, and the mistake is easy to make and hard to see. The design asks for a "
                "test that fails the build if it happens. There are three guards, and a test "
                "of the guards."
            ),
            bullets(
                [
                    f"**A check on the real data, at every build.** For every customer-week it "
                    f"counts the pieces, the shopping days, the spend and the last purchase a "
                    f"second time: day by day, straight from the purchases of the "
                    f"{7 * LOOKS_BACK_WEEKS} days before the cut-off date. Then it compares "
                    f"them with the features. [The check](../dbt/tests/"
                    f"features_use_only_purchases_from_before_the_cut_off.sql) went through "
                    f"all {whole(rows)} customer-weeks in the [first build from the full data]"
                    f"({REPOSITORY}/actions/runs/{FIRST_BUILD}) and found no difference.",
                    "**A test that takes the future away.** On made-up rows, every purchase "
                    "from a cut-off date on is removed. No feature up to that week may change.",
                    "**A second calculation.** Every feature and every label is worked out "
                    "once more in plain Python, day by day, and compared with what the SQL "
                    "gives.",
                    "**A test of the guards.** A copy of the features is made to look ahead on "
                    "purpose, in two ways. The first two guards have to notice both.",
                ]
            ),
            wrap(
                "The made-up rows are in [tests/test_target_and_features.py]"
                "(../tests/test_target_and_features.py). They test the SQL and feed no result "
                "on this page."
            ),
        ]
    )


def group_table(name: str, rows: Rows) -> str:
    """The groups of one feature: how large each is, and how many bought."""
    return table(
        [
            name,
            "Customer-weeks",
            "Of all customer-weeks",
            "Bought in the following week",
            "Of all that bought",
        ],
        [
            [
                row["band_name"],
                whole(row["customer_weeks"]),
                share(part_of(rows, [row], "customer_weeks")),
                share(row["share_that_bought"]),
                share(part_of(rows, [row], "customer_weeks_that_bought")),
            ]
            for row in rows
        ],
    )


def falls(rows: Rows) -> bool:
    shares = [row["share_that_bought"] for row in rows]
    return all(later < earlier for earlier, later in zip(shares, shares[1:], strict=False))


def rises(rows: Rows) -> bool:
    return falls(rows[::-1])


def first_look(tables: Tables) -> str:
    to_learn_from = weeks_to_learn_from(tables)
    days = groups(tables, DAYS_SINCE_LAST_PURCHASE)
    weeks = groups(tables, WEEKS_WITH_PURCHASE)
    year_ago = groups(tables, WEEKS_A_YEAR_AGO)
    customer_weeks = total(to_learn_from, "scored_customers")
    that_bought = total(to_learn_from, "scored_customers_who_bought")
    for rows in (days, weeks, year_ago):
        holds(
            total(rows, "customer_weeks") == customer_weeks
            and total(rows, "customer_weeks_that_bought") == that_bought,
            "The groups of each feature hold every customer-week of the weeks to learn from.",
        )
    holds(
        [row["band_name"] for row in days[:3]] == ["1 to 7 days", "8 to 14 days", "15 to 28 days"]
        and days[-1]["band_name"] == "183 to 364 days",
        "The first three groups are the last four weeks, and the last group is more than half "
        "a year.",
    )
    holds(falls(days), "The longer ago the last purchase, the smaller the share that bought.")
    holds(
        part_of(days, days[-1:], "customer_weeks") > 0.25,
        "More than a quarter of the customer-weeks have a last purchase more than half a year old.",
    )
    next_week = one(tables["return_rates"], "within_weeks", 1)
    question_4 = findings.question_4(tables).question
    holds(
        days[0]["share_that_bought"] < next_week["share_came_back"],
        "Fewer customers bought again in the very next week than in year 1.",
    )

    holds(
        (weeks[0]["band_name"], weeks[4]["band_name"], weeks[-1]["band_name"])
        == ("1 week", "9 to 13 weeks", "27 to 52 weeks"),
        "The groups of the weeks with a purchase run from 1 week to 27 to 52 weeks, and the "
        "fifth starts at 9 weeks.",
    )
    holds(rises(weeks), "The more weeks with a purchase, the larger the share that bought.")
    holds(
        max(weeks, key=lambda row: row["customer_weeks"]) == weeks[0],
        "The customers who bought in one week only are the largest group.",
    )
    holds(
        0.45 < weeks[-1]["share_that_bought"] < 0.55,
        "About one in two of the customers who bought in more than half of the weeks buys in "
        "the following week.",
    )
    often = weeks[4:]

    holds(
        year_ago[0]["band_name"] == "None of the 4 weeks"
        and year_ago[-1]["band_name"] == "All 4 weeks",
        "The groups of the weeks a year ago run from none to all four.",
    )
    holds(rises(year_ago), "The more weeks with a purchase a year ago, the larger the share.")
    holds(
        part_of(year_ago, year_ago[:1], "customer_weeks") > 0.7,
        "Most customer-weeks have no purchase in the four weeks a year ago.",
    )
    example = days[0]
    return "\n\n".join(
        [
            wrap(
                f"Before any model: three features, each cut into a few groups, and for every "
                f"group the share of its customers who bought in the week that followed. If a "
                f"feature says something about buying, the share differs from group to group. "
                f"The groups are round steps that were fixed before any figure was looked at. "
                f"Counted is every customer-week of the {len(to_learn_from)} weeks to learn "
                f"from: {whole(customer_weeks)}. A customer who is scored in all "
                f"{len(to_learn_from)} weeks is counted {len(to_learn_from)} times, and can be "
                f"in another group each time. The three charts share one scale."
            ),
            "### By the days since the last purchase",
            picture(
                "bought_by_days_since_last_purchase",
                f"Bar chart of the share of customers who bought in the following week, in "
                f"seven groups by the days since their last purchase. The bars get shorter "
                f"from {share(days[0]['share_that_bought'])} for 1 to 7 days to "
                f"{share(days[-1]['share_that_bought'])} for 183 to 364 days.",
            ),
            group_table("Last purchase before the cut-off date", days),
            wrap(
                f"Read the first line like this. "
                f"{share(part_of(days, [example], 'customer_weeks'))} of the customer-weeks "
                f"belong to customers who bought in the 7 days before the cut-off date. "
                f"{share(example['share_that_bought'])} of them bought in the following week. "
                f"That is {share(part_of(days, [example], 'customer_weeks_that_bought'))} of "
                f"all customer-weeks that bought."
            ),
            bullets(
                [
                    f"**The longer ago the last purchase, the fewer customers buy.** The share "
                    f"falls from group to group, from {share(days[0]['share_that_bought'])} to "
                    f"{share(days[-1]['share_that_bought'])}.",
                    f"Customers who bought in the last four weeks are "
                    f"{share(part_of(days, days[:3], 'customer_weeks'))} of the customer-weeks "
                    f"and {share(part_of(days, days[:3], 'customer_weeks_that_bought'))} of "
                    f"those that bought.",
                    f"More than a quarter of the customer-weeks, "
                    f"{share(part_of(days, days[-1:], 'customer_weeks'))}, belong to customers "
                    f"whose last purchase is more than half a year old. They bring "
                    f"{share(part_of(days, days[-1:], 'customer_weeks_that_bought'))} of the "
                    f"customer-weeks that bought.",
                    f"The first group are the customers who bought in the week before. The "
                    f"findings page counted the same for the weeks of year 1: "
                    f"{share(next_week['share_came_back'])} of the customers of a week bought "
                    f"again in the very next week ([question 4](findings.md#"
                    f"{findings.anchor(4, question_4)})). In these weeks of year 2 it was "
                    f"{share(days[0]['share_that_bought'])}.",
                ]
            ),
            "### By the weeks with a purchase in the last 52 weeks",
            picture(
                "bought_by_weeks_with_purchase",
                f"Bar chart of the share of customers who bought in the following week, in "
                f"seven groups by the number of weeks with a purchase in the last 52 weeks. "
                f"The bars get longer from {share(weeks[0]['share_that_bought'])} for 1 week "
                f"to {share(weeks[-1]['share_that_bought'])} for 27 to 52 weeks.",
            ),
            group_table("Weeks with a purchase", weeks),
            bullets(
                [
                    f"**The more weeks with a purchase, the likelier the next one.** The share "
                    f"rises from group to group, from {share(weeks[0]['share_that_bought'])} to "
                    f"{share(weeks[-1]['share_that_bought'])}.",
                    f"The largest group are the customers who bought in one week only: "
                    f"{share(part_of(weeks, weeks[:1], 'customer_weeks'))} of the "
                    f"customer-weeks.",
                    f"Customers who bought in more than half of the weeks are a small group, "
                    f"{share(part_of(weeks, weeks[-1:], 'customer_weeks'))} of the "
                    f"customer-weeks. About one in two of them buys in the following week.",
                    f"Customers with 9 or more weeks with a purchase are "
                    f"{share(part_of(weeks, often, 'customer_weeks'))} of the customer-weeks "
                    f"and {share(part_of(weeks, often, 'customer_weeks_that_bought'))} of those "
                    f"that bought.",
                ]
            ),
            "### By the weeks with a purchase a year ago",
            picture(
                "bought_by_weeks_a_year_ago",
                f"Bar chart of the share of customers who bought in the following week, in "
                f"five groups by the number of weeks with a purchase among four weeks a year "
                f"ago. The bars get longer from {share(year_ago[0]['share_that_bought'])} for "
                f"none of the four weeks to {share(year_ago[-1]['share_that_bought'])} for all "
                f"four.",
            ),
            group_table("Weeks with a purchase a year ago", year_ago),
            bullets(
                [
                    f"{share(part_of(year_ago, year_ago[:1], 'customer_weeks'))} of the "
                    f"customer-weeks belong to customers who bought in none of the four weeks "
                    f"a year ago. {share(year_ago[0]['share_that_bought'])} of them bought in "
                    f"the following week.",
                    f"**With every week more, the share rises,** up to "
                    f"{share(year_ago[-1]['share_that_bought'])} for the customers who bought "
                    f"in all four weeks.",
                    "**This does not show that the time of the year matters.** A customer who "
                    "bought in all four weeks a year ago may simply be a customer who buys "
                    "often at any time of the year. The three features overlap. One feature at "
                    "a time cannot say what each adds to the others. That is the work of a "
                    "model.",
                ]
            ),
            "**What the first look says.**",
            bullets(
                [
                    "**Each of the three features orders the customers.** The share that "
                    "bought rises or falls from one group to the next, without an exception.",
                    "**A simple rule will already find many buyers.** A rule such as "
                    '"customers who bought most often come first" needs no model. Step 2.2 '
                    "builds a rule of this kind as the baseline, and the model has to beat it "
                    "on later weeks. If it does not, the page of step 2.2 says so plainly.",
                    "**It is no model yet.** These are single features in a few groups, on the "
                    "weeks to learn from. How well a model finds the buyers of a week is "
                    "measured on later weeks only.",
                ]
            ),
            sources("target_by_feature_band"),
        ]
    )


def cannot_say(tables: Tables) -> str:
    to_learn_from, live = weeks_to_learn_from(tables), live_weeks(tables)
    holds(
        live[-1]["last_day"] - timedelta(weeks=LOOKS_BACK_WEEKS) < to_learn_from[0]["week_start"],
        "No week to learn from lies a year before a live week.",
    )
    holds(
        (to_learn_from[0]["week_start"].month, to_learn_from[-1]["last_day"].month) == (9, 6)
        and (live[0]["week_start"].month, live[-1]["last_day"].month) == (7, 9),
        "The weeks to learn from run from September to June, and the live weeks from July to "
        "September.",
    )
    return bullets(
        [
            "**What happened in the live weeks.** Not how many of the scored customers bought "
            "in them, and not how any feature goes together with buying. That is looked at in "
            "the replay of step 2.3 and not before.",
            "**How good a model will be.** The first look takes one feature at a time. It "
            "shows that the features carry something, and no more.",
            "**Why a customer buys.** The data holds purchases only: no browsing, no "
            "discounts and no returns.",
            f"**Anything about a customer without a purchase in the last {LOOKS_BACK_WEEKS} "
            f"weeks.** Such a customer gets no score in that week. A page that shows scores "
            f"has to say so.",
            "**A whole year.** The weeks to learn from run from late September to the end of "
            "June. The live weeks are July to September, a time of the year that a model has "
            "not learned from.",
            "**Money.** Spend is counted in the data's price units, which are not a currency.",
        ]
    )


def can_change() -> str:
    return "\n\n".join(
        [
            wrap(
                "The design fixes the target, the cut-off date and the live weeks. Four other "
                "choices on this page were made inside this step, and "
                "[decisions.md](decisions.md#during-stage-2) marks them as open to the owner "
                "of the project:"
            ),
            bullets(
                [
                    f"**Who gets a score:** every customer who bought in the last "
                    f"{LOOKS_BACK_WEEKS} weeks.",
                    f"**How far a feature looks back:** {LOOKS_BACK_WEEKS} weeks.",
                    f"**Which features there are:** the {len(feature_names())} of the table "
                    f"above. The owner changed this one on 26 Dec 2026: step 2.2 added "
                    f"{len(MORE_FEATURES)} more.",
                    "**What is left out:** the customer file, the time of the year of the week "
                    "that is predicted, and the products.",
                ]
            ),
            wrap(
                "Each of them can be changed in one SQL file. Another choice gives other "
                "numbers in every later step. So a change is written down in decisions.md "
                "first, then the tables are built again, and this page is written again from "
                "them."
            ),
        ]
    )


def comes_next() -> str:
    return bullets(
        [
            # The two lines name the pages of the later steps and say nothing about their
            # results: this page stays a page about the 40 weeks to learn from.
            "**Step 2.2** adds more features, compares many kinds of models, and tries the "
            "best of them against a simple rule on later weeks that no model has seen. The "
            "design had one LightGBM model here. The owner asked for the wider comparison on "
            "26 Dec 2026. [The model comparison](model_comparison.md) is its page.",
            "**Step 2.3** replays the live weeks one by one and reads the result out in "
            "business terms, such as the share of next week's buyers found among the tenth of "
            "the customers that the model puts first. [The replay](replay.md) is its page.",
        ]
    )


def how_made(run: str) -> str:
    folder = TARGET_AND_FEATURES.folder.as_posix()
    return bullets(
        [
            "dbt builds the two views in the dataset `marts`, and two small result tables in "
            "the dataset `reporting`. Their names start with `target_`, and the SQL is in "
            "[dbt/models/marts](../dbt/models/marts) and "
            "[dbt/models/reporting](../dbt/models/reporting).",
            "Checks make sure that the views have one row for each customer and week, that "
            "no feature uses a purchase from its cut-off date on, and that the two result "
            "tables add up to the views and to the purchases.",
            f'The job "Build the tables" builds the tables from the full data. The job "Print '
            f'the answers" then prints the result tables: [this run]({REPOSITORY}/actions/runs/'
            f"{run}). Only totals are printed, and no count of 1 to {SMALLEST_GROUP - 1} "
            f"customers.",
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            f"fingerprint, so a number changed by hand is noticed.",
            "`uv run python -m retail.reports.target_page` draws the charts and writes this "
            "page from the saved tables. A test writes the page once more and compares, so the "
            "page and the tables cannot drift apart.",
        ]
    )


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds both sets of saved result tables."""
    weeks = target_charts.weeks(tables)
    to_learn_from, live = weeks_to_learn_from(tables), live_weeks(tables)
    holds(
        len(weeks) == LOOKS_BACK_WEEKS and in_a_row(weeks),
        "The table holds 52 weeks, one after the other.",
    )
    holds(
        all(
            week["week_start"].weekday() == 2
            and week["last_day"] == week["week_start"] + timedelta(days=6)
            for week in weeks
        ),
        "A week runs from Wednesday to Tuesday.",
    )
    holds(
        bool(to_learn_from) and bool(live) and weeks == to_learn_from + live,
        "The live weeks are the last weeks of the table.",
    )
    holds(
        all(week[column] is None for week in live for column in WHAT_HAPPENED),
        "The table says nothing about what happened in a live week.",
    )
    holds(
        all(week[column] is not None for week in to_learn_from for column in WHAT_HAPPENED),
        "The table says what happened in every week to learn from.",
    )
    blocks = [
        "# Who buys next week: the target and the features",
        "<!-- This page is written by src/retail/reports/target_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            f"Stage 2 of the project asks who is likely to buy. A model will give every "
            f"customer a score for the coming week. Before a model is built, two things have "
            f"to be settled: what exactly it predicts, and what it may know about a customer. "
            f"This page settles both. Then it takes a first look at the full data: "
            f"{whole(total(to_learn_from, 'scored_customers'))} rows, one for each customer "
            f"who gets a score in each of {len(to_learn_from)} weeks, and "
            f"{whole(total(to_learn_from, 'scored_customers_who_bought'))} of them with a "
            f"purchase in that week."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it."
        ),
        "## In short",
        in_short(tables),
        "## The rules were written first",
        rules_first(),
        "## What is predicted",
        what_is_predicted(tables),
        "## Who gets a score",
        who_gets_a_score(tables),
        "## How often the answer is yes",
        how_often_yes(tables),
        "## The features",
        the_features(),
        "## Three guards against looking ahead",
        guards(tables),
        "## A first look: do the features say anything?",
        first_look(tables),
        "## What this page cannot say",
        cannot_say(tables),
        "## What the owner of the project can change",
        can_change(),
        "## What comes next",
        comes_next(),
        "## How this page is made",
        how_made(run),
    ]
    return "\n\n".join(blocks) + "\n"


def saved_tables() -> tuple[Tables, str]:
    """Both sets of saved result tables together, and the run on GitHub they come from."""
    target, run = saved_answers(TARGET_AND_FEATURES)
    business, other_run = saved_answers(BUSINESS_QUESTIONS)
    if run != other_run:
        raise AnswersError("The two sets of saved tables do not come from the same run.")
    return {**business, **target}, run


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = target_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {target_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
