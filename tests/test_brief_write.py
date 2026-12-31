"""A weekly brief as a page, and the list of all briefs (step 6.2).

The paragraphs of this file were written by hand. No model runs in a test. The figures come
from the saved result tables.
"""

from __future__ import annotations

import copy
import json
import re
from datetime import date
from pathlib import Path

import pytest

from retail.brief import figures, weeks, words, write

REAL_WEEK = date(2027, 1, 6)
MODEL = "A model for the test"
PLACES = range(1, weeks.POSITIONS + 1)

RIGHT = {
    1: "This week 987,952 customers have a score, and 98,800 of them stand in the top tenth of "
    "the order of the purchase model.",
    2: "This week 987,146 customers have a score, and 54,241 of them (5.5%) have the answer "
    "give a discount, a yes. Last week the top tenth of the purchase model held 30.6% of the "
    "buyers, more than the 29.5% of the simple rule.",
    13: "The final list for the week from 23 Sep 2020 holds 992,532 customers, and 37,400 of "
    "them (3.8%) have a yes.",
}
WRONG = (
    "Last week the top tenth of the purchase model held 31% of the buyers, so the team should act."
)


@pytest.fixture(scope="module")
def saved():
    return figures.saved_tables()


def brief_of(saved, position, texts=None, model=MODEL, trial=False, cycle=1) -> write.Brief:
    found = figures.figures_of(position, saved)
    written = None if texts is None else words.first_that_passes(texts, found)
    return write.Brief(
        weeks.Place(cycle, position, REAL_WEEK),
        found,
        written,
        None if texts is None else model,
        trial,
    )


def page_of(saved, position, texts=None, **more) -> str:
    return write.as_page(brief_of(saved, position, texts, **more), saved)


def section(page: str, title: str) -> str:
    start = page.index(f"## {title}")
    following = page.find("\n## ", start + 1)
    return page[start : following if following != -1 else len(page)]


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("position", PLACES)
def test_a_brief_says_what_it_is_before_anything_else(saved, position):
    page = page_of(saved, position)
    week = weeks.replay_weeks()[position - 1]
    top = page[: page.index("## In short")]

    assert page.startswith(f"# Weekly brief: the week from {figures.day(week)}\n")
    assert "Do not change it by hand." in top
    for part in (
        "**This is a replay.**",
        "a personal project",
        "public data of a competition that the retailer H&M ran on Kaggle",
        "H&M has no part in it.",
        "The data ends on 22 Sep 2020.",
        "Nothing is sent to anybody: a brief is a page to read.",
        f"written in the real week from {figures.day(REAL_WEEK)}",
        f"round 1 of the replay, week {position} of 13",
    ):
        assert part in " ".join(top.split()), part
    # The retailer is named where the page says whose data it is, and nowhere else.
    assert page.count("H&M") == 2
    assert [title for title in re.findall(r"^## (.+)$", page, re.MULTILINE)] == [
        "In short",
        "This week, as known on its first morning",
        "Last week, as it turned out",
        "What to keep in mind",
        "Where the figures come from",
    ]


