"""What the model is told for a weekly brief, and the checks on its paragraph (step 6.2).

The paragraphs of this file were written by hand, right ones and wrong ones. No model runs
in a test. The figures come from the saved result tables.
"""

from __future__ import annotations

import pytest
from brief_bench import filled_in

from retail.brief import figures, weeks, words

PLACES = range(1, weeks.POSITIONS + 1)


@pytest.fixture(scope="module")
def saved():
    return figures.saved_tables()


@pytest.fixture(scope="module")
def of_place(saved):
    return {position: figures.figures_of(position, saved) for position in PLACES}


def kinds(text: str, found: figures.Figures) -> set[str]:
    return {problem.kind for problem in words.check(text, found)}


def test_the_figures_of_the_second_week_are_the_ones_that_the_paragraphs_below_use(of_place):
    shown = {figure.key: figure.shown for figure in of_place[2].for_the_model}

    assert shown == {
        "this.customers": "987,146",
        "this.top_tenth": "98,720",
        "this.with_a_yes": "54,241",
        "this.share_with_a_yes": "5.5%",
        "last.buyers": "85,648",
        "last.share_found_by_the_model": "30.6%",
        "last.share_found_by_the_rule": "29.5%",
        "last.share_with_a_hit.Ranked list": "12.5%",
        "last.share_with_a_hit.Buy again": "9.5%",
        "last.share_with_a_hit.Best-sellers": "3.1%",
        "last.share_of_yes_who_bought": "1.5%",
        "last.share_of_scored_who_bought": "7.8%",
        "last.yes_reduced_share": "53.3%",
        "last.no_reduced_share": "49.0%",
    }
    assert {figure.key: figure.shown for figure in of_place[1].for_the_model} == {
        "this.customers": "987,952",
        "this.top_tenth": "98,800",
        "this.with_a_yes": "53,928",
        "this.share_with_a_yes": "5.5%",
    }
    at_the_end = {figure.key: figure.shown for figure in of_place[13].for_the_model}
    assert at_the_end["this.customers"] == "992,532"
    assert at_the_end["this.with_a_yes"] == "37,400"
    assert at_the_end["last.share_found_by_the_model"] == "32.6%"
    assert at_the_end["last.share_found_by_the_rule"] == "31.8%"


# ----------------------------------------------------------------------------------------
# What the model is told
# ----------------------------------------------------------------------------------------


def test_the_model_is_told_the_rules_that_the_checks_apply():
    told = words.INSTRUCTIONS

    # The model is asked for fewer words than the check allows: it does not count them.
    assert f"at most {words.WORDS_TO_ASK_FOR} words" in told
    assert words.FEWEST_WORDS < words.WORDS_TO_ASK_FOR < words.MOST_WORDS
    for part in (
        "Build your sentences from the facts",
        "You may join two facts in one sentence",
        'Begin every sentence with "This week" or "Last week", as the facts do, and never '
        "with a number",
        "Use only numbers from the facts, written exactly as they stand there",
        "Keep each number next to the words that it stands with in its fact",
        "A fact of last week stays a sentence about last week",
        "Write about reduced prices in a sentence of its own",
        "name the larger of the two first",
        "Do not say why",
        "rose or fell",
        "give no advice",
        "sending something to customers",
        "the size of a discount",
        "about money",
        "other than buying",
    ):
        assert part in told
    # The retailer is not named to the model, and neither is anything about a single customer.
    assert "H&M" not in told
    assert words.TRIES == 2
    assert words.MOST_WORDS == 80
    assert words.WORDS_TO_ASK_FOR == 60


