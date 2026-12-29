"""The result tables: where they are, and what may be made public.

dbt builds small result tables in the dataset "reporting" (the SQL is in dbt/models/reporting).
Fourteen of them answer the ten business questions of step 1.2, seven belong to the markdown
check of step 1.3, two describe the target and the features of step 2.1, five hold the
comparison of the models of step 2.2, two hold the replay of the live weeks of step 2.3,
four describe the customer groups of step 2B.1, two count how customers moved between the
groups over a year in step 2B.2, four say what the two simple lists of products of
step 4.1 found, seven set the ranked list of step 4.2 next to them, ten hold the
judgement of step 4.3 on the live weeks, three read out the voucher test of step 3.1,
which is another company's data, six test the discount score of step 3.3, and six hold the
totals of the final list of step 5.1. This file names those tables and holds the rules that
a table must pass before a single number of it is printed.

Why rules. This repository and the logs of its GitHub jobs are public, and H&M's rules do not
allow passing the data on. A result table is a table of totals, and totals may be shown. The
rules make sure that it really is one: few rows, no column that names a customer or a product,
no text that looks like an id, and no count of fewer than ten customers. A count of nobody at
all is fine.

One exception, made on purpose in step 4.3. The design asks for a small fixed set of example
customers under neutral labels, with the products that the project would show them by name.
An example is one customer, so a table of examples is no table of totals, and it names
products. Two tables are marked as tables of examples below, and only they may do that. The
rules for them: at most six examples, each under a label like "Customer A", at most twelve
rows for each, and still no column that would name a customer or the number of a product.
docs/decisions.md says how the examples are picked and why this is shown at all.

The same rules are applied twice: when a GitHub job prints the tables (export_answers.py), and
when the printed tables are saved in this repository (collect_answers.py).
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

# The largest result table has one row per week: 105. More rows than this would be a list of
# data, not a table of totals.
MAX_ROWS = 120
# A count of fewer customers than this is too close to a single person. The same number is
# "smallest_group" in dbt/dbt_project.yml, where the SQL leaves such a figure empty.
SMALLEST_GROUP = 10
# Columns with one of these words in their name count people, or the days and weeks on which
# people bought.
COUNTS_OF_PEOPLE = ("customers", "shopping_days", "customer_weeks", "came_back")
# A customer id is a code of 64 characters. Nothing that long and of that kind is a total.
LOOKS_LIKE_AN_ID = re.compile(r"[0-9a-f]{40,}")
# A label names a group, such as "Both channels" or "Garment Upper body".
PLAIN_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 /&:,.\-]{0,59}")
# A column name as dbt writes it.
PLAIN_NAME = re.compile(r"[a-z][a-z0-9_]{0,59}")
# Columns that would name one customer, one product or one home. "product_name" is on the
# list since step 4.3: only a table of examples may have it, and only if it says so itself
# (names_products below).
FORBIDDEN_ENDINGS = ("_id", "_key", "_code")
FORBIDDEN_NAMES = frozenset(
    {"age", "postal_code", "customer", "article", "prod_name", "product_name"}
)
# Step 4.3 shows a few example customers. So many at most, each with a list of so many
# products at most, and each under a label that says nothing about the customer.
MAX_EXAMPLES = 6
PLACES_OF_A_LIST = 12
EXAMPLE_LABEL = re.compile(r"Customer [A-F]")
EXAMPLE_LABEL_COLUMN = "example_label"
# The name of a product, of its type or of its colour, as the retailer wrote it: 1 to 80
# characters, none of them a line break, a tab or another character that cannot be printed.
# The check dbt/tests/product_names_can_be_shown.sql makes sure that every product has such
# names.
PRODUCT_NAME = re.compile(r"[^\x00-\x1f\x7f-\x9f]{1,80}")


class AnswersError(Exception):
    """A result table is missing, damaged, or not safe to make public."""


# The saved copies of the result tables are in folders below this one.
REPORTS = Path("reports")


@dataclass(frozen=True)
class ResultTable:
    """One result table: its name, what it shows, and what names one row."""

    name: str
    title: str
    keys: tuple[str, ...]
    # Which of the ten business questions the table answers. A table of the markdown check
    # answers none of them and has no number here.
    question: int | None = None
    # True for a table about the example customers of step 4.3. It is the one kind of result
    # table that is not a table of totals: a row is about one customer, under a neutral
    # label. check_table has rules of its own for it.
    shows_examples: bool = False
    # The columns that hold words of the product table as the retailer wrote them: the name
    # of a product, what kind of thing it is, and its colour. Only a table of examples may
    # have any.
    names_products: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if self.names_products and not self.shows_examples:
            raise ValueError(f"{self.name}: only a table of examples may name products.")


@dataclass(frozen=True)
class TableSet:
    """Result tables that belong together. Their saved copies share one folder."""

    name: str
    what: str
    tables: tuple[ResultTable, ...]

    @property
    def folder(self) -> Path:
        return REPORTS / self.name


BUSINESS_QUESTIONS = TableSet(
    "business_questions",
    "The answers to the ten business questions",
    (
        ResultTable(
            "kpi_weekly", "Sales week by week, in total and by channel", ("week_start",), 1
        ),
        ResultTable(
            "sales_year_on_year", "The second year next to the first", ("period_order",), 2
        ),
        ResultTable(
            "customers_by_channel_use",
            "Customers by the sales channels they used",
            ("channel_use_order",),
            3,
        ),
        ResultTable(
            "return_rates", "How many customers come back, and how soon", ("within_weeks",), 4
        ),
        ResultTable(
            "spend_by_customer_percentile",
            "Spend by hundredth of the customers, best first",
            ("percentile",),
            5,
        ),
        ResultTable(
            "customers_across_years", "Customers kept, lost and new in year 2", ("group_order",), 6
        ),
        ResultTable("customers_by_age_group", "Customers by age group", ("age_group_order",), 7),
        ResultTable(
            "baskets_by_size", "Shopping days by number of pieces", ("basket_size_order",), 8
        ),
        ResultTable(
            "baskets_by_channel", "Shopping days by sales channel", ("channel_use_order",), 8
        ),
        ResultTable(
            "baskets_by_channel_and_size",
            "Shopping days by sales channel and number of pieces",
            ("channel_use_order", "basket_size_order"),
            8,
        ),
        ResultTable("sales_by_index_group", "Sales by index group", ("index_group_name",), 9),
        ResultTable("sales_by_product_group", "Sales by product group", ("product_group_name",), 9),
        ResultTable(
            "sales_by_index_and_product_group",
            "Sales by index group and product group",
            ("index_group_name", "product_group_name"),
            9,
        ),
        ResultTable(
            "range_newness_weekly", "How new the range is, week by week", ("week_start",), 10
        ),
    ),
)

# Step 1.3 asks whether a reduced price can be told from a regular one. Every count in these
# tables is a count of pieces, of products or of days on which a product was sold. None of
# them counts customers.
MARKDOWN_CHECK = TableSet(
    "markdown_check",
    "The tables of the markdown check",
    (
        ResultTable(
            "markdown_price_levels",
            "Products by the number of different prices they were sold at",
            ("price_levels_order",),
        ),
        ResultTable(
            "markdown_depth",
            "Pieces by the price paid, as a percentage of the regular price",
            ("percent_of_regular_price",),
        ),
        ResultTable(
            "markdown_methods",
            "Pieces by three ways of asking whether they were reduced",
            ("reduced_by_top_tenth", "reduced_by_highest_price", "reduced_by_early_price"),
        ),
        ResultTable(
            "markdown_same_day",
            "One product on one day in one channel: do its buyers pay the same price?",
            ("day_size_order",),
        ),
        ResultTable(
            "markdown_by_weeks_on_sale",
            "Reduced pieces by the weeks a product has been on sale",
            ("weeks_on_sale",),
        ),
        ResultTable("markdown_weekly", "Reduced pieces week by week", ("week_start",)),
        ResultTable("markdown_by_channel", "Reduced pieces by sales channel", ("sales_channel",)),
    ),
)

# Step 2.1 says what the model of stage 2 predicts: whether a customer buys in the next week.
# These two tables count how many customers are scored in a week and how many of them buy,
# and give a first look at three features. They count customers, and customers in a week.
TARGET_AND_FEATURES = TableSet(
    "target_and_features",
    "The target of stage 2 and a first look at the features",
    (
        ResultTable(
            "target_weekly",
            "Scored customers week by week, and how many of them bought",
            ("week_start",),
        ),
        ResultTable(
            "target_by_feature_band",
            "Who bought in the following week, by groups of three features",
            ("feature_order", "band_order"),
        ),
    ),
)

# Step 2.2 compares many models on the question "who buys in the next week?" and then tries
# the best one against a simple rule. These five tables hold the comparison, the best model,
# the buyers that it and the rule found in the judging weeks, and what the model leans on.
# They count customers in a week, and they name models and inputs, never a customer.
MODEL_COMPARISON = TableSet(
    "model_comparison",
    "The comparison of the models, and the best one against a simple rule",
    (
        ResultTable(
            "propensity_contest",
            "The models, blends and simple rules on the selection weeks",
            ("candidate_order",),
        ),
        ResultTable(
            "propensity_model",
            "The best model, and the weeks it had learned from",
            ("model",),
        ),
        ResultTable(
            "propensity_lift_weekly",
            "Buyers found in the top tenth, judging week by judging week",
            ("week_start",),
        ),
        ResultTable(
            "propensity_lift",
            "Buyers found when more or fewer customers are reached",
            ("top_percent",),
        ),
        ResultTable(
            "propensity_feature_importance",
            "What the best model leans on",
            ("input_order",),
        ),
    ),
)

# Step 2.3 replays the 12 live weeks, which nothing had looked at before: the best model of
# step 2.2 gives its scores first, and only then is it read who bought. These two tables hold
# the buyers that the model and the simple rules found week by week, what the model expected,
# what its top tenth bought, and what the model had learned from. They count customers in a
# week, and they name a model, never a customer.
REPLAY = TableSet(
    "replay",
    "The replay of the live weeks",
    (
        ResultTable(
            "replay_weekly",
            "Buyers found in the top tenth, live week by live week",
            ("week_start",),
        ),
        ResultTable(
            "replay_model",
            "The model of the replay, and the weeks it had learned from",
            ("model",),
        ),
    ),
)

# Step 2B.1 sorts every customer into one of eight groups by plain rules, such as "Frequent"
# or "Slipping away", and describes each group: how large it is and what it is worth, who is
# in it, what it buys, what it did afterwards and what the model of stage 2 thinks of it.
# These four tables count customers in a group, and they name groups, never a customer.
CUSTOMER_GROUPS = TableSet(
    "customer_groups",
    "The customer groups and a profile of each",
    (
        ResultTable(
            "customer_groups",
            "The customer groups: how large, what they bought, what they did next",
            ("group_order",),
        ),
        ResultTable(
            "customer_groups_by_age_group",
            "The customer groups by age group",
            ("group_order", "age_group_order"),
        ),
        ResultTable(
            "customer_groups_by_index_group",
            "What each customer group buys, by index group",
            ("group_order", "index_group_name"),
        ),
        ResultTable(
            "customer_groups_and_the_model",
            "The customer groups and the scores of the model, in the first live week",
            ("group_order",),
        ),
    ),
)

# Step 2B.2 sorts every customer into a group on two days that lie a year apart, and counts
# how many went from each group to each group. These two tables hold the moves and what each
# group of the earlier day did in the year that followed. They count customers in a group or
# in a pair of groups, and they name groups, never a customer.
CUSTOMER_MOVES = TableSet(
    "customer_moves",
    "How customers move between the groups over a year",
    (
        ResultTable(
            "customer_moves",
            "Customers by their group on the earlier day and on the later day",
            ("earlier_group_order", "later_group_order"),
        ),
        ResultTable(
            "customer_moves_by_earlier_group",
            "The groups of the earlier day: what they did in the year that followed",
            ("earlier_group_order",),
        ),
    ),
)

# Step 4.1 makes two simple lists of twelve products for a customer and a week, the
# best-sellers and "Buy again", and tries them on the customers who bought in each of 40
# weeks. These four tables hold what the lists found: week by week, over all weeks together,
# by how much is known of the buyer, and by the place on the list. They count customers in a
# week and name a list, never a customer and never a product.
SIMPLE_LISTS = TableSet(
    "simple_lists",
    "Two simple lists of products: best-sellers and buy again",
    (
        ResultTable(
            "simple_lists",
            "The two simple lists over all weeks together, and the list to beat",
            ("list_order",),
        ),
        ResultTable(
            "simple_lists_weekly",
            "What the two simple lists found, week by week",
            ("week_start", "list_order"),
        ),
        ResultTable(
            "simple_lists_by_own_products",
            "The two simple lists by how many own products stand on a buyer's list",
            ("list_order", "own_products_on_the_list"),
        ),
        ResultTable(
            "simple_lists_by_place",
            "The two simple lists by the place on the list",
            ("list_order", "place"),
        ),
    ),
)

# Step 4.2 makes a third list, the ranked list: products from three sources, put in order
# by a model. These seven tables set it next to the two simple lists on the buyers of the
# 12 judging weeks: over all weeks together, week by week, by how much is known of the
# buyer and by the place on the list. Three more say what the ranked list is made of, what
# the model leans on and what it had learned from. They count customers in a week and name
# a list, a source or an input of the model, never a customer and never a product.
RANKED_LISTS = TableSet(
    "ranked_lists",
    "The ranked list: products from three sources, put in order by a model",
    (
        ResultTable(
            "ranked_lists",
            "The three lists over the judging weeks together",
            ("list_order",),
        ),
        ResultTable(
            "ranked_lists_weekly",
            "What the three lists found, week by week",
            ("week_start", "list_order"),
        ),
        ResultTable(
            "ranked_lists_by_own_products",
            "The three lists by how many own products stand on a buyer's list",
            ("list_order", "own_products_on_the_list"),
        ),
        ResultTable(
            "ranked_lists_by_place",
            "The three lists by the place on the list",
            ("list_order", "place"),
        ),
        ResultTable(
            "ranked_lists_by_source",
            "What the ranked list is made of, by source and place",
            ("source_order", "place"),
        ),
        ResultTable(
            "ranked_lists_inputs",
            "What the model of the ranked list is told, and how much it uses it",
            ("input_order",),
        ),
        ResultTable(
            "ranked_lists_model",
            "The model of the ranked list, and what it had learned from",
            ("model",),
        ),
    ),
)

# Step 4.3 is the judgement of stage 4: the three lists are made for the buyers of the 12
# live weeks, on which no list was tried before. Eight tables hold what the lists found:
# over all weeks together, week by week, by how much is known of the buyer, by customer
# group and by the place on the list, and what the ranked list is made of, what its model
# leans on and what it had learned from. Those eight count customers in a week and name a
# list, a source, a group or an input of the model, never a customer and never a product.
#
# The last two are the tables of the example customers, the one exception to "totals only"
# (the top of this file explains it). customer_examples has one row for each example, and
# customer_example_lists the twelve products of their ranked list, by name.
JUDGED_LISTS = TableSet(
    "judged_lists",
    "The judgement: the three lists on the live weeks, and example customers",
    (
        ResultTable(
            "judged_lists",
            "The three lists over the live weeks together",
            ("list_order",),
        ),
        ResultTable(
            "judged_lists_weekly",
            "What the three lists found in the live weeks, week by week",
            ("week_start", "list_order"),
        ),
        ResultTable(
            "judged_lists_by_own_products",
            "The three lists in the live weeks by how many own products stand on a buyer's list",
            ("list_order", "own_products_on_the_list"),
        ),
        ResultTable(
            "judged_lists_by_group",
            "The three lists in the live weeks by customer group",
            ("list_order", "group_order"),
        ),
        ResultTable(
            "judged_lists_by_place",
            "The three lists in the live weeks by the place on the list",
            ("list_order", "place"),
        ),
        ResultTable(
            "judged_lists_by_source",
            "What the ranked lists of the live weeks are made of, by source and place",
            ("source_order", "place"),
        ),
        ResultTable(
            "judged_lists_inputs",
            "What the model behind the lists of the live weeks is told, and how much it uses it",
            ("input_order",),
        ),
        ResultTable(
            "judged_lists_model",
            "The model behind the lists of the live weeks, and what it had learned from",
            ("model",),
        ),
        ResultTable(
            "customer_examples",
            "The example customers, under neutral labels",
            ("example_order",),
            shows_examples=True,
        ),
        ResultTable(
            "customer_example_lists",
            "The ranked lists of the example customers, with the products by name",
            ("example_order", "place"),
            shows_examples=True,
            names_products=("product_name", "product_type", "colour"),
        ),
    ),
)

# Step 3.1 reads out the voucher test: results that the online shop Lazada published with
# the research paper DESCN (KDD 2022). It is not H&M's data, and no table joins the two.
# Three tables hold the read-out: the customers of each group and how many responded, what
# the voucher changed, and how alike the two groups are in each of the 83 facts that the
# files hold about a customer. They count customers in a group and name a group or a fact
# by its column in the file, never a customer.
VOUCHER_TEST = TableSet(
    "voucher_test",
    "The voucher test: what the vouchers did",
    (
        ResultTable(
            "discount_readout",
            "The voucher test group by group: customers, and how many responded",
            ("part_order", "group_order"),
        ),
        ResultTable(
            "discount_effect",
            "What the voucher changed, in the random part and in the targeted part",
            ("part_order",),
        ),
        ResultTable(
            "discount_balance",
            "How alike the two groups of the random part are, fact by fact",
            ("fact_order",),
        ),
    ),
)

# Step 3.3 gives every scored customer of a live week a discount score and an answer, yes
# or no, from what was known before the week, and tests the answers against what happened
# in the week. Six tables hold the test: the two pass lines, the 12 weeks together, week by
# week, by band of the score, by customer group and by note. They count customers in a week
# and name a pass line, a band, a group or a note, never a customer.
DISCOUNT_SCORE = TableSet(
    "discount_score",
    "The discount score for H&M's customers, and its test",
    (
        ResultTable(
            "discount_score_lines",
            "The two pass lines of the test, and in how many weeks each holds",
            ("line_order",),
        ),
        ResultTable(
            "discount_score",
            "The answers of the discount score over the live weeks together",
            ("who_order",),
        ),
        ResultTable(
            "discount_score_weekly",
            "The test of the discount score, week by week",
            ("week_start",),
        ),
        ResultTable(
            "discount_score_by_band",
            "The scored customers of the live weeks by band of the discount score",
            ("band_order",),
        ),
        ResultTable(
            "discount_score_by_group",
            "The answers of the discount score by customer group, in the first live week",
            ("group_order",),
        ),
        ResultTable(
            "discount_score_by_note",
            "How many scored customers get each note, week by week",
            ("week_start", "note_order"),
        ),
    ),
)

# Step 5.1 makes the final list: one row for each customer for the week after the data
# ends, with the order of the purchase model, the discount score with its yes or no, a
# note and 12 products. The list itself is about single customers and is never printed.
# These six tables are its totals: the list in a few numbers, the customers by group, by
# note and by how much is known about them, what the lists of products are made of, and one
# row about the two models. They count customers and name a group, a note, a level or a
# source, never a customer and never a product.
FINAL_LIST = TableSet(
    "final_list",
    "The final list: the customers of the week after the data ends, in totals",
    (
        ResultTable(
            "final_list_totals",
            "The final list in a few numbers",
            ("week_start",),
        ),
        ResultTable(
            "final_list_by_group",
            "The customers of the final list by customer group",
            ("group_order",),
        ),
        ResultTable(
            "final_list_by_note",
            "How many customers of the final list get each note",
            ("note_order",),
        ),
        ResultTable(
            "final_list_by_knowledge",
            "The customers of the final list by how much is known about them",
            ("knowledge_order",),
        ),
        ResultTable(
            "final_list_by_source",
            "What the lists of products of the final list are made of, by source and place",
            ("source_order", "place"),
        ),
        ResultTable(
            "final_list_models",
            "The two models behind the final list, and what they learned from",
            ("week_start",),
        ),
    ),
)

# Step 3.2 learns a yes or no rule for vouchers on the voucher test, which is another
# company's data, and judges it on the same test, each customer by models that did not see
# them. Six tables hold the result: what a voucher did for the customers with a yes and
# with a no, the figures behind the check, the customers tenth by tenth, the run of the job,
# and two second looks at what step 3.1 left open. They count customers in a group and name
# an order, an answer or a tenth, never a customer.
VOUCHER_RULE = TableSet(
    "voucher_rule",
    "The voucher test: a yes or no rule for vouchers",
    (
        ResultTable(
            "voucher_rule",
            "What a voucher did for the customers with a yes and with a no",
            ("rule_order", "answer_order"),
        ),
        ResultTable(
            "voucher_rule_check",
            "The figures behind the check of the rule, and what the rule saves and keeps",
            ("rule_order",),
        ),
        ResultTable(
            "voucher_rule_by_tenth",
            "The customers of the test tenth by tenth, for another line between yes and no",
            ("rule_order", "tenth"),
        ),
        ResultTable(
            "voucher_rule_model",
            "The run of the job that learned the rule",
            ("part_order",),
        ),
        ResultTable(
            "voucher_same_facts",
            "How many customers of the test are written alike in all 83 facts",
            ("part_order",),
        ),
        ResultTable(
            "voucher_effect_within_facts",
            "The effect of the voucher among customers who are alike in three facts",
            ("part_order",),
        ),
    ),
)

TABLE_SETS: tuple[TableSet, ...] = (
    BUSINESS_QUESTIONS,
    MARKDOWN_CHECK,
    TARGET_AND_FEATURES,
    MODEL_COMPARISON,
    REPLAY,
    CUSTOMER_GROUPS,
    CUSTOMER_MOVES,
    SIMPLE_LISTS,
    RANKED_LISTS,
    JUDGED_LISTS,
    VOUCHER_TEST,
    DISCOUNT_SCORE,
    FINAL_LIST,
    VOUCHER_RULE,
)
# Every result table, in the order in which the job prints them.
RESULT_TABLES: tuple[ResultTable, ...] = tuple(
    table for table_set in TABLE_SETS for table in table_set.tables
)

# One table as it is read: the names of its columns, and its rows.
Columns = list[str]
Rows = list[tuple]


def check_table(table: ResultTable, names: Columns, rows: Rows, smallest_group: int) -> None:
    """Stop with an AnswersError unless the table may be shown.

    A result table has to be a table of totals. A table of the example customers of
    step 4.3 has to be what it says: a few examples under neutral labels.
    """

    def stop(reason: str) -> AnswersError:
        return AnswersError(f"{table.name}: {reason} It is not printed.")

    if not rows:
        raise stop("the table is empty.")
    if len(rows) > MAX_ROWS:
        raise stop(f"more than {MAX_ROWS} rows. That is a list of data, not a table of totals.")
    for name in names:
        if not PLAIN_NAME.fullmatch(name):
            raise stop("a column has a name in an unusual form.")
        # A table of examples may have a column with the names of products, if it says so
        # itself. Nothing else is let through: no id, no key and no code, not even there.
        names_a_product = name in table.names_products
        if name.endswith(FORBIDDEN_ENDINGS) or (name in FORBIDDEN_NAMES and not names_a_product):
            raise stop(f"the column {name} would name a single customer or product.")
    missing = [key for key in table.keys if key not in names]
    if missing:
        raise stop(f"the column {missing[0]} is missing.")
    if table.shows_examples:
        if EXAMPLE_LABEL_COLUMN not in names:
            raise stop(f"a table of examples needs the column {EXAMPLE_LABEL_COLUMN}.")
        place = names.index(EXAMPLE_LABEL_COLUMN)
        labels = {row[place] for row in rows if len(row) == len(names)}
        if len(labels) > MAX_EXAMPLES:
            raise stop(f"more than {MAX_EXAMPLES} example customers.")
        if len(rows) > MAX_EXAMPLES * PLACES_OF_A_LIST:
            raise stop("more rows than the lists of the example customers can have.")

    key_places = [names.index(key) for key in table.keys]
    seen = set()
    for row in rows:
        if len(row) != len(names):
            raise stop("a row does not have one value for each column.")
        key = tuple(row[place] for place in key_places)
        if None in key or key in seen:
            raise stop("two rows have the same key, or a key is empty.")
        seen.add(key)
        for name, value in zip(names, row, strict=True):
            if table.shows_examples and name == EXAMPLE_LABEL_COLUMN:
                if not isinstance(value, str) or not EXAMPLE_LABEL.fullmatch(value):
                    raise stop("an example customer has a label that is not a neutral one.")
                continue
            if name in table.names_products:
                if value is None:
                    continue
                if (
                    not isinstance(value, str)
                    or LOOKS_LIKE_AN_ID.search(value)
                    or not PRODUCT_NAME.fullmatch(value)
                    or value != value.strip()
                ):
                    raise stop(f"the column {name} holds a name that cannot be shown.")
                continue
            # bool comes first: Python counts True and False as whole numbers too.
            if value is None or isinstance(value, bool | date):
                continue
            if isinstance(value, int):
                counts_people = any(word in name for word in COUNTS_OF_PEOPLE)
                if counts_people and 0 < value < smallest_group:
                    raise stop(f"a row counts fewer than {smallest_group} customers.")
            elif isinstance(value, float):
                if not math.isfinite(value):
                    raise stop(f"the column {name} holds a number that is not finite.")
            elif isinstance(value, str):
                if LOOKS_LIKE_AN_ID.search(value) or not PLAIN_LABEL.fullmatch(value):
                    raise stop(f"the column {name} holds text that is not a plain label.")
            else:
                raise stop(f"the column {name} holds a kind of value this job does not know.")


def in_order(table: ResultTable, names: Columns, rows: Rows) -> Rows:
    """The rows sorted by the table's key, so that the same table always prints the same."""
    key_places = [names.index(key) for key in table.keys]
    return sorted(rows, key=lambda row: tuple(row[place] for place in key_places))


