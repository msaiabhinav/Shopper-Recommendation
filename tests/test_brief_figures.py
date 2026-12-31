"""The figures of a weekly brief (step 6.2), worked out a second time from the saved files.

The second calculation of this file reads the saved copies of the result tables as plain
text, with Python's csv reader, and shares no code with retail.brief.figures.
"""

from __future__ import annotations

import copy
import csv
from datetime import date
from pathlib import Path

import pytest

from retail.assistant import tables as tables_of_the_assistant
from retail.brief import figures, weeks
from retail.reports import discount_score, model_charts
from retail.reports.collect_answers import saved_answers

REPORTS = Path("reports")
PLACES = range(1, weeks.POSITIONS + 1)


@pytest.fixture(scope="module")
def saved():
    return figures.saved_tables()


def rows_of(folder: str, table: str) -> list[dict[str, str]]:
    with (REPORTS / folder / f"{table}.csv").open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def one(rows: list[dict[str, str]], **keys: str) -> dict[str, str]:
    found = [row for row in rows if all(row[name] == value for name, value in keys.items())]
    assert len(found) == 1
    return found[0]


def as_count(text: str) -> str:
    return f"{int(text):,}"


def as_share(text: str) -> str:
    return f"{100 * float(text):.1f}%"


# ----------------------------------------------------------------------------------------
# Which tables a brief reads
# ----------------------------------------------------------------------------------------


def test_a_brief_reads_tables_of_totals_that_the_assistant_may_read_too():
    listed = {table.name for _, table in tables_of_the_assistant.listed()}

    assert not set(figures.TABLES) & set(tables_of_the_assistant.NOT_FOR_THE_ASSISTANT)
    assert set(figures.TABLES) <= listed
    for name, table_set in figures.TABLES.items():
        assert name in {table.name for table in table_set.tables}


def test_the_saved_tables_are_the_ones_that_the_pages_read(saved):
    assert set(saved) == set(figures.TABLES)
    for name, table_set in figures.TABLES.items():
        tables, _ = saved_answers(table_set)
        assert saved[name] == tables[name]


def test_a_table_that_is_missing_stops_the_figures(saved):
    without = {name: rows for name, rows in saved.items() if name != "replay_weekly"}

    with pytest.raises(figures.FiguresError, match="replay_weekly"):
        figures.figures_of(2, without)


@pytest.mark.parametrize("position", [0, 14, -1])
def test_a_place_that_the_replay_does_not_have_is_refused(saved, position):
    with pytest.raises(figures.FiguresError, match="no place"):
        figures.figures_of(position, saved)


# ----------------------------------------------------------------------------------------
# Numbers as a brief writes them
# ----------------------------------------------------------------------------------------


def test_numbers_are_written_in_one_way():
    assert figures.count(85648) == "85,648"
    assert figures.count(0) == "0"
    assert figures.count(10) == "10"
    assert figures.count(None) == figures.NOT_SHOWN
    assert figures.share(0.30634690827573324) == "30.6%"
    assert figures.share(None) == figures.NOT_SHOWN
    assert figures.divided(1, 4) == 0.25
    assert figures.divided(None, 4) is None
    assert figures.divided(1, None) is None
    assert figures.divided(1, 0) is None
    assert figures.day(date(2020, 7, 1)) == "1 Jul 2020"
    assert figures.day(date(2020, 9, 23)) == "23 Sep 2020"


@pytest.mark.parametrize("number", range(1, 10))
def test_a_count_of_1_to_9_is_never_written(number):
    with pytest.raises(figures.FiguresError, match="1 to 9"):
        figures.count(number)


@pytest.mark.parametrize("number", [-1, True, 2.5, "12"])
def test_a_count_has_to_be_a_whole_number(number):
    with pytest.raises(figures.FiguresError):
        figures.count(number)


def test_a_day_can_be_written_in_several_ways_and_the_way_of_the_project_comes_first():
    ways = figures.day_in_other_words(date(2020, 7, 8))

    assert ways[0] == "8 Jul 2020"
    assert set(ways) == {
        "8 Jul 2020",
        "8 July 2020",
        "July 8, 2020",
        "Jul 8, 2020",
        "8 July",
        "8 Jul",
        "July 8",
        "Jul 8",
    }
    # In May the short month and the full month are one word, and no way stands twice.
    assert len(set(figures.day_in_other_words(date(2020, 5, 6)))) == 4


# ----------------------------------------------------------------------------------------
# The figures of the 13 briefs, worked out a second time
# ----------------------------------------------------------------------------------------