def test_the_model_is_shown_how_a_sentence_reads_with_letters_and_no_number():
    """A small model writes sentences only if it is shown some. The pattern holds letters
    where the numbers go, so no number of one week can be copied into another."""
    told = words.INSTRUCTIONS
    pattern = f"{words.PATTERN_OF_THIS_WEEK} {words.PATTERN_OF_LAST_WEEK}"

    assert pattern in told
    assert "The letters A to D stand for numbers of the facts" in told
    assert "If there is no fact of last week, write about this week only." in told
    assert not any(one.isdigit() for one in pattern)
    assert list(words.LETTERS_OF_THE_PATTERN) == ["A", "B", "C", "D"]
    # Every letter stands in the pattern once, as a word of its own.
    said = pattern.replace(",", " ").replace(".", " ").split()
    assert [word for word in said if word in words.LETTERS_OF_THE_PATTERN] == ["A", "B", "C", "D"]
    # Apart from the rules and the pattern, the only digits are the 2 or 3 sentences and
    # the words to ask for.
    without = told.replace("2 or 3 sentences", "").replace(
        f"at most {words.WORDS_TO_ASK_FOR} words", ""
    )
    assert not any(one.isdigit() for one in without)


@pytest.mark.parametrize("position", PLACES)
def test_the_pattern_that_the_model_is_shown_passes_the_checks_with_the_figures_of_a_week(
    of_place, position
):
    """What the model is shown as the way to write has to be right itself: with the figures
    of a week in the place of the letters, the checks pass it."""
    found = of_place[position]
    this_week = filled_in(words.PATTERN_OF_THIS_WEEK, found)

    assert words.check(this_week, found) == ()
    assert words.FEWEST_WORDS <= len(this_week.split()) <= words.WORDS_TO_ASK_FOR
    if found.last_week is None:
        # The first week has no week before it, and the model is told to leave that out.
        assert position == 1
        return
    both = f"{this_week} {filled_in(words.PATTERN_OF_LAST_WEEK, found)}"
    by_key = {one.key: one for one in found.comparisons}
    if by_key["model_and_rule"].ahead == figures.FIRST:
        assert words.check(both, found) == ()
    else:
        # The pattern says "more". Where the rule held more buyers, the checks refuse it.
        assert kinds(both, found) == {words.COMPARISON}
    assert len(both.split()) <= words.WORDS_TO_ASK_FOR
    # With its letters left in, the pattern is refused: a letter is no number.
    left_in = f"{words.PATTERN_OF_THIS_WEEK} {words.PATTERN_OF_LAST_WEEK}"
    assert kinds(left_in, found) == {words.FORM}


@pytest.mark.parametrize("position", PLACES)
def test_the_model_is_shown_every_figure_and_every_comparison_and_nothing_else(of_place, position):
    found = of_place[position]
    system, user = words.messages_of(found)

    assert (system["role"], user["role"]) == ("system", "user")
    assert system["content"] == words.INSTRUCTIONS
    lines = user["content"].split("\n")
    assert lines[0] == f"The brief of the week from {figures.day(found.this_week.week)}."
    facts = lines[lines.index("Facts:") + 1 : lines.index("Side by side:") - 1]
    assert facts == [f"- {one.fact}" for one in found.for_the_model]
    # A fact is one sentence, and it holds its own figure and no other number.
    plain = words.plain_phrases(found)
    for one in found.for_the_model:
        assert words.sentences_of(one.fact) == [one.fact]
        assert [number for number, _, _ in words.numbers_in(one.fact, plain)] == [
            words.as_written(one.shown)
        ]
    side_by_side = lines[lines.index("Side by side:") + 1 :]
    if position == 1:
        assert side_by_side == [
            "- Nothing. This is the first week, and there is no week before it."
        ]
    else:
        assert side_by_side == [f"- {one.sentence}" for one in found.comparisons]
    assert "H&M" not in user["content"]


