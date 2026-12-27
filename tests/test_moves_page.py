"""The page on the moves between the groups is written by code, whatever the tables say.

The page of step 2B.2 (docs/customer_moves.md) says where the customers of each group stand
a year later, and whether the order of the groups lasts a year, by a check that was written
down before any move was counted. Nobody knew the answer before the tables had been built
from the full data. So the code that writes the page has a sentence for either outcome, and
these tests try each of them. They were written before any result was printed.

Two kinds of made-up tables are used here.

The first are the result tables of the made-up world (tests/conftest.py): a few hundred
made-up customers who buy by chance. That world is small. Many of its counts are 1 to 9
customers and are left empty. The page has to cope with that.

The second is a small world that is written out below, pair by pair. Every count in it is
nobody or at least ten customers, as it is likely to be in the real data, so every sentence
of the page can be written. Some tests change a number in a copy of it, to bring about an
outcome or to see that the page then refuses to be written.

Every number that is written out in this file is made up or changed on purpose. None is a
result, and none is kept. The last part reads the real figures from the saved tables.
"""

from __future__ import annotations

import copy
import re
import shutil
import struct
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest
import yaml
from local_bench import DBT_PROJECT

from retail.reports import (
    charts,
    findings,
    groups_charts,
    markdown_charts,
    model_charts,
    moves_charts,
    moves_page,
    replay_charts,
    target_charts,
)
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    CUSTOMER_MOVES,
    SMALLEST_GROUP,
    AnswersError,
    as_csv,
    check_table,
    from_csv,
    in_order,
)
from retail.reports.collect_answers import SOURCE_FILE, saved_answers
from retail.reports.customer_groups import (
    BACK,
    FREQUENT,
    GONE,
    NEW,
    NO_PURCHASE_YET,
    OCCASIONAL,
    REGULAR,
    SLIPPING_AWAY,
)
from retail.reports.customer_moves import (
    EARLIER_GROUP_ORDER,
    EARLIER_GROUPS,
    GONE_OR_NO_PURCHASE_YET,
    LATER_GROUPS,
    NEW_OR_BACK,
    ORDER_OF_FREQUENT,
    ORDER_OF_GONE,
    THE_ORDER_DOES_NOT_LAST,
    THE_ORDER_LASTS,
    the_check,
)
from retail.reports.findings import FindingsError, share, whole
from retail.reports.groups_charts import NO_CUSTOMERS, NOT_SHOWN, NOTHING_TO_COUNT
from retail.reports.groups_page import WHY_NOT_SHOWN as WHY_A_FIGURE_IS_NOT_SHOWN
from retail.reports.moves_charts import EARLIER_DAY, LATER_DAY

ROOT = Path(__file__).parents[1]
PNG_START = b"\x89PNG\r\n\x1a\n"
# A run on GitHub has a number. The made-up tables come from no run.
NO_RUN = "1"
SETTINGS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]

HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## The two days",
    "## The groups on each of the two days",
    "## Where the customers of each group went",
    "## The check: does the order of the groups last a year?",
    "## Where the customers of each group came from",
    "## What each group did in the year between",
    '## How to read the group "Gone or No purchase yet"',
    "## What this page cannot say",
    "## What the owner of the project can change",
    "## What comes next",
    "## How this page is made",
]

# ----------------------------------------------------------------------------------------
# The made-up world of the other tests
# ----------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def made_up(built_world) -> dict:
    """The result tables of the made-up world, read as the saved tables are read."""
    tables = {}
    with duckdb.connect(str(built_world[0]), read_only=True) as connection:
        for table_set in (BUSINESS_QUESTIONS, CUSTOMER_MOVES):
            for table in table_set.tables:
                answer = connection.execute(f"select * from reporting.{table.name}")
                names = [column[0] for column in answer.description]
                # In the order of its key, written as text and read back, as a saved table is.
                names, rows = from_csv(as_csv(names, in_order(table, names, answer.fetchall())))
                tables[table.name] = [dict(zip(names, row, strict=True)) for row in rows]
    return tables


def in_one_line(text: str) -> str:
    return " ".join(text.split())


def page_of(tables: dict) -> str:
    return in_one_line(moves_page.render(tables, NO_RUN))


def table_rows(tables: dict) -> list[str]:
    """The rows of the tables of the page, each as it is written: on one line."""
    page = moves_page.render(tables, NO_RUN)
    return [line for line in page.splitlines() if line.startswith("|")]


def width_and_height(picture: Path) -> tuple[int, int]:
    """The size of a PNG picture in dots. It is written right after the start of the file."""
    start = picture.read_bytes()[:24]
    assert start[:8] == PNG_START, f"{picture.name} is not a PNG picture"
    return struct.unpack(">II", start[16:24])


# ----------------------------------------------------------------------------------------
# A small world in which every count is nobody or at least ten customers
# ----------------------------------------------------------------------------------------

# How many made-up customers went from each group of the earlier day (a row) to each group
# of the later day (a column, in the order of LATER_GROUPS). Nobody who bought in year 1 is
# "New" or in "No purchase yet" a year later.
MOVES = {
    FREQUENT: [300, 160, 30, 0, 10, 20, 40, 0],
    REGULAR: [120, 600, 300, 0, 50, 250, 380, 0],
    OCCASIONAL: [20, 250, 500, 0, 90, 400, 940, 0],
    NEW_OR_BACK: [15, 130, 220, 0, 40, 160, 335, 0],
    SLIPPING_AWAY: [10, 90, 260, 0, 80, 210, 750, 0],
    GONE_OR_NO_PURCHASE_YET: [25, 240, 520, 610, 20, 700, 35, 250],
}
# What the customers of each group of the earlier day bought, in year 1 and in year 2: the
# weeks with a purchase added up over the customers, the pieces, and the spend.
WEEKS = {
    FREQUENT: (9_520, 7_280),
    REGULAR: (10_200, 7_650),
    OCCASIONAL: (3_740, 3_520),
    NEW_OR_BACK: (1_350, 1_980),
    SLIPPING_AWAY: (1_960, 1_400),
    GONE_OR_NO_PURCHASE_YET: (0, 4_320),
}
PIECES = {
    FREQUENT: (28_000, 21_000),
    REGULAR: (30_000, 21_500),
    OCCASIONAL: (9_000, 8_000),
    NEW_OR_BACK: (3_500, 5_000),
    SLIPPING_AWAY: (4_500, 3_000),
    GONE_OR_NO_PURCHASE_YET: (0, 9_500),
}
SPEND = {
    FREQUENT: (840.0, 600.0),
    REGULAR: (870.0, 610.0),
    OCCASIONAL: (250.0, 230.0),
    NEW_OR_BACK: (100.0, 150.0),
    SLIPPING_AWAY: (120.0, 85.0),
    GONE_OR_NO_PURCHASE_YET: (0.0, 280.0),
}
WORLD = {"moves": MOVES, "weeks": WEEKS, "pieces": PIECES, "spend": SPEND}
# The weeks of year 2 in which the small world sold nothing through sales channel 1.
NO_CHANNEL_1 = tuple(date(2020, 3, 25) + timedelta(weeks=number) for number in range(5))
# The later groups whose customers bought in year 2, by their place in LATER_GROUPS.
BUYING = slice(0, 6)
PLACE = {name: place for place, name in enumerate(LATER_GROUPS)}


def part(top: float, bottom: float) -> float | None:
    """One number as a share of another, or nothing if there is nothing to divide by."""
    return None if not bottom else top / bottom


def may_be_shown(count: int) -> bool:
    return count == 0 or count >= SMALLEST_GROUP


def weeks_of_the_small_world(without_channel_1: tuple[date, ...]) -> list[dict]:
    """The weekly sales of the small world, with the columns that the page reads.

    The calendar is that of the data: a first week of six days, then 52 weeks of year 1 and
    52 weeks of year 2. The pieces are made up.
    """
    first = date(2018, 9, 19)
    rows = []
    for number in range(105):
        start = first + timedelta(weeks=number)
        rows.append(
            {
                "week_start": start,
                "last_day": start + timedelta(days=6),
                "is_full_week": number > 0,
                "data_year": None if number == 0 else 1 if number <= 52 else 2,
                "pieces_channel_1": 0 if start in without_channel_1 else 300,
            }
        )
    return rows


def tables_of(world: dict, without_channel_1: tuple[date, ...] = NO_CHANNEL_1) -> dict:
    """The tables that dbt would build for a world like the one above.

    The rule on small groups is applied as the SQL applies it: a count of 1 to 9 customers
    is left empty, together with the figures that rest on it.
    """
    moves = world["moves"]
    sizes = {name: sum(moves[name]) for name in EARLIER_GROUPS}
    later_sizes = [sum(moves[name][place] for name in EARLIER_GROUPS) for place in PLACE.values()]
    everybody = sum(sizes.values())
    all_pieces = [sum(world["pieces"][name][year] for name in EARLIER_GROUPS) for year in (0, 1)]
    all_spend = [sum(world["spend"][name][year] for name in EARLIER_GROUPS) for year in (0, 1)]

    customer_moves = []
    for earlier in EARLIER_GROUPS:
        for place, later in enumerate(LATER_GROUPS):
            count, size, later_size = moves[earlier][place], sizes[earlier], later_sizes[place]
            customer_moves.append(
                {
                    "earlier_group_order": EARLIER_GROUP_ORDER[earlier],
                    "earlier_group": earlier,
                    "later_group_order": place + 1,
                    "later_group": later,
                    "customers": count if may_be_shown(count) else None,
                    "customers_of_the_earlier_group": size if may_be_shown(size) else None,
                    "share_of_the_earlier_group": part(count, size)
                    if may_be_shown(count) and may_be_shown(size)
                    else None,
                    "customers_of_the_later_group": later_size
                    if may_be_shown(later_size)
                    else None,
                    "share_of_the_later_group": part(count, later_size)
                    if may_be_shown(count) and may_be_shown(later_size)
                    else None,
                }
            )

    by_earlier_group = []
    for name in EARLIER_GROUPS:
        size = sizes[name]
        bought = sum(moves[name][BUYING])
        group = may_be_shown(size)
        year_2 = group and may_be_shown(bought)
        weeks, pieces, spend = (world[what][name] for what in ("weeks", "pieces", "spend"))
        by_earlier_group.append(
            {
                "earlier_group_order": EARLIER_GROUP_ORDER[name],
                "earlier_group": name,
                "customers": size if group else None,
                "share_of_customers": part(size, everybody) if group else None,
                "customers_who_bought_in_year_2": bought if year_2 else None,
                "share_who_bought_in_year_2": part(bought, size) if year_2 else None,
                "customer_weeks_with_purchase_year_1": weeks[0] if group else None,
                "customer_weeks_with_purchase_year_2": weeks[1] if year_2 else None,
                "pieces_year_1": pieces[0] if group else None,
                "share_of_pieces_year_1": part(pieces[0], all_pieces[0]) if group else None,
                "pieces_year_2": pieces[1] if year_2 else None,
                "share_of_pieces_year_2": part(pieces[1], all_pieces[1]) if year_2 else None,
                "spend_year_1": spend[0] if group else None,
                "share_of_spend_year_1": part(spend[0], all_spend[0]) if group else None,
                "spend_year_2": spend[1] if year_2 else None,
                "share_of_spend_year_2": part(spend[1], all_spend[1]) if year_2 else None,
            }
        )

    # Question 6 of step 1.2 counts the same customers in three groups.
    bought_in_year_1 = [name for name in EARLIER_GROUPS if name != GONE_OR_NO_PURCHASE_YET]
    kept = sum(sum(moves[name][BUYING]) for name in bought_in_year_1)
    lost = sum(moves[name][PLACE[GONE]] for name in bought_in_year_1)
    new = sum(moves[GONE_OR_NO_PURCHASE_YET][BUYING])
    names = (
        "Kept: bought in both years",
        "Lost: bought in the first year only",
        "New: bought in the second year only",
    )
    across = [
        {"group_order": number, "customer_group": name, "customers": customers}
        for number, (name, customers) in enumerate(zip(names, (kept, lost, new), strict=True), 1)
    ]
    yearly = [
        {
            "period_order": 5,
            "period_name": "Whole year",
            "pieces_year_1": all_pieces[0],
            "pieces_year_2": all_pieces[1],
            "change_in_pieces": all_pieces[1] / all_pieces[0] - 1,
        }
    ]
    return {
        "customer_moves": customer_moves,
        "customer_moves_by_earlier_group": by_earlier_group,
        "customers_across_years": [row for row in across if row["customers"]],
        "sales_year_on_year": yearly,
        "kpi_weekly": weeks_of_the_small_world(without_channel_1),
    }


