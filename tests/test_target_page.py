"""The page on the target and the features comes from the saved result tables only.

These tests read the real result tables in reports/target_and_features and
reports/business_questions. Those are totals that BigQuery worked out from the full data, and
they are public on the page.

Some tests change a number to see that the page then refuses to be written, or that the page
does not use it. They change a copy that lives only inside the test. No changed number is
kept, and none is a result.

The live weeks. The last weeks of the data are kept for judging the model of stage 2, so the
page must not say what happened in them. Three tests make sure of that: the saved table is
empty where it would say it, the page refuses a table that is not, and the page and its
charts come out the same when the sales of the live weeks are changed or taken away.
"""

from __future__ import annotations

import copy
import re
import shutil
import struct
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

from retail.propensity.inputs import FIRST_FEATURES, MORE_FEATURES
from retail.reports import charts, findings, markdown_charts, target_charts, target_page
from retail.reports.answers import BUSINESS_QUESTIONS, TARGET_AND_FEATURES, AnswersError
from retail.reports.collect_answers import SOURCE_FILE, saved_answers

ROOT = Path(__file__).parents[1]
PAGE = ROOT / target_page.PAGE
SAVED = ROOT / TARGET_AND_FEATURES.folder
CHARTS = ROOT / target_charts.FOLDER
DBT_PROJECT = ROOT / "dbt"
PNG_START = b"\x89PNG\r\n\x1a\n"
SETTINGS = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]


@pytest.fixture(scope="module")
def saved() -> tuple[dict, str]:
    """Both sets of saved tables together, as the page reads them, and their run on GitHub."""
    target, run = saved_answers(TARGET_AND_FEATURES, SAVED)
    business, other_run = saved_answers(BUSINESS_QUESTIONS, ROOT / BUSINESS_QUESTIONS.folder)
    assert run == other_run, "the two sets of saved tables come from different runs"
    return {**business, **target}, run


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


def in_one_line(text: str) -> str:
    return " ".join(text.split())


# ----------------------------------------------------------------------------------------
# The saved tables
# ----------------------------------------------------------------------------------------


def test_the_saved_tables_are_complete_and_unchanged(saved):
    tables, run = saved
    assert run.isdigit()
    names = [table.name for table in TARGET_AND_FEATURES.tables]
    assert names == ["target_weekly", "target_by_feature_band"]
    assert set(tables) >= set(names)
    files = sorted(path.name for path in SAVED.iterdir() if path.is_file())
    assert files == sorted([SOURCE_FILE, *(f"{name}.csv" for name in names)])


def test_a_number_changed_by_hand_in_a_saved_table_is_noticed(tmp_path):
    folder = tmp_path / "copy"
    shutil.copytree(SAVED, folder, ignore=shutil.ignore_patterns("charts"))
    assert saved_answers(TARGET_AND_FEATURES, folder)[1].isdigit()

    file = folder / "target_by_feature_band.csv"
    text = file.read_text(encoding="utf-8")
    assert text.count(",1 to 7 days,") == 1
    file.write_text(text.replace(",1 to 7 days,", ",1 to 7 days,1"), encoding="utf-8")
    with pytest.raises(AnswersError, match=r"target_by_feature_band\.csv was changed"):
        saved_answers(TARGET_AND_FEATURES, folder)


def test_the_weeks_are_year_2_and_the_live_weeks_are_its_last_weeks(saved):
    weeks = target_charts.weeks(saved[0])
    live = target_charts.live_weeks(saved[0])
    last_day = date.fromisoformat(SETTINGS["last_day_of_data"])
    assert len(weeks) == 52
    assert weeks[-1]["last_day"] == last_day
    assert [week["week_start"] for week in weeks] == [
        last_day + timedelta(days=1) - timedelta(weeks=52 - number) for number in range(52)
    ]
    # How many weeks are live is a setting in dbt_project.yml.
    assert len(live) == SETTINGS["live_weeks"]
    assert live == weeks[-len(live) :]
    assert target_charts.weeks_to_learn_from(saved[0]) == weeks[: -len(live)]


