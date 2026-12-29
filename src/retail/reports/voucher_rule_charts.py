"""Draw the charts of the page of step 3.2: a yes or no rule for vouchers.

Each chart is a picture (a PNG file) in reports/voucher_rule/charts. It is drawn from the
saved result tables only (collect_answers.py), so every mark in a chart is a number that
BigQuery worked out from the files of the voucher test, or follows from such numbers by a
sum or a division that the chart says. voucher_rule_page.py calls draw_all and writes the
page.

The voucher test is not H&M's data. The online shop Lazada published it with the research
paper DESCN (KDD 2022), and docs/data_card.md has the source. Nothing is sent to anybody.

The charts use the parts that all charts of the project share (charts.py) and the parts of
the charts of step 3.1 (voucher_charts.py), and they follow the same rules: thin marks,
light grid lines, text in black or grey. Three forms are used:

- A difference with its range, on a scale that holds zero: what a voucher did in a group of
  customers. A dot stands where the difference is, on a line that runs from the lowest to
  the highest end of the range in which the true difference lies with 95 percent
  confidence. A dashed line stands at zero: where the whole range lies on one side of it,
  the test shows a difference. As in step 3.1, a difference is drawn in black: it is
  neither the customers with a voucher nor those without.
- A share on a scale that starts at zero, so that the picture does not make a small
  difference look large.
- A line over the nine places where the line between yes and no could lie, with a dashed
  line for customers picked by chance. Blue is the rule of the step and orange the simple
  order that it is set against, as in the charts of stage 2.

No count of 1 to 9 customers is shown on any page of the project. The tables leave such a
count empty, together with the figures that rest on it. A chart then draws no mark and says
"not shown", and a line of words under the chart says what that means. A chart never works
such a count out from the figures around it.

This file was written before the tables of the step had been printed, so no chart knows
what its numbers will be.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from pathlib import Path

from matplotlib.axes import Axes

from retail.discount.rule_plan import TENTHS
from retail.reports.charts import (
    AXIS,
    BLUE,
    GREY_INK,
    INK,
    ORANGE,
    PX,
    TEXT_SIZE,
    dot,
    footnote,
    key,
    line,
    new_chart,
    note,
    save,
)
from retail.reports.voucher_charts import (
    NOT_SHOWN,
    ROOM_FOR_A_LINE,
    STEPS,
    WHY_NOT_SHOWN,
    a_range,
    as_percent,
    chart_of_rows,
    in_points,
    line_at_zero,
    nothing_to_draw,
    scale_around_zero,
    scale_from_zero,
)
from retail.reports.voucher_readout import CONFIDENCE, newcombe_range
from retail.reports.voucher_rule import (
    ANSWERS,
    LIKELY_TO_RESPOND,
    RULES,
    TENTHS_WITH_A_YES,
    THE_RULE,
    YES,
    Group,
    answers,
    checks,
    lines,
    tenths,
)

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]

FOLDER = Path("reports/voucher_rule/charts")

# The difference of the customers with a voucher and those without is neither of them.
COLOUR_OF_A_DIFFERENCE = INK
# The rule of the step, and the simple order that it is set against.
COLOUR_OF_THE_RULE = BLUE
COLOUR_OF_THE_SIMPLE_ORDER = ORANGE
# The simple thing next to the rule: an order by who responds at all.
THE_SIMPLE_ORDER = LIKELY_TO_RESPOND

# What a chart writes in a row that has customers, but nobody with a voucher or nobody
# without one: there are no two shares to take from each other.
NOTHING_TO_COMPARE = "nothing to compare"
NO_CUSTOMERS = "no customers"
# What each answer is called at the left of a chart.
NAME_OF_AN_ANSWER = {
    answer: f"{'Yes' if answer == YES else 'No'}:\n{words.lower()}"
    for answer, words in ANSWERS.items()
}
# The steps of the scale of the chart of the lines, in percent of the extra responses.
STEPS_OF_WHAT_IS_KEPT = (25, 50, 100, 200, 500, 1000)
# That scale has at most so many steps.
MOST_STEPS_UPWARDS = 8


# ----------------------------------------------------------------------------------------
# What the charts read from the tables
# ----------------------------------------------------------------------------------------


def counts_of_the_test(tables: Tables) -> tuple[int, int, int, int] | None:
    """The four counts of the whole test: the two answers of the rule of the step, added up.

    The customers with a voucher, those of them who responded, the customers without, and
    those of them who responded. Every customer of the test has one of the two answers, so
    the two rows together are the test.

    Nothing if one of the two rows is not shown: a count that a table leaves empty is
    never worked out.
    """
    rows = [answers(tables)[THE_RULE, answer] for answer in ANSWERS]
    if not all(row.is_shown for row in rows):
        return None
    return (
        sum(row.with_voucher for row in rows),
        sum(row.with_voucher_responded for row in rows),
        sum(row.without_voucher for row in rows),
        sum(row.without_voucher_responded for row in rows),
    )


def difference_of_counts(
    with_voucher: int, with_responded: int, without: int, without_responded: int
) -> tuple[float, float, float] | None:
    """What a voucher did among so many customers: the difference, and Newcombe's range.

    Nothing if nobody got a voucher or nobody got none: there are no two shares then.
    """
    if not with_voucher or not without:
        return None
    lowest, highest = newcombe_range((with_responded, with_voucher), (without_responded, without))
    return with_responded / with_voucher - without_responded / without, lowest, highest


def difference_in(group: Group) -> tuple[float, float, float] | None:
    """What a voucher did in a group of customers, with its range, from the four counts."""
    if not group.is_shown:
        return None
    return difference_of_counts(
        group.with_voucher,
        group.with_voucher_responded,
        group.without_voucher,
        group.without_voucher_responded,
    )


def words_without_a_figure(group: Group) -> str:
    """Why a row has no mark: it is hidden, nobody is in it, or one of its two groups is empty."""
    if not group.is_shown:
        return NOT_SHOWN
    return NO_CUSTOMERS if group.customers == 0 else NOTHING_TO_COMPARE


def rows_of_differences(
    axes: Axes,
    figures: Sequence[tuple[float, float, float] | None],
    words: Sequence[str],
) -> None:
    """One row for each figure: a dot at the difference, on the line of its range.

    "words" says for each row what stands there if it has no figure.
    """
    known = [figure for figure in figures if figure is not None]
    if known:
        scale_around_zero(
            axes,
            min(lowest for _, lowest, _ in known),
            max(highest for _, _, highest in known),
        )
    else:
        scale_around_zero(axes, -STEPS[3], STEPS[3])
    for row, figure in enumerate(figures):
        if figure is None:
            nothing_to_draw(axes, row, words[row])
            continue
        difference, lowest, highest = figure
        a_range(axes, lowest, highest, row, COLOUR_OF_A_DIFFERENCE)
        dot(axes, difference, row, COLOUR_OF_A_DIFFERENCE)
        note(axes, f"{in_points(difference)} points", highest, row, move=(9, 0), align="left")


def lines_below(words: Sequence[str]) -> list[str]:
    """The lines of words under a chart: one for each thing that has to be said, once."""
    return list(dict.fromkeys(words))


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def the_voucher_by_answer(tables: Tables, folder: Path) -> Path:
    """What a voucher did among the customers with a yes and among those with a no."""
    by_answer = answers(tables)
    rows = [by_answer[THE_RULE, answer] for answer in ANSWERS]
    figures = [
        None
        if row.difference is None or row.difference_lowest is None
        else (row.difference, row.difference_lowest, row.difference_highest)
        for row in rows
    ]
    below = lines_below(
        [WHY_NOT_SHOWN for row, figure in zip(rows, figures, strict=True) if figure is None]
    )
    figure, axes, height = chart_of_rows(
        [NAME_OF_AN_ANSWER[answer] for answer in ANSWERS],
        "What a voucher did for the customers with a yes and with a no",
        "Share who responded with a voucher minus the share without, in percentage points, "
        f"with its {CONFIDENCE} percent range.",
        lines_below=len(below),
    )
    rows_of_differences(axes, figures, [words_without_a_figure(row) for row in rows])
    line_at_zero(axes, "No difference")
    if below:
        footnote(figure, height, "\n".join(below))
    return save(figure, folder, "the_voucher_by_answer")


def yes_against_no(tables: Tables, folder: Path) -> Path:
    """The figure of the check for each of the three orders: yes minus no, with its range."""
    by_rule = checks(tables)
    figures = [
        (check.difference, check.lowest, check.highest)
        if None not in (check.difference, check.lowest, check.highest)
        else None
        for check in by_rule.values()
    ]
    below = lines_below([WHY_NOT_SHOWN for figure in figures if figure is None])
    figure, axes, height = chart_of_rows(
        [
            f"{name}:\nthe rule of the step" if rule == THE_RULE else name
            for rule, name in RULES.items()
        ],
        "Did a voucher do more for the customers with a yes than for those with a no?",
        "What a voucher did with a yes minus what it did with a no, in percentage points, "
        f"with its {CONFIDENCE} percent range.",
        lines_below=len(below),
    )
    rows_of_differences(axes, figures, [NOT_SHOWN] * len(figures))
    line_at_zero(axes, "Yes and no alike")
    if below:
        footnote(figure, height, "\n".join(below))
    return save(figure, folder, "yes_against_no")


def the_voucher_by_tenth(tables: Tables, folder: Path) -> Path:
    """What a voucher did in each tenth of the order of the rule, with its range."""
    by_tenth = tenths(tables)
    rows = [by_tenth[THE_RULE, tenth] for tenth in range(1, TENTHS + 1)]
    figures = [difference_in(row) for row in rows]
    below = [
        "Tenth 1 holds the customers with the highest scores of each quarter.",
        *lines_below(
            [WHY_NOT_SHOWN for row, figure in zip(rows, figures, strict=True) if figure is None]
        ),
    ]
    figure, axes, height = chart_of_rows(
        [
            f"Tenth {tenth}: {'yes' if tenth <= TENTHS_WITH_A_YES else 'no'}"
            for tenth in range(1, TENTHS + 1)
        ],
        f'What a voucher did in each tenth of the order of the rule "{RULES[THE_RULE]}"',
        "Share who responded with a voucher minus the share without, in percentage points, "
        f"with its {CONFIDENCE} percent range.",
        lines_below=len(below),
    )
    rows_of_differences(axes, figures, [words_without_a_figure(row) for row in rows])
    line_at_zero(axes, "No difference")
    # A thin line across the chart, between the last tenth with a yes and the first with a no.
    axes.axhline(TENTHS_WITH_A_YES - 0.5, color=AXIS, linewidth=PX, zorder=1.4)
    footnote(figure, height, "\n".join(below))
    return save(figure, folder, "the_voucher_by_tenth")


def scale_of_what_is_kept(values: Sequence[float]) -> list[int]:
    """The marks of a scale in percent that holds 0, 100 and every value."""
    lowest, highest = min([0.0, *values]), max([100.0, *values])
    for step in STEPS_OF_WHAT_IS_KEPT:
        first = math.floor(lowest / step + 1e-9)
        last = math.ceil(highest / step - 1e-9)
        if last - first <= MOST_STEPS_UPWARDS:
            break
    return [step * number for number in range(first, last + 1)]


def what_each_line_keeps(tables: Tables, folder: Path) -> Path:
    """Of the extra responses of a voucher for everybody, what each of the nine lines keeps."""
    orders = {
        THE_RULE: (COLOUR_OF_THE_RULE, f'The rule of the step: "{RULES[THE_RULE]}"'),
        THE_SIMPLE_ORDER: (
            COLOUR_OF_THE_SIMPLE_ORDER,
            f'The simple order: "{RULES[THE_SIMPLE_ORDER]}"',
        ),
    }
    # For each order the places that can be drawn: the share of the customers who get a
    # voucher, and the share of the extra responses that is kept, both in percent.
    drawn = {}
    for rule in orders:
        places = [
            (100 * place.tenths_with_a_yes / TENTHS, place.extra_responses_kept)
            for place in lines(tables, rule)
        ]
        if len(places) == TENTHS - 1 and all(kept is not None for _, kept in places):
            drawn[rule] = [(reached, 100 * kept) for reached, kept in places]
    below = []
    if len(drawn) < len(orders):
        below.append(
            "An order has no line where a tenth of it is not shown, or where the test finds "
            "no extra responses to keep."
        )
    height = 4.6 + ROOM_FOR_A_LINE * len(below)
    figure, axes = new_chart(
        height,
        "What each line between yes and no would keep",
        "Of the extra responses that a voucher for everybody brings: the share that is kept "
        "if only the first tenths get one.",
        left=0.72,
        top=1.1,
        bottom=0.62 + ROOM_FOR_A_LINE * len(below),
    )
    key(figure, height, [orders[rule] for rule in orders], top=0.78)
    # Customers picked by chance: a tenth of them keeps a tenth of the extra responses.
    axes.plot([0, 100], [0, 100], color=GREY_INK, linewidth=1.5 * PX, dashes=(6, 4), zorder=1.5)
    note(axes, "Customers picked by chance", 62, 62, move=(10, -10), align="left", colour=GREY_INK)
    for rule in reversed(orders):
        if rule not in drawn:
            continue
        colour = orders[rule][0]
        # No voucher keeps nothing and a voucher for everybody keeps everything: the two
        # ends of every line.
        reached = [0.0, *(place for place, _ in drawn[rule]), 100.0]
        kept = [0.0, *(share for _, share in drawn[rule]), 100.0]
        line(axes, reached, kept, colour)
        for place, share in drawn[rule]:
            dot(axes, place, share, colour)
    if THE_RULE in drawn:
        # The half is the line of the check. Its point is named.
        half, kept = drawn[THE_RULE][TENTHS_WITH_A_YES - 1]
        above = kept >= half
        note(
            axes,
            f"The half: {kept:.0f}%",
            half,
            kept,
            move=(-8, 8) if above else (8, -8),
            align="right" if above else "left",
        )
    else:
        axes.annotate(
            NOT_SHOWN, (0.5, 0.75), xycoords="axes fraction", ha="center", va="center",
            fontsize=TEXT_SIZE, color=GREY_INK,
        )  # fmt: skip
    marks = scale_of_what_is_kept([share for places in drawn.values() for _, share in places])
    axes.set_ylim(marks[0], marks[-1])
    axes.set_yticks(marks, [f"{mark}%" for mark in marks])
    axes.set_xlim(0, 100)
    ticks = range(0, 101, 10)
    axes.set_xticks(ticks, [f"{tick}%" for tick in ticks])
    axes.set_xlabel(
        "Share of the customers who get a voucher, the highest scores first",
        fontsize=TEXT_SIZE, color=GREY_INK, labelpad=6,
    )  # fmt: skip
    if marks[0] < 0:
        # The line that the shares are measured from is zero, and not the lower edge.
        axes.axhline(0, color=AXIS, linewidth=PX, zorder=1.4)
    for words in below:
        footnote(figure, height, words)
    return save(figure, folder, "what_each_line_keeps")


def three_ways_to_hand_out_vouchers(tables: Tables, folder: Path) -> Path:
    """The share of all customers who respond: vouchers for all, by the rule, and for nobody."""
    check = checks(tables)[THE_RULE]
    ways = [
        ("A voucher\nfor everybody", check.responding_with_vouchers_for_all),
        ("A voucher only\nwith a yes", check.responding_with_the_rule),
        ("No vouchers", check.responding_with_no_vouchers),
    ]
    known = [share for _, share in ways if share is not None]
    below = lines_below([WHY_NOT_SHOWN for _, share in ways if share is None])
    figure, axes, height = chart_of_rows(
        [name for name, _ in ways],
        "How many customers respond, by who gets a voucher",
        "Share of all customers of the test who respond, as the test lets it be worked out "
        f'for the rule "{RULES[THE_RULE]}".',
        lines_below=len(below),
    )
    scale_from_zero(axes, max(known, default=0.0))
    axes.axvline(0, color=AXIS, linewidth=PX, zorder=3)
    for row, (_, share) in enumerate(ways):
        if share is None:
            nothing_to_draw(axes, row, NOT_SHOWN)
            continue
        # A thin line from zero to the dot: the length is the share.
        axes.plot(
            [0, share], [row, row], color=COLOUR_OF_THE_RULE, linewidth=2 * PX,
            solid_capstyle="butt", zorder=4,
        )  # fmt: skip
        dot(axes, share, row, COLOUR_OF_THE_RULE)
        note(axes, as_percent(share), share, row, move=(9, 0), align="left")
    if below:
        footnote(figure, height, "\n".join(below))
    return save(figure, folder, "three_ways_to_hand_out_vouchers")


def the_effect_two_ways(tables: Tables, folder: Path) -> Path:
    """The effect of the voucher among all customers, and among customers alike in three facts."""
    within = tables["voucher_effect_within_facts"][0]
    counts = counts_of_the_test(tables)
    figures = [
        None if counts is None else difference_of_counts(*counts),
        None
        if None in (within["difference"], within["difference_lowest"], within["difference_highest"])
        else (within["difference"], within["difference_lowest"], within["difference_highest"]),
    ]
    words = [
        NOT_SHOWN if counts is None else NOTHING_TO_COMPARE,
        NOTHING_TO_COMPARE,
    ]
    below = lines_below([WHY_NOT_SHOWN] if counts is None else [])
    figure, axes, height = chart_of_rows(
        [
            "All customers\nof the test",
            f"Customers alike in\n{within['facts_held_fixed']} facts",
        ],
        "The effect of the voucher, worked out in two ways",
        "Share who responded with a voucher minus the share without, in percentage points, "
        f"with its {CONFIDENCE} percent range.",
        lines_below=len(below),
    )
    rows_of_differences(axes, figures, words)
    line_at_zero(axes, "No difference")
    if below:
        footnote(figure, height, "\n".join(below))
    return save(figure, folder, "the_effect_two_ways")


CHARTS = (
    the_voucher_by_answer,
    yes_against_no,
    three_ways_to_hand_out_vouchers,
    the_voucher_by_tenth,
    what_each_line_keeps,
    the_effect_two_ways,
)


def draw_all(tables: Tables, folder: Path = FOLDER) -> list[Path]:
    """Draw every chart of the page from the saved result tables. Old pictures go first."""
    if folder.exists():
        for old_file in folder.glob("*.png"):
            old_file.unlink()
    return [chart(tables, folder) for chart in CHARTS]
