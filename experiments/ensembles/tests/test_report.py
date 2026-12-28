"""The page of the results, written from made-up tables for every outcome.

Every number here is made up (made_up_rounds.py). The tests ask whether the page says what
the tables say, whatever the tables say.
"""

from __future__ import annotations

import pytest
from made_up_rounds import (
    made_up_rounds,
    made_up_tables,
    source_of,
    the_product_agrees_with,
)

from experiments.ensembles import report, report_charts, tables
from experiments.ensembles.plan import (
    A_COMBINATION,
    BAG,
    CASCADE,
    CHANCES,
    PLACES,
    STACK,
    WAYS,
    WEIGHTED,
    earns_its_place,
    the_lines,
    the_rounds,
)
from experiments.ensembles.report import (
    HEADLINE_NO,
    HEADLINE_YES,
    as_scored,
    line_named,
    needed,
    outcome_of,
    render,
)
from retail.reports.findings import MINUS, FindingsError

NETWORK = "Neural network, 3 layers"
PAIR = "Chances: N3 XG"


def page(more: dict | None = None) -> str:
    rounds = made_up_rounds(more)
    return render(rounds, the_product_agrees_with(rounds))


def flat(text: str) -> str:
    """A page without its line breaks, so that a sentence can be looked for."""
    return " ".join(text.split())


def in_every_round(name: str, buyers: int) -> dict:
    """Extra buyers for one line in every week of every round."""
    return {number: {name: buyers} for number in the_rounds()}


def set_found(rounds, number: int, name: str, total: int) -> None:
    """Change the count of one line in the first week so that its round adds up to total."""
    scored, line = rounds[number], line_named(name)
    row = scored.weekly[line.order][scored.weeks[0]]
    row["top_tenth_customers_who_bought"] += total - scored.found(line)
    assert scored.found(line) == total


# ----------------------------------------------------------------------------------------
# The verdict
# ----------------------------------------------------------------------------------------


def test_a_combination_that_clears_the_bar_in_every_round_earns_its_place():
    text = page(in_every_round(PAIR, 120))
    assert f"**{HEADLINE_YES}.**" in text and HEADLINE_NO not in text
    assert f'**The best combination** on the selection weeks is "{PAIR}"' in text
    assert "the average of the chances of the network with 3 layers and XGBoost" in text
    assert text.count("| yes |") == 3 and "| no |" not in text
    assert "is worth its extra work" in flat(text)
    assert "Whether the product uses it is the owner's decision." in flat(text)
    assert (
        f'1 combination cleared the bar in all three rounds: "{PAIR}". It is the best '
        "combination of the selection weeks. The same combination also found the most buyers "
        "of all on the judging weeks and on the live weeks."
    ) in flat(text)


def test_a_small_lead_in_every_round_is_a_no():
    # As the made-up rounds come: the network from several starts is a little ahead.
    text = page()
    assert f"**{HEADLINE_NO}.**" in text and HEADLINE_YES not in text
    assert "found a few more buyers than the best single model in every round" in flat(text)
    assert "| no |" in text and "| yes |" not in text
    assert "For the product nothing changes." in flat(text)
    assert "The best model of step 2.2 stays." in flat(text)
    assert "No combination cleared the bar in all three rounds." in flat(text)
    assert "to show how the first place moves from one set of weeks to the next" in flat(text)


def test_clearing_the_bar_on_the_selection_weeks_alone_is_a_no():
    text = page({1: {PAIR: 120}})
    assert f"**{HEADLINE_NO}.**" in text
    assert (
        "cleared the bar on the selection weeks, but not on the judging weeks and the live weeks"
        in flat(text)
    )
    assert "So by the rule the answer is no." in text
    assert text.count("| yes |") == 1 and text.count("| no |") == 2


def test_a_lead_on_some_weeks_only_is_told_as_it_is():
    text = flat(page({1: {PAIR: 40}}))
    assert f"**{HEADLINE_NO}.**" in text
    assert "found a few more buyers than the best single model on the selection weeks" in text
    assert "In the other weeks it found no more than the single model." in text


