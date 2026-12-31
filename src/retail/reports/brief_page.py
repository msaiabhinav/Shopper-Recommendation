"""Write the page of steps 6.1 and 6.2: the weekly run and the weekly brief.

    uv run python -m retail.reports.brief_page

The page is docs/weekly_brief.md. It is written from the saved records of the trial of the
brief (reports/brief_trial): what the model wrote for each of the 13 weeks of the replay.
retail.brief.trial judges those records once more by the checks of retail.brief.words, and
this file turns what comes out into a page. So nothing on the page is typed by hand, with
two exceptions that the page names: one line on what each practice run tried, and the
reading by hand of the paragraphs that are shown (reports/brief_trial/read_by_hand.json).

The trial has no pass line and no verdict. Every sentence that depends on what the model
wrote is written here for every outcome: a paragraph is shown for all weeks, for some or for
none, at the first try or at the second, the reading by hand found every paragraph right or
not, or has not been done. tests/test_brief_page.py writes the page from made-up records for
each of them.

This file was pushed before the trial ran. Change a sentence of it only to mend a mistake,
never to suit what the model wrote. docs/decisions.md, "Step 6.2: the weekly brief" and
"Step 6.1: the weekly run", has the rules.

The page does not read the briefs of the weekly run. A new one appears every week, and the
page would be out of date every week. The list of all briefs, briefs/README.md, shows them.
"""

from __future__ import annotations

import json
import sys
import textwrap
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from retail.ai import local
from retail.assistant import judged, model_test
from retail.brief import figures, summary, trial, weeks, words, write
from retail.brief.figures import day
from retail.reports.charts import in_words
from retail.reports.findings import REPOSITORY, FindingsError, bullets, table, wrap

PAGE = Path("docs/weekly_brief.md")

# Until 31 Dec 2026 the code of stage 6 waited on a side branch: docs/decisions.md says
# why. This became False in the push that brought the code to the main branch. Both
# wordings were written before the trial ran.
ON_THE_SIDE_BRANCH = False
SIDE_BRANCH = "claude/stage-6"

# The commit of the side branch in which the words for the model, the facts and the checks
# were fixed. The rules on docs/decisions.md name it as well.
FIXED_IN = "6558b506494fa475ae8bf7748f21ab3a054762eb"

# The week whose facts the page shows as an example of what the model reads.
EXAMPLE_PLACE = 2

# The weekly run, tried once from end to end before its schedule began: the number of that
# run on GitHub and its day. Nothing at all until it has been tried. Both wordings were
# written before the trial of the brief ran.
THE_WEEKLY_RUN_WAS_TRIED: tuple[str, date] | None = ("52871974882", date(2026, 12, 30))

# What each practice run tried, in the words of the page. What became of its paragraphs
# comes from the saved records. A practice run decides nothing.
WHAT_A_PRACTICE_RUN_TRIED = {
    1: "The first words. The model was shown each figure as a line with its name.",
    2: (
        "The model is shown how a sentence reads, with letters where the numbers go, and is "
        "asked for 60 words where the check allows 80. New checks refuse a copied line."
    ),
    3: "The model is handed every figure in a plain sentence of its own.",
    4: (
        'The model is told to begin every sentence with "This week" or "Last week", as the '
        "facts do. This is the wording of the trial."
    ),
}

# What each of the six checks refuses, in the words of the page and in the order of the
# checks. A test makes sure that every kind of fault of words.py has its line.
WHAT_A_CHECK_REFUSES = {
    words.FORM: (
        f"A text that is no plain paragraph of {words.FEWEST_WORDS} to {words.MOST_WORDS} "
        f"words and at most {words.MOST_SENTENCES} sentences. A paragraph without any "
        "figure. A sentence that begins with a number, a number with a colon in front of "
        "it or a capital letter right after it, and a single letter where a number belongs: "
        "those are lines of the facts that were copied, and no sentences."
    ),
    words.NOT_A_FIGURE: (
        "A number that the model was not handed, or one that is written in another way. So "
        "the model can neither round a figure nor work out a new one."
    ),
    words.NOT_NAMED: (
        "A figure in a sentence that does not hold the words for what the figure counts. A "
        'figure of the week before in a sentence that does not say "last week". Two '
        "figures that stand in another order than the two things that they count. And a "
        "sentence about reduced prices with another figure mixed into it."
    ),
    words.COMPARISON: (
        'A sentence that says "more" or "fewer" about two things that the brief itself '
        "does not set side by side, or that says it the other way round than the figures. "
        'Words such as "the highest" are refused, because code cannot check them.'
    ),
    words.AMOUNT_IN_WORDS: (
        'Words that give an amount without a figure, such as "half", "twice" or "slightly".'
    ),
    words.WORDING: (
        "Anything about sending something, about vouchers, about the size of a discount, "
        "about money, about what "
        "customers did other than buying, about why something happened, about what will "
        "happen or what rose or fell, advice, a chance, and the name of a retailer."
    ),
}

# The paragraphs of the trial that are shown are read once by hand, against the figures.
READ_BY_HAND_FILE = "read_by_hand.json"
WHAT_A_READING_IS = (
    "The paragraphs of the trial of the weekly brief that are shown, read by hand against "
    "the figures of their briefs."
)
# The most that a note of the reading may hold.
MOST_CHARACTERS_OF_A_NOTE = 400

PROBLEMS = (
    FindingsError,
    trial.TrialError,
    summary.SummaryError,
    figures.FiguresError,
    write.BriefError,
    weeks.WeeksError,
    judged.JudgedError,
    local.LocalModelError,
)


@dataclass(frozen=True)
class Read:
    """What the reader found in one paragraph: whether it is right, and one line of why."""

    right: bool
    note: str


@dataclass(frozen=True)
class Reading:
    """The reading by hand: who read, when, which records, and what was found for each week."""

    read_by: str
    day: date
    fingerprint: str
    weeks: Mapping[date, Read]


