"""The safety checks of the ask-the-data assistant: what a query has to be before it is run.

The assistant lets an AI model write one SQL query for a question. Text that a model wrote
is text from outside: it can be wrong, and it can be anything. So nothing a model writes is
run as it is. This file decides what may run, and it knows nothing about the model.

A query is run only if all of this holds:

1. It is short, and it is written in a small set of plain characters. Comments, quotes of
   unusual kinds, backslashes and the signs that BigQuery uses for special names are not
   among them. Two databases read the query, the test bench and BigQuery, and with plain
   characters only they cannot read it in two different ways.
2. It is exactly one SELECT statement: it reads, and it changes nothing.
3. It reads only result tables that are on the list of the assistant (tables.py), each
   named as `reporting.<table>`. Those are tables of totals. No table about single
   customers is on the list, and no table whose public figures would let a hidden small
   count be worked out.
4. It never puts a table of the retailer together with a table of the voucher test, which
   is another company's data.
5. It uses only kinds of SQL and functions that are on a short list here: those that the
   test bench and BigQuery understand in the same way, and that only work with numbers,
   days and the labels of the tables. Whatever is not on the list is refused, even if it
   would be harmless.
6. Text in quotes is only ever compared with a column. So no text that the model made up
   can turn up in an answer as if it were data.

The checks read the query with the parser of DuckDB, the database of the test bench. The
parser turns the text into a tree, and every part of that tree has to be a part that this
file knows. A part that was not looked at stops the query.

For every column of the answer the checks also work out whether it comes from a column
that counts people. The assistant hides a count of 1 to 9 people in such a column
(answer.py), as every page of the project does.

BigQuery checks the query a second time before it runs, with a trial that reads nothing:
it has to be a SELECT, it may read only the tables found here, and it may not read more
than a set amount of data (run_query.py). These checks and that trial do not trust each
other.
"""

from __future__ import annotations

import json
import re
import string
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

import duckdb

from retail.assistant.tables import SCHEMA, Table
from retail.reports.answers import COUNTS_OF_PEOPLE

# A query is short. A longer text is not a question about a table of totals.
MOST_CHARACTERS = 2000
# How many tables a query may name, counted each time, and how deep queries may nest.
MOST_TABLES = 4
MOST_LEVELS = 3
# The most rows that a query may ask for with LIMIT.
MOST_ROWS = 1000

# The characters of a query, outside and inside text in quotes. The labels of the result
# tables are made of the second set: tables.py makes sure of that.
_PLAIN = string.ascii_letters + string.digits
OUTSIDE_QUOTES = frozenset(_PLAIN + " \n\t_.,()*+-/<>=!")
INSIDE_QUOTES = frozenset(_PLAIN + " _.,/&:-%")
# Marks that start or end a comment. A query has none, inside quotes or outside.
COMMENT_MARKS = ("--", "/*", "*/")

# A name that the model gives to a column of its answer.
NAME_OF_A_COLUMN = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,59}")
# Words that such a name may not hold. The project sends nothing to anybody, speaks of
# purchases only and never of a currency, and its discount answer is yes or no. A name is
# shown above the figures of an answer, so it may not say otherwise.
WORDS_NOT_FOR_A_NAME = (
    "mail",
    "send",
    "sms",
    "message",
    "campaign",
    "coupon",
    "notify",
    "push",
    "browse",
    "click",
    "visit",
    "dollar",
    "usd",
    "euro",
    "eur",
    "gbp",
    "currency",
    "revenue",
)
# With "discount" in a name, none of these: the discount answer is never a size.
WORDS_NOT_NEXT_TO_DISCOUNT = ("percent", "pct", "amount", "size", "rate", "value", "depth")


class Refused(Exception):
    """The query may not run. The text says why, in words for a person."""


@dataclass(frozen=True)
class Checked:
    """A query that may run."""

    # The text to run: the query as it was written, tidied.
    sql: str
    # The result tables it reads, in the order of the alphabet.
    tables: tuple[str, ...]
    # For each column of the answer: does it come from a column that counts people?
    counts_people: tuple[bool, ...]


