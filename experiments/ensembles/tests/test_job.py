"""The job of the experiment, on the made-up world of the product's tests.

Every customer, product and purchase in this file is made up, and nothing here is a result.
The tests ask:

1. Does the experiment count like the product? Round 1 has to give the counts that the
   comparison of step 2.2 wrote for the same models and rules. With the network named as
   the best model, round 2 has to give the scores that the likely-buyer job stored for the
   judging weeks, and round 3 the counts of the replay of step 2.3.
2. Can a round see what it must not see? Its chances have to come out the same when the
   answers of the scored weeks are taken away or turned round, and when every later
   purchase is removed.
3. Does it write nothing into the warehouse, and print its tables only when it may?
"""

from __future__ import annotations

import re
import shutil
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pytest
from conftest import NO_SMALLEST_GROUP, TODAY, do_round, quiet
from test_replay_job import labels_as_a_table
from test_target_and_features import without_the_purchases_from

from experiments.ensembles import job, tables
from experiments.ensembles.plan import (
    A_COMBINATION,
    A_MODEL,
    A_RULE,
    POOL,
    single_models,
    the_lines,
    the_rounds,
)
from experiments.ensembles.tables import LINES, RUN, WEEKLY, WEEKS, WEIGHTS
from retail.propensity import candidates, compare_models
from retail.propensity.compare_models import JobError
from retail.propensity.plan import customers_in_top_tenth
from retail.propensity.warehouse import TestBench
from retail.replay import live_weeks
from retail.reports.answers import AnswersError

ROUNDS = the_rounds()
ALL_LINES = the_lines()
BY_NAME = {line.name: line for line in ALL_LINES}
THE_NETWORK = "Neural network, 3 layers"
# The candidates of step 2.2 that are in the pool, by their name.
FROM_STEP_2_2 = {member.candidate: member.code for member in POOL if member.candidate}


def ask(database: Path, query: str) -> list[tuple]:
    with duckdb.connect(str(database), read_only=True) as connection:
        return connection.execute(query).fetchall()


def weekly(found: dict[str, list[dict]]) -> dict[tuple[int, date], dict]:
    return {(row["line_order"], row["week_start"]): row for row in found[WEEKLY]}


def weeks(found: dict[str, list[dict]]) -> dict[date, dict]:
    return {row["week_start"]: row for row in found[WEEKS]}


@pytest.fixture(scope="module")
def with_the_network_as_the_best(world, tmp_path_factory) -> Path:
    """A copy of the bench on which both jobs of the product ran with the network as best.

    On made-up rows the comparison of step 2.2 names whatever model was lucky. For this
    copy it is told to name "Neural network, 3 layers", as it did on the real data. Then
    the likely-buyer job stores that model's scores for the judging weeks and the replay
    counts its buyers in the live weeks, each through the code of the product.
    """
    copy = tmp_path_factory.mktemp("network") / "bench.duckdb"
    shutil.copy(world, copy)
    bench = TestBench(copy)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(compare_models, "the_best", lambda found, buyers: THE_NETWORK)
            assert compare_models.run(bench, say=quiet, train_again=True) == 0
        assert live_weeks.run(bench, say=quiet, run_again=True) == 0
    finally:
        bench.close()
    assert ask(copy, "select best_candidate from ml.propensity_run") == [(THE_NETWORK,)]
    assert ask(copy, "select model from ml.replay_run") == [(THE_NETWORK,)]
    return copy


# ----------------------------------------------------------------------------------------
# The experiment counts like the product
# ----------------------------------------------------------------------------------------


def test_the_made_up_world_is_rich_enough(rounds):
    for number, found in rounds.items():
        assert [row["week_start"] for row in found[WEEKS]] == list(ROUNDS[number].scored)
        assert len(found[LINES]) == len(ALL_LINES) == 533
        assert len(found[WEEKLY]) == 533 * len(ROUNDS[number].scored)
        totals: dict[int, int] = {}
        for row in found[WEEKLY]:
            totals[row["line_order"]] = (
                totals.get(row["line_order"], 0) + row["top_tenth_customers_who_bought"]
            )
        # The lines do not all find the same buyers, and none finds nobody.
        assert len(set(totals.values())) > 10
        assert min(totals.values()) > 0
        for row in found[WEEKS]:
            assert 150 < row["scored_customers"] < 300
            assert 0 < row["scored_customers_who_bought"] <= row["buying_customers"]
            assert row["customers_in_top_tenth"] == customers_in_top_tenth(row["scored_customers"])