@dataclass(frozen=True)
class Week:
    """What became of one week of the trial, as the saved outcome has it."""

    position: int
    week: date
    tried_before: bool
    paragraphs: int
    shown: bool
    no_reply: bool
    # The kinds of fault in the first paragraph, and in the last one of a week whose brief
    # shows its figures only.
    first: tuple[str, ...]
    last: tuple[str, ...]
    seconds: int

    @property
    def at_the_first_try(self) -> bool:
        return self.shown and self.paragraphs == 1

    @property
    def at_the_second_try(self) -> bool:
        return self.shown and self.paragraphs == 2


@dataclass(frozen=True)
class Material:
    """Everything that the page is written from."""

    source: trial.Source
    briefs: tuple[write.Brief, ...]
    # The outcome as the records give it now, and as it was saved.
    outcome: Mapping[str, object]
    saved_outcome: Mapping[str, object]
    # The briefs of the trial as they are kept, and as the code writes them, by place.
    kept: Mapping[int, str | None]
    written: Mapping[int, str]
    # The practice runs with saved records, by their number, and what the checks make of
    # what the model wrote in them, by place.
    practice: Mapping[int, trial.Source]
    practice_written: Mapping[int, Mapping[int, words.Written]]
    reading: Reading | None
    # The model that the test of step 6.3 names now.
    chosen: str
    # The figures of the week that the page shows as an example.
    example: figures.Figures

    @property
    def weeks(self) -> tuple[Week, ...]:
        return weeks_of(self.outcome)

    @property
    def fingerprint(self) -> str:
        return fingerprint_of(self.source)


# ----------------------------------------------------------------------------------------
# Reading what is saved
# ----------------------------------------------------------------------------------------


def holds(condition: bool, sentence: str) -> None:
    """Stop unless the saved records support what a sentence of the page says."""
    if not condition:
        raise FindingsError(f"The saved records no longer support this sentence: {sentence}")


def fingerprint_of(source: trial.Source) -> str:
    """The fingerprint of saved records, as the job printed it at their end."""
    return model_test.fingerprint([trial.as_line(record) for record in source.records])


def weeks_of(outcome: Mapping[str, object]) -> tuple[Week, ...]:
    """The weeks of an outcome of the trial."""
    rows = outcome["weeks"]
    if not isinstance(rows, list):
        raise FindingsError("The outcome of the trial has no weeks.")
    return tuple(
        Week(
            position=int(row["position"]),
            week=date.fromisoformat(str(row["week"])),
            tried_before=bool(row["tried_before"]),
            paragraphs=int(row["paragraphs"]),
            shown=bool(row["shown"]),
            no_reply=bool(row["no_reply"]),
            first=tuple(row["found_in_the_first"]),
            last=tuple(row["found_in_the_last"]),
            seconds=int(row["seconds"]),
        )
        for row in rows
    )


def plain_line(value: object, what: str, most: int) -> str:
    """A short line of plain characters that a person typed. Stops if it is anything else."""
    if not isinstance(value, str) or not value.strip() or len(value) > most:
        raise FindingsError(f"The reading by hand has no usable {what}.")
    if not value.isprintable() or words.MARKS.search(value):
        raise FindingsError(f"The {what} of the reading by hand is no plain line.")
    return " ".join(value.split())


def reading(folder: Path) -> Reading | None:
    """The reading by hand, or nothing at all if the paragraphs have not been read yet."""
    file = folder / READ_BY_HAND_FILE
    if not file.exists():
        return None
    try:
        content = json.loads(file.read_text(encoding="utf-8"))
        if not isinstance(content, dict) or content.get("what") != WHAT_A_READING_IS:
            raise FindingsError("The reading by hand is another kind of file.")
        if sorted(content) != ["day", "fingerprint", "read_by", "weeks", "what"]:
            raise FindingsError("The reading by hand has other parts than it should.")
        entries = content["weeks"]
        if not isinstance(entries, dict):
            raise FindingsError("The reading by hand has no weeks.")
        found = {}
        for week, entry in entries.items():
            if not isinstance(entry, dict) or sorted(entry) != ["note", "right"]:
                raise FindingsError("An entry of the reading by hand has other parts.")
            if not isinstance(entry["right"], bool):
                raise FindingsError("An entry of the reading by hand says neither yes nor no.")
            note = plain_line(entry["note"], "note", MOST_CHARACTERS_OF_A_NOTE)
            found[date.fromisoformat(str(week))] = Read(entry["right"], note)
        return Reading(
            read_by=plain_line(content["read_by"], "reader", 60),
            day=date.fromisoformat(str(content["day"])),
            fingerprint=str(content["fingerprint"]),
            weeks=found,
        )
    except (OSError, ValueError) as problem:
        raise FindingsError(f"The reading by hand cannot be read: {problem}") from None


def practice_runs(folder: Path) -> list[int]:
    """The practice runs with saved records, by their number."""
    return sorted(
        number
        for number in range(1, 10)
        if (trial.practice_folder(number, folder) / trial.RECORDS_FILE).exists()
    )


def material(root: Path = Path(), chosen: str | None = None) -> Material:
    """Read the saved records of the trial and of the practice runs, and judge them anew."""
    folder = root / trial.FOLDER
    source = trial.saved(folder)
    tables = figures.saved_tables(root)
    briefs = tuple(trial.briefs_of(source, tables))
    kept: dict[int, str | None] = {}
    for brief in briefs:
        file = root / write.file_of(brief.place, trial=True)
        kept[brief.place.position] = file.read_text(encoding="utf-8") if file.exists() else None
    practice = {
        number: trial.saved(trial.practice_folder(number, folder))
        for number in practice_runs(folder)
    }
    practice_written = {
        number: {
            record.position: words.first_that_passes(
                record.texts, figures.figures_of(record.position, tables)
            )
            for record in run.records
        }
        for number, run in practice.items()
    }
    if chosen is None:
        chosen = str(judged.result(judged.FOLDER)["chosen"])
    return Material(
        source=source,
        briefs=briefs,
        outcome=trial.outcome_of(source, briefs),
        saved_outcome=trial.outcome(folder),
        kept=kept,
        written={brief.place.position: write.as_page(brief, tables) for brief in briefs},
        practice=practice,
        practice_written=practice_written,
        reading=reading(folder),
        chosen=local.model_of(chosen).key,
        example=figures.figures_of(EXAMPLE_PLACE, tables),
    )


