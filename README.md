# Personal Expense Tracker & Budget Dashboard

An end-to-end **Data Analytics & Database Engineering** project combining **Python (Pandas, NumPy, Matplotlib)**, **Oracle SQL**, **PL/SQL**, **Power BI (Star Schema + DAX)**, and an **interactive HTML/CSS/JS dashboard**—audited, tested (`13/13` automated tests), and reconciled to `₹0.00` variance across Python and SQL layers.

## Verified FY 2025 Metrics

| Metric | Verified Value |
| :--- | ---: |
| Raw Records → Verified Clean Records | 652 → **637** (8 duplicates removed, 7 invalid quarantined) |
| **Total Income** | **₹9,40,152.99** |
| **Total Net Expenses** (Gross ₹7,20,132.31 − Refunds ₹5,188.28) | **₹7,14,944.03** |
| **Remaining Balance / Net Savings** | **₹2,25,208.96** (23.95% Savings Rate) |
| **Annual Budget Utilisation** (vs ₹6,96,000.00 Budget) | **102.72%** (45 Breached & 41 Warning alerts logged) |
| **Automated QA Test Suite** | **13 / 13 Passing** (`tests/test_expense_tracker.py`) |

## Quick Start (Windows, macOS & Linux)

```bash
# 1. Install dependencies
python -m pip install -r requirements.txt

# 2. Run full ETL, EDA, SQLite reconciliation & dashboard build
python python/01_generate_raw_data.py
python python/02_clean_and_eda.py
python python/03_verify_sql_and_budget_engine.py
python python/05_build_web_dashboard.py

# 3. Run all 13 automated unit & integration tests
python -m unittest discover -s tests -v
```
*(Use `python3` instead of `python` on macOS/Linux if required.)*

## Oracle Database Deployment (External Runtime)

```bash
pip install oracledb
# Set ORACLE_USER, ORACLE_PASSWORD, ORACLE_DSN, then deploy in dependency order:
python python/04_oracle_loader.py --execute
```

## Transparent External Dependencies (Manual Steps)

1. **Native Oracle Database Execution:** Oracle Database XE/23ai Free and `oracledb` are not installed in the build environment. All Oracle SQL (`sql/`) and PL/SQL (`plsql/`) scripts—including `PKG_BUDGET_MONITOR`, compound trigger `TRG_CHECK_BUDGET_BREACH`, and `03_plsql_test_suite.sql`—have been syntax-audited, parser-verified, and mathematically reconciled against a local SQLite mirror (`0.00 INR` diff), but must be executed on a live Oracle instance (Oracle XE, SQL Developer, or free Oracle LiveSQL) to capture native Oracle screenshots.
2. **Power BI Desktop `.pbix` Authoring:** Power BI Desktop is Windows-only. Rather than creating a fake `.pbix`, `powerbi/` supplies verified Star Schema CSVs, `dax_measures.dax`, `theme_financial_analytics.json`, `data_model_star_schema.md`, and `powerbi_dashboard_guide.md`, complemented by the working offline HTML/JS replica at `web_dashboard/index.html`.