def test_the_saved_table_says_nothing_about_what_happened_in_a_live_week(saved):
    live = target_charts.live_weeks(saved[0])
    assert live
    for week in live:
        assert week["scored_customers"] > 0
        assert [week[column] for column in target_page.WHAT_HAPPENED] == [None] * 5
    for week in target_charts.weeks_to_learn_from(saved[0]):
        assert None not in week.values()
    # Every column but the days, the mark of a live week and the scored customers is one of
    # those that are left empty.
    assert set(live[0]) == {
        "week_start",
        "last_day",
        "is_live_week",
        "scored_customers",
        *target_page.WHAT_HAPPENED,
    }


def test_the_two_tables_agree_with_each_other_and_with_the_findings(saved):
    """The checks in dbt make sure of this in BigQuery. Here it is seen on the saved copies."""
    tables, _ = saved
    to_learn_from = target_charts.weeks_to_learn_from(tables)
    customer_weeks = sum(week["scored_customers"] for week in to_learn_from)
    that_bought = sum(week["scored_customers_who_bought"] for week in to_learn_from)
    features = (
        target_charts.DAYS_SINCE_LAST_PURCHASE,
        target_charts.WEEKS_WITH_PURCHASE,
        target_charts.WEEKS_A_YEAR_AGO,
    )
    assert sorted({row["feature_order"] for row in tables["target_by_feature_band"]}) == [1, 2, 3]
    for feature in features:
        groups = target_charts.groups(tables, feature)
        assert [row["band_order"] for row in groups] == list(range(1, len(groups) + 1))
        assert len({row["feature_name"] for row in groups}) == 1
        assert sum(row["customer_weeks"] for row in groups) == customer_weeks
        assert sum(row["customer_weeks_that_bought"] for row in groups) == that_bought
        for row in groups:
            part = row["customer_weeks_that_bought"] / row["customer_weeks"]
            assert row["share_that_bought"] == pytest.approx(part, rel=1e-12)
    # The buyers of a week are the customers that the findings page counts for that week.
    sales = {week["week_start"]: week for week in tables["kpi_weekly"]}
    for week in to_learn_from:
        assert week["buying_customers"] == sales[week["week_start"]]["buying_customers"]
        assert week["buying_customers_not_scored"] == (
            week["buying_customers"] - week["scored_customers_who_bought"]
        )
        assert week["share_of_scored_who_bought"] == pytest.approx(
            week["scored_customers_who_bought"] / week["scored_customers"], rel=1e-12
        )
        assert week["share_of_buyers_scored"] == pytest.approx(
            week["scored_customers_who_bought"] / week["buying_customers"], rel=1e-12
        )
    # A customer is scored in the first week of year 2 if they bought in year 1.
    year = findings.one(tables["sales_year_on_year"], "period_name", "Whole year")
    assert to_learn_from[0]["scored_customers"] == year["buying_customers_year_1"]


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def test_the_page_is_exactly_what_the_code_writes_from_the_saved_tables(saved, page):
    """If this fails, run: uv run python -m retail.reports.target_page"""
    tables, run = saved
    assert target_page.render(tables, run) == page


def test_the_page_and_its_charts_do_not_use_what_happened_in_the_live_weeks(
    saved, changed, tmp_path
):
    """The findings page has the sales of every week, also of the live weeks.

    Here those sales are changed, and then taken away. The page and every chart have to come
    out the same, to the last character and the last dot.
    """
    tables, run = saved
    live = {week["week_start"] for week in target_charts.live_weeks(tables)}
    rows = [week for week in changed["kpi_weekly"] if week["week_start"] in live]
    assert len(rows) == len(live) > 0
    for week in rows:
        for column, value in week.items():
            if isinstance(value, bool) or not isinstance(value, int | float):
                continue
            # Nothing sold through channel 1, as in the weeks that the charts mark.
            week[column] = 0 if column == "pieces_channel_1" else value * 3 + 1
    without = copy.deepcopy(tables)
    without["kpi_weekly"] = [
        week for week in without["kpi_weekly"] if week["week_start"] not in live
    ]

    drawn = target_charts.draw_all(tables, tmp_path / "as_saved")
    for name, other in (("changed", changed), ("without", without)):
        assert target_page.render(other, run) == target_page.render(tables, run)
        again = target_charts.draw_all(other, tmp_path / name)
        assert [path.name for path in again] == [path.name for path in drawn]
        for picture, same_picture in zip(drawn, again, strict=True):
            assert picture.read_bytes() == same_picture.read_bytes()


