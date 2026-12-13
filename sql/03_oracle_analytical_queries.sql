-- =============================================================================
-- File: sql/03_oracle_analytical_queries.sql
-- Project: Personal Expense Tracker and Budget Dashboard
-- Purpose: Core analytical SQL queries demonstrating WHERE, ORDER BY,
--          GROUP BY, HAVING, JOINs, Subqueries, and Window Functions.
-- =============================================================================

-- Q1: Executive KPI Overview (Income, Gross Expense, Refunds, Net Expense, Savings)
SELECT
    ROUND(SUM(CASE WHEN transaction_type = 'Income'  THEN amount ELSE 0 END), 2) AS total_income,
    ROUND(SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE 0 END), 2) AS gross_expenses,
    ROUND(SUM(CASE WHEN transaction_type = 'Refund'  THEN amount ELSE 0 END), 2) AS total_refunds,
    ROUND(SUM(CASE
        WHEN transaction_type = 'Expense' THEN amount
        WHEN transaction_type = 'Refund'  THEN -amount
        ELSE 0 END), 2) AS net_expenses,
    ROUND(
        SUM(CASE WHEN transaction_type = 'Income' THEN amount ELSE 0 END) -
        SUM(CASE WHEN transaction_type = 'Expense' THEN amount WHEN transaction_type = 'Refund' THEN -amount ELSE 0 END),
    2) AS remaining_balance
FROM transactions;

-- Q2: Monthly Income vs Net Expenses and Savings Trend (GROUP BY + ORDER BY)
SELECT
    TO_CHAR(transaction_date, 'YYYY-MM') AS year_month,
    ROUND(SUM(CASE WHEN transaction_type = 'Income' THEN amount ELSE 0 END), 2) AS monthly_income,
    ROUND(SUM(CASE
        WHEN transaction_type = 'Expense' THEN amount
        WHEN transaction_type = 'Refund'  THEN -amount
        ELSE 0 END), 2) AS monthly_net_expenses,
    ROUND(
        SUM(CASE WHEN transaction_type = 'Income' THEN amount ELSE 0 END) -
        SUM(CASE WHEN transaction_type = 'Expense' THEN amount WHEN transaction_type = 'Refund' THEN -amount ELSE 0 END),
    2) AS monthly_savings
FROM transactions
WHERE transaction_date BETWEEN DATE '2025-01-01' AND DATE '2025-12-31'
GROUP BY TO_CHAR(transaction_date, 'YYYY-MM')
ORDER BY year_month ASC;

-- Q3: Category-wise Annual Spending Ranked Highest to Lowest (INNER JOIN + GROUP BY + ORDER BY)
SELECT
    c.category_name,
    COUNT(t.transaction_id) AS txn_count,
    ROUND(SUM(CASE WHEN t.transaction_type = 'Expense' THEN t.amount ELSE -t.amount END), 2) AS annual_net_spend,
    ROUND(AVG(CASE WHEN t.transaction_type = 'Expense' THEN t.amount END), 2) AS avg_expense_ticket
FROM transactions t
INNER JOIN categories c ON t.category_id = c.category_id
WHERE t.transaction_type IN ('Expense', 'Refund')
GROUP BY c.category_name
ORDER BY annual_net_spend DESC;

-- Q4: High-Spending Categories Exceeding ₹50,000 Annual Spend (HAVING clause)
SELECT
    c.category_name,
    ROUND(SUM(CASE WHEN t.transaction_type = 'Expense' THEN t.amount ELSE -t.amount END), 2) AS annual_net_spend
FROM transactions t
INNER JOIN categories c ON t.category_id = c.category_id
WHERE t.transaction_type IN ('Expense', 'Refund')
GROUP BY c.category_name
HAVING SUM(CASE WHEN t.transaction_type = 'Expense' THEN t.amount ELSE -t.amount END) > 50000
ORDER BY annual_net_spend DESC;

-- Q5: Monthly Category Budget vs Actual Spending & Breach Detection (LEFT JOIN + Aggregation)
SELECT
    b.budget_year,
    b.budget_month,
    c.category_name,
    b.monthly_budget_limit,
    NVL(ROUND(SUM(CASE
        WHEN t.transaction_type = 'Expense' THEN t.amount
        WHEN t.transaction_type = 'Refund'  THEN -t.amount
        ELSE 0 END), 2), 0) AS actual_spend,
    ROUND(b.monthly_budget_limit - NVL(SUM(CASE
        WHEN t.transaction_type = 'Expense' THEN t.amount
        WHEN t.transaction_type = 'Refund'  THEN -t.amount
        ELSE 0 END), 0), 2) AS budget_variance,
    ROUND(NVL(SUM(CASE
        WHEN t.transaction_type = 'Expense' THEN t.amount
        WHEN t.transaction_type = 'Refund'  THEN -t.amount
        ELSE 0 END), 0) / b.monthly_budget_limit * 100, 2) AS utilisation_pct