def world_with(**moved: tuple[str, str, int]) -> dict:
    """A copy of the small world in which customers of one earlier group stand elsewhere.

    Each change names the earlier group, the later group that takes customers in or gives
    them up, and how many customers that later group then has. The difference goes to, or
    comes from, "Slipping away", so the earlier group keeps its size.
    """
    world = copy.deepcopy(WORLD)
    for earlier, later, count in moved.values():
        row = world["moves"][earlier]
        row[PLACE[SLIPPING_AWAY]] += row[PLACE[later]] - count
        row[PLACE[later]] = count
        assert row[PLACE[SLIPPING_AWAY]] >= 0
    return world


@pytest.fixture
def small() -> dict:
    """The tables of the small world. Each test gets a copy of its own."""
    return tables_of(copy.deepcopy(WORLD))


def the_pair(tables: dict, earlier: str, later: str) -> dict:
    return moves_charts.pairs(tables)[earlier, later]


def the_group(tables: dict, name: str) -> dict:
    return moves_page.by_name(tables)[name]


def test_the_small_world_is_a_world_that_dbt_could_have_built(small):
    """The world written out above agrees with itself, and with the rule on small counts."""
    moves_page.check_the_tables(small)
    assert sum(row["customers"] for row in small["customer_moves"]) == 9_160
    assert moves_charts.all_customers(small) == 9_160
    for table in CUSTOMER_MOVES.tables:
        names = list(small[table.name][0])
        rows = [tuple(row[name] for name in names) for row in small[table.name]]
        check_table(table, names, rows, SMALLEST_GROUP)
        for row in small[table.name]:
            assert None not in row.values()
    # The check holds in the small world, and neither order by a hair's breadth.
    check = the_check(small)
    assert check.holds and check.verdict == THE_ORDER_LASTS
    assert [name for name, _ in check.gone.shares] == list(ORDER_OF_GONE)
    assert [name for name, _ in check.frequent.shares] == list(ORDER_OF_FREQUENT)


def test_the_tables_of_the_small_world_have_the_columns_that_dbt_builds(made_up, small):
    for table in CUSTOMER_MOVES.tables:
        assert list(small[table.name][0]) == list(made_up[table.name][0])
        assert len(small[table.name]) == len(made_up[table.name])
    for name in ("customers_across_years", "sales_year_on_year", "kpi_weekly"):
        assert set(small[name][0]) <= set(made_up[name][0])
    # The calendar of the small world is the calendar of the made-up world.
    for mine, theirs in zip(small["kpi_weekly"], made_up["kpi_weekly"], strict=True):
        for column in ("week_start", "last_day", "is_full_week", "data_year"):
            assert mine[column] == theirs[column]


# ----------------------------------------------------------------------------------------
# The page as a whole
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("which", ["the made-up world", "the small world"])
def test_the_page_can_be_written_from_made_up_tables(made_up, small, which):
    tables = made_up if which == "the made-up world" else small
    page = moves_page.render(tables, NO_RUN)
    assert page.startswith("# How customers move between the groups over a year")
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    assert page.endswith("\n") and not page.endswith("\n\n")
    # Written twice, it is the same page.
    assert moves_page.render(tables, NO_RUN) == page
    # No line of text is longer than the others of the repository. Tables and pictures are.
    for line in page.splitlines():
        if not line.startswith(("|", "![", "<!--", "     ")) and "](" not in line:
            assert len(line) <= findings.WIDTH
    assert "None" not in page and "nan" not in page
    # The charts mark a cell without anybody to count with a word. On the page such a cell
    # of a table is blank.
    assert NOTHING_TO_COUNT not in page


def test_the_made_up_world_has_figures_that_are_left_empty(made_up):
    """That world is small. The page has to be written from it all the same."""
    rows = made_up["customer_moves"]
    assert len(rows) == len(EARLIER_GROUPS) * len(LATER_GROUPS)
    assert any(row["customers"] is None for row in rows)
    assert any(row["customers"] == 0 for row in rows)
    assert NOT_SHOWN in page_of(made_up)
    # Whatever the check says about that world, the page says the same.
    check = the_check(made_up)
    assert f"**{check.verdict}" in page_of(made_up)


def test_the_page_says_whose_project_it_is_and_what_the_data_holds(small):
    page = moves_page.render(small, NO_RUN)
    start = in_one_line(page[: page.index("## In short")])
    assert "personal project" in start
    assert "H&M has no part in it" in start
    text = in_one_line(page)
    # The data holds purchases only, and the two sales channels have numbers, not names.
    assert not re.search(r"\b(clicks?|visits?|browsing|app activity|sessions?)\b", text)
    assert not re.search(r"\b(online|offline|in store|in-store|web ?shop|e-commerce)\b", text)
    assert "The data numbers the two sales channels and does not name them." in text
    # A page that names no sales channel does not say so.
    quiet = page_of(tables_of(copy.deepcopy(WORLD), without_channel_1=()))
    assert "sales channel" not in quiet
    # No currency, and no id of a customer: the only long code is the commit with the rules,
    # until the commit with the code of the page has a name.
    assert not re.search(r"[$€£¥]|\b(USD|EUR|SEK|dollars?|euros?|kronor)\b", page)
    commits = [moves_page.RULES_COMMIT]
    if moves_page.PAGE_CODE_COMMIT:
        commits.append(moves_page.PAGE_CODE_COMMIT)
    assert re.findall(r"[0-9a-f]{40,}", page) == commits
    assert "customer_id" not in page and "customer_key" not in page
    # Sales are given as shares. The page says why.
    assert "the prices in the data are scaled numbers and no currency" in text
    # The discount answer is yes or no for each customer. No percentage off is named here.
    assert not re.search(r"[0-9]+ ?% (off|discount)", text)
    # The table of single customers is named, and the page says that nothing public reads it.
    assert "That table is about single customers, so nothing public reads it." in text


def test_every_picture_has_words_for_readers_who_cannot_see_it(small):
    page = moves_page.render(small, NO_RUN)
    words = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", page)
    assert sorted(Path(target).stem for _, target in words) == sorted(
        chart.__name__ for chart in moves_charts.CHARTS
    )
    for said, target in words:
        assert len(said) > 40
        assert target.startswith(f"../{moves_charts.FOLDER.as_posix()}/")


def test_the_rules_of_the_page_are_those_of_the_decisions_page():
    assert re.fullmatch(r"[0-9a-f]{40}", moves_page.RULES_COMMIT)
    assert re.fullmatch(r"[0-9]+", moves_page.FIRST_TRIAL)
    assert re.fullmatch(r"[0-9]+", moves_page.FIRST_BUILD)
    assert moves_page.FIRST_TRIAL != moves_page.FIRST_BUILD
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    rules = decisions[
        decisions.index("**Step 2B.2: how customers move between the groups over a year.**") :
    ]
    assert "**The two days are 25 Sep 2019 and 23 Sep 2020.**" in rules
    assert "**The check: does the order of the groups last a year?**" in rules
    assert f"in the order {', '.join(ORDER_OF_GONE)}." in rules
    assert f"in the order {', '.join(ORDER_OF_FREQUENT)}." in rules
    assert "the page says that the order of the groups does not last a year" in rules
    assert "**Four read-outs,**" in rules
    assert "**On the earlier day two pairs of groups are one group each.**" in rules
    # The page uses the words of the rules for its verdict.
    assert THE_ORDER_LASTS == "The order of the groups lasts a year"
    assert THE_ORDER_DOES_NOT_LAST == "The order of the groups does not last a year"
    assert "(decisions.md)" in moves_page.rules_first()
    assert 'under "Step 2B.2"' in in_one_line(moves_page.rules_first())
    assert "(decisions.md)" in moves_page.can_change()
    # The four read-outs of the rules are the four that the page names.
    assert "Four read-outs:" in in_one_line(moves_page.can_change())


def test_the_days_of_the_page_are_the_days_that_dbt_uses():
    last_day = date.fromisoformat(SETTINGS["last_day_of_data"])
    assert LATER_DAY == last_day + timedelta(days=1) == date(2020, 9, 23)
    assert EARLIER_DAY == LATER_DAY - timedelta(weeks=52) == date(2019, 9, 25)
    assert EARLIER_DAY.weekday() == LATER_DAY.weekday() == 2
    assert moves_page.FIRST_DAY_OF_YEAR_1 == date(2018, 9, 26)
    assert moves_page.LAST_DAY_OF_YEAR_1 == date(2019, 9, 24)
    assert moves_page.LAST_DAY_OF_YEAR_2 == last_day
    assert moves_page.FIRST_DAY_OF_DATA == date.fromisoformat(SETTINGS["first_day_of_data"])
    # The limits that the page names are the settings of dbt.
    assert moves_page.FREQUENT_FROM_WEEKS == SETTINGS["frequent_from_weeks"]
    assert moves_page.REGULAR_FROM_WEEKS == SETTINGS["regular_from_weeks"]
    assert moves_page.RECENT_WEEKS == SETTINGS["recent_weeks"]
    assert moves_page.NEW_WITHIN_WEEKS == SETTINGS["new_within_weeks"]


