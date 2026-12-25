"""Draw the charts of the markdown check.

Each chart is a picture (a PNG file) in reports/markdown_check/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the full data. markdown_page.py calls draw_all and writes the page.

The charts follow the rules written at the top of charts.py, and use its shared parts.
"""

from __future__ import annotations

from pathlib import Path

from retail.reports import charts
from retail.reports.charts import (
    BLUE,
    GREY_INK,
    ORANGE,
    PX,
    TEXT_SIZE,
    Rows,
    Tables,
    band,
    day_text,
    dot,
    footnote,
    key,
    line,
    month_ticks_for_weeks_of_a_year,
    new_chart,
    note,
    percent,
    save,
)
from retail.reports.markdown_check import EARLY_WEEKS, LATE_FROM_WEEK, early_and_late_share

FOLDER = Path("reports/markdown_check/charts")
# The chart of the weeks on sale says from which week on it rests on fewer products than this.
FEW_PRODUCTS = 1000
# So many of the highest columns of the first chart get their number written on them.
NAMED_COLUMNS = 4


def reduced_rows(tables: Tables) -> Rows:
    """The rows of markdown_depth that count as reduced, from the lowest percentage up."""
    rows = [row for row in tables["markdown_depth"] if row["is_reduced"]]
    return sorted(rows, key=lambda row: row["percent_of_regular_price"])


def most_common_reductions(tables: Tables, how_many: int = NAMED_COLUMNS) -> Rows:
    """The reduced percentages that hold the most pieces, the one with the most first."""
    return sorted(reduced_rows(tables), key=lambda row: -row["pieces"])[:how_many]


def weeks_of_year(tables: Tables, year: int) -> Rows:
    """The 52 rows of markdown_weekly for one year of the data, in order."""
    rows = [row for row in tables["markdown_weekly"] if row["data_year"] == year]
    return sorted(rows, key=lambda row: row["week_of_year"])


def weeks_with_few_products(tables: Tables) -> list[int]:
    """The weeks of a product's life that fewer than FEW_PRODUCTS products reached."""
    rows = tables["markdown_by_weeks_on_sale"]
    return sorted(row["weeks_on_sale"] for row in rows if row["products"] < FEW_PRODUCTS)


def prices_below_regular(tables: Tables, folder: Path) -> Path:
    rows = reduced_rows(tables)
    not_drawn = 1 - sum(row["share_of_pieces"] for row in rows)
    figure, axes = new_chart(
        3.7,
        "How far below the regular price were pieces bought?",
        f"Share of all pieces at each whole percentage of their product's regular price. Not "
        f"drawn: the {percent(not_drawn, 1)} of the pieces at 96 percent or more.",
        left=0.62,
        bottom=0.66,
    )
    places = [row["percent_of_regular_price"] for row in rows]
    shares = [100 * row["share_of_pieces"] for row in rows]
    # One thin column for each percentage, with a little room between two columns.
    axes.bar(places, shares, width=0.74, color=BLUE, linewidth=0, zorder=3)
    for row in most_common_reductions(tables):
        note(
            axes, percent(row["share_of_pieces"], 1), row["percent_of_regular_price"],
            100 * row["share_of_pieces"], move=(0, 4),
        )  # fmt: skip
    top = max(shares) * 1.18
    axes.set_ylim(0, top)
    steps = range(0, int(top) + 1, 2)
    axes.set_yticks(steps, [f"{step}%" for step in steps])
    axes.set_xlim(-1.5, 96.5)
    tens = range(0, 100, 10)
    axes.set_xticks(tens, [f"{ten}%" for ten in tens])
    axes.set_xlabel(
        "Price paid, as a percentage of the regular price",
        fontsize=TEXT_SIZE, color=GREY_INK, labelpad=6,
    )  # fmt: skip
    return save(figure, folder, "prices_below_regular")


