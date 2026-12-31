"""The last job of the weekly run: the brief is written where no model runs (step 6.1).

No model runs in a test. What "the model wrote" here was written by hand and handed on in
the form in which the job of the model hands it on. The figures come from the saved result
tables.
"""

from __future__ import annotations

import base64
import json
from datetime import date, timedelta

import pytest
from brief_bench import (
    TOO_SHORT,
    WRONG,
    Clock,
    Prepared,
    a_copy_of_the_saved_tables,
    right_for,
)

from retail.ai import local
from retail.assistant import judged
from retail.brief import figures, publish, summary, weeks, words, write
from retail.brief.summary import Asked
from retail.brief.weeks import Place

MODEL = local.model_of("qwen3-4b")
OTHER_MODEL = local.model_of("granite-4.2-3b")
REAL_WEEK = date(2027, 1, 6)
PLACE = Place(1, 2, REAL_WEEK)
FILE = "briefs/2027-01-06_week-from-2020-07-08.md"


@pytest.fixture(scope="module")
def saved():
    return figures.saved_tables()


@pytest.fixture(scope="module")
def right(saved) -> str:
    return right_for(figures.figures_of(PLACE.position, saved))


@pytest.fixture
def root(tmp_path):
    return a_copy_of_the_saved_tables(tmp_path)


def line_of(asked: Asked, model=MODEL) -> str:
    """What the job of the model hands on: its file as one line of letters and digits."""
    return base64.b64encode(summary.as_text(asked, model.key).encode("ascii")).decode("ascii")


def published(root, line, place=PLACE, model=MODEL):
    said: list[str] = []
    done = publish.publish(place, line, root, model, said.append)
    return done, said


def in_short(page: str) -> str:
    start = page.index("## In short")
    return " ".join(page[start : page.index("\n## ", start + 1)].split())


def quoted(page: str) -> str:
    return " ".join(line[2:] for line in page.splitlines() if line.startswith("> "))


# ----------------------------------------------------------------------------------------
# The line that is handed on
# ----------------------------------------------------------------------------------------


def test_the_line_that_is_handed_on_stands_for_plain_text():
    text = summary.as_text(Asked(2, ("One paragraph.",), 31), MODEL.key)
    line = base64.b64encode(text.encode("ascii")).decode("ascii")

    assert publish.handed_on(line) == text
    assert publish.handed_on(f"  {line}\n") == text
    assert publish.handed_on("") is None and publish.handed_on("  \n") is None


@pytest.mark.parametrize(
    "line",
    [
        "not base64 at all!",
        "$(echo hello)",
        "QUJD" + "=",
        base64.b64encode("caf\u00e9".encode()).decode("ascii"),
        base64.b64encode(b"\xff\xfe\x00").decode("ascii"),
        "QUJD" * publish.MOST_CHARACTERS_OF_THE_LINE,
    ],
)
def test_a_line_that_is_no_plain_text_is_refused(line):
    with pytest.raises(summary.SummaryError):
        publish.handed_on(line)


def test_the_longest_file_fits_into_the_line():
    longest = "x" * summary.MOST_CHARACTERS_OF_THE_FILE
    line = base64.b64encode(longest.encode("ascii")).decode("ascii")

    assert len(line) <= publish.MOST_CHARACTERS_OF_THE_LINE
    assert publish.handed_on(line) == longest


# ----------------------------------------------------------------------------------------
# The brief
# ----------------------------------------------------------------------------------------


def test_a_paragraph_that_passes_the_checks_is_shown(root, right):
    done, said = published(root, line_of(Asked(2, (right,), 31)))

    assert done == publish.Published(root / FILE, True, True, None, ())
    page = (root / FILE).read_text(encoding="utf-8")
    assert quoted(page) == right
    assert f"An AI model wrote the paragraph above: {MODEL.name}, a small open model." in in_short(
        page
    )
    note = write.note_in(page)
    assert (note["real_week"], note["cycle"], note["position"], note["trial"]) == (
        "2027-01-06",
        1,
        2,
        False,
    )
    assert said == [
        f"Wrote {FILE}, with the paragraph of the model. It passed the checks.",
        "Wrote briefs/README.md, the list of all briefs.",
    ]
    index = (root / write.INDEX).read_text(encoding="utf-8")
    assert "(2027-01-06_week-from-2020-07-08.md)" in index and index == write.index(root)


