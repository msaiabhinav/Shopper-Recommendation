"""Write the page of the markdown check: can a reduced price be read from the prices?

    uv run python -m retail.reports.markdown_page

draws the charts (markdown_charts.py) and writes docs/markdown_check.md. Both are made from
the saved result tables in reports/markdown_check and reports/business_questions
(collect_answers.py), and from nothing else.

The verdict is not written here. markdown_check.py works it out from the tables, with limits
that were fixed before the tables were built from the data for the first time.

As on the findings page, no result is typed by hand. A sentence also says things that are
not numbers, such as "the highest week" or "more than a quarter". Each such claim is tested
against the tables before the sentence is written (the function "holds" of findings.py). If
the tables one day no longer support a sentence, this file stops, names the sentence and
writes nothing. Then a person has to look at the numbers and write the sentence anew.
"""

from __future__ import annotations

import sys
from pathlib import Path

from retail.reports import findings, markdown_charts
from retail.reports.answers import BUSINESS_QUESTIONS, MARKDOWN_CHECK, AnswersError
from retail.reports.charts import day_text, in_words
from retail.reports.collect_answers import saved_answers
from retail.reports.findings import (
    REPOSITORY,
    FindingsError,
    black_friday,
    bullets,
    holds,
    share,
    table,
    whole,
    wrap,
)
from retail.reports.markdown_check import (
    ABOVE_AT_LEAST_PERCENT,
    EARLY_SHARE_AT_MOST_OF_LATE,
    EARLY_WEEKS,
    LATE_FROM_WEEK,
    ON_REDUCED_DAYS_AT_LEAST,
    REDUCED_AT_MOST_PERCENT,
    REGULAR_PRICE_TOP_PERCENT,
    PassLine,
    pass_lines,
    verdict,
)

PAGE = Path("docs/markdown_check.md")
# The commit that holds the rules of the check, and the first run of "Build the tables" after
# it. The commit was pushed before that run started, and no price table existed before it.
RULES_COMMIT = "513c84cc963f57056ed8dab085e517a32adf5b0a"
FIRST_BUILD = "51862263852"
# A product day is busy from so many pieces on (markdown_same_day.sql).
BUSY_FROM = 10
# What the page shows next to the limit of the check, to show how much hangs on that limit.
ANOTHER_LIMIT = 90

Row = dict[str, object]
Rows = list[Row]
Tables = dict[str, Rows]


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def picture(name: str, what_it_shows: str) -> str:
    """A chart on the page. The words are read out to someone who cannot see the picture."""
    return f"![{what_it_shows}](../{markdown_charts.FOLDER.as_posix()}/{name}.png)"


def sources(*names: str) -> str:
    """The line under a part of the page: where its numbers and its SQL are."""
    folder = MARKDOWN_CHECK.folder.as_posix()
    files = [f"[{name}.csv](../{folder}/{name}.csv)" for name in names]
    queries = [f"[{name}.sql](../dbt/models/reporting/{name}.sql)" for name in names]
    return wrap(f"The numbers: {in_words(files)}. The SQL: {in_words(queries)}.")


def added_up(rows: Rows, column: str) -> int:
    return sum(row[column] for row in rows)


def part(rows: Rows, top: str, bottom: str) -> float:
    """One column added up, as a share of another."""
    return added_up(rows, top) / added_up(rows, bottom)


def yes_or_no(holds_true: bool) -> str:
    return "Yes" if holds_true else "No"


def line_number(lines: list[PassLine], number: int) -> PassLine:
    found = [line for line in lines if line.number == number]
    holds(len(found) == 1, f"There is exactly one pass line {number}.")
    return found[0]


def points(difference: float) -> str:
    """A difference between two shares: 0.0294 as 2.9."""
    return f"{100 * difference:.1f}"


