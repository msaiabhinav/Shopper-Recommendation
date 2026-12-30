"""The paragraph of a brief, written by a model on a machine without a key (step 6.2).

No model runs in a test: a stand-in gives paragraphs that were written by hand. The figures
come from the saved result tables.
"""

from __future__ import annotations

import json

import pytest
from brief_bench import TOO_SHORT, WRONG, Clock, Prepared, right_for

from retail.ai import local, setting
from retail.assistant import judged
from retail.brief import figures, summary, weeks, words
from retail.brief.summary import Asked

MODEL = "qwen3-4b"


@pytest.fixture(scope="module")
def saved():
    return figures.saved_tables()


@pytest.fixture(scope="module")
def of_place(saved):
    return {
        position: figures.figures_of(position, saved) for position in range(1, weeks.POSITIONS + 1)
    }


def asked_for(saved, position, *texts):
    """Ask the stand-in. Returns what was kept, what was said and the stand-in itself."""
    said: list[str] = []
    ask = Prepared(*texts)
    asked = summary.asked_for(position, saved, ask, said.append, Clock())
    return asked, said, ask


# ----------------------------------------------------------------------------------------
# Asking the model
# ----------------------------------------------------------------------------------------


@pytest.mark.parametrize("position", [1, 2, 8, 13])
def test_a_paragraph_that_passes_is_asked_for_once(saved, of_place, position):
    right = right_for(of_place[position])

    asked, said, ask = asked_for(saved, position, f"  {right}\n")

    assert asked == Asked(position, (right,), 7, False)
    assert said == [f"Place {position}: paragraph 1 passed the checks."]
    assert ask.calls == [(words.messages_of(of_place[position]), words.TOKENS_TO_WRITE)]


def test_a_refused_paragraph_is_given_back_once_and_both_are_kept(saved, of_place):
    right = right_for(of_place[2])

    asked, said, ask = asked_for(saved, 2, WRONG, right)

    assert asked.texts == (WRONG, right) and not asked.no_reply
    assert said == [
        f"Place 2: paragraph 1 did not pass the checks: {words.NOT_A_FIGURE}; {words.WORDING}.",
        "Place 2: paragraph 2 passed the checks.",
    ]
    # The model is told what the checks found, as words.py has it.
    assert ask.calls[1][0][-2] == {"role": "assistant", "content": WRONG}
    assert ask.calls[1][0][-1]["content"].endswith(words.ONCE_MORE)


def test_two_refused_paragraphs_are_kept_and_there_is_no_third(saved, of_place):
    asked, said, ask = asked_for(saved, 2, WRONG, TOO_SHORT, right_for(of_place[2]))

    assert asked.texts == (WRONG, TOO_SHORT)
    assert len(ask.calls) == words.TRIES == 2
    assert said[1] == f"Place 2: paragraph 2 did not pass the checks: {words.FORM}."


def test_the_log_names_kinds_of_fault_and_shows_no_text_of_the_model(saved):
    word = "Zanzibar"
    _, said, _ = asked_for(saved, 2, f"{WRONG} {word}.", f"{word} {word} {TOO_SHORT}")

    assert len(said) == 2
    for line in said:
        assert word not in line and "31%" not in line and "should" not in line
        assert line.startswith("Place 2: paragraph ")
        # A line ends with kinds of fault, which are fixed words of words.py.
        kinds = line.split("did not pass the checks: ")[1].rstrip(".").split("; ")
        assert set(kinds) <= set(words.KINDS)


def test_a_model_that_sends_nothing_usable_is_recorded_as_no_reply(saved):
    nothing = setting.NoUsableAnswer("The server sent no answer.")

    at_once, said, _ = asked_for(saved, 2, nothing)
    after_one, said_after_one, _ = asked_for(saved, 2, WRONG, nothing)

    assert at_once == Asked(2, (), 7, True)
    assert said == ["Place 2: the model gave no answer that can be used."]
    assert after_one == Asked(2, (WRONG,), 7, True)
    assert said_after_one == ["Place 2: the model gave no answer that can be used."]


def test_a_model_that_cannot_be_reached_stops_the_job(saved):
    with pytest.raises(setting.ModelError):
        asked_for(saved, 2, setting.ModelError("The server is gone."))


