"""Write the one-page design of the test a retailer should run (step 3.3, second half).

    uv run python -m retail.reports.retailer_test_page

The page is docs/retailer_test.md. It is a design on paper. The project runs no test: it has
no customers, it offers no discount, and it sends nothing to anybody. The page says what a
retailer with customers of its own would have to do to learn what H&M's published data
cannot say: what a discount changes.

The page brings no result from data. Its figures are of two kinds.

- Figures that earlier pages show: how many customers of the final list have a yes, how
  often customers with a yes and with a no bought in their week over the 12 live weeks, and
  what the voucher test of another shop found. They are read from the saved result tables.
- Arithmetic on those figures: how small a rise in the share of buyers a test of this size
  could find. The functions below work that out, and tests/test_retailer_test_page.py tries
  them on made-up draws.

A sentence that leans on the verdict of an earlier step is guarded: the page refuses to be
written when the saved tables no longer support it. The page also refuses to grow past one
page. docs/decisions.md, "Step 3.3, second half", has every choice of the design.
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from math import log, sqrt
from pathlib import Path
from statistics import NormalDist

from retail.reports import discount_score, voucher_readout, voucher_rule
from retail.reports.answers import (
    DISCOUNT_SCORE,
    FINAL_LIST,
    VOUCHER_RULE,
    VOUCHER_TEST,
    AnswersError,
)
from retail.reports.collect_answers import saved_answers
from retail.reports.findings import (
    FindingsError,
    bullets,
    decimal,
    holds,
    share,
    table,
    whole,
    wrap,
)
from retail.reports.voucher_page import PAPER, is_cautioned

Tables = dict[str, list[dict[str, object]]]

PAGE = Path("docs/retailer_test.md")

# The sets of saved tables that the page reads: the final list, the test of the discount
# score, and the two steps on the voucher test of another shop.
TABLE_SETS_OF_THE_PAGE = (FINAL_LIST, DISCOUNT_SCORE, VOUCHER_TEST, VOUCHER_RULE)

# ----------------------------------------------------------------------------------------
# The design. Each of these is a choice, and docs/decisions.md says why it was made.
# ----------------------------------------------------------------------------------------

# Chance decides inside each answer. One in so many customers is offered the discount, and
# the others are held back: they get no offer, and the offered are compared with them.
YES_OFFERED_ONE_IN = 2
NO_OFFERED_ONE_IN = 10

# A range holds the true figure with this much confidence, in percent, as in steps 3.1 and
# 3.2. The number that belongs to it comes from the code of step 3.1.
CONFIDENCE = voucher_readout.CONFIDENCE
Z_OF_THE_RANGE = voucher_readout.Z_OF_95_PERCENT

# "The test would find a rise" means: in four of five such tests the whole range lies above
# zero. Four of five is the usual choice when a test is planned.
FOUND_IN = (4, 5)
CHANCE_OF_FINDING = FOUND_IN[0] / FOUND_IN[1]

# Next to the week of the test, the purchases of this many weeks after it are shown: an
# offer can also just move a purchase forward.
WEEKS_AFTER = 4

# The arithmetic also says what more customers would buy: this many times as many.
TIMES_AS_MANY = 4

# One page. The design asks for one page, and here that is at most this many words that
# show, the table included. The page refuses to be written when it grows past it. Printed
# at 10 point with single line spacing and margins of 15 mm, a page of this length fills
# one sheet of A4 or of US Letter paper: docs/decisions.md says how that was measured.
MOST_WORDS = 730

# The bell curve, for the chance that a range lies on one side of zero.
BELL = NormalDist()

# The page of the step that a figure comes from.
PAGE_OF_THE_SCORE = "discount_score.md"
PAGE_OF_THE_LIST = "final_list.md"
PAGE_OF_THE_VOUCHER_TEST = "voucher_test.md"
PAGE_OF_THE_VOUCHER_RULE = "voucher_rule.md"

SMALL_NUMBERS = (
    "no",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
)


@dataclass(frozen=True)
class Side:
    """The customers with one answer, as the test would draw them.

    `buys` is the stand-in for what such customers do in a week without the test: the share
    of the customers with this answer who bought in their week, over the 12 live weeks.
    """

    answer: str
    customers: int
    offered_one_in: int
    buys: float

    @property
    def offered(self) -> int:
        return self.customers // self.offered_one_in

    @property
    def held_back(self) -> int:
        return self.customers - self.offered

    @property
    def smallest_rise(self) -> float:
        """The smallest rise of the share of buyers that the test would find."""
        return smallest_rise(self.buys, self.offered, self.held_back)

    @property
    def more_buyers(self) -> float:
        """That rise as a share of the buyers without an offer: 0.27 is 27% more buyers."""
        return self.smallest_rise / self.buys

    @property
    def held_back_who_buy(self) -> float:
        """How many of the held-back customers buy in the week, by the stand-in."""
        return self.held_back * self.buys


# ----------------------------------------------------------------------------------------
# The arithmetic: how small a rise a test of this size could find
# ----------------------------------------------------------------------------------------


def halve(too_small: float, enough: float, is_enough: Callable[[float], bool]) -> float:
    """The smallest value that is enough, found by halving the stretch it lies in."""
    for _ in range(200):
        middle = (too_small + enough) / 2
        if is_enough(middle):
            enough = middle
        else:
            too_small = middle
    return enough


def chance_of_finding(buys: float, rise: float, offered: int, held_back: int) -> float:
    """The chance that a test finds a rise of the share of buyers, if the rise is real.

    `buys` is the share of the held-back customers who buy, and the offer raises it by
    `rise`. The test finds the rise if the whole range of the difference lies above zero.
    The difference that a test measures scatters around the real rise, by a spread that
    follows from the two shares and the two numbers of customers. This is the usual
    arithmetic with the bell curve. The ranges of step 3.1 are built a little differently,
    and the tests of this page make sure on made-up draws that the two agree.
    """
    with_the_offer = buys + rise
    spread = sqrt(with_the_offer * (1 - with_the_offer) / offered + buys * (1 - buys) / held_back)
    return BELL.cdf(rise / spread - Z_OF_THE_RANGE)


def smallest_rise(buys: float, offered: int, held_back: int) -> float:
    """The smallest rise that the test would find in four of five such tests."""
    return halve(
        0.0,
        1 - buys,
        lambda rise: chance_of_finding(buys, rise, offered, held_back) >= CHANCE_OF_FINDING,
    )


def spread_of_a_lift(side: Side, lift: float) -> float:
    """How far the measured lift of one side scatters, as a variance on the log scale.

    The lift is the share of buyers among the offered, divided by the share among the held
    back: 1.3 says that the offer brings 30% more buyers. A ratio of two shares is compared
    on the log scale, where its scatter has this well-known form: the method of Katz,
    Baptista, Azen and Pike (Biometrics, 1978), which SciPy uses for such a range as well.
    """
    with_the_offer = side.buys * lift
    return (1 - with_the_offer) / (side.offered * with_the_offer) + (1 - side.buys) / (
        side.held_back * side.buys
    )


def chance_of_telling_apart(yes: Side, no: Side, lift_of_yes: float, lift_of_no: float) -> float:
    """The chance that the test tells the two answers apart, if the two lifts are real.

    The test tells them apart if the whole range of the lift among the customers with a
    yes, divided by the lift among those with a no, lies above 1.
    """
    spread = sqrt(spread_of_a_lift(yes, lift_of_yes) + spread_of_a_lift(no, lift_of_no))
    return BELL.cdf(log(lift_of_yes / lift_of_no) / spread - Z_OF_THE_RANGE)


def smallest_factor(yes: Side, no: Side, lift_of_no: float = 1.0) -> float:
    """How many times the lift of a no the lift of a yes has to be for the test to see it.

    Without a second word the offer does nothing for the customers with a no. The factor
    changes little if it does something: tests/test_retailer_test_page.py holds that in view.
    """
    return halve(
        1.0,
        1 / (yes.buys * lift_of_no),
        lambda factor: (
            chance_of_telling_apart(yes, no, lift_of_no * factor, lift_of_no) >= CHANCE_OF_FINDING
        ),
    )


# ----------------------------------------------------------------------------------------
# What the saved tables say
# ----------------------------------------------------------------------------------------


def one_row(tables: Tables, name: str) -> dict[str, object]:
    rows = tables[name]
    holds(len(rows) == 1, f"The table {name} has exactly one row.")
    return rows[0]


def share_that_bought(tables: Tables, who: str) -> float:
    """Of the customers with this answer, the share who bought in their week (step 3.3)."""
    rows = [row for row in tables["discount_score"] if row["who"] == who]
    holds(len(rows) == 1, f'The table of the discount score has one row for "{who}".')
    scored, bought = rows[0]["customer_weeks"], rows[0]["customer_weeks_that_bought"]
    holds(
        isinstance(scored, int) and isinstance(bought, int) and 0 < bought < scored,
        f'The table of the discount score shows how many of "{who}" bought in their week.',
    )
    return bought / scored


def the_sides(tables: Tables) -> tuple[Side, Side]:
    """The customers with a yes and with a no, with the customers of the final list."""
    totals = one_row(tables, "final_list_totals")
    customers, with_a_yes = totals["customers"], totals["customers_with_a_yes"]
    holds(
        isinstance(customers, int) and isinstance(with_a_yes, int) and 0 < with_a_yes < customers,
        "The final list shows how many of its customers have a yes.",
    )
    yes = Side(
        answer=discount_score.ANSWER_YES,
        customers=with_a_yes,
        offered_one_in=YES_OFFERED_ONE_IN,
        buys=share_that_bought(tables, discount_score.YES_BY_THE_SCORE),
    )
    no = Side(
        answer=discount_score.ANSWER_NO,
        customers=customers - with_a_yes,
        offered_one_in=NO_OFFERED_ONE_IN,
        buys=share_that_bought(tables, discount_score.NO_BY_THE_SCORE),
    )
    return yes, no


# ----------------------------------------------------------------------------------------
# How numbers are written
# ----------------------------------------------------------------------------------------


def one_in(number: int) -> str:
    """ "one in two" or "one in ten"."""
    return f"one in {SMALL_NUMBERS[number] if number < len(SMALL_NUMBERS) else number}"


def in_points(part: float) -> str:
    """A difference of two shares in percentage points: 0.003457 as "0.35 points"."""
    return f"{decimal(100 * part, 2)} points"


def more_buyers(part: float) -> str:
    """ "27% more buyers" or, below a tenth, "3.5% more buyers"."""
    return f"{share(part, 0 if part >= 0.1 else 1)} more buyers"


def about(number: float) -> str:
    """A number that is only roughly known, rounded to two leading digits: 237.8 as 240."""
    digits = len(str(round(number)))
    step = 10 ** max(digits - 2, 0)
    return whole(round(number / step) * step)


def words_of(page: str) -> int:
    """How long a page is for its reader: the words and numbers that show.

    The note to whoever edits the file does not show, and of a link only its words do.
    """
    shown = re.sub(r"<!--.*?-->", " ", page, flags=re.DOTALL)
    shown = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", shown)
    return len(re.findall(r"[^\s|]*[A-Za-z0-9][^\s|]*", shown))


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def why_a_test(tables: Tables) -> str:
    """Why H&M's data is not enough, from the pages of three steps. Each part is guarded."""
    score = discount_score.the_check(tables)
    holds(
        score.bought_anyway.holds and not score.reduced_share_later.holds,
        "The discount score passed one of its two pass lines, the one on who buys anyway, "
        "and missed the other.",
    )
    voucher_test = voucher_readout.the_check(tables)
    holds(
        voucher_test.verdict == voucher_readout.RAISED,
        "In the voucher test of another shop, the voucher raised the response.",
    )
    by_rule = voucher_rule.checks(tables)
    rule = by_rule[voucher_rule.THE_RULE]
    holds(
        rule.verdict == voucher_rule.CANNOT_TELL,
        "The test could not tell the yes or no rule for vouchers from a random choice.",
    )
    holds(
        by_rule[voucher_rule.LIKELY_TO_RESPOND].passed,
        "The simple order by who responds came out ahead of the rule for vouchers.",
    )
    # The caution of step 3.1 goes with every word on what the voucher did. Code writes it
    # on the page of that step under a condition of its own, and here under the same one.
    with_a_caution = ", with a caution" if is_cautioned(tables, voucher_test) else ""
    return wrap(
        f"**Why a test.** The [discount score]({PAGE_OF_THE_SCORE}) passed one of its two "
        "pass lines and missed the other, so a yes is a hint for a person and no finding "
        "that a discount works. On another shop's real test, where a voucher did raise "
        f"the response ([step 3.1]({PAGE_OF_THE_VOUCHER_TEST}){with_a_caution}; paper: "
        f"[DESCN]({PAPER}), KDD 2022), a yes or no rule could not be told from a random "
        f"choice with {whole(rule.customers)} customers, and a simple order by who responds "
        "came out "
        f"ahead of it ([step 3.2]({PAGE_OF_THE_VOUCHER_RULE})). That shop says nothing about "
        "H&M's customers, only that a rule needs a large test of its own."
    )


