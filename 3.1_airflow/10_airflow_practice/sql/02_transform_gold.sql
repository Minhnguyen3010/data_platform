INSERT INTO gold_daily_sales (
    sales_date,
    order_count,
    gross_amount,
    updated_at
)
SELECT
    created_at,
    COUNT(*),
    ROUND(SUM(amount)::NUMERIC, 2)::REAL,
    CURRENT_TIMESTAMP
FROM (
    SELECT
        LEFT(created_at, 10) AS created_at,
        amount
    FROM bronze_orders
    WHERE created_at >= %(interval_start)s
      AND created_at < %(interval_end)s
      AND status = 'COMPLETED'
) valid_orders
GROUP BY created_at
ON CONFLICT (sales_date) DO UPDATE SET
    order_count = EXCLUDED.order_count,
    gross_amount = EXCLUDED.gross_amount,
    updated_at = CURRENT_TIMESTAMP;
