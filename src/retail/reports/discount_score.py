"""The discount score of step 3.3: its settings, its rules in plain words, and its test.

The third question of the project is: who really needs a discount? H&M's data cannot answer
it fully. It holds purchases only, and it never says who was offered a discount, so nobody
can read from it what a discount changed. What it can say about a customer on the first
morning of a week is two things, and the score is built from them:

    part 1   how unlikely the customer is to buy in the week on their own
    part 2   how much of what the customer bought was bought at a reduced price

The discount score is part 1 times part 2, divided by 100 and rounded down. It is high only
if both parts are high. The answer is yes ("give a discount") from a score of 50 on and no
("no discount needed") below it. It is never a percentage and never an amount.

The owner approved this design on 28 Dec 2026. Two things about it are said wherever the
score is shown. It is not the chance that a discount works: it is a way to sort customers
by two things that are known. And "reduced" is a guess: the markdown check of step 1.3
asked whether a reduced price can be read from the prices, and the answer was no. The owner
allowed the label here as an exception.

dbt does the counting. Two tables in marts hold the two parts of every scored customer of a
live week and what the buyers of the week paid, and six small result tables hold the totals
(dbt/models/reporting, the tables whose names start with "discount_score"). This file holds
what the page and the tests need to know: the settings, the names, each rule in plain words,
and the test with its two pass lines.

The rules and the test were written down before any score was worked out from the real
data: they were in this file and in docs/decisions.md before the tables were built from the
full data for the first time. That order matters. Somebody who sees the numbers first can
always pick the line that passes.

One thing was foreseeable, and no order of work can change that. A yes needs a high part 1,
and part 1 is the order of the purchase model, which was judged on the same weeks in
step 2.3. So the first pass line could hardly fail. It makes sure that the score was put
together as designed. The second line is the one that could go either way.
"""

from __future__ import annotations

from dataclasses import dataclass

from retail.reports.markdown_check import REDUCED_AT_MOST_PERCENT, REGULAR_PRICE_TOP_PERCENT

__all__ = ["REDUCED_AT_MOST_PERCENT", "REGULAR_PRICE_TOP_PERCENT"]

# The score is tested on the 12 live weeks, 1 Jul to 22 Sep 2020.
LIVE_WEEKS = 12
# Both parts look back over the 52 weeks before the week, as the features of stage 2 do.
LOOKS_BACK_WEEKS = 52
# Part 2 pulls a customer towards the average: the customer counts as somebody who bought
# this many pieces more, at the share of all scored customers of the week.
PULL_PIECES = 10
# The answer is yes from this score on. The owner can move the line, before a result is
# known.
YES_FROM_SCORE = 50
# A part counts as high from this value on. The notes use it, and so do the words for the
# chance of buying.
PART_IS_HIGH_FROM = 50
# A pass line has to hold in at least so many of the 12 single weeks. The same line as in
# steps 2.2, 2.3, 4.2 and 4.3.
WEEKS_NEEDED = 10
# "Steady" looks a yes customer up again so many weeks later.
STEADY_WEEKS_LATER = 4
# The scores are shown in bands of so many points: "0 to 9", "10 to 19", and so on.
BAND_WIDTH = 10

# "How much we know" about a customer, for the final list of step 5.1: high from this many
# pieces in the 52 weeks before the week, medium from this many, and low below. No table of
# this step uses the two numbers. They are part of the design that the owner approved, so
# they are written down here with the other settings.
KNOWN_HIGH_FROM_PIECES = 10
KNOWN_MEDIUM_FROM_PIECES = 4

# The two answers, in the words of the project.
ANSWER_YES = "give a discount"
ANSWER_NO = "no discount needed"

# The two pass lines of the test, in the order of the table discount_score_lines.
BOUGHT_ANYWAY = "Bought anyway"
REDUCED_SHARE_LATER = "Reduced share later"
LINES = (BOUGHT_ANYWAY, REDUCED_SHARE_LATER)

# The four groups of customer-weeks that the table discount_score sets side by side. The
# place in this list, counted from 1, is the column who_order.
ALL_SCORED = "All scored customers"
YES_BY_THE_SCORE = "Yes by the score"
NO_BY_THE_SCORE = "No by the score"
YES_BY_PART_2_ALONE = "Yes by part 2 alone"
WHO = (ALL_SCORED, YES_BY_THE_SCORE, NO_BY_THE_SCORE, YES_BY_PART_2_ALONE)