def test_the_second_paragraph_is_shown_if_the_first_is_refused(root, right):
    done, _ = published(root, line_of(Asked(2, (WRONG, right), 60)))

    page = (root / FILE).read_text(encoding="utf-8")
    assert done.with_paragraph and quoted(page) == right
    assert "It is the model's second paragraph: the checks refused the first." in in_short(page)
    assert "31%" not in page and "should act" not in page


def test_two_refused_paragraphs_leave_the_brief_with_its_figures_only(root, right):
    done, said = published(root, line_of(Asked(2, (WRONG, TOO_SHORT), 60)))

    assert done == publish.Published(root / FILE, True, False, None, (words.FORM,))
    page = (root / FILE).read_text(encoding="utf-8")
    assert quoted(page) == ""
    assert f"The model, {MODEL.name}, wrote one twice, and the checks refused both." in in_short(
        page
    )
    assert "31%" not in page and "should act" not in page and TOO_SHORT not in page
    assert said[0] == f"Wrote {FILE}, with its figures only. What the checks found: {words.FORM}."
    assert write.note_in(page)["paragraph"] == write.NUMBERS_ONLY
    # Everything below the paragraph is the same as in a brief with one.
    with_one = write.as_page(
        write.Brief(
            PLACE,
            figures.figures_of(2, figures.saved_tables(root)),
            words.first_that_passes([right], figures.figures_of(2, figures.saved_tables(root))),
            MODEL.name,
        ),
        figures.saved_tables(root),
    )
    assert page[page.index("## This week") :] == with_one[with_one.index("## This week") :]


def test_a_model_that_gave_no_reply_leaves_the_brief_with_its_figures_only(root):
    done, said = published(root, line_of(Asked(2, (), 4, True)))

    assert done == publish.Published(root / FILE, True, False, None, ())
    page = (root / FILE).read_text(encoding="utf-8")
    assert f"The model, {MODEL.name}, gave no text that could be checked." in in_short(page)
    assert said[0] == (
        f"Wrote {FILE}, with its figures only. What the checks found: no text that could be "
        "checked."
    )


def broken_lines(right: str) -> list[tuple[str, str]]:
    good = Asked(2, (right,), 31)
    content = json.loads(summary.as_text(good, MODEL.key))
    with_more = base64.b64encode(json.dumps({**content, "more": 1}).encode("ascii")).decode("ascii")
    return [
        ("", publish.NOTHING_HANDED_ON),
        ("   ", publish.NOTHING_HANDED_ON),
        ("not base64 at all!", publish.NOT_READABLE),
        (base64.b64encode(b"no file of a brief").decode("ascii"), publish.NOT_READABLE),
        (with_more, publish.NOT_READABLE),
        (line_of(good, OTHER_MODEL), publish.ANOTHER_MODEL),
        (line_of(Asked(3, (right,), 31)), publish.ANOTHER_WEEK),
    ]


@pytest.mark.parametrize("case", range(7))
def test_without_texts_that_can_be_used_a_brief_is_written_all_the_same(root, right, case):
    """Whatever the line holds: the brief appears, and it shows nothing of the line."""
    line, why = broken_lines(right)[case]

    done, said = published(root, line)

    assert done == publish.Published(root / FILE, True, False, why, ())
    page = (root / FILE).read_text(encoding="utf-8")
    assert quoted(page) == ""
    assert "No text of a model reached this brief." in in_short(page)
    assert MODEL.name not in page and OTHER_MODEL.name not in page
    assert write.note_in(page)["model"] is None
    assert said[0] == f"Wrote {FILE}, with its figures only: {why}."
    assert "## This week" in page and "## What to keep in mind" in page