def reduced_by_weeks_on_sale(tables: Tables, folder: Path) -> Path:
    rows = sorted(tables["markdown_by_weeks_on_sale"], key=lambda row: row["weeks_on_sale"])
    weeks = [row["weeks_on_sale"] for row in rows]
    shares = [100 * row["share_reduced"] for row in rows]
    early, late = early_and_late_share(tables)
    few = weeks_with_few_products(tables)
    # The note under the chart is only true if the weeks with few products are its last weeks.
    few_at_the_end = bool(few) and few == list(range(few[0], weeks[-1] + 1))
    room = 0.3 if few_at_the_end else 0.0
    figure, axes = new_chart(
        3.75 + room,
        "Share of pieces bought at a reduced price, by the week of a product's life",
        "Products first sold in year 2. Week 0 is the week of a product's first sale in the data.",
        left=0.62,
        top=1.12,
        bottom=0.66 + room,
    )
    if few_at_the_end:
        footnote(
            figure,
            3.75 + room,
            f"From week {few[0]} on, fewer than {FEW_PRODUCTS:,} products are left, and the "
            f"line rests on few pieces.",
        )
    # The two stretches that pass line 4 compares, each with its share over all its weeks.
    stretches = (
        (-0.5, EARLY_WEEKS - 0.5, early, f"First {EARLY_WEEKS} weeks: ", "left"),
        (LATE_FROM_WEEK - 0.5, weeks[-1] + 0.5, late, f"From week {LATE_FROM_WEEK} on: ", "center"),
    )
    for start, end, share, words, align in stretches:
        if share is None:
            continue
        band(axes, start, end, words + percent(share, 1), align=align)
        axes.hlines(
            100 * share, start, end, color=GREY_INK, linewidth=1.5 * PX, linestyles=[(0, (6, 4))],
            zorder=1.5,
        )  # fmt: skip
    line(axes, weeks, shares, BLUE)
    axes.set_ylim(0, 88)
    axes.set_yticks([0, 20, 40, 60, 80], ["0%", "20%", "40%", "60%", "80%"])
    axes.set_xlim(-1.5, weeks[-1] + 1.5)
    axes.set_xticks([0, EARLY_WEEKS, LATE_FROM_WEEK, 26, 39, weeks[-1]])
    axes.set_xlabel(
        "Weeks since the product's first sale", fontsize=TEXT_SIZE, color=GREY_INK, labelpad=6
    )
    return save(figure, folder, "reduced_by_weeks_on_sale")


def reduced_by_week_of_year(tables: Tables, folder: Path) -> Path:
    by_year = {year: weeks_of_year(tables, year) for year in (1, 2)}
    figure, axes = new_chart(
        3.9,
        "Share of the week's pieces bought at a reduced price: year 2 next to year 1",
        "Each point is one week, from Wednesday to Tuesday. Week 1 of each year starts in "
        "late September.",
        left=0.62,
        top=1.34,
    )
    key(
        figure,
        3.9,
        [
            (BLUE, f"Year 1, from {day_text(by_year[1][0]['week_start'])}"),
            (ORANGE, f"Year 2, from {day_text(by_year[2][0]['week_start'])}"),
        ],
        top=0.78,
    )
    # The weeks of spring 2020 without sales through channel 1, as on the findings page.
    days_of_year_2 = {week["week_start"]: week["week_of_year"] for week in by_year[2]}
    closed = [
        days_of_year_2[week["week_start"]]
        for week in tables.get("kpi_weekly", [])
        if week["pieces_channel_1"] == 0 and week["week_start"] in days_of_year_2
    ]
    if closed:
        band(axes, min(closed) - 0.5, max(closed) + 0.5, "Year 2: nothing sold through channel 1")
    for year, colour in ((1, BLUE), (2, ORANGE)):
        line(axes, range(1, 53), [100 * week["share_reduced"] for week in by_year[year]], colour)
    # The highest week of each year gets its number. The two stand next to each other, so one
    # number goes to the left of its point and the other to the right.
    for year, colour, move, align in ((1, BLUE, (-8, 0), "right"), (2, ORANGE, (8, 0), "left")):
        highest = max(by_year[year], key=lambda week: week["share_reduced"])
        dot(axes, highest["week_of_year"], 100 * highest["share_reduced"], colour)
        note(
            axes, percent(highest["share_reduced"]), highest["week_of_year"],
            100 * highest["share_reduced"], move=move, align=align,
        )  # fmt: skip
    axes.set_ylim(0, 108)
    axes.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    axes.set_xlim(0.5, 52.5)
    month_ticks_for_weeks_of_a_year(axes, by_year[2])
    return save(figure, folder, "reduced_by_week_of_year")


CHARTS = (
    prices_below_regular,
    reduced_by_weeks_on_sale,
    reduced_by_week_of_year,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw the charts of the markdown check. Old pictures in the folder are removed first."""
    return charts.draw_all(tables, folder, CHARTS)
