"""
Phase 2 - Step 2: Pandas Data Cleaning, Validation, EDA & Chart Generation.

Design principles:
- Modular cleaning function `clean_transactions(df_raw)` so unit tests can pass
  arbitrary edge-case DataFrames (empty, missing values, duplicates, negative
  amounts, refunds, invalid dates, month boundaries) and verify behavior.
- Clear accounting convention:
    * Income  -> signed_cashflow = +amount, net_expense_impact = 0
    * Expense -> signed_cashflow = -amount, net_expense_impact = +amount
    * Refund  -> signed_cashflow = +amount, net_expense_impact = -amount
  This ensures Refunds reduce net expenses for their category/month rather than
  inflating Income or Expense totals!
- Exports Star Schema CSVs (dim_categories, dim_payment_methods, dim_date,
  fact_transactions, fact_monthly_budgets) plus rejected_records.csv.
- Generates 6 clean Matplotlib/Seaborn charts saved to screenshots/.
- Dynamically writes docs/03_data_quality_report.md with exact measured counts.
"""

from datetime import date
from typing import Dict, Tuple
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

from config import (
    CATEGORIES,
    PAYMENT_METHODS,
    VALID_TRANSACTION_TYPES,
    RAW_TRANSACTIONS_CSV,
    CLEAN_TRANSACTIONS_CSV,
    REJECTED_RECORDS_CSV,
    DIM_CATEGORIES_CSV,
    DIM_PAYMENT_METHODS_CSV,
    DIM_DATE_CSV,
    FACT_BUDGETS_CSV,
    EXPORT_DATA_DIR,
    SCREENSHOTS_DIR,
    DOCS_DIR,
    DATA_START_YEAR,
    CURRENCY_SYMBOL,
    BUDGET_WARNING_THRESHOLD_PCT,
    BUDGET_BREACH_THRESHOLD_PCT,
    ensure_directories,
)

REQUIRED_COLUMNS = [
    "transaction_id",
    "transaction_date",
    "transaction_type",
    "category",
    "payment_method",
    "merchant",
    "amount",
    "notes",
]

# Lookup maps for case-insensitive canonicalization
CATEGORY_CANONICAL = {name.lower(): (cid, name, ctype) for cid, name, ctype, _ in CATEGORIES}
PAYMENT_CANONICAL = {name.lower(): (pid, name, pgroup) for pid, name, pgroup in PAYMENT_METHODS}
TYPE_CANONICAL = {t.lower(): t for t in VALID_TRANSACTION_TYPES}