def test_the_page_names_the_two_days_and_why_no_other_pair_fits(small):
    page = page_of(small)
    assert "The earlier day is 25 Sep 2019 and the later day is 23 Sep 2020." in page
    assert "run from 26 Sep 2018 to 24 Sep 2019: this page calls them year 1." in page
    assert "run from 25 Sep 2019 to 22 Sep 2020, the last day of the data: they are year 2." in page
    assert "The purchases of the data start on 20 Sep 2018, six days before year 1" in page
    assert "1 Jul 2020, lies 12 weeks before the later day." in page
    assert '"Over a year" is read here as: from one day to the day a year later.' in page


def test_tables_from_two_runs_are_refused(monkeypatch):
    def from_two_runs(table_set, folder=None):
        return {}, "1" if table_set is CUSTOMER_MOVES else "2"

    monkeypatch.setattr(moves_page, "saved_answers", from_two_runs)
    with pytest.raises(AnswersError, match="do not come from the same run"):
        moves_page.saved_tables()


def test_the_paragraph_about_the_code_of_the_page_waits_for_its_commit(monkeypatch):
    """A commit cannot name itself. The paragraph is written once the commit has a name."""
    said = "The code that writes this page was pushed before any result was printed"
    monkeypatch.setattr(moves_page, "PAGE_CODE_COMMIT", "")
    assert said not in in_one_line(moves_page.rules_first())
    monkeypatch.setattr(moves_page, "PAGE_CODE_COMMIT", "0123456789abcdef" * 2 + "01234567")
    text = in_one_line(moves_page.rules_first())
    assert said in text
    assert f'under "{moves_page.WHAT_HAPPENED}"' in text
    assert "/commit/0123456789abcdef0123456789abcdef01234567)" in text


def test_commits_between_the_rules_and_the_build_are_named(monkeypatch):
    assert moves_page.COMMITS_BETWEEN == ()
    assert "between the rules and that run" not in in_one_line(moves_page.rules_first())
    monkeypatch.setattr(
        moves_page, "COMMITS_BETWEEN", (("a" * 40, "A made-up fix of a name in the SQL."),)
    )
    text = in_one_line(moves_page.rules_first())
    assert "One commit lies between the rules and that run. None of them changed a rule:" in text
    assert "[aaaaaaa](" in text and "A made-up fix of a name in the SQL." in text


# ----------------------------------------------------------------------------------------
# The check: every outcome has its sentence
# ----------------------------------------------------------------------------------------

GONE_RISES = "The share of customers who are Gone a year later"
FREQUENT_FALLS = "The share of customers who are Frequent a year later"


def test_the_page_says_so_when_the_order_lasts(small):
    page = page_of(small)
    gone = ", ".join(
        f"{name} {share(MOVES[name][PLACE[GONE]] / sum(MOVES[name]))}" for name in ORDER_OF_GONE
    )
    frequent = ", ".join(
        f"{name} {share(MOVES[name][PLACE[FREQUENT]] / sum(MOVES[name]))}"
        for name in ORDER_OF_FREQUENT
    )
    said = (
        f"**{THE_ORDER_LASTS}.** Both parts of the check hold. {GONE_RISES} rises from group "
        f"to group in the order that was set in advance: {gone}. And the share who are "
        f"Frequent a year later falls: {frequent}."
    )
    # At the top of the page and in the part on the check.
    assert page.count(said) == 2
    assert THE_ORDER_DOES_NOT_LAST not in page
    assert gone == "Frequent 7.1%, Regular 22.4%, Occasional 42.7%, Slipping away 53.6%"
    assert frequent == "Frequent 53.6%, Regular 7.1%, Occasional 0.9%"


# For each pair of neighbours of the first order: how many customers of the two groups are
# Gone a year later, so that the two shares are level, and so that the second is lower.
GONE_OUT_OF_ORDER = {
    (FREQUENT, REGULAR): {"level": (56, 170), "the wrong way": (56, 85)},
    (REGULAR, OCCASIONAL): {"level": (510, 660), "the wrong way": (510, 440)},
    (OCCASIONAL, SLIPPING_AWAY): {"level": (1_100, 700), "the wrong way": (1_100, 560)},
}


@pytest.mark.parametrize("pair", GONE_OUT_OF_ORDER)
@pytest.mark.parametrize("how", ["level", "the wrong way"])
def test_the_page_says_so_when_gone_does_not_rise(pair, how):
    before, after = pair
    first, second = GONE_OUT_OF_ORDER[pair][how]
    tables = tables_of(world_with(one=(before, GONE, first), two=(after, GONE, second)))
    check = the_check(tables)
    assert not check.holds and not check.gone.holds and check.frequent.holds
    assert check.gone.first_break == pair
    page = page_of(tables)
    assert f"**{THE_ORDER_DOES_NOT_LAST}**, by the check that was set in advance." in page
    assert f"**{THE_ORDER_LASTS}" not in page
    assert (
        f"{GONE_RISES} should rise from group to group in the order Frequent, Regular, "
        f"Occasional and Slipping away. It does not: the share of the group "
        f'"{after}" (' in page
    )
    assert f'is not higher than the share of the group "{before}" (' in page
    # The order that holds is named as holding.
    assert (
        f"{FREQUENT_FALLS} does fall from group to group in the order Frequent, Regular and "
        f"Occasional: " in page
    )


FREQUENT_OUT_OF_ORDER = {
    (FREQUENT, REGULAR): {"level": (56, 170), "the wrong way": (56, 340)},
    (REGULAR, OCCASIONAL): {"level": (85, 110), "the wrong way": (85, 220)},
}


@pytest.mark.parametrize("pair", FREQUENT_OUT_OF_ORDER)
@pytest.mark.parametrize("how", ["level", "the wrong way"])
def test_the_page_says_so_when_frequent_does_not_fall(pair, how):
    before, after = pair
    first, second = FREQUENT_OUT_OF_ORDER[pair][how]
    tables = tables_of(world_with(one=(before, FREQUENT, first), two=(after, FREQUENT, second)))
    check = the_check(tables)
    assert not check.holds and check.gone.holds and not check.frequent.holds
    assert check.frequent.first_break == pair
    page = page_of(tables)
    assert f"**{THE_ORDER_DOES_NOT_LAST}**, by the check that was set in advance." in page
    assert (
        f"{GONE_RISES} does rise from group to group in the order Frequent, Regular, "
        f"Occasional and Slipping away: " in page
    )
    assert (
        f"{FREQUENT_FALLS} should fall from group to group in the order Frequent, Regular "
        f'and Occasional. It does not: the share of the group "{after}" (' in page
    )
    assert f'is not lower than the share of the group "{before}" (' in page


def test_both_orders_can_fail_and_the_page_names_both():
    tables = tables_of(world_with(one=(REGULAR, GONE, 85), two=(OCCASIONAL, FREQUENT, 220)))
    check = the_check(tables)
    assert not check.gone.holds and not check.frequent.holds
    assert check.gone.first_break == (FREQUENT, REGULAR)
    assert check.frequent.first_break == (REGULAR, OCCASIONAL)
    page = page_of(tables)
    assert f"{GONE_RISES} should rise" in page and f"{FREQUENT_FALLS} should fall" in page
    assert "does rise" not in page and "does fall" not in page


def test_the_first_pair_that_is_out_of_order_is_the_one_that_is_named():
    # Regular and Occasional are level, and Slipping away lies below both.
    tables = tables_of(
        world_with(
            one=(REGULAR, GONE, 510), two=(OCCASIONAL, GONE, 660), three=(SLIPPING_AWAY, GONE, 70)
        )
    )
    assert the_check(tables).gone.first_break == (REGULAR, OCCASIONAL)
    page = page_of(tables)
    assert f'the share of the group "{OCCASIONAL}" (30.0%) is not higher than' in page
    assert f'the share of the group "{SLIPPING_AWAY}" (5.0%) is not higher' not in page


def test_new_or_back_and_the_last_group_have_no_place_in_the_check():
    """Whatever the customers of those two groups did, the verdict stays as it is."""
    world = world_with()
    world["moves"][NEW_OR_BACK] = [100, 0, 0, 0, 0, 0, 800, 0]
    assert the_check(tables_of(world)).holds
    world["moves"][GONE_OR_NO_PURCHASE_YET] = [2_000, 0, 0, 100, 0, 0, 290, 10]
    assert the_check(tables_of(world)).holds
    # Slipping away has its place in the first order and none in the second.
    more_frequent = tables_of(world_with(one=(SLIPPING_AWAY, FREQUENT, 200)))
    assert the_check(more_frequent).holds
    assert f"**{THE_ORDER_LASTS}.**" in page_of(more_frequent)


def test_the_check_cannot_be_read_when_a_share_is_not_shown():
    """A count of 1 to 9 customers is left empty. The order then cannot be read."""
    tables = tables_of(world_with(one=(FREQUENT, GONE, 5)))
    assert the_pair(tables, FREQUENT, GONE)["customers"] is None
    check = the_check(tables)
    assert not check.holds and check.gone.first_break == (FREQUENT, REGULAR)
    page = page_of(tables)
    assert (
        f'It does not: the share of the group "{FREQUENT}" rests on a count of 1 to 9 '
        f"customers and is not shown, so the order cannot be read. The shares that the "
        f"tables show: Regular 22.4%, Occasional 42.7%, Slipping away 53.6%." in page
    )
    # The count itself is written nowhere.
    assert not re.search(r"\b5 customers\b", page)


def test_the_check_cannot_be_read_when_a_group_has_no_customer():
    world = world_with()
    world["moves"][OCCASIONAL] = [0] * len(LATER_GROUPS)
    for what in ("weeks", "pieces"):
        world[what][OCCASIONAL] = (0, 0)
    world["spend"][OCCASIONAL] = (0.0, 0.0)
    tables = tables_of(world)
    check = the_check(tables)
    assert check.gone.first_break == (REGULAR, OCCASIONAL)
    assert check.frequent.first_break == (REGULAR, OCCASIONAL)
    page = page_of(tables)
    assert (
        f'the group "{OCCASIONAL}" has no customer, so it has no such share, and the order '
        f"cannot be read." in page
    )
    # A group without any customer has blank cells in the tables of the page, not hidden ones.
    rows = [line for line in table_rows(tables) if line.startswith(f"| {OCCASIONAL} | 0 |")]
    assert rows == [
        "| Occasional | 0 | 0.0% | 1,330 | 19.1% |",
        "| Occasional | 0 |  |  |  |  |  |  |  |  |",
        "| Occasional | 0 | 0 |  |  |  |",
    ]


def test_two_shares_that_differ_are_not_written_as_the_same_number():
    """Two neighbours that are in order by a little are written with more digits."""
    # 39 of 560 and 119 of 1,700 customers: 6.96% and 7.00%. With one digit both are 7.0%.
    tables = tables_of(world_with(one=(FREQUENT, GONE, 39), two=(REGULAR, GONE, 119)))
    assert the_check(tables).holds
    page = page_of(tables)
    assert "Frequent 6.96%, Regular 7.00%, Occasional 42.73%, Slipping away 53.57%" in page
    assert "Frequent 7.0%, Regular 7.0%" not in page