@pytest.mark.parametrize("position", PLACES)
def test_a_brief_shows_every_figure_that_code_worked_out(saved, position):
    page = page_of(saved, position)
    found = figures.figures_of(position, saved)
    this, last = found.this_week, found.last_week
    now = section(page, "This week, as known on its first morning")
    before = section(page, "Last week, as it turned out")

    for figure in found.for_the_model:
        assert figure.shown in (before if figure.last_week else now), figure.key
    assert f"| {figures.count(this.customers)} |" in now
    assert f"| {figures.count(this.top_tenth)} |" in now
    assert f"| {figures.count(this.with_a_yes)} ({figures.share(this.share_with_a_yes)}) |" in now
    for part in (*this.notes, *this.knowledge):
        assert (
            f"| {part.name} | {figures.count(part.customers)} | {figures.share(part.share)} |"
            in now
        )
    assert ("How much is known" in now) == (position == 13)
    if last is None:
        assert "there is no week before it to report on" in " ".join(before.split())
        assert "|" not in before
        return
    rule = figures.NAME_OF_RULE[last.rule]
    for row in (
        f"| Buyers in the top tenth | {figures.count(last.found_by_the_model)} | "
        f"{figures.count(last.found_by_the_rule)} |",
        f"| Share of all buyers of the week | "
        f"{figures.share(last.share_of_all_found_by_the_model)} | "
        f"{figures.share(last.share_of_all_found_by_the_rule)} |",
        f"| Share of the buyers with a score | "
        f"{figures.share(last.share_of_scored_found_by_the_model)} | "
        f"{figures.share(last.share_of_scored_found_by_the_rule)} |",
        f'|  | Purchase model | Simple rule "{rule}" |',
        *(
            f"| {part.name} | {figures.count(part.customers)} | {figures.share(part.share)} |"
            for part in last.lists
        ),
    ):
        assert row in before, row
    flat = " ".join(before.split())
    assert (
        f"In the week from {figures.day(last.week)}, {figures.count(last.buyers)} customers bought"
        in flat
    )
    assert f"{figures.count(last.buyers_without_a_score)} (" in flat
    assert f"Of the {figures.count(last.top_tenth)} customers in the top tenth of the model" in flat
    assert f'{figures.count(last.with_a_yes)} customers had the answer "give a discount"' in flat
    assert (
        f"{figures.count(last.yes_who_bought)} ({figures.share(last.share_of_yes_who_bought)}) "
        f"of them bought in it, against {figures.share(last.share_of_scored_who_bought)} of all "
        "customers"
    ) in flat
    assert '"Bought anyway", holds for the week' in flat
    holds = "holds" if last.reduced_share_later_holds else "does not hold"
    assert f'"Reduced share later", {holds} for the week' in flat
    assert (
        f"reduced price for {figures.share(last.yes_reduced_share)} of their pieces, and the "
        f"customers with a no who bought for {figures.share(last.no_reduced_share)}"
    ) in flat
    assert "Nobody was shown a list, so a hit is not an effect of a list." in flat
    for comparison in found.comparisons:
        if comparison.key in ("model_and_rule", "lists.Ranked list.Buy again"):
            assert comparison.sentence in flat


@pytest.mark.parametrize("position", PLACES)
def test_a_brief_carries_the_limits_of_what_it_shows(saved, position):
    page = page_of(saved, position)
    limits = " ".join(section(page, "What to keep in mind").split())

    for part in (
        "the summer of 2020, in a year that was no ordinary one",
        "was known before this brief was written",
        "It is no chance of buying.",
        "A hit is not an effect.",
        "the discount score passed one of its two pass lines and missed the other",
        "a yes is a hint for a person to look at a customer, and no finding that a discount is "
        "needed",
        'What counts as "reduced" is a guess from the prices',
        "nothing in the data can show that a discount works",
        "The size of a discount is always a person's decision.",
        "No model learns in a weekly run.",
        "Nothing is sent to anybody.",
    ):
        assert part in limits, part
    assert ("lies after the end of the data" in limits) == (position == 13)
    assert limits.count("- ") >= (7 if position == 13 else 6)
    # Nowhere does a brief name a size of a discount, a currency or a way to reach a customer.
    for word in ("e-mail", "email", "voucher", "coupon", "$", "€", "per cent off", "browsing"):
        assert word not in page.lower()
    assert not re.search(r"\d\s?% (?:off|discount)", page)


def test_the_sentence_on_the_discount_score_is_written_only_while_its_verdict_stands(saved):
    passes = copy.deepcopy(dict(saved))
    for row in passes["discount_score_weekly"]:
        # In this copy the customers with a yes paid a reduced price for all of their pieces.
        row["yes_reduced_pieces"] = row["yes_pieces"]
    fails = copy.deepcopy(dict(saved))
    for row in fails["discount_score_weekly"]:
        row["yes_customers_who_bought"] = row["yes_customers"]

    for tables in (passes, fails):
        with pytest.raises(write.BriefError, match="no longer passes exactly its first pass line"):
            write.as_page(brief_of(saved, 1), tables)


