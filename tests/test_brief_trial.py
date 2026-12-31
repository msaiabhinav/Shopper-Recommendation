"""The trial of the weekly brief on all weeks of the replay (step 6.2).

No model runs in a test: the records of these trials were made up by hand, from paragraphs
that were written by hand. The figures come from the saved result tables.
"""

from __future__ import annotations

import json
from datetime import date

import pytest
from brief_bench import (
    TOO_SHORT,
    WRONG,
    a_copy_of_the_saved_tables,
    right_for,
)

from retail.ai import local, setting
from retail.assistant import model_test
from retail.brief import figures, summary, trial, weeks, words, write
from retail.brief.summary import Asked

PLACES = range(1, weeks.POSITIONS + 1)
MODEL = local.model_of("qwen3-4b")
DAY = date(2026, 12, 31)
RUN = "52899000111"

# What the made-up model did in the made-up trial, by place. Every other place got a
# paragraph that passed at once.
SECOND_TRY = 4
REFUSED_TWICE = 6
NO_REPLY = 9
REFUSED_AND_THEN_NO_REPLY = 11


@pytest.fixture(scope="module")
def saved():
    return figures.saved_tables()


@pytest.fixture(scope="module")
def of_place(saved):
    return {position: figures.figures_of(position, saved) for position in PLACES}


@pytest.fixture(scope="module")
def records(of_place) -> list[Asked]:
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
        "Run uv run python -m retail.brief.trial --positions 1 2 3",
        trial.said_first(model.name, [record.position for record in records]),
        "Place 1: paragraph 1 passed the checks.",
        *trial.printed(records),
        "Done after 9 minutes.",
    ]
    return "\n".join(f"2026-12-31T01:02:03.1234567Z {line}" for line in lines) + "\n"


@pytest.fixture
def root(tmp_path, records):
    """A folder like the repository: the saved tables, and the saved records of a trial."""
    a_copy_of_the_saved_tables(tmp_path)
    trial.save(log_of(records), RUN, DAY, tmp_path / trial.FOLDER)
    return tmp_path


# ----------------------------------------------------------------------------------------
# Records
# ----------------------------------------------------------------------------------------


def test_the_words_were_tried_on_three_weeks_of_the_replay():
    assert trial.PRACTISED == (2, 8, 13)
    assert set(trial.PRACTISED) < set(PLACES)


def test_a_record_is_one_plain_line_and_comes_back_as_it_was(records):
    curved = Asked(3, ("\u201cQuoted\u201d \u2013 with a long dash.",), 7)

    for record in [*records, curved]:
        line = trial.as_line(record)
        assert line.isascii() and "\n" not in line
        assert trial.from_line(line) == record


def test_the_printed_records_end_with_their_number_and_their_fingerprint(records):
    printed = trial.printed(records)
    lines = [trial.as_line(record) for record in records]

    assert printed[:-1] == [trial.RECORD + line for line in lines]
    assert printed[-1] == (
        f"END OF RECORDS | {len(records)} records | fingerprint {model_test.fingerprint(lines)}"
    )
    assert trial.from_lines(printed) == records
    # GitHub puts the time in front of every line of a log.
    assert trial.from_lines(log_of(records).splitlines()) == records


def test_records_that_are_not_the_printed_ones_are_refused(records):
    printed = trial.printed(records)
    changed = [printed[0].replace('"seconds": 21', '"seconds": 22'), *printed[1:]]
    assert changed != printed

    for lines, said in (
        (changed, "not the ones that the job printed"),
        (printed[1:], "not the ones that the job printed"),
        (printed[:-1], "exactly once"),
        ([*printed, printed[-1]], "exactly once"),
        ([], "exactly once"),
    ):
        with pytest.raises(trial.TrialError, match=said):
            trial.from_lines(lines)


def test_two_records_of_one_week_are_refused(records):
    twice = [records[0], records[1], records[0]]

    with pytest.raises(trial.TrialError, match="two records of one week"):
        trial.from_lines(trial.printed(twice))


@pytest.mark.parametrize(
    ("line", "said"),
    [
        ("not a record", "no line of the kind"),
        ("[1, 2]", "parts of a record"),
        (json.dumps({"position": 2, "texts": [], "seconds": 1}), "parts of a record"),
        (
            json.dumps({"position": 2, "texts": [], "seconds": 1, "no_reply": False, "more": 1}),
            "parts of a record",
        ),
        (
            json.dumps({"position": 99, "texts": [], "seconds": 1, "no_reply": False}),
            "cannot be used",
        ),
        (
            json.dumps({"position": 2, "texts": ["a", "b", "c"], "seconds": 1, "no_reply": False}),
            "cannot be used",
        ),
        (
            json.dumps({"position": 2, "texts": [], "seconds": 1, "no_reply": "no"}),
            "cannot be used",
        ),
    ],
)
def test_a_line_that_is_no_record_is_refused(line, said):
    with pytest.raises(trial.TrialError, match=said):
        trial.from_line(line)
    # Such a line is refused even if the end of the records fits it.
    end = trial.END.format(records=1, fingerprint=model_test.fingerprint([line]))
    with pytest.raises(trial.TrialError, match=said):
        trial.from_lines([trial.RECORD + line, end])


