"""The page of the markdown check and its charts come from the saved result tables only.

These tests read the real result tables in reports/markdown_check and
reports/business_questions. Those are totals that BigQuery worked out from the full data, and
they are public on the page.

Some tests change a number to see that the page then refuses to be written. They change a
copy that lives only inside the test. No changed number is kept, and none is a result.
"""

from __future__ import annotations

import copy
import re
import struct
from datetime import date
from pathlib import Path

import pytest

from retail.reports import charts, findings, markdown_charts, markdown_page
from retail.reports.answers import BUSINESS_QUESTIONS, MARKDOWN_CHECK, AnswersError
from retail.reports.collect_answers import SOURCE_FILE, saved_answers
from retail.reports.markdown_check import pass_lines, verdict

ROOT = Path(__file__).parents[1]
PAGE = ROOT / markdown_page.PAGE
SAVED = ROOT / MARKDOWN_CHECK.folder
CHARTS = ROOT / markdown_charts.FOLDER
PNG_START = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(scope="module")
def saved() -> tuple[dict, str]:
    """Both sets of saved tables together, as the page reads them, and their run on GitHub."""
    markdown, run = saved_answers(MARKDOWN_CHECK, SAVED)
    business, other_run = saved_answers(BUSINESS_QUESTIONS, ROOT / BUSINESS_QUESTIONS.folder)
    assert run == other_run, "the two sets of saved tables come from different runs"
    return {**business, **markdown}, run


@pytest.fixture(scope="module")
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


@pytest.fixture
def changed(saved) -> dict:
    """A copy of the saved tables that a test may change."""
    return copy.deepcopy(saved[0])


def width_and_height(picture: Path) -> tuple[int, int]:
    """The size of a PNG picture in dots. It is written right after the start of the file."""
    start = picture.read_bytes()[:24]
    assert start[:8] == PNG_START, f"{picture.name} is not a PNG picture"
    return struct.unpack(">II", start[16:24])


# ----------------------------------------------------------------------------------------
# The saved tables
# ----------------------------------------------------------------------------------------


def test_the_saved_tables_are_complete_and_unchanged(saved):
    tables, run = saved
    assert run.isdigit()
    assert [table.name for table in MARKDOWN_CHECK.tables] == [
        "markdown_price_levels",
        "markdown_depth",
        "markdown_methods",
        "markdown_same_day",
        "markdown_by_weeks_on_sale",
        "markdown_weekly",
        "markdown_by_channel",
    ]
    assert set(tables) >= {table.name for table in MARKDOWN_CHECK.tables}
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{table.name}.csv" for table in MARKDOWN_CHECK.tables)])


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(tmp_path):
    folder = tmp_path / "copy"
    folder.mkdir()
    for file in SAVED.iterdir():
        if file.is_file():
            (folder / file.name).write_bytes(file.read_bytes())
    assert saved_answers(MARKDOWN_CHECK, folder)[1].isdigit()

    file = folder / "markdown_by_channel.csv"
    text = file.read_text(encoding="utf-8")
    assert text.count("\n1,") == 1
    file.write_text(text.replace("\n1,", "\n1,1"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"markdown_by_channel\.csv was changed"):
        saved_answers(MARKDOWN_CHECK, folder)


def test_the_seven_tables_agree_with_each_other(saved):
    """The checks in dbt make sure of this in BigQuery. Here it is seen on the saved copies."""
    tables, _ = saved
    pieces = sum(row["pieces"] for row in tables["markdown_depth"])
    for name in ("markdown_price_levels", "markdown_methods", "markdown_same_day"):
        assert sum(row["pieces"] for row in tables[name]) == pieces
    for name in ("markdown_weekly", "markdown_by_channel"):
        assert sum(row["pieces"] for row in tables[name]) == pieces
    # The purchases of the whole data, as the findings page counts them.
    all_days = findings.one(tables["baskets_by_channel"], "channel_use", "All shopping days")
    assert all_days["pieces"] == pieces
    reduced = sum(row["pieces"] for row in tables["markdown_depth"] if row["is_reduced"])
    for name in ("markdown_same_day", "markdown_weekly", "markdown_by_channel"):
        assert sum(row["reduced_pieces"] for row in tables[name]) == reduced
    by_week = {row["week_start"]: row["pieces"] for row in tables["kpi_weekly"]}
    assert {row["week_start"]: row["pieces"] for row in tables["markdown_weekly"]} == by_week


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, page):
    """If this fails, run: uv run python -m retail.reports.markdown_page"""
    tables, run = saved
    assert markdown_page.render(tables, run) == page