def test_a_combination_that_is_never_ahead_is_told_as_it_is():
    text = flat(page(in_every_round(NETWORK, 200)))
    assert f"**{HEADLINE_NO}.**" in text
    assert "found no more buyers than the best single model in any round" in text
    # The page still says by how much it was behind.
    assert "fewer, which is" in text


def test_the_bar_is_one_more_buyer_in_every_thousand_and_not_one_fewer():
    rounds = made_up_rounds(in_every_round(PAIR, 120))
    single = rounds[2].found(line_named(NETWORK))
    bar = needed(rounds[2].buyers)
    assert (bar - 1) * 1000 < rounds[2].buyers <= bar * 1000

    set_found(rounds, 2, PAIR, single + bar)
    outcome = outcome_of(rounds)
    assert outcome.combination.name == PAIR and outcome.single.name == NETWORK
    assert outcome.earned == {1: True, 2: True, 3: True} and outcome.verdict

    set_found(rounds, 2, PAIR, single + bar - 1)
    outcome = outcome_of(rounds)
    assert outcome.earned == {1: True, 2: False, 3: True} and not outcome.verdict
    text = render(rounds, the_product_agrees_with(rounds))
    assert f"**{HEADLINE_NO}.**" in text
    assert f"| Judging weeks | {rounds[2].buyers:,} |" in text
    assert f"| +{bar - 1:,} | +1.0 |" in text


def test_the_two_lines_are_named_on_the_selection_weeks_only():
    # Another combination is far ahead on the later weeks. It is not the one that is judged.
    other = "Places: N3 LG"
    rounds = made_up_rounds({1: {PAIR: 120}, 2: {other: 500}, 3: {other: 500}})
    outcome = outcome_of(rounds)
    assert outcome.combination.name == PAIR
    assert outcome.earned == {1: True, 2: False, 3: False}
    text = flat(render(rounds, the_product_agrees_with(rounds)))
    assert f'The combination that found the most buyers on the judging weeks is "{other}"' in text
    # Another start of the network that is luckier does not move the bar either.
    rounds = made_up_rounds({1: {"Neural network, 3 layers, start 2": 300}})
    assert outcome_of(rounds).single.name == NETWORK


# ----------------------------------------------------------------------------------------
# The first place among the single models
# ----------------------------------------------------------------------------------------

LIGHTGBM = "LightGBM, 500 trees"
XGBOOST = "XGBoost, 500 trees"
START_2 = "Neural network, 3 layers, start 2"
START_3 = "Neural network, 3 layers, start 3"
AGAIN = (
    "It found the most buyers of the 8 single models again on the judging weeks and on the "
    "live weeks."
)


def test_a_single_model_that_stays_first_is_said_to_have_held():
    # As the made-up rounds come: the network is first in every round, from every start.
    text = flat(page())
    assert f'"{NETWORK}" was named as the single model to beat on the selection weeks.' in text
    assert f'more buyers than the next single model, "{XGBOOST}".' in text
    assert "From none of its 5 random starts did the same model find fewer buyers there" in text
    assert f'**Which single model is first:** "{NETWORK}" was named on the selection' in text
    assert text.count(AGAIN) == 2
    assert "The first place among the single models held." in text
    assert "none of its 5 random starts fell behind the next single model" in text
    assert "is not firm" not in text and "It did not stay first" not in text
    assert "is known only afterwards" not in text
    # The table of the best combinations counts against that same model twice.
    assert "so the last two lines of the table repeat the first two" in text
    counts = [line for line in page().splitlines() if line.startswith("| Found more buyers")]
    again = [line for line in page().splitlines() if line.startswith("| Cleared the bar")]
    assert len(counts) == 2 and counts[0].split("|")[2:] == counts[1].split("|")[2:]
    assert len(again) == 2 and again[0].split("|")[2:] == again[1].split("|")[2:]


