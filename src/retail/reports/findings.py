"""Write the findings page: the ten business questions, answered in plain words.

    uv run python -m retail.reports.findings

draws the charts (charts.py) and writes docs/findings.md. Both are made from the saved result
tables in reports/business_questions (collect_answers.py), and from nothing else.

No result on the page is typed by hand. Each one is read from a table, or worked out from
numbers in the tables, and put into its sentence by this file. So the page cannot drift away
from the tables: tests/test_findings.py writes the page once more and compares the two. Only
the limits that belong to a question are written out, such as "within 13 weeks".

A sentence also says things that are not numbers, such as "fewer", "the highest" or "in both
years". Each such claim is tested against the tables before the sentence is written (the
function "holds"). If the tables one day no longer support a sentence, this file stops, names
the sentence and writes nothing. Then a person has to look at the numbers and write the
sentence anew.
"""

from __future__ import annotations

import re
import sys
import textwrap
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path
from statistics import median

from retail.reports import charts
from retail.reports.answers import SMALLEST_GROUP, AnswersError
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import FOLDER, saved_answers

PAGE = Path("docs/findings.md")
REPOSITORY = "https://github.com/msaiabhinav/Shopper-Recommendation"
# The trade paper WWD writes about a collection of "Divided". It is the source for the one
# thing the page says about that name.
DIVIDED_SOURCE = (
    "https://wwd.com/fashion-news/fashion-scoops/gallery/hms-divided-loves-music-summer-collection/"
)
# A week in which one channel sold at least this share of all pieces is not an ordinary week.
ALMOST_ALL = 0.9
WIDTH = 100
MINUS = "\u2212"

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


class FindingsError(Exception):
    """A sentence of the page is no longer true for the saved tables."""


def holds(condition: bool, sentence: str) -> None:
    """Stop unless the tables support what a sentence of the page says."""
    if not condition:
        raise FindingsError(f"The tables no longer support this sentence: {sentence}")


@dataclass(frozen=True)
class Answer:
    """One question: its words, the answer in one sentence, and the section of the page."""

    question: str
    short: str
    body: str


# ----------------------------------------------------------------------------------------
# How numbers and text are written
# ----------------------------------------------------------------------------------------


def whole(number: int) -> str:
    """1362281 as 1,362,281."""
    return f"{number:,}"


def decimal(number: float, digits: int = 2) -> str:
    """3.5008 as 3.50."""
    return f"{number:,.{digits}f}"


def share(part: float, digits: int = 1) -> str:
    """0.1124 as 11.2%."""
    return f"{100 * part:.{digits}f}%"


def change(part: float, digits: int = 1) -> str:
    """-0.1124 as a fall of 11.2% with a minus sign, 0.0225 as +2.3%."""
    return f"{100 * part:+.{digits}f}%".replace("-", MINUS)


def index(number: float) -> str:
    """An index number without decimals: 209.7 as 210."""
    return f"{number:.0f}"


# A line that starts like this would turn the rest of a paragraph into a list or a heading.
STARTS_LIKE_A_LIST = re.compile(r"([0-9]+[.)]|[-+*>#]+)(\s|$)")
# A space at which a line is never broken. It is put between two words that have to stay on
# one line, and becomes a plain space again once the lines are made.
TIE = "\u00a0"


def wrap(text: str, first: str = "", rest: str = "") -> str:
    """One paragraph in lines of at most 100 characters, as the other pages are written."""
    # "… channel" at the end of one line and "1. …" at the start of the next would begin a
    # numbered list. So a word that would start a list is tied to the word before it, and the
    # two move to the next line together.
    words: list[str] = []
    for word in text.split():
        if words and STARTS_LIKE_A_LIST.match(word):
            words[-1] += TIE + word
        else:
            words.append(word)
    lines = textwrap.wrap(
        " ".join(words),
        width=WIDTH,
        initial_indent=first,
        subsequent_indent=rest,
        break_long_words=False,
        break_on_hyphens=False,
    )
    return "\n".join(lines).replace(TIE, " ")


def bullets(items: Sequence[str]) -> str:
    return "\n".join(wrap(item, first="- ", rest="  ") for item in items)


def table(header: Sequence[str], rows: Sequence[Sequence[str]], words: int = 1) -> str:
    """A Markdown table. The first columns hold words. The others hold numbers, set right."""
    numbers = len(header) - words
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * words + ["---:"] * numbers) + " |",
    ]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{charts.FOLDER.as_posix()}/{name}.png)"


def sources(*names: str) -> str:
    """The line under an answer: where its numbers and its SQL are."""
    files = [f"[{name}.csv](../{FOLDER.as_posix()}/{name}.csv)" for name in names]
    queries = [f"[{name}.sql](../dbt/models/reporting/{name}.sql)" for name in names]
    return wrap(f"The numbers: {in_words(files)}. The SQL: {in_words(queries)}.")


def section(*blocks: str) -> str:
    return "\n\n".join(blocks)


def one(rows: Rows, column: str, value: object) -> Row:
    """The one row of a table that has this value in this column."""
    found = [row for row in rows if row[column] == value]
    holds(len(found) == 1, f"There is exactly one row with {column} = {value}.")
    return found[0]


def total(rows: Rows, column: str) -> float:
    return sum(row[column] for row in rows)


# ----------------------------------------------------------------------------------------
# Weeks
# ----------------------------------------------------------------------------------------


def week_from(week: Row) -> str:
    return day_text(week["week_start"])


def week_with(weeks: Rows, day: date) -> Row:
    """The week that holds a day."""
    return next(week for week in weeks if week["week_start"] <= day <= week["last_day"])


def weeks_of_year(weeks: Rows, year: int) -> Rows:
    """The 52 weeks of one year of the data, in order."""
    return sorted(
        (week for week in weeks if week["data_year"] == year), key=lambda week: week["week_start"]
    )


def in_a_row(weeks: Rows) -> bool:
    """True if each week starts seven days after the one before."""
    days = sorted(week["week_start"] for week in weeks)
    return all(later - earlier == timedelta(days=7) for earlier, later in pairwise(days))


def price_level(week: Row) -> float:
    """The average price of a piece in a week. The average of all full weeks is 100.

    Both indexes of a week compare it with the average full week. So the spend index divided
    by the pieces index is the week's price of a piece divided by the average price of a piece.
    """
    return 100 * week["spend_index"] / week["pieces_index"]


def black_friday(year: int) -> date:
    """The day after the fourth Thursday of November."""
    first_day = date(year, 11, 1)
    first_thursday = first_day + timedelta(days=(3 - first_day.weekday()) % 7)
    return first_thursday + timedelta(days=22)


def unusual_weeks(weeks: Rows) -> tuple[Rows, Rows, Rows]:
    """The weeks of spring 2020 in which the two channels did not share the sales as usual.

    Three kinds: weeks in which channel 2 sold almost everything, weeks in which nothing was
    sold through channel 1, and weeks whose split is not shown.
    """
    hidden = charts.weeks_without_a_split(weeks)
    nothing = [week for week in weeks if week["pieces_channel_1"] == 0]
    almost = [
        week
        for week in weeks
        if week not in hidden
        and week not in nothing
        and week["share_of_pieces_channel_2"] >= ALMOST_ALL
    ]
    return almost, nothing, hidden


# ----------------------------------------------------------------------------------------
# The ten answers
# ----------------------------------------------------------------------------------------


