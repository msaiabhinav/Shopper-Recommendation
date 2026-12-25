"""The findings page and its charts come from the saved result tables, and from nothing else.

These tests read the real result tables in reports/business_questions. Those are totals that
BigQuery worked out from the full data, and they are public on the findings page.

Some tests change a number to see that the page then refuses to be written. They change a
copy that lives only inside the test. No changed number is kept, and none is a result.
"""

from __future__ import annotations

import copy
import re
import shutil
import struct
from datetime import date
from pathlib import Path

import pytest

from retail.reports import charts, findings
from retail.reports.answers import BUSINESS_QUESTIONS, AnswersError
from retail.reports.collect_answers import FOLDER, SOURCE_FILE, saved_answers

ROOT = Path(__file__).parents[1]
PAGE = ROOT / findings.PAGE
SAVED = ROOT / FOLDER
CHARTS = ROOT / charts.FOLDER
PNG_START = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(scope="module")
def saved() -> tuple[dict, str]:
    return saved_answers(folder=SAVED)


@pytest.fixture(scope="module")
def page() -> str:
    return PAGE.read_text(encoding="utf-8")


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
    assert list(tables) == [table.name for table in BUSINESS_QUESTIONS.tables]
    assert run.isdigit()
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted(
        [SOURCE_FILE, *(f"{table.name}.csv" for table in BUSINESS_QUESTIONS.tables)]
    )


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(folder=folder)[1].isdigit()

    file = folder / "return_rates.csv"
    text = file.read_text(encoding="utf-8")
    assert "4126976" in text
    file.write_text(text.replace("4126976", "4126977"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"return_rates\.csv was changed"):
        saved_answers(folder=folder)


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, page):
    """If this fails, run: uv run python -m retail.reports.findings"""
    tables, run = saved
    assert findings.render(tables, run) == page


def test_every_question_has_its_answer_on_the_page(saved, page):
    tables, _ = saved
    answers = [question(tables) for question in findings.QUESTIONS]
    assert len(answers) == 10
    for number, answer in enumerate(answers, start=1):
        heading = f"## {number}. {answer.question}"
        assert page.count(heading + "\n") == 1
        # The table at the top links to the heading by the address that GitHub gives it.
        address = findings.anchor(number, answer.question)
        assert re.fullmatch(r"[a-z0-9-]+", address)
        assert f"[{answer.question}](#{address})" in page
        assert answer.short in page


def test_every_picture_and_every_link_of_the_page_leads_somewhere(page):
    targets = re.findall(r"\]\(([^)\s]+)\)", page)
    pictures = re.findall(r"!\[[^\]]+\]\(([^)\s]+)\)", page)
    assert len(pictures) == len(charts.CHARTS) == len(set(pictures))
    inside = [target for target in targets if target.startswith("#")]
    outside = [target for target in targets if target.startswith("https://")]
    files = [target for target in targets if target not in inside and target not in outside]
    assert len(inside) == 10 and outside and files
    for target in files:
        path, _, heading = target.partition("#")
        found = (PAGE.parent / path).resolve()
        assert found.exists(), f"The page links to {target}, which does not exist."
        assert ROOT.resolve() in found.parents
        if heading:
            headings = re.findall(r"^#+ (.+)$", found.read_text(encoding="utf-8"), flags=re.M)
            addresses = [
                re.sub(r"[^a-z0-9 -]", "", one.lower()).replace(" ", "-") for one in headings
            ]
            assert heading in addresses, f"{path} has no heading for #{heading}."


def test_every_picture_has_words_for_readers_who_cannot_see_it(page):
    for words in re.findall(r"!\[([^\]]*)\]", page):
        assert len(words) > 40


def test_the_page_names_no_currency_and_shows_no_id(page):
    assert not re.search(r"[$€£¥]|\b(USD|EUR|SEK|dollars?|euros?|kronor)\b", page)
    assert not re.search(r"[0-9a-f]{40,}", page)
    assert "customer_id" not in page and "postal" not in page.lower()


def test_the_page_says_whose_project_it_is(page):
    # The words of the page before its first heading, whatever line they are on.
    start = " ".join(page[: page.index("## The answers in short")].split())
    assert "personal project" in start
    assert "H&M has no part in it" in start


