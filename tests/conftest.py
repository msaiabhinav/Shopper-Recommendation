"""What several test files share: one made-up world, built once for the whole test run.

tests/test_result_tables.py works every result table out a second time on a world of made-up
customers who buy by chance. tests/test_propensity_job.py tests the job of step 2.2 on the
same world, and tests/test_replay_job.py the replay of step 2.3. Building it takes a while,
so all three files use the one build made here. The test files of the later steps use it
too, next to a world of their own.

Every customer, product and purchase of that world is made up. They feed no result, no chart
and no example of the project.
"""

from __future__ import annotations

import pytest
from local_bench import build_with_scores, fill_raw_tables

from retail.reports.answers import SMALLEST_GROUP


@pytest.fixture(scope="session")
def built_world(tmp_path_factory):
    """The test bench after the whole build on the made-up world, and the raw rows themselves.

    The build has nine parts, as on GitHub: dbt, then the job of step 2.2 that compares
    the models on these made-up rows, then the replay of step 2.3 that scores the live
    weeks, then the what-to-show job of step 4.2 that makes the ranked lists, then the job
    of step 4.3 that makes the ranked lists of the live weeks, then the two jobs of step 5.1
    that make the final list, then the job of step 3.2 that learns the yes or no rule on
    the made-up voucher test, then dbt again for the tables that need the scores or the
    lists.
    """
    # Loaded here and not at the top, so that this file does not load a file of tests before
    # pytest does.
    from test_result_tables import made_up_world

    customers, products, purchases, ages = made_up_world()
    work = tmp_path_factory.mktemp("results")
    database = work / "bench.duckdb"
    fill_raw_tables(database, customers, products, purchases)
    # The same smallest group as for the real tables: this world has weeks on both sides.
    statuses = build_with_scores(database, work, smallest_group=SMALLEST_GROUP)
    return database, statuses, purchases, ages