# The four notes. A note is a hint for the marketing team, in words. The place in these
# lists, counted from 1, is the column note_order. A result table may hold only short, plain
# labels, so a table has the short name and the page and the dashboard have the sentence.
# "Their 12 products" is the ranked list of stage 4.
NOTES = (
    "Give the discount with their 12 products",
    "Show their 12 products as a combo",
    "Show their 12 products",
    "Show something new",
)
NOTE_SENTENCES = (
    "Give the discount together with their 12 products.",
    "Show their 12 products as a combo. Idea to test: a combo price.",
    "Show their 12 products.",
    "Show something new. Price may not be the reason.",
)
# Who gets each note, by the first rule that fits. A customer with the second note can stand
# anywhere in the order of the model, as long as their score stays below the line of a yes:
# so the sentence does not call them a likely buyer. Mended with step 5.1, to the words that
# the page of step 3.3 had used from the start (docs/decisions.md, "Step 5.1").
NOTE_RULES = (
    "The answer is yes.",
    f"The answer is no, and part 2 is {PART_IS_HIGH_FROM} or more: the customer bought much "
    "at reduced prices, and is too likely to buy for a yes.",
    f"The answer is no, and both parts are below {PART_IS_HIGH_FROM}: the customer is among "
    "the likelier buyers, and bought little at reduced prices.",
    f"The answer is no, part 2 is below {PART_IS_HIGH_FROM} and part 1 is "
    f"{PART_IS_HIGH_FROM} or more: the customer is among the less likely buyers, and bought "
    "little at reduced prices.",
)

# Each rule of the score and of its test in plain words. "The week" is the week a score is
# for, from Wednesday to Tuesday. Its first day is the cut-off date: a score uses only what
# was known before it.
RULES = {
    "Who gets a score": (
        "Every customer who has a score of the purchase model for the week: a customer who "
        f"bought in the {LOOKS_BACK_WEEKS} weeks before it. The scores of the model are "
        f"those that the replay of step 2.3 wrote for the {LIVE_WEEKS} live weeks, 1 Jul to "
        "22 Sep 2020. No model is trained in this step."
    ),
    "Part 1, unlikely to buy on their own": (
        "A whole number from 0 to 100. The scored customers of the week stand in the order "
        "of the purchase model, the most likely buyer first. Part 1 is 100 times the number "
        "of customers who stand above this one, divided by the number of all other scored "
        "customers of the week, rounded down. The most likely buyer has 0. Customers with "
        "the same score of the model have the same part 1."
    ),
    "The regular price, and what reduced means": (
        "The regular price of a product for a week is found from the pieces of the product "
        "that were sold before the first day of the week, in the way that step 1.3 calls "
        f'"top tenth": the highest price that at least {REGULAR_PRICE_TOP_PERCENT} percent '
        "of those pieces reached. A piece is reduced if its price is "
        f"{REDUCED_AT_MOST_PERCENT} percent of that regular price or less, compared as a "
        "whole percentage, as in step 1.3. A product has no regular price for the week in "
        "which it is first sold."
    ),
    "Part 2, buys at reduced prices": (
        "A whole number from 0 to 100, from the pieces that the customer bought in the "
        f"{LOOKS_BACK_WEEKS} weeks before the week: 100 times (reduced pieces + "
        f"{PULL_PIECES} times the average share), divided by (pieces + {PULL_PIECES}), "
        "rounded down. The average share is the reduced pieces of all scored customers of "
        f"the week, divided by all their pieces. The {PULL_PIECES} pulls a customer with "
        "few pieces towards the average: one reduced piece out of one says little."
    ),
    "The score and the answer": (
        "The discount score is part 1 times part 2, divided by 100 and rounded down: a "
        f'whole number from 0 to 100. The answer is yes, "{ANSWER_YES}", from a score of '
        f'{YES_FROM_SCORE} on, and no, "{ANSWER_NO}", below it. It is never a percentage '
        "and never an amount."
    ),
    "The notes": (
        "Every scored customer gets one of four notes for the marketing team, by the first "
        "rule that fits: the answer is yes, or the answer is no and part 2 is "
        f"{PART_IS_HIGH_FROM} or more, or both parts are below {PART_IS_HIGH_FROM}, or "
        f"part 2 is below {PART_IS_HIGH_FROM} and part 1 is {PART_IS_HIGH_FROM} or more."
    ),
    "The weeks of the test": (
        f"The {LIVE_WEEKS} live weeks, 1 Jul to 22 Sep 2020. Every scored customer gets "
        "their answer for a week from what was known before its first day. Only then is it "
        "read what happened in the week."
    ),
    "What happened in a week": (
        "Who bought in the week, and what the buyers paid: the pieces of products that had "
        "a regular price on the first day of the week, and how many of them were reduced "
        "by that same regular price. A piece of a product that is first sold in the week "
        "is left out."
    ),
    "The first pass line, bought anyway": (
        "A discount for a customer who buys anyway is given away. In a week the line holds "
        "if a smaller share of the yes customers bought in the week than of all scored "
        f"customers. It has to hold in at least {WEEKS_NEEDED} of the {LIVE_WEEKS} weeks."
    ),
    "The second pass line, reduced share later": (
        "When they buy, do the yes customers buy more at reduced prices? In a week the "
        "line holds if the yes customers bought a larger share of their pieces at a reduced "
        "price than the scored customers whose answer is no. It has to hold in at least "
        f"{WEEKS_NEEDED} of the {LIVE_WEEKS} weeks."
    ),
    "Against a simple rule": (
        'Shown without a pass line. "Part 2 alone" needs no model: in each week it takes '
        "as many customers as the score gives a yes, those with the highest part 2. "
        "Between customers with the same part 2, the one who bought more pieces in the "
        f"{LOOKS_BACK_WEEKS} weeks comes first, and then the one with the lower customer "
        "number. Both measures of the test are shown for these customers as well."
    ),
    "Steady": (
        "Shown without a pass line. Of the yes customers of a week, how many are still a "
        f"yes {STEADY_WEEKS_LATER} weeks later, how many have a no then, and how many have "
        "no score any more. It is counted for the weeks whose later week is a live week as "
        "well."
    ),
}