def clean_transactions(df_raw: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame, Dict]:
    """
    Clean and validate a raw transactions DataFrame.

    Returns:
        df_clean: Validated transactions DataFrame with FK IDs and derived columns.
        df_rejected: Quarantined rows with a `rejection_reason` column.
        metrics: Dictionary of exact data quality counts for auditing and reporting.
    """
    metrics = {
        "raw_row_count": int(len(df_raw)),
        "exact_duplicates_removed": 0,
        "missing_payment_imputed": 0,
        "missing_notes_imputed": 0,
        "casing_normalized_count": 0,
        "rejected_invalid_date": 0,
        "rejected_missing_or_invalid_amount": 0,
        "rejected_invalid_category": 0,
        "rejected_invalid_type": 0,
        "rejected_type_category_mismatch": 0,
        "clean_row_count": 0,
        "rejected_row_count": 0,
    }

    clean_cols = [
        "transaction_id",
        "transaction_date",
        "year",
        "month",
        "year_month",
        "transaction_type",
        "category_id",
        "category",
        "payment_method_id",
        "payment_method",
        "merchant",
        "amount",
        "signed_cashflow",
        "net_expense_impact",
        "notes",
    ]

    if df_raw is None or df_raw.empty:
        return (
            pd.DataFrame(columns=clean_cols),
            pd.DataFrame(columns=REQUIRED_COLUMNS + ["rejection_reason"]),
            metrics,
        )

    df = df_raw.copy()
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = np.nan

    # 1. Remove exact duplicate rows (keep first occurrence)
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["transaction_id", "transaction_date", "amount", "merchant"], keep="first").copy()
    metrics["exact_duplicates_removed"] = int(before_dedup - len(df))

    # 2. Impute recoverable missing fields
    missing_pm_mask = df["payment_method"].isna() | (df["payment_method"].astype(str).str.strip() == "")
    metrics["missing_payment_imputed"] = int(missing_pm_mask.sum())
    df.loc[missing_pm_mask, "payment_method"] = "UPI"

    missing_notes_mask = df["notes"].isna() | (df["notes"].astype(str).str.strip() == "")
    metrics["missing_notes_imputed"] = int(missing_notes_mask.sum())
    df.loc[missing_notes_mask, "notes"] = "No remarks"

    missing_merchant_mask = df["merchant"].isna() | (df["merchant"].astype(str).str.strip() == "")
    df.loc[missing_merchant_mask, "merchant"] = "Unspecified Merchant"

    # 3. Normalize whitespace & canonical casing
    casing_fixes = 0
    for col, canonical_map in [
        ("category", {k: v[1] for k, v in CATEGORY_CANONICAL.items()}),
        ("payment_method", {k: v[1] for k, v in PAYMENT_CANONICAL.items()}),
        ("transaction_type", TYPE_CANONICAL),
    ]:
        orig = df[col].astype(str)
        stripped = orig.str.strip()
        mapped = stripped.str.lower().map(canonical_map)
        changed = mapped.notna() & (mapped != orig)
        casing_fixes += int(changed.sum())
        df.loc[mapped.notna(), col] = mapped[mapped.notna()]

    metrics["casing_normalized_count"] = casing_fixes
    df["merchant"] = df["merchant"].astype(str).str.strip()
    df["notes"] = df["notes"].astype(str).str.strip()
    df["transaction_id"] = df["transaction_id"].astype(str).str.strip()

    # 4. Validate row-by-row rules and quarantine unrecoverable records
    parsed_dates = pd.to_datetime(df["transaction_date"], format="%Y-%m-%d", errors="coerce")
    numeric_amounts = pd.to_numeric(df["amount"], errors="coerce")

    rejected_records = []
    valid_indices = []

    for idx, row in df.iterrows():
        reasons = []
        dt_val = parsed_dates.loc[idx]
        amt_val = numeric_amounts.loc[idx]
        txn_type = row["transaction_type"]
        cat_val = row["category"]
        pm_val = row["payment_method"]

        if pd.isna(dt_val):
            reasons.append("Invalid or missing transaction_date")
            metrics["rejected_invalid_date"] += 1

        if pd.isna(amt_val) or amt_val <= 0:
            reasons.append("Missing, zero, or negative amount")
            metrics["rejected_missing_or_invalid_amount"] += 1

        if pd.isna(txn_type) or str(txn_type) not in VALID_TRANSACTION_TYPES:
            reasons.append(f"Invalid transaction_type: {txn_type}")
            metrics["rejected_invalid_type"] += 1

        cat_key = str(cat_val).lower() if pd.notna(cat_val) else ""
        if cat_key not in CATEGORY_CANONICAL:
            reasons.append(f"Unknown or missing category: {cat_val}")
            metrics["rejected_invalid_category"] += 1
        elif str(txn_type) in VALID_TRANSACTION_TYPES:
            expected_type = CATEGORY_CANONICAL[cat_key][2]
            if txn_type == "Income" and expected_type != "Income":
                reasons.append(f"Income transaction assigned to Expense category: {cat_val}")
                metrics["rejected_type_category_mismatch"] += 1
            elif txn_type in {"Expense", "Refund"} and expected_type != "Expense":
                reasons.append(f"{txn_type} transaction assigned to Income category: {cat_val}")
                metrics["rejected_type_category_mismatch"] += 1

        pm_key = str(pm_val).lower() if pd.notna(pm_val) else ""
        if pm_key not in PAYMENT_CANONICAL:
            df.at[idx, "payment_method"] = "UPI"

        if reasons:
            rec = row.to_dict()
            rec["rejection_reason"] = "; ".join(reasons)
            rejected_records.append(rec)
        else:
            valid_indices.append(idx)

    df_rejected = (
        pd.DataFrame(rejected_records)
        if rejected_records
        else pd.DataFrame(columns=REQUIRED_COLUMNS + ["rejection_reason"])
    )

    if not valid_indices:
        metrics["rejected_row_count"] = int(len(df_rejected))
        return pd.DataFrame(columns=clean_cols), df_rejected, metrics

    df_clean = df.loc[valid_indices].copy()
    df_clean["transaction_date"] = parsed_dates.loc[valid_indices].dt.strftime("%Y-%m-%d")
    df_clean["year"] = parsed_dates.loc[valid_indices].dt.year.astype(int)
    df_clean["month"] = parsed_dates.loc[valid_indices].dt.month.astype(int)
    df_clean["year_month"] = parsed_dates.loc[valid_indices].dt.strftime("%Y-%m")
    df_clean["amount"] = numeric_amounts.loc[valid_indices].round(2)

    df_clean["category_id"] = df_clean["category"].str.lower().map(lambda k: CATEGORY_CANONICAL[k][0]).astype(int)
    df_clean["payment_method_id"] = df_clean["payment_method"].str.lower().map(lambda k: PAYMENT_CANONICAL[k][0]).astype(int)

    # Financial accounting columns
    df_clean["signed_cashflow"] = np.where(
        df_clean["transaction_type"] == "Expense",
        -df_clean["amount"],
        df_clean["amount"],
    ).round(2)

    df_clean["net_expense_impact"] = np.where(
        df_clean["transaction_type"] == "Expense",
        df_clean["amount"],
        np.where(df_clean["transaction_type"] == "Refund", -df_clean["amount"], 0.0),
    ).round(2)

    df_clean = df_clean[clean_cols].sort_values(["transaction_date", "transaction_id"]).reset_index(drop=True)

    metrics["clean_row_count"] = int(len(df_clean))
    metrics["rejected_row_count"] = int(len(df_rejected))
    return df_clean, df_rejected, metrics