def cell_as_text(value: object) -> str:
    """One value as it is written into a CSV file. cell_from_text reads it back."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        # repr writes as many digits as it takes to get exactly the same number back.
        return repr(value)
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def cell_from_text(text: str) -> object:
    """The value that cell_as_text wrote: nothing, yes or no, a number, a day or a label."""
    if text == "":
        return None
    if text in ("true", "false"):
        return text == "true"
    if re.fullmatch(r"-?[0-9]+", text):
        return int(text)
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return date.fromisoformat(text)
    try:
        return float(text)
    except ValueError:
        return text


def as_csv(names: Columns, rows: Rows) -> str:
    """The table as CSV text: a line of column names, then one line per row."""
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(names)
    writer.writerows([cell_as_text(value) for value in row] for row in rows)
    return text.getvalue()


def from_csv(text: str, kept_as_text: tuple[str, ...] = ()) -> tuple[Columns, Rows]:
    """The column names and rows that as_csv wrote.

    kept_as_text names the columns whose cells are read as the text they are. The name of a
    product can look like a number or a day, such as "1984", and it is still a name. An
    empty cell is nothing at all in every column.
    """
    lines = list(csv.reader(io.StringIO(text)))
    if not lines:
        raise AnswersError("A table has no line of column names.")
    names = lines[0]
    as_text = [name in kept_as_text for name in names]

    def cell(place: int, text_of_cell: str) -> object:
        if place < len(as_text) and as_text[place]:
            return text_of_cell if text_of_cell != "" else None
        return cell_from_text(text_of_cell)

    rows = [tuple(cell(place, one) for place, one in enumerate(line)) for line in lines[1:]]
    return names, rows


def fingerprint(text: str) -> str:
    """A short code worked out from the text. One changed character gives another code.

    It is the first half of a SHA-256 hash. Half is plenty to notice a damaged copy, and it
    cannot be mistaken for a customer id, which is as long as a whole hash.
    """
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]
