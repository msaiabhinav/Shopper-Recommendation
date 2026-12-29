"""Step 3.1: the read-out of the voucher test, worked out a second time in plain Python.

The voucher test is another company's data, and no row of it is in the repository. So these
tests run on a made-up voucher test: a few dozen customers with the 86 columns of the real
files, where each group, each response and each of the 83 facts is chosen so that it sits on
one side or the other of a rule. The rows feed no result, no chart and no example of the
project.

dbt builds the two cleaned views and the three result tables from those rows on the test
bench. This file works every figure out again, in fractions, straight from the rows, and
compares the two. It tries the ranges on examples from the literature. It makes sure that a
small group says nothing and that a group nobody is in keeps its row. It tests the check of
the step on made-up tables. And it makes sure that no table has both the voucher test and
H&M's customers behind it.
"""

from __future__ import annotations

import json
import math
from fractions import Fraction
from pathlib import Path

import duckdb
import pytest
import yaml
from local_bench import (
    DBT_PROJECT,
    NEEDS_THE_SCORES,
    fill_raw_tables,
    made_up_facts,
    made_up_voucher_test,
    run_dbt,
    voucher_groups,
    voucher_rows,
)
from scipy.stats import binomtest

from retail.discount.voucher_test import COLUMNS, FACTS
from retail.reports import voucher_readout
from retail.reports.answers import SMALLEST_GROUP
from retail.reports.voucher_readout import (
    BALANCE_LINE,
    CANNOT_SAY,
    LOWERED,
    NO_EFFECT,
    NOT_ALIKE,
    PARTS,
    RAISED,
    RANDOM_PART,
    TARGETED_PART,
    VOUCHER_GROUPS,
    WITH_VOUCHER,
    WITHOUT_VOUCHER,
    Z_OF_95_PERCENT,
    ReadoutError,
    the_check,
)

# Everything of the voucher test that dbt builds, and nothing of H&M's tables. Since step
# 3.2 a job gives the customers of the test scores, and four tables are built from those.
# They are left out here with NEEDS_THE_SCORES: tests/test_voucher_rule.py builds them.
THE_VOUCHER_TEST = "source:voucher_test+"
TABLES = ("discount_readout", "discount_effect", "discount_balance")
Z = Z_OF_95_PERCENT

# ----------------------------------------------------------------------------------------
# A made-up voucher test
# ----------------------------------------------------------------------------------------

# Facts with a special pattern, by their place in the file. Every other fact follows the
# pattern of made_up_facts, which differs from fact to fact.
SAME_FOR_EVERYBODY = 2  # one value only: nothing to compare
SAME_DECIMAL_FOR_EVERYBODY = 5  # one value that a computer cannot add up exactly
TELLS_THE_GROUPS_APART = 3  # 1 with a voucher, 0 without
TELLS_THE_GROUPS_APART_IN_DECIMALS = 6  # 0.1 with a voucher, 0.3 without
FAR_APART = 1  # the customers with a voucher have clearly higher values
FLAT_IN_ONE_GROUP = 4  # one value with a voucher, several without


def facts_of(number: int, got_voucher: int) -> list[float]:
    """The 83 facts of one made-up customer of the random part."""
    facts = made_up_facts(number)
    facts[SAME_FOR_EVERYBODY] = 5.0
    facts[SAME_DECIMAL_FOR_EVERYBODY] = 0.1
    facts[TELLS_THE_GROUPS_APART] = float(got_voucher)
    facts[TELLS_THE_GROUPS_APART_IN_DECIMALS] = 0.1 if got_voucher else 0.3
    facts[FAR_APART] = (number % 5) / 2 + (1.5 if got_voucher else 0.0)
    facts[FLAT_IN_ONE_GROUP] = 2.0 if got_voucher else float(number % 3)
    return facts


def random_part(
    with_voucher: int, with_voucher_responded: int, without: int, without_responded: int
) -> list[tuple[str, ...]]:
    """The rows of a random part with groups of the given sizes."""
    return voucher_rows(
        (got_voucher, responded, facts_of(number, got_voucher))
        for number, (got_voucher, responded) in enumerate(
            voucher_groups(with_voucher, with_voucher_responded, without, without_responded)
        )
    )