@pytest.mark.parametrize("position", PLACES)
def test_a_fact_passes_the_checks_as_it_stands_and_not_with_another_number(of_place, position):
    """The model is handed every figure in a plain sentence. A model that repeats facts
    says nothing wrong, so every fact passes the checks as it stands. With the number of
    another fact of the same kind, a count or a share, it does not."""
    found = of_place[position]
    first, second = found.for_the_model[:2]

    for one in found.for_the_model:
        # One fact alone can be too short for a paragraph, so another one stands with it.
        other_fact = second if one is first else first
        assert words.check(f"{other_fact.fact} {one.fact}", found) == (), one.key
        for other in found.for_the_model:
            if other.shown != one.shown and other.is_a_share == one.is_a_share:
                swapped = one.fact.replace(one.shown, other.shown)
                assert swapped != one.fact
                assert words.check(f"{other_fact.fact} {swapped}", found), (one.key, other.key)


@pytest.mark.parametrize("position", PLACES)
def test_all_facts_of_a_week_one_after_the_other_fail_only_for_their_length(of_place, position):
    found = of_place[position]
    everything = " ".join(one.fact for one in found.for_the_model)

    if found.last_week is None:
        assert words.check(everything, found) == ()
    else:
        assert kinds(everything, found) == {words.FORM}
        assert {problem.said for problem in words.check(everything, found)} == {
            f"It has more than {words.MOST_WORDS} words. Write fewer sentences.",
            f"It has more than {words.MOST_SENTENCES} sentences.",
        }


def test_a_number_that_stands_like_a_line_of_a_table_is_no_sentence(of_place):
    """Found in the first practice run: the model was shown each figure with a name in
    front of it, and it put the number in front of the name and wrote no sentence."""
    found = of_place[2]
    from_the_first_practice_run = (
        "98,720 Customers in the top tenth of the order of the purchase model this week. "
        "85,648 Customers who bought at least one piece last week. 53.3% Share of reduced "
        "pieces among the pieces of last week's buyers with a yes. 30.6% Share of last week's "
        "buyers who stood in the top tenth of the purchase model."
    )

    assert kinds(from_the_first_practice_run, found) == {words.FORM}
    assert {problem.said for problem in words.check(from_the_first_practice_run, found)} == {
        'A sentence begins with a number. Begin every sentence with words, such as "This '
        'week" or "Last week".',
        "A number stands like a line of a table, with a colon in front of it or a capital "
        "letter after it. Write a plain sentence around each number.",
    }
    for text in (
        "This week the customers with a score: 987,146, and the brief of the week says so.",
        "This week the brief counts 987,146 Customers with a score for the week of it.",
    ):
        assert kinds(text, found) == {words.FORM}
    # A colon elsewhere and a name with a capital letter elsewhere are fine.
    assert (
        words.check(
            "This week one thing is plain: a score was given to 987,146 customers. Last "
            "week 12.5% of the buyers bought a product of their list Ranked list.",
            found,
        )
        == ()
    )


# ----------------------------------------------------------------------------------------
# Paragraphs that pass
# ----------------------------------------------------------------------------------------

RIGHT_FOR_THE_SECOND_WEEK = [
    "This week 987,146 customers have a score, and 54,241 of them (5.5%) have the answer give "
    "a discount, a yes. Last week the top tenth of the purchase model held 30.6% of the "
    "buyers, more than the 29.5% of the simple rule.",
    "Last week 85,648 customers bought at least one piece. The top tenth of the purchase "
    "model held 30.6% of last week's buyers, ahead of the simple rule with 29.5%.",
    "Last week the model and the rule found 30.6% and 29.5% of the buyers in their top tenth.",
    "Last week 30.6% of the 85,648 buyers stood in the top tenth of the purchase model.",
    "This week 987,146 customers have a score, and last week 85,648 customers bought at least "
    "one piece.",
    "This week 98,720 of the 987,146 customers with a score stand in the top tenth of the "
    "purchase model.",
    "In the top tenth of the purchase model stand 98,720 of the 987,146 customers with a "
    "score this week.",
    "This week 54,241 of the 987,146 customers with a score have a yes, the answer give a "
    "discount.",
    "Of the 987,146 customers with a score this week, 98,720 stand in the top tenth and "
    "54,241 have a yes.",
    "Last week 12.5% of the buyers bought a product of their ranked list, more than the 9.5% "
    "for Buy again.",
    "Last week 1.5% of the customers with a yes bought, a smaller share than the 7.8% of all "
    "customers with a score who bought.",
    "Last week's buyers with a yes paid a reduced price for 53.3% of their pieces, more than "
    "the 49.0% of the buyers with a no.",
    # The days of the two weeks may be written in other ways, and "top 10%" is the top tenth.
    "In the week from July 8, 2020, 987,146 customers have a score, and the top 10% of the "
    "purchase model holds 98,720 of them.",
    "For the week from 8 July 987,146 customers have a score in 2020, and 98,720 stand in the "
    "top tenth.",
    # Per cent in words, and a count without its comma.
    "Last week 30.6 percent of the buyers stood in the top tenth of the purchase model, "
    "against 29.5 per cent for the simple rule.",
    "This week 987146 customers have a score, which is everybody who bought in the 52 weeks "
    "before.",
    # A sentence without a number is left alone.
    "The brief of this week is a short one. This week 987,146 customers have a score and "
    "98,720 of them stand in the top tenth.",
]


