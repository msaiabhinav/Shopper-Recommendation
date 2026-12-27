"""Save the tables that a round printed, from a saved copy of the log of its job.

    uv run python -m experiments.ensembles.collect --log round_1.txt --run 1234 --job 5678

The job of a round prints its five tables into the log of GitHub, each between two marker
lines and with a fingerprint (tables.py). This file reads them out of a saved copy of that
log and writes them as CSV files into a folder below "results", one folder for each round.

It is careful in the ways the product is careful with its own printed tables
(src/retail/reports/collect_answers.py). All five tables have to be in the log, each once.
The fingerprint next to a table has to fit the text that arrived, so a copy that was cut or
changed on the way is refused. And every table has to pass the rules on what may be public
once more before it is written. "source.json" in the folder says which run and job on GitHub
the numbers come from.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from experiments.ensembles import tables
from experiments.ensembles.plan import the_rounds
from retail.reports.answers import AnswersError

RESULTS = Path(__file__).parent / "results"
# The number of a run or a job on GitHub. It is the last part of the address of its page.
A_NUMBER = re.compile(r"[0-9]{1,20}")


def collect(log: str, run: str, job: str, results: Path = RESULTS) -> Path:
    """Save the five tables of the round that the log belongs to. Returns their folder."""
    if not A_NUMBER.fullmatch(run) or not A_NUMBER.fullmatch(job):
        raise AnswersError("The run and the job are numbers, as GitHub shows them.")
    found = tables.tables_in_log(log)
    (about,) = found[tables.RUN]
    number = about[tables.COLUMNS[tables.RUN].index("round_number")]
    the_round = the_rounds().get(number)
    if the_round is None:
        raise AnswersError(f"The log says it is round {number}, and there is no such round.")
    folder = results / the_round.folder
    source = {
        "what": f"Round {number} of the ensemble experiment: {the_round.name.lower()}.",
        "round": number,
        "github_run": run,
        "github_job": job,
    }
    tables.save(folder, found, source)
    return folder


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Save the printed tables of one round.")
    parser.add_argument("--log", type=Path, required=True, help="a saved copy of the job's log")
    parser.add_argument("--run", required=True, help="the number of the run on GitHub")
    parser.add_argument("--job", required=True, help="the number of the job of the round")
    parser.add_argument(
        "--results",
        type=Path,
        default=RESULTS,
        help="the folder that holds one folder for each round",
    )
    args = parser.parse_args(argv)
    try:
        log = args.log.read_text(encoding="utf-8")
        folder = collect(log, args.run, args.job, args.results)
    except AnswersError as problem:
        print(f"Stopped: {problem}")
        return 1
    saved, _ = tables.saved(folder)
    for name, rows in saved.items():
        print(f"{name}: {len(rows)} rows saved")
    print(f"Saved in {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