def test_round_1_counts_what_the_comparison_of_step_2_2_counted(world, rounds):
    contest = ask(
        world,
        "select candidate, week_start, scored_customers, scored_customers_who_bought, "
        "customers_in_top_tenth, top_tenth_customers_who_bought, "
        "area_under_the_curve_in_millionths, log_loss_in_millionths "
        "from ml.propensity_contest order by candidate_order, week_start",
    )
    mine, of_weeks = weekly(rounds[1]), weeks(rounds[1])
    compared = set()
    for candidate, week, scored, bought, in_top, found, area, loss in contest:
        if candidate not in BY_NAME:
            continue
        compared.add(candidate)
        row = mine[(BY_NAME[candidate].order, week)]
        assert row["top_tenth_customers_who_bought"] == found, (candidate, week)
        assert row["area_under_the_curve_in_millionths"] == area, (candidate, week)
        assert row["log_loss_in_millionths"] == loss, (candidate, week)
        assert (
            of_weeks[week]["scored_customers"],
            of_weeks[week]["scored_customers_who_bought"],
            of_weeks[week]["customers_in_top_tenth"],
        ) == (scored, bought, in_top)
    # Seven models of the pool are candidates of step 2.2, and both simple rules are there.
    assert compared == set(FROM_STEP_2_2) | {"Bought most often", "Bought most recently"}
    assert len(compared) == 9


def test_round_2_gives_the_network_the_scores_of_the_likely_buyer_job(
    with_the_network_as_the_best, rounds
):
    """The job of step 2.2 stores the scores of its best model for the judging weeks.

    Here that model is the network. From its stored scores and the answers, the buyers in
    the top tenth are counted once more with plain lists.
    """
    stored = ask(
        with_the_network_as_the_best,
        "select scores.week_start, scores.customer_key, scores.score_in_millionths, "
        "labels.bought from ml.propensity_scores as scores "
        "inner join marts.labels_customer_week as labels "
        "on scores.customer_key = labels.customer_key "
        "and scores.week_start = labels.week_start",
    )
    mine = weekly(rounds[2])
    network = BY_NAME[THE_NETWORK].order
    assert {row[0] for row in stored} == set(ROUNDS[2].scored)
    for week in ROUNDS[2].scored:
        # The highest score first, and among equal scores the lower customer number.
        line = sorted(
            (-score, customer, bought) for one, customer, score, bought in stored if one == week
        )
        top = line[: customers_in_top_tenth(len(line))]
        row = mine[(network, week)]
        assert row["sum_of_scores_in_millionths"] == -sum(score for score, _, _ in line)
        assert row["top_tenth_sum_of_scores_in_millionths"] == -sum(score for score, _, _ in top)
        assert row["top_tenth_customers_who_bought"] == sum(bought for _, _, bought in top)
        assert weeks(rounds[2])[week]["scored_customers"] == len(line)


def test_round_3_counts_what_the_replay_of_step_2_3_counted(with_the_network_as_the_best, rounds):
    replay = ask(
        with_the_network_as_the_best,
        "select line_name, week_start, scored_customers, scored_customers_who_bought, "
        "buying_customers, customers_in_top_tenth, top_tenth_customers_who_bought, "
        "sum_of_scores_in_millionths, top_tenth_sum_of_scores_in_millionths "
        "from ml.evaluation_weekly order by line_order, week_start",
    )
    mine, of_weeks = weekly(rounds[3]), weeks(rounds[3])
    assert {row[0] for row in replay} == {THE_NETWORK, "Bought most often", "Bought most recently"}
    assert len(replay) == 3 * 12
    for name, week, scored, bought, buying, in_top, found, expected, expected_in_top in replay:
        row = mine[(BY_NAME[name].order, week)]
        assert row["top_tenth_customers_who_bought"] == found, (name, week)
        assert row["sum_of_scores_in_millionths"] == expected, (name, week)
        assert row["top_tenth_sum_of_scores_in_millionths"] == expected_in_top, (name, week)
        assert tuple(of_weeks[week].values()) == (week, scored, bought, buying, in_top)