def test_single_models_that_are_ahead_later_are_named():
    rounds = made_up_rounds({2: {LIGHTGBM: 100, XGBOOST: 80}})
    outcome = outcome_of(rounds)
    assert outcome.single.name == NETWORK
    second = rounds[2]
    network, lightgbm, xgboost = (
        second.found(line_named(name)) for name in (NETWORK, LIGHTGBM, XGBOOST)
    )
    assert xgboost > lightgbm > network
    text = flat(render(rounds, the_product_agrees_with(rounds)))
    assert (
        "It did not stay first: on the judging weeks 2 of the other 7 single models found "
        "more buyers than it, and on the live weeks none."
    ) in text
    assert (
        "It was not the single model with the most buyers in every round: on the judging "
        f'weeks "{XGBOOST}" found {xgboost - network:,} more buyers than it and '
        f'"{LIGHTGBM}" {lightgbm - network:,} more, and on the live weeks it found the '
        "most buyers of the 8 single models again."
    ) in text
    # The combination is set against the single model with the most buyers of each round.
    combo = second.found(outcome.combination)
    assert "is known only afterwards, so it is a harder bar than the one of the rule" in text
    assert f"{report.more_or_fewer(combo, xgboost)} on the judging weeks" in text
    assert "The first place among the single models is not firm." in text
    assert "but other single models found more buyers than it on the judging weeks. So" in text
    # Neither was ahead by as much as the experiment asks of a combination.
    assert not earns_its_place(xgboost, network, second.buyers)
    assert "It gives no reason to change the model of the product either" in text
    assert "is for the owner to decide" not in text
    assert "The best model of step 2.2 stays." in text
    # The table of the best combinations counts against the best single model of each round.
    assert (
        "The last two lines of the table set every combination against the single model that "
        f'found the most buyers in the round itself: "{NETWORK}" on the selection weeks, '
        f'"{XGBOOST}" on the judging weeks and "{NETWORK}" on the live weeks. That model is '
        "known only afterwards, so the rule does not use it."
    ) in text
    combos = report.combinations()
    ahead_of_the_network = sum(1 for line in combos if second.found(line) > network)
    ahead_of_the_most = sum(1 for line in combos if second.found(line) > xgboost)
    assert ahead_of_the_most < ahead_of_the_network
    page_text = render(rounds, the_product_agrees_with(rounds))
    first_row, _, third_row, _ = [
        line
        for line in page_text.splitlines()
        if line.startswith(("| Found more buyers", "| Cleared the bar"))
    ]
    assert first_row.split("|")[3].strip() == str(ahead_of_the_network)
    assert third_row.split("|")[3].strip() == str(ahead_of_the_most)


def test_a_single_model_far_ahead_later_is_left_to_the_owner():
    rounds = made_up_rounds({3: {LIGHTGBM: 200}})
    third = rounds[3]
    network, lightgbm = third.found(line_named(NETWORK)), third.found(line_named(LIGHTGBM))
    assert earns_its_place(lightgbm, network, third.buyers)
    text = flat(render(rounds, the_product_agrees_with(rounds)))
    assert (
        "It did not stay first: on the judging weeks none of the other 7 single models "
        "found more buyers than it, and on the live weeks 1."
    ) in text
    assert "The first place among the single models is not firm." in text
    assert (
        f'On the live weeks "{LIGHTGBM}" found {lightgbm - network:,} more buyers than it'
    ) in text
    assert "Whether it changes the model of the product is for the owner to decide" in text
    assert "It gives no reason to change the model of the product either" not in text
    # The point before it does not say that the model stays: that is the owner's to say.
    assert "So no combination goes into the product." in text
    assert "The best model of step 2.2 stays." not in text
    assert "For the product nothing changes." not in text


def test_a_first_place_that_hangs_on_the_start_is_said_to():
    rounds = made_up_rounds({1: {START_2: -60}})
    first = rounds[1]
    assert outcome_of(rounds).single.name == NETWORK
    assert first.found(line_named(START_2)) < first.found(line_named(XGBOOST))
    text = flat(render(rounds, the_product_agrees_with(rounds)))
    assert (
        "From 1 of its 5 random starts the same model found fewer buyers there than that "
        "next model. So which of the two comes first on those weeks hangs on the random start."
    ) in text
    assert (
        "The first place among the single models is not firm. "
        f'"{NETWORK}" was named on the selection weeks, but from 1 of its 5 random starts it '
        "found fewer buyers there than the next single model. So this experiment does not "
        "show that it is better than the next single models."
    ) in text
    # It stayed first on the later weeks, and the page says that too.
    assert text.count(AGAIN) == 2