# ----------------------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------------------


def number_of(number: int, one: str, many: str) -> str:
    """ "1 brief" and "3 briefs"."""
    return f"{number} {one if number == 1 else many}"


def link_to(position: int) -> str:
    """The address of a brief of the trial, as the page of the step reaches it."""
    place = weeks.Place(1, position, weeks.real_week(date(2026, 12, 30)))
    return "../" + write.file_of(place, trial=True).as_posix()


def week_of(position: int) -> date:
    return weeks.replay_weeks()[position - 1]


def as_a_block(text: str) -> str:
    """A text as the model reads it, in a block, with long lines broken for the page."""
    lines = []
    for line in text.split("\n"):
        rest = "  " if line.startswith("- ") else ""
        lines += textwrap.wrap(
            line,
            width=96,
            subsequent_indent=rest,
            break_long_words=False,
            break_on_hyphens=False,
        ) or [""]
    return "```text\n" + "\n".join(lines) + "\n```"


def as_a_quote(paragraph: str) -> str:
    """A paragraph of the model that passed the checks, set apart as a quote."""
    return "> " + wrap(paragraph).replace("\n", "\n> ")


def shown_of(found: Material) -> list[write.Brief]:
    """The briefs of the trial that show a paragraph of the model."""
    return [brief for brief in found.briefs if brief.paragraph is not None]


def shape_of(paragraph: str) -> str:
    """A paragraph without its numbers: what is left says how it reads."""
    return " ".join(words.A_NUMBER.sub("0", paragraph).split())


def how_many_show(some: Sequence[Week], of_what: str) -> str:
    """One or two sentences on how many briefs show a paragraph, for every outcome."""
    asked = len(some)
    first = sum(week.at_the_first_try for week in some)
    second = sum(week.at_the_second_try for week in some)
    shown = first + second
    rest = asked - shown
    if asked == 0:
        return ""
    if shown == 0:
        if asked == 1:
            return f"The brief {of_what} shows no paragraph of the model, only its figures."
        return (
            f"None of the {asked} briefs {of_what} shows a paragraph of the model. All of "
            "them show their figures only."
        )
    if second == 0:
        tries = "written at the first try" if shown == 1 else "each written at the first try"
    elif first == 0:
        tries = "written at the second try" if shown == 1 else "each written at the second try"
    else:
        tries = f"{first} written at the first try and {second} at the second"
    if rest == 0:
        if asked == 1:
            return f"The brief {of_what} shows a paragraph of the model, {tries}."
        mark = ":" if first and second else ","
        return f"All {asked} briefs {of_what} show a paragraph of the model{mark} {tries}."
    mark = ":" if first and second else ","
    verb = "shows" if shown == 1 else "show"
    others = (
        "The other one shows its figures only."
        if rest == 1
        else f"The other {rest} show their figures only."
    )
    return (
        f"{shown} of the {asked} briefs {of_what} {verb} a paragraph of the model{mark} "
        f"{tries}. {others}"
    )


# ----------------------------------------------------------------------------------------
# What has to hold before the page is written
# ----------------------------------------------------------------------------------------


def check_the_material(found: Material) -> None:
    """Stop unless the saved files fit together and the page can be written from them."""
    holds(
        found.outcome == found.saved_outcome,
        "the saved outcome of the trial is what the checks make of the saved records",
    )
    listed = found.weeks
    holds(
        [week.position for week in listed] == list(range(1, weeks.POSITIONS + 1)),
        f"the trial holds each of the {weeks.POSITIONS} weeks of the replay once",
    )
    for week, brief in zip(listed, found.briefs, strict=True):
        position = week.position
        holds(
            brief.place.position == position and week.week == brief.place.week,
            "a week of the outcome is the week of its brief",
        )
        holds(
            found.kept[position] == found.written[position],
            f"the brief of the trial for the week from {day(week.week)} is what the code "
            "writes from the records",
        )
        holds(
            week.shown == (brief.paragraph is not None),
            "a brief shows a paragraph where the outcome says so",
        )
        holds(
            week.tried_before == (position in trial.PRACTISED),
            "the outcome marks the weeks of the practice runs",
        )
        holds(
            0 <= week.paragraphs <= words.TRIES,
            f"the model wrote at most {words.TRIES} paragraphs for a week",
        )
        holds(
            not week.shown or week.paragraphs >= 1,
            "a paragraph that is shown was written",
        )
        holds(
            not week.at_the_first_try or not week.first,
            "a paragraph that is shown at the first try has no fault",
        )
        holds(
            not week.at_the_second_try or bool(week.first),
            "a second paragraph was written because the first had a fault",
        )
        holds(
            not week.shown or not week.last,
            "a paragraph that is shown has no fault",
        )
    holds(
        set(WHAT_A_CHECK_REFUSES) == set(words.KINDS),
        "the page has a line for every check",
    )
    holds(
        set(found.practice) <= set(WHAT_A_PRACTICE_RUN_TRIED),
        "the page says what every practice run tried",
    )
    for run in found.practice.values():
        holds(
            {record.position for record in run.records} <= set(trial.PRACTISED),
            "a practice run wrote for the weeks of the practice runs only",
        )
    if found.reading is not None:
        holds(
            found.reading.fingerprint == found.fingerprint,
            "the reading by hand read the records of this trial",
        )
        holds(
            set(found.reading.weeks) == {brief.place.week for brief in shown_of(found)},
            "the reading by hand has an entry for each paragraph that is shown, and for no other",
        )


# ----------------------------------------------------------------------------------------
# In short
# ----------------------------------------------------------------------------------------


