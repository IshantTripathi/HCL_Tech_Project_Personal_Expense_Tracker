# Power BI Desktop Dashboard Build Guide

> **Honest Note on `.pbix` Files:** Power BI Desktop is a Windows-native application and `.pbix` is a proprietary binary archive format. Per project integrity standards, no fake or corrupted `.pbix` file has been generated. Instead, this folder provides 100% verified cleaned Star Schema CSVs, Oracle SQL views, production DAX measures (`dax_measures.dax`), a custom JSON theme (`theme_financial_analytics.json`), and this exact step-by-step build guide. Additionally, a live interactive HTML/JS replica is included at `web_dashboard/index.html` for immediate browser demonstration.

## Step 1: Load Data & Apply Theme

1. Open **Power BI Desktop** → **Get Data** → **Text/CSV** (or **Oracle Database** using `sql/04_oracle_views.sql`).
2. Load all 5 CSV files from `data/cleaned/`:
   - `dim_date.csv`
   - `dim_categories.csv`
   - `dim_payment_methods.csv`
   - `fact_transactions.csv`
   - `fact_monthly_budgets.csv`
3. In **Transform Data (Power Query)**:
   - Verify `fact_transactions[transaction_date]` and `dim_date[date_key]` are type **Date**.
   - Verify `amount` and `monthly_budget_limit` are type **Fixed decimal number** (Currency: `₹ English (India)`).
   - Add `budget_date = #date([budget_year], [budget_month], 1)` to `fact_monthly_budgets`.
4. Click **Close & Apply**.
5. Configure relationships as documented in `powerbi/data_model_star_schema.md`.
6. Go to **View** → **Themes** → **Browse for themes** → select `powerbi/theme_financial_analytics.json`.

## Step 2: Create Measure Table & Paste DAX

1. Click **Enter Data** → name the table `_Measures` → **Load**.
2. Create each measure from `powerbi/dax_measures.dax` inside `_Measures`.
3. Format currency measures as `₹#,##0` and percentage measures as `0.0%`.

## Step 3: Canvas Layout (16:9 — 1280 × 720 px)

### Header & Filter Bar (Top Row: Y = 0 to 72 px)
- **Left:** Dashboard Title (`Personal Expense Tracker & Budget Dashboard`) + Subtitle (`FY 2025 Financial Analytics | INR`).
- **Right (4 Horizontal Dropdown Slicers):**
  1. `dim_date[year]` — **Year**
  2. `dim_date[month_short]` — **Month** (sorted by `month`)
  3. `dim_categories[category_name]` — **Expense Category** (filter pane: `category_type = "Expense"`)
  4. `dim_payment_methods[payment_method_name]` — **Payment Method**

### KPI Card Strip (Row 2: Y = 84 to 176 px — 5 Equal-Width Cards)

| Card # | Visual Type | Measure | Formatting & Conditional Rules |
| :---: | :--- | :--- | :--- |
| 1 | Card (New) | `[Total Income]` | Currency (`₹9,40,153`), Teal accent bar |
| 2 | Card (New) | `[Total Expenses]` | Currency (`₹7,14,944`), Blue accent bar |
| 3 | Card (New) | `[Remaining Balance]` | Currency (`₹2,25,209`), Green if ≥ 0, Red if < 0 |
| 4 | Card (New) | `[Savings]` | Currency (`₹2,25,209`) + Reference label: `[Savings Rate %]` (`24.0%`) |
| 5 | Card (New) | `[Monthly Budget Utilisation %]` | Percentage (`102.7%`), Conditional font color using `[Budget Status Color]` |

### Analytics Row 1 (Row 3: Y = 188 to 444 px — 3 Charts)

1. **Monthly Expense Trend** (Line Chart — Left, 42% width)
   - X-axis: `dim_date[month_short]`
   - Y-axis: `[Total Expenses]` (Solid Blue) and `[Total Budget]` (Dashed Coral)
   - Data labels: On (compact `K` units)
2. **Income vs Expenses** (Clustered Column + Line Combo — Center, 33% width)
   - X-axis: `dim_date[month_short]`
   - Column Y-axis: `[Total Income]` (Teal), `[Total Expenses]` (Blue)
   - Line Y-axis: `[Savings]` (Amber)
3. **Category-wise Expense Distribution** (Donut Chart — Right, 25% width)
   - Legend: `dim_categories[category_name]`
   - Values: `[Total Expenses]`
   - Filter: `dim_categories[category_type] = "Expense"`

### Analytics Row 2 (Row 4: Y = 456 to 708 px — 3 Charts)

4. **Budget vs Actual Spending** (Clustered Bar Chart — Left, 40% width)
   - Y-axis: `dim_categories[category_name]`
   - X-axis: `[Total Budget]` (Slate `#94A3B8`) and `[Total Expenses]` (Conditional fill via `[Budget Status Color]`)
5. **Highest Spending Categories** (Ranked Horizontal Bar Chart — Center, 32% width)
   - Y-axis: `dim_categories[category_name]` (Top N filter: Top 6 by `[Total Expenses]`)
   - X-axis: `[Total Expenses]`
   - Tooltips: `[Category Expense Share %]`, `[Budget Variance]`, `[Budget Status]`
6. **Payment Method Analysis** (Treemap or Donut + Table — Right, 28% width)
   - Category: `dim_payment_methods[payment_method_name]`
   - Values: `[Gross Expenses]`
   - Tooltips: `[Expense Transaction Count]`, `[Average Expense Ticket]`

## Step 4: Verification Checklist in Power BI

After building the visuals with all filters cleared (`FY 2025`), confirm the 5 KPI cards match the Python & SQL audit numbers exactly:
- **Total Income:** `₹9,40,152.99`
- **Total Expenses (Net):** `₹7,14,944.03`
- **Remaining Balance:** `₹2,25,208.96`
- **Savings:** `₹2,25,208.96` (`23.95%` Savings Rate)
- **Monthly Budget Utilisation:** `102.72%` (`₹7,14,944.03 / ₹6,96,000.00`)