def the_rule_by_hand() -> str:
    judged = rows_of("model_comparison", "propensity_lift_weekly")
    found = {
        rule: sum(int(row[f"top_tenth_customers_who_bought_{rule}"]) for row in judged)
        for rule in ("most_often", "most_recent")
    }
    assert found["most_often"] != found["most_recent"]
    return max(found, key=found.get)


def test_the_simple_rule_is_the_one_that_step_2_2_named(saved):
    comparison, _ = saved_answers(figures.TABLES["propensity_lift_weekly"])

    assert (
        figures.rule_to_beat(saved) == model_charts.rule_to_beat(comparison) == the_rule_by_hand()
    )
    assert figures.NAME_OF_RULE == model_charts.NAME_OF_RULE
    assert figures.RULES == model_charts.RULES


def test_two_level_rules_give_the_first_one(saved):
    level = copy.deepcopy(dict(saved))
    for row in level["propensity_lift_weekly"]:
        row["top_tenth_customers_who_bought_most_recent"] = row[
            "top_tenth_customers_who_bought_most_often"
        ]

    assert figures.rule_to_beat(level) == figures.MOST_OFTEN


@pytest.mark.parametrize("position", PLACES)
def test_this_week_holds_what_the_saved_files_hold(saved, position):
    week = weeks.replay_weeks()[position - 1]
    this = figures.figures_of(position, saved).this_week
    written = {
        "customers": figures.count(this.customers),
        "top_tenth": figures.count(this.top_tenth),
        "with_a_yes": figures.count(this.with_a_yes),
        "share_with_a_yes": figures.share(this.share_with_a_yes),
        "notes": [
            (part.name, figures.count(part.customers), figures.share(part.share))
            for part in this.notes
        ],
    }

    if position == weeks.POSITIONS:
        totals = one(rows_of("final_list", "final_list_totals"), week_start=week.isoformat())
        notes = sorted(
            rows_of("final_list", "final_list_by_note"), key=lambda row: int(row["note_order"])
        )
        knowledge = sorted(
            rows_of("final_list", "final_list_by_knowledge"),
            key=lambda row: int(row["knowledge_order"]),
        )
        expected = {
            "customers": as_count(totals["customers"]),
            "top_tenth": as_count(totals["customers_in_top_tenth"]),
            "with_a_yes": as_count(totals["customers_with_a_yes"]),
            "share_with_a_yes": as_share(totals["share_with_a_yes"]),
            "notes": [
                (row["note"], as_count(row["customers"]), as_share(row["share_of_customers"]))
                for row in notes
            ],
        }
        assert this.on_the_final_list
        assert [
            (part.name, figures.count(part.customers), figures.share(part.share))
            for part in this.knowledge
        ] == [
            (
                row["how_much_we_know"],
                as_count(row["customers"]),
                as_share(row["share_of_customers"]),
            )
            for row in knowledge
        ]
    else:
        replay = one(rows_of("replay", "replay_weekly"), week_start=week.isoformat())
        score = one(rows_of("discount_score", "discount_score_weekly"), week_start=week.isoformat())
        notes = sorted(
            (
                row
                for row in rows_of("discount_score", "discount_score_by_note")
                if row["week_start"] == week.isoformat()
            ),
            key=lambda row: int(row["note_order"]),
        )
        expected = {
            "customers": as_count(replay["scored_customers"]),
            "top_tenth": as_count(replay["customers_in_top_tenth"]),
            "with_a_yes": as_count(score["yes_customers"]),
            "share_with_a_yes": as_share(score["share_of_scored_customers_with_a_yes"]),
            "notes": [
                (
                    row["note"],
                    as_count(row["customers"]),
                    as_share(row["share_of_scored_customers"]),
                )
                for row in notes
            ],
        }
        assert not this.on_the_final_list
        assert this.knowledge == ()

    assert this.week == week
    assert written == expected
    assert len(this.notes) == 4
    assert [part.name for part in this.notes] == list(discount_score.NOTES)


