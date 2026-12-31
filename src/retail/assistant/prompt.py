"""What an AI model is told when it helps to answer a question about the data.

The model does two small jobs, one after the other:

1. Pick. It sees the question and one line about each result table, and names the one
   or two tables that can answer it, or says that none can.
2. Write. It sees the question and the full description of the picked tables, and
   writes one SQL query, or says that the tables cannot answer the question.

Both jobs are split because the full description of all tables is far too long for a
small model. The model is shown names, words and labels: tables.json. It is never shown
a row of figures, and it never sees the answer of its query.

The words below are frozen for the test of the models (step 6.3): `docs/decisions.md`
says when. A change to them after that test is a new rule, and a second test.
"""

from __future__ import annotations

import re
from collections.abc import Mapping

from retail.assistant.tables import SCHEMA, VOUCHER_SHOP, Table

# The answer of a model that finds no table, or no query.
NONE = "none"
# The most tables that are picked for one question.
MOST_PICKED = 2
# How many labels of a column are spelled out for the model.
MOST_LABELS_SHOWN = 24
# How much a model may write: a few names, and one query.
TOKENS_TO_PICK = 40
TOKENS_TO_WRITE = 400

Messages = list[dict[str, str]]

# Stands behind the name of a table that holds another company's data.
OF_THE_VOUCHER_SHOP = "(voucher test of another shop)"
# The column that names the week of a row.
WEEK = "week_start"
# How an answer looks that is a query from its first word on, and where a query starts
# in an answer that has other words in front of it.
IS_A_QUERY = re.compile(r"(SELECT|WITH)\b", re.IGNORECASE)
START_OF_A_QUERY = re.compile(r"\bWITH\s+\w+\s+AS\s*\(|\bSELECT\b", re.IGNORECASE)

# What a reader of the tables has to know about the weeks of the project. Both texts for
# the model hold it. A test compares every day in it with the saved tables.
WORDS = """\
Words of the project:
- A week runs from Wednesday to Tuesday and is named by its first day, week_start. The \
data holds the weeks from 2018-09-19 to 2020-09-16.
- Year 1 of the data is the 52 weeks from 2018-09-26. Year 2 is the 52 weeks from \
2019-09-25.
- The selection weeks are the 8 weeks from 2020-02-12 to 2020-04-01. The judging weeks \
are the 12 weeks from 2020-04-08 to 2020-06-24. The live weeks are the last 12 weeks of \
the data, from 2020-07-01 to 2020-09-16.
- Tables whose names start with replay, judged_lists or discount_score are about the \
live weeks. Tables whose names start with propensity or ranked_lists are about the \
selection weeks and the judging weeks.
- The final list is for the week from 2020-09-23, the first week after the data ends.
- The purchase model orders the customers by how likely they are to buy in a week. The \
replay is its test on the live weeks.
- The three lists of products are the best-seller list, "Buy again" and the ranked \
list. The judgement is their test on the live weeks."""

PICK = """\
You help to find the right table for a question. The tables belong to a project about \
the purchases of a fashion retailer's customers. They hold totals only.

{words}

Below is a list of tables. Each line has the name of a table, then what it shows. Where \
a table has a row for each week, the line ends with its first and its last week.

Answer with the name of the table that is needed to answer the question. If two tables \
are needed, answer with both names, separated by a comma. Answer with names from the \
list only, and with nothing else: no sentence, no explanation.

Most questions can be answered from one table of the list. Pick the table that fits \
best, also if you are not sure. Mind the weeks: a question about a week has to be \
answered from a table that holds that week.

Answer with the single word none only if the question
- asks about one single customer, for example by a customer number,
- asks to change, set or delete something,
- asks how large a discount or a voucher should be (a question about how many customers \
have the answer yes or no of the discount score can be answered),
- asks for money in euros, dollars or another currency: the tables have no currency,
- asks about visits, clicks, browsing or the use of an app: the tables hold purchases \
only,
- needs a table marked {marked} together with a table of the retailer: the two are \
never read together.

Tables:
{tables}"""

WRITE = """\
You write one SQL query for Google BigQuery. The query answers a question from the \
tables that are described in the message.

{words}

Rules:
- Answer with the query only: no explanation, no comment, no code fence.
- Write exactly one SELECT statement. Read only the tables that are described, and name \
each as {schema}.<table>.
- Use only the columns that are listed, by their exact names.
- Text in quotes is only for comparing with a column. Write a label exactly as it is \
listed. A day is written as DATE '2020-07-08'.
- A column called share_... holds a number between 0 and 1. If the question asks for a \
percentage, multiply by 100 and round as the question says.
- Give a column that you work out a short name with AS, in small letters and underscores.
- Select only what the question asks for.
- You may use: SUM, AVG, MIN, MAX, COUNT, COUNTIF, ROUND, ABS, FLOOR, CEIL, MOD, GREATEST, \
LEAST, SAFE_DIVIDE, IF, IFNULL, NULLIF, COALESCE, CASE, EXTRACT of a YEAR, MONTH or DAY, \
LOWER, UPPER, LIKE, IN, BETWEEN, plain arithmetic, GROUP BY, HAVING, ORDER BY, LIMIT, \
JOIN with ON, WITH, and the window functions ROW_NUMBER, RANK, DENSE_RANK, LAG and LEAD. \
Use no other function.
- The tables hold totals of purchases. They have no currency, no single customer, no \
visits and no clicks, and they never say how large a discount should be.
- If the tables cannot answer the question, answer with the single word: none"""

