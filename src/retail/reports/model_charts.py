"""Draw the charts of the page on the comparison of the models (step 2.2).

Each chart is a picture (a PNG file) in reports/model_comparison/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the full data. model_page.py calls draw_all and writes the page.

No chart shows what happened in a live week. The live weeks are the last weeks of the data,
and they stay unseen until the replay of step 2.3. The one chart that shows them marks them
as a grey band without a line. The weekly sales of the findings page are read through one
function of target_charts.py, which hands out the weeks to learn from and nothing else.

The charts follow the rules written at the top of charts.py, and use its shared parts. Two
lines of customers are compared in most of them: the order of the best model, in blue, and
the order of a simple rule, in orange.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from retail.reports import charts, target_charts
from retail.reports.charts import (
    BLUE,
    GREY_INK,
    ORANGE,
    PX,
    TEXT_SIZE,
    Rows,
    Tables,
    band,
    bar_chart_height,
    bars,
    day_text,
    dot,
    key,
    line,
    month_ticks,
    new_chart,
    note,
    percent,
    save,
)

FOLDER = Path("reports/model_comparison/charts")

# The three lines of customers that are compared in the judging weeks, as the columns of the
# result tables name them: the order of the best model and the orders of the two simple rules.
MODEL = "model"
MOST_OFTEN = "most_often"
MOST_RECENT = "most_recent"
RULES = (MOST_OFTEN, MOST_RECENT)
# The names of the two rules in the table of the comparison.
NAME_OF_RULE = {MOST_OFTEN: "Bought most often", MOST_RECENT: "Bought most recently"}

# What a row of the comparison is, as the likely-buyer job writes it. A test compares these
# words with the ones in src/retail/propensity/candidates.py.
A_MODEL = "A single model"
A_BLEND = "A blend of models"
A_RULE = "A simple rule"

# What a row of the table on what the model leans on is.
ONE_INPUT = "One input"
A_GROUP_OF_INPUTS = "A group of inputs"

# A tenth of the customers picked by chance would hold a tenth of the buyers.
BY_CHANCE = 0.1
TOP_TENTH = 10
# The chart of the single inputs shows this many of them: the ones that matter most.
INPUTS_SHOWN = 12

Row = dict[str, object]


# ----------------------------------------------------------------------------------------
# What the charts and the page read from the tables
# ----------------------------------------------------------------------------------------


def candidates(tables: Tables) -> Rows:
    """Every model, blend and simple rule of the comparison, in the order of the list."""
    return sorted(tables["propensity_contest"], key=lambda row: row["candidate_order"])


def found_in_selection(row: Row) -> int:
    """The buyers a candidate found in its top tenth, over the selection weeks together."""
    return row["top_tenth_customer_weeks_that_bought"]


def from_most_buyers_found(rows: Rows) -> Rows:
    """Candidates from the one that found the most buyers down. Equals keep their order."""
    return sorted(rows, key=lambda row: (-found_in_selection(row), row["candidate_order"]))


def judging_weeks(tables: Tables) -> Rows:
    """The judging weeks, in order: one row of propensity_lift_weekly each."""
    return sorted(tables["propensity_lift_weekly"], key=lambda week: week["week_start"])


def cuts(tables: Tables) -> Rows:
    """The cuts of the line of customers, from the first percent to all of them."""
    return sorted(tables["propensity_lift"], key=lambda cut: cut["top_percent"])


def found(weeks: Rows, order: str) -> int:
    """The buyers that one order of the customers found in its top tenth, over some weeks."""
    return sum(week[f"top_tenth_customers_who_bought_{order}"] for week in weeks)


def buyers(weeks: Rows) -> int:
    """The scored customers who bought, over some weeks."""
    return sum(week["scored_customers_who_bought"] for week in weeks)


def share_found(weeks: Rows, order: str) -> float:
    """The share of the buyers of some weeks that one order found in its top tenth."""
    return found(weeks, order) / buyers(weeks)


def rule_to_beat(tables: Tables) -> str:
    """The simple rule that found more buyers over all judging weeks together.

    If both found equally many, it is the first of the two: "Bought most often".
    """
    weeks = judging_weeks(tables)
    return max(RULES, key=lambda rule: found(weeks, rule))


def lost(row: Row) -> int:
    """The buyers that the best model no longer finds when an input is shuffled."""
    return (
        row["top_tenth_customer_weeks_that_bought"]
        - row["top_tenth_customer_weeks_that_bought_when_shuffled"]
    )


def leans_on(tables: Tables, kind: str) -> Rows:
    """The inputs, or the groups of inputs, from the one the best model leans on most."""
    rows = [row for row in tables["propensity_feature_importance"] if row["kind"] == kind]
    return sorted(rows, key=lambda row: (-lost(row), row["input_order"]))


def share_lost(row: Row) -> float:
    """The share of the found buyers that is lost when an input is shuffled."""
    return lost(row) / row["top_tenth_customer_weeks_that_bought"]


def share_lost_as_text(row: Row) -> str:
    """That share as the charts and the page write it: 12.3%.

    It can be below zero: by chance the model may find a few more buyers without an input.
    Then it is written with a minus sign, and a bar of no length is drawn.
    """
    text = percent(share_lost(row), 1)
    return "0.0%" if text == "-0.0%" else text.replace("-", "\u2212")


def weeks_without_channel_1(tables: Tables) -> list[tuple[date, date]]:
    """Each run of weeks to learn from in which nothing was sold through channel 1."""
    return target_charts.weeks_without_channel_1(tables)


def is_without_channel_1(tables: Tables, week: Row) -> bool:
    """True for a week in which nothing was sold through sales channel 1."""
    return any(start <= week["week_start"] <= end for start, end in weeks_without_channel_1(tables))


def parts_of_the_plan(tables: Tables) -> dict[str, Rows]:
    """The weeks to learn from, split as the plan of step 2.2 splits them.

    The table of the best model says which weeks it learned from in the end (the training
    and the selection weeks) and which it scored (the judging weeks). The table of the
    comparison says how many weeks the selection weeks are.
    """
    model = tables["propensity_model"][0]
    selection_weeks = candidates(tables)[0]["selection_weeks"]
    weeks = target_charts.weeks_to_learn_from(tables)
    learned_from = [
        week
        for week in weeks
        if model["first_training_week"] <= week["week_start"] <= model["last_training_week"]
    ]
    judging = [
        week
        for week in weeks
        if model["first_scored_week"] <= week["week_start"] <= model["last_scored_week"]
    ]
    return {
        "training": learned_from[: len(learned_from) - selection_weeks],
        "selection": learned_from[len(learned_from) - selection_weeks :],
        "judging": judging,
    }


# ----------------------------------------------------------------------------------------
# The weeks of the plan
# ----------------------------------------------------------------------------------------


def words_above(axes, start: date, end: date, text: str) -> None:
    """A few grey words above the plot, over the middle of a stretch of weeks."""
    axes.annotate(
        text, (start + (end - start) / 2, 1), xycoords=("data", "axes fraction"),
        xytext=(0, 5 * PX), textcoords="offset points", ha="center", va="bottom",
        fontsize=TEXT_SIZE, color=GREY_INK, annotation_clip=False,
    )  # fmt: skip


def weeks_of_the_plan(tables: Tables, folder: Path) -> Path:
    """The weeks to learn from as one line, and above it what each stretch of weeks is for."""
    parts = parts_of_the_plan(tables)
    to_learn_from = target_charts.weeks_to_learn_from(tables)
    live = target_charts.live_weeks(tables)
    days = [week["week_start"] for week in to_learn_from]
    shares = [100 * target_charts.bought(week) for week in to_learn_from]
    last_day = (live or to_learn_from)[-1]["last_day"]
    figure, axes = new_chart(
        3.8,
        "The weeks of the plan",
        "The line is the share of the scored customers who bought in each week. Every model "
        "learns from the training weeks.",
        left=0.62,
        top=1.12,
    )
    one_day = timedelta(days=1)
    training, selection, judging = parts["training"], parts["selection"], parts["judging"]
    words_above(
        axes,
        training[0]["week_start"],
        training[-1]["last_day"] + one_day,
        f"{len(training)} training weeks",
    )
    band(
        axes,
        selection[0]["week_start"],
        selection[-1]["last_day"] + one_day,
        f"{len(selection)} selection weeks",
    )
    words_above(
        axes,
        judging[0]["week_start"],
        judging[-1]["last_day"] + one_day,
        f"{len(judging)} judging weeks",
    )
    if live:
        band(axes, live[0]["week_start"], last_day, "Live weeks: not looked at")

    # The weeks without sales through channel 1, as a grey bar along the bottom of the plot.
    for start, end in weeks_without_channel_1(tables):
        axes.hlines(0.45, start, end + one_day, color=GREY_INK, linewidth=3 * PX, zorder=2)
        note(
            axes, "Nothing sold through channel 1", start + (end - start) / 2, 0.45,
            move=(0, 5), colour=GREY_INK,
        )  # fmt: skip
    line(axes, days, shares, BLUE)

    top = 5 * (int(max(shares)) // 5 + 1)
    axes.set_ylim(0, top)
    steps = range(0, top, 5)
    axes.set_yticks(steps, [f"{step}%" for step in steps])
    axes.set_xlim(days[0] - timedelta(days=7), last_day + one_day)
    month_ticks(axes, days[0], last_day, every=2)
    return save(figure, folder, "weeks_of_the_plan")


# ----------------------------------------------------------------------------------------
# The comparison on the selection weeks
# ----------------------------------------------------------------------------------------


def name_in_the_chart(row: Row) -> str:
    """The name of a candidate next to its bar. The best model is marked in words."""
    return f"{row['candidate']}: the best model" if row["is_the_best"] else row["candidate"]


def buyers_found_by_candidate(tables: Tables, folder: Path) -> Path:
    """One bar for each model, blend and simple rule: the buyers found in the top tenth."""
    rows = from_most_buyers_found(candidates(tables))
    weeks = rows[0]["selection_weeks"]
    # Room for the key under the subtitle and for the words under the dashed line.
    height = bar_chart_height(len(rows)) + 0.3 + 0.28
    figure, axes = new_chart(
        height,
        "Buyers found in the top tenth of the customers, on the selection weeks",
        f"Of the scored customers who bought in one of the {weeks} selection weeks: the share "
        f"that stood in the top tenth of that week.",
        left=2.85,
        right=0.8,
        top=1.1,
        bottom=0.4,
    )
    key(figure, height, [(BLUE, "A model or a blend"), (ORANGE, "A simple rule")], top=0.78)
    values = [row["share_of_buyers_found"] for row in rows]
    bars(
        figure,
        axes,
        [name_in_the_chart(row) for row in rows],
        values,
        [percent(value, 1) for value in values],
        colours=[ORANGE if row["kind"] == A_RULE else BLUE for row in rows],
    )
    # What a tenth of the customers picked by chance would find, as a dashed line.
    axes.axvline(BY_CHANCE, color=GREY_INK, linewidth=1.5 * PX, dashes=(6, 4), zorder=4)
    axes.annotate(
        f"By chance: {percent(BY_CHANCE)}", (BY_CHANCE, len(rows) - 0.5),
        xytext=(0, -4 * PX), textcoords="offset points", ha="center", va="top",
        fontsize=TEXT_SIZE, color=GREY_INK, annotation_clip=False,
    )  # fmt: skip
    return save(figure, folder, "buyers_found_by_candidate")


# ----------------------------------------------------------------------------------------
# The best model against the simple rule, on the judging weeks
# ----------------------------------------------------------------------------------------


def scale_around(shares: list[float], step: int = 5) -> tuple[int, int]:
    """The lowest and the highest tick, in percent, of a scale that holds every share."""
    low = step * int(100 * min(shares) // step)
    high = step * (int(100 * max(shares) // step) + 1)
    return max(low - step, 0), high


def buyers_found_by_week(tables: Tables, folder: Path) -> Path:
    """Two lines over the judging weeks: the best model and the simple rule to beat."""
    weeks = judging_weeks(tables)
    rule = rule_to_beat(tables)
    days = [week["week_start"] for week in weeks]
    first_day = days[0] - timedelta(days=4)
    height = 3.8
    figure, axes = new_chart(
        height,
        "Buyers found in the top tenth of the customers, in each judging week",
        f"All {len(weeks)} weeks together: the best model {percent(share_found(weeks, MODEL), 1)}"
        f', the simple rule "{NAME_OF_RULE[rule]}" {percent(share_found(weeks, rule), 1)}.',
        left=0.62,
        top=1.3,
    )
    key(
        figure,
        height,
        [(BLUE, "The best model"), (ORANGE, f'The simple rule "{NAME_OF_RULE[rule]}"')],
        top=0.78,
    )
    for start, end in weeks_without_channel_1(tables):
        if end >= days[0]:
            # The weeks without channel 1 began before the judging weeks. The band starts
            # where the chart starts, and its words begin at its left end.
            band(axes, max(start, first_day), end, "Nothing sold through channel 1", align="left")
    shares = {
        order: [week[f"share_of_buyers_found_{order}"] for week in weeks] for order in (MODEL, rule)
    }
    line(axes, days, [100 * value for value in shares[rule]], ORANGE)
    line(axes, days, [100 * value for value in shares[MODEL]], BLUE)
    for order, colour in ((rule, ORANGE), (MODEL, BLUE)):
        for day, value in zip(days, shares[order], strict=True):
            dot(axes, day, 100 * value, colour)

    low, high = scale_around(shares[MODEL] + shares[rule])
    axes.set_ylim(low, high)
    steps = range(low, high + 1, 5)
    axes.set_yticks(steps, [f"{step}%" for step in steps])
    axes.set_xlim(first_day, days[-1] + timedelta(days=4))
    # Every second week is named, by its first day without the year.
    axes.set_xticks(days[::2], [day_text(day)[:-5] for day in days[::2]])
    return save(figure, folder, "buyers_found_by_week")


def buyers_found_by_cut(tables: Tables, folder: Path) -> Path:
    """How many of the buyers stand in the first part of the line, for every cut."""
    rows = cuts(tables)
    rule = rule_to_beat(tables)
    figure, axes = new_chart(
        4.6,
        "Buyers found, by how many of the customers are reached",
        f"The {len(judging_weeks(tables))} judging weeks together. Each week's line of "
        f"customers is cut at {len(rows)} places, with straight lines from one cut to the next.",
        left=0.62,
        top=1.1,
        bottom=0.62,
    )
    key(
        figure,
        4.6,
        [(BLUE, "The best model"), (ORANGE, f'The simple rule "{NAME_OF_RULE[rule]}"')],
        top=0.78,
    )
    reached = [0] + [row["top_percent"] for row in rows]
    # Customers picked by chance: a tenth of them holds a tenth of the buyers, and so on.
    axes.plot([0, 100], [0, 100], color=GREY_INK, linewidth=1.5 * PX, dashes=(6, 4), zorder=1.5)
    note(axes, "Customers picked by chance", 70, 70, move=(10, -10), align="left", colour=GREY_INK)
    for order, colour in ((rule, ORANGE), (MODEL, BLUE)):
        shares = [0.0] + [100 * row[f"share_of_buyers_found_{order}"] for row in rows]
        line(axes, reached, shares, colour)
    # The top tenth is the cut that the step is measured by. Its two points are named.
    tenth = next(row for row in rows if row["top_percent"] == TOP_TENTH)
    for order, colour, move, align in (
        (MODEL, BLUE, (-6, 6), "right"),
        (rule, ORANGE, (8, -8), "left"),
    ):
        share = tenth[f"share_of_buyers_found_{order}"]
        dot(axes, TOP_TENTH, 100 * share, colour)
        note(axes, percent(share, 1), TOP_TENTH, 100 * share, move=move, align=align)
    axes.set_xlim(0, 100)
    axes.set_ylim(0, 100)
    ticks = range(0, 101, 10)
    axes.set_xticks(ticks, [f"{tick}%" for tick in ticks])
    axes.set_yticks(range(0, 101, 20), [f"{tick}%" for tick in range(0, 101, 20)])
    axes.set_xlabel(
        "Share of the customers of a week, best first", fontsize=TEXT_SIZE, color=GREY_INK,
        labelpad=6,
    )  # fmt: skip
    return save(figure, folder, "buyers_found_by_cut")


# ----------------------------------------------------------------------------------------
# What the best model leans on
# ----------------------------------------------------------------------------------------


def largest_share_lost(tables: Tables) -> float:
    """The largest share of found buyers that is lost, over groups and single inputs.

    At least one percent, so that the charts have a scale even if nothing is lost at all.
    """
    return max(0.01, *(share_lost(row) for row in tables["propensity_feature_importance"]))


def lost_when_shuffled(
    tables: Tables, folder: Path, rows: Rows, name: str, title: str, subtitle: str
) -> Path:
    """One bar for each input or group: the found buyers that are lost when it is shuffled.

    The two charts share one scale, so a bar of the same length means the same share in both.
    """
    figure, axes = new_chart(
        bar_chart_height(len(rows)), title, subtitle, left=3.3, right=0.8, bottom=0.12
    )
    values = [max(share_lost(row), 0.0) for row in rows]
    bars(
        figure,
        axes,
        [row["input_name"].capitalize() for row in rows],
        values,
        [share_lost_as_text(row) for row in rows],
        longest=largest_share_lost(tables),
    )
    return save(figure, folder, name)


def leans_on_groups(tables: Tables, folder: Path) -> Path:
    return lost_when_shuffled(
        tables,
        folder,
        leans_on(tables, A_GROUP_OF_INPUTS),
        "leans_on_groups",
        "What the best model leans on: the groups of inputs",
        "Of the buyers it finds in its top tenth: the share it no longer finds when a whole "
        "group is shuffled among the customers.",
    )


def leans_on_inputs(tables: Tables, folder: Path) -> Path:
    rows = leans_on(tables, ONE_INPUT)
    shown = rows[:INPUTS_SHOWN]
    return lost_when_shuffled(
        tables,
        folder,
        shown,
        "leans_on_inputs",
        f"What the best model leans on: the {len(shown)} single inputs that matter most",
        f"The same measure for one input at a time, of {len(rows)} inputs. The bars have the "
        f"scale of the chart of the groups.",
    )


CHARTS = (
    weeks_of_the_plan,
    buyers_found_by_candidate,
    buyers_found_by_week,
    buyers_found_by_cut,
    leans_on_groups,
    leans_on_inputs,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw the charts of this page. Old pictures in the folder are removed first."""
    return charts.draw_all(tables, folder, CHARTS)
