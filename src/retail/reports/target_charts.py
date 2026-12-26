"""Draw the charts of the page on the target and the features (step 2.1).

Each chart is a picture (a PNG file) in reports/target_and_features/charts. It is drawn from
the saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the full data. target_page.py calls draw_all and writes the page.

No chart shows what happened in a live week. The live weeks are the last weeks of the data,
and the model of stage 2 is judged on them later. The two charts by week mark them as a grey
band without a line. Everything else that this file reads is cut down to the weeks to learn
from first, so nothing about a live week can slip into a picture.

The charts follow the rules written at the top of charts.py, and use its shared parts.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

from retail.reports import charts
from retail.reports.charts import (
    BLUE,
    GREY_INK,
    PX,
    Rows,
    Tables,
    band,
    bar_chart_height,
    bars,
    day_text,
    dot,
    line,
    month_ticks,
    new_chart,
    note,
    percent,
    save,
)

FOLDER = Path("reports/target_and_features/charts")

# The three features of the first look, by their number in target_by_feature_band.
DAYS_SINCE_LAST_PURCHASE = 1
WEEKS_WITH_PURCHASE = 2
WEEKS_A_YEAR_AGO = 3

Row = dict[str, object]


# ----------------------------------------------------------------------------------------
# What the charts and the page read from the tables
# ----------------------------------------------------------------------------------------


def weeks(tables: Tables) -> Rows:
    """Every week that is predicted, in order: one row of target_weekly each."""
    return sorted(tables["target_weekly"], key=lambda week: week["week_start"])


def weeks_to_learn_from(tables: Tables) -> Rows:
    """The weeks that a model may learn from, and that this page may look at."""
    return [week for week in weeks(tables) if not week["is_live_week"]]


def live_weeks(tables: Tables) -> Rows:
    """The last weeks of the data. Only their dates and their scored customers are read."""
    return [week for week in weeks(tables) if week["is_live_week"]]


def share_over_all_weeks(tables: Tables, top: str, bottom: str) -> float:
    """One column added up over the weeks to learn from, as a share of another."""
    rows = weeks_to_learn_from(tables)
    return sum(week[top] for week in rows) / sum(week[bottom] for week in rows)


def share_who_bought(tables: Tables) -> float:
    """Of all scored customers of the weeks to learn from: the share that bought in the week."""
    return share_over_all_weeks(tables, "scored_customers_who_bought", "scored_customers")


def share_without_a_score(tables: Tables) -> float:
    """Of all buyers of the weeks to learn from: the share that had no score."""
    return share_over_all_weeks(tables, "buying_customers_not_scored", "buying_customers")


def bought(week: Row) -> float:
    """The share of a week's scored customers who bought in that week."""
    return week["share_of_scored_who_bought"]


def without_a_score(week: Row) -> float:
    """The share of a week's buyers who had no score."""
    return week["buying_customers_not_scored"] / week["buying_customers"]


def sales_of_the_weeks_to_learn_from(tables: Tables) -> Rows:
    """The weekly sales of the findings page (kpi_weekly), for the weeks to learn from only.

    The page of step 2.1 and its charts read kpi_weekly through this function and in no other
    way. Its rows for the live weeks say what was sold in them, and those weeks stay unseen
    until the replay of step 2.3. So those rows are left out here before anything is read.
    """
    to_learn_from = {week["week_start"] for week in weeks_to_learn_from(tables)}
    sales = [week for week in tables.get("kpi_weekly", []) if week["week_start"] in to_learn_from]
    return sorted(sales, key=lambda week: week["week_start"])


def weeks_without_channel_1(tables: Tables) -> list[tuple[date, date]]:
    """Each run of weeks to learn from in which nothing was sold through channel 1."""
    return charts.weeks_without_channel_1(sales_of_the_weeks_to_learn_from(tables))


def groups(tables: Tables, feature: int) -> Rows:
    """The groups of one feature of the first look, in their order."""
    rows = [row for row in tables["target_by_feature_band"] if row["feature_order"] == feature]
    return sorted(rows, key=lambda row: row["band_order"])


def share_of_all_groups(rows: Rows) -> float:
    """The share that bought in the following week, over all groups of one feature."""
    return sum(row["customer_weeks_that_bought"] for row in rows) / sum(
        row["customer_weeks"] for row in rows
    )


# ----------------------------------------------------------------------------------------
# Two charts by week
# ----------------------------------------------------------------------------------------