@pytest.mark.parametrize("position", PLACES)
def test_last_week_holds_what_the_saved_files_hold(saved, position):
    last = figures.figures_of(position, saved).last_week
    if position == 1:
        assert last is None
        return
    week = weeks.replay_weeks()[position - 2]
    rule = the_rule_by_hand()
    replay = one(rows_of("replay", "replay_weekly"), week_start=week.isoformat())
    score = one(rows_of("discount_score", "discount_score_weekly"), week_start=week.isoformat())
    lists = [
        one(
            rows_of("judged_lists", "judged_lists_weekly"),
            week_start=week.isoformat(),
            list_name=name,
        )
        for name in ("Ranked list", "Buy again", "Best-sellers")
    ]

    assert (last.week, last.rule) == (week, rule)
    assert figures.count(last.buyers) == as_count(replay["buying_customers"])
    assert figures.count(last.buyers_without_a_score) == as_count(
        replay["buying_customers_not_scored"]
    )
    assert figures.count(last.scored) == as_count(replay["scored_customers"])
    assert figures.count(last.top_tenth) == as_count(replay["customers_in_top_tenth"])
    assert figures.count(last.found_by_the_model) == as_count(
        replay["top_tenth_customers_who_bought_model"]
    )
    assert figures.count(last.found_by_the_rule) == as_count(
        replay[f"top_tenth_customers_who_bought_{rule}"]
    )
    assert figures.share(last.share_of_all_found_by_the_model) == as_share(
        replay["share_of_all_buyers_found_model"]
    )
    assert figures.share(last.share_of_all_found_by_the_rule) == as_share(
        replay[f"share_of_all_buyers_found_{rule}"]
    )
    assert figures.share(last.share_of_scored_found_by_the_model) == as_share(
        replay["share_of_scored_buyers_found_model"]
    )
    assert figures.share(last.share_of_scored_found_by_the_rule) == as_share(
        replay[f"share_of_scored_buyers_found_{rule}"]
    )
    assert [
        (part.name, figures.count(part.customers), figures.share(part.share)) for part in last.lists
    ] == [
        (
            row["list_name"],
            as_count(row["customers_with_a_hit"]),
            as_share(row["share_of_customers_with_a_hit"]),
        )
        for row in lists
    ]
    assert figures.count(last.with_a_yes) == as_count(score["yes_customers"])
    assert figures.count(last.yes_who_bought) == as_count(score["yes_customers_who_bought"])
    assert figures.share(last.share_of_yes_who_bought) == as_share(
        score["share_of_yes_customers_who_bought"]
    )
    assert figures.share(last.share_of_scored_who_bought) == as_share(
        score["share_of_scored_customers_who_bought"]
    )
    assert figures.share(last.yes_reduced_share) == as_share(score["yes_reduced_share"])
    assert figures.share(last.no_reduced_share) == as_share(score["no_reduced_share"])
    # The two pass lines of the week, from the two shares themselves.
    assert last.bought_anyway_holds == (
        float(score["share_of_yes_customers_who_bought"])
        < float(score["share_of_scored_customers_who_bought"])
    )
    assert last.reduced_share_later_holds == (
        float(score["yes_reduced_share"]) > float(score["no_reduced_share"])
    )
    # The brief has the scored customers of the replay, and the discount score has the same.
    assert replay["scored_customers"] == score["scored_customers"]


def test_the_pass_lines_of_the_single_weeks_are_those_of_step_3_3(saved):
    score, _ = saved_answers(figures.TABLES["discount_score_weekly"])
    check = discount_score.the_check(score)
    by_week = {
        figures.figures_of(position, saved).last_week.week: figures.figures_of(
            position, saved
        ).last_week
        for position in PLACES
        if position > 1
    }

    assert len(by_week) == discount_score.LIVE_WEEKS == 12
    assert (
        sum(last.bought_anyway_holds for last in by_week.values())
        == check.bought_anyway.weeks_that_hold
    )
    assert (
        sum(last.reduced_share_later_holds for last in by_week.values())
        == check.reduced_share_later.weeks_that_hold
    )
    # The weeks in which the second pass line does not hold, as the page of step 3.3 has them.
    assert sorted(week for week, last in by_week.items() if not last.reduced_share_later_holds) == [
        date(2020, 7, 8),
        date(2020, 8, 5),
        date(2020, 8, 12),
        date(2020, 9, 16),
    ]


