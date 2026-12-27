"""What the tests of the experiment share: one made-up world, and the three rounds on it.

The world is the one that the tests of the product use (tests/test_result_tables.py): about
270 customers who buy by chance. Every customer, product and purchase of it is made up. On
so few rows no model learns anything worth knowing, and nothing here is a result. The tests
ask whether the job reads, learns, scores and counts as it says it does.
"""

from __future__ import annotations

import sys
import time
import warnings
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[3]
# The experiment is no installed package, and it borrows the test bench of the product.
for folder in (ROOT / "tests", ROOT):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

# The made-up world is far smaller than the real data. 1 switches the rule on small groups
# off, as the tests of the product do on their test bench.
NO_SMALLEST_GROUP = 1


def quiet(line: str) -> None:
    """A log that nobody reads."""


# The day that every round of the tests says it ran on.
TODAY = date(2026, 12, 27)


def as_dicts(found: dict[str, list[tuple]]) -> dict[str, list[dict]]:
    """Checked tables, each row by the names of its columns."""
    from experiments.ensembles import tables

    return {
        name: [dict(zip(tables.COLUMNS[name], row, strict=True)) for row in rows]
        for name, rows in found.items()
    }


def do_round(database: Path, number: int, read_only: bool = False):
    """Run one round on a test bench. Returns the chances and the five tables of the round.

    The tables have passed every rule but the one on small groups, and each row comes by
    the names of its columns. With read_only the bench is opened so that nothing can be
    written into it.
    """
    import duckdb

    from experiments.ensembles import job, tables
    from experiments.ensembles.plan import the_lines, the_rounds
    from retail.propensity.warehouse import TestBench

    if read_only:
        bench = TestBench.__new__(TestBench)
        bench.connection = duckdb.connect(str(database), read_only=True)
    else:
        bench = TestBench(database)
    the_round, lines = the_rounds()[number], the_lines()
    try:
        with warnings.catch_warnings():
            # A made-up world is tiny, and one of the libraries remarks on that.
            warnings.filterwarnings("ignore", message="Using the fractional value max_samples")
            started = time.monotonic()
            chances = job.learn_and_score(bench, the_round, lines, quiet)
            found = job.count_and_tabulate(
                bench, the_round, lines, chances, started, quiet, today=TODAY
            )
    finally:
        bench.close()
    return chances, as_dicts(tables.check_all(found, NO_SMALLEST_GROUP))


@pytest.fixture(scope="session")
def world(tmp_path_factory) -> Path:
    """The test bench after the whole build of the product on the made-up world."""
    from local_bench import build_with_scores, fill_raw_tables
    from test_result_tables import made_up_world

    customers, products, purchases, _ = made_up_world()
    work = tmp_path_factory.mktemp("ensembles")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, purchases)
    build_with_scores(database, work, smallest_group=NO_SMALLEST_GROUP)
    return database


@pytest.fixture(scope="session")
def done(world) -> dict:
    """All three rounds on the made-up world: for each its chances and its tables."""
    return {number: do_round(world, number) for number in (1, 2, 3)}


@pytest.fixture(scope="session")
def rounds(done) -> dict[int, dict[str, list[dict]]]:
    """The tables of all three rounds on the made-up world."""
    return {number: found for number, (_, found) in done.items()}
