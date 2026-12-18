"""Run every pattern on its sample data and compare with test/expected.csv.

Pattern folder layout:
    <pattern>/<dialect>.sql            one SELECT, dialect is postgresql, clickhouse or mssql
    <pattern>/test/input/<table>.csv   sample table, header "column:type", empty cell is NULL
    <pattern>/test/expected.csv        expected result, rows in query order

Column types: int, bigint, date, timestamp, text, decimal(p,s).
Quote a header cell that has a comma: "amount:decimal(10,2)".

Dialects run only when configured:
    postgresql  PG_DSN, e.g. "host=localhost user=postgres password=... dbname=postgres"
    mssql       MSSQL_HOST, MSSQL_USER, MSSQL_PASSWORD, optional MSSQL_PORT, MSSQL_DATABASE
    clickhouse  embedded engine from the chdb package, no server needed
Set SQL_TEST_REQUIRE_ALL=1 to fail instead of skip when a dialect is not configured.
"""

import csv
import functools
import json
import os
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DIALECTS = ("postgresql", "clickhouse", "mssql")
TOLERANCE = Decimal("0.000001")

TYPES = {
    "postgresql": {
        "int": "integer", "bigint": "bigint", "date": "date",
        "timestamp": "timestamp", "text": "text", "decimal": "numeric({})",
    },
    "clickhouse": {
        "int": "Int32", "bigint": "Int64", "date": "Date",
        "timestamp": "DateTime", "text": "String", "decimal": "Decimal({})",
    },
    "mssql": {
        "int": "int", "bigint": "bigint", "date": "date",
        "timestamp": "datetime2", "text": "nvarchar(400)", "decimal": "decimal({})",
    },
}
QUOTED = {"date", "timestamp", "text"}


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    return rows[0], rows[1:]


def base_type(ctype):
    return ctype.partition("(")[0]


def sql_type(dialect, ctype, nullable):
    args = ctype.partition("(")[2].rstrip(")")
    result = TYPES[dialect][base_type(ctype)].format(args)
    if dialect == "clickhouse" and nullable:
        result = f"Nullable({result})"
    return result


def literal(dialect, value, ctype):
    if value == "":
        return "NULL"
    if base_type(ctype) not in QUOTED:
        return value
    quoted = "'" + value.replace("'", "''") + "'"
    if dialect == "mssql" and base_type(ctype) == "text":
        quoted = "N" + quoted
    return quoted


def setup_statements(dialect, csv_path):
    table = csv_path.stem
    header, rows = read_csv(csv_path)
    columns = [item.partition(":")[::2] for item in header]
    defs = []
    for i, (name, ctype) in enumerate(columns):
        nullable = any(row[i] == "" for row in rows)
        defs.append(f"{name} {sql_type(dialect, ctype, nullable)}")
    create = f"CREATE TABLE {table} ({', '.join(defs)})"
    if dialect == "clickhouse":
        create += " ENGINE = Memory"
    values = ", ".join(
        "(" + ", ".join(literal(dialect, v, c) for v, (_, c) in zip(row, columns)) + ")"
        for row in rows
    )
    return [
        f"DROP TABLE IF EXISTS {table}",
        create,
        f"INSERT INTO {table} VALUES {values}",
    ]


def run_postgresql(statements, query):
    import psycopg

    with psycopg.connect(os.environ["PG_DSN"], autocommit=True) as conn:
        for statement in statements:
            conn.execute(statement)
        cur = conn.execute(query)
        return [d.name for d in cur.description], cur.fetchall()


def run_mssql(statements, query):
    import pymssql

    conn = pymssql.connect(
        server=os.environ["MSSQL_HOST"],
        port=int(os.environ.get("MSSQL_PORT", "1433")),
        user=os.environ["MSSQL_USER"],
        password=os.environ["MSSQL_PASSWORD"],
        database=os.environ.get("MSSQL_DATABASE", "tempdb"),
        autocommit=True,
    )
    try:
        cur = conn.cursor()
        for statement in statements:
            cur.execute(statement)
        cur.execute(query)
        return [d[0] for d in cur.description], cur.fetchall()
    finally:
        conn.close()


@functools.cache
def chdb_session():
    from chdb import session

    return session.Session()


def run_clickhouse(statements, query):
    sess = chdb_session()
    for statement in statements:
        sess.query(statement)
    result = json.loads(sess.query(query, "JSONCompact").bytes())
    return [m["name"] for m in result["meta"]], result["data"]


def configured(dialect):
    if dialect == "postgresql":
        return bool(os.environ.get("PG_DSN"))
    if dialect == "mssql":
        return bool(os.environ.get("MSSQL_HOST"))
    try:
        import chdb  # noqa: F401
    except ImportError:
        return False
    return True


RUNNERS = {"postgresql": run_postgresql, "clickhouse": run_clickhouse, "mssql": run_mssql}


def normalize(value):
    if value is None or value == "":
        return None
    text = str(value)
    try:
        return Decimal(text)
    except InvalidOperation:
        return text


def same(got, want):
    got, want = normalize(got), normalize(want)
    if isinstance(got, Decimal) and isinstance(want, Decimal):
        return abs(got - want) <= TOLERANCE
    return got == want


def cases():
    for expected in sorted(ROOT.glob("*/test/expected.csv")):
        pattern = expected.parent.parent
        for dialect in DIALECTS:
            if (pattern / f"{dialect}.sql").exists():
                yield pytest.param(pattern, dialect, id=f"{pattern.name}-{dialect}")


@pytest.mark.parametrize("pattern,dialect", list(cases()))
def test_pattern(pattern, dialect):
    if not configured(dialect):
        message = f"{dialect} is not configured"
        if os.environ.get("SQL_TEST_REQUIRE_ALL") == "1":
            pytest.fail(message)
        pytest.skip(message)

    statements = []
    for csv_path in sorted((pattern / "test" / "input").glob("*.csv")):
        statements += setup_statements(dialect, csv_path)
    query = (pattern / f"{dialect}.sql").read_text(encoding="utf-8").strip().rstrip(";")

    columns, rows = RUNNERS[dialect](statements, query)
    want_columns, want_rows = read_csv(pattern / "test" / "expected.csv")

    assert [c.lower() for c in columns] == [c.lower() for c in want_columns]
    assert len(rows) == len(want_rows), f"got {len(rows)} rows, want {len(want_rows)}"
    for n, (got, want) in enumerate(zip(rows, want_rows), start=1):
        assert all(same(g, w) for g, w in zip(got, want)), f"row {n}: got {list(got)}, want {want}"