def test_what_is_kept_of_a_text_is_what_the_checks_see(saved, of_place):
    """The second machine checks the kept text. So the first has to check the very same."""
    found = of_place[2]
    long = right_for(found) + " " + "and so on " * 400
    assert len(long) > summary.MOST_CHARACTERS

    asked, _, _ = asked_for(saved, 2, f"\n {long}", f" {right_for(found)} ")

    assert asked.texts == (summary.kept(long), right_for(found))
    assert len(asked.texts[0]) <= summary.MOST_CHARACTERS
    for text in asked.texts:
        assert summary.kept(text) == text == words.tidy(text)
    on_the_second_machine = words.first_that_passes(asked.texts, found)
    assert on_the_second_machine == words.write(found, Prepared(*asked.texts))
    assert on_the_second_machine.paragraph == right_for(found)


def test_a_text_is_cut_and_then_tidied_once_more():
    text = " " * 5 + "a" * (summary.MOST_CHARACTERS - 3) + "   b"

    assert summary.kept(text) == "a" * (summary.MOST_CHARACTERS - 3)
    assert summary.kept("  two words \n") == "two words"
    assert summary.kept("") == ""


@pytest.mark.parametrize(
    "parts",
    [
        (0, (), 0),
        (weeks.POSITIONS + 1, (), 0),
        (2, ("a", "b", "c"), 0),
        (2, ("x" * (summary.MOST_CHARACTERS + 1),), 0),
    ],
)
def test_a_record_of_asking_has_to_fit_the_replay_and_the_two_tries(parts):
    with pytest.raises(summary.SummaryError):
        Asked(*parts)


# ----------------------------------------------------------------------------------------
# The file that is handed on
# ----------------------------------------------------------------------------------------

HANDED_ON = [
    Asked(2, ("One paragraph.",), 31),
    Asked(13, (WRONG, "A second one with \u201ccurved\u201d marks \u2013 and a long dash."), 64),
    Asked(1, (), 5, True),
    Asked(8, (WRONG,), 12, True),
]


@pytest.mark.parametrize("asked", HANDED_ON)
def test_what_is_handed_on_comes_back_as_it_was(asked):
    text = summary.as_text(asked, MODEL)

    assert text.isascii() and text.endswith("\n")
    assert len(text) <= summary.MOST_CHARACTERS_OF_THE_FILE
    assert summary.from_text(text) == (asked, MODEL)


def test_the_longest_texts_that_are_kept_still_fit_into_the_file():
    """A character that is not plain takes up to twelve plain characters in the file."""
    for mark in ("x", "\u201c", "\U0001f600"):
        asked = Asked(2, (mark * summary.MOST_CHARACTERS,) * words.TRIES, 9)
        text = summary.as_text(asked, MODEL)

        assert text.isascii() and len(text) <= summary.MOST_CHARACTERS_OF_THE_FILE
        assert summary.from_text(text) == (asked, MODEL)


def content_of(**changed: object) -> dict[str, object]:
    content = json.loads(summary.as_text(Asked(2, ("One paragraph.",), 31), MODEL))
    content.update(changed)
    return content


def without(part: str) -> dict[str, object]:
    content = content_of()
    del content[part]
    return content


BROKEN = [
    "",
    "no file at all",
    "[1, 2]",
    '"a text"',
    json.dumps(content_of(brief_texts=2)),
    json.dumps(content_of(one_more="part")),
    json.dumps(without("seconds")),
    json.dumps(without("no_reply")),
    json.dumps(content_of(model="a-model-of-nobody")),
    json.dumps(content_of(model=7)),
    json.dumps(content_of(position=0)),
    json.dumps(content_of(position=weeks.POSITIONS + 1)),
    json.dumps(content_of(position="2")),
    json.dumps(content_of(position=True)),
    json.dumps(content_of(position=2.0)),
    json.dumps(content_of(texts="One paragraph.")),
    json.dumps(content_of(texts=["a", "b", "c"])),
    json.dumps(content_of(texts=["a", 2])),
    json.dumps(content_of(texts=[["a"]])),
    json.dumps(content_of(texts=["x" * (summary.MOST_CHARACTERS + 1)])),
    json.dumps(content_of(no_reply="no")),
    json.dumps(content_of(no_reply=0)),
    json.dumps(content_of(seconds=-1)),
    json.dumps(content_of(seconds=1.5)),
    json.dumps(content_of(seconds=None)),
    json.dumps(content_of()) + " " * summary.MOST_CHARACTERS_OF_THE_FILE,
    "[" * 100_000,
]