def test_the_answer_on_the_page_is_the_answer_of_the_pass_lines(saved, page):
    lines = pass_lines(saved[0])
    assert [line.number for line in lines] == [1, 2, 3, 4]
    answer = page[page.index("## The answer in short") : page.index("## The rules were written")]
    assert ("**Yes.**" in answer) is verdict(lines)
    assert ("**No.**" in answer) is not verdict(lines)
    for line in lines:
        # The row of the line in the table at the top ends with its own yes or no.
        rows = [row for row in answer.splitlines() if row.startswith(f"| {line.number} | ")]
        assert len(rows) == 1
        assert rows[0].endswith(f"| {'Yes' if line.holds else 'No'} |")
        assert line.name in rows[0] and line.needs in rows[0]
        assert f"## Pass line {line.number}: {line.name.lower()}\n" in page


def test_the_page_says_that_the_rules_came_first(page):
    assert re.fullmatch(r"[0-9a-f]{40}", markdown_page.RULES_COMMIT)
    assert markdown_page.FIRST_BUILD.isdigit()
    assert f"/commit/{markdown_page.RULES_COMMIT})" in page
    assert f"/actions/runs/{markdown_page.FIRST_BUILD})" in page
    assert "No limit was changed after the result was known." in " ".join(page.split())


def test_every_picture_and_every_link_of_the_page_leads_somewhere(page):
    targets = re.findall(r"\]\(([^)\s]+)\)", page)
    pictures = re.findall(r"!\[[^\]]+\]\(([^)\s]+)\)", page)
    assert len(pictures) == len(markdown_charts.CHARTS) == len(set(pictures))
    inside = [target for target in targets if target.startswith("#")]
    outside = [target for target in targets if target.startswith("https://")]
    files = [target for target in targets if target not in inside and target not in outside]
    assert inside and outside and files
    for target in files:
        path, _, _ = target.partition("#")
        found = (PAGE.parent / path).resolve()
        assert found.exists(), f"The page links to {target}, which does not exist."
        assert ROOT.resolve() in found.parents
    # Every table of the check is linked, with its SQL.
    for table in MARKDOWN_CHECK.tables:
        assert f"/{table.name}.csv)" in page and f"/{table.name}.sql)" in page


def test_every_picture_has_words_for_readers_who_cannot_see_it(page):
    for words in re.findall(r"!\[([^\]]*)\]", page):
        assert len(words) > 40


def test_the_page_names_no_currency_and_shows_no_id(page):
    assert not re.search(r"[$€£¥]|\b(USD|EUR|SEK|dollars?|euros?|kronor)\b", page)
    # A customer id is 64 characters long. The one long code on the page is the commit.
    assert not re.search(r"[0-9a-f]{64}", page)
    assert re.findall(r"[0-9a-f]{40,}", page) == [markdown_page.RULES_COMMIT]
    assert "customer_id" not in page and "postal" not in page.lower()


def test_the_page_says_whose_project_it_is(page):
    start = " ".join(page[: page.index("## The answer in short")].split())
    assert "personal project" in start
    assert "H&M has no part in it" in start


def test_the_page_speaks_of_reduced_prices_and_not_of_discounts_given(page):
    """The data holds no discounts. The page may say that, and nothing more about them."""
    text = " ".join(page.split())
    for sentence in re.findall(r"[^.]*\bdiscounts?\b[^.]*\.", text):
        assert re.search(r"no discounts|discount question|what a discount changes", sentence)


