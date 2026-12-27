"""The page on the customer groups is written by code, whatever the tables say.

The page of step 2B.1 (docs/customer_groups.md) describes eight groups of customers and says
whether the groups tell the customers apart, by a check that was written down before any
group was counted. Nobody knew the answer before the tables had been built from the full
data. So the code that writes the page has a sentence for either outcome, and these tests
try each of them. They were written before any result was printed.

Two kinds of made-up tables are used here.

The first are the result tables of the made-up world (tests/conftest.py): a few hundred
made-up customers who buy by chance. That world is small. Many of its counts are 1 to 9
customers and are left empty, and one group has no customer at all. The page has to cope
with both.

The second is a small world that is written out below, group by group. Every count in it is
nobody or at least ten customers, as it is likely to be in the real data, so every sentence
of the page can be written. Some tests change a number in a copy of it, to bring about an
outcome or to see that the page then refuses to be written.

Every number in this file is made up or changed on purpose. None is a result, and none is
kept.
"""

from __future__ import annotations

import copy
import re
import struct
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest
import yaml
from local_bench import DBT_PROJECT

from retail.propensity.plan import customers_in_top_tenth
from retail.reports import (
    charts,
    findings,
    groups_charts,
    groups_page,
    markdown_charts,
    model_charts,
    replay_charts,
    target_charts,
)
from retail.reports.answers import (
    BUSINESS_QUESTIONS,
    CUSTOMER_GROUPS,
    REPLAY,
    SMALLEST_GROUP,
    AnswersError,
    as_csv,
    from_csv,
    in_order,
)
from retail.reports.customer_groups import (
    BACK,
    FREQUENT,
    GONE,
    GROUPS,
    NEW,
    NO_PURCHASE_YET,
    OCCASIONAL,
    ORDER_OF_THE_CHECK,
    REGULAR,
    SLIPPING_AWAY,
    THE_GROUPS_DO_NOT_TELL_APART,
    THE_GROUPS_TELL_APART,
    the_check,
)
from retail.reports.findings import FindingsError
from retail.reports.groups_charts import DAY, NOT_SHOWN, NOTHING_TO_COUNT
from retail.reports.model_charts import MOST_OFTEN, MOST_RECENT
from retail.reports.replay_charts import rule_to_beat

ROOT = Path(__file__).parents[1]
PNG_START = b"\x89PNG\r\n\x1a\n"
# A run on GitHub has a number. The made-up tables come from no run.
NO_RUN = "1"
SETTINGS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]

