"""The words and the settings of the final list (step 5.1).

The final list has one row for each customer for the week from 23 Sep 2020, the first week
after the data ends. It brings three things together for a customer: where they stand in the
order of the purchase model, the discount score with its yes or no and its note, and twelve
products to show them.

The SQL holds the rules (dbt/models/marts/fct_final_list.sql and the view final_list.sql),
dbt/dbt_project.yml holds the settings, and dbt/macros has the words. This file holds the
same settings and words for Python: the page of the step and the tests read them here, and a
test makes sure that the two sides agree (tests/test_final_list.py).

The list has no check and no verdict. Nobody can ever say who bought in its week, so nothing
about the list itself can be judged. What is known about how well its parts work comes from
the 12 live weeks before it: the purchase model was tried on them in step 2.3, the ranked
list in step 4.3 and the discount score in step 3.3.

Every rule here was written down before a list was made from the real data
(docs/decisions.md, "Step 5.1"). Changing one after the list is made is a new decision of
the owner, and the page of the step has to say so.
"""

from __future__ import annotations

from retail.final_list.plan import LEARNS_FROM_WEEKS, ON_THE_LIST_WEEKS, the_final_week
from retail.recommend.plan import LIST_PLACES
from retail.reports.customer_groups import GROUPS
from retail.reports.discount_score import (
    ANSWER_NO,
    ANSWER_YES,
    KNOWN_HIGH_FROM_PIECES,
    KNOWN_MEDIUM_FROM_PIECES,
    NOTES,
    PART_IS_HIGH_FROM,
    PULL_PIECES,
    YES_FROM_SCORE,
)
from retail.reports.ranked_lists import SOURCES

__all__ = [
    "ANSWER_NO",
    "ANSWER_YES",
    "GROUPS",
    "KNOWN_HIGH_FROM_PIECES",
    "KNOWN_MEDIUM_FROM_PIECES",
    "LEARNS_FROM_WEEKS",
    "LIST_PLACES",
    "NOTES",
    "ON_THE_LIST_WEEKS",
    "PART_IS_HIGH_FROM",
    "PULL_PIECES",
    "SOURCES",
    "YES_FROM_SCORE",
]

# The week of the list, named by its first day: the day after the data ends. That day is the
# cut-off date of everything on the list.
THE_WEEK = the_final_week()

# The top tenth of the order of the purchase model: the first so many of 100 equal parts of
# the line, as in steps 2.2 and 2.3.
PARTS_OF_THE_LINE = 100
TOP_PARTS = 10

# The chance of buying in the week, in a word and never as a percentage: the model gives an
# order, and its scores are less sure as chances. "high" is the upper half of the order, a
# part 1 below PART_IS_HIGH_FROM, and "low" is the rest.
CHANCE_HIGH = "high"
CHANCE_LOW = "low"
CHANCES = (CHANCE_HIGH, CHANCE_LOW)

# "How much we know" about a customer: on how many pieces the second part of the discount
# score rests. The place in this list, counted from 1, is the column knowledge_order of the
# tables: high from KNOWN_HIGH_FROM_PIECES pieces in the 52 weeks before the week, medium
# from KNOWN_MEDIUM_FROM_PIECES, and low below.
KNOWLEDGE = ("high", "medium", "low")

# The two views of the look-up page: the customers in the top tenth and the customers with a
# yes, and the products that stand on their lists. The look-up page is private.
LOOK_UP_VIEWS = ("look_up_customers", "look_up_products")
# Everything of the list that is about single customers, in the dataset "marts" and in the
# dataset "ml". No public table, page or log may read one of them: the six tables of totals
# in "reporting" are all that is shown of the list.
NEVER_PUBLIC_IN_MARTS = (
    "features_final_week",
    "fct_final_list",
    "final_list",
    "final_list_products",
    *LOOK_UP_VIEWS,
)
NEVER_PUBLIC_IN_ML = ("final_scores", "final_recommendations")