# ----------------------------------------------------------------------------------------
# A sentence that is no longer true stops the page
# ----------------------------------------------------------------------------------------


def test_the_words_are_written_for_a_no(saved, changed):
    """If the tables one day said yes, a person has to write the page anew."""
    for row in changed["markdown_same_day"]:
        row["reduced_pieces_on_reduced_days"] = row["reduced_pieces"]
    for row in changed["markdown_by_weeks_on_sale"]:
        if row["weeks_on_sale"] < 4:
            row["reduced_pieces"] = 0
    assert verdict(pass_lines(changed))
    with pytest.raises(findings.FindingsError, match='The answer of the check is "no"'):
        markdown_page.render(changed, saved[1])


def test_another_set_of_lines_that_hold_stops_the_page(saved, changed):
    for row in changed["markdown_by_weeks_on_sale"]:
        if row["weeks_on_sale"] < 4:
            row["reduced_pieces"] = row["pieces"] // 4 + 1
    lines = pass_lines(changed)
    assert [line.holds for line in lines] == [True, True, False, True]
    with pytest.raises(findings.FindingsError, match="Pass lines 1 and 2 hold"):
        markdown_page.render(changed, saved[1])


def test_a_most_common_reduction_that_is_no_round_step_stops_the_page(saved, changed):
    # The pieces of two rows change places, so every total stays as it was.
    round_step = findings.one(changed["markdown_depth"], "percent_of_regular_price", 80)
    next_to_it = findings.one(changed["markdown_depth"], "percent_of_regular_price", 83)
    round_step["pieces"], next_to_it["pieces"] = next_to_it["pieces"], round_step["pieces"]
    assert [line.holds for line in pass_lines(changed)] == [True, True, False, False]
    with pytest.raises(findings.FindingsError, match="whole tens of percent"):
        markdown_page.render(changed, saved[1])


