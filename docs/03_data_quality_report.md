# Data Quality Report

This report is generated automatically by `python/02_clean_and_eda.py` from the live Pandas cleaning pipeline on `data/raw/raw_transactions.csv`.

## 1. Pipeline Execution Summary

| Data Quality Metric | Count | Action Taken |
| :--- | ---: | :--- |
| Raw Input Records | 652 | Loaded from `data/raw/raw_transactions.csv` |
| Exact Duplicates Removed | 8 | Deduplicated on `(transaction_id, transaction_date, amount, merchant)` |
| Missing `payment_method` Imputed | 4 | Imputed to default `"UPI"` |
| Missing `notes` Imputed | 3 | Imputed to `"No remarks"` |
| Casing / Whitespace Normalized | 3 | Canonicalized to dimension table master values |
| Rejected — Invalid/Malformed Date | 2 | Quarantined to `data/cleaned/rejected_records.csv` |
| Rejected — Missing/Zero/Negative Amount | 4 | Quarantined to `data/cleaned/rejected_records.csv` |
| Rejected — Unknown/Missing Category | 1 | Quarantined to `data/cleaned/rejected_records.csv` |
| Rejected — Invalid Type / Mismatch | 0 | Quarantined to `data/cleaned/rejected_records.csv` |
| **Total Quarantined (Rejected) Records** | **7** | Preserved for auditability |
| **Final Verified Clean Records** | **637** | Exported to `data/cleaned/fact_transactions.csv` (97.70% yield) |

## 2. Clean Dataset Profile

- **Date Coverage:** `2025-01-01` to `2025-12-31`
- **Transaction Breakdown:**
  - Income: `23` records
  - Expense: `608` records
  - Refund: `6` records
- **Null Check (Clean Output):** `0` null cells across all 15 columns.
- **Referential Integrity:** 100% of `category_id` and `payment_method_id` values map cleanly to `dim_categories.csv` and `dim_payment_methods.csv`.

## 3. Quarantined Records Audit Log

| Transaction ID | Raw Date | Type | Category | Amount | Rejection Reason |
| :--- | :--- | :--- | :--- | ---: | :--- |
| `TXN-01638` | `2025-03-14` | Expense | Dining & Cafes | -450.0 | Missing, zero, or negative amount |
| `TXN-01639` | `2025-06-19` | Expense | Shopping & Apparel | -1299.0 | Missing, zero, or negative amount |
| `TXN-01640` | `2025-09-05` | Income | Freelance | 0.0 | Missing, zero, or negative amount |
| `TXN-01641` | `2025-02-30` | Expense | Groceries | 620.0 | Invalid or missing transaction_date |
| `TXN-01642` | `not-a-date` | Expense | Transportation | 310.0 | Invalid or missing transaction_date |
| `TXN-01643` | `2025-05-11` | Expense | Healthcare | nan | Missing, zero, or negative amount |
| `TXN-01644` | `2025-08-22` | Expense | nan | 780.0 | Unknown or missing category: nan |