def targeted_part(
    with_voucher: int, with_voucher_responded: int, without: int, without_responded: int
) -> list[tuple[str, ...]]:
    """The rows of a targeted part: the number of the row, the response and the group."""
    return [
        (str(number), str(responded), str(got_voucher))
        for number, (got_voucher, responded) in enumerate(
            voucher_groups(with_voucher, with_voucher_responded, without, without_responded)
        )
    ]


# The main world. In the random part every count is 10 or more. In the targeted part only 3
# of the 12 customers with a voucher did not respond, which the rule on small groups hides.
MAIN_WORLD = (random_part(30, 14, 26, 11), targeted_part(12, 9, 40, 10))
# A world in which 5 customers of the random part got no voucher.
SMALL_GROUP_WORLD = (random_part(30, 14, 5, 2), targeted_part(20, 10, 20, 10))
# A world in which every customer of the random part got a voucher, and nobody is in the
# targeted part at all.
EMPTY_GROUP_WORLD = (random_part(30, 14, 0, 0), [])

Row = dict[str, object]


def built(folder: Path, world: tuple[list, list], smallest_group: int) -> dict[str, list[Row]]:
    """Build the tables of the voucher test from a made-up world. Returns the three tables."""
    folder.mkdir(parents=True, exist_ok=True)
    database = folder / "bench.duckdb"
    fill_raw_tables(database, [], [], [], voucher_test=world)
    statuses = run_dbt(
        "build",
        database,
        folder,
        smallest_group,
        select=THE_VOUCHER_TEST,
        exclude=NEEDS_THE_SCORES,
    )
    assert {name for name, status in statuses.items() if status not in ("success", "pass")} == set()
    for table in (*TABLES, "stg_voucher_random", "stg_voucher_targeted"):
        assert statuses[table] == "success"
    with duckdb.connect(str(database), read_only=True) as bench:
        tables = {}
        for table in TABLES:
            found = bench.execute(f"select * from reporting.{table}")
            names = [column[0] for column in found.description]
            tables[table] = [dict(zip(names, row, strict=True)) for row in found.fetchall()]
    return tables


@pytest.fixture(scope="module")
def worlds(tmp_path_factory) -> dict[tuple[str, int], dict[str, list[Row]]]:
    """The three made-up worlds, each built with the rule on small groups off and on."""
    work = tmp_path_factory.mktemp("voucher_test")
    return {
        (name, smallest_group): built(work / f"{name}_{smallest_group}", world, smallest_group)
        for name, world in (
            ("main", MAIN_WORLD),
            ("small_group", SMALL_GROUP_WORLD),
            ("empty_group", EMPTY_GROUP_WORLD),
        )
        for smallest_group in (1, SMALLEST_GROUP)
    }


# ----------------------------------------------------------------------------------------
# The second calculation
# ----------------------------------------------------------------------------------------


def wilson(responded: int, customers: int) -> tuple[float, float]:
    """The Wilson score interval of a share, as the textbooks give it."""
    share = responded / customers
    middle = (share + Z * Z / (2 * customers)) / (1 + Z * Z / customers)
    reach = (
        Z
        * math.sqrt(share * (1 - share) / customers + Z * Z / (4 * customers * customers))
        / (1 + Z * Z / customers)
    )
    return max(middle - reach, 0.0), min(middle + reach, 1.0)


def newcombe(
    responded_1: int, customers_1: int, responded_0: int, customers_0: int
) -> tuple[float, float]:
    """Newcombe's range for the difference of two shares, from their two Wilson ranges."""
    share_1, share_0 = responded_1 / customers_1, responded_0 / customers_0
    lowest_1, highest_1 = wilson(responded_1, customers_1)
    lowest_0, highest_0 = wilson(responded_0, customers_0)
    difference = share_1 - share_0
    return (
        difference - math.sqrt((share_1 - lowest_1) ** 2 + (highest_0 - share_0) ** 2),
        difference + math.sqrt((highest_1 - share_1) ** 2 + (share_0 - lowest_0) ** 2),
    )


def may_be_shown(count: int, smallest_group: int) -> bool:
    return count == 0 or count >= smallest_group


def counted(rows: list[tuple[str, ...]], got_voucher: int) -> tuple[int, int]:
    """The customers of one group and how many of them responded. A row starts with its
    number, then the response, then the group."""
    of_the_group = [row for row in rows if int(row[2]) == got_voucher]
    return len(of_the_group), sum(int(row[1]) for row in of_the_group)