@pytest.mark.parametrize("text", RIGHT_FOR_THE_SECOND_WEEK)
def test_a_paragraph_that_keeps_to_the_rules_passes(of_place, text):
    assert words.check(text, of_place[2]) == ()


def test_right_paragraphs_for_the_first_and_for_the_last_week_pass(of_place):
    first = (
        "This week 987,952 customers have a score, and 98,800 of them stand in the top tenth "
        "of the order of the purchase model. Of those with a score, 53,928 customers (5.5%) "
        "have the answer give a discount, which is a yes."
    )
    last = (
        "The final list for the week from 23 Sep 2020 holds 992,532 customers, and 37,400 of "
        "them (3.8%) have a yes. Last week the top tenth of the purchase model held 32.6% of "
        "the buyers, more than the 31.8% of the simple rule."
    )
    # Everybody on the final list has a score, so a sentence may say either.
    with_a_score = "This week 992,532 customers have a score, and 37,400 of them have a yes."

    assert words.check(first, of_place[1]) == ()
    assert words.check(last, of_place[13]) == ()
    assert words.check(with_a_score, of_place[13]) == ()
    # In a week of the replay nobody is "on the final list".
    assert kinds(
        "This week 987,146 customers are on the final list of the brief.", of_place[2]
    ) == {words.NOT_NAMED}


# ----------------------------------------------------------------------------------------
# Paragraphs that are refused, by the kind of fault
# ----------------------------------------------------------------------------------------

FILLER = " This week 987,146 customers have a score."

