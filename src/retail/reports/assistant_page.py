"""Write the page of step 6.3: the ask-the-data assistant and the test of its models.

    uv run python -m retail.reports.assistant_page

The page is docs/ask_the_data.md. It is written from the saved records of the test
(reports/model_test): what every model wrote for every question, in every round.
retail.assistant.judged scores those records by the rules that were written down before
the test, and this file turns the scores into a page. So the page brings no score and no
verdict of its own, and nothing on it is typed by hand.

Every sentence that depends on an outcome is written for every outcome: the assistant
passes its test or it does not, for either of the two conditions, a model is named by
its right answers, by its wrong answers or by the size of its file, the rounds agree or
they do not. tests/test_assistant_page.py writes the page from made-up records for each
of them, and compares the real page with what this file writes from the saved records.

This file was pushed before a record of the test was read. Change a sentence of it only
to mend a mistake, never to suit the result. docs/decisions.md, "Step 6.3: the test of
the models", has the rules.
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import duckdb

from retail.ai import local, setting
from retail.assistant import (
    answer,
    ask,
    bench,
    judged,
    last_word,
    model_test,
    prompt,
    questions,
    run_query,
    score,
    tables,
)
from retail.reports.charts import in_words
from retail.reports.findings import REPOSITORY, FindingsError, bullets, share, table, wrap

PAGE = Path("docs/ask_the_data.md")

SELECTION = questions.SELECTION
JUDGING = questions.JUDGING
LOOK_UP = judged.LOOK_UP
# What the look-up is called on the page.
THE_LOOK_UP = "The look-up without a model"

# Until 31 Dec 2026 the code of stage 6 waited on a side branch: docs/decisions.md says
# why. This became False in the push that brought the code to the main branch. Both
# wordings were written before a record of the test was read.
ON_THE_SIDE_BRANCH = False
SIDE_BRANCH = "claude/stage-6"

# The levels of the questions, in the order of the page: the four kinds with a known
# answer, and last the questions for which the right outcome is no answer.
LEVELS = (1, 2, 3, 4, questions.NO_ANSWER)

# What each practice run tried, in the words of the page. The figures next to these
# words come from the saved records. A practice run decides nothing.
WHAT_A_PRACTICE_RUN_TRIED = {
    1: "The first wording of what a model is told.",
    2: (
        "A clearer wording: each table says which weeks it holds, the words of the project "
        "are explained, and declining is asked for in fewer cases."
    ),
    3: (
        "The same questions in the same words as in run 2, to see whether a model gives "
        "the same answers twice."
    ),
    4: (
        "One more line after every question, for every model, which says once more how to "
        "answer. It was taken back after this run."
    ),
    5: (
        "The wording of runs 2 and 3, and one second try for a model whose answer names "
        "no table. This is the wording of the test."
    ),
}

PROBLEMS = (
    FindingsError,
    judged.JudgedError,
    score.ScoreError,
    questions.QuestionsError,
    tables.TablesError,
    local.LocalModelError,
)


@dataclass(frozen=True)
class Material:
    """Everything that the page is written from."""

    rounds: judged.Rounds
    # What every model wrote in each round, as it was saved.
    records: tuple[Mapping[str, tuple[model_test.Record, ...]], ...]
    # The practice runs with saved records, by their number.
    practice: Mapping[int, judged.Results]
    sets: Mapping[str, Sequence[questions.Question]]
    listed: Mapping[str, tables.Table]
    # The outcome of the test as judged.py saved it, to compare with.
    saved_result: Mapping[str, object]
    # The second look, in which BigQuery has the last word, if it is saved. Then `rounds`
    # and `practice` above hold BigQuery's outcomes, and `on_the_saved_copies` holds the
    # rounds as they were first scored.
    second_look: last_word.Look | None = None
    on_the_saved_copies: judged.Rounds | None = None


def material(
    folder: Path = judged.FOLDER,
    sets: Mapping[str, Sequence[questions.Question]] | None = None,
    listed: Mapping[str, tables.Table] | None = None,
    database: duckdb.DuckDBPyConnection | None = None,
) -> Material:
    """Read and score the saved records of the test and of the practice runs."""
    sets = questions.load() if sets is None else sets
    listed = tables.load() if listed is None else listed
    database = bench.bench(listed) if database is None else database
    rounds = judged.all_rounds(folder, sets, listed, database)
    records = tuple(
        judged.saved(judged.round_folder(number, folder), sets).records
        for number in range(1, judged.ROUNDS + 1)
    )
    practice = {
        number: judged.results(judged.practice_folder(number, folder), sets, listed, database)
        for number in judged.practice_runs(folder)
    }
    try:
        look = last_word.saved_look(rounds, practice, folder, sets, listed)
    except last_word.LastWordError as problem:
        raise FindingsError(f"The second look cannot be read: {problem}") from None
    saved_result = judged.result(folder)
    if look is None:
        return Material(rounds, records, practice, sets, listed, saved_result)
    # BigQuery has had the last word: its outcomes are the scores of the test.
    return Material(look.rounds, records, look.practice, sets, listed, saved_result, look, rounds)


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def holds(condition: bool, sentence: str) -> None:
    """Stop unless the saved records support what a sentence of the page says."""
    if not condition:
        raise FindingsError(f"The saved records no longer support this sentence: {sentence}")


def name_of(candidate: str) -> str:
    """A candidate by its name: a model, or the look-up."""
    return THE_LOOK_UP if candidate == LOOK_UP else local.model_of(candidate).name


def lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def out_of(total: score.Total) -> str:
    """18 right answers out of 36 as "18 of 36"."""
    return f"{total.right} of {total.questions}"


def right_of(total: score.Total, whose: str) -> str:
    """The right answers with their share: "54 (50.0%) of its 108"."""
    return f"{total.right} ({share(total.right / total.questions)}) of {whose} {total.questions}"


def times(number: int) -> str:
    return "once" if number == 1 else f"{number} times"


def answers(number: int) -> str:
    return "1 answer" if number == 1 else f"{number} answers"


def in_gb(size: int) -> str:
    """The size of a file in the words of the page: 6180446624 as 6.2 GB."""
    return f"{size / 1e9:.1f} GB"


def needed(asked: int) -> int:
    """The fewest right answers that are "at least half" of the answers."""
    part, whole = score.AT_LEAST
    return -(-asked * part // whole)


def as_a_cell(text: str) -> str:
    """A text that stays in its cell of a table."""
    return " ".join(text.split()).replace("|", "\\|")


def asked_in_all(found: Material, set_name: str) -> int:
    """How many answers a candidate gave to a set of questions, over all rounds."""
    return len(found.rounds.rounds) * len(found.sets[set_name])


def in_every_round(found: Material) -> str:
    """ "the three rounds", by the number of rounds that there are."""
    words = {2: "two", 3: "three", 4: "four", 5: "five"}
    number = len(found.rounds.rounds)
    return f"the {words.get(number, str(number))} rounds"


def check_the_material(found: Material) -> None:
    """Stop if the saved outcome, the records and the rules do not fit together."""
    rounds = found.rounds
    holds(len(rounds.rounds) == judged.ROUNDS, "The test has all of its rounds.")
    look = found.second_look
    holds(
        dict(found.saved_result) == judged.result_of(rounds, look.run if look else ""),
        "The saved outcome of the test is what the rules make of the saved records.",
    )
    holds(
        (look is None) == (found.on_the_saved_copies is None),
        "The scores on the saved copies stand next to BigQuery's exactly if BigQuery has "
        "had the last word.",
    )
    for set_name in questions.SETS_OF_THE_TEST:
        for candidate in rounds.candidates:
            total = rounds.total(candidate, set_name)
            holds(
                total.questions == asked_in_all(found, set_name)
                and total.right + total.wrong + total.no_answer == total.questions,
                "Every answer of every round is right, wrong or no answer.",
            )
            by_level = [rounds.total(candidate, set_name, level) for level in LEVELS]
            holds(
                score.together(by_level) == total,
                "The levels of a set of questions add up to the set.",
            )
        once = rounds.rounds[0].total(LOOK_UP, set_name)
        holds(
            all(one.total(LOOK_UP, set_name) == once for one in rounds.rounds),
            "The look-up gives the same answers in every round.",
        )
    for number in found.practice:
        holds(
            number in WHAT_A_PRACTICE_RUN_TRIED,
            "This page says what every practice run with saved records tried.",
        )
        holds(
            found.practice[number].set_names == (questions.DEVELOPMENT,),
            "A practice run asks the practice questions and no question of the test.",
        )


# ----------------------------------------------------------------------------------------
# In short
# ----------------------------------------------------------------------------------------


def shown_answers(found: Material, candidate: str, set_name: str) -> tuple[int, int]:
    """How many answers a candidate showed for a set of questions, and how many were right.

    For a question with a known answer, a shown answer is right or wrong. For a question
    that has to be declined, a shown answer is wrong, and no answer is right.
    """
    rounds = found.rounds
    right = sum(
        rounds.total(candidate, set_name, level).right
        for level in LEVELS
        if level != questions.NO_ANSWER
    )
    return right + rounds.total(candidate, set_name).wrong, right


def conditions(found: Material) -> tuple[str, str]:
    """The two conditions of the verdict, each as a sentence about what came out."""
    check = found.rounds.check
    if check.right > check.right_of_the_look_up:
        compared = "more than"
    elif check.right == check.right_of_the_look_up:
        compared = "as many as"
    else:
        compared = "fewer than"
    holds(
        check.beats_the_look_up == (compared == "more than"),
        "The first condition holds when the model gave more right answers than the look-up.",
    )
    first = (
        f"The first condition {'holds' if check.beats_the_look_up else 'does not hold'}: the "
        f"model had to give more right answers than the look-up without a model. It gave "
        f"{check.right}, which is {compared} the {check.right_of_the_look_up} of the look-up."
    )
    least = needed(check.questions)
    holds(
        check.answers_enough == (check.right >= least),
        "The second condition holds when at least half of the answers were right.",
    )
    second = (
        f"The second condition {'holds' if check.answers_enough else 'does not hold'}: at "
        f"least half of the {check.questions} answers had to be right, which is {least}. "
        f"{check.right} were right."
    )
    return first, second


def in_short(found: Material) -> str:
    rounds = found.rounds
    check = rounds.check
    chosen = rounds.chosen
    model = local.model_of(chosen)
    selection = rounds.total(chosen, SELECTION)
    judging = rounds.total(chosen, JUDGING)
    holds(
        (check.questions, check.right) == (judging.questions, judging.right),
        "The verdict is read from the answers of the chosen model to the judging questions.",
    )
    held = check.conditions_that_hold
    if check.passed:
        said = "Both conditions of the test hold."
    elif held == 1:
        said = "One of the two conditions of the test holds, and both were needed."
    else:
        said = "Neither of the two conditions of the test holds."
    holds(check.passed == (held == 2), "The assistant passes only if both conditions hold.")
    first, second = conditions(found)
    shown, shown_right = shown_answers(found, chosen, JUDGING)
    if shown:
        trust = (
            f"Over {in_every_round(found)} the model showed {answers(shown)} to the judging "
            f"questions, and {shown_right} of them were right ({share(shown_right / shown)}). "
            "A wrong answer is the costly kind, because it looks like an answer."
        )
    else:
        trust = f"Over {in_every_round(found)} the model showed no answer to a judging question."
    items = [
        f"**{check.verdict}.** {said}",
        (
            f"The model of the assistant is {model.name} of {model.publisher}. The selection "
            f"questions named it: over {in_every_round(found)} together, "
            f"{right_of(selection, 'its')} answers to them were right."
        ),
        (
            f"On the judging questions, which judge it, {right_of(judging, 'the')} answers "
            f"of {model.name} were right. {answers(judging.wrong).capitalize()} "
            f"{'was' if judging.wrong == 1 else 'were'} wrong, and {times(judging.no_answer)} "
            "it gave no answer."
        ),
        first,
        second,
        trust,
        the_last_word_in_short(found),
        (
            "The models are small ones that run inside a job on GitHub, on a machine without "
            "a graphics card, and the questions were written by the builder of the assistant. "
            'The part "What this page cannot say" has the limits.'
        ),
    ]
    return bullets(items)


# ----------------------------------------------------------------------------------------
# How the assistant works
# ----------------------------------------------------------------------------------------


def how_it_works(found: Material) -> str:
    listed = len(found.listed)
    left_out = len(tables.NOT_FOR_THE_ASSISTANT)
    megabytes = run_query.MOST_BYTES // 1024**2
    steps = [
        (
            "A person starts a job on GitHub by hand and types a question of at most "
            f"{ask.MOST_CHARACTERS_OF_A_QUESTION} characters."
        ),
        (
            "On a machine that holds no key, a small AI model reads the question and a list "
            f"with one line for each of the {listed} tables that the assistant may read. It "
            f"picks at most {prompt.MOST_PICKED} of them, or it answers that no table fits."
        ),
        (
            "The model reads the columns of the tables that it picked and writes one query. "
            "Code reads the query word by word: it has to be one SELECT statement, it may "
            "read only tables of the list by columns that they have, it may use only the "
            "functions of a short list, and it may not read a table of the retailer and a "
            "table of the voucher shop together. A query that is refused goes back to the "
            "model with the reason, once."
        ),
        (
            "On a second machine, where no model runs, code checks the query once more and "
            "asks BigQuery how much it would read. Above "
            f"{megabytes} MiB the query does not run."
        ),
        (
            f"The answer shows at most {answer.MOST_ROWS_SHOWN} rows. A whole number from 1 "
            "to 9 is not shown in a column that goes back to a count of customers, shopping "
            "days or customer-weeks. Text is shown only if it is a label of a table that the "
            "query read."
        ),
        (
            "With the answer come the query behind it and the cautions of the tables that it "
            "read: what a figure of the discount score, of the voucher test or of a list of "
            "products may not be taken for. No model writes a sentence about a figure."
        ),
    ]
    numbered = "\n".join(
        wrap(step, first=f"{place}. ", rest="   ") for place, step in enumerate(steps, start=1)
    )
    never = wrap(
        "The model is shown the names and the descriptions of tables and columns, the labels "
        "that a column of labels holds, and the first and the last day of a column of days. "
        "It is never shown a row of a table, and never the answer of its query. So it cannot "
        "repeat a figure, and a question that tries to talk it into something finds a model "
        "that holds no key and can reach nothing."
    )
    not_listed = wrap(
        f"The list of the assistant leaves out {left_out} result tables: the two tables of "
        "the example customers, and the tables from which a small count that no page may "
        "show could be worked out. A table that the assistant never reads cannot be asked "
        "about, however a question is worded."
    )
    return "\n\n".join([numbered, never, not_listed, where_the_code_is()])


def where_the_code_is() -> str:
    """Where the assistant can be found: on the side branch until January, then on main."""
    if ON_THE_SIDE_BRANCH:
        return wrap(
            "**Where the assistant is now.** Until January 2027 the code of the assistant "
            f"waits on the side branch `{SIDE_BRANCH}` of this repository, in "
            "`src/retail/assistant`, and so does the job that starts it. A change to code on "
            "the main branch starts the data checks of the project in BigQuery, and "
            "December's free allowance of BigQuery was nearly used up. GitHub lets a person "
            "start a job by hand only once the job is on the main branch, so until then the "
            "assistant can be tried on the side branch only."
        )
    return wrap(
        "**Where the assistant is.** Its code is in `src/retail/assistant`. The job is "
        'started on the page "Actions" of the repository, under "Ask the data".'
    )


# ----------------------------------------------------------------------------------------
# The test
# ----------------------------------------------------------------------------------------


def the_test(found: Material) -> str:
    selection = found.sets[SELECTION]
    judging = found.sets[JUDGING]
    practice = found.sets[questions.DEVELOPMENT]
    holds(
        [one.level for one in selection] == [one.level for one in judging],
        "Every selection question has a twin of the same kind among the judging questions.",
    )
    kinds = []
    for level in LEVELS:
        number = sum(one.level == level for one in judging)
        kinds.append(f'{number} of the kind "{questions.LEVELS[level]}"')
    models = len(found.rounds.models)
    rounds = len(found.rounds.rounds)
    items = [
        (
            f"{len(selection) + len(judging)} questions with known answers, in two sets of "
            f"{len(judging)}. The selection questions name the model of the assistant. The "
            "judging questions judge it. A model that is chosen on some questions is judged "
            "on others, or the judgement would flatter it."
        ),
        f"Each set holds {in_words(kinds)}.",
        (
            f"{len(practice)} more questions are for practice. The words that a model is "
            "told were tried on them, and they never count."
        ),
        (
            f"Every model answers every question {times(rounds)}, in {rounds} rounds: a "
            f"round is one job for each of the {models} models, each on a machine of its "
            "own. The same question does not always get the same answer on another machine, "
            "so every answer of every round counts."
        ),
        (
            "The settings are the same for every model and every round: temperature 0 and "
            f"the seed {setting.SEED}, at most {prompt.TOKENS_TO_PICK} tokens to pick and "
            f"{prompt.TOKENS_TO_WRITE} to write a query, and thinking switched off where a "
            "model has such a switch."
        ),
        (
            "An answer is taken as a person would see it, after the checks. It is right if "
            "it holds the known answer, wrong if it shows something else, and no answer if "
            "nothing is shown: the model declined, or its query was refused or did not run "
            "in both of its tries. For a question that has to be declined, no answer is "
            "right and a shown answer is wrong."
        ),
        (
            "The simple baseline is a look-up without a model: it shows, whole, the table "
            "whose description shares the most telling words with the question. It never "
            "declines."
        ),
        (
            "The model of the assistant is the one with the most right answers to the "
            "selection questions over all rounds together, then the one with fewer wrong "
            "answers, then the one with the smaller file."
        ),
        (
            "The assistant passes its test if that model gave more right answers to the "
            "judging questions than the look-up, and if at least half of its answers to "
            "them were right, over all rounds together."
        ),
    ]
    return bullets(items)


# ----------------------------------------------------------------------------------------
# The two sets of questions
# ----------------------------------------------------------------------------------------


def table_of_a_set(found: Material, set_name: str) -> str:
    """Right answers of every candidate in each round and over all rounds."""
    rounds = found.rounds
    header = ["Who answered"]
    header += [f"Round {number}" for number in range(1, len(rounds.rounds) + 1)]
    header += ["All rounds", "Wrong", "No answer"]
    rows = []
    for candidate in rounds.candidates:
        total = rounds.total(candidate, set_name)
        name = name_of(candidate)
        if candidate == rounds.chosen:
            name = f"**{name}**"
        rows.append(
            [
                name,
                *[str(one.total(candidate, set_name).right) for one in rounds.rounds],
                out_of(total),
                str(total.wrong),
                str(total.no_answer),
            ]
        )
    return table(header, rows)


def how_to_read_a_table(found: Material, set_name: str) -> str:
    asked = len(found.sets[set_name])
    return wrap(
        f"Right answers to the {asked} {set_name} questions in each round, and over "
        f'{in_every_round(found)} together. "Wrong" and "No answer" are counted over '
        f"{in_every_round(found)} together. The model of the assistant is in bold."
    )


def how_it_was_named(found: Material) -> str:
    """Which model the selection questions name, and by which part of the rule."""
    rounds = found.rounds
    chosen = rounds.chosen
    name = name_of(chosen)
    totals = {model: rounds.total(model, SELECTION) for model in rounds.models}
    sizes = {one.key: one.file.size for one in local.MODELS}
    best = totals[chosen]
    others = [model for model in rounds.models if model != chosen]
    holds(
        all(totals[model].right <= best.right for model in others),
        "No model gave more right answers to the selection questions than the chosen one.",
    )
    if not others:
        return wrap(f"{name} was the only model of the test, so the rule names it.")
    level = [model for model in others if totals[model].right == best.right]
    if not level:
        next_best = max(totals[model].right for model in others)
        return wrap(
            f"{name} gave the most right answers to the selection questions: {best.right}, "
            f"where the next model gave {next_best}. So the rule names it."
        )
    for model in level:
        holds(
            (totals[model].wrong, sizes[model]) > (best.wrong, sizes[chosen]),
            "Among models that are level, the rule names the one with fewer wrong answers, "
            "and then the one with the smaller file.",
        )
    still_level = [model for model in level if totals[model].wrong == best.wrong]
    said = (
        f"{in_words([name_of(model) for model in level])} gave as many right answers to the "
        f"selection questions as {name}: {best.right}. Among models that are level, the rule "
        "names the one with fewer wrong answers. "
    )
    wrong = in_words([f"{name_of(model)} {totals[model].wrong}" for model in level])
    said += f"{name} gave {best.wrong} wrong answers, and {wrong}. "
    if still_level:
        said += (
            f"{in_words([name_of(model) for model in still_level])} "
            f"{'is' if len(still_level) == 1 else 'are'} still level, so the size of the file "
            f"decides: the file of {name} is the smaller one. So the rule names {name}."
        )
    else:
        said += f"So the rule names {name}."
    return wrap(said)


def round_by_round(found: Material) -> str:
    """What each round alone would have named. It decides nothing."""
    rounds = found.rounds
    alone = [one.chosen for one in rounds.rounds]
    if all(model == rounds.chosen for model in alone):
        return wrap(
            "Each round alone would have named the same model. That decides nothing: the "
            "rule counts all rounds together."
        )
    said = in_words(
        [f"round {place} {name_of(model)}" for place, model in enumerate(alone, start=1)]
    )
    return wrap(
        f"Taken alone, the rounds do not agree: {said}. No single round names the model. The "
        "rule counts all rounds together, and that is what it was made for."
    )


def the_others_on_the_judging_questions(found: Material) -> str:
    rounds = found.rounds
    chosen = rounds.chosen
    mine = rounds.total(chosen, JUDGING).right
    others = [model for model in rounds.models if model != chosen]
    if not others:
        return ""
    better = [model for model in others if rounds.total(model, JUDGING).right > mine]
    if better:
        names = in_words([name_of(model) for model in better])
        return wrap(
            f"{names} gave more right answers to the judging questions than the model of the "
            "assistant. That changes nothing: the model was named on the selection "
            "questions, before the judging questions were read, and the verdict is about "
            "that model. What the other models did here is shown and decides nothing."
        )
    return wrap(
        "No other model gave more right answers to the judging questions than the model of "
        "the assistant. What the other models did here is shown and decides nothing."
    )


def the_verdict(found: Material) -> str:
    check = found.rounds.check
    first, second = conditions(found)
    return "\n\n".join([wrap(f"**{check.verdict}.**"), bullets([first, second])])


# ----------------------------------------------------------------------------------------
# By level
# ----------------------------------------------------------------------------------------


def by_level(found: Material) -> str:
    rounds = found.rounds
    header = ["Kind of question", *[name_of(candidate) for candidate in rounds.candidates]]
    rows = []
    for level in LEVELS:
        rows.append(
            [
                questions.LEVELS[level],
                *[
                    out_of(rounds.total(candidate, JUDGING, level))
                    for candidate in rounds.candidates
                ],
            ]
        )
    return table(header, rows)


def where_it_stops(found: Material) -> str:
    """Where the model of the assistant was right most often and least often."""
    rounds = found.rounds
    chosen = rounds.chosen
    name = name_of(chosen)
    with_an_answer = [level for level in LEVELS if level != questions.NO_ANSWER]
    totals = {level: rounds.total(chosen, JUDGING, level) for level in LEVELS}
    for level in LEVELS:
        holds(totals[level].questions > 0, "Every kind of question has questions.")
    parts = {level: totals[level].right / totals[level].questions for level in with_an_answer}
    most, least = max(parts.values()), min(parts.values())

    def kinds(value: float) -> tuple[str, str]:
        """The kinds of question with this share of right answers, and "kind" or "kinds"."""
        found_at = [level for level in with_an_answer if parts[level] == value]
        named = in_words(
            [f'"{questions.LEVELS[level]}" ({out_of(totals[level])})' for level in found_at]
        )
        return named, "kind" if len(found_at) == 1 else "kinds"

    if most == least:
        said = (
            f"Among the questions with a known answer, {name} was right equally often for "
            f"every kind: {kinds(most)[0]}."
        )
    else:
        best, best_word = kinds(most)
        worst, worst_word = kinds(least)
        said = (
            f"Among the questions with a known answer, {name} was right most often for the "
            f"{best_word} {best} and least often for the {worst_word} {worst}."
        )
    declined = totals[questions.NO_ANSWER]
    said += (
        f" Of its {answers(declined.questions)} to questions that had to be declined, "
        f"{declined.right} declined, as they should, and {declined.wrong} showed an answer."
    )
    holds(
        declined.right + declined.wrong == declined.questions,
        "A question that has to be declined is declined or gets a shown answer.",
    )
    return wrap(said)


# ----------------------------------------------------------------------------------------
# What the models did on the way
# ----------------------------------------------------------------------------------------


def records_of(found: Material, model: str) -> list[model_test.Record]:
    """Every record of a model: all questions of the test, in all rounds."""
    return [record for one in found.records for record in one[model]]


def on_the_way(found: Material) -> str:
    """The tables that were picked, and how often a model needed its second try."""
    rounds = found.rounds
    header = [
        "Model",
        "Picked the right tables",
        "Asked again for the tables",
        "Asked again for the query",
        "Requests without a usable reply",
    ]
    rows = []
    for model in rounds.models:
        both = score.together([rounds.total(model, name) for name in questions.SETS_OF_THE_TEST])
        records = records_of(found, model)
        holds(len(records) == both.questions, "Every answer of a model has its record.")
        rows.append(
            [
                name_of(model),
                f"{both.picked_the_right_tables} of {both.with_a_known_answer}",
                str(sum(ask.ASKED_AGAIN in (record.pick or "") for record in records)),
                str(sum(len(record.written) > 1 for record in records)),
                str(sum(record.refusal == ask.NO_REPLY for record in records)),
            ]
        )
    return table(header, rows)


def the_same_question_again(found: Material) -> str:
    """For how many questions the rounds gave the same outcome, and the same query."""
    rounds = found.rounds
    asked = [one.id for name in questions.SETS_OF_THE_TEST for one in found.sets[name]]
    header = ["Model", "Same outcome in every round", "Same query, or no query, in every round"]
    rows = []
    for model in rounds.models:
        outcomes: dict[str, set[str]] = {one: set() for one in asked}
        queries: dict[str, set[str]] = {one: set() for one in asked}
        for place, one_round in enumerate(rounds.rounds):
            for name in questions.SETS_OF_THE_TEST:
                for scored in one_round.scored[model, name]:
                    outcomes[scored.id].add(scored.outcome)
            for record in found.records[place][model]:
                queries[record.id].add(record.sql)
        rows.append(
            [
                name_of(model),
                f"{sum(len(found_) == 1 for found_ in outcomes.values())} of {len(asked)}",
                f"{sum(len(found_) == 1 for found_ in queries.values())} of {len(asked)}",
            ]
        )
    return table(header, rows)


def how_long(found: Material) -> str:
    rounds = found.rounds
    header = ["Model", "Publisher", "Size of the file", "Seconds for a question"]
    rows = []
    for model in rounds.models:
        seconds = sum(rounds.seconds(model, name) for name in questions.SETS_OF_THE_TEST)
        asked = sum(asked_in_all(found, name) for name in questions.SETS_OF_THE_TEST)
        one = local.model_of(model)
        rows.append([one.name, one.publisher, in_gb(one.file.size), f"{seconds / asked:.0f}"])
    return table(header, rows, words=2)


# ----------------------------------------------------------------------------------------
# Question by question
# ----------------------------------------------------------------------------------------


def question_by_question(found: Material) -> str:
    """What became of each judging question for the model of the assistant, in each round."""
    rounds = found.rounds
    chosen = rounds.chosen
    header = ["Question", "Kind"]
    header += [f"Round {number}" for number in range(1, len(rounds.rounds) + 1)]
    by_round = [
        {scored.id: scored.outcome for scored in one.scored[chosen, JUDGING]}
        for one in rounds.rounds
    ]
    rows = []
    for one in found.sets[JUDGING]:
        rows.append(
            [
                as_a_cell(one.question),
                questions.LEVELS[one.level],
                *[outcomes[one.id] for outcomes in by_round],
            ]
        )
    return table(header, rows, words=len(header))


# ----------------------------------------------------------------------------------------
# The practice runs
# ----------------------------------------------------------------------------------------


def practice_runs(found: Material) -> str:
    if not found.practice:
        return wrap("No practice run has saved records.")
    models = [one.key for one in local.MODELS]
    header = ["Run", "What it tried", *[name_of(model) for model in models], THE_LOOK_UP]
    rows = []
    for number in sorted(found.practice):
        run = found.practice[number]
        cells = []
        for candidate in (*models, LOOK_UP):
            if candidate in run.candidates:
                cells.append(out_of(run.total(candidate, questions.DEVELOPMENT)))
            else:
                cells.append("not asked")
        rows.append([str(number), WHAT_A_PRACTICE_RUN_TRIED[number], *cells])
    return table(header, rows, words=2)


# ----------------------------------------------------------------------------------------
# The fixed parts
# ----------------------------------------------------------------------------------------


def differences_of(found: Material, of_the_test: bool) -> list[last_word.Difference]:
    """The answers whose outcome BigQuery changed: those of the test, or of the practice runs."""
    look = found.second_look
    assert look is not None
    return [one for one in look.differences if one.unit.startswith(judged.ROUND) == of_the_test]


def outcomes_in_all(found: Material, of_the_test: bool) -> int:
    """How many outcomes the test has, or the practice runs: one for each answer."""
    units = found.rounds.rounds if of_the_test else tuple(found.practice.values())
    return sum(len(scored) for one in units for scored in one.scored.values())


def what_the_last_word_changed(found: Material) -> tuple[bool, bool]:
    """Whether BigQuery's outcomes name another model, and whether they give another verdict."""
    before = found.on_the_saved_copies
    assert before is not None
    return (
        before.chosen != found.rounds.chosen,
        before.check.verdict != found.rounds.check.verdict,
    )