def second_readout(world: tuple[list, list], smallest_group: int) -> list[Row]:
    """discount_readout, counted row by row."""
    table = []
    for part, rows in zip(PARTS, world, strict=True):
        for group, got_voucher in ((WITH_VOUCHER, 1), (WITHOUT_VOUCHER, 0)):
            customers, responded = counted(rows, got_voucher)
            shown = all(
                may_be_shown(count, smallest_group)
                for count in (customers, responded, customers - responded)
            )
            row: Row = {
                "part_order": part,
                "part": PARTS[part],
                "group_order": group,
                "voucher_group": VOUCHER_GROUPS[group],
                "customers": customers if shown else None,
                "customers_who_responded": responded if shown else None,
                "share_responded": None,
                "share_lowest": None,
                "share_highest": None,
            }
            if shown and customers:
                row["share_responded"] = responded / customers
                row["share_lowest"], row["share_highest"] = wilson(responded, customers)
            table.append(row)
    return table


def second_effect(readout: list[Row]) -> list[Row]:
    """discount_effect, from the rows of the second read-out."""
    table = []
    for part in PARTS:
        with_voucher, without = (
            next(row for row in readout if (row["part_order"], row["group_order"]) == (part, group))
            for group in (WITH_VOUCHER, WITHOUT_VOUCHER)
        )
        row: Row = {
            "part_order": part,
            "part": PARTS[part],
            "customers": None,
            "share_of_customers_with_voucher": None,
            "share_with_voucher": with_voucher["share_responded"],
            "share_without_voucher": without["share_responded"],
            "difference": None,
            "difference_lowest": None,
            "difference_highest": None,
        }
        if None not in (with_voucher["customers"], without["customers"]):
            row["customers"] = with_voucher["customers"] + without["customers"]
            if row["customers"]:
                row["share_of_customers_with_voucher"] = (
                    with_voucher["customers"] / row["customers"]
                )
        if None not in (with_voucher["share_responded"], without["share_responded"]):
            row["difference"] = with_voucher["share_responded"] - without["share_responded"]
            row["difference_lowest"], row["difference_highest"] = newcombe(
                with_voucher["customers_who_responded"],
                with_voucher["customers"],
                without["customers_who_responded"],
                without["customers"],
            )
        table.append(row)
    return table


def average(values: list[Fraction]) -> Fraction:
    return sum(values, Fraction(0)) / len(values)


def variance(values: list[Fraction]) -> Fraction | None:
    """The variance of a sample, in fractions: exact, whatever the order of adding."""
    if len(values) < 2:
        return None
    middle = average(values)
    return sum(((value - middle) ** 2 for value in values), Fraction(0)) / (len(values) - 1)


def second_balance(random_rows: list[tuple[str, ...]], smallest_group: int) -> list[Row]:
    """discount_balance, fact by fact, in fractions."""
    with_voucher = [row for row in random_rows if int(row[2]) == 1]
    without = [row for row in random_rows if int(row[2]) == 0]
    shown = may_be_shown(len(with_voucher), smallest_group) and may_be_shown(
        len(without), smallest_group
    )
    table = []
    for number, fact in enumerate(FACTS):
        place = COLUMNS.index(fact)
        values_1 = [Fraction(row[place]) for row in with_voucher]
        values_0 = [Fraction(row[place]) for row in without]
        row: Row = {
            "fact_order": number + 1,
            "fact": fact,
            "different_values": len(set(values_1) | set(values_0)) if shown else None,
            "standardised_difference": None,
            "difference_in_standard_errors": None,
        }
        spread_in_a_group = len(set(values_1)) > 1 or len(set(values_0)) > 1
        variances = (variance(values_1), variance(values_0))
        if shown and spread_in_a_group and None not in variances:
            difference = float(average(values_1) - average(values_0))
            spread = math.sqrt(float((variances[0] + variances[1]) / 2))
            standard_error = math.sqrt(
                float(variances[0] / len(values_1) + variances[1] / len(values_0))
            )
            row["standardised_difference"] = difference / spread
            row["difference_in_standard_errors"] = difference / standard_error
        table.append(row)
    return table


