"""A weekly brief as a page, and the list of all briefs.

Code writes every figure, every table and every fixed sentence of a brief. The one part
that a model writes is the paragraph under "In short", and it is shown only if it passed
the checks of words.py. Without it the brief is complete: it then shows its figures only,
and says so.

A brief speaks to the marketing team of the retailer, as the dashboard of the design does.
It says at its top that it belongs to a personal project on public data, that the retailer
has no part in it, and that it is a replay of weeks of 2020. Nothing is ever sent to
anybody: a brief is a page to read.

The first lines of a brief hold a short note for code: where the replay stood, and whether
the paragraph of the model is shown. The list of all briefs, briefs/README.md, is written
from those notes.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from retail.brief import figures, weeks, words
from retail.brief.figures import Figures, LastWeek, Part, ThisWeek, count, day, share
from retail.reports import discount_score

FOLDER = Path("briefs")
TRIAL_FOLDER = FOLDER / "trial"
INDEX = FOLDER / "README.md"
PAGE_OF_THE_STEP = "weekly_brief.md"

# What the note at the top of a brief says about the paragraph of the model.
BY_THE_MODEL = "by the model"
NUMBERS_ONLY = "numbers only"

A_NOTE = re.compile(r"<!-- brief: (\{.*\}) -->")
LINE = 100


class BriefError(Exception):
    """A brief cannot be written or read. The text says why."""


@dataclass(frozen=True)
class Brief:
    """One brief: where the replay stands, its figures, and what came of asking the model.

    written is nothing at all if no model was asked or the model gave no text. model is the
    name of the model, if one was asked. A brief of the trial is marked as one.
    """

    place: weeks.Place
    figures: Figures
    written: words.Written | None
    model: str | None
    trial: bool = False

    def __post_init__(self) -> None:
        if self.figures.position != self.place.position:
            raise BriefError("The figures belong to another week than the place of the replay.")
        if self.written is not None and self.model is None:
            raise BriefError("A brief with a text of a model has to name the model.")
        # Whoever puts a brief together: a paragraph is shown only if it passes the checks.
        if self.paragraph is not None and words.check(self.paragraph, self.figures):
            raise BriefError("The paragraph of a brief does not pass the checks.")

    @property
    def paragraph(self) -> str | None:
        return None if self.written is None else self.written.paragraph


def file_of(place: weeks.Place, trial: bool = False) -> Path:
    """Where the brief of a place is kept. A weekly brief has its real week in its name,
    because the same week of the data comes round again in the next round of the replay."""
    name = f"week-from-{place.week.isoformat()}.md"
    if trial:
        return TRIAL_FOLDER / name
    return FOLDER / f"{place.real_week.isoformat()}_{name}"


# ----------------------------------------------------------------------------------------
# Small helpers for Markdown
# ----------------------------------------------------------------------------------------


def wrap(text: str, rest: str = "") -> str:
    """One paragraph in lines of at most 100 characters. `rest` stands in front of every
    line but the first, so that the lines of a point of a list stand below each other."""
    lines, line = [], ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > LINE:
            lines.append(line)
            line = rest + word
        else:
            line = f"{line} {word}" if line else word
    return "\n".join([*lines, line])


def in_words(things: Sequence[str]) -> str:
    """A list as it is said: "a", "a and b", "a, b and c"."""
    if len(things) < 2:
        return "".join(things)
    return ", ".join(things[:-1]) + " and " + things[-1]


def table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> str:
    """A table. The first column holds words and the others hold numbers, set to the right."""
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] + ["---:"] * (len(header) - 1)) + " |",
    ]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def with_share(customers: int | None, part: float | None) -> str:
    """A count with its share behind it: 54,241 (5.5%)."""
    if customers is None or part is None:
        return figures.NOT_SHOWN
    return f"{count(customers)} ({share(part)})"


def _holds(holds: bool | None) -> str:
    if holds is None:
        return "cannot be judged for the week, because a count that it needs is not shown"
    return "holds for the week" if holds else "does not hold for the week"


# ----------------------------------------------------------------------------------------
# The parts of a brief
# ----------------------------------------------------------------------------------------


def note_of(brief: Brief) -> dict[str, object]:
    """The note for code at the top of a brief."""
    written = brief.written
    return {
        "real_week": brief.place.real_week.isoformat(),
        "cycle": brief.place.cycle,
        "position": brief.place.position,
        "week": brief.place.week.isoformat(),
        "trial": brief.trial,
        "paragraph": BY_THE_MODEL if brief.paragraph is not None else NUMBERS_ONLY,
        "model": brief.model,
        "tries": 0 if written is None else len(written.tries),
        "kinds": [] if written is None else list(written.kinds),
    }


def what_this_is(brief: Brief, docs: str) -> str:
    place = brief.place
    text = (
        "**This is a replay.** The brief belongs to a personal project that works on the "
        "public data of a competition that the retailer H&M ran on Kaggle. H&M has no part "
        "in it. The data ends on 22 Sep 2020. The project plays the last weeks of the data "
        "again and writes each brief as the marketing team of the retailer could have read "
        "it on the first morning of the week. Nothing is sent to anybody: a brief is a page "
        "to read. "
    )
    if brief.trial:
        text += (
            f"This brief comes from the trial that wrote the briefs of all {weeks.POSITIONS} "
            "weeks in one go, to see how often the paragraph of the AI model passes its "
            f"checks. It was written in the real week from {day(place.real_week)}. "
        )
    else:
        text += (
            "The replay moves by one week of the data for each real week. This brief was "
            f"written in the real week from {day(place.real_week)}: round {place.cycle} of "
            f"the replay, week {place.position} of {weeks.POSITIONS}. "
        )
    text += f"[How a brief is made]({docs}{PAGE_OF_THE_STEP})."
    return wrap(text)


def in_short(brief: Brief) -> str:
    written = brief.written
    if brief.paragraph is not None and written is not None:
        second = (
            " It is the model's second paragraph: the checks refused the first."
            if len(written.tries) > 1
            else ""
        )
        said = (
            f"An AI model wrote the paragraph above: {brief.model}, a small open model. Code "
            "checked it before it was shown. Every number in it is a figure of this brief "
            'and stands with the words for what it counts, and where it says "more" or '
            f'"fewer", the figures say the same.{second} Code cannot check everything that '
            "a sentence says, so read the paragraph against the figures below. The figures "
            "are the brief, and the paragraph adds nothing to them."
        )
        return "\n\n".join(["> " + wrap(brief.paragraph).replace("\n", "\n> "), wrap(f"*{said}*")])
    if written is None or not written.tries:
        why = (
            "No text of a model reached this brief."
            if brief.model is None
            else f"The model, {brief.model}, gave no text that could be checked."
        )
    else:
        kinds = "; ".join(written.kinds)
        times = "once" if len(written.tries) == 1 else "twice"
        refused = "it" if len(written.tries) == 1 else "both"
        why = (
            f"The model, {brief.model}, wrote one {times}, and the checks refused {refused}. "
            f"What the checks found in the last one: {kinds}."
        )
    return wrap(
        f"*This brief has no opening paragraph by the AI model. {why} So the brief shows its "
        "figures only, as the design of the project has it. The figures are complete without "
        "the paragraph.*"
    )


def _notes(notes: Sequence[Part]) -> str:
    return table(
        ["Note", "Customers", "Share"],
        [[part.name, count(part.customers), share(part.share)] for part in notes],
    )


def this_week(this: ThisWeek, docs: str) -> str:
    parts = ["## This week, as known on its first morning"]
    if this.on_the_final_list:
        parts.append(
            wrap(
                f"The week from {day(this.week)} is the week after the data ends, so nothing "
                "about it can ever be set against what customers did. Its figures are the "
                f"totals of the [final list]({docs}final_list.md): one row for each customer "
                "who bought at least one piece in the 52 weeks before."
            )
        )
        who = "On the final list"
    else:
        parts.append(
            wrap(
                f"On the first morning of the week from {day(this.week)} nobody knows who buys "
                "in it. What is known comes from purchases before that day."
            )
        )
        who = "With a score: everybody who bought at least one piece in the 52 weeks before"
    parts.append(
        table(
            ["", "Customers"],
            [
                [who, count(this.customers)],
                ["In the top tenth of the order of the purchase model", count(this.top_tenth)],
                [
                    'With the answer "give a discount", which is a yes',
                    with_share(this.with_a_yes, this.share_with_a_yes),
                ],
            ],
        )
    )
    parts.append(
        wrap(
            "Every customer has one of four notes. A note is a hint for a person of the "
            "marketing team, in words:"
        )
    )
    parts.append(_notes(this.notes))
    if this.knowledge:
        parts.append(
            wrap(
                "How much is known about a customer of the list, by how many pieces they "
                "bought in the 52 weeks before:"
            )
        )
        parts.append(
            table(
                ["How much is known", "Customers", "Share"],
                [[part.name, count(part.customers), share(part.share)] for part in this.knowledge],
            )
        )
    return "\n\n".join(parts)


def last_week(found: Figures, docs: str) -> str:
    title = "## Last week, as it turned out"
    last = found.last_week
    if last is None:
        return "\n\n".join(
            [
                title,
                wrap(
                    "The replay starts with this week, so there is no week before it to report on."
                ),
            ]
        )
    said = {one.key: one.sentence for one in found.comparisons}
    rule = figures.NAME_OF_RULE[last.rule]
    without = last.buyers_without_a_score
    of_the_top_tenth = figures.divided(last.found_by_the_model, last.top_tenth)
    parts = [
        title,
        wrap(
            f"In the week from {day(last.week)}, {count(last.buyers)} customers bought at "
            f"least one piece. {with_share(without, figures.divided(without, last.buyers))} of "
            "them had no score, because they had not bought in the 52 weeks before: no order "
            "that is built on purchases can find them."
        ),
        wrap(
            "**Who bought.** How many of the week's buyers stood in the top tenth of the "
            f'customers, by the order of the purchase model and by the simple rule "{rule}":'
        ),
        table(
            ["", "Purchase model", f'Simple rule "{rule}"'],
            [
                [
                    "Buyers in the top tenth",
                    count(last.found_by_the_model),
                    count(last.found_by_the_rule),
                ],
                [
                    "Share of all buyers of the week",
                    share(last.share_of_all_found_by_the_model),
                    share(last.share_of_all_found_by_the_rule),
                ],
                [
                    "Share of the buyers with a score",
                    share(last.share_of_scored_found_by_the_model),
                    share(last.share_of_scored_found_by_the_rule),
                ],
            ],
        ),
        wrap(
            f"{said['model_and_rule']} Of the {count(last.top_tenth)} customers in the top "
            f"tenth of the model, {share(of_the_top_tenth)} bought in the week, against "
            f"{share(last.share_of_scored_who_bought)} of all customers with a score."
        ),
        wrap(
            "**What they bought.** How many of the week's buyers bought at least one product "
            "of a list of twelve products that was made for them from earlier purchases:"
        ),
        table(
            ["List", "Buyers with a hit", "Share of the buyers"],
            [[part.name, count(part.customers), share(part.share)] for part in last.lists],
        ),
        wrap(
            " ".join(
                sentence
                for key, sentence in said.items()
                if key.startswith("lists.") and figures.BEST_SELLERS not in key
            )
            + " A hit says that a customer bought a product of their list. Nobody was shown a "
            "list, so a hit is not an effect of a list."
        ),
        _the_discount_score(last),
    ]
    return "\n\n".join(part for part in parts if part)


def _the_discount_score(last: LastWeek) -> str:
    if last.with_a_yes is None:
        return wrap(
            "**The discount score.** How many customers had a yes for that week is not "
            "shown, so nothing is said about them here."
        )
    text = (
        f"**The discount score.** {count(last.with_a_yes)} customers had the answer "
        f'"give a discount" for that week. '
        f"{with_share(last.yes_who_bought, last.share_of_yes_who_bought)} of them bought in it, "
        f"against {share(last.share_of_scored_who_bought)} of all customers with a score. So "
        f'the first pass line of the score, "{discount_score.BOUGHT_ANYWAY}", '
        f"{_holds(last.bought_anyway_holds)}. "
    )
    if last.yes_reduced_share is not None and last.no_reduced_share is not None:
        text += (
            "The customers with a yes who bought paid a reduced price for "
            f"{share(last.yes_reduced_share)} of their pieces, and the customers with a no "
            f"who bought for {share(last.no_reduced_share)}. So the second pass line, "
            f'"{discount_score.REDUCED_SHARE_LATER}", {_holds(last.reduced_share_later_holds)}.'
        )
    else:
        text += (
            f'The second pass line, "{discount_score.REDUCED_SHARE_LATER}", '
            f"{_holds(last.reduced_share_later_holds)}."
        )
    return wrap(text)


def keep_in_mind(brief: Brief, tables: figures.Tables, docs: str) -> str:
    """The limits that go with every brief. One of them leans on the verdict of step 3.3,
    so it is written only while that verdict stands."""
    score = discount_score.the_check(tables)
    if not (score.bought_anyway.holds and not score.reduced_share_later.holds):
        raise BriefError(
            "The discount score no longer passes exactly its first pass line. The sentence "
            "of the brief about it has to be written anew."
        )
    points = [
        "The weeks of the replay lie in the summer of 2020, in a year that was no ordinary "
        "one, and what happened in them was known before this brief was written. The "
        f"purchase model, the lists and the discount score were judged on these same weeks: "
        f"[the replay]({docs}replay.md), [the lists]({docs}judged_lists.md) and "
        f"[the discount score]({docs}discount_score.md).",
        "The order of the purchase model is an order of the customers. It is no chance of buying.",
        "A hit is not an effect. Nobody was shown a list, so nothing here says what a list "
        "would change.",
        "Over the 12 weeks of its test the discount score passed one of its two pass lines "
        "and missed the other. A yes says reliably that a customer seldom buys on their own. "
        "It does not say reliably that the customer buys at reduced prices when they buy. So "
        "a yes is a hint for a person to look at a customer, and no finding that a discount "
        'is needed. What counts as "reduced" is a guess from the prices, and nothing in the '
        "data can show that a discount works. The size of a discount is always a person's "
        "decision.",
        "No model learns in a weekly run. The figures of a brief were worked out once, by "
        "rules that were written down before their results, and a brief reads them from the "
        "result tables.",
        "Nothing is sent to anybody. A note is a suggestion to a person of the marketing "
        "team, and a brief is a page to read.",
    ]
    if brief.place.on_the_final_list:
        points.insert(
            1,
            f"The week from {day(brief.place.week)} lies after the end of the data. Nothing "
            "that this brief says about it can be checked.",
        )
    return "\n\n".join(
        ["## What to keep in mind", "\n".join(wrap(f"- {point}", "  ") for point in points)]
    )


def where_from(brief: Brief, docs: str) -> str:
    names = [name for name in figures.TABLES if not name.startswith("final_list")]
    if brief.place.on_the_final_list:
        names = list(figures.TABLES)
    listed = in_words([f"`{name}`" for name in names])
    how = (
        "The trial read the copies of them that are saved in this repository."
        if brief.trial
        else "Before the brief was written, the weekly run compared each of them, as "
        "BigQuery holds it, with the copy that is saved in this repository, and found them "
        "the same."
    )
    return "\n\n".join(
        [
            "## Where the figures come from",
            wrap(
                f"From the result tables {listed} of the dataset `reporting`. All of them "
                f"are tables of totals. {how}"
            ),
        ]
    )


def as_page(brief: Brief, tables: figures.Tables) -> str:
    """The whole brief as Markdown."""
    docs = "../../docs/" if brief.trial else "../docs/"
    place = brief.place
    parts = [
        f"# Weekly brief: the week from {day(place.week)}",
        "\n".join(
            [
                "<!-- brief: " + json.dumps(note_of(brief), sort_keys=True) + " -->",
                "<!-- Code writes this page: src/retail/brief/write.py. Do not change it by "
                "hand. -->",
            ]
        ),
        what_this_is(brief, docs),
        "## In short",
        in_short(brief),
        this_week(brief.figures.this_week, docs),
        last_week(brief.figures, docs),
        keep_in_mind(brief, tables, docs),
        where_from(brief, docs),
    ]
    return "\n\n".join(parts) + "\n"


# ----------------------------------------------------------------------------------------
# The list of all briefs
# ----------------------------------------------------------------------------------------


def note_in(text: str) -> dict[str, object]:
    """The note for code at the top of a brief."""
    found = A_NOTE.search(text)
    if found is None:
        raise BriefError("A brief has no note at its top.")
    try:
        note = json.loads(found.group(1))
    except json.JSONDecodeError:
        raise BriefError("The note at the top of a brief cannot be read.") from None
    needed = {"real_week", "cycle", "position", "week", "trial", "paragraph", "model", "tries"}
    if not isinstance(note, dict) or not needed <= set(note):
        raise BriefError("The note at the top of a brief is not complete.")
    if note["paragraph"] not in (BY_THE_MODEL, NUMBERS_ONLY):
        raise BriefError("The note at the top of a brief names no known outcome.")
    return note


def notes_in(folder: Path) -> list[tuple[str, dict[str, object]]]:
    """Every brief of a folder: its file name and its note, the newest real week first."""
    found = []
    for file in sorted(folder.glob("*.md")):
        if file.name == INDEX.name:
            continue
        found.append((file.name, note_in(file.read_text(encoding="utf-8"))))
    return sorted(
        found,
        key=lambda one: (str(one[1]["real_week"]), int(str(one[1]["position"]))),
        reverse=True,
    )


def _shown(note: Mapping[str, object]) -> str:
    if note["paragraph"] == BY_THE_MODEL:
        return "yes" if note["tries"] == 1 else "yes, on the second try"
    return "no: numbers only"


def _as_day(text: object) -> str:
    return day(date.fromisoformat(str(text)))


def index(root: Path = Path()) -> str:
    """The list of all briefs, written from the notes at their tops."""
    weekly = notes_in(root / FOLDER) if (root / FOLDER).is_dir() else []
    trial = notes_in(root / TRIAL_FOLDER) if (root / TRIAL_FOLDER).is_dir() else []
    trial = sorted(trial, key=lambda one: int(str(one[1]["position"])))
    parts = [
        "# Weekly briefs",
        "<!-- Code writes this page: src/retail/brief/write.py. Do not change it by hand. -->",
        wrap(
            "A weekly brief is one page for the marketing team of a fashion retailer: what is "
            "known on the first morning of a week, and how the week before turned out. **The "
            "briefs are a replay.** They belong to a personal project that works on the public "
            "data of a competition that the retailer H&M ran on Kaggle, and H&M has no part in "
            "it. The data ends in September 2020. The project plays its last weeks again, one "
            "week of the data for each real week, and starts over when the data ends. Nothing "
            "is sent to anybody: a brief is a page to read."
        ),
        wrap(
            "Code works out every figure of a brief. A small AI model writes one paragraph at "
            "its top, and code checks that paragraph before it is shown: every number in it "
            "has to be a figure of the brief. If the checks refuse it, the brief shows its "
            f"figures only. [How a brief is made](../docs/{PAGE_OF_THE_STEP})."
        ),
        "## The briefs of the weekly run",
    ]
    if weekly:
        with_paragraph = sum(note["paragraph"] == BY_THE_MODEL for _, note in weekly)
        parts.append(
            table(
                [
                    "Week of the data",
                    "Written in the real week from",
                    "Round and week of the replay",
                    "Paragraph by the AI model",
                ],
                [
                    [
                        f"[Week from {_as_day(note['week'])}]({name})",
                        _as_day(note["real_week"]),
                        f"round {note['cycle']}, week {note['position']} of {weeks.POSITIONS}",
                        _shown(note),
                    ]
                    for name, note in weekly
                ],
            ).replace("---:", "---")
        )
        parts.append(
            wrap(
                f"{with_paragraph} of the {len(weekly)} "
                + ("brief" if len(weekly) == 1 else "briefs")
                + " of the weekly run so far "
                + ("carries" if with_paragraph == 1 else "carry")
                + " a paragraph by the AI model."
            )
        )
    else:
        parts.append(wrap("The weekly run has not written a brief yet."))
    if trial:
        with_paragraph = sum(note["paragraph"] == BY_THE_MODEL for _, note in trial)
        parts.append("## The trial of all weeks in one go")
        parts.append(
            wrap(
                f"Before the weekly run began, the briefs of all {weeks.POSITIONS} weeks were "
                "written once in one go, to see how often the paragraph of the AI model passes "
                f"its checks. {with_paragraph} of the {len(trial)} briefs of the trial carry a "
                "paragraph by the AI model."
            )
        )
        parts.append(
            table(
                ["Week of the data", "Paragraph by the AI model"],
                [
                    [
                        f"[Week from {_as_day(note['week'])}]({TRIAL_FOLDER.name}/{name})",
                        _shown(note),
                    ]
                    for name, note in trial
                ],
            ).replace("---:", "---")
        )
    return "\n\n".join(parts) + "\n"