def test_what_a_round_says_about_itself(rounds, world):
    for number, found in rounds.items():
        the_round = ROUNDS[number]
        (about,) = found[RUN]
        learned_from, that_bought = ask(
            world,
            "select count(*), count(*) filter (where bought) from marts.labels_customer_week "
            f"where week_start between date '{the_round.learn[0]}' "
            f"and date '{the_round.learn[-1]}'",
        )[0]
        practice, practice_that_bought = ask(
            world,
            "select count(*), count(*) filter (where bought) from marts.labels_customer_week "
            f"where week_start between date '{the_round.practice[0]}' "
            f"and date '{the_round.learn[-1]}'",
        )[0]
        assert about == {
            "round_number": number,
            "round_name": the_round.name,
            "run_on": TODAY,
            "first_week_learned_from": the_round.learn[0],
            "last_week_learned_from": the_round.learn[-1],
            "weeks_learned_from": len(the_round.learn),
            "customer_weeks_learned_from": learned_from,
            "customer_weeks_learned_from_that_bought": that_bought,
            "first_practice_week": the_round.practice[0],
            "practice_weeks": the_round.practice_weeks,
            "practice_customer_weeks": practice,
            "practice_customer_weeks_that_bought": practice_that_bought,
            "first_scored_week": the_round.scored[0],
            "last_scored_week": the_round.scored[-1],
            "scored_weeks": len(the_round.scored),
            "scored_customer_weeks": sum(row["scored_customers"] for row in found[WEEKS]),
            "scored_customer_weeks_that_bought": sum(
                row["scored_customers_who_bought"] for row in found[WEEKS]
            ),
            "lines": 533,
            "minutes_the_job_took": about["minutes_the_job_took"],
            **{name: about[name] for name in about if name.startswith("version_of_")},
        }
        assert about["version_of_numpy"].startswith("numpy ")
        assert about["version_of_xgboost_cpu"].startswith("xgboost-cpu ")
        # The table of the lines is the plan, row by row.
        assert [
            (row["line_order"], row["kind"], row["way"], row["line_name"], row["models"])
            for row in found[LINES]
        ] == [
            (line.order, line.kind, line.way, line.name, " ".join(line.members) or None)
            for line in ALL_LINES
        ]
        assert [row["how_many_models"] for row in found[LINES]] == [
            len(line.members) for line in ALL_LINES
        ]
        assert {row["kind"] for row in found[LINES]} == {A_RULE, A_MODEL, A_COMBINATION}


def test_only_a_line_that_gives_a_chance_has_a_log_loss_and_expects_buyers(rounds):
    for found in rounds.values():
        gives_a_chance = {row["line_order"]: row["gives_a_chance"] for row in found[LINES]}
        for row in found[WEEKLY]:
            numbers = (
                row["log_loss_in_millionths"],
                row["sum_of_scores_in_millionths"],
                row["top_tenth_sum_of_scores_in_millionths"],
            )
            if gives_a_chance[row["line_order"]]:
                assert None not in numbers
                assert 0 <= numbers[2] <= numbers[1]
            else:
                assert numbers == (None, None, None)
            assert row["area_under_the_curve_in_millionths"] is not None


def test_each_stack_has_a_starting_point_and_one_weight_for_each_of_its_models(rounds):
    stacks = {line.order: line for line in ALL_LINES if line.way == "Stack"}
    for found in rounds.values():
        by_stack: dict[int, list[dict]] = {}
        for row in found[WEIGHTS]:
            by_stack.setdefault(row["line_order"], []).append(row)
        assert set(by_stack) == set(stacks)
        for order, rows in by_stack.items():
            assert [row["input_order"] for row in rows] == list(range(len(rows)))
            assert [row["input_name"] for row in rows] == [
                tables.STARTING_POINT,
                *stacks[order].members,
            ]
            assert all(isinstance(row["weight_in_millionths"], int) for row in rows)
    # Every round learns its weights from other practice weeks, so they differ.
    assert rounds[1][WEIGHTS] != rounds[2][WEIGHTS] != rounds[3][WEIGHTS]