# ----------------------------------------------------------------------------------------
# The sentences that the tables choose
# ----------------------------------------------------------------------------------------


def test_the_list_at_the_top_says_who_stays_and_who_is_gone(small):
    page = page_of(small)
    assert (
        "**How many customers stay where they were.** The share of the customers of a group "
        "who are in the same group a year later: Frequent 53.6%, Regular 35.3%, Occasional "
        "22.7%, Slipping away 15.0%." in page
    )
    # 2,445 of the 6,760 customers who bought in year 1 are Gone.
    assert (
        "**36.2% of the customers who bought in year 1 are Gone a year later**: 2,445 of "
        "6,760 customers did not buy once in year 2." in page
    )


def test_the_list_at_the_top_says_where_customers_came_from_and_went(small):
    page = page_of(small)
    assert (
        "**Where the Frequent customers of 23 Sep 2020 stood a year before:** Frequent "
        "61.2%, Regular 24.5%, Occasional 4.1%, New or Back 3.1%, Slipping away 2.0%, Gone "
        "or No purchase yet 5.1%." in page
    )
    # The two groups that nobody of "New or Back" can be in are not listed.
    assert (
        '**What became of the customers who had just arrived.** Of the customers in "New '
        'or Back" on 25 Sep 2019, a year later: Frequent 1.7%, Regular 14.4%, Occasional '
        "24.4%, Back 4.4%, Slipping away 17.8%, Gone 37.2%." in page
    )
    assert (
        "**Customers who did not buy in year 1 brought 14.0% of the pieces and 14.3% of "
        "the spend of year 2.**" in page
    )


def test_a_sentence_is_left_out_when_one_of_its_figures_is_not_shown():
    tables = tables_of(world_with(one=(NEW_OR_BACK, FREQUENT, 5)))
    page = page_of(tables)
    assert "What became of the customers who had just arrived." not in page
    assert "Where the Frequent customers of 23 Sep 2020 stood a year before" not in page
    # The customers who are Gone are all shown, so that sentence stays.
    gone = "of the customers who bought in year 1 are Gone a year later"
    assert gone in page
    # A count that is not shown in another column does not touch it either.
    assert gone in page_of(tables_of(world_with(one=(SLIPPING_AWAY, BACK, 5))))
    # One of its five counts is not shown: the sum is not written, with the count left out
    # or without it.
    hidden = page_of(tables_of(world_with(one=(FREQUENT, GONE, 9))))
    assert gone not in hidden
    assert "6,760 customers" not in hidden


@pytest.mark.parametrize(
    ("weeks", "said"),
    [
        (
            (9_520, 7_280),
            "**The Frequent customers of 25 Sep 2019 bought in fewer weeks of year 2 than of "
            "year 1**: in 13.0 weeks per customer, after 17.0 in year 1. A part of such a "
            "fall is to be expected of any group that is picked because its customers bought "
            "often",
        ),
        (
            (9_520, 10_080),
            "**The Frequent customers of 25 Sep 2019 bought in more weeks of year 2 than of "
            "year 1**: in 18.0 weeks per customer, after 17.0 in year 1.",
        ),
        (
            (9_520, 9_520),
            "**The Frequent customers of 25 Sep 2019 bought in as many weeks of year 2 as of "
            "year 1**: in 17.0 weeks per customer, after 17.0 in year 1.",
        ),
        (
            (9_520, 9_510),
            "of year 1**: in 16.98 weeks per customer, after 17.00 in year 1.",
        ),
    ],
)
def test_the_weeks_of_the_frequent_customers_before_and_after(weeks, said):
    world = world_with()
    world["weeks"][FREQUENT] = weeks
    page = page_of(tables_of(world))
    assert said in page
    # Only a fall gets the words about what to expect of frequent buyers.
    assert ("is not by itself a finding about these customers" in page) == (weeks[1] < weeks[0])


def test_the_page_names_the_weeks_without_sales_through_channel_1(small):
    page = page_of(small)
    said = (
        "In year 2 nothing was sold through sales channel 1 from 25 Mar 2020 to 28 Apr 2020. "
        "Year 2 sold 9.3% fewer pieces than year 1."
    )
    # In the list at the top and in the list of what the page cannot say.
    assert page.count(said) == 2
    assert (
        "The limit of Slipping away on the later day falls on the first day of such weeks: a "
        "customer is Slipping away there if they bought in year 2 and not since 25 Mar 2020."
        in page
    )
    # Without such weeks there is nothing to say about them.
    without = page_of(tables_of(copy.deepcopy(WORLD), without_channel_1=()))
    assert "sales channel 1 from" not in without and "falls on the first day" not in without
    assert without.count("Year 2 sold 9.3% fewer pieces than year 1.") == 3
    # Weeks without channel 1 in year 1 are not weeks of year 2.
    in_year_1 = page_of(tables_of(copy.deepcopy(WORLD), without_channel_1=(date(2019, 3, 27),)))
    assert "sales channel 1 from" not in in_year_1
    # Such weeks somewhere else in year 2 do not touch the limit of Slipping away.
    elsewhere = page_of(tables_of(copy.deepcopy(WORLD), without_channel_1=(date(2019, 12, 4),)))
    assert "sales channel 1 from 4 Dec 2019 to 10 Dec 2019." in elsewhere
    assert "falls on the first day" not in elsewhere


@pytest.mark.parametrize(
    ("pieces", "said"),
    [
        (21_000, "Year 2 sold 9.3% fewer pieces than year 1."),
        (35_000, "Year 2 sold 9.3% more pieces than year 1."),
        (28_000, "Year 2 sold as many pieces as year 1."),
    ],
)
def test_the_pieces_of_year_2_are_set_against_those_of_year_1(pieces, said):
    world = world_with()
    world["pieces"][FREQUENT] = (28_000, pieces)
    assert said in page_of(tables_of(world))
    # What the page makes of that year follows from the tables too. A year with fewer
    # pieces, or with weeks without sales through channel 1, can move customers to a group
    # that buys less. A year without either gives no reason to say so.
    so = "So a move to a group that buys less can come from that year"
    with_such_weeks = page_of(tables_of(world))
    without = page_of(tables_of(world, without_channel_1=()))
    assert with_such_weeks.count(so) == 2
    assert without.count(so) == (2 if pieces < 28_000 else 0)


def test_the_page_compares_the_sizes_of_the_two_days_like_with_like(small):
    rows = table_rows(small)
    # New and Back are added up on the later day, and so are Gone and No purchase yet.
    assert "| New or Back | 900 | 9.8% | 900 | 9.8% |" in rows
    assert "| Gone or No purchase yet | 2,400 | 26.2% | 2,730 | 29.8% |" in rows
    assert "| Frequent | 560 | 6.1% | 490 | 5.3% |" in rows
    page = page_of(small)
    assert (
        "On each of the two days the groups hold the same 9,160 customers: every customer "
        "of the customer file, each of them once." in page
    )
    assert (
        "On the later day the two pairs can be told apart: New 610 customers (6.7%), Back "
        "290 customers (3.2%), Gone 2,480 customers (27.1%), No purchase yet 250 customers "
        "(2.7%)." in page
    )
    # "New or Back" has 900 customers on both days, so it is neither larger nor smaller.
    assert (
        "On the later day more customers are in Slipping away and Gone or No purchase yet "
        "than on the earlier day and fewer are in Frequent, Regular and Occasional." in page
    )


def test_a_pair_is_not_added_up_when_one_of_its_groups_is_not_shown():
    world = world_with()
    world["moves"][GONE_OR_NO_PURCHASE_YET] = [25, 240, 520, 610, 20, 700, 280, 5]
    tables = tables_of(world)
    assert moves_charts.size_of_the_later_group(tables, NO_PURCHASE_YET) is None
    assert moves_page.later_sizes(tables, GONE_OR_NO_PURCHASE_YET) is None
    assert moves_charts.share_on_the_later_day(tables, GONE_OR_NO_PURCHASE_YET) is None
    rows = table_rows(tables)
    assert f"| Gone or No purchase yet | 2,400 | 26.2% | {NOT_SHOWN} | {NOT_SHOWN} |" in rows
    page = page_of(tables)
    assert "Gone 2,725 customers (29.7%)." in page
    assert "No purchase yet 5 customers" not in page
    # The group is left out of the comparison of the two days.
    assert "more customers are in Slipping away than on the earlier day" in page


def test_the_largest_part_of_each_group_is_named(small):
    page = page_of(small)
    assert (
        "The group of the later day that holds the largest part of the customers of an "
        "earlier group: of the Frequent customers it is Frequent (53.6%), of the Regular "
        "customers it is Regular (35.3%), of the Occasional customers it is Gone (42.7%), of "
        "the New or Back customers it is Gone (37.2%), of the Slipping away customers it is "
        "Gone (53.6%)." in page
    )
    # Two later groups that share the first place: the group is left out of the sentence.
    world = world_with()
    world["moves"][FREQUENT] = [230, 230, 30, 0, 10, 20, 40, 0]
    level = page_of(tables_of(world))
    assert "of the Frequent customers it is" not in level
    assert "of the Regular customers it is Regular (35.3%)" in level


def test_the_page_says_what_the_rules_alone_decide(small):
    page = page_of(small)
    assert (
        'By the rules, every customer who is in "New" and "No purchase yet" on the later '
        'day was in "Gone or No purchase yet" a year before: they had no purchase before '
        "year 2." in page
    )
    assert (
        "Of the 48 cells of the table, 10 cannot hold anybody. A customer who bought in "
        "year 1 has a purchase from before the 52 weeks of the later day. So a year later "
        'they are neither New nor in "No purchase yet".' in page
    )
    # The share of a later group that had not bought in year 1. New and Back are left out
    # of the comparison, and the page says why.
    assert (
        "The share of a group's customers who had not bought in year 1 is highest in the "
        'group "Slipping away" (40.2%) and lowest in the group "Frequent" (5.1%). New and '
        "Back are left out of that comparison, because their rules decide it." in page
    )
    assert (
        "Every Back customer had bought before year 2, so the Back customers who had not "
        "bought in year 1 are those who bought in the six days before it (6.9% of the "
        "group)." in page
    )
    world = world_with()
    world["moves"][GONE_OR_NO_PURCHASE_YET] = [25, 240, 520, 0, 20, 1_310, 285, 0]
    nobody_new = page_of(tables_of(world))
    assert "By the rules, every customer who is in" not in nobody_new
    assert "Every Back customer had bought before year 2" in nobody_new


