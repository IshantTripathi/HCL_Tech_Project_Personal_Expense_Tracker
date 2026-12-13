# KPI Definitions & Business Insights (FY 2025)

All metrics below are computed directly from the verified 637-record cleaned dataset (`data/cleaned/fact_transactions.csv`) and reconciled to `₹0.00` variance across Python Pandas and the SQL relational views.

## 1. KPI Definitions & Formulas

| KPI | Formula | FY 2025 Actual |
| :--- | :--- | ---: |
| **Total Income** | $\sum \text{Amount where Type} = \text{Income}$ | ₹9,40,152.99 |
| **Gross Expenses** | $\sum \text{Amount where Type} = \text{Expense}$ | ₹7,20,132.31 |
| **Total Refunds** | $\sum \text{Amount where Type} = \text{Refund}$ | ₹5,188.28 |
| **Total Net Expenses** | $\text{Gross Expenses} - \text{Total Refunds}$ | ₹7,14,944.03 |
| **Remaining Balance** | $\text{Total Income} - \text{Total Net Expenses}$ | ₹2,25,208.96 |
| **Savings** | $\max(0,\; \text{Remaining Balance})$ | ₹2,25,208.96 |
| **Savings Rate (%)** | $(\text{Savings} / \text{Total Income}) \times 100$ | 23.95% |
| **Total Annual Budget** | $\sum \text{Monthly Budget Limit}$ (₹58,000/mo × 12) | ₹6,96,000.00 |
| **Budget Utilisation (%)** | $(\text{Total Net Expenses} / \text{Total Annual Budget}) \times 100$ | 102.72% |

### Alert Threshold Rules
- **ON TRACK:** Utilisation `< 80.0%`
- **WARNING:** Utilisation `80.0% – 100.0%`
- **BREACHED:** Utilisation `> 100.0%`

## 2. Key Business Insights

1. **Healthy Savings Rate Despite Mild Budget Overrun:** Annual net savings reached **₹2,25,208.96 (23.95% savings rate)**—supported by a mid-year salary increment (July 2025) and freelance project income—even though total expenses exceeded the strict ₹6,96,000 annual budget by **2.72% (₹18,944.03)**.
2. **Seasonal Festive & Travel Spikes Drive Breaches:** Spending peaked in **November 2025 at ₹73,589.76 (126.88% budget utilisation)** and was lowest in **February 2025 at ₹50,600.59 (87.24%)**. Across the year, **6 out of 12 months** exceeded the ₹58,000 total monthly budget.
3. **Discretionary Categories Caused the Largest Overruns:** While fixed necessities stayed tightly on target (**Housing & Rent: 98.89%**, **Groceries: 98.33%**), discretionary categories consistently breached limits:
   - **Travel & Leisure:** ₹76,021.96 actual vs ₹42,000 budget (**181.00%** utilisation; peak breach of **410.86%** in Nov 2025).
   - **Shopping & Apparel:** ₹78,071.23 actual vs ₹54,000 budget (**144.58%** utilisation; peak breach of **278.67%** in Nov 2025).
   - **Dining & Cafes:** ₹60,156.82 actual vs ₹60,000 budget (**100.26%** utilisation).
4. **Payment Behavior Split (High-Value vs High-Frequency):**
   - **Net Banking** accounted for the highest total spend (**30.85% / ₹2,22,180.94**) across just **30** high-ticket transactions (avg **₹7,406.03**, primarily rent and travel).
   - **UPI** dominated transaction frequency with **211 transactions (₹1,64,765.77 / 22.88% share, avg ₹780.88)**, followed by **Credit Card** at **146 transactions (₹1,53,360.70 / 21.30% share)**.
   - **Cash** represented only **5.33%** of total expense value, confirming a predominantly digital footprint.
5. **Actionable Budget Recommendations:**
   - Establish a dedicated **Festive & Travel Sinking Fund** (e.g., ₹3,500/month rollover) instead of treating lumpy Q4 travel/shopping as flat monthly caps.
   - Enable real-time PL/SQL `WARNING` alerts at **80% utilisation** for `Dining & Cafes` and `Shopping & Apparel` to curb end-of-month overspending.