# ----------------------------------------------------------------------------------------
# What the model may use, and what the brief sets side by side
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("position", PLACES)
def test_the_figures_for_the_model_are_the_figures_of_the_brief(saved, position):
    found = figures.figures_of(position, saved)
    this, last = found.this_week, found.last_week
    shown = {figure.key: figure.shown for figure in found.for_the_model}

    assert len(shown) == len(found.for_the_model)
    expected = {
        "this.customers": figures.count(this.customers),
        "this.top_tenth": figures.count(this.top_tenth),
        "this.with_a_yes": figures.count(this.with_a_yes),
        "this.share_with_a_yes": figures.share(this.share_with_a_yes),
    }
    if last is not None:
        expected |= {
            "last.buyers": figures.count(last.buyers),
            "last.share_found_by_the_model": figures.share(last.share_of_all_found_by_the_model),
            "last.share_found_by_the_rule": figures.share(last.share_of_all_found_by_the_rule),
            "last.share_of_yes_who_bought": figures.share(last.share_of_yes_who_bought),
            "last.share_of_scored_who_bought": figures.share(last.share_of_scored_who_bought),
            "last.yes_reduced_share": figures.share(last.yes_reduced_share),
            "last.no_reduced_share": figures.share(last.no_reduced_share),
        }
        expected |= {
            f"last.share_with_a_hit.{part.name}": figures.share(part.share) for part in last.lists
        }
    assert shown == expected
    for figure in found.for_the_model:
        assert figure.last_week == figure.key.startswith("last.")
        assert figure.is_a_share == figure.shown.endswith("%")
        assert figures.NOT_SHOWN not in figure.shown
        assert figure.words and all(figure.words)
        # A fact says in its own words what its figure needs a sentence to say, and it
        # says which of the two weeks it is about.
        for group in figure.words:
            assert any(word in figure.fact.lower() for word in group), (figure.key, group)
        assert ("last week" in figure.fact.lower()) == figure.last_week
        assert ("this week" in figure.fact.lower()) != figure.last_week
        assert figure.fact.count(figure.shown) == 1
        assert figure.fact[0].isupper() and figure.fact.endswith(".")


@pytest.mark.parametrize("position", PLACES)
def test_a_comparison_says_what_the_figures_say(saved, position):
    found = figures.figures_of(position, saved)
    last = found.last_week
    by_key = {one.key: one for one in found.comparisons}
    if last is None:
        assert not by_key
        return
    hits = {part.name: part.customers for part in last.lists}
    expected = {
        "model_and_rule": (last.found_by_the_model, last.found_by_the_rule),
        "lists.Ranked list.Buy again": (hits["Ranked list"], hits["Buy again"]),
        "lists.Buy again.Best-sellers": (hits["Buy again"], hits["Best-sellers"]),
        "lists.Ranked list.Best-sellers": (hits["Ranked list"], hits["Best-sellers"]),
        "yes_and_all_who_bought": (last.share_of_yes_who_bought, last.share_of_scored_who_bought),
        "yes_and_no_reduced": (last.yes_reduced_share, last.no_reduced_share),
    }

    assert set(by_key) == set(expected)
    for key, (first, second) in expected.items():
        comparison = by_key[key]
        assert comparison.ahead == (
            figures.FIRST if first > second else figures.SECOND if second > first else figures.LEVEL
        )
        assert comparison.first != comparison.second
        words = {
            figures.FIRST: ("More", "more", "larger"),
            figures.SECOND: ("Fewer", "fewer", "smaller"),
            figures.LEVEL: ("As many", "as many", "equal"),
        }[comparison.ahead]
        assert any(word in comparison.sentence for word in words)
        assert not any(character.isdigit() for character in comparison.sentence)
    # What steps 2.3 and 4.3 found for every live week, and step 3.3 for its first pass line.
    assert by_key["model_and_rule"].ahead == figures.FIRST
    assert by_key["lists.Ranked list.Buy again"].ahead == figures.FIRST
    assert by_key["lists.Buy again.Best-sellers"].ahead == figures.FIRST
    assert by_key["yes_and_all_who_bought"].ahead == figures.SECOND


def test_which_of_two_numbers_is_ahead():
    assert figures.ahead(2, 1) == figures.FIRST
    assert figures.ahead(1, 2) == figures.SECOND
    assert figures.ahead(1.5, 1.5) == figures.LEVEL


# ----------------------------------------------------------------------------------------
# Tables that do not fit together, and cells that a result table leaves empty
# ----------------------------------------------------------------------------------------


def changed(saved, table: str, week: date, **cells: object):
    """A copy of the saved tables with other cells in the rows of one week of one table."""
    tables = copy.deepcopy(dict(saved))
    rows = [row for row in tables[table] if row["week_start"] == week]
    assert rows
    for row in rows:
        row.update(cells)
    return tables


FIRST_WEEK = date(2020, 7, 1)


def test_the_replay_and_the_discount_score_have_to_count_the_same_customers(saved):
    tables = changed(saved, "discount_score_weekly", FIRST_WEEK, scored_customers=5)

    with pytest.raises(figures.FiguresError, match="other customers"):
        figures.figures_of(1, tables)


def test_the_replay_and_the_lists_have_to_count_the_same_buyers(saved):
    tables = changed(saved, "judged_lists_weekly", FIRST_WEEK, buying_customers=5)

    with pytest.raises(figures.FiguresError, match="other buyers"):
        figures.figures_of(2, tables)