# ----------------------------------------------------------------------------------------
# What a round must not see
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("number", [1, 2, 3])
def test_the_chances_are_given_without_the_answers_of_the_scored_weeks(
    world, done, tmp_path, monkeypatch, number
):
    """Take the answers away from the first scored week on. The chances stay the same.

    In a copy of the test bench the labels end with the last week to learn from. The part
    of the job that learns and scores must not notice. The whole job then stops when it
    comes to reading who bought.
    """
    the_round = ROUNDS[number]
    copy = tmp_path / "no_answers.duckdb"
    shutil.copy(world, copy)
    labels_as_a_table(copy, f"week_start < date '{the_round.scored[0].isoformat()}'")
    assert ask(copy, "select max(week_start) from marts.labels_customer_week") == [
        (the_round.learn[-1],)
    ]

    # What the job keeps on the disk of the machine while it learns, and afterwards.
    on_the_disk = tmp_path / "disk_of_the_machine"
    on_the_disk.mkdir()
    monkeypatch.setenv("RUNNER_TEMP", str(on_the_disk))
    seen = []
    really_on_disk = job.on_disk

    def watched(rows, folder, say):
        written = really_on_disk(rows, folder, say)
        seen.append((folder.parent, [file.name for file in folder.iterdir()], written.inputs))
        return written

    monkeypatch.setattr(job, "on_disk", watched)

    before, _ = done[number]
    bench = TestBench(copy)
    try:
        after = job.learn_and_score(bench, the_round, ALL_LINES, quiet)
        # While the models learned, their rows lay in one file. It is gone now.
        ((where, files, inputs),) = seen
        assert where == on_the_disk and files == ["inputs_of_the_weeks_to_learn_from"]
        assert isinstance(inputs, np.memmap)
        assert list(on_the_disk.iterdir()) == []
        with pytest.raises(JobError, match="Not every customer with a score has an answer"):
            job.work_out(bench, number, say=quiet)
    finally:
        bench.close()
    assert_the_same_chances(before, after)
    # The models are not all the same model: their chances differ.
    assert len({after.of_models[model].tobytes() for model in single_models()}) == 14


def assert_the_same_chances(before, after) -> None:
    """Every chance, every cascade and every weight of a stack, to the last digit."""
    assert after.rows.bought is None and before.rows.bought is None
    assert after.rows.customer_keys.tolist() == before.rows.customer_keys.tolist()
    assert tuple(after.of_models) == single_models()
    for model in single_models():
        assert after.of_models[model].tolist() == before.of_models[model].tolist(), model
    assert set(after.of_cascades) == set(before.of_cascades) and len(after.of_cascades) == 2
    for order in before.of_cascades:
        assert after.of_cascades[order].tolist() == before.of_cascades[order].tolist()
    assert set(after.stacks) == set(before.stacks) and len(after.stacks) == 5
    for order, stack in before.stacks.items():
        assert after.stacks[order].weights == stack.weights
        assert after.stacks[order].starting_point == stack.starting_point


def test_the_file_changes_no_chance(world, done, monkeypatch):
    """Keep the rows to learn from in memory all the way. Every chance stays the same.

    The file is there to save memory. A model that learns from rows in a file has to be
    the model that learns from the same rows in memory.
    """
    kept_in_memory = []

    def not_on_disk(rows, folder, say):
        kept_in_memory.append(type(rows.inputs))
        return rows

    monkeypatch.setattr(job, "on_disk", not_on_disk)
    before, _ = done[2]
    bench = TestBench(world)
    try:
        after = job.learn_and_score(bench, ROUNDS[2], ALL_LINES, quiet)
    finally:
        bench.close()
    assert kept_in_memory == [np.ndarray]
    assert_the_same_chances(before, after)


def test_no_score_changes_when_the_answers_of_the_scored_weeks_are_turned_round(
    world, rounds, tmp_path
):
    """Every answer from the first scored week on is turned into its opposite.

    If a chance, a weight of a stack or a place in a line depended on what happened in a
    scored week, it would now be another one. Only what is counted afterwards changes.
    """
    number, the_round = 3, ROUNDS[3]
    copy = tmp_path / "turned_round.duckdb"
    shutil.copy(world, copy)
    labels_as_a_table(copy)
    with duckdb.connect(str(copy)) as connection:
        connection.execute(
            "update marts.labels_customer_week set bought = not bought where week_start >= ?",
            [the_round.scored[0]],
        )
    _, after = do_round(copy, number)
    before = rounds[number]
    assert after[LINES] == before[LINES]
    assert after[WEIGHTS] == before[WEIGHTS]
    in_top = {row["week_start"]: row["customers_in_top_tenth"] for row in before[WEEKS]}
    for now, then in zip(after[WEEKS], before[WEEKS], strict=True):
        assert now["scored_customers_who_bought"] == (
            then["scored_customers"] - then["scored_customers_who_bought"]
        )
        for name in ("week_start", "scored_customers", "buying_customers"):
            assert now[name] == then[name]
    for now, then in zip(after[WEEKLY], before[WEEKLY], strict=True):
        # Who stands in the top tenth is the same, so the buyers found are the customers
        # of the top tenth who did not buy before.
        assert now["top_tenth_customers_who_bought"] == (
            in_top[then["week_start"]] - then["top_tenth_customers_who_bought"]
        )
        for name in (
            "line_order",
            "week_start",
            "sum_of_scores_in_millionths",
            "top_tenth_sum_of_scores_in_millionths",
        ):
            assert now[name] == then[name]
    assert after[WEEKLY] != before[WEEKLY]


