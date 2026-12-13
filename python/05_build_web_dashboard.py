"""
Phase 5 - Interactive Web Dashboard Generator (`python/05_build_web_dashboard.py`).

Embeds the exact cleaned `fact_transactions.csv` and `fact_monthly_budgets.csv`
datasets into a self-contained, zero-external-dependency HTML/CSS/JS Financial
Analytics Dashboard (`web_dashboard/index.html`). All KPIs, charts, alerts, and
filters compute dynamically in the browser from the real cleaned data.
"""

import json
import pandas as pd

from config import (
    CLEAN_TRANSACTIONS_CSV,
    FACT_BUDGETS_CSV,
    WEB_DASHBOARD_DIR,
    ensure_directories,
)

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Personal Expense Tracker &amp; Budget Dashboard</title>
<style>
  :root {
    --bg: #F1F5F9;
    --surface: #FFFFFF;
    --border: #E2E8F0;
    --text: #0F172A;
    --muted: #64748B;
    --blue: #1D4ED8;
    --teal: #0D9488;
    --amber: #D97706;
    --red: #DC2626;
    --indigo: #4F46E5;
    --slate: #94A3B8;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.45;
    padding: 20px;
  }
  .container { max-width: 1380px; margin: 0 auto; }
  header {
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center;
    gap: 16px; background: #0F172A; color: #FFFFFF; padding: 18px 24px;
    border-radius: 12px; margin-bottom: 18px;
  }
  header h1 { font-size: 1.35rem; font-weight: 700; letter-spacing: -0.01em; }
  header p { font-size: 0.85rem; color: #CBD5E1; margin-top: 2px; }
  .filters {
    display: flex; flex-wrap: wrap; gap: 10px; align-items: center;
  }
  .filter-group { display: flex; flex-direction: column; gap: 3px; }
  .filter-group label { font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.05em; color: #94A3B8; }
  select, button.reset-btn {
    background: #1E293B; color: #F8FAFC; border: 1px solid #334155;
    border-radius: 7px; padding: 7px 11px; font-size: 0.85rem; cursor: pointer;
  }
  button.reset-btn { background: var(--blue); border-color: var(--blue); font-weight: 600; margin-top: 14px; }
  button.reset-btn:hover { background: #1E40AF; }

  .kpi-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
    gap: 14px; margin-bottom: 18px;
  }
  .kpi-card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
    padding: 16px 18px; border-top: 4px solid var(--blue);
    box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
  }
  .kpi-card.teal { border-top-color: var(--teal); }
  .kpi-card.amber { border-top-color: var(--amber); }
  .kpi-card.red { border-top-color: var(--red); }
  .kpi-card.indigo { border-top-color: var(--indigo); }
  .kpi-label { font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); font-weight: 600; }
  .kpi-value { font-size: 1.65rem; font-weight: 700; margin: 6px 0 4px; color: var(--text); }
  .kpi-sub { font-size: 0.8rem; color: var(--muted); }

  .badge {
    display: inline-block; padding: 2px 8px; border-radius: 999px;
    font-size: 0.72rem; font-weight: 700; letter-spacing: 0.03em;
  }
  .badge.ON_TRACK { background: #CCFBF1; color: #0F766E; }
  .badge.WARNING { background: #FEF3C7; color: #B45309; }
  .badge.BREACHED { background: #FEE2E2; color: #B91C1C; }

  .charts-grid {
    display: grid; grid-template-columns: repeat(12, 1fr); gap: 16px; margin-bottom: 18px;
  }
  .card {
    background: var(--surface); border: 1px solid var(--border); border-radius: 10px;
    padding: 18px; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
  }
  .col-7 { grid-column: span 7; }
  .col-5 { grid-column: span 5; }
  .col-6 { grid-column: span 6; }
  .col-12 { grid-column: span 12; }
  @media (max-width: 980px) {
    .col-7, .col-5, .col-6 { grid-column: span 12; }
  }
  .card-title { font-size: 0.98rem; font-weight: 700; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; }
  .card-title span.hint { font-size: 0.76rem; font-weight: 500; color: var(--muted); }
  svg.chart { width: 100%; height: auto; display: block; }

  .bar-row { margin-bottom: 9px; }
  .bar-meta { display: flex; justify-content: space-between; font-size: 0.82rem; margin-bottom: 3px; }
  .bar-track { background: #E2E8F0; border-radius: 5px; height: 10px; overflow: hidden; position: relative; }
  .bar-fill { height: 100%; border-radius: 5px; transition: width 0.25s ease; }

  .bva-row { display: grid; grid-template-columns: 160px 1fr 125px 84px; gap: 10px; align-items: center; padding: 7px 0; border-bottom: 1px solid #F1F5F9; font-size: 0.82rem; }
  .bva-row:last-child { border-bottom: none; }
  .bva-bars { display: flex; flex-direction: column; gap: 3px; }
  .bva-bar { height: 7px; border-radius: 4px; }

  .donut-wrap { display: flex; gap: 16px; align-items: center; flex-wrap: wrap; }
  .donut-legend { flex: 1; min-width: 170px; font-size: 0.8rem; }
  .legend-item { display: flex; justify-content: space-between; align-items: center; padding: 3px 0; }
  .legend-dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; margin-right: 6px; }

  table { width: 100%; border-collapse: collapse; font-size: 0.83rem; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); }
  th { background: #F8FAFC; color: #334155; font-weight: 700; font-size: 0.76rem; text-transform: uppercase; }
  td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
  .empty-state { text-align: center; color: var(--muted); padding: 24px; font-size: 0.9rem; }
  .context-banner { display: none; background: #EFF6FF; border: 1px solid #BFDBFE; color: #1E40AF; border-radius: 8px; padding: 9px 14px; font-size: 0.82rem; margin-bottom: 14px; }
  .toggle-btn { background: #F1F5F9; border: 1px solid #CBD5E1; color: #334155; border-radius: 6px; padding: 4px 10px; font-size: 0.76rem; cursor: pointer; font-weight: 600; }
  .toggle-btn:hover { background: #E2E8F0; }
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <h1>Personal Expense Tracker &amp; Budget Dashboard</h1>
      <p>Interactive Financial Analytics Preview &bull; Live Cleaned Dataset (INR &#8377;)</p>
    </div>
    <div class="filters">
      <div class="filter-group">
        <label for="fYear">Year</label>
        <select id="fYear"></select>
      </div>
      <div class="filter-group">
        <label for="fMonth">Month</label>
        <select id="fMonth"></select>
      </div>
      <div class="filter-group">
        <label for="fCategory">Expense Category</label>
        <select id="fCategory"></select>
      </div>
      <div class="filter-group">
        <label for="fPayment">Payment Method</label>
        <select id="fPayment"></select>
      </div>
      <button class="reset-btn" id="resetBtn">Reset Filters</button>
    </div>
  </header>

  <div class="context-banner" id="contextBanner"></div>
  <section class="kpi-grid" id="kpiGrid"></section>

  <section class="charts-grid">
    <div class="card col-7">
      <div class="card-title">Monthly Expense Trend vs. Budget <span class="hint">Blue: Net Spend &bull; Red Dashed: Budget</span></div>
      <div id="chartTrend"></div>
    </div>
    <div class="card col-5">
      <div class="card-title">Category-wise Expense Distribution <span class="hint">Net Spend Share</span></div>
      <div id="chartDonut"></div>
    </div>

    <div class="card col-7">
      <div class="card-title">Income vs. Net Expenses <span class="hint">Teal: Income &bull; Blue: Expenses</span></div>
      <div id="chartIncExp"></div>
    </div>
    <div class="card col-5">
      <div class="card-title">Payment Method Analysis <span class="hint">Expense Volume &amp; Share</span></div>
      <div id="chartPayment"></div>
    </div>

    <div class="card col-5">
      <div class="card-title">Highest Spending Categories <span class="hint">Ranked by Net Expense</span></div>
      <div id="chartTopCat"></div>
    </div>
    <div class="card col-7">
      <div class="card-title">Budget vs. Actual Spending <span class="hint">Slate: Budget &bull; Colored: Actual</span></div>
      <div id="chartBvA"></div>
    </div>

    <div class="card col-12">
      <div class="card-title">Automated Budget Breach &amp; Warning Alerts <span style="display:flex;gap:8px;align-items:center;"><span class="hint" id="alertCountLabel"></span><button class="toggle-btn" id="toggleAlertsBtn" style="display:none;">Show All</button></span></div>
      <div style="overflow-x:auto;">
        <table>
          <thead>
            <tr>
              <th>Month</th>
              <th>Category</th>
              <th class="num">Budget Limit (&#8377;)</th>
              <th class="num">Actual Spend (&#8377;)</th>
              <th class="num">Variance (&#8377;)</th>
              <th class="num">Utilisation</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody id="alertsBody"></tbody>
        </table>
      </div>
    </div>
  </section>
</div>

<script>
const RAW_TXNS = __TXNS_JSON__;
const RAW_BUDGETS = __BUDGETS_JSON__;

const MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const PALETTE = ["#1D4ED8","#0D9488","#D97706","#DC2626","#6366F1","#0284C7","#0F766E","#7C3AED","#EA580C","#64748B"];

const fmtINR = (n) => "₹" + Number(n || 0).toLocaleString("en-IN", { maximumFractionDigits: 0 });
const fmtINR2 = (n) => "₹" + Number(n || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
let showAllAlerts = false;

function initFilters() {
  const years = [...new Set(RAW_TXNS.map(t => t.year))].sort();
  const cats = [...new Set(RAW_BUDGETS.map(b => b.category_name))].sort();
  const pms = [...new Set(RAW_TXNS.map(t => t.payment_method))].sort();

  const fill = (id, items, allLabel) => {
    const el = document.getElementById(id);
    el.innerHTML = `<option value="ALL">${allLabel}</option>` +
      items.map(v => `<option value="${v.val}">${v.label}</option>`).join("");
  };

  fill("fYear", years.map(y => ({ val: y, label: y })), "All Years");
  fill("fMonth", MONTHS.map((m, i) => ({ val: i + 1, label: m })), "All Months");
  fill("fCategory", cats.map(c => ({ val: c, label: c })), "All Expense Categories");
  fill("fPayment", pms.map(p => ({ val: p, label: p })), "All Payment Methods");

  ["fYear","fMonth","fCategory","fPayment"].forEach(id =>
    document.getElementById(id).addEventListener("change", render)
  );
  document.getElementById("resetBtn").addEventListener("click", () => {
    ["fYear","fMonth","fCategory","fPayment"].forEach(id => document.getElementById(id).value = "ALL");
    showAllAlerts = false;
    render();
  });
  document.getElementById("toggleAlertsBtn").addEventListener("click", () => {
    showAllAlerts = !showAllAlerts;
    render();
  });
}

function render() {
  const fYear = document.getElementById("fYear").value;
  const fMonth = document.getElementById("fMonth").value;
  const fCat = document.getElementById("fCategory").value;
  const fPm = document.getElementById("fPayment").value;

  const txns = RAW_TXNS.filter(t => {
    if (fYear !== "ALL" && String(t.year) !== fYear) return false;
    if (fMonth !== "ALL" && String(t.month) !== fMonth) return false;
    if (fPm !== "ALL" && t.payment_method !== fPm) return false;
    if (fCat !== "ALL" && t.transaction_type !== "Income" && t.category !== fCat) return false;
    return true;
  });

  const budgets = RAW_BUDGETS.filter(b => {
    if (fYear !== "ALL" && String(b.budget_year) !== fYear) return false;
    if (fMonth !== "ALL" && String(b.budget_month) !== fMonth) return false;
    if (fCat !== "ALL" && b.category_name !== fCat) return false;
    return true;
  });

  // KPI calculations
  const totalIncome = txns.filter(t => t.transaction_type === "Income").reduce((s, t) => s + t.amount, 0);
  const grossExp = txns.filter(t => t.transaction_type === "Expense").reduce((s, t) => s + t.amount, 0);
  const refunds = txns.filter(t => t.transaction_type === "Refund").reduce((s, t) => s + t.amount, 0);
  const netExp = grossExp - refunds;
  const remBal = totalIncome - netExp;
  const savings = Math.max(0, remBal);
  const savingsRate = totalIncome > 0 ? (savings / totalIncome) * 100 : 0;
  const totalBudget = budgets.reduce((s, b) => s + b.monthly_budget_limit, 0);
  const utilPct = totalBudget > 0 ? Math.max(0, (netExp / totalBudget) * 100) : 0;
  const banner = document.getElementById("contextBanner");
  const notes = [];
  if (fCat !== "ALL") notes.push(`Income KPIs remain unfiltered by Expense Category (${fCat}) so Remaining Balance reflects full period cashflow.`);
  if (fPm !== "ALL") notes.push(`Budget limits apply to total category spend across all payment methods, compared here against ${fPm} spend.`);
  if (notes.length) { banner.style.display = "block"; banner.textContent = "Filter Context: " + notes.join(" "); } else { banner.style.display = "none"; }
  const status = utilPct > 100 ? "BREACHED" : (utilPct >= 80 ? "WARNING" : "ON_TRACK");

  document.getElementById("kpiGrid").innerHTML = `
    <div class="kpi-card teal">
      <div class="kpi-label">Total Income</div>
      <div class="kpi-value">${fmtINR(totalIncome)}</div>
      <div class="kpi-sub">${txns.filter(t => t.transaction_type === "Income").length} income credits</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Total Expenses (Net)</div>
      <div class="kpi-value">${fmtINR(netExp)}</div>
      <div class="kpi-sub">Gross ${fmtINR(grossExp)} &minus; Refunds ${fmtINR(refunds)}</div>
    </div>
    <div class="kpi-card ${remBal >= 0 ? 'teal' : 'red'}">
      <div class="kpi-label">Remaining Balance</div>
      <div class="kpi-value">${fmtINR(remBal)}</div>
      <div class="kpi-sub">Income minus net expenses</div>
    </div>
    <div class="kpi-card indigo">
      <div class="kpi-label">Savings</div>
      <div class="kpi-value">${fmtINR(savings)}</div>
      <div class="kpi-sub">Savings Rate: <strong>${savingsRate.toFixed(1)}%</strong></div>
    </div>
    <div class="kpi-card ${status === 'BREACHED' ? 'red' : (status === 'WARNING' ? 'amber' : 'teal')}">
      <div class="kpi-label">Monthly Budget Utilisation</div>
      <div class="kpi-value">${utilPct.toFixed(1)}%</div>
      <div class="kpi-sub"><span class="badge ${status}">${status.replace("_"," ")}</span> &nbsp;of ${fmtINR(totalBudget)}</div>
    </div>
  `;

  renderMonthlyTrend(txns, budgets);
  renderDonut(txns);
  renderIncomeVsExpenses(txns);
  renderPaymentMethods(txns);
  renderTopCategories(txns);
  renderBudgetVsActual(txns, budgets);
  renderAlertsTable(txns, budgets);
}

function renderMonthlyTrend(txns, budgets) {
  const monthly = MONTHS.map((label, idx) => {
    const m = idx + 1;
    const exp = txns.filter(t => t.month === m && (t.transaction_type === "Expense" || t.transaction_type === "Refund"))
                    .reduce((s, t) => s + t.net_expense_impact, 0);
    const bud = budgets.filter(b => b.budget_month === m).reduce((s, b) => s + b.monthly_budget_limit, 0);
    return { label, exp, bud };
  });
  const W = 680, H = 240, pad = { l: 54, r: 20, t: 20, b: 32 };
  const maxY = Math.max(1000, ...monthly.map(d => Math.max(d.exp, d.bud))) * 1.15;
  const xPos = i => pad.l + (i / 11) * (W - pad.l - pad.r);
  const yPos = v => H - pad.b - (Math.max(0, v) / maxY) * (H - pad.t - pad.b);

  const expPath = monthly.map((d, i) => `${i === 0 ? "M" : "L"}${xPos(i).toFixed(1)},${yPos(d.exp).toFixed(1)}`).join(" ");
  const budPath = monthly.map((d, i) => `${i === 0 ? "M" : "L"}${xPos(i).toFixed(1)},${yPos(d.bud).toFixed(1)}`).join(" ");
  const areaPath = expPath + ` L${xPos(11)},${H - pad.b} L${xPos(0)},${H - pad.b} Z`;

  let grid = "";
  for (let g = 0; g <= 4; g++) {
    const val = (maxY / 4) * g;
    const y = yPos(val);
    grid += `<line x1="${pad.l}" y1="${y}" x2="${W - pad.r}" y2="${y}" stroke="#E2E8F0" stroke-dasharray="3,3"/>`;
    grid += `<text x="${pad.l - 8}" y="${y + 4}" text-anchor="end" font-size="10" fill="#64748B">₹${Math.round(val/1000)}k</text>`;
  }
  const dots = monthly.map((d, i) => `
    <circle cx="${xPos(i)}" cy="${yPos(d.exp)}" r="4" fill="#1D4ED8"><title>${d.label}: ${fmtINR(d.exp)} (Budget ${fmtINR(d.bud)})</title></circle>
    <text x="${xPos(i)}" y="${H - 10}" text-anchor="middle" font-size="10" fill="#475569">${d.label}</text>
  `).join("");

  document.getElementById("chartTrend").innerHTML = `
    <svg class="chart" viewBox="0 0 ${W} ${H}">
      ${grid}
      <path d="${areaPath}" fill="#1D4ED8" opacity="0.08"/>
      <path d="${budPath}" fill="none" stroke="#DC2626" stroke-width="2" stroke-dasharray="6,4"/>
      <path d="${expPath}" fill="none" stroke="#1D4ED8" stroke-width="2.6"/>
      ${dots}
    </svg>`;
}

function renderDonut(txns) {
  const byCat = {};
  txns.filter(t => t.transaction_type !== "Income").forEach(t => {
    byCat[t.category] = (byCat[t.category] || 0) + t.net_expense_impact;
  });
  const entries = Object.entries(byCat).filter(([,v]) => v > 0).sort((a,b) => b[1] - a[1]);
  const total = entries.reduce((s, [,v]) => s + v, 0);
  if (!total) { document.getElementById("chartDonut").innerHTML = `<div class="empty-state">No expense records for current filter.</div>`; return; }

  let cum = 0;
  const r = 74, cx = 92, cy = 92, circ = 2 * Math.PI * r;
  const slices = entries.map(([cat, val], i) => {
    const frac = val / total;
    const dash = frac * circ;
    const offset = -cum * circ;
    cum += frac;
    const col = PALETTE[i % PALETTE.length];
    return `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="${col}" stroke-width="30"
      stroke-dasharray="${dash} ${circ - dash}" stroke-dashoffset="${offset}" transform="rotate(-90 ${cx} ${cy})">
      <title>${cat}: ${fmtINR(val)} (${(frac*100).toFixed(1)}%)</title></circle>`;
  }).join("");

  const legend = entries.slice(0, 7).map(([cat, val], i) => `
    <div class="legend-item">
      <span><span class="legend-dot" style="background:${PALETTE[i % PALETTE.length]}"></span>${cat}</span>
      <strong>${(val / total * 100).toFixed(1)}%</strong>
    </div>`).join("");

  document.getElementById("chartDonut").innerHTML = `
    <div class="donut-wrap">
      <svg width="184" height="184" viewBox="0 0 184 184">
        ${slices}
        <text x="${cx}" y="${cy - 4}" text-anchor="middle" font-size="11" fill="#64748B">Net Spend</text>
        <text x="${cx}" y="${cy + 14}" text-anchor="middle" font-size="13" font-weight="700" fill="#0F172A">${fmtINR(total)}</text>
      </svg>
      <div class="donut-legend">${legend}</div>
    </div>`;
}

function renderIncomeVsExpenses(txns) {
  const data = MONTHS.map((label, idx) => {
    const m = idx + 1;
    const inc = txns.filter(t => t.month === m && t.transaction_type === "Income").reduce((s, t) => s + t.amount, 0);
    const exp = txns.filter(t => t.month === m && t.transaction_type !== "Income").reduce((s, t) => s + t.net_expense_impact, 0);
    return { label, inc, exp };
  });
  const W = 680, H = 235, pad = { l: 54, r: 16, t: 18, b: 30 };
  const maxY = Math.max(1000, ...data.map(d => Math.max(d.inc, d.exp))) * 1.12;
  const slot = (W - pad.l - pad.r) / 12;
  const yPos = v => H - pad.b - (Math.max(0, v) / maxY) * (H - pad.t - pad.b);

  let grid = "";
  for (let g = 0; g <= 4; g++) {
    const val = (maxY / 4) * g;
    const y = yPos(val);
    grid += `<line x1="${pad.l}" y1="${y}" x2="${W - pad.r}" y2="${y}" stroke="#E2E8F0" stroke-dasharray="3,3"/>`;
    grid += `<text x="${pad.l - 8}" y="${y + 4}" text-anchor="end" font-size="10" fill="#64748B">₹${Math.round(val/1000)}k</text>`;
  }

  const bars = data.map((d, i) => {
    const x0 = pad.l + i * slot + 6;
    const bw = Math.max(8, (slot - 16) / 2);
    const hInc = (H - pad.b) - yPos(d.inc);
    const hExp = (H - pad.b) - yPos(d.exp);
    return `
      <rect x="${x0}" y="${yPos(d.inc)}" width="${bw}" height="${hInc}" rx="2" fill="#0D9488"><title>${d.label} Income: ${fmtINR(d.inc)}</title></rect>
      <rect x="${x0 + bw + 2}" y="${yPos(d.exp)}" width="${bw}" height="${hExp}" rx="2" fill="#1D4ED8"><title>${d.label} Expense: ${fmtINR(d.exp)}</title></rect>
      <text x="${x0 + bw}" y="${H - 10}" text-anchor="middle" font-size="10" fill="#475569">${d.label}</text>`;
  }).join("");

  document.getElementById("chartIncExp").innerHTML = `<svg class="chart" viewBox="0 0 ${W} ${H}">${grid}${bars}</svg>`;
}

function renderPaymentMethods(txns) {
  const byPm = {};
  txns.filter(t => t.transaction_type === "Expense").forEach(t => {
    if (!byPm[t.payment_method]) byPm[t.payment_method] = { amt: 0, cnt: 0 };
    byPm[t.payment_method].amt += t.amount;
    byPm[t.payment_method].cnt += 1;
  });
  const rows = Object.entries(byPm).sort((a,b) => b[1].amt - a[1].amt);
  const total = rows.reduce((s, [,v]) => s + v.amt, 0);
  if (!total) { document.getElementById("chartPayment").innerHTML = `<div class="empty-state">No expense records.</div>`; return; }

  document.getElementById("chartPayment").innerHTML = rows.map(([pm, v], i) => {
    const pct = (v.amt / total) * 100;
    return `
      <div class="bar-row">
        <div class="bar-meta">
          <span><strong>${pm}</strong> (${v.cnt} txns)</span>
          <span>${fmtINR(v.amt)} &bull; ${pct.toFixed(1)}%</span>
        </div>
        <div class="bar-track">
          <div class="bar-fill" style="width:${pct.toFixed(1)}%;background:${PALETTE[i % PALETTE.length]}"></div>
        </div>
      </div>`;
  }).join("");
}

function renderTopCategories(txns) {
  const byCat = {};
  txns.filter(t => t.transaction_type !== "Income").forEach(t => {
    byCat[t.category] = (byCat[t.category] || 0) + t.net_expense_impact;
  });
  const rows = Object.entries(byCat).filter(([,v]) => v > 0).sort((a,b) => b[1] - a[1]).slice(0, 6);
  const maxVal = rows.length ? rows[0][1] : 1;
  if (!rows.length) { document.getElementById("chartTopCat").innerHTML = `<div class="empty-state">No spending records.</div>`; return; }

  document.getElementById("chartTopCat").innerHTML = rows.map(([cat, val], i) => `
    <div class="bar-row">
      <div class="bar-meta">
        <span>#${i + 1} <strong>${cat}</strong></span>
        <span>${fmtINR(val)}</span>
      </div>
      <div class="bar-track">
        <div class="bar-fill" style="width:${(val / maxVal * 100).toFixed(1)}%;background:#1D4ED8"></div>
      </div>
    </div>`).join("");
}

function renderBudgetVsActual(txns, budgets) {
  const byCat = {};
  budgets.forEach(b => {
    if (!byCat[b.category_name]) byCat[b.category_name] = { bud: 0, act: 0 };
    byCat[b.category_name].bud += b.monthly_budget_limit;
  });
  txns.filter(t => t.transaction_type !== "Income").forEach(t => {
    if (byCat[t.category]) byCat[t.category].act += t.net_expense_impact;
  });
  const rows = Object.entries(byCat).sort((a,b) => b[1].bud - a[1].bud);
  const maxV = Math.max(1, ...rows.map(([,v]) => Math.max(v.bud, v.act)));

  document.getElementById("chartBvA").innerHTML = rows.map(([cat, v]) => {
    const util = v.bud > 0 ? (v.act / v.bud) * 100 : 0;
    const st = util > 100 ? "BREACHED" : (util >= 80 ? "WARNING" : "ON_TRACK");
    const col = st === "BREACHED" ? "#DC2626" : (st === "WARNING" ? "#D97706" : "#0D9488");
    return `
      <div class="bva-row">
        <strong>${cat}</strong>
        <div class="bva-bars">
          <div class="bva-bar" style="width:${(v.bud/maxV*100).toFixed(1)}%;background:#CBD5E1" title="Budget: ${fmtINR(v.bud)}"></div>
          <div class="bva-bar" style="width:${(Math.max(0,v.act)/maxV*100).toFixed(1)}%;background:${col}" title="Actual: ${fmtINR(v.act)}"></div>
        </div>
        <div style="text-align:right;font-variant-numeric:tabular-nums">${fmtINR(v.act)} / ${fmtINR(v.bud)}</div>
        <div style="text-align:right"><span class="badge ${st}">${util.toFixed(0)}%</span></div>
      </div>`;
  }).join("");
}

function renderAlertsTable(txns, budgets) {
  const spendMap = {};
  txns.filter(t => t.transaction_type !== "Income").forEach(t => {
    const key = `${t.year_month}|${t.category}`;
    spendMap[key] = (spendMap[key] || 0) + t.net_expense_impact;
  });

  const alerts = [];
  budgets.forEach(b => {
    const key = `${b.year_month}|${b.category_name}`;
    const act = spendMap[key] || 0;
    const util = (act / b.monthly_budget_limit) * 100;
    if (util >= 80) {
      alerts.push({
        ym: b.year_month,
        cat: b.category_name,
        bud: b.monthly_budget_limit,
        act,
        variance: b.monthly_budget_limit - act,
        util,
        status: util > 100 ? "BREACHED" : "WARNING",
      });
    }
  });

  alerts.sort((a,b) => b.util - a.util);
  const breachedCnt = alerts.filter(a => a.status === "BREACHED").length;
  const warnCnt = alerts.filter(a => a.status === "WARNING").length;
  const limit = showAllAlerts ? alerts.length : 15;
  const btn = document.getElementById("toggleAlertsBtn");
  btn.style.display = alerts.length > 15 ? "inline-block" : "none";
  btn.textContent = showAllAlerts ? "Show Top 15" : `Show All (${alerts.length})`;
  document.getElementById("alertCountLabel").textContent = `${breachedCnt} Breached • ${warnCnt} Warning`;

  const tbody = document.getElementById("alertsBody");
  if (!alerts.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="empty-state">All categories are safely below 80% budget utilisation for this selection.</td></tr>`;
    return;
  }
  tbody.innerHTML = alerts.slice(0, limit).map(a => `
    <tr>
      <td>${a.ym}</td>
      <td><strong>${a.cat}</strong></td>
      <td class="num">${fmtINR2(a.bud)}</td>
      <td class="num">${fmtINR2(a.act)}</td>
      <td class="num" style="color:${a.variance < 0 ? '#DC2626' : '#0F766E'}">${fmtINR2(a.variance)}</td>
      <td class="num"><strong>${a.util.toFixed(1)}%</strong></td>
      <td><span class="badge ${a.status}">${a.status}</span></td>
    </tr>`).join("");
}

initFilters();
render();
</script>
</body>
</html>
"""


def main() -> None:
    ensure_directories()
    if not CLEAN_TRANSACTIONS_CSV.exists() or not FACT_BUDGETS_CSV.exists():
        raise FileNotFoundError("Cleaned CSVs missing. Run 01_generate_raw_data.py and 02_clean_and_eda.py first.")
    txns = pd.read_csv(CLEAN_TRANSACTIONS_CSV, encoding="utf-8")
    budgets = pd.read_csv(FACT_BUDGETS_CSV, encoding="utf-8")

    txns_records = txns[[
        "transaction_id", "transaction_date", "year", "month", "year_month",
        "transaction_type", "category", "payment_method", "amount", "net_expense_impact"
    ]].to_dict(orient="records")

    budget_records = budgets[[
        "budget_year", "budget_month", "year_month", "category_name", "monthly_budget_limit"
    ]].to_dict(orient="records")

    html = (
        HTML_TEMPLATE
        .replace("__TXNS_JSON__", json.dumps(txns_records))
        .replace("__BUDGETS_JSON__", json.dumps(budget_records))
    )

    out_path = WEB_DASHBOARD_DIR / "index.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"[OK] Built interactive web dashboard ({len(txns_records)} txns embedded) -> {out_path}")


if __name__ == "__main__":
    main()