def test_a_model_with_one_start_is_set_against_the_starts_of_the_network():
    rounds = made_up_rounds(in_every_round(LIGHTGBM, 200))
    outcome = outcome_of(rounds)
    assert outcome.single.name == LIGHTGBM
    first = rounds[1]
    lead = first.found(line_named(LIGHTGBM)) - first.found(line_named(NETWORK))
    spread = report.spread_of_starts(first, "N3")
    assert lead > spread
    assert (
        f"Between the random starts of the network lie {spread:,} buyers on those weeks, "
        "which is less than that lead."
    ) in report.among_the_single_models(rounds, outcome)
    assert report.the_first_place_is_firm(rounds, outcome)
    assert report.the_single_models_in_words(rounds, outcome) == (
        f'The first place among the single models held. "{LIGHTGBM}" found the most buyers '
        "of the 8 single models in all three rounds."
    )
    # A lead that is no larger than the starts of the network lie apart is not firm.
    more = in_every_round(LIGHTGBM, 200)
    more[1][START_3] = -300
    rounds = made_up_rounds(more)
    outcome = outcome_of(rounds)
    assert outcome.single.name == LIGHTGBM
    assert not report.the_first_place_is_firm(rounds, outcome)
    assert "which is more than that lead." in report.among_the_single_models(rounds, outcome)
    assert (
        "but its lead there was no larger than what lies between the random starts of the "
        "network. So"
    ) in report.the_single_models_in_words(rounds, outcome)


# ----------------------------------------------------------------------------------------
# The page counts as the tables do
# ----------------------------------------------------------------------------------------


def test_the_first_table_is_the_second_calculation_of_the_saved_counts():
    more = {1: {PAIR: 120}, 2: {PAIR: 90}, 3: {PAIR: 20}}
    text = page(more)
    lines = {line.name: line.order for line in the_lines()}
    for number, the_round in the_rounds().items():
        made = made_up_tables(number, more.get(number))
        buyers = sum(row["scored_customers_who_bought"] for row in made[tables.WEEKS])

        def found(name: str, made=made) -> int:
            return sum(
                row["top_tenth_customers_who_bought"]
                for row in made[tables.WEEKLY]
                if row["line_order"] == lines[name]
            )

        def in_week(name: str, week, made=made) -> int:
            (row,) = [
                row
                for row in made[tables.WEEKLY]
                if row["line_order"] == lines[name] and row["week_start"] == week
            ]
            return row["top_tenth_customers_who_bought"]

        ahead = sum(1 for week in the_round.scored if in_week(PAIR, week) > in_week(NETWORK, week))
        more_buyers = found(PAIR) - found(NETWORK)
        per_thousand = f"{1000 * more_buyers / buyers:+.1f}".replace("-", MINUS)
        earned = earns_its_place(found(PAIR), found(NETWORK), buyers)
        row = (
            f"| {the_round.name} | {buyers:,} | {found('Bought most often'):,} | "
            f"{found(NETWORK):,} | {found(PAIR):,} | {more_buyers:+,} | {per_thousand} | "
            f"{ahead} of {len(the_round.scored)} | {'yes' if earned else 'no'} |"
        )
        assert row in text, row


def test_a_difference_of_the_network_alone_is_said_to_be_one():
    rounds = made_up_rounds()
    product = the_product_agrees_with(rounds)
    compared = report.compared_with_the_product(rounds, product)
    # Only the network came out differently: alone, in a blend and on the later weeks.
    with_a_network = [one for one in compared if one.of_a_network]
    assert sorted({one.what for one in with_a_network}) == [
        "Blend: boosting and network",
        "Neural network, 2 layers",
        "Neural network, 3 layers",
        "Neural network, 3 layers: buyers it expected",
        "Neural network, 3 layers: buyers it expected in its top tenth",
    ]
    for row in product["propensity_contest"]:
        if row["candidate"] in ("Neural network, 3 layers", "Blend: boosting and network"):
            row["top_tenth_customer_weeks_that_bought"] += 12
    product["replay_weekly"][0]["top_tenth_customers_who_bought_model"] -= 5
    text = flat(render(rounds, product))
    assert "3 differ.**" in text and "so the two read the same data" in text
    assert (
        "Every count that differs is of a line with a network in it, and all "
        f"{len(compared) - len(with_a_network)} counts without a network are the same."
    ) in text
    assert "this is the likely reason and not a measured one" in text
    assert "settled by the machine and by chance" not in text

    # One more count differs, of a model without a network. Then nothing is said about why.
    (row,) = [row for row in product["propensity_contest"] if row["candidate"] == "Random forest"]
    row["top_tenth_customer_weeks_that_bought"] -= 1
    text = flat(render(rounds, product))
    assert "4 differ.**" in text and "settled by the machine and by chance" in text
    assert "another kind of processor" not in text


