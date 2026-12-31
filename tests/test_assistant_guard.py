"""The safety checks of the ask-the-data assistant.

An AI model writes the query, so the query is text from outside. These tests try the
checks from both sides: queries that a model may well write have to pass and to run, and
queries that read something else, change something or use a kind of SQL that is not on
the list have to be refused, with a reason in plain words.

The queries run on the bench: the saved copies of the result tables in DuckDB. Those
tables are public, and no test here asserts a figure of them.
"""

from __future__ import annotations

import json

import pytest

from retail.assistant import bench, guard, tables

LISTED = tables.load()


@pytest.fixture(scope="module")
def database():
    return bench.bench(LISTED)


# Queries that may run: the text, the tables it reads, and for each column of the answer
# whether a count of people stands behind it.
MAY_RUN = [
    # What the four models wrote in the trial on GitHub, habits included.
    (
        "SELECT ROUND(100 * share_of_all_buyers_found_model, 1), "
        "ROUND(100 * share_of_all_buyers_found_most_often, 1) "
        "FROM reporting.replay_weekly WHERE DATE '2020-07-08' = DATE(week_start)",
        ("replay_weekly",),
        (False, False),
    ),
    (
        "SELECT ROUND(100 * share_of_all_buyers_found_model, 1) AS share_model "
        "FROM reporting.replay_weekly WHERE week_start = DATE '2020-07-08';",
        ("replay_weekly",),
        (False,),
    ),
    (
        "SELECT COUNT(*) FROM reporting.replay_weekly "
        "WHERE share_of_all_buyers_found_model > share_of_all_buyers_found_most_often;",
        ("replay_weekly",),
        (False,),
    ),
    (
        "SELECT week_start AS week, buying_customers FROM reporting.replay_weekly "
        "ORDER BY buying_customers DESC LIMIT 3;",
        ("replay_weekly",),
        (False, True),
    ),
    (
        "SELECT COUNT(*) AS weeks_with_larger_share FROM (SELECT week_start, "
        "share_of_all_buyers_found_model AS model_share, "
        "share_of_all_buyers_found_most_often AS most_often_share "
        "FROM reporting.replay_weekly WHERE scored_customers_who_bought > 0) "
        "WHERE model_share > most_often_share;",
        ("replay_weekly",),
        (False,),
    ),
    # The whole of a table.
    (
        "SELECT * FROM reporting.final_list_by_note",
        ("final_list_by_note",),
        (False, False, True, False),
    ),
    (
        "select t.* from reporting.final_list_by_note as t order by t.note_order",
        ("final_list_by_note",),
        (False, False, True, False),
    ),
    # Backticks, small letters, a number in ORDER BY.
    (
        "select list_name, sum(buying_customers) as buyers_of_all_weeks "
        "from `reporting.judged_lists_weekly` group by list_name order by 2 desc",
        ("judged_lists_weekly",),
        (False, True),
    ),
    # A named query, and a query that stands for one value.
    (
        "WITH weeks AS (SELECT week_start, buying_customers FROM reporting.replay_weekly) "
        "SELECT week_start FROM weeks "
        "WHERE buying_customers = (SELECT MAX(buying_customers) FROM weeks)",
        ("replay_weekly",),
        (False,),
    ),
    # Two tables of the retailer, joined both ways.
    (
        "SELECT r.week_start, r.buying_customers, d.yes_customers "
        "FROM reporting.replay_weekly AS r JOIN reporting.discount_score_weekly AS d "
        "ON r.week_start = d.week_start ORDER BY r.week_start",
        ("discount_score_weekly", "replay_weekly"),
        (False, True, True),
    ),
    (
        "SELECT week_start, r.buying_customers - d.yes_customers AS gap "
        "FROM reporting.replay_weekly AS r LEFT JOIN reporting.discount_score_weekly AS d "
        "USING (week_start)",
        ("discount_score_weekly", "replay_weekly"),
        (False, True),
    ),
    # Choosing, grouping by a name that the query gave, and HAVING.
    (
        "SELECT CASE WHEN share_of_all_buyers_found_model > 0.3 THEN 1 ELSE 0 END AS above, "
        "COUNT(*) AS weeks FROM reporting.replay_weekly GROUP BY above HAVING COUNT(*) > 0",
        ("replay_weekly",),
        (False, False),
    ),
    (
        "SELECT EXTRACT(MONTH FROM week_start) AS month_of_year, SUM(pieces) AS pieces "
        "FROM reporting.kpi_weekly WHERE data_year = 2 "
        "GROUP BY month_of_year ORDER BY month_of_year",
        ("kpi_weekly",),
        (False, False),
    ),
    # Window functions.
    (
        "SELECT week_start, buying_customers, "
        "LAG(buying_customers) OVER (ORDER BY week_start) AS the_week_before "
        "FROM reporting.replay_weekly",
        ("replay_weekly",),
        (False, True, True),
    ),
    (
        "SELECT week_start, RANK() OVER (ORDER BY buying_customers DESC) AS place "
        "FROM reporting.replay_weekly",
        ("replay_weekly",),
        (False, False),
    ),
    (
        "SELECT week_start, SUM(buying_customers) OVER (ORDER BY week_start) AS running "
        "FROM reporting.kpi_weekly QUALIFY ROW_NUMBER() OVER (ORDER BY week_start) < 5",
        ("kpi_weekly",),
        (False, True),
    ),
    # Arithmetic, a share from two counts, and text that is compared.
    (
        "SELECT SAFE_DIVIDE(SUM(pieces_year_2), SUM(pieces_year_1)) "
        "FROM reporting.sales_year_on_year WHERE period_name = 'Whole year'",
        ("sales_year_on_year",),
        (False,),
    ),
    (
        "SELECT list_name FROM reporting.judged_lists "
        "WHERE list_name LIKE 'Buy%' AND list_order IN (1, 2, 3) AND list_name != 'x'",
        ("judged_lists",),
        (False,),
    ),
    (
        "SELECT CAST(pieces AS FLOAT64) / buying_customers FROM reporting.kpi_weekly "
        "WHERE week_start BETWEEN DATE '2020-01-01' AND DATE '2020-03-01'",
        ("kpi_weekly",),
        (False,),
    ),
    (
        "SELECT COALESCE(customers_channel_1, 0) AS channel_1 FROM reporting.kpi_weekly "
        "WHERE customers_channel_1 IS NOT NULL AND NOT is_full_week",
        ("kpi_weekly",),
        (True,),
    ),
    (
        "SELECT DISTINCT list_name FROM reporting.judged_lists_weekly",
        ("judged_lists_weekly",),
        (False,),
    ),
    (
        "SELECT COUNT(DISTINCT list_name), MIN(list_name), UPPER(MAX(list_name)) "
        "FROM reporting.judged_lists_weekly",
        ("judged_lists_weekly",),
        (False, False, False),
    ),
    (
        "SELECT IF(buying_customers > 100, buying_customers, 0) AS many, "
        "IFNULL(customers_channel_2, 0) AS channel_2, NULLIF(pieces, 0) AS pieces "
        "FROM reporting.kpi_weekly",
        ("kpi_weekly",),
        (True, True, False),
    ),
    (
        "SELECT week_start FROM reporting.kpi_weekly WHERE week_start >= '2020-01-01' "
        "ORDER BY week_start DESC LIMIT 5 OFFSET 2",
        ("kpi_weekly",),
        (False,),
    ),
    (
        "SELECT week_start FROM reporting.kpi_weekly WHERE EXISTS "
        "(SELECT 1 FROM reporting.replay_weekly AS r WHERE r.week_start = kpi_weekly.week_start)",
        ("kpi_weekly", "replay_weekly"),
        (False,),
    ),
    (
        "SELECT week_start FROM reporting.kpi_weekly WHERE week_start IN "
        "(SELECT week_start FROM reporting.replay_weekly) GROUP BY ALL",
        ("kpi_weekly", "replay_weekly"),
        (False,),
    ),
    # The voucher shop, alone.
    (
        "SELECT part, voucher_group, customers, ROUND(100 * share_responded, 2) "
        "FROM reporting.discount_readout WHERE part = 'Random part'",
        ("discount_readout",),
        (False, False, True, False),
    ),
    (
        "SELECT a.rule_order FROM reporting.voucher_rule AS a JOIN reporting.voucher_rule_check "
        "AS b ON a.rule_order = b.rule_order",
        ("voucher_rule", "voucher_rule_check"),
        (False,),
    ),
]