def test_a_week_without_its_three_lists_stops_the_figures(saved):
    tables = copy.deepcopy(dict(saved))
    tables["judged_lists_weekly"] = [
        row
        for row in tables["judged_lists_weekly"]
        if (row["week_start"], row["list_name"]) != (FIRST_WEEK, "Buy again")
    ]

    with pytest.raises(figures.FiguresError, match="three lists"):
        figures.figures_of(2, tables)


def test_a_week_that_stands_twice_in_a_table_stops_the_figures(saved):
    tables = copy.deepcopy(dict(saved))
    tables["replay_weekly"].append(dict(tables["replay_weekly"][0]))

    with pytest.raises(figures.FiguresError, match="2 rows"):
        figures.figures_of(1, tables)


@pytest.mark.parametrize("column", ["bought_anyway_holds", "reduced_share_later_holds"])
def test_a_pass_line_that_the_table_tells_otherwise_stops_the_figures(saved, column):
    row = next(row for row in saved["discount_score_weekly"] if row["week_start"] == FIRST_WEEK)
    tables = changed(saved, "discount_score_weekly", FIRST_WEEK, **{column: not row[column]})

    with pytest.raises(figures.FiguresError, match="do not agree"):
        figures.figures_of(2, tables)


def test_a_cell_of_the_wrong_kind_stops_the_figures(saved):
    for cells in ({"scored_customers": "many"}, {"scored_customers": True}):
        with pytest.raises(figures.FiguresError, match="whole number"):
            figures.figures_of(1, changed(saved, "replay_weekly", FIRST_WEEK, **cells))
    with pytest.raises(figures.FiguresError, match="no number"):
        figures.figures_of(
            2, changed(saved, "replay_weekly", FIRST_WEEK, share_of_all_buyers_found_model="a lot")
        )


def test_a_week_whose_customers_with_a_yes_are_not_shown_has_no_figures_about_them(saved):
    """The rule on small groups leaves such cells empty. The brief then says nothing of them."""
    hidden = {
        "yes_customers": None,
        "share_of_scored_customers_with_a_yes": None,
        "yes_customers_who_bought": None,
        "share_of_yes_customers_who_bought": None,
        "yes_pieces": None,
        "yes_reduced_pieces": None,
        "yes_reduced_share": None,
        "no_pieces": None,
        "no_reduced_pieces": None,
        "no_reduced_share": None,
        "bought_anyway_holds": None,
        "reduced_share_later_holds": None,
    }
    tables = changed(saved, "discount_score_weekly", FIRST_WEEK, **hidden)

    first = figures.figures_of(1, tables)
    second = figures.figures_of(2, tables)

    assert first.this_week.with_a_yes is None
    assert [figure.key for figure in first.for_the_model] == ["this.customers", "this.top_tenth"]
    last = second.last_week
    assert (last.with_a_yes, last.yes_who_bought, last.share_of_yes_who_bought) == (
        None,
        None,
        None,
    )
    assert (last.bought_anyway_holds, last.reduced_share_later_holds) == (None, None)
    keys = {figure.key for figure in second.for_the_model}
    assert not {key for key in keys if "yes" in key and key.startswith("last.")}
    assert "last.no_reduced_share" not in keys
    assert {one.key for one in second.comparisons} == {
        "model_and_rule",
        "lists.Ranked list.Buy again",
        "lists.Buy again.Best-sellers",
        "lists.Ranked list.Best-sellers",
    }


def test_a_list_whose_hits_are_not_shown_is_set_against_no_other_list(saved):
    tables = copy.deepcopy(dict(saved))
    for row in tables["judged_lists_weekly"]:
        if (row["week_start"], row["list_name"]) == (FIRST_WEEK, "Best-sellers"):
            row["customers_with_a_hit"] = None
            row["share_of_customers_with_a_hit"] = None

    found = figures.figures_of(2, tables)

    assert "last.share_with_a_hit.Best-sellers" not in {
        figure.key for figure in found.for_the_model
    }
    assert {one.key for one in found.comparisons if one.key.startswith("lists.")} == {
        "lists.Ranked list.Buy again"
    }


def test_two_shares_that_speak_against_their_pass_line_stop_the_figures(saved):
    row = next(row for row in saved["discount_score_weekly"] if row["week_start"] == FIRST_WEEK)
    # The shares say that the customers with a yes bought more often, and the pass line of
    # the week still says that it holds: the check of step 3.3 reads the counts.
    tables = changed(
        saved,
        "discount_score_weekly",
        FIRST_WEEK,
        share_of_yes_customers_who_bought=row["share_of_scored_customers_who_bought"] + 0.1,
    )

    with pytest.raises(figures.FiguresError, match="first pass line"):
        figures.figures_of(2, tables)