def what_the_reading_found(found: Material) -> str:
    """One or two sentences on the reading by hand, for every outcome."""
    shown = len(shown_of(found))
    if shown == 0:
        return "No paragraph is shown, so there was none to read by hand."
    if found.reading is None:
        return (
            "The paragraphs that are shown have not been read by hand yet, so this page "
            "cannot say whether they are right."
        )
    wrong = sum(not read.right for read in found.reading.weeks.values())
    reader = "One reader read them, the builder of the checks, so this is no second opinion."
    if shown == 1:
        if wrong == 0:
            return (
                "Read by hand against the figures of its brief, the one paragraph that is "
                f"shown says what the figures say. {reader.replace('them', 'it')}"
            )
        return (
            "Read by hand against the figures of its brief, the one paragraph that is "
            "shown says something that the figures do not say. The checks let it through, "
            "and it stays in its brief as an example of what code cannot check."
        )
    if wrong == 0:
        return (
            f"Read by hand against the figures of their briefs, all {shown} paragraphs "
            f"that are shown say what the figures say. {reader}"
        )
    stays = (
        "It stays in its brief as an example"
        if wrong == 1
        else "They stay in their briefs as examples"
    )
    return (
        f"Read by hand against the figures of their briefs, {wrong} of the {shown} "
        f"paragraphs that are shown {'says' if wrong == 1 else 'say'} something that the "
        f"figures do not say. The checks let {'it' if wrong == 1 else 'them'} through. "
        f"{stays} of what code cannot check."
    )


def how_alike(found: Material) -> str:
    """How many ways the shown paragraphs read once their numbers are taken out."""
    paragraphs = [str(brief.paragraph) for brief in shown_of(found)]
    if len(paragraphs) < 2:
        return ""
    shapes = Counter(shape_of(paragraph) for paragraph in paragraphs)
    most = max(shapes.values())
    if len(shapes) == 1:
        return (
            f"Once their numbers are taken out, all {len(paragraphs)} paragraphs are one "
            "and the same text: the model wrote one paragraph and put the figures of each "
            "week into it."
        )
    if len(shapes) == len(paragraphs):
        return (
            f"Once their numbers are taken out, no two of the {len(paragraphs)} paragraphs "
            "are the same text."
        )
    return (
        f"Once their numbers are taken out, the {len(paragraphs)} paragraphs are "
        f"{len(shapes)} different texts. The most common one stands in {most} briefs."
    )


def the_model_now(found: Material) -> str:
    """A sentence for the case that the test of step 6.3 names another model by now."""
    if found.chosen == found.source.model.key:
        return ""
    return (
        f" Since then the test of step 6.3 names another model, "
        f"{local.model_of(found.chosen).name}, and the weekly run uses that one. The words "
        "for the model were never tried on it."
    )


def in_short(found: Material) -> str:
    listed = found.weeks
    model = found.source.model
    untried = [week for week in listed if not week.tried_before]
    points = [
        (
            "**A weekly brief is a page to read.** It tells the marketing team of a fashion "
            "retailer what is known on the first morning of a week and how the week before "
            f"turned out. The project plays the last weeks of its data again, "
            f"{weeks.POSITIONS} weeks in all, one week of the data for each real week, and "
            "writes one brief for each. Nothing is sent to anybody."
        ),
        (
            "**Code writes every figure of a brief, and an AI model writes one paragraph.** "
            f"The model is {model.name}, a small open model of {model.publisher} that runs "
            "inside the job, without a key. It is handed every figure in a plain sentence "
            "and writes two or three sentences at the top of the brief. Code checks them, "
            "and a paragraph that fails twice is left out. The brief is complete without "
            "it: it then shows its figures only."
        ),
        (
            f"**The trial let the model write for all {weeks.POSITIONS} weeks once.** "
            + how_many_show(listed, "of the trial")
            + the_model_now(found)
        ),
        (
            f"**The words for the model had been tried on {len(listed) - len(untried)} of "
            f"the {len(listed)} weeks before.** " + how_many_show(untried, "of the other weeks")
        ),
        f"**The reading by hand.** {what_the_reading_found(found)}",
    ]
    alike = how_alike(found)
    if alike:
        points.append(
            f"**How alike the paragraphs are.** {alike} Whatever its words, a paragraph "
            "holds only figures that its brief shows as well."
        )
    points += [
        (
            "**The trial has no pass line and no verdict.** A brief without a paragraph is "
            "no failure: it is what the design asks for when a paragraph cannot be "
            "trusted. The simple baseline is the brief that code writes, and it is always "
            "complete."
        ),
        (
            "**The weekly run moves the replay by one week, on Wednesdays.** No model "
            "learns in it and no table is built anew: the scores and the lists of every "
            "week exist since earlier steps. Before the replay moves, the run makes sure "
            "that the result tables in BigQuery are still the ones that the saved copies "
            "show. The model never runs on a machine that holds a key."
        ),
        (
            "**What to keep in mind.** Code can check that a figure stands next to the "
            "right words. It cannot check what a sentence means. The trial is one draw: "
            f"{weeks.POSITIONS} weeks, each written once. And every figure of a brief has "
            "the limits that the page of its own step lists."
        ),
    ]
    return bullets(points)


# ----------------------------------------------------------------------------------------
# What a brief holds, and what the model is shown
# ----------------------------------------------------------------------------------------