def test_without_a_model_that_a_test_chose_no_paragraph_is_shown(root, right):
    done, _ = published(root, line_of(Asked(2, (right,), 31)), model=None)

    assert done.without_texts == publish.NO_MODEL_CHOSEN and not done.with_paragraph
    assert quoted((root / FILE).read_text(encoding="utf-8")) == ""


def test_a_paragraph_of_another_week_does_not_pass_for_this_one(root, saved):
    of_the_first_week = right_for(figures.figures_of(1, saved))

    done, _ = published(root, line_of(Asked(2, (of_the_first_week,), 31)))

    assert not done.with_paragraph and done.without_texts is None and done.kinds
    assert quoted((root / FILE).read_text(encoding="utf-8")) == ""


def test_a_brief_that_is_written_is_never_changed(root, right):
    first, _ = published(root, line_of(Asked(2, (WRONG, TOO_SHORT), 60)))
    before = {
        file: file.read_bytes() for file in (root / "briefs").iterdir() if file.suffix == ".md"
    }

    again, said = published(root, line_of(Asked(2, (right,), 31)))

    assert again == publish.Published(root / FILE, False, False, None, ())
    assert said == [f"{FILE} is written already. It is left as it is."]
    assert {
        file: file.read_bytes() for file in (root / "briefs").iterdir() if file.suffix == ".md"
    } == before
    assert first.new and not again.new


def test_the_same_week_gets_a_new_brief_in_the_next_round_of_the_replay(root, right):
    published(root, line_of(Asked(2, (right,), 31)))
    next_round = Place(2, 2, REAL_WEEK + timedelta(weeks=weeks.POSITIONS))

    done, _ = published(root, line_of(Asked(2, (WRONG,), 20)), place=next_round)

    assert done.new and done.file.name == "2027-04-07_week-from-2020-07-08.md"
    names = sorted(file.name for file in (root / "briefs").iterdir())
    assert names == [
        "2027-01-06_week-from-2020-07-08.md",
        "2027-04-07_week-from-2020-07-08.md",
        "README.md",
    ]
    index = (root / write.INDEX).read_text(encoding="utf-8")
    assert "round 2, week 2 of 13" in index and "round 1, week 2 of 13" in index


def test_the_log_shows_no_text_of_the_model(root):
    word = "Zanzibar"
    lines = [
        line_of(Asked(2, (f"{WRONG} {word}.", f"{word} {TOO_SHORT}"), 9)),
        base64.b64encode(f"{word} {word}".encode("ascii")).decode("ascii"),
    ]

    for number, line in enumerate(lines):
        place = Place(1, 2, REAL_WEEK + timedelta(weeks=13 * number))
        _, said = published(root, line, place=place)
        assert not any(word in text or "31%" in text for text in said)
        assert word not in (root / write.file_of(place)).read_text(encoding="utf-8")


def test_what_the_first_machine_kept_is_what_the_second_machine_shows(root, saved, right):
    """From the stand-in for the model to the brief, by the way that the two jobs go."""
    asked = summary.asked_for(2, saved, Prepared(WRONG, f"  {right}\n"), lambda _: None, Clock())

    done, _ = published(root, line_of(asked))

    assert done.with_paragraph
    assert quoted((root / FILE).read_text(encoding="utf-8")) == right


# ----------------------------------------------------------------------------------------
# The job
# ----------------------------------------------------------------------------------------


def a_chosen_model(monkeypatch, tmp_path, key: str | None) -> None:
    folder = tmp_path / "outcome_of_the_test"
    folder.mkdir()
    if key is not None:
        (folder / judged.RESULT_FILE).write_text(json.dumps({"chosen": key}), encoding="utf-8")
    monkeypatch.setattr(judged, "FOLDER", folder)