HEADINGS = [
    "## In short",
    "## The rules were written first",
    "## The eight groups and their rules",
    "## How big each group is and what it is worth",
    "## What each group did next, and the check",
    "## Who is in each group",
    "## What each group buys",
    "## What the model thinks of each group",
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
        for table_set in (BUSINESS_QUESTIONS, REPLAY, CUSTOMER_GROUPS):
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
    return in_one_line(groups_page.render(tables, NO_RUN))


def table_rows(tables: dict) -> list[str]:
    """The rows of the tables of the page, each as it is written: on one line.

    page_of puts the whole page on one line and makes one blank of every run of blanks, so
    a cell that is left blank cannot be told from the bar next to it there. Here it can.
    """
    page = groups_page.render(tables, NO_RUN)
    return [line for line in page.splitlines() if line.startswith("|")]


def width_and_height(picture: Path) -> tuple[int, int]:
    """The size of a PNG picture in dots. It is written right after the start of the file."""
    start = picture.read_bytes()[:24]
    assert start[:8] == PNG_START, f"{picture.name} is not a PNG picture"
    return struct.unpack(">II", start[16:24])


# ----------------------------------------------------------------------------------------
# A small world in which every count is nobody or at least ten customers
# ----------------------------------------------------------------------------------------

AGES = (
    "16 to 19",
    "20 to 24",
    "25 to 29",
    "30 to 39",
    "40 to 49",
    "50 to 59",
    "60 to 69",
    "70 and older",
    "Age not known",
)
# The index groups of this world. "Made-up men" comes before "Made-up women" in the
# alphabet, and the women's pieces are the most: the page orders by pieces.
KINDS = ("Made-up women", "Made-up men", "Made-up children")


def a_group(
    customers: int,
    news: int,
    weeks: int,
    pieces: int,
    channel_2: int,
    spend: float,
    afterwards: int,
    pieces_afterwards: int,
    ages: tuple[int, ...],
    kind_customers: tuple[int, ...] = (0, 0, 0),
    kind_pieces: tuple[int, ...] = (0, 0, 0),
    top_model: int = 0,
    top_rule: int = 0,
    expected: int = 0,
    bought: int = 0,
) -> dict:
    """The made-up figures of one customer group, as whole numbers and one spend."""
    assert sum(ages) == customers and sum(kind_pieces) == pieces
    return dict(
        customers=customers,
        news=news,
        weeks=weeks,
        pieces=pieces,
        channel_2=channel_2,
        spend=spend,
        afterwards=afterwards,
        pieces_afterwards=pieces_afterwards,
        ages=ages,
        kind_customers=kind_customers,
        kind_pieces=kind_pieces,
        top_model=top_model,
        top_rule=top_rule,
        expected=expected,
        bought=bought,
    )


# 5,000 customers. Of them 3,700 bought in the 52 weeks and have a score, so the top tenth
# holds 370. The share who bought afterwards falls in the order of the check: 80%, 50%,
# 25%, 10% and 3%.
WORLD = {
    FREQUENT: a_group(
        400, 240, 8_000, 30_000, 18_000, 900.0, 320, 4_000,
        (20, 80, 80, 80, 60, 40, 20, 10, 10),
        (390, 200, 150), (20_000, 6_000, 4_000), 290, 370, 130, 140,
    ),
    REGULAR: a_group(
        900, 450, 5_400, 18_000, 12_000, 600.0, 450, 2_500,
        (60, 200, 180, 160, 120, 90, 50, 20, 20),
        (850, 300, 250), (12_000, 3_500, 2_500), 60, 0, 110, 100,
    ),
    OCCASIONAL: a_group(
        1_500, 600, 2_700, 7_000, 5_000, 250.0, 375, 1_200,
        (150, 400, 300, 250, 150, 120, 70, 30, 30),
        (1_300, 300, 250), (5_000, 1_200, 800), 0, 0, 60, 55,
    ),
    NEW: a_group(
        200, 70, 260, 700, 490, 24.0, 60, 200,
        (40, 60, 30, 30, 20, 10, 0, 0, 10),
        (170, 40, 30), (500, 120, 80), 10, 0, 20, 22,
    ),
    BACK: a_group(
        100, 40, 150, 400, 250, 14.0, 35, 100,
        (10, 20, 20, 20, 10, 10, 10, 0, 0),
        (90, 20, 15), (300, 60, 40), 10, 0, 12, 10,
    ),
    SLIPPING_AWAY: a_group(
        600, 200, 900, 2_400, 1_000, 90.0, 60, 150,
        (50, 150, 120, 100, 70, 50, 30, 20, 10),
        (520, 120, 90), (1_700, 400, 300), 0, 0, 10, 12,
    ),
    GONE: a_group(
        1_000, 300, 0, 0, 0, 0.0, 30, 60,
        (80, 250, 200, 170, 120, 90, 50, 20, 20),
    ),
    NO_PURCHASE_YET: a_group(
        300, 120, 0, 0, 0, 0.0, 45, 90,
        (40, 80, 60, 50, 30, 20, 10, 0, 10),
    ),
}  # fmt: skip


def part(top: float, bottom: float) -> float | None:
    """A share as dbt writes it: empty where there is nothing to divide by."""
    return top / bottom if bottom else None


def tables_of(world: dict) -> dict:
    """The four result tables of the customer groups, as dbt would build them from a world.

    Every count of the world is nobody or at least ten customers, so nothing is left empty
    here. A test that needs an empty figure takes it away afterwards.
    """
    everybody = sum(figures["customers"] for figures in world.values())
    all_pieces = sum(figures["pieces"] for figures in world.values())
    all_spend = sum(figures["spend"] for figures in world.values())
    all_afterwards = sum(figures["pieces_afterwards"] for figures in world.values())
    top_model = sum(figures["top_model"] for figures in world.values())
    top_rule = sum(figures["top_rule"] for figures in world.values())
    the_groups, by_age, by_kind, with_model = [], [], [], []
    for place, name in enumerate(GROUPS, start=1):
        figures = world[name]
        customers, pieces = figures["customers"], figures["pieces"]
        the_groups.append(
            {
                "group_order": place,
                "customer_group": name,
                "customers": customers,
                "share_of_customers": part(customers, everybody),
                "customers_with_fashion_news": figures["news"],
                "customer_weeks_with_purchase": figures["weeks"],
                "pieces_last_52": pieces,
                "share_of_pieces_last_52": part(pieces, all_pieces),
                "spend_last_52": figures["spend"],
                "share_of_spend_last_52": part(figures["spend"], all_spend),
                "pieces_channel_2_last_52": figures["channel_2"],
                "price_index_last_52": (
                    100 * (figures["spend"] / pieces) / (all_spend / all_pieces) if pieces else None
                ),
                "customers_who_bought_afterwards": figures["afterwards"],
                "share_who_bought_afterwards": part(figures["afterwards"], customers),
                "pieces_afterwards": figures["pieces_afterwards"],
                "share_of_pieces_afterwards": part(figures["pieces_afterwards"], all_afterwards),
            }
        )
        for age_place, (age, people) in enumerate(zip(AGES, figures["ages"], strict=True), 1):
            by_age.append(
                {
                    "group_order": place,
                    "customer_group": name,
                    "age_group_order": age_place,
                    "age_group": age,
                    "customers": people,
                    "share_of_group": part(people, customers),
                }
            )
        buys = name in groups_charts.GROUPS_WITH_A_SCORE
        if buys:
            for kind, people, bought in zip(
                KINDS, figures["kind_customers"], figures["kind_pieces"], strict=True
            ):
                by_kind.append(
                    {
                        "group_order": place,
                        "customer_group": name,
                        "index_group_name": kind,
                        "customers": people,
                        "share_of_group_customers": part(people, customers),
                        "pieces_last_52": bought,
                        "share_of_group_pieces": part(bought, pieces),
                    }
                )
        scored = customers if buys else 0
        with_model.append(
            {
                "group_order": place,
                "customer_group": name,
                "scored_customers": scored,
                "customers_in_top_tenth_by_model": figures["top_model"],
                "share_in_top_tenth_by_model": part(figures["top_model"], scored),
                "share_of_top_tenth_by_model": part(figures["top_model"], top_model),
                "customers_in_top_tenth_by_rule": figures["top_rule"],
                "share_of_top_tenth_by_rule": part(figures["top_rule"], top_rule),
                "customers_expected_to_buy": figures["expected"],
                "customers_who_bought": figures["bought"],
                "share_who_bought": part(figures["bought"], scored),
            }
        )
    return {
        "customer_groups": the_groups,
        "customer_groups_by_age_group": by_age,
        "customer_groups_by_index_group": by_kind,
        "customer_groups_and_the_model": with_model,
    }


def tables_with(made_up: dict, world: dict) -> dict:
    """The made-up tables with the customer groups of a small world in place of their own.

    The week of the replay that starts on the day of the groups is made to fit: as many
    scored customers, as many in the top tenth and as many buyers as the groups hold.
    """
    tables = copy.deepcopy(made_up)
    tables.update(tables_of(world))
    week = groups_page.the_week(tables)
    with_model = tables["customer_groups_and_the_model"]
    week["scored_customers"] = sum(row["scored_customers"] for row in with_model)
    week["customers_in_top_tenth"] = sum(
        row["customers_in_top_tenth_by_model"] for row in with_model
    )
    week["scored_customers_who_bought"] = sum(row["customers_who_bought"] for row in with_model)
    return tables


def world_with(name: str, **figures) -> dict:
    """The small world with some figures of one group changed."""
    world = copy.deepcopy(WORLD)
    world[name].update(figures)
    return world


@pytest.fixture
def small(made_up) -> dict:
    """The tables of the small world. A test may change them."""
    return tables_with(made_up, WORLD)


def the_row(tables: dict, table: str, name: str) -> dict:
    return next(row for row in tables[table] if row["customer_group"] == name)


def hide_the_group(tables: dict, name: str) -> None:
    """A group of 1 to 9 customers: every figure about it is left empty, in all four tables."""
    for table in CUSTOMER_GROUPS.tables:
        for row in tables[table.name]:
            if row["customer_group"] != name:
                continue
            for column in row:
                if column not in table.keys and column not in ("customer_group", "age_group"):
                    row[column] = None


def hide(row: dict, *columns: str) -> None:
    for column in columns:
        row[column] = None


def test_the_small_world_is_a_world_that_dbt_could_have_built(small):
    """The world written out above agrees with itself, and with the rule on small counts."""
    groups_page.check_the_tables(small)
    with_model = small["customer_groups_and_the_model"]
    scored = sum(row["scored_customers"] for row in with_model)
    assert scored == 3_700
    assert sum(row["customers_in_top_tenth_by_model"] for row in with_model) == 370
    assert sum(row["customers_in_top_tenth_by_rule"] for row in with_model) == 370
    assert customers_in_top_tenth(scored) == 370
    assert sum(row["customers"] for row in small["customer_groups"]) == 5_000
    for table in CUSTOMER_GROUPS.tables:
        assert {row["customer_group"] for row in small[table.name]} <= set(GROUPS)
        for row in small[table.name]:
            for column, value in row.items():
                if "customers" in column and isinstance(value, int):
                    assert value == 0 or value >= SMALLEST_GROUP, (table.name, column)
                assert value is not None or column.startswith(("share_", "price_index"))
    # The index groups stand in the order of their pieces, which is not that of the alphabet.
    assert groups_charts.index_groups(small) == list(KINDS)
    assert sorted(KINDS) != list(KINDS)
    assert groups_charts.age_groups(small) == list(AGES)


# ----------------------------------------------------------------------------------------
# The page as a whole
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("which", ["the made-up world", "the small world"])
def test_the_page_can_be_written_from_made_up_tables(made_up, small, which):
    tables = made_up if which == "the made-up world" else small
    page = groups_page.render(tables, NO_RUN)
    assert page.startswith("# Who the customers are: eight groups by plain rules")
    assert [line for line in page.splitlines() if line.startswith("## ")] == HEADINGS
    assert page.endswith("\n") and not page.endswith("\n\n")
    # Written twice, it is the same page.
    assert groups_page.render(tables, NO_RUN) == page
    # No line of text is longer than the others of the repository. Tables and pictures are.
    for line in page.splitlines():
        if not line.startswith(("|", "![", "<!--", "     ")) and "](" not in line:
            assert len(line) <= findings.WIDTH
    assert "None" not in page and "nan" not in page
    # The charts mark a cell without anybody to count with a word. On the page such a cell
    # of a table is blank, and the word stands in a sentence only.
    assert not [
        line for line in page.splitlines() if line.startswith("|") and NOTHING_TO_COUNT in line
    ]


def test_the_made_up_world_has_figures_that_are_left_empty(made_up):
    """That world is small. The page has to be written from it all the same."""
    the_groups = made_up["customer_groups"]
    assert [row["customer_group"] for row in the_groups] == list(GROUPS)
    assert any(row["customers"] is None for row in the_groups)
    assert any(row["customers"] == 0 for row in the_groups)
    assert any(
        row["customers"] and row["customers_who_bought_afterwards"] is None for row in the_groups
    )
    page = page_of(made_up)
    assert NOT_SHOWN in page
    # The check cannot be read from that world, and the page says so.
    assert not the_check(made_up).holds
    assert f"**{THE_GROUPS_DO_NOT_TELL_APART}**" in page


def test_the_page_says_whose_project_it_is_and_what_the_data_holds(small):
    page = groups_page.render(small, NO_RUN)
    start = in_one_line(page[: page.index("## In short")])
    assert "personal project" in start
    assert "H&M has no part in it" in start
    text = in_one_line(page)
    # The data holds purchases only, and the two sales channels have numbers, not names.
    assert not re.search(r"\b(clicks?|visits?|browsing|app activity|sessions?)\b", text)
    assert not re.search(r"\b(online|offline|in store|in-store|web ?shop|e-commerce)\b", text)
    assert "The data numbers the two sales channels and does not name them." in text
    # No currency, and no id of a customer: the only long code is the commit of the rules.
    assert not re.search(r"[$€£¥]|\b(USD|EUR|SEK|dollars?|euros?|kronor)\b", page)
    assert re.findall(r"[0-9a-f]{40,}", page) == [groups_page.RULES_COMMIT]
    assert "customer_id" not in page and "customer_key" not in page
    # Sales are given as shares. The page says why.
    assert "the prices in the data are scaled numbers and no currency" in text
    # The discount answer is yes or no for each customer. No percentage off is named here.
    assert not re.search(r"[0-9]+ ?% (off|discount)", text)
    # The table of single customers is named, and the page says that nothing public reads it.
    assert "That table is about single customers, so nothing public reads it." in text


def test_every_picture_has_words_for_readers_who_cannot_see_it(small):
    page = groups_page.render(small, NO_RUN)
    words = re.findall(r"!\[([^\]]*)\]\(([^)]+)\)", page)
    assert [Path(target).stem for _, target in words] == [
        chart.__name__ for chart in groups_charts.CHARTS
    ]
    for said, target in words:
        assert len(said) > 40
        assert target.startswith(f"../{groups_charts.FOLDER.as_posix()}/")


def test_the_rules_of_the_page_are_those_of_the_decisions_page():
    assert re.fullmatch(r"[0-9a-f]{40}", groups_page.RULES_COMMIT)
    assert re.fullmatch(r"[0-9]+", groups_page.FIRST_TRIAL)
    assert re.fullmatch(r"[0-9]+", groups_page.FIRST_BUILD)
    assert groups_page.FIRST_TRIAL != groups_page.FIRST_BUILD
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    rules = decisions[
        decisions.index(
            "**Step 2B.1: groups of customers by plain rules, and a profile of each group.**"
        ) :
    ]
    assert "**The check: do the groups tell the customers apart?**" in rules
    assert f"in this order: {', '.join(ORDER_OF_THE_CHECK)}." in rules
    assert "Each share has to be lower than the one before it." in rules
    assert "the page says that the groups do not tell the customers apart" in rules
    assert "**The profile has five read-outs,**" in rules
    # The page uses the words of the rules for its verdict, and names the same order.
    assert THE_GROUPS_TELL_APART == "The groups tell the customers apart"
    assert THE_GROUPS_DO_NOT_TELL_APART == "The groups do not tell the customers apart"
    assert "(decisions.md)" in groups_page.rules_first()
    assert 'under "Step 2B.1"' in in_one_line(groups_page.rules_first())
    assert "(decisions.md)" in groups_page.can_change()


def test_the_days_of_the_page_are_the_days_that_dbt_uses():
    last_day = date.fromisoformat(SETTINGS["last_day_of_data"])
    assert DAY == last_day + timedelta(days=1) - timedelta(weeks=SETTINGS["live_weeks"])
    assert DAY == date(2020, 7, 1) and DAY.weekday() == 2
    assert groups_charts.last_day_afterwards() == last_day
    assert groups_charts.first_day_before() == date(2019, 7, 3)
    assert groups_page.FIRST_DAY_OF_DATA == date.fromisoformat(SETTINGS["first_day_of_data"])
    assert groups_charts.WEEKS_AFTERWARDS == SETTINGS["live_weeks"] == 12


def test_tables_from_two_runs_are_refused(monkeypatch):
    def from_two_runs(table_set, folder=None):
        return {}, "1" if table_set is CUSTOMER_GROUPS else "2"

    monkeypatch.setattr(groups_page, "saved_answers", from_two_runs)
    with pytest.raises(AnswersError, match="do not come from the same run"):
        groups_page.saved_tables()


# ----------------------------------------------------------------------------------------
# The check: every outcome has its sentence
# ----------------------------------------------------------------------------------------

ASKED = "The share of customers who bought in the 12 weeks from the day of the groups"
THE_ORDER = "Frequent, Regular, Occasional, Slipping away and Gone"


def test_the_page_says_so_when_the_groups_tell_the_customers_apart(small):
    assert the_check(small).holds
    page = page_of(small)
    said = (
        f"**{THE_GROUPS_TELL_APART}.** {ASKED} falls from group to group in the order that "
        f"was set in advance: Frequent 80.0%, Regular 50.0%, Occasional 25.0%, Slipping away "
        f"10.0%, Gone 3.0%."
    )
    # Once in the list at the top and once next to the table.
    assert page.count(said) == 2
    assert THE_GROUPS_DO_NOT_TELL_APART not in page


# For each pair of neighbours in the order of the check: how many customers of the second
# group have to buy afterwards for its share to be level with the share of the first.
LEVEL = {
    (FREQUENT, REGULAR): (720, "80.0%"),
    (REGULAR, OCCASIONAL): (750, "50.0%"),
    (OCCASIONAL, SLIPPING_AWAY): (150, "25.0%"),
    (SLIPPING_AWAY, GONE): (100, "10.0%"),
}


@pytest.mark.parametrize("pair", LEVEL)
@pytest.mark.parametrize("how", ["level", "higher"])
def test_the_page_says_so_when_two_neighbours_are_not_in_order(made_up, pair, how):
    before, after = pair
    level, share_before = LEVEL[pair]
    bought = level if how == "level" else level + WORLD[after]["customers"] // 100
    tables = tables_with(made_up, world_with(after, afterwards=bought))
    check = the_check(tables)
    assert not check.holds and check.first_break == pair
    share_after = f"{100 * bought / WORLD[after]['customers']:.1f}%"
    assert (share_after == share_before) == (how == "level")
    page = page_of(tables)
    said = (
        f"**{THE_GROUPS_DO_NOT_TELL_APART}**, by the check that was set in advance. {ASKED} "
        f"should fall from group to group in the order {THE_ORDER}. It does not: the share "
        f'of the group "{after}" ({share_after}) is not lower than the share of the group '
        f'"{before}" ({share_before}).'
    )
    assert page.count(said) == 2
    assert f"**{THE_GROUPS_TELL_APART}.**" not in page


def test_the_first_pair_that_is_out_of_order_is_the_one_that_is_named(made_up):
    world = world_with(OCCASIONAL, afterwards=900)
    world[GONE]["afterwards"] = 500
    tables = tables_with(made_up, world)
    assert the_check(tables).first_break == (REGULAR, OCCASIONAL)
    assert 'the share of the group "Occasional" (60.0%) is not lower than' in page_of(tables)


def test_new_back_and_no_purchase_yet_have_no_place_in_the_check(made_up):
    """Whatever those three groups did afterwards, the verdict is the same."""
    world = world_with(NEW, afterwards=200)
    world[BACK]["afterwards"] = 0
    world[NO_PURCHASE_YET]["afterwards"] = 300
    tables = tables_with(made_up, world)
    assert the_check(tables).holds
    page = page_of(tables)
    assert f"**{THE_GROUPS_TELL_APART}.**" in page
    assert "Of the New customers, 100.0% bought again" in page
    assert "Of the Back customers, 0.0% bought again" in page
    assert 'Of the customers in "No purchase yet", 100.0% bought in those weeks' in page


def test_the_check_cannot_be_read_when_a_share_is_not_shown(small):
    hide(
        the_row(small, "customer_groups", OCCASIONAL),
        "customers_who_bought_afterwards",
        "share_who_bought_afterwards",
        "pieces_afterwards",
        "share_of_pieces_afterwards",
    )
    check = the_check(small)
    assert not check.holds and check.first_break == (REGULAR, OCCASIONAL)
    page = page_of(small)
    assert (
        f"**{THE_GROUPS_DO_NOT_TELL_APART}**, by the check that was set in advance. {ASKED} "
        f"should fall from group to group in the order {THE_ORDER}. It does not: the share "
        f'of the group "Occasional" rests on a count of 1 to 9 customers and is not shown, '
        f"so the order cannot be read. The shares that the tables show: Frequent 80.0%, "
        f"Regular 50.0%, Slipping away 10.0%, Gone 3.0%."
    ) in page
    assert f"| Occasional | 1,500 | {NOT_SHOWN} | {NOT_SHOWN} | {NOT_SHOWN} |" in page
    # The pieces of that group are not shown either, so "the largest share" is said of the
    # groups that are shown.
    assert (
        'The customers of the group "Frequent" bought the largest share of the pieces that '
        "were sold in those weeks, among the groups whose figure is shown: 48.2%."
    ) in page


def test_the_check_cannot_be_read_when_a_group_has_no_customer(made_up):
    nobody = a_group(0, 0, 0, 0, 0, 0.0, 0, 0, (0,) * 9)
    tables = tables_with(made_up, {**WORLD, GONE: nobody})
    check = the_check(tables)
    assert not check.holds and check.first_break == (SLIPPING_AWAY, GONE)
    page = page_of(tables)
    assert (
        'It does not: the group "Gone" has no customer, so it has no such share, and the '
        "order cannot be read."
    ) in page
    # Nobody could buy, so the share is left blank and is not called "not shown".
    assert "| Gone | 0 | 0 |  | 0.0% |" in table_rows(tables)


def test_two_shares_that_differ_are_not_written_as_the_same_number(made_up):
    """25.007% and 25.000% would both read 25.0%. The page then writes one digit more."""
    world = copy.deepcopy(WORLD)
    occasional = world[OCCASIONAL]
    for figure in ("customers", "news", "weeks", "pieces", "channel_2", "pieces_afterwards"):
        occasional[figure] *= 10
    occasional["spend"] *= 10
    for figure in ("ages", "kind_customers", "kind_pieces"):
        occasional[figure] = tuple(10 * number for number in occasional[figure])
    occasional["afterwards"] = 3_751
    world[SLIPPING_AWAY]["afterwards"] = 150
    tables = tables_with(made_up, world)
    assert the_check(tables).holds
    assert (
        "in the order that was set in advance: Frequent 80.00%, Regular 50.00%, Occasional "
        "25.01%, Slipping away 25.00%, Gone 3.00%."
    ) in page_of(tables)


def test_how_many_digits_it_takes_to_tell_two_shares_apart():
    digits = groups_page.digits_that_tell_apart
    assert digits([0.8, 0.5, 0.25, 0.1, 0.03]) == 1
    assert digits([]) == 1 and digits([0.5]) == 1
    assert digits([0.25007, 0.25]) == 2
    assert digits([0.250004, 0.25]) == 4
    # Two shares that are the same number may read the same.
    assert digits([0.25, 0.25]) == 1
    # Only neighbours are set against each other.
    assert digits([0.25007, 0.5, 0.25]) == 1


# ----------------------------------------------------------------------------------------
# The list at the top
# ----------------------------------------------------------------------------------------


def test_the_list_at_the_top_gives_the_size_and_the_worth_of_the_groups(small):
    page = page_of(small)
    top = page[page.index("## In short") : page.index("## The rules were written first")]
    assert (
        "**Every customer of the customer file is in exactly one group.** Of the 5,000 "
        "customers of the file, as they stood on 1 Jul 2020: Frequent 8.0%, Regular 18.0%, "
        "Occasional 30.0%, New 4.0%, Back 2.0%, Slipping away 12.0%, Gone 20.0%, No purchase "
        "yet 6.0%."
    ) in top
    assert (
        "**The Frequent customers are 8.0% of all customers and stand for 47.9% of all that "
        "was spent in the 52 weeks before the day of the groups.** The Occasional customers "
        "are 30.0% of all customers and stand for 13.3% of all that was spent in the 52 "
        "weeks before the day of the groups."
    ) in top
    assert (
        "**26.0% of the customers of the file did not buy in the 52 weeks before the day of "
        "the groups.** 20.0% are Gone: they bought before those weeks. 6.0% are in the group "
        '"No purchase yet". Another 12.0% are Slipping away: they bought in those weeks, but '
        "not in the last 26 of them."
    ) in top
    assert (
        "**New and Back customers were given no place in advance.** Of the New customers, "
        "30.0% bought again in the 12 weeks from the day of the groups. Of the Back "
        "customers, 35.0% bought again in the 12 weeks from the day of the groups."
    ) in top


def test_the_list_at_the_top_says_which_groups_the_top_tenths_are_made_of(small):
    page = page_of(small)
    said = (
        "For the week from 1 Jul 2020, 78.4% of the customers in the model's top tenth are "
        'Frequent customers.** In the top tenth of the simple rule "Bought most often" it '
        'is 100.0%. The model puts more customers of the groups "Regular", "New" and "Back" '
        "in its top tenth than the rule does."
    )
    assert f"**{said}" in page[: page.index("## The rules were written first")]
    # Next to the table the same is said without the bold type.
    assert said.replace("**", "") in page[page.index("## What the model thinks") :]


def test_one_group_with_more_customers_in_the_models_top_tenth_is_one_group(made_up):
    world = world_with(FREQUENT, top_model=310)
    world[NEW]["top_model"] = 0
    world[BACK]["top_model"] = 0
    page = page_of(tables_with(made_up, world))
    assert (
        'The model puts more customers of the group "Regular" in its top tenth than the rule does.'
    ) in page


def test_the_simple_rule_is_called_the_one_to_beat_only_if_it_was(small):
    """The table sets the groups against "Bought most often", whatever the replay had to beat."""
    often = '"Bought most often", the customers with the most weeks with a purchase first.'
    assert rule_to_beat(small) == MOST_OFTEN
    page = page_of(small)
    assert f"The simple rule is the one that the model had to beat in the replay: {often}" in page
    # With the other rule ahead over the live weeks, the page no longer says so.
    for week in small["replay_weekly"]:
        week["top_tenth_customers_who_bought_most_recent"] = (
            week["top_tenth_customers_who_bought_most_often"] + 10
        )
    assert rule_to_beat(small) == MOST_RECENT
    page = page_of(small)
    assert f"The simple rule is {often}" in page
    assert "had to beat" not in page


def test_two_top_tenths_of_the_same_groups_get_no_sentence_about_more(made_up):
    world = world_with(FREQUENT, top_model=370)
    for name in (REGULAR, NEW, BACK):
        world[name]["top_model"] = 0
    page = page_of(tables_with(made_up, world))
    assert "100.0% of the customers in the model's top tenth are Frequent customers" in page
    assert "in its top tenth than the rule does" not in page


def test_the_page_names_the_weeks_without_sales_through_channel_1(small):
    runs = groups_page.without_channel_1(small)
    assert runs, "the made-up world has such weeks in the 52 weeks before the day"
    stretch = charts.in_words(
        [f"{charts.day_text(start)} to {charts.day_text(end)}" for start, end in runs]
    )
    page = page_of(small)
    assert (
        f"And the 52 weeks before the day hold weeks in which nothing was sold through sales "
        f"channel 1: {stretch}."
    ) in page
    assert f"nothing was sold through sales channel 1 from {stretch}." in page
    # Without such weeks, neither sentence is written.
    for week in small["kpi_weekly"]:
        if week["pieces_channel_1"] == 0:
            week["pieces_channel_1"] = 1
    assert not groups_page.without_channel_1(small)
    page = page_of(small)
    assert "nothing was sold through sales channel 1" not in page
    assert (
        "**What the groups look like on another day.** The groups are a picture of 1 Jul "
        "2020. How customers move between the groups over a year is the next step."
    ) in page


def test_weeks_without_channel_1_count_only_inside_the_52_weeks(small):
    """A week without sales through channel 1 after the day of the groups is not named."""
    for week in small["kpi_weekly"]:
        week["pieces_channel_1"] = 0 if week["week_start"] >= DAY else 1
    assert not groups_page.without_channel_1(small)
    assert "nothing was sold through sales channel 1" not in page_of(small)


def test_what_new_can_mean_follows_from_the_first_day_of_the_data(small):
    page = page_of(small)
    assert (
        "The data holds no purchase before 20 Sep 2018, so a New customer is one without a "
        "purchase for at least 18 months, and may have bought before that."
    ) in page
    assert ("A Gone customer bought between 20 Sep 2018 and 2 Jul 2019 and not since.") in page
    months = groups_page.whole_months_between
    assert months(date(2018, 9, 20), date(2020, 4, 1)) == 18
    assert months(date(2018, 9, 20), date(2020, 3, 20)) == 18
    assert months(date(2018, 9, 20), date(2020, 3, 19)) == 17
    assert months(date(2019, 1, 31), date(2019, 2, 28)) == 0
    assert months(date(2019, 1, 1), date(2020, 1, 1)) == 12


# ----------------------------------------------------------------------------------------
# The tables of the page
# ----------------------------------------------------------------------------------------


def test_the_tables_of_the_page_hold_the_figures_of_the_result_tables(small):
    page = page_of(small)
    rows = table_rows(small)
    # The groups and their rules.
    assert "| Frequent | Bought in 12 or more of the last 52 weeks. | 400 | 8.0% |" in rows
    assert "| No purchase yet | No purchase before the day of the groups. | 300 | 6.0% |" in rows
    assert (
        "Together the eight groups hold 5,000 customers: every customer of the customer "
        "file, each of them once."
    ) in page
    # Size and worth: 30,000 of 58,500 pieces and 900 of 1,878 price units.
    assert "| Frequent | 400 | 8.0% | 51.3% | 47.9% |" in rows
    assert "| Gone | 1,000 | 20.0% | 0.0% | 0.0% |" in rows
    assert (
        "Gone and No purchase yet bought nothing in those weeks: that is their rule, so "
        "their shares of the pieces and of the spend are zero."
    ) in page
    # How each group buys: 20 weeks and 75 pieces per customer, a piece at 0.03 against an
    # average of 1,878 / 58,500, 18,000 of 30,000 pieces through channel 2, 240 of 400.
    assert "| Frequent | 20.00 | 75.00 | 93 | 60.0% | 60.0% |" in rows
    assert "| Gone | 0.00 | 0.00 |  |  | 30.0% |" in rows
    # What each group did next.
    assert "| Frequent | 400 | 320 | 80.0% | 48.2% |" in rows
    assert "| No purchase yet | 300 | 45 | 15.0% | 1.1% |" in rows
    # Age: 20 of 400 Frequent customers are 16 to 19, and 450 of all 5,000.
    assert (
        "| Frequent | 5.0% | 20.0% | 20.0% | 20.0% | 15.0% | 10.0% | 5.0% | 2.5% | 2.5% |" in rows
    )
    assert (
        "| All customers | 9.0% | 24.8% | 19.8% | 17.2% | 11.6% | 8.6% | 4.8% | 2.0% | 2.2% |"
    ) in rows
    # Index groups: 20,000 of the 30,000 pieces of the Frequent customers, and 390 of 400.
    assert rows.count("| Group | Made-up women | Made-up men | Made-up children |") == 2
    assert "| Frequent | 66.7% | 20.0% | 13.3% |" in rows
    assert "| All of these groups | 67.5% | 19.3% | 13.2% |" in rows
    assert "| Frequent | 97.5% | 50.0% | 37.5% |" in rows
    # The model: 290 of 400 Frequent customers, and 290 of the 370 of the top tenth.
    assert "| Frequent | 400 | 290 | 72.5% | 78.4% | 370 | 100.0% |" in rows
    assert "| Gone | 0 | 0 |  | 0.0% | 0 | 0.0% |" in rows
    assert (
        "3,700 customers have a score for it, and the top tenth of a line of them holds 370."
    ) in page
    # The forecast: 130 expected and 140 bought, 110 expected and 100 bought.
    assert "| Frequent | 400 | 130 | 140 | 35.0% | 7.1% too low |" in rows
    assert "| Regular | 900 | 110 | 100 | 11.1% | 10.0% too high |" in rows
    assert "| Gone | 0 | 0 | 0 |  |  |" in rows


def test_the_page_names_the_highest_and_the_lowest_group_of_a_figure(small):
    page = page_of(small)
    # A piece of the Slipping away customers costs 90 / 2,400, and one of the Frequent
    # customers 900 / 30,000.
    assert (
        'The average price of a piece is highest in the group "Slipping away" (index 117) '
        'and lowest in the group "Frequent" (index 93).'
    ) in page
    assert (
        "The share of pieces that came through sales channel 2 is highest in the group "
        '"Occasional" (71.4%) and lowest in the group "Slipping away" (41.7%).'
    ) in page
    assert (
        "The share of customers who get the fashion news is highest in the group "
        '"Frequent" (60.0%) and lowest in the group "Gone" (30.0%).'
    ) in page
    assert (
        'The customers of the group "Frequent" bought the largest share of the pieces that '
        "were sold in those weeks: 48.2%."
    ) in page
    assert (
        'The share of customers under 30 is highest in the group "New" (65.0%) and lowest '
        'in the group "Frequent" (45.0%).'
    ) in page
    assert (
        'The share of customers of 50 and older is highest in the group "Back" (20.0%) and '
        'lowest in the group "New" (5.0%).'
    ) in page
    assert (
        '**Made-up women.** Its share of a group\'s pieces is highest in the group "Back" '
        '(75.0%) and lowest in the group "Frequent" (66.7%).'
    ) in page
    assert (
        "The share of a group that stands in the model's top tenth is highest in the group "
        '"Frequent" (72.5%) and lowest in the group "Occasional" (0.0%).'
    ) in page


def test_the_highest_and_the_lowest_of_some_figures():
    pick = groups_page.highest_and_lowest
    assert pick([("a", 0.2), ("b", 0.5), ("c", 0.1)]) == (("b", 0.5), ("c", 0.1))
    # A figure that is not shown is left out.
    assert pick([("a", 0.2), ("b", None), ("c", 0.1)]) == (("a", 0.2), ("c", 0.1))
    # Of two groups with the same figure, the first on the page is named.
    assert pick([("a", 0.5), ("b", 0.5), ("c", 0.1), ("d", 0.1)]) == (("a", 0.5), ("c", 0.1))
    # No highest and no lowest among fewer than two figures, or among figures that are level.
    assert pick([("a", 0.2)]) is None and pick([]) is None
    assert pick([("a", 0.2), ("b", None)]) is None
    assert pick([("a", 0.2), ("b", 0.2)]) is None
    sentence = groups_page.from_highest_to_lowest
    assert sentence("The share", [("a", 0.2), ("b", 0.2)], findings.share) == ""
    assert sentence("The share", [("a", 0.25), ("b", 0.2)], findings.share) == (
        'The share is highest in the group "a" (25.0%) and lowest in the group "b" (20.0%).'
    )
    # Two figures that differ and read the same on the page get no sentence.
    assert sentence("The share", [("a", 0.2504), ("b", 0.2501)], findings.share) == ""
    # A figure that is not shown may be the lowest or the highest of all. The sentence then
    # says that it speaks of the groups that are shown.
    assert sentence("The share", [("a", 0.25), ("b", None), ("c", 0.2)], findings.share) == (
        'The share is highest in the group "a" (25.0%) and lowest in the group "c" (20.0%), '
        "among the groups whose figure is shown."
    )
    assert groups_page.among_the_shown([("a", 0.25), ("b", 0.2)]) == ""
    assert groups_page.among_the_shown([("a", 0.25), ("b", None)]) == groups_page.AMONG_THE_SHOWN


def test_a_figure_in_a_table_is_shown_not_shown_or_left_blank():
    assert groups_page.cell(1234, findings.whole) == "1,234"
    assert groups_page.cell(0, findings.whole) == "0"
    assert groups_page.cell(None, findings.whole) == NOT_SHOWN
    assert groups_page.cell(None, findings.whole, nothing_to_count=True) == ""
    assert groups_page.cell(0.5, findings.share, nothing_to_count=True) == "50.0%"
    assert groups_page.divided(10, 4) == 2.5
    assert groups_page.divided(None, 4) is None and groups_page.divided(10, None) is None
    assert groups_page.divided(10, 0) is None and groups_page.divided(0, 4) == 0


@pytest.mark.parametrize(
    ("scored", "expected", "bought", "said"),
    [
        (400, 130, 140, "7.1% too low"),
        (400, 150, 100, "50.0% too high"),
        (400, 120, 120, "exactly right"),
        (400, None, 120, NOT_SHOWN),
        (400, 120, None, NOT_SHOWN),
        # Nobody bought: there is nothing to set a forecast against, unless it said nobody.
        (400, 20, 0, ""),
        (400, 0, 0, "exactly right"),
        # A group without a score has no forecast.
        (0, 0, 0, ""),
    ],
)
def test_the_forecast_of_a_group_in_words(scored, expected, bought, said):
    row = {
        "scored_customers": scored,
        "customers_expected_to_buy": expected,
        "customers_who_bought": bought,
    }
    assert groups_page.forecast_in_words(row) == said


# ----------------------------------------------------------------------------------------
# Figures that are left empty
# ----------------------------------------------------------------------------------------


def test_a_group_of_1_to_9_customers_is_not_shown_and_the_page_is_still_written(small):
    hide_the_group(small, NEW)
    page = page_of(small)
    rule = (
        "Every purchase of the last 52 weeks was in the last 13 weeks, and there is none "
        "before the 52 weeks."
    )
    assert f"| New | {rule} | {NOT_SHOWN} | {NOT_SHOWN} |" in page
    assert f"| New | {' | '.join([NOT_SHOWN] * 5)} |" in page
    assert f"| New | {' | '.join([NOT_SHOWN] * 9)} |" in page
    # Without the size of every group the page cannot say how many customers there are.
    assert "Of the customers of the file, as they stood on 1 Jul 2020: Frequent" in page
    assert f"Occasional 30.0%, New {NOT_SHOWN}, Back 2.0%" in page
    assert "Together the eight groups hold" not in page
    assert "| All customers |" not in page and "| All of these groups |" not in page
    # A sentence that would need the figure is left out. The other group still has its own.
    assert "Of the New customers" not in page
    assert (
        "**New and Back customers were given no place in advance.** Of the Back customers"
    ) in page
    # The check does not ask about that group.
    assert f"**{THE_GROUPS_TELL_APART}.**" in page


def test_a_group_without_any_customer_has_blank_cells_not_hidden_ones(made_up):
    nobody = a_group(0, 0, 0, 0, 0, 0.0, 0, 0, (0,) * 9)
    world = {**WORLD, BACK: nobody}
    world[FREQUENT] = {**WORLD[FREQUENT], "top_model": 300}
    tables = tables_with(made_up, world)
    page = page_of(tables)
    rows = table_rows(tables)
    rule = (
        "Every purchase of the last 52 weeks was in the last 13 weeks, and the customer had "
        "bought before the 52 weeks."
    )
    assert f"| Back | {rule} | 0 | 0.0% |" in rows
    assert "| Back | 0 | 0.0% | 0.0% | 0.0% |" in rows
    # How the group buys: nobody is in it, so there is nothing to count per customer.
    assert "| Back |  |  |  |  |  |" in rows
    assert "| Back | 0 | 0 |  | 0.0% |" in rows
    # Its nine age groups, and its three index groups in both tables of what a group buys.
    assert f"| Back |{'  |' * 9}" in rows
    assert rows.count(f"| Back |{'  |' * 3}") == 2
    assert "| Back | 0 | 0 |  | 0.0% | 0 | 0.0% |" in rows
    assert "| Back | 0 | 0 | 0 |  |  |" in rows
    assert NOT_SHOWN not in page
    assert "Of the Back customers" not in page
    # The whole file is still known, so the row of all customers is there.
    assert "Together the eight groups hold 4,900 customers" in page
    assert "| All customers |" in page


def test_a_count_in_the_top_tenth_that_is_not_shown(small):
    row = the_row(small, "customer_groups_and_the_model", NEW)
    hide(
        row,
        "customers_in_top_tenth_by_model",
        "share_in_top_tenth_by_model",
        "share_of_top_tenth_by_model",
        "customers_expected_to_buy",
    )
    page = page_of(small)
    assert f"| New | 200 | {NOT_SHOWN} | {NOT_SHOWN} | {NOT_SHOWN} | 0 | 0.0% |" in page
    assert f"| New | 200 | {NOT_SHOWN} | 22 | 11.0% | {NOT_SHOWN} |" in page
    # A count of 1 to 9 can be the lowest share of all, so the sentence names its limits.
    assert (
        "The share of a group that stands in the model's top tenth is highest in the group "
        '"Frequent" (72.5%) and lowest in the group "Occasional" (0.0%), among the groups '
        "whose figure is shown."
    ) in page
    # The group is no longer named among those with more customers in the model's top tenth.
    assert (
        'The model puts more customers of the groups "Regular" and "Back" in its top tenth '
        "than the rule does."
    ) in page


def test_without_the_frequent_customers_the_top_tenths_get_no_sentence(small):
    hide(the_row(small, "customer_groups_and_the_model", FREQUENT), "share_of_top_tenth_by_rule")
    hide(
        the_row(small, "customer_groups_and_the_model", FREQUENT), "customers_in_top_tenth_by_rule"
    )
    page = page_of(small)
    assert "of the customers in the model's top tenth are Frequent customers" not in page
    assert "| Frequent | 400 | 290 | 72.5% | 78.4% | not shown | not shown |" in page


def test_an_age_group_that_is_not_shown_takes_the_row_of_all_customers_away(small):
    for row in small["customer_groups_by_age_group"]:
        if row["customer_group"] == NEW and row["age_group"] == "50 to 59":
            hide(row, "customers", "share_of_group")
    page = page_of(small)
    assert (
        f"| New | 20.0% | 30.0% | 15.0% | 15.0% | 10.0% | {NOT_SHOWN} | 0.0% | 0.0% | 5.0% |"
    ) in page
    assert "| All customers |" not in page
    # The share under 30 of that group is still known, the share of 50 and older is not.
    assert 'The share of customers under 30 is highest in the group "New" (65.0%)' in page
    assert (
        'The share of customers of 50 and older is highest in the group "Back" (20.0%) and '
        'lowest in the group "No purchase yet" (10.0%), among the groups whose figure is shown.'
    ) in page


# ----------------------------------------------------------------------------------------
# A sentence that is no longer true stops the page
# ----------------------------------------------------------------------------------------


def a_group_is_missing(tables: dict) -> None:
    tables["customer_groups"] = tables["customer_groups"][:-1]


def two_groups_have_changed_names(tables: dict) -> None:
    first, second = tables["customer_groups"][:2]
    first["customer_group"], second["customer_group"] = REGULAR, FREQUENT


def the_model_table_lacks_a_group(tables: dict) -> None:
    tables["customer_groups_and_the_model"] = tables["customer_groups_and_the_model"][1:]


def a_share_that_is_not_its_count(tables: dict) -> None:
    the_row(tables, "customer_groups", REGULAR)["share_of_customers"] = 0.19


def more_buyers_than_customers(tables: dict) -> None:
    row = the_row(tables, "customer_groups", BACK)
    row["customers_who_bought_afterwards"] = row["customers"] + 1


def a_share_afterwards_that_is_not_its_count(tables: dict) -> None:
    the_row(tables, "customer_groups", FREQUENT)["share_who_bought_afterwards"] = 0.81


def gone_customers_who_bought_in_the_52_weeks(tables: dict) -> None:
    the_row(tables, "customer_groups", GONE)["pieces_last_52"] = 12


def more_pieces_through_channel_2_than_pieces(tables: dict) -> None:
    row = the_row(tables, "customer_groups", NEW)
    row["pieces_channel_2_last_52"] = row["pieces_last_52"] + 1


def a_hidden_group_that_shows_a_figure(tables: dict) -> None:
    hide_the_group(tables, NEW)
    the_row(tables, "customer_groups", NEW)["pieces_last_52"] = 700


def a_score_for_a_gone_customer(tables: dict) -> None:
    the_row(tables, "customer_groups_and_the_model", GONE)["scored_customers"] = 10


def a_buying_customer_without_a_score(tables: dict) -> None:
    the_row(tables, "customer_groups_and_the_model", REGULAR)["scored_customers"] = 890


def other_scored_customers_than_the_replay(tables: dict) -> None:
    groups_page.the_week(tables)["scored_customers"] += 1


def another_top_tenth_than_the_replay(tables: dict) -> None:
    groups_page.the_week(tables)["customers_in_top_tenth"] += 1


def a_top_tenth_of_the_rule_of_another_size(tables: dict) -> None:
    the_row(tables, "customer_groups_and_the_model", FREQUENT)["customers_in_top_tenth_by_rule"] = (
        360
    )


def other_buyers_than_the_replay(tables: dict) -> None:
    groups_page.the_week(tables)["scored_customers_who_bought"] -= 1


def the_week_is_not_in_the_replay(tables: dict) -> None:
    tables["replay_weekly"] = [
        week for week in tables["replay_weekly"] if week["week_start"] != DAY
    ]


def the_week_of_the_replay_has_eight_days(tables: dict) -> None:
    groups_page.the_week(tables)["last_day"] += timedelta(days=1)


def the_data_starts_in_another_week(tables: dict) -> None:
    first = tables["kpi_weekly"][0]
    first["week_start"] = groups_page.FIRST_DAY_OF_DATA + timedelta(days=1)
    first["last_day"] = first["week_start"] + timedelta(days=6)


def a_pair_of_a_group_and_an_age_group_is_missing(tables: dict) -> None:
    tables["customer_groups_by_age_group"] = tables["customer_groups_by_age_group"][:-1]


def age_groups_that_do_not_add_up(tables: dict) -> None:
    tables["customer_groups_by_age_group"][0]["customers"] += 10


def an_age_group_with_other_limits(tables: dict) -> None:
    """The page adds the age groups at three places up to "under 30". They have to be those."""
    for row in tables["customer_groups_by_age_group"]:
        if row["age_group"] == "25 to 29":
            row["age_group"] = "25 to 34"


def a_pair_of_a_group_and_an_index_group_is_missing(tables: dict) -> None:
    tables["customer_groups_by_index_group"] = tables["customer_groups_by_index_group"][1:]


def index_groups_that_do_not_add_up(tables: dict) -> None:
    tables["customer_groups_by_index_group"][0]["pieces_last_52"] += 1


def index_groups_for_a_group_that_did_not_buy(tables: dict) -> None:
    for kind in KINDS:
        tables["customer_groups_by_index_group"].append(
            {
                "group_order": 7,
                "customer_group": GONE,
                "index_group_name": kind,
                "customers": 0,
                "share_of_group_customers": 0.0,
                "pieces_last_52": 0,
                "share_of_group_pieces": None,
            }
        )


CHANGES = [
    a_group_is_missing,
    two_groups_have_changed_names,
    the_model_table_lacks_a_group,
    a_share_that_is_not_its_count,
    more_buyers_than_customers,
    a_share_afterwards_that_is_not_its_count,
    gone_customers_who_bought_in_the_52_weeks,
    more_pieces_through_channel_2_than_pieces,
    a_hidden_group_that_shows_a_figure,
    a_score_for_a_gone_customer,
    a_buying_customer_without_a_score,
    other_scored_customers_than_the_replay,
    another_top_tenth_than_the_replay,
    a_top_tenth_of_the_rule_of_another_size,
    other_buyers_than_the_replay,
    the_week_is_not_in_the_replay,
    the_week_of_the_replay_has_eight_days,
    the_data_starts_in_another_week,
    a_pair_of_a_group_and_an_age_group_is_missing,
    age_groups_that_do_not_add_up,
    an_age_group_with_other_limits,
    a_pair_of_a_group_and_an_index_group_is_missing,
    index_groups_that_do_not_add_up,
    index_groups_for_a_group_that_did_not_buy,
]


@pytest.mark.parametrize("change", CHANGES, ids=lambda change: change.__name__)
def test_a_sentence_that_is_no_longer_true_stops_the_page(small, change):
    groups_page.render(small, NO_RUN)
    change(small)
    with pytest.raises(FindingsError, match="no longer support this sentence|exactly one row"):
        groups_page.render(small, NO_RUN)


def test_two_figures_that_differ_in_the_last_digits_are_the_same_figure(small):
    """A share is a division, and its last digits can differ from one machine to another."""
    row = the_row(small, "customer_groups", REGULAR)
    row["share_of_customers"] *= 1 + 1e-12
    row["share_who_bought_afterwards"] *= 1 - 1e-12
    groups_page.render(small, NO_RUN)
    assert groups_page.close(0.18, 0.18 * (1 + 1e-12))
    assert not groups_page.close(0.18, 0.18001)


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def test_every_chart_can_be_drawn(made_up, small, tmp_path):
    for name, tables in (("made_up", made_up), ("small", small)):
        drawn = groups_charts.draw_all(tables, tmp_path / name)
        assert [path.stem for path in drawn] == [chart.__name__ for chart in groups_charts.CHARTS]
        for path in drawn:
            width, height = width_and_height(path)
            assert width == groups_charts.WIDTH_IN_DOTS == round(charts.WIDTH * charts.DPI)
            assert 400 < height < 1600
        # Drawn twice from the same tables, a picture is the same file.
        again = groups_charts.draw_all(tables, tmp_path / name / "again")
        for picture, same_picture in zip(drawn, again, strict=True):
            assert picture.read_bytes() == same_picture.read_bytes()


def test_the_charts_can_be_drawn_when_figures_are_left_empty(made_up, tmp_path):
    nobody = a_group(0, 0, 0, 0, 0, 0.0, 0, 0, (0,) * 9)
    world = {**WORLD, BACK: nobody, FREQUENT: {**WORLD[FREQUENT], "top_model": 300}}
    tables = tables_with(made_up, world)
    hide_the_group(tables, NEW)
    hide(
        the_row(tables, "customer_groups", OCCASIONAL),
        "customers_who_bought_afterwards",
        "share_who_bought_afterwards",
    )
    assert len(groups_charts.draw_all(tables, tmp_path)) == len(groups_charts.CHARTS)
    # A picture with a line of words under its grid is higher than one without.
    with_a_line = width_and_height(tmp_path / "age_groups_by_group.png")[1]
    groups_charts.draw_all(tables_with(made_up, WORLD), tmp_path / "all shown")
    without = width_and_height(tmp_path / "all shown" / "age_groups_by_group.png")[1]
    assert with_a_line > without


def test_a_grid_takes_a_share_a_hidden_share_or_nothing_to_count():
    cell = groups_charts.share_in_a_cell
    assert cell({"customers": 20, "share_of_group": 0.05}, "share_of_group") == 0.05
    assert cell({"customers": 0, "share_of_group": 0.0}, "share_of_group") == 0.0
    # A count of 1 to 9 customers is left empty in the table, with its share.
    assert cell({"customers": None, "share_of_group": None}, "share_of_group") is None
    # A group without any customer has no share.
    assert cell({"customers": 0, "share_of_group": None}, "share_of_group") == NOTHING_TO_COUNT
    assert groups_charts.grid_height(8, True) > groups_charts.grid_height(8, False)
    assert groups_charts.grid_height(8, False) > groups_charts.grid_height(6, False)


def test_the_index_groups_stand_in_the_order_of_their_pieces(small):
    assert groups_charts.index_groups(small) == ["Made-up women", "Made-up men", "Made-up children"]
    # With the same number of pieces, the order of the alphabet decides.
    for row in small["customer_groups_by_index_group"]:
        row["pieces_last_52"] = 100
    assert groups_charts.index_groups(small) == sorted(KINDS)
    # Pieces that are not shown count as none.
    for row in small["customer_groups_by_index_group"]:
        row["pieces_last_52"] = None if row["index_group_name"] == "Made-up children" else 100
    assert groups_charts.index_groups(small)[-1] == "Made-up children"


def test_the_charts_of_the_pages_do_not_share_a_folder_or_a_name():
    others = (charts, markdown_charts, target_charts, model_charts, replay_charts)
    folders = [module.FOLDER for module in others] + [groups_charts.FOLDER]
    assert len(set(folders)) == len(others) + 1
    assert groups_charts.FOLDER.parent == CUSTOMER_GROUPS.folder
    names = {chart.__name__ for chart in groups_charts.CHARTS}
    assert len(names) == len(groups_charts.CHARTS) == 5
    for other in others:
        assert not names & {chart.__name__ for chart in other.CHARTS}


def test_the_groups_with_a_score_are_those_that_bought_in_the_52_weeks():
    assert groups_charts.GROUPS_WITH_A_SCORE == (
        FREQUENT,
        REGULAR,
        OCCASIONAL,
        NEW,
        BACK,
        SLIPPING_AWAY,
    )
    assert set(GROUPS) - set(groups_charts.GROUPS_WITH_A_SCORE) == {GONE, NO_PURCHASE_YET}