def test_a_share_that_a_rule_decides_is_not_set_against_the_shares_of_other_groups():
    """Mended after the first reading of the real page.

    Which part of the Back customers had not bought in year 1 is decided by the rule of
    Back: every Back customer bought before year 2, so that part bought in the six days
    before year 1. In the real tables it is the smallest share of its row, and the page
    named it as the lowest of the groups, as if it were something the customers did.
    """
    # A world in which that share of Back is lower than that of every other group.
    world = world_with()
    world["moves"][GONE_OR_NO_PURCHASE_YET] = [25, 240, 520, 610, 10, 710, 35, 250]
    tables = tables_of(world)
    shares = {
        name: the_pair(tables, GONE_OR_NO_PURCHASE_YET, name)["share_of_the_later_group"]
        for name in (FREQUENT, REGULAR, OCCASIONAL, BACK, SLIPPING_AWAY)
    }
    assert min(shares, key=shares.get) == BACK
    page = page_of(tables)
    assert (
        'is highest in the group "Slipping away" (40.6%) and lowest in the group "Frequent" '
        "(5.1%). New and Back are left out of that comparison, because their rules decide "
        "it." in page
    )
    assert 'lowest in the group "Back"' not in page
    assert "are those who bought in the six days before it (3.6% of the group)." in page
    assert moves_page.DECIDED_BY_THEIR_RULE == (NEW, BACK)

    # A count of 1 to 9 customers is not shown, so its share is not written either.
    world["moves"][GONE_OR_NO_PURCHASE_YET] = [25, 240, 520, 610, 5, 715, 35, 250]
    hidden = page_of(tables_of(world))
    assert "are those who bought in the six days before it." in hidden
    assert "of the group)." not in hidden

    # Without a Back customer there is nothing to say about them.
    world = world_with()
    for name in EARLIER_GROUPS:
        row = world["moves"][name]
        row[PLACE[SLIPPING_AWAY]] += row[PLACE[BACK]]
        row[PLACE[BACK]] = 0
    nobody_back = page_of(tables_of(world))
    assert "Every Back customer" not in nobody_back
    assert "New and Back are left out of that comparison" in nobody_back


def test_the_weeks_of_the_groups_before_and_after(small):
    page = page_of(small)
    assert (
        "The customers of Frequent, Regular, Occasional and Slipping away bought in fewer "
        "weeks of year 2 than of year 1 and the customers of New or Back bought in more." in page
    )
    assert (
        "Among the groups that bought in year 1, the share of customers who bought at least "
        'once in year 2 is highest in the group "Frequent" (92.9%) and lowest in the group '
        '"Slipping away" (46.4%).' in page
    )
    world = world_with()
    world["weeks"][NEW_OR_BACK] = (1_350, 1_300)
    assert (
        "The customers of every group that bought in year 1 bought in fewer weeks of year 2 "
        "than of year 1." in page_of(tables_of(world))
    )
    for name in EARLIER_GROUPS[:5]:
        world["weeks"][name] = (WEEKS[name][0], WEEKS[name][0])
    assert "bought in fewer weeks" not in page_of(tables_of(world)).replace(
        "bought in fewer weeks of year 2 than of year 1**", ""
    )


def test_the_page_says_how_to_read_the_group_that_did_not_buy_in_year_1(small):
    page = page_of(small)
    assert (
        "On the earlier day this group holds every customer of the customer file who did "
        "not buy in year 1: 2,400 customers, 26.2% of the file." in page
    )
    assert (
        "- 2,115 customers (88.1%) are in a group that bought in year 2. Their first "
        "purchase of these two years was in year 2." in page
    )
    assert (
        "- 35 customers (1.5%) are Gone a year later. They bought only in the six days "
        "before year 1, from 20 Sep 2018 to 25 Sep 2018." in page
    )
    assert (
        '- 250 customers (10.4%) are in "No purchase yet" a year later. They are in the '
        "file without any purchase in the data." in page
    )
    assert "They are no finding about what people do who have not bought yet" in page


def test_how_to_read_that_group_never_writes_a_count_of_1_to_9():
    world = world_with()
    world["moves"][GONE_OR_NO_PURCHASE_YET] = [25, 240, 520, 610, 20, 730, 5, 250]
    page = page_of(tables_of(world))
    assert f"- A number of customers that is {NOT_SHOWN} are Gone a year later." in page
    assert not re.search(r"(?<![0-9,])5 customers", page)
    # The customers who bought in year 1 and are Gone are counted without this group, so
    # their sentence stays.
    assert "of the customers who bought in year 1 are Gone a year later" in page


# ----------------------------------------------------------------------------------------
# The tables of the page hold the figures of the result tables
# ----------------------------------------------------------------------------------------


def test_the_tables_of_the_page_hold_the_figures_of_the_result_tables(small):
    rows = table_rows(small)
    for earlier in EARLIER_GROUPS:
        size = sum(MOVES[earlier])
        cells = " | ".join(share(count / size) for count in MOVES[earlier])
        assert f"| {earlier} | {whole(size)} | {cells} |" in rows
        group = the_group(small, earlier)
        weeks = " | ".join(f"{WEEKS[earlier][year] / size:,.2f}" for year in (0, 1))
        bought = sum(MOVES[earlier][BUYING])
        assert (
            f"| {earlier} | {whole(size)} | {whole(bought)} | {share(bought / size)} | {weeks} |"
            in rows
        )
        assert (
            f"| {earlier} | {share(group['share_of_pieces_year_1'])} | "
            f"{share(group['share_of_pieces_year_2'])} | "
            f"{share(group['share_of_spend_year_1'])} | "
            f"{share(group['share_of_spend_year_2'])} |" in rows
        )
    for place, later in enumerate(LATER_GROUPS):
        counts = [MOVES[earlier][place] for earlier in EARLIER_GROUPS]
        cells = " | ".join(share(count / sum(counts)) for count in counts)
        assert f"| {later} | {whole(sum(counts))} | {cells} |" in rows
    # The table of the rules has the eight groups of the later day.
    assert sum(line.startswith(f"| {name} | ") for line in rows for name in LATER_GROUPS) >= 8
    assert "| No purchase yet | No purchase before the day. |" in rows


def test_a_count_of_1_to_9_customers_is_not_shown_and_the_page_is_still_written():
    tables = tables_of(world_with(one=(REGULAR, BACK, 7)))
    assert the_pair(tables, REGULAR, BACK)["customers"] is None
    rows = table_rows(tables)
    # Where the Regular customers went: the share who are Back is not shown.
    assert (
        f"| Regular | 1,700 | 7.1% | 35.3% | 17.6% | 0.0% | {NOT_SHOWN} | 17.2% | 22.4% | 0.0% |"
        in rows
    )
    # Where the Back customers came from: the share who were Regular is not shown.
    assert f"| Back | 247 | 4.0% | {NOT_SHOWN} | 36.4% | 16.2% | 32.4% | 8.1% |" in rows
    assert sum(line.count(NOT_SHOWN) for line in rows) == 2
    page = moves_page.render(tables, NO_RUN)
    assert page.count(findings.wrap(WHY_A_FIGURE_IS_NOT_SHOWN)) == 2
    assert not re.search(r"\b7 customers\b", page)


def test_a_group_of_1_to_9_customers_shows_no_figure():
    world = world_with()
    world["moves"][NEW_OR_BACK] = [0, 0, 0, 0, 0, 0, 6, 0]
    world["weeks"][NEW_OR_BACK] = (8, 0)
    world["pieces"][NEW_OR_BACK] = (12, 0)
    world["spend"][NEW_OR_BACK] = (0.4, 0.0)
    tables = tables_of(world)
    group = the_group(tables, NEW_OR_BACK)
    assert all(
        value is None for column, value in group.items() if column not in moves_page.KEYS_OF_A_GROUP
    )
    rows = [line for line in table_rows(tables) if line.startswith("| New or Back |")]
    assert rows and all(NOT_SHOWN in line for line in rows)
    page = page_of(tables)
    assert "What became of the customers who had just arrived." not in page
    assert "6 customers" not in page


def test_buyers_of_year_2_that_are_not_shown_take_the_figures_of_year_2_away():
    world = world_with()
    world["moves"][SLIPPING_AWAY] = [0, 0, 5, 0, 0, 0, 1_395, 0]
    world["weeks"][SLIPPING_AWAY] = (1_960, 6)
    world["pieces"][SLIPPING_AWAY] = (4_500, 9)
    world["spend"][SLIPPING_AWAY] = (120.0, 0.3)
    tables = tables_of(world)
    group = the_group(tables, SLIPPING_AWAY)
    assert group["customers"] == 1_400 and group["pieces_year_1"] == 4_500
    assert all(group[column] is None for column in moves_page.OF_YEAR_2)
    rows = [line for line in table_rows(tables) if line.startswith("| Slipping away | 1,400 |")]
    assert f"| Slipping away | 1,400 | {NOT_SHOWN} | {NOT_SHOWN} | 1.40 | {NOT_SHOWN} |" in rows
    moves_page.render(tables, NO_RUN)


# ----------------------------------------------------------------------------------------
# A sentence that is no longer true stops the page
# ----------------------------------------------------------------------------------------


def a_pair_is_missing(tables: dict) -> None:
    tables["customer_moves"].pop()


def a_pair_has_the_number_of_another_group(tables: dict) -> None:
    the_pair(tables, REGULAR, BACK)["later_group_order"] = 4


def a_count_that_its_group_does_not_add_up_to(tables: dict) -> None:
    the_pair(tables, REGULAR, BACK)["customers"] += 1


def a_share_of_an_earlier_group_that_is_not_its_count(tables: dict) -> None:
    the_pair(tables, REGULAR, BACK)["share_of_the_earlier_group"] += 0.001


def a_share_of_a_later_group_that_is_not_its_count(tables: dict) -> None:
    the_pair(tables, REGULAR, BACK)["share_of_the_later_group"] += 0.001


def an_earlier_group_of_two_sizes(tables: dict) -> None:
    the_pair(tables, REGULAR, BACK)["customers_of_the_earlier_group"] += 10


def a_later_group_of_two_sizes(tables: dict) -> None:
    the_pair(tables, REGULAR, BACK)["customers_of_the_later_group"] += 10


def a_share_of_a_count_that_is_not_shown(tables: dict) -> None:
    the_pair(tables, REGULAR, BACK)["customers"] = None


def a_new_customer_who_bought_in_year_1(tables: dict) -> None:
    for earlier, change in ((REGULAR, 10), (GONE_OR_NO_PURCHASE_YET, -10)):
        row = the_pair(tables, earlier, NEW)
        row["customers"] += change
        for column, size in (
            ("share_of_the_earlier_group", "customers_of_the_earlier_group"),
            ("share_of_the_later_group", "customers_of_the_later_group"),
        ):
            row[column] = row["customers"] / row[size]


def a_group_is_missing(tables: dict) -> None:
    tables["customer_moves_by_earlier_group"].pop()


def two_groups_have_changed_names(tables: dict) -> None:
    first, second = tables["customer_moves_by_earlier_group"][:2]
    name_of_the_first = first["earlier_group"]
    first["earlier_group"] = second["earlier_group"]
    second["earlier_group"] = name_of_the_first