# A table as a query sees it: its columns in order, each with the answer to the question
# "does it count people?".
Relation = list[tuple[str, bool]]


def counts_people(name: str, kind: str) -> bool:
    """Whether a column counts customers, shopping days or customer-weeks.

    The rule is the one of the job that prints the tables: a column of whole numbers
    whose name holds one of the words for people. A share of the customers is no count.
    """
    return kind == "INT64" and any(word in name.lower() for word in COUNTS_OF_PEOPLE)


@dataclass(frozen=True)
class _View:
    """What a part of a query can name."""

    # The tables of its own FROM, then those of each query around it, the nearest first.
    froms: tuple[dict[str, Relation], ...]
    # The names that its own SELECT gave to columns. GROUP BY, HAVING, QUALIFY and ORDER
    # BY can use them. WHERE cannot: BigQuery does not allow it there.
    given: Mapping[str, bool]


# The functions a query may use, each with the fewest and the most values it takes.
# "flows" says which of its values can reach its result: a sum of customers is a count of
# customers, and a count of rows is not.
@dataclass(frozen=True)
class _Function:
    fewest: int
    most: int
    # "all": every value. "none": no value. "first": the first value. "rest": all but the
    # first.
    flows: str = "all"
    aggregate: bool = False


FUNCTIONS: dict[str, _Function] = {
    # Sums over rows.
    "sum": _Function(1, 1, aggregate=True),
    "avg": _Function(1, 1, aggregate=True),
    "min": _Function(1, 1, aggregate=True),
    "max": _Function(1, 1, aggregate=True),
    "count": _Function(1, 1, flows="none", aggregate=True),
    "count_star": _Function(0, 0, flows="none", aggregate=True),
    "countif": _Function(1, 1, flows="none", aggregate=True),
    # Arithmetic. A minus with one value turns a number round.
    "+": _Function(2, 2),
    "-": _Function(1, 2),
    "*": _Function(2, 2),
    # A count divided by something is a ratio or a share, and no count any more.
    "/": _Function(2, 2, flows="none"),
    "safe_divide": _Function(2, 2, flows="none"),
    "mod": _Function(2, 2),
    "round": _Function(1, 2, flows="first"),
    "abs": _Function(1, 1),
    "floor": _Function(1, 1),
    "ceil": _Function(1, 1),
    "greatest": _Function(2, 8),
    "least": _Function(2, 8),
    # Choosing between values.
    "if": _Function(3, 3, flows="rest"),
    "ifnull": _Function(2, 2),
    "nullif": _Function(2, 2, flows="first"),
    # Days and labels.
    "date": _Function(1, 1, flows="none"),
    "date_part": _Function(2, 2, flows="none"),
    "lower": _Function(1, 1, flows="none"),
    "upper": _Function(1, 1, flows="none"),
    # LIKE and NOT LIKE.
    "~~": _Function(2, 2, flows="none"),
    "!~~": _Function(2, 2, flows="none"),
}
# The functions that may read text in quotes as one of their values.
TAKE_TEXT = ("~~", "!~~", "date", "date_part")
# The parts of a day that EXTRACT may take. A week is counted differently by the two
# databases, so it is not among them.
PARTS_OF_A_DAY = ("year", "month", "day")
# What a value may be turned into with CAST.
CAST_TO = ("float64", "date")

COMPARISONS = (
    "COMPARE_EQUAL",
    "COMPARE_NOTEQUAL",
    "COMPARE_LESSTHAN",
    "COMPARE_GREATERTHAN",
    "COMPARE_LESSTHANOREQUALTO",
    "COMPARE_GREATERTHANOREQUALTO",
)
WINDOWS = {
    # The kind of window function: the name it has in BigQuery, and whether its values
    # reach its result. A sum over a window is looked up in FUNCTIONS.
    "WINDOW_AGGREGATE": (None, None),
    "WINDOW_ROW_NUMBER": ("row_number", False),
    "WINDOW_RANK": ("rank", False),
    "WINDOW_RANK_DENSE": ("dense_rank", False),
    "WINDOW_LAG": ("lag", True),
    "WINDOW_LEAD": ("lead", True),
}
JOINS = ("INNER", "LEFT", "RIGHT", "OUTER")

