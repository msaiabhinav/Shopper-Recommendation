"""Draw the charts of the findings page.

Each chart is a picture (a PNG file) in reports/business_questions/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the full data. findings.py calls draw_all and writes the page.

The charts of the markdown check are in markdown_charts.py. They use the parts of this file
that all charts share.

All charts follow the same few rules, so that they read as one set:

- One colour for one series. A second colour appears only with a second series.
- Thin lines and bars, light grid lines, no frame around the chart.
- Text is black or grey, never in the colour of a line.
- A number is written next to a mark only where the page speaks about it, or at the end of
  each bar. The page shows the other numbers in a table.

The colours are fixed here and were checked for readers who see colours differently.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path

import matplotlib

# Draw into files. No window is opened, so this also works on a machine without a screen.
matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import PathPatch  # noqa: E402
from matplotlib.path import Path as Outline  # noqa: E402
from matplotlib.transforms import IdentityTransform  # noqa: E402

# The same picture on every machine. A machine can have a settings file of its own for
# matplotlib, with other fonts and sizes. So start from matplotlib's built-in settings and use
# the font that comes with matplotlib itself.
matplotlib.rcdefaults()
matplotlib.rcParams["font.family"] = "DejaVu Sans"

Rows = list[dict[str, object]]
Tables = dict[str, Rows]

FOLDER = Path("reports/business_questions/charts")

# Sizes. A chart is 8.8 inches wide at 200 dots per inch, so 1,760 dots. GitHub shows it at
# about half of that, which keeps it sharp on every screen. PX is one dot of the shown chart,
# measured in the unit that matplotlib uses for line widths and letters.
WIDTH = 8.8
DPI = 200
PX = 0.72

# Colours.
SURFACE = "#ffffff"
INK = "#191919"
GREY_INK = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
BAND = "#efefef"
BLUE = "#257de0"
ORANGE = "#f47230"
# One hue from light to dark, for lines that follow an order.
BLUES = ("#84b9f3", "#338ced", "#1b64be", "#0e3d7e")

TITLE_SIZE = 10.5
TEXT_SIZE = 8.6
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def day_text(day: date) -> str:
    """22 Sep 2020. Written by hand so that it reads the same on every machine."""
    return f"{day.day} {MONTHS[day.month - 1]} {day.year}"


def percent(share: float, digits: int = 0) -> str:
    return f"{100 * share:.{digits}f}%"


# ----------------------------------------------------------------------------------------
# The parts that all charts share
# ----------------------------------------------------------------------------------------


def new_chart(
    height: float,
    title: str,
    subtitle: str,
    left: float = 0.55,
    right: float = 0.3,
    top: float = 0.8,
    bottom: float = 0.42,
) -> tuple[Figure, Axes]:
    """An empty chart with its title. The four margins are in inches."""
    figure = plt.figure(figsize=(WIDTH, height), dpi=DPI, facecolor=SURFACE)
    axes = figure.add_axes(
        (left / WIDTH, bottom / height, (WIDTH - left - right) / WIDTH, 1 - (top + bottom) / height)
    )
    figure.text(
        0.2 / WIDTH, 1 - 0.16 / height, title, fontsize=TITLE_SIZE, fontweight="bold", color=INK,
        va="top",
    )  # fmt: skip
    figure.text(
        0.2 / WIDTH, 1 - 0.41 / height, subtitle, fontsize=TEXT_SIZE, color=GREY_INK, va="top"
    )
    axes.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        axes.spines[side].set_visible(False)
    axes.spines["bottom"].set_color(AXIS)
    axes.spines["bottom"].set_linewidth(PX)
    axes.tick_params(length=0, labelsize=TEXT_SIZE, colors=GREY_INK, pad=5)
    axes.grid(axis="y", color=GRID, linewidth=PX)
    axes.set_axisbelow(True)
    return figure, axes


def save(figure: Figure, folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.png"
    # No note about the program and its version in the file: the same data gives the same file.
    figure.savefig(path, dpi=DPI, facecolor=SURFACE, metadata={"Software": None})
    plt.close(figure)
    return path


def line(axes: Axes, x: Sequence, y: Sequence, colour: str, **more) -> None:
    axes.plot(
        x, y, color=colour, linewidth=2 * PX, solid_joinstyle="round", solid_capstyle="round",
        **more,
    )  # fmt: skip


def dot(axes: Axes, x: object, y: float, colour: str) -> None:
    """A mark on a line, with a thin white ring so that it stands clear of the line."""
    axes.plot(
        [x], [y], marker="o", markersize=8.5 * PX, color=colour, markeredgecolor=SURFACE,
        markeredgewidth=2 * PX, linestyle="none", zorder=5, clip_on=False,
    )  # fmt: skip


def note(
    axes: Axes,
    text: str,
    x: object,
    y: float,
    move: tuple[float, float] = (0, 8),
    align: str = "center",
    colour: str = INK,
) -> None:
    """A few words next to a point. "move" shifts them, in dots of the shown chart."""
    vertical = "bottom" if move[1] > 0 else "top" if move[1] < 0 else "center"
    axes.annotate(
        text, (x, y), xytext=(move[0] * PX, move[1] * PX), textcoords="offset points",
        ha=align, va=vertical, fontsize=TEXT_SIZE, color=colour, zorder=6, annotation_clip=False,
    )  # fmt: skip


def reference_line(axes: Axes, y: float, text: str) -> None:
    """A dashed grey line across the chart, with its name beyond the right end."""
    axes.axhline(y, color=GREY_INK, linewidth=1.5 * PX, dashes=(6, 4), zorder=1.5)
    axes.annotate(
        text, (1, y), xycoords=("axes fraction", "data"), xytext=(7 * PX, 0),
        textcoords="offset points", ha="left", va="center", fontsize=TEXT_SIZE, color=GREY_INK,
        annotation_clip=False,
    )  # fmt: skip


def band(axes: Axes, start: object, end: object, text: str, align: str = "center") -> None:
    """A light grey band behind the lines, with a few words above the plot.

    The words stand above the middle of the band. With align="left" they start at its left
    end, which suits a narrow band at the left edge of a chart.
    """
    axes.axvspan(start, end, color=BAND, linewidth=0, zorder=0)
    place = start if align == "left" else start + (end - start) / 2
    axes.annotate(
        text, (place, 1), xycoords=("data", "axes fraction"),
        xytext=(0, 5 * PX), textcoords="offset points", ha=align, va="bottom",
        fontsize=TEXT_SIZE, color=GREY_INK, annotation_clip=False,
    )  # fmt: skip


def key(figure: Figure, height: float, entries: Sequence[tuple[str, str]], top: float) -> None:
    """A small legend under the subtitle: a short line in the colour, then the name."""
    x = 0.2
    for colour, name in entries:
        y = 1 - top / height
        figure.add_artist(
            plt.Line2D(
                [x / WIDTH, (x + 0.22) / WIDTH],
                [y, y],
                color=colour,
                linewidth=2 * PX,
                solid_capstyle="round",
                transform=figure.transFigure,
            )  # fmt: skip
        )
        label = figure.text(
            (x + 0.3) / WIDTH, y, name, fontsize=TEXT_SIZE, color=GREY_INK, va="center"
        )
        figure.canvas.draw()
        x += 0.3 + label.get_window_extent().width / DPI + 0.3


def footnote(figure: Figure, height: float, text: str) -> None:
    """A line of grey words under the chart."""
    figure.text(0.2 / WIDTH, 0.13 / height, text, fontsize=TEXT_SIZE, color=GREY_INK, va="bottom")


def in_words(things: Sequence[str]) -> str:
    """A list as it is said: "a", "a and b", "a, b and c"."""
    if len(things) < 2:
        return "".join(things)
    return ", ".join(things[:-1]) + " and " + things[-1]


def month_ticks(axes: Axes, first: date, last: date, every: int = 3) -> None:
    """A tick at the first day of every third month, named like "Jan 2019"."""
    ticks = []
    year, month = first.year, first.month
    while date(year, month, 1) <= last:
        if date(year, month, 1) >= first and month % every == 1:
            ticks.append(date(year, month, 1))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    axes.set_xticks(ticks, [f"{MONTHS[day.month - 1]} {day.year}" for day in ticks])


def month_ticks_for_weeks_of_a_year(axes: Axes, weeks: Rows) -> None:
    """Name the weeks 1 to 52 of a year by the month in which they start: every second month.

    "weeks" are the weeks of one year of the data, with week_start and week_of_year.
    """
    ticks, names = [], []
    for week in weeks:
        first_of_month = week["week_start"].replace(day=1)
        starts_a_month = week["week_start"] <= first_of_month + timedelta(days=6)
        if starts_a_month and week["week_start"].day <= 7 and week["week_start"].month % 2 == 0:
            ticks.append(week["week_of_year"])
            names.append(MONTHS[week["week_start"].month - 1])
    axes.set_xticks(ticks, names)


def bars(
    figure: Figure,
    axes: Axes,
    names: Sequence[str],
    values: Sequence[float],
    labels: Sequence[str],
    colour: str = BLUE,
    longest: float | None = None,
    colours: Sequence[str] | None = None,
) -> None:
    """Bars from left to right, one per row, the first row on top, a label at each end.

    The longest bar fills the chart. Charts that are read side by side share one scale
    instead: each of them is given the same "longest", the largest value of them all.

    All bars have one colour. If the bars are of two kinds, "colours" names the colour of
    each bar, and the chart needs a key that says which colour is which kind.
    """
    axes.grid(False)
    axes.spines["bottom"].set_visible(False)
    axes.set_xticks([])
    axes.set_xlim(0, (max(values) if longest is None else longest) * 1.02)
    axes.set_ylim(len(values) - 0.5, -0.5)
    axes.set_yticks(range(len(names)), names)
    axes.tick_params(axis="y", colors=INK, pad=8)
    # The line that all bars start from.
    axes.axvline(0, color=AXIS, linewidth=PX, zorder=3)

    # A bar is 18 dots thick on the shown chart, with a rounded end of 4 dots where the
    # value is and a square end at the start. The outline is worked out in dots of the
    # picture, so the layout has to be fixed first.
    figure.canvas.draw()
    scale = DPI / 100
    half, radius = 9 * scale, 4 * scale
    for place, value in enumerate(values):
        (start, middle), (end, _) = axes.transData.transform([(0, place), (value, place)])
        corner = min(radius, max(end - start, 0))
        low, high = middle - half, middle + half
        outline = Outline(
            [
                (start, low),
                (end - corner, low),
                (end, low),
                (end, low + corner),
                (end, high - corner),
                (end, high),
                (end - corner, high),
                (start, high),
                (start, low),
            ],
            [
                Outline.MOVETO,
                Outline.LINETO,
                Outline.CURVE3,
                Outline.CURVE3,
                Outline.LINETO,
                Outline.CURVE3,
                Outline.CURVE3,
                Outline.LINETO,
                Outline.CLOSEPOLY,
            ],
        )
        figure.add_artist(
            PathPatch(
                outline,
                facecolor=colour if colours is None else colours[place],
                edgecolor="none",
                transform=IdentityTransform(),
            )
        )
        note(axes, labels[place], value, place, move=(7, 0), align="left")


def bar_chart_height(rows: int) -> float:
    """Rows of 0.33 inches, plus the room for the title."""
    return 0.8 + 0.12 + rows * 0.33


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def full_weeks(tables: Tables) -> Rows:
    """The 104 full weeks, without the first week of six days."""
    return [week for week in tables["kpi_weekly"] if week["is_full_week"]]


def weeks_without_channel_1(weeks: Rows) -> list[tuple[date, date]]:
    """Each run of weeks in a row in which nothing was sold through channel 1."""
    runs: list[tuple[date, date]] = []
    for week in weeks:
        if week["pieces_channel_1"] != 0:
            continue
        if runs and week["week_start"] == runs[-1][1] + timedelta(days=1):
            runs[-1] = (runs[-1][0], week["last_day"])
        else:
            runs.append((week["week_start"], week["last_day"]))
    return runs


def weeks_without_a_split(weeks: Rows) -> Rows:
    """The weeks whose split by channel is left empty (see kpi_weekly.sql)."""
    return [week for week in weeks if week["share_of_pieces_channel_2"] is None]


def sales_by_week(tables: Tables, folder: Path) -> Path:
    weeks = full_weeks(tables)
    days = [week["week_start"] for week in weeks]
    index = [week["pieces_index"] for week in weeks]
    figure, axes = new_chart(
        3.8,
        "Pieces sold per week",
        "Index: the average week of the two years is 100. Each point is one week, "
        "from Wednesday to Tuesday.",
        top=1.12,
        right=1.0,
    )
    for start, end in weeks_without_channel_1(weeks):
        band(axes, start, end, "Nothing sold through channel 1")
    line(axes, days, index, BLUE)
    reference_line(axes, 100, "Average\nweek: 100")

    best = max(weeks, key=lambda week: week["pieces_index"])
    worst = min(weeks, key=lambda week: week["pieces_index"])
    # The words of the lowest week start at its point, so that they stay clear of the line
    # between the two years.
    for week, move, align in ((best, (0, 8), "center"), (worst, (-5, -9), "left")):
        dot(axes, week["week_start"], week["pieces_index"], BLUE)
        note(
            axes, f"{week['pieces_index']:.0f}\nweek from {day_text(week['week_start'])}",
            week["week_start"], week["pieces_index"], move=move, align=align,
        )  # fmt: skip
    # The line between the two years of the data.
    year_2 = next(week["week_start"] for week in weeks if week["data_year"] == 2)
    top = max(index) * 1.3
    axes.axvline(year_2, color=AXIS, linewidth=PX, zorder=1)
    note(axes, "Year 1", year_2, top, move=(-8, -3), align="right", colour=GREY_INK)
    note(axes, "Year 2", year_2, top, move=(8, -3), align="left", colour=GREY_INK)

    axes.set_ylim(0, top)
    axes.set_xlim(days[0] - timedelta(days=7), days[-1] + timedelta(days=7))
    month_ticks(axes, days[0], days[-1])
    return save(figure, folder, "sales_by_week")


def years_side_by_side(tables: Tables, folder: Path) -> Path:
    weeks = full_weeks(tables)
    by_year = {
        year: sorted(
            (week for week in weeks if week["data_year"] == year),
            key=lambda week: week["week_of_year"],
        )
        for year in (1, 2)
    }
    figure, axes = new_chart(
        3.7,
        "Pieces sold per week: year 2 next to year 1",
        "Index: the average week of the two years is 100. Week 1 of each year starts in "
        "late September.",
        top=1.34,
    )
    key(
        figure,
        3.7,
        [
            (BLUE, f"Year 1, from {day_text(by_year[1][0]['week_start'])}"),
            (ORANGE, f"Year 2, from {day_text(by_year[2][0]['week_start'])}"),
        ],
        top=0.78,
    )
    closed = [week["week_of_year"] for week in by_year[2] if week["pieces_channel_1"] == 0]
    if closed:
        band(axes, min(closed) - 0.5, max(closed) + 0.5, "Year 2: nothing sold through channel 1")
    line(axes, range(1, 53), [week["pieces_index"] for week in by_year[1]], BLUE)
    line(axes, range(1, 53), [week["pieces_index"] for week in by_year[2]], ORANGE)
    axes.set_ylim(0, max(week["pieces_index"] for week in weeks) * 1.1)
    axes.set_xlim(0.5, 52.5)
    month_ticks_for_weeks_of_a_year(axes, by_year[2])
    return save(figure, folder, "year_2_next_to_year_1")


def channel_share_by_week(tables: Tables, folder: Path) -> Path:
    weeks = full_weeks(tables)
    days = [week["week_start"] for week in weeks]
    # A week whose split is left empty makes a gap in the line. The chart says so underneath.
    shares = [week["share_of_pieces_channel_2"] for week in weeks]
    hidden = [day_text(week["week_start"]) for week in weeks_without_a_split(weeks)]
    room = 0.3 if hidden else 0.0
    figure, axes = new_chart(
        3.6 + room,
        "Share of the week's pieces sold through sales channel 2",
        "The rest was sold through channel 1. The data does not say which of the two is the "
        "shop and which is online.",
        left=0.62,
        top=1.12,
        bottom=0.42 + room,
    )
    if hidden:
        footnote(
            figure,
            3.6 + room,
            f"The line has a gap at the {'weeks' if len(hidden) > 1 else 'week'} from "
            f"{in_words(hidden)}: one channel had fewer than ten customers, so no split is shown.",
        )
    for start, end in weeks_without_channel_1(weeks):
        band(axes, start, end, "Nothing sold through channel 1")
    line(axes, days, [float("nan") if share is None else 100 * share for share in shares], BLUE)
    axes.set_ylim(0, 108)
    axes.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    axes.set_xlim(days[0] - timedelta(days=7), days[-1] + timedelta(days=7))
    month_ticks(axes, days[0], days[-1])
    return save(figure, folder, "channel_share_by_week")


def customers_coming_back(tables: Tables, folder: Path) -> Path:
    rows = tables["return_rates"]
    weeks = [row["within_weeks"] for row in rows]
    share = [100 * row["share_came_back"] for row in rows]
    figure, axes = new_chart(
        3.3,
        "Customers who buy again, by the number of weeks after a purchase",
        "Of the customers who bought in a week of year 1: the share that bought again in a "
        "later week, within so many weeks.",
        left=0.62,
        right=0.45,
    )
    line(axes, weeks, share, BLUE)
    for row in rows:
        dot(axes, row["within_weeks"], 100 * row["share_came_back"], BLUE)
    # Where each number goes: above its point, or below it where the line would cross it.
    places = {1: (0, -9), 4: (-7, 9), 13: (0, 9), 26: (0, 9), 52: (0, 9)}
    for row in rows:
        if row["within_weeks"] in places:
            note(
                axes, percent(row["share_came_back"]), row["within_weeks"],
                100 * row["share_came_back"], move=places[row["within_weeks"]],
            )  # fmt: skip
    axes.set_ylim(0, 108)
    axes.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    axes.set_xlim(-1, 54)
    axes.set_xticks(weeks, [f"{number}" for number in weeks])
    axes.set_xlabel("Weeks after the purchase", fontsize=TEXT_SIZE, color=GREY_INK, labelpad=6)
    return save(figure, folder, "customers_coming_back")


def spend_by_best_customers(tables: Tables, folder: Path) -> Path:
    rows = tables["spend_by_customer_percentile"]
    customers = [0] + [row["percentile"] for row in rows]
    spend = [0.0] + [100 * row["cumulative_share_of_spend"] for row in rows]
    figure, axes = new_chart(
        3.9,
        "How much of all spend comes from the best customers",
        "Customers in a line from the highest spend to the lowest. The curve adds up their "
        "share of all spend.",
        left=0.62,
        bottom=0.62,
    )
    axes.plot([0, 100], [0, 100], color=GREY_INK, linewidth=1.5 * PX, dashes=(6, 4), zorder=1.5)
    note(
        axes, "If every customer\nspent the same", 72, 72, move=(10, -6), align="left",
        colour=GREY_INK,
    )  # fmt: skip
    line(axes, customers, spend, BLUE)
    for top in (10, 20, 50):
        value = 100 * rows[top - 1]["cumulative_share_of_spend"]
        dot(axes, top, value, BLUE)
        note(
            axes, f"The top {top}%: {value:.0f}% of spend", top, value, move=(9, -4),
            align="left",
        )  # fmt: skip
    axes.set_ylim(0, 104)
    axes.set_xlim(0, 100.5)
    ticks = [0, 20, 40, 60, 80, 100]
    axes.set_yticks(ticks, [f"{tick}%" for tick in ticks])
    axes.set_xticks(ticks, [f"{tick}%" for tick in ticks])
    axes.set_xlabel(
        "Share of the customers, best first", fontsize=TEXT_SIZE, color=GREY_INK, labelpad=6
    )
    return save(figure, folder, "spend_by_best_customers")


def spend_by_age_group(tables: Tables, folder: Path) -> Path:
    rows = tables["customers_by_age_group"]
    figure, axes = new_chart(
        bar_chart_height(len(rows)),
        "Share of all spend by age group",
        "The age is the one in the customer file. Each bar is the group's share of all spend "
        "in the data.",
        left=1.25,
        right=0.8,
        bottom=0.12,
    )
    bars(
        figure,
        axes,
        [row["age_group"] for row in rows],
        [row["share_of_spend"] for row in rows],
        [percent(row["share_of_spend"], 1) for row in rows],
    )
    return save(figure, folder, "spend_by_age_group")


def shopping_days_by_basket_size(tables: Tables, folder: Path) -> Path:
    rows = tables["baskets_by_size"]
    figure, axes = new_chart(
        bar_chart_height(len(rows)),
        "Shopping days by the number of pieces bought",
        "A shopping day is everything one customer bought on one day. Each bar is a share of "
        "all shopping days.",
        left=1.45,
        right=0.8,
        bottom=0.12,
    )
    bars(
        figure,
        axes,
        [row["basket_size"] for row in rows],
        [row["share_of_shopping_days"] for row in rows],
        [percent(row["share_of_shopping_days"], 1) for row in rows],
    )
    return save(figure, folder, "shopping_days_by_basket_size")


def spend_by_index_group(tables: Tables, folder: Path) -> Path:
    rows = sorted(tables["sales_by_index_group"], key=lambda row: -row["share_of_spend"])
    figure, axes = new_chart(
        bar_chart_height(len(rows)),
        "Share of all spend by index group",
        "The index group says for whom a product is. The names are those of the product table.",
        left=1.3,
        right=0.8,
        bottom=0.12,
    )
    bars(
        figure,
        axes,
        [row["index_group_name"] for row in rows],
        [row["share_of_spend"] for row in rows],
        [percent(row["share_of_spend"], 1) for row in rows],
    )
    return save(figure, folder, "spend_by_index_group")


# The chart of the product groups shows the largest ones and adds the others up.
PRODUCT_GROUPS_SHOWN = 8


def product_groups_for_the_chart(tables: Tables) -> list[tuple[str, float]]:
    """The largest product groups by spend, and one row for all the others together."""
    rows = sorted(tables["sales_by_product_group"], key=lambda row: -row["share_of_spend"])
    shown = [(row["product_group_name"], row["share_of_spend"]) for row in rows]
    largest, others = shown[:PRODUCT_GROUPS_SHOWN], shown[PRODUCT_GROUPS_SHOWN:]
    if others:
        largest.append((f"The other {len(others)} groups", sum(share for _, share in others)))
    return largest


def spend_by_product_group(tables: Tables, folder: Path) -> Path:
    rows = product_groups_for_the_chart(tables)
    figure, axes = new_chart(
        bar_chart_height(len(rows)),
        "Share of all spend by product group",
        "The product group says what kind of thing a product is. The names are those of the "
        "product table.",
        left=1.6,
        right=0.8,
        bottom=0.12,
    )
    bars(
        figure,
        axes,
        [name for name, _ in rows],
        [share for _, share in rows],
        [percent(share, 1) for _, share in rows],
    )
    return save(figure, folder, "spend_by_product_group")


def new_products_by_week(tables: Tables, folder: Path) -> Path:
    rows = tables["range_newness_weekly"]
    days = [row["week_start"] for row in rows]
    figure, axes = new_chart(
        3.6,
        "Share of the week's pieces that came from new products",
        "A product counts as new for so many weeks after its first sale in the data. Weeks of "
        "year 2.",
        left=0.62,
        right=1.2,
    )
    # Each line is named at its right end. The darker the line, the longer "new" lasts.
    for weeks, colour in zip((4, 13, 26, 52), BLUES, strict=True):
        share = [100 * row[f"share_under_{weeks}_weeks"] for row in rows]
        line(axes, days, share, colour)
        note(axes, f"under {weeks} weeks", days[-1], share[-1], move=(8, 0), align="left")
    axes.set_ylim(0, 108)
    axes.set_yticks([0, 25, 50, 75, 100], ["0%", "25%", "50%", "75%", "100%"])
    axes.set_xlim(days[0] - timedelta(days=7), days[-1] + timedelta(days=3))
    month_ticks(axes, days[0], days[-1], every=2)
    return save(figure, folder, "new_products_by_week")


CHARTS = (
    sales_by_week,
    years_side_by_side,
    channel_share_by_week,
    customers_coming_back,
    spend_by_best_customers,
    spend_by_age_group,
    shopping_days_by_basket_size,
    spend_by_index_group,
    spend_by_product_group,
    new_products_by_week,
)


def draw_all(tables: Tables, folder: Path = FOLDER, which: Sequence = CHARTS) -> list[Path]:
    """Draw every chart from the saved result tables. Old pictures are removed first.

    Without "which", these are the charts of the findings page.
    """
    if folder.exists():
        for old_file in folder.glob("*.png"):
            old_file.unlink()
    return [chart(tables, folder) for chart in which]