CHANGES = {
    "year 2 sells more pieces than year 1": (
        "sales_year_on_year",
        lambda row: row["period_name"] == "Whole year",
        {"change_in_pieces": 0.05},
        "Year 2 sold fewer pieces",
    ),
    "the week with Black Friday becomes the highest week of year 1": (
        "kpi_weekly",
        lambda row: row["week_start"] == date(2018, 11, 21),
        {"pieces_index": 300.0},
        "the highest week starts in the second half of June",
    ),
    "the week without a split gets one": (
        "kpi_weekly",
        lambda row: row["is_full_week"] and row["share_of_pieces_channel_2"] is None,
        {"share_of_pieces_channel_2": 0.7, "share_of_spend_channel_2": 0.75}
        | {"pieces_channel_1": 30, "pieces_channel_2": 70}
        | {"spend_channel_1": 0.25, "spend_channel_2": 0.75},
        "one week without a split",
    ),
    "a worse part of the customers spends more than a better one": (
        "spend_by_customer_percentile",
        lambda row: row["percentile"] == 60,
        {"spend": 1_000_000.0},
        "from the highest spend to the lowest",
    ),
    "the oldest customers buy the cheapest pieces": (
        "customers_by_age_group",
        lambda row: row["age_group"] == "70 and older",
        {"price_index": 50.0},
        "the oldest group the dearest",
    ),
    "the lost customers are more than the new ones could replace in spend": (
        "customers_across_years",
        lambda row: row["group_order"] == 2,
        {"spend_year_1": 400_000.0},
        "explain the whole change in spend",
    ),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_sentence_that_is_no_longer_true_stops_the_page(saved, change):
    table, is_the_row, new_values, sentence = CHANGES[change]
    tables = copy.deepcopy(saved[0])
    rows = [row for row in tables[table] if is_the_row(row)]
    assert len(rows) == 1
    assert set(new_values) <= set(rows[0])
    rows[0].update(new_values)
    with pytest.raises(findings.FindingsError, match=sentence):
        findings.render(tables, saved[1])


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def test_every_chart_can_be_drawn_from_the_saved_tables(saved, tmp_path, page):
    drawn = charts.draw_all(saved[0], tmp_path)
    assert len(drawn) == len(charts.CHARTS)
    names = sorted(path.name for path in drawn)
    # The same pictures, no more and no fewer, are in the repository and on the page.
    assert names == sorted(path.name for path in CHARTS.iterdir())
    assert names == sorted(Path(target).name for target in re.findall(r"\(([^)]+\.png)\)", page))
    for path in drawn:
        width, height = width_and_height(path)
        assert width == round(charts.WIDTH * charts.DPI)
        assert 400 < height < 1200
        assert width_and_height(CHARTS / path.name) == (width, height)


def test_drawing_again_removes_a_picture_that_is_no_longer_drawn(saved, tmp_path):
    old = tmp_path / "a_chart_of_last_year.png"
    old.write_bytes(PNG_START)
    charts.draw_all(saved[0], tmp_path)
    assert not old.exists()


def test_the_chart_of_the_channels_says_why_its_line_has_a_gap(saved):
    weeks = charts.full_weeks(saved[0])
    hidden = charts.weeks_without_a_split(weeks)
    assert [week["week_start"] for week in hidden] == [date(2020, 4, 29)]
    # A hidden week is not a week without channel 1: its figures are not known, not zero.
    runs = charts.weeks_without_channel_1(weeks)
    assert runs == [(date(2020, 3, 25), date(2020, 4, 28))]


def test_the_two_colours_of_a_chart_are_the_checked_ones():
    """The colours were checked for readers who see colours differently. See decisions.md."""
    assert (charts.BLUE, charts.ORANGE) == ("#257de0", "#f47230")
    assert charts.BLUES == ("#84b9f3", "#338ced", "#1b64be", "#0e3d7e")


# ----------------------------------------------------------------------------------------
# How numbers and text are written
# ----------------------------------------------------------------------------------------


def test_numbers_are_written_in_one_way():
    assert findings.whole(1362281) == "1,362,281"
    assert findings.share(0.11238) == "11.2%"
    assert findings.share(0.5, 0) == "50%"
    assert findings.change(-0.11238) == "\u221211.2%"
    assert findings.change(0.0231) == "+2.3%"
    assert findings.change_in_units(-61950.27) == "\u221261,950"
    assert findings.change_in_units(65786.2) == "+65,786"
    assert findings.decimal(3.5008) == "3.50"
    assert findings.index(209.7) == "210"


def test_black_friday_is_the_day_after_the_fourth_thursday_of_november():
    assert findings.black_friday(2018) == date(2018, 11, 23)
    assert findings.black_friday(2019) == date(2019, 11, 29)
    for year in range(2015, 2031):
        day = findings.black_friday(year)
        assert day.weekday() == 4 and day.month == 11 and 23 <= day.day <= 29


def test_a_paragraph_is_wrapped_like_the_other_pages():
    text = findings.wrap("word " * 60)
    assert all(len(line) <= findings.WIDTH for line in text.splitlines())
    assert " ".join(text.split()) == " ".join(("word " * 60).split())


def test_a_wrapped_line_never_starts_like_a_list():
    # Wrapped at 100 characters, "1." would start the second line and begin a numbered list.
    text = "a" * 91 + " channel 1. Then more."
    assert findings.wrap(text).splitlines() == ["a" * 91, "channel 1. Then more."]
    # The same inside a list: the line that follows keeps its two spaces in front.
    lines = findings.bullets(["b" * 89 + " channel 1. Then more."]).splitlines()
    assert lines == ["- " + "b" * 89, "  channel 1. Then more."]


def test_a_table_sets_words_left_and_numbers_right():
    text = findings.table(["Group", "Customers"], [["A", "10"], ["B", "20"]])
    assert text.splitlines() == [
        "| Group | Customers |",
        "| --- | ---: |",
        "| A | 10 |",
        "| B | 20 |",
    ]