def what_a_brief_holds() -> str:
    names = in_words([f"`{name}`" for name in figures.TABLES])
    example = week_of(EXAMPLE_PLACE)
    last = weeks.POSITIONS
    return "\n\n".join(
        [
            wrap(
                "A brief is written as the marketing team could have read it on the first "
                "morning of a week of the data. So it holds only what was known by then, "
                "in two parts."
            ),
            bullets(
                [
                    (
                        "**This week.** How many customers have a score of the purchase "
                        "model, how many of them stand in the top tenth of its order, how "
                        'many have the answer "give a discount" of the discount score, '
                        "and the four notes of that score."
                    ),
                    (
                        "**Last week.** How the week before turned out: how many customers "
                        "bought, how many of the buyers the purchase model and the simple "
                        "rule had in their top tenth, how many buyers bought a product of "
                        "each of the three lists of products, and what the two pass lines "
                        "of the discount score say for that week."
                    ),
                ]
            ),
            wrap(
                'The brief of the first week has no "last week": the replay begins there. '
                f"The brief of week {last} is about the week after the data ends. Its "
                '"this week" holds the totals of the [final list](final_list.md), and '
                "nothing about that week can be checked."
            ),
            wrap(
                "Every brief ends with the same cautions. The weeks lie in one summer of a "
                "year that was no ordinary one, and what happened in them was known before "
                "([the replay](replay.md), [the lists](judged_lists.md)). The order of the "
                "purchase model is an order and no chance. A hit is not an effect, because "
                "nobody was shown a list. The discount score passed one of its two pass "
                "lines and missed the other ([its page](discount_score.md)), so a yes is a "
                "hint for a person to look at a customer, and nothing in the data can show "
                "that a discount works. And nothing is sent to anybody."
            ),
            wrap(
                f"The figures come from eight result tables, all of them tables of totals: "
                f"{names}. A brief reads no table about single customers. It names no "
                "product and no customer, and it never shows a count of 1 to 9 customers."
            ),
            wrap(
                "[The list of all briefs](../briefs/README.md) has the briefs of the weekly "
                "run and those of the trial. An example: [the brief of the trial for the "
                f"week from {day(example)}]({link_to(EXAMPLE_PLACE)})."
            ),
        ]
    )


def what_the_model_reads(found: Material) -> str:
    model = found.source.model
    example = found.example
    return "\n\n".join(
        [
            wrap(
                f"The model is {model.name} of {model.publisher}, the model that "
                "[the test of step 6.3](ask_the_data.md) named. It runs inside the job on "
                "GitHub, with the settings of that test: temperature 0, a fixed seed, and "
                f"its thinking switched off. It may write {words.TOKENS_TO_WRITE} tokens at "
                "most. It is told these words, the same for every week. Long lines are "
                "broken here to fit the page:"
            ),
            as_a_block(words.INSTRUCTIONS),
            wrap(
                "And it reads the facts of the week. For the week from "
                f"{day(example.this_week.week)} they are these:"
            ),
            as_a_block(words.lines_for_the_model(example)),
            wrap(
                "Every fact is a sentence that code wrote, with one figure in it. The "
                'lines under "Side by side" are the sentences in which the brief itself '
                "sets two things against each other. The model never sees a row of a "
                "table, anything about a single customer, or the name of the retailer."
            ),
            wrap(
                "**What the model adds is small, and that is on purpose.** It chooses which "
                "facts to use and joins them. This model is a small one. In the first "
                "practice run it was shown each figure with its name, and it wrote no "
                "sentences of its own: it copied the lines. Handed each figure in a "
                "sentence, and shown how two of them are joined, it writes a paragraph. "
                "[What the practice runs gave](#what-the-practice-runs-gave) has the steps "
                "on the way."
            ),
        ]
    )


def how_it_is_checked() -> str:
    rows = [
        [str(number), kind[:1].upper() + kind[1:], WHAT_A_CHECK_REFUSES[kind]]
        for number, kind in enumerate(words.KINDS, start=1)
    ]
    return "\n\n".join(
        [
            wrap(
                "What a model writes is text from outside, and code trusts it in nothing. "
                "A paragraph is shown only if it passes six checks. Each is named here as "
                "a brief names it when a paragraph was refused."
            ),
            table(["Check", "The kind of fault", "What the check refuses"], rows, words=3),
            wrap(
                "A paragraph that fails is given back to the model once, with the reasons. "
                "If the second one fails as well, the brief appears with numbers only. It "
                "then says that the model wrote and that the checks refused, and it names "
                "the kinds of fault. It never repeats the text that was refused, because "
                "that text may be wrong. The machine that writes the brief runs no model: "
                "it is handed the text of the model and checks every word of it again."
            ),
            wrap(
                "**The checks are strict on purpose, and they are no proof.** A right "
                "paragraph that is refused costs little, because the brief is complete "
                "without it. A paragraph that passes uses real figures next to the right "
                "words. Code cannot tell whether a sentence means what its figure means. "
                "So every brief says under its paragraph that an AI model wrote it, and "
                "that the figures are the brief."
            ),
        ]
    )


# ----------------------------------------------------------------------------------------
# The trial
# ----------------------------------------------------------------------------------------


def faults(kinds: Sequence[str]) -> str:
    return "; ".join(kinds) if kinds else "nothing"


def what_became_of(week: Week) -> tuple[str, str]:
    """Two cells for one week: whether a paragraph is shown, and what the checks found."""
    if week.at_the_first_try:
        return "yes, written at the first try", "nothing"
    if week.at_the_second_try:
        return "yes, written at the second try", f"in the first paragraph: {faults(week.first)}"
    if week.paragraphs == 0:
        return "no: the model gave no text", "there was no text to check"
    if week.paragraphs == 1:
        why = "in the one paragraph" if week.no_reply else "in the paragraph"
        after = " The model gave no second one." if week.no_reply else ""
        return "no: numbers only", f"{why}: {faults(week.first)}.{after}"
    return (
        "no: numbers only",
        f"in the first paragraph: {faults(week.first)}. In the second: {faults(week.last)}",
    )


def the_trial(found: Material) -> str:
    source = found.source
    listed = found.weeks
    tried = [week for week in listed if week.tried_before]
    return wrap(
        "A weekly run writes one brief in a real week, so it would take a quarter of a "
        "year to see how often a paragraph can be shown. The trial asked for the "
        f"paragraphs of all {len(listed)} weeks in one job on GitHub, on a machine without "
        f"a key: [run {source.github_run}]({REPOSITORY}/actions/runs/{source.github_run}) "
        f"of {day(source.day)}. {source.model.name} wrote for each week once. The job "
        "printed what the model wrote, and its records hold no verdict. Whether a "
        "paragraph is shown was worked out afterwards from those records, by the code of "
        "this repository and by the same checks, and the briefs of the trial were written "
        "from them. The words for the model, the facts and the checks had been fixed "
        "before, in "
        f"[this commit]({REPOSITORY}/commit/{FIXED_IN}), and the rules of the trial were "
        "written down before it ran. The words had been tried on "
        f"{number_of(len(tried), 'week', 'weeks')} of the replay in the practice runs: the "
        "table marks them."
    )