def same(found: list[Row], expected: list[Row], keys: tuple[str, ...], close: dict[str, float]):
    """Compare a table of dbt with the second calculation, row by row and column by column.

    close names the columns of decimal numbers and how far each may be off. Every other
    column has to be exactly equal.
    """
    by_key = {tuple(row[key] for key in keys): row for row in found}
    assert len(by_key) == len(found) == len(expected)
    for row in expected:
        other = by_key[tuple(row[key] for key in keys)]
        assert set(other) == set(row)
        for name, value in row.items():
            if name in close and value is not None:
                assert other[name] == pytest.approx(value, abs=close[name]), (row, name)
            else:
                assert other[name] == value, (row, name)


TINY = 1e-12
CLOSE_IN_THE_READOUT = dict.fromkeys(("share_responded", "share_lowest", "share_highest"), TINY)
CLOSE_IN_THE_EFFECT = dict.fromkeys(
    (
        "share_of_customers_with_voucher",
        "share_with_voucher",
        "share_without_voucher",
        "difference",
        "difference_lowest",
        "difference_highest",
    ),
    TINY,
)
# The table rounds its two figures to six and to four places.
CLOSE_IN_THE_BALANCE = {"standardised_difference": 6e-7, "difference_in_standard_errors": 6e-5}

WORLDS = {
    "main": MAIN_WORLD,
    "small_group": SMALL_GROUP_WORLD,
    "empty_group": EMPTY_GROUP_WORLD,
}
EVERY_WORLD = [(name, smallest) for name in WORLDS for smallest in (1, SMALLEST_GROUP)]


@pytest.mark.parametrize(("name", "smallest_group"), EVERY_WORLD)
def test_the_read_out_is_what_a_second_count_gives(worlds, name, smallest_group):
    expected = second_readout(WORLDS[name], smallest_group)
    same(
        worlds[name, smallest_group]["discount_readout"],
        expected,
        ("part_order", "group_order"),
        CLOSE_IN_THE_READOUT,
    )


@pytest.mark.parametrize(("name", "smallest_group"), EVERY_WORLD)
def test_the_effect_is_what_a_second_count_gives(worlds, name, smallest_group):
    expected = second_effect(second_readout(WORLDS[name], smallest_group))
    same(
        worlds[name, smallest_group]["discount_effect"],
        expected,
        ("part_order",),
        CLOSE_IN_THE_EFFECT,
    )


@pytest.mark.parametrize(("name", "smallest_group"), EVERY_WORLD)
def test_the_balance_is_what_a_second_count_gives(worlds, name, smallest_group):
    expected = second_balance(WORLDS[name][0], smallest_group)
    same(
        worlds[name, smallest_group]["discount_balance"],
        expected,
        ("fact_order",),
        CLOSE_IN_THE_BALANCE,
    )


def test_the_made_up_world_sits_on_both_sides_of_the_rules():
    """The second calculation is only a test if the made-up rows reach every rule."""
    readout = second_readout(MAIN_WORLD, SMALLEST_GROUP)
    # With the rule on, one group of the targeted part says nothing, and the other three
    # rows of the table do.
    assert [row["customers"] for row in readout] == [30, 26, None, 40]
    assert [row["customers"] for row in second_readout(MAIN_WORLD, 1)] == [30, 26, 12, 40]
    balance = {row["fact"]: row for row in second_balance(MAIN_WORLD[0], 1)}
    for place in (SAME_FOR_EVERYBODY, SAME_DECIMAL_FOR_EVERYBODY):
        assert balance[f"f{place}"]["different_values"] == 1
        assert balance[f"f{place}"]["standardised_difference"] is None
    for place in (TELLS_THE_GROUPS_APART, TELLS_THE_GROUPS_APART_IN_DECIMALS):
        assert balance[f"f{place}"]["different_values"] == 2
        assert balance[f"f{place}"]["standardised_difference"] is None
    assert balance[f"f{FAR_APART}"]["standardised_difference"] > 1
    assert balance[f"f{FLAT_IN_ONE_GROUP}"]["standardised_difference"] is not None
    # Facts on both sides of the line, and facts that point each way.
    sizes = [
        row["standardised_difference"]
        for row in balance.values()
        if row["standardised_difference"] is not None
    ]
    assert any(abs(size) > BALANCE_LINE for size in sizes)
    assert any(0 < abs(size) < BALANCE_LINE for size in sizes)
    assert any(size > 0 for size in sizes) and any(size < 0 for size in sizes)