def a_group_of_another_size_than_in_the_table_of_moves(tables: dict) -> None:
    the_group(tables, REGULAR)["customers"] += 10


def a_share_of_all_customers_that_is_not_its_count(tables: dict) -> None:
    the_group(tables, REGULAR)["share_of_customers"] += 0.001


def more_buyers_than_customers(tables: dict) -> None:
    group = the_group(tables, FREQUENT)
    group["customers_who_bought_in_year_2"] = group["customers"] + 10


def a_share_of_buyers_that_is_not_its_count(tables: dict) -> None:
    the_group(tables, REGULAR)["share_who_bought_in_year_2"] += 0.001


def other_buyers_than_the_buying_groups_hold(tables: dict) -> None:
    group = the_group(tables, REGULAR)
    group["customers_who_bought_in_year_2"] -= 10
    group["share_who_bought_in_year_2"] = (
        group["customers_who_bought_in_year_2"] / group["customers"]
    )


def a_purchase_in_year_1_by_the_group_that_did_not_buy(tables: dict) -> None:
    the_group(tables, GONE_OR_NO_PURCHASE_YET)["pieces_year_1"] = 3


def a_buying_group_with_fewer_weeks_than_customers(tables: dict) -> None:
    the_group(tables, OCCASIONAL)["customer_weeks_with_purchase_year_1"] = 2_000


def shares_of_the_spend_that_do_not_add_up(tables: dict) -> None:
    the_group(tables, REGULAR)["share_of_spend_year_2"] += 0.01


def a_figure_of_year_2_without_its_buyers(tables: dict) -> None:
    group = the_group(tables, REGULAR)
    group["customers_who_bought_in_year_2"] = None
    group["share_who_bought_in_year_2"] = None


def a_hidden_group_that_shows_a_figure(tables: dict) -> None:
    group = the_group(tables, REGULAR)
    group["customers"] = None
    for row in tables["customer_moves"]:
        if row["earlier_group"] == REGULAR:
            row["customers_of_the_earlier_group"] = None
            row["share_of_the_earlier_group"] = None


def other_kept_customers_than_question_6(tables: dict) -> None:
    tables["customers_across_years"][0]["customers"] += 1


def other_lost_customers_than_question_6(tables: dict) -> None:
    tables["customers_across_years"][1]["customers"] += 1


def other_new_customers_than_question_6(tables: dict) -> None:
    tables["customers_across_years"][2]["customers"] += 1


def other_pieces_than_the_yearly_sales(tables: dict) -> None:
    tables["sales_year_on_year"][0]["pieces_year_2"] += 1


def the_data_goes_on_after_the_later_day(tables: dict) -> None:
    last = tables["kpi_weekly"][-1]
    tables["kpi_weekly"].append(
        {
            **last,
            "week_start": last["week_start"] + timedelta(weeks=1),
            "last_day": last["last_day"] + timedelta(weeks=1),
        }
    )


def the_data_starts_in_another_week(tables: dict) -> None:
    del tables["kpi_weekly"][0]


def year_2_starts_a_week_later(tables: dict) -> None:
    for week in tables["kpi_weekly"]:
        if week["week_start"] == EARLIER_DAY:
            week["data_year"] = 1


CHANGES = [
    a_pair_is_missing,
    a_pair_has_the_number_of_another_group,
    a_count_that_its_group_does_not_add_up_to,
    a_share_of_an_earlier_group_that_is_not_its_count,
    a_share_of_a_later_group_that_is_not_its_count,
    an_earlier_group_of_two_sizes,
    a_later_group_of_two_sizes,
    a_share_of_a_count_that_is_not_shown,
    a_new_customer_who_bought_in_year_1,
    a_group_is_missing,
    two_groups_have_changed_names,
    a_group_of_another_size_than_in_the_table_of_moves,
    a_share_of_all_customers_that_is_not_its_count,
    more_buyers_than_customers,
    a_share_of_buyers_that_is_not_its_count,
    other_buyers_than_the_buying_groups_hold,
    a_purchase_in_year_1_by_the_group_that_did_not_buy,
    a_buying_group_with_fewer_weeks_than_customers,
    shares_of_the_spend_that_do_not_add_up,
    a_figure_of_year_2_without_its_buyers,
    a_hidden_group_that_shows_a_figure,
    other_kept_customers_than_question_6,
    other_lost_customers_than_question_6,
    other_new_customers_than_question_6,
    other_pieces_than_the_yearly_sales,
    the_data_goes_on_after_the_later_day,
    the_data_starts_in_another_week,
    year_2_starts_a_week_later,
]


@pytest.mark.parametrize("change", CHANGES, ids=lambda change: change.__name__)
def test_a_sentence_that_is_no_longer_true_stops_the_page(small, change):
    moves_page.render(small, NO_RUN)
    change(small)
    with pytest.raises(FindingsError, match="The tables no longer support this sentence"):
        moves_page.render(small, NO_RUN)


def test_two_figures_that_differ_in_the_last_digits_are_the_same_figure(small):
    """BigQuery and the page divide in their own ways, so the last digits can differ."""
    for row in small["customer_moves"]:
        for column in ("share_of_the_earlier_group", "share_of_the_later_group"):
            row[column] = row[column] * (1 + 1e-13)
    moves_page.render(small, NO_RUN)


def test_the_tables_of_the_made_up_world_pass_what_the_page_asks_of_them(made_up):
    moves_page.check_the_tables(made_up)


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def test_every_chart_can_be_drawn(made_up, small, tmp_path):
    for name, tables in (("made_up", made_up), ("small", small)):
        drawn = moves_charts.draw_all(tables, tmp_path / name)
        assert [path.stem for path in drawn] == [chart.__name__ for chart in moves_charts.CHARTS]
        for path in drawn:
            width, height = width_and_height(path)
            assert width == moves_charts.WIDTH_IN_DOTS == round(charts.WIDTH * charts.DPI)
            assert 400 < height < 1600
        # Drawn twice from the same tables, a picture is the same file.
        again = moves_charts.draw_all(tables, tmp_path / name / "again")
        for picture, same_picture in zip(drawn, again, strict=True):
            assert picture.read_bytes() == same_picture.read_bytes()


def test_the_charts_can_be_drawn_when_figures_are_left_empty(small, tmp_path):
    world = world_with(one=(REGULAR, BACK, 7), two=(FREQUENT, GONE, 5))
    world["moves"][OCCASIONAL] = [0] * len(LATER_GROUPS)
    for what in ("weeks", "pieces"):
        world[what][OCCASIONAL] = (0, 0)
    world["spend"][OCCASIONAL] = (0.0, 0.0)
    tables = tables_of(world)
    assert len(moves_charts.draw_all(tables, tmp_path)) == len(moves_charts.CHARTS)
    # A picture with a line of words under it is higher than one without.
    moves_charts.draw_all(small, tmp_path / "all shown")
    for name in ("where_the_customers_went", "gone_and_frequent_a_year_later"):
        with_a_line = width_and_height(tmp_path / f"{name}.png")[1]
        without = width_and_height(tmp_path / "all shown" / f"{name}.png")[1]
        assert with_a_line > without, name


def test_a_cell_of_a_grid_is_a_share_a_hidden_share_or_nothing_to_count():
    world = world_with(one=(REGULAR, BACK, 7))
    world["moves"][OCCASIONAL] = [0] * len(LATER_GROUPS)
    for what in ("weeks", "pieces"):
        world[what][OCCASIONAL] = (0, 0)
    world["spend"][OCCASIONAL] = (0.0, 0.0)
    world["moves"][GONE_OR_NO_PURCHASE_YET][PLACE[NEW]] = 0
    tables = tables_of(world)
    went, came = moves_charts.share_of_the_earlier_group, moves_charts.share_of_the_later_group
    assert went(tables, FREQUENT, FREQUENT) == 300 / 560
    assert came(tables, FREQUENT, FREQUENT) == 300 / 470
    # A pair that cannot happen counts nobody: a share of nothing, not a hidden one.
    assert went(tables, FREQUENT, NO_PURCHASE_YET) == 0.0
    # A count of 1 to 9 customers is left empty in the table, with both of its shares.
    assert went(tables, REGULAR, BACK) is None and came(tables, REGULAR, BACK) is None
    # A group without any customer has no shares.
    assert went(tables, OCCASIONAL, GONE) == NOTHING_TO_COUNT
    assert came(tables, OCCASIONAL, GONE) == 0.0
    assert came(tables, REGULAR, NEW) == NOTHING_TO_COUNT
    assert went(tables, REGULAR, NEW) == 0.0


def test_what_is_written_at_the_end_of_a_bar():
    label = moves_charts.label_of_a_bar
    assert label(0.123, 50, moves_charts.one_digit_percent) == "12.3%"
    assert label(0.0, 50, moves_charts.one_digit_percent) == "0.0%"
    assert label(13.04, 50, moves_charts.one_digit) == "13.0"
    assert label(None, 0, moves_charts.one_digit) == NO_CUSTOMERS
    assert label(None, 50, moves_charts.one_digit) == NOT_SHOWN
    assert label(None, None, moves_charts.one_digit) == NOT_SHOWN
    assert moves_charts.length_of_a_bar(None) == 0.0
    # Not every bar of the page is a share, so the line under a chart speaks of a figure.
    assert moves_charts.about_figures_not_shown(["1.0", NOT_SHOWN]) == [
        '"not shown": the figure rests on a count of 1 to 9 customers.'
    ]
    assert moves_charts.about_figures_not_shown(["1.0", NO_CUSTOMERS]) == []
    assert moves_charts.DASH_IS_NOT_SHOWN.endswith(
        "A count of 1 to 9 customers is not shown, and neither is its share."
    )


def test_the_names_of_the_groups_fit_in_the_room_that_a_chart_gives_them():
    longest = max(len(name) for name in EARLIER_GROUPS)
    assert longest == len(GONE_OR_NO_PURCHASE_YET) <= moves_charts.LETTERS_IN_A_ROW_NAME
    for name in LATER_GROUPS:
        lines = moves_charts.in_lines(name, moves_charts.LETTERS_IN_A_COLUMN_NAME).splitlines()
        assert len(lines) <= 2, name
    assert moves_charts.in_lines(NO_PURCHASE_YET, 11) == "No purchase\nyet"


def test_the_two_days_are_compared_like_with_like():
    assert moves_charts.SAME_ON_THE_LATER_DAY == {
        FREQUENT: (FREQUENT,),
        REGULAR: (REGULAR,),
        OCCASIONAL: (OCCASIONAL,),
        NEW_OR_BACK: (NEW, BACK),
        SLIPPING_AWAY: (SLIPPING_AWAY,),
        GONE_OR_NO_PURCHASE_YET: (GONE, NO_PURCHASE_YET),
    }
    # Every group of the later day belongs to exactly one group of the earlier day.
    later = [name for names in moves_charts.SAME_ON_THE_LATER_DAY.values() for name in names]
    assert sorted(later) == sorted(LATER_GROUPS)
    assert moves_charts.BOUGHT_IN_YEAR_1 == EARLIER_GROUPS[:5]
    assert moves_page.BOUGHT_IN_YEAR_2 == LATER_GROUPS[:6]
    assert len(moves_page.CANNOT_HAPPEN) == 10