@pytest.mark.parametrize("text", BROKEN)
def test_a_file_of_another_form_is_refused(text):
    with pytest.raises(summary.SummaryError, match="^The texts of the model cannot be read: "):
        summary.from_text(text)


def test_the_reason_for_refusing_a_file_never_repeats_the_file():
    word = "Zanzibar"
    for text in (
        f"{word} {word}",
        json.dumps(content_of(model=word)),
        json.dumps(content_of(texts=[word, 2])),
        json.dumps({word: word}),
    ):
        with pytest.raises(summary.SummaryError) as refused:
            summary.from_text(text)
        assert word not in str(refused.value)


def test_a_file_names_one_of_the_models_of_the_project():
    for model in local.MODELS:
        text = summary.as_text(Asked(2, (), 0, True), model.key)
        assert summary.from_text(text)[1] == model.key
    # The name of a model in words is not its key.
    with pytest.raises(summary.SummaryError):
        summary.from_text(summary.as_text(Asked(2, (), 0, True), local.MODELS[0].name))


def test_places_are_asked_for_once_each_and_in_the_order_given():
    assert summary.positions_of([3, 1, 3, 13]) == (3, 1, 13)
    for place in (0, weeks.POSITIONS + 1, -2):
        with pytest.raises(summary.SummaryError, match="no place"):
            summary.positions_of([2, place])


# ----------------------------------------------------------------------------------------
# The job
# ----------------------------------------------------------------------------------------


class ServerThatIsNone:
    """A stand-in for the program that runs a model. It starts nothing."""

    port = 1

    def __enter__(self):
        return self

    def __exit__(self, *problem):
        return False


def run_the_job(monkeypatch, tmp_path, capsys, arguments, *answers) -> tuple[str, str]:
    """Run the job with a stand-in for the model. Returns the file and what was printed."""
    left = list(answers)
    started = []

    def answer(one, messages, most_tokens):
        return setting.Reply(left.pop(0), 1.5, 900, 30, "stop", {})

    monkeypatch.setattr(
        local, "start", lambda model, folder: started.append(model.key) or ServerThatIsNone()
    )
    monkeypatch.setattr(setting, "ask", answer)
    out = tmp_path / "texts.json"
    status = summary.main([*arguments, "--folder", str(tmp_path), "--out", str(out)])
    assert status == 0
    assert len(started) == 1
    return out.read_text(encoding="ascii"), capsys.readouterr().out


def test_the_job_writes_the_file_and_prints_no_text_of_the_model(
    monkeypatch, tmp_path, capsys, of_place
):
    right = right_for(of_place[5])

    text, printed = run_the_job(
        monkeypatch, tmp_path, capsys, ["--position", "5", "--model", MODEL], WRONG, right
    )

    asked, model = summary.from_text(text)
    assert model == MODEL
    assert asked.position == 5 and asked.texts == (WRONG, right) and not asked.no_reply
    assert "The model wrote 2 times for place 5." in printed
    assert printed.count("it read 900 tokens and wrote 30.") == 2
    assert "Place 5: paragraph 2 passed the checks." in printed
    assert right not in printed and "31%" not in printed and "should act" not in printed


def test_the_job_uses_the_model_that_the_test_chose_if_none_is_named(
    monkeypatch, tmp_path, capsys, of_place
):
    chosen = str(judged.result(judged.FOLDER)["chosen"])

    text, _ = run_the_job(
        monkeypatch, tmp_path, capsys, ["--position", "13"], right_for(of_place[13])
    )

    assert summary.from_text(text)[1] == chosen == local.model_of(chosen).key


def test_the_job_stops_before_the_model_starts_for_a_place_that_is_none(monkeypatch, tmp_path):
    def never(model, folder):
        raise AssertionError("The model was started.")

    monkeypatch.setattr(local, "start", never)
    for place in ("0", str(weeks.POSITIONS + 1)):
        with pytest.raises(summary.SummaryError, match="no place"):
            summary.main(
                ["--position", place, "--folder", str(tmp_path), "--out", str(tmp_path / "t")]
            )
