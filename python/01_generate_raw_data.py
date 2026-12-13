"""
Phase 2 - Step 1: Realistic Personal Finance Raw Dataset Generator.

Generates 620+ realistic personal finance transactions (Jan 2025 - Dec 2025)
in INR including income, expenses, refunds, payment methods, and month-boundary
entries. Intentionally injects realistic data quality defects (missing values,
duplicate rows, negative expense amounts, invalid dates, inconsistent casing)
so the Pandas cleaning pipeline can be rigorously demonstrated and tested.
"""

import random
from datetime import date, timedelta
import numpy as np
import pandas as pd

from config import (
    RAW_TRANSACTIONS_CSV,
    DATA_START_YEAR,
    ensure_directories,
)

RANDOM_SEED = 42


def generate_raw_dataset(seed: int = RANDOM_SEED) -> pd.DataFrame:
    """Generate a realistic raw personal expense & income dataset with dirty records."""
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)

    records = []
    txn_counter = 1001

    def next_id() -> str:
        nonlocal txn_counter
        tid = f"TXN-{txn_counter:05d}"
        txn_counter += 1
        return tid

    # Merchant pools per category for realism
    merchants = {
        "Salary": ["TechNova Solutions Pvt Ltd - Monthly Salary"],
        "Freelance": ["Upwork Client Payment", "Web Dev Consulting", "Data Analytics Gig"],
        "Dividends & Interest": ["HDFC Savings Interest", "Nifty 50 Index Dividend", "FD Quarterly Interest"],
        "Housing & Rent": ["House Rent - Sector 62", "Society Maintenance Fee"],
        "Groceries": ["Blinkit", "BigBasket", "DMart Ready", "Zepto", "Local Sabzi Mandi", "Reliance Fresh"],
        "Dining & Cafes": ["Zomato", "Swiggy", "Blue Tokai Coffee", "Haldiram's", "Third Wave Coffee", "Dominos"],
        "Transportation": ["Uber India", "Delhi Metro Recharge", "IndianOil Petrol", "Rapido", "Ola Cabs"],
        "Utilities & Bills": ["UPPCL Electricity Bill", "Airtel Fiber Broadband", "Jio Postpaid", "IGL Piped Gas"],
        "Healthcare": ["Apollo Pharmacy", "1mg Order", "Dr. Lal PathLabs", "Max Clinic Consultation"],
        "Education & Upskilling": ["Coursera Subscription", "Udemy Course", "O'Reilly Tech Books", "GeeksforGeeks Prep"],
        "Entertainment & OTT": ["Netflix India", "Spotify Premium", "PVR Cinemas", "BookMyShow", "Amazon Prime"],
        "Shopping & Apparel": ["Amazon India", "Myntra", "Flipkart", "Decathlon", "Uniqlo"],
        "Travel & Leisure": ["IRCTC Rail Ticket", "MakeMyTrip Hotel", "IndiGo Airlines", "RedBus"],
    }

    # Expense category sampling weights and (mean, std, min, max) per transaction
    expense_profiles = {
        "Groceries": (10, 820, 320, 180, 2600, ["UPI", "Debit Card", "Credit Card"]),
        "Dining & Cafes": (8, 520, 240, 120, 1850, ["UPI", "Credit Card", "Cash"]),
        "Transportation": (7, 460, 260, 60, 1600, ["UPI", "Debit Card", "Cash"]),
        "Shopping & Apparel": (3, 1550, 750, 350, 4800, ["Credit Card", "UPI", "Debit Card"]),
        "Entertainment & OTT": (3, 550, 280, 149, 1600, ["Credit Card", "UPI", "Auto-Debit"]),
        "Healthcare": (2, 890, 450, 180, 2800, ["UPI", "Debit Card", "Credit Card"]),
        "Education & Upskilling": (2, 1150, 500, 399, 2999, ["Credit Card", "UPI", "Net Banking"]),
        "Travel & Leisure": (1, 2400, 1100, 650, 5500, ["Credit Card", "Net Banking", "UPI"]),
    }

    for month in range(1, 13):
        first_day = date(DATA_START_YEAR, month, 1)
        if month == 12:
            last_day = date(DATA_START_YEAR, 12, 31)
        else:
            last_day = date(DATA_START_YEAR, month + 1, 1) - timedelta(days=1)
        days_in_month = last_day.day

        # 1. Fixed monthly Salary on the 1st of each month (realistic increment in July)
        salary_amt = 68000.00 if month < 7 else 74000.00
        records.append({
            "transaction_id": next_id(),
            "transaction_date": first_day.strftime("%Y-%m-%d"),
            "transaction_type": "Income",
            "category": "Salary",
            "payment_method": "Net Banking",
            "merchant": merchants["Salary"][0],
            "amount": salary_amt,
            "notes": f"Monthly salary credit - {first_day.strftime('%b %Y')}",
        })

        # 2. Occasional Freelance income (7 months of the year)
        if month in {2, 4, 5, 7, 9, 10, 12}:
            freelance_day = date(DATA_START_YEAR, month, rng.randint(10, 24))
            records.append({
                "transaction_id": next_id(),
                "transaction_date": freelance_day.strftime("%Y-%m-%d"),
                "transaction_type": "Income",
                "category": "Freelance",
                "payment_method": "Net Banking",
                "merchant": rng.choice(merchants["Freelance"]),
                "amount": round(float(rng.randint(6500, 16500)), 2),
                "notes": "Project milestone payout",
            })

        # 3. Quarterly Dividends & Interest (Mar, Jun, Sep, Dec)
        if month in {3, 6, 9, 12}:
            records.append({
                "transaction_id": next_id(),
                "transaction_date": last_day.strftime("%Y-%m-%d"),
                "transaction_type": "Income",
                "category": "Dividends & Interest",
                "payment_method": "Net Banking",
                "merchant": rng.choice(merchants["Dividends & Interest"]),
                "amount": round(float(rng.uniform(1200, 2800)), 2),
                "notes": "Quarterly interest/dividend credit",
            })

        # 4. Fixed Housing & Rent (1st and 5th)
        records.append({
            "transaction_id": next_id(),
            "transaction_date": date(DATA_START_YEAR, month, 2).strftime("%Y-%m-%d"),
            "transaction_type": "Expense",
            "category": "Housing & Rent",
            "payment_method": "Net Banking",
            "merchant": "House Rent - Sector 62",
            "amount": 16000.00,
            "notes": "Monthly apartment rent",
        })
        records.append({
            "transaction_id": next_id(),
            "transaction_date": date(DATA_START_YEAR, month, 5).strftime("%Y-%m-%d"),
            "transaction_type": "Expense",
            "category": "Housing & Rent",
            "payment_method": "Auto-Debit",
            "merchant": "Society Maintenance Fee",
            "amount": 1800.00,
            "notes": "Monthly RWA maintenance",
        })

        # 5. Monthly Utilities & Bills (3 bills per month)
        utility_items = [
            ("UPPCL Electricity Bill", rng.uniform(1400, 2800) if month in {5, 6, 7, 8} else rng.uniform(950, 1650), "Auto-Debit"),
            ("Airtel Fiber Broadband", 943.00, "Auto-Debit"),
            ("Jio Postpaid", 589.00, "UPI"),
            ("IGL Piped Gas", rng.uniform(420, 780), "UPI"),
        ]
        for u_merchant, u_amt, u_pm in utility_items:
            u_day = date(DATA_START_YEAR, month, rng.randint(6, 18))
            records.append({
                "transaction_id": next_id(),
                "transaction_date": u_day.strftime("%Y-%m-%d"),
                "transaction_type": "Expense",
                "category": "Utilities & Bills",
                "payment_method": u_pm,
                "merchant": u_merchant,
                "amount": round(float(u_amt), 2),
                "notes": "Recurring utility payment",
            })

        # 6. Variable expenses across categories (seasonal spikes in Oct/Nov festive season & Jul/Dec travel)
        for cat, (base_count, mean_amt, std_amt, min_amt, max_amt, pm_choices) in expense_profiles.items():
            count = base_count + rng.randint(-1, 2)
            # Seasonal festive surge in October (Diwali) and November
            if month in {10, 11} and cat in {"Shopping & Apparel", "Dining & Cafes", "Travel & Leisure"}:
                count += 2
            # Occasional Healthcare or Dining spikes to create realistic budget breaches
            if month in {3, 8, 10} and cat == "Dining & Cafes":
                count += 3
            if month in {6, 11} and cat == "Groceries":
                count += 3

            for _ in range(max(1, count)):
                day_num = rng.randint(1, days_in_month)
                txn_dt = date(DATA_START_YEAR, month, day_num)
                raw_amt = float(np_rng.normal(mean_amt, std_amt))
                if month in {10, 11} and cat == "Shopping & Apparel":
                    raw_amt *= 1.35
                amt = round(max(min_amt, min(max_amt, raw_amt)), 2)

                records.append({
                    "transaction_id": next_id(),
                    "transaction_date": txn_dt.strftime("%Y-%m-%d"),
                    "transaction_type": "Expense",
                    "category": cat,
                    "payment_method": rng.choice(pm_choices),
                    "merchant": rng.choice(merchants[cat]),
                    "amount": amt,
                    "notes": f"{cat} purchase",
                })

        # 7. Explicit month-boundary transactions (last day of month)
        records.append({
            "transaction_id": next_id(),
            "transaction_date": last_day.strftime("%Y-%m-%d"),
            "transaction_type": "Expense",
            "category": "Groceries",
            "payment_method": "UPI",
            "merchant": "Blinkit",
            "amount": round(float(rng.uniform(350, 950)), 2),
            "notes": "Month-end grocery restock",
        })

        # 8. Realistic Refund transactions (6 months of the year)
        if month in {2, 4, 6, 8, 10, 12}:
            ref_cat = rng.choice(["Shopping & Apparel", "Dining & Cafes", "Travel & Leisure"])
            ref_day = date(DATA_START_YEAR, month, rng.randint(12, 26))
            records.append({
                "transaction_id": next_id(),
                "transaction_date": ref_day.strftime("%Y-%m-%d"),
                "transaction_type": "Refund",
                "category": ref_cat,
                "payment_method": rng.choice(["Credit Card", "UPI"]),
                "merchant": rng.choice(merchants[ref_cat]),
                "amount": round(float(rng.uniform(250, 1450)), 2),
                "notes": "Order cancellation / item return refund",
            })

    df = pd.DataFrame(records)

    # ------------------------------------------------------------------
    # Inject realistic data quality defects for Phase 2 Cleaning Demo
    # ------------------------------------------------------------------
    dirty_rows = []

    # A. 8 exact duplicate rows (simulating double-imported bank CSV entries)
    dup_indices = [12, 45, 98, 150, 210, 305, 412, 501]
    for idx in dup_indices:
        if idx < len(df):
            dirty_rows.append(df.iloc[idx].to_dict())

    # B. 4 rows with missing payment_method (recoverable -> imputed to 'UPI' or 'Unknown')
    for i in range(4):
        idx = 20 + i * 75
        if idx < len(df):
            df.at[idx, "payment_method"] = np.nan

    # C. 3 rows with inconsistent casing / whitespace (recoverable via normalization)
    if len(df) > 60:
        df.at[25, "category"] = "  groceries  "
        df.at[40, "payment_method"] = "upi "
        df.at[55, "transaction_type"] = "expense"

    # D. 3 rows with missing notes (recoverable -> filled with 'No remarks')
    for idx in [15, 115, 225]:
        if idx < len(df):
            df.at[idx, "notes"] = np.nan

    # E. 4 unrecoverable invalid rows: negative amounts on Expense/Income
    dirty_rows.extend([
        {
            "transaction_id": next_id(),
            "transaction_date": "2025-03-14",
            "transaction_type": "Expense",
            "category": "Dining & Cafes",
            "payment_method": "UPI",
            "merchant": "Zomato",
            "amount": -450.00,
            "notes": "Corrupted negative expense entry",
        },
        {
            "transaction_id": next_id(),
            "transaction_date": "2025-06-19",
            "transaction_type": "Expense",
            "category": "Shopping & Apparel",
            "payment_method": "Credit Card",
            "merchant": "Myntra",
            "amount": -1299.00,
            "notes": "Negative amount error",
        },
        {
            "transaction_id": next_id(),
            "transaction_date": "2025-09-05",
            "transaction_type": "Income",
            "category": "Freelance",
            "payment_method": "Net Banking",
            "merchant": "Client Reversal",
            "amount": 0.00,
            "notes": "Zero amount invalid record",
        },
    ])

    # F. 3 unrecoverable invalid rows: invalid dates
    dirty_rows.extend([
        {
            "transaction_id": next_id(),
            "transaction_date": "2025-02-30",
            "transaction_type": "Expense",
            "category": "Groceries",
            "payment_method": "UPI",
            "merchant": "Blinkit",
            "amount": 620.00,
            "notes": "Invalid calendar date (Feb 30)",
        },
        {
            "transaction_id": next_id(),
            "transaction_date": "not-a-date",
            "transaction_type": "Expense",
            "category": "Transportation",
            "payment_method": "Cash",
            "merchant": "Uber India",
            "amount": 310.00,
            "notes": "Malformed date string",
        },
    ])

    # G. 3 unrecoverable invalid rows: missing amount or missing category
    dirty_rows.extend([
        {
            "transaction_id": next_id(),
            "transaction_date": "2025-05-11",
            "transaction_type": "Expense",
            "category": "Healthcare",
            "payment_method": "UPI",
            "merchant": "Apollo Pharmacy",
            "amount": np.nan,
            "notes": "Missing transaction amount",
        },
        {
            "transaction_id": next_id(),
            "transaction_date": "2025-08-22",
            "transaction_type": "Expense",
            "category": np.nan,
            "payment_method": "Debit Card",
            "merchant": "Unknown POS",
            "amount": 780.00,
            "notes": "Missing category",
        },
    ])

    df_dirty = pd.concat([df, pd.DataFrame(dirty_rows)], ignore_index=True)
    return df_dirty


def main() -> None:
    ensure_directories()
    df_raw = generate_raw_dataset()
    df_raw.to_csv(RAW_TRANSACTIONS_CSV, index=False, encoding="utf-8")
    print(f"[OK] Generated raw dataset: {len(df_raw)} records -> {RAW_TRANSACTIONS_CSV}")


if __name__ == "__main__":
    main()