def week_by_week(found: Material) -> str:
    rows = []
    for week in found.weeks:
        shown, checks = what_became_of(week)
        rows.append(
            [
                f"[{day(week.week)}]({link_to(week.position)})",
                "yes" if week.tried_before else "no",
                shown,
                checks,
                str(week.seconds),
            ]
        )
    return table(
        [
            "Week from",
            "Words tried on it before",
            "Paragraph shown",
            "What the checks found",
            "Seconds",
        ],
        rows,
        words=4,
    )


def the_counts(found: Material) -> str:
    listed = found.weeks
    untried = [week for week in listed if not week.tried_before]
    tried = [week for week in listed if week.tried_before]
    no_reply = sum(week.no_reply for week in listed)
    seconds = [week.seconds for week in listed]
    said = [
        how_many_show(listed, "of the trial"),
        (
            "The words for the model were never tried on "
            f"{number_of(len(untried), 'week', 'weeks')} of the replay. "
            + how_many_show(untried, "of those weeks")
        ),
        (
            f"They were tried on the other {number_of(len(tried), 'week', 'weeks')}, in the "
            "practice runs. " + how_many_show(tried, "of those weeks")
        ),
    ]
    if no_reply:
        said.append(
            f"For {number_of(no_reply, 'week', 'weeks')} the server of the model gave no "
            "answer that could be used at one of its tries."
        )
    took = (
        f"The model took {min(seconds)} seconds for every week"
        if min(seconds) == max(seconds)
        else f"The model took between {min(seconds)} and {max(seconds)} seconds for a week"
    )
    said.append(
        f"{took}, and {sum(seconds)} seconds for all {len(listed)}, on a machine of GitHub "
        "with four processors and no graphics card."
    )
    return wrap(" ".join(said))


def no_pass_line() -> str:
    return wrap(
        "**These counts are a read-out, and no verdict.** The rules gave the trial no pass "
        "line. A pass line needs something that can fail in a way that matters, and a "
        "brief without a paragraph is no failure: it is the answer of the design to a "
        "paragraph that cannot be trusted. So the step has no row in the "
        "[table of the tests](project_tests.md)."
    )


def by_kind(found: Material) -> str:
    listed = found.weeks
    in_first = Counter(kind for week in listed for kind in week.first)
    in_last = Counter(kind for week in listed if not week.shown for kind in week.last)
    if not in_first and not in_last:
        if all(week.paragraphs >= 1 for week in listed):
            return wrap("The checks found no fault in any paragraph of the trial.")
        return wrap("The checks found no fault in any paragraph that the model wrote.")
    rows = [
        [kind[:1].upper() + kind[1:], str(in_first[kind]), str(in_last[kind])]
        for kind in words.KINDS
    ]
    return "\n\n".join(
        [
            wrap(
                "In how many weeks each check found a fault. One paragraph can have "
                "several kinds of fault, so the lines do not add up to a number of "
                "paragraphs. The last column counts only the weeks whose brief shows its "
                "figures only: there the last paragraph of the model was refused as well."
            ),
            table(
                [
                    "The kind of fault",
                    "In the first paragraph",
                    "In the last paragraph of a brief with numbers only",
                ],
                rows,
            ),
        ]
    )


# ----------------------------------------------------------------------------------------
# The paragraphs that are shown, and the reading by hand
# ----------------------------------------------------------------------------------------


def the_paragraphs(found: Material) -> str:
    shown = shown_of(found)
    if not shown:
        return wrap(
            "No brief of the trial shows a paragraph of the model, so there is none to read here."
        )
    blocks = [
        wrap(
            "Every paragraph of the trial that passed the checks, as its brief shows it. "
            "A paragraph that the checks refused is shown nowhere: it stays in the saved "
            "records."
        )
    ]
    by_week = {week.position: week for week in found.weeks}
    for brief in shown:
        position = brief.place.position
        try_ = "first" if by_week[position].at_the_first_try else "second"
        head = (
            f"**The week from {day(brief.place.week)}** ([its brief]({link_to(position)})), "
            f"written at the {try_} try."
        )
        if found.reading is not None:
            read = found.reading.weeks[brief.place.week]
            verdict = (
                "it says what the figures say"
                if read.right
                else "**it says something that the figures do not say**"
            )
            head += f" Read by hand: {verdict}. {read.note}"
        blocks.append("\n\n".join([wrap(head), as_a_quote(str(brief.paragraph))]))
    return "\n\n".join(blocks)


def the_reading(found: Material) -> str:
    shown = len(shown_of(found))
    said = what_the_reading_found(found)
    if shown == 0 or found.reading is None:
        return wrap(said)
    reading_ = found.reading
    return wrap(
        f"{said} The reading was done once, on {day(reading_.day)}, by {reading_.read_by}: "
        "each paragraph was set against the figures of its brief, sentence by sentence. "
        "It is typed by hand into `reports/brief_trial/read_by_hand.json`, and this page "
        "takes it from there. **The reading decides nothing.** It changes no brief and no "
        "count of this page. It is here because the checks cannot tell what a sentence "
        "means, so somebody has to say how often a paragraph that passes is also right."
    )


# ----------------------------------------------------------------------------------------
# The practice runs
# ----------------------------------------------------------------------------------------


def what_a_practice_gave(written: words.Written | None) -> str:
    if written is None:
        return "not asked"
    if written.paragraph is not None:
        return "shown, first try" if len(written.tries) == 1 else "shown, second try"
    if not written.tries:
        return "no text"
    return "numbers only"