# What is changed in a copy of the saved tables, and the sentence that then stops the page:
# the table, how its row is found, the new values, and words of the sentence.
CHANGES = {
    "one-price products hold most pieces": (
        "markdown_price_levels",
        lambda row: row["price_levels_order"] == 8,
        {"share_of_pieces": 0.5},
        "Most pieces belong to products with many prices",
    ),
    "channel 2 has the higher share": (
        "markdown_by_channel",
        lambda row: row["sales_channel"] == 2,
        {"share_reduced": 0.6},
        "more common in sales channel 1",
    ),
    "few pieces cost the price of the day": (
        "markdown_same_day",
        lambda row: row["day_size_order"] == 4,
        {"pieces_at_day_price": 0},
        "About four pieces in five cost the price of the day",
    ),
    "the busiest days fall below the line": (
        "markdown_same_day",
        lambda row: row["day_size_order"] == 6,
        {"share_on_reduced_days": 0.75},
        "Only the busiest days reach the share",
    ),
    "a first week with few reduced pieces": (
        "markdown_by_weeks_on_sale",
        lambda row: row["weeks_on_sale"] == 2,
        {"share_reduced": 0.2},
        "In each of the first weeks more than a quarter",
    ),
    "the share does not rise": (
        "markdown_by_weeks_on_sale",
        lambda row: row["weeks_on_sale"] == 13,
        {"share_reduced": 0.3},
        "rises with the age of a product",
    ),
    "few products in a week in the middle": (
        "markdown_by_weeks_on_sale",
        lambda row: row["weeks_on_sale"] == 10,
        {"products": 500},
        "The weeks with few products are the last weeks",
    ),
    "a later week far from a half": (
        "markdown_by_weeks_on_sale",
        lambda row: row["weeks_on_sale"] == 20,
        {"share_reduced": 0.7},
        "the share stays near a half",
    ),
    "another week is the highest of year 1": (
        "markdown_weekly",
        lambda row: (row["data_year"], row["week_of_year"]) == (1, 20),
        {"share_reduced": 0.95},
        "holds Black Friday",
    ),
    "few reduced pieces in the busiest week of year 1": (
        "markdown_weekly",
        lambda row: row["week_start"] == date(2019, 6, 19),
        {"share_reduced": 0.2},
        "more pieces were reduced than over the whole year",
    ),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_sentence_that_is_no_longer_true_stops_the_page(saved, changed, change):
    table, is_the_row, new_values, sentence = CHANGES[change]
    rows = [row for row in changed[table] if is_the_row(row)]
    assert len(rows) == 1
    assert set(new_values) <= set(rows[0])
    rows[0].update(new_values)
    # The answer of the check is the same as before: only the words around it are wrong now.
    assert [line.holds for line in pass_lines(changed)] == [True, True, False, False]
    with pytest.raises(findings.FindingsError, match=sentence):
        markdown_page.render(changed, saved[1])


def test_tables_from_two_runs_are_refused(monkeypatch):
    def from_two_runs(table_set, folder=None):
        return {}, "1" if table_set is MARKDOWN_CHECK else "2"

    monkeypatch.setattr(markdown_page, "saved_answers", from_two_runs)
    with pytest.raises(AnswersError, match="do not come from the same run"):
        markdown_page.saved_tables()


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def test_every_chart_can_be_drawn_from_the_saved_tables(saved, tmp_path, page):
    drawn = markdown_charts.draw_all(saved[0], tmp_path)
    assert len(drawn) == len(markdown_charts.CHARTS)
    names = sorted(path.name for path in drawn)
    # The same pictures, no more and no fewer, are in the repository and on the page.
    assert names == sorted(path.name for path in CHARTS.iterdir())
    assert names == sorted(Path(target).name for target in re.findall(r"\(([^)]+\.png)\)", page))
    for path in drawn:
        width, height = width_and_height(path)
        assert width == round(charts.WIDTH * charts.DPI)
        assert 400 < height < 1200
        assert width_and_height(CHARTS / path.name) == (width, height)


def test_the_charts_of_the_two_pages_do_not_share_a_folder():
    assert markdown_charts.FOLDER != charts.FOLDER
    assert markdown_charts.FOLDER.parent == MARKDOWN_CHECK.folder
    assert not {chart.__name__ for chart in markdown_charts.CHARTS} & {
        chart.__name__ for chart in charts.CHARTS
    }


def test_the_first_chart_draws_the_reduced_pieces_only(saved):
    rows = markdown_charts.reduced_rows(saved[0])
    assert all(row["is_reduced"] for row in rows)
    percentages = [row["percent_of_regular_price"] for row in rows]
    assert percentages == sorted(percentages) and max(percentages) == 95
    named = markdown_charts.most_common_reductions(saved[0])
    assert len(named) == markdown_charts.NAMED_COLUMNS
    assert [row["pieces"] for row in named] == sorted(
        (row["pieces"] for row in rows), reverse=True
    )[: len(named)]


def test_the_chart_of_the_years_has_a_point_for_every_week(saved):
    for year in (1, 2):
        weeks = markdown_charts.weeks_of_year(saved[0], year)
        assert [week["week_of_year"] for week in weeks] == list(range(1, 53))


# ----------------------------------------------------------------------------------------
# How numbers and text are written
# ----------------------------------------------------------------------------------------


def test_small_numbers_are_written_as_words():
    assert [markdown_page.in_a_word(number) for number in (1, 2, 4)] == ["one", "two", "four"]
    assert markdown_page.in_a_word(12) == "12"


def test_a_difference_between_two_shares_is_written_in_points():
    assert markdown_page.points(0.0294) == "2.9"


def test_a_word_that_would_start_a_list_stays_with_the_word_before_it():
    # "0." at the start of a line would begin a numbered list, so "week" comes down with it,
    # and the line that follows is wrapped again.
    text = "a" * 91 + " in week 0. " + "Then more words follow here " * 4
    lines = findings.wrap(text).splitlines()
    assert lines[0] == "a" * 91 + " in"
    assert lines[1].startswith("week 0. Then more")
    assert all(len(line) <= findings.WIDTH for line in lines)
    assert " ".join(lines) == " ".join(text.split())