def question_1(tables: Tables) -> Answer:
    weeks = charts.full_weeks(tables)
    years = (1, 2)
    of_year = {year: weeks_of_year(weeks, year) for year in years}
    ranked = {year: sorted(of_year[year], key=lambda week: -week["pieces_index"]) for year in years}
    highest, lowest = (
        max(weeks, key=lambda week: week["pieces_index"]),
        min(weeks, key=lambda week: week["pieces_index"]),
    )
    june = {year: ranked[year][0] for year in years}
    first = {year: of_year[year][0] for year in years}
    friday = {year: black_friday(of_year[year][0]["week_start"].year) for year in years}
    sale = {year: week_with(of_year[year], friday[year]) for year in years}
    after = {
        year: week_with(of_year[year], sale[year]["week_start"] + timedelta(days=7))
        for year in years
    }

    holds(
        all(
            june[year]["week_start"].month == 6 and june[year]["week_start"].day >= 15
            for year in years
        ),
        "In both years the highest week starts in the second half of June.",
    )
    holds(
        all(sale[year] in ranked[year][:3] for year in years),
        "In both years the week with Black Friday is among the three highest weeks of its year.",
    )
    holds(
        all(first[year] in ranked[year][:5] for year in years),
        "In both years the first week of the year is among its five highest weeks.",
    )
    holds(
        all(after[year] == ranked[year][-1] for year in years),
        "In both years the week after the week with Black Friday is the lowest of the year.",
    )
    holds(
        sale[2]["week_of_year"] == sale[1]["week_of_year"] + 1,
        "The week with Black Friday is one week later in year 2 than in year 1.",
    )
    holds(
        all(price_level(june[year]) < 90 for year in years),
        "In the highest June week of each year a piece cost clearly less than on average.",
    )
    holds(
        all(95 <= price_level(sale[year]) <= 105 for year in years),
        "In the weeks with Black Friday a piece cost about the average.",
    )
    holds(
        all(price_level(first[year]) > 105 for year in years),
        "In the first week of each year a piece cost more than on average.",
    )

    inside = sum(75 <= week["pieces_index"] <= 125 for week in weeks)
    year = one(tables["sales_year_on_year"], "period_name", "Whole year")
    holds(year["change_in_pieces"] < 0, "Year 2 sold fewer pieces than year 1.")
    kinds = (
        ("Highest week of the year, in June", june),
        ("Week with Black Friday", sale),
        ("Week after it, the lowest of the year", after),
        ("First week of the year, in late September", first),
    )
    peak_table = table(
        ["Time of the year", "Week from", "Pieces, index", "Price of a piece, index"],
        [
            [
                kind if year == 1 else "",
                week_from(pick[year]),
                index(pick[year]["pieces_index"]),
                index(price_level(pick[year])),
            ]
            for kind, pick in kinds
            for year in years
        ],
        words=2,
    )
    cheaper = [100 - price_level(june[year]) for year in years]
    short = (
        f"Unevenly, and alike in both years: the highest weeks are in the second half of June "
        f"(up to {index(highest['pieces_index'])}, with 100 for an average week), then comes "
        f"the week with Black Friday, and the week after it is the lowest of the year."
    )
    body = section(
        wrap(
            "**Sales are far from even, and the same times of the year stand out in both "
            "years.** The highest week of each year is in the second half of June. The week "
            "with Black Friday in late November is among the three highest of its year, and "
            "each year opens with a strong week in late September. Right after the week with "
            "Black Friday comes the lowest week of the year, both times."
        ),
        picture(
            "sales_by_week",
            f"Line chart of the pieces sold in each of the {len(weeks)} full weeks, as an index "
            f"with 100 for an average week. The line peaks at {index(highest['pieces_index'])} "
            f"in the week from {week_from(highest)} and is lowest at "
            f"{index(lowest['pieces_index'])} in the week from {week_from(lowest)}.",
        ),
        peak_table,
        wrap(
            f"The index compares a week with the average full week of the two years, which is "
            f"100. The highest week of all, from {week_from(highest)}, sold "
            f"{decimal(highest['pieces_index'] / 100, 1)} times as many pieces as an average "
            f"week, and {decimal(highest['pieces_index'] / lowest['pieces_index'], 1)} times as "
            f"many as the lowest, from {week_from(lowest)}. {inside} of the {len(weeks)} full "
            f"weeks lie between 75 and 125."
        ),
        wrap(
            f"**The peaks are not alike.** The last column is the average price of a piece in "
            f"that week, again with 100 for the average of the two years. In the highest June "
            f"week a piece cost {decimal(cheaper[0], 0)}% less than on average in year 1 and "
            f"{decimal(cheaper[1], 0)}% less in year 2. In the weeks with Black Friday it cost "
            f"about the average, and in the first week of each year it cost more. The data "
            f"holds no discounts, so it cannot say whether the June weeks were a sale. The "
            f"[markdown check](markdown_check.md) reads what it can from the prices themselves."
        ),
        wrap(
            f"**About Black Friday.** It is the day after the fourth Thursday of November: "
            f"{day_text(friday[1])} and {day_text(friday[2])}. Many shops hold a sale on it. "
            f"The data does not say that this is the reason for the peak. But the timing fits "
            f"in both years, and the peak moves with the day: it comes one week later in year "
            f"2 than in year 1."
        ),
        wrap(
            f"**What it means for the project.** The week of the year changes sales far more "
            f"than the year does: the highest week sold "
            f"{decimal(highest['pieces_index'] / lowest['pieces_index'], 1)} times the lowest, "
            f"and year 2 sold {share(-year['change_in_pieces'])} less than year 1. So every "
            f"later result has to say which weeks it rests on, and a model has to be judged on "
            f"several weeks. Judged on one week only, it could look good or bad just because "
            f"of the week."
        ),
        sources("kpi_weekly"),
    )
    return Answer("How do sales move from week to week through the year?", short, body)


def question_2(tables: Tables) -> Answer:
    periods = tables["sales_year_on_year"]
    year = one(periods, "period_name", "Whole year")
    quarters = [one(periods, "period_name", f"Quarter {number}") for number in (1, 2, 3, 4)]
    weeks = charts.full_weeks(tables)

    holds(
        year["change_in_pieces"] < 0 and year["change_in_spend"] < 0,
        "Year 2 sold fewer pieces and took less spend than year 1.",
    )
    holds(
        all(quarter["change_in_pieces"] < 0 for quarter in quarters),
        "Every quarter of year 2 sold fewer pieces than the same quarter of year 1.",
    )
    holds(
        -0.02 < year["change_in_buying_customers"] < 0,
        "Almost as many customers bought in year 2 as in year 1.",
    )
    holds(
        year["change_in_shopping_days"] < year["change_in_buying_customers"],
        "Shopping days fell more than buying customers.",
    )
    holds(
        year["change_in_spend"] > year["change_in_pieces"],
        "Spend fell less than pieces.",
    )
    more_customers = [quarter for quarter in quarters if quarter["change_in_buying_customers"] > 0]
    more_days = [quarter for quarter in quarters if quarter["change_in_shopping_days"] > 0]
    holds(
        more_customers == [quarters[3]] and more_days == [quarters[3]],
        "The last quarter is the only one with more buying customers and more shopping days.",
    )

    per_day = [year[f"pieces_year_{n}"] / year[f"shopping_days_year_{n}"] for n in (1, 2)]
    days_each = [
        year[f"shopping_days_year_{n}"] / year[f"buying_customers_year_{n}"] for n in (1, 2)
    ]
    price = [year[f"spend_year_{n}"] / year[f"pieces_year_{n}"] for n in (1, 2)]
    holds(per_day[1] < per_day[0], "A shopping day held fewer pieces in year 2.")
    holds(days_each[1] < days_each[0], "A buying customer had fewer shopping days in year 2.")
    holds(price[1] > price[0], "The average price of a piece was higher in year 2.")

    # The second quarter without its last two weeks, which are already unusual.
    second = {
        n: [week for week in weeks_of_year(weeks, n) if week["quarter_of_year"] == 2]
        for n in (1, 2)
    }
    five_lowest = sorted(weeks, key=lambda week: week["pieces_index"])[:5]
    holds(
        all(week in five_lowest for week in second[2][-2:]),
        "The last two weeks of the second quarter of year 2 are among the five lowest weeks.",
    )
    early = total(second[2][:-2], "pieces") / total(second[1][:-2], "pieces") - 1
    holds(early < -0.05, "The second quarter of year 2 was lower even without its last two weeks.")

    def last_day_of(quarter: int) -> date:
        """The last day of a quarter of year 2: the day before the next one starts."""
        return quarters[quarter]["first_day_year_2"] - timedelta(days=1)

    change_table = table(
        ["Period", "Starts in year 1", "Starts in year 2", "Customers", "Shopping days"]
        + ["Pieces", "Spend"],
        [
            [
                row["period_name"],
                day_text(row["first_day_year_1"]),
                day_text(row["first_day_year_2"]),
                change(row["change_in_buying_customers"]),
                change(row["change_in_shopping_days"]),
                change(row["change_in_pieces"]),
                change(row["change_in_spend"]),
            ]
            for row in [*quarters, year]
        ],
        words=3,
    )
    short = (
        f"No. Year 2 sold {share(-year['change_in_pieces'])} fewer pieces and took "
        f"{share(-year['change_in_spend'])} less spend. Almost as many customers bought "
        f"({change(year['change_in_buying_customers'])}), but they came less often."
    )
    body = section(
        wrap(
            f"**No. Year 2 sold {share(-year['change_in_pieces'])} fewer pieces than year 1 and "
            f"took {share(-year['change_in_spend'])} less spend.** Almost as many customers "
            f"bought ({change(year['change_in_buying_customers'])}), but they came less often "
            f"and took less each time. Shopping days fell by "
            f"{share(-year['change_in_shopping_days'])}, and a shopping day held "
            f"{decimal(per_day[1])} pieces where it had held {decimal(per_day[0])}."
        ),
        picture(
            "year_2_next_to_year_1",
            "Line chart with one line for each year of the data, week by week from late "
            "September. In most weeks the line of year 2 runs below the line of year 1.",
        ),
        wrap(
            "The table shows the change from year 1 to year 2. A year has 52 weeks and a "
            'quarter has 13, counted back from the last day of the data. "Customers" are the '
            "customers who bought in that period."
        ),
        change_table,
        bullets(
            [
                "**Every quarter sold fewer pieces** than the same quarter a year before.",
                f"**The fall did not start in spring 2020.** The first quarter of year 2, from "
                f"{day_text(quarters[0]['first_day_year_2'])} to {day_text(last_day_of(1))}, "
                f"already sold {share(-quarters[0]['change_in_pieces'])} fewer pieces. The "
                f"second quarter sold {share(-quarters[1]['change_in_pieces'])} fewer. Its last "
                f"two weeks are among the five lowest of the two years. Without them it still "
                f"sold {share(-early)} fewer.",
                f"**Spend fell less than pieces**, because the average price of a piece was "
                f"{share(price[1] / price[0] - 1)} higher in year 2.",
                f"**A customer who bought came less often**: on "
                f"{decimal(days_each[1])} shopping days in year 2, against "
                f"{decimal(days_each[0])} in year 1.",
                f"**The last quarter is different.** From "
                f"{day_text(quarters[3]['first_day_year_2'])} on, more customers bought than a "
                f"year before ({change(quarters[3]['change_in_buying_customers'])}), on more "
                f"shopping days ({change(quarters[3]['change_in_shopping_days'])}). They still "
                f"bought {share(-quarters[3]['change_in_pieces'])} fewer pieces.",
            ]
        ),
        wrap(
            "Why year 2 sold less, the data does not say. It holds purchases only: nothing "
            "about prices before a markdown, about stock, or about how many shops were open."
        ),
        wrap(
            "**What it means for the project.** The number of buying customers hardly "
            "changed. What fell is how often a customer bought and how much they took each "
            'time. Those two are what the question "who is likely to buy more" is about.'
        ),
        sources("sales_year_on_year", "kpi_weekly"),
    )
    return Answer("Did the second year sell more than the first?", short, body)