def test_the_model_of_the_brief_is_the_one_that_the_test_of_the_models_chose(monkeypatch, tmp_path):
    assert publish.chosen_model() == local.model_of(str(judged.result(judged.FOLDER)["chosen"]))
    a_chosen_model(monkeypatch, tmp_path, OTHER_MODEL.key)
    assert publish.chosen_model() == OTHER_MODEL


@pytest.mark.parametrize("key", [None, "a-model-of-nobody"])
def test_without_a_saved_outcome_of_the_test_no_model_is_chosen(monkeypatch, tmp_path, key):
    a_chosen_model(monkeypatch, tmp_path, key)

    assert publish.chosen_model() is None


def test_the_job_writes_the_brief_and_a_few_lines_for_the_page_of_the_run(
    monkeypatch, root, right, capsys
):
    a_chosen_model(monkeypatch, root, MODEL.key)
    monkeypatch.chdir(root)
    monkeypatch.setenv("TEXTS", line_of(Asked(2, (right,), 31)))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(root / "summary.md"))
    monkeypatch.setenv("GITHUB_REPOSITORY", "somebody/a-repository")
    monkeypatch.setenv("GITHUB_REF_NAME", "main")
    monkeypatch.delenv("GITHUB_SERVER_URL", raising=False)

    status = publish.main(["--cycle", "1", "--position", "2", "--real-week", "2027-01-06"])

    assert status == 0
    assert quoted((root / FILE).read_text(encoding="utf-8")) == right
    printed = capsys.readouterr().out
    assert f"Wrote {FILE}, with the paragraph of the model." in printed and right not in printed
    on_the_page = (root / "summary.md").read_text(encoding="utf-8")
    assert on_the_page.startswith("## Weekly brief: the week from 8 Jul 2020\n")
    assert f"[The brief](https://github.com/somebody/a-repository/blob/main/{FILE})" in on_the_page
    assert "The paragraph of the AI model passed the checks and is shown." in on_the_page
    assert right not in on_the_page

    # A second run in the same real week leaves the brief as it is and says so.
    monkeypatch.setenv("TEXTS", "")
    assert publish.main(["--cycle", "1", "--position", "2", "--real-week", "2027-01-06"]) == 0
    assert "is written already" in capsys.readouterr().out
    assert "left it as it is" in (root / "summary.md").read_text(encoding="utf-8")
    assert quoted((root / FILE).read_text(encoding="utf-8")) == right


def test_the_page_of_the_run_says_when_a_brief_shows_its_figures_only():
    done = publish.Published(write.file_of(PLACE), True, False, publish.NOT_READABLE, ())

    text = publish.summary_for_the_run(PLACE, done, {"GITHUB_REPOSITORY": "somebody/a-repository"})

    assert "Round 1 of the replay, week 2 of 13." in text
    assert "The brief shows its figures only: no paragraph of the AI model is shown." in text


@pytest.mark.parametrize(
    "arguments",
    [
        ["--cycle", "1", "--position", "14", "--real-week", "2027-01-06"],
        ["--cycle", "0", "--position", "2", "--real-week", "2027-01-06"],
        ["--cycle", "1", "--position", "2", "--real-week", "2027-01-07"],
    ],
)
def test_the_job_stops_for_a_place_that_the_replay_does_not_have(
    monkeypatch, root, capsys, arguments
):
    monkeypatch.chdir(root)

    assert publish.main(arguments) == 1
    assert capsys.readouterr().out.startswith("Stopped: ")
    assert not (root / "briefs").exists()


def test_the_job_stops_if_the_saved_tables_were_changed(monkeypatch, root, capsys):
    file = root / figures.TABLES["replay_weekly"].folder / "replay_weekly.csv"
    file.write_text(file.read_text(encoding="utf-8").replace("1", "2", 1), encoding="utf-8")
    monkeypatch.chdir(root)

    with pytest.raises(Exception, match="was changed after it was saved"):
        publish.main(["--cycle", "1", "--position", "2", "--real-week", "2027-01-06"])
    assert not (root / "briefs").exists()
