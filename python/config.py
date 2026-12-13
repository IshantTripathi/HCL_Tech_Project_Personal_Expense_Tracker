"""
Configuration module for Personal Expense Tracker and Budget Dashboard.
Centralizes directory paths, category definitions, payment methods,
monthly budget limits (in INR), and validation rules.
"""

from pathlib import Path

# Base project directory (parent of python/)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Data directories
DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
CLEANED_DATA_DIR = DATA_DIR / "cleaned"
EXPORT_DATA_DIR = DATA_DIR / "exports"

# Output directories
SQL_DIR = PROJECT_ROOT / "sql"
PLSQL_DIR = PROJECT_ROOT / "plsql"
POWERBI_DIR = PROJECT_ROOT / "powerbi"
DOCS_DIR = PROJECT_ROOT / "docs"
SCREENSHOTS_DIR = PROJECT_ROOT / "screenshots"
WEB_DASHBOARD_DIR = PROJECT_ROOT / "web_dashboard"

# File paths
RAW_TRANSACTIONS_CSV = RAW_DATA_DIR / "raw_transactions.csv"
CLEAN_TRANSACTIONS_CSV = CLEANED_DATA_DIR / "fact_transactions.csv"
REJECTED_RECORDS_CSV = CLEANED_DATA_DIR / "rejected_records.csv"
DIM_CATEGORIES_CSV = CLEANED_DATA_DIR / "dim_categories.csv"
DIM_PAYMENT_METHODS_CSV = CLEANED_DATA_DIR / "dim_payment_methods.csv"
DIM_DATE_CSV = CLEANED_DATA_DIR / "dim_date.csv"
FACT_BUDGETS_CSV = CLEANED_DATA_DIR / "fact_monthly_budgets.csv"
SQLITE_DB_PATH = EXPORT_DATA_DIR / "expense_tracker_verify.db"

# Currency settings
CURRENCY_CODE = "INR"
CURRENCY_SYMBOL = "₹"

# Dimension definitions: (category_id, category_name, category_type, monthly_budget_limit)
# Income categories have monthly_budget_limit = None
CATEGORIES = [
    (1, "Salary", "Income", None),
    (2, "Freelance", "Income", None),
    (3, "Dividends & Interest", "Income", None),
    (4, "Housing & Rent", "Expense", 18000.00),
    (5, "Groceries", "Expense", 9500.00),
    (6, "Dining & Cafes", "Expense", 5000.00),
    (7, "Transportation", "Expense", 4500.00),
    (8, "Utilities & Bills", "Expense", 4000.00),
    (9, "Healthcare", "Expense", 3000.00),
    (10, "Education & Upskilling", "Expense", 3500.00),
    (11, "Entertainment & OTT", "Expense", 2500.00),
    (12, "Shopping & Apparel", "Expense", 4500.00),
    (13, "Travel & Leisure", "Expense", 3500.00),
]

PAYMENT_METHODS = [
    (1, "UPI", "Digital"),
    (2, "Credit Card", "Card"),
    (3, "Debit Card", "Card"),
    (4, "Net Banking", "Bank Transfer"),
    (5, "Cash", "Physical"),
    (6, "Auto-Debit", "Bank Transfer"),
]

VALID_TRANSACTION_TYPES = {"Income", "Expense", "Refund"}
BUDGET_WARNING_THRESHOLD_PCT = 80.0
BUDGET_BREACH_THRESHOLD_PCT = 100.0

# Date range for synthetic dataset (Full fiscal/calendar year 2025)
DATA_START_YEAR = 2025
DATA_END_YEAR = 2025


def ensure_directories() -> None:
    """Create all project directories if they do not exist."""
    for directory in [
        RAW_DATA_DIR,
        CLEANED_DATA_DIR,
        EXPORT_DATA_DIR,
        SQL_DIR,
        PLSQL_DIR,
        POWERBI_DIR,
        DOCS_DIR,
        SCREENSHOTS_DIR,
        WEB_DASHBOARD_DIR,
    ]:
        directory.mkdir(parents=True, exist_ok=True)