def in_a_word(number: int) -> str:
    """A small number as a word: 2 as "two"."""
    words = ("none", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
    return words[number] if 0 <= number < len(words) else str(number)


# ----------------------------------------------------------------------------------------
# The parts of the page
# ----------------------------------------------------------------------------------------


def found_in_words(line: PassLine) -> str:
    """What the tables say about one pass line, for the table at the top of the page."""
    figures = line.figures
    holds(None not in figures.values(), f"Pass line {line.number} has figures to be judged on.")
    if line.number == 1:
        return share(figures["reduced"])
    if line.number == 2:
        return share(figures["same_answer"])
    if line.number == 3:
        return share(figures["on_reduced_days"])
    most = EARLY_SHARE_AT_MOST_OF_LATE * figures["late"]
    return (
        f"{share(figures['early'])} in the first {EARLY_WEEKS} weeks and "
        f"{share(figures['late'])} from week {LATE_FROM_WEEK} on. Half of the later share is "
        f"{share(most)}"
    )


def in_short(tables: Tables, lines: list[PassLine]) -> str:
    said_yes = verdict(lines)
    held = [line for line in lines if line.holds]
    reduced = line_number(lines, 1).figures["reduced"]
    same = line_number(lines, 2).figures["same_answer"]
    on_reduced_days = line_number(lines, 3).figures["on_reduced_days"]
    early = line_number(lines, 4).figures["early"]
    # The words below are written for the answer that the tables gave. Another answer needs
    # other words, written by a person who has looked at the numbers.
    holds(not said_yes, 'The answer of the check is "no".')
    holds(
        [line.number for line in held] == [1, 2],
        "Pass lines 1 and 2 hold, and pass lines 3 and 4 do not.",
    )
    holds(early > 0.25, "More than a quarter of a new product's first pieces were reduced.")
    summary = table(
        ["No.", "Pass line", 'What a "yes" needs', "Found", "Holds"],
        [
            [str(line.number), line.name, line.needs, found_in_words(line), yes_or_no(line.holds)]
            for line in lines
        ],
        words=5,
    )
    return "\n\n".join(
        [
            wrap(
                f"**No.** Reduced prices can be seen in the data, but a reduced price is not "
                f"always a markdown. {in_a_word(len(held)).capitalize()} of the "
                f'{in_a_word(len(lines))} pass lines hold, and a "yes" needed all of them.'
            ),
            summary,
            bullets(
                [
                    f"**Reduced prices are there to see.** {share(reduced)} of all pieces cost "
                    f"{REDUCED_AT_MOST_PERCENT} percent or less of the regular price of their "
                    f"product. Three ways of finding that regular price give the same answer "
                    f"for {share(same)} of the pieces.",
                    f"**But a low price is not always a price for everybody.** On the busy days "
                    f"of a product, {share(1 - on_reduced_days)} of its reduced pieces were "
                    f"bought on a day when the most common price of that product was not a "
                    f"reduced one.",
                    f"**And a low price does not wait for the end of a product's life.** In the "
                    f"first {EARLY_WEEKS} weeks of a new product, {share(early)} of its pieces "
                    f"were already bought at a reduced price.",
                ]
            ),
            wrap(
                "So the price column mixes at least two things: a price cut for everybody, such "
                "as a sale, and a lower price that only some buyers got on a day. The prices "
                "alone cannot keep the two apart, and the data does not say what the second "
                "kind is."
            ),
            wrap(
                '**What follows.** The design builds a "markdown habit" for each customer in '
                "step 3.3 only if this check passes. It did not pass, so that habit is not "
                "built as it was designed. The owner of the project decides at stage 3 whether "
                "something narrower takes its place. Until then nothing is built on these "
                "labels. The [last part of this page](#what-follows-for-the-project) says more."
            ),
        ]
    )


def rules_first() -> str:
    return wrap(
        f'What "reduced" means and what a "yes" needs was written down before the price tables '
        f"existed. [This commit]({REPOSITORY}/commit/{RULES_COMMIT}) holds the rules, and "
        f"[this run]({REPOSITORY}/actions/runs/{FIRST_BUILD}) built the tables from the full "
        f"data for the first time, after it. The order matters. Somebody who sees the numbers "
        f"first can always find limits that make them look good. No limit was changed after "
        f"the result was known. [decisions.md](decisions.md) has every rule with its reason."
    )


def how_it_is_found() -> str:
    return bullets(
        [
            f"**Regular price.** The data names none. So the pieces of a product are put in a "
            f"line, from the highest price to the lowest. The regular price is the price that "
            f"the first {REGULAR_PRICE_TOP_PERCENT} percent of the line reached: at least a "
            f"tenth of the pieces were sold at that price or above it. The page calls this way "
            f'"top tenth".',
            f"**Reduced.** A price is compared with the regular price as a whole percentage. A "
            f"piece is reduced if it cost {REDUCED_AT_MOST_PERCENT} percent of the regular price "
            f"or less.",
            f"**Two other ways.** The regular price is also found as the highest price the "
            f"product was ever sold at, and as its most common price in its first {EARLY_WEEKS} "
            f"weeks on sale. Pass line 2 compares the three.",
            f"**Product day.** One product in one sales channel on one day. Its price of the "
            f"day is its most common price on that day. A product day is busy from {BUSY_FROM} "
            f"pieces on, and it is a reduced day if its price of the day is itself reduced.",
            "**Week of a product's life.** Counted from the week of its first sale in the data, "
            "which is week 0. Only products first sold in year 2 are followed: they were not "
            "sold in the year of data before, so their first sale is likely to be their start.",
            "**Year 1 and year 2.** The two years of the data, of 52 full weeks each, as on the "
            "[findings page](findings.md#how-to-read-the-numbers).",
        ]
    )


def what_the_prices_look_like(tables: Tables) -> str:
    levels = sorted(tables["markdown_price_levels"], key=lambda row: row["price_levels_order"])
    depth = sorted(tables["markdown_depth"], key=lambda row: row["percent_of_regular_price"])
    one_price, many_prices = levels[0], levels[-1]
    holds(
        one_price["price_levels"] == "1 price"
        and many_prices["price_levels"] == "More than 20 prices",
        "The table of price levels runs from one price to more than 20 prices.",
    )
    holds(many_prices["share_of_pieces"] > 0.9, "Most pieces belong to products with many prices.")

    def pieces_from(low: int, high: int) -> float:
        rows = [row for row in depth if low <= row["percent_of_regular_price"] <= high]
        return added_up(rows, "pieces") / added_up(depth, "pieces")

    highest = depth[-1]["percent_of_regular_price"]
    holds(
        highest == ABOVE_AT_LEAST_PERCENT, "The last row adds up the prices above the regular one."
    )
    reduced = pieces_from(0, REDUCED_AT_MOST_PERCENT)
    about_regular = pieces_from(REDUCED_AT_MOST_PERCENT + 1, ABOVE_AT_LEAST_PERCENT - 1)
    above = pieces_from(ABOVE_AT_LEAST_PERCENT, highest)

    # Half of the reduced pieces cost this percentage of the regular price or less.
    reduced_rows = markdown_charts.reduced_rows(tables)
    passed, middle = 0, None
    for row in reduced_rows:
        passed += row["pieces"]
        if 2 * passed >= added_up(reduced_rows, "pieces"):
            middle = row["percent_of_regular_price"]
            break

    steps = [
        row["percent_of_regular_price"] for row in markdown_charts.most_common_reductions(tables)
    ]
    holds(
        all(step % 10 == 0 for step in steps),
        "The reduced prices with the most pieces stand at whole tens of percent.",
    )
    by_percent = {row["percent_of_regular_price"]: row["pieces"] for row in depth}
    holds(
        all(
            by_percent[step] > 3 * max(by_percent.get(step - 1, 0), by_percent.get(step + 1, 0))
            for step in steps
        ),
        "Each of these prices holds far more pieces than the percentages next to it.",
    )
    with_another_limit = pieces_from(0, ANOTHER_LIMIT)
    holds(with_another_limit < reduced, "A lower limit counts fewer pieces as reduced.")

    level_table = table(
        ["Sold at", "Products", "Share of the products", "Share of all pieces"],
        [
            [
                row["price_levels"],
                whole(row["products"]),
                share(row["share_of_products"]),
                share(row["share_of_pieces"]),
            ]
            for row in levels
        ],
    )
    return "\n\n".join(
        [
            "### Most pieces belong to products with many prices",
            level_table,
            wrap(
                f"{whole(one_price['products'])} products, {share(one_price['share_of_products'])} "
                f"of those that were ever sold, had one price only. No reduced price can show "
                f"on them, but they hold only {share(one_price['share_of_pieces'])} of the "
                f"pieces. {share(many_prices['share_of_pieces'])} of all pieces belong to "
                f"products that were sold at more than 20 different prices."
            ),
            sources("markdown_price_levels"),
            "### Reduced prices stand at round steps",
            picture(
                "prices_below_regular",
                f"Column chart of the pieces that were bought at a reduced price, by the price "
                f"paid as a whole percentage of the product's regular price, from 0 to "
                f"{REDUCED_AT_MOST_PERCENT} percent. Most columns are low. A few stand far above "
                f"their neighbours, at {in_words([str(step) for step in sorted(steps)])} percent.",
            ),
            wrap(
                f"{share(about_regular)} of all pieces cost about the regular price of their "
                f"product: between {REDUCED_AT_MOST_PERCENT + 1} and "
                f"{ABOVE_AT_LEAST_PERCENT - 1} percent of it. {share(above)} cost more. The "
                f"other {share(reduced)} were reduced, and the chart shows how far. Half of the "
                f"reduced pieces cost {middle} percent of the regular price or less."
            ),
            wrap(
                f"The reduced prices do not spread out evenly. They pile up at round steps: the "
                f"{in_a_word(len(steps))} percentages with the most pieces are "
                f"{in_words([str(step) for step in steps])}, which are cuts of "
                f"{in_words([str(100 - step) for step in steps])} percent. A list price with "
                f"round cuts would look like this. The data does not say that the prices came "
                f"about that way."
            ),
            wrap(
                f"How much hangs on the limit of {REDUCED_AT_MOST_PERCENT} percent? With a limit "
                f"of {ANOTHER_LIMIT} percent, {share(with_another_limit)} of the pieces would "
                f"count as reduced, in place of {share(reduced)}. The limit stays where it was "
                f"set before the numbers were known."
            ),
            sources("markdown_depth"),
        ]
    )


def pass_line_1(tables: Tables, line: PassLine) -> str:
    channels = sorted(tables["markdown_by_channel"], key=lambda row: row["sales_channel"])
    holds(line.holds, "Pass line 1 holds.")
    holds(
        [row["sales_channel"] for row in channels] == [1, 2]
        and channels[0]["share_reduced"] > channels[1]["share_reduced"],
        "Reduced pieces are more common in sales channel 1 than in channel 2.",
    )
    return "\n\n".join(
        [
            wrap(f"{line.needs} {line.why}"),
            wrap(
                f"**Found: {share(line.figures['reduced'])}. The line holds.** The share is "
                f"higher in sales channel 1 than in channel 2. The data does not say which of "
                f"the two is the shop and which is online."
            ),
            table(
                [
                    "Sales channel",
                    "Share of all pieces",
                    "Reduced pieces, as a share of the channel",
                ],
                [
                    [
                        str(row["sales_channel"]),
                        share(row["share_of_pieces"]),
                        share(row["share_reduced"]),
                    ]
                    for row in channels
                ],
            ),
            sources("markdown_depth", "markdown_by_channel"),
        ]
    )


def pass_line_2(tables: Tables, line: PassLine) -> str:
    methods = sorted(tables["markdown_methods"], key=lambda row: -row["pieces"])
    holds(line.holds, "Pass line 2 holds.")

    def pieces_of(top_tenth: bool, highest: bool, early: bool) -> float:
        rows = [
            row
            for row in methods
            if (
                row["reduced_by_top_tenth"],
                row["reduced_by_highest_price"],
                row["reduced_by_early_price"],
            )
            == (top_tenth, highest, early)
        ]
        holds(len(rows) == 1, "Each of the five combinations of the three answers has a row.")
        return rows[0]["share_of_pieces"]

    never, always = pieces_of(False, False, False), pieces_of(True, True, True)
    only_highest = pieces_of(False, True, False)
    not_early = pieces_of(True, True, False)
    not_top_tenth = pieces_of(False, True, True)
    holds(len(methods) == 5, "Five combinations of the three answers occur.")

    def word(reduced: bool) -> str:
        return "reduced" if reduced else "not reduced"

    return "\n\n".join(
        [
            wrap(f"{line.needs} {line.why}"),
            wrap(
                f"**Found: {share(line.figures['same_answer'])}. The line holds.** "
                f"{share(never)} of all pieces are not reduced whichever way is used, and "
                f"{share(always)} are reduced whichever way is used."
            ),
            table(
                ["Top tenth", "Highest price", "Early price", "Share of all pieces"],
                [
                    [
                        word(row["reduced_by_top_tenth"]),
                        word(row["reduced_by_highest_price"]),
                        word(row["reduced_by_early_price"]),
                        share(row["share_of_pieces"]),
                    ]
                    for row in methods
                ],
                words=3,
            ),
            wrap(
                f"Where the three differ: for {share(only_highest)} of the pieces only the "
                f"highest price says reduced. For {share(not_early)} the early price says not "
                f"reduced, and the other two say reduced. For {share(not_top_tenth)} the top "
                f"tenth says not reduced, and the other two say reduced. A piece that is reduced "
                f"against a lower regular price is always reduced against the highest price as "
                f"well, so no other combination can occur."
            ),
            sources("markdown_methods"),
        ]
    )


def pass_line_3(tables: Tables, line: PassLine) -> str:
    sizes = sorted(tables["markdown_same_day"], key=lambda row: row["day_size_order"])
    busy = [row for row in sizes if row["is_busy_day"]]
    busiest = sizes[-1]
    on_reduced_days = line.figures["on_reduced_days"]
    holds(not line.holds, "Pass line 3 does not hold.")
    holds(
        [row["day_size"] for row in busy]
        == [f"{BUSY_FROM} to 19 pieces", "20 to 49 pieces", "50 pieces or more"],
        f"The busy days are the three sizes from {BUSY_FROM} pieces on.",
    )
    at_day_price = part(busy, "pieces_at_day_price", "pieces")
    holds(0.78 <= at_day_price <= 0.82, "About four pieces in five cost the price of the day.")
    with_one_price = part(busy, "product_days_with_one_price", "product_days")
    holds(with_one_price < 0.2, "On a busy day the buyers of a product seldom all paid the same.")
    holds(
        busiest["share_on_reduced_days"] >= ON_REDUCED_DAYS_AT_LEAST
        and all(row["share_on_reduced_days"] < ON_REDUCED_DAYS_AT_LEAST for row in busy[:-1]),
        "Only the busiest days reach the share that the line needs.",
    )
    reduced_on_busy_days = added_up(busy, "reduced_pieces")
    elsewhere = reduced_on_busy_days - added_up(busy, "reduced_pieces_on_reduced_days")
    size_table = table(
        [
            "Pieces of the product on the day",
            "Product days",
            "Days with one price only",
            "Pieces at about the price of the day",
            "Reduced pieces bought on a reduced day",
        ],
        [
            [
                row["day_size"],
                whole(row["product_days"]),
                share(row["share_with_one_price"]),
                share(row["share_at_day_price"]),
                share(row["share_on_reduced_days"]),
            ]
            for row in sizes
        ],
    )
    return "\n\n".join(
        [
            wrap(f"{line.needs} {line.why}"),
            wrap(
                "The check reads this from the price of the day: the most common price of the "
                "product in one sales channel on that day. The day counts if that price is "
                "itself a reduced one."
            ),
            wrap(
                f"**Found: {share(on_reduced_days)}. The line needs "
                f"{share(ON_REDUCED_DAYS_AT_LEAST, 0)}, so it does not hold.**"
            ),
            size_table,
            bullets(
                [
                    f"On a day with one piece, that piece is the price of the day. So the first "
                    f"row proves nothing, and the pass line reads only the busy days, from "
                    f"{BUSY_FROM} pieces on: {whole(added_up(busy, 'product_days'))} product "
                    f"days with {share(added_up(busy, 'pieces') / added_up(sizes, 'pieces'))} "
                    f"of all pieces.",
                    f"Even on a busy day the buyers of a product seldom all paid the same. On "
                    f"{share(with_one_price)} of the busy product days every piece had one "
                    f"price.",
                    f"{share(at_day_price)} of the pieces of a busy day cost about the price of "
                    f"the day, which means within {REDUCED_AT_MOST_PERCENT + 1} and "
                    f"{ABOVE_AT_LEAST_PERCENT - 1} percent of it. One piece in five did not.",
                    f"Of the {whole(reduced_on_busy_days)} reduced pieces on busy days, "
                    f"{share(on_reduced_days)} were bought on a reduced day. The other "
                    f"{whole(elsewhere)} were bought at a reduced price on a day when the most "
                    f"common price of their product was not reduced.",
                    f"Only on the busiest days, with 50 pieces or more, is the share above the "
                    f"line: {share(busiest['share_on_reduced_days'])}.",
                ]
            ),
            sources("markdown_same_day"),
        ]
    )


def pass_line_4(tables: Tables, line: PassLine) -> str:
    weeks = sorted(tables["markdown_by_weeks_on_sale"], key=lambda row: row["weeks_on_sale"])
    by_week = {row["weeks_on_sale"]: row for row in weeks}
    early, late = line.figures["early"], line.figures["late"]
    most = EARLY_SHARE_AT_MOST_OF_LATE * late
    few = markdown_charts.weeks_with_few_products(tables)
    holds(not line.holds, "Pass line 4 does not hold.")
    holds(EARLY_SHARE_AT_MOST_OF_LATE == 0.5, 'Pass line 4 asks for "at most half".')
    holds(early > most, "The early share is above half of the late share.")
    holds(
        all(by_week[week]["share_reduced"] > 0.25 for week in range(EARLY_WEEKS)),
        "In each of the first weeks more than a quarter of the pieces were reduced.",
    )
    holds(
        by_week[LATE_FROM_WEEK]["share_reduced"] > by_week[1]["share_reduced"] + 0.15,
        "The share of reduced pieces rises with the age of a product.",
    )
    holds(
        bool(few) and few == list(range(few[0], weeks[-1]["weeks_on_sale"] + 1)),
        "The weeks with few products are the last weeks.",
    )
    holds(
        all(
            0.45 <= by_week[week]["share_reduced"] <= 0.55
            for week in range(LATE_FROM_WEEK, 2 * LATE_FROM_WEEK + 1)
        ),
        f"From week {LATE_FROM_WEEK} to week {2 * LATE_FROM_WEEK} the share stays near a half.",
    )
    return "\n\n".join(
        [
            wrap(f"{line.needs} {line.why}"),
            wrap(
                f"**Found: {share(early)} in the first {EARLY_WEEKS} weeks and {share(late)} "
                f"from week {LATE_FROM_WEEK} on. Half of the later share is {share(most)}, so "
                f"the line does not hold. It misses by {points(early - most)} percentage "
                f"points.**"
            ),
            picture(
                "reduced_by_weeks_on_sale",
                f"Line chart of the share of pieces bought at a reduced price in each week of a "
                f"product's life, for products first sold in year 2. The line is flat for the "
                f"first weeks, rises until about week {LATE_FROM_WEEK} and then stays near a "
                f"half for at least another {LATE_FROM_WEEK} weeks. Two grey bands mark the "
                f"first {EARLY_WEEKS} weeks and the weeks from week {LATE_FROM_WEEK} on, each "
                f"with its share.",
            ),
            bullets(
                [
                    f"{whole(by_week[0]['products'])} products were first sold in year 2. The "
                    f"chart follows them through the weeks of their life.",
                    f"The share does rise with the age of a product: from "
                    f"{share(by_week[1]['share_reduced'])} in week 1 to "
                    f"{share(by_week[LATE_FROM_WEEK]['share_reduced'])} in week "
                    f"{LATE_FROM_WEEK}.",
                    f"But more than a quarter of the pieces were reduced from the first week "
                    f"on: {share(by_week[0]['share_reduced'])} in week 0, the week of the first "
                    f"sale. A markdown that clears what is left of a product would not start "
                    f"there.",
                    f"From week {few[0]} on, fewer than {whole(markdown_charts.FEW_PRODUCTS)} "
                    f"products are left, so the end of the line rests on few pieces.",
                ]
            ),
            sources("markdown_by_weeks_on_sale"),
        ]
    )


def through_the_year(tables: Tables) -> str:
    years = (1, 2)
    of_year = {year: markdown_charts.weeks_of_year(tables, year) for year in years}
    holds(all(len(of_year[year]) == 52 for year in years), "Each year has 52 weeks.")
    whole_year = {year: part(of_year[year], "reduced_pieces", "pieces") for year in years}
    highest = {year: max(of_year[year], key=lambda week: week["share_reduced"]) for year in years}
    lowest = {year: min(of_year[year], key=lambda week: week["share_reduced"]) for year in years}
    friday = {year: black_friday(of_year[year][0]["week_start"].year) for year in years}
    holds(
        all(0 <= (friday[year] - highest[year]["week_start"]).days <= 6 for year in years),
        "In both years the week with the highest share of reduced pieces holds Black Friday.",
    )
    holds(whole_year[2] > whole_year[1], "Year 2 has a higher share of reduced pieces than year 1.")

    # The week of each year in which the most pieces were sold, from the findings page.
    sales = {week["week_start"]: week for week in tables["kpi_weekly"]}
    most_pieces = {
        year: max(of_year[year], key=lambda week: sales[week["week_start"]]["pieces_index"])
        for year in years
    }
    holds(
        all(most_pieces[year]["week_start"].month == 6 for year in years),
        "In both years the week with the most pieces starts in June.",
    )
    holds(
        all(most_pieces[year]["share_reduced"] > whole_year[year] for year in years),
        "In the week with the most pieces, more pieces were reduced than over the whole year.",
    )
    closed = [week for week in of_year[2] if sales[week["week_start"]]["pieces_channel_1"] == 0]
    holds(
        bool(closed)
        and all(
            week["week_start"].year == 2020 and week["week_start"].month in (3, 4, 5)
            for week in closed
        ),
        "The weeks of year 2 in which nothing was sold through channel 1 are in spring 2020.",
    )
    question = findings.question_1(tables).question
    return "\n\n".join(
        [
            wrap(
                "This part is not a pass line. It shows what the reduced prices move with, and "
                "it answers a question that the findings page left open."
            ),
            picture(
                "reduced_by_week_of_year",
                f"Line chart of the share of each week's pieces that were bought at a reduced "
                f"price, with one line for each year of the data. Both lines move between about "
                f"{share(min(lowest[year]['share_reduced'] for year in years), 0)} and "
                f"{share(max(highest[year]['share_reduced'] for year in years), 0)}, and each "
                f"has its highest point in late November.",
            ),
            bullets(
                [
                    f"Over year 1, {share(whole_year[1])} of the pieces were bought at a reduced "
                    f"price. Over year 2 it was {share(whole_year[2])}.",
                    f"In both years the highest week is the week with Black Friday: "
                    f"{share(highest[1]['share_reduced'])} in the week from "
                    f"{day_text(highest[1]['week_start'])} and "
                    f"{share(highest[2]['share_reduced'])} in the week from "
                    f"{day_text(highest[2]['week_start'])}.",
                    f"The lowest weeks are the week from {day_text(lowest[1]['week_start'])} "
                    f"with {share(lowest[1]['share_reduced'])} and the week from "
                    f"{day_text(lowest[2]['week_start'])} with "
                    f"{share(lowest[2]['share_reduced'])}.",
                    f"The findings page could not say whether the weeks with the most sales, in "
                    f"June, were a sale ([question 1](findings.md#{findings.anchor(1, question)}"
                    f")). In the week with the most pieces of each year, "
                    f"{share(most_pieces[1]['share_reduced'])} and "
                    f"{share(most_pieces[2]['share_reduced'])} of the pieces were bought at a "
                    f"reduced price. That is more than over the whole year in both years.",
                    f"Year 2 holds the {in_a_word(len(closed))} weeks of spring 2020 in which "
                    f"nothing was sold through channel 1. The chart marks them.",
                ]
            ),
            wrap(
                "So reduced prices come and go with the time of the year, and they are most "
                "common in the weeks of a sale that the calendar names. That fits the reading "
                "that many of them are price cuts for everybody. It does not change the answer: "
                "the two lines that did not hold ask how much else is mixed in."
            ),
            sources("markdown_weekly"),
        ]
    )


def cannot_say() -> str:
    return bullets(
        [
            "**Why a price was lower.** The data holds no discounts, no offers and no reasons. "
            '"Reduced" on this page means only this: clearly below the regular price of the '
            "product.",
            "**What the regular price really was.** It is found from the purchases themselves. "
            "A product that was reduced for the whole time of the data, or that sold fewer than "
            "a tenth of its pieces at its full price, gets a regular price that is too low.",
            "**What the lower price for some buyers is.** On many busy days a part of the "
            "buyers paid less than the most common price of the day. The data does not say who "
            "they were or why. It names no shop and no country either, so a price that differs "
            "from place to place would look just like this.",
            "**Anything about a customer.** This check is about prices. It does not ask whether "
            "a customer keeps buying reduced pieces.",
            "**Money.** The prices are scaled numbers without a currency. So the page compares "
            "each price with the regular price of its own product, as a percentage.",
        ]
    )


def what_follows() -> str:
    return bullets(
        [
            "**Half of step 3.3 is off as designed.** It was to say for each customer whether "
            'they mostly buy marked-down pieces, "only if step 1.3 passed". Step 1.3 did not '
            "pass. The other half of step 3.3, a one-page design of the test a retailer should "
            "run, is not touched.",
            "**The owner decides what takes its place, if anything.** One way is to leave the "
            "habit out. Another is a narrower label that counts only price cuts for everybody, "
            "on busy days when the most common price was reduced. That would be a new rule. It "
            "would be written down before its result is looked at, and its page would say that "
            "it is a second attempt. On 25 Dec 2026 the owner chose to decide this when the "
            "project reaches stage 3. Until then no label for reduced prices is used, also not "
            "by the models of stage 2.",
            "**The discount question does not rest on this check.** H&M's data cannot show what "
            "a discount changes, with or without this label. That question is answered with a "
            "real random test from another company, which is kept apart from these customers.",
            "**The check itself stays in the project.** A test whose answer was fixed in "
            'advance, and that then said "no", is a result.',
        ]
    )


def how_made(run: str) -> str:
    folder = MARKDOWN_CHECK.folder.as_posix()
    return bullets(
        [
            "dbt builds seven small result tables, in the dataset `reporting`. Their names "
            "start with `markdown_`, and the SQL is in "
            "[dbt/models/reporting](../dbt/models/reporting). The three steps that they share "
            "are in [dbt/models/intermediate](../dbt/models/intermediate): how the regular "
            "price is found, and when a price counts as reduced.",
            "Checks make sure that the seven tables hold every piece and agree with each other. "
            "A second test works out all seven once more in plain Python, on made-up rows that "
            "sit on each side of every limit, and compares the two.",
            f'The job "Build the tables" builds the tables from the full data. The job "Print '
            f'the answers" then prints them: [this run]({REPOSITORY}/actions/runs/{run}).',
            f"The printed tables are saved in [{folder}](../{folder}), each with a "
            f"fingerprint, so a number changed by hand is noticed.",
            "[markdown_check.py](../src/retail/reports/markdown_check.py) holds the limits of "
            "the four pass lines and works out the answer from the tables.",
            "`uv run python -m retail.reports.markdown_page` draws the charts and writes this "
            "page from the saved tables. A test writes the page once more and compares, so the "
            "page and the tables cannot drift apart.",
        ]
    )


def render(tables: Tables, run: str) -> str:
    """The whole page as text. "tables" holds both sets of saved result tables."""
    lines = pass_lines(tables)
    holds([line.number for line in lines] == [1, 2, 3, 4], "There are four pass lines.")
    pieces = added_up(tables["markdown_depth"], "pieces")
    products = added_up(tables["markdown_price_levels"], "products")
    blocks = [
        "# Can a markdown be read from the prices?",
        "<!-- This page is written by src/retail/reports/markdown_page.py from the saved\n"
        "     result tables. Change that file and run it again. Do not change this page by "
        "hand. -->",
        wrap(
            f"H&M's data has no column that says whether a piece was sold at a reduced price. "
            f"It holds the price that was paid, and nothing more about it. A later step of the "
            f"project wanted to say for each customer whether they mostly buy marked-down "
            f"pieces. That only works if a markdown can be told from a price. This page checks "
            f"it on the full data: {whole(pieces)} pieces of {whole(products)} products."
        ),
        wrap(
            "This is a personal project on the data that H&M published for a competition on "
            "Kaggle. H&M has no part in it."
        ),
        "## The answer in short",
        in_short(tables, lines),
        "## The rules were written first",
        rules_first(),
        "## How a reduced price is found",
        how_it_is_found(),
        "## What the prices look like",
        what_the_prices_look_like(tables),
    ]
    parts = (pass_line_1, pass_line_2, pass_line_3, pass_line_4)
    for line, write in zip(lines, parts, strict=True):
        blocks += [f"## Pass line {line.number}: {line.name.lower()}", write(tables, line)]
    blocks += [
        "## When in the year were pieces bought at a reduced price?",
        through_the_year(tables),
        "## What this check cannot say",
        cannot_say(),
        "## What follows for the project",
        what_follows(),
        "## How this page is made",
        how_made(run),
    ]
    return "\n\n".join(blocks) + "\n"


def saved_tables() -> tuple[Tables, str]:
    """Both sets of saved result tables together, and the run on GitHub they come from."""
    markdown, run = saved_answers(MARKDOWN_CHECK)
    business, other_run = saved_answers(BUSINESS_QUESTIONS)
    if run != other_run:
        raise AnswersError("The two sets of saved tables do not come from the same run.")
    return {**business, **markdown}, run


def main() -> int:
    try:
        tables, run = saved_tables()
        page = render(tables, run)
    except (AnswersError, FindingsError) as problem:
        print(f"Stopped: {problem}")
        return 1
    drawn = markdown_charts.draw_all(tables)
    PAGE.write_text(page, encoding="utf-8")
    print(f"Drew {len(drawn)} charts in {markdown_charts.FOLDER} and wrote {PAGE}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
