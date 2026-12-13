"""
Phase 3 & 4 Verification Engine:
1. Auto-generates `sql/02_oracle_seed_data.sql` from the exact cleaned CSVs
   so Oracle DB has 100% identical data to Python & Power BI.
2. Builds a local SQLite relational mirror (`data/exports/expense_tracker_verify.db`)
   with identical tables, PKs, FKs, CHECK constraints, and analytical views.
3. Executes all analytical SQL queries and simulates the PL/SQL budget alert
   engine (`budget_alerts_log.csv`), verifying 0.00 INR discrepancy between
   Pandas calculations and SQL query results.
"""

import sqlite3
import pandas as pd

from config import (
    CLEAN_TRANSACTIONS_CSV,
    DIM_CATEGORIES_CSV,
    DIM_PAYMENT_METHODS_CSV,
    FACT_BUDGETS_CSV,
    EXPORT_DATA_DIR,
    SQL_DIR,
    SQLITE_DB_PATH,
    BUDGET_WARNING_THRESHOLD_PCT,
    BUDGET_BREACH_THRESHOLD_PCT,
    ensure_directories,
)


def sql_escape(val: str) -> str:
    return str(val).replace("'", "''")


def generate_oracle_seed_sql() -> None:
    """Generate sql/02_oracle_seed_data.sql from cleaned CSVs."""
    dim_cat = pd.read_csv(DIM_CATEGORIES_CSV, encoding="utf-8")
    dim_pm = pd.read_csv(DIM_PAYMENT_METHODS_CSV, encoding="utf-8")
    budgets = pd.read_csv(FACT_BUDGETS_CSV, encoding="utf-8")
    txns = pd.read_csv(CLEAN_TRANSACTIONS_CSV, encoding="utf-8")

    lines = [
        "-- =============================================================================",
        "-- File: sql/02_oracle_seed_data.sql",
        "-- Auto-generated from data/cleaned/*.csv by python/03_verify_sql_and_budget_engine.py",
        "-- Guarantees 100% data consistency across Python, Oracle SQL, and Power BI.",
        "-- =============================================================================",
        "SET DEFINE OFF;",
        "",
        "-- 1. Seed CATEGORIES",
    ]
    for _, r in dim_cat.iterrows():
        lim = "NULL" if pd.isna(r["default_monthly_budget"]) else f"{float(r['default_monthly_budget']):.2f}"
        lines.append(
            f"INSERT INTO categories (category_id, category_name, category_type, default_monthly_budget) "
            f"VALUES ({int(r['category_id'])}, '{sql_escape(r['category_name'])}', '{sql_escape(r['category_type'])}', {lim});"
        )

    lines.append("\n-- 2. Seed PAYMENT_METHODS")
    for _, r in dim_pm.iterrows():
        lines.append(
            f"INSERT INTO payment_methods (payment_method_id, payment_method_name, method_group) "
            f"VALUES ({int(r['payment_method_id'])}, '{sql_escape(r['payment_method_name'])}', '{sql_escape(r['method_group'])}');"
        )

    lines.append("\n-- 3. Seed MONTHLY_BUDGETS")
    for _, r in budgets.iterrows():
        lines.append(
            f"INSERT INTO monthly_budgets (budget_id, budget_year, budget_month, category_id, monthly_budget_limit) "
            f"VALUES ({int(r['budget_id'])}, {int(r['budget_year'])}, {int(r['budget_month'])}, "
            f"{int(r['category_id'])}, {float(r['monthly_budget_limit']):.2f});"
        )

    lines.append("\n-- 4. Seed TRANSACTIONS")
    for _, r in txns.iterrows():
        lines.append(
            f"INSERT INTO transactions (transaction_id, transaction_date, transaction_type, category_id, payment_method_id, merchant, amount, notes) "
            f"VALUES ('{sql_escape(r['transaction_id'])}', DATE '{r['transaction_date']}', '{sql_escape(r['transaction_type'])}', "
            f"{int(r['category_id'])}, {int(r['payment_method_id'])}, '{sql_escape(r['merchant'])}', "
            f"{float(r['amount']):.2f}, '{sql_escape(r['notes'])}');"
        )

    lines.append("\nCOMMIT;")
    lines.append("PROMPT [OK] Seeded categories, payment_methods, monthly_budgets, and transactions.")

    (SQL_DIR / "02_oracle_seed_data.sql").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"[OK] Generated Oracle seed script ({len(txns)} transactions) -> {SQL_DIR / '02_oracle_seed_data.sql'}")


