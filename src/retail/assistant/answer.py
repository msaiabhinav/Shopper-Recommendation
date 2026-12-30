"""What the assistant shows of an answer, and what it says next to it.

A query that passed the safety checks gives back a small table. Before a person sees
it, three things happen here, all in code and none by an AI model:

1. Every cell is looked at. A small count of people is not shown: a whole number from
   1 to 9 in a column that the checks traced back to a count of customers, shopping days
   or customer-weeks. Text is shown only if it is a label of a table that the query
   read. Anything else is "not shown".
2. The table is cut to a few rows, and written as plain Markdown.
3. The cautions that belong to the tables are put under it: what a figure of the
   discount score, of the voucher test or of a list may not be taken for. They are fixed
   sentences, chosen by the tables that the query read. A test keeps them in line with
   the verdicts of the project.

The answer is the table, the query and the cautions. No model writes a sentence about
the figures: a sentence about figures has to be checked against them, and here there is
nothing to check, because there is no such sentence.

**What the hiding of small counts is and is not.** The first line of defence is that
the assistant gets no table from which a hidden small count could be worked out
(tables.py). The hiding here is a second line, for a small difference of two counts that
somebody asks for without meaning to. It follows a count through adding, taking away,
multiplying, picking and averaging. It does not follow it through a division, which
gives a share, and somebody who sets out to get past it can. They would get nothing
that the public tables in `reports/` do not show.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from retail.assistant.guard import NAME_OF_A_COLUMN, Checked
from retail.assistant.tables import RETAILER, VOUCHER_SHOP, Table
from retail.reports.answers import SMALLEST_GROUP

# What stands in a cell that is not shown.
NOT_SHOWN = "not shown"
# How many rows of an answer are shown.
MOST_ROWS_SHOWN = 50

ALWAYS = (
    "This is a personal project on H&M's public competition data of 2018 to 2020. H&M "
    "has no part in it. The figures are totals, and nothing is sent to anybody."
)
ALWAYS_OF_THE_VOUCHER_SHOP = (
    "This is a personal project. The figures are totals, and nothing is sent to anybody."
)
WHERE_TO_READ_MORE = (
    "Every figure has limits that only the page of its step lists: the pages are in the "
    "folder docs of the repository."
)
OF_THE_DISCOUNT_SCORE = (
    "The discount score passed one of its two pass lines and missed the other. A yes is a "
    "hint for a person to look at a customer, and no finding that a discount is needed. "
    "Nothing in H&M's data can show that a discount works."
)
OF_THE_FINAL_LIST = (
    "Nothing about the week of the final list can be checked: the data ends on the day "
    "before that week."
)
OF_THE_VOUCHER_TEST = (
    "These figures come from another company's data: the online shop Lazada once gave "
    "vouchers to some of its customers by chance and published what happened, with the "
    "paper DESCN (KDD 2022). They prove a method and say nothing about H&M's customers. "
    "Three facts differ between the two groups of that test by more than chance explains, "
    "and that caution goes with every figure of an effect."
)
OF_THE_VOUCHER_RULE = (
    "The test cannot tell the yes or no rule for vouchers from a random choice, and the "
    "simple order by who responds came out ahead of it."
)
OF_THE_LISTS = (
    "A hit says that a customer bought a product of their list. It is not an effect of "
    "the list: nobody was shown one."
)
OF_REDUCED_PRICES = (
    '"Reduced" is a guess from the prices. The check of step 1.3 found that a reduced '
    "price cannot be read from the prices reliably."
)
OF_THE_SCORES = "A score of the purchase model is an order of the customers, and no chance."


@dataclass(frozen=True)
class Answer:
    """An answer as it is shown."""

    names: tuple[str, ...]
    # The rows that are shown. A cell is nothing, yes or no, a number, a day, a label,
    # or NOT_SHOWN.
    rows: tuple[tuple[object, ...], ...]
    # How many rows the query gave, and how many cells are not shown.
    rows_in_all: int
    cells_not_shown: int


def is_a_small_count(value: object) -> bool:
    """Whether a value is a whole number from 1 to 9, with or without a minus."""
    if isinstance(value, bool) or not isinstance(value, int | float | Decimal):
        return False
    if isinstance(value, float) and not math.isfinite(value):
        return False
    return value == int(value) and 0 < abs(value) < SMALLEST_GROUP


def labels_of(read: Sequence[Table]) -> frozenset[str]:
    """Every label of the tables that a query read, in small letters."""
    return frozenset(
        label.lower() for table in read for column in table.columns for label in column.labels
    )


def shown(
    names: Sequence[str],
    rows: Sequence[Sequence[object]],
    checked: Checked,
    listed: Mapping[str, Table],
) -> Answer:
    """The answer of a query as it may be shown."""
    if len(names) != len(checked.counts_people):
        raise ValueError("The answer does not have the columns that the checks expected.")
    labels = labels_of([listed[name] for name in checked.tables])
    plain_names = tuple(
        name if NAME_OF_A_COLUMN.fullmatch(name) else f"column_{place}"
        for place, name in enumerate(names, start=1)
    )
    hidden = 0
    kept = []
    for row in rows[:MOST_ROWS_SHOWN]:
        cells = []
        for value, counts_people in zip(row, checked.counts_people, strict=True):
            if isinstance(value, Decimal):
                value = float(value)
            if isinstance(value, float) and not math.isfinite(value):
                value = None
            if value is None or isinstance(value, bool):
                show = True
            elif isinstance(value, int | float):
                show = not (counts_people and is_a_small_count(value))
            elif isinstance(value, str):
                # LOWER and UPPER can change the letters of a label, and nothing else.
                show = value.lower() in labels
            else:
                # A day. A time of day is no part of a result table.
                show = type(value) is date
            hidden += not show
            cells.append(value if show else NOT_SHOWN)
        kept.append(tuple(cells))
    return Answer(plain_names, tuple(kept), len(rows), hidden)


def cell_as_text(value: object) -> str:
    """One cell as it is written for a person."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        if value == int(value) and abs(value) < 1e15:
            return f"{int(value):,}"
        # Six places are enough for a share, and they hide what a computer cannot add up
        # exactly: 100 times 0.118 is 11.799999999999999 to a computer.
        return f"{value:,.6f}".rstrip("0").rstrip(".")
    if isinstance(value, date):
        return value.isoformat()
    # A label, or NOT_SHOWN. A label is made of plain characters, and "|" is none of them.
    return str(value)