def question_3(tables: Tables) -> Answer:
    weeks = charts.full_weeks(tables)
    almost, nothing, hidden = unusual_weeks(weeks)
    unusual = sorted([*almost, *nothing, *hidden], key=lambda week: week["week_start"])
    usual = [week for week in weeks if week not in unusual]

    holds(
        len(almost) == 1 and len(hidden) == 1 and len(nothing) > 1,
        "One week with almost everything in channel 2, some weeks with nothing in channel 1, "
        "and one week without a split.",
    )
    holds(
        in_a_row(unusual) and in_a_row(nothing) and unusual[0] == almost[0],
        "The unusual weeks follow each other, and the week with almost everything in channel 2 "
        "is the first of them.",
    )
    holds(unusual[-1] == hidden[0], "The week without a split is the last of the unusual weeks.")
    holds(
        all(week["share_of_spend_channel_2"] > week["share_of_pieces_channel_2"] for week in usual),
        "In every ordinary week channel 2's share of the spend is above its share of the pieces.",
    )

    pieces_share = [week["share_of_pieces_channel_2"] for week in usual]
    # All ordinary weeks added up: what channel 2 sold of all pieces and took of all spend.
    of_pieces = total(usual, "pieces_channel_2") / total(usual, "pieces")
    of_spend = total(usual, "spend_channel_2") / total(usual, "spend")
    holds(0.6 < of_pieces < of_spend, "Channel 2 is the larger one, and more so by spend.")
    lowest_share = {
        year: min(
            (week for week in usual if week["data_year"] == year),
            key=lambda week: week["share_of_pieces_channel_2"],
        )
        for year in (1, 2)
    }
    holds(
        all(
            week_with(weeks, date(week["week_start"].year, 12, 24)) == week
            for week in lowest_share.values()
        ),
        "In both years channel 2's share is lowest in the week that holds 24 December.",
    )

    # The weeks of year 2 before and after the unusual ones, next to the same weeks of year 1.
    by_number = {
        year: {week["week_of_year"]: week for week in weeks_of_year(weeks, year)} for year in (1, 2)
    }
    numbers = sorted(week["week_of_year"] for week in unusual)
    before = [number for number in by_number[2] if number < numbers[0]]
    later = [number for number in by_number[2] if number > numbers[-1]]

    def against_year_1(numbers_of_weeks: list[int], column: str) -> float:
        return (
            sum(by_number[2][number][column] for number in numbers_of_weeks)
            / sum(by_number[1][number][column] for number in numbers_of_weeks)
            - 1
        )

    channel_1_before = against_year_1(before, "pieces_channel_1")
    channel_2_before = against_year_1(before, "pieces_channel_2")
    channel_1_later = against_year_1(later, "pieces_channel_1")
    channel_2_later = against_year_1(later, "pieces_channel_2")
    holds(
        channel_1_before < -0.05 and channel_2_before < -0.05,
        "Before the unusual weeks both channels sold fewer pieces than a year before.",
    )
    holds(
        abs(channel_1_later) < 0.02 and channel_2_later < -0.05,
        "After the unusual weeks channel 1 sold about as many pieces as a year before, and "
        "channel 2 sold fewer.",
    )

    days = tables["baskets_by_channel"]
    day_1 = one(days, "channel_use", "Only channel 1")
    day_2 = one(days, "channel_use", "Only channel 2")
    day_both = one(days, "channel_use", "Both channels")
    holds(
        day_2["pieces_per_shopping_day"] > day_1["pieces_per_shopping_day"]
        and day_2["price_index"] > 100 > day_1["price_index"],
        "A shopping day in channel 2 holds more pieces, and dearer ones, than one in channel 1.",
    )

    use = tables["customers_by_channel_use"]
    both = one(use, "channel_use", "Both channels")
    only = [one(use, "channel_use", f"Only channel {number}") for number in (1, 2)]
    holds(
        all(
            both["shopping_days_per_customer"] > 3 * row["shopping_days_per_customer"]
            for row in only
        ),
        "Customers of both channels have more than three times as many shopping days as "
        "customers of one channel.",
    )
    use_table = table(
        ["Customers who used", "Customers", "Share of customers", "Share of pieces"]
        + ["Share of spend", "Shopping days each"],
        [
            [
                row["channel_use"],
                whole(row["customers"]),
                share(row["share_of_customers"]),
                share(row["share_of_pieces"]),
                share(row["share_of_spend"]),
                decimal(row["shopping_days_per_customer"], 1),
            ]
            for row in use
        ],
    )
    short = (
        f"Channel 2 is the larger one: {share(of_pieces)} of the pieces and {share(of_spend)} "
        f"of the spend in ordinary weeks. For {len(nothing)} weeks in spring 2020 nothing at "
        f"all was sold through channel 1."
    )
    body = section(
        wrap(
            f"**Channel 2 is the larger one.** Over the {len(usual)} ordinary weeks of the "
            f"data together, it sold {share(of_pieces)} of the pieces and took "
            f"{share(of_spend)} of the spend. The other {len(unusual)} weeks, in spring 2020, "
            f"are described below. The data does not say which channel is the shop and which "
            f"is online, so this page calls them 1 and 2."
        ),
        picture(
            "channel_share_by_week",
            f"Line chart of the share of each week's pieces that was sold through channel 2. "
            f"It moves between {share(min(pieces_share), 0)} and {share(max(pieces_share), 0)} "
            f"in ordinary weeks and stands at 100% for {len(nothing)} weeks in spring 2020.",
        ),
        wrap(
            f"**In spring 2020, {len(unusual)} weeks in a row are not like the others.** In "
            f"the week from {week_from(almost[0])}, channel 2 sold "
            f"{share(almost[0]['share_of_pieces_channel_2'])} of the pieces. In the "
            f"{len(nothing)} weeks from {day_text(nothing[0]['week_start'])} to "
            f"{day_text(nothing[-1]['last_day'])}, nothing at all was sold through channel 1. "
            f"For the week from {week_from(hidden[0])} no split is shown, because one channel "
            f"had fewer than {SMALLEST_GROUP} customers in it. In the other {len(usual)} full "
            f"weeks, channel 2's share of the pieces lay between {share(min(pieces_share))} and "
            f"{share(max(pieces_share))}."
        ),
        bullets(
            [
                f"**A piece costs more in channel 2.** Its share of the spend is above its "
                f"share of the pieces in every one of the {len(usual)} ordinary weeks.",
                f"**A shopping day in channel 2 is larger.** It holds "
                f"{decimal(day_2['pieces_per_shopping_day'])} pieces on average, and one in "
                f"channel 1 holds {decimal(day_1['pieces_per_shopping_day'])}. On "
                f"{share(day_both['share_of_shopping_days'])} of the shopping days the customer "
                f"bought through both channels. Question 8 has the table.",
                f"**Channel 1 is strongest right before Christmas.** In both years channel 2's "
                f"share is lowest in the week that holds 24 December: "
                f"{share(lowest_share[1]['share_of_pieces_channel_2'])} and "
                f"{share(lowest_share[2]['share_of_pieces_channel_2'])}.",
                f"**After the unusual weeks, the fall is in channel 2 alone.** In the "
                f"{len(later)} weeks from {day_text(by_number[2][later[0]]['week_start'])} to "
                f"the end of the data, channel 1 sold about as many pieces as in the same weeks "
                f"a year before ({change(channel_1_later)}), and channel 2 sold "
                f"{share(-channel_2_later)} fewer. In the {len(before)} weeks before the "
                f"unusual ones, both had sold fewer: channel 1 by {share(-channel_1_before)} "
                f"and channel 2 by {share(-channel_2_before)}.",
            ]
        ),
        wrap(
            f"**Customers by the channels they used.** {share(both['share_of_customers'])} of "
            f"the customers bought through both channels at some time in the data. They "
            f"stand for {share(both['share_of_pieces'])} of the pieces and "
            f"{share(both['share_of_spend'])} of the spend."
        ),
        use_table,
        wrap(
            f"This is no proof that using both channels makes a customer buy more. A customer "
            f"with {decimal(both['shopping_days_per_customer'], 0)} shopping days simply had "
            f"more chances to use both than a customer with "
            f"{decimal(only[0]['shopping_days_per_customer'], 0)}."
        ),
        wrap(
            "**Which channel is the shop?** No source that could be opened says it "
            "([data card](data_card.md#things-to-know-before-using-it), point 3). The stop of "
            "channel 1 in spring 2020 and its strong week before Christmas fit channel 1 being "
            "the shops. That is a reading of the numbers and not a fact, so the names stay 1 "
            "and 2."
        ),
        wrap(
            "**What it means for the project.** The channel says a lot about how a customer "
            "buys, so it belongs among the inputs of the models. And the mix of the channels "
            "shifted in the last months of the data. Those are the weeks on which the models "
            "will be judged, so each result has to be read with that in mind."
        ),
        sources("kpi_weekly", "customers_by_channel_use", "baskets_by_channel"),
    )
    return Answer("How do the two sales channels share the sales?", short, body)


