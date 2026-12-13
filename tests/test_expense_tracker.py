"""
Phase 6: Comprehensive Automated QA & Edge-Case Test Suite.

Covers all 9 required scenarios plus cross-layer data consistency:
  1. Empty datasets
  2. Missing values (recoverable & unrecoverable)
  3. Duplicate transactions
  4. Negative & zero amounts
  5. Refund transactions (accounting accuracy)
  6. Invalid dates
  7. Monthly budget exceeded (ON_TRACK / WARNING / BREACHED thresholds)
  8. Transactions at month boundaries (Jan 31 vs Feb 1)
  9. Incorrect database connections (Oracle loader error handling)
 10. Production dataset volume (>=500 clean rows) & Python-vs-SQL reconciliation
"""

import sqlite3
import sys
import unittest
from pathlib import Path
import pandas as pd

# Allow importing from python/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "python"))

import config
from importlib import import_module

clean_mod = import_module("02_clean_and_eda")
oracle_mod = import_module("04_oracle_loader")


class TestExpenseTrackerQA(unittest.TestCase):
    """End-to-end unit and integration tests for Personal Expense Tracker."""

    def test_01_empty_dataset(self):
        """Cleaning pipeline handles completely empty DataFrames gracefully."""
        empty_df = pd.DataFrame(columns=clean_mod.REQUIRED_COLUMNS)
        df_clean, df_rej, metrics = clean_mod.clean_transactions(empty_df)
        self.assertTrue(df_clean.empty)
        self.assertTrue(df_rej.empty)
        self.assertEqual(metrics["raw_row_count"], 0)
        self.assertEqual(metrics["clean_row_count"], 0)

    def test_02_missing_values(self):
        """Recoverable nulls (payment_method, notes) are imputed; critical nulls (amount, category) are rejected."""
        df_raw = pd.DataFrame([
            {
                "transaction_id": "TXN-M1", "transaction_date": "2025-04-10",
                "transaction_type": "Expense", "category": "Groceries",
                "payment_method": None, "merchant": "Blinkit", "amount": 500.0, "notes": None,
            },
            {
                "transaction_id": "TXN-M2", "transaction_date": "2025-04-11",
                "transaction_type": "Expense", "category": "Groceries",
                "payment_method": "UPI", "merchant": "BigBasket", "amount": None, "notes": "Missing amt",
            },
            {
                "transaction_id": "TXN-M3", "transaction_date": "2025-04-12",
                "transaction_type": "Expense", "category": None,
                "payment_method": "UPI", "merchant": "Unknown", "amount": 300.0, "notes": "Missing cat",
            },
        ])
        df_clean, df_rej, metrics = clean_mod.clean_transactions(df_raw)
        self.assertEqual(len(df_clean), 1)
        self.assertEqual(len(df_rej), 2)
        self.assertEqual(df_clean.iloc[0]["payment_method"], "UPI")
        self.assertEqual(df_clean.iloc[0]["notes"], "No remarks")
        self.assertEqual(metrics["missing_payment_imputed"], 1)

    def test_03_duplicate_transactions(self):
        """Exact duplicate transactions are removed, retaining only the first occurrence."""
        row = {
            "transaction_id": "TXN-DUP1", "transaction_date": "2025-05-05",
            "transaction_type": "Expense", "category": "Dining & Cafes",
            "payment_method": "UPI", "merchant": "Zomato", "amount": 420.0, "notes": "Lunch",
        }
        df_raw = pd.DataFrame([row, row, row])
        df_clean, df_rej, metrics = clean_mod.clean_transactions(df_raw)
        self.assertEqual(len(df_clean), 1)
        self.assertEqual(len(df_rej), 0)
        self.assertEqual(metrics["exact_duplicates_removed"], 2)

    def test_04_negative_and_zero_amounts(self):
        """Negative and zero transaction amounts are quarantined to rejected_records."""
        df_raw = pd.DataFrame([
            {
                "transaction_id": "TXN-N1", "transaction_date": "2025-06-01",
                "transaction_type": "Expense", "category": "Groceries",
                "payment_method": "UPI", "merchant": "DMart", "amount": -250.0, "notes": "Neg",
            },
            {
                "transaction_id": "TXN-N2", "transaction_date": "2025-06-02",
                "transaction_type": "Income", "category": "Salary",
                "payment_method": "Net Banking", "merchant": "Employer", "amount": 0.0, "notes": "Zero",
            },
        ])
        df_clean, df_rej, metrics = clean_mod.clean_transactions(df_raw)
        self.assertEqual(len(df_clean), 0)
        self.assertEqual(len(df_rej), 2)
        self.assertEqual(metrics["rejected_missing_or_invalid_amount"], 2)

    def test_05_refund_transactions(self):
        """Refunds reduce net_expense_impact and increase remaining balance without inflating income."""
        df_raw = pd.DataFrame([
            {
                "transaction_id": "TXN-R0", "transaction_date": "2025-07-01",
                "transaction_type": "Income", "category": "Salary",
                "payment_method": "Net Banking", "merchant": "Corp", "amount": 50000.0, "notes": "Salary",
            },
            {
                "transaction_id": "TXN-R1", "transaction_date": "2025-07-10",
                "transaction_type": "Expense", "category": "Shopping & Apparel",
                "payment_method": "Credit Card", "merchant": "Myntra", "amount": 4000.0, "notes": "Jacket",
            },
            {
                "transaction_id": "TXN-R2", "transaction_date": "2025-07-15",
                "transaction_type": "Refund", "category": "Shopping & Apparel",
                "payment_method": "Credit Card", "merchant": "Myntra", "amount": 1500.0, "notes": "Partial return",
            },
        ])
        df_clean, _, _ = clean_mod.clean_transactions(df_raw)
        _, _, _, budgets = clean_mod.build_dimension_and_budget_tables(2025)
        summaries = clean_mod.compute_analytical_summaries(df_clean, budgets)
        kpis = summaries["kpi_summary"].set_index("metric")["value"].to_dict()

        self.assertEqual(kpis["Total Income"], 50000.0)
        self.assertEqual(kpis["Gross Expenses"], 4000.0)
        self.assertEqual(kpis["Total Refunds"], 1500.0)
        self.assertEqual(kpis["Total Net Expenses"], 2500.0)
        self.assertEqual(kpis["Remaining Balance"], 47500.0)

    def test_06_invalid_dates(self):
        """Non-existent calendar dates (Feb 30) and malformed strings are rejected."""
        df_raw = pd.DataFrame([
            {
                "transaction_id": "TXN-D1", "transaction_date": "2025-02-30",
                "transaction_type": "Expense", "category": "Groceries",
                "payment_method": "UPI", "merchant": "Blinkit", "amount": 400.0, "notes": "Bad date",
            },
            {
                "transaction_id": "TXN-D2", "transaction_date": "invalid-date",
                "transaction_type": "Expense", "category": "Groceries",
                "payment_method": "UPI", "merchant": "Blinkit", "amount": 400.0, "notes": "Bad string",
            },
        ])
        df_clean, df_rej, metrics = clean_mod.clean_transactions(df_raw)
        self.assertEqual(len(df_clean), 0)
        self.assertEqual(len(df_rej), 2)
        self.assertEqual(metrics["rejected_invalid_date"], 2)

    def test_07_monthly_budget_exceeded_and_thresholds(self):
        """Verify ON_TRACK (<80%), WARNING (80-100%), and BREACHED (>100%) classification."""
        # Entertainment limit = 2500 (Jan: 1000 -> 40% ON_TRACK; Feb: 2100 -> 84% WARNING; Mar: 3000 -> 120% BREACHED)
        df_raw = pd.DataFrame([
            {
                "transaction_id": "TXN-B1", "transaction_date": "2025-01-15",
                "transaction_type": "Expense", "category": "Entertainment & OTT",
                "payment_method": "UPI", "merchant": "Netflix", "amount": 1000.0, "notes": "Safe",
            },
            {
                "transaction_id": "TXN-B2", "transaction_date": "2025-02-15",
                "transaction_type": "Expense", "category": "Entertainment & OTT",
                "payment_method": "UPI", "merchant": "PVR", "amount": 2100.0, "notes": "Warn",
            },
            {
                "transaction_id": "TXN-B3", "transaction_date": "2025-03-15",
                "transaction_type": "Expense", "category": "Entertainment & OTT",
                "payment_method": "Credit Card", "merchant": "Concert", "amount": 3000.0, "notes": "Breach",
            },
        ])
        df_clean, _, _ = clean_mod.clean_transactions(df_raw)
        _, _, _, budgets = clean_mod.build_dimension_and_budget_tables(2025)
        bva = clean_mod.compute_analytical_summaries(df_clean, budgets)["category_budget_vs_actual"]
        ent = bva[bva["category_name"] == "Entertainment & OTT"].set_index("budget_month")

        self.assertEqual(ent.loc[1, "budget_status"], "ON_TRACK")
        self.assertEqual(ent.loc[2, "budget_status"], "WARNING")
        self.assertEqual(ent.loc[3, "budget_status"], "BREACHED")
        self.assertAlmostEqual(ent.loc[3, "utilisation_pct"], 120.0, places=2)

    def test_08_month_boundary_transactions(self):
        """Transactions on Jan 31 and Feb 1 are strictly isolated into their respective months."""
        df_raw = pd.DataFrame([
            {
                "transaction_id": "TXN-MB1", "transaction_date": "2025-01-31",
                "transaction_type": "Expense", "category": "Healthcare",
                "payment_method": "UPI", "merchant": "Apollo", "amount": 1200.0, "notes": "Jan end",
            },
            {
                "transaction_id": "TXN-MB2", "transaction_date": "2025-02-01",
                "transaction_type": "Expense", "category": "Healthcare",
                "payment_method": "UPI", "merchant": "Apollo", "amount": 800.0, "notes": "Feb start",
            },
        ])
        df_clean, _, _ = clean_mod.clean_transactions(df_raw)
        _, _, _, budgets = clean_mod.build_dimension_and_budget_tables(2025)
        bva = clean_mod.compute_analytical_summaries(df_clean, budgets)["category_budget_vs_actual"]
        hc = bva[bva["category_name"] == "Healthcare"].set_index("budget_month")

        self.assertEqual(hc.loc[1, "actual_spend"], 1200.0)
        self.assertEqual(hc.loc[2, "actual_spend"], 800.0)

    def test_09_incorrect_database_connection(self):
        """Oracle connector raises OracleConnectionError cleanly for empty or invalid configs."""
        empty_cfg = oracle_mod.OracleConnectionConfig(user="", password="", dsn="")
        with self.assertRaises(oracle_mod.OracleConnectionError):
            oracle_mod.connect_to_oracle(empty_cfg)

        bad_cfg = oracle_mod.OracleConnectionConfig(user="invalid_user", password="wrong", dsn="127.0.0.1:1521/INVALID")
        with self.assertRaises(oracle_mod.OracleConnectionError):
            oracle_mod.connect_to_oracle(bad_cfg)

    def test_10_production_volume_and_cross_layer_reconciliation(self):
        """Verify >=500 clean rows and exact 0.00 INR match between Pandas exports and SQLite views."""
        df_clean = pd.read_csv(config.CLEAN_TRANSACTIONS_CSV)
        self.assertGreaterEqual(len(df_clean), 500, "Dataset must have at least 500 clean records.")
        self.assertEqual(int(df_clean.isna().sum().sum()), 0, "Cleaned dataset must have zero nulls.")

        py_kpis = pd.read_csv(config.EXPORT_DATA_DIR / "kpi_summary.csv").set_index("metric")["value"].to_dict()
        conn = sqlite3.connect(config.SQLITE_DB_PATH)
        sql_kpis = pd.read_sql_query("SELECT * FROM vw_kpi_overview", conn).iloc[0].to_dict()
        conn.close()

        self.assertAlmostEqual(py_kpis["Total Income"], sql_kpis["total_income"], places=2)
        self.assertAlmostEqual(py_kpis["Total Net Expenses"], sql_kpis["total_net_expenses"], places=2)
        self.assertAlmostEqual(py_kpis["Remaining Balance"], sql_kpis["remaining_balance"], places=2)
        self.assertAlmostEqual(py_kpis["Monthly Budget Utilisation (%)"], sql_kpis["budget_utilisation_pct"], places=2)



    def test_11_deterministic_reproducibility(self):
        """Running raw data generation twice with the same seed yields byte-identical DataFrames."""
        gen_mod = import_module("01_generate_raw_data")
        df_a = gen_mod.generate_raw_dataset(seed=42)
        df_b = gen_mod.generate_raw_dataset(seed=42)
        pd.testing.assert_frame_equal(df_a, df_b)

    def test_12_oracle_script_parser_and_rollback(self):
        """Verify Oracle SQL/PLSQL parser strips SQL*Plus directives, extracts blocks, and rolls back on failure."""
        for script_path in oracle_mod.EXECUTION_ORDER:
            self.assertTrue(script_path.exists(), f"Missing Oracle script: {script_path}")
            stmts = oracle_mod.parse_oracle_script(script_path.read_text(encoding="utf-8"))
            self.assertGreater(len(stmts), 0, f"Parser returned 0 statements for {script_path.name}")
            for s in stmts:
                self.assertFalse(s.upper().startswith("PROMPT"), f"SQL*Plus PROMPT leaked in {script_path.name}")
                self.assertFalse(s.upper().startswith("SET DEFINE"), f"SQL*Plus SET leaked in {script_path.name}")

        # Verify PKG_BUDGET_MONITOR parses cleanly into exactly 2 PL/SQL blocks (spec + body)
        pkg_stmts = oracle_mod.parse_oracle_script(
            (config.PLSQL_DIR / "01_budget_monitoring_pkg.sql").read_text(encoding="utf-8")
        )
        self.assertEqual(len(pkg_stmts), 2)

        # Verify transaction rollback on simulated Oracle execution error using mock connection
        class MockCursor:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def execute(self, stmt): raise RuntimeError("ORA-00942 simulated error")

        class MockConn:
            def __init__(self): self.rolled_back = False; self.committed = False
            def cursor(self): return MockCursor()
            def rollback(self): self.rolled_back = True
            def commit(self): self.committed = True

        mock_conn = MockConn()
        with self.assertRaises(oracle_mod.OracleExecutionError):
            oracle_mod.execute_script_file(mock_conn, config.SQL_DIR / "01_oracle_schema.sql")
        self.assertTrue(mock_conn.rolled_back)
        self.assertFalse(mock_conn.committed)

    def test_13_web_dashboard_integrity(self):
        """Verify generated web dashboard embeds live data with all 4 filters, KPIs, and 6 charts."""
        html = (config.WEB_DASHBOARD_DIR / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("__TXNS_JSON__", html)
        self.assertNotIn("__BUDGETS_JSON__", html)
        for dom_id in ["fYear", "fMonth", "fCategory", "fPayment", "kpiGrid",
                       "chartTrend", "chartDonut", "chartIncExp", "chartPayment", "chartTopCat", "chartBvA"]:
            self.assertIn(f'id="{dom_id}"', html, f"Missing dashboard element: {dom_id}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
