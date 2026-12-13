# Phase 8 — Final Quality Assurance & Senior Engineering Audit Report

**Audit Role:** Senior Software Engineer & Strict Project Auditor  
**Project:** Personal Expense Tracker and Budget Dashboard  
**Audit Status:** **PASSED (All locally testable criteria verified; 2 external runtime steps documented)**

## 1. Bugs & Gaps Discovered and Fixed During Audit

| # | Layer | Issue Identified | Root-Cause Fix Applied |
| :-: | :--- | :--- | :--- |
| 1 | Oracle Loader | `python/04_oracle_loader.py` only tested `SELECT banner FROM v$version` and did not deploy SQL/PLSQL scripts | Added `parse_oracle_script()` (strips SQL*Plus `PROMPT`/`SET`, preserves PL/SQL blocks), `deploy_all_oracle_scripts()` in strict dependency order, `--check`/`--execute` CLI flags, and automatic `rollback()` on error |
| 2 | PL/SQL | **Duplicate alert bug:** `pr_add_transaction` explicitly called `pr_check_category_budget`, while `trg_check_budget_breach` also fired on the same `INSERT` | Added package guard flag `g_suppress_trigger` (safely reset in `EXCEPTION` blocks) respected by `trg_check_budget_breach`; added single-alert assertion in `03_plsql_test_suite.sql` |
| 3 | PL/SQL | Missing `payment_method_id` validation in `pr_add_transaction` leaked raw `ORA-02291` | Added `e_invalid_payment_method` (`-20007`) check & test case #7 |
| 4 | PL/SQL | Re-running `pr_run_monthly_budget_audit` created duplicate `MONTHLY_AUDIT` rows; net-refund months could yield negative utilisation % | Made batch audit idempotent via period `DELETE` before insert; clamped utilisation via `GREATEST(0, ...)` |
| 5 | Oracle Views | `vw_kpi_overview` could return `NULL` instead of `0` on an empty `transactions` table | Wrapped aggregations in `NVL(..., 0)` and clamped `utilisation_pct` in `vw_category_budget_vs_actual` |
| 6 | Power BI DAX | Selecting an Expense Category slicer filtered out Income rows, causing `[Total Income]` to go blank and `[Remaining Balance]` to turn negative | Added `REMOVEFILTERS(dim_categories)` to `[Total Income]` and clamped `[Monthly Budget Utilisation %]` with `MAX(0, ...)`; documented slicer rules in `data_model_star_schema.md` |
| 7 | Python | Missing `requirements.txt`, implicit platform CSV encoding (risk of `₹` corruption on Windows `cp1252`), and no missing-input guard | Added `requirements.txt`, explicit `encoding="utf-8"` on all `read_csv`/`to_csv` calls, and clear `FileNotFoundError` prerequisite guards |
| 8 | Web Dashboard | No visual explanation when Payment Method/Category filters interacted with total budgets; alerts table was fixed to top 15 | Added dynamic Filter Context Banner, `Show All / Show Top 15` alerts toggle, and non-negative SVG trend floor clamping |

## 2. Final Verification Matrix

| Check | Command / Evidence | Result |
| :--- | :--- | :---: |
| Python compilation | `python3 -m py_compile python/*.py tests/*.py` | **PASS (0 errors)** |
| Full pipeline regeneration | `01` → `02` → `03` → `05` | **PASS (637 clean rows, 0 nulls)** |
| Python vs SQL reconciliation | `03_verify_sql_and_budget_engine.py` + `test_10` | **PASS (`0.00 INR` diff)** |
| Automated unit & integration tests | `python3 -m unittest discover -s tests -v` | **PASS (13 / 13)** |
| Reproducibility | `test_11_deterministic_reproducibility` | **PASS (exact frame match)** |
| Oracle script parser & rollback | `test_12_oracle_script_parser_and_rollback` | **PASS (all 6 scripts parsed, rollback verified)** |

## 3. Remaining External Dependencies (Not Available in Build Sandbox)
1. **Oracle Database Server (XE / 23ai Free / LiveSQL)** + `oracledb` driver for native Oracle execution of `sql/` and `plsql/`.
2. **Microsoft Power BI Desktop (Windows)** for authoring and saving the native `.pbix` binary from `powerbi/` and `data/cleaned/`.
