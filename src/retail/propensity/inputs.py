"""What a model is given about a customer: the features, and what is worked out from them.

dbt counts 30 whole numbers for each customer and week (marts.features_customer_week): how
recently, how often and how much the customer bought, through which sales channel, and which
of the last 52 weeks had a purchase. All of them use purchases from before the cut-off date
only, and three guards make sure of that (docs/target_and_features.md).

This file turns those 30 numbers into the 55 inputs of a model:

    29 of them as they are. The spend is turned from billionths into price units.
    26 that are worked out from them: ratios, such as the pieces per shopping day, and the
       customer's rhythm, such as the longest break between two purchases.

The 30th number, purchase_weeks_as_bits, is not an input by itself. It says which of the 52
weeks had a purchase, one binary digit per week, and the rhythm is read from those digits.

Nothing here can look ahead: every input is worked out from the features of the same row and
from nothing else. Why work them out at all? A model that is built from decision trees asks
one question about one input at a time, such as "more than 10 pieces?". It cannot easily ask
"more than 2 pieces per shopping day?". Given the ratio as an input of its own, it can.

Every made-up number in the tests of this file is made up. The real features come from
BigQuery and are never stored in this repository.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

# A feature looks back this many weeks from its cut-off date.
LOOKS_BACK_WEEKS = 52

# The 16 features of step 2.1, in the order of the columns of features_customer_week.
FIRST_FEATURES: tuple[str, ...] = (
    "days_since_last_purchase",
    "weeks_since_first_purchase",
    "weeks_with_purchase_last_4",
    "shopping_days_last_4",
    "pieces_last_4",
    "spend_in_billionths_last_4",
    "weeks_with_purchase_last_13",
    "shopping_days_last_13",
    "pieces_last_13",
    "spend_in_billionths_last_13",
    "weeks_with_purchase_last_52",
    "shopping_days_last_52",
    "pieces_last_52",
    "spend_in_billionths_last_52",
    "pieces_channel_2_last_52",
    "weeks_with_purchase_a_year_ago",
)
# The 14 features that step 2.2 added, in the same order.
MORE_FEATURES: tuple[str, ...] = (
    "weeks_with_purchase_last_26",
    "shopping_days_last_26",
    "pieces_last_26",
    "spend_in_billionths_last_26",
    "pieces_channel_2_last_4",
    "pieces_channel_2_last_13",
    "weeks_with_channel_1_last_52",
    "weeks_with_channel_2_last_52",
    "different_articles_by_week_last_52",
    "most_pieces_in_a_week_last_52",
    "pieces_in_last_purchase_week",
    "spend_in_billionths_in_last_purchase_week",
    "pieces_channel_2_in_last_purchase_week",
    "purchase_weeks_as_bits",
)
# Every feature column of the view. A test compares this list with the view itself.
SQL_FEATURES: tuple[str, ...] = FIRST_FEATURES + MORE_FEATURES
BITS = "purchase_weeks_as_bits"

# The groups of inputs, in the order in which the page shows them. An input belongs to one.
GROUPS: dict[str, str] = {
    "recency": "How recently",
    "frequency": "How often",
    "amount": "How much",
    "rhythm": "The rhythm",
    "trend": "More or less than before",
    "basket": "The basket",
    "channel": "The sales channel",
    "a_year_ago": "This time a year ago",
}

# Where an input comes from.
STEP_2_1 = "A feature of step 2.1"
STEP_2_2 = "A feature added in step 2.2"
WORKED_OUT = "Worked out from the features"

BILLIONTHS = 1_000_000_000
# "No second purchase in the 52 weeks": the one before the last was at least this long ago.
LONGER_AGO_THAN_THE_WEEKS = LOOKS_BACK_WEEKS + 1


@dataclass(frozen=True)
class Input:
    """One number that a model is given about a customer in a week."""

    name: str
    group: str
    source: str
    # What it says about the customer, in plain words. The page of the step shows this.
    says: str


def spend_name(feature: str) -> str:
    """The name of a spend once it is in price units: without "in_billionths"."""
    return feature.replace("spend_in_billionths", "spend")


def _the_inputs() -> tuple[Input, ...]:
    said = {
        "days_since_last_purchase": ("recency", "Days since the last purchase"),
        "weeks_since_first_purchase": (
            "frequency",
            "Weeks since the first purchase of the 52 weeks",
        ),
        "pieces_channel_2_last_52": ("channel", "Pieces through sales channel 2, last 52 weeks"),
        "weeks_with_purchase_a_year_ago": (
            "a_year_ago",
            "Weeks with a purchase among the 4 weeks that began a year ago",
        ),
        "pieces_channel_2_last_4": ("channel", "Pieces through sales channel 2, last 4 weeks"),
        "pieces_channel_2_last_13": ("channel", "Pieces through sales channel 2, last 13 weeks"),
        "weeks_with_channel_1_last_52": ("channel", "Weeks with a purchase through channel 1"),
        "weeks_with_channel_2_last_52": ("channel", "Weeks with a purchase through channel 2"),
        "different_articles_by_week_last_52": (
            "basket",
            "Different products, counted week by week",
        ),
        "most_pieces_in_a_week_last_52": ("amount", "Pieces in the largest week"),
        "pieces_in_last_purchase_week": ("recency", "Pieces in the last week with a purchase"),
        "spend_in_billionths_in_last_purchase_week": (
            "recency",
            "Spend in the last week with a purchase",
        ),
        "pieces_channel_2_in_last_purchase_week": (
            "channel",
            "Pieces through channel 2 in the last week with a purchase",
        ),
    }
    for weeks in (4, 13, 26, 52):
        said[f"weeks_with_purchase_last_{weeks}"] = (
            "frequency",
            f"Weeks with a purchase, last {weeks} weeks",
        )
        said[f"shopping_days_last_{weeks}"] = ("frequency", f"Shopping days, last {weeks} weeks")
        said[f"pieces_last_{weeks}"] = ("amount", f"Pieces, last {weeks} weeks")
        said[f"spend_in_billionths_last_{weeks}"] = ("amount", f"Spend, last {weeks} weeks")

    inputs = []
    for feature in SQL_FEATURES:
        if feature == BITS:
            continue
        group, says = said[feature]
        source = STEP_2_1 if feature in FIRST_FEATURES else STEP_2_2
        inputs.append(Input(spend_name(feature), group, source, says))

    worked_out = [
        (
            "weeks_since_second_last_purchase_week",
            "recency",
            "Weeks since the week with a purchase before the last one. 53 if there is none",
        ),
        (
            "current_run_of_weeks",
            "recency",
            "Weeks in a row with a purchase, up to the week before",
        ),
        ("weeks_with_purchase_last_2", "frequency", "Weeks with a purchase, last 2 weeks"),
        ("weeks_with_purchase_last_8", "frequency", "Weeks with a purchase, last 8 weeks"),
        ("longest_run_of_weeks", "frequency", "Longest run of weeks in a row with a purchase"),
        (
            "gap_between_last_two_purchase_weeks",
            "rhythm",
            "Weeks between the last two weeks with a purchase",
        ),
        (
            "longest_break_in_weeks",
            "rhythm",
            "Longest break between two weeks with a purchase, in weeks",
        ),
        (
            "typical_wait_in_weeks",
            "rhythm",
            "52 weeks divided by the weeks with a purchase: the typical wait",
        ),
        (
            "waited_against_typical_wait",
            "rhythm",
            "Time since the last purchase, in typical waits. Above 1: the customer is due",
        ),
        (
            "waited_against_last_gap",
            "rhythm",
            "Time since the last purchase, measured against the last gap",
        ),
        (
            "share_of_purchase_weeks_in_last_4",
            "trend",
            "Share of the weeks with a purchase that lie in the last 4 weeks",
        ),
        (
            "share_of_purchase_weeks_in_last_13",
            "trend",
            "Share of the weeks with a purchase that lie in the last 13 weeks",
        ),
        ("share_of_pieces_in_last_13", "trend", "Share of the pieces bought in the last 13 weeks"),
        ("share_of_spend_in_last_13", "trend", "Share of the spend made in the last 13 weeks"),
        ("pieces_per_shopping_day", "basket", "Pieces per shopping day"),
        ("spend_per_piece", "basket", "Spend per piece: the average price paid"),
        ("spend_per_shopping_day", "basket", "Spend per shopping day"),
        (
            "shopping_days_per_purchase_week",
            "basket",
            "Shopping days per week with a purchase",
        ),
        (
            "pieces_per_different_product",
            "basket",
            "Pieces per different product: above 1 if a product is bought more than once",
        ),
        ("share_of_pieces_in_largest_week", "basket", "Share of the pieces in the largest week"),
        (
            "spend_per_piece_in_last_purchase_week",
            "basket",
            "Spend per piece in the last week with a purchase",
        ),
        (
            "share_of_pieces_through_channel_2",
            "channel",
            "Share of the pieces through sales channel 2",
        ),
        (
            "share_through_channel_2_in_last_purchase_week",
            "channel",
            "Share through channel 2 in the last week with a purchase",
        ),
        ("uses_both_channels", "channel", "1 if the customer bought through both channels"),
        (
            "bought_in_the_same_week_a_year_ago",
            "a_year_ago",
            "1 if the customer bought in the same week a year ago",
        ),
        (
            "weeks_with_purchase_in_the_quarter_a_year_ago",
            "a_year_ago",
            "Weeks with a purchase among the 13 weeks that began a year ago",
        ),
    ]
    inputs += [Input(name, group, WORKED_OUT, says) for name, group, says in worked_out]
    return tuple(inputs)


# Every input of a model, in the order of the columns of the matrix that model_inputs returns.
# The 16 features of step 2.1 come first, so the first 16 columns are exactly what the model of
# the first design would have been given.
INPUTS: tuple[Input, ...] = _the_inputs()
INPUT_NAMES: tuple[str, ...] = tuple(one.name for one in INPUTS)
HOW_MANY_FIRST = len(FIRST_FEATURES)


# ----------------------------------------------------------------------------------------
# The weeks with a purchase, read from their binary digits
#
# purchase_weeks_as_bits holds one binary digit for each of the 52 weeks before the cut-off
# date. The digit of a week is 1 if the customer bought in it. The week before the cut-off
# date is the lowest digit. The functions below read whole columns of such numbers at once.
# ----------------------------------------------------------------------------------------


def how_many_digits_are_1(bits: np.ndarray) -> np.ndarray:
    return np.bitwise_count(bits).astype(np.int64)


def week_of_lowest_digit(bits: np.ndarray) -> np.ndarray:
    """1 if the lowest digit that is 1 stands for the week before the cut-off date, and so on.

    "bits & -bits" keeps only the lowest digit that is 1. One less than that is a row of 1s
    below it, and counting those gives its place.
    """
    lowest = bits & -bits
    return how_many_digits_are_1(lowest - 1) + 1


def week_of_highest_digit(bits: np.ndarray) -> np.ndarray:
    """The place of the highest digit that is 1: the week of the first purchase."""
    filled = bits.copy()
    # Copy every 1 into all the places below it. Then the number of 1s is the place.
    for shift in (1, 2, 4, 8, 16, 32):
        filled |= filled >> shift
    return how_many_digits_are_1(filled)


def longest_run_of_ones(bits: np.ndarray) -> np.ndarray:
    """The longest row of 1s that stand next to each other."""
    longest = np.zeros(bits.shape, dtype=np.int64)
    left = bits.copy()
    while left.any():
        longest += left != 0
        # A digit stays 1 only if the digit below it is 1 too. Each round shortens every row
        # of 1s by one, so the number of rounds until nothing is left is the longest row.
        left &= left << 1
    return longest


def ones_from_the_lowest_digit(bits: np.ndarray) -> np.ndarray:
    """How many 1s stand in a row from the lowest digit up. 0 if the lowest digit is 0."""
    # Adding 1 turns the row of 1s at the bottom into 0s and the first 0 above them into 1.
    first_zero = (bits + 1) & ~bits
    return how_many_digits_are_1(first_zero - 1)


def rhythm_from_bits(bits: np.ndarray) -> dict[str, np.ndarray]:
    """What the digits say about when a customer buys. Every value is a whole number."""
    bits = bits.astype(np.int64)
    if bits.size and (bits.min() < 1 or bits.max() >= 2**LOOKS_BACK_WEEKS):
        raise ValueError("purchase_weeks_as_bits has to hold 1 to 52 binary digits.")
    last = week_of_lowest_digit(bits)
    first = week_of_highest_digit(bits)
    # Without the lowest 1, the lowest digit that is left is the purchase before the last.
    before_the_last = bits & (bits - 1)
    has_two = before_the_last != 0
    second_last = np.where(
        has_two,
        week_of_lowest_digit(np.where(has_two, before_the_last, 1)),
        LONGER_AGO_THAN_THE_WEEKS,
    )
    # The weeks from the last purchase back to the first, and which of them had no purchase.
    between = bits >> (last - 1)
    length = first - last + 1
    without_purchase = ~between & ((np.int64(1) << length) - 1)
    return {
        "weeks_since_second_last_purchase_week": second_last,
        "current_run_of_weeks": ones_from_the_lowest_digit(bits),
        "weeks_with_purchase_last_2": how_many_digits_are_1(bits & 0b11),
        "weeks_with_purchase_last_8": how_many_digits_are_1(bits & 0xFF),
        "longest_run_of_weeks": longest_run_of_ones(bits),
        "gap_between_last_two_purchase_weeks": second_last - last,
        "longest_break_in_weeks": longest_run_of_ones(without_purchase),
        # The same week a year ago is week 52: the highest of the 52 digits.
        "bought_in_the_same_week_a_year_ago": (bits >> (LOOKS_BACK_WEEKS - 1)) & 1,
        # Weeks 40 to 52: the 13 weeks that began a year before the week that is predicted.
        "weeks_with_purchase_in_the_quarter_a_year_ago": how_many_digits_are_1(
            bits >> (LOOKS_BACK_WEEKS - 13)
        ),
    }


# ----------------------------------------------------------------------------------------
# From the features to the inputs
# ----------------------------------------------------------------------------------------


def worked_out(features: Mapping[str, np.ndarray]) -> dict[str, np.ndarray]:
    """The 26 inputs that are worked out from the features of the same row."""
    f = {name: np.asarray(features[name], dtype=np.float64) for name in SQL_FEATURES}
    weeks, days = f["weeks_with_purchase_last_52"], f["days_since_last_purchase"]
    pieces, spend = f["pieces_last_52"], f["spend_in_billionths_last_52"] / BILLIONTHS
    shopping_days = f["shopping_days_last_52"]
    last_pieces = f["pieces_in_last_purchase_week"]
    made = rhythm_from_bits(np.asarray(features[BITS], dtype=np.int64))
    gap = made["gap_between_last_two_purchase_weeks"]
    # Every customer with a row bought in at least one week, on one day, one piece of one
    # product. So none of the divisions below divides by zero.
    made.update(
        {
            "typical_wait_in_weeks": LOOKS_BACK_WEEKS / weeks,
            "waited_against_typical_wait": days * weeks / (7 * LOOKS_BACK_WEEKS),
            "waited_against_last_gap": days / (7 * gap),
            "share_of_purchase_weeks_in_last_4": f["weeks_with_purchase_last_4"] / weeks,
            "share_of_purchase_weeks_in_last_13": f["weeks_with_purchase_last_13"] / weeks,
            "share_of_pieces_in_last_13": f["pieces_last_13"] / pieces,
            "share_of_spend_in_last_13": f["spend_in_billionths_last_13"] / BILLIONTHS / spend,
            "pieces_per_shopping_day": pieces / shopping_days,
            "spend_per_piece": spend / pieces,
            "spend_per_shopping_day": spend / shopping_days,
            "shopping_days_per_purchase_week": shopping_days / weeks,
            "pieces_per_different_product": pieces / f["different_articles_by_week_last_52"],
            "share_of_pieces_in_largest_week": f["most_pieces_in_a_week_last_52"] / pieces,
            "spend_per_piece_in_last_purchase_week": (
                f["spend_in_billionths_in_last_purchase_week"] / BILLIONTHS / last_pieces
            ),
            "share_of_pieces_through_channel_2": f["pieces_channel_2_last_52"] / pieces,
            "share_through_channel_2_in_last_purchase_week": (
                f["pieces_channel_2_in_last_purchase_week"] / last_pieces
            ),
            "uses_both_channels": (f["weeks_with_channel_1_last_52"] > 0)
            & (f["weeks_with_channel_2_last_52"] > 0),
        }
    )
    return made


def model_inputs(features: Mapping[str, np.ndarray]) -> np.ndarray:
    """One row of 55 numbers for each row of features, in the order of INPUTS.

    features maps the name of every column of SQL_FEATURES to its values. The result uses
    4 bytes for a number, which is enough for a model and half the room of the usual 8.
    """
    made = worked_out(features)
    rows = len(np.asarray(features[BITS]))
    matrix = np.empty((rows, len(INPUTS)), dtype=np.float32)
    for place, feature in enumerate(name for name in SQL_FEATURES if name != BITS):
        column = np.asarray(features[feature], dtype=np.float64)
        if feature.startswith("spend_in_billionths"):
            column = column / BILLIONTHS
        matrix[:, place] = column
    for place in range(len(SQL_FEATURES) - 1, len(INPUTS)):
        matrix[:, place] = made[INPUT_NAMES[place]]
    return matrix


def place_of(name: str) -> int:
    """The column of an input in the matrix."""
    return INPUT_NAMES.index(name)


# ----------------------------------------------------------------------------------------
# One scale for all inputs
#
# A logistic regression and a neural network add up their inputs with weights. An input with
# large numbers would drown the others, and a few customers with very large numbers would pull
# the weights their way. So for these two kinds of models every input is first squeezed with a
# logarithm and then put on one scale: 0 is the average customer-week of the training rows,
# and 1 is one typical distance from it. Models that are built from decision trees only ask
# whether an input is above a limit, so they take the inputs as they are.
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Scale:
    """The average and the typical distance of every squeezed input, among the training rows."""

    average: np.ndarray
    distance: np.ndarray

    def __call__(self, inputs: np.ndarray) -> np.ndarray:
        """The inputs, squeezed and put on the one scale."""
        return ((np.log1p(inputs) - self.average) / self.distance).astype(np.float32)


def scale_of(inputs: np.ndarray, rows_at_a_time: int = 1_000_000) -> Scale:
    """Measure the scale on the rows a model learns from. It never sees any other rows."""
    total = np.zeros(inputs.shape[1], dtype=np.float64)
    total_of_squares = np.zeros(inputs.shape[1], dtype=np.float64)
    for start in range(0, len(inputs), rows_at_a_time):
        squeezed = np.log1p(inputs[start : start + rows_at_a_time].astype(np.float64))
        total += squeezed.sum(axis=0)
        total_of_squares += (squeezed**2).sum(axis=0)
    average = total / len(inputs)
    spread = np.sqrt(np.maximum(total_of_squares / len(inputs) - average**2, 0.0))
    # An input that is the same in every row has no distance. It then stays 0 for everybody.
    spread[spread < 1e-12] = 1.0
    return Scale(average.astype(np.float32), spread.astype(np.float32))