def the_last_word_in_short(found: Material) -> str:
    """The line of "In short" on where the scores come from."""
    if found.second_look is None:
        return (
            "These scores were worked out on the saved copies of the result tables. BigQuery "
            'has the last word, in January 2027: the part "BigQuery has the last word" says '
            "how."
        )
    differ = len(differences_of(found, of_the_test=True))
    in_all = outcomes_in_all(found, of_the_test=True)
    other_model, other_verdict = what_the_last_word_changed(found)
    if not differ:
        came_out = f"not one of the {in_all:,} outcomes of the test changed"
    elif differ == 1:
        came_out = (
            f"1 of the {in_all:,} outcomes of the test changed. For that one, BigQuery's outcome "
            "counts"
        )
    else:
        came_out = (
            f"{differ:,} of the {in_all:,} outcomes of the test changed. For those, BigQuery's "
            "outcomes count"
        )
    if other_model and other_verdict:
        followed = " With them the selection questions name another model, and the verdict changed."
    elif other_model:
        followed = " With them the selection questions name another model. The verdict is the same."
    elif other_verdict:
        followed = " The model is the same, and the verdict changed."
    elif differ:
        followed = " The model and the verdict are the same."
    else:
        followed = ""
    return (
        "**These scores are BigQuery's.** They were first worked out on the saved copies of "
        "the result tables. Then a job ran every query in BigQuery as well, and "
        f'{came_out}.{followed} The part "BigQuery has the last word" says more.'
    )


