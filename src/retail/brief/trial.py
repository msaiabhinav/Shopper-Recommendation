"""The trial of the weekly brief: the model writes the paragraph of every week once.

The weekly run writes one brief in a real week, so it would take a quarter of a year to see
how often the paragraph of the AI model passes its checks. The trial asks for the paragraphs
of all weeks of the replay in one go. It has three commands.

On a machine of GitHub that holds no key, the model writes and the job prints its records:

    python -m retail.brief.trial --positions 1 2 3 --folder "$RUNNER_TEMP/model" --out records.txt

Afterwards the records are taken from the log of that job and saved in the repository:

    python -m retail.brief.trial --log job.log --run 123456 --day 2026-12-30

And the briefs of the trial are written from the saved records:

    python -m retail.brief.trial --write

**The job does not judge.** A record holds what the model wrote for one week: one paragraph,
or two if the checks refused the first. Whether a paragraph is shown is worked out again
from the records, by the checks of words.py, when the briefs are written.

A record holds text of a model. The model was shown the figures of a week, which are public
totals, and never a row of a table. So a record is printed as it is: it is the result of the
trial.

Before the trial, the words that the model is told were tried on a few weeks, in practice
runs. PRACTISED names those weeks. The page of the step counts them apart from the weeks
that the words were never tried on.
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

from retail.ai import local
from retail.assistant import ask as assistant
from retail.assistant import model_test
from retail.brief import figures, summary, weeks, words, write
from retail.brief.summary import Asked

FOLDER = Path("reports/brief_trial")
RECORDS_FILE = "records.txt"
SOURCE_FILE = "source.json"
OUTCOME_FILE = "outcome.json"
WHAT_A_SOURCE_IS = "The trial of the weekly brief: what the model wrote for each week."
WHAT_AN_OUTCOME_IS = "The outcome of the trial of the weekly brief, worked out from the records."

# The places of the replay on which the words that the model is told were tried before the
# trial: a week early in the replay, one in the middle, and the week of the final list.
PRACTISED = (2, 8, 13)

RECORD = model_test.RECORD
END = model_test.END


class TrialError(Exception):
    """The records of the trial cannot be read or used. The text says why."""


def practice_folder(number: int, folder: Path = FOLDER) -> Path:
    return folder / f"practice_{number}"


# ----------------------------------------------------------------------------------------
# The records, as a job prints them
# ----------------------------------------------------------------------------------------


def as_line(asked: Asked) -> str:
    """A record as one line of plain characters."""
    return json.dumps(asdict(asked), ensure_ascii=True, sort_keys=True)


def printed(records: Sequence[Asked]) -> list[str]:
    """The lines that the job prints: every record, and the end with its fingerprint."""
    lines = [as_line(record) for record in records]
    return [RECORD + line for line in lines] + [
        END.format(records=len(lines), fingerprint=model_test.fingerprint(lines))
    ]


def said_first(model_name: str, positions: Sequence[int]) -> str:
    """The line that a job prints in front of its records: which model wrote for which weeks."""
    places = ", ".join(str(place) for place in positions)
    return f"The model: {model_name}. The places of the replay: {places}."


def from_line(line: str) -> Asked:
    """The record that one line holds. The line is read as text from outside."""
    try:
        content = json.loads(line)
        if not isinstance(content, dict) or sorted(content) != sorted(Asked.__annotations__):
            raise TrialError("A record does not have the parts of a record.")
        return summary.from_content(content)
    except summary.SummaryError as problem:
        raise TrialError(f"A record cannot be used: {problem}") from None
    except ValueError:
        raise TrialError("A record is no line of the kind that the job prints.") from None


def from_lines(lines: Sequence[str]) -> list[Asked]:
    """The records of saved lines or of a log. Stops unless every record is there, as printed."""
    found = []
    ends = []
    for line in lines:
        if RECORD in line:
            found.append(line.split(RECORD, 1)[1].strip())
        elif "END OF RECORDS | " in line:
            ends.append(line[line.index("END OF RECORDS | ") :].strip())
    if len(ends) != 1:
        raise TrialError("The end of the records does not stand there exactly once.")
    if ends[0] != END.format(records=len(found), fingerprint=model_test.fingerprint(found)):
        raise TrialError("The records are not the ones that the job printed.")
    records = [from_line(line) for line in found]
    if len({record.position for record in records}) != len(records):
        raise TrialError("There are two records of one week.")
    return records


# ----------------------------------------------------------------------------------------
# Saving the records of a job
# ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Source:
    """Where saved records come from: the run on GitHub, its day, and the model."""

    github_run: str
    day: date
    model: local.LocalModel
    records: tuple[Asked, ...]

    @property
    def place_of(self) -> dict[int, Asked]:
        return {record.position: record for record in self.records}


def save(log: str, run: str, day: date, folder: Path) -> Source:
    """Save the records of the log of one job. The log has to say which model wrote them."""
    if not run.isdigit():
        raise TrialError("The run on GitHub is named by its number.")
    lines = log.splitlines()
    records = from_lines(lines)
    models = [
        model
        for model in local.MODELS
        if any(said_first(model.name, [r.position for r in records]) in line for line in lines)
    ]
    if len(models) != 1:
        raise TrialError("The log does not say which model wrote for which weeks.")
    kept = printed(records)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / RECORDS_FILE).write_text("\n".join(kept) + "\n", encoding="ascii")
    source = {
        "what": WHAT_A_SOURCE_IS,
        "github_run": run,
        "day": day.isoformat(),
        "model": models[0].key,
        "places": [record.position for record in records],
        "records": len(records),
        "fingerprint": model_test.fingerprint([as_line(record) for record in records]),
    }
    (folder / SOURCE_FILE).write_text(json.dumps(source, indent=1) + "\n", encoding="ascii")
    return saved(folder)


def saved(folder: Path) -> Source:
    """The saved records of one job. Stops if a file was changed or is missing."""
    try:
        source = json.loads((folder / SOURCE_FILE).read_text(encoding="ascii"))
        lines = (folder / RECORDS_FILE).read_text(encoding="ascii").splitlines()
    except (OSError, ValueError):
        raise TrialError(f"The folder {folder} holds no saved records.") from None
    records = from_lines(lines)
    try:
        fits = (
            source["what"] == WHAT_A_SOURCE_IS
            and source["records"] == len(records)
            and source["places"] == [record.position for record in records]
            and source["fingerprint"]
            == model_test.fingerprint([as_line(record) for record in records])
            and str(source["github_run"]).isdigit()
        )
        day = date.fromisoformat(str(source["day"]))
        model = local.model_of(str(source["model"]))
    except (KeyError, TypeError, ValueError, local.LocalModelError):
        fits = False
    if not fits:
        raise TrialError(f"The saved records in {folder} do not fit what is said about them.")
    return Source(str(source["github_run"]), day, model, tuple(records))


# ----------------------------------------------------------------------------------------
# The briefs of the trial, and its outcome
# ----------------------------------------------------------------------------------------


def brief_of(asked: Asked, source: Source, tables: figures.Tables) -> write.Brief:
    """The brief of one week of the trial. Every paragraph is checked again here."""
    found = figures.figures_of(asked.position, tables)
    written = words.first_that_passes(asked.texts, found)
    place = weeks.Place(1, asked.position, weeks.real_week(source.day))
    return write.Brief(place, found, written, source.model.name, trial=True)


def briefs_of(source: Source, tables: figures.Tables) -> list[write.Brief]:
    """The briefs of all weeks of the replay. Stops unless the records hold every week once."""
    if sorted(source.place_of) != list(range(1, weeks.POSITIONS + 1)):
        raise TrialError("The records of the trial do not hold every week of the replay once.")
    return [brief_of(source.place_of[place], source, tables) for place in sorted(source.place_of)]


def outcome_of(source: Source, briefs: Sequence[write.Brief]) -> dict[str, object]:
    """What became of each week, for the page of the step: no text of the model is in it."""
    rows = []
    for brief in briefs:
        written = brief.written
        tries = () if written is None else written.tries
        asked = source.place_of[brief.place.position]
        rows.append(
            {
                "position": brief.place.position,
                "week": brief.place.week.isoformat(),
                "tried_before": brief.place.position in PRACTISED,
                "paragraphs": len(tries),
                "shown": brief.paragraph is not None,
                "no_reply": asked.no_reply,
                "found_in_the_first": [
                    kind
                    for kind in words.KINDS
                    if tries and kind in {problem.kind for problem in tries[0].problems}
                ],
                "found_in_the_last": [] if written is None else list(written.kinds),
                "seconds": asked.seconds,
            }
        )
    return {
        "what": WHAT_AN_OUTCOME_IS,
        "github_run": source.github_run,
        "day": source.day.isoformat(),
        "model": source.model.key,
        "weeks": rows,
    }


def write_the_briefs(root: Path = Path()) -> list[Path]:
    """Write the briefs of the trial, the list of all briefs and the outcome of the trial."""
    source = saved(root / FOLDER)
    tables = figures.saved_tables(root)
    briefs = briefs_of(source, tables)
    written = []
    (root / write.TRIAL_FOLDER).mkdir(parents=True, exist_ok=True)
    for brief in briefs:
        file = root / write.file_of(brief.place, trial=True)
        file.write_text(write.as_page(brief, tables), encoding="utf-8")
        written.append(file)
    outcome = root / FOLDER / OUTCOME_FILE
    outcome.write_text(json.dumps(outcome_of(source, briefs), indent=1) + "\n", encoding="ascii")
    (root / write.INDEX).write_text(write.index(root), encoding="utf-8")
    return [*written, outcome, root / write.INDEX]


def outcome(folder: Path = FOLDER) -> dict[str, object]:
    """The saved outcome of the trial."""
    try:
        content = json.loads((folder / OUTCOME_FILE).read_text(encoding="ascii"))
    except (OSError, ValueError):
        raise TrialError(f"The folder {folder} holds no outcome of the trial.") from None
    if not isinstance(content, dict) or content.get("what") != WHAT_AN_OUTCOME_IS:
        raise TrialError("The outcome of the trial is another kind of file.")
    return content


# ----------------------------------------------------------------------------------------
# The commands
# ----------------------------------------------------------------------------------------


def let_the_model_write(positions: Sequence[int], model_key: str | None, folder: Path) -> list[str]:
    """The job on GitHub: the model writes for each week in turn. Returns what is printed."""
    places = summary.positions_of(positions)
    tables = figures.saved_tables()
    model = assistant.model_to_use(model_key)
    with local.start(model, folder) as server:
        ask = assistant.asker_of(local.setting_of(model, server.port))
        records = [summary.asked_for(place, tables, ask) for place in places]
    return [said_first(model.name, places), *printed(records)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The trial of the weekly brief.")
    parser.add_argument("--positions", type=int, nargs="+", help="the places of the replay")
    parser.add_argument(
        "--model",
        help="one of the models of retail.ai.local. Left out: the one that the test chose",
    )
    parser.add_argument("--folder", type=Path, help="where the model is kept")
    parser.add_argument("--out", type=Path, help="where to write the records")
    parser.add_argument("--log", type=Path, help="the log of a job, to save its records")
    parser.add_argument("--run", help="the number of the run on GitHub that the log is from")
    parser.add_argument("--day", type=date.fromisoformat, help="the day on which the job ran")
    parser.add_argument("--practice", type=int, choices=range(1, 10), help="save a practice run")
    parser.add_argument("--write", action="store_true", help="write the briefs of the trial")
    arguments = parser.parse_args(argv)

    try:
        if arguments.positions:
            if arguments.folder is None or arguments.out is None:
                parser.error("--positions needs --folder and --out")
            started = time.monotonic()
            lines = let_the_model_write(arguments.positions, arguments.model, arguments.folder)
            arguments.out.write_text("\n".join(lines[1:]) + "\n", encoding="ascii")
            for line in lines:
                print(line)
            print(f"Done after {(time.monotonic() - started) / 60:.0f} minutes.")
        elif arguments.log is not None:
            if arguments.run is None or arguments.day is None:
                parser.error("--log needs --run and --day")
            folder = FOLDER if arguments.practice is None else practice_folder(arguments.practice)
            source = save(
                arguments.log.read_text(encoding="utf-8", errors="replace"),
                arguments.run,
                arguments.day,
                folder,
            )
            print(f"Saved {len(source.records)} records of {source.model.name} in {folder}.")
        elif arguments.write:
            for file in write_the_briefs():
                print(f"Wrote {file}")
        else:
            parser.error("say what to do: --positions, --log or --write")
    except (TrialError, summary.SummaryError, figures.FiguresError, write.BriefError) as problem:
        print(f"Stopped: {problem}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