@pytest.mark.parametrize("position", PLACES)
def test_the_lines_of_a_brief_are_short_and_its_links_lead_somewhere(saved, position):
    for trial in (False, True):
        brief = brief_of(saved, position, trial=trial)
        page = write.as_page(brief, saved)
        for line in page.splitlines():
            if not line.startswith(("|", "<!-- brief:")):
                assert len(line) <= 100, line
        links = re.findall(r"\]\(([^)]+)\)", page)
        assert links
        for link in links:
            target = (write.file_of(brief.place, trial).parent / link).as_posix()
            folder, _, name = target.rpartition("/")
            # The page of the step is written by its own code, once the trial has run.
            assert Path(folder).resolve() == Path("docs").resolve(), link
            assert name == write.PAGE_OF_THE_STEP or Path("docs", name).is_file(), link
    assert "final_list.md" in page_of(saved, 13)


def test_a_brief_names_the_tables_that_it_read(saved):
    live = " ".join(section(page_of(saved, 2), "Where the figures come from").split())
    final = " ".join(section(page_of(saved, 13), "Where the figures come from").split())
    trial = " ".join(section(page_of(saved, 2, trial=True), "Where the figures come from").split())

    for name in figures.TABLES:
        assert f"`{name}`" in final
        assert (f"`{name}`" in live) == (not name.startswith("final_list"))
    assert "compared each of them, as BigQuery holds it, with the copy that is saved" in live
    assert "The trial read the copies of them that are saved in this repository." in trial
    assert "All of them are tables of totals." in live


def test_a_brief_never_writes_a_count_of_1_to_9(saved):
    small = copy.deepcopy(dict(saved))
    for row in small["judged_lists_weekly"]:
        if (row["week_start"], row["list_name"]) == (date(2020, 7, 1), "Best-sellers"):
            row["customers_with_a_hit"] = 9

    with pytest.raises(figures.FiguresError, match="1 to 9"):
        write.as_page(
            write.Brief(weeks.Place(1, 2, REAL_WEEK), figures.figures_of(2, small), None, None),
            small,
        )


def test_cells_that_a_table_leaves_empty_are_said_to_be_not_shown(saved):
    hidden = copy.deepcopy(dict(saved))
    for row in hidden["discount_score_weekly"]:
        if row["week_start"] == date(2020, 7, 1):
            for column in (
                "yes_customers",
                "share_of_scored_customers_with_a_yes",
                "yes_customers_who_bought",
                "share_of_yes_customers_who_bought",
                "yes_pieces",
                "yes_reduced_pieces",
                "yes_reduced_share",
                "no_pieces",
                "no_reduced_pieces",
                "no_reduced_share",
                "bought_anyway_holds",
                "reduced_share_later_holds",
            ):
                row[column] = None
    # The verdict of step 3.3 needs its 12 weeks, so the limits are written from the saved
    # tables: only the figures of the brief come from the copy.
    brief = write.Brief(weeks.Place(1, 2, REAL_WEEK), figures.figures_of(2, hidden), None, None)
    first = write.Brief(weeks.Place(1, 1, REAL_WEEK), figures.figures_of(1, hidden), None, None)

    before = " ".join(section(write.as_page(brief, saved), "Last week, as it turned out").split())
    now = section(write.as_page(first, saved), "This week, as known on its first morning")

    assert "How many customers had a yes for that week is not shown" in before
    assert "pass line" not in before
    assert '| With the answer "give a discount", which is a yes | not shown |' in now


# ----------------------------------------------------------------------------------------
# The paragraph of the model, or numbers only
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("position", [1, 2, 13])
def test_a_paragraph_that_passed_is_shown_and_marked_as_written_by_a_model(saved, position):
    page = page_of(saved, position, [RIGHT[position]])
    short = section(page, "In short")
    quoted = " ".join(line[2:] for line in short.splitlines() if line.startswith("> "))

    assert quoted == RIGHT[position]
    flat = " ".join(short.split())
    assert f"*An AI model wrote the paragraph above: {MODEL}, a small open model." in flat
    assert "Code checked it before it was shown." in flat
    assert "Code cannot check everything that a sentence says" in flat
    assert "second paragraph" not in flat
    assert write.note_in(page)["paragraph"] == write.BY_THE_MODEL


def test_a_second_paragraph_that_passed_says_that_the_first_was_refused(saved):
    page = page_of(saved, 2, [WRONG, RIGHT[2]])
    short = section(page, "In short")
    flat = " ".join(short.split())

    assert " ".join(line[2:] for line in short.splitlines() if line.startswith("> ")) == RIGHT[2]
    assert "It is the model's second paragraph: the checks refused the first." in flat
    assert "31%" not in page and "should" not in page
    assert write.note_in(page)["tries"] == 2


