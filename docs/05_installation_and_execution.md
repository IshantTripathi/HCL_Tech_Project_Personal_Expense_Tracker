# Installation & Execution Guide (Windows, macOS & Linux)

## 1. Prerequisites
- **Python 3.9+** with `pip`
- *(Optional — for native Oracle execution)* **Oracle Database XE / 23ai Free** or **Oracle LiveSQL** (`livesql.oracle.com`) + `oracledb`
- *(Optional — for `.pbix` authoring)* **Microsoft Power BI Desktop** (Windows)

## 2. Install Python Dependencies

From the `personal_expense_tracker/` directory:

```bash
# Windows (PowerShell / Command Prompt)
python -m pip install -r requirements.txt

# macOS / Linux
python3 -m pip install -r requirements.txt
```

## 3. Run the Full Python, SQLite Verification & Dashboard Pipeline

```bash
# Windows (replace `python` with `python3` on macOS/Linux)
python python/01_generate_raw_data.py
python python/02_clean_and_eda.py
python python/03_verify_sql_and_budget_engine.py
python python/05_build_web_dashboard.py
python -m unittest discover -s tests -v
```

## 4. Deploy & Verify on Native Oracle Database

### Option A: Automated Python Deployment (`04_oracle_loader.py`)
1. Install the Oracle thin driver: `pip install oracledb`
2. Set your Oracle credentials and run the loader:
   ```powershell
   # Windows PowerShell
   $env:ORACLE_USER="your_user"
   $env:ORACLE_PASSWORD="your_password"
   $env:ORACLE_DSN="localhost:1521/XEPDB1"
   python python/04_oracle_loader.py --check
   python python/04_oracle_loader.py --execute
   ```
   ```bash
   # macOS / Linux
   export ORACLE_USER="your_user"
   export ORACLE_PASSWORD="your_password"
   export ORACLE_DSN="localhost:1521/XEPDB1"
   python3 python/04_oracle_loader.py --check
   python3 python/04_oracle_loader.py --execute
   ```
   `--execute` automatically parses and runs all 6 scripts in dependency order (`01_oracle_schema.sql` → `02_oracle_seed_data.sql` → `04_oracle_views.sql` → `01_budget_monitoring_pkg.sql` → `02_budget_alert_trigger.sql` → `03_plsql_test_suite.sql`) with automatic rollback on any SQL error.

### Option B: Manual Execution in SQL Developer / SQL*Plus / Oracle LiveSQL
Run the scripts in this exact order:
1. `sql/01_oracle_schema.sql`
2. `sql/02_oracle_seed_data.sql`
3. `sql/04_oracle_views.sql`
4. `sql/03_oracle_analytical_queries.sql`
5. `plsql/01_budget_monitoring_pkg.sql`
6. `plsql/02_budget_alert_trigger.sql`
7. `plsql/03_plsql_test_suite.sql`

## 5. Interactive Dashboard & Power BI Desktop
- **Immediate Browser Demo:** Double-click `web_dashboard/index.html` (works 100% offline).
- **Power BI Desktop (`.pbix`):** Follow `powerbi/powerbi_dashboard_guide.md`, import `data/cleaned/*.csv`, apply `powerbi/theme_financial_analytics.json`, configure relationships per `powerbi/data_model_star_schema.md`, and paste measures from `powerbi/dax_measures.dax`.