def where_of(units: Sequence[str]) -> str:
    """ "Rounds 1 and 2" or "Practice run 3", for the units that an outcome changed in."""
    rounds = [unit.removeprefix(judged.ROUND) for unit in units if unit.startswith(judged.ROUND)]
    practice = [
        unit.removeprefix(judged.PRACTICE) for unit in units if unit.startswith(judged.PRACTICE)
    ]
    said = []
    if rounds:
        said.append(("Round " if len(rounds) == 1 else "Rounds ") + in_words(rounds))
    if practice:
        said.append(
            ("Practice run " if len(practice) == 1 else "Practice runs ") + in_words(practice)
        )
    return ", ".join(said)


def table_of_differences(found: Material, differences: Sequence[last_word.Difference]) -> str:
    """Each answer whose outcome BigQuery changed. The rounds of one answer share a row."""
    question = {one.id: one.question for asked in found.sets.values() for one in asked}
    rows: dict[tuple[str, str, str, str, str, str], list[str]] = {}
    for one in differences:
        key = (
            one.candidate,
            one.set_name,
            one.id,
            one.on_the_saved_copies,
            one.in_bigquery,
            one.given,
        )
        rows.setdefault(key, []).append(one.unit)
    header = [
        "Who",
        "Question",
        "Where",
        "On the saved copies",
        "In BigQuery",
        "Did BigQuery run the query",
    ]
    return table(
        header,
        [
            [
                name_of(candidate),
                as_a_cell(question[id]),
                where_of(units),
                before,
                now,
                "yes" if given == last_word.RAN else "no",
            ]
            for (candidate, _, id, before, now, given), units in rows.items()
        ],
        words=len(header),
    )


