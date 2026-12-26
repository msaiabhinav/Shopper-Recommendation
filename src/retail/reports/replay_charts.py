"""Draw the charts of the page on the replay of the live weeks (step 2.3).

Each chart is a picture (a PNG file) in reports/replay/charts. It is drawn from the saved
result tables only (collect_answers.py), so every mark in a chart is a number that BigQuery
worked out from the full data. replay_page.py calls draw_all and writes the page.

The live weeks are the last 12 weeks of the data. Nothing about what happened in them was
looked at while the model was built, and the pages of steps 2.1 and 2.2 still show them as a
grey band without a line. This page is the one that shows them: the replay gave every
customer a score first, and only then was it read who bought.

The charts follow the rules written at the top of charts.py, and use its shared parts. A
colour means the same thing in every chart of this page and of the page of step 2.2: the
order of the model is blue, and the order of a simple rule is orange. What really happened
belongs to neither of the two, so it is drawn in the dark grey of the text.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from retail.reports import charts, model_charts
from retail.reports.charts import (
    AXIS,
    BLUE,
    GREY_INK,
    INK,
    ORANGE,
    PX,
    Rows,
    Tables,
    band,
    bar_chart_height,
    bars,
    day_text,
    dot,
    key,
    line,
    new_chart,
    note,
    percent,
    save,
)
from retail.reports.model_charts import (
    MODEL,
    NAME_OF_RULE,
    RULES,
    found,
    judging_weeks,
    scale_around,
    share_found,
    words_above,
)

FOLDER = Path("reports/replay/charts")

Row = dict[str, object]


# ----------------------------------------------------------------------------------------
# What the charts and the page read from the tables
# ----------------------------------------------------------------------------------------


def live_weeks(tables: Tables) -> Rows:
    """The live weeks, in order: one row of replay_weekly each."""
    return sorted(tables["replay_weekly"], key=lambda week: week["week_start"])


def all_buyers(weeks: Rows) -> int:
    """Everybody who bought in some weeks, with or without a score."""
    return sum(week["buying_customers"] for week in weeks)


def rule_to_beat(tables: Tables) -> str:
    """The simple rule that found more buyers over all live weeks together.

    If both found equally many, it is the first of the two: "Bought most often". The rule
    is picked on the live weeks themselves, as the rule of step 2.2 was picked on the
    judging weeks. So it can be another rule than the one of step 2.2.
    """
    weeks = live_weeks(tables)
    return max(RULES, key=lambda rule: found(weeks, rule))


def share_of_all_found(weeks: Rows, order: str) -> float:
    """The share of all buyers of some weeks that one order found in its top tenth."""
    return found(weeks, order) / all_buyers(weeks)


def share_of_pieces(weeks: Rows, order: str) -> float:
    """Of all pieces sold in some weeks: the share that one order's top tenth bought."""
    return sum(week[f"top_tenth_pieces_{order}"] for week in weeks) / sum(
        week["pieces"] for week in weeks
    )


def share_of_spend(weeks: Rows, order: str) -> float:
    """Of everything spent in some weeks: the share that one order's top tenth spent."""
    return sum(week[f"top_tenth_spend_{order}"] for week in weeks) / sum(
        week["spend"] for week in weeks
    )


def expected_buyers(weeks: Rows) -> int:
    """The buyers that the model expected among the scored customers of some weeks."""
    return sum(week["scored_customers_expected_to_buy"] for week in weeks)


def sales_of_the_live_weeks(tables: Tables) -> Rows:
    """The weekly sales of the findings page (kpi_weekly), for the live weeks."""
    live = {week["week_start"] for week in live_weeks(tables)}
    sales = [week for week in tables["kpi_weekly"] if week["week_start"] in live]
    return sorted(sales, key=lambda week: week["week_start"])


def live_weeks_without_channel_1(tables: Tables) -> list[tuple[date, date]]:
    """Each run of live weeks in which nothing was sold through sales channel 1."""
    return charts.weeks_without_channel_1(sales_of_the_live_weeks(tables))


def is_without_channel_1(tables: Tables, week: Row) -> bool:
    """True for a live week in which nothing was sold through sales channel 1."""
    return any(
        start <= week["week_start"] <= end for start, end in live_weeks_without_channel_1(tables)
    )


def name_of_the_rule(rules: list[str]) -> str:
    """How the key of a chart names the orange line.

    Usually one rule is the rule to beat in every part of a chart. If the judging weeks and
    the live weeks have different ones, the key names both.
    """
    if len(set(rules)) == 1:
        return f'The simple rule "{NAME_OF_RULE[rules[0]]}"'
    then, now = rules
    return (
        f'The simple rule to beat: "{NAME_OF_RULE[then]}" in the judging weeks, '
        f'"{NAME_OF_RULE[now]}" in the live weeks'
    )