_PARSER = duckdb.connect()


def tidied(text: str) -> str:
    """The query without the marks that change nothing: backticks and a last semicolon."""
    text = text.replace("`", "").strip()
    if text.endswith(";"):
        text = text[:-1].rstrip()
    return text


def check_the_characters(text: str) -> None:
    """Stop unless the query is short and written in plain characters only."""
    if not text:
        raise Refused("There is no query.")
    if len(text) > MOST_CHARACTERS:
        raise Refused(f"The query is longer than {MOST_CHARACTERS:,} characters.")
    for mark in COMMENT_MARKS:
        if mark in text:
            raise Refused("The query holds a comment mark. Write the query without comments.")
    inside = False
    before = ""
    for character in text:
        if character == "'":
            if not inside and before and (before in _PLAIN or before in "_'"):
                raise Refused(
                    "A quote follows a letter, a digit or another quote. Put a space in "
                    "front of text in quotes, and use no quote inside it."
                )
            inside = not inside
        elif inside and character not in INSIDE_QUOTES:
            raise Refused(
                "The text in quotes holds a character that no label of the result tables has."
            )
        elif not inside and character not in OUTSIDE_QUOTES:
            shown = character if character.isprintable() and character != " " else "a hidden one"
            raise Refused(
                f"The query holds a character that is not allowed: {shown}. Use plain "
                "names, numbers and single quotes only."
            )
        before = character
    if inside:
        raise Refused("A quote is opened and never closed.")


def parsed(text: str) -> dict:
    """The tree that the parser of the test bench makes of the query."""
    answer = json.loads(_PARSER.execute("select json_serialize_sql(?)", [text]).fetchone()[0])
    if answer.get("error"):
        if answer.get("error_type") == "not implemented":
            raise Refused("The query is not a SELECT statement. The assistant only reads.")
        raise Refused(
            "The query is not valid SQL, or it is not a SELECT statement: "
            + _one_line(str(answer.get("error_message", "")))
        )
    statements = answer.get("statements", [])
    if len(statements) != 1:
        raise Refused("The text holds more than one statement. Write exactly one SELECT.")
    return statements[0]


def _one_line(text: str) -> str:
    """The first line of a message of the parser, without anything unusual in it."""
    line = text.strip().splitlines()[0] if text.strip() else ""
    return "".join(c for c in line if c in _PLAIN or c in " _.,()*+-/<>=!':\"")[:200]