def question_4(tables: Tables) -> Answer:
    rates = sorted(tables["return_rates"], key=lambda row: row["within_weeks"])
    back = {row["within_weeks"]: row["share_came_back"] for row in rates}
    lost = one(tables["customers_across_years"], "group_order", 2)

    holds(
        len({row["customer_weeks"] for row in rates}) == 1,
        "Every return rate is counted on the same customer-weeks.",
    )
    holds(
        all(earlier < later for earlier, later in pairwise(back.values())),
        "The longer the time, the more customers have come back.",
    )
    holds(set(back) >= {1, 4, 13, 52}, "The table holds the rates for 1, 4, 13 and 52 weeks.")
    holds(back[13] > 0.5, "Most customers of a week buy again within 13 weeks.")

    rate_table = table(
        ["Bought again within", "Share of the customers of a week"],
        [
            [f"{weeks} week" + ("s" if weeks > 1 else ""), share(part)]
            for weeks, part in back.items()
        ],
    )
    short = (
        f"Most come back soon. Of the customers who bought in a week of year 1, {share(back[4])} "
        f"bought again within 4 weeks, {share(back[13])} within 13 weeks and {share(back[52])} "
        f"within a year."
    )
    body = section(
        wrap(
            f"**Most purchases are followed by another one soon.** Of the customers who bought "
            f"in a week of year 1, {share(back[1])} bought again in the very next week, "
            f"{share(back[4])} within 4 weeks, {share(back[13])} within 13 weeks and "
            f"{share(back[52])} within a year."
        ),
        picture(
            "customers_coming_back",
            f"Line chart of the share of a week's customers who bought again, by the number of "
            f"weeks after the purchase. It rises from {share(back[1], 0)} after 1 week to "
            f"{share(back[52], 0)} after 52 weeks.",
        ),
        rate_table,
        wrap("**How it is counted.**"),
        bullets(
            [
                f"A customer counts once for every week of year 1 in which they bought. That "
                f"gives {whole(rates[0]['customer_weeks'])} customer-weeks.",
                '"Bought again" means a purchase in a later week. A second visit in the '
                "same week does not count.",
                "Only weeks of year 1 are used. Each of them has a full year of data after it, "
                "so every customer had the same time to come back.",
            ]
        ),
        wrap(
            f"**Read it with care.** A customer who buys often is counted many times, and a "
            f"customer who bought once is counted once. So these are the chances after a "
            f"purchase, and not the share of customers who ever return. Counted customer by "
            f"customer, the picture is less bright: {share(lost['share_of_year_1_customers'])} "
            f"of the customers of year 1 did not buy at all in year 2 (question 6)."
        ),
        wrap(
            "**What it means for the project.** A customer who bought lately is likely to buy "
            "again soon. So the model of stage 2 has to be compared with a very simple rule of "
            "that kind. It also shows why the discount question of stage 3 is hard. After "
            "most purchases the customer is back within a quarter of a year. So a coupon for "
            "everyone who bought lately would often go to a customer who was coming back in "
            "any case. How often, this data cannot say, because it holds no discounts. That "
            "takes a real test."
        ),
        sources("return_rates"),
    )
    return Answer("How many customers come back after a purchase, and how soon?", short, body)


def question_5(tables: Tables) -> Answer:
    parts = sorted(tables["spend_by_customer_percentile"], key=lambda row: row["percentile"])
    holds(
        [row["percentile"] for row in parts] == list(range(1, 101)),
        "The customers are cut into 100 parts.",
    )
    holds(
        all(earlier["spend"] >= later["spend"] for earlier, later in pairwise(parts)),
        "The parts run from the highest spend to the lowest.",
    )
    sizes = sorted({row["customers"] for row in parts})
    holds(sizes[-1] - sizes[0] <= 1, "The 100 parts hold the same number of customers.")

    def best(percent: int) -> float:
        """The share of all spend that comes from the best so many percent of customers."""
        return parts[percent - 1]["cumulative_share_of_spend"]

    def best_pieces(percent: int) -> float:
        return total(parts[:percent], "share_of_pieces")

    customers, spend, pieces = (total(parts, column) for column in ("customers", "spend", "pieces"))
    top, middle = parts[0], parts[49]
    times = (top["spend"] / top["customers"]) / (spend / customers)
    holds(abs(best(100) - 1) < 1e-9, "The 100 parts add up to all spend.")
    holds(0.45 < best(10) < 0.55, "The best tenth brings about half of the spend.")
    holds(times > 10, "A customer of the best hundredth spent more than ten times the average.")

    part_table = table(
        ["The best", "Share of all spend", "Share of all pieces"],
        [
            [f"{percent}% of the customers", share(best(percent)), share(best_pieces(percent))]
            for percent in (1, 5, 10, 20, 30, 50)
        ],
    )
    short = (
        f"About half. The best tenth of the customers brings {share(best(10))} of the spend, "
        f"the best fifth {share(best(20))}, and the lower half only {share(1 - best(50))}."
    )
    body = section(
        wrap(
            f"**The best tenth of the customers brings half of the spend: {share(best(10))}.** "
            f"The best fifth brings {share(best(20))}. The lower half of the customers brings "
            f"{share(1 - best(50))}."
        ),
        picture(
            "spend_by_best_customers",
            f"Curve of the share of all spend that comes from the best customers. It rises "
            f"steeply: the best 10% bring {share(best(10), 0)}, the best 20% bring "
            f"{share(best(20), 0)} and the best 50% bring {share(best(50), 0)}.",
        ),
        part_table,
        wrap(
            f"**How it is counted.** The {whole(customers)} customers with at least one "
            f"purchase stand in a line, from the highest spend over the whole data to the lowest. "
            f"The line is cut into 100 parts of "
            f"{' or '.join(whole(size) for size in sizes)} customers."
        ),
        wrap(
            f"A customer in the best hundredth bought "
            f"{decimal(top['pieces'] / top['customers'], 0)} pieces in that time and spent "
            f"{decimal(top['spend'] / top['customers'])} "
            f"price units. In spend that is {decimal(times, 0)} times the average customer, "
            f"who bought "
            f"{decimal(pieces / customers, 0)} pieces for {decimal(spend / customers)} price "
            f"units. A customer in the middle of the line bought "
            f"{decimal(middle['pieces'] / middle['customers'], 0)} pieces for "
            f"{decimal(middle['spend'] / middle['customers'])} price units."
        ),
        wrap(
            "**Read it with care.** The whole data counts, so a customer who first bought late "
            "had less time to spend. And a customer here is a customer number. The data does "
            "not say whether one number is always one person."
        ),
        wrap(
            "**What it means for the project.** The best tenth spends about as much as the "
            'other nine tenths together. So for "who is likely to buy more", being right '
            "about a small group of customers matters most."
        ),
        sources("spend_by_customer_percentile"),
    )
    return Answer("How much of the sales comes from the best customers?", short, body)