def by_week(
    tables: Tables,
    folder: Path,
    name: str,
    title: str,
    subtitle: str,
    share: Callable[[Row], float],
    over_all_weeks: float,
    top: int,
    steps: range,
) -> Path:
    """A line with one point for each week to learn from. The live weeks stay empty."""
    to_learn_from, live = weeks_to_learn_from(tables), live_weeks(tables)
    days = [week["week_start"] for week in to_learn_from]
    shares = [100 * share(week) for week in to_learn_from]
    last_day = (live or to_learn_from)[-1]["last_day"]
    figure, axes = new_chart(3.8, title, subtitle, left=0.62, top=1.12)
    for start, end in weeks_without_channel_1(tables):
        band(axes, start, end, "Nothing sold through channel 1")
    if live:
        band(axes, live[0]["week_start"], last_day, "Live weeks: not looked at yet")

    # All weeks to learn from together, as a dashed line over those weeks. Its name stands
    # at its right end. There the live weeks begin, and no line crosses the words.
    end_of_learning = to_learn_from[-1]["last_day"]
    axes.hlines(
        100 * over_all_weeks, days[0], end_of_learning, color=GREY_INK, linewidth=1.5 * PX,
        linestyles=[(0, (6, 4))], zorder=1.5,
    )  # fmt: skip
    note(
        axes, f"All {len(to_learn_from)} weeks: {percent(over_all_weeks, 1)}",
        end_of_learning + timedelta(days=1), 100 * over_all_weeks, move=(7, 0), align="left",
        colour=GREY_INK,
    )  # fmt: skip
    line(axes, days, shares, BLUE)

    highest = max(to_learn_from, key=share)
    lowest = min(to_learn_from, key=share)
    # The words of the lowest week end at its point and run to the left, away from the grey
    # band, so that they stay clear of the line.
    for week, move, align in ((highest, (0, 8), "center"), (lowest, (5, -9), "right")):
        dot(axes, week["week_start"], 100 * share(week), BLUE)
        note(
            axes, f"{percent(share(week), 1)}\nweek from {day_text(week['week_start'])}",
            week["week_start"], 100 * share(week), move=move, align=align,
        )  # fmt: skip

    axes.set_ylim(0, top)
    axes.set_yticks(steps, [f"{step}%" for step in steps])
    axes.set_xlim(days[0] - timedelta(days=7), last_day + timedelta(days=1))
    month_ticks(axes, days[0], last_day, every=2)
    return save(figure, folder, name)


def share_who_bought_by_week(tables: Tables, folder: Path) -> Path:
    return by_week(
        tables,
        folder,
        "share_who_bought_by_week",
        "Share of the scored customers who bought in the week",
        "Each point is one week, from Wednesday to Tuesday. A customer is scored if they bought "
        "in the 52 weeks before.",
        bought,
        share_who_bought(tables),
        top=15,
        steps=range(0, 15, 5),
    )


def buyers_without_a_score_by_week(tables: Tables, folder: Path) -> Path:
    return by_week(
        tables,
        folder,
        "buyers_without_a_score_by_week",
        "Share of the week's buyers who had no score",
        "They had not bought in the 52 weeks before: new customers, and customers who came "
        "back after more than a year.",
        without_a_score,
        share_without_a_score(tables),
        top=23,
        steps=range(0, 25, 5),
    )


# ----------------------------------------------------------------------------------------
# Three charts of the first look at the features
# ----------------------------------------------------------------------------------------


def highest_share_of_a_group(tables: Tables) -> float:
    """The largest share that bought, over the groups of all three features."""
    return max(row["share_that_bought"] for row in tables["target_by_feature_band"])


def bought_by_group(tables: Tables, folder: Path, feature: int, name: str, title: str) -> Path:
    """One bar for each group of a feature: the share that bought in the following week.

    The three charts share one scale, so a bar of the same length means the same share in
    each of them.
    """
    rows = groups(tables, feature)
    figure, axes = new_chart(
        bar_chart_height(len(rows)),
        title,
        f"Of the scored customers in each group: the share that bought in the following week. "
        f"All groups together: {percent(share_of_all_groups(rows), 1)}.",
        left=1.6,
        right=0.8,
        bottom=0.12,
    )
    bars(
        figure,
        axes,
        [row["band_name"] for row in rows],
        [row["share_that_bought"] for row in rows],
        [percent(row["share_that_bought"], 1) for row in rows],
        longest=highest_share_of_a_group(tables),
    )
    return save(figure, folder, name)


def bought_by_days_since_last_purchase(tables: Tables, folder: Path) -> Path:
    return bought_by_group(
        tables,
        folder,
        DAYS_SINCE_LAST_PURCHASE,
        "bought_by_days_since_last_purchase",
        "Who bought in the following week, by the days since the last purchase",
    )


def bought_by_weeks_with_purchase(tables: Tables, folder: Path) -> Path:
    return bought_by_group(
        tables,
        folder,
        WEEKS_WITH_PURCHASE,
        "bought_by_weeks_with_purchase",
        "Who bought in the following week, by the weeks with a purchase in the last 52 weeks",
    )


def bought_by_weeks_a_year_ago(tables: Tables, folder: Path) -> Path:
    return bought_by_group(
        tables,
        folder,
        WEEKS_A_YEAR_AGO,
        "bought_by_weeks_a_year_ago",
        "Who bought in the following week, by the weeks with a purchase a year ago",
    )


CHARTS = (
    buyers_without_a_score_by_week,
    share_who_bought_by_week,
    bought_by_days_since_last_purchase,
    bought_by_weeks_with_purchase,
    bought_by_weeks_a_year_ago,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw the charts of this page. Old pictures in the folder are removed first."""
    return charts.draw_all(tables, folder, CHARTS)