class _Reader:
    """Reads the tree of one query, part by part, and refuses what it does not know."""

    def __init__(self, tables: Mapping[str, Table]) -> None:
        self.tables = tables
        self.read: list[str] = []
        self.looked_at: set[int] = set()

    # Queries

    def query(
        self,
        node: object,
        named: dict[str, Relation],
        around: tuple[dict[str, Relation], ...],
        level: int,
    ) -> Relation:
        """One SELECT. Returns the columns of its answer.

        `named` holds the queries of WITH that it can read, and `around` the tables of
        the queries that it stands inside as a value.
        """
        if not isinstance(node, dict) or node.get("type") != "SELECT_NODE":
            raise Refused(
                "Only a plain SELECT is allowed: no UNION, INTERSECT or EXCEPT, and no "
                "other kind of statement."
            )
        if level > MOST_LEVELS:
            raise Refused(f"Queries are nested more than {MOST_LEVELS} levels deep.")
        self.looked_at.add(id(node))
        self._plain(
            node,
            sample=(None,),
            aggregate_handling=("STANDARD_HANDLING", "FORCE_AGGREGATES"),
        )
        # WITH: named queries, each of which may read the ones before it.
        named = dict(named)
        for entry in node["cte_map"]["map"]:
            name, value = entry["key"], entry["value"]
            if value["aliases"] or value["materialized"] != "CTE_MATERIALIZE_DEFAULT":
                raise Refused("A named query (WITH) has to be written in its plain form.")
            if value["key_targets"] or value["payload_aggregates"]:
                raise Refused("A named query (WITH) has to be written in its plain form.")
            named[name.lower()] = self.query(value["query_node"], named, (), level + 1)

        own = self.source(node["from_table"], named, level)
        plain_groups = [list(range(len(node["group_expressions"])))]
        if node["group_sets"] not in ([], plain_groups):
            raise Refused("GROUP BY has to be plain: no ROLLUP, CUBE or grouping sets.")

        # First the columns of the answer. They can name the tables, and nothing else.
        tables_only = _View((own, *around), {})
        columns: Relation = []
        given: dict[str, bool] = {}
        for item in node["select_list"]:
            if isinstance(item, dict) and item.get("class") == "STAR":
                columns.extend(self.star(item, own))
                continue
            flows = self.value(item, tables_only, named, level)
            alias = item.get("alias") or ""
            if alias:
                check_the_name(alias)
                name = alias.lower()
                given[name] = given.get(name, False) or flows
            elif item.get("class") == "COLUMN_REF":
                name = item["column_names"][-1].lower()
            else:
                name = ""
            columns.append((name, flows))
        if not columns:
            raise Refused("The query selects nothing.")

        # Then the rest, which can also use the names that the SELECT gave.
        with_given = _View((own, *around), given)
        if node["where_clause"] is not None:
            self.value(node["where_clause"], tables_only, named, level)
        for clause in ("having", "qualify"):
            if node[clause] is not None:
                self.value(node[clause], with_given, named, level)
        for expression in node["group_expressions"]:
            self.value(expression, with_given, named, level)
        for modifier in node["modifiers"]:
            self.modifier(modifier, with_given, named, level)
        return columns

    def modifier(self, node: dict, scope: _View, named: dict, level: int) -> None:
        self.looked_at.add(id(node))
        kind = node.get("type")
        if kind == "ORDER_MODIFIER":
            self.orders(node["orders"], scope, named, level)
        elif kind == "LIMIT_MODIFIER":
            self._plain(node, limit_type=("ROW_COUNT",))
            for part in ("limit", "offset"):
                if node[part] is not None:
                    self.whole_number(node[part], MOST_ROWS)
        elif kind == "DISTINCT_MODIFIER":
            if node["distinct_on_targets"]:
                raise Refused("DISTINCT ON is not allowed. Plain DISTINCT is.")
        else:
            raise Refused("The query ends with a part that is not allowed.")

    def orders(self, orders: list, scope: _View, named: dict, level: int) -> None:
        for order in orders:
            self.looked_at.add(id(order))
            if order.get("type") not in ("ORDER_DEFAULT", "ASCENDING", "DESCENDING"):
                raise Refused("ORDER BY has a direction that is not known.")
            # A number in ORDER BY names a column of the answer by its place.
            self.value(order["expression"], scope, named, level)

    def whole_number(self, node: object, most: int) -> None:
        if not (
            isinstance(node, dict)
            and node.get("class") == "CONSTANT"
            and node["literal"]["kind"] == "INTEGER"
            and 0 <= int(node["literal"]["text"]) <= most
        ):
            raise Refused(f"LIMIT and OFFSET take a whole number of at most {most:,}.")
        self.looked_at.add(id(node))

    # What a query reads from

    def source(self, node: object, named: dict[str, Relation], level: int) -> dict[str, Relation]:
        """The tables of one FROM, by the name that the query calls each of them."""
        if not isinstance(node, dict):
            raise Refused("The query reads from something that is not a table.")
        self.looked_at.add(id(node))
        kind = node.get("type")
        if kind == "BASE_TABLE":
            self._plain(node, sample=(None,), at_clause=(None,), catalog_name=("",))
            if node["column_name_alias"]:
                raise Refused("A table may get another name, and its columns may not.")
            schema, name = node["schema_name"], node["table_name"]
            if schema == "" and name.lower() in named:
                relation = named[name.lower()]
            elif schema == SCHEMA and name in self.tables:
                self.read.append(name)
                if len(self.read) > MOST_TABLES:
                    raise Refused(f"The query names more than {MOST_TABLES} tables.")
                relation = [
                    (column.name, counts_people(column.name, column.kind))
                    for column in self.tables[name].columns
                ]
            else:
                raise Refused(
                    f"The query reads {schema + '.' if schema else ''}{name}, which is not "
                    f"a table of the assistant. Name a table as {SCHEMA}.<table>, in small "
                    "letters, and use only the tables that were listed."
                )
            return {(node["alias"] or name).lower(): relation}
        if kind == "SUBQUERY":
            self._plain(node, sample=(None,))
            if node["column_name_alias"] or node["subquery"]["named_param_map"]:
                raise Refused("A query inside FROM has to be written in its plain form.")
            # A query inside FROM stands on its own: it cannot name the tables next to it.
            relation = self.query(node["subquery"]["node"], named, (), level + 1)
            # Without a name of its own it gets one that no query can write.
            return {(node["alias"] or f"({len(self.looked_at)})").lower(): relation}
        if kind == "JOIN":
            self._plain(
                node,
                sample=(None,),
                join_type=JOINS,
                ref_type=("REGULAR", "CROSS"),
                ranking_expression=(None,),
                delim_flipped=(False,),
                nearest_approx=(False,),
                nearest_count=(1,),
                nearest_order_type=("ASCENDING",),
                is_implicit=(False, True),
            )
            if node["alias"] or node["duplicate_eliminated_columns"]:
                raise Refused("A join has to be written in its plain form.")
            left = self.source(node["left"], named, level)
            right = self.source(node["right"], named, level)
            scope = dict(left)
            for name in right:
                if name in scope:
                    raise Refused(
                        "Two tables of a join have the same name. Give each a short name "
                        "of its own with AS."
                    )
            scope.update(right)
            with_condition = node["condition"] is not None
            with_columns = bool(node["using_columns"])
            if node["ref_type"] == "CROSS":
                if with_condition or with_columns or node["join_type"] != "INNER":
                    raise Refused("A join has to be written in its plain form.")
            elif with_condition == with_columns:
                raise Refused("A join needs ON or USING, and not both.")
            if with_condition:
                self.value(node["condition"], _View((scope,), {}), named, level)
            for name in node["using_columns"]:
                for side in (left, right):
                    if not any(
                        name.lower() == column for rel in side.values() for column, _ in rel
                    ):
                        raise Refused(f"USING names {name}, which one side of the join lacks.")
            return scope
        if kind == "EMPTY":
            raise Refused("The query reads no table. An answer has to come from a table.")
        raise Refused(
            "The query reads from something that is not a table of the assistant, for "
            "example a function that makes a table."
        )

    def star(self, node: dict, scope: dict[str, Relation]) -> Relation:
        """SELECT *: every column of the one table that the query reads."""
        self.looked_at.add(id(node))
        self._plain(node, columns=(False,), expr=(None,), alias=("",))
        if any(node[key] for key in ("exclude_list", "replace_list", "rename_list")):
            raise Refused("SELECT * has to be plain: no EXCLUDE, REPLACE or RENAME.")
        if node["qualified_exclude_list"]:
            raise Refused("SELECT * has to be plain: no EXCLUDE, REPLACE or RENAME.")
        if len(scope) != 1:
            raise Refused(
                "SELECT * is allowed for a query that reads one table. With a join, name "
                "the columns."
            )
        (name, relation), *_ = scope.items()
        if node["relation_name"] and node["relation_name"].lower() != name:
            raise Refused("SELECT * names a table that the query does not read.")
        return list(relation)

    # Values

    def value(
        self,
        node: object,
        scope: _View,
        named: dict[str, Relation],
        level: int,
        text_allowed: bool = False,
    ) -> bool:
        """One value of the query. Returns whether a count of people can reach it."""
        if not isinstance(node, dict) or "class" not in node:
            raise Refused("A part of the query could not be read.")
        self.looked_at.add(id(node))
        kind, form = node["class"], node.get("type")

        def inner(part: object, text: bool = False) -> bool:
            return self.value(part, scope, named, level, text_allowed=text)

        if kind == "COLUMN_REF":
            return self.column(node["column_names"], scope)
        if kind == "CONSTANT":
            what = node["literal"]["kind"]
            if what == "STRING":
                if not text_allowed:
                    raise Refused(
                        "Text in quotes may only be compared with a column, as in "
                        "list_name = 'Buy again'. It may not be shown as a value."
                    )
            elif what not in ("INTEGER", "NUMERIC", "BOOLEAN", "NULL_LITERAL"):
                raise Refused("The query holds a value of a kind that is not allowed.")
            return False
        if kind == "COMPARISON":
            if form not in COMPARISONS:
                raise Refused("The query compares in a way that is not allowed.")
            inner(node["left"], True)
            inner(node["right"], True)
            return False
        if kind == "CONJUNCTION":
            if form not in ("CONJUNCTION_AND", "CONJUNCTION_OR"):
                raise Refused("The query joins conditions in a way that is not allowed.")
            for child in node["children"]:
                inner(child)
            return False
        if kind == "BETWEEN":
            if form != "COMPARE_BETWEEN":
                raise Refused("The query compares in a way that is not allowed.")
            inner(node["input"], True)
            inner(node["lower"], True)
            inner(node["upper"], True)
            return False
        if kind == "OPERATOR":
            children = node["children"]
            if form == "OPERATOR_COALESCE":
                return any([inner(child) for child in children])
            if form in ("COMPARE_IN", "COMPARE_NOT_IN"):
                for child in children:
                    inner(child, True)
                return False
            if form in ("OPERATOR_NOT", "OPERATOR_IS_NULL", "OPERATOR_IS_NOT_NULL"):
                for child in children:
                    inner(child)
                return False
            raise Refused("The query uses an operator that is not allowed.")
        if kind == "CASE":
            flows = []
            for branch in node["case_checks"]:
                inner(branch["when_expr"])
                flows.append(inner(branch["then_expr"]))
            if node["else_expr"] is not None:
                flows.append(inner(node["else_expr"]))
            return any(flows)
        if kind == "CAST":
            self._plain(node, try_cast=(False,))
            target = node["type_expr"]
            self.looked_at.add(id(target))
            name = str(target.get("type_name", "")).lower()
            if (
                target.get("class") != "TYPE"
                or name not in CAST_TO
                or target["children"]
                or target["catalog"]
                or target["schema"]
            ):
                raise Refused(
                    "CAST may turn a value into FLOAT64 or DATE and into nothing else. A "
                    "division needs no CAST: it gives a number with decimals."
                )
            return inner(node["child"], name == "date")
        if kind == "FUNCTION":
            return self.function(node, scope, named, level)
        if kind == "WINDOW":
            return self.window(node, scope, named, level)
        if kind == "SUBQUERY":
            self._plain(node, subquery_type=("SCALAR", "ANY", "EXISTS", "NOT_EXISTS"))
            if node["subquery"]["named_param_map"]:
                raise Refused("A query inside a query has to be written in its plain form.")
            # A query that stands for a value may name the columns of the queries around it.
            columns = self.query(node["subquery"]["node"], named, scope.froms, level + 1)
            if node["subquery_type"] == "SCALAR":
                if len(columns) != 1:
                    raise Refused("A query that stands for one value has to select one column.")
                return columns[0][1]
            if node.get("child") is not None:
                inner(node["child"], True)
            if node["subquery_type"] == "ANY" and node.get("comparison_type") not in COMPARISONS:
                raise Refused("The query compares in a way that is not allowed.")
            return False
        raise Refused("The query uses a kind of SQL that is not allowed.")

    def column(self, names: list[str], view: _View) -> bool:
        """Whether a count of people stands behind the column with this name.

        Every name has to be found: as a column of a table that the query reads, or as a
        name that its SELECT gave. A word that is no column is refused. That keeps out
        the words that BigQuery reads as a function without brackets, such as the one
        for today's date.
        """
        if len(names) > 2:
            raise Refused(
                "A column is named with more than two parts. Write a column as its name, "
                "or as the short name of its table, a dot and its name."
            )
        column = names[-1].lower()
        if len(names) == 2:
            table = names[0].lower()
            for tables in view.froms:
                if table in tables:
                    found = [flows for name, flows in tables[table] if name == column]
                    if not found:
                        raise Refused(f"{names[0]} has no column {names[1]}.")
                    return any(found)
            raise Refused(
                f"The query names {names[0]}.{names[1]}, and it reads no table that it "
                f"calls {names[0]}."
            )
        found = [view.given[column]] if column in view.given else []
        for tables in view.froms:
            here = [
                flows for relation in tables.values() for name, flows in relation if name == column
            ]
            if here:
                found.extend(here)
                break
        if not found:
            raise Refused(
                f"The query names {names[-1]}, and no table that it reads has a column of "
                "that name. Use the columns of the tables as they are listed. A name that "
                "the query gives with AS can be used in GROUP BY, HAVING and ORDER BY, and "
                "not in WHERE."
            )
        return any(found)

    def function(self, node: dict, scope: _View, named: dict, level: int) -> bool:
        name = str(node["function_name"]).lower()
        known = FUNCTIONS.get(name)
        if known is None or node["schema"] or node["catalog"]:
            raise Refused(
                f"The function {_one_line(name)} is not on the list of the assistant. "
                "Allowed are SUM, AVG, MIN, MAX, COUNT, COUNTIF, ROUND, ABS, FLOOR, CEIL, "
                "MOD, GREATEST, LEAST, SAFE_DIVIDE, IF, IFNULL, NULLIF, COALESCE, CASE, "
                "EXTRACT of a year, month or day, DATE, LOWER, UPPER, LIKE and plain "
                "arithmetic."
            )
        self._plain(node, filter=(None,), export_state=(False,))
        self.looked_at.add(id(node["order_bys"]))
        if node["order_bys"]["orders"]:
            raise Refused("A function may not have an ORDER BY inside its brackets.")
        if node["distinct"] and name != "count":
            raise Refused("DISTINCT inside a function is allowed for COUNT only.")
        values = [argument["expression"] for argument in node["arguments"]]
        if any(argument["name"] for argument in node["arguments"]):
            raise Refused("A function may not be given values by name.")
        if not known.fewest <= len(values) <= known.most:
            raise Refused(f"The function {name} is given a number of values that it does not take.")
        if name == "date_part":
            part = values[0]
            if not (
                isinstance(part, dict)
                and part.get("class") == "CONSTANT"
                and part["literal"]["kind"] == "STRING"
                and part["literal"]["text"].lower() in PARTS_OF_A_DAY
            ):
                raise Refused("EXTRACT may take the year, the month or the day of a date.")
        flows = [
            self.value(value, scope, named, level, text_allowed=name in TAKE_TEXT)
            for value in values
        ]
        if known.flows == "all":
            return any(flows)
        if known.flows == "first":
            return flows[0]
        if known.flows == "rest":
            return any(flows[1:])
        return False

    def window(self, node: dict, scope: _View, named: dict, level: int) -> bool:
        form = node.get("type")
        name = str(node["function_name"]).lower()
        if form not in WINDOWS or node["schema"] or node["catalog"]:
            raise Refused("The query uses a window function that is not allowed.")
        if form == "WINDOW_AGGREGATE":
            known = FUNCTIONS.get(name)
            if known is None or not known.aggregate:
                raise Refused("The query uses a window function that is not allowed.")
        elif name != WINDOWS[form][0]:
            raise Refused("The query uses a window function that is not allowed.")
        self._plain(
            node,
            start=("UNBOUNDED_PRECEDING",),
            end=("CURRENT_ROW_RANGE", "UNBOUNDED_FOLLOWING"),
            start_expr=(None,),
            end_expr=(None,),
            ignore_nulls=(False,),
            has_ignore_nulls=(False,),
            filter_expr=(None,),
            exclude_clause=("NO_OTHER",),
            distinct=(False,),
        )
        if node["arg_orders"]:
            raise Refused("A window function has to be written in its plain form.")
        for part in node["partitions"]:
            self.value(part, scope, named, level)
        self.orders(node["orders"], scope, named, level)
        if node["offset_expr"] is not None:
            self.value(node["offset_expr"], scope, named, level)
        flows = [
            self.value(argument["expression"], scope, named, level)
            for argument in node["arguments"]
        ]
        # LAG and LEAD can name a value that stands in where there is no row.
        if node["default_expr"] is not None:
            flows.append(self.value(node["default_expr"], scope, named, level))
        if form == "WINDOW_AGGREGATE":
            return any(flows) and FUNCTIONS[name].flows == "all"
        return bool(WINDOWS[form][1]) and any(flows)

    # Housekeeping

    def _plain(self, node: dict, **allowed: tuple) -> None:
        """Stop unless each named setting of this part has one of the allowed values."""
        for key, values in allowed.items():
            if key not in node or node[key] not in values:
                raise Refused("A part of the query is written in a form that is not allowed.")