def the_practice_runs(found: Material) -> str:
    if not found.practice:
        return wrap("No practice run has saved records.")
    places = list(trial.PRACTISED)
    header = ["Run", "What it tried", *[f"Week from {day(week_of(place))}" for place in places]]
    rows = []
    for number in sorted(found.practice):
        written = found.practice_written[number]
        rows.append(
            [
                str(number),
                WHAT_A_PRACTICE_RUN_TRIED[number],
                *[what_a_practice_gave(written.get(place)) for place in places],
            ]
        )
    runs = in_words(
        [
            f"[run {run.github_run}]({REPOSITORY}/actions/runs/{run.github_run})"
            for _, run in sorted(found.practice.items())
        ]
    )
    return "\n\n".join(
        [
            wrap(
                "Before the trial, the words for the model were tried on "
                f"{number_of(len(places), 'week', 'weeks')} of the replay: one early, one "
                "in the middle, and the week after the data ends. **A practice run decides "
                "nothing.** It is there to find words that a small model can follow, and "
                "checks that hold."
            ),
            table(header, rows, words=len(header)),
            wrap(
                "The table judges every run by the checks as they were fixed for the "
                "trial, not by the checks of its time. That matters for the first run: the "
                "checks of that time passed a copied line of the facts, and the checks of "
                "the trial refuse it. Where the checks of its time had passed a first "
                "paragraph, the model was not asked a second time, so such a run can show "
                '"numbers only" after one paragraph. The words were fitted to these weeks, '
                f"so they say little about the others. The runs: {runs}."
            ),
        ]
    )


# ----------------------------------------------------------------------------------------
# The weekly run
# ----------------------------------------------------------------------------------------


def where_the_code_is() -> str:
    """Where the weekly run can be found: on the side branch until January, then on main."""
    if ON_THE_SIDE_BRANCH:
        return wrap(
            "**Where the weekly run is now.** Until January 2027 its code waits on the side "
            f"branch `{SIDE_BRANCH}` of this repository, in `src/retail/brief`, and so does "
            "the file of its job. A change to code on the main branch starts the data "
            "checks of the project in BigQuery, and December's free allowance of BigQuery "
            "was nearly used up. GitHub runs a schedule only from the main branch, so the "
            "weekly schedule begins when the side branch is merged."
        )
    return wrap(
        "**Where the weekly run is.** Its code is in `src/retail/brief`, and its job is "
        '"Weekly run" on the page "Actions" of the repository.'
    )


def tried_from_end_to_end() -> str:
    if THE_WEEKLY_RUN_WAS_TRIED is None:
        return wrap(
            "**The weekly run has not been tried from end to end yet.** Its parts are "
            "tested one by one, with stand-ins for BigQuery and for the model."
        )
    run, when = THE_WEEKLY_RUN_WAS_TRIED
    return wrap(
        "**The weekly run was tried once from end to end**, before its schedule began: "
        f"[run {run}]({REPOSITORY}/actions/runs/{run}) of {day(when)}. The three machines "
        "did their work one after the other: the replay moved to its first place, the "
        "model wrote, and the first brief of the weekly run was saved. "
        "[The list of all briefs](../briefs/README.md) shows it."
    )


def the_weekly_run() -> str:
    last = weeks.POSITIONS
    return "\n\n".join(
        [
            wrap(
                f"**The replay has {last} places.** The first {last - 1} are the live "
                f"weeks of the project, {day(week_of(1))} to 22 Sep 2020, and the last is "
                f"the week from {day(week_of(last))}, the week after the data ends, for "
                "which step 5.1 made the final list. The replay moves one place in a real "
                "week, and a real week runs from Wednesday to Tuesday, as a week of the "
                f"data does. After place {last} it starts over at the first place, as a "
                "new round. A second run in the same real week moves nothing, and a real "
                "week without a run is not made up for."
            ),
            wrap(
                "**Where the replay stands is kept in BigQuery**, in a dataset of its own, "
                "`ops`. The table `replay_state` gets one row for each move, and the table "
                "`run_log` one row for each run. Rows are only added, so the two tables "
                "are also the history of the replay. They are tiny: the run reads them "
                "whole and loads single rows, and BigQuery counts neither as a query."
            ),
            wrap(
                "**No model learns in the weekly run, and no table is built anew.** The "
                "scores of every customer for the live weeks exist since "
                "[the replay of step 2.3](replay.md), the lists of the buyers of those "
                "weeks since [step 4.3](judged_lists.md), and the list for the week after "
                "the data ends since [step 5.1](final_list.md). The data is fixed, so a "
                "model that learned again would write the same tables. That is less than "
                "the words of the design, which let the weekly run start the model jobs: "
                "[design.md](design.md) marks the places."
            ),
            wrap(
                '**"Refresh the tables" is a check.** Before the replay moves, the run '
                "reads the eight result tables of the brief as BigQuery holds them and "
                "compares each with the copy that is saved in this repository, down to the "
                "last digit. The figures of a brief come from those copies. If a table "
                "differs, somebody built the tables anew and did not save the new print. "
                "Then the run stops: the replay does not move, no brief is written, and "
                "the run shows as failed."
            ),
            wrap(
                "**Three machines, and the model never shares one with a key.** The first "
                "machine "
                "holds the key for BigQuery and runs no model: it moves the replay and "
                "checks the tables. The second holds no key and no right to change the "
                "repository: there the model writes, and what it hands on is text. The "
                "third runs no model and holds no key for BigQuery: code checks the text "
                "once more, writes the brief and saves it in the folder `briefs/`. A brief "
                "that is written is never changed."
            ),
            wrap(
                "**The schedule.** The run is set for Wednesdays at 09:17 world time, the "
                "first morning of a week of the data's calendar, and a person can start it "
                "by hand. GitHub does not promise a schedule: a run can start late or be "
                "dropped, and in a public repository GitHub switches a schedule off after "
                "60 days without activity. Its pages do not say whether the weekly brief "
                "that the job saves counts as activity. So a week without a brief is "
                "possible, and the replay then goes on one week later. The first machine "
                "also needs the Google Cloud project of the owner, which Google stops if "
                "its free trial is not turned into a full account in time."
            ),
            tried_from_end_to_end(),
            where_the_code_is(),
        ]
    )


