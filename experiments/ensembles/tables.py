"""The tables that a round of the experiment prints, and how they are saved in this folder.

The experiment writes nothing into the warehouse. What a round finds leaves the machine of
GitHub in one way only: as five small tables of totals in the log of its job, each between
two marker lines and with a fingerprint, just as the "Print the answers" job of the product
prints a result table (src/retail/reports/export_answers.py). collect.py reads the tables
out of a saved copy of the log and saves them as CSV files below "results".

The log of a public repository is public. So every table has to pass the rules of the
product first (src/retail/reports/answers.py): no column that names a customer or a product,
no text that looks like an id, and no count of 1 to 9 customers or customer-weeks. One rule
of the product is left out on purpose, and only this one: its limit of 120 rows. The longest
table here has one row for each line and week, a few thousand rows. Each row is a count
over all scored customers of a week, so it is still a table of totals.
"""

from __future__ import annotations

import json
from pathlib import Path

from retail.reports.answers import (
    MAX_ROWS,
    SMALLEST_GROUP,
    AnswersError,
    Columns,
    ResultTable,
    Rows,
    as_csv,
    check_table,
    fingerprint,
    from_csv,
    in_order,
)

LINES = "ensemble_lines"
WEEKS = "ensemble_weeks"
WEEKLY = "ensemble_weekly"
WEIGHTS = "ensemble_stack_weights"
RUN = "ensemble_run"

TABLES: tuple[ResultTable, ...] = (
    ResultTable(LINES, "The lines: every rule, single model and combination", ("line_order",)),
    ResultTable(WEEKS, "The scored weeks: customers with a score, and buyers", ("week_start",)),
    ResultTable(
        WEEKLY,
        "Buyers found in the top tenth, line by line and week by week",
        ("line_order", "week_start"),
    ),
    ResultTable(WEIGHTS, "The weights that each stack learned", ("line_order", "input_order")),
    ResultTable(RUN, "The round: what was learned from and what was scored", ("round_number",)),
)
BY_NAME = {table.name: table for table in TABLES}

# The libraries whose version can change what a model learns, as step 2.2 lists them.
LIBRARIES = ("numpy", "scipy", "scikit-learn", "lightgbm", "xgboost-cpu")

# Every column of every table, in the order of the table.
COLUMNS: dict[str, tuple[str, ...]] = {
    LINES: (
        "line_order",
        "kind",
        "way",
        "line_name",
        # The codes of the single models behind the line, with a space between them.
        "models",
        "how_many_models",
        "gives_a_chance",
    ),
    WEEKS: (
        "week_start",
        "scored_customers",
        "scored_customers_who_bought",
        # Everybody who bought in the week, with or without a score.
        "buying_customers",
        "customers_in_top_tenth",
    ),
    WEEKLY: (
        "line_order",
        "week_start",
        "top_tenth_customers_who_bought",
        "area_under_the_curve_in_millionths",
        "log_loss_in_millionths",
        "sum_of_scores_in_millionths",
        "top_tenth_sum_of_scores_in_millionths",
    ),
    WEIGHTS: (
        "line_order",
        # 0 is the starting point of the stack. 1 and up are its models, in their order.
        "input_order",
        "input_name",
        "weight_in_millionths",
    ),
    RUN: (
        "round_number",
        "round_name",
        "run_on",
        "first_week_learned_from",
        "last_week_learned_from",
        "weeks_learned_from",
        "customer_weeks_learned_from",
        "customer_weeks_learned_from_that_bought",
        "first_practice_week",
        "practice_weeks",
        "practice_customer_weeks",
        "practice_customer_weeks_that_bought",
        "first_scored_week",
        "last_scored_week",
        "scored_weeks",
        "scored_customer_weeks",
        "scored_customer_weeks_that_bought",
        "lines",
        "minutes_the_job_took",
        *(f"version_of_{library.replace('-', '_')}" for library in LIBRARIES),
    ),
}

# What the starting point of a stack is called in the table of the weights.
STARTING_POINT = "Starting point"

# The two marker lines are the ones of the product, so its reader finds the tables.
SOURCE_FILE = "source.json"


def as_rows(name: str, dicts: list[dict]) -> Rows:
    """Rows written as dictionaries, as tuples in the order of the columns of the table."""
    names = COLUMNS[name]
    for row in dicts:
        if tuple(row) != names:
            raise AnswersError(f"{name}: a row does not have the columns of the table.")
    return [tuple(row[column] for column in names) for row in dicts]