def the_design() -> str:
    return bullets(
        [
            "**Who.** Every customer of the week's list, once. The list and each yes or no "
            "are fixed before the draw.",
            "**The draw.** Inside each answer chance alone decides: "
            f"{one_in(YES_OFFERED_ONE_IN)} of the customers with a yes is offered the "
            f"discount, and {one_in(NO_OFFERED_ONE_IN)} of those with a no. The others are "
            "held back and get no offer.",
            "**The offer.** One discount for everybody who is drawn, of a size that a "
            "person decides.",
            "**Counted.** Whether a customer bought at least one piece in the week of the "
            "test, a week without a price cut for everybody. Everybody drawn counts, "
            "whether they used the offer or not.",
            "**Shown next to it.** Pieces bought, what the customers paid after the "
            f"discount, and the purchases of the {SMALL_NUMBERS[WEEKS_AFTER]} weeks after.",
        ]
    )


def the_two_questions(yes: Side, no: Side) -> str:
    times_as_often = no.buys / yes.buys
    holds(
        times_as_often > 1,
        "The customers with a no buy more often on their own than those with a yes.",
    )
    first = wrap(
        "**Does the offer bring in customers with a yes?** The share of buyers among the "
        f"offered, minus the share among the held back, with its {CONFIDENCE} percent range "
        f"([as in step 3.1]({PAGE_OF_THE_VOUCHER_TEST})). It does if the whole range lies "
        "above zero. A range that holds zero means that no effect was found, not that "
        "there is none.",
        first="1. ",
        rest="   ",
    )
    second = wrap(
        "**Is a discount better spent on a yes than on a no?** Of 100 customers who bought "
        "with the offer, how many would have bought without it. It is if that figure is "
        f"lower for a yes, by the whole {CONFIDENCE} percent range. The comparison is in "
        f"proportion, because customers with a no buy {decimal(times_as_often, 1)} times as "
        "often on their own.",
        first="2. ",
        rest="   ",
    )
    return "\n".join([first, second])