def build_dimension_and_budget_tables(year: int = DATA_START_YEAR) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Build Star Schema dimension tables and monthly category budget table."""
    dim_cat = pd.DataFrame(
        CATEGORIES,
        columns=["category_id", "category_name", "category_type", "default_monthly_budget"],
    )

    dim_pm = pd.DataFrame(
        PAYMENT_METHODS,
        columns=["payment_method_id", "payment_method_name", "method_group"],
    )

    dates = pd.date_range(start=f"{year}-01-01", end=f"{year}-12-31", freq="D")
    dim_date = pd.DataFrame({
        "date_key": dates.strftime("%Y-%m-%d"),
        "year": dates.year,
        "quarter": "Q" + dates.quarter.astype(str),
        "month": dates.month,
        "month_name": dates.strftime("%B"),
        "month_short": dates.strftime("%b"),
        "year_month": dates.strftime("%Y-%m"),
        "day_of_month": dates.day,
        "day_of_week": dates.strftime("%A"),
        "is_weekend": dates.dayofweek.isin([5, 6]).astype(int),
    })

    budget_rows = []
    bid = 1
    for m in range(1, 13):
        for cid, cname, ctype, limit_amt in CATEGORIES:
            if ctype == "Expense" and limit_amt is not None:
                budget_rows.append({
                    "budget_id": bid,
                    "budget_year": year,
                    "budget_month": m,
                    "year_month": f"{year}-{m:02d}",
                    "category_id": cid,
                    "category_name": cname,
                    "monthly_budget_limit": float(limit_amt),
                })
                bid += 1
    fact_budgets = pd.DataFrame(budget_rows)
    return dim_cat, dim_pm, dim_date, fact_budgets


def compute_analytical_summaries(df_clean: pd.DataFrame, fact_budgets: pd.DataFrame) -> Dict[str, pd.DataFrame]:
    """Compute core KPIs and analytical tables used for EDA, Power BI export, and SQL verification."""
    total_income = float(df_clean.loc[df_clean["transaction_type"] == "Income", "amount"].sum())
    gross_expenses = float(df_clean.loc[df_clean["transaction_type"] == "Expense", "amount"].sum())
    total_refunds = float(df_clean.loc[df_clean["transaction_type"] == "Refund", "amount"].sum())
    net_expenses = round(gross_expenses - total_refunds, 2)
    remaining_balance = round(total_income - net_expenses, 2)
    savings = max(0.0, remaining_balance)
    savings_rate_pct = round((savings / total_income * 100.0), 2) if total_income > 0 else 0.0
    total_annual_budget = float(fact_budgets["monthly_budget_limit"].sum())
    budget_utilisation_pct = round((net_expenses / total_annual_budget * 100.0), 2) if total_annual_budget > 0 else 0.0

    kpi_df = pd.DataFrame([
        {"metric": "Total Income", "value": round(total_income, 2), "unit": "INR"},
        {"metric": "Gross Expenses", "value": round(gross_expenses, 2), "unit": "INR"},
        {"metric": "Total Refunds", "value": round(total_refunds, 2), "unit": "INR"},
        {"metric": "Total Net Expenses", "value": net_expenses, "unit": "INR"},
        {"metric": "Remaining Balance", "value": remaining_balance, "unit": "INR"},
        {"metric": "Savings", "value": savings, "unit": "INR"},
        {"metric": "Savings Rate (%)", "value": savings_rate_pct, "unit": "%"},
        {"metric": "Total Annual Budget", "value": round(total_annual_budget, 2), "unit": "INR"},
        {"metric": "Monthly Budget Utilisation (%)", "value": budget_utilisation_pct, "unit": "%"},
    ])

    # Monthly summary
    monthly_inc = (
        df_clean[df_clean["transaction_type"] == "Income"]
        .groupby(["year", "month", "year_month"], as_index=False)["amount"]
        .sum()
        .rename(columns={"amount": "total_income"})
    )
    monthly_exp = (
        df_clean[df_clean["transaction_type"].isin(["Expense", "Refund"])]
        .groupby(["year", "month", "year_month"], as_index=False)["net_expense_impact"]
        .sum()
        .rename(columns={"net_expense_impact": "net_expenses"})
    )
    monthly_bud = (
        fact_budgets.groupby(["budget_year", "budget_month", "year_month"], as_index=False)["monthly_budget_limit"]
        .sum()
        .rename(columns={"budget_year": "year", "budget_month": "month", "monthly_budget_limit": "total_budget"})
    )
    monthly_trend = (
        monthly_bud
        .merge(monthly_inc, on=["year", "month", "year_month"], how="left")
        .merge(monthly_exp, on=["year", "month", "year_month"], how="left")
        .fillna(0.0)
        .sort_values(["year", "month"])
    )
    monthly_trend["net_savings"] = (monthly_trend["total_income"] - monthly_trend["net_expenses"]).round(2)
    monthly_trend["budget_utilisation_pct"] = (
        monthly_trend["net_expenses"] / monthly_trend["total_budget"] * 100.0
    ).round(2)
    monthly_trend["total_income"] = monthly_trend["total_income"].round(2)
    monthly_trend["net_expenses"] = monthly_trend["net_expenses"].round(2)

    # Category-wise Budget vs Actual (monthly granularity)
    cat_actual = (
        df_clean[df_clean["transaction_type"].isin(["Expense", "Refund"])]
        .groupby(["year", "month", "year_month", "category_id", "category"], as_index=False)["net_expense_impact"]
        .sum()
        .rename(columns={"net_expense_impact": "actual_spend"})
    )
    cat_bva = (
        fact_budgets.merge(
            cat_actual,
            left_on=["budget_year", "budget_month", "year_month", "category_id", "category_name"],
            right_on=["year", "month", "year_month", "category_id", "category"],
            how="left",
        )
        .drop(columns=["year", "month", "category"], errors="ignore")
    )
    cat_bva["actual_spend"] = cat_bva["actual_spend"].fillna(0.0).round(2)
    cat_bva["variance"] = (cat_bva["monthly_budget_limit"] - cat_bva["actual_spend"]).round(2)
    cat_bva["utilisation_pct"] = (cat_bva["actual_spend"] / cat_bva["monthly_budget_limit"] * 100.0).round(2)
    cat_bva["budget_status"] = np.where(
        cat_bva["utilisation_pct"] > BUDGET_BREACH_THRESHOLD_PCT,
        "BREACHED",
        np.where(cat_bva["utilisation_pct"] >= BUDGET_WARNING_THRESHOLD_PCT, "WARNING", "ON_TRACK"),
    )

    # Payment method analysis (Expenses only)
    pm_summary = (
        df_clean[df_clean["transaction_type"] == "Expense"]
        .groupby(["payment_method_id", "payment_method"], as_index=False)
        .agg(
            transaction_count=("transaction_id", "count"),
            total_spend=("amount", "sum"),
            avg_transaction=("amount", "mean"),
        )
        .sort_values("total_spend", ascending=False)
        .reset_index(drop=True)
    )
    pm_summary["total_spend"] = pm_summary["total_spend"].round(2)
    pm_summary["avg_transaction"] = pm_summary["avg_transaction"].round(2)
    pm_summary["spend_share_pct"] = (
        pm_summary["total_spend"] / pm_summary["total_spend"].sum() * 100.0
    ).round(2)

    return {
        "kpi_summary": kpi_df,
        "monthly_trend": monthly_trend,
        "category_budget_vs_actual": cat_bva,
        "payment_method_summary": pm_summary,
    }


def generate_eda_charts(summaries: Dict[str, pd.DataFrame], df_clean: pd.DataFrame) -> None:
    """Generate clean, publication-grade Matplotlib charts for screenshots/."""
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "axes.edgecolor": "#CBD5E1",
        "axes.linewidth": 0.8,
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
    })

    NAVY = "#0F172A"
    BLUE = "#1D4ED8"
    TEAL = "#0D9488"
    CORAL = "#DC2626"
    AMBER = "#D97706"
    SLATE = "#64748B"

    monthly = summaries["monthly_trend"]
    cat_bva = summaries["category_budget_vs_actual"]
    pm_sum = summaries["payment_method_summary"]

    month_labels = [pd.to_datetime(ym + "-01").strftime("%b") for ym in monthly["year_month"]]
    inr_fmt = mtick.FuncFormatter(lambda x, pos: f"₹{x/1000:.0f}k")

    # 1. Monthly Expense Trend vs Monthly Budget
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=160)
    ax.plot(month_labels, monthly["net_expenses"], marker="o", linewidth=2.6, color=BLUE, label="Actual Net Expenses")
    ax.plot(month_labels, monthly["total_budget"], linestyle="--", linewidth=2.0, color=CORAL, label="Monthly Budget Limit")
    ax.fill_between(month_labels, monthly["net_expenses"], alpha=0.10, color=BLUE)
    for i, val in enumerate(monthly["net_expenses"]):
        ax.annotate(f"₹{val/1000:.1f}k", (i, val), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8, color=NAVY)
    ax.set_title("Monthly Net Expense Trend vs. Total Budget (2025)", color=NAVY, pad=14)
    ax.set_ylabel("Amount (INR)")
    ax.yaxis.set_major_formatter(inr_fmt)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, loc="upper left")
    plt.tight_layout()
    fig.savefig(SCREENSHOTS_DIR / "01_monthly_expense_trend.png")
    plt.close(fig)

    # 2. Category-wise Expense Distribution (Annual Horizontal Bar)
    cat_annual = (
        cat_bva.groupby("category_name", as_index=False)[["actual_spend", "monthly_budget_limit"]]
        .sum()
        .sort_values("actual_spend", ascending=True)
    )
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=160)
    colors = [CORAL if a > b else BLUE for a, b in zip(cat_annual["actual_spend"], cat_annual["monthly_budget_limit"])]
    bars = ax.barh(cat_annual["category_name"], cat_annual["actual_spend"], color=colors, height=0.65)
    for bar in bars:
        w = bar.get_width()
        ax.text(w + 2500, bar.get_y() + bar.get_height() / 2, f"₹{w:,.0f}", va="center", fontsize=8.5, color=NAVY)
    ax.set_title("Annual Net Expense Distribution by Category (Red = Over Annual Budget)", color=NAVY, pad=14)
    ax.set_xlabel("Annual Net Spend (INR)")
    ax.xaxis.set_major_formatter(inr_fmt)
    ax.set_xlim(0, cat_annual["actual_spend"].max() * 1.18)
    ax.grid(axis="x", linestyle=":", alpha=0.6)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.tight_layout()
    fig.savefig(SCREENSHOTS_DIR / "02_category_expense_distribution.png")
    plt.close(fig)

    # 3. Income vs Expenses (Grouped Bar)
    x = np.arange(len(month_labels))
    width = 0.38
    fig, ax = plt.subplots(figsize=(10.5, 5.2), dpi=160)
    ax.bar(x - width / 2, monthly["total_income"], width, label="Total Income", color=TEAL)
    ax.bar(x + width / 2, monthly["net_expenses"], width, label="Net Expenses", color=BLUE)
    ax.plot(x, monthly["net_savings"], color=AMBER, marker="s", linewidth=2.0, label="Net Savings")
    ax.set_title("Monthly Income vs. Net Expenses & Savings (2025)", color=NAVY, pad=14)
    ax.set_xticks(x)
    ax.set_xticklabels(month_labels)
    ax.set_ylabel("Amount (INR)")
    ax.yaxis.set_major_formatter(inr_fmt)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, loc="upper left", ncol=3)
    plt.tight_layout()
    fig.savefig(SCREENSHOTS_DIR / "03_income_vs_expenses.png")
    plt.close(fig)

    # 4. Payment Method Analysis (Donut + Transaction Count)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.8), dpi=160)
    palette = ["#1D4ED8", "#0D9488", "#D97706", "#6366F1", "#EC4899", "#64748B"]
    wedges, texts, autotexts = ax1.pie(
        pm_sum["total_spend"],
        labels=pm_sum["payment_method"],
        autopct="%1.1f%%",
        startangle=140,
        colors=palette[: len(pm_sum)],
        wedgeprops={"width": 0.48, "edgecolor": "white"},
        pctdistance=0.75,
        textprops={"fontsize": 8.5},
    )
    for at in autotexts:
        at.set_color("white")
        at.set_fontweight("bold")
    ax1.set_title("Expense Share by Payment Method", color=NAVY, pad=12)

    pm_sorted = pm_sum.sort_values("transaction_count", ascending=True)
    ax2.barh(pm_sorted["payment_method"], pm_sorted["transaction_count"], color=TEAL, height=0.6)
    for idx_b, val in enumerate(pm_sorted["transaction_count"]):
        ax2.text(val + 3, idx_b, str(val), va="center", fontsize=9, color=NAVY)
    ax2.set_title("Transaction Volume by Payment Method", color=NAVY, pad=12)
    ax2.set_xlabel("Number of Expense Transactions")
    ax2.set_xlim(0, pm_sorted["transaction_count"].max() * 1.15)
    ax2.grid(axis="x", linestyle=":", alpha=0.6)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    plt.tight_layout()
    fig.savefig(SCREENSHOTS_DIR / "04_payment_method_analysis.png")
    plt.close(fig)

    # 5. Annual Budget vs Actual Spending by Category
    cat_bva_sorted = cat_annual.sort_values("monthly_budget_limit", ascending=False)
    x_c = np.arange(len(cat_bva_sorted))
    fig, ax = plt.subplots(figsize=(11.5, 5.5), dpi=160)
    ax.bar(x_c - 0.19, cat_bva_sorted["monthly_budget_limit"], 0.36, label="Annual Budget", color="#94A3B8")
    ax.bar(x_c + 0.19, cat_bva_sorted["actual_spend"], 0.36, label="Actual Net Spend", color=BLUE)
    ax.set_title("Annual Budget vs. Actual Spending by Expense Category (2025)", color=NAVY, pad=14)
    ax.set_xticks(x_c)
    ax.set_xticklabels(cat_bva_sorted["category_name"], rotation=28, ha="right")
    ax.set_ylabel("Amount (INR)")
    ax.yaxis.set_major_formatter(inr_fmt)
    ax.grid(axis="y", linestyle=":", alpha=0.6)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False)
    plt.tight_layout()
    fig.savefig(SCREENSHOTS_DIR / "05_budget_vs_actual.png")
    plt.close(fig)

    # 6. Executive EDA Summary Grid (2x2)
    fig, axes = plt.subplots(2, 2, figsize=(13, 8.5), dpi=160)
    fig.suptitle("Personal Expense Tracker — 2025 Executive EDA Summary", fontsize=15, fontweight="bold", color=NAVY, y=0.98)

    # Top-left: Monthly utilisation %
    ax = axes[0, 0]
    bar_cols = [CORAL if u > 100 else (AMBER if u >= 80 else TEAL) for u in monthly["budget_utilisation_pct"]]
    ax.bar(month_labels, monthly["budget_utilisation_pct"], color=bar_cols)
    ax.axhline(100, color=CORAL, linestyle="--", linewidth=1.2, label="100% Limit")
    ax.axhline(80, color=AMBER, linestyle=":", linewidth=1.2, label="80% Warning")
    ax.set_title("Monthly Budget Utilisation (%)")
    ax.set_ylabel("Utilisation (%)")
    ax.legend(frameon=False, fontsize=8)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Top-right: Top 5 spending categories
    ax = axes[0, 1]
    top5 = cat_annual.tail(5)
    ax.barh(top5["category_name"], top5["actual_spend"], color=BLUE)
    ax.xaxis.set_major_formatter(inr_fmt)
    ax.set_title("Top 5 Highest Spending Categories")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Bottom-left: Cumulative Savings Growth
    ax = axes[1, 0]
    cum_savings = monthly["net_savings"].cumsum()
    ax.fill_between(month_labels, cum_savings, color=TEAL, alpha=0.2)
    ax.plot(month_labels, cum_savings, color=TEAL, marker="o", linewidth=2.2)
    ax.yaxis.set_major_formatter(inr_fmt)
    ax.set_title("Cumulative Net Savings Trajectory (2025)")
    ax.set_ylabel("Cumulative Savings (INR)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Bottom-right: Budget Breach Count by Category
    ax = axes[1, 1]
    breach_counts = (
        cat_bva[cat_bva["budget_status"] == "BREACHED"]
        .groupby("category_name")["budget_id"]
        .count()
        .sort_values(ascending=True)
    )
    if not breach_counts.empty:
        ax.barh(breach_counts.index, breach_counts.values, color=CORAL)
    ax.set_title("Months with Category Budget Breach (>100%)")
    ax.set_xlabel("Number of Breached Months")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(SCREENSHOTS_DIR / "06_eda_summary_dashboard.png")
    plt.close(fig)


def write_data_quality_report(metrics: Dict, df_clean: pd.DataFrame, df_rejected: pd.DataFrame) -> None:
    """Write docs/03_data_quality_report.md dynamically from actual pipeline metrics."""
    clean_pct = (metrics["clean_row_count"] / metrics["raw_row_count"] * 100.0) if metrics["raw_row_count"] else 0.0
    rej_rows_md = "\n".join(
        f"| `{r['transaction_id']}` | `{r['transaction_date']}` | {r['transaction_type']} | {r['category']} | {r['amount']} | {r['rejection_reason']} |"
        for _, r in df_rejected.iterrows()
    )
    report = f"""# Data Quality Report