def test_the_first_scored_week_is_scored_the_same_when_later_purchases_are_removed(
    world, tmp_path, monkeypatch
):
    """Remove every purchase from the first scored week on, and run the round again.

    What the models learned from lies before, so they are the same models. The features of
    the first scored week lie before it too, so its chances have to come out the same.

    Both runs score their rows in pieces of 64. On the full data a piece holds 250,000
    rows, so the customers of the first week stand in pieces of that size whatever comes
    after them. On the made-up world all rows of a round fit into one piece, and that piece
    is shorter once the later purchases are gone. A network multiplies a whole piece at
    once, and on some processors the library that does it rounds the last digit of a row
    differently when the piece has another number of rows. That happened on GitHub on
    27 Dec 2026: the chance of one customer came out a millionth apart. It says nothing
    about looking ahead, so here both runs get pieces of one size.
    """
    monkeypatch.setattr(candidates, "ROWS_AT_A_TIME", 64)
    number, the_round = 1, ROUNDS[1]
    first = the_round.scored[0]
    copy = without_the_purchases_from(world, first, tmp_path / "copy.duckdb")
    _, after = do_round(copy, number)
    _, before = do_round(world, number, read_only=True)
    assert after[WEIGHTS] == before[WEIGHTS]
    assert after[LINES] == before[LINES]

    def of_the_first_week(found: dict[str, list[dict]]) -> list[dict]:
        return [row for row in found[WEEKLY] if row["week_start"] == first]

    about_the_scores = ("sum_of_scores_in_millionths", "top_tenth_sum_of_scores_in_millionths")
    compared = 0
    for now, then in zip(of_the_first_week(after), of_the_first_week(before), strict=True):
        assert now["line_order"] == then["line_order"]
        for name in about_the_scores:
            assert now[name] == then[name]
            compared += now[name] is not None
    # 14 single models and 270 combinations that give a chance, two numbers each.
    assert compared == 2 * (14 + 247 + 8 + 8 + 5 + 2)
    # Nobody bought in a scored week any more, and the job counts that without stopping.
    assert {row["top_tenth_customers_who_bought"] for row in after[WEEKLY]} == {0}
    assert {row["scored_customers_who_bought"] for row in after[WEEKS]} == {0}
    assert {row["buying_customers"] for row in after[WEEKS]} == {0}
    assert {row["area_under_the_curve_in_millionths"] for row in after[WEEKLY]} == {None}
    assert weeks(after)[first]["scored_customers"] == weeks(before)[first]["scored_customers"]
    learned = ("customer_weeks_learned_from", "customer_weeks_learned_from_that_bought")
    assert [after[RUN][0][name] for name in learned] == [before[RUN][0][name] for name in learned]


# ----------------------------------------------------------------------------------------
# What the job writes and prints
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("number", [1, 3])
def test_a_cascade_is_what_its_two_models_give_when_worked_out_step_by_step(world, done, number):
    """A second calculation of both cascades, straight from the rows, outside the job."""
    from experiments.ensembles.members import learn, learn_cascade
    from experiments.ensembles.plan import CASCADE
    from retail.propensity.compare_models import read_customer_weeks

    the_round = ROUNDS[number]
    chances, _ = done[number]
    bench = TestBench(world)
    try:
        rows = read_customer_weeks(bench, the_round.learn, answers=True, say=quiet)
    finally:
        bench.close()
    cut = int(rows.starts[len(the_round.before_the_practice)])
    assert rows.weeks[len(the_round.before_the_practice)] == the_round.practice[0]
    cascades = [line for line in ALL_LINES if line.way == CASCADE]
    assert [line.members for line in cascades] == [("XG", "N3"), ("N3", "XG")]
    for line in cascades:
        first, second = line.members
        # The first model learns from the weeks before the practice and scores the practice.
        before_the_practice, _ = learn(first, rows.inputs[:cut], rows.bought[:cut])
        in_the_practice = before_the_practice.chance(rows.inputs[cut:])
        # The second model learns from the practice weeks, with that score as an input.
        cascade = learn_cascade(
            first, second, rows.inputs[cut:], in_the_practice, rows.bought[cut:]
        )
        # In the scored weeks the score comes from the first model after it has learned
        # from all weeks, as the job hands it over.
        mine = cascade.chance(chances.rows.inputs, chances.of_models[first])
        assert mine.tolist() == chances.of_cascades[line.order].tolist(), line.name


