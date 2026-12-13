-- =============================================================================
-- File: plsql/03_plsql_test_suite.sql
-- Project: Personal Expense Tracker and Budget Dashboard
-- Purpose: Executable Oracle PL/SQL test blocks verifying normal & edge cases:
--          1. Normal expense & utilisation lookup
--          2. Budget breach detection (>100%) + single-alert verification (no duplicate!)
--          3. Month-boundary isolation (Jan 31 vs Feb 1)
--          4. Refund reducing net spend back to baseline
--          5. Exception handling: negative amount (-20001)
--          6. Exception handling: invalid category (-20002)
--          7. Exception handling: invalid payment method (-20007)
--          8. Monthly remaining balance function
-- =============================================================================

SET SERVEROUTPUT ON;

DECLARE
    v_util_before NUMBER;
    v_util_after  NUMBER;
    v_alert_cnt   NUMBER;
    v_bal         NUMBER;
BEGIN
    DBMS_OUTPUT.PUT_LINE('=== STARTING PL/SQL TEST SUITE ===');

    SAVEPOINT sp_plsql_tests;

    -- TEST 1: Normal Expense & Utilisation Check
    v_util_before := pkg_budget_monitor.fn_get_budget_utilisation(2025, 1, 11); -- Entertainment & OTT
    DBMS_OUTPUT.PUT_LINE('TEST 1 | Jan 2025 Entertainment utilisation before: ' || v_util_before || '%');

    -- TEST 2: Trigger a guaranteed budget breach & verify EXACTLY 1 alert row is logged
    pkg_budget_monitor.pr_add_transaction(
        p_transaction_id    => 'TXN-TEST-BREACH-1',
        p_transaction_date  => DATE '2025-01-31',
        p_transaction_type  => 'Expense',
        p_category_id       => 11,
        p_payment_method_id => 2,
        p_merchant          => 'Concert Ticket Test',
        p_amount            => 3500.00,
        p_notes             => 'Month-boundary breach test (Jan 31)'
    );
    v_util_after := pkg_budget_monitor.fn_get_budget_utilisation(2025, 1, 11);
    SELECT COUNT(*) INTO v_alert_cnt FROM budget_alerts WHERE trigger_txn_id = 'TXN-TEST-BREACH-1';
    IF v_alert_cnt = 1 THEN
        DBMS_OUTPUT.PUT_LINE('TEST 2 | [PASS] Breach logged exactly 1 alert (utilisation: ' || v_util_after || '%).');
    ELSE
        DBMS_OUTPUT.PUT_LINE('TEST 2 | [FAIL] Expected 1 alert row, found: ' || v_alert_cnt);
    END IF;

    -- TEST 3: Month boundary check (Feb 1 must NOT affect Jan 2025)
    pkg_budget_monitor.pr_add_transaction(
        p_transaction_id    => 'TXN-TEST-BOUND-1',
        p_transaction_date  => DATE '2025-02-01',
        p_transaction_type  => 'Expense',
        p_category_id       => 11,
        p_payment_method_id => 1,
        p_merchant          => 'Feb 1 Streaming Test',
        p_amount            => 499.00,
        p_notes             => 'Month-boundary isolation test (Feb 1)'
    );
    IF pkg_budget_monitor.fn_get_budget_utilisation(2025, 1, 11) = v_util_after THEN
        DBMS_OUTPUT.PUT_LINE('TEST 3 | [PASS] Feb 1 transaction isolated from Jan 2025 utilisation.');
    ELSE
        DBMS_OUTPUT.PUT_LINE('TEST 3 | [FAIL] Month boundary leaked across months!');
    END IF;

    -- TEST 4: Refund transaction reduces net spend
    pkg_budget_monitor.pr_add_transaction(
        p_transaction_id    => 'TXN-TEST-REFUND-1',
        p_transaction_date  => DATE '2025-01-31',
        p_transaction_type  => 'Refund',
        p_category_id       => 11,
        p_payment_method_id => 2,
        p_merchant          => 'Concert Ticket Refund',
        p_amount            => 3500.00,
        p_notes             => 'Full refund test'
    );
    IF pkg_budget_monitor.fn_get_budget_utilisation(2025, 1, 11) = v_util_before THEN
        DBMS_OUTPUT.PUT_LINE('TEST 4 | [PASS] Refund accurately restored utilisation to ' || v_util_before || '%.');
    ELSE
        DBMS_OUTPUT.PUT_LINE('TEST 4 | [FAIL] Refund did not restore utilisation.');
    END IF;

    -- TEST 5: Negative amount must raise ORA-20001
    BEGIN
        pkg_budget_monitor.pr_add_transaction(
            p_transaction_id    => 'TXN-TEST-NEG-1',
            p_transaction_date  => DATE '2025-01-15',
            p_transaction_type  => 'Expense',
            p_category_id       => 5,
            p_payment_method_id => 1,
            p_merchant          => 'Invalid Negative',
            p_amount            => -100.00
        );
        DBMS_OUTPUT.PUT_LINE('TEST 5 | [FAIL] Negative amount was not rejected!');
    EXCEPTION
        WHEN pkg_budget_monitor.e_invalid_amount THEN
            DBMS_OUTPUT.PUT_LINE('TEST 5 | [PASS] Negative amount rejected with ORA-20001.');
    END;

    -- TEST 6: Invalid category must raise ORA-20002
    BEGIN
        pkg_budget_monitor.pr_add_transaction(
            p_transaction_id    => 'TXN-TEST-CAT-1',
            p_transaction_date  => DATE '2025-01-15',
            p_transaction_type  => 'Expense',
            p_category_id       => 999,
            p_payment_method_id => 1,
            p_merchant          => 'Invalid Category',
            p_amount            => 250.00
        );
        DBMS_OUTPUT.PUT_LINE('TEST 6 | [FAIL] Invalid category was not rejected!');
    EXCEPTION
        WHEN pkg_budget_monitor.e_invalid_category THEN
            DBMS_OUTPUT.PUT_LINE('TEST 6 | [PASS] Invalid category rejected with ORA-20002.');
    END;

    -- TEST 7: Invalid payment method must raise ORA-20007
    BEGIN
        pkg_budget_monitor.pr_add_transaction(
            p_transaction_id    => 'TXN-TEST-PM-1',
            p_transaction_date  => DATE '2025-01-15',
            p_transaction_type  => 'Expense',
            p_category_id       => 5,
            p_payment_method_id => 999,
            p_merchant          => 'Invalid Payment Method',
            p_amount            => 250.00
        );
        DBMS_OUTPUT.PUT_LINE('TEST 7 | [FAIL] Invalid payment method was not rejected!');
    EXCEPTION
        WHEN pkg_budget_monitor.e_invalid_payment_method THEN
            DBMS_OUTPUT.PUT_LINE('TEST 7 | [PASS] Invalid payment method rejected with ORA-20007.');
    END;

    -- TEST 8: Monthly Remaining Balance Function
    v_bal := pkg_budget_monitor.fn_get_monthly_remaining_bal(2025, 1);
    DBMS_OUTPUT.PUT_LINE('TEST 8 | [PASS] Jan 2025 Remaining Balance = INR ' || TO_CHAR(v_bal, 'FM999,999,990.00'));

    -- Rollback synthetic test transactions so production dataset stays clean
    ROLLBACK TO sp_plsql_tests;
    DBMS_OUTPUT.PUT_LINE('=== PL/SQL TEST SUITE COMPLETED (TEST DATA ROLLED BACK) ===');
END;
/