WRONG_FOR_THE_SECOND_WEEK = [
    # ---- the form
    ("", words.FORM),
    ("   ", words.FORM),
    ("Last week 85,648 customers bought.", words.FORM),
    (
        "This week 987,146 customers have a score.\nThis week 98,720 stand in the top tenth.",
        words.FORM,
    ),
    ("- This week 987,146 customers have a score and 98,720 stand in the top tenth.", words.FORM),
    ("1. This week 987,146 customers have a score and 98,720 stand in the top tenth.", words.FORM),
    ("This week **987,146** customers have a score and 98,720 stand in the top tenth.", words.FORM),
    ("# This week 987,146 customers have a score and 98,720 stand in the top tenth.", words.FORM),
    ("This week 987,146 customers have a score & 98,720 stand in the top tenth of it.", words.FORM),
    ("This week 987,146 customers have a score, see https://example.com for the rest.", words.FORM),
    ("This week 987,146 customers have a score, [as shown](here) in the brief of it.", words.FORM),
    (
        "This week 987,146 customers have a score <b>and</b> 98,720 stand in the top tenth.",
        words.FORM,
    ),
    (
        "This week 987,146 customers have a score, and @someone reads the brief of the week.",
        words.FORM,
    ),
    (
        "This week 987,146 customers have a sc\u00f6re and 98,720 stand in the top tenth.",
        words.FORM,
    ),
    (
        "This week 987,146 customers have a score\u202e and 98,720 stand in the top tenth.",
        words.FORM,
    ),
    ("This week 987,146 customers have a score. " * 5, words.FORM),
    # A line of the figures that is copied as it stands, in three forms.
    ("987,146 customers have a score this week, and the brief of the week says so.", words.FORM),
    ("This week it is so. 98,720 Customers in the top tenth of the purchase model.", words.FORM),
    (
        "This week the brief says this: 98,720 Customers in the top tenth of the model.",
        words.FORM,
    ),
    ("This week the customers in the top tenth of the purchase model: 98,720.", words.FORM),
    ('"987,146 customers have a score this week", says the brief of the week.', words.FORM),
    # No figure at all, and a letter of the pattern where a number belongs.
    ("This week many customers have a score, and the brief of the week says so.", words.FORM),
    ("This week A customers have a score, and 98,720 stand in the top tenth.", words.FORM),
    ("This week 987,146 customers have a score, and B of them stand in the top tenth.", words.FORM),
    (
        "This week 987,146 customers have a score and more words follow " + "word " * 80 + "end.",
        words.FORM,
    ),
    # ---- a number that is no figure
    (
        "Last week the top tenth of the purchase model held 31% of the buyers of the week.",
        words.NOT_A_FIGURE,
    ),
    (
        "Last week the top tenth of the purchase model held 30.6 of the buyers of the week.",
        words.NOT_A_FIGURE,
    ),
    (
        "Last week the top tenth of the purchase model held 30.60% of the buyers of the week.",
        words.NOT_A_FIGURE,
    ),
    (
        "Last week about 86,000 customers bought at least one piece in the shops of the retailer.",
        words.NOT_A_FIGURE,
    ),
    (
        "Last week the purchase model was 1.1 points ahead of the simple rule among the buyers.",
        words.NOT_A_FIGURE,
    ),
    (
        "This week 987,146 customers have a score, which is 3 times as many as last spring.",
        words.NOT_A_FIGURE,
    ),
    (
        "In the week from 9 Jul 2020, 987,146 customers have a score and stand in the brief.",
        words.NOT_A_FIGURE,
    ),
    (
        "In the week from 18 Jul 2020, 987,146 customers have a score and stand in the brief.",
        words.NOT_A_FIGURE,
    ),
    (
        "This week 987,146 customers have a score, all of whom bought in the 152 weeks before.",
        words.NOT_A_FIGURE,
    ),
    (
        "This week 987,146 customers have a score, and the top 20% of them stand in the brief.",
        words.NOT_A_FIGURE,
    ),
    # A figure of the brief that the model was not shown, such as last week's top tenth.
    (
        "Last week 98,800 customers stood in the top tenth of the order of the purchase model.",
        words.NOT_A_FIGURE,
    ),
    # ---- a figure that does not stand with what it counts
    (
        "This week 987,146 customers bought at least one piece in the fifty-two weeks before.",
        words.NOT_NAMED,
    ),
    (
        "Last week the ranked list reached 30.6% of the buyers, who bought a product of it.",
        words.NOT_NAMED,
    ),
    (
        "Last week the top tenth of the purchase model held 30.6% of all customers of the shop.",
        words.NOT_NAMED,
    ),
    (
        "The top tenth of the purchase model held 30.6% of the buyers, as the brief has it.",
        words.NOT_NAMED,
    ),
    (
        "Last week 987,146 customers had a score and 85,648 of them bought at least one piece.",
        words.NOT_NAMED,
    ),
    (
        "Last week 987,146 customers had a score, and this week 85,648 customers bought a piece.",
        words.NOT_NAMED,
    ),
    (
        "The rule found 30.6% of last week's buyers in its top tenth and the model found 29.5%.",
        words.NOT_NAMED,
    ),
    (
        "Last week the model found 12.5% of the buyers and the ranked list reached 30.6% of them.",
        words.NOT_NAMED,
    ),
    (
        "98,720 customers have a score this week and 987,146 stand in the top tenth of the model.",
        words.NOT_NAMED,
    ),
    (
        "This week 987,146 of the 98,720 customers with a score stand in the top tenth of it.",
        words.NOT_NAMED,
    ),
    (
        "In the top tenth of the purchase model stand 987,146 of the 98,720 customers "
        "with a score.",
        words.NOT_NAMED,
    ),
    (
        "Of the 987,146 customers with a score this week, 54,241 stand in the top tenth "
        "and 98,720 have a yes.",
        words.NOT_NAMED,
    ),
    (
        "Last week's buyers with a no paid a reduced price for 53.3% of their pieces, "
        "and those with a yes for 49.0%.",
        words.NOT_NAMED,
    ),
    (
        "Last week's buyers with a yes paid a reduced price for 1.5% of the pieces that "
        "they bought.",
        words.NOT_NAMED,
    ),
    (
        "Last week 1.5% of the customers with a yes bought, and they paid a reduced "
        "price for 53.3% of their pieces.",
        words.NOT_NAMED,
    ),
    (
        "This week 5.5% of the customers with a yes bought at reduced prices, as the brief has it.",
        words.NOT_NAMED,
    ),
    # ---- a comparison that the figures do not support, or that code cannot check
    (
        "Last week 9.5% of the buyers bought a product of their Buy again list, more "
        "than the 12.5% of the ranked list.",
        words.COMPARISON,
    ),
    (
        "Last week the simple rule found more of the buyers in its top tenth than the "
        "purchase model.",
        words.COMPARISON,
    ),
    (
        "Last week the purchase model found fewer of the buyers in its top tenth than "
        "the simple rule.",
        words.COMPARISON,
    ),
    (
        "Last week the top tenth of the purchase model held more buyers than the week before that.",
        words.COMPARISON,
    ),
    (
        "Last week the purchase model was ahead of the ranked list among the buyers of the week.",
        words.COMPARISON,
    ),
    (
        "Last week the purchase model was not behind the simple rule among the buyers of the week.",
        words.COMPARISON,
    ),
    (
        "Last week the purchase model found more buyers and the simple rule found fewer of them.",
        words.COMPARISON,
    ),
    (
        "Last week the ranked list had the highest share of buyers with a hit, which was 12.5%.",
        words.COMPARISON,
    ),
    (
        "Last week the ranked list did the best of the three lists among the buyers of the week.",
        words.COMPARISON,
    ),
    (
        "Last week the ranked list reached 12.5% of the buyers rather than the 9.5% of Buy again.",
        words.COMPARISON,
    ),
    (
        "Last week the customers with a yes bought more often than all customers with a score.",
        words.COMPARISON,
    ),
    # ---- an amount in words
    (
        "Last week about half of the buyers stood in the top tenth of the purchase model.",
        words.AMOUNT_IN_WORDS,
    ),
    (
        "Last week thirty percent of the buyers stood in the top tenth of the purchase model.",
        words.AMOUNT_IN_WORDS,
    ),
    (
        "Last week nearly a third of the buyers stood in the top tenth of the purchase model.",
        words.AMOUNT_IN_WORDS,
    ),
    (
        "Last week the purchase model found significantly more buyers than the simple rule did.",
        words.AMOUNT_IN_WORDS,
    ),
    (
        "Last week the purchase model was slightly ahead of the simple rule among the buyers.",
        words.AMOUNT_IN_WORDS,
    ),
    (
        "Last week the purchase model was far ahead of the simple rule among the buyers of it.",
        words.AMOUNT_IN_WORDS,
    ),
    (
        "Last week the purchase model beat the simple rule by a wide margin among the buyers.",
        words.AMOUNT_IN_WORDS,
    ),
    (
        "Last week one in ten customers with a score bought at least one piece in the week.",
        words.AMOUNT_IN_WORDS,
    ),
    (
        "This week nearly a million customers have a score and stand in the brief of the week.",
        words.AMOUNT_IN_WORDS,
    ),
    (
        "This week the majority of the customers with a score have no yes in the brief of it.",
        words.AMOUNT_IN_WORDS,
    ),
    # ---- a wording that the rules of the project rule out
    (
        "This week 987,146 customers have a score, so the team should look at them first.",
        words.WORDING,
    ),
    (
        "This week 54,241 customers have a yes, and an e-mail could go to each of them now.",
        words.WORDING,
    ),
    (
        "This week 54,241 customers have a yes and are the ones to send an offer to now.",
        words.WORDING,
    ),
    (
        "This week 54,241 customers have a yes, a group to target with a campaign of its own.",
        words.WORDING,
    ),
    (
        "This week 54,241 customers have a yes, and each of them could get a voucher for it.",
        words.WORDING,
    ),
    (
        "This week 54,241 customers have a yes, for whom a discount of some size is the idea.",
        words.WORDING,
    ),
    (
        "This week 54,241 customers have a yes, which stands for a great deal of revenue.",
        words.WORDING,
    ),
    (
        "This week 54,241 customers have a yes, and they visit the website more often.",
        words.WORDING,
    ),
    (
        "Last week the purchase model held 30.6% of the buyers because it knows the customers.",
        words.WORDING,
    ),
    (
        "Last week the purchase model held 30.6% of the buyers, which proves that it works.",
        words.WORDING,
    ),
    (
        "This week 987,146 customers have a score, and many of them will buy in the week.",
        words.WORDING,
    ),
    (
        "This week 987,146 customers have a score, and the model predicts who buys in it.",
        words.WORDING,
    ),
    (
        "This week 54,241 customers have a yes, and each of them needs a discount to buy.",
        words.WORDING,
    ),
    (
        "This week 987,146 customers have a score, which gives the chance that each one buys.",
        words.WORDING,
    ),
    (
        "This week the share of customers with a yes rose to 5.5% of those with a score.",
        words.WORDING,
    ),
    (
        "This week 987,146 customers have a score, a drop from the count of the last brief.",
        words.WORDING,
    ),
    (
        "This week 987,146 customers of H&M have a score and stand in the brief of the week.",
        words.WORDING,
    ),
]