# ----------------------------------------------------------------------------------------
# Saving the records of a job
# ----------------------------------------------------------------------------------------


def test_the_records_of_a_log_are_saved_with_where_they_come_from(tmp_path, records):
    folder = tmp_path / "kept"

    source = trial.save(log_of(records), RUN, DAY, folder)

    assert source == trial.Source(RUN, DAY, MODEL, tuple(records))
    assert source == trial.saved(folder)
    assert sorted(file.name for file in folder.iterdir()) == ["records.txt", "source.json"]
    kept = (folder / trial.RECORDS_FILE).read_text(encoding="ascii").splitlines()
    assert kept == trial.printed(records)
    about = json.loads((folder / trial.SOURCE_FILE).read_text(encoding="ascii"))
    assert about == {
        "what": trial.WHAT_A_SOURCE_IS,
        "github_run": RUN,
        "day": "2026-12-31",
        "model": MODEL.key,
        "places": list(PLACES),
        "records": len(records),
        "fingerprint": kept[-1].rsplit(" ", 1)[1],
    }


def test_a_log_has_to_say_which_model_wrote_for_which_weeks(tmp_path, records):
    log = log_of(records)
    first = trial.said_first(MODEL.name, list(PLACES))
    of_other_places = log.replace(first, trial.said_first(MODEL.name, [1, 2]))
    of_nobody = log.replace(first, trial.said_first("A model of nobody", list(PLACES)))
    of_two = log + trial.said_first(local.model_of("granite-4.2-3b").name, list(PLACES)) + "\n"

    for broken in (of_other_places, of_nobody, of_two):
        with pytest.raises(trial.TrialError, match="does not say which model"):
            trial.save(broken, RUN, DAY, tmp_path / "kept")
    with pytest.raises(trial.TrialError, match="named by its number"):
        trial.save(log, "the latest", DAY, tmp_path / "kept")
    assert not (tmp_path / "kept").exists()


def test_saved_records_that_were_changed_are_refused(tmp_path, records):
    folder = tmp_path / "kept"
    trial.save(log_of(records), RUN, DAY, folder)
    records_file, source_file = folder / trial.RECORDS_FILE, folder / trial.SOURCE_FILE
    good_records = records_file.read_text(encoding="ascii")
    good_source = json.loads(source_file.read_text(encoding="ascii"))

    changed = good_records.replace('"seconds": 21', '"seconds": 22')
    assert changed != good_records
    records_file.write_text(changed, encoding="ascii")
    with pytest.raises(trial.TrialError, match="not the ones that the job printed"):
        trial.saved(folder)
    records_file.write_text(good_records, encoding="ascii")

    for part, value in (
        ("what", "Something else."),
        ("github_run", "the latest"),
        ("day", "yesterday"),
        ("model", "a-model-of-nobody"),
        ("places", [1, 2]),
        ("records", 12),
        ("fingerprint", "0" * 16),
    ):
        source_file.write_text(json.dumps({**good_source, part: value}), encoding="ascii")
        with pytest.raises(trial.TrialError, match="do not fit what is said about them"):
            trial.saved(folder)
    source_file.write_text(json.dumps(good_source), encoding="ascii")
    assert trial.saved(folder).records == tuple(records)

    source_file.unlink()
    with pytest.raises(trial.TrialError, match="holds no saved records"):
        trial.saved(folder)
    with pytest.raises(trial.TrialError, match="holds no saved records"):
        trial.saved(tmp_path / "nowhere")


def test_a_practice_run_is_kept_in_a_folder_of_its_own(tmp_path):
    assert trial.practice_folder(3) == trial.FOLDER / "practice_3"
    assert trial.practice_folder(1, tmp_path) == tmp_path / "practice_1"


# ----------------------------------------------------------------------------------------
# The briefs of the trial, and its outcome
# ----------------------------------------------------------------------------------------