def test_the_charts_of_the_pages_do_not_share_a_folder_or_a_name():
    others = (charts, markdown_charts, target_charts, model_charts, replay_charts, groups_charts)
    folders = [module.FOLDER for module in others] + [moves_charts.FOLDER]
    assert len(set(folders)) == len(others) + 1
    assert moves_charts.FOLDER.parent == CUSTOMER_MOVES.folder
    names = {chart.__name__ for chart in moves_charts.CHARTS}
    assert len(names) == len(moves_charts.CHARTS) == 6
    for other in others:
        assert not names & {chart.__name__ for chart in other.CHARTS}


# ----------------------------------------------------------------------------------------
# The page in the repository, and the saved tables it is written from
# ----------------------------------------------------------------------------------------

PAGE = ROOT / moves_page.PAGE
SAVED = ROOT / CUSTOMER_MOVES.folder
CHARTS = ROOT / moves_charts.FOLDER
# The heading on the decisions page under which everything is listed that was changed on
# the page of the step after its result was known.
WHAT_HAPPENED = moves_page.WHAT_HAPPENED
# The run that printed the tables of this step for the first time. Every later step prints
# all tables again, and the saved tables then name that later run. The decisions page tells
# what happened when the moves were counted, so it keeps naming this one.
FIRST_PRINT = "52134878250"


@pytest.fixture(scope="module")
def saved() -> tuple[dict, str]:
    """Both sets of saved tables together, as the page reads them, and their run."""
    customer_moves, run = saved_answers(CUSTOMER_MOVES, SAVED)
    business, business_run = saved_answers(BUSINESS_QUESTIONS, ROOT / BUSINESS_QUESTIONS.folder)
    assert run == business_run, "the saved tables come from different runs"
    return {**business, **customer_moves}, run


@pytest.fixture(scope="module")
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


def test_the_saved_tables_are_complete_and_unchanged(saved):
    tables, run = saved
    assert run.isdigit()
    names = [table.name for table in CUSTOMER_MOVES.tables]
    assert names == ["customer_moves", "customer_moves_by_earlier_group"]
    assert set(tables) >= set(names)
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{name}.csv" for name in names)])
    assert len(tables["customer_moves"]) == len(EARLIER_GROUPS) * len(LATER_GROUPS) == 48
    assert len(tables["customer_moves_by_earlier_group"]) == len(EARLIER_GROUPS) == 6


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(CUSTOMER_MOVES, folder)[1].isdigit()

    file = folder / "customer_moves_by_earlier_group.csv"
    text = file.read_text(encoding="utf-8")
    first_group = "\n1,Frequent,"
    assert text.count(first_group) == 1
    file.write_text(text.replace(first_group, first_group + "1"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"customer_moves_by_earlier_group\.csv was changed"):
        saved_answers(CUSTOMER_MOVES, folder)


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, page):
    """If this fails, run: uv run python -m retail.reports.moves_page"""
    tables, run = saved
    assert moves_page.render(tables, run) == page


def shares_a_year_later(tables: dict, later: str, order: tuple[str, ...]) -> list[float | None]:
    """Of the customers of each earlier group, the share who are in one later group. It is
    worked out here from the count of the pair and the size of the group."""
    counts = {
        (row["earlier_group"], row["later_group"]): row["customers"]
        for row in tables["customer_moves"]
    }
    sizes = {
        row["earlier_group"]: row["customers"] for row in tables["customer_moves_by_earlier_group"]
    }
    shares = []
    for name in order:
        count, size = counts[name, later], sizes[name]
        shares.append(None if count is None or not size else count / size)
    return shares


def each_higher_or_lower(shares: list[float | None], rises: bool) -> bool:
    """Whether each share is higher, or lower, than the one before it."""
    return all(
        before is not None and after is not None and (after > before if rises else after < before)
        for before, after in zip(shares, shares[1:], strict=False)
    )


def test_the_verdict_on_the_page_is_the_verdict_of_the_saved_tables(saved, page):
    """Worked out here a second time, straight from the counts of the two tables."""
    tables, _ = saved
    gone = shares_a_year_later(
        tables, "Gone", ("Frequent", "Regular", "Occasional", "Slipping away")
    )
    frequent = shares_a_year_later(tables, "Frequent", ("Frequent", "Regular", "Occasional"))
    check = the_check(tables)
    assert check.gone.holds is each_higher_or_lower(gone, rises=True)
    assert check.frequent.holds is each_higher_or_lower(frequent, rises=False)
    lasts = each_higher_or_lower(gone, rises=True) and each_higher_or_lower(frequent, rises=False)
    assert check.holds is lasts
    text = in_one_line(page)
    assert (f"**{THE_ORDER_LASTS}.**" in text) is lasts
    assert (f"**{THE_ORDER_DOES_NOT_LAST}**" in text) is not lasts
    for value in (*gone, *frequent):
        if value is not None:
            assert share(value) in text


def test_the_saved_tables_agree_with_each_other(saved):
    """The checks in dbt make sure of this in BigQuery. Here it is seen on the saved copies."""
    tables, _ = saved
    moves_page.check_the_tables(tables)
    pairs = moves_charts.pairs(tables)
    groups = moves_page.by_name(tables)
    everybody = moves_charts.all_customers(tables)
    # Every customer of the customer file is in one pair: question 7 counted the same file.
    assert everybody == sum(row["customers"] for row in tables["customers_by_age_group"])
    if all(row["customers"] is not None for row in pairs.values()):
        assert sum(row["customers"] for row in pairs.values()) == everybody
    # Question 6 of step 1.2 counted the customers who were kept, lost and new in another
    # way. Each of its three counts is a block of the table of moves.
    across = {row["group_order"]: row["customers"] for row in tables["customers_across_years"]}
    bought_in_year_1 = [name for name in EARLIER_GROUPS if name != GONE_OR_NO_PURCHASE_YET]
    bought_in_year_2 = [name for name in LATER_GROUPS if name not in (GONE, NO_PURCHASE_YET)]
    for place, earlier, later in (
        (1, bought_in_year_1, bought_in_year_2),
        (2, bought_in_year_1, [GONE]),
        (3, [GONE_OR_NO_PURCHASE_YET], bought_in_year_2),
    ):
        counts = [pairs[before, after]["customers"] for before in earlier for after in later]
        if None not in counts:
            assert sum(counts) == across[place]
    # Whoever is in the file without a purchase in the data is in "No purchase yet" on the
    # later day, which lies after the last day of the data. Question 7 counted the
    # customers with a purchase.
    with_a_purchase = sum(row["buying_customers"] for row in tables["customers_by_age_group"])
    assert moves_charts.size_of_the_later_group(tables, NO_PURCHASE_YET) == (
        everybody - with_a_purchase
    )
    # The pieces of the groups are the pieces of the two years of step 1.2.
    whole_year = next(
        row for row in tables["sales_year_on_year"] if row["period_name"] == "Whole year"
    )
    for year in (1, 2):
        pieces = [row[f"pieces_year_{year}"] for row in groups.values()]
        if None not in pieces:
            assert sum(pieces) == whole_year[f"pieces_year_{year}"]
    # The shares of a column add up to the whole.
    for column in ("share_of_customers", *moves_page.SHARES_OF_A_YEAR):
        shares = [row[column] for row in groups.values()]
        if None not in shares:
            assert sum(shares) == pytest.approx(1.0, abs=1e-9), column
    # A customer who bought in a year did so in at least one week, and in at most 52.
    for name, row in groups.items():
        if name != GONE_OR_NO_PURCHASE_YET:
            assert (
                row["customers"]
                <= row["customer_weeks_with_purchase_year_1"]
                <= 52 * row["customers"]
            )
        bought = row["customers_who_bought_in_year_2"]
        if bought is not None:
            assert bought <= row["customer_weeks_with_purchase_year_2"] <= 52 * bought


def test_no_saved_count_is_a_count_of_1_to_9_customers(saved):
    tables, _ = saved
    for table in CUSTOMER_MOVES.tables:
        rows = tables[table.name]
        names = list(rows[0])
        as_rows = [tuple(row[name] for name in names) for row in rows]
        check_table(table, names, as_rows, SMALLEST_GROUP)


def test_every_chart_of_the_page_is_in_the_repository(saved, tmp_path, page):
    drawn = moves_charts.draw_all(saved[0], tmp_path)
    names = sorted(path.name for path in drawn)
    # The same pictures, no more and no fewer, are in the repository and on the page.
    assert names == sorted(path.name for path in CHARTS.iterdir())
    assert names == sorted(Path(target).name for target in re.findall(r"\(([^)]+\.png)\)", page))
    for path in drawn:
        assert width_and_height(CHARTS / path.name) == width_and_height(path)


def test_every_picture_and_every_link_of_the_page_leads_somewhere(page):
    targets = re.findall(r"\]\(([^)\s]+)\)", page)
    outside = [target for target in targets if target.startswith("https://")]
    files = [target for target in targets if target not in outside]
    assert outside and files
    for target in files:
        path, _, _ = target.partition("#")
        found = (PAGE.parent / path).resolve()
        assert found.exists(), f"The page links to {target}, which does not exist."
        assert ROOT.resolve() in found.parents
    for table in CUSTOMER_MOVES.tables:
        assert f"/{table.name}.csv)" in page and f"/{table.name}.sql)" in page


def test_the_page_says_that_the_rules_came_first(page):
    assert f"/commit/{moves_page.RULES_COMMIT})" in page
    assert f"/commit/{moves_page.PAGE_CODE_COMMIT})" in page
    assert re.fullmatch(r"[0-9a-f]{40}", moves_page.PAGE_CODE_COMMIT)
    assert moves_page.RULES_COMMIT != moves_page.PAGE_CODE_COMMIT
    for run in (moves_page.FIRST_TRIAL, moves_page.FIRST_BUILD):
        assert run.isdigit()
        assert f"/actions/runs/{run})" in page
    for commit, _ in moves_page.COMMITS_BETWEEN:
        assert re.fullmatch(r"[0-9a-f]{40}", commit)
        assert f"/commit/{commit})" in page
    text = in_one_line(page)
    assert "No day, rule, read-out or check was changed because of a result." in text
    assert "nobody looked at the tables of that trial" in text
    assert "The code that writes this page was pushed before any result was printed" in text
    # The page sends its reader to the list of what was changed after the result was known,
    # so that list has to exist.
    assert f'under "{WHAT_HAPPENED}"' in text
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    assert decisions.count(f"**{WHAT_HAPPENED}.**") == 1