This report is generated automatically by `python/02_clean_and_eda.py` from the live Pandas cleaning pipeline on `data/raw/raw_transactions.csv`.

## 1. Pipeline Execution Summary

| Data Quality Metric | Count | Action Taken |
| :--- | ---: | :--- |
| Raw Input Records | {metrics['raw_row_count']} | Loaded from `data/raw/raw_transactions.csv` |
| Exact Duplicates Removed | {metrics['exact_duplicates_removed']} | Deduplicated on `(transaction_id, transaction_date, amount, merchant)` |
| Missing `payment_method` Imputed | {metrics['missing_payment_imputed']} | Imputed to default `"UPI"` |
| Missing `notes` Imputed | {metrics['missing_notes_imputed']} | Imputed to `"No remarks"` |
| Casing / Whitespace Normalized | {metrics['casing_normalized_count']} | Canonicalized to dimension table master values |
| Rejected — Invalid/Malformed Date | {metrics['rejected_invalid_date']} | Quarantined to `data/cleaned/rejected_records.csv` |
| Rejected — Missing/Zero/Negative Amount | {metrics['rejected_missing_or_invalid_amount']} | Quarantined to `data/cleaned/rejected_records.csv` |
| Rejected — Unknown/Missing Category | {metrics['rejected_invalid_category']} | Quarantined to `data/cleaned/rejected_records.csv` |
| Rejected — Invalid Type / Mismatch | {metrics['rejected_invalid_type'] + metrics['rejected_type_category_mismatch']} | Quarantined to `data/cleaned/rejected_records.csv` |
| **Total Quarantined (Rejected) Records** | **{metrics['rejected_row_count']}** | Preserved for auditability |
| **Final Verified Clean Records** | **{metrics['clean_row_count']}** | Exported to `data/cleaned/fact_transactions.csv` ({clean_pct:.2f}% yield) |