def test_rows_in_a_file_are_the_rows_that_were_in_memory(tmp_path, monkeypatch):
    from retail.propensity.compare_models import CustomerWeeks

    dice = np.random.default_rng(7)
    inputs = dice.integers(0, 900, size=(2_500, 55)).astype(np.float32)
    rows = CustomerWeeks(
        (date(2020, 1, 1),),
        np.array([0, 2_500]),
        np.arange(2_500, dtype=np.int64),
        inputs,
        (dice.random(2_500) < 0.1).astype(np.uint8),
    )
    said: list[str] = []
    # Written in pieces: the file is the same as when it is written at once.
    monkeypatch.setattr(job, "ROWS_AT_A_TIME_TO_DISK", 700)
    written = job.on_disk(rows, tmp_path, said.append)
    assert isinstance(written.inputs, np.memmap) and written.inputs.dtype == np.float32
    assert written.inputs.shape == inputs.shape and np.array_equal(written.inputs, inputs)
    (file,) = tmp_path.iterdir()
    assert file.stat().st_size == inputs.nbytes
    assert file.read_bytes() == inputs.tobytes()
    # Everything else is handed over as it was.
    assert written.customer_keys is rows.customer_keys and written.bought is rows.bought
    assert written.weeks == rows.weeks and written.starts is rows.starts
    assert re.fullmatch(LINES_OF_THE_LOG[3], said[0]), said
    # A library may write into the rows it was given. The file stays as it is.
    written.inputs[0, 0] += 1
    assert file.read_bytes() == inputs.tobytes()

    # A disk without room: the rows stay in memory, and the log says so.
    from types import SimpleNamespace

    monkeypatch.setattr(job.shutil, "disk_usage", lambda folder: SimpleNamespace(free=job.GIB))
    said.clear()
    assert job.on_disk(rows, tmp_path, said.append) is rows
    assert said == [
        "The disk of this machine has 1.0 GiB free, too little for the inputs of the weeks "
        "to learn from (0.0 GiB). They stay in memory."
    ]
    assert re.fullmatch(ON_A_SMALL_DISK, said[0])
    assert len(list(tmp_path.iterdir())) == 1


def test_the_models_that_need_the_most_memory_learn_last():
    order = job.in_the_order_they_learn(single_models())
    assert sorted(order) == sorted(single_models())
    assert order[-4:] == ["XG", "LG", "XG.2", "XG.3"]
    assert order[:10] == ["N3", "N2", "GB", "RF", "ET", "LR", "N3.2", "N3.3", "N3.4", "N3.5"]
    # A network comes first: it begins by reading every row once, in order.
    in_the_practice = job.in_the_order_they_learn(tuple(member.code for member in POOL))
    assert in_the_practice == ["N3", "N2", "GB", "RF", "ET", "LR", "XG", "LG"]


def test_the_job_says_which_machine_it_runs_on(monkeypatch):
    said = job.this_machine()
    assert re.fullmatch(LINES_OF_THE_LOG[1], said), said
    assert " 0 cores" not in said and " 0.0 GiB" not in said and "unknown" not in said

    # A machine that does not say which routines it uses. The line is written all the same.
    def no_answer():
        raise OSError("nothing to read")

    monkeypatch.setattr(job, "threadpool_info", no_answer)
    assert job.this_machine().endswith("uses its routines for unknown processors.")