def test_a_table_that_says_what_happened_in_a_live_week_stops_the_page(saved, changed):
    week = target_charts.live_weeks(changed)[0]
    week["scored_customers_who_bought"] = 12345
    with pytest.raises(findings.FindingsError, match="nothing about what happened in a live week"):
        target_page.render(changed, saved[1])


def test_the_page_says_that_the_rules_came_first(page):
    for commit in (target_page.RULES_COMMIT, target_page.NAME_COMMIT):
        assert re.fullmatch(r"[0-9a-f]{40}", commit)
        assert f"/commit/{commit})" in page
    assert target_page.RULES_COMMIT != target_page.NAME_COMMIT
    assert target_page.FIRST_BUILD.isdigit()
    assert f"/actions/runs/{target_page.FIRST_BUILD})" in page
    text = in_one_line(page)
    assert "No rule was changed after the first numbers were seen." in text
    assert "(decisions.md#during-stage-2)" in text
    # The rules themselves are in decisions.md, under the heading that the page links to.
    decisions = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8")
    assert "### During stage 2\n" in decisions
    assert "before the two new tables were built from the full data" in in_one_line(decisions)


def test_every_picture_and_every_link_of_the_page_leads_somewhere(page):
    targets = re.findall(r"\]\(([^)\s]+)\)", page)
    pictures = re.findall(r"!\[[^\]]+\]\(([^)\s]+)\)", page)
    assert len(pictures) == len(target_charts.CHARTS) == len(set(pictures))
    inside = [target for target in targets if target.startswith("#")]
    outside = [target for target in targets if target.startswith("https://")]
    files = [target for target in targets if target not in inside and target not in outside]
    assert outside and files
    for target in files:
        path, _, _ = target.partition("#")
        found = (PAGE.parent / path).resolve()
        assert found.exists(), f"The page links to {target}, which does not exist."
        assert ROOT.resolve() in found.parents
    # Both tables are linked, with their SQL.
    for table in TARGET_AND_FEATURES.tables:
        assert f"/{table.name}.csv)" in page and f"/{table.name}.sql)" in page


def test_every_picture_has_words_for_readers_who_cannot_see_it(page):
    for words in re.findall(r"!\[([^\]]*)\]", page):
        assert len(words) > 40


def test_the_page_names_no_currency_and_shows_no_id(page):
    assert not re.search(r"[$€£¥]|\b(USD|EUR|SEK|dollars?|euros?|kronor)\b", page)
    # A customer id is 64 characters long. The long codes on the page are the two commits.
    assert not re.search(r"[0-9a-f]{64}", page)
    assert re.findall(r"[0-9a-f]{40,}", page) == [target_page.RULES_COMMIT, target_page.NAME_COMMIT]
    assert "customer_id" not in page and "customer_key" not in page
    assert "postal" not in page.lower()


def test_the_page_says_whose_project_it_is(page):
    start = in_one_line(page[: page.index("## In short")])
    assert "personal project" in start
    assert "H&M has no part in it" in start


def test_the_page_speaks_of_purchases_only(page):
    """The data holds purchases. The page may say what it does not hold, and nothing more."""
    text = in_one_line(page)
    for sentence in re.findall(r"[^.]*\b(?:browsing|discounts?|returns?|returned)\b[^.]*\.", text):
        assert re.search(r"no browsing|no returns|returned later counts as bought", sentence)
    assert not re.search(r"\b(clicks?|visits?|app activity|sessions?)\b", text)


def test_the_page_calls_the_channels_by_their_numbers(page):
    """Which channel is the shop and which is online is not confirmed."""
    text = in_one_line(page).lower()
    assert "channel 1" in text and "channel 2" in text
    assert not re.search(r"\b(online|offline|in store|in-store|web ?shop|e-commerce)\b", text)


