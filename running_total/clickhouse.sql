--Running total, 3-row moving average, 7-day rolling sum (ClickHouse)
--RANGE offset on a Date column is a plain number of days.
--avg() returns Float64, round() keeps it Float64.
SELECT
    transaction_id,
    transaction_date,
    amount,
    sum(amount) OVER (
        ORDER BY transaction_date, transaction_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total,
    round(avg(amount) OVER (
        ORDER BY transaction_date, transaction_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2) AS moving_avg_3,
    sum(amount) OVER (
        ORDER BY transaction_date
        RANGE BETWEEN 6 PRECEDING AND CURRENT ROW
    ) AS sum_7_days
FROM transactions
ORDER BY transaction_date, transaction_id;