def test_the_list_of_the_best_is_in_the_order_of_the_selection_weeks():
    rounds = made_up_rounds()
    text = render(rounds, the_product_agrees_with(rounds))
    combos = [line for line in the_lines() if line.kind == A_COMBINATION]
    order = sorted(combos, key=lambda line: (-rounds[1].found(line), len(line.members), line.order))
    listed = [
        row.split(" | ")[1]
        for row in text.split("## 3. The best combinations")[1].split("## 4.")[0].splitlines()
        if row.startswith("| ") and row.split(" | ")[0].strip("| ").isdigit()
    ]
    assert listed == [line.name for line in order[: report.SHOWN]]
    # How many combinations are ahead of the single model, counted once more.
    single = line_named(NETWORK)
    ahead = [
        sum(1 for line in combos if scored.found(line) > scored.found(single))
        for scored in rounds.values()
    ]
    always = sum(
        1
        for line in combos
        if all(scored.found(line) > scored.found(single) for scored in rounds.values())
    )
    assert (
        f"| Found more buyers than the best single model | {ahead[0]} | {ahead[1]} | "
        f"{ahead[2]} | {always} |"
    ) in text


def test_the_counts_stand_next_to_the_counts_of_the_product():
    rounds = made_up_rounds()
    product = the_product_agrees_with(rounds)
    compared = report.compared_with_the_product(rounds, product)
    # 7 single models, 2 rules, 2 blends and 2 counts of the selection weeks. Then 2 counts
    # and 3 lines for each later round, and the two forecasts of the live weeks.
    assert len(compared) == 13 + 5 + 7
    assert all(one.here == one.there for one in compared)
    assert "Decision tree, 6 levels" not in {one.what for one in compared}
    text = render(rounds, product)
    assert f"**All {len(compared)} counts are the same.**" in text
    assert '"Blend: boosting and network" is "Chances: N3 XG"' in text
    assert "They are the versions that the comparison of step 2.2 ran with." in text

    # One model came out differently in the product.
    (row,) = [row for row in product["propensity_contest"] if row["candidate"] == "Random forest"]
    row["top_tenth_customer_weeks_that_bought"] -= 37
    text = flat(render(rounds, product))
    assert (
        f"**{len(compared) - 1} of the {len(compared)} counts are the same, and 1 differs.**"
        in text
    )
    assert "The largest difference is 37: Random forest, selection weeks." in text
    assert "so the two read the same data" in text
    assert "| Selection weeks | Random forest |" in text and "| +37 |" in text
    assert "how much of it is settled by the machine and by chance" in text
    assert "another kind of processor" not in text

    # The two did not even count the same buyers.
    product["replay_weekly"][0]["scored_customers_who_bought"] += 1_000
    text = flat(render(rounds, product))
    assert "2 differ.**" in text and "so the two did not read the same data" in text
    assert f"| {MINUS}1,000 |" in text

    # Other versions of the libraries are named.
    product["propensity_model"][0]["version_of_numpy"] = "numpy 9.9.9"
    assert "so not with the very same versions" in render(rounds, product)