def question_6(tables: Tables) -> Answer:
    groups = tables["customers_across_years"]
    kept, lost, new = (one(groups, "group_order", number) for number in (1, 2, 3))
    year = one(tables["sales_year_on_year"], "period_name", "Whole year")
    buyers = total(tables["customers_by_channel_use"], "customers")
    first_week = [week for week in tables["kpi_weekly"] if not week["is_full_week"]]

    holds(
        kept["customer_group"].startswith("Kept")
        and lost["customer_group"].startswith("Lost")
        and new["customer_group"].startswith("New"),
        "The three groups are the kept, the lost and the new customers.",
    )
    holds(
        kept["customers"] + lost["customers"] == year["buying_customers_year_1"]
        and kept["customers"] + new["customers"] == year["buying_customers_year_2"],
        "Kept and lost customers are the customers of year 1, kept and new those of year 2.",
    )
    spend_1, spend_2 = year["spend_year_1"], year["spend_year_2"]
    kept_change = kept["spend_year_2"] - kept["spend_year_1"]
    holds(
        abs(spend_1 - lost["spend_year_1"] + new["spend_year_2"] + kept_change - spend_2) < 1e-3,
        "Lost, new and kept customers explain the whole change in spend.",
    )
    holds(
        kept_change < spend_2 - spend_1 < 0,
        "The kept customers spent less in year 2, by more than the whole fall in spend.",
    )
    holds(
        new["spend_year_2"] > lost["spend_year_1"] and new["customers"] < lost["customers"],
        "The new customers are fewer than the lost ones and brought a little more spend.",
    )
    holds(
        new["customers"] > 0.95 * lost["customers"],
        "There are nearly as many new customers as lost ones.",
    )

    def each(group: Row, year_number: int) -> float:
        return group[f"spend_year_{year_number}"] / group["customers"]

    holds(
        each(lost, 1) < each(kept, 1) / 2 and each(new, 2) < each(kept, 2) / 2,
        "A lost or a new customer spends less than half of what a kept customer spends.",
    )
    outside = buyers - kept["customers"] - lost["customers"] - new["customers"]
    holds(len(first_week) == 1 and outside > 0, "Some customers bought only in the short week.")

    group_table = table(
        ["Group", "Customers", "Share of year 1's spend", "Share of year 2's spend"]
        + ["Spend each, year 1", "Spend each, year 2"],
        [
            [
                group["customer_group"],
                whole(group["customers"]),
                share(group["share_of_spend_year_1"]) if group is not new else "",
                share(group["share_of_spend_year_2"]) if group is not lost else "",
                decimal(each(group, 1)) if group is not new else "",
                decimal(each(group, 2)) if group is not lost else "",
            ]
            for group in (kept, lost, new)
        ],
    )
    bridge = table(
        ["From year 1 to year 2", "Spend, in price units"],
        [
            ["Spend of year 1", decimal(spend_1, 0)],
            ["Lost customers no longer buy", change_in_units(-lost["spend_year_1"])],
            ["New customers buy", change_in_units(new["spend_year_2"])],
            ["Kept customers buy less", change_in_units(kept_change)],
            ["Spend of year 2", decimal(spend_2, 0)],
        ],
    )
    short = (
        f"{share(kept['share_of_year_1_customers'])} of year 1's customers bought again in "
        f"year 2, and they brought {share(kept['share_of_spend_year_2'])} of year 2's spend. "
        f"The fall in spend comes from these kept customers buying less."
    )
    body = section(
        wrap(
            f"**{share(kept['share_of_year_1_customers'])} of the customers of year 1 bought "
            f"again in year 2.** These kept customers brought "
            f"{share(kept['share_of_spend_year_2'])} of the spend of year 2. "
            f"{share(lost['share_of_year_1_customers'])} did not come back, and nearly as many "
            f"new customers took their place: {whole(new['customers'])} new against "
            f"{whole(lost['customers'])} lost."
        ),
        group_table,
        wrap(
            '"Spend each" is the spend of the group in that year divided by its customers, in '
            "the data's price units. A lost or a new customer spends less than half of what a "
            "kept customer spends."
        ),
        wrap(
            f"**Where the fall of year 2 comes from.** Question 2 found "
            f"{share(-year['change_in_spend'])} less spend in year 2. The table below splits "
            f"that fall. The new customers brought a little more than the lost ones took away. "
            f"The whole fall, and more, comes from the kept customers: they spent "
            f"{share(-kept_change / kept['spend_year_1'])} less in year 2 than in year 1."
        ),
        bridge,
        wrap("**Read it with care.**"),
        bullets(
            [
                '"New" means no purchase in year 1 of the data. Such a customer may have '
                "bought before the data begins.",
                '"Lost" means no purchase in year 2. Such a customer may come back later.',
                f"{whole(outside)} customers bought only in the first, short week of the data, "
                f"which ends on {day_text(first_week[0]['last_day'])}. They are in none of the "
                f"three groups.",
            ]
        ),
        wrap(
            "**What it means for the project.** The new customers made up for the lost ones, "
            "in spend and nearly in number. The fall comes from the kept customers, who spent "
            "less. So the customers who still buy, but less than before, deserve the closest "
            "look in the stages that follow."
        ),
        sources("customers_across_years", "sales_year_on_year"),
    )
    return Answer(
        "How many of the first year's customers were kept in the second year?", short, body
    )


def change_in_units(amount: float) -> str:
    """A change in spend, in price units, with its sign: +65,786 or a minus sign."""
    return f"{amount:+,.0f}".replace("-", MINUS)


