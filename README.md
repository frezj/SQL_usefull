# SQL_usefull

SQL patterns I use in analytics and reporting work. The goal is a short, tested answer to questions that come up again and again: running totals, shares of a total, cohorts, hierarchies.

Each documented pattern has its own folder with:

- `README.md`: what the query does, sample input, expected output, pitfalls and dialect differences;
- one file per engine: `postgresql.sql`, `clickhouse.sql`, `mssql.sql` (SQL Server, T-SQL);
- `test/`: sample tables and the expected result.

CI runs every variant on real engines and compares the result with the expected output.

## Index

| Pattern | Question it answers | Engines | Docs and tests |
|---|---|---|---|
| [Running total and moving average](running_total/) | Cumulative sum, N-row moving average, sum over the last N calendar days | PostgreSQL, ClickHouse, SQL Server | yes |
| [Percent of total](percent_of_grand_total.sql) | Share of each salary in its department total | generic SQL | not yet |
| [Cohort analysis](Cohort_Analysis.sql) | Active customers by first-purchase month and purchase month | PostgreSQL syntax | not yet |
| [Recursive hierarchy](Recursive_hier.sql) | Employee tree with the level of each person | PostgreSQL syntax | not yet |
| [CREATE TABLE script from metadata](script_for_create_script_for_create_table.sql) | CREATE TABLE text for an existing table, built from `sys.columns` | SQL Server | not yet |

Patterns marked "not yet" will move to the folder layout one by one.

## Run the tests

ClickHouse runs embedded through [chdb](https://github.com/chdb-io/chdb), so it needs no server. PostgreSQL and SQL Server need a running instance. An engine without settings is skipped.

```bash
pip install -r requirements-dev.txt
export PG_DSN="host=localhost user=postgres password=<password> dbname=postgres"
export MSSQL_HOST=localhost MSSQL_USER=sa MSSQL_PASSWORD=<password>
pytest -v
```

On Windows PowerShell set variables with `$env:PG_DSN = "..."`.

| Variable | Used for |
|---|---|
| `PG_DSN` | PostgreSQL connection string (libpq format) |
| `MSSQL_HOST`, `MSSQL_USER`, `MSSQL_PASSWORD` | SQL Server connection |
| `MSSQL_PORT`, `MSSQL_DATABASE` | optional, default `1433` and `tempdb` |
| `SQL_TEST_REQUIRE_ALL` | `1` makes a missing engine fail instead of skip (set in CI) |

The test drops and creates the sample tables, so point it at a scratch database.

## Add a pattern

1. Create a folder, for example `percent_of_total/`.
2. Put one `SELECT` per engine into `postgresql.sql`, `clickhouse.sql`, `mssql.sql`. Add a stable `ORDER BY`: the test compares rows in order.
3. Add sample tables to `test/input/<table>.csv`. The header has `column:type`, where type is `int`, `bigint`, `date`, `timestamp`, `text` or `decimal(p,s)`. Quote a header cell that has a comma: `"amount:decimal(10,2)"`. An empty cell is `NULL`.
4. Add `test/expected.csv` with the result header and rows.
5. Write `README.md` with the explanation and add a line to the index above.

## License

[The Unlicense](LICENSE), public domain.