def test_the_briefs_of_the_trial_are_written_from_the_saved_records(root, of_place):
    written = trial.write_the_briefs(root)

    weeks_of_the_replay = weeks.replay_weeks()
    briefs = [root / "briefs" / "trial" / f"week-from-{week}.md" for week in weeks_of_the_replay]
    assert written == [
        *briefs,
        root / "reports" / "brief_trial" / "outcome.json",
        root / "briefs" / "README.md",
    ]
    for place, file in zip(PLACES, briefs, strict=True):
        page = file.read_text(encoding="utf-8")
        note = write.note_in(page)
        assert note["trial"] is True and note["position"] == place and note["cycle"] == 1
        # The real week of the trial is the week of the day on which its job ran.
        assert note["real_week"] == "2026-12-30"
        assert note["model"] == MODEL.name
        shown = place not in (REFUSED_TWICE, NO_REPLY, REFUSED_AND_THEN_NO_REPLY)
        assert note["paragraph"] == (write.BY_THE_MODEL if shown else write.NUMBERS_ONLY)
        quoted = " ".join(line[2:] for line in page.splitlines() if line.startswith("> "))
        assert quoted == (right_for(of_place[place]) if shown else "")
        # A text that the checks refused is never on a brief.
        assert "31%" not in page and "should act" not in page and TOO_SHORT not in page
        assert "This brief comes from the trial" in " ".join(page.split())


def test_the_outcome_says_what_became_of_each_week_and_holds_no_text_of_the_model(root):
    trial.write_the_briefs(root)

    outcome = trial.outcome(root / trial.FOLDER)
    rows = {row["position"]: row for row in outcome["weeks"]}
    assert {part: outcome[part] for part in ("what", "github_run", "day", "model")} == {
        "what": trial.WHAT_AN_OUTCOME_IS,
        "github_run": RUN,
        "day": "2026-12-31",
        "model": MODEL.key,
    }
    assert sorted(rows) == list(PLACES)
    for place, row in rows.items():
        assert row["week"] == weeks.replay_weeks()[place - 1].isoformat()
        assert row["tried_before"] is (place in trial.PRACTISED)
    at_once = {
        "paragraphs": 1,
        "shown": True,
        "no_reply": False,
        "found_in_the_first": [],
        "found_in_the_last": [],
    }
    assert {key: rows[1][key] for key in at_once} == at_once
    assert rows[1]["seconds"] == 21
    assert {key: rows[SECOND_TRY][key] for key in at_once} == {
        **at_once,
        "paragraphs": 2,
        "found_in_the_first": [words.NOT_A_FIGURE, words.WORDING],
    }
    assert {key: rows[REFUSED_TWICE][key] for key in at_once} == {
        "paragraphs": 2,
        "shown": False,
        "no_reply": False,
        "found_in_the_first": [words.NOT_A_FIGURE, words.WORDING],
        "found_in_the_last": [words.FORM],
    }
    assert {key: rows[NO_REPLY][key] for key in at_once} == {
        **at_once,
        "paragraphs": 0,
        "shown": False,
        "no_reply": True,
    }
    assert {key: rows[REFUSED_AND_THEN_NO_REPLY][key] for key in at_once} == {
        "paragraphs": 1,
        "shown": False,
        "no_reply": True,
        "found_in_the_first": [words.NOT_A_FIGURE, words.WORDING],
        "found_in_the_last": [words.NOT_A_FIGURE, words.WORDING],
    }
    text = (root / trial.FOLDER / trial.OUTCOME_FILE).read_text(encoding="ascii")
    assert "31%" not in text and "should" not in text and "customers have a score" not in text


def test_the_list_of_all_briefs_names_the_briefs_of_the_trial(root):
    trial.write_the_briefs(root)

    index = (root / write.INDEX).read_text(encoding="utf-8")
    for week in weeks.replay_weeks():
        assert f"(trial/week-from-{week}.md)" in index
    assert index == write.index(root)


def test_writing_the_briefs_again_changes_nothing(root):
    first = {file: file.read_bytes() for file in trial.write_the_briefs(root)}

    assert {file: file.read_bytes() for file in trial.write_the_briefs(root)} == first


def test_a_paragraph_is_judged_by_the_checks_and_not_by_what_a_record_says(
    tmp_path, records, of_place
):
    """A record is text from outside. A paragraph of another week does not pass for this one,
    and a second paragraph is not looked at if the first one passes."""
    a_copy_of_the_saved_tables(tmp_path)
    changed = list(records)
    changed[2] = Asked(3, (right_for(of_place[1]),), 5)
    changed[4] = Asked(5, (right_for(of_place[5]), WRONG), 5)
    trial.save(log_of(changed), RUN, DAY, tmp_path / trial.FOLDER)

    trial.write_the_briefs(tmp_path)

    rows = {row["position"]: row for row in trial.outcome(tmp_path / trial.FOLDER)["weeks"]}
    assert rows[3]["shown"] is False and rows[3]["paragraphs"] == 1
    assert rows[5]["shown"] is True and rows[5]["paragraphs"] == 1


