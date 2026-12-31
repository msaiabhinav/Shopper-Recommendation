"""The second half of an answer: BigQuery answers a query that passed every check.

This half holds the key for BigQuery, and no AI model runs here. It takes the draft of
the first half (ask.py) as text from outside and trusts nothing in it:

1. The draft is read part by part, and the query goes through the safety checks again
   (guard.py), on this machine.
2. BigQuery is asked what the query would do, without running it: a trial that reads
   nothing and costs nothing. It has to be a SELECT, it may read only the result tables
   that the checks found, in the dataset `reporting`, and no more than a set amount of
   data.
3. Only then the query runs, with the same limit on what it may read.
4. The answer is shown by the rules of answer.py: small counts of people are hidden,
   text has to be a label of the tables, and the cautions of the tables stand under it.

    python -m retail.assistant.run_query --draft draft.json

The answer goes to the summary of the run on GitHub and into the log. Both are public,
like the result tables that the answer comes from.
"""

from __future__ import annotations

import argparse
import os
from collections.abc import Mapping
from pathlib import Path

from google.api_core.exceptions import GoogleAPICallError
from google.cloud import bigquery

from retail.ai import local
from retail.assistant import answer, ask, bench, guard, judged, tables
from retail.ingest.load_raw import LOCATION, without_quoted_text

# The most that one query may read in BigQuery. The result tables are tiny: BigQuery
# counts ten megabytes for each table that a query reads, however small the table is.
MOST_BYTES = 100 * 1024**2

WHAT_THE_ASSISTANT_IS = (
    "The assistant answers from 71 small tables of totals. It does not answer a question "
    "about a single customer, it changes nothing, and it never says how large a discount "
    "should be."
)


# What an answer says about the model that wrote its query. The page of the test is
# docs/ask_the_data.md.
NOT_TESTED = "The model that wrote the query has not been through the test of the models."
NOT_THE_CHOSEN_ONE = (
    "The model that wrote the query is not the one that the test of the models chose."
)
READ_THE_QUERY = "Read the query before you rely on the answer."


class RunError(Exception):
    """BigQuery was not asked, or its answer cannot be used. The text says why."""


def checked_once_more(draft: ask.Draft, listed: Mapping[str, tables.Table]) -> guard.Checked:
    """The query of a draft, through the safety checks again."""
    try:
        checked = guard.check(draft.sql, listed)
    except guard.Refused as refused:
        raise RunError(f"The query of the draft did not pass the checks here: {refused}") from None
    if checked.sql != draft.sql:
        raise RunError("The query of the draft is not written as the checks write it.")
    return checked


def said_by_bigquery(problem: GoogleAPICallError, client) -> RunError:
    """An error of BigQuery in words for a public log.

    BigQuery's own words can quote a part of the query and name the project in Google
    Cloud. Neither belongs into a public log, so both are taken out.
    """
    said = without_quoted_text(str(problem.message)).replace(str(client.project), "(the project)")
    return RunError("BigQuery says: " + ask.plain_text(said, 300))


def trial(client, checked: guard.Checked) -> int:
    """Ask BigQuery what the query would do, without running it. Returns the bytes it reads."""
    try:
        job = client.query(
            checked.sql, job_config=bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
        )
    except GoogleAPICallError as problem:
        raise said_by_bigquery(problem, client) from None
    if job.statement_type != "SELECT":
        raise RunError("BigQuery does not read the query as a SELECT statement.")
    read = set()
    for table in job.referenced_tables or []:
        if table.project != client.project or table.dataset_id != tables.SCHEMA:
            raise RunError("BigQuery says that the query reads outside the result tables.")
        read.add(table.table_id)
    if read != set(checked.tables):
        raise RunError("BigQuery says that the query reads other tables than the checks found.")
    would_read = int(job.total_bytes_processed or 0)
    if would_read > MOST_BYTES:
        raise RunError(
            f"The query would read {would_read / 1024**2:,.0f} MiB, and the limit is "
            f"{MOST_BYTES / 1024**2:,.0f} MiB."
        )
    return would_read


def answer_of(client, checked: guard.Checked) -> tuple[list[str], list[tuple], int]:
    """BigQuery's answer to a query that passed the trial, and the bytes that it counts.

    BigQuery counts more than a small table holds: at least ten megabytes for each table
    that a query reads. What it counts is what the free allowance of a month goes by.
    """
    try:
        job = client.query(
            checked.sql,
            job_config=bigquery.QueryJobConfig(
                maximum_bytes_billed=MOST_BYTES, use_legacy_sql=False
            ),
        )
        result = job.result(max_results=bench.MOST_ROWS_READ + 1)
        names = [field.name for field in result.schema]
        rows = [tuple(bench.plain(value) for value in row.values()) for row in result]
    except GoogleAPICallError as problem:
        raise said_by_bigquery(problem, client) from None
    if len(rows) > bench.MOST_ROWS_READ:
        raise RunError(f"The answer has more than {bench.MOST_ROWS_READ:,} rows.")
    if len(names) != len(checked.counts_people):
        raise RunError("The answer does not have the columns that the checks expected.")
    return names, rows, int(job.total_bytes_billed or 0)