# ----------------------------------------------------------------------------------------
# The fixed parts
# ----------------------------------------------------------------------------------------


def cannot_say(found: Material) -> str:
    listed = found.weeks
    tried = sum(week.tried_before for week in listed)
    return bullets(
        [
            (
                "Code cannot check what a sentence means. A paragraph that passes uses "
                "real figures next to the words for what they count. It can still say "
                "something that the figures do not say."
            ),
            (
                "The paragraph adds nothing to the figures. The model is handed every "
                "figure in a sentence, so what it adds is the choice of what to say and "
                "how to join it. It is a small model, and in the practice runs it kept "
                "close to the pattern that it is shown."
            ),
            (
                f"The trial is one draw: {len(listed)} weeks, each written once, on one "
                "machine, at temperature 0. Another machine could give another text."
            ),
            (
                f"The words for the model were fitted to {tried} of the {len(listed)} "
                "weeks. The counts for the other weeks are the ones to go by."
            ),
            (
                "The reading by hand is one reader's, and that reader built the checks. "
                "It is no second opinion."
            ),
            (
                "A larger hosted model might write a better paragraph. None was tried: it "
                "needs a key that only the owner of the project can create."
            ),
            (
                "Every figure of a brief has limits that only the page of its step lists. "
                "The weeks are one summer of a year that was no ordinary one, a hit is not "
                "an effect, the discount score passed one of its two pass lines and missed "
                "the other, and nothing about the week after the data ends can be checked."
            ),
            (
                "A brief is a replay of 2020 on public competition data. It is no advice "
                "for today, and the project sends nothing to anybody."
            ),
        ]
    )


def can_change() -> str:
    return bullets(
        [
            "What a brief shows, and in which words.",
            (
                "Whether a model writes at all, which model, what it is handed, the pattern "
                "that it is shown, and the number of tries."
            ),
            "Each of the six checks, which can be made stricter at any time.",
            "Whether the trial has a pass line, and whether paragraphs are read by hand.",
            (
                "The day and the hour of the weekly run, how many places the replay has, "
                "and whether a missed week is made up for."
            ),
            (
                "Whether the models learn again as the replay moves. That is new work with "
                "rules of its own: [improvements.md](improvements.md) has the idea."
            ),
            (
                "A change to the words for the model or to a check after the trial is a "
                "new rule, and this page has to say so."
            ),
        ]
    )


def how_made(found: Material) -> str:
    source = found.source
    said = (
        "Code writes this page (`src/retail/reports/brief_page.py`) from the saved records "
        "of the trial, `reports/brief_trial`. A record holds what the model wrote for one "
        "week: one paragraph, or two if the checks refused the first. The records were "
        f"printed by one job on GitHub, [run {source.github_run}]"
        f"({REPOSITORY}/actions/runs/{source.github_run}). Its log is public, and anybody "
        "can judge the records with the code of this repository "
        "(`src/retail/brief/trial.py`). The briefs of the trial are written from the same "
        "records, and this page refuses to be written if a brief or the saved outcome is "
        "not what the code makes of them. Two things on this page are typed by hand: the "
        "line on what each practice run tried, and the reading by hand of the paragraphs. "
        "The code of this page was pushed before the trial ran. "
        '[decisions.md](decisions.md), "Step 6.2: the weekly brief" and "Step 6.1: the '
        'weekly run", has the rules and what happened when the trial ran.'
    )
    return wrap(said)


# ----------------------------------------------------------------------------------------
# The page
# ----------------------------------------------------------------------------------------


def render(found: Material) -> str:
    check_the_material(found)
    blocks = [
        "# Steps 6.1 and 6.2: the weekly run and the weekly brief",
        (
            "<!-- This page is written by src/retail/reports/brief_page.py from the saved\n"
            "     records of the trial of the weekly brief. Change that file and run it\n"
            "     again. Do not change this page by hand. -->"
        ),
        wrap(
            "This page is about the weekly brief and about the weekly run that writes it. A "
            "brief is one page for the marketing team of a fashion retailer, about one week "
            "of the data. Code works out every figure of it. A small AI model writes one "
            "opening paragraph, and code checks that paragraph before it is shown. The page "
            "says what a brief holds, what the model is shown and told, how its paragraph "
            "is checked, and what came of a trial in which the model wrote for every week "
            "of the replay once. The rules were written down before that trial: "
            '[decisions.md](decisions.md), "Step 6.2: the weekly brief" and "Step 6.1: the '
            'weekly run".'
        ),
        "## In short",
        in_short(found),
        "## What a brief holds",
        what_a_brief_holds(),
        "## What the model is shown and told",
        what_the_model_reads(found),
        "## How the paragraph is checked",
        how_it_is_checked(),
        "## The trial: every week of the replay, written once",
        the_trial(found),
        week_by_week(found),
        the_counts(found),
        no_pass_line(),
        "## What the checks found",
        by_kind(found),
        "## The paragraphs that are shown",
        the_paragraphs(found),
        wrap(how_alike(found)),
        "## The reading by hand",
        the_reading(found),
        "## What the practice runs gave",
        the_practice_runs(found),
        "## The weekly run",
        the_weekly_run(),
        "## What this page cannot say",
        cannot_say(found),
        "## What the owner of the project can change",
        can_change(),
        "## How this page is made",
        how_made(found),
    ]
    return "\n\n".join(block for block in blocks if block) + "\n"


def main(root: Path = Path(), page: Path = PAGE) -> int:
    try:
        text = render(material(root))
    except PROBLEMS as problem:
        print(f"Stopped: {problem}")
        return 1
    page.write_text(text, encoding="utf-8")
    print(f"Wrote {page}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
