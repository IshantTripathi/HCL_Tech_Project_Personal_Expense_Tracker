-- =============================================================================
-- File: sql/04_oracle_views.sql
-- Project: Personal Expense Tracker and Budget Dashboard
-- Purpose: Analytical views consumed directly by Power BI & reporting layers.
-- =============================================================================

-- 1. Executive KPI Overview View (NVL-safe for empty tables)
CREATE OR REPLACE VIEW vw_kpi_overview AS
WITH txn_totals AS (
    SELECT
        NVL(ROUND(SUM(CASE WHEN transaction_type = 'Income'  THEN amount ELSE 0 END), 2), 0) AS total_income,
        NVL(ROUND(SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE 0 END), 2), 0) AS gross_expenses,
        NVL(ROUND(SUM(CASE WHEN transaction_type = 'Refund'  THEN amount ELSE 0 END), 2), 0) AS total_refunds,
        NVL(ROUND(SUM(CASE
            WHEN transaction_type = 'Expense' THEN amount
            WHEN transaction_type = 'Refund'  THEN -amount
            ELSE 0 END), 2), 0) AS total_net_expenses
    FROM transactions
),
budget_totals AS (
    SELECT NVL(ROUND(SUM(monthly_budget_limit), 2), 0) AS total_annual_budget
    FROM monthly_budgets
)
SELECT
    t.total_income,
    t.gross_expenses,
    t.total_refunds,
    t.total_net_expenses,
    ROUND(t.total_income - t.total_net_expenses, 2) AS remaining_balance,
    GREATEST(0, ROUND(t.total_income - t.total_net_expenses, 2)) AS savings,
    NVL(ROUND(GREATEST(0, t.total_income - t.total_net_expenses) / NULLIF(t.total_income, 0) * 100, 2), 0) AS savings_rate_pct,
    b.total_annual_budget,
    NVL(ROUND(t.total_net_expenses / NULLIF(b.total_annual_budget, 0) * 100, 2), 0) AS budget_utilisation_pct
FROM txn_totals t
CROSS JOIN budget_totals b;

-- 2. Monthly Financial Summary View (Income vs Expenses vs Budget)
CREATE OR REPLACE VIEW vw_monthly_summary AS
WITH monthly_txns AS (
    SELECT
        EXTRACT(YEAR FROM transaction_date)  AS txn_year,
        EXTRACT(MONTH FROM transaction_date) AS txn_month,
        TO_CHAR(transaction_date, 'YYYY-MM') AS year_month,
        NVL(ROUND(SUM(CASE WHEN transaction_type = 'Income' THEN amount ELSE 0 END), 2), 0) AS total_income,
        NVL(ROUND(SUM(CASE
            WHEN transaction_type = 'Expense' THEN amount
            WHEN transaction_type = 'Refund'  THEN -amount
            ELSE 0 END), 2), 0) AS net_expenses
    FROM transactions
    GROUP BY
        EXTRACT(YEAR FROM transaction_date),
        EXTRACT(MONTH FROM transaction_date),
        TO_CHAR(transaction_date, 'YYYY-MM')
),
monthly_bud AS (
    SELECT
        budget_year,
        budget_month,
        ROUND(SUM(monthly_budget_limit), 2) AS total_budget
    FROM monthly_budgets
    GROUP BY budget_year, budget_month
)
SELECT
    b.budget_year AS year,
    b.budget_month AS month,
    TO_CHAR(b.budget_year) || '-' || LPAD(TO_CHAR(b.budget_month), 2, '0') AS year_month,
    NVL(t.total_income, 0) AS total_income,
    NVL(t.net_expenses, 0) AS net_expenses,
    b.total_budget,
    ROUND(NVL(t.total_income, 0) - NVL(t.net_expenses, 0), 2) AS net_savings,
    NVL(ROUND(NVL(t.net_expenses, 0) / NULLIF(b.total_budget, 0) * 100, 2), 0) AS budget_utilisation_pct
FROM monthly_bud b
LEFT JOIN monthly_txns t
    ON b.budget_year = t.txn_year
   AND b.budget_month = t.txn_month;