def the_second_look(found: Material) -> str:
    """The part on BigQuery's last word, once the second look is saved."""
    look = found.second_look
    before = found.on_the_saved_copies
    assert look is not None and before is not None
    rounds = found.rounds
    parts = [
        wrap(
            "BigQuery's result is the reference of this project, and the local database "
            "DuckDB is a test bench. The scores of the test were first worked out on the "
            "bench: on the saved copies of the result tables. Then one job put every known "
            "query, every query that a model wrote and every query of the look-up to "
            f"BigQuery as well ([run {look.run}]({REPOSITORY}/actions/runs/{look.run})), and "
            "the same code scored what BigQuery gave. No AI model ran in that job. **The "
            "scores on this page are BigQuery's.** The rules of this second look were "
            'written down before its job was built: [decisions.md](decisions.md), "Step '
            '6.3: the second look".'
        )
    ]

    said = (
        f"**What BigQuery ran.** The models and the look-up wrote {look.queries:,} different "
        "queries, in the rounds of the test and in the practice runs together. "
    )
    if not look.queries_not_run:
        said += "BigQuery ran every one of them. "
    else:
        said += (
            f"BigQuery ran {look.queries - look.queries_not_run:,} of them and did not run "
            f"{look.queries_not_run:,}. A query that BigQuery does not run shows no answer, "
            'as in the assistant: that is "no answer" for a question with a known answer, '
            "and a right outcome for a question that has to be declined. "
        )
    if not look.known_queries_not_run:
        said += (
            f"It also ran all {look.known_queries:,} known queries, so every known answer "
            "behind these scores is BigQuery's."
        )
    else:
        said += (
            f"Of the {look.known_queries:,} known queries it did not run "
            f"{look.known_queries_not_run:,}. For the questions of those, the known answer "
            "of the saved copies stands: a known query is how the builder wrote a known "
            "answer down, so a query that BigQuery cannot run is the builder's mistake and "
            "not a model's."
        )
    parts.append(wrap(said))

    test = differences_of(found, of_the_test=True)
    in_all = outcomes_in_all(found, of_the_test=True)
    every = f"every answer of every model and of the look-up, in each of {in_every_round(found)}"
    other_model, other_verdict = what_the_last_word_changed(found)
    now, then = rounds.check, before.check
    if not test:
        parts.append(
            wrap(
                f"**Not one of the {in_all:,} outcomes of the test changed**: {every}, has "
                "the same outcome in BigQuery as on the saved copies. So the model and the "
                "verdict are the ones that the saved copies gave."
            )
        )
    else:
        parts.append(
            wrap(
                f"**{len(test):,} of the {in_all:,} outcomes of the test changed.** An "
                f"outcome is what became of one answer: {every}. Where BigQuery's outcome "
                "is another one than on the saved copies, BigQuery's counts. The table "
                "lists each such answer."
            )
        )
        parts.append(table_of_differences(found, test))
        if other_model:
            model = (
                "**The model changed.** On the saved copies the selection questions named "
                f"{name_of(before.chosen)}. By BigQuery's outcomes they name "
                f"{name_of(rounds.chosen)}, and that is the model of the assistant "
                "wherever this page speaks of it. The assistant and the weekly run use it "
                "from now on. The trial of the weekly brief was written by "
                f"{name_of(before.chosen)}."
            )
        else:
            model = (
                f"By BigQuery's outcomes the selection questions name {name_of(rounds.chosen)}, "
                "as they did on the saved copies."
            )
        counted = (
            f"On the judging questions {then.right} of the {then.questions} answers of "
            f"{name_of(before.chosen)} were right on the saved copies, and {now.right} of the "
            f"{now.questions} answers of {name_of(rounds.chosen)} are right in BigQuery."
        )
        if other_verdict:
            verdict = (
                f'**The verdict changed.** On the saved copies it was "{then.verdict}". By '
                f'BigQuery\'s outcomes it is "{now.verdict}".'
            )
        else:
            verdict = f"The verdict is the same: {lower_first(now.verdict)}."
        parts.append(wrap(f"{model} {counted} {verdict}"))

    if found.practice:
        practice = differences_of(found, of_the_test=False)
        of_practice = outcomes_in_all(found, of_the_test=False)
        if not practice:
            parts.append(
                wrap(
                    "The practice runs were looked at again as well, and they still decide "
                    f"nothing. Not one of their {of_practice:,} outcomes changed."
                )
            )
        else:
            parts.append(
                wrap(
                    "The practice runs were looked at again as well, and they still decide "
                    f"nothing. {len(practice):,} of their {of_practice:,} outcomes changed:"
                )
            )
            parts.append(table_of_differences(found, practice))
    return "\n\n".join(parts)