def steps_up_to(highest: float) -> list[int]:
    """Round steps for a scale that starts at zero and holds this number: 0, 20,000, ...

    The step is 1, 2 or 5 times a power of ten, the smallest one that needs at most six
    steps to reach the number.
    """
    step = 1
    while True:
        for factor in (1, 2, 5):
            if highest <= 6 * factor * step:
                size = factor * step
                count = int(-(-highest // size))
                return [number * size for number in range(max(count, 1) + 1)]
        step *= 10


# ----------------------------------------------------------------------------------------
# The read-out: buyers found in the top tenth, live week by live week
# ----------------------------------------------------------------------------------------


def live_buyers_found_by_week(tables: Tables, folder: Path) -> Path:
    """Two lines over the live weeks: the model and the simple rule to beat.

    The share is the one that the owner put first: of all customers who bought in the week,
    with or without a score.
    """
    weeks = live_weeks(tables)
    rule = rule_to_beat(tables)
    days = [week["week_start"] for week in weeks]
    first_day = days[0] - timedelta(days=4)
    height = 3.8
    figure, axes = new_chart(
        height,
        "Next week's buyers found in the top tenth of the customers, in each live week",
        f"Of all customers who bought in the week. All {len(weeks)} weeks together: the model "
        f"{percent(share_of_all_found(weeks, MODEL), 1)}, the simple rule "
        f"{percent(share_of_all_found(weeks, rule), 1)}.",
        left=0.62,
        top=1.3,
    )
    key(figure, height, [(BLUE, "The model"), (ORANGE, name_of_the_rule([rule]))], top=0.78)
    for start, end in live_weeks_without_channel_1(tables):
        band(axes, max(start, first_day), end, "Nothing sold through channel 1", align="left")
    shares = {
        order: [week[f"share_of_all_buyers_found_{order}"] for week in weeks]
        for order in (MODEL, rule)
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
    return save(figure, folder, "live_buyers_found_by_week")


# ----------------------------------------------------------------------------------------
# What the top tenth stands for
# ----------------------------------------------------------------------------------------

# The three things that a top tenth of the customers is set against, each with its name in
# the chart and the function that works its share out.
MEASURES = (
    ("Of all buyers", share_of_all_found),
    ("Of all pieces sold", share_of_pieces),
    ("Of all that was spent", share_of_spend),
)


def what_the_top_tenth_stands_for(tables: Tables, folder: Path) -> Path:
    """Pairs of bars for the live weeks together: the model's top tenth and the rule's.

    Each pair is one way to ask what a tenth of the scored customers stands for: which
    share of all buyers, of all pieces sold and of everything spent in the weeks.
    """
    weeks = live_weeks(tables)
    rule = rule_to_beat(tables)
    values: list[float] = []
    labels: list[str] = []
    colours: list[str] = []
    # Where the name of each pair stands: half way between its two bars.
    middles: list[float] = []
    for place, (_, measure) in enumerate(MEASURES):
        if place:
            # An empty row between two pairs: a bar of no length without a number.
            values.append(0.0)
            labels.append("")
            colours.append(BLUE)
        middles.append(len(values) + 0.5)
        for order, colour in ((MODEL, BLUE), (rule, ORANGE)):
            values.append(measure(weeks, order))
            labels.append(percent(values[-1], 1))
            colours.append(colour)
    # Room for the key under the subtitle.
    height = bar_chart_height(len(values)) + 0.3
    figure, axes = new_chart(
        height,
        f"What a tenth of the customers stands for, over the {len(weeks)} live weeks together",
        "The top tenth of each line of scored customers, set against everything that "
        "happened in those weeks.",
        left=1.75,
        right=0.8,
        top=1.1,
        bottom=0.12,
    )
    key(
        figure,
        height,
        [
            (BLUE, "The top tenth of the model"),
            (ORANGE, f'The top tenth of the simple rule "{NAME_OF_RULE[rule]}"'),
        ],
        top=0.78,
    )
    bars(figure, axes, [""] * len(values), values, labels, colours=colours)
    axes.set_yticks(middles, [name for name, _ in MEASURES])
    return save(figure, folder, "what_the_top_tenth_stands_for")


# ----------------------------------------------------------------------------------------
# The forecast
# ----------------------------------------------------------------------------------------


def expected_and_real_buyers(tables: Tables, folder: Path) -> Path:
    """Two lines over the live weeks: the buyers the model expected, and who bought.

    Both count scored customers, so they share one scale, and the scale starts at zero: what
    matters is how far apart the two lines are, set against how many customers bought.
    """
    weeks = live_weeks(tables)
    days = [week["week_start"] for week in weeks]
    expected = [week["scored_customers_expected_to_buy"] for week in weeks]
    bought = [week["scored_customers_who_bought"] for week in weeks]
    first_day = days[0] - timedelta(days=4)
    height = 3.8
    figure, axes = new_chart(
        height,
        "The forecast: buyers the model expected and customers who bought, in each live week",
        f"Among the customers with a score. All {len(weeks)} weeks together: "
        f"{sum(expected):,} expected, {sum(bought):,} bought.",
        left=0.82,
        top=1.3,
    )
    key(
        figure,
        height,
        [(BLUE, "Buyers the model expected"), (INK, "Scored customers who bought")],
        top=0.78,
    )
    for start, end in live_weeks_without_channel_1(tables):
        band(axes, max(start, first_day), end, "Nothing sold through channel 1", align="left")
    line(axes, days, bought, INK)
    line(axes, days, expected, BLUE)
    for numbers, colour in ((bought, INK), (expected, BLUE)):
        for day, number in zip(days, numbers, strict=True):
            dot(axes, day, number, colour)

    steps = steps_up_to(max(expected + bought))
    axes.set_ylim(0, steps[-1])
    axes.set_yticks(steps, [f"{step:,}" for step in steps])
    axes.set_xlim(first_day, days[-1] + timedelta(days=4))
    axes.set_xticks(days[::2], [day_text(day)[:-5] for day in days[::2]])
    return save(figure, folder, "expected_and_real_buyers")


# ----------------------------------------------------------------------------------------
# The judging weeks of step 2.2 next to the live weeks
# ----------------------------------------------------------------------------------------


def judging_and_live_weeks(tables: Tables, folder: Path) -> Path:
    """The same two lines over the judging weeks of step 2.2 and over the live weeks.

    The share is the measure of step 2.2: of the buyers with a score, so that the two parts
    can be read against each other. In each part the model had learned from all the weeks
    before that part, so the lines are not joined between the parts. Each part has its own
    rule to beat.
    """
    parts = (
        ("judging weeks", judging_weeks(tables), model_charts.rule_to_beat(tables)),
        ("live weeks", live_weeks(tables), rule_to_beat(tables)),
    )
    (_, judging, _), (_, live, _) = parts
    first_day = judging[0]["week_start"] - timedelta(days=4)
    last_day = live[-1]["week_start"] + timedelta(days=4)
    height = 3.9
    figure, axes = new_chart(
        height,
        "The judging weeks of step 2.2 and the live weeks of the replay, side by side",
        "Of the buyers with a score: the share that stood in the top tenth of the customers "
        "of their week.",
        left=0.62,
        top=1.34,
    )
    key(
        figure,
        height,
        [(BLUE, "The model"), (ORANGE, name_of_the_rule([rule for _, _, rule in parts]))],
        top=0.78,
    )
    every_share: list[float] = []
    for name, weeks, rule in parts:
        days = [week["week_start"] for week in weeks]
        shares = {
            order: [found([week], order) / week["scored_customers_who_bought"] for week in weeks]
            for order in (MODEL, rule)
        }
        every_share += shares[MODEL] + shares[rule]
        line(axes, days, [100 * value for value in shares[rule]], ORANGE)
        line(axes, days, [100 * value for value in shares[MODEL]], BLUE)
        for order, colour in ((rule, ORANGE), (MODEL, BLUE)):
            for day, value in zip(days, shares[order], strict=True):
                dot(axes, day, 100 * value, colour)
        words_above(
            axes,
            weeks[0]["week_start"],
            weeks[-1]["week_start"],
            f"{len(weeks)} {name}: the model {percent(share_found(weeks, MODEL), 1)}, "
            f"the rule {percent(share_found(weeks, rule), 1)}",
        )
    # A thin line between the two parts, half way between their nearest points.
    between = judging[-1]["week_start"] + (live[0]["week_start"] - judging[-1]["week_start"]) / 2
    axes.axvline(between, color=AXIS, linewidth=PX, zorder=1)

    low, high = scale_around(every_share)
    axes.set_ylim(low, high)
    steps = range(low, high + 1, 5)
    axes.set_yticks(steps, [f"{step}%" for step in steps])
    # The weeks without sales through channel 1, as a grey bar along the bottom of the plot.
    lowest = low + 0.035 * (high - low)
    runs = model_charts.weeks_without_channel_1(tables) + live_weeks_without_channel_1(tables)
    for start, end in runs:
        if end < judging[0]["week_start"]:
            continue
        start = max(start, first_day)
        axes.hlines(
            lowest, start, end + timedelta(days=1), color=GREY_INK, linewidth=3 * PX, zorder=2
        )
        note(
            axes, "Nothing sold through channel 1", start, lowest, move=(0, 5), align="left",
            colour=GREY_INK,
        )  # fmt: skip
    axes.set_xlim(first_day, last_day)
    # Every third week is named, by its first day without the year.
    days = [week["week_start"] for week in judging + live]
    axes.set_xticks(days[::3], [day_text(day)[:-5] for day in days[::3]])
    return save(figure, folder, "judging_and_live_weeks")


CHARTS = (
    live_buyers_found_by_week,
    what_the_top_tenth_stands_for,
    expected_and_real_buyers,
    judging_and_live_weeks,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw the charts of this page. Old pictures in the folder are removed first."""
    return charts.draw_all(tables, folder, CHARTS)