# ----------------------------------------------------------------------------------------
# The ranges
# ----------------------------------------------------------------------------------------


def test_the_two_ranges_give_the_figures_of_the_literature():
    """Newcombe's two papers of 1998 work both ranges out for an example each.

    A share: 81 of 263. A difference: 56 of 70 against 48 of 80. The papers give four places.
    """
    assert [round(end, 4) for end in wilson(81, 263)] == [0.2553, 0.3662]
    assert [round(end, 4) for end in newcombe(56, 70, 48, 80)] == [0.0524, 0.3339]


@pytest.mark.parametrize(
    ("responded", "customers"), [(0, 12), (12, 12), (1, 1000), (14, 30), (4321, 98765)]
)
def test_the_range_of_a_share_is_the_one_scipy_gives(responded, customers):
    """A second program works the Wilson range out in its own way."""
    theirs = binomtest(responded, customers).proportion_ci(confidence_level=0.95, method="wilson")
    assert wilson(responded, customers) == pytest.approx((theirs.low, theirs.high), abs=1e-12)


def test_the_range_of_a_share_stays_between_nothing_and_everybody():
    """If nobody responded, the range starts at nothing, and if everybody did, it ends at
    everybody. A computer can miss either end by a hair, but never to the outside."""
    lowest, highest = wilson(0, 12)
    assert 0 <= lowest < 1e-15 and 0.2 < highest < 0.3
    lowest, highest = wilson(12, 12)
    assert 1 - 1e-15 < highest <= 1 and 0.7 < lowest < 0.8


def test_the_settings_are_those_of_dbt():
    """The number that belongs to 95 percent and the number of facts stand in two places."""
    settings = yaml.safe_load((DBT_PROJECT / "dbt_project.yml").read_text(encoding="utf-8"))["vars"]
    assert settings["z_of_95_percent"] == Z_OF_95_PERCENT
    assert settings["voucher_test_facts"] == voucher_readout.FACTS == len(FACTS)
    # 95 percent of a bell curve lie within so many standard deviations of its middle.
    assert math.erf(Z_OF_95_PERCENT / math.sqrt(2)) == pytest.approx(
        voucher_readout.CONFIDENCE / 100, abs=1e-12
    )
    assert voucher_readout.SHARE_BEYOND_CHANCE == pytest.approx(0.05)


def test_the_names_are_those_of_the_tables(worlds):
    tables = worlds["main", 1]
    assert {(row["part_order"], row["part"]) for row in tables["discount_readout"]} == set(
        PARTS.items()
    )
    assert {
        (row["group_order"], row["voucher_group"]) for row in tables["discount_readout"]
    } == set(VOUCHER_GROUPS.items())
    assert {(row["part_order"], row["part"]) for row in tables["discount_effect"]} == set(
        PARTS.items()
    )
    assert [
        row["fact"] for row in sorted(tables["discount_balance"], key=lambda r: r["fact_order"])
    ] == list(FACTS)


# ----------------------------------------------------------------------------------------
# Small groups and empty groups
# ----------------------------------------------------------------------------------------


def test_a_small_group_says_nothing(worlds):
    """Five customers of the random part got no voucher. With the rule on, the table says
    nothing about them, nothing about the effect, and nothing about any fact."""
    hidden = worlds["small_group", SMALLEST_GROUP]
    row = next(
        row
        for row in hidden["discount_readout"]
        if (row["part_order"], row["group_order"]) == (RANDOM_PART, WITHOUT_VOUCHER)
    )
    assert [row[name] for name in row if name.startswith(("customers", "share"))] == [None] * 5
    effect = next(row for row in hidden["discount_effect"] if row["part_order"] == RANDOM_PART)
    assert effect["customers"] is None and effect["difference"] is None
    assert effect["share_with_voucher"] is not None
    assert all(
        row["different_values"] is None and row["standardised_difference"] is None
        for row in hidden["discount_balance"]
    )
    assert the_check(hidden).verdict == CANNOT_SAY
    # With the rule off the same world shows all of it.
    shown = worlds["small_group", 1]
    assert all(row["customers"] is not None for row in shown["discount_readout"])
    assert the_check(shown).verdict != CANNOT_SAY


