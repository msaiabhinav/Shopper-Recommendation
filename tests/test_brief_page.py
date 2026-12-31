"""The page of steps 6.1 and 6.2: the weekly run and the weekly brief.

No model runs in a test. The trials of this file were made up by hand, from paragraphs that
were written by hand, and the page is written from them in a temporary folder. The figures
come from the saved result tables. The made-up trials feed no page of the repository.

The trial has no verdict, so there is none to work out a second time. What is tested is that
the page says what the records give, for every outcome, and that it refuses to be written
when a saved file is not what the code makes of the records.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest
from brief_bench import (
    ROOT,
    TOO_SHORT,
    WRONG,
    a_copy_of_the_saved_tables,
    filled_in,
    right_for,
)

from retail.ai import local
from retail.brief import figures, trial, weeks, words, write
from retail.brief.summary import Asked
from retail.reports import brief_page
from retail.reports.brief_page import Week, how_many_show

PLACES = range(1, weeks.POSITIONS + 1)
MODEL = local.model_of("nemotron-3.5-bolt-e4b")
OTHER_MODEL = local.model_of("qwen3-4b")
DAY = date(2026, 12, 31)
RUN = "52899000111"

# What the made-up model did in the made-up trial, by place. Every other place got a
# paragraph that passed at once.
SECOND_TRY = 4
REFUSED_TWICE = 6
NO_REPLY = 9
REFUSED_AND_THEN_NO_REPLY = 11
NOT_SHOWN = (REFUSED_TWICE, NO_REPLY, REFUSED_AND_THEN_NO_REPLY)

# The fingerprints of the two files that hold the words for the model, the facts and the
# checks, as they were fixed before the trial. A change to either is a new rule:
# docs/decisions.md and the page of the step would have to say so.
FIXED = {
    "src/retail/brief/words.py": (
        "0263598fd81a5c73038b4ddb37b82b26932d85e300f0b9f288e635530b0c1766"
    ),
    "src/retail/brief/figures.py": (
        "043b930d858c166c57da54388bf67951f5c3ce42b24cece48c6834ddc145594c"
    ),
}


@pytest.fixture(scope="module")
def saved():
    return figures.saved_tables()


@pytest.fixture(scope="module")
def of_place(saved):
    return {position: figures.figures_of(position, saved) for position in PLACES}


def the_usual_records(of_place) -> list[Asked]:
    found = []
    for place in PLACES:
        right = right_for(of_place[place])
        if place == SECOND_TRY:
            found.append(Asked(place, (WRONG, right), 40))
        elif place == REFUSED_TWICE:
            found.append(Asked(place, (WRONG, TOO_SHORT), 44))
        elif place == NO_REPLY:
            found.append(Asked(place, (), 3, True))
        elif place == REFUSED_AND_THEN_NO_REPLY:
            found.append(Asked(place, (WRONG,), 25, True))
        else:
            found.append(Asked(place, (right,), 20 + place))
    return found


def log_of(records, model=MODEL) -> str:
    """The log of a job as GitHub keeps it: every line with the time in front."""
    lines = [
        trial.said_first(model.name, [record.position for record in records]),
        *trial.printed(records),
        "Done after 9 minutes.",
    ]
    return "\n".join(f"2026-12-31T01:02:03.1234567Z {line}" for line in lines) + "\n"


def a_trial(root: Path, records, model=MODEL, practice=()) -> Path:
    """A folder like the repository after a trial: tables, records, briefs and outcome."""
    a_copy_of_the_saved_tables(root)
    trial.save(log_of(records, model), RUN, DAY, root / trial.FOLDER)
    for number, some in practice:
        trial.save(
            log_of(some, model),
            str(52899000200 + number),
            DAY,
            trial.practice_folder(number, root / trial.FOLDER),
        )
    trial.write_the_briefs(root)
    return root


def page_of(root: Path, chosen: str = MODEL.key) -> str:
    return brief_page.render(brief_page.material(root, chosen))


def the_reading(root: Path, wrong=(), leave_out=(), more=()) -> dict:
    """A reading by hand of the shown paragraphs of a made-up trial, as the file holds it."""
    found = brief_page.material(root, MODEL.key)
    entries = {}
    for brief in brief_page.shown_of(found):
        if brief.place.position in leave_out:
            continue
        right = brief.place.position not in wrong
        entries[brief.place.week.isoformat()] = {
            "right": right,
            "note": (
                "Every figure stands with what it counts."
                if right
                else "The second sentence gives a figure of all customers as one of buyers."
            ),
        }
    for week in more:
        entries[week] = {"right": True, "note": "An entry too many."}
    return {
        "what": brief_page.WHAT_A_READING_IS,
        "read_by": "Claude",
        "day": "2026-12-31",
        "fingerprint": found.fingerprint,
        "weeks": entries,
    }


def save_the_reading(root: Path, content: dict) -> None:
    file = root / trial.FOLDER / brief_page.READ_BY_HAND_FILE
    file.write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8")


@pytest.fixture
def root(tmp_path, of_place):
    return a_trial(tmp_path, the_usual_records(of_place))


def in_one_line(text: str) -> str:
    """A page without its line breaks, so that a sentence can be looked for as a whole."""
    return " ".join(text.replace("\n> ", " ").split())


# ----------------------------------------------------------------------------------------
# What was fixed before the trial
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", sorted(FIXED))
def test_the_words_for_the_model_and_the_checks_are_as_they_were_fixed(name):
    content = (ROOT / name).read_bytes()

    assert hashlib.sha256(content).hexdigest() == FIXED[name]


def test_the_page_names_the_commit_in_which_they_were_fixed():
    assert re.fullmatch(r"[0-9a-f]{40}", brief_page.FIXED_IN)
    assert brief_page.FIXED_IN.startswith("6558b50")


def test_the_page_has_a_line_for_every_check_in_the_order_of_the_checks():
    assert tuple(brief_page.WHAT_A_CHECK_REFUSES) == words.KINDS
    for said in brief_page.WHAT_A_CHECK_REFUSES.values():
        assert said.endswith(".") and "|" not in said and "\n" not in said


def test_the_example_week_is_a_week_of_the_practice_runs():
    # The facts of that week were in the public logs of the practice runs already.
    assert brief_page.EXAMPLE_PLACE in trial.PRACTISED


# ----------------------------------------------------------------------------------------
# How many briefs show a paragraph: a sentence for every outcome
# ----------------------------------------------------------------------------------------


def some_weeks(first: int, second: int, refused: int) -> list[Week]:
    """Made-up weeks of a trial: shown at the first try, at the second, and not shown."""
    kinds = (words.FORM,)
    weeks_ = [Week(1, date(2020, 7, 1), False, 1, True, False, (), (), 20)] * first
    weeks_ += [Week(1, date(2020, 7, 1), False, 2, True, False, kinds, (), 20)] * second
    weeks_ += [Week(1, date(2020, 7, 1), False, 2, False, False, kinds, kinds, 20)] * refused
    return weeks_


@pytest.mark.parametrize(
    ("first", "second", "refused", "said"),
    [
        (
            13,
            0,
            0,
            "All 13 briefs of the trial show a paragraph of the model, each written at the "
            "first try.",
        ),
        (
            0,
            13,
            0,
            "All 13 briefs of the trial show a paragraph of the model, each written at the "
            "second try.",
        ),
        (
            11,
            2,
            0,
            "All 13 briefs of the trial show a paragraph of the model: 11 written at the "
            "first try and 2 at the second.",
        ),
        (
            9,
            1,
            3,
            "10 of the 13 briefs of the trial show a paragraph of the model: 9 written at "
            "the first try and 1 at the second. The other 3 show their figures only.",
        ),
        (
            12,
            0,
            1,
            "12 of the 13 briefs of the trial show a paragraph of the model, each written "
            "at the first try. The other one shows its figures only.",
        ),
        (
            1,
            0,
            12,
            "1 of the 13 briefs of the trial shows a paragraph of the model, written at the "
            "first try. The other 12 show their figures only.",
        ),
        (
            0,
            1,
            12,
            "1 of the 13 briefs of the trial shows a paragraph of the model, written at the "
            "second try. The other 12 show their figures only.",
        ),
        (
            0,
            0,
            13,
            "None of the 13 briefs of the trial shows a paragraph of the model. All of them "
            "show their figures only.",
        ),
        (
            1,
            0,
            0,
            "The brief of the trial shows a paragraph of the model, written at the first try.",
        ),
        (0, 0, 1, "The brief of the trial shows no paragraph of the model, only its figures."),
        (0, 0, 0, ""),
    ],
)
def test_the_sentence_on_how_many_briefs_show_a_paragraph(first, second, refused, said):
    assert how_many_show(some_weeks(first, second, refused), "of the trial") == said


def test_that_sentence_counts_every_week_once():
    for first in range(4):
        for second in range(4):
            for refused in range(4):
                said = how_many_show(some_weeks(first, second, refused), "of the trial")
                asked = first + second + refused
                if asked == 0:
                    assert said == ""
                    continue
                numbers = [int(number) for number in re.findall(r"\d+", said)]
                # No sentence holds a number that the weeks do not give.
                assert set(numbers) <= {asked, first, second, first + second, refused}
                assert ("figures" in said) == (refused > 0)
                assert "  " not in said and said.endswith(".")


# ----------------------------------------------------------------------------------------
# The page of a made-up trial
# ----------------------------------------------------------------------------------------


def test_the_page_of_a_trial_says_what_the_records_give(root, of_place):
    text = page_of(root)
    said = in_one_line(text)

    assert text.startswith("# Steps 6.1 and 6.2: the weekly run and the weekly brief\n")
    assert "Do not change this page by hand. -->" in text
    assert (
        "10 of the 13 briefs of the trial show a paragraph of the model: 9 written at the "
        "first try and 1 at the second. The other 3 show their figures only." in said
    )
    # The three weeks of the practice runs all got a paragraph at once in this made-up trial.
    assert (
        "7 of the 10 briefs of the other weeks show a paragraph of the model: 6 written at "
        "the first try and 1 at the second. The other 3 show their figures only." in said
    )
    assert (
        "All 3 briefs of those weeks show a paragraph of the model, each written at the "
        "first try." in said
    )
    assert "For 2 weeks the server of the model gave no answer that could be used" in said
    assert "The model took between 3 and 44 seconds for a week" in said
    assert f"[run {RUN}]({brief_page.REPOSITORY}/actions/runs/{RUN}) of 31 Dec 2026" in said
    assert f"{MODEL.name} wrote for each week once." in said


def test_the_table_of_the_trial_has_a_row_for_every_week_with_a_link_to_its_brief(root):
    text = page_of(root)
    rows = [line for line in text.splitlines() if line.startswith("| [")]

    assert len(rows) == weeks.POSITIONS
    for position, row in zip(PLACES, rows, strict=True):
        week = weeks.replay_weeks()[position - 1]
        cells = [cell.strip() for cell in row.strip("|").split("|")]
        link = f"../briefs/trial/week-from-{week.isoformat()}.md"
        assert cells[0] == f"[{figures.day(week)}]({link})"
        assert (root / "docs" / link).resolve() == (root / link[3:]).resolve()
        assert (root / link[3:]).exists()
        assert cells[1] == ("yes" if position in trial.PRACTISED else "no")
        if position == SECOND_TRY:
            assert cells[2] == "yes, written at the second try"
            assert cells[3].startswith("in the first paragraph: ")
        elif position == REFUSED_TWICE:
            assert cells[2] == "no: numbers only"
            assert "In the second: the form of the paragraph" in cells[3]
        elif position == NO_REPLY:
            assert cells[2] == "no: the model gave no text"
        elif position == REFUSED_AND_THEN_NO_REPLY:
            assert cells[2] == "no: numbers only"
            assert cells[3].endswith("The model gave no second one.")
        else:
            assert cells[2:4] == ["yes, written at the first try", "nothing"]


def test_the_page_shows_every_paragraph_that_passed_and_no_text_that_was_refused(root, of_place):
    text = page_of(root)
    said = in_one_line(text)

    for position in PLACES:
        right = right_for(of_place[position])
        week = figures.day(weeks.replay_weeks()[position - 1])
        if position in NOT_SHOWN:
            assert right not in said
            assert f"**The week from {week}**" not in said
        else:
            assert right in said
            try_ = "second" if position == SECOND_TRY else "first"
            assert f"**The week from {week}** ([its brief](" in said
            file = f"week-from-{weeks.replay_weeks()[position - 1].isoformat()}.md"
            assert f"{file})), written at the {try_} try." in said
    assert WRONG not in said and "31%" not in said
    assert TOO_SHORT not in said


def test_the_table_by_kind_of_fault_counts_weeks(root):
    text = page_of(root)
    by_kind = {
        cells[0].strip().lower(): (int(cells[1]), int(cells[2]))
        for line in text.splitlines()
        if (cells := line.strip("|").split("|")) and len(cells) == 3 and cells[1].strip().isdigit()
    }

    assert {kind.lower() for kind in by_kind} == {kind.lower() for kind in words.KINDS}
    # The wrong paragraph of this file rounds a figure and gives advice. It was the first
    # paragraph of three weeks, and the last one of the week whose model then gave no reply.
    assert by_kind[words.NOT_A_FIGURE.lower()] == (3, 1)
    assert by_kind[words.WORDING.lower()] == (3, 1)
    assert by_kind[words.FORM.lower()] == (0, 1)
    assert by_kind[words.COMPARISON.lower()] == (0, 0)


def test_the_page_says_what_has_to_be_said_wherever_a_brief_is_shown(root):
    said = in_one_line(page_of(root))

    for sentence in (
        "Nothing is sent to anybody.",
        "The discount score passed one of its two pass lines and missed the other",
        "nothing in the data can show that a discount works",
        "A hit is not an effect, because nobody was shown a list.",
        "The order of the purchase model is an order and no chance.",
        "**The trial has no pass line and no verdict.**",
        "**These counts are a read-out, and no verdict.**",
        "Code cannot check what a sentence means.",
        "**The checks are strict on purpose, and they are no proof.**",
        "**No model learns in the weekly run, and no table is built anew.**",
        "That is less than the words of the design",
        "A brief reads no table about single customers.",
        "It is no advice for today, and the project sends nothing to anybody.",
    ):
        assert sentence in said, sentence
    # No size of a discount, and no currency.
    assert not re.search(r"\d\s?%\s+(?:off|discount)", said)
    assert not re.search(r"[$€£]|\bdollars?\b|\beuros?\b", said)
    # The retailer is named nowhere in what the model is shown.
    shown = said[said.index("You write the opening paragraph") : said.index("Every fact is a")]
    assert "H&M" not in shown and "Hennes" not in shown


def test_the_page_shows_the_words_and_the_facts_that_the_model_reads(root, of_place):
    text = page_of(root)
    blocks = re.findall(r"```text\n(.*?)\n```", text, flags=re.DOTALL)

    assert len(blocks) == 2
    told, facts = (" ".join(block.split()) for block in blocks)
    assert told == " ".join(words.INSTRUCTIONS.split())
    example = of_place[brief_page.EXAMPLE_PLACE]
    assert facts == " ".join(words.lines_for_the_model(example).split())
    for block in blocks:
        assert all(len(line) <= 96 for line in block.splitlines())
    # The pattern stands there with its letters, and a fact with its figure.
    assert filled_in(words.PATTERN_OF_THIS_WEEK, example) not in told
    assert words.PATTERN_OF_THIS_WEEK in told
    assert f"- {example.for_the_model[0].fact}" in " ".join(blocks[1].split())


def test_a_block_keeps_every_word_and_breaks_long_lines():
    text = "A short line.\n\n- " + "word " * 40 + "end.\nLast line."

    block = brief_page.as_a_block(text)
    lines = block.splitlines()

    assert lines[0] == "```text" and lines[-1] == "```"
    assert all(len(line) <= 96 for line in lines)
    assert " ".join(block.split()[1:-1]) == " ".join(text.split())
    assert "" in lines[1:-1]
    # The lines that carry on a point of a list stand under its words.
    assert lines[4].startswith("  word")


def test_every_link_of_the_page_leads_somewhere(root):
    text = page_of(root)
    links = set(re.findall(r"\]\(([^)#][^)]*)\)", text))

    assert links
    for link in links:
        if link.startswith("https://"):
            assert link.startswith(brief_page.REPOSITORY + "/")
        elif link.startswith("../briefs/"):
            assert (root / link[3:]).exists(), link
        else:
            # A page of docs: it is there in the repository.
            assert (ROOT / "docs" / link).exists(), link
    assert "(#what-the-practice-runs-gave)" in text
    assert "## What the practice runs gave" in text


# ----------------------------------------------------------------------------------------
# Other outcomes of a trial
# ----------------------------------------------------------------------------------------


def test_a_trial_in_which_every_paragraph_passed_at_once(tmp_path, of_place):
    records = [Asked(place, (right_for(of_place[place]),), 30) for place in PLACES]
    said = in_one_line(page_of(a_trial(tmp_path, records)))

    assert (
        "All 13 briefs of the trial show a paragraph of the model, each written at the "
        "first try." in said
    )
    assert "All 10 briefs of the other weeks show a paragraph of the model" in said
    assert "The checks found no fault in any paragraph of the trial." in said
    assert "figures only." not in said.split("## The trial")[1].split("## What the checks")[0]
    assert "gave no answer that could be used at one of its tries" not in said
    assert "The model took 30 seconds for every week, and 390 seconds for all 13" in said


def test_a_trial_in_which_no_paragraph_passed(tmp_path):
    records = [Asked(place, (WRONG, TOO_SHORT), 50) for place in PLACES]
    text = page_of(a_trial(tmp_path, records))
    said = in_one_line(text)

    assert (
        "None of the 13 briefs of the trial shows a paragraph of the model. All of them "
        "show their figures only." in said
    )
    assert "No paragraph is shown, so there was none to read by hand." in said
    assert "No brief of the trial shows a paragraph of the model, so there is none to read" in said
    assert "How alike the paragraphs are" not in said
    assert "Once their numbers are taken out" not in said
    assert WRONG not in said and TOO_SHORT not in said
    assert "\n> " not in text


def test_a_trial_in_which_the_model_never_answered(tmp_path):
    records = [Asked(place, (), 2, True) for place in PLACES]
    said = in_one_line(page_of(a_trial(tmp_path, records)))

    assert "None of the 13 briefs of the trial shows a paragraph of the model." in said
    assert "The checks found no fault in any paragraph that the model wrote." in said
    assert "For 13 weeks the server of the model gave no answer that could be used" in said
    assert said.count("no: the model gave no text") == 13


def test_a_trial_with_one_paragraph_that_is_shown(tmp_path, of_place):
    records = [
        Asked(place, (right_for(of_place[place]),) if place == 5 else (WRONG, WRONG), 30)
        for place in PLACES
    ]
    root = a_trial(tmp_path, records)
    said = in_one_line(page_of(root))

    assert (
        "1 of the 13 briefs of the trial shows a paragraph of the model, written at the "
        "first try. The other 12 show their figures only." in said
    )
    assert "None of the 3 briefs of those weeks shows a paragraph of the model." in said
    assert "How alike the paragraphs are" not in said

    save_the_reading(root, the_reading(root))
    said = in_one_line(page_of(root))
    assert (
        "Read by hand against the figures of its brief, the one paragraph that is shown "
        "says what the figures say. One reader read it, the builder of the checks, so this "
        "is no second opinion." in said
    )

    save_the_reading(root, the_reading(root, wrong=(5,)))
    said = in_one_line(page_of(root))
    assert (
        "the one paragraph that is shown says something that the figures do not say. The "
        "checks let it through, and it stays in its brief as an example of what code "
        "cannot check." in said
    )


# ----------------------------------------------------------------------------------------
# How alike the paragraphs are
# ----------------------------------------------------------------------------------------


def a_second_text(found: figures.Figures) -> str:
    """Another paragraph that passes the checks of a week: two facts as they stand."""
    first, second = found.for_the_model[0].fact, found.for_the_model[1].fact
    return f"{first} {second}"


def test_paragraphs_that_differ_only_in_their_numbers_are_one_text(root):
    said = in_one_line(page_of(root))

    assert (
        "**How alike the paragraphs are.** Once their numbers are taken out, all 10 "
        "paragraphs are one and the same text: the model wrote one paragraph and put the "
        "figures of each week into it. Whatever its words, a paragraph holds only figures "
        "that its brief shows as well." in said
    )
    assert said.count("Once their numbers are taken out, all 10 paragraphs") == 2


def test_the_page_counts_the_different_texts(tmp_path, of_place):
    # Three weeks get another paragraph that passes: two facts as the model is handed them.
    for place in (3, 5, 7):
        assert not words.check(a_second_text(of_place[place]), of_place[place])
    records = [
        Asked(
            place,
            (a_second_text(of_place[place]) if place in (3, 5, 7) else right_for(of_place[place]),),
            30,
        )
        for place in PLACES
    ]
    said = in_one_line(page_of(a_trial(tmp_path, records)))

    assert (
        "Once their numbers are taken out, the 13 paragraphs are 2 different texts. The "
        "most common one stands in 10 briefs." in said
    )


def test_the_shape_of_a_paragraph_is_what_is_left_without_its_numbers():
    one = "This week 987,146 customers have a score, and 5.5% of them have a yes."
    other = "This week 1,000 customers have  a score, and 12.25 % of them have a yes."

    assert brief_page.shape_of(one) == brief_page.shape_of(other)
    assert brief_page.shape_of(one) != brief_page.shape_of(one.replace("score", "place"))
    assert not re.search(r"[1-9]", brief_page.shape_of(one))


def test_two_paragraphs_that_read_differently(tmp_path, of_place):
    first, last = 3, 10
    other = a_second_text(of_place[first])
    assert not words.check(other, of_place[first])
    assert brief_page.shape_of(other) != brief_page.shape_of(right_for(of_place[last]))
    texts = {first: (other,), last: (right_for(of_place[last]),)}
    records = [Asked(place, texts.get(place, (WRONG, WRONG)), 30) for place in PLACES]
    said = in_one_line(page_of(a_trial(tmp_path, records)))

    assert "Once their numbers are taken out, no two of the 2 paragraphs are the same text." in said


# ----------------------------------------------------------------------------------------
# The reading by hand
# ----------------------------------------------------------------------------------------


def test_without_a_reading_the_page_says_that_nobody_has_read_the_paragraphs(root):
    said = in_one_line(page_of(root))

    assert said.count("have not been read by hand yet") == 2
    assert "Read by hand:" not in said


def test_a_reading_that_found_every_paragraph_right(root):
    save_the_reading(root, the_reading(root))
    said = in_one_line(page_of(root))

    assert (
        "Read by hand against the figures of their briefs, all 10 paragraphs that are "
        "shown say what the figures say. One reader read them, the builder of the checks, "
        "so this is no second opinion." in said
    )
    assert said.count("Read by hand: it says what the figures say. Every figure stands") == 10
    assert "The reading was done once, on 31 Dec 2026, by Claude" in said
    assert "**The reading decides nothing.**" in said
    assert "have not been read by hand yet" not in said


def test_a_reading_that_found_paragraphs_wrong(root):
    save_the_reading(root, the_reading(root, wrong=(2, 12)))
    said = in_one_line(page_of(root))

    assert (
        "Read by hand against the figures of their briefs, 2 of the 10 paragraphs that are "
        "shown say something that the figures do not say. The checks let them through. "
        "They stay in their briefs as examples of what code cannot check." in said
    )
    assert said.count("Read by hand: **it says something that the figures do not say**.") == 2
    assert said.count("Read by hand: it says what the figures say.") == 8

    save_the_reading(root, the_reading(root, wrong=(2,)))
    said = in_one_line(page_of(root))
    assert (
        "1 of the 10 paragraphs that are shown says something that the figures do not say. "
        "The checks let it through. It stays in its brief as an example of what code "
        "cannot check." in said
    )


def test_a_reading_changes_no_brief_and_no_count(root):
    before = page_of(root)
    briefs = {
        file.name: file.read_text(encoding="utf-8")
        for file in (root / write.TRIAL_FOLDER).glob("*.md")
    }
    save_the_reading(root, the_reading(root, wrong=(2, 12)))
    after = page_of(root)

    def rows(text):
        return [line for line in text.splitlines() if line.startswith("|")]

    assert rows(before) == rows(after)
    assert briefs == {
        file.name: file.read_text(encoding="utf-8")
        for file in (root / write.TRIAL_FOLDER).glob("*.md")
    }
    assert len(briefs) == weeks.POSITIONS


@pytest.mark.parametrize(
    "change",
    [
        lambda content: content["weeks"].pop(sorted(content["weeks"])[0]),
        lambda content: content["weeks"].update({"2020-08-05": {"right": True, "note": "No."}}),
        lambda content: content.update(fingerprint="0" * 16),
        lambda content: content.update(what="Something else."),
        lambda content: content.update(more="A part too many."),
        lambda content: content.update(read_by=""),
        lambda content: content.update(day="yesterday"),
        lambda content: content["weeks"][sorted(content["weeks"])[0]].update(right="yes"),
        lambda content: content["weeks"][sorted(content["weeks"])[0]].update(note="A | mark"),
        lambda content: content["weeks"][sorted(content["weeks"])[0]].update(note="Two\nlines"),
        lambda content: content["weeks"][sorted(content["weeks"])[0]].update(note="x" * 401),
        lambda content: content["weeks"][sorted(content["weeks"])[0]].update(note=""),
        lambda content: content["weeks"][sorted(content["weeks"])[0]].update(more=1),
    ],
)
def test_a_reading_that_does_not_fit_the_trial_is_refused(root, change):
    content = the_reading(root)
    change(content)
    save_the_reading(root, content)

    with pytest.raises(brief_page.FindingsError):
        page_of(root)


def test_a_reading_that_is_no_file_of_its_kind_is_refused(root):
    (root / trial.FOLDER / brief_page.READ_BY_HAND_FILE).write_text("[1, 2", encoding="utf-8")

    with pytest.raises(brief_page.FindingsError, match="cannot be read"):
        page_of(root)


# ----------------------------------------------------------------------------------------
# What the page refuses
# ----------------------------------------------------------------------------------------


def test_a_brief_of_the_trial_that_was_changed_by_hand_stops_the_page(root):
    file = sorted((root / write.TRIAL_FOLDER).glob("*.md"))[4]
    kept = file.read_text(encoding="utf-8")
    file.write_text(kept + "\nA line added by hand.\n", encoding="utf-8")

    with pytest.raises(brief_page.FindingsError, match="29 Jul 2020 is what the code writes"):
        page_of(root)


def test_a_missing_brief_of_the_trial_stops_the_page(root):
    sorted((root / write.TRIAL_FOLDER).glob("*.md"))[0].unlink()

    with pytest.raises(brief_page.FindingsError, match="1 Jul 2020 is what the code writes"):
        page_of(root)


def test_a_saved_outcome_that_was_changed_stops_the_page(root):
    file = root / trial.FOLDER / trial.OUTCOME_FILE
    content = json.loads(file.read_text(encoding="ascii"))
    content["weeks"][REFUSED_TWICE - 1]["shown"] = True
    file.write_text(json.dumps(content, indent=1) + "\n", encoding="ascii")

    with pytest.raises(brief_page.FindingsError, match="the saved outcome of the trial"):
        page_of(root)


def test_records_that_were_changed_stop_the_page(root, capsys):
    file = root / trial.FOLDER / trial.RECORDS_FILE
    kept = file.read_text(encoding="ascii")
    assert kept.count("This week") >= weeks.POSITIONS - len(NOT_SHOWN)
    file.write_text(kept.replace("This week", "This Week", 1), encoding="ascii")

    with pytest.raises(trial.TrialError, match="not the ones that the job printed"):
        brief_page.material(root, MODEL.key)
    assert brief_page.main(root, root / "page.md") == 1
    assert capsys.readouterr().out.startswith("Stopped: ")
    assert not (root / "page.md").exists()


def test_a_trial_without_all_weeks_stops_the_page(tmp_path, of_place):
    a_copy_of_the_saved_tables(tmp_path)
    records = the_usual_records(of_place)[:-1]
    trial.save(log_of(records), RUN, DAY, tmp_path / trial.FOLDER)

    with pytest.raises(trial.TrialError, match="every week of the replay once"):
        brief_page.material(tmp_path, MODEL.key)


def test_the_command_writes_the_page(root, capsys, monkeypatch):
    monkeypatch.setattr(brief_page.judged, "result", lambda folder: {"chosen": MODEL.key})
    page = root / "docs" / "weekly_brief.md"
    page.parent.mkdir(exist_ok=True)

    assert brief_page.main(root, page) == 0

    assert capsys.readouterr().out == f"Wrote {page}.\n"
    assert page.read_text(encoding="utf-8") == page_of(root)


# ----------------------------------------------------------------------------------------
# The model, the practice runs and the weekly run
# ----------------------------------------------------------------------------------------


def test_the_page_says_so_if_the_test_of_the_models_names_another_model_by_now(root):
    same = in_one_line(page_of(root))
    other = in_one_line(page_of(root, OTHER_MODEL.key))

    assert "Since then the test of step 6.3 names another model" not in same
    assert (
        f"Since then the test of step 6.3 names another model, {OTHER_MODEL.name}, and the "
        "weekly run uses that one. The words for the model were never tried on it." in other
    )


def test_the_page_of_a_trial_without_practice_runs_says_so(root):
    assert "No practice run has saved records." in page_of(root)


def test_the_table_of_the_practice_runs_judges_them_by_the_final_checks(tmp_path, of_place):
    def asked(place, *texts):
        return Asked(place, texts, 30)

    right = {place: right_for(of_place[place]) for place in trial.PRACTISED}
    first, second, third = trial.PRACTISED
    practice = [
        # Run 1: a first paragraph that the checks of its time had passed, and no second.
        (1, [asked(first, WRONG), asked(second, WRONG, right[second]), asked(third, right[third])]),
        (2, [asked(first, right[first]), asked(second, WRONG, TOO_SHORT)]),
    ]
    text = page_of(a_trial(tmp_path, the_usual_records(of_place), practice=practice))
    rows = {
        cells[0].strip(): [cell.strip() for cell in cells[2:]]
        for line in text.splitlines()
        if (cells := line.strip("|").split("|"))
        and cells[0].strip() in {"1", "2"}
        and len(cells) == 5
    }

    assert rows["1"] == ["numbers only", "shown, second try", "shown, first try"]
    assert rows["2"] == ["shown, first try", "numbers only", "not asked"]
    said = in_one_line(text)
    assert "**A practice run decides nothing.**" in said
    assert "The table judges every run by the checks as they were fixed for the trial" in said
    assert brief_page.WHAT_A_PRACTICE_RUN_TRIED[1] in said
    assert f"[run 52899000201]({brief_page.REPOSITORY}/actions/runs/52899000201)" in said


def test_a_practice_run_that_the_page_has_no_line_for_stops_the_page(tmp_path, of_place):
    some = [Asked(trial.PRACTISED[0], (right_for(of_place[trial.PRACTISED[0]]),), 30)]
    root = a_trial(tmp_path, the_usual_records(of_place), practice=[(9, some)])

    with pytest.raises(brief_page.FindingsError, match="what every practice run tried"):
        page_of(root)


def test_the_saved_practice_runs_have_their_line_and_read_as_the_decisions_page_says(saved):
    folder = ROOT / trial.FOLDER
    runs = brief_page.practice_runs(folder)

    assert runs == [1, 2, 3, 4]
    assert set(runs) == set(brief_page.WHAT_A_PRACTICE_RUN_TRIED)
    gave = {}
    for number in runs:
        run = trial.saved(trial.practice_folder(number, folder))
        assert run.model == MODEL
        assert tuple(record.position for record in run.records) == trial.PRACTISED
        gave[number] = [
            brief_page.what_a_practice_gave(
                words.first_that_passes(record.texts, figures.figures_of(record.position, saved))
            )
            for record in run.records
        ]
    # What docs/decisions.md says of the practice runs, judged by the checks as fixed.
    assert gave[1] == ["numbers only"] * 3
    assert gave[2] == ["shown, second try", "shown, second try", "shown, first try"]
    assert gave[3] == ["shown, second try", "shown, first try", "shown, second try"]
    assert gave[4] == ["shown, first try"] * 3


def test_the_page_says_where_the_weekly_run_is_before_and_after_the_merge(root, monkeypatch):
    # The code came to the main branch on 31 Dec 2026, and the switch was set with it.
    assert brief_page.ON_THE_SIDE_BRANCH is False
    monkeypatch.setattr(brief_page, "ON_THE_SIDE_BRANCH", True)
    before = in_one_line(page_of(root))
    monkeypatch.setattr(brief_page, "ON_THE_SIDE_BRANCH", False)
    after = in_one_line(page_of(root))

    assert (
        "**Where the weekly run is now.** Until January 2027 its code waits on the side "
        "branch `claude/stage-6`" in before
    )
    assert "**Where the weekly run is.** Its code is in `src/retail/brief`" in after
    assert "claude/stage-6" not in after


def test_the_page_says_whether_the_weekly_run_was_tried_from_end_to_end(root, monkeypatch):
    monkeypatch.setattr(brief_page, "THE_WEEKLY_RUN_WAS_TRIED", None)
    before = in_one_line(page_of(root))
    monkeypatch.setattr(brief_page, "THE_WEEKLY_RUN_WAS_TRIED", ("52899000999", date(2026, 12, 31)))
    after = in_one_line(page_of(root))

    assert "**The weekly run has not been tried from end to end yet.**" in before
    assert "**The weekly run was tried once from end to end**" not in before
    assert (
        "**The weekly run was tried once from end to end**, before its schedule began: "
        f"[run 52899000999]({brief_page.REPOSITORY}/actions/runs/52899000999) of 31 Dec 2026."
        in after
    )
    assert "has not been tried from end to end yet" not in after


def test_the_page_describes_the_weekly_run_as_its_code_has_it(root):
    said = in_one_line(page_of(root))
    job = (ROOT / ".github/workflows/weekly.yml").read_text(encoding="utf-8")

    assert f"**The replay has {weeks.POSITIONS} places.**" in said
    assert weeks.POSITIONS == 13 and weeks.WEDNESDAY == 2
    assert "a real week runs from Wednesday to Tuesday" in said
    # The hour of the schedule on the page is the hour of the job file.
    assert 'cron: "17 9 * * 3"' in job
    assert "The run is set for Wednesdays at 09:17 world time" in said
    assert "`replay_state`" in said and "`run_log`" in said and "`ops`" in said
    assert "the eight result tables of the brief" in said and len(figures.TABLES) == 8
    for name in figures.TABLES:
        assert f"`{name}`" in said


def test_the_page_does_not_read_the_briefs_of_the_weekly_run(root, of_place):
    before = page_of(root)
    # A brief of the weekly run appears, as it does every Wednesday.
    place = weeks.Place(1, 1, weeks.real_week(date(2027, 1, 6)))
    brief = write.Brief(place, of_place[1], None, None)
    file = root / write.file_of(place)
    file.write_text(write.as_page(brief, figures.saved_tables(root)), encoding="utf-8")
    (root / write.INDEX).write_text(write.index(root), encoding="utf-8")

    assert page_of(root) == before


def test_a_week_of_the_trial_keeps_what_the_outcome_says(root):
    found = brief_page.material(root, MODEL.key)
    listed = found.weeks

    assert [week.position for week in listed] == list(PLACES)
    assert [week.week for week in listed] == list(weeks.replay_weeks())
    assert [week.position for week in listed if week.tried_before] == list(trial.PRACTISED)
    assert [week.position for week in listed if week.at_the_second_try] == [SECOND_TRY]
    assert [week.position for week in listed if not week.shown] == list(NOT_SHOWN)
    with pytest.raises(brief_page.FindingsError, match="no longer support"):
        brief_page.check_the_material(
            replace(found, kept={**found.kept, 3: str(found.kept[3]) + "\n"})
        )


# ----------------------------------------------------------------------------------------
# The real page: there once the trial has run and its records are saved
# ----------------------------------------------------------------------------------------

THE_RECORDS = ROOT / trial.FOLDER / trial.RECORDS_FILE
after_the_trial = pytest.mark.skipif(
    not THE_RECORDS.exists(), reason="The trial of the brief has not run yet."
)


def test_the_records_the_outcome_the_briefs_and_the_page_come_together():
    # Either the trial has run and all of it is saved, or none of it is there. So the tests
    # of the real page cannot go quiet because one file was taken away.
    there = THE_RECORDS.exists()
    briefs = (
        sorted((ROOT / write.TRIAL_FOLDER).glob("*.md"))
        if (ROOT / write.TRIAL_FOLDER).is_dir()
        else []
    )

    assert (ROOT / trial.FOLDER / trial.SOURCE_FILE).exists() == there
    assert (ROOT / trial.FOLDER / trial.OUTCOME_FILE).exists() == there
    assert (ROOT / brief_page.PAGE).exists() == there
    assert len(briefs) == (weeks.POSITIONS if there else 0)
    if not there:
        assert not (ROOT / trial.FOLDER / brief_page.READ_BY_HAND_FILE).exists()


@after_the_trial
def test_the_real_page_is_what_the_code_writes_from_the_saved_records():
    found = brief_page.material(ROOT)

    assert (ROOT / brief_page.PAGE).read_text(encoding="utf-8") == brief_page.render(found)
    # The model of the trial is the one that the test of step 6.3 named.
    assert found.source.model == MODEL
    assert [record.position for record in found.source.records] == list(PLACES)


@after_the_trial
def test_the_counts_of_the_real_page_are_counted_a_second_time(of_place):
    # Straight from the records: each text of the model is put to the checks once more.
    source = trial.saved(ROOT / trial.FOLDER)
    kinds = {}
    for record in source.records:
        passed = [not words.check(text, of_place[record.position]) for text in record.texts]
        assert len(passed) <= words.TRIES
        if passed[:1] == [True]:
            kinds[record.position] = "first"
        elif passed == [False, True]:
            kinds[record.position] = "second"
        else:
            kinds[record.position] = "refused"
    said = in_one_line((ROOT / brief_page.PAGE).read_text(encoding="utf-8"))

    def counted(places):
        found = [kinds[place] for place in places]
        return some_weeks(found.count("first"), found.count("second"), found.count("refused"))

    assert sorted(kinds) == list(PLACES)
    assert how_many_show(counted(PLACES), "of the trial") in said
    untried = [place for place in PLACES if place not in trial.PRACTISED]
    assert how_many_show(counted(untried), "of the other weeks") in said
    assert how_many_show(counted(trial.PRACTISED), "of those weeks") in said
    # A brief shows a paragraph exactly where the count says so, and so does the page.
    for place, week in zip(PLACES, weeks.replay_weeks(), strict=True):
        brief = (ROOT / write.TRIAL_FOLDER / f"week-from-{week.isoformat()}.md").read_text(
            encoding="utf-8"
        )
        note = write.note_in(brief)
        shown = kinds[place] != "refused"
        assert note["trial"] is True and note["position"] == place
        assert (note["paragraph"] == write.BY_THE_MODEL) == shown
        assert (f"**The week from {figures.day(week)}** ([its brief](" in said) == shown


@after_the_trial
def test_every_paragraph_that_is_shown_was_read_by_hand():
    found = brief_page.material(ROOT)

    if brief_page.shown_of(found):
        assert found.reading is not None
        assert found.reading.fingerprint == found.fingerprint
        assert set(found.reading.weeks) == {
            brief.place.week for brief in brief_page.shown_of(found)
        }


@after_the_trial
def test_every_link_of_a_brief_and_of_the_list_of_briefs_leads_somewhere():
    files = [ROOT / write.INDEX, *sorted((ROOT / write.FOLDER).rglob("*.md"))]

    assert len(set(files)) >= weeks.POSITIONS + 1
    for file in set(files):
        for link in re.findall(r"\]\(([^)]+)\)", file.read_text(encoding="utf-8")):
            if link.startswith(("https://", "#")):
                continue
            assert (file.parent / link.split("#")[0]).exists(), (file.name, link)


@after_the_trial
def test_every_link_of_the_real_page_leads_somewhere():
    text = (ROOT / brief_page.PAGE).read_text(encoding="utf-8")

    for link in set(re.findall(r"\]\(([^)#][^)]*)\)", text)):
        if not link.startswith("https://"):
            assert (ROOT / "docs" / link.split("#")[0]).exists(), link


def test_the_weekly_run_that_the_page_names_saved_the_first_brief():
    """The page says that the weekly run was tried only if its first brief is saved here."""
    weekly_briefs = write.notes_in(ROOT / write.FOLDER)
    if brief_page.THE_WEEKLY_RUN_WAS_TRIED is None:
        assert weekly_briefs == []
        return
    run, when = brief_page.THE_WEEKLY_RUN_WAS_TRIED

    assert run.isdigit()
    first = [
        (name, note) for name, note in weekly_briefs if (note["cycle"], note["position"]) == (1, 1)
    ]
    assert len(first) == 1
    name, note = first[0]
    # The first brief belongs to the real week in which the run was tried, and it is no
    # brief of the trial of all weeks.
    assert note["real_week"] == weeks.real_week(when).isoformat()
    assert note["trial"] is False
    assert name == write.file_of(weeks.Place(1, 1, weeks.real_week(when))).name
    assert f"({name})" in (ROOT / write.INDEX).read_text(encoding="utf-8")
    assert f"/actions/runs/{run})" in (ROOT / brief_page.PAGE).read_text(encoding="utf-8")