def checked(name: str, names: Columns, rows: Rows, smallest_group: int = SMALLEST_GROUP) -> Rows:
    """The rows in their fixed order, after the table has passed every rule. Or an error."""
    table = BY_NAME[name]
    if tuple(names) != COLUMNS[name]:
        raise AnswersError(f"{name}: the table does not have the columns it is declared with.")
    # The rules of the product look at a table of at most 120 rows. A longer table is
    # handed over in pieces. The rule about two rows with the same key is then applied
    # to the whole table here.
    for start in range(0, max(len(rows), 1), MAX_ROWS):
        check_table(table, list(names), rows[start : start + MAX_ROWS], smallest_group)
    places = [names.index(key) for key in table.keys]
    keys = [tuple(row[place] for place in places) for row in rows]
    if len(set(keys)) != len(keys):
        raise AnswersError(f"{name}: two rows have the same key. It is not printed.")
    return in_order(table, list(names), rows)


def check_all(tables: dict[str, Rows], smallest_group: int = SMALLEST_GROUP) -> dict[str, Rows]:
    """Every table of a round, checked and in a fixed order of rows."""
    if set(tables) != set(BY_NAME):
        raise AnswersError("A round has exactly five tables, and these are not the five.")
    return {
        table.name: checked(
            table.name, list(COLUMNS[table.name]), tables[table.name], smallest_group
        )
        for table in TABLES
    }


def as_log_text(name: str, rows: Rows) -> str:
    """The CSV text of one table between the two marker lines of the product."""
    # Loaded here and not at the top: that file brings the BigQuery library with it, and
    # reading saved tables needs none of it.
    from retail.reports.export_answers import as_log_text as between_the_markers

    return between_the_markers(BY_NAME[name], list(COLUMNS[name]), rows)


def tables_in_log(log: str, smallest_group: int = SMALLEST_GROUP) -> dict[str, Rows]:
    """The five tables of a round, read out of the log of its job and checked once more.

    The reader of the product does the first part: it finds each table between its marker
    lines and refuses a text whose fingerprint or number of rows does not fit.
    """
    from retail.reports.collect_answers import tables_in_log as read_between_the_markers

    found = {}
    for name, text in read_between_the_markers(log).items():
        if name not in BY_NAME:
            raise AnswersError(f"The log holds a table that no round prints: {name}.")
        names, rows = from_csv(text)
        found[name] = checked(name, names, rows, smallest_group)
    if set(found) != set(BY_NAME):
        raise AnswersError("The log does not hold all five tables of a round.")
    return found


def save(folder: Path, tables: dict[str, Rows], source: dict) -> None:
    """Write the tables of a round as CSV files, with a note on where they came from.

    source.json also holds the fingerprint of every file, so that a number changed by hand
    in a CSV file is noticed when the tables are read back.
    """
    folder.mkdir(parents=True, exist_ok=True)
    prints = {}
    for table in TABLES:
        text = as_csv(list(COLUMNS[table.name]), tables[table.name])
        (folder / f"{table.name}.csv").write_text(text, encoding="utf-8")
        prints[table.name] = fingerprint(text)
    note = {**source, "tables": prints}
    (folder / SOURCE_FILE).write_text(json.dumps(note, indent=2) + "\n", encoding="utf-8")


def saved(folder: Path, smallest_group: int = SMALLEST_GROUP) -> tuple[dict[str, list[dict]], dict]:
    """The saved tables of a round, each as a list of rows by column name, and their source."""
    source_file = folder / SOURCE_FILE
    if not source_file.exists():
        raise AnswersError(f"{folder} holds no saved tables yet.")
    source = json.loads(source_file.read_text(encoding="utf-8"))
    tables = {}
    for table in TABLES:
        text = (folder / f"{table.name}.csv").read_text(encoding="utf-8")
        if fingerprint(text) != source["tables"].get(table.name):
            raise AnswersError(f"{folder / table.name}.csv is not the file that was saved.")
        names, rows = from_csv(text)
        rows = checked(table.name, names, rows, smallest_group)
        tables[table.name] = [dict(zip(names, row, strict=True)) for row in rows]
    return tables, source