def build_and_verify_sqlite_mirror() -> dict:
    """Load cleaned CSVs into SQLite mirror, verify SQL queries & budget alert logic."""
    if SQLITE_DB_PATH.exists():
        SQLITE_DB_PATH.unlink()

    conn = sqlite3.connect(SQLITE_DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")

    conn.executescript("""
        CREATE TABLE categories (
            category_id INTEGER PRIMARY KEY,
            category_name TEXT NOT NULL UNIQUE,
            category_type TEXT NOT NULL CHECK (category_type IN ('Income', 'Expense')),
            default_monthly_budget REAL CHECK (default_monthly_budget IS NULL OR default_monthly_budget > 0)
        );
        CREATE TABLE payment_methods (
            payment_method_id INTEGER PRIMARY KEY,
            payment_method_name TEXT NOT NULL UNIQUE,
            method_group TEXT NOT NULL
        );
        CREATE TABLE monthly_budgets (
            budget_id INTEGER PRIMARY KEY,
            budget_year INTEGER NOT NULL CHECK (budget_year BETWEEN 2000 AND 2100),
            budget_month INTEGER NOT NULL CHECK (budget_month BETWEEN 1 AND 12),
            category_id INTEGER NOT NULL REFERENCES categories(category_id),
            monthly_budget_limit REAL NOT NULL CHECK (monthly_budget_limit > 0),
            UNIQUE (budget_year, budget_month, category_id)
        );
        CREATE TABLE transactions (
            transaction_id TEXT PRIMARY KEY,
            transaction_date TEXT NOT NULL,
            transaction_type TEXT NOT NULL CHECK (transaction_type IN ('Income', 'Expense', 'Refund')),
            category_id INTEGER NOT NULL REFERENCES categories(category_id),
            payment_method_id INTEGER NOT NULL REFERENCES payment_methods(payment_method_id),
            merchant TEXT NOT NULL,
            amount REAL NOT NULL CHECK (amount > 0),
            notes TEXT DEFAULT 'No remarks'
        );
        CREATE TABLE budget_alerts (
            alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
            budget_year INTEGER NOT NULL,
            budget_month INTEGER NOT NULL,
            category_id INTEGER NOT NULL REFERENCES categories(category_id),
            category_name TEXT NOT NULL,
            budget_limit REAL NOT NULL,
            actual_spend REAL NOT NULL,
            utilisation_pct REAL NOT NULL,
            alert_level TEXT NOT NULL CHECK (alert_level IN ('WARNING', 'BREACHED')),
            alert_message TEXT NOT NULL
        );
    """)

    # Insert data
    dim_cat = pd.read_csv(DIM_CATEGORIES_CSV, encoding="utf-8")
    dim_pm = pd.read_csv(DIM_PAYMENT_METHODS_CSV, encoding="utf-8")
    budgets = pd.read_csv(FACT_BUDGETS_CSV, encoding="utf-8")
    txns = pd.read_csv(CLEAN_TRANSACTIONS_CSV, encoding="utf-8")

    dim_cat.to_sql("categories", conn, if_exists="append", index=False)
    dim_pm.to_sql("payment_methods", conn, if_exists="append", index=False)
    budgets[["budget_id", "budget_year", "budget_month", "category_id", "monthly_budget_limit"]].to_sql(
        "monthly_budgets", conn, if_exists="append", index=False
    )
    txns[["transaction_id", "transaction_date", "transaction_type", "category_id", "payment_method_id", "merchant", "amount", "notes"]].to_sql(
        "transactions", conn, if_exists="append", index=False
    )

    # Create equivalent SQL analytical views
    conn.executescript("""
        CREATE VIEW vw_kpi_overview AS
        WITH txn_totals AS (
            SELECT
                ROUND(SUM(CASE WHEN transaction_type = 'Income'  THEN amount ELSE 0 END), 2) AS total_income,
                ROUND(SUM(CASE WHEN transaction_type = 'Expense' THEN amount ELSE 0 END), 2) AS gross_expenses,
                ROUND(SUM(CASE WHEN transaction_type = 'Refund'  THEN amount ELSE 0 END), 2) AS total_refunds,
                ROUND(SUM(CASE
                    WHEN transaction_type = 'Expense' THEN amount
                    WHEN transaction_type = 'Refund'  THEN -amount
                    ELSE 0 END), 2) AS total_net_expenses
            FROM transactions
        ),
        budget_totals AS (
            SELECT ROUND(SUM(monthly_budget_limit), 2) AS total_annual_budget
            FROM monthly_budgets
        )
        SELECT
            t.total_income,
            t.gross_expenses,
            t.total_refunds,
            t.total_net_expenses,
            ROUND(t.total_income - t.total_net_expenses, 2) AS remaining_balance,
            MAX(0, ROUND(t.total_income - t.total_net_expenses, 2)) AS savings,
            ROUND(MAX(0, t.total_income - t.total_net_expenses) * 100.0 / NULLIF(t.total_income, 0), 2) AS savings_rate_pct,
            b.total_annual_budget,
            ROUND(t.total_net_expenses * 100.0 / NULLIF(b.total_annual_budget, 0), 2) AS budget_utilisation_pct
        FROM txn_totals t
        CROSS JOIN budget_totals b;

        CREATE VIEW vw_category_budget_vs_actual AS
        SELECT
            b.budget_id,
            b.budget_year AS year,
            b.budget_month AS month,
            printf('%04d-%02d', b.budget_year, b.budget_month) AS year_month,
            c.category_id,
            c.category_name,
            b.monthly_budget_limit,
            COALESCE(ROUND(SUM(CASE
                WHEN t.transaction_type = 'Expense' THEN t.amount
                WHEN t.transaction_type = 'Refund'  THEN -t.amount
                ELSE 0 END), 2), 0.0) AS actual_spend,
            ROUND(b.monthly_budget_limit - COALESCE(SUM(CASE
                WHEN t.transaction_type = 'Expense' THEN t.amount
                WHEN t.transaction_type = 'Refund'  THEN -t.amount
                ELSE 0 END), 0.0), 2) AS variance,
            ROUND(COALESCE(SUM(CASE
                WHEN t.transaction_type = 'Expense' THEN t.amount
                WHEN t.transaction_type = 'Refund'  THEN -t.amount
                ELSE 0 END), 0.0) * 100.0 / b.monthly_budget_limit, 2) AS utilisation_pct
        FROM monthly_budgets b
        INNER JOIN categories c ON b.category_id = c.category_id
        LEFT JOIN transactions t
            ON t.category_id = b.category_id
           AND CAST(strftime('%Y', t.transaction_date) AS INTEGER) = b.budget_year
           AND CAST(strftime('%m', t.transaction_date) AS INTEGER) = b.budget_month
           AND t.transaction_type IN ('Expense', 'Refund')
        GROUP BY b.budget_id, b.budget_year, b.budget_month, c.category_id, c.category_name, b.monthly_budget_limit;
    """)

    # Populate budget_alerts matching PL/SQL PKG_BUDGET_MONITOR.PR_RUN_MONTHLY_BUDGET_AUDIT logic
    bva_df = pd.read_sql_query("SELECT * FROM vw_category_budget_vs_actual", conn)
    alert_rows = []
    for _, r in bva_df.iterrows():
        util = float(r["utilisation_pct"])
        if util > BUDGET_BREACH_THRESHOLD_PCT:
            level = "BREACHED"
            msg = (
                f"BUDGET BREACHED for {r['category_name']} ({r['year_month']}): "
                f"Spent INR {r['actual_spend']:,.2f} vs Limit INR {r['monthly_budget_limit']:,.2f} ({util:.2f}%)."
            )
        elif util >= BUDGET_WARNING_THRESHOLD_PCT:
            level = "WARNING"
            msg = (
                f"BUDGET WARNING for {r['category_name']} ({r['year_month']}): "
                f"Reached {util:.2f}% of INR {r['monthly_budget_limit']:,.2f} limit."
            )
        else:
            continue

        conn.execute(
            """INSERT INTO budget_alerts
               (budget_year, budget_month, category_id, category_name, budget_limit, actual_spend, utilisation_pct, alert_level, alert_message)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                int(r["year"]), int(r["month"]), int(r["category_id"]), r["category_name"],
                float(r["monthly_budget_limit"]), float(r["actual_spend"]), util, level, msg,
            ),
        )
        alert_rows.append({
            "year_month": r["year_month"],
            "category_name": r["category_name"],
            "budget_limit": float(r["monthly_budget_limit"]),
            "actual_spend": float(r["actual_spend"]),
            "utilisation_pct": util,
            "alert_level": level,
            "alert_message": msg,
        })
    conn.commit()

    alerts_df = pd.DataFrame(alert_rows).sort_values(["utilisation_pct"], ascending=False)
    alerts_df.to_csv(EXPORT_DATA_DIR / "budget_alerts_log.csv", index=False, encoding="utf-8")

    # Cross-check SQL vw_kpi_overview vs Pandas kpi_summary.csv
    sql_kpi = pd.read_sql_query("SELECT * FROM vw_kpi_overview", conn).iloc[0].to_dict()
    py_kpi_df = pd.read_csv(EXPORT_DATA_DIR / "kpi_summary.csv", encoding="utf-8").set_index("metric")["value"].to_dict()

    reconciliation = {
        "total_income_diff": round(abs(sql_kpi["total_income"] - py_kpi_df["Total Income"]), 4),
        "net_expenses_diff": round(abs(sql_kpi["total_net_expenses"] - py_kpi_df["Total Net Expenses"]), 4),
        "remaining_balance_diff": round(abs(sql_kpi["remaining_balance"] - py_kpi_df["Remaining Balance"]), 4),
        "budget_util_diff": round(abs(sql_kpi["budget_utilisation_pct"] - py_kpi_df["Monthly Budget Utilisation (%)"]), 4),
        "breached_alerts_count": int((alerts_df["alert_level"] == "BREACHED").sum()),
        "warning_alerts_count": int((alerts_df["alert_level"] == "WARNING").sum()),
    }

    conn.close()

    for k, v in reconciliation.items():
        if k.endswith("_diff"):
            assert v == 0.0, f"Reconciliation failed for {k}: diff={v}"

    print("[OK] SQLite relational mirror verified with 0.00 INR discrepancy against Pandas.")
    print(f"[OK] Budget Alerts generated: {reconciliation['breached_alerts_count']} BREACHED, {reconciliation['warning_alerts_count']} WARNING -> {EXPORT_DATA_DIR / 'budget_alerts_log.csv'}")
    return reconciliation


def main() -> None:
    ensure_directories()
    generate_oracle_seed_sql()
    build_and_verify_sqlite_mirror()


if __name__ == "__main__":
    main()