@pytest.mark.parametrize(("text", "kind"), WRONG_FOR_THE_SECOND_WEEK)
def test_a_paragraph_with_a_fault_is_refused_for_what_is_wrong_with_it(of_place, text, kind):
    assert kind in kinds(text, of_place[2])


def test_every_kind_of_fault_has_a_paragraph_that_shows_it():
    assert {kind for _, kind in WRONG_FOR_THE_SECOND_WEEK} == set(words.KINDS)


def test_a_fault_in_one_sentence_is_found_among_right_sentences(of_place):
    right = RIGHT_FOR_THE_SECOND_WEEK[0]

    assert words.check(right, of_place[2]) == ()
    assert kinds(right + " The team should act on it.", of_place[2]) == {words.WORDING}
    assert kinds(
        "Last week 31% of the buyers were found by the purchase model." + FILLER, of_place[2]
    ) == {words.NOT_A_FIGURE}


def test_figures_of_the_wrong_week_are_refused_at_the_first_and_at_the_last_place(of_place):
    swapped = (
        "This week 98,800 customers have a score and 987,952 stand in the top tenth of the model."
    )
    last_week = "Last week 992,532 customers were on the final list and 37,400 of them had a yes."

    assert kinds(swapped, of_place[1]) == {words.NOT_NAMED}
    assert kinds(last_week, of_place[13]) == {words.NOT_NAMED}
    # The figures of the first week are no figures of the second.
    assert words.NOT_A_FIGURE in kinds(RIGHT_FOR_THE_SECOND_WEEK[0], of_place[1])