def test_the_page_stops_when_the_tables_are_not_the_tables_of_the_plan():
    def scored_from(change) -> None:
        made = made_up_tables(1)
        change(made)
        as_scored(1, made, source_of(1))

    scored_from(lambda made: None)
    with pytest.raises(FindingsError, match="the 533 lines of the plan"):
        scored_from(lambda made: made[tables.LINES][20].update(line_name="Chances: N3 LG"))
    with pytest.raises(FindingsError, match="the 533 lines of the plan"):
        scored_from(lambda made: made[tables.LINES].pop())
    with pytest.raises(FindingsError, match="scored the 8 weeks of the plan"):
        scored_from(lambda made: made[tables.WEEKS].pop())
    with pytest.raises(FindingsError, match="a count for every line in every week"):
        scored_from(lambda made: made[tables.WEEKLY].pop())
    with pytest.raises(FindingsError, match="the weights of every stack"):
        scored_from(lambda made: made[tables.WEIGHTS].pop())
    with pytest.raises(FindingsError, match="in the folder of round 1 are its"):
        scored_from(lambda made: made[tables.RUN][0].update(round_number=2))
    # The best model of the product has to be a model of the experiment.
    rounds = made_up_rounds()
    product = the_product_agrees_with(rounds)
    product["propensity_model"][0]["model"] = "Blend: boosting and network"
    with pytest.raises(FindingsError, match="one of the single models"):
        render(rounds, product)


def test_the_saved_tables_are_read_back_as_they_were_saved(tmp_path):
    for number, the_round in the_rounds().items():
        made = made_up_tables(number)
        rows = {name: tables.as_rows(name, of_table) for name, of_table in made.items()}
        tables.save(tmp_path / the_round.folder, rows, source_of(number))
    rounds = report.read(tmp_path)
    assert render(rounds, the_product_agrees_with(rounds)) == page()
    # A round that was not saved stops the page.
    (tmp_path / "round_3_live" / tables.SOURCE_FILE).unlink()
    with pytest.raises(report.AnswersError, match="holds no saved tables yet"):
        report.read(tmp_path)


# ----------------------------------------------------------------------------------------
# Words and numbers
# ----------------------------------------------------------------------------------------


def test_numbers_are_written_with_their_sign_and_in_whole_buyers():
    assert report.signed(0.24) == "+0.2" and report.signed(-1.26) == f"{MINUS}1.3"
    assert report.signed(0.04) == "0.0" and report.signed(-0.04) == "0.0"
    assert report.signed(1368, 0) == "+1,368" and report.signed(0, 0) == "0"
    assert report.plain(-0.25) == f"{MINUS}0.25" and report.plain(1.1) == "1.10"
    assert report.more_or_fewer(110, 100) == "10 more"
    assert report.more_or_fewer(100, 1_300) == "1,200 fewer"
    assert report.more_or_fewer(7, 7) == "exactly as many"
    assert report.for_every_thousand(10_079, 10_000, 447_000) == (
        "79 more, which is 0.2 for every 1,000 buyers"
    )
    assert report.for_every_thousand(5, 5, 447_000) == "exactly as many"
    assert needed(446_991) == 447 and needed(447_000) == 447 and needed(447_001) == 448
    assert report.how_far_off(110, 100) == "10.0% too high"
    assert report.how_far_off(90, 100) == "10.0% too low"
    assert report.how_far_off(100, 100) == "exactly right"
    found = {1: 50, 2: 70, 3: 70, 4: 10}
    lines = [line for line in the_lines() if line.order in found]
    assert [report.place_among(found, line, lines) for line in lines] == [3, 1, 1, 4]


def test_every_kind_of_combination_is_said_in_plain_words():
    said = {
        way: report.what_it_is(report.lines_of(way)[0])
        for way in (CHANCES, PLACES, WEIGHTED, STACK, CASCADE)
    }
    assert said[CHANCES] == (
        "the average of the chances of the network with 3 layers and the network with 2 layers"
    )
    assert said[PLACES].startswith("the average of the places that the network with 3 layers")
    assert said[WEIGHTED] == (
        "an average of chances with 10 percent of the weight on XGBoost and 90 percent on "
        "the network with 3 layers"
    )
    assert said[STACK].startswith("a stack of the network with 3 layers and XGBoost")
    assert (
        said[CASCADE] == "the network with 3 layers, given the score of XGBoost as one more input"
    )
    bags = {line.name: report.what_it_is(line) for line in report.lines_of(BAG)}
    assert bags["Bag: XG from 3 starts"] == (
        "the average of the chances of XGBoost from 3 random starts"
    )
    assert bags["Bags: N3 from 5 starts, XG from 3 starts, and LG"] == (
        "the average of the chances of the network with 3 layers from 5 random starts, "
        "XGBoost from 3 random starts and LightGBM"
    )
    # Every combination can be said, and none is said like another.
    combos = [line for line in the_lines() if line.kind == A_COMBINATION]
    assert len({report.what_it_is(line) for line in combos}) == len(combos)
    with pytest.raises(FindingsError):
        report.what_it_is(line_named(NETWORK))