def question_7(tables: Tables) -> Answer:
    groups = sorted(tables["customers_by_age_group"], key=lambda row: row["age_group_order"])
    known = [group for group in groups if group["age_group"] != "Age not known"]
    unknown = one(groups, "age_group", "Age not known")
    holds(len(known) == len(groups) - 1, "One group holds the customers without an age.")

    most_spend = max(known, key=lambda group: group["share_of_spend"])
    most_customers = max(known, key=lambda group: group["share_of_customers"])
    most_pieces = sorted(known, key=lambda group: -group["pieces_per_buying_customer"])
    cheapest = min(known, key=lambda group: group["price_index"])
    dearest = max(known, key=lambda group: group["price_index"])
    holds(
        most_spend != most_customers,
        "The group with the most customers is not the group with the most spend.",
    )
    holds(
        most_spend["share_of_spend"] > most_spend["share_of_customers"]
        and most_customers["share_of_spend"] < most_customers["share_of_customers"],
        "The group with the most spend brings more than its share of customers, and the group "
        "with the most customers brings less.",
    )
    holds(
        cheapest == known[0] and dearest == known[-1],
        "The youngest group buys the cheapest pieces and the oldest group the dearest.",
    )

    def label(group: Row) -> str:
        """The name of an age group inside a sentence: "25 to 29", "70 and older"."""
        return group["age_group"]

    age_table = table(
        ["Age group", "Share of customers", "Share of spend", "Pieces per buying customer"]
        + ["Price of a piece, index"],
        [
            [
                group["age_group"],
                share(group["share_of_customers"]),
                share(group["share_of_spend"]),
                decimal(group["pieces_per_buying_customer"], 1),
                index(group["price_index"]),
            ]
            for group in groups
        ],
    )
    short = (
        f"Customers from {label(most_spend)}: {share(most_spend['share_of_spend'])} of the "
        f"spend from {share(most_spend['share_of_customers'])} of the customers. The largest "
        f"group by number, {label(most_customers)}, brings "
        f"{share(most_customers['share_of_spend'])}."
    )
    body = section(
        wrap(
            f"**Customers from {label(most_spend)} bring the most: "
            f"{share(most_spend['share_of_spend'])} of all spend from "
            f"{share(most_spend['share_of_customers'])} of the customers.** The largest group "
            f"by number is {label(most_customers)}, with "
            f"{share(most_customers['share_of_customers'])} of the customers. It brings "
            f"{share(most_customers['share_of_spend'])} of the spend."
        ),
        picture(
            "spend_by_age_group",
            f"Bar chart of the share of all spend by age group. The longest bar is "
            f"{label(most_spend)} with {share(most_spend['share_of_spend'])}.",
        ),
        age_table,
        bullets(
            [
                f"**Who buys the most pieces.** A customer from {label(most_pieces[0])} bought "
                f"{decimal(most_pieces[0]['pieces_per_buying_customer'], 1)} pieces in the "
                f"whole data, one from {label(most_pieces[1])} bought "
                f"{decimal(most_pieces[1]['pieces_per_buying_customer'], 1)}. These are averages "
                f"over the customers of the group who bought at all.",
                f"**Older customers buy dearer pieces.** The last column is the average price "
                f"of a piece, with 100 for the average piece of all purchases. It is lowest for "
                f"{label(cheapest)} ({index(cheapest['price_index'])}) and highest for "
                f"{label(dearest)} ({index(dearest['price_index'])}).",
            ]
        ),
        wrap(
            f"**Read it with care.** The age is the one in the customer file. The data does "
            f"not say on which day it was right. {share(unknown['share_of_customers'])} of the "
            f"customers have no age. The table counts all {whole(total(groups, 'customers'))} "
            f"customers of the file, and {whole(total(groups, 'buying_customers'))} of them "
            f"bought something. The project shows age groups only, never single ages."
        ),
        wrap(
            f"**What it means for the project.** The age is known for "
            f"{share(1 - unknown['share_of_customers'])} of the customers, and the groups differ "
            f"clearly in how much they buy and at what price. So the age group is a useful "
            f"input for the models."
        ),
        sources("customers_by_age_group"),
    )
    return Answer("Which age groups buy the most?", short, body)


def question_8(tables: Tables) -> Answer:
    sizes = sorted(tables["baskets_by_size"], key=lambda row: row["basket_size_order"])
    days = sorted(tables["baskets_by_channel"], key=lambda row: row["channel_use_order"])
    everything = one(days, "channel_use", "All shopping days")
    single, pair = sizes[0], sizes[1]
    large = sizes[-2:]
    holds(
        [row["basket_size"] for row in (single, pair, *large)]
        == ["1 piece", "2 pieces", "6 to 9 pieces", "10 pieces or more"],
        "The classes run from 1 piece to 10 pieces or more.",
    )
    holds(
        single == max(sizes, key=lambda row: row["share_of_shopping_days"]),
        "A single piece is the most common shopping day.",
    )
    small_days = single["share_of_shopping_days"] + pair["share_of_shopping_days"]
    large_days = total(large, "share_of_shopping_days")
    large_pieces = total(large, "share_of_pieces")
    holds(small_days > 0.5, "More than half of the shopping days hold one or two pieces.")
    holds(
        large_pieces > 2 * large_days,
        "The large shopping days hold far more than their share of the pieces.",
    )
    holds(
        0.4 < large_pieces < 0.5 and 0.4 < total(large, "share_of_spend") < 0.5,
        "The large shopping days carry almost half of the pieces and of the spend.",
    )

    average_price = total(sizes, "spend") / total(sizes, "pieces")

    def price_of(row: Row) -> float:
        return 100 * row["spend"] / row["pieces"] / average_price

    holds(
        all(price_of(single) > price_of(row) + 10 for row in sizes[1:]),
        "A piece bought alone costs clearly more than a piece bought with others.",
    )

    size_table = table(
        ["Pieces on the day", "Share of shopping days", "Share of pieces", "Share of spend"]
        + ["Price of a piece, index"],
        [
            [
                row["basket_size"],
                share(row["share_of_shopping_days"]),
                share(row["share_of_pieces"]),
                share(row["share_of_spend"]),
                index(price_of(row)),
            ]
            for row in sizes
        ],
    )
    channel_table = table(
        ["Shopping days in", "Shopping days", "Share", "Pieces per day"]
        + ["Price of a piece, index"],
        [
            [
                row["channel_use"],
                whole(row["shopping_days"]),
                share(row["share_of_shopping_days"]),
                decimal(row["pieces_per_shopping_day"]),
                index(row["price_index"]),
            ]
            for row in days
        ],
    )
    short = (
        f"{decimal(everything['pieces_per_shopping_day'], 1)} pieces on average, but most "
        f"shopping days are small: {share(single['share_of_shopping_days'])} hold a single "
        f"piece. Days with six or more pieces are {share(large_days)} of the days and hold "
        f"{share(large_pieces)} of the pieces."
    )
    body = section(
        wrap(
            f"**{decimal(everything['pieces_per_shopping_day'], 1)} pieces on average, but most "
            f"shopping days are small.** {share(single['share_of_shopping_days'])} of them hold "
            f"a single piece, and {share(small_days)} hold one or two. A few large days carry "
            f"almost half of the sales: days with six or more pieces are {share(large_days)} of "
            f"the shopping days and hold {share(large_pieces)} of the pieces."
        ),
        picture(
            "shopping_days_by_basket_size",
            f"Bar chart of the shopping days by the number of pieces bought. The longest bar is "
            f"1 piece with {share(single['share_of_shopping_days'])} of the shopping days.",
        ),
        size_table,
        wrap(
            f"**A piece bought alone costs more.** The last column is the average price of a "
            f"piece, with 100 for the average piece of all purchases. On a day with a single "
            f"piece it is {index(price_of(single))}. On larger days it lies between "
            f"{index(min(price_of(row) for row in sizes[1:]))} and "
            f"{index(max(price_of(row) for row in sizes[1:]))}."
        ),
        wrap(
            "**By sales channel.** A shopping day in channel 2 holds more pieces than one in "
            "channel 1, and dearer ones."
        ),
        channel_table,
        wrap(
            f"**Read it with care.** A shopping day is everything one customer bought on one "
            f"day: {whole(everything['shopping_days'])} in the whole data. The data has no order "
            f"number. So two orders of a customer on one day count as one shopping day."
        ),
        wrap(
            "**What it means for the project.** More than half of the shopping days end with "
            "one or two pieces. So there is room for one more piece that fits, and that is "
            "what the recommender of stage 4 is for. Whether shown products really add to a "
            "shopping day could only be proved by a test with real customers, and this project "
            "cannot run one."
        ),
        sources("baskets_by_size", "baskets_by_channel", "baskets_by_channel_and_size"),
    )
    return Answer("How much does a customer buy on one shopping day?", short, body)