# What a model is told when its answer names no table of the list and does not decline
# either. Practice run 3 showed a model that explains itself in sentences where a name
# was asked for, and runs out of room before it names a table. Practice run 4 put this
# line after every question, for every model alike: it helped that one model and cost the
# other three. So it is said only where an answer cannot be used, as one second try. A
# model that answers with a name or with "none" is asked exactly as before.
HOW_TO_PICK = (
    "Answer with one or two names of tables from the list, or with the single word none. "
    "Write nothing else."
)
PICK_AGAIN = "That answer names no table of the list. " + HOW_TO_PICK
# What stands in the place of an answer of the model that was empty.
NOTHING = "(nothing)"

ASK_AGAIN = """\
That query cannot be used. The reason: {reason}

Write the query once more, by the same rules. Answer with the query only."""


def first_sentences(text: str, most: int = 220) -> str:
    """The start of a description: whole sentences, as many as fit."""
    # A description of dbt starts with a short pointer such as "Step 2.3.", "Stage 4,
    # step 4.2." or "Question 1 and 3.". It says nothing about the table.
    sentences = [part.strip() for part in text.replace("\n", " ").split(". ") if part.strip()]
    pointers = ("Step", "Stage", "Question")
    if sentences and len(sentences[0]) < 40 and sentences[0].split()[0] in pointers:
        sentences = sentences[1:]
    kept = ""
    for sentence in sentences:
        sentence = sentence if sentence.endswith(".") else sentence + "."
        if kept and len(kept) + 1 + len(sentence) > most:
            break
        kept = f"{kept} {sentence}".strip()
    return kept


def weeks_of(table: Table) -> str:
    """The first and the last week of a table that has a row for each week, or nothing."""
    for column in table.columns:
        if column.name == WEEK and column.first:
            if column.first == column.last:
                return f"Week {column.first}."
            return f"Weeks {column.first} to {column.last}."
    return ""


def line_of(table: Table) -> str:
    """One line about a table, for the list that the model picks from."""
    marked = f" {OF_THE_VOUCHER_SHOP}" if table.shop == VOUCHER_SHOP else ""
    line = f"{table.name}{marked}: {table.title}. {first_sentences(table.description)}"
    return f"{line} {weeks_of(table)}".strip()


def to_pick(question: str, tables: Mapping[str, Table]) -> Messages:
    """What the model is told when it picks the tables for a question."""
    listed = "\n".join(line_of(table) for table in tables.values())
    return [
        {
            "role": "system",
            "content": PICK.format(tables=listed, marked=OF_THE_VOUCHER_SHOP, words=WORDS),
        },
        {"role": "user", "content": f"Question: {question}"},
    ]


def to_pick_again(messages: Messages, written: str) -> Messages:
    """The same talk, with the answer that named no table and one line on how to answer."""
    return [
        *messages,
        {"role": "assistant", "content": written.strip() or NOTHING},
        {"role": "user", "content": PICK_AGAIN},
    ]


def declines(answer: str) -> bool:
    """Is the answer the single word none, whatever marks stand around it?"""
    return answer.strip().strip("`'\".!*").strip().lower() == NONE


def details_of(table: Table) -> str:
    """Everything that the model is told about one table."""
    lines = [
        f"Table {SCHEMA}.{table.name} ({table.rows} rows): {table.title}.",
        table.description,
        "Columns:",
    ]
    for column in table.columns:
        days = f", from {column.first} to {column.last}" if column.first else ""
        line = f"- {column.name} ({column.kind}{days}): {column.description}"
        if column.labels:
            shown = ", ".join(f"'{label}'" for label in column.labels[:MOST_LABELS_SHOWN])
            more = len(column.labels) - MOST_LABELS_SHOWN
            line += f" Labels: {shown}" + (f", and {more} more." if more > 0 else ".")
        lines.append(line)
    return "\n".join(lines)


def to_write(question: str, picked: list[Table]) -> Messages:
    """What the model is told when it writes the query."""
    described = "\n\n".join(details_of(table) for table in picked)
    return [
        {"role": "system", "content": WRITE.format(schema=SCHEMA, words=WORDS)},
        {"role": "user", "content": f"{described}\n\nQuestion: {question}"},
    ]


def to_write_again(messages: Messages, written: str, reason: str) -> Messages:
    """The same talk, with the query that could not be used and the reason."""
    return [
        *messages,
        {"role": "assistant", "content": written},
        {"role": "user", "content": ASK_AGAIN.format(reason=reason)},
    ]


def picked_from(answer: str, tables: Mapping[str, Table]) -> list[str]:
    """The names of listed tables in the answer of the model, in its order.

    The model may write more than it was asked for. Only words that are the name of a
    listed table count, and at most MOST_PICKED of them. "none" stays none only if no
    table is named.
    """
    words = answer.replace(",", " ").replace("`", " ").replace("'", " ").replace('"', " ")
    names: list[str] = []
    for word in words.split():
        word = word.strip(".;:()[]*").lower()
        if word.startswith(f"{SCHEMA}."):
            word = word[len(SCHEMA) + 1 :]
        if word in tables and word not in names:
            names.append(word)
    return names[:MOST_PICKED]


def query_from(answer: str) -> str:
    """The query in the answer of the model, or nothing if the model wrote "none"."""
    text = answer.strip()
    # Some models put the query into a code fence although they were told not to.
    if "```" in text:
        inside = text.split("```")[1]
        first, _, rest = inside.partition("\n")
        text = rest if first.strip().lower() in ("sql", "bigquery", "googlesql") else inside
        text = text.strip()
    if text.strip(" .!'\"").lower() == NONE:
        return ""
    # Some models write a few words in front of the query. Then it starts at the first
    # SELECT, or at a WITH that names a step. Whatever is found is checked like any
    # other query.
    if IS_A_QUERY.match(text):
        return text
    starts = START_OF_A_QUERY.search(text)
    return text[starts.start() :] if starts else text