def test_the_features_on_the_page_are_the_columns_of_the_view(page):
    """A feature that is added to the view has to be added to the page, and the other way."""
    described = yaml.safe_load((DBT_PROJECT / "models/marts/marts.yml").read_text(encoding="utf-8"))
    view = next(model for model in described["models"] if model["name"] == "features_customer_week")
    columns = [column["name"] for column in view["columns"]]
    assert columns[:2] == ["customer_key", "week_start"]
    names = target_page.feature_names()
    # The page describes the features of step 2.1. They are the first columns of the view.
    # Step 2.2 added more columns behind them, and the page has to say how many.
    assert names == columns[2 : 2 + len(names)]
    added = columns[2 + len(names) :]
    assert tuple(names) == FIRST_FEATURES and tuple(added) == MORE_FEATURES
    assert f"That makes {len(names)} features." in in_one_line(page)
    assert (
        f"The view now holds {len(added)} more columns behind these, so "
        f"{len(names) + len(added)} features in all." in in_one_line(page)
    )
    table = page[page.index("| Feature |") : page.index("That makes")]
    for name in names:
        if name.endswith(("_last_13", "_last_52")) and not name.startswith("pieces_channel_2"):
            # Written once for three columns: `pieces_last_4`, `_last_13`, `_last_52`.
            start = name.rsplit("_last_", 1)[0]
            assert f"`{start}_last_4`, `_last_13`, `_last_52`" in table
        else:
            assert f"`{name}`" in table
    # Every feature is also named in the check that compares the features with each other.
    check = (DBT_PROJECT / "tests/feature_figures_fit_together.sql").read_text(encoding="utf-8")
    assert target_page.STRETCHES == (4, 13, 52)
    # Step 2.2 counts the last 26 weeks as well, so the check has four stretches of time.
    assert "for weeks in [4, 13, 26, 52]" in check
    for name in [*names, *added]:
        # Written once for all four stretches: pieces_last_{{ weeks }}.
        in_the_loop = re.sub(r"_last_(4|13|26|52)$", "_last_{{ weeks }}", name)
        assert name in check or in_the_loop in check


def test_the_groups_on_the_page_are_the_groups_that_were_fixed_first(saved, page):
    """decisions.md named the steps of the groups before any figure was looked at."""
    decisions = in_one_line((ROOT / "docs" / "decisions.md").read_text(encoding="utf-8"))
    assert "(up to 7, 14, 28, 56, 91, 182 and 364 days" in decisions
    assert "(1, 2, 3 to 4, 5 to 8, 9 to 13, 14 to 26, 27 to 52)" in decisions
    assert "by the weeks with a purchase a year ago (0 to 4)" in decisions
    names = {
        feature: [row["band_name"] for row in target_charts.groups(saved[0], feature)]
        for feature in (1, 2, 3)
    }
    assert names[1] == [
        "1 to 7 days",
        "8 to 14 days",
        "15 to 28 days",
        "29 to 56 days",
        "57 to 91 days",
        "92 to 182 days",
        "183 to 364 days",
    ]
    assert names[2] == [
        "1 week",
        "2 weeks",
        "3 to 4 weeks",
        "5 to 8 weeks",
        "9 to 13 weeks",
        "14 to 26 weeks",
        "27 to 52 weeks",
    ]
    assert names[3] == [
        "None of the 4 weeks",
        "1 of the 4 weeks",
        "2 of the 4 weeks",
        "3 of the 4 weeks",
        "All 4 weeks",
    ]
    for group in [name for feature in names.values() for name in feature]:
        assert f"| {group} | " in page


def test_the_figures_that_other_pages_repeat_are_those_of_the_saved_tables(saved, page):
    """A few pages that are typed by hand repeat figures of this step. They must not drift."""
    tables, _ = saved
    weeks = target_charts.weeks(tables)
    rows = findings.whole(sum(week["scored_customers"] for week in weeks))
    fewest = findings.whole(min(week["scored_customers"] for week in weeks))
    most = findings.whole(max(week["scored_customers"] for week in weeks))
    people = [
        value
        for table in TARGET_AND_FEATURES.tables
        for row in tables[table.name]
        for column, value in row.items()
        if "customer" in column and isinstance(value, int) and not isinstance(value, bool)
    ]
    smallest = findings.whole(min(people))

    def text_of(name: str) -> str:
        return in_one_line((ROOT / name).read_text(encoding="utf-8"))

    result_tables = text_of("docs/result_tables.md")
    assert f"each of the 52 weeks: {rows} rows" in result_tables
    assert f"The smallest count in the two tables is {smallest} customers." in result_tables
    for table in TARGET_AND_FEATURES.tables:
        assert re.search(
            rf"\| `{table.name}` \| [^|]+ \| {len(tables[table.name])} \|", result_tables
        )
    assert text_of("docs/clean_tables.md").count(f"| {rows} |") == 2
    status = text_of("CLAUDE.md")
    assert f"with {rows} rows each" in status
    assert f"between {fewest} and {most} customers get a score in a week" in status
    # The shares that the status names all stand on the page, which code writes.
    found = status[status.index("Found in step 2.1") : status.index("Open for step 2.3")]
    shares = re.findall(r"[0-9]+\.[0-9]%", found)
    assert len(shares) >= 8
    assert [share for share in shares if share not in page] == []
    assert rows in page and fewest in page and most in page