def the_arithmetic(yes: Side, no: Side) -> str:
    def row(name: str, side: Side) -> list[str]:
        return [
            name,
            whole(side.customers),
            whole(side.offered),
            whole(side.held_back),
            share(side.buys),
            f"{in_points(side.smallest_rise)}, or {more_buyers(side.more_buyers)}",
        ]

    header = [
        "Answer",
        "Customers",
        "Offered",
        "Held back",
        "Bought in their week",
        "Smallest rise it would find",
    ]
    factor = smallest_factor(yes, no)
    holds(
        yes.more_buyers > no.more_buyers,
        "The side with a yes is the weak one: it needs the larger rise, in proportion.",
    )
    with_more = smallest_rise(yes.buys, TIMES_AS_MANY * yes.offered, TIMES_AS_MANY * yes.held_back)
    holds(
        0.48 < with_more / yes.smallest_rise < 0.52,
        f"{SMALL_NUMBERS[TIMES_AS_MANY].capitalize()} times as many customers would find a "
        "rise half as large.",
    )
    return "\n\n".join(
        [
            wrap(
                f"The customers of [the final list]({PAGE_OF_THE_LIST}) and their buying in "
                f"the {discount_score.LIVE_WEEKS} weeks of [the score's test]"
                f"({PAGE_OF_THE_SCORE}) stand in for a retailer's own:"
            ),
            table(header, [row("Yes", yes), row("No", no)]),
            wrap(
                f'"Would find" means in {SMALL_NUMBERS[FOUND_IN[0]]} of '
                f"{SMALL_NUMBERS[FOUND_IN[1]]} such tests. The side with a yes is the weak "
                f"one: about {about(yes.held_back_who_buy)} of its {whole(yes.held_back)} "
                "held-back customers buy in a week. So question 2 is settled only if the "
                f"offer lifts buying about {decimal(factor, 1)} times as much for a yes as "
                f"for a no. {SMALL_NUMBERS[TIMES_AS_MANY].capitalize()} times as many "
                "customers would find a rise half as large."
            ),
        ]
    )


