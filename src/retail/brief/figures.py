"""The figures of one weekly brief, worked out by code from the result tables.

A brief is written as the marketing team could have read it on the first morning of a week
of the data. So it has two parts, and each may hold only what was known by then:

- "This week": who has a score, who stands in the top tenth, who has the answer "give a
  discount". All of that is worked out from purchases before the first day of the week.
- "Last week": how the week before turned out. Who bought, how many of the buyers the
  purchase model and the simple rule had in their top tenth, how many buyers bought a product
  of their lists, and what the customers with a yes did.

At the last place of the replay "this week" is the week after the data ends, and its figures
are the totals of the final list of step 5.1.

The figures come from eight result tables, all of them tables of totals. Code never reads a
table about single customers here, and never one of the five tables from which a hidden
small count could be worked out (tests/test_brief_figures.py makes sure).

A count of 1 to 9 customers is never written: such a cell is empty in the result tables
already, and this file stops if it meets one all the same.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from retail.brief import weeks
from retail.reports import answers, discount_score
from retail.reports.answers import SMALLEST_GROUP
from retail.reports.collect_answers import saved_answers

Row = Mapping[str, object]
Tables = Mapping[str, Sequence[Row]]

# The result tables that a brief reads, each with the set of saved tables it belongs to.
TABLES: dict[str, answers.TableSet] = {
    "propensity_lift_weekly": answers.MODEL_COMPARISON,
    "replay_weekly": answers.REPLAY,
    "judged_lists_weekly": answers.JUDGED_LISTS,
    "discount_score_weekly": answers.DISCOUNT_SCORE,
    "discount_score_by_note": answers.DISCOUNT_SCORE,
    "final_list_totals": answers.FINAL_LIST,
    "final_list_by_note": answers.FINAL_LIST,
    "final_list_by_knowledge": answers.FINAL_LIST,
}

# The two simple rules of step 2.2, by the names of their columns, and their names in words.
MOST_OFTEN = "most_often"
MOST_RECENT = "most_recent"
RULES = (MOST_OFTEN, MOST_RECENT)
NAME_OF_RULE = {MOST_OFTEN: "Bought most often", MOST_RECENT: "Bought most recently"}

# The three lists of stage 4, by their names in the result tables.
BEST_SELLERS = "Best-sellers"
BUY_AGAIN = "Buy again"
RANKED_LIST = "Ranked list"
LISTS = (RANKED_LIST, BUY_AGAIN, BEST_SELLERS)

# Which of two things is ahead.
FIRST = "first"
SECOND = "second"
LEVEL = "level"

NOT_SHOWN = "not shown"


class FiguresError(Exception):
    """The figures of a brief cannot be worked out. The text says why."""


def saved_tables(root: Path = Path()) -> dict[str, list[dict[str, object]]]:
    """The saved copies of the tables that a brief reads. A changed file is refused."""
    found: dict[str, list[dict[str, object]]] = {}
    for table_set in dict.fromkeys(TABLES.values()):
        tables, _ = saved_answers(table_set, root / table_set.folder)
        for name, its_set in TABLES.items():
            if its_set is table_set:
                found[name] = tables[name]
    return found


# ----------------------------------------------------------------------------------------
# Numbers as a brief writes them
# ----------------------------------------------------------------------------------------


def count(number: int | None) -> str:
    """A count as it is written: 85,648. A cell that the result table leaves empty is not
    shown, and a count of 1 to 9 is refused."""
    if number is None:
        return NOT_SHOWN
    if not isinstance(number, int) or isinstance(number, bool) or number < 0:
        raise FiguresError("A count has to be a whole number that is not negative.")
    if 0 < number < SMALLEST_GROUP:
        raise FiguresError("A brief never writes a count of 1 to 9.")
    return f"{number:,}"


def share(part: float | None) -> str:
    """A share as it is written: 0.3063 as 30.6%."""
    if part is None:
        return NOT_SHOWN
    return f"{100 * part:.1f}%"


def divided(part: int | None, whole: int | None) -> float | None:
    """One count as a share of another, or nothing if one of the two is not shown."""
    if part is None or whole is None or whole == 0:
        return None
    return part / whole


MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
MONTHS_IN_FULL = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def day(one: date) -> str:
    """1 Jul 2020. Written by hand so that it reads the same on every machine."""
    return f"{one.day} {MONTHS[one.month - 1]} {one.year}"


def day_in_other_words(one: date) -> tuple[str, ...]:
    """The ways in which a writer may put a day, the longest first: 1 July 2020, July 1,
    2020, 1 Jul, and so on. The first of them is the way of this project."""
    short, full = MONTHS[one.month - 1], MONTHS_IN_FULL[one.month - 1]
    with_the_year = [day(one), f"{one.day} {full} {one.year}"]
    with_the_year += [f"{month} {one.day}, {one.year}" for month in (full, short)]
    without = [f"{one.day} {month}" for month in (full, short)]
    without += [f"{month} {one.day}" for month in (full, short)]
    return tuple(dict.fromkeys([*with_the_year, *without]))


# ----------------------------------------------------------------------------------------
# What a brief holds
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Part:
    """One row of a small table of a brief: a name, a count and its share."""

    name: str
    customers: int | None
    share: float | None


@dataclass(frozen=True)
class ThisWeek:
    """What is known on the first morning of the week."""

    week: date
    on_the_final_list: bool
    customers: int
    top_tenth: int
    with_a_yes: int | None
    share_with_a_yes: float | None
    notes: tuple[Part, ...]
    # How much is known about the customers of the final list. Empty for a live week.
    knowledge: tuple[Part, ...]


@dataclass(frozen=True)
class LastWeek:
    """How the week before turned out."""

    week: date
    rule: str
    buyers: int
    buyers_without_a_score: int | None
    scored: int
    scored_who_bought: int
    top_tenth: int
    found_by_the_model: int
    found_by_the_rule: int
    share_of_all_found_by_the_model: float
    share_of_all_found_by_the_rule: float
    share_of_scored_found_by_the_model: float
    share_of_scored_found_by_the_rule: float
    lists: tuple[Part, ...]
    with_a_yes: int | None
    yes_who_bought: int | None
    share_of_yes_who_bought: float | None
    share_of_scored_who_bought: float
    bought_anyway_holds: bool | None
    yes_reduced_share: float | None
    no_reduced_share: float | None
    reduced_share_later_holds: bool | None


@dataclass(frozen=True)
class Figure:
    """One number that the model may use in its paragraph.

    fact is the number in one plain sentence, as the model is shown it. The sentence itself
    passes the checks, so a model that repeats it says nothing wrong. shown is the number
    as it has to be written. A sentence that uses the number has to hold one word of every
    group of words, and the first group names the thing that the number belongs to.
    last_week says whether the number is about the week before the week of the brief.
    """

    key: str
    fact: str
    shown: str
    words: tuple[tuple[str, ...], ...]
    last_week: bool = False

    @property
    def is_a_share(self) -> bool:
        """True for a share, such as 30.6%, and false for a count, such as 85,648."""
        return self.shown.endswith("%")


@dataclass(frozen=True)
class Comparison:
    """Two things that a brief sets against each other, and which of them is ahead.

    first and second are the words by which a sentence names each of the two. sentence is
    what the brief itself says about them, written by code.
    """

    key: str
    first: tuple[str, ...]
    second: tuple[str, ...]
    ahead: str
    sentence: str


@dataclass(frozen=True)
class Figures:
    """Everything that code worked out for one brief."""

    position: int
    this_week: ThisWeek
    last_week: LastWeek | None
    for_the_model: tuple[Figure, ...]
    comparisons: tuple[Comparison, ...]


# ----------------------------------------------------------------------------------------
# Reading the tables
# ----------------------------------------------------------------------------------------


def _one_row(tables: Tables, table: str, **keys: object) -> Row:
    rows = [row for row in tables[table] if all(row[name] == value for name, value in keys.items())]
    if len(rows) != 1:
        wanted = ", ".join(f"{name} {value}" for name, value in keys.items())
        raise FiguresError(f"{table} has {len(rows)} rows for {wanted}, and one was expected.")
    return rows[0]


def _whole(row: Row, column: str) -> int:
    value = row[column]
    if not isinstance(value, int) or isinstance(value, bool):
        raise FiguresError(f"The column {column} holds no whole number.")
    return value


def _whole_or_nothing(row: Row, column: str) -> int | None:
    return None if row[column] is None else _whole(row, column)


def _decimal(row: Row, column: str) -> float:
    value = row[column]
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise FiguresError(f"The column {column} holds no number.")
    return float(value)


def _decimal_or_nothing(row: Row, column: str) -> float | None:
    return None if row[column] is None else _decimal(row, column)


def _yes_or_no(row: Row, column: str) -> bool | None:
    value = row[column]
    if value is not None and not isinstance(value, bool):
        raise FiguresError(f"The column {column} holds no yes or no.")
    return value


def rule_to_beat(tables: Tables) -> str:
    """The simple rule that step 2.2 named: the one that found more buyers in its top tenth
    over the judging weeks together, and the first of the two if they are level.

    The judging weeks lie before the live weeks, so the rule was known before the first
    week of the replay.
    """
    weeks_judged = tables["propensity_lift_weekly"]
    if not weeks_judged:
        raise FiguresError("propensity_lift_weekly has no rows.")

    def found(rule: str) -> int:
        return sum(_whole(week, f"top_tenth_customers_who_bought_{rule}") for week in weeks_judged)

    return max(RULES, key=found)


def _notes(rows: Sequence[Row], share_column: str) -> tuple[Part, ...]:
    in_order = sorted(rows, key=lambda row: _whole(row, "note_order"))
    return tuple(
        Part(
            str(row["note"]),
            _whole_or_nothing(row, "customers"),
            _decimal_or_nothing(row, share_column),
        )
        for row in in_order
    )


def this_week(position: int, tables: Tables) -> ThisWeek:
    """What is known on the first morning of the week at a place of the replay."""
    week = weeks.replay_weeks()[position - 1]
    if position == weeks.POSITIONS:
        totals = _one_row(tables, "final_list_totals", week_start=week)
        knowledge = sorted(
            tables["final_list_by_knowledge"], key=lambda row: _whole(row, "knowledge_order")
        )
        return ThisWeek(
            week=week,
            on_the_final_list=True,
            customers=_whole(totals, "customers"),
            top_tenth=_whole(totals, "customers_in_top_tenth"),
            with_a_yes=_whole_or_nothing(totals, "customers_with_a_yes"),
            share_with_a_yes=_decimal_or_nothing(totals, "share_with_a_yes"),
            notes=_notes(tables["final_list_by_note"], "share_of_customers"),
            knowledge=tuple(
                Part(
                    str(row["how_much_we_know"]),
                    _whole_or_nothing(row, "customers"),
                    _decimal_or_nothing(row, "share_of_customers"),
                )
                for row in knowledge
            ),
        )
    replay = _one_row(tables, "replay_weekly", week_start=week)
    score = _one_row(tables, "discount_score_weekly", week_start=week)
    if _whole(score, "scored_customers") != _whole(replay, "scored_customers"):
        raise FiguresError("The replay and the discount score count other customers for a week.")
    notes = [row for row in tables["discount_score_by_note"] if row["week_start"] == week]
    return ThisWeek(
        week=week,
        on_the_final_list=False,
        customers=_whole(replay, "scored_customers"),
        top_tenth=_whole(replay, "customers_in_top_tenth"),
        with_a_yes=_whole_or_nothing(score, "yes_customers"),
        share_with_a_yes=_decimal_or_nothing(score, "share_of_scored_customers_with_a_yes"),
        notes=_notes(notes, "share_of_scored_customers"),
        knowledge=(),
    )


def last_week(position: int, tables: Tables) -> LastWeek | None:
    """How the week before the week at a place turned out, or nothing at the first place."""
    if position == 1:
        return None
    week = weeks.replay_weeks()[position - 2]
    rule = rule_to_beat(tables)
    replay = _one_row(tables, "replay_weekly", week_start=week)
    score = _one_row(tables, "discount_score_weekly", week_start=week)
    by_list = {
        str(row["list_name"]): row
        for row in tables["judged_lists_weekly"]
        if row["week_start"] == week
    }
    if set(by_list) != set(LISTS):
        raise FiguresError("judged_lists_weekly does not hold the three lists for a week.")
    buyers = _whole(replay, "buying_customers")
    for row in by_list.values():
        if _whole(row, "buying_customers") != buyers:
            raise FiguresError("The replay and the lists count other buyers for a week.")
    # The two pass lines of step 3.3 for this one week, by the check of that step. The
    # table says the same in two columns of its own, and the two have to agree.
    bought_anyway = discount_score.bought_anyway_holds_in(score)
    reduced_later = discount_score.reduced_share_later_holds_in(score)
    if (bought_anyway, reduced_later) != (
        _yes_or_no(score, "bought_anyway_holds"),
        _yes_or_no(score, "reduced_share_later_holds"),
    ):
        raise FiguresError("discount_score_weekly and the check of step 3.3 do not agree.")
    return LastWeek(
        week=week,
        rule=rule,
        buyers=buyers,
        buyers_without_a_score=_whole_or_nothing(replay, "buying_customers_not_scored"),
        scored=_whole(replay, "scored_customers"),
        scored_who_bought=_whole(replay, "scored_customers_who_bought"),
        top_tenth=_whole(replay, "customers_in_top_tenth"),
        found_by_the_model=_whole(replay, "top_tenth_customers_who_bought_model"),
        found_by_the_rule=_whole(replay, f"top_tenth_customers_who_bought_{rule}"),
        share_of_all_found_by_the_model=_decimal(replay, "share_of_all_buyers_found_model"),
        share_of_all_found_by_the_rule=_decimal(replay, f"share_of_all_buyers_found_{rule}"),
        share_of_scored_found_by_the_model=_decimal(replay, "share_of_scored_buyers_found_model"),
        share_of_scored_found_by_the_rule=_decimal(replay, f"share_of_scored_buyers_found_{rule}"),
        lists=tuple(
            Part(
                name,
                _whole_or_nothing(by_list[name], "customers_with_a_hit"),
                _decimal_or_nothing(by_list[name], "share_of_customers_with_a_hit"),
            )
            for name in LISTS
        ),
        with_a_yes=_whole_or_nothing(score, "yes_customers"),
        yes_who_bought=_whole_or_nothing(score, "yes_customers_who_bought"),
        share_of_yes_who_bought=_decimal_or_nothing(score, "share_of_yes_customers_who_bought"),
        share_of_scored_who_bought=_decimal(score, "share_of_scored_customers_who_bought"),
        bought_anyway_holds=bought_anyway,
        yes_reduced_share=_decimal_or_nothing(score, "yes_reduced_share"),
        no_reduced_share=_decimal_or_nothing(score, "no_reduced_share"),
        reduced_share_later_holds=reduced_later,
    )


# ----------------------------------------------------------------------------------------
# What the model may use, and what the brief says about two things side by side
# ----------------------------------------------------------------------------------------

# The words by which a sentence names a thing. A sentence that uses a number has to hold
# one of the words of what the number counts.
THE_MODEL = ("model",)
THE_RULE = ("rule", "bought most often", "bought most recently")
THE_TOP_TENTH = ("top tenth", "top 10%")
A_SCORE = ("score",)
THE_FINAL_LIST = ("final list",)
A_YES = ("yes", "give a discount")
A_NO = ("with a no", "answer no", "no discount needed")
REDUCED = ("reduced",)
BOUGHT = ("bought", "buyer", "buying", "purchased", "purchasing", "purchaser")
THE_RANKED_LIST = ("ranked list",)
BUY_AGAIN_LIST = ("buy again",)
THE_BEST_SELLERS = ("best-seller", "best seller", "bestseller")
WORDS_OF_LIST = {
    RANKED_LIST: THE_RANKED_LIST,
    BUY_AGAIN: BUY_AGAIN_LIST,
    BEST_SELLERS: THE_BEST_SELLERS,
}


def ahead(first: float, second: float) -> str:
    """Which of two numbers is the larger one."""
    if first > second:
        return FIRST
    return SECOND if second > first else LEVEL


def _more(which: str, more: str, fewer: str, level: str) -> str:
    return {FIRST: more, SECOND: fewer, LEVEL: level}[which]


def _figures_of_this_week(this: ThisWeek) -> list[Figure]:
    customers, top_tenth = count(this.customers), count(this.top_tenth)
    figures = [
        Figure(
            "this.customers",
            f"This week {customers} customers are on the final list, the list for the week "
            "after the data ends."
            if this.on_the_final_list
            else f"This week {customers} customers have a score.",
            customers,
            # Everybody on the final list has a score, so a sentence may say either.
            (THE_FINAL_LIST + A_SCORE if this.on_the_final_list else A_SCORE,),
        ),
        Figure(
            "this.top_tenth",
            f"This week {top_tenth} customers stand in the top tenth of the order of the "
            "purchase model.",
            top_tenth,
            (THE_TOP_TENTH,),
        ),
    ]
    if this.with_a_yes is not None and this.share_with_a_yes is not None:
        with_a_yes, share_with_a_yes = count(this.with_a_yes), share(this.share_with_a_yes)
        everybody = "on the final list" if this.on_the_final_list else "with a score"
        figures += [
            Figure(
                "this.with_a_yes",
                f'This week {with_a_yes} customers have a yes, the answer "give a discount".',
                with_a_yes,
                (A_YES,),
            ),
            Figure(
                "this.share_with_a_yes",
                f"This week {share_with_a_yes} of the customers {everybody} have a yes.",
                share_with_a_yes,
                (A_YES,),
            ),
        ]
    return figures


def _figures_of_last_week(last: LastWeek) -> list[Figure]:
    rule = NAME_OF_RULE[last.rule]
    buyers = count(last.buyers)
    by_the_model = share(last.share_of_all_found_by_the_model)
    by_the_rule = share(last.share_of_all_found_by_the_rule)
    figures = [
        Figure(
            "last.buyers",
            f"Last week {buyers} customers bought at least one piece.",
            buyers,
            (BOUGHT,),
            last_week=True,
        ),
        Figure(
            "last.share_found_by_the_model",
            f"Last week the top tenth of the purchase model held {by_the_model} of the buyers.",
            by_the_model,
            (THE_MODEL, BOUGHT),
            last_week=True,
        ),
        Figure(
            "last.share_found_by_the_rule",
            f'Last week the top tenth of the simple rule "{rule}" held {by_the_rule} of the '
            "buyers.",
            by_the_rule,
            (THE_RULE, BOUGHT),
            last_week=True,
        ),
    ]
    for part in last.lists:
        if part.share is not None:
            with_a_hit = share(part.share)
            figures.append(
                Figure(
                    f"last.share_with_a_hit.{part.name}",
                    f"Last week {with_a_hit} of the buyers bought a product of their list "
                    f'"{part.name}".',
                    with_a_hit,
                    (WORDS_OF_LIST[part.name], BOUGHT),
                    last_week=True,
                )
            )
    if last.share_of_yes_who_bought is not None:
        yes_who_bought = share(last.share_of_yes_who_bought)
        figures.append(
            Figure(
                "last.share_of_yes_who_bought",
                f"Last week {yes_who_bought} of the customers with a yes bought.",
                yes_who_bought,
                (A_YES, BOUGHT),
                last_week=True,
            )
        )
    scored_who_bought = share(last.share_of_scored_who_bought)
    figures.append(
        Figure(
            "last.share_of_scored_who_bought",
            f"Last week {scored_who_bought} of all customers with a score bought.",
            scored_who_bought,
            (A_SCORE, BOUGHT),
            last_week=True,
        )
    )
    if last.yes_reduced_share is not None and last.no_reduced_share is not None:
        yes_reduced, no_reduced = share(last.yes_reduced_share), share(last.no_reduced_share)
        figures += [
            Figure(
                "last.yes_reduced_share",
                f"Last week's buyers with a yes paid a reduced price for {yes_reduced} of "
                "their pieces.",
                yes_reduced,
                (A_YES, REDUCED),
                last_week=True,
            ),
            Figure(
                "last.no_reduced_share",
                f"Last week's buyers with a no paid a reduced price for {no_reduced} of "
                "their pieces.",
                no_reduced,
                (A_NO, REDUCED),
                last_week=True,
            ),
        ]
    return figures


def _comparisons(last: LastWeek) -> list[Comparison]:
    rule = NAME_OF_RULE[last.rule]
    found = ahead(last.found_by_the_model, last.found_by_the_rule)
    comparisons = [
        Comparison(
            "model_and_rule",
            THE_MODEL,
            THE_RULE,
            found,
            "The top tenth of the purchase model held "
            + _more(found, "more", "fewer", "as many")
            + f" of last week's buyers {_more(found, 'than', 'than', 'as')} the top tenth of "
            f'the simple rule "{rule}".',
        )
    ]
    hits = {part.name: part.customers for part in last.lists}
    pairs = ((RANKED_LIST, BUY_AGAIN), (BUY_AGAIN, BEST_SELLERS), (RANKED_LIST, BEST_SELLERS))
    for one, other in pairs:
        first, second = hits[one], hits[other]
        if first is None or second is None:
            continue
        which = ahead(first, second)
        comparisons.append(
            Comparison(
                f"lists.{one}.{other}",
                WORDS_OF_LIST[one],
                WORDS_OF_LIST[other],
                which,
                f"{_more(which, 'More', 'Fewer', 'As many')} of last week's buyers bought a "
                f'product of their list "{one}" {_more(which, "than", "than", "as")} of their '
                f'list "{other}".',
            )
        )
    if last.share_of_yes_who_bought is not None:
        which = ahead(last.share_of_yes_who_bought, last.share_of_scored_who_bought)
        if last.bought_anyway_holds is not None and last.bought_anyway_holds != (which == SECOND):
            raise FiguresError("The first pass line and its two shares do not agree for a week.")
        comparisons.append(
            Comparison(
                "yes_and_all_who_bought",
                A_YES,
                A_SCORE,
                which,
                "A "
                + _more(which, "larger", "smaller", "equal")
                + " share of the customers with a yes bought last week "
                + _more(which, "than", "than", "as")
                + " of all customers with a score.",
            )
        )
    if last.yes_reduced_share is not None and last.no_reduced_share is not None:
        which = ahead(last.yes_reduced_share, last.no_reduced_share)
        holds = last.reduced_share_later_holds
        if holds is not None and holds != (which == FIRST):
            raise FiguresError("The second pass line and its two shares do not agree for a week.")
        comparisons.append(
            Comparison(
                "yes_and_no_reduced",
                A_YES,
                A_NO,
                which,
                "Last week's buyers with a yes paid a reduced price for a "
                + _more(which, "larger", "smaller", "equal")
                + f" share of their pieces {_more(which, 'than', 'than', 'as')} the buyers "
                "with a no.",
            )
        )
    return comparisons


def figures_of(position: int, tables: Tables) -> Figures:
    """Everything that code works out for the brief at one place of the replay."""
    if not 1 <= position <= weeks.POSITIONS:
        raise FiguresError(f"The replay has no place {position}.")
    missing = sorted(set(TABLES) - set(tables))
    if missing:
        raise FiguresError(f"A brief needs the table {missing[0]}.")
    this = this_week(position, tables)
    last = last_week(position, tables)
    for_the_model = _figures_of_this_week(this)
    comparisons: list[Comparison] = []
    if last is not None:
        for_the_model += _figures_of_last_week(last)
        comparisons = _comparisons(last)
    return Figures(position, this, last, tuple(for_the_model), tuple(comparisons))