def in_a_fence(text: str, kind: str) -> str:
    """A text in a code fence, where Markdown reads none of its marks."""
    return f"```{kind}\n" + text.replace("`", "'") + "\n```"


def name_of_the_model(model: str) -> str:
    """The name of the model as it may be shown: one of the known names, or no name."""
    known = {one.name for one in local.MODELS}
    return model if model in known else "its name is not known here"


def about_the_model(model: str, outcome: Mapping[str, object] | None) -> str:
    """How far the model that wrote the query can be trusted: what its test found.

    Every answer says it, whether the assistant passed its test or not. `outcome` is the
    saved outcome of the test of the models, or None if there is none. `model` comes from
    the draft, so it is only compared here and never shown.
    """
    if outcome is None:
        return f"{NOT_TESTED} {READ_THE_QUERY}"
    try:
        chosen = local.model_of(str(outcome["chosen"])).name
        right, asked = int(str(outcome["right"])), int(str(outcome["questions"]))
        verdict = str(outcome["verdict"])
    except (KeyError, ValueError, TypeError, local.LocalModelError):
        return f"{NOT_TESTED} {READ_THE_QUERY}"
    if model != chosen:
        return f"{NOT_THE_CHOSEN_ONE} {READ_THE_QUERY}"
    return (
        f"The model that wrote the query was tested on questions with known answers: {right} "
        f"of its {asked} answers to the judging questions were right. {verdict}. "
        f"{READ_THE_QUERY}"
    )


def report(
    draft: ask.Draft,
    model: str,
    shown: answer.Answer | None,
    said: list[str],
    problem: str = "",
) -> str:
    """The whole answer as Markdown: the question, the table, the query and the cautions.

    Whatever comes from the draft stands in a code fence, where Markdown reads none of its
    marks: the question, the query and a reason. The name of the model is shown only if
    it is the name of a model that this project knows.
    """
    parts = ["## Ask the data", "**The question**", in_a_fence(draft.question, "text")]
    if shown is None:
        parts += [
            "**There is no answer.** The reason:",
            in_a_fence(problem or draft.refusal, "text"),
            WHAT_THE_ASSISTANT_IS,
        ]
    else:
        parts += [
            "**The answer**, from BigQuery",
            answer.as_markdown(shown),
            "**The query.** An AI model wrote it, and code checked it before it ran. "
            f"The model: {name_of_the_model(model)}.",
            in_a_fence(draft.sql, "sql"),
            "**What to keep in mind**",
            "\n".join(f"- {sentence}" for sentence in said),
        ]
    return "\n\n".join(parts) + "\n"


def answered(
    draft: ask.Draft,
    model: str,
    client,
    listed: Mapping[str, tables.Table],
    outcome: Mapping[str, object] | None = None,
) -> str:
    """The report for a draft. BigQuery is asked only if the draft holds a query.

    `outcome` is the saved outcome of the test of the models, if there is one.
    """
    if not draft.sql:
        return report(draft, model, None, [])
    try:
        checked = checked_once_more(draft, listed)
        trial(client, checked)
        names, rows, counted = answer_of(client, checked)
    except (RunError, bench.BenchError) as problem:
        return report(draft, model, None, [], str(problem))
    print(
        f"BigQuery counts {counted / 1024**2:,.0f} MiB for this answer. It counts at least "
        "10 MiB for each table that a query reads."
    )
    shown = answer.shown(names, rows, checked, listed)
    said = [about_the_model(model, outcome), *answer.cautions(checked, listed)]
    return report(draft, model, shown, said)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Let BigQuery answer a checked query.")
    parser.add_argument("--draft", type=Path, required=True, help="the draft of the first half")
    arguments = parser.parse_args(argv)

    draft, model = ask.from_text(arguments.draft.read_text(encoding="utf-8"))
    listed = tables.load()
    client = bigquery.Client(location=LOCATION) if draft.sql else None
    try:
        outcome = judged.result(judged.FOLDER)
    except judged.JudgedError:
        outcome = None
    text = answered(draft, model, client, listed, outcome)
    print(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as file:
            file.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