def fixed_and_limits() -> str:
    return bullets(
        [
            "**Written down first:** the customers, the draw, the questions, the ranges and "
            "the words of every verdict.",
            "**The balance first:** if the offered and the held back are not alike in what "
            "the list knew before the draw, nothing is called an effect of the offer.",
            f"**One reading**, when the week and the {SMALL_NUMBERS[WEEKS_AFTER]} weeks after "
            "it are over: a test stopped when it looks good finds effects that are not "
            "there.",
            "**One discount, one week, one season, one retailer's customers:** the test "
            "answers for nothing else.",
            "**A rise in buyers is no gain by itself.** The offer pays only if the extra "
            "buyers bring more, after the discount, than the discount costs on buyers who "
            "would have bought anyway. The retailer counts that in its own money.",
        ]
    )


def render(tables: Tables) -> str:
    """The whole page as text, from the saved tables of the four steps it leans on."""
    yes, no = the_sides(tables)
    blocks = [
        "# The test a retailer should run",
        "<!-- This page is written by src/retail/reports/retailer_test_page.py from the "
        "saved\n     result tables. Change that file and run it again. Do not change this "
        "page by hand. -->",
        wrap(
            "**This page is a design on paper. The project runs no test:** it has no "
            "customers, offers no discount and sends nothing to anybody. H&M's data never "
            "says who was offered a discount, so it cannot show what a discount changes. "
            "Only a test in which chance decides who is offered one can. This is how a "
            "retailer with customers of its own would run it."
        ),
        why_a_test(tables),
        "## The design",
        the_design(),
        "## The two questions",
        the_two_questions(yes, no),
        "## How small an effect one week could find",
        the_arithmetic(yes, no),
        "## What is fixed, and what the test cannot say",
        fixed_and_limits(),
        wrap(
            'Every choice and the arithmetic: [decisions.md](decisions.md), "Step 3.3, '
            "second half\". A personal project on H&M's public competition data. H&M has "
            "no part in it."
        ),
    ]
    page = "\n\n".join(blocks) + "\n"
    holds(
        words_of(page) <= MOST_WORDS,
        f"The design fits on one page: it has at most {whole(MOST_WORDS)} words.",
    )
    return page


def saved_tables() -> Tables:
    """The four sets of saved result tables together. They have to come from one print."""
    tables: Tables = {}
    runs = set()
    for table_set in TABLE_SETS_OF_THE_PAGE:
        found, run = saved_answers(table_set)
        tables.update(found)
        runs.add(run)
    if len(runs) != 1:
        raise AnswersError("The four sets of saved tables do not come from the same run.")
    return tables


PROBLEMS = (
    AnswersError,
    FindingsError,
    discount_score.ScoreError,
    voucher_readout.ReadoutError,
    voucher_rule.RuleError,
)


def main() -> int:
    try:
        page = render(saved_tables())
    except PROBLEMS as problem:
        print(f"Stopped: {problem}")
        return 1
    PAGE.write_text(page, encoding="utf-8")
    print(f"Wrote {PAGE} ({words_of(page)} words).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