def test_the_trial_needs_every_week_of_the_replay_once(tmp_path, records, saved):
    a_copy_of_the_saved_tables(tmp_path)
    source = trial.save(log_of(records[:-1]), RUN, DAY, tmp_path / trial.FOLDER)

    with pytest.raises(trial.TrialError, match="every week of the replay once"):
        trial.briefs_of(source, saved)
    with pytest.raises(trial.TrialError, match="every week of the replay once"):
        trial.write_the_briefs(tmp_path)
    assert not (tmp_path / "briefs").exists()


def test_an_outcome_that_is_missing_or_of_another_kind_is_refused(tmp_path):
    with pytest.raises(trial.TrialError, match="holds no outcome"):
        trial.outcome(tmp_path)
    (tmp_path / trial.OUTCOME_FILE).write_text('{"what": "Something else."}', encoding="ascii")
    with pytest.raises(trial.TrialError, match="another kind of file"):
        trial.outcome(tmp_path)


# ----------------------------------------------------------------------------------------
# The commands
# ----------------------------------------------------------------------------------------


class ServerThatIsNone:
    """A stand-in for the program that runs a model. It starts nothing."""

    port = 1

    def __enter__(self):
        return self

    def __exit__(self, *problem):
        return False


def test_the_job_prints_its_records_and_they_can_be_saved_from_its_log(
    monkeypatch, tmp_path, capsys, of_place
):
    answers = [WRONG, right_for(of_place[2]), right_for(of_place[8]), WRONG, TOO_SHORT]
    started = []
    monkeypatch.setattr(
        local, "start", lambda model, folder: started.append(model.key) or ServerThatIsNone()
    )
    monkeypatch.setattr(
        setting,
        "ask",
        lambda one, messages, most: setting.Reply(answers.pop(0), 2.5, 800, 40, "stop", {}),
    )
    out = tmp_path / "records.txt"

    status = trial.main(
        [
            "--positions",
            "2",
            "8",
            "13",
            "--model",
            MODEL.key,
            "--folder",
            str(tmp_path),
            "--out",
            str(out),
        ]
    )

    printed = capsys.readouterr().out
    assert status == 0 and started == [MODEL.key]
    assert trial.said_first(MODEL.name, [2, 8, 13]) in printed.splitlines()
    wrote = trial.from_lines(printed.splitlines())
    assert [record.position for record in wrote] == [2, 8, 13]
    assert [len(record.texts) for record in wrote] == [2, 1, 2]
    assert trial.from_lines(out.read_text(encoding="ascii").splitlines()) == wrote

    # The second command saves the records of that log as a practice run.
    log = tmp_path / "job.log"
    log.write_text(
        "".join(f"2026-12-31T01:02:03.1Z {line}\n" for line in printed.splitlines()),
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    status = trial.main(["--log", str(log), "--run", RUN, "--day", "2026-12-31", "--practice", "1"])
    assert status == 0
    assert "Saved 3 records" in capsys.readouterr().out
    kept = trial.saved(trial.practice_folder(1, tmp_path / trial.FOLDER))
    assert kept == trial.Source(RUN, DAY, MODEL, tuple(wrote))


def test_the_third_command_writes_the_briefs_where_it_stands(monkeypatch, root, capsys):
    monkeypatch.chdir(root)

    assert trial.main(["--write"]) == 0

    printed = capsys.readouterr().out
    assert printed.count("Wrote ") == weeks.POSITIONS + 2
    assert (root / write.INDEX).exists()


def test_a_command_that_cannot_be_carried_out_says_why_and_fails(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    log = tmp_path / "job.log"
    log.write_text("Nothing of use.\n", encoding="utf-8")

    assert trial.main(["--log", str(log), "--run", RUN, "--day", "2026-12-31"]) == 1
    assert trial.main(["--write"]) == 1
    printed = capsys.readouterr().out
    assert printed.count("Stopped: ") == 2
    assert not (tmp_path / "briefs").exists() and not (tmp_path / "reports").exists()


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["--positions", "2"],
        ["--positions", "2", "--folder", "somewhere"],
        ["--log", "job.log"],
        ["--log", "job.log", "--run", "1"],
        ["--log", "job.log", "--run", "1", "--day", "soon"],
        ["--log", "job.log", "--run", "1", "--day", "2026-12-31", "--practice", "0"],
    ],
)
def test_a_command_that_lacks_a_part_is_not_started(arguments):
    with pytest.raises(SystemExit):
        trial.main(arguments)


def test_the_job_stops_for_a_place_that_the_replay_does_not_have(monkeypatch, tmp_path, capsys):
    def never(model, folder):
        raise AssertionError("The model was started.")

    monkeypatch.setattr(local, "start", never)

    status = trial.main(
        ["--positions", "2", "14", "--folder", str(tmp_path), "--out", str(tmp_path / "r")]
    )

    assert status == 1
    assert "Stopped: The replay has no place 14." in capsys.readouterr().out
    assert summary.positions_of([2, 13]) == (2, 13)
