--Running total, 3-row moving average, 7-day rolling sum (SQL Server)
--RANGE with an offset is not supported in T-SQL, so the 7-day sum is a correlated subquery.
--Index on transactions(transaction_date) INCLUDE (amount) keeps the subquery cheap.
SELECT
    t.transaction_id,
    t.transaction_date,
    t.amount,
    SUM(t.amount) OVER (
        ORDER BY t.transaction_date, t.transaction_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total,
    ROUND(AVG(t.amount) OVER (
        ORDER BY t.transaction_date, t.transaction_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ), 2) AS moving_avg_3,
    (
        SELECT SUM(t2.amount)
        FROM transactions AS t2
        WHERE t2.transaction_date BETWEEN DATEADD(day, -6, t.transaction_date) AND t.transaction_date
    ) AS sum_7_days
FROM transactions AS t
ORDER BY t.transaction_date, t.transaction_id;