# ----------------------------------------------------------------------------------------
# A sentence that is no longer true stops the page
# ----------------------------------------------------------------------------------------

# What is changed in a copy of the saved tables, and the sentence that then stops the page:
# the table, how its row is found, the new values, and words of the sentence.
CHANGES = {
    "another week has the largest share of buyers": (
        "target_weekly",
        lambda row: row["week_start"] == date(2020, 1, 15),
        {"share_of_scored_who_bought": 0.5},
        "holds Black Friday",
    ),
    "more customers are scored in the first week than bought in year 1": (
        "target_weekly",
        lambda row: row["week_start"] == date(2019, 9, 25),
        {"scored_customers": 1_100_000},
        "are the customers who bought in year 1",
    ),
    "every buyer of a week without sales through channel 1 has a score": (
        "target_weekly",
        lambda row: row["week_start"] == date(2020, 4, 8),
        {"buying_customers_not_scored": 0},
        "are the weeks without sales through channel 1",
    ),
    "a week of autumn with many buyers without a score": (
        "target_weekly",
        lambda row: row["week_start"] == date(2019, 10, 16),
        {"buying_customers_not_scored": 10_000},
        "the week with Black Friday has the largest share of buyers without a score",
    ),
    "a week of June below the week before Christmas": (
        "target_weekly",
        lambda row: row["week_start"] == date(2020, 6, 24),
        {"share_of_scored_who_bought": 0.09},
        "the last two weeks of June",
    ),
    "another week sold the most pieces": (
        "kpi_weekly",
        lambda row: row["week_start"] == date(2019, 9, 25),
        {"pieces": 9_000_000},
        "the three weeks with the most pieces sold",
    ),
    "the weekly sales lack a week to learn from": (
        "kpi_weekly",
        lambda row: row["week_start"] == date(2020, 1, 15),
        {"week_start": date(2018, 1, 3)},
        "hold every week to learn from",
    ),
    "the lowest week is in autumn": (
        "target_weekly",
        lambda row: row["week_start"] == date(2019, 10, 16),
        {"share_of_scored_who_bought": 0.04},
        "The lowest week is the week before",
    ),
    "a week without sales through channel 1 with many buyers": (
        "target_weekly",
        lambda row: row["week_start"] == date(2020, 4, 8),
        {"share_of_scored_who_bought": 0.07},
        "below the share of all weeks together",
    ),
    "the share does not fall with the days since the last purchase": (
        "target_by_feature_band",
        lambda row: (row["feature_order"], row["band_order"]) == (1, 4),
        {"share_that_bought": 0.12},
        "The longer ago the last purchase",
    ),
    "the share does not rise with the weeks with a purchase": (
        "target_by_feature_band",
        lambda row: (row["feature_order"], row["band_order"]) == (2, 3),
        {"share_that_bought": 0.03},
        "The more weeks with a purchase, the larger",
    ),
    "few of the customers who buy most often buy again": (
        "target_by_feature_band",
        lambda row: (row["feature_order"], row["band_order"]) == (2, 7),
        {"share_that_bought": 0.3},
        "About one in two",
    ),
    "the share does not rise with the weeks a year ago": (
        "target_by_feature_band",
        lambda row: (row["feature_order"], row["band_order"]) == (3, 2),
        {"share_that_bought": 0.2},
        "The more weeks with a purchase a year ago",
    ),
    "a group lost customer-weeks": (
        "target_by_feature_band",
        lambda row: (row["feature_order"], row["band_order"]) == (3, 1),
        {"customer_weeks": 29_000_000},
        "hold every customer-week",
    ),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_sentence_that_is_no_longer_true_stops_the_page(saved, changed, change):
    table, is_the_row, new_values, sentence = CHANGES[change]
    rows = [row for row in changed[table] if is_the_row(row)]
    assert len(rows) == 1
    assert set(new_values) <= set(rows[0])
    assert all(rows[0][column] != value for column, value in new_values.items())
    rows[0].update(new_values)
    with pytest.raises(findings.FindingsError, match=sentence):
        target_page.render(changed, saved[1])


def test_tables_from_two_runs_are_refused(monkeypatch):
    def from_two_runs(table_set, folder=None):
        return {}, "1" if table_set is TARGET_AND_FEATURES else "2"

    monkeypatch.setattr(target_page, "saved_answers", from_two_runs)
    with pytest.raises(AnswersError, match="do not come from the same run"):
        target_page.saved_tables()


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


def test_every_chart_can_be_drawn_from_the_saved_tables(saved, tmp_path, page):
    drawn = target_charts.draw_all(saved[0], tmp_path)
    assert len(drawn) == len(target_charts.CHARTS)
    names = sorted(path.name for path in drawn)
    # The same pictures, no more and no fewer, are in the repository and on the page.
    assert names == sorted(path.name for path in CHARTS.iterdir())
    assert names == sorted(Path(target).name for target in re.findall(r"\(([^)]+\.png)\)", page))
    for path in drawn:
        width, height = width_and_height(path)
        assert width == round(charts.WIDTH * charts.DPI)
        assert 400 < height < 1200
        assert width_and_height(CHARTS / path.name) == (width, height)


def test_the_charts_of_the_pages_do_not_share_a_folder_or_a_name():
    folders = [charts.FOLDER, markdown_charts.FOLDER, target_charts.FOLDER]
    assert len(set(folders)) == 3
    assert target_charts.FOLDER.parent == TARGET_AND_FEATURES.folder
    names = {chart.__name__ for chart in target_charts.CHARTS}
    assert len(names) == len(target_charts.CHARTS)
    assert not names & {chart.__name__ for chart in charts.CHARTS}
    assert not names & {chart.__name__ for chart in markdown_charts.CHARTS}


def test_the_charts_by_week_draw_the_weeks_to_learn_from_only(saved):
    tables, _ = saved
    to_learn_from = target_charts.weeks_to_learn_from(tables)
    assert len(to_learn_from) == 52 - SETTINGS["live_weeks"]
    assert not any(week["is_live_week"] for week in to_learn_from)
    for week in to_learn_from:
        assert 0 < target_charts.bought(week) < 1
        assert 0 < target_charts.without_a_score(week) < 1
    # The live weeks have no share to draw.
    for week in target_charts.live_weeks(tables):
        assert target_charts.bought(week) is None
        with pytest.raises(TypeError):
            target_charts.without_a_score(week)
    # The band of the weeks without sales through channel 1 lies in the weeks to learn from.
    runs = target_charts.weeks_without_channel_1(tables)
    assert runs == [(date(2020, 3, 25), date(2020, 4, 28))]


def test_the_dashed_line_is_the_share_of_all_weeks_to_learn_from_together(saved):
    tables, _ = saved
    to_learn_from = target_charts.weeks_to_learn_from(tables)
    scored = sum(week["scored_customers"] for week in to_learn_from)
    bought = sum(week["scored_customers_who_bought"] for week in to_learn_from)
    buyers = sum(week["buying_customers"] for week in to_learn_from)
    assert target_charts.share_who_bought(tables) == bought / scored
    assert target_charts.share_without_a_score(tables) == (buyers - bought) / buyers
    for feature in (1, 2, 3):
        groups = target_charts.groups(tables, feature)
        assert target_charts.share_of_all_groups(groups) == bought / scored


def test_the_three_bar_charts_share_one_scale(saved):
    tables, _ = saved
    longest = target_charts.highest_share_of_a_group(tables)
    shares = [row["share_that_bought"] for row in tables["target_by_feature_band"]]
    assert longest == max(shares)
    assert longest > max(
        row["share_that_bought"]
        for row in target_charts.groups(tables, target_charts.DAYS_SINCE_LAST_PURCHASE)
    )


def test_bars_fill_the_chart_unless_a_longest_bar_is_given():
    for longest, end in ((None, 2.0), (5.0, 5.0)):
        figure, axes = charts.new_chart(charts.bar_chart_height(2), "A title", "A subtitle")
        charts.bars(figure, axes, ["a", "b"], [1.0, 2.0], ["1", "2"], longest=longest)
        assert axes.get_xlim() == pytest.approx((0, end * 1.02))
        charts.plt.close(figure)
