"""The plan of step 3.2: how the yes or no rule on the voucher test is learned.

The voucher test is not H&M's data. The online shop Lazada once gave vouchers to some of its
customers by chance and published what happened, with the research paper DESCN (KDD 2022).
docs/data_card.md has the source. The project sends nothing to anybody: it only reads those
published results.

Step 3.1 read the test out: the voucher raised the response a little, for all customers
taken together. This step asks the next question: can a rule tell in advance for which
customers a voucher does more, so that the others need none?

Everything in this file was fixed before the project had learned anything from the test
beyond the read-out of step 3.1: docs/decisions.md has the rules under "Step 3.2" and the
reasons. dbt/dbt_project.yml holds the same settings for the SQL, and a test makes sure that
the two agree. Somebody who sees the result first can always find a setting that looks best,
so do not change a setting after a result is known.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

# The files of the test hold this many facts about a customer, in the columns f0 to f82.
FACTS = 83

# The facts that a model may read: 57 of the 83.
#
# Left out is the fact that has one value only among all customers (f70), and every fact
# that differs between the customers with a voucher and those without by more than chance
# gives in 95 of 100 draws: more than 1.96 standard errors in the table discount_balance of
# step 3.1, 25 facts. Such a fact may have been measured after the vouchers went out. A
# model that reads it would look ahead, and a yes or no built on it could not be judged:
# the customers with a yes who got a voucher would differ from those who got none in more
# than the voucher. A test compares this list with the saved table of step 3.1.
INPUT_FACTS: tuple[int, ...] = (
    *(1, 2, 3, 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 20, 21, 22, 23, 24, 25, 27, 29),
    *(34, 36, 37, 38, 39, 41, 42, 46, 50, 51, 54, 55, 58, 59, 60, 62, 63, 64, 65, 66, 67, 68),
    *(69, 71, 72, 73, 74, 77, 78, 79, 80, 81, 82),
)

# The three facts that lay furthest from zero in step 3.1: beyond what chance leaves even
# the furthest of the compared facts. The effect of the voucher is worked out a second time
# among customers who are alike in them (the table voucher_effect_within_facts).
FACTS_HELD_FIXED: tuple[int, ...] = (43, 44, 57)

# The customers are cut into this many parts. Each part is scored by models that learned
# from the other parts, so every customer is judged, and nobody by a model that saw them.
QUARTERS = 4

# Inside a quarter the customers stand in ten tenths, the highest scores first. The rule
# says yes to this many of them: the upper half.
TENTHS = 10
TENTHS_WITH_A_YES = 5

# The three orders of the customers, by their numbers in the tables.
TWO_MODELS = 1
X_LEARNER = 2
LIKELY_TO_RESPOND = 3
RULES = {TWO_MODELS: "Two models", X_LEARNER: "X-learner", LIKELY_TO_RESPOND: "Likely to respond"}
# The one that is the rule of the step. The other two are shown next to it.
THE_RULE = TWO_MODELS
# The column of the table of the scores that holds each order.
SCORE_COLUMNS = {
    TWO_MODELS: "two_models_in_billionths",
    X_LEARNER: "x_learner_in_billionths",
    LIKELY_TO_RESPOND: "likely_to_respond_in_billionths",
}

# The settings of every model: gradient-boosted trees (LightGBM). They are more cautious
# than those of the product model of step 4.2, because this step takes one model's answer
# from another's: what one model gets wrong is not evened out by the other.
TREES = 200
LEAVES = 15
LEARNING_RATE = 0.05
SMALLEST_LEAF = 200
SHARE_OF_ROWS_PER_TREE = 0.8
SHARE_OF_INPUTS_PER_TREE = 0.8
SEED = 20261229
THREADS = 4

# A score is stored as a whole number of billionths, so that two warehouses and two
# computers never disagree about which of two scores is higher.
BILLION = 1_000_000_000


def facts_code(facts_as_written: Sequence[str]) -> str:
    """One code for all 83 facts of a customer, from the text of the file.

    Two customers have the same code exactly if the file writes all their facts alike. dbt
    works out the same code (dbt/macros/voucher_rule.sql).
    """
    if len(facts_as_written) != FACTS:
        raise ValueError(f"A customer of the voucher test has {FACTS} facts.")
    return hashlib.md5("|".join(facts_as_written).encode()).hexdigest()


def quarter_of(code: str) -> int:
    """The quarter of the test, 1 to 4, that the code of a customer's facts puts them in."""
    return 1 + int(code[0], 16) // (16 // QUARTERS)


def tie_code(data_id: str) -> str:
    """The code that puts customers with the same score in an order, from their row number."""
    return hashlib.md5(f"voucher customer {data_id}".encode()).hexdigest()


def tenth_of(place: int, customers: int) -> int:
    """The tenth, 1 to 10, of the customer at a place among so many customers of a quarter."""
    return (place - 1) * TENTHS // customers + 1