def test_every_share_of_the_pair_leads_to_one_line():
    shares = report.shares_of_boosting()
    assert shares == (0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100)
    names = [report.weighted(percent).name for percent in shares]
    assert names[0] == NETWORK and names[-1] == "XGBoost, 500 trees" and names[5] == PAIR
    assert names[3] == "Weighted: 30 percent XG, 70 percent N3"
    assert len(set(names)) == len(shares)


def test_the_page_has_every_section_and_every_way():
    text = page()
    for number in range(1, 10):
        assert f"\n## {number}. " in text
    for way in WAYS:
        assert f"| {way} |" in text
    assert text.endswith("\n") and not text.endswith("\n\n")
    assert max(len(row) for row in text.splitlines() if not row.startswith(("|", "!"))) <= 100
    # The same tables give the same page.
    assert text == page()


def test_the_best_mix_of_the_pair_is_read_from_the_counts():
    text = flat(page({1: {"Weighted: 30 percent XG, 70 percent N3": 300}}))
    assert "on the selection weeks the mix with 30 percent XGBoost found the most buyers" in text
    text = flat(page(in_every_round("XGBoost, 500 trees", 900)))
    assert "on the live weeks XGBoost alone found more buyers than every mix" in text
    text = flat(page(in_every_round(NETWORK, 900)))
    assert "on the judging weeks no mix found more buyers than the network alone" in text


# ----------------------------------------------------------------------------------------
# The charts
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "more",
    [
        None,
        in_every_round(PAIR, 120),
        # The single model to beat is not the network: no luck of its starts is drawn.
        in_every_round("XGBoost, 500 trees", 900),
    ],
)
def test_every_chart_is_drawn(tmp_path, more):
    rounds = made_up_rounds(more)
    drawn = report_charts.draw_all(rounds, outcome_of(rounds), tmp_path)
    assert [file.name for file in drawn] == [
        "week_by_week.png",
        "lead_week_by_week.png",
        "weight_of_boosting.png",
        "the_six_ways.png",
        "carries_over.png",
    ]
    text = render(rounds, the_product_agrees_with(rounds))
    for file in drawn:
        assert file.read_bytes().startswith(b"\x89PNG") and file.stat().st_size > 20_000
        # Every chart is on the page, and the page shows no chart that is not drawn.
        assert f"(charts/{file.name})" in text
    assert text.count("](charts/") == len(drawn)
    # The same tables give the same pictures.
    again = report_charts.draw_all(rounds, outcome_of(rounds), tmp_path / "again")
    assert [file.read_bytes() for file in again] == [file.read_bytes() for file in drawn]


# ----------------------------------------------------------------------------------------
# The saved page
# ----------------------------------------------------------------------------------------


def test_the_saved_page_is_the_page_of_the_saved_tables(tmp_path):
    # The page is written from all three rounds, so it waits for the last of them. A round
    # is saved as soon as it has ended, and the three do not end at the same time.
    not_saved_yet = [
        the_round.name
        for the_round in the_rounds().values()
        if not (report.RESULTS / the_round.folder / tables.SOURCE_FILE).exists()
    ]
    if not_saved_yet:
        assert not report.PAGE.exists(), "There is a page of results, and a round is not saved."
        pytest.skip(f"No tables of the full data yet of: {', '.join(not_saved_yet)}.")
    rounds = report.read()
    text = render(rounds, report.the_tables_of_the_product())
    assert report.PAGE.read_text(encoding="utf-8") == text, (
        "RESULTS.md is not what the saved tables say. Run: "
        "uv run python -m experiments.ensembles.report"
    )
    drawn = report_charts.draw_all(rounds, outcome_of(rounds), tmp_path)
    for file in drawn:
        assert (report.CHARTS / file.name).exists(), f"{file.name} is missing in charts."
    assert {file.name for file in report.CHARTS.glob("*.png")} == {file.name for file in drawn}
