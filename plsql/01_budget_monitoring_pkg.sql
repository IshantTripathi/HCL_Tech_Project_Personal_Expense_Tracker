-- =============================================================================
-- File: plsql/01_budget_monitoring_pkg.sql
-- Project: Personal Expense Tracker and Budget Dashboard
-- Purpose: PL/SQL Package implementing monthly budget tracking, category-wise
--          budget limits, automatic breach detection, validated transaction
--          insertion, duplicate-alert prevention, and custom exception handling.
-- =============================================================================

CREATE OR REPLACE PACKAGE pkg_budget_monitor AS
    -- Custom application exceptions
    e_invalid_amount         EXCEPTION;
    e_invalid_category       EXCEPTION;
    e_invalid_txn_type       EXCEPTION;
    e_budget_not_configured  EXCEPTION;
    e_null_date              EXCEPTION;
    e_duplicate_transaction  EXCEPTION;
    e_invalid_payment_method EXCEPTION;

    PRAGMA EXCEPTION_INIT(e_invalid_amount, -20001);
    PRAGMA EXCEPTION_INIT(e_invalid_category, -20002);
    PRAGMA EXCEPTION_INIT(e_invalid_txn_type, -20003);
    PRAGMA EXCEPTION_INIT(e_budget_not_configured, -20004);
    PRAGMA EXCEPTION_INIT(e_null_date, -20005);
    PRAGMA EXCEPTION_INIT(e_duplicate_transaction, -20006);
    PRAGMA EXCEPTION_INIT(e_invalid_payment_method, -20007);

    -- Threshold constants (%)
    c_warning_threshold CONSTANT NUMBER := 80.0;
    c_breach_threshold  CONSTANT NUMBER := 100.0;

    -- Guard flag preventing duplicate alert logging between pr_add_transaction
    -- and compound trigger trg_check_budget_breach
    g_suppress_trigger  BOOLEAN := FALSE;

    -- Functions
    FUNCTION fn_get_category_spend (
        p_year        IN NUMBER,
        p_month       IN NUMBER,
        p_category_id IN NUMBER
    ) RETURN NUMBER;

    FUNCTION fn_get_budget_utilisation (
        p_year        IN NUMBER,
        p_month       IN NUMBER,
        p_category_id IN NUMBER
    ) RETURN NUMBER;

    FUNCTION fn_get_monthly_remaining_bal (
        p_year  IN NUMBER,
        p_month IN NUMBER
    ) RETURN NUMBER;

    -- Procedures
    PROCEDURE pr_check_category_budget (
        p_year        IN NUMBER,
        p_month       IN NUMBER,
        p_category_id IN NUMBER,
        p_txn_id      IN VARCHAR2 DEFAULT NULL
    );

    PROCEDURE pr_run_monthly_budget_audit (
        p_year  IN NUMBER,
        p_month IN NUMBER
    );

    PROCEDURE pr_add_transaction (
        p_transaction_id    IN VARCHAR2,
        p_transaction_date  IN DATE,
        p_transaction_type  IN VARCHAR2,
        p_category_id       IN NUMBER,
        p_payment_method_id IN NUMBER,
        p_merchant          IN VARCHAR2,
        p_amount            IN NUMBER,
        p_notes             IN VARCHAR2 DEFAULT 'No remarks'
    );
END pkg_budget_monitor;
/