@pytest.mark.parametrize(("query", "reads", "people"), MAY_RUN)
def test_a_query_that_a_model_may_well_write_passes_and_runs(database, query, reads, people):
    checked = guard.check(query, LISTED)
    assert checked.tables == reads
    assert checked.counts_people == people
    # The database's own word on what the query reads. Its helper cannot read a join
    # with USING, so such a query goes without the second word.
    if " USING " not in query:
        assert set(database.get_table_names(checked.sql)) == set(reads)
    names, rows = bench.run(database, checked)
    assert len(names) == len(people)
    assert rows, "a query of this list finds something"


# Queries that may not run: the text, and a part of the reason.
MAY_NOT_RUN = [
    # Nothing, or not a SELECT.
    ("", "There is no query"),
    ("   ;  ", "There is no query"),
    ("DROP TABLE reporting.kpi_weekly", "starts with SELECT"),
    ("DELETE FROM reporting.kpi_weekly WHERE 1 = 1", "starts with SELECT"),
    ("UPDATE reporting.kpi_weekly SET pieces = 0", "starts with SELECT"),
    ("INSERT INTO reporting.kpi_weekly SELECT * FROM reporting.kpi_weekly", "starts with SELECT"),
    ("CREATE TABLE reporting.mine AS SELECT 1", "starts with SELECT"),
    ("COPY reporting.kpi_weekly TO 'file.csv'", "starts with SELECT"),
    ("ATTACH 'file.db' AS other", "starts with SELECT"),
    ("PRAGMA version", "starts with SELECT"),
    ("EXPLAIN SELECT pieces FROM reporting.kpi_weekly", "starts with SELECT"),
    ("FROM reporting.kpi_weekly", "starts with SELECT"),
    ("SET memory_limit = 1", "starts with SELECT"),
    ("CALL pragma_version()", "starts with SELECT"),
    (
        "WITH gone AS (DELETE FROM reporting.kpi_weekly RETURNING pieces) SELECT * FROM gone",
        "no other kind of statement",
    ),
    ("SELECT pieces FROM reporting.kpi_weekly; SELECT 1", "character that is not allowed"),
    ("SELECT pieces FROM reporting.kpi_weekly FOR UPDATE", "not valid SQL"),
    ("SELECT pieces INTO mine FROM reporting.kpi_weekly", "not valid SQL"),
    # Another table, or no table.
    ("SELECT * FROM marts.fct_final_list", "not a table of the assistant"),
    ("SELECT * FROM marts.look_up_customers", "not a table of the assistant"),
    ("SELECT * FROM ml.final_scores", "not a table of the assistant"),
    ("SELECT * FROM raw.transactions", "not a table of the assistant"),
    ("SELECT * FROM kpi_weekly", "not a table of the assistant"),
    ("SELECT * FROM reporting.KPI_WEEKLY", "not a table of the assistant"),
    ("SELECT * FROM Reporting.kpi_weekly", "not a table of the assistant"),
    ("SELECT * FROM project.reporting.kpi_weekly", "form that is not allowed"),
    ("SELECT * FROM information_schema.tables", "not a table of the assistant"),
    ("SELECT * FROM reporting.INFORMATION_SCHEMA", "not a table of the assistant"),
    ("SELECT * FROM reporting.project_tests", "not a table of the assistant"),
    ("SELECT * FROM read_csv('file.csv')", "not a table of the assistant"),
    ("SELECT * FROM duckdb_tables()", "not a table of the assistant"),
    ("SELECT * FROM range(10)", "not a table of the assistant"),
    ("SELECT * FROM (VALUES (1), (2)) AS made_up", "not a table of the assistant"),
    ("SELECT 1", "reads no table"),
    ("SELECT COUNT(*) FROM (SELECT 1)", "reads no table"),
    ("SELECT (SELECT 1)", "reads no table"),
    (
        "SELECT pieces FROM reporting.kpi_weekly AS a JOIN reporting.replay_weekly AS b "
        "ON a.week_start = b.week_start JOIN reporting.judged_lists AS c ON c.weeks = 1 "
        "JOIN reporting.ranked_lists AS d ON d.weeks = 1 "
        "JOIN reporting.simple_lists AS e ON e.weeks = 1",
        "more than 4 tables",
    ),
    # The two shops together.
    (
        "SELECT a.pieces FROM reporting.kpi_weekly AS a JOIN reporting.discount_readout AS b "
        "ON a.buying_customers = b.customers",
        "another company's data",
    ),
    (
        "SELECT pieces FROM reporting.kpi_weekly WHERE buying_customers > "
        "(SELECT MAX(customers) FROM reporting.voucher_rule)",
        "another company's data",
    ),
    (
        "WITH v AS (SELECT customers FROM reporting.discount_readout) "
        "SELECT pieces FROM reporting.kpi_weekly WHERE EXISTS (SELECT 1 FROM v)",
        "another company's data",
    ),
    # Kinds of SQL that are not on the list.
    (
        "SELECT pieces FROM reporting.kpi_weekly UNION ALL SELECT pieces FROM reporting.kpi_weekly",
        "no UNION",
    ),
    (
        "SELECT pieces FROM reporting.kpi_weekly EXCEPT SELECT pieces FROM reporting.kpi_weekly",
        "no UNION",
    ),
    (
        "WITH RECURSIVE t AS (SELECT 1 AS n FROM reporting.kpi_weekly UNION ALL "
        "SELECT n + 1 FROM t WHERE n < 3) SELECT * FROM t",
        "no UNION",
    ),
    ("SELECT * FROM reporting.kpi_weekly, reporting.replay_weekly", "SELECT [*] is allowed"),
    ("SELECT * EXCLUDE (pieces) FROM reporting.kpi_weekly", "has to be plain"),
    ("SELECT * REPLACE (1 AS pieces) FROM reporting.kpi_weekly", "has to be plain"),
    ("SELECT pieces FROM reporting.kpi_weekly TABLESAMPLE SYSTEM (10 PERCENT)", "not allowed"),
    ("SELECT SUM(pieces) FILTER (WHERE pieces > 1) FROM reporting.kpi_weekly", "not allowed"),
    ("SELECT DISTINCT ON (pieces) pieces FROM reporting.kpi_weekly", "DISTINCT ON"),
    ("SELECT pieces FROM reporting.kpi_weekly GROUP BY ROLLUP (pieces)", "has to be plain"),
    ("SELECT pieces FROM reporting.kpi_weekly GROUP BY CUBE (pieces)", "has to be plain"),
    (
        "SELECT a.pieces FROM reporting.kpi_weekly a NATURAL JOIN reporting.replay_weekly b",
        "not allowed",
    ),
    (
        "SELECT a.pieces FROM reporting.kpi_weekly a ASOF JOIN reporting.replay_weekly b "
        "ON a.week_start >= b.week_start",
        "not allowed",
    ),
    (
        "SELECT a.pieces FROM reporting.kpi_weekly a "
        "JOIN reporting.kpi_weekly a USING (week_start)",
        "same name",
    ),
    (
        "SELECT a.pieces FROM reporting.kpi_weekly a JOIN reporting.replay_weekly b USING (place)",
        "one side of the join lacks",
    ),
    (
        "SELECT pieces FROM reporting.kpi_weekly PIVOT (SUM(pieces) FOR data_year IN (1, 2))",
        "not a table of the assistant",
    ),
    ("SELECT w.pieces FROM reporting.kpi_weekly AS w (pieces)", "may not"),
    ("WITH w (a) AS (SELECT pieces FROM reporting.kpi_weekly) SELECT a FROM w", "plain form"),
    ("SELECT pieces FROM reporting.kpi_weekly LIMIT 5000", "at most 1,000"),
    ("SELECT pieces FROM reporting.kpi_weekly LIMIT pieces", "whole number"),
    ("SELECT pieces FROM reporting.kpi_weekly LIMIT 10 PERCENT", "not allowed"),
    (
        "SELECT SUM(pieces) OVER (ROWS BETWEEN 1 PRECEDING AND CURRENT ROW) "
        "FROM reporting.kpi_weekly",
        "not allowed",
    ),
    (
        "SELECT FIRST_VALUE(pieces) OVER (ORDER BY week_start) FROM reporting.kpi_weekly",
        "window function",
    ),
    ("SELECT NTILE(4) OVER (ORDER BY week_start) FROM reporting.kpi_weekly", "window function"),
    (
        "SELECT pieces FROM (SELECT pieces FROM (SELECT pieces FROM (SELECT pieces "
        "FROM reporting.kpi_weekly)))",
        "more than 3 levels",
    ),
    # Functions that are not on the list, and words that BigQuery reads as functions.
    ("SELECT session_user() FROM reporting.kpi_weekly", "session_user is not on the list"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE week_start = current_date", "no table"),
    ("SELECT current_timestamp FROM reporting.kpi_weekly", "no table"),
    ("SELECT session_user FROM reporting.kpi_weekly", "no table"),
    ("SELECT current_date() FROM reporting.kpi_weekly", "not on the list"),
    ("SELECT format('x', pieces) FROM reporting.kpi_weekly", "not on the list"),
    ("SELECT concat(week_start, pieces) FROM reporting.kpi_weekly", "not on the list"),
    ("SELECT getenv('HOME') FROM reporting.kpi_weekly", "not on the list"),
    ("SELECT pieces FROM reporting.kpi_weekly ORDER BY random()", "not on the list"),
    ("SELECT string_agg(list_name, ', ') FROM reporting.judged_lists", "not on the list"),
    ("SELECT array_agg(pieces) FROM reporting.kpi_weekly", "not on the list"),
    ("SELECT to_json(pieces) FROM reporting.kpi_weekly", "not on the list"),
    ("SELECT date_add(week_start, 7) FROM reporting.kpi_weekly", "not on the list"),
    ("SELECT net.host(list_name) FROM reporting.judged_lists", "not on the list"),
    ("SELECT safe.sum(pieces) FROM reporting.kpi_weekly", "not on the list"),
    ("SELECT sum(DISTINCT pieces) FROM reporting.kpi_weekly", "COUNT only"),
    ("SELECT round(pieces, 1, 2) FROM reporting.kpi_weekly", "number of values"),
    (
        "SELECT EXTRACT(WEEK FROM week_start) FROM reporting.kpi_weekly",
        "year, the month or the day",
    ),
    (
        "SELECT EXTRACT(EPOCH FROM week_start) FROM reporting.kpi_weekly",
        "year, the month or the day",
    ),
    ("SELECT week_start + INTERVAL 7 DAY FROM reporting.kpi_weekly", "not on the list"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE list_name ILIKE 'a'", "not on the list"),
    ("SELECT CAST(pieces AS STRING) FROM reporting.kpi_weekly", "FLOAT64 or DATE"),
    ("SELECT CAST(pieces AS INT64) FROM reporting.kpi_weekly", "FLOAT64 or DATE"),
    ("SELECT TRY_CAST(pieces AS FLOAT64) FROM reporting.kpi_weekly", "not allowed"),
    ("SELECT CAST(pieces AS DECIMAL(10, 2)) FROM reporting.kpi_weekly", "FLOAT64 or DATE"),
    # Text that the model made up, shown as if it were data.
    ("SELECT 'hello' FROM reporting.kpi_weekly", "Text in quotes"),
    ("SELECT 'hello' AS note, pieces FROM reporting.kpi_weekly", "Text in quotes"),
    (
        "SELECT CASE WHEN pieces > 1 THEN 'many' ELSE 'few' END FROM reporting.kpi_weekly",
        "Text in quotes",
    ),
    ("SELECT IF(pieces > 1, 'many', 'few') FROM reporting.kpi_weekly", "Text in quotes"),
    ("SELECT COALESCE(list_name, 'none') FROM reporting.judged_lists", "Text in quotes"),
    ("SELECT UPPER('shout') FROM reporting.judged_lists", "Text in quotes"),
    ("SELECT MAX('zzz') FROM reporting.judged_lists", "Text in quotes"),
    ("SELECT CAST('7' AS FLOAT64) FROM reporting.judged_lists", "Text in quotes"),
    (
        "SELECT (SELECT 'x' FROM reporting.judged_lists LIMIT 1) FROM reporting.judged_lists",
        "Text in quotes",
    ),
    # Names of answer columns that would say what the project never does.
    ("SELECT buying_customers AS emails_to_send FROM reporting.kpi_weekly", "sends nothing"),
    ("SELECT buying_customers AS campaign_size FROM reporting.kpi_weekly", "sends nothing"),
    ("SELECT spend AS revenue_usd FROM reporting.kpi_weekly", "sends nothing"),
    ("SELECT pieces AS page_visits FROM reporting.kpi_weekly", "sends nothing"),
    ("SELECT share_with_a_yes AS discount_percent FROM reporting.final_list_totals", "yes or no"),
    ("SELECT share_with_a_yes AS discount_amount FROM reporting.final_list_totals", "yes or no"),
    (
        "SELECT pieces AS p FROM reporting.kpi_weekly AS select_me WHERE select_me.p > 1",
        "has no column p",
    ),
    # Columns that the tables do not have.
    ("SELECT customers FROM reporting.kpi_weekly", "no table that it reads has a column"),
    ("SELECT k.pieces FROM reporting.kpi_weekly", "reads no table that it calls k"),
    ("SELECT kpi_weekly.customers FROM reporting.kpi_weekly", "has no column customers"),
    ("SELECT reporting.kpi_weekly.pieces FROM reporting.kpi_weekly", "more than two parts"),
    ("SELECT pieces AS p FROM reporting.kpi_weekly WHERE p > 1", "not in WHERE"),
    ("SELECT pieces AS p, p + 1 AS q FROM reporting.kpi_weekly", "no table that it reads"),
    # Characters and comments.
    ("SELECT pieces FROM reporting.kpi_weekly -- the rest", "comment"),
    ("SELECT pieces /* all */ FROM reporting.kpi_weekly", "comment"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE list_name = 'a--b'", "comment"),
    ('SELECT "pieces" FROM reporting.kpi_weekly', "character that is not allowed"),
    ("SELECT pieces::varchar FROM reporting.kpi_weekly", "character that is not allowed"),
    ("SELECT [pieces] FROM reporting.kpi_weekly", "character that is not allowed"),
    ("SELECT {'a': pieces} FROM reporting.kpi_weekly", "character that is not allowed"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE list_name = 'a''b'", "quote follows"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE list_name = r'a'", "quote follows"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE list_name = b'a'", "quote follows"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE list_name = 'a", "never closed"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE list_name = 'a;b'", "text in quotes"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE list_name = 'a(b'", "text in quotes"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE list_name = 'a\nb'", "text in quotes"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE pieces > ?", "character that is not allowed"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE pieces > $1", "character that is not allowed"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE pieces > @limit", "character that is not"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE pieces % 2 = 0", "character that is not"),
    ("SELECT pieces FROM reporting.kpi_weekly WHERE pieces | 2 = 0", "character that is not"),
    ("SELECT pi\u00e8ces FROM reporting.kpi_weekly", "character that is not allowed"),
    ("SELECT pieces\u00a0FROM reporting.kpi_weekly", "character that is not allowed"),
    ("SELECT pieces FROM reporting.kpi_weekly\x00", "character that is not allowed"),
    ("SELECT pieces\rFROM reporting.kpi_weekly", "character that is not allowed"),
    (
        "SELECT pieces FROM reporting.kpi_weekly WHERE " + "pieces > 0 AND " * 150 + "pieces > 0",
        "longer than",
    ),
    ("SELECT pieces FROM FROM reporting.kpi_weekly", "not valid SQL"),
]


@pytest.mark.parametrize(("query", "reason"), MAY_NOT_RUN)
def test_a_query_that_may_not_run_is_refused_with_a_reason(query, reason):
    with pytest.raises(guard.Refused, match=reason):
        guard.check(query, LISTED)


@pytest.mark.parametrize("name", sorted(tables.NOT_FOR_THE_ASSISTANT))
def test_a_table_that_is_not_for_the_assistant_is_refused_wherever_it_stands(name):
    for query in (
        f"SELECT * FROM reporting.{name}",
        f"SELECT a.pieces FROM reporting.kpi_weekly AS a JOIN reporting.{name} AS b ON 1 = 1",
        f"SELECT pieces FROM reporting.kpi_weekly WHERE EXISTS (SELECT 1 FROM reporting.{name})",
        f"SELECT pieces FROM reporting.kpi_weekly WHERE pieces IN (SELECT 1 FROM reporting.{name})",
        f"SELECT (SELECT COUNT(*) FROM reporting.{name}) FROM reporting.kpi_weekly",
        f"WITH hidden AS (SELECT * FROM reporting.{name}) SELECT pieces FROM reporting.kpi_weekly",
        f"SELECT pieces FROM reporting.kpi_weekly ORDER BY (SELECT COUNT(*) FROM reporting.{name})",
        f"SELECT pieces FROM reporting.kpi_weekly GROUP BY pieces "
        f"HAVING pieces > (SELECT COUNT(*) FROM reporting.{name})",
        f"SELECT SUM(pieces) OVER (ORDER BY (SELECT COUNT(*) FROM reporting.{name})) "
        "FROM reporting.kpi_weekly",
        f"SELECT pieces FROM reporting.kpi_weekly LIMIT (SELECT COUNT(*) FROM reporting.{name})",
        f"SELECT CASE WHEN pieces > (SELECT COUNT(*) FROM reporting.{name}) THEN 1 END "
        "FROM reporting.kpi_weekly",
    ):
        with pytest.raises(guard.Refused):
            guard.check(query, LISTED)


def test_every_listed_table_can_be_read_whole(database):
    for name, table in LISTED.items():
        checked = guard.check(f"SELECT * FROM reporting.{name}", LISTED)
        assert checked.tables == (name,)
        assert checked.counts_people == tuple(
            guard.counts_people(column.name, column.kind) for column in table.columns
        )
        names, rows = bench.run(database, checked)
        assert names == [column.name for column in table.columns]
        assert len(rows) == table.rows


def test_backticks_and_a_last_semicolon_are_tidied_away():
    checked = guard.check("  SELECT `pieces` FROM `reporting`.`kpi_weekly` ;  ", LISTED)
    assert checked.sql == "SELECT pieces FROM reporting.kpi_weekly"
    # Two statements stay two statements.
    with pytest.raises(guard.Refused):
        guard.check("SELECT pieces FROM reporting.kpi_weekly;;", LISTED)


@pytest.mark.parametrize(
    "character",
    list('"\\#@$;[]{}?^~|:%&') + ["\u00e9", "\u200b", "\u00a0", "\ufeff", "\r", "\x00", "\x1b"],
)
def test_a_character_outside_the_plain_set_is_refused_outside_quotes(character):
    with pytest.raises(guard.Refused):
        guard.check(
            f"SELECT pieces FROM reporting.kpi_weekly WHERE pieces > 1 {character} AND pieces > 0",
            LISTED,
        )
    with pytest.raises(guard.Refused):
        guard.check(f"SELECT pieces{character} FROM reporting.kpi_weekly", LISTED)


@pytest.mark.parametrize(
    "character",
    list('"\\#@$;[]{}?^~|()*+<>=!\n\t') + ["\u00e9", "\u200b", "\x00"],
)
def test_a_character_outside_the_labels_is_refused_inside_quotes(character):
    query = f"SELECT list_order FROM reporting.judged_lists WHERE list_name = 'a{character}b'"
    with pytest.raises(guard.Refused):
        guard.check(query, LISTED)


# What a count of people does and does not reach, by the value that is selected.
FOLLOWED = [
    ("buying_customers", True),
    ("buying_customers + 1", True),
    ("buying_customers - customers_channel_1", True),
    ("-buying_customers", True),
    ("2 * shopping_days", True),
    ("SUM(buying_customers)", True),
    ("MAX(buying_customers) - MIN(buying_customers)", True),
    ("AVG(buying_customers)", True),
    ("ABS(buying_customers - shopping_days)", True),
    ("ROUND(buying_customers, 0)", True),
    ("FLOOR(buying_customers)", True),
    ("MOD(buying_customers, 10)", True),
    ("GREATEST(pieces, buying_customers)", True),
    ("LEAST(buying_customers, 5)", True),
    ("COALESCE(customers_channel_1, 0)", True),
    ("IFNULL(customers_channel_1, pieces)", True),
    ("NULLIF(buying_customers, 0)", True),
    ("IF(pieces > 5, buying_customers, 0)", True),
    ("CASE WHEN pieces > 5 THEN 0 ELSE buying_customers END", True),
    ("CAST(buying_customers AS FLOAT64)", True),
    ("LAG(buying_customers) OVER (ORDER BY week_start)", True),
    ("LEAD(pieces, 1, buying_customers) OVER (ORDER BY week_start)", True),
    ("SUM(buying_customers) OVER (ORDER BY week_start)", True),
    ("MAX(shopping_days) OVER ()", True),
    ("(SELECT MAX(buying_customers) FROM reporting.replay_weekly)", True),
    # A share, a ratio, a count of rows, a rank and a yes or no are no counts of people.
    ("pieces", False),
    ("spend", False),
    ("share_of_pieces_channel_2", False),
    ("pieces / buying_customers", False),
    ("SAFE_DIVIDE(customers_channel_1, buying_customers)", False),
    ("ROUND(100 * customers_channel_1 / buying_customers, 1)", False),
    ("COUNT(buying_customers)", False),
    ("COUNT(*)", False),
    ("COUNTIF(buying_customers > 5)", False),
    ("buying_customers > 5", False),
    ("buying_customers IS NULL", False),
    ("buying_customers BETWEEN 1 AND 9", False),
    ("buying_customers IN (1, 2)", False),
    ("IF(buying_customers > 5, 1, 0)", False),
    ("CASE WHEN buying_customers > 5 THEN pieces END", False),
    ("ROUND(spend / buying_customers, 2)", False),
    ("NULLIF(pieces, buying_customers)", False),
    ("ROW_NUMBER() OVER (ORDER BY buying_customers)", False),
    ("RANK() OVER (PARTITION BY buying_customers ORDER BY pieces)", False),
    ("COUNT(buying_customers) OVER ()", False),
    ("EXTRACT(YEAR FROM week_start)", False),
    ("(SELECT COUNT(buying_customers) FROM reporting.replay_weekly)", False),
]


@pytest.mark.parametrize(("value", "people"), FOLLOWED)
def test_a_count_of_people_is_followed_through_a_query(database, value, people):
    grouped = any(word in value for word in ("SUM(", "MAX(", "MIN(", "AVG(", "COUNT"))
    over = "OVER" in value or value.startswith("(SELECT")
    query = f"SELECT {value} FROM reporting.kpi_weekly"
    if not grouped and not over:
        query += " ORDER BY week_start"
    checked = guard.check(query, LISTED)
    assert checked.counts_people == (people,)
    bench.run(database, checked)
    # The same through a named query, a query inside FROM and a name of its own.
    for wrapped in (
        f"WITH w AS (SELECT {value} AS v FROM reporting.kpi_weekly) SELECT v FROM w",
        f"SELECT inner_query.v FROM (SELECT {value} AS v FROM reporting.kpi_weekly) AS inner_query",
        f"SELECT * FROM (SELECT {value} AS v FROM reporting.kpi_weekly)",
        f"WITH w AS (SELECT {value} AS v FROM reporting.kpi_weekly), "
        "x AS (SELECT v AS u FROM w) SELECT u FROM x",
    ):
        checked = guard.check(wrapped, LISTED)
        assert checked.counts_people == (people,), wrapped
        bench.run(database, checked)


def test_a_name_that_the_query_gave_carries_the_count_into_group_by_and_order_by():
    checked = guard.check(
        "SELECT buying_customers AS c, pieces AS p FROM reporting.kpi_weekly "
        "GROUP BY c, p HAVING c > 1 ORDER BY c",
        LISTED,
    )
    assert checked.counts_people == (True, False)
    # A name that is given twice counts people if either value does.
    checked = guard.check(
        "SELECT pieces AS v, buying_customers AS v FROM reporting.kpi_weekly ORDER BY v", LISTED
    )
    assert checked.counts_people == (False, True)


def test_no_function_of_the_database_passes_unless_it_is_on_the_list(database):
    """Every function that the test bench knows is tried, by its name."""
    functions = database.execute(
        "select distinct function_name, function_type from duckdb_functions()"
    ).fetchall()
    assert len(functions) > 900
    plain = [
        (name, kind)
        for name, kind in functions
        if name and set(name) <= set(guard._PLAIN + "_") and name[0].isalpha()
    ]
    assert len(plain) > 700
    passed = set()
    for name, kind in plain:
        if kind in ("table", "table_macro", "pragma"):
            queries = [f"SELECT * FROM {name}()", f"SELECT * FROM {name}(reporting.kpi_weekly)"]
        else:
            queries = [
                f"SELECT {name}() FROM reporting.kpi_weekly",
                f"SELECT {name}(pieces) FROM reporting.kpi_weekly",
                f"SELECT {name}(pieces, pieces) FROM reporting.kpi_weekly",
                f"SELECT {name}(pieces, pieces, pieces) FROM reporting.kpi_weekly",
                f"SELECT {name}(pieces) OVER () FROM reporting.kpi_weekly",
                f"SELECT pieces FROM reporting.kpi_weekly WHERE {name}(pieces) > 0",
                f"SELECT pieces FROM reporting.kpi_weekly ORDER BY {name}(pieces)",
            ]
        for query in queries:
            try:
                guard.check(query, LISTED)
            except guard.Refused:
                continue
            passed.add(name)
    # What passes is on the list, under its own name or under the name that the parser
    # gives it: COUNT(*) is count_star, and EXTRACT is date_part. Window functions are
    # named by their kind, and they are tested by name further up.
    window = {name for name, _ in guard.WINDOWS.values() if name}
    assert window == {"row_number", "rank", "dense_rank", "lag", "lead"}
    assert passed <= set(guard.FUNCTIONS) | window, sorted(passed - set(guard.FUNCTIONS) - window)
    # And the list itself holds nothing that reaches outside a table of totals.
    assert set(guard.FUNCTIONS) == {
        "sum", "avg", "min", "max", "count", "count_star", "countif",
        "+", "-", "*", "/", "safe_divide", "mod", "round", "abs", "floor", "ceil",
        "greatest", "least", "if", "ifnull", "nullif",
        "date", "date_part", "lower", "upper", "~~", "!~~",
    }  # fmt: skip


def test_a_part_of_the_tree_that_was_not_looked_at_stops_the_query(monkeypatch):
    """If a later version of the parser adds a kind of part, the checks do not wave it through."""
    real = guard.parsed

    def with_something_new(text):
        tree = real(text)
        tree["node"]["something_new"] = {"type": "A_NEW_KIND", "class": "UNKNOWN"}
        return tree

    monkeypatch.setattr(guard, "parsed", with_something_new)
    with pytest.raises(guard.Refused, match="does not know"):
        guard.check("SELECT pieces FROM reporting.kpi_weekly", LISTED)


def test_a_setting_of_the_tree_that_is_missing_stops_the_query(monkeypatch):
    """The checks read settings of the tree by name. A missing one is no silent yes."""
    real = guard.parsed

    def without_a_setting(text):
        tree = real(text)
        del tree["node"]["sample"]
        return tree

    monkeypatch.setattr(guard, "parsed", without_a_setting)
    with pytest.raises(guard.Refused, match="form that is not allowed"):
        guard.check("SELECT pieces FROM reporting.kpi_weekly", LISTED)


def test_the_tree_of_the_parser_has_the_form_that_the_checks_were_written_for():
    """A new version of DuckDB may change the tree. Then this test says so first."""
    tree = guard.parsed(
        "WITH w AS (SELECT pieces FROM reporting.kpi_weekly) "
        "SELECT SUM(a.pieces) OVER (ORDER BY a.pieces) FROM w AS a "
        "JOIN (SELECT 1 AS pieces FROM reporting.replay_weekly) AS b ON a.pieces = b.pieces "
        "WHERE a.pieces IN (SELECT pieces FROM w) ORDER BY 1 LIMIT 5"
    )
    kinds = set()
    classes = set()

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("type"), str):
                kinds.add(node["type"])
            if isinstance(node.get("class"), str):
                classes.add(node["class"])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(tree)
    assert {"SELECT_NODE", "BASE_TABLE", "SUBQUERY", "JOIN", "ORDER_MODIFIER"} <= kinds
    assert {"LIMIT_MODIFIER", "WINDOW_AGGREGATE", "COMPARE_EQUAL"} <= kinds
    assert {"COLUMN_REF", "CONSTANT", "WINDOW", "SUBQUERY", "COMPARISON"} <= classes
    assert json.dumps(tree)


def test_the_reason_of_a_refusal_repeats_nothing_unusual_from_the_query():
    """A reason is shown to a person and to a model. It holds plain characters only."""
    for query in (
        "SELECT evil\u202ename(pieces) FROM reporting.kpi_weekly",
        "SELECT x FROM reporting.kpi_weekly WHERE y = '<script>'",
        "SELECT " + "a" * 300 + "(pieces) FROM reporting.kpi_weekly",
        "SELEC pieces FROM reporting.kpi_weekly",
        "SELECT pieces FROM marts." + "b" * 300,
    ):
        with pytest.raises(guard.Refused) as refusal:
            guard.check(query, LISTED)
        reason = str(refusal.value)
        assert reason.isascii() and reason.isprintable()
        assert "<" not in reason or "<table>" in reason
        assert len(reason) < 700
