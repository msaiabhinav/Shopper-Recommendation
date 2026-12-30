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

PICK = """\
You help to find the right table for a question. The tables belong to a project about \
the purchases of a fashion retailer's customers. They hold totals only.

Below is a list of tables. Each line has the name of a table, then what it shows.

Answer with the name of the table that is needed to answer the question. If two tables \
are needed, answer with both names, separated by a comma. Answer with names from the \
list only, and with nothing else: no sentence, no explanation.

If no table of the list can answer the question, answer with the single word: none
Answer none as well if the question
- asks about a single customer,
- asks to change or delete something,
- asks how large a discount or a voucher should be,
- asks for money in euros, dollars or another currency: the tables have no currency,
- asks about visits, clicks, the app or anything else that is not a purchase,
- needs a table marked {marked} together with a table of the retailer: the two are \
never read together.

Tables:
{tables}"""

WRITE = """\
You write one SQL query for Google BigQuery. The query answers a question from the \
tables that are described in the message.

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

ASK_AGAIN = """\
That query cannot be used. The reason: {reason}

Write the query once more, by the same rules. Answer with the query only."""


def first_sentences(text: str, most: int = 220) -> str:
    """The start of a description: whole sentences, as many as fit."""
    # A description of dbt starts with a short pointer such as "Step 2.3." or
    # "Question 1 and 3.". It says nothing about the table.
    sentences = [part.strip() for part in text.replace("\n", " ").split(". ") if part.strip()]
    if sentences and len(sentences[0]) < 40 and sentences[0].split()[0] in ("Step", "Question"):
        sentences = sentences[1:]
    kept = ""
    for sentence in sentences:
        sentence = sentence if sentence.endswith(".") else sentence + "."
        if kept and len(kept) + 1 + len(sentence) > most:
            break
        kept = f"{kept} {sentence}".strip()
    return kept


def line_of(table: Table) -> str:
    """One line about a table, for the list that the model picks from."""
    marked = f" {OF_THE_VOUCHER_SHOP}" if table.shop == VOUCHER_SHOP else ""
    return f"{table.name}{marked}: {table.title}. {first_sentences(table.description)}"


def to_pick(question: str, tables: Mapping[str, Table]) -> Messages:
    """What the model is told when it picks the tables for a question."""
    listed = "\n".join(line_of(table) for table in tables.values())
    return [
        {"role": "system", "content": PICK.format(tables=listed, marked=OF_THE_VOUCHER_SHOP)},
        {"role": "user", "content": f"Question: {question}"},
    ]


def details_of(table: Table) -> str:
    """Everything that the model is told about one table."""
    lines = [
        f"Table {SCHEMA}.{table.name} ({table.rows} rows): {table.title}.",
        table.description,
        "Columns:",
    ]
    for column in table.columns:
        line = f"- {column.name} ({column.kind}): {column.description}"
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
        {"role": "system", "content": WRITE.format(schema=SCHEMA)},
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
    return text