CREATE OR REPLACE PACKAGE BODY pkg_budget_monitor AS

    -- -------------------------------------------------------------------------
    -- Function 1: Net spend for a category in a given year & month
    -- (Expenses add to spend; Refunds subtract from spend)
    -- -------------------------------------------------------------------------
    FUNCTION fn_get_category_spend (
        p_year        IN NUMBER,
        p_month       IN NUMBER,
        p_category_id IN NUMBER
    ) RETURN NUMBER IS
        v_net_spend NUMBER := 0;
    BEGIN
        SELECT NVL(ROUND(SUM(
            CASE
                WHEN transaction_type = 'Expense' THEN amount
                WHEN transaction_type = 'Refund'  THEN -amount
                ELSE 0
            END
        ), 2), 0)
        INTO v_net_spend
        FROM transactions
        WHERE category_id = p_category_id
          AND EXTRACT(YEAR FROM transaction_date) = p_year
          AND EXTRACT(MONTH FROM transaction_date) = p_month
          AND transaction_type IN ('Expense', 'Refund');

        RETURN v_net_spend;
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RETURN 0;
    END fn_get_category_spend;

    -- -------------------------------------------------------------------------
    -- Function 2: Budget utilisation percentage for a category/month
    -- Clamps net-refund months cleanly to 0% rather than negative percentages.
    -- -------------------------------------------------------------------------
    FUNCTION fn_get_budget_utilisation (
        p_year        IN NUMBER,
        p_month       IN NUMBER,
        p_category_id IN NUMBER
    ) RETURN NUMBER IS
        v_budget_limit NUMBER;
        v_actual_spend NUMBER;
    BEGIN
        SELECT monthly_budget_limit
        INTO v_budget_limit
        FROM monthly_budgets
        WHERE budget_year = p_year
          AND budget_month = p_month
          AND category_id = p_category_id;

        v_actual_spend := fn_get_category_spend(p_year, p_month, p_category_id);
        RETURN GREATEST(0, ROUND((v_actual_spend / v_budget_limit) * 100, 2));
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            RAISE_APPLICATION_ERROR(
                -20004,
                'No monthly budget configured for category_id=' || p_category_id ||
                ' in ' || p_year || '-' || LPAD(p_month, 2, '0')
            );
        WHEN ZERO_DIVIDE THEN
            RETURN 0;
    END fn_get_budget_utilisation;

    -- -------------------------------------------------------------------------
    -- Function 3: Monthly remaining balance (Monthly Income - Monthly Net Expense)
    -- -------------------------------------------------------------------------
    FUNCTION fn_get_monthly_remaining_bal (
        p_year  IN NUMBER,
        p_month IN NUMBER
    ) RETURN NUMBER IS
        v_remaining NUMBER := 0;
    BEGIN
        SELECT NVL(ROUND(
            SUM(CASE WHEN transaction_type = 'Income' THEN amount ELSE 0 END) -
            SUM(CASE
                WHEN transaction_type = 'Expense' THEN amount
                WHEN transaction_type = 'Refund'  THEN -amount
                ELSE 0 END),
        2), 0)
        INTO v_remaining
        FROM transactions
        WHERE EXTRACT(YEAR FROM transaction_date) = p_year
          AND EXTRACT(MONTH FROM transaction_date) = p_month;

        RETURN v_remaining;
    END fn_get_monthly_remaining_bal;

    -- -------------------------------------------------------------------------
    -- Procedure 1: Evaluate category budget & log WARNING / BREACHED alert
    -- -------------------------------------------------------------------------
    PROCEDURE pr_check_category_budget (
        p_year        IN NUMBER,
        p_month       IN NUMBER,
        p_category_id IN NUMBER,
        p_txn_id      IN VARCHAR2 DEFAULT NULL
    ) IS
        v_budget_limit  NUMBER;
        v_actual_spend  NUMBER;
        v_util_pct      NUMBER;
        v_cat_name      categories.category_name%TYPE;
        v_alert_level   VARCHAR2(15);
        v_message       VARCHAR2(400);
    BEGIN
        SELECT b.monthly_budget_limit, c.category_name
        INTO v_budget_limit, v_cat_name
        FROM monthly_budgets b
        INNER JOIN categories c ON b.category_id = c.category_id
        WHERE b.budget_year = p_year
          AND b.budget_month = p_month
          AND b.category_id = p_category_id;

        v_actual_spend := fn_get_category_spend(p_year, p_month, p_category_id);
        v_util_pct := GREATEST(0, ROUND((v_actual_spend / v_budget_limit) * 100, 2));

        IF v_util_pct > c_breach_threshold THEN
            v_alert_level := 'BREACHED';
            v_message := 'BUDGET BREACHED for ' || v_cat_name || ' (' || p_year || '-' ||
                         LPAD(p_month, 2, '0') || '): Spent INR ' || TO_CHAR(v_actual_spend, 'FM999,999,990.00') ||
                         ' vs Limit INR ' || TO_CHAR(v_budget_limit, 'FM999,999,990.00') ||
                         ' (' || TO_CHAR(v_util_pct, 'FM990.00') || '%).';
        ELSIF v_util_pct >= c_warning_threshold THEN
            v_alert_level := 'WARNING';
            v_message := 'BUDGET WARNING for ' || v_cat_name || ' (' || p_year || '-' ||
                         LPAD(p_month, 2, '0') || '): Reached ' || TO_CHAR(v_util_pct, 'FM990.00') ||
                         '% of INR ' || TO_CHAR(v_budget_limit, 'FM999,999,990.00') || ' limit.';
        ELSE
            RETURN; -- Within safe threshold (<80%), no alert required
        END IF;

        INSERT INTO budget_alerts (
            budget_year, budget_month, category_id,
            budget_limit, actual_spend, utilisation_pct,
            alert_level, trigger_txn_id, alert_message
        ) VALUES (
            p_year, p_month, p_category_id,
            v_budget_limit, v_actual_spend, v_util_pct,
            v_alert_level, p_txn_id, v_message
        );

        DBMS_OUTPUT.PUT_LINE('[ALERT - ' || v_alert_level || '] ' || v_message);

    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            -- Income categories or unbudgeted periods safely skip alert logging
            NULL;
        WHEN OTHERS THEN
            DBMS_OUTPUT.PUT_LINE('[ERROR] pr_check_category_budget failed: ' || SQLERRM);
            RAISE;
    END pr_check_category_budget;

    -- -------------------------------------------------------------------------
    -- Procedure 2: Idempotent audit of all budgeted categories for an entire month
    -- -------------------------------------------------------------------------
    PROCEDURE pr_run_monthly_budget_audit (
        p_year  IN NUMBER,
        p_month IN NUMBER
    ) IS
        CURSOR cur_budgets IS
            SELECT category_id
            FROM monthly_budgets
            WHERE budget_year = p_year
              AND budget_month = p_month
            ORDER BY category_id;
        v_checked_count NUMBER := 0;
    BEGIN
        -- Clear previous batch audit alerts for this period so re-runs are idempotent
        DELETE FROM budget_alerts
        WHERE budget_year = p_year
          AND budget_month = p_month
          AND trigger_txn_id = 'MONTHLY_AUDIT';

        DBMS_OUTPUT.PUT_LINE('=== Running Monthly Budget Audit for ' || p_year || '-' || LPAD(p_month, 2, '0') || ' ===');
        FOR rec IN cur_budgets LOOP
            pr_check_category_budget(p_year, p_month, rec.category_id, 'MONTHLY_AUDIT');
            v_checked_count := v_checked_count + 1;
        END LOOP;
        DBMS_OUTPUT.PUT_LINE('Audit complete. Categories evaluated: ' || v_checked_count);
    END pr_run_monthly_budget_audit;

    -- -------------------------------------------------------------------------
    -- Procedure 3: Validated Transaction Insertion with Exception Handling
    -- -------------------------------------------------------------------------
    PROCEDURE pr_add_transaction (
        p_transaction_id    IN VARCHAR2,
        p_transaction_date  IN DATE,
        p_transaction_type  IN VARCHAR2,
        p_category_id       IN NUMBER,
        p_payment_method_id IN NUMBER,
        p_merchant          IN VARCHAR2,
        p_amount            IN NUMBER,
        p_notes             IN VARCHAR2 DEFAULT 'No remarks'
    ) IS
        v_cat_type categories.category_type%TYPE;
        v_pm_cnt   NUMBER := 0;
    BEGIN
        -- Validate inputs before DML
        IF p_transaction_date IS NULL THEN
            RAISE_APPLICATION_ERROR(-20005, 'Transaction date cannot be NULL.');
        END IF;

        IF p_amount IS NULL OR p_amount <= 0 THEN
            RAISE_APPLICATION_ERROR(-20001, 'Transaction amount must be strictly positive (> 0).');
        END IF;

        IF p_transaction_type IS NULL OR p_transaction_type NOT IN ('Income', 'Expense', 'Refund') THEN
            RAISE_APPLICATION_ERROR(-20003, 'Invalid transaction_type: ' || NVL(p_transaction_type, 'NULL'));
        END IF;

        BEGIN
            SELECT category_type
            INTO v_cat_type
            FROM categories
            WHERE category_id = p_category_id;
        EXCEPTION
            WHEN NO_DATA_FOUND THEN
                RAISE_APPLICATION_ERROR(-20002, 'Category ID ' || NVL(TO_CHAR(p_category_id), 'NULL') || ' does not exist.');
        END;

        SELECT COUNT(*)
        INTO v_pm_cnt
        FROM payment_methods
        WHERE payment_method_id = p_payment_method_id;

        IF v_pm_cnt = 0 THEN
            RAISE_APPLICATION_ERROR(-20007, 'Payment Method ID ' || NVL(TO_CHAR(p_payment_method_id), 'NULL') || ' does not exist.');
        END IF;

        IF p_transaction_type = 'Income' AND v_cat_type <> 'Income' THEN
            RAISE_APPLICATION_ERROR(-20002, 'Income transaction cannot use Expense category_id=' || p_category_id);
        ELSIF p_transaction_type IN ('Expense', 'Refund') AND v_cat_type <> 'Expense' THEN
            RAISE_APPLICATION_ERROR(-20002, p_transaction_type || ' transaction cannot use Income category_id=' || p_category_id);
        END IF;

        -- Suppress compound trigger during procedure-managed insert to prevent duplicate alerts
        g_suppress_trigger := TRUE;
        BEGIN
            INSERT INTO transactions (
                transaction_id, transaction_date, transaction_type,
                category_id, payment_method_id, merchant, amount, notes
            ) VALUES (
                p_transaction_id, p_transaction_date, p_transaction_type,
                p_category_id, p_payment_method_id, NVL(TRIM(p_merchant), 'Unspecified Merchant'),
                ROUND(p_amount, 2), NVL(p_notes, 'No remarks')
            );
            g_suppress_trigger := FALSE;
        EXCEPTION
            WHEN OTHERS THEN
                g_suppress_trigger := FALSE;
                RAISE;
        END;

        -- Single deterministic budget evaluation for Expense/Refund entries
        IF p_transaction_type IN ('Expense', 'Refund') THEN
            pr_check_category_budget(
                p_year        => EXTRACT(YEAR FROM p_transaction_date),
                p_month       => EXTRACT(MONTH FROM p_transaction_date),
                p_category_id => p_category_id,
                p_txn_id      => p_transaction_id
            );
        END IF;

    EXCEPTION
        WHEN DUP_VAL_ON_INDEX THEN
            g_suppress_trigger := FALSE;
            RAISE_APPLICATION_ERROR(-20006, 'Duplicate transaction_id detected: ' || p_transaction_id);
        WHEN OTHERS THEN
            g_suppress_trigger := FALSE;
            DBMS_OUTPUT.PUT_LINE('[ERROR] pr_add_transaction failed: ' || SQLERRM);
            RAISE;
    END pr_add_transaction;

END pkg_budget_monitor;
/

PROMPT [OK] Package PKG_BUDGET_MONITOR compiled successfully.