def test_the_count_of_those_who_did_not_respond_is_guarded_too(worlds):
    """12 customers, 9 of whom responded: both counts may be shown, but together they give
    away that 3 did not respond. So the row says nothing, and neither does its effect."""
    readout = worlds["main", SMALLEST_GROUP]["discount_readout"]
    row = next(
        row
        for row in readout
        if (row["part_order"], row["group_order"]) == (TARGETED_PART, WITH_VOUCHER)
    )
    assert row["customers"] is None and row["customers_who_responded"] is None
    effect = next(
        row
        for row in worlds["main", SMALLEST_GROUP]["discount_effect"]
        if row["part_order"] == TARGETED_PART
    )
    assert effect["customers"] is None and effect["difference"] is None
    # No count of the two tables is a count of 1 to 9 customers.
    for table in ("discount_readout", "discount_effect"):
        for row in worlds["main", SMALLEST_GROUP][table]:
            for name, value in row.items():
                if "customers" in name and isinstance(value, int):
                    assert value == 0 or value >= SMALLEST_GROUP


@pytest.mark.parametrize("smallest_group", [1, SMALLEST_GROUP])
def test_a_group_that_nobody_is_in_keeps_its_row(worlds, smallest_group):
    tables = worlds["empty_group", smallest_group]
    by_group = {(row["part_order"], row["group_order"]): row for row in tables["discount_readout"]}
    assert len(by_group) == 4
    nobody = by_group[RANDOM_PART, WITHOUT_VOUCHER]
    assert (nobody["customers"], nobody["customers_who_responded"]) == (0, 0)
    assert nobody["share_responded"] is None and nobody["share_lowest"] is None
    assert nobody["share_highest"] is None
    # Nobody at all is in the targeted part of this world.
    assert by_group[TARGETED_PART, WITH_VOUCHER]["customers"] == 0
    effect = {row["part_order"]: row for row in tables["discount_effect"]}
    assert effect[RANDOM_PART]["customers"] == 30
    assert effect[RANDOM_PART]["share_of_customers_with_voucher"] == 1
    assert effect[RANDOM_PART]["difference"] is None
    assert effect[TARGETED_PART]["customers"] == 0
    assert effect[TARGETED_PART]["share_of_customers_with_voucher"] is None
    # A fact still says how many values it takes, and nothing can be compared.
    assert len(tables["discount_balance"]) == len(FACTS)
    assert all(row["standardised_difference"] is None for row in tables["discount_balance"])
    assert the_check(tables).verdict == CANNOT_SAY


def test_the_voucher_test_of_every_bench_hides_nothing():
    """Every other test bench gets a small voucher test of its own. Its groups are large
    enough for the rule on small groups, so that the three tables are full there."""
    random_rows, targeted_rows = made_up_voucher_test()
    for row in second_readout((random_rows, targeted_rows), SMALLEST_GROUP):
        assert row["customers"] >= SMALLEST_GROUP
        assert row["customers_who_responded"] >= SMALLEST_GROUP
        assert row["customers"] - row["customers_who_responded"] >= SMALLEST_GROUP
    assert all(len(row) == len(COLUMNS) for row in random_rows)
    assert all(len(row) == 3 for row in targeted_rows)


# ----------------------------------------------------------------------------------------
# The voucher test stays apart from H&M's customers
# ----------------------------------------------------------------------------------------