## 2. Clean Dataset Profile

- **Date Coverage:** `{df_clean['transaction_date'].min()}` to `{df_clean['transaction_date'].max()}`
- **Transaction Breakdown:**
  - Income: `{int((df_clean['transaction_type'] == 'Income').sum())}` records
  - Expense: `{int((df_clean['transaction_type'] == 'Expense').sum())}` records
  - Refund: `{int((df_clean['transaction_type'] == 'Refund').sum())}` records
- **Null Check (Clean Output):** `{int(df_clean.isna().sum().sum())}` null cells across all {len(df_clean.columns)} columns.
- **Referential Integrity:** 100% of `category_id` and `payment_method_id` values map cleanly to `dim_categories.csv` and `dim_payment_methods.csv`.

## 3. Quarantined Records Audit Log

| Transaction ID | Raw Date | Type | Category | Amount | Rejection Reason |
| :--- | :--- | :--- | :--- | ---: | :--- |
{rej_rows_md}
"""
    (DOCS_DIR / "03_data_quality_report.md").write_text(report, encoding="utf-8")


def main() -> None:
    ensure_directories()
    if not RAW_TRANSACTIONS_CSV.exists():
        raise FileNotFoundError(f"Raw dataset missing: {RAW_TRANSACTIONS_CSV}. Run python/01_generate_raw_data.py first.")
    df_raw = pd.read_csv(RAW_TRANSACTIONS_CSV, encoding="utf-8")
    df_clean, df_rejected, metrics = clean_transactions(df_raw)
    dim_cat, dim_pm, dim_date, fact_budgets = build_dimension_and_budget_tables(DATA_START_YEAR)

    # Export Star Schema cleaned CSVs
    df_clean.to_csv(CLEAN_TRANSACTIONS_CSV, index=False, encoding="utf-8")
    df_rejected.to_csv(REJECTED_RECORDS_CSV, index=False, encoding="utf-8")
    dim_cat.to_csv(DIM_CATEGORIES_CSV, index=False, encoding="utf-8")
    dim_pm.to_csv(DIM_PAYMENT_METHODS_CSV, index=False, encoding="utf-8")
    dim_date.to_csv(DIM_DATE_CSV, index=False, encoding="utf-8")
    fact_budgets.to_csv(FACT_BUDGETS_CSV, index=False, encoding="utf-8")

    # Compute & export analytical summaries
    summaries = compute_analytical_summaries(df_clean, fact_budgets)
    for name, sdf in summaries.items():
        sdf.to_csv(EXPORT_DATA_DIR / f"{name}.csv", index=False, encoding="utf-8")

    # Generate charts & data quality report
    generate_eda_charts(summaries, df_clean)
    write_data_quality_report(metrics, df_clean, df_rejected)

    print(f"[OK] Raw rows: {metrics['raw_row_count']} | Clean rows: {metrics['clean_row_count']} | Rejected: {metrics['rejected_row_count']} | Duplicates removed: {metrics['exact_duplicates_removed']}")
    print("[OK] KPI Summary:")
    for _, row in summaries["kpi_summary"].iterrows():
        print(f"     - {row['metric']}: {row['value']:,.2f} {row['unit']}")


if __name__ == "__main__":
    main()