@pytest.mark.parametrize(
    ("texts", "model", "said"),
    [
        (None, None, "No text of a model reached this brief."),
        ([], MODEL, f"The model, {MODEL}, gave no text that could be checked."),
        (
            [WRONG],
            MODEL,
            f"The model, {MODEL}, wrote one once, and the checks refused it. What the checks "
            f"found in the last one: {words.NOT_A_FIGURE}; {words.WORDING}.",
        ),
        (
            [WRONG, "Too short."],
            MODEL,
            f"The model, {MODEL}, wrote one twice, and the checks refused both. What the checks "
            f"found in the last one: {words.FORM}.",
        ),
    ],
)
def test_without_a_paragraph_that_passed_a_brief_shows_its_figures_only(saved, texts, model, said):
    found = figures.figures_of(2, saved)
    written = None if texts is None else words.first_that_passes(texts, found)
    page = write.as_page(write.Brief(weeks.Place(1, 2, REAL_WEEK), found, written, model), saved)
    flat = " ".join(section(page, "In short").split())

    assert "*This brief has no opening paragraph by the AI model." in flat
    assert said in flat
    assert "So the brief shows its figures only" in flat
    assert not any(line.startswith(">") for line in page.splitlines())
    # What the model wrote and the checks refused is never repeated.
    assert "31%" not in page and "should act" not in page and "Too short" not in page
    assert write.note_in(page)["paragraph"] == write.NUMBERS_ONLY
    # Everything else of the brief is there all the same.
    with_paragraph = page_of(saved, 2, [RIGHT[2]])
    assert (
        page[page.index("## This week") :] == with_paragraph[with_paragraph.index("## This week") :]
    )


def test_a_brief_cannot_be_put_together_with_a_paragraph_that_fails_the_checks(saved):
    found = figures.figures_of(2, saved)
    place = weeks.Place(1, 2, REAL_WEEK)
    unchecked = words.Written(WRONG, (words.Try(WRONG, ()),))
    of_another_week = words.first_that_passes([RIGHT[1]], figures.figures_of(1, saved))

    for written in (unchecked, of_another_week):
        with pytest.raises(write.BriefError, match="does not pass the checks"):
            write.Brief(place, found, written, MODEL)
    with pytest.raises(write.BriefError, match="has to name the model"):
        write.Brief(place, found, words.first_that_passes([RIGHT[2]], found), None)
    with pytest.raises(write.BriefError, match="another week"):
        write.Brief(weeks.Place(1, 3, REAL_WEEK), found, None, None)


# ----------------------------------------------------------------------------------------
# The note for code, the files and the list of all briefs
# ----------------------------------------------------------------------------------------


def test_the_note_at_the_top_says_where_the_replay_stood_and_what_came_of_the_model(saved):
    brief = brief_of(saved, 2, [WRONG, WRONG], cycle=3)
    page = write.as_page(brief, saved)

    assert (
        write.note_in(page)
        == write.note_of(brief)
        == {
            "real_week": "2027-01-06",
            "cycle": 3,
            "position": 2,
            "week": "2020-07-08",
            "trial": False,
            "paragraph": write.NUMBERS_ONLY,
            "model": MODEL,
            "tries": 2,
            "kinds": [words.NOT_A_FIGURE, words.WORDING],
        }
    )
    assert json.loads(write.A_NOTE.search(page).group(1)) == write.note_of(brief)
    assert write.note_in(page_of(saved, 2))["model"] is None


@pytest.mark.parametrize(
    "text",
    [
        "# Weekly brief\n\nNo note.",
        "<!-- brief: {not json} -->",
        '<!-- brief: {"cycle": 1} -->',
        '<!-- brief: ["a", "list"] -->',
        '<!-- brief: {"real_week": "2027-01-06", "cycle": 1, "position": 2, "week": "2020-07-08", '
        '"trial": false, "paragraph": "by somebody", "model": null, "tries": 0} -->',
    ],
)
def test_a_page_without_a_whole_note_is_no_brief(text):
    with pytest.raises(write.BriefError):
        write.note_in(text)