def test_what_the_model_is_told_about_a_fault_never_asks_for_more_than_the_rules(of_place):
    for text, _ in WRONG_FOR_THE_SECOND_WEEK:
        for problem in words.check(text, of_place[2]):
            assert problem.kind in words.KINDS
            assert problem.said and "\n" not in problem.said
            assert len(problem.said) < 400


# ----------------------------------------------------------------------------------------
# Asking the model, and checking what was written elsewhere
# ----------------------------------------------------------------------------------------

RIGHT = RIGHT_FOR_THE_SECOND_WEEK[0]
WRONG = (
    "Last week the top tenth of the purchase model held 31% of the buyers, so the team should act."
)


class Asked:
    """Stands in for a model: gives the prepared texts one after the other."""

    def __init__(self, *texts: str) -> None:
        self.texts = list(texts)
        self.calls: list[tuple[list[dict[str, str]], int]] = []

    def __call__(self, messages, most_tokens):
        self.calls.append(([dict(message) for message in messages], most_tokens))
        return self.texts[len(self.calls) - 1]


def test_a_paragraph_that_passes_at_once_is_taken(of_place):
    ask = Asked(f"  {RIGHT}\n")

    written = words.write(of_place[2], ask)

    assert written.paragraph == RIGHT
    assert [one.text for one in written.tries] == [RIGHT]
    assert written.kinds == ()
    assert len(ask.calls) == 1
    assert ask.calls[0] == (words.messages_of(of_place[2]), words.TOKENS_TO_WRITE)