def _every_part(node: object) -> Iterator[dict]:
    """Every part of the tree, down to the smallest."""
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _every_part(value)
    elif isinstance(node, list):
        for value in node:
            yield from _every_part(value)


def check_the_name(name: str) -> None:
    """Stop unless the name that the model gave to a column is a plain and honest one."""
    if not NAME_OF_A_COLUMN.fullmatch(name):
        raise Refused(
            "A column of the answer has a name in an unusual form. Use letters, digits "
            "and underscores, and start with a letter."
        )
    words = name.lower()
    for word in WORDS_NOT_FOR_A_NAME:
        if word in words:
            raise Refused(
                f"A column of the answer is called {name}. The project sends nothing to "
                "anybody, knows purchases only and shows no currency, so a name may not "
                f"hold the word {word}."
            )
    if "discount" in words and any(word in words for word in WORDS_NOT_NEXT_TO_DISCOUNT):
        raise Refused(
            f"A column of the answer is called {name}. The discount answer is yes or no, "
            "never a percentage or an amount, so the name may not read like one."
        )


def check(text: str, tables: Mapping[str, Table]) -> Checked:
    """Stop with Refused unless the query may run. Returns what will be run."""
    sql = tidied(text)
    check_the_characters(sql)
    if sql.split(None, 1)[0].lower() not in ("select", "with"):
        raise Refused("A query starts with SELECT or with WITH.")
    statement = parsed(sql)
    reader = _Reader(tables)
    columns = reader.query(statement.get("node"), {}, (), 1)
    # Every part of the tree that has a kind has to be one that was looked at. A part
    # that was passed over is a part that this file does not know.
    for part in _every_part(statement):
        if "type" in part and id(part) not in reader.looked_at:
            raise Refused("The query holds a part that the assistant does not know.")
    if not reader.read:
        raise Refused("The query reads no table. An answer has to come from a table.")
    shops = {tables[name].shop for name in reader.read}
    if len(shops) > 1:
        raise Refused(
            "The query puts a table of the retailer together with a table of the voucher "
            "test. The voucher test is another company's data, and the two are kept apart."
        )
    return Checked(
        sql=sql,
        tables=tuple(sorted(set(reader.read))),
        counts_people=tuple(flows for _, flows in columns),
    )
