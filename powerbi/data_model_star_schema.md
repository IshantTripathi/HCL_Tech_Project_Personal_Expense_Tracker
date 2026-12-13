# Power BI Star Schema Data Model

This project uses a clean **Star Schema** with 2 fact tables and 3 shared dimension tables so that every slicer (`Year`, `Month`, `Category`, `Payment Method`) filters transactions and budgets consistently.

## 1. Tables to Import

Import either from `data/cleaned/*.csv` (fast offline mode) or directly from Oracle Database (`sql/01_oracle_schema.sql` + `sql/04_oracle_views.sql`):

| Table Name | Role | Primary Key | Source File |
| :--- | :--- | :--- | :--- |
| `dim_date` | Date Dimension (Mark as Date Table) | `date_key` (Date) | `data/cleaned/dim_date.csv` |
| `dim_categories` | Category Dimension | `category_id` (Int) | `data/cleaned/dim_categories.csv` |
| `dim_payment_methods` | Payment Method Dimension | `payment_method_id` (Int) | `data/cleaned/dim_payment_methods.csv` |
| `fact_transactions` | Transaction Fact Table (637 rows) | `transaction_id` (Text) | `data/cleaned/fact_transactions.csv` |
| `fact_monthly_budgets` | Monthly Budget Fact Table (120 rows) | `budget_id` (Int) | `data/cleaned/fact_monthly_budgets.csv` |

## 2. Relationships (Model View)

| From Table (Many) | To Table (One) | Join Key | Cardinality | Cross-Filter |
| :--- | :--- | :--- | :--- | :--- |
| `fact_transactions[transaction_date]` | `dim_date[date_key]` | Date | Many-to-One (`*:1`) | Single |
| `fact_transactions[category_id]` | `dim_categories[category_id]` | `category_id` | Many-to-One (`*:1`) | Single |
| `fact_transactions[payment_method_id]` | `dim_payment_methods[payment_method_id]` | `payment_method_id` | Many-to-One (`*:1`) | Single |
| `fact_monthly_budgets[category_id]` | `dim_categories[category_id]` | `category_id` | Many-to-One (`*:1`) | Single |
| `fact_monthly_budgets[budget_date]`* | `dim_date[date_key]` | Date | Many-to-One (`*:1`) | Single |

> **Important Slicer & Granularity Rules:**
> 1. **`budget_date` Creation:** In Power Query Editor, add a custom column `budget_date = #date([budget_year], [budget_month], 1)` with type `Date` and link it to `dim_date[date_key]`. Because monthly budgets are anchored to the 1st of each month, always slice budgets at **Year / Quarter / Month** granularity (not mid-month day ranges).
> 2. **Expense Category Slicer vs. Total Income:** `[Total Income]` uses `REMOVEFILTERS(dim_categories)` so filtering by an Expense Category (e.g., *Groceries*) does not zero out Income or distort Remaining Balance / Savings.
> 3. **Payment Method Slicer vs. Budgets:** `fact_monthly_budgets` is intentionally not linked to `dim_payment_methods` because monthly budgets are category-level caps, not per-payment-mode caps.

## 3. Sort-By Column Setup

- Select `dim_date[month_name]` → **Sort by column** → `dim_date[month]`.
- Select `dim_date[month_short]` → **Sort by column** → `dim_date[month]`.
- Right-click `dim_date` → **Mark as date table** → select `date_key`.
