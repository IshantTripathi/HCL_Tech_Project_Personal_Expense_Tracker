-- =============================================================================
-- File: plsql/02_budget_alert_trigger.sql
-- Project: Personal Expense Tracker and Budget Dashboard
-- Purpose: Compound Trigger to automatically detect budget breaches on any
--          direct INSERT or UPDATE into TRANSACTIONS without causing Oracle's
--          ORA-04091 mutating-table error, while respecting pkg_budget_monitor's
--          g_suppress_trigger guard to avoid duplicate alerts.
-- =============================================================================

CREATE OR REPLACE TRIGGER trg_check_budget_breach
FOR INSERT OR UPDATE OF amount, category_id, transaction_date, transaction_type
ON transactions
COMPOUND TRIGGER

    TYPE t_cat_period IS RECORD (
        txn_year    NUMBER(4),
        txn_month   NUMBER(2),
        category_id NUMBER(5),
        txn_id      VARCHAR2(20)
    );
    TYPE t_cat_period_list IS TABLE OF t_cat_period INDEX BY PLS_INTEGER;
    g_affected t_cat_period_list;

    AFTER EACH ROW IS
        v_idx PLS_INTEGER;
    BEGIN
        IF NOT pkg_budget_monitor.g_suppress_trigger
           AND :NEW.transaction_type IN ('Expense', 'Refund') THEN
            v_idx := g_affected.COUNT + 1;
            g_affected(v_idx).txn_year    := EXTRACT(YEAR FROM :NEW.transaction_date);
            g_affected(v_idx).txn_month   := EXTRACT(MONTH FROM :NEW.transaction_date);
            g_affected(v_idx).category_id := :NEW.category_id;
            g_affected(v_idx).txn_id      := :NEW.transaction_id;
        END IF;
    END AFTER EACH ROW;

    AFTER STATEMENT IS
    BEGIN
        FOR i IN 1 .. g_affected.COUNT LOOP
            pkg_budget_monitor.pr_check_category_budget(
                p_year        => g_affected(i).txn_year,
                p_month       => g_affected(i).txn_month,
                p_category_id => g_affected(i).category_id,
                p_txn_id      => g_affected(i).txn_id
            );
        END LOOP;
        g_affected.DELETE;
    END AFTER STATEMENT;

END trg_check_budget_breach;
/

PROMPT [OK] Compound trigger TRG_CHECK_BUDGET_BREACH compiled successfully.