def test_no_table_has_both_the_voucher_test_and_h_and_m_behind_it(tmp_path):
    """The voucher test is another company's data. dbt writes down which table is built
    from which, and no table may be built from both.

    Since step 3.2 a job reads the voucher test and writes two tables into the dataset of
    the model jobs. Those two count as tables of the voucher test here, and every other
    table of that dataset as one of H&M's.
    """
    database = tmp_path / "bench.duckdb"
    fill_raw_tables(database, [], [], [])
    statuses = run_dbt(
        "build", database, tmp_path, select=THE_VOUCHER_TEST, exclude=NEEDS_THE_SCORES
    )
    assert statuses
    plan = json.loads((tmp_path / "target" / "manifest.json").read_text(encoding="utf-8"))
    sources = {
        name: (about["source_name"], about["name"]) for name, about in plan["sources"].items()
    }
    assert {dataset for dataset, _ in sources.values()} == {"raw", "ml", "voucher_test"}

    from retail.discount.learn_voucher_rule import TABLES as WRITTEN_BY_THE_VOUCHER_JOB

    assert WRITTEN_BY_THE_VOUCHER_JOB == ("voucher_scores", "voucher_run")

    def is_of_the_voucher_test(source: tuple[str, str]) -> bool:
        dataset, table = source
        return dataset == "voucher_test" or (
            dataset == "ml" and table in WRITTEN_BY_THE_VOUCHER_JOB
        )

    assert sum(is_of_the_voucher_test(source) for source in sources.values()) == 4

    def sources_behind(name: str) -> set[tuple[str, str]]:
        found = set()
        for parent in plan["parent_map"][name]:
            found |= {sources[parent]} if parent in sources else sources_behind(parent)
        return found

    built_from_the_voucher_test = set()
    for name in plan["nodes"]:
        behind = sources_behind(name)
        if any(is_of_the_voucher_test(source) for source in behind):
            # Nothing of H&M's stands behind it: no raw table, and no table of another job.
            assert all(is_of_the_voucher_test(source) for source in behind), name
            built_from_the_voucher_test.add(plan["nodes"][name]["name"])
    assert {
        "stg_voucher_random",
        "stg_voucher_targeted",
        *TABLES,
        # Step 3.2.
        "stg_voucher_random_as_written",
        "dim_voucher_customers",
        "voucher_model_inputs",
        "voucher_rule",
        "voucher_rule_check",
        "voucher_rule_by_tenth",
        "voucher_rule_model",
        "voucher_same_facts",
        "voucher_effect_within_facts",
    } <= built_from_the_voucher_test
    # The voucher test has a dataset of its own.
    datasets = {
        about["schema"]
        for about in plan["sources"].values()
        if about["source_name"] == "voucher_test"
    }
    assert datasets == {"raw_voucher_test"}


# ----------------------------------------------------------------------------------------
# The check of the step, on made-up tables
# ----------------------------------------------------------------------------------------


def made_up_tables(
    with_voucher: tuple[int, int] = (2000, 300),
    without: tuple[int, int] = (2000, 200),
    balance: dict[str, tuple[float | None, float | None, int]] | None = None,
) -> dict[str, list[Row]]:
    """Three tables as dbt would build them, for a random part with the given groups.

    balance names facts that differ from the others: the standardised difference, the
    difference in standard errors and the number of different values. Every other fact
    differs by a hair, as chance would have it.
    """
    world = (
        [
            (str(number), str(responded), str(got_voucher))
            for number, (got_voucher, responded) in enumerate(
                voucher_groups(with_voucher[0], with_voucher[1], without[0], without[1])
            )
        ],
        targeted_part(40, 20, 60, 12),
    )
    readout = second_readout(world, SMALLEST_GROUP)
    facts = []
    for number, fact in enumerate(FACTS):
        size, errors, values = (balance or {}).get(fact, (0.004, 0.13, 7))
        facts.append(
            {
                "fact_order": number + 1,
                "fact": fact,
                "different_values": values,
                "standardised_difference": size,
                "difference_in_standard_errors": errors,
            }
        )
    return {
        "discount_readout": readout,
        "discount_effect": second_effect(readout),
        "discount_balance": facts,
    }


def test_the_check_says_that_the_voucher_raised_the_response():
    check = the_check(made_up_tables())
    assert check.balance.alike and check.effect.lowest > 0
    assert check.verdict == RAISED
    assert check.effect.difference == pytest.approx(0.05)


def test_the_check_says_that_the_voucher_lowered_the_response():
    check = the_check(made_up_tables(with_voucher=(2000, 200), without=(2000, 300)))
    assert check.effect.highest < 0
    assert check.verdict == LOWERED


def test_the_check_shows_no_effect_when_the_range_holds_zero():
    """One more response of 2,000 customers: the range of the difference reaches to both
    sides of zero, so the test shows no effect either way."""
    check = the_check(made_up_tables(with_voucher=(2000, 201), without=(2000, 200)))
    assert check.effect.difference > 0 and check.effect.lowest < 0 < check.effect.highest
    assert check.verdict == NO_EFFECT
    check = the_check(made_up_tables(with_voucher=(2000, 200), without=(2000, 201)))
    assert check.effect.difference < 0
    assert check.verdict == NO_EFFECT