def test_the_job_knows_how_much_memory_it_holds():
    now = job.memory_in_use()
    assert now is not None and 0.05 < now < 64
    first = job.most_memory_so_far()
    assert re.fullmatch(r"[\d.]+ GiB", first)
    held = np.ones(40_000_000, dtype=np.float64)
    second = job.most_memory_so_far()
    assert float(second.split()[0]) >= float(first.split()[0]) + 0.2
    del held
    # The most so far never goes down again.
    assert float(job.most_memory_so_far().split()[0]) >= float(second.split()[0])


def everything_in(database: Path) -> list[tuple]:
    """Every table and view of the bench, with the number of its rows."""
    found = []
    for schema, name in ask(
        database,
        "select table_schema, table_name from information_schema.tables order by 1, 2",
    ):
        found.append((schema, name, ask(database, f"select count(*) from {schema}.{name}")[0][0]))
    return found


def without_the_minutes(found: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """The tables of a round without the one figure that is a time: how long the job took."""
    return {
        name: [
            {column: value for column, value in row.items() if column != "minutes_the_job_took"}
            for row in rows
        ]
        for name, rows in found.items()
    }


def test_the_job_writes_nothing_into_the_warehouse(world, rounds):
    before = everything_in(world)
    # The bench is opened so that nothing can be written into it, and the round still runs.
    _, found = do_round(world, 2, read_only=True)
    # A second run of a round gives the same tables. Only how long it took may differ.
    assert without_the_minutes(found) == without_the_minutes(rounds[2])
    assert without_the_minutes(found) != found
    assert everything_in(world) == before
    assert len(before) > 40


def unchecked(found: dict[str, list[dict]]) -> dict[str, list[tuple]]:
    return {name: [tuple(row.values()) for row in rows] for name, rows in found.items()}


# What a line of the log may be before the tables: counts, times and memory.
LINES_OF_THE_LOG = (
    r"Round \d: learn from \d+ weeks, .* and measure 533 lines\.",
    r"This machine: .+, \d+ cores, [\d.]+ GiB of memory\. The library that multiplies tables "
    r"of numbers uses its routines for [A-Za-z0-9_ ]+ processors\.",
    r"Read [\d,]+ customer-weeks of \d+ weeks \(features(, without the answers| and answers)\) "
    r"in \d+ seconds",
    r"The inputs of the weeks to learn from lie in a temporary file on this machine while "
    r"the models learn: [\d.]+ GiB, written in \d+ seconds\. The disk had [\d.]+ GiB free\.",
    r"The practice: the 8 models of the pool learn from the \d+ weeks before the practice "
    r"weeks \([\d,]+ customer-weeks\) and score the \d+ practice weeks \([\d,]+\)\.",
    r"  [A-Za-z0-9, -]+: learned from [\d,]+ customer-weeks in \d+ seconds"
    r"(, scored [\d,]+ in \d+ seconds)?",
    r"  5 stacks learned their weights from the practice weeks in \d+ seconds",
    r"  Cascade: (N3|XG) with the score of (N3|XG): learned from [\d,]+ customer-weeks in "
    r"\d+ seconds",
    r"The round: 14 single models learn from all \d+ weeks to learn from \([\d,]+ "
    r"customer-weeks\)\. Most memory in use so far: [\d.]+ GiB\.",
    r"The cascades: the second model of each learns from the practice weeks \([\d,]+ "
    r"customer-weeks\)\. Most memory in use so far: [\d.]+ GiB\.",
    r"Everything has learned\. Most memory in use so far: [\d.]+ GiB\.",
    r"14 single models and 2 cascades scored [\d,]+ customer-weeks in \d+ seconds\. "
    r"Their chances are fixed now\.",
    r"Only now the job reads who bought in the scored weeks\.",
    r"Read who bought in \d+ scored weeks, for [\d,]+ customer-weeks, in \d+ seconds",
    r"Measured 533 lines in \d+ weeks in \d+ seconds",
    r"The round took \d+ minutes\. Most memory in use at one time: [\d.]+ GiB\.",
)


# One more line, which a round prints only on a machine whose disk is too small.
ON_A_SMALL_DISK = (
    r"The disk of this machine has [\d.]+ GiB free, too little for the inputs of the weeks "
    r"to learn from \([\d.]+ GiB\)\. They stay in memory\."
)


def test_a_trial_prints_counts_and_times_and_no_table(world, rounds):
    lines: list[str] = []
    bench = TestBench(world)
    try:
        code = job.run(
            bench, 1, say=lines.append, show=False, smallest_group=NO_SMALLEST_GROUP, today=TODAY
        )
    finally:
        bench.close()
    assert code == 0
    last = lines[-6:]
    assert last == [
        "ensemble_lines: 533 rows and 7 columns. Safe to print.",
        "ensemble_weeks: 8 rows and 5 columns. Safe to print.",
        "ensemble_weekly: 4264 rows and 7 columns. Safe to print.",
        "ensemble_stack_weights: 26 rows and 4 columns. Safe to print.",
        "ensemble_run: 1 rows and 24 columns. Safe to print.",
        "All 5 tables are tables of totals. No number was printed: a number from a tenth of "
        "the customers is not a result.",
    ]
    before_the_tables = lines[:-6]
    for line in before_the_tables:
        allowed = (*LINES_OF_THE_LOG, ON_A_SMALL_DISK)
        assert any(re.fullmatch(pattern, line) for pattern in allowed), line
    # Every kind of line is there, and each model is named when it learns: 8 in the
    # practice and 14 in the round.
    for pattern in LINES_OF_THE_LOG:
        assert any(re.fullmatch(pattern, line) for line in before_the_tables), pattern
    assert sum(": learned from" in line for line in lines) == 8 + 2 + 14
    assert not [line for line in lines if "BEGIN TABLE" in line or "top tenth" in line]
    # It names the weeks of round 1 and never calls them live weeks.
    assert "2020-02-12 to 2020-04-01" in lines[0]
    assert not [line for line in lines if "live week" in line]


def test_the_tables_are_printed_only_after_all_of_them_have_passed(rounds, monkeypatch):
    found = unchecked(rounds[1])
    monkeypatch.setattr(job, "work_out", lambda warehouse, number, say, today: found)

    lines: list[str] = []
    assert job.run(None, 1, say=lines.append, smallest_group=NO_SMALLEST_GROUP) == 0
    assert lines[-1] == "Printed 5 tables of round 1."
    log = "\n".join(lines)
    assert log.count("BEGIN TABLE ensemble_") == 5
    read_back = tables.tables_in_log(log, smallest_group=NO_SMALLEST_GROUP)
    assert read_back == tables.check_all(found, NO_SMALLEST_GROUP)

    # The made-up world has weeks in which a line finds fewer than ten buyers. With the
    # real rule on small groups, nothing at all is printed.
    assert min(row["top_tenth_customers_who_bought"] for row in rounds[1][WEEKLY]) < 10
    lines.clear()
    with pytest.raises(AnswersError, match="fewer than 10 customers"):
        job.run(None, 1, say=lines.append)
    assert lines == []
    with pytest.raises(AnswersError, match="fewer than 10 customers"):
        job.run(None, 1, say=lines.append, show=False)
    assert lines == []


def test_the_job_from_the_command_line(world, rounds, monkeypatch, capsys):
    monkeypatch.setenv("RETAIL_TEST_BENCH", str(world))
    asked: list[int] = []

    def instead(warehouse, number, say, today):
        asked.append(number)
        return unchecked(rounds[number])

    monkeypatch.setattr(job, "work_out", instead)
    # The made-up world has small counts, so the job stops and says why.
    assert job.main(["--target", "test_bench", "--round", "3"]) == 1
    said = capsys.readouterr().out
    assert said.startswith("Stopped: ensemble_") and "fewer than 10 customers" in said
    assert "BEGIN TABLE" not in said
    assert asked == [3]
    for wrong in (["--target", "test_bench", "--round", "4"], ["--round", "1"]):
        with pytest.raises(SystemExit):
            job.main(wrong)
    capsys.readouterr()


def test_only_the_full_data_is_shown(monkeypatch):
    shown: list[tuple[str, bool]] = []
    monkeypatch.setattr(job, "the_warehouse", lambda target: target)
    monkeypatch.setattr(
        job, "run", lambda warehouse, number, show: shown.append((warehouse, show)) or 0
    )
    for target in ("bigquery", "bigquery_sample", "test_bench"):
        assert job.main(["--target", target, "--round", "1"]) == 0
    assert shown == [("bigquery", True), ("bigquery_sample", False), ("test_bench", False)]


def test_the_chances_of_a_round_are_numbers_between_0_and_1(done):
    for chances, _ in done.values():
        for values in (*chances.of_models.values(), *chances.of_cascades.values()):
            assert values.dtype == np.float32 and len(values) == len(chances.rows)
            assert 0 <= values.min() <= values.max() <= 1
