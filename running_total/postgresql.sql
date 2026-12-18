--Running total, 3-row moving average, 7-day rolling sum (PostgreSQL 11+)
--RANGE offset on a date column must be an interval: 6 PRECEDING fails.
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
