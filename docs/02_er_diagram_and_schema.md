# Entity-Relationship (ER) Diagram & Database Schema

## 1. Mermaid ER Diagram

```mermaid
erDiagram
    CATEGORIES ||--o{ TRANSACTIONS : "classifies"
    PAYMENT_METHODS ||--o{ TRANSACTIONS : "paid_via"
    CATEGORIES ||--o{ MONTHLY_BUDGETS : "has_monthly_limit"
    CATEGORIES ||--o{ BUDGET_ALERTS : "triggers_alert_for"

    CATEGORIES {
        NUMBER category_id PK
        VARCHAR2 category_name UK
        VARCHAR2 category_type "Income | Expense"
        NUMBER default_monthly_budget
        TIMESTAMP created_at
    }

    PAYMENT_METHODS {
        NUMBER payment_method_id PK
        VARCHAR2 payment_method_name UK
        VARCHAR2 method_group "Digital | Card | Bank Transfer | Physical"
    }

    MONTHLY_BUDGETS {
        NUMBER budget_id PK
        NUMBER budget_year "2000..2100"
        NUMBER budget_month "1..12"
        NUMBER category_id FK
        NUMBER monthly_budget_limit "> 0"
    }

    TRANSACTIONS {
        VARCHAR2 transaction_id PK
        DATE transaction_date
        VARCHAR2 transaction_type "Income | Expense | Refund"
        NUMBER category_id FK
        NUMBER payment_method_id FK
        VARCHAR2 merchant
        NUMBER amount "> 0"
        VARCHAR2 notes
        TIMESTAMP created_at
    }

    BUDGET_ALERTS {
        NUMBER alert_id PK
        TIMESTAMP alert_timestamp
        NUMBER budget_year
        NUMBER budget_month
        NUMBER category_id FK
        NUMBER budget_limit
        NUMBER actual_spend
        NUMBER utilisation_pct
        VARCHAR2 alert_level "WARNING | BREACHED"
        VARCHAR2 trigger_txn_id
        VARCHAR2 alert_message
    }
```

## 2. Schema & Constraint Summary

| Table | Primary Key | Foreign Keys | Key Integrity Constraints |
| :--- | :--- | :--- | :--- |
| `CATEGORIES` | `category_id` | None | `UNIQUE(category_name)`, `CHECK(category_type IN ('Income','Expense'))` |
| `PAYMENT_METHODS` | `payment_method_id` | None | `UNIQUE(payment_method_name)`, `CHECK(method_group IN ('Digital','Card','Bank Transfer','Physical'))` |
| `MONTHLY_BUDGETS` | `budget_id` | `category_id → CATEGORIES` | `UNIQUE(budget_year, budget_month, category_id)`, `CHECK(monthly_budget_limit > 0)` |
| `TRANSACTIONS` | `transaction_id` | `category_id → CATEGORIES`, `payment_method_id → PAYMENT_METHODS` | `CHECK(amount > 0)`, `CHECK(transaction_type IN ('Income','Expense','Refund'))` |
| `BUDGET_ALERTS` | `alert_id` (IDENTITY) | `category_id → CATEGORIES` | `CHECK(alert_level IN ('WARNING','BREACHED'))` |

## 3. Normalization & Indexing Rationale
- **3NF Compliance:** Category attributes and payment method groups live in dedicated master tables, eliminating update anomalies and string duplication.
- **Accounting Integrity:** All `amount` values are strictly positive (`> 0`). Directionality (`Income` vs `Expense` vs `Refund`) is governed cleanly by `transaction_type`.
- **Composite Indexes:** `idx_txn_cat_date` and `idx_txn_type_date` accelerate monthly category budget rollups executed by `PKG_BUDGET_MONITOR` and Power BI views.