-- 3. Category-wise Monthly Budget vs Actual View
CREATE OR REPLACE VIEW vw_category_budget_vs_actual AS
SELECT
    b.budget_id,
    b.budget_year AS year,
    b.budget_month AS month,
    TO_CHAR(b.budget_year) || '-' || LPAD(TO_CHAR(b.budget_month), 2, '0') AS year_month,
    c.category_id,
    c.category_name,
    b.monthly_budget_limit,
    NVL(ROUND(SUM(CASE
        WHEN t.transaction_type = 'Expense' THEN t.amount
        WHEN t.transaction_type = 'Refund'  THEN -t.amount
        ELSE 0 END), 2), 0) AS actual_spend,
    ROUND(b.monthly_budget_limit - NVL(SUM(CASE
        WHEN t.transaction_type = 'Expense' THEN t.amount
        WHEN t.transaction_type = 'Refund'  THEN -t.amount
        ELSE 0 END), 0), 2) AS variance,
    GREATEST(0, NVL(ROUND(NVL(SUM(CASE
        WHEN t.transaction_type = 'Expense' THEN t.amount
        WHEN t.transaction_type = 'Refund'  THEN -t.amount
        ELSE 0 END), 0) / NULLIF(b.monthly_budget_limit, 0) * 100, 2), 0)) AS utilisation_pct,
    CASE
        WHEN NVL(SUM(CASE
            WHEN t.transaction_type = 'Expense' THEN t.amount
            WHEN t.transaction_type = 'Refund'  THEN -t.amount
            ELSE 0 END), 0) > b.monthly_budget_limit THEN 'BREACHED'
        WHEN NVL(SUM(CASE
            WHEN t.transaction_type = 'Expense' THEN t.amount
            WHEN t.transaction_type = 'Refund'  THEN -t.amount
            ELSE 0 END), 0) >= b.monthly_budget_limit * 0.80 THEN 'WARNING'
        ELSE 'ON_TRACK'
    END AS budget_status
FROM monthly_budgets b
INNER JOIN categories c ON b.category_id = c.category_id
LEFT JOIN transactions t
    ON t.category_id = b.category_id
   AND EXTRACT(YEAR FROM t.transaction_date) = b.budget_year
   AND EXTRACT(MONTH FROM t.transaction_date) = b.budget_month
   AND t.transaction_type IN ('Expense', 'Refund')
GROUP BY
    b.budget_id, b.budget_year, b.budget_month,
    c.category_id, c.category_name, b.monthly_budget_limit;

-- 4. Payment Method Analysis View
CREATE OR REPLACE VIEW vw_payment_analysis AS
SELECT
    pm.payment_method_id,
    pm.payment_method_name,
    pm.method_group,
    COUNT(t.transaction_id) AS transaction_count,
    ROUND(SUM(t.amount), 2) AS total_spend,
    ROUND(AVG(t.amount), 2) AS avg_transaction,
    NVL(ROUND(SUM(t.amount) * 100.0 / NULLIF(
        (SELECT SUM(amount) FROM transactions WHERE transaction_type = 'Expense'), 0
    ), 2), 0) AS spend_share_pct
FROM transactions t
INNER JOIN payment_methods pm ON t.payment_method_id = pm.payment_method_id
WHERE t.transaction_type = 'Expense'
GROUP BY pm.payment_method_id, pm.payment_method_name, pm.method_group;

-- 5. Top Spending Categories View
CREATE OR REPLACE VIEW vw_top_spending_categories AS
SELECT
    c.category_id,
    c.category_name,
    COUNT(t.transaction_id) AS transaction_count,
    ROUND(SUM(CASE
        WHEN t.transaction_type = 'Expense' THEN t.amount
        WHEN t.transaction_type = 'Refund'  THEN -t.amount
        ELSE 0 END), 2) AS total_net_spend,
    DENSE_RANK() OVER (
        ORDER BY SUM(CASE
            WHEN t.transaction_type = 'Expense' THEN t.amount
            WHEN t.transaction_type = 'Refund'  THEN -t.amount
            ELSE 0 END) DESC
    ) AS spend_rank
FROM transactions t
INNER JOIN categories c ON t.category_id = c.category_id
WHERE t.transaction_type IN ('Expense', 'Refund')
GROUP BY c.category_id, c.category_name;

PROMPT [OK] Oracle analytical views created successfully.