def question_9(tables: Tables) -> Answer:
    by_index = sorted(tables["sales_by_index_group"], key=lambda row: -row["share_of_spend"])
    by_kind = sorted(tables["sales_by_product_group"], key=lambda row: -row["share_of_spend"])
    cells = sorted(tables["sales_by_index_and_product_group"], key=lambda row: -row["spend"])
    largest = by_index[0]
    children = one(by_index, "index_group_name", "Baby/Children")
    divided = one(by_index, "index_group_name", "Divided")
    unnamed = one(by_kind, "product_group_name", "Unknown")
    garments = by_kind[:3]
    holds(
        largest["share_of_spend"] > 0.5
        and largest["share_of_spend"] > largest["share_of_products"],
        "The largest index group brings more than half of the spend, and more than its share "
        "of the products.",
    )
    holds(
        children["share_of_products"] > 10 * children["share_of_spend"],
        "Baby/Children holds a far larger share of the products than of the spend.",
    )
    holds(
        all(row["product_group_name"].startswith("Garment ") for row in garments),
        "The three largest product groups are the three groups of garments.",
    )
    holds(
        cells[0]["index_group_name"] == largest["index_group_name"],
        "The largest single part of the range is in the largest index group.",
    )
    holds(by_index[1] == divided, "Divided is the second largest index group by spend.")
    holds(0.3 < children["share_of_products"] < 0.37, "A third of the range is children's wear.")
    holds(
        largest["pieces_per_product_sold"] > 5 * children["pieces_per_product_sold"],
        "A product of the largest index group sells far more pieces than a children's product.",
    )

    def price_of(rows: Rows) -> float:
        """The average price of a piece in some product groups together."""
        return total(rows, "spend") / total(rows, "pieces")

    products = total(by_index, "products")
    never_sold = products - total(by_index, "products_sold")
    shown = charts.PRODUCT_GROUPS_SHOWN
    others = by_kind[shown:]
    all_spend = total(cells, "spend")
    index_table = table(
        ["Index group", "Share of products", "Share of pieces", "Share of spend"]
        + ["Pieces per product sold", "Price of a piece, index"],
        [
            [
                row["index_group_name"],
                share(row["share_of_products"]),
                share(row["share_of_pieces"]),
                share(row["share_of_spend"]),
                decimal(row["pieces_per_product_sold"], 0),
                index(row["price_index"]),
            ]
            for row in by_index
        ],
    )
    kind_table = table(
        ["Product group", "Share of products", "Share of pieces", "Share of spend"]
        + ["Price of a piece, index"],
        [
            [
                row["product_group_name"],
                share(row["share_of_products"]),
                share(row["share_of_pieces"]),
                share(row["share_of_spend"]),
                index(row["price_index"]),
            ]
            for row in by_kind[:shown]
        ]
        + [
            [
                f"The other {len(others)} groups",
                share(total(others, "share_of_products")),
                share(total(others, "share_of_pieces")),
                share(total(others, "share_of_spend")),
                index(100 * price_of(others) / price_of(by_kind)),
            ]
        ],
    )
    short = (
        f"{largest['index_group_name']}: {share(largest['share_of_spend'])} of the spend from "
        f"{share(largest['share_of_products'])} of the products. Baby/Children is the "
        f"opposite, with {share(children['share_of_products'])} of the products and "
        f"{share(children['share_of_spend'])} of the spend."
    )
    body = section(
        wrap(
            f"**{largest['index_group_name']} brings {share(largest['share_of_spend'])} of all "
            f"spend from {share(largest['share_of_products'])} of the products.** "
            f"Baby/Children is the opposite: {share(children['share_of_products'])} of the "
            f"products and {share(children['share_of_spend'])} of the spend. By kind of "
            f"product, the three groups of garments bring "
            f"{share(total(garments, 'share_of_spend'))} of the spend."
        ),
        wrap(
            "**For whom: the index groups.** The product table sorts every product into one of "
            "five index groups."
        ),
        picture(
            "spend_by_index_group",
            f"Bar chart of the share of all spend by index group. "
            f"{largest['index_group_name']} has the longest bar with "
            f"{share(largest['share_of_spend'])}.",
        ),
        index_table,
        wrap(
            f"A {largest['index_group_name']} product that sold at all sold "
            f"{decimal(largest['pieces_per_product_sold'], 0)} pieces on average, and a "
            f"Baby/Children product {decimal(children['pieces_per_product_sold'], 0)}. A "
            f"product here is one product in one colour or pattern. {whole(never_sold)} of the "
            f"{whole(products)} products were never sold in the data."
        ),
        wrap(
            "**What kind of thing: the product groups.** The chart and the table show the "
            f"{shown} largest of the {len(by_kind)} groups."
        ),
        picture(
            "spend_by_product_group",
            f"Bar chart of the share of all spend by product group. The longest bar is "
            f"{by_kind[0]['product_group_name']} with {share(by_kind[0]['share_of_spend'])}.",
        ),
        kind_table,
        wrap(
            f"Put together, the largest single part of the range is "
            f"{cells[0]['index_group_name']} in the product group "
            f'"{cells[0]["product_group_name"]}": {share(cells[0]["spend"] / all_spend)} of '
            f"all spend."
        ),
        wrap(
            f"**About the names.** They are the names of the product table. Divided is one of "
            f"H&M's own lines ([the trade paper WWD on one of its collections]"
            f"({DIVIDED_SOURCE})). "
            f"With {share(divided['share_of_spend'])} of the spend it is the second largest "
            f'index group. "Unknown" is a product group of the table itself, with '
            f"{whole(unnamed['products'])} products."
        ),
        wrap(
            f"**What it means for the project.** {share(largest['share_of_pieces'])} of all "
            f"pieces are {largest['index_group_name']}. So a list of the best-selling products, "
            f"the same for every customer, is most likely a list of "
            f"{largest['index_group_name']}. That list is the plain baseline of stage 4. A "
            f"recommender has to beat it by looking at the customer. A third of the range is "
            f"children's wear, and a product there sold "
            f"{decimal(children['pieces_per_product_sold'], 0)} pieces on average against "
            f"{decimal(largest['pieces_per_product_sold'], 0)}: few of them can be expected on "
            f"such a list."
        ),
        sources(
            "sales_by_index_group", "sales_by_product_group", "sales_by_index_and_product_group"
        ),
    )
    return Answer("Which parts of the range sell the most?", short, body)


def question_10(tables: Tables) -> Answer:
    weeks = sorted(tables["range_newness_weekly"], key=lambda row: row["week_start"])
    limits = (4, 13, 26, 52)
    pieces = total(weeks, "pieces")
    of_year = {limit: total(weeks, f"pieces_under_{limit}_weeks") / pieces for limit in limits}
    first_sold = total(weeks, "products_first_sold")
    sold = [week["products_sold"] for week in weeks]
    year = one(tables["sales_year_on_year"], "period_name", "Whole year")

    holds(len(weeks) == 52 and in_a_row(weeks), "The table holds the 52 weeks of year 2.")
    holds(
        weeks[0]["week_start"] == year["first_day_year_2"] and pieces == year["pieces_year_2"],
        "The weeks are the weeks of year 2, with all its pieces.",
    )

    def by_share(limit: int) -> Rows:
        return sorted(weeks, key=lambda week: week[f"share_under_{limit}_weeks"])

    quarter = by_share(13)
    holds(
        all(week["week_start"].month in (7, 12) for week in quarter[:6]),
        "The six weeks with the lowest share of new products start in July or in December.",
    )
    holds(
        all(week["week_start"].day >= 15 for week in quarter[:6] if week["week_start"].month == 12),
        "The December weeks with the lowest share start in the second half of the month.",
    )
    holds(
        all(week["week_start"].month == 9 for week in quarter[-3:]),
        "The three weeks with the highest share of new products start in September.",
    )
    holds(
        quarter[-1] == weeks[-1],
        "The highest share of new products is in the last week of the data.",
    )
    all_weeks = charts.full_weeks(tables)
    _, nothing, _ = unusual_weeks(all_weeks)
    # The weeks of this table in which nothing was sold through channel 1.
    quiet = [week for week in weeks if week_with(all_weeks, week["week_start"]) in nothing]
    quiet_share = [week["share_under_13_weeks"] for week in quiet]
    holds(
        len(quiet) == len(nothing) and min(quiet_share) > of_year[13],
        "In the weeks without channel 1 the share of new products is above that of the year.",
    )

    new_table = table(
        ["A product is new for", "Share of year 2's pieces", "Lowest week", "Highest week"],
        [
            [
                f"under {limit} weeks",
                share(of_year[limit]),
                share(by_share(limit)[0][f"share_under_{limit}_weeks"]),
                share(by_share(limit)[-1][f"share_under_{limit}_weeks"]),
            ]
            for limit in limits
        ],
    )
    short = (
        f"Fast. In year 2, {share(of_year[4])} of the pieces sold came from products that had "
        f"been on sale for under 4 weeks and {share(of_year[13])} from products under 13 weeks. "
        f"{whole(first_sold)} products were sold for the first time in that year."
    )
    body = section(
        wrap(
            f"**Fast.** In year 2, {share(of_year[4])} of all pieces sold came from products "
            f"that had been on sale for under 4 weeks, {share(of_year[13])} from products under "
            f"13 weeks, and {share(of_year[52])} from products under a year. "
            f"{whole(first_sold)} products were sold for the first time in year 2. That is "
            f"{decimal(first_sold / len(weeks), 0)} a week on average."
        ),
        picture(
            "new_products_by_week",
            "Line chart with four lines: the share of each week's pieces that came from "
            "products first sold under 4, under 13, under 26 and under 52 weeks before. The "
            "line for 13 weeks dips in late December and in July and is highest in September.",
        ),
        new_table,
        bullets(
            [
                f"**How many products sell in a week.** Between {whole(min(sold))} and "
                f"{whole(max(sold))} different products, and {whole(round(median(sold)))} in "
                f"the middle week.",
                f"**New products sell least in July and in late December.** The six weeks with "
                f"the lowest share of products under 13 weeks start in July or in the second "
                f"half of December, with {share(quarter[0]['share_under_13_weeks'])} as the "
                f"lowest. The three highest weeks start in September, up to "
                f"{share(quarter[-1]['share_under_13_weeks'])} in the last week of the data.",
                f"**Spring 2020 stands out.** In the {len(quiet)} weeks in which nothing was "
                f"sold through channel 1, products under 13 weeks made "
                f"{share(min(quiet_share))} to {share(max(quiet_share))} of the pieces, more "
                f"than in the year as a whole. Whether that is the time of the year or the "
                f"missing channel cannot be told: the data holds no earlier spring that could "
                f"be measured in the same way.",
            ]
        ),
        wrap(
            '**Read it with care.** "First sold" means first sold in the data. A product '
            "that was on sale before the data begins, and came back later, counts as new when "
            "it comes back. So the true shares can be lower than these, and never higher. Only "
            "the weeks of year 2 are shown, because each of them has at least a year of data "
            "before it."
        ),
        wrap(
            "**What it means for the project.** A recommender that learns only from past "
            f"purchases knows nothing about a product on its first day, and {share(of_year[13])} "
            "of the pieces come from products younger than a quarter of a year. So stage 4 has "
            "to check how its recommender deals with new products, and has to say so in its "
            "results."
        ),
        sources("range_newness_weekly"),
    )
    return Answer("How quickly does the range change?", short, body)


