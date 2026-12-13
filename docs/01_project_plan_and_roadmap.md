# Project Plan, System Architecture & Implementation Roadmap

## 1. Project Overview
The **Personal Expense Tracker and Budget Dashboard** is an end-to-end financial data analytics engineering project built for a full calendar year of personal finance data (`FY 2025`, INR ₹). It demonstrates the complete analytics lifecycle—from synthetic raw data generation with realistic defects, automated Pandas data cleaning and validation, normalized Oracle relational database modeling, PL/SQL automated budget breach detection, Power BI Star Schema and DAX analytics, an interactive HTML/CSS/JS dashboard replica, and automated QA testing.

## 2. Problem Statement
Individuals frequently track income and expenses across fragmented channels (UPI apps, credit/debit cards, bank transfers, and cash), leading to:
- **Unnoticed budget overspending** until the end of the month.
- **Dirty transaction logs** (duplicate entries, missing payment modes, invalid dates, negative/corrupted amounts, and unadjusted refunds).
- **Zero visibility** into category-wise variance, savings rate trajectory, or seasonal spending spikes.

## 3. Core Objectives
1. Generate and clean a realistic 500+ record personal finance dataset with full auditability of quarantined invalid records.
2. Design a 3NF Oracle SQL relational schema (`CATEGORIES`, `PAYMENT_METHODS`, `MONTHLY_BUDGETS`, `TRANSACTIONS`, `BUDGET_ALERTS`) with strict referential integrity and analytical views.
3. Implement an automated PL/SQL budget monitoring package (`PKG_BUDGET_MONITOR`) and compound trigger (`TRG_CHECK_BUDGET_BREACH`) to detect 80% warnings and >100% breaches in real time.
4. Prepare a Power BI Star Schema, DAX measure library, custom JSON theme, and step-by-step dashboard guide (plus a live offline interactive web dashboard).
5. Validate every edge case (empty datasets, nulls, duplicates, negative amounts, refunds, invalid dates, month boundaries, budget breaches, and failed DB connections) with an automated test suite.

## 4. System Architecture

```mermaid
flowchart LR
    A["Raw Data Generator\n(01_generate_raw_data.py)"] --> B["data/raw/raw_transactions.csv\n(652 rows w/ defects)"]
    B --> C["Pandas Cleaning & EDA\n(02_clean_and_eda.py)"]
    C --> D["Star Schema Cleaned CSVs\n(637 clean rows + 7 rejected)"]
    C --> E["Matplotlib EDA Charts\n(screenshots/*.png)"]
    D --> F["SQL Seed & Mirror Verifier\n(03_verify_sql_and_budget_engine.py)"]
    F --> G["Oracle SQL & PL/SQL Layer\n(sql/ + plsql/)"]
    F --> H["SQLite Verification Mirror\n(0.00 INR diff verified)"]
    D --> I["Power BI Assets\n(DAX + Star Schema + Theme)"]
    D --> J["Interactive Web Dashboard\n(web_dashboard/index.html)"]
    D --> K["Automated QA Test Suite\n(tests/test_expense_tracker.py)"]
```

## 5. Implementation Roadmap

| Phase | Scope | Key Deliverables | Status |
| :---: | :--- | :--- | :---: |
| 1 | Planning & Architecture | Architecture, folder layout, ER diagram, roadmap | Completed |
| 2 | Data Generation & Cleaning | `01_generate_raw_data.py`, `02_clean_and_eda.py`, 637 clean CSV rows, 6 EDA charts | Completed |
| 3 | Oracle Database (SQL) | Schema DDL, auto-generated seed DML, 10 analytical queries, 5 views, SQLite mirror verification | Completed (Oracle Live/XE execution requires local Oracle install) |
| 4 | PL/SQL Budget Engine | `PKG_BUDGET_MONITOR`, `TRG_CHECK_BUDGET_BREACH`, PL/SQL test suite, `04_oracle_loader.py` | Completed (Oracle execution requires local Oracle install) |
| 5 | Power BI & Web Preview | `dax_measures.dax`, Star Schema guide, JSON theme, build guide, `web_dashboard/index.html` | Completed (PBIX requires Windows Power BI Desktop) |
| 6 | Automated QA Testing | `tests/test_expense_tracker.py` (10/10 tests passing) | Completed |
| 7 | Documentation | `README.md`, Data Quality Report, KPI & Insights, Execution Guide | Completed |
| 8 | Final QA Audit | `docs/06_qa_audit_report.md` | Completed |
