# Running total and moving average

Three window calculations over a `transactions` table:

- `running_total`: sum from the first row to the current row.
- `moving_avg_3`: average of the current row and the 2 rows before it.
- `sum_7_days`: sum over the current date and the 6 days before it. Calendar days, not rows.

| File | Engine |
|---|---|
| [postgresql.sql](postgresql.sql) | PostgreSQL 11+ |
| [clickhouse.sql](clickhouse.sql) | ClickHouse |
| [mssql.sql](mssql.sql) | SQL Server 2012+ |

## Sample input

`transactions` ([test/input/transactions.csv](test/input/transactions.csv)). Two rows share 2 January, and there are no rows on 4, 5 and 7 January.

| transaction_id | transaction_date | amount |
|---:|---|---:|
| 1 | 2026-01-01 | 100.00 |
| 2 | 2026-01-02 | 50.00 |
| 3 | 2026-01-02 | 30.00 |
| 4 | 2026-01-03 | 20.00 |
| 5 | 2026-01-06 | 80.00 |
| 6 | 2026-01-08 | 40.00 |
| 7 | 2026-01-09 | 10.00 |
| 8 | 2026-01-10 | 70.00 |

## Query (PostgreSQL)

```sql
SELECT
    transaction_id,
    transaction_date,
    amount,
    SUM(amount) OVER (
        ORDER BY transaction_date, transaction_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total,
    ROUND(AVG(amount) OVER (
        ORDER BY transaction_date, transaction_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2) AS moving_avg_3,
    SUM(amount) OVER (
        ORDER BY transaction_date
        RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW
    ) AS sum_7_days
FROM transactions
ORDER BY transaction_date, transaction_id;
```

## Expected output

Same in all three engines ([test/expected.csv](test/expected.csv)).

| transaction_id | transaction_date | amount | running_total | moving_avg_3 | sum_7_days |
|---:|---|---:|---:|---:|---:|
| 1 | 2026-01-01 | 100.00 | 100.00 | 100.00 | 100.00 |
| 2 | 2026-01-02 | 50.00 | 150.00 | 75.00 | 180.00 |
| 3 | 2026-01-02 | 30.00 | 180.00 | 60.00 | 180.00 |
| 4 | 2026-01-03 | 20.00 | 200.00 | 33.33 | 200.00 |
| 5 | 2026-01-06 | 80.00 | 280.00 | 43.33 | 280.00 |
| 6 | 2026-01-08 | 40.00 | 320.00 | 46.67 | 220.00 |
| 7 | 2026-01-09 | 10.00 | 330.00 | 43.33 | 150.00 |
| 8 | 2026-01-10 | 70.00 | 400.00 | 40.00 | 200.00 |

## Things to know

**Ties and the default frame.** With `ORDER BY` and no frame, `SUM() OVER` uses `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` in all three engines. `RANGE` takes rows with the same `ORDER BY` value together. Transactions 2 and 3 are both on 2 January, so with the default frame both get 180, and 150 never shows up. `ROWS` plus a unique column at the end of `ORDER BY` (`transaction_id` here) gives one step per row and the same result on every run. `sum_7_days` keeps `RANGE` on purpose: a 7-day sum should include every row of the day.

**Rows are not days.** `ROWS BETWEEN 2 PRECEDING` counts rows. For 8 January the 3-row window covers 3, 6 and 8 January because of the gaps. For "last 7 days" use a `RANGE` frame on the date column, like `sum_7_days`. For 10 January it takes 4 to 10 January: rows 5 to 8, 200 in total.

**Average per day.** `AVG()` over a 7-day `RANGE` divides by the number of transactions, not by 7. For an average per day, divide the 7-day sum by 7, or first build one row per day from a calendar table so that days without sales count as zero.

**Per customer or per account.** Add `PARTITION BY customer_id` to each `OVER (...)`. In the SQL Server variant also add `t2.customer_id = t.customer_id` to the subquery.

## Dialect differences

| | PostgreSQL | ClickHouse | SQL Server |
|---|---|---|---|
| `RANGE` offset on a date column | `INTERVAL '6 days' PRECEDING`. A plain `6 PRECEDING` fails with "RANGE with offset PRECEDING/FOLLOWING is not supported for column type date and offset type integer". | `6 PRECEDING`. The unit is days for `Date` and seconds for `DateTime`. `INTERVAL 6 DAY PRECEDING` failed on ClickHouse 26.11. | Not supported. `RANGE` accepts only `UNBOUNDED PRECEDING`, `CURRENT ROW` and `UNBOUNDED FOLLOWING`. The 7-day sum is a correlated subquery. |
| `AVG()` of a decimal | `numeric` | `Float64` | `decimal(38, max(s,6))` |
| `AVG()` of an integer | `numeric` | `Float64` | `int`, the fraction is lost. Cast first: `AVG(CAST(x AS decimal(18,2)))`. |

**SQL Server 7-day subquery.** It runs once per row, so add an index on `transactions(transaction_date) INCLUDE (amount)`. If the column is `datetime`, `BETWEEN DATEADD(day, -6, x) AND x` compares exact times. Cast to `date` for calendar days. The same applies to the PostgreSQL interval frame on a `timestamp` column.

## Tests

CI loads the sample input into PostgreSQL 16, SQL Server 2022 and ClickHouse (embedded, via chdb), runs each file and compares the result with `test/expected.csv`. See the [main README](../README.md#run-the-tests).