def test_the_balance_comes_first():
    """A clear difference in the response counts for nothing if the groups are not alike."""
    tables = made_up_tables(balance={"f7": (BALANCE_LINE + 0.01, 3.2, 40)})
    check = the_check(tables)
    assert check.effect.lowest > 0
    assert check.balance.beyond_the_line == ("f7",) and not check.balance.alike
    assert check.verdict == NOT_ALIKE
    # The line itself is still alike, in either direction.
    for size in (BALANCE_LINE, -BALANCE_LINE):
        on_the_line = the_check(made_up_tables(balance={"f7": (size, 3.2, 40)}))
        assert on_the_line.balance.alike and on_the_line.verdict == RAISED
    below = the_check(made_up_tables(balance={"f7": (-BALANCE_LINE - 0.01, -3.2, 40)}))
    assert below.balance.beyond_the_line == ("f7",) and below.verdict == NOT_ALIKE


def test_a_fact_that_tells_the_groups_apart_is_beyond_any_line():
    """One value with a voucher and another without: such a fact has no standardised
    difference, and the groups could not be less alike in it."""
    check = the_check(made_up_tables(balance={"f3": (None, None, 2)}))
    assert check.balance.telling_the_groups_apart == ("f3",)
    assert check.balance.compared == len(FACTS) - 1
    assert not check.balance.alike and check.verdict == NOT_ALIKE
    # A fact with one value only is left out and breaks nothing.
    check = the_check(made_up_tables(balance={"f3": (None, None, 1)}))
    assert check.balance.with_one_value == 1 and check.balance.telling_the_groups_apart == ()
    assert check.balance.alike and check.verdict == RAISED


def test_the_balance_names_the_largest_difference_and_counts_what_is_beyond_chance():
    tables = made_up_tables(
        balance={
            "f10": (-0.031, -2.4, 12),
            "f11": (0.031, 2.4, 12),
            "f12": (0.02, 1.97, 12),
            "f13": (0.019, 1.95, 12),
            "f14": (None, None, 1),
        }
    )
    balance = the_check(tables).balance
    assert (balance.facts, balance.compared, balance.with_one_value) == (83, 82, 1)
    # Two facts are level. The first in the file is named.
    assert (balance.largest, balance.largest_fact) == (0.031, "f10")
    assert balance.beyond_chance == 3
    assert balance.expected_beyond_chance == pytest.approx(4.1)
    assert balance.alike


def test_what_chance_alone_gives():
    """Of 83 facts that have nothing to do with each other, chance puts 9 or fewer beyond
    its limit in 99 of 100 draws."""
    assert voucher_readout.most_by_chance(83) == 9
    assert voucher_readout.most_by_chance(0) == 0
    assert voucher_readout.most_by_chance(1) == 1
    # A second way to count: add up the chances of 0 to 9 facts.
    within = sum(math.comb(83, count) * 0.05**count * 0.95 ** (83 - count) for count in range(10))
    assert 0.99 <= within < 0.995
    assert within - math.comb(83, 9) * 0.05**9 * 0.95**74 < 0.99


def test_the_check_cannot_say_anything_without_its_figures():
    tables = made_up_tables(with_voucher=(2000, 300), without=(5, 2))
    assert the_check(tables).verdict == CANNOT_SAY
    tables = made_up_tables()
    for row in tables["discount_balance"]:
        row["different_values"] = row["standardised_difference"] = None
        row["difference_in_standard_errors"] = None
    assert the_check(tables).verdict == CANNOT_SAY


def test_the_check_refuses_tables_in_another_form():
    tables = made_up_tables()
    tables["discount_balance"] = tables["discount_balance"][:-1]
    with pytest.raises(ReadoutError, match="83 facts"):
        the_check(tables)
    tables = made_up_tables()
    tables["discount_balance"][4]["difference_in_standard_errors"] = None
    with pytest.raises(ReadoutError, match="one figure of f4"):
        the_check(tables)
    tables = made_up_tables()
    tables["discount_readout"][0]["part"] = "Another part"
    with pytest.raises(ReadoutError, match="names a part"):
        the_check(tables)
    tables = made_up_tables()
    tables["discount_effect"] = tables["discount_effect"][:1]
    with pytest.raises(ReadoutError, match="each part once"):
        the_check(tables)
    tables = made_up_tables()
    tables["discount_readout"] = tables["discount_readout"][:3]
    with pytest.raises(ReadoutError, match="each part with each group once"):
        the_check(tables)