def as_markdown(answer: Answer) -> str:
    """The answer as a table in Markdown."""
    if not answer.rows:
        return "The query found no rows."
    lines = [
        "| " + " | ".join(answer.names) + " |",
        "|" + "|".join(" --- " for _ in answer.names) + "|",
    ]
    lines += ["| " + " | ".join(cell_as_text(cell) for cell in row) + " |" for row in answer.rows]
    notes = []
    if answer.rows_in_all > len(answer.rows):
        notes.append(f"These are the first {len(answer.rows)} of {answer.rows_in_all:,} rows.")
    if answer.cells_not_shown:
        notes.append(
            f'{answer.cells_not_shown} cells are "{NOT_SHOWN}": a count of fewer than '
            f"{SMALLEST_GROUP} people is never shown, and neither is text that is no label "
            "of the tables."
        )
    return "\n".join(lines) + ("\n\n" + " ".join(notes) if notes else "")


def cautions(checked: Checked, listed: Mapping[str, Table]) -> list[str]:
    """What has to be said next to an answer, by the tables that the query read."""
    said = []
    names = checked.tables
    of_the_voucher_shop = any(listed[name].shop == VOUCHER_SHOP for name in names)
    retailer = [name for name in names if listed[name].shop == RETAILER]
    if of_the_voucher_shop:
        said.append(OF_THE_VOUCHER_TEST)
        if any(name.startswith("voucher_rule") for name in names):
            said.append(OF_THE_VOUCHER_RULE)
    if any(name.startswith(("discount_score", "final_list")) for name in retailer):
        said.append(OF_THE_DISCOUNT_SCORE)
    if any(name.startswith("final_list") for name in retailer):
        said.append(OF_THE_FINAL_LIST)
    if any(name.startswith(("simple_lists", "ranked_lists", "judged_lists")) for name in retailer):
        said.append(OF_THE_LISTS)
    if any(name.startswith(("markdown_", "discount_score")) for name in retailer):
        said.append(OF_REDUCED_PRICES)
    if any(name.startswith(("propensity_", "replay_", "final_list")) for name in retailer):
        said.append(OF_THE_SCORES)
    said.append(ALWAYS_OF_THE_VOUCHER_SHOP if of_the_voucher_shop else ALWAYS)
    said.append(WHERE_TO_READ_MORE)
    return said