def test_the_page_from_the_real_tables_holds_what_was_mended(saved, page):
    """The mend, seen on the page that is in the repository."""
    tables, _ = saved
    text = in_one_line(page)
    # The share of each later group that had not bought in year 1, worked out here from the
    # counts. New and Back are not compared: their rules decide that share.
    pairs = moves_charts.pairs(tables)
    compared = {}
    for name in LATER_GROUPS:
        if name in (NEW, BACK, GONE, NO_PURCHASE_YET):
            continue
        count = pairs[GONE_OR_NO_PURCHASE_YET, name]["customers"]
        size = moves_charts.size_of_the_later_group(tables, name)
        assert count is not None and size
        compared[name] = count / size
    highest = max(compared, key=compared.get)
    lowest = min(compared, key=compared.get)
    assert (
        f'is highest in the group "{highest}" ({share(compared[highest])}) and lowest in '
        f'the group "{lowest}" ({share(compared[lowest])}). New and Back are left out of '
        f"that comparison, because their rules decide it." in text
    )
    for name in moves_page.DECIDED_BY_THEIR_RULE:
        assert f'in the group "{name}" (' not in text
    # What the rule of Back decides is said as what it is, with the share next to it.
    back = pairs[GONE_OR_NO_PURCHASE_YET, BACK]
    assert back["customers"] is not None
    part_of_back = back["customers"] / moves_charts.size_of_the_later_group(tables, BACK)
    assert (
        "Every Back customer had bought before year 2, so the Back customers who had not "
        "bought in year 1 are those who bought in the six days before it "
        f"({share(part_of_back)} of the group)." in text
    )
    # In the real tables that share of Back is lower than every share that is compared,
    # which is how the mistake came to be seen.
    assert part_of_back < compared[lowest]


# ----------------------------------------------------------------------------------------
# The pages that are typed by hand
# ----------------------------------------------------------------------------------------

# A percentage such as 11.2%, or a count with a comma in it such as 31,788,324.
FIGURE = re.compile(r"(?<![0-9.,])(?:[0-9]+(?:\.[0-9]+)?%|[0-9]{1,3}(?:,[0-9]{3})+)(?![0-9])")
THE_VERDICT = {True: THE_ORDER_LASTS, False: THE_ORDER_DOES_NOT_LAST}
# The walkthrough of the stage that ends with this step. It is typed by hand as well.
WALKTHROUGH = "docs/walkthroughs/stage_2b.md"


def text_of(name: str) -> str:
    return in_one_line((ROOT / name).read_text(encoding="utf-8"))


def part_of(text: str, start: str, end: str) -> str:
    """The piece of a page from some words up to other words that follow them."""
    assert text.count(start) == 1, f"the words {start!r} do not stand on the page exactly once"
    begin = text.index(start)
    return text[begin : text.index(end, begin)]


def place_of(figure: str, text: str) -> int:
    """Where a figure stands in a text for the first time, or -1 if it does not.

    It is looked for as a whole figure: 1.1% is not found in 21.1%.
    """
    found = re.search(rf"(?<![0-9.,]){re.escape(figure)}", text)
    return -1 if found is None else found.start()


def what_the_pages_typed_by_hand_say() -> dict[str, str]:
    """The pieces of four pages that repeat results of this step, by the name of the page."""
    return {
        # The paragraph after it tells step 4.1, and tests/test_lists_page.py reads that one.
        "README.md": part_of(
            text_of("README.md"), "**The order of the groups ", "**Buy again finds more buyers"
        ),
        "CLAUDE.md": part_of(text_of("CLAUDE.md"), "- Done: step 2B.2", "- The rules of step 2B.2"),
        "docs/decisions.md": part_of(
            text_of("docs/decisions.md"), f"**{WHAT_HAPPENED}.**", "### During stage 4"
        ),
        # The part before it tells step 2B.1, and tests/test_groups_page.py reads that one.
        # The part after it draws on both steps, so its figures stand on two pages.
        WALKTHROUGH: part_of(
            text_of(WALKTHROUGH),
            "## Step 2B.2: how customers move between the groups over a year",
            "## What a marketing team can take from this",
        ),
    }


def shares_of_the_check(tables: dict) -> tuple[list[str], list[str]]:
    """The shares of the two orders of the check, as the pages write them."""
    check = the_check(tables)
    return tuple(
        [share(value) for _, value in order.shares if value is not None]
        for order in (check.gone, check.frequent)
    )


def test_a_figure_is_looked_for_as_a_whole_figure():
    assert place_of("1.1%", "Regular 21.1%, Frequent 1.1%") == len("Regular 21.1%, Frequent ")
    assert place_of("1.1%", "Regular 21.1%") == -1
    assert place_of("0.6%", "20.6% and 10.6%") == -1
    assert FIGURE.findall("47.3% of 1,002,318 customers in 12.2 weeks of 2020") == [
        "47.3%",
        "1,002,318",
    ]


def test_the_pages_typed_by_hand_repeat_the_verdict_of_the_saved_tables(saved):
    """Nobody may type a result that the saved tables do not hold. So these pieces of the
    front page, of the status, of the decisions page and of the walkthrough are compared
    with the tables."""
    tables, _ = saved
    check = the_check(tables)
    gone, frequent = shares_of_the_check(tables)
    assert len(gone) == len(ORDER_OF_GONE) and len(frequent) == len(ORDER_OF_FREQUENT)
    for name, part in what_the_pages_typed_by_hand_say().items():
        assert THE_VERDICT[check.holds] in part, f"{name} does not give the verdict"
        assert THE_VERDICT[not check.holds] not in part, f"{name} gives the wrong verdict"
        # The shares of the check, in the order of the check: first who is Gone a year
        # later, then who is Frequent.
        places = [place_of(value, part) for value in (*gone, *frequent)]
        assert -1 not in places, f"{name} does not give the shares of the check"
        assert places == sorted(places), f"{name} does not give the shares in their order"
    # The front page has the first and the last share of who is Gone in its table of findings.
    front_page = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
    rows = [line for line in front_page if line.startswith("| A year later,")]
    assert len(rows) == 1, "the table of findings has no row about the moves, or several"
    assert f"**{gone[-1]}**" in rows[0] and place_of(gone[0], rows[0]) != -1


def test_the_decisions_page_lists_what_was_changed_after_the_result_was_known():
    """The page of the step sends its readers to that list, so each mend has its line."""
    part = what_the_pages_typed_by_hand_say()["docs/decisions.md"]
    # The runs behind the result, and the two commits that came before it.
    for run in (moves_page.FIRST_TRIAL, moves_page.FIRST_BUILD, FIRST_PRINT):
        assert f"/actions/runs/{run})" in part
    for commit in (moves_page.RULES_COMMIT, moves_page.PAGE_CODE_COMMIT):
        assert f"/commit/{commit})" in part
    for words in (
        "A share that a rule decides is no longer set against the shares of other groups.",
        "The paragraph that names the commit with the code of the page appeared after the "
        "result was known.",
        "Nothing else on the page was changed after the result was known:",
        "No count is left empty, and no count can be worked out that is not shown.",
        "The older pages were written again, and only the run they name changed.",
    ):
        assert f"**{words}**" in part, words


def test_every_figure_that_a_page_typed_by_hand_repeats_stands_on_the_page(page):
    """The page of the step is written by code from the saved tables. A figure that only a
    page typed by hand has is a typing mistake, or a result that nobody can trace."""
    on_the_page = set(FIGURE.findall(page))
    for name, part in what_the_pages_typed_by_hand_say().items():
        figures = set(FIGURE.findall(part))
        assert len(figures) >= 3, f"{name} names hardly any figure"
        assert sorted(figures - on_the_page) == [], f"{name} has figures that the page lacks"


def test_the_page_on_the_result_tables_describes_the_saved_tables(saved):
    tables, _ = saved
    result_tables = text_of("docs/result_tables.md")
    part = part_of(
        result_tables,
        "## The tables of the moves between the groups",
        "## The tables of the two simple lists",
    )
    for table in CUSTOMER_MOVES.tables:
        assert re.search(rf"\| `{table.name}` \| [^|]+ \| {len(tables[table.name])} \|", part)
    everybody = whole(moves_charts.all_customers(tables))
    assert re.search(rf"\| `dim_customer_moves` \| [^|]+ \| {everybody} \|", part)
    assert f"/actions/runs/{moves_page.FIRST_BUILD})" in part
    # The counts of customers in the two tables: how many are a count of nobody, how many
    # are left empty, and the smallest of the others.
    people = [
        value
        for table in CUSTOMER_MOVES.tables
        for row in tables[table.name]
        for column, value in row.items()
        if "customers" in column and not isinstance(value, (bool, float))
    ]
    assert None not in people
    assert "No count is left empty." in part
    nobody = [row for row in tables["customer_moves"] if row["customers"] == 0]
    assert len(nobody) == len(moves_page.CANNOT_HAPPEN) == 10
    assert "Ten pairs hold nobody" in part
    smallest = whole(min(value for value in people if value))
    assert f"Every other count in the two tables is at least {smallest} customers." in part
    # The run that printed the saved tables is named where the page compares the builds.
    assert f"/actions/runs/{saved[1]})" in result_tables


def test_the_status_names_the_page_and_keeps_the_figures_of_this_step_together():
    status = text_of("CLAUDE.md")
    done = part_of(status, "- Done: step 2B.2", "- Found in step 2B.2")
    assert "`docs/customer_moves.md` is the page of the step" in done
    assert f"`{WALKTHROUGH}` is the walkthrough" in done
    # The tests of the earlier steps read the status up to the rules of their step, so the
    # parts of the steps must stay apart and in order.
    assert status.index("The rules of step 2B.1") < status.index("Done: step 2B.2")
    assert status.index("Found in step 2B.2") < status.index("The rules of step 2B.2")


def test_the_walkthrough_of_stage_2b_tells_both_steps_and_what_is_still_open():
    """The walkthrough sums up the two steps that were built. So it sends its reader to
    the page of each step and to the decisions, and it says that the third step of the
    design, which only the owner can ask for, was not built."""
    walkthrough = text_of(WALKTHROUGH)
    for page_of_a_step in ("customer_groups.md", "customer_moves.md"):
        assert f"(../{page_of_a_step})" in walkthrough
    assert "(../decisions.md#during-stage-2b)" in walkthrough
    # The two steps are told one after the other, each under its own heading.
    headings = (
        "## Step 2B.1: eight groups by plain rules",
        "## Step 2B.2: how customers move between the groups over a year",
        "## What a marketing team can take from this",
    )
    places = [walkthrough.index(heading) for heading in headings]
    assert places == sorted(places)
    not_built = part_of(walkthrough, "## The two steps", "## What exists now")
    assert "It is taken up only if the owner asks for it, and the owner has not asked." in not_built
    assert "| 2B.3 |" not in walkthrough, "the walkthrough lists a step that was not built"
    # The front page lists the walkthrough with the others.
    assert f"]({WALKTHROUGH})" in (ROOT / "README.md").read_text(encoding="utf-8")