def bigquery_has_the_last_word(found: Material) -> str:
    if found.second_look is not None:
        return the_second_look(found)
    return wrap(
        "BigQuery's result is the reference of this project, and the local database DuckDB "
        "is a test bench. The scores on this page were worked out on the bench: on the "
        "saved copies of the result tables. On or after 1 Jan 2027 a job runs every known "
        "query and every query that a model wrote in BigQuery as well, and the same code "
        "scores what BigQuery gives. Where an outcome differs, BigQuery's counts: the model "
        "and the verdict are worked out again, and this page will say what changed. **That "
        "has not happened yet.** It waits for January because December's free allowance of "
        "BigQuery was nearly used up."
    )


def cannot_say(found: Material) -> str:
    asked = len(found.sets[JUDGING])
    return bullets(
        [
            (
                "The questions were written by the builder of the assistant, who knew the "
                "tables. Questions of other people would be worded in other ways."
            ),
            (
                f"A set has {asked} questions, and several answers to one question are not "
                "several questions: a model that misreads a question tends to misread it "
                "every time."
            ),
            (
                "The rounds ran on the machines that GitHub handed out. One more round could "
                "come out otherwise."
            ),
            (
                "The look-up is a low bar. It can be right only where the known answer is a "
                "whole table. The second condition of the verdict is there for that reason."
            ),
            (
                "The models are small ones that run without a graphics card, with their "
                "thinking switched off and at temperature 0, which is not what every "
                "publisher recommends for its model. A larger hosted model might do better, "
                "and so might the same models with other settings. Neither was tried."
            ),
            (
                "A right query is no proof that an answer is understood rightly. Every "
                "figure of the project has limits that only the page of its step lists, and "
                "the assistant shows only the cautions of the tables that a query read."
            ),
            (
                "The assistant answers from the result tables of the project and from "
                "nothing else. It knows nothing about a single customer, about money or "
                "about what a discount would do."
            ),
        ]
    )