def test_a_brief_is_kept_under_its_real_week_and_a_trial_brief_under_its_week_alone():
    place = weeks.Place(2, 13, REAL_WEEK)

    assert write.file_of(place) == Path("briefs/2027-01-06_week-from-2020-09-23.md")
    assert write.file_of(place, trial=True) == Path("briefs/trial/week-from-2020-09-23.md")
    assert write.INDEX == Path("briefs/README.md")


def written_into(root: Path, saved, position, real_week, texts=None, trial=False, cycle=1) -> None:
    found = figures.figures_of(position, saved)
    written = None if texts is None else words.first_that_passes(texts, found)
    brief = write.Brief(
        weeks.Place(cycle, position, real_week),
        found,
        written,
        None if texts is None else MODEL,
        trial,
    )
    file = root / write.file_of(brief.place, trial)
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(write.as_page(brief, saved), encoding="utf-8")


def test_the_list_of_all_briefs_is_written_from_the_notes_of_the_briefs(saved, tmp_path):
    written_into(tmp_path, saved, 13, date(2027, 1, 6), [RIGHT[13]])
    written_into(tmp_path, saved, 1, date(2027, 1, 13), [WRONG, RIGHT[1]], cycle=2)
    written_into(tmp_path, saved, 2, date(2027, 1, 20), [WRONG, WRONG], cycle=2)
    for position in (1, 2, 13):
        written_into(tmp_path, saved, position, date(2026, 12, 30), [RIGHT[position]], trial=True)
    (tmp_path / write.INDEX).write_text("An older list.", encoding="utf-8")

    index = write.index(tmp_path)

    assert index.startswith("# Weekly briefs\n")
    assert "Do not change it by hand." in index
    flat = " ".join(index.split())
    for part in (
        "**The briefs are a replay.**",
        "H&M has no part in it",
        "Nothing is sent to anybody: a brief is a page to read.",
        "every number in it has to be a figure of the brief",
        "2 of the 3 briefs of the weekly run so far carry a paragraph by the AI model.",
        "3 of the 3 briefs of the trial carry a paragraph by the AI model.",
    ):
        assert part in flat, part
    rows = [line for line in index.splitlines() if line.startswith("| [")]
    # The newest real week first, and then the trial in the order of the weeks of the data.
    assert rows == [
        "| [Week from 8 Jul 2020](2027-01-20_week-from-2020-07-08.md) | 20 Jan 2027 | "
        "round 2, week 2 of 13 | no: numbers only |",
        "| [Week from 1 Jul 2020](2027-01-13_week-from-2020-07-01.md) | 13 Jan 2027 | "
        "round 2, week 1 of 13 | yes, on the second try |",
        "| [Week from 23 Sep 2020](2027-01-06_week-from-2020-09-23.md) | 6 Jan 2027 | "
        "round 1, week 13 of 13 | yes |",
        "| [Week from 1 Jul 2020](trial/week-from-2020-07-01.md) | yes |",
        "| [Week from 8 Jul 2020](trial/week-from-2020-07-08.md) | yes |",
        "| [Week from 23 Sep 2020](trial/week-from-2020-09-23.md) | yes |",
    ]
    for link in re.findall(r"\]\(([^)]+)\)", index):
        if not link.startswith("../docs/"):
            assert (tmp_path / write.FOLDER / link).is_file(), link


def test_the_list_says_so_when_there_is_no_brief_yet(saved, tmp_path):
    empty = write.index(tmp_path)
    written_into(tmp_path, saved, 1, date(2027, 1, 6))
    one = write.index(tmp_path)

    assert "The weekly run has not written a brief yet." in empty
    assert "## The trial of all weeks in one go" not in empty
    assert (
        "0 of the 1 brief of the weekly run so far carry a paragraph by the AI model."
        in " ".join(one.split())
    )
    assert "no: numbers only" in one


def test_a_file_in_the_folder_that_is_no_brief_stops_the_list(saved, tmp_path):
    written_into(tmp_path, saved, 1, date(2027, 1, 6))
    (tmp_path / write.FOLDER / "notes.md").write_text("Not a brief.", encoding="utf-8")

    with pytest.raises(write.BriefError, match="no note"):
        write.index(tmp_path)