# The test of the step: does the score do what it was built to do? Both pass lines have to
# hold.
PASSES = "The discount score passes its test"
DOES_NOT_PASS = "The discount score does not pass its test"

Row = dict[str, object]
Tables = dict[str, list[Row]]


class ScoreError(Exception):
    """A table of the discount score does not have the form that the test needs."""


def bought_anyway_holds_in(week: Row) -> bool | None:
    """Whether the first pass line holds in one week of discount_score_weekly.

    Nothing at all if a count that the line needs is not shown. The two shares are compared
    with whole numbers, by multiplying crosswise.
    """
    scored = week["scored_customers"]
    scored_buyers = week["scored_customers_who_bought"]
    yes = week["yes_customers"]
    yes_buyers = week["yes_customers_who_bought"]
    if scored is None or scored_buyers is None or yes is None or yes_buyers is None:
        return None
    return yes > 0 and yes_buyers * scored < scored_buyers * yes


def reduced_share_later_holds_in(week: Row) -> bool | None:
    """Whether the second pass line holds in one week of discount_score_weekly.

    Nothing at all if a count that the line needs is not shown. The line does not hold in a
    week in which one of the two groups bought no piece that could be compared.
    """
    yes_pieces = week["yes_pieces"]
    yes_reduced = week["yes_reduced_pieces"]
    no_pieces = week["no_pieces"]
    no_reduced = week["no_reduced_pieces"]
    if yes_pieces is None or yes_reduced is None or no_pieces is None or no_reduced is None:
        return None
    return yes_pieces > 0 and no_pieces > 0 and yes_reduced * no_pieces > no_reduced * yes_pieces


@dataclass(frozen=True)
class PassLine:
    """One pass line of the test: in how many weeks it holds."""

    name: str
    # How many weeks the score was tested on.
    weeks: int
    # In how many of them the line holds, and in how many it cannot be judged because a
    # count it needs is not shown. A week that cannot be judged does not count as held.
    weeks_that_hold: int
    weeks_not_judged: int

    @property
    def holds(self) -> bool:
        return self.weeks_that_hold >= WEEKS_NEEDED


@dataclass(frozen=True)
class ScoreCheck:
    """The test of step 3.3: the two pass lines, and whether the score passes."""

    bought_anyway: PassLine
    reduced_share_later: PassLine

    @property
    def lines(self) -> tuple[PassLine, PassLine]:
        return (self.bought_anyway, self.reduced_share_later)

    @property
    def passes(self) -> bool:
        return self.bought_anyway.holds and self.reduced_share_later.holds

    @property
    def verdict(self) -> str:
        return PASSES if self.passes else DOES_NOT_PASS


def the_check(tables: Tables) -> ScoreCheck:
    """Whether the discount score passes its test, worked out from the single weeks."""
    weeks = tables["discount_score_weekly"]
    if len(weeks) != LIVE_WEEKS:
        raise ScoreError(f"The weekly table does not have exactly {LIVE_WEEKS} weeks.")

    def line(name: str, holds_in) -> PassLine:
        answers = [holds_in(week) for week in weeks]
        return PassLine(
            name=name,
            weeks=len(weeks),
            weeks_that_hold=sum(1 for answer in answers if answer is True),
            weeks_not_judged=sum(1 for answer in answers if answer is None),
        )

    return ScoreCheck(
        bought_anyway=line(BOUGHT_ANYWAY, bought_anyway_holds_in),
        reduced_share_later=line(REDUCED_SHARE_LATER, reduced_share_later_holds_in),
    )