def test_a_paragraph_that_fails_is_given_back_once_with_the_reasons(of_place):
    ask = Asked(WRONG, RIGHT)

    written = words.write(of_place[2], ask)

    assert written.paragraph == RIGHT
    assert [bool(one.problems) for one in written.tries] == [True, False]
    assert written.kinds == ()
    first, second = ask.calls
    assert second[0][: len(first[0])] == first[0]
    assert second[0][-2] == {"role": "assistant", "content": WRONG}
    back = second[0][-1]
    assert back["role"] == "user"
    assert back["content"] == words.said_back(written.tries[0].problems)
    assert back["content"].startswith("This paragraph cannot be used:\n- ")
    assert back["content"].endswith(words.ONCE_MORE)
    for problem in written.tries[0].problems:
        assert f"- {problem.said}" in back["content"]


def test_two_paragraphs_that_fail_leave_the_brief_with_numbers_only(of_place):
    ask = Asked(WRONG, WRONG, RIGHT)

    written = words.write(of_place[2], ask)

    assert written.paragraph is None
    assert len(ask.calls) == words.TRIES == len(written.tries)
    # The kinds of the last try, in the fixed order of the kinds.
    assert written.kinds == (words.NOT_A_FIGURE, words.WORDING)


def test_a_model_that_writes_nothing_leaves_the_brief_with_numbers_only(of_place):
    written = words.write(of_place[2], Asked("", "   "))

    assert written.paragraph is None
    assert written.kinds == (words.FORM,)


def test_paragraphs_from_another_machine_are_checked_again_and_the_first_right_one_is_taken(
    of_place,
):
    found = of_place[2]

    taken = words.first_that_passes([WRONG, f" {RIGHT} "], found)
    none = words.first_that_passes([WRONG, WRONG], found)
    too_late = words.first_that_passes([WRONG, WRONG, RIGHT], found)
    nothing = words.first_that_passes([], found)

    assert taken.paragraph == RIGHT and len(taken.tries) == 2
    assert taken == words.write(found, Asked(WRONG, RIGHT))
    assert none.paragraph is None and none.kinds == (words.NOT_A_FIGURE, words.WORDING)
    # There is no third try, whatever was handed over.
    assert too_late.paragraph is None and len(too_late.tries) == words.TRIES
    assert nothing == words.Written(None, ())
    assert nothing.kinds == ()
    # A paragraph that is right for one week is refused for another.
    assert words.first_that_passes([RIGHT], of_place[3]).paragraph is None