QUESTIONS: tuple[Callable[[Tables], Answer], ...] = (
    question_1,
    question_2,
    question_3,
    question_4,
    question_5,
    question_6,
    question_7,
    question_8,
    question_9,
    question_10,
)


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def how_to_read(tables: Tables) -> str:
    """The part of the page that explains the units and the words."""
    all_weeks = sorted(tables["kpi_weekly"], key=lambda week: week["week_start"])
    weeks = charts.full_weeks(tables)
    short_week = [week for week in all_weeks if not week["is_full_week"]]
    year = one(tables["sales_year_on_year"], "period_name", "Whole year")
    _, nothing, hidden = unusual_weeks(weeks)
    holds(
        len(short_week) == 1 and short_week[0] == all_weeks[0],
        "Only the first week of the data is not a full week.",
    )
    holds(
        weeks[0]["week_start"] == year["first_day_year_1"]
        and len(weeks_of_year(weeks, 1)) == len(weeks_of_year(weeks, 2)) == 52,
        "The full weeks are two years of 52 weeks.",
    )
    holds(
        all(
            week["week_start"].weekday() == 2 and week["last_day"].weekday() == 1 for week in weeks
        ),
        "A week runs from Wednesday to Tuesday.",
    )
    end_of_year_1 = year["first_day_year_2"] - timedelta(days=1)
    return bullets(
        [
            '**Pieces.** One row of the data is one piece that a customer bought. "Pieces" '
            "counts these rows.",
            "**Spend.** The prices of the pieces, added up. H&M scaled the prices and names no "
            "currency, so spend is not money. The page gives it as a share, as an index, or in "
            "the data's own price units.",
            "**Index.** A number that compares with an average, which is 100. An index of 120 "
            "is 20% above the average.",
            f"**Week.** From Wednesday to Tuesday, named by its first day. The data holds "
            f"{len(weeks)} full weeks. Its first week is not full: it ends on "
            f"{day_text(short_week[0]['last_day'])}, and the weekly charts leave it out.",
            f"**Year 1 and year 2.** Year 1 runs from {day_text(year['first_day_year_1'])} to "
            f"{day_text(end_of_year_1)}, and year 2 from {day_text(year['first_day_year_2'])} "
            f"to {day_text(weeks[-1]['last_day'])}. Each has 52 full weeks. The years are "
            f"counted back from the last day of the data, so they start in late September.",
            "**Shopping day.** Everything one customer bought on one day. The data has no "
            "order number, so this is the closest thing to a basket.",
            "**The whole data.** The two years and the short first week together. Questions 5, "
            "7, 8 and 9 and the customer table of question 3 count every purchase of the data. "
            "The other answers say which weeks they use.",
            "**Sales channel 1 and 2.** The data has two channels and does not say which is "
            "the shop and which is online.",
            f"**Spring 2020.** For {len(nothing)} weeks, from "
            f"{day_text(nothing[0]['week_start'])} to {day_text(nothing[-1]['last_day'])}, "
            f"nothing was sold through channel 1. Results that rest on these weeks say so.",
            f"**Small groups.** No table shows a count of 1 to {SMALLEST_GROUP - 1} customers. "
            f"For that reason the split by channel is left empty for one week, the week from "
            f"{week_from(hidden[0])}.",
            "**Purchases only.** The data holds no browsing, no discounts, no returns and no "
            "stock. So the page can say what was sold and when. It cannot say why.",
        ]
    )


def render(tables: Tables, run: str) -> str:
    """The whole page as text."""
    answers = [question(tables) for question in QUESTIONS]
    purchases = one(tables["baskets_by_channel"], "channel_use", "All shopping days")["pieces"]
    customers = total(tables["customers_by_channel_use"], "customers")
    summary = table(
        ["No.", "Question", "Answer in short"],
        [
            [str(number), f"[{answer.question}](#{anchor(number, answer.question)})", answer.short]
            for number, answer in enumerate(answers, start=1)
        ],
        words=3,
    )
    blocks = [
        "# What the purchases say: ten business questions",
        "<!-- This page is written by src/retail/reports/findings.py from the saved result\n"
        "     tables. Change that file and run it again. Do not change this page by hand. -->",
        wrap(
            f"Ten questions that a marketing team would ask before anyone builds a model, "
            f"answered with SQL on the full data: {whole(purchases)} purchases by "
            f"{whole(customers)} customers in two years. Each answer is a small table of totals "
            f"that BigQuery worked out. Every result on this page is read from those tables by "
            f"code, and none is typed by hand."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it."
        ),
        "## The answers in short",
        summary,
        "## How to read the numbers",
        how_to_read(tables),
    ]
    for number, answer in enumerate(answers, start=1):
        blocks += [f"## {number}. {answer.question}", answer.body]
    blocks += [
        "## What this page cannot say",
        bullets(
            [
                "**Why something happened.** The data holds purchases only. A peak can be a "
                "sale, a season or a new range, and the data does not say which.",
                "**Money and profit.** Spend is in scaled price units, and the data holds no "
                "costs.",
                "**Which channel is the shop.** See question 3.",
                "**What a discount changes.** The data holds no discounts. That is why the "
                "project answers the discount question with a real test from another company, "
                "and keeps it apart from these customers.",
            ]
        ),
        "## How this page is made",
        bullets(
            [
                "dbt builds one small result table for each answer, in the dataset "
                "`reporting`. The SQL is in [dbt/models/reporting](../dbt/models/reporting), "
                "and each file starts with a note in plain words.",
                "Checks make sure that every result table adds up to the clean tables it is "
                "built from. A second test works out every result table once more in plain "
                "Python and compares the two.",
                f'The job "Build the tables" builds the tables from the full data. The job '
                f'"Print the answers" then prints them: [this run]({REPOSITORY}/actions/runs/'
                f"{run}). Before it prints, it makes sure that each table is a small table of "
                f"totals, with no count of 1 to {SMALLEST_GROUP - 1} customers.",
                f"The printed tables are saved in [{FOLDER.as_posix()}](../{FOLDER.as_posix()}), "
                f"each with a fingerprint, so a number changed by hand is noticed.",
                "`uv run python -m retail.reports.findings` draws the charts and writes this "
                "page from the saved tables. A test writes the page once more and compares, so "
                "the page and the tables cannot drift apart.",
            ]
        ),
        wrap("[decisions.md](decisions.md) says why the questions are counted the way they are."),
    ]
    return "\n\n".join(blocks) + "\n"


def anchor(number: int, question: str) -> str:
    """The address of a heading on the page, as GitHub makes it."""
    words = re.sub(r"[^a-z0-9 -]", "", f"{number}. {question}".lower())
    return words.replace(" ", "-")


def main() -> int:
    try:
        tables, run = saved_answers()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