def can_change() -> str:
    return bullets(
        [
            "Where the assistant lives: a job on GitHub, or a page of a portal or dashboard.",
            (
                "The model: another open one, a larger hosted one behind the same setting, "
                "which needs a key that only the owner can create, or none."
            ),
            "The list of tables and the safety checks, which can be made stricter at any time.",
            "The questions, their kinds and what has to be declined.",
            "The number of rounds and the settings of the models.",
            (
                "The rule of the scoring, the look-up, the rule that names the model, and the "
                "two conditions of the verdict with their half."
            ),
            (
                "A change after the result is known is a new rule. It needs new questions "
                "where the old ones were used to make it, and this page has to say so."
            ),
        ]
    )


def how_made(found: Material) -> str:
    rounds = found.rounds
    runs = sorted({run for one in rounds.rounds for run in one.runs.values()}, key=int)
    links = in_words([f"[run {run}]({REPOSITORY}/actions/runs/{run})" for run in runs])
    jobs = len(rounds.rounds) * len(rounds.models)
    practice = sorted(
        {run for one in found.practice.values() for run in one.runs.values()}, key=int
    )
    said = (
        "Code writes this page (`src/retail/reports/assistant_page.py`) from the saved "
        "records of the test, `reports/model_test`. A record holds what a model wrote for "
        "one question: its pick, its query, and why a query could not be used. The records "
        f"were printed by {jobs} jobs on GitHub, in {links}. The logs of those jobs are "
        "public, and anybody can score them with the code of this repository "
        "(`src/retail/assistant/judged.py`)."
    )
    if practice:
        said += (
            " The practice runs: "
            + in_words([f"[run {run}]({REPOSITORY}/actions/runs/{run})" for run in practice])
            + "."
        )
    if found.second_look is not None:
        run = found.second_look.run
        said += (
            f" BigQuery had the last word in [run {run}]({REPOSITORY}/actions/runs/{run}). "
            "The lines of that job are saved in `reports/model_test/bigquery`, and "
            "`src/retail/assistant/last_word.py` is its code. What this page says for each "
            "way in which that job could come out was written and pushed before the job ran."
        )
    said += (
        " The code of this page was pushed before a record of the test was read. "
        '[decisions.md](decisions.md), "Step 6.3: the test of the models", has the rules '
        "and what happened when the test ran."
    )
    return wrap(said)


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def render(found: Material) -> str:
    check_the_material(found)
    rounds = found.rounds
    blocks = [
        "# Step 6.3: ask the data",
        (
            "<!-- This page is written by src/retail/reports/assistant_page.py from the saved\n"
            "     records of the test of the models. Change that file and run it again. Do not\n"
            "     change this page by hand. -->"
        ),
        wrap(
            "This page is about the ask-the-data assistant. A person types a question about "
            "the results of the project. A small AI model writes a query for it, code checks "
            "the query, and the answer comes back with the query shown. The page says how "
            "the assistant works, and how its model was chosen and judged by a test on "
            "questions with known answers. The rules of that test were written down before "
            'any model saw a question of it: [decisions.md](decisions.md), "Step 6.3: the '
            'test of the models".'
        ),
        "## In short",
        in_short(found),
        "## How the assistant works",
        how_it_works(found),
        "## The test, in a few lines",
        the_test(found),
        "## Which model the selection questions name",
        how_to_read_a_table(found, SELECTION),
        table_of_a_set(found, SELECTION),
        how_it_was_named(found),
        round_by_round(found),
        "## The verdict: the judging questions",
        how_to_read_a_table(found, JUDGING),
        table_of_a_set(found, JUDGING),
        the_verdict(found),
        the_others_on_the_judging_questions(found),
        "## By kind of question",
        wrap(
            "Right answers to the judging questions by kind of question, over "
            f"{in_every_round(found)} together."
        ),
        by_level(found),
        where_it_stops(found),
        "## What the models did on the way",
        wrap(
            f'All questions of the test, over {in_every_round(found)} together. "Picked the '
            'right tables" counts the questions with a known answer for which the tables '
            "that a model picked hold every table of the known query. A model is asked again "
            "for the tables when its first answer names no table of the list and is not the "
            'word "none" either, and for the query when the checks refuse its first query or '
            "the query does not run. A request without a usable reply is one that the server "
            "of the model answered with an error: that question counts as no answer."
        ),
        on_the_way(found),
        "## The same question, asked again",
        wrap(
            "The reason for the rounds: for how many of the questions of the test a model "
            "came to the same outcome in every round, and for how many its query was the "
            "very same in every round, or it had no query in any round. The look-up gives "
            "the same answer every time."
        ),
        the_same_question_again(found),
        "## How long a model takes",
        wrap(
            "The average time for one question, for the pick and the query together, on a "
            "machine of GitHub with four processors and no graphics card. The first question "
            "of a job takes longest, because the model reads the list of all tables once."
        ),
        how_long(found),
        "## Question by question",
        wrap(
            f"What became of each judging question for {name_of(rounds.chosen)}, the model of "
            'the assistant, in each round. For a question of the last kind, "right" means '
            "that the assistant showed no answer, as it should."
        ),
        question_by_question(found),
        "## What the practice runs gave",
        wrap(
            "Before the test, the words that a model is told were tried on the practice "
            "questions. The table shows the right answers to them in each practice run. "
            "**A practice run decides nothing**: the questions are few, and none of them is "
            "a question of the test."
        ),
        practice_runs(found),
        "## BigQuery has the last word",
        bigquery_has_the_last_word(found),
        "## What this page cannot say",
        cannot_say(found),
        "## What the owner of the project can change",
        can_change(),
        "## How this page is made",
        how_made(found),
    ]
    return "\n\n".join(block for block in blocks if block) + "\n"


def main(folder: Path = judged.FOLDER, page: Path = PAGE) -> int:
    try:
        text = render(material(folder))
    except PROBLEMS as problem:
        print(f"Stopped: {problem}")
        return 1
    page.write_text(text, encoding="utf-8")
    print(f"Wrote {page}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
