"""The markdown check of step 1.3: can a reduced price be read from the prices?

H&M's data has no column that says "this piece was reduced". It only has the price paid. A
later step wants to know which customers mostly buy at reduced prices, so this step first asks
whether a reduced price can be told from a regular one at all.

The answer is read from seven small result tables that dbt builds (dbt/models/reporting, the
tables whose names start with "markdown_"). The SQL files explain how a regular price is found
for every product and when a piece counts as reduced.

What a "yes" needs was written down before any price was looked at: the four pass lines below
were in this file, and in docs/decisions.md, before the tables were built from the real data
for the first time. That order matters. Somebody who sees the numbers first can always find
limits that make them look good. All four lines have to hold for a "yes". If one does not, the
answer is "no", and the owner decides what follows from it.
"""

from __future__ import annotations

from dataclasses import dataclass

# The settings of the SQL. dbt/dbt_project.yml holds the same four numbers under the same
# names in small letters, and a test makes sure that the two agree.
#
# The regular price of a product is the highest price that at least this many percent of its
# pieces reached.
REGULAR_PRICE_TOP_PERCENT = 10
# A piece is reduced if it cost at most this many percent of the regular price.
REDUCED_AT_MOST_PERCENT = 95
# From this many percent on, a price counts as above the price it is compared with.
ABOVE_AT_LEAST_PERCENT = 105
# The first weeks on sale: the early price is read from them, and pass line 4 looks at them.
EARLY_WEEKS = 4

# Pass line 1. Enough, and not the rule: this share of all pieces is reduced, no less and no
# more.
REDUCED_SHARE_AT_LEAST = 0.10
REDUCED_SHARE_AT_MOST = 0.50
# Pass line 2. The same in three ways: for at least this share of all pieces, the three ways
# of finding the regular price give the same answer to "was it reduced?".
SAME_ANSWER_AT_LEAST = 0.90
# Pass line 3. A price for everybody: of the reduced pieces on busy days, at least this share
# was bought on a day when most buyers of the product paid a reduced price.
ON_REDUCED_DAYS_AT_LEAST = 0.80
# Pass line 4. Late in the life of a product: the share of reduced pieces in the first weeks
# on sale is at most this part of the share from the later weeks on, and "later" starts here.
EARLY_SHARE_AT_MOST_OF_LATE = 0.5
LATE_FROM_WEEK = 13

Row = dict[str, object]
Tables = dict[str, list[Row]]


@dataclass(frozen=True)
class PassLine:
    """One of the four pass lines: what it needs, what the tables say, and whether it holds."""

    number: int
    name: str
    needs: str
    why: str
    # The figures the line is judged on, by a short name. Empty where a table has no pieces
    # to work a figure out from.
    figures: dict[str, float | None]
    holds: bool


def part(rows: list[Row], top: str, bottom: str) -> float | None:
    """One column added up, as a share of another. Nothing if there is nothing to divide by."""
    whole = sum(row[bottom] for row in rows)
    return None if not whole else sum(row[top] for row in rows) / whole


def reduced_share(tables: Tables) -> float | None:
    """The share of all pieces that were bought at a reduced price."""
    depth = tables["markdown_depth"]
    reduced = sum(row["pieces"] for row in depth if row["is_reduced"])
    pieces = sum(row["pieces"] for row in depth)
    return None if not pieces else reduced / pieces


def same_answer_share(tables: Tables) -> float | None:
    """The share of all pieces for which the three ways give the same answer."""
    methods = tables["markdown_methods"]
    agreed = sum(row["pieces"] for row in methods if row["all_three_agree"])
    pieces = sum(row["pieces"] for row in methods)
    return None if not pieces else agreed / pieces


def on_reduced_days_share(tables: Tables) -> float | None:
    """Of the reduced pieces on busy days: the share bought on a day with a reduced price."""
    busy = [row for row in tables["markdown_same_day"] if row["is_busy_day"]]
    return part(busy, "reduced_pieces_on_reduced_days", "reduced_pieces")


def early_and_late_share(tables: Tables) -> tuple[float | None, float | None]:
    """The share of reduced pieces in the first weeks on sale, and from the later weeks on."""
    weeks = tables["markdown_by_weeks_on_sale"]
    early = [row for row in weeks if row["weeks_on_sale"] < EARLY_WEEKS]
    late = [row for row in weeks if row["weeks_on_sale"] >= LATE_FROM_WEEK]
    return part(early, "reduced_pieces", "pieces"), part(late, "reduced_pieces", "pieces")


def pass_lines(tables: Tables) -> list[PassLine]:
    """The four pass lines, each with its figures from the tables and whether it holds."""
    reduced = reduced_share(tables)
    same = same_answer_share(tables)
    on_reduced_days = on_reduced_days_share(tables)
    early, late = early_and_late_share(tables)
    return [
        PassLine(
            1,
            "Enough, and not the rule",
            f"Between {REDUCED_SHARE_AT_LEAST:.0%} and {REDUCED_SHARE_AT_MOST:.0%} of all pieces "
            f"were bought at a reduced price.",
            "With fewer, most customers would have no reduced piece at all, and nothing could "
            "be said about their habit. With more, the reduced price would be the usual price, "
            'and "regular" would have lost its meaning.',
            {"reduced": reduced},
            reduced is not None and REDUCED_SHARE_AT_LEAST <= reduced <= REDUCED_SHARE_AT_MOST,
        ),
        PassLine(
            2,
            "The same in three ways",
            f"For at least {SAME_ANSWER_AT_LEAST:.0%} of all pieces, three ways of finding the "
            f'regular price give the same answer to "was it reduced?".',
            "The data does not say what the regular price of a product was. If the answer "
            "changed with the way it is found, it would say more about the way than about "
            "the piece.",
            {"same_answer": same},
            same is not None and same >= SAME_ANSWER_AT_LEAST,
        ),
        PassLine(
            3,
            "A price for everybody",
            f"Of the reduced pieces that were bought on a busy day of their product, at least "
            f"{ON_REDUCED_DAYS_AT_LEAST:.0%} were bought on a day when most buyers of that "
            f"product paid a reduced price.",
            "A markdown is a price for everybody. A low price that only one customer gets on a "
            "day when the others pay the regular price is something else, such as a personal "
            "offer.",
            {"on_reduced_days": on_reduced_days},
            on_reduced_days is not None and on_reduced_days >= ON_REDUCED_DAYS_AT_LEAST,
        ),
        PassLine(
            4,
            "Late in the life of a product",
            f"Among the products first sold in year 2, the share of reduced pieces in the first "
            f"{EARLY_WEEKS} weeks on sale is at most half of the share from week "
            f"{LATE_FROM_WEEK} on.",
            "A markdown clears what is left of a product, so it comes after the product has "
            "been on sale for a while. A price that is low from the first day is no markdown.",
            {"early": early, "late": late},
            early is not None
            and late is not None
            and late > 0
            and early <= EARLY_SHARE_AT_MOST_OF_LATE * late,
        ),
    ]


def verdict(lines: list[PassLine]) -> bool:
    """Yes only if every pass line holds. Without any line there is nothing to say yes to."""
    return bool(lines) and all(line.holds for line in lines)