FROM monthly_budgets b
INNER JOIN categories c
    ON b.category_id = c.category_id
LEFT JOIN transactions t
    ON t.category_id = b.category_id
   AND EXTRACT(YEAR FROM t.transaction_date) = b.budget_year
   AND EXTRACT(MONTH FROM t.transaction_date) = b.budget_month
   AND t.transaction_type IN ('Expense', 'Refund')
GROUP BY b.budget_year, b.budget_month, c.category_name, b.monthly_budget_limit
HAVING NVL(SUM(CASE
        WHEN t.transaction_type = 'Expense' THEN t.amount
        WHEN t.transaction_type = 'Refund'  THEN -t.amount
        ELSE 0 END), 0) > b.monthly_budget_limit
ORDER BY utilisation_pct DESC;

-- Q6: Payment Method Analysis with Share of Wallet (JOIN + Scalar Subquery)
SELECT
    pm.payment_method_name,
    pm.method_group,
    COUNT(t.transaction_id) AS txn_count,
    ROUND(SUM(t.amount), 2) AS total_spend,
    ROUND(AVG(t.amount), 2) AS avg_txn_value,
    ROUND(SUM(t.amount) * 100.0 / (
        SELECT SUM(amount) FROM transactions WHERE transaction_type = 'Expense'
    ), 2) AS spend_share_pct
FROM transactions t
INNER JOIN payment_methods pm ON t.payment_method_id = pm.payment_method_id
WHERE t.transaction_type = 'Expense'
GROUP BY pm.payment_method_name, pm.method_group
ORDER BY total_spend DESC;

-- Q7: Above-Average Expense Transactions per Category (Correlated Subquery)
SELECT
    t.transaction_id,
    TO_CHAR(t.transaction_date, 'YYYY-MM-DD') AS txn_date,
    c.category_name,
    t.merchant,
    t.amount
FROM transactions t
INNER JOIN categories c ON t.category_id = c.category_id
WHERE t.transaction_type = 'Expense'
  AND t.amount > (
      SELECT AVG(t2.amount) * 2
      FROM transactions t2
      WHERE t2.category_id = t.category_id
        AND t2.transaction_type = 'Expense'
  )
ORDER BY t.amount DESC;

-- Q8: Top 5 Merchants by Total Expense Volume (Subquery + FETCH FIRST)
SELECT merchant, txn_count, total_spend
FROM (
    SELECT
        merchant,
        COUNT(*) AS txn_count,
        ROUND(SUM(amount), 2) AS total_spend
    FROM transactions
    WHERE transaction_type = 'Expense'
    GROUP BY merchant
    ORDER BY total_spend DESC
)
FETCH FIRST 5 ROWS ONLY;

-- Q9: Refund Impact Analysis by Category (WHERE + GROUP BY)
SELECT
    c.category_name,
    COUNT(t.transaction_id) AS refund_count,
    ROUND(SUM(t.amount), 2) AS total_refund_amount
FROM transactions t
INNER JOIN categories c ON t.category_id = c.category_id
WHERE t.transaction_type = 'Refund'
GROUP BY c.category_name
ORDER BY total_refund_amount DESC;

-- Q10: Month-over-Month Expense Growth using LAG() Window Function
WITH monthly_exp AS (
    SELECT
        TO_CHAR(transaction_date, 'YYYY-MM') AS year_month,
        ROUND(SUM(CASE
            WHEN transaction_type = 'Expense' THEN amount
            WHEN transaction_type = 'Refund'  THEN -amount
            ELSE 0 END), 2) AS net_expenses
    FROM transactions
    WHERE transaction_type IN ('Expense', 'Refund')
    GROUP BY TO_CHAR(transaction_date, 'YYYY-MM')
)
SELECT
    year_month,
    net_expenses,
    LAG(net_expenses) OVER (ORDER BY year_month) AS prev_month_expenses,
    ROUND(
        (net_expenses - LAG(net_expenses) OVER (ORDER BY year_month))
        / NULLIF(LAG(net_expenses) OVER (ORDER BY year_month), 0) * 100,
    2) AS mom_growth_pct
FROM monthly_exp
ORDER BY year_month;
