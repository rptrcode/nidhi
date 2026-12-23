/**
 * NidhiWealth SPA Controller — Desktop & Mobile Indian Personal Finance App.
 */

import {
  api,
  avatarColor,
  esc,
  formatDisplayDate,
  formatINR,
  formatShortDate,
  showToast,
} from "./api.js";
import { renderAnalyticsBarChart, renderWealthAreaChart } from "./charts.js";
import {
  initModalShell,
  openAccountModal,
  openBillModal,
  openPayBillModal,
  openPayCardModal,
  openReminderModal,
  openTransactionModal,
  openVehicleModal,
} from "./modals.js";

const state = {
  view: "dashboard",
  period: "month",
  search: "",
  txAccountFilter: "",
  txTypeFilter: "",
  txTagFilter: "",
  selectedBankId: null,
  selectedCardId: null,
  selectedVehicleId: null,
  settings: { user_name: "Welcome" },
  dashboard: null,
  accounts: [],
  transactions: [],
  bills: [],
  vehicles: [],
  reminders: { unified: [], custom: [] },
  tags: [],
  quotas: null,
  smsPreview: [],
  importPreview: null,
  importAccountId: null,
  importSource: "csv",
};

// ---------------------------------------------------------------------------
// Data Loading
// ---------------------------------------------------------------------------
async function loadAllData() {
  const [settings, dashboard, accounts, transactions, bills, vehicles, reminders, tags, quotas] =
    await Promise.all([
      api("/api/settings"),
      api(`/api/dashboard?period=${state.period}`),
      api("/api/accounts"),
      api("/api/transactions?limit=500"),
      api("/api/bills"),
      api("/api/vehicles"),
      api("/api/reminders"),
      api("/api/tags"),
      api("/api/quotas"),
    ]);

  state.settings = settings;
  state.dashboard = dashboard;
  state.accounts = accounts;
  state.transactions = transactions;
  state.bills = bills;
  state.vehicles = vehicles;
  state.reminders = reminders;
  state.tags = tags;
  state.quotas = quotas;

  updateHeaderChrome();
  renderCurrentView();
}

async function refreshDashboardPeriod(period) {
  state.period = period;
  state.dashboard = await api(`/api/dashboard?period=${period}`);
  renderCurrentView();
}

function updateHeaderChrome() {
  const hr = new Date().getHours();
  const greet = hr < 12 ? "Good morning" : hr < 17 ? "Good afternoon" : "Good evening";
  const name = state.settings?.user_name || "Welcome";
  document.getElementById("greetingTitle").textContent =
    name === "Welcome" ? `${greet}!` : `${greet}, ${name}`;
  document.getElementById("userChipName").textContent = name;
  document.getElementById("userAvatar").textContent = (name[0] || "U").toUpperCase();

  const urgentCount = (state.reminders?.unified || []).filter(
    (r) => r.urgency === "overdue" || r.urgency === "soon"
  ).length;
  const totalRem = (state.reminders?.unified || []).length;
  const bellBadge = document.getElementById("bellBadge");
  const sideBadge = document.getElementById("sidebarReminderBadge");
  [bellBadge, sideBadge].forEach((b) => {
    if (!b) return;
    const count = urgentCount || totalRem;
    b.textContent = String(count);
    b.classList.toggle("hidden", count === 0);
  });
}

function setView(viewName) {
  state.view = viewName;
  document.querySelectorAll("[data-nav]").forEach((el) => {
    el.classList.toggle("active", el.dataset.nav === viewName);
  });
  closeDrawer();
  renderCurrentView();
}

function closeDrawer() {
  document.getElementById("sidebar")?.classList.remove("open");
  document.getElementById("drawerOverlay")?.classList.add("hidden");
}

// ---------------------------------------------------------------------------
// Shared Transaction List Renderer (grouped by date like app1.webp)
// ---------------------------------------------------------------------------
function renderGroupedTransactions(txs, { maxItems = 12, showActions = false } = {}) {
  const slice = txs.slice(0, maxItems);
  if (!slice.length) {
    return `
      <div class="empty-state">
        <div class="empty-state-icon">📒</div>
        <h3>No transactions yet</h3>
        <p>Add a manual entry, paste a bank/card SMS, or import a CSV / Excel statement.</p>
        <div class="empty-actions">
          <button class="btn btn-primary btn-sm" data-action="add-tx">+ Manual Entry</button>
          <button class="btn btn-soft btn-sm" data-nav-jump="sms">Paste SMS / Import</button>
        </div>
      </div>
    `;
  }

  const groups = new Map();
  for (const t of slice) {
    if (!groups.has(t.tx_date)) groups.set(t.tx_date, []);
    groups.get(t.tx_date).push(t);
  }

  let html = "";
  for (const [iso, items] of groups.entries()) {
    html += `<div class="tx-group-label">${esc(formatDisplayDate(iso))}</div>`;
    for (const t of items) {
      const sign = t.tx_type === "income" ? "+" : t.tx_type === "expense" ? "-" : "⇄ ";
      const letter = (t.merchant || t.category || "T")[0].toUpperCase();
      const color = avatarColor(t.category || t.merchant);
      const acctText = t.to_account_name
        ? `${t.account_name} → ${t.to_account_name}`
        : t.account_name;
      html += `
        <div class="tx-row">
          <div class="tx-avatar" style="background:${color}">${esc(letter)}</div>
          <div class="tx-info">
            <div class="tx-merchant">${esc(t.merchant)}</div>
            <div class="tx-meta">
              <span>${esc(acctText)}</span>
              <span>·</span>
              <span class="badge badge-purple">${esc(t.category)}</span>
              ${t.vehicle_name ? `<span class="badge badge-blue">🚗 ${esc(t.vehicle_name)}</span>` : ""}
              ${t.source && t.source !== "manual" ? `<span class="badge">${esc(t.source.toUpperCase())}</span>` : ""}
            </div>
          </div>
          <div class="tx-amount ${t.tx_type}">${sign}${formatINR(t.amount)}</div>
          ${
            showActions
              ? `<div class="tx-actions">
                  <button class="btn btn-outline btn-xs" data-edit-tx="${t.id}" title="Edit">✎</button>
                  <button class="btn btn-danger btn-xs" data-del-tx="${t.id}" title="Delete">✕</button>
                </div>`
              : ""
          }
        </div>
      `;
    }
  }
  return html;
}

// ---------------------------------------------------------------------------
// View 1: Dashboard (Closely modeled on app1.webp)
// ---------------------------------------------------------------------------
function renderDashboard() {
  const d = state.dashboard;
  const ov = d?.overview || {
    net_worth: 0,
    bank_total: 0,
    cash_total: 0,
    wallet_total: 0,
    credit_card_used: 0,
    credit_card_limit: 0,
    income: 0,
    expense: 0,
    net_savings: 0,
    savings_rate: 0,
  };

  const qBuckets = (d?.quotas?.buckets || []).filter((b) => ["credit_card", "bank", "cash"].includes(b.key));
  const totalQuotaSet = qBuckets.reduce((s, b) => s + (b.quota || 0), 0);
  const totalMonthSpent = qBuckets.reduce((s, b) => s + (b.spent || 0), 0);
  const segColors = { credit_card: "#7C69EF", bank: "#38BDF8", cash: "#34D399" };

  // Filter dashboard transactions
  let dashTxs = state.transactions;
  if (state.txAccountFilter) {
    const aid = Number(state.txAccountFilter);
    dashTxs = dashTxs.filter((t) => t.account_id === aid || t.to_account_id === aid);
  }
  if (state.search) {
    const q = state.search.toLowerCase();
    dashTxs = dashTxs.filter((t) =>
      `${t.merchant} ${t.category} ${(t.tags || []).join(" ")} ${t.account_name} ${t.notes}`.toLowerCase().includes(q)
    );
  }

  const periodLabels = { week: "Week", month: "Month", qtr: "Qtr", year: "Year" };
  const incDelta =
    ov.income_delta_pct != null ? `${ov.income_delta_pct >= 0 ? "+" : ""}${ov.income_delta_pct}% vs prev` : "Current period";
  const expDelta =
    ov.expense_delta_pct != null ? `${ov.expense_delta_pct >= 0 ? "+" : ""}${ov.expense_delta_pct}% vs prev` : `${ov.savings_rate}% savings rate`;

  const topCats = (d?.categories || []).slice(0, 4);
  const urgentRem = d?.urgent_reminders || [];

  return `
    ${
      state.accounts.length === 0
        ? `
        <div class="card" style="margin-bottom:20px;background:linear-gradient(120deg,#f5f3ff,#eef4ff);border-color:#dcd6fe;">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;">
            <div>
              <h3 style="font-size:1rem;margin-bottom:4px;">Start building your Indian wealth dashboard</h3>
              <p style="font-size:0.84rem;color:var(--text-secondary);">
                Your database is clean and ready. Add your first Bank, Credit Card, Cash wallet, or Amazon/Flipkart wallet — or try importing a statement / SMS.
              </p>
            </div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button class="btn btn-primary btn-sm" data-add-account="bank">+ Add Bank</button>
              <button class="btn btn-soft btn-sm" data-add-account="credit_card">+ Add Card</button>
              <button class="btn btn-outline btn-sm" data-add-account="cash">+ Add Cash</button>
              <button class="btn btn-outline btn-sm" data-add-account="wallet">+ Add Wallet</button>
            </div>
          </div>
        </div>`
        : ""
    }

    <section class="dash-top-grid">
      <!-- Overview 3 Pastel Cards -->
      <div>
        <div class="section-header">
          <h2 class="section-title">Overview</h2>
          <span style="font-size:0.78rem;color:var(--text-muted);">
            Bank ${formatINR(ov.bank_total)} · Cash ${formatINR(ov.cash_total)} · Wallets ${formatINR(ov.wallet_total)}
          </span>
        </div>
        <div class="overview-cards">
          <div class="stat-card blue">
            <div class="stat-card-top">
              <div><span class="stat-icon">💼</span>Net Worth</div>
              <span class="badge" style="background:rgba(255,255,255,0.65);">INR</span>
            </div>
            <div>
              <div class="stat-value">${formatINR(ov.net_worth)}</div>
              <div class="stat-sub">CC Due: ${formatINR(ov.credit_card_used)}</div>
            </div>
          </div>

          <div class="stat-card purple">
            <div class="stat-card-top">
              <div><span class="stat-icon">↙</span>Income</div>
              <span style="font-size:0.74rem;opacity:0.75;">${periodLabels[state.period]}</span>
            </div>
            <div>
              <div class="stat-value">${formatINR(ov.income)}</div>
              <div class="stat-sub">${esc(incDelta)}</div>
            </div>
          </div>

          <div class="stat-card green">
            <div class="stat-card-top">
              <div><span class="stat-icon">↗</span>Expenses</div>
              <span style="font-size:0.74rem;opacity:0.75;">${periodLabels[state.period]}</span>
            </div>
            <div>
              <div class="stat-value">${formatINR(ov.expense)}</div>
              <div class="stat-sub">${esc(expDelta)}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Analytics Period Bar Chart -->
      <div class="analytics-panel">
        <div class="section-header">
          <h2 class="section-title">Analytics</h2>
          <div class="period-pills">
            ${["week", "month", "qtr", "year"]
              .map(
                (p) =>
                  `<button class="pill-btn ${state.period === p ? "active" : ""}" data-period="${p}">${periodLabels[p]}</button>`
              )
              .join("")}
          </div>
        </div>
        <div>
          <div class="analytics-headline">Net savings (${periodLabels[state.period]})</div>
          <div class="analytics-big">${formatINR(ov.net_savings)}</div>
        </div>
        <div class="chart-wrap">
          ${renderAnalyticsBarChart(d?.analytics_bars || [])}
        </div>
      </div>
    </section>

    <section class="dash-bottom-grid">
      <!-- Left: Transactions Panel -->
      <div>
        <div class="section-header">
          <h2 class="section-title">Transactions</h2>
          <button class="btn btn-outline btn-xs" data-nav-jump="transactions">View all →</button>
        </div>
        <div class="panel">
          <div class="filter-row">
            <select id="dashAccFilter" class="filter-select" aria-label="Filter by account">
              <option value="">All cards &amp; accounts</option>
              ${state.accounts
                .map(
                  (a) =>
                    `<option value="${a.id}" ${Number(state.txAccountFilter) === a.id ? "selected" : ""}>${esc(a.name)}</option>`
                )
                .join("")}
            </select>
          </div>
          ${renderGroupedTransactions(dashTxs, { maxItems: 8 })}
        </div>
      </div>

      <!-- Right: Action, Monthly Quotas, Top Tags, Wealth Trend & Reminders -->
      <div>
        <div class="section-header">
          <h2 class="section-title">Action &amp; Quotas</h2>
          <button class="btn btn-outline btn-xs" data-nav-jump="quotas">Manage Quotas</button>
        </div>

        <div class="action-strip">
          <div class="quick-action-stack">
            <button class="qa-tile" data-action="add-tx"><span>＋</span><strong>Manual Entry</strong></button>
            <button class="qa-tile" data-nav-jump="sms"><span>✉</span><strong>Paste SMS</strong></button>
            <button class="qa-tile" data-nav-jump="sms"><span>📄</span><strong>Import XLS/CSV</strong></button>
            <button class="qa-tile" data-nav-jump="bills"><span>⚡</span><strong>Pay Bills</strong></button>
          </div>

          <div class="card-soft" style="cursor:pointer;" data-nav-jump="quotas">
            <div style="font-size:0.82rem;color:var(--text-secondary);font-weight:600;">Monthly Quotas (Credit / Bank / Cash)</div>
            <div style="font-size:1.25rem;font-weight:800;margin-top:6px;">
              ${formatINR(totalMonthSpent)}
              <span style="font-size:0.75rem;color:var(--text-muted);font-weight:500;">
                ${totalQuotaSet > 0 ? `/ ${formatINR(totalQuotaSet)}` : "· Set quotas"}
              </span>
            </div>
            <div class="segmented-bar">
              ${qBuckets
                .map((b) => {
                  const denom = Math.max(totalQuotaSet, totalMonthSpent, 1);
                  const w = Math.min(100, Math.round((b.spent / denom) * 100));
                  return `<div class="seg" style="width:${w}%;background:${segColors[b.key]}" title="${b.label}: ${formatINR(b.spent)}"></div>`;
                })
                .join("")}
            </div>
            <div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap;font-size:0.72rem;color:var(--text-muted);">
              ${qBuckets
                .map((b) => `<span><i style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${segColors[b.key]};margin-right:3px;"></i>${b.label.split(" ")[0]}: ${formatINR(b.spent)}</span>`)
                .join("")}
            </div>
          </div>

          <div class="card-soft">
            <div style="font-size:0.82rem;color:var(--text-secondary);font-weight:600;margin-bottom:8px;">Top Spends</div>
            ${
              topCats.length
                ? topCats
                    .map(
                      (c) => `
                    <div style="display:flex;justify-content:space-between;font-size:0.78rem;padding:3px 0;">
                      <span style="color:var(--text-main);font-weight:600;">${esc(c.category)}</span>
                      <span style="color:var(--text-secondary);">${formatINR(c.total)}</span>
                    </div>`
                    )
                    .join("")
                : `<p style="font-size:0.78rem;color:var(--text-muted);">Tag expenses like Entertainment, Books, Fuel, Utility to see top spends.</p>`
            }
          </div>
        </div>

        <!-- Wealth Trend Curve -->
        <div class="card" style="margin-bottom:16px;">
          <div class="section-header" style="margin-bottom:6px;">
            <h3 class="section-title" style="font-size:0.98rem;">Wealth Trend</h3>
            <span class="badge badge-purple">${periodLabels[state.period]} net worth</span>
          </div>
          ${renderWealthAreaChart(d?.wealth_trend || [])}
        </div>

        <!-- Upcoming Reminders Strip -->
        <div class="card-soft">
          <div class="section-header" style="margin-bottom:8px;">
            <h3 class="section-title" style="font-size:0.94rem;">Upcoming Reminders (Bills, Cards &amp; Vehicles)</h3>
            <button class="btn btn-outline btn-xs" data-nav-jump="bills">All Reminders →</button>
          </div>
          ${
            urgentRem.length
              ? urgentRem
                  .map((r) => {
                    const bClass = r.urgency === "overdue" ? "badge-red" : r.urgency === "soon" ? "badge-amber" : "badge-purple";
                    const dueTxt = r.days_left < 0 ? `${Math.abs(r.days_left)}d overdue` : r.days_left === 0 ? "Due today" : `In ${r.days_left}d`;
                    return `
                      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;padding:7px 0;border-bottom:1px solid var(--border);">
                        <div>
                          <div style="font-size:0.84rem;font-weight:600;">${esc(r.title)}</div>
                          <div style="font-size:0.74rem;color:var(--text-muted);">${esc(r.category)} · ${esc(formatShortDate(r.due_date))}</div>
                        </div>
                        <div style="display:flex;align-items:center;gap:8px;">
                          ${r.amount > 0 ? `<strong style="font-size:0.84rem;">${formatINR(r.amount)}</strong>` : ""}
                          <span class="badge ${bClass}">${dueTxt}</span>
                        </div>
                      </div>
                    `;
                  })
                  .join("")
              : `<p style="font-size:0.8rem;color:var(--text-muted);">No upcoming bill, credit card, or vehicle reminders. Add Electricity/Gas bills or Credit Card due dates to track them here.</p>`
          }
        </div>
      </div>
    </section>
  `;
}

// ---------------------------------------------------------------------------
// View 2: Full Transactions Ledger
// ---------------------------------------------------------------------------
function renderTransactionsView() {
  let list = state.transactions;
  if (state.txAccountFilter) {
    const aid = Number(state.txAccountFilter);
    list = list.filter((t) => t.account_id === aid || t.to_account_id === aid);
  }
  if (state.txTypeFilter) {
    list = list.filter((t) => t.tx_type === state.txTypeFilter);
  }
  if (state.txTagFilter) {
    const tf = state.txTagFilter.toLowerCase();
    list = list.filter(
      (t) => (t.category || "").toLowerCase() === tf || (t.tags || []).some((x) => x.toLowerCase() === tf)
    );
  }
  if (state.search) {
    const q = state.search.toLowerCase();
    list = list.filter((t) =>
      `${t.merchant} ${t.category} ${(t.tags || []).join(" ")} ${t.account_name} ${t.notes}`.toLowerCase().includes(q)
    );
  }

  return `
    <div class="section-header">
      <h2 class="section-title">All Transactions (${list.length})</h2>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <a class="btn btn-outline btn-sm" href="/api/export/csv">↓ CSV</a>
        <a class="btn btn-outline btn-sm" href="/api/export/xlsx">↓ Excel</a>
        <button class="btn btn-primary btn-sm" data-action="add-tx">+ Manual Entry</button>
      </div>
    </div>

    <div class="card">
      <div class="filter-row">
        <select id="txAccSel" class="filter-select">
          <option value="">All Accounts</option>
          ${state.accounts.map((a) => `<option value="${a.id}" ${Number(state.txAccountFilter) === a.id ? "selected" : ""}>${esc(a.name)} (${a.account_type.replace("_", " ")})</option>`).join("")}
        </select>
        <select id="txTypeSel" class="filter-select">
          <option value="">All Types</option>
          <option value="expense" ${state.txTypeFilter === "expense" ? "selected" : ""}>Expense</option>
          <option value="income" ${state.txTypeFilter === "income" ? "selected" : ""}>Income</option>
          <option value="transfer" ${state.txTypeFilter === "transfer" ? "selected" : ""}>Transfer</option>
        </select>
        <select id="txTagSel" class="filter-select">
          <option value="">All Categories / Tags</option>
          ${state.tags.map((t) => `<option value="${esc(t.name)}" ${state.txTagFilter === t.name ? "selected" : ""}>${esc(t.name)}</option>`).join("")}
        </select>
        ${
          state.txAccountFilter || state.txTypeFilter || state.txTagFilter
            ? `<button class="btn btn-soft btn-xs" id="clearTxFilters">Clear filters</button>`
            : ""
        }
      </div>

      ${renderGroupedTransactions(list, { maxItems: 200, showActions: true })}
    </div>
  `;
}

// ---------------------------------------------------------------------------
// View 3: Banking (Multiple Banks + Transactions)
// ---------------------------------------------------------------------------
function renderBankingView() {
  const banks = state.accounts.filter((a) => a.account_type === "bank");
  const totalBank = banks.reduce((s, a) => s + Number(a.balance || 0), 0);
  const bankIds = new Set(banks.map((b) => b.id));
  const bankTxs = state.transactions.filter((t) =>
    state.selectedBankId
      ? t.account_id === state.selectedBankId || t.to_account_id === state.selectedBankId
      : bankIds.has(t.account_id) || bankIds.has(t.to_account_id)
  );

  return `
    <div class="section-header">
      <div>
        <h2 class="section-title">Banking · Total ${formatINR(totalBank)}</h2>
        <p style="font-size:0.8rem;color:var(--text-muted);">Multiple Indian bank accounts synced from CSV/Excel statements, SMS alerts &amp; manual entries.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-soft btn-sm" data-nav-jump="sms">Import Bank CSV / Excel</button>
        <button class="btn btn-primary btn-sm" data-add-account="bank">+ Add Bank Account</button>
      </div>
    </div>

    ${
      banks.length
        ? `
        <div class="grid-auto" style="margin-bottom:20px;">
          ${banks
            .map(
              (b) => `
            <div class="card" style="border-top:4px solid ${esc(b.color || "#4F6BED")};${state.selectedBankId === b.id ? "outline:2px solid var(--primary);" : ""}">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;">
                <div>
                  <div style="font-weight:700;font-size:1rem;">${esc(b.name)}</div>
                  <div style="font-size:0.78rem;color:var(--text-muted);">${esc(b.institution || "Bank")} ${b.last4 ? `· A/c XX${esc(b.last4)}` : ""}</div>
                </div>
                <span class="badge badge-blue">Bank</span>
              </div>
              <div style="font-size:1.5rem;font-weight:800;margin:14px 0 12px;">${formatINR(b.balance)}</div>
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                <button class="btn btn-soft btn-xs" data-select-bank="${b.id}">${state.selectedBankId === b.id ? "Showing Txns" : "Transactions"}</button>
                <button class="btn btn-outline btn-xs" data-tx-preset-acc="${b.id}">+ Entry</button>
                <button class="btn btn-outline btn-xs" data-edit-acc="${b.id}">Edit</button>
                <button class="btn btn-danger btn-xs" data-del-acc="${b.id}">Delete</button>
              </div>
            </div>
          `
            )
            .join("")}
        </div>`
        : `
        <div class="card" style="margin-bottom:20px;">
          <div class="empty-state">
            <div class="empty-state-icon">🏛</div>
            <h3>No bank accounts added yet</h3>
            <p>Add your HDFC, SBI, ICICI, Axis, Kotak, or any other bank account (include the last 4 digits for automatic SMS matching!).</p>
            <button class="btn btn-primary" data-add-account="bank">+ Add First Bank Account</button>
          </div>
        </div>`
    }

    <div class="card">
      <div class="section-header">
        <h3 class="section-title" style="font-size:0.98rem;">
          ${state.selectedBankId ? `Transactions — ${esc(banks.find((b) => b.id === state.selectedBankId)?.name || "")}` : "All Bank Transactions"}
        </h3>
        ${state.selectedBankId ? `<button class="btn btn-outline btn-xs" id="showAllBanksBtn">Show all banks</button>` : ""}
      </div>
      ${renderGroupedTransactions(bankTxs, { maxItems: 60, showActions: true })}
    </div>
  `;
}

// ---------------------------------------------------------------------------
// View 4: Credit Cards (Usage vs Max Usage, Due Dates, Transactions)
// ---------------------------------------------------------------------------
function renderCardsView() {
  const cards = state.accounts.filter((a) => a.account_type === "credit_card");
  const totalUsed = cards.reduce((s, c) => s + Number(c.balance || 0), 0);
  const totalLimit = cards.reduce((s, c) => s + Number(c.credit_limit || 0), 0);
  const cardIds = new Set(cards.map((c) => c.id));
  const cardTxs = state.transactions.filter((t) =>
    state.selectedCardId
      ? t.account_id === state.selectedCardId || t.to_account_id === state.selectedCardId
      : cardIds.has(t.account_id) || cardIds.has(t.to_account_id)
  );

  return `
    <div class="section-header">
      <div>
        <h2 class="section-title">Credit Cards · Usage ${formatINR(totalUsed)} / ${formatINR(totalLimit)}</h2>
        <p style="font-size:0.8rem;color:var(--text-muted);">Track multiple cards, max usage limits, billing/due dates, and card bill payments.</p>
      </div>
      <button class="btn btn-primary btn-sm" data-add-account="credit_card">+ Add Credit Card</button>
    </div>

    ${
      cards.length
        ? `
        <div class="grid-auto" style="margin-bottom:20px;">
          ${cards
            .map((c) => {
              const limit = Number(c.credit_limit || 0);
              const used = Number(c.balance || 0);
              const avail = Math.max(0, limit - used);
              const pct = limit > 0 ? Math.min(100, Math.round((used / limit) * 100)) : 0;
              return `
                <div class="cc-card" style="background:linear-gradient(135deg, ${esc(c.color || "#5B4CE6")}, #8f7cf7);">
                  <div class="cc-card-top">
                    <div>
                      <div style="font-weight:700;font-size:1.05rem;">${esc(c.name)}</div>
                      <div style="font-size:0.78rem;opacity:0.85;">${esc(c.institution || "Credit Card")}</div>
                      <div class="cc-digits">•••• •••• •••• ${esc(c.last4 || "XXXX")}</div>
                    </div>
                    <span class="badge" style="background:rgba(255,255,255,0.22);color:#fff;">${pct}% used</span>
                  </div>

                  <div class="cc-usage-row">
                    <div>
                      <div style="opacity:0.8;font-size:0.72rem;">Current Usage</div>
                      <strong style="font-size:1.15rem;">${formatINR(used)}</strong>
                    </div>
                    <div style="text-align:right;">
                      <div style="opacity:0.8;font-size:0.72rem;">Max Usage (Limit)</div>
                      <strong>${formatINR(limit)}</strong>
                    </div>
                  </div>

                  <div class="cc-bar"><div class="cc-bar-fill" style="width:${pct}%"></div></div>
                  <div style="font-size:0.73rem;opacity:0.88;margin-top:6px;">Available: ${formatINR(avail)}</div>

                  <div class="cc-footer">
                    <span>Bill: ${c.billing_day ? `${c.billing_day}th` : "—"} · Due: ${c.due_day ? `${c.due_day}th` : "—"}</span>
                    <div style="display:flex;gap:5px;">
                      <button class="btn btn-xs" style="background:#fff;color:#4a3cc9;" data-pay-card="${c.id}">Pay Bill</button>
                      <button class="btn btn-xs" style="background:rgba(255,255,255,0.2);color:#fff;" data-select-card="${c.id}">Txns</button>
                      <button class="btn btn-xs" style="background:rgba(255,255,255,0.2);color:#fff;" data-edit-acc="${c.id}">✎</button>
                      <button class="btn btn-xs" style="background:rgba(255,255,255,0.2);color:#fff;" data-del-acc="${c.id}">✕</button>
                    </div>
                  </div>
                </div>
              `;
            })
            .join("")}
        </div>`
        : `
        <div class="card" style="margin-bottom:20px;">
          <div class="empty-state">
            <div class="empty-state-icon">💳</div>
            <h3>No credit cards added yet</h3>
            <p>Add your credit cards with credit limits, statement day, payment due date, and last 4 digits for automatic SMS tracking.</p>
            <button class="btn btn-primary" data-add-account="credit_card">+ Add First Credit Card</button>
          </div>
        </div>`
    }

    <div class="card">
      <div class="section-header">
        <h3 class="section-title" style="font-size:0.98rem;">
          ${state.selectedCardId ? `Card Transactions — ${esc(cards.find((c) => c.id === state.selectedCardId)?.name || "")}` : "All Credit Card Transactions"}
        </h3>
        ${state.selectedCardId ? `<button class="btn btn-outline btn-xs" id="showAllCardsBtn">Show all cards</button>` : ""}
      </div>
      ${renderGroupedTransactions(cardTxs, { maxItems: 60, showActions: true })}
    </div>
  `;
}

// ---------------------------------------------------------------------------
// View 5: Wallets (Amazon Pay, Flipkart, Paytm...) & Cash Handling
// ---------------------------------------------------------------------------
function renderWalletsAndCashView() {
  const cashAccs = state.accounts.filter((a) => a.account_type === "cash");
  const wallets = state.accounts.filter((a) => a.account_type === "wallet");
  const cashTotal = cashAccs.reduce((s, a) => s + Number(a.balance || 0), 0);
  const walletTotal = wallets.reduce((s, a) => s + Number(a.balance || 0), 0);
  const ids = new Set([...cashAccs, ...wallets].map((a) => a.id));
  const txs = state.transactions.filter((t) => ids.has(t.account_id) || ids.has(t.to_account_id));

  return `
    <div class="section-header">
      <div>
        <h2 class="section-title">Wallets &amp; Cash Handling</h2>
        <p style="font-size:0.8rem;color:var(--text-muted);">Manage Cash in Hand, ATM withdrawals, Amazon Pay, Flipkart SuperMoney / Gift Cards, Paytm, PhonePe &amp; FASTag.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-soft btn-sm" data-add-account="cash">+ Add Cash Account</button>
        <button class="btn btn-primary btn-sm" data-add-account="wallet">+ Add Wallet (Amazon / Flipkart)</button>
      </div>
    </div>

    <div class="grid-2" style="margin-bottom:20px;">
      <!-- Cash Handling -->
      <div class="card">
        <div class="section-header">
          <h3 class="section-title" style="font-size:0.98rem;">💵 Cash Handling · ${formatINR(cashTotal)}</h3>
          ${cashAccs.length ? `<button class="btn btn-soft btn-xs" data-tx-preset-acc="${cashAccs[0].id}">+ Cash Spend</button>` : ""}
        </div>
        ${
          cashAccs.length
            ? cashAccs
                .map(
                  (c) => `
                <div class="card-soft" style="margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
                  <div>
                    <div style="font-weight:700;">${esc(c.name)}</div>
                    <div style="font-size:1.3rem;font-weight:800;color:var(--success);margin-top:2px;">${formatINR(c.balance)}</div>
                  </div>
                  <div style="display:flex;gap:6px;flex-wrap:wrap;">
                    <button class="btn btn-primary btn-xs" data-tx-preset-acc="${c.id}">+ Spend</button>
                    <button class="btn btn-soft btn-xs" data-atm-to="${c.id}">ATM Load</button>
                    <button class="btn btn-outline btn-xs" data-edit-acc="${c.id}">Edit</button>
                    <button class="btn btn-danger btn-xs" data-del-acc="${c.id}">✕</button>
                  </div>
                </div>`
                )
                .join("")
            : `<div class="empty-state" style="padding:18px;">
                <p>Track pocket cash, home cash, and ATM withdrawals.</p>
                <button class="btn btn-soft btn-sm" data-add-account="cash">+ Create Cash in Hand</button>
               </div>`
        }
      </div>

      <!-- Digital Wallets -->
      <div class="card">
        <div class="section-header">
          <h3 class="section-title" style="font-size:0.98rem;">👛 Digital Wallets · ${formatINR(walletTotal)}</h3>
          <button class="btn btn-soft btn-xs" data-add-account="wallet">+ Add Wallet</button>
        </div>
        ${
          wallets.length
            ? wallets
                .map(
                  (w) => `
                <div class="card-soft" style="margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
                  <div>
                    <div style="font-weight:700;">${esc(w.name)}</div>
                    <div style="font-size:0.75rem;color:var(--text-muted);">${esc(w.institution || "Wallet")}</div>
                    <div style="font-size:1.25rem;font-weight:800;margin-top:2px;">${formatINR(w.balance)}</div>
                  </div>
                  <div style="display:flex;gap:6px;flex-wrap:wrap;">
                    <button class="btn btn-primary btn-xs" data-tx-preset-acc="${w.id}">+ Spend</button>
                    <button class="btn btn-soft btn-xs" data-atm-to="${w.id}">Top Up</button>
                    <button class="btn btn-outline btn-xs" data-edit-acc="${w.id}">Edit</button>
                    <button class="btn btn-danger btn-xs" data-del-acc="${w.id}">✕</button>
                  </div>
                </div>`
                )
                .join("")
            : `<div class="empty-state" style="padding:18px;">
                <p>Add Amazon Pay, Flipkart Gift Card / SuperMoney, Paytm, PhonePe, or FASTag.</p>
                <button class="btn btn-primary btn-sm" data-add-account="wallet">+ Add Amazon / Flipkart Wallet</button>
               </div>`
        }
      </div>
    </div>

    <div class="card">
      <div class="section-header">
        <h3 class="section-title" style="font-size:0.98rem;">Cash &amp; Wallet Transactions</h3>
      </div>
      ${renderGroupedTransactions(txs, { maxItems: 50, showActions: true })}
    </div>
  `;
}

// ---------------------------------------------------------------------------
// View 6: Bills (Electricity, Gas, Utilities) & Reminders
// ---------------------------------------------------------------------------
function renderBillsAndRemindersView() {
  const bills = state.bills || [];
  const unified = state.reminders?.unified || [];

  return `
    <div class="section-header">
      <div>
        <h2 class="section-title">Bills &amp; Payment Reminders</h2>
        <p style="font-size:0.8rem;color:var(--text-muted);">Manage Electricity, Gas, Broadband bills and get automatic reminders for bills, credit cards, and vehicle renewals.</p>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        <button class="btn btn-soft btn-sm" id="addReminderBtn">+ Custom Reminder</button>
        <button class="btn btn-primary btn-sm" id="addBillBtn">+ Add Electricity / Gas Bill</button>
      </div>
    </div>

    <div class="grid-2">
      <!-- Utility Bills -->
      <div class="card">
        <div class="section-header">
          <h3 class="section-title" style="font-size:0.98rem;">⚡ Utility Bills (${bills.length})</h3>
        </div>
        ${
          bills.length
            ? bills
                .map((b) => {
                  const icon = b.bill_type === "electricity" ? "⚡" : b.bill_type === "gas" ? "🔥" : "🧾";
                  return `
                    <div class="card-soft" style="margin-bottom:10px;">
                      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">
                        <div>
                          <div style="font-weight:700;">${icon} ${esc(b.name)}</div>
                          <div style="font-size:0.76rem;color:var(--text-muted);">
                            ${esc(b.provider || b.bill_type.toUpperCase())}${b.consumer_number ? ` · CA #${esc(b.consumer_number)}` : ""} · ${esc(b.recurrence)}
                          </div>
                          <div style="font-size:0.78rem;margin-top:4px;">Due: <strong>${esc(formatShortDate(b.due_date))}</strong>${b.last_paid_date ? ` · Last paid ${esc(formatShortDate(b.last_paid_date))}` : ""}</div>
                        </div>
                        <div style="text-align:right;">
                          <div style="font-weight:800;font-size:1.05rem;">${formatINR(b.amount)}</div>
                          <span class="badge ${b.status === "paid" ? "badge-green" : "badge-amber"}">${esc(b.status)}</span>
                        </div>
                      </div>
                      <div style="display:flex;gap:6px;margin-top:10px;flex-wrap:wrap;">
                        <button class="btn btn-primary btn-xs" data-pay-bill="${b.id}">Mark Paid</button>
                        <button class="btn btn-outline btn-xs" data-edit-bill="${b.id}">Edit</button>
                        <button class="btn btn-danger btn-xs" data-del-bill="${b.id}">Delete</button>
                      </div>
                    </div>
                  `;
                })
                .join("")
            : `<div class="empty-state">
                <div class="empty-state-icon">⚡</div>
                <h3>No utility bills yet</h3>
                <p>Add your Electricity (BESCOM, Tata Power, MSEDCL, Adani) or Gas (MGL, IGL, GAIL, Indane) bills to track due dates and pay in 1 click.</p>
                <button class="btn btn-primary btn-sm" id="emptyAddBillBtn">+ Add Bill</button>
               </div>`
        }
      </div>

      <!-- Unified Reminders -->
      <div class="card">
        <div class="section-header">
          <h3 class="section-title" style="font-size:0.98rem;">🔔 Active Reminders (${unified.length})</h3>
        </div>
        ${
          unified.length
            ? unified
                .map((r) => {
                  const badgeCls = r.urgency === "overdue" ? "badge-red" : r.urgency === "soon" ? "badge-amber" : "badge-purple";
                  const when = r.days_left < 0 ? `${Math.abs(r.days_left)}d overdue` : r.days_left === 0 ? "Due Today" : `In ${r.days_left} days`;
                  return `
                    <div class="card-soft" style="margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;">
                      <div>
                        <div style="font-weight:700;font-size:0.9rem;">${esc(r.title)}</div>
                        <div style="font-size:0.76rem;color:var(--text-muted);">${esc(r.category)} · ${esc(formatShortDate(r.due_date))}${r.notes ? ` · ${esc(r.notes)}` : ""}</div>
                      </div>
                      <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                        ${r.amount > 0 ? `<strong>${formatINR(r.amount)}</strong>` : ""}
                        <span class="badge ${badgeCls}">${when}</span>
                        ${r.source_type === "bill" ? `<button class="btn btn-primary btn-xs" data-pay-bill="${r.source_id}">Pay</button>` : ""}
                        ${r.source_type === "credit_card" ? `<button class="btn btn-primary btn-xs" data-pay-card="${r.source_id}">Pay Card</button>` : ""}
                        ${r.source_type === "custom" ? `<button class="btn btn-success btn-xs" data-done-rem="${r.source_id}">Done</button><button class="btn btn-danger btn-xs" data-del-rem="${r.source_id}">✕</button>` : ""}
                      </div>
                    </div>
                  `;
                })
                .join("")
            : `<div class="empty-state">
                <div class="empty-state-icon">🔔</div>
                <h3>All caught up!</h3>
                <p>Reminders auto-appear here from Electricity/Gas bills, Credit Card due dates, Vehicle Insurance/PUC renewals, and custom reminders.</p>
               </div>`
        }
      </div>
    </div>
  `;
}

// ---------------------------------------------------------------------------
// View 7: Vehicles (Car / Bike Management) & Spend Tags
// ---------------------------------------------------------------------------
function renderVehiclesAndTagsView() {
  const vehicles = state.vehicles || [];
  const tags = state.tags || [];
  const vehTxs = state.selectedVehicleId
    ? state.transactions.filter((t) => t.vehicle_id === state.selectedVehicleId)
    : state.transactions.filter((t) => t.vehicle_id != null);

  return `
    <div class="section-header">
      <div>
        <h2 class="section-title">Car / Bike Management &amp; Spend Tags</h2>
        <p style="font-size:0.8rem;color:var(--text-muted);">Track fuel, service, insurance &amp; PUC for each vehicle, and tag any spend (Entertainment, Education, Books, Utility, etc.).</p>
      </div>
      <button class="btn btn-primary btn-sm" id="addVehicleBtn">+ Add Car / Bike</button>
    </div>

    ${
      vehicles.length
        ? `
        <div class="grid-auto" style="margin-bottom:20px;">
          ${vehicles
            .map((v) => {
              const icon = v.vehicle_type === "bike" || v.vehicle_type === "scooter" ? "🏍" : "🚗";
              return `
                <div class="card" style="${state.selectedVehicleId === v.id ? "outline:2px solid var(--primary);" : ""}">
                  <div style="display:flex;justify-content:space-between;align-items:flex-start;">
                    <div>
                      <div style="font-weight:700;font-size:1rem;">${icon} ${esc(v.name)}</div>
                      <div style="font-size:0.78rem;color:var(--text-muted);">${esc(v.reg_number || "No Reg No")} · ${esc(v.fuel_type.toUpperCase())} · ${Number(v.odometer_km || 0).toLocaleString("en-IN")} km</div>
                    </div>
                    <span class="badge badge-blue">${esc(v.vehicle_type)}</span>
                  </div>
                  <div style="font-size:1.35rem;font-weight:800;margin:12px 0 8px;">${formatINR(v.total_spend)} <span style="font-size:0.75rem;color:var(--text-muted);font-weight:500;">(${v.tx_count} entries)</span></div>
                  <div style="font-size:0.76rem;color:var(--text-secondary);display:flex;flex-direction:column;gap:3px;margin-bottom:12px;">
                    <span>Insurance due: <strong>${esc(formatShortDate(v.insurance_due))}</strong></span>
                    <span>PUC due: <strong>${esc(formatShortDate(v.puc_due))}</strong></span>
                    <span>Service due: <strong>${esc(formatShortDate(v.service_due))}</strong></span>
                  </div>
                  <div style="display:flex;gap:6px;flex-wrap:wrap;">
                    <button class="btn btn-primary btn-xs" data-log-veh="${v.id}">+ Fuel / Service</button>
                    <button class="btn btn-soft btn-xs" data-select-veh="${v.id}">History</button>
                    <button class="btn btn-outline btn-xs" data-edit-veh="${v.id}">Edit</button>
                    <button class="btn btn-danger btn-xs" data-del-veh="${v.id}">✕</button>
                  </div>
                </div>
              `;
            })
            .join("")}
        </div>`
        : `
        <div class="card" style="margin-bottom:20px;">
          <div class="empty-state">
            <div class="empty-state-icon">🚗</div>
            <h3>No cars or bikes added yet</h3>
            <p>Add your car or bike to track Petrol/Diesel/EV fuel, periodic maintenance, FASTag tolls, and Insurance/PUC renewal reminders.</p>
            <button class="btn btn-primary btn-sm" id="emptyAddVehBtn">+ Add Car or Bike</button>
          </div>
        </div>`
    }

    <div class="grid-2">
      <!-- Spend Tags Manager -->
      <div class="card">
        <div class="section-header">
          <h3 class="section-title" style="font-size:0.98rem;">🏷 Spend Tags &amp; Categories</h3>
        </div>
        <form id="newTagForm" style="display:flex;gap:8px;margin-bottom:14px;">
          <input class="form-control" name="name" required placeholder="Add custom tag (e.g. Kids, Gym, Pets)..." style="flex:1;" />
          <button type="submit" class="btn btn-primary btn-sm">+ Add Tag</button>
        </form>
        <div style="display:flex;flex-wrap:wrap;gap:8px;">
          ${tags
            .map(
              (t) => `
              <span class="badge badge-purple" style="padding:6px 12px;font-size:0.8rem;cursor:pointer;" data-filter-tag="${esc(t.name)}" title="View transactions with this tag">
                ${esc(t.name)}
                <button type="button" data-del-tag="${t.id}" style="border:none;background:none;color:inherit;margin-left:4px;cursor:pointer;font-weight:700;">×</button>
              </span>`
            )
            .join("")}
        </div>
      </div>

      <!-- Vehicle Transactions -->
      <div class="card">
        <div class="section-header">
          <h3 class="section-title" style="font-size:0.98rem;">Vehicle Spend History</h3>
          ${state.selectedVehicleId ? `<button class="btn btn-outline btn-xs" id="clearVehSel">Show all</button>` : ""}
        </div>
        ${renderGroupedTransactions(vehTxs, { maxItems: 25, showActions: true })}
      </div>
    </div>
  `;
}

// ---------------------------------------------------------------------------
// View 8: Monthly Quota Management (Credit / Bank / Cash / Wallet)
// ---------------------------------------------------------------------------
function renderQuotasView() {
  const q = state.quotas || { month: "", days_left: 1, buckets: [], per_account: [] };
  return `
    <div class="section-header">
      <div>
        <h2 class="section-title">Monthly Quota Management (${esc(q.month)})</h2>
        <p style="font-size:0.8rem;color:var(--text-muted);">Set monthly spending caps for Credit Cards, Bank Accounts, Cash, and Wallets (${q.days_left} days left this month).</p>
      </div>
    </div>

    <div class="grid-2" style="margin-bottom:20px;">
      ${q.buckets
        .map((b) => {
          const pctBar = Math.min(100, Math.round(b.percent || 0));
          const statusCls = b.status === "exceeded" ? "badge-red" : b.status === "warning" ? "badge-amber" : b.status === "ok" ? "badge-green" : "";
          return `
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <h3 style="font-size:1rem;font-weight:700;">${esc(b.label)}</h3>
                <span class="badge ${statusCls}">${b.status === "unset" ? "No quota set" : `${b.percent}% used`}</span>
              </div>
              <div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:12px;">
                <div>
                  <div style="font-size:0.74rem;color:var(--text-muted);">Spent this month</div>
                  <div style="font-size:1.35rem;font-weight:800;">${formatINR(b.spent)}</div>
                </div>
                <div style="text-align:right;">
                  <div style="font-size:0.74rem;color:var(--text-muted);">Monthly Quota</div>
                  <div style="font-size:1.05rem;font-weight:700;">${b.quota > 0 ? formatINR(b.quota) : "Not set"}</div>
                </div>
              </div>
              <div class="progress-track">
                <div class="progress-fill ${b.status}" style="width:${pctBar}%"></div>
              </div>
              <div style="display:flex;justify-content:space-between;font-size:0.76rem;color:var(--text-secondary);margin-top:10px;">
                <span>${b.quota > 0 ? (b.remaining >= 0 ? `Remaining: ${formatINR(b.remaining)}` : `Exceeded by ${formatINR(Math.abs(b.remaining))}`) : "Set a monthly cap below"}</span>
                <span>${b.quota > 0 ? `Safe/day: ${formatINR(b.daily_safe)}` : ""}</span>
              </div>
            </div>
          `;
        })
        .join("")}
    </div>

    <div class="card">
      <h3 class="section-title" style="font-size:0.98rem;margin-bottom:14px;">Configure Monthly Quotas (₹ INR)</h3>
      <form id="quotaForm" class="form-grid">
        ${q.buckets
          .map(
            (b) => `
            <div class="form-group">
              <label>${esc(b.label)} Monthly Quota (₹)</label>
              <input class="form-control" type="number" min="0" step="500" name="${b.key}" value="${b.quota || 0}" />
            </div>`
          )
          .join("")}
        <div class="form-group full" style="display:flex;justify-content:flex-end;">
          <button type="submit" class="btn btn-primary">Save Monthly Quotas</button>
        </div>
      </form>
    </div>
  `;
}

// ---------------------------------------------------------------------------
// View 9: SMS Copy-Paste Parser & CSV/Excel Statement Importer
// ---------------------------------------------------------------------------
function renderSmsAndImportView() {
  const accounts = state.accounts || [];
  const accOpts = accounts
    .map((a) => `<option value="${a.id}">${esc(a.name)} (${a.account_type.replace("_", " ")})${a.last4 ? ` ••${esc(a.last4)}` : ""}</option>`)
    .join("");
  const tagOpts = state.tags.map((t) => `<option value="${esc(t.name)}">${esc(t.name)}</option>`).join("");

  return `
    <div class="section-header">
      <div>
        <h2 class="section-title">SMS Copy-Paste Parser &amp; Excel / CSV Import</h2>
        <p style="font-size:0.8rem;color:var(--text-muted);">Paste Indian bank/card/UPI/wallet SMS alerts for automatic account routing (Android-ready engine), or import Excel (.xlsx/.xls) and CSV statements.</p>
      </div>
    </div>

    <div class="grid-2" style="margin-bottom:20px;">
      <!-- SMS Paste Panel -->
      <div class="card">
        <div class="section-header">
          <h3 class="section-title" style="font-size:0.98rem;">✉ Copy &amp; Paste SMS Messages</h3>
          <button class="btn btn-soft btn-xs" id="fillSampleSmsBtn">Try Sample SMS</button>
        </div>
        <p style="font-size:0.78rem;color:var(--text-muted);margin-bottom:10px;">
          Paste one or multiple SMS messages (separated by a blank line). Matches your Bank, Credit Card (by last 4 digits), or Wallet automatically!
        </p>
        <textarea id="smsInputBox" class="form-control" rows="6" placeholder="Example:
Spent Rs.1,850.00 on HDFC Bank Credit Card XX9012 at CROSSWORD BOOKS on 14-Dec-26. Avl Lmt: Rs.1,80,000.

Rs.2,480.00 debited from A/c XX4521 on 14-Dec-26 to BESCOM via UPI Ref 634891230122."></textarea>
        <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap;">
          <button class="btn btn-primary btn-sm" id="parseSmsBtn">Parse SMS &amp; Auto-Match</button>
          <button class="btn btn-outline btn-sm" id="clearSmsBtn">Clear</button>
        </div>
      </div>

      <!-- CSV / Excel Import Panel -->
      <div class="card">
        <div class="section-header">
          <h3 class="section-title" style="font-size:0.98rem;">📄 Import Excel (.xlsx / .xls) or CSV</h3>
        </div>
        <p style="font-size:0.78rem;color:var(--text-muted);margin-bottom:12px;">
          Works with Indian bank &amp; card statements (HDFC, SBI, ICICI, Axis, generic CSV/Excel). Automatically detects Date, Narration, Debit/Credit columns and flags duplicates.
        </p>
        <form id="importUploadForm" class="form-grid">
          <div class="form-group full">
            <label>Target Account (Bank / Credit Card / Wallet / Cash)</label>
            <select class="form-control" name="account_id" id="importAccSelect" required>
              ${accounts.length ? accOpts : `<option value="">-- Add an account first --</option>`}
            </select>
          </div>
          <div class="form-group full">
            <label>Select Statement File (.csv, .xlsx, .xls)</label>
            <input class="form-control" type="file" name="file" accept=".csv,.xlsx,.xls" required />
          </div>
          <div class="form-group full" style="display:flex;gap:8px;flex-wrap:wrap;">
            <button type="submit" class="btn btn-primary btn-sm" ${accounts.length ? "" : "disabled"}>Preview Statement</button>
            <a class="btn btn-outline btn-sm" href="/api/export/csv">Export CSV</a>
            <a class="btn btn-outline btn-sm" href="/api/export/xlsx">Export Excel</a>
          </div>
        </form>
      </div>
    </div>

    <!-- SMS Parsed Preview Table -->
    ${
      state.smsPreview.length
        ? `
        <div class="card" style="margin-bottom:20px;">
          <div class="section-header">
            <h3 class="section-title" style="font-size:0.98rem;">Parsed SMS Preview (${state.smsPreview.length})</h3>
            <button class="btn btn-primary btn-sm" id="commitSmsBtn">Add Selected to Accounts</button>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>✓</th>
                  <th>Date</th>
                  <th>Type</th>
                  <th>Amount (₹)</th>
                  <th>Account (Auto-Matched)</th>
                  <th>Merchant</th>
                  <th>Category</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                ${state.smsPreview
                  .map(
                    (it, idx) => `
                  <tr data-sms-row="${idx}">
                    <td><input type="checkbox" class="sms-chk" ${it.parsed && !it.is_duplicate ? "checked" : ""} /></td>
                    <td><input class="form-control" style="padding:5px 8px;width:132px;" name="tx_date" type="date" value="${esc(it.tx_date)}" /></td>
                    <td>
                      <select class="form-control" style="padding:5px 8px;" name="tx_type">
                        <option value="expense" ${it.tx_type === "expense" ? "selected" : ""}>Expense</option>
                        <option value="income" ${it.tx_type === "income" ? "selected" : ""}>Income</option>
                        <option value="transfer" ${it.tx_type === "transfer" ? "selected" : ""}>Transfer</option>
                      </select>
                    </td>
                    <td><input class="form-control" style="padding:5px 8px;width:105px;" name="amount" type="number" step="0.01" value="${it.amount ?? ""}" /></td>
                    <td>
                      <select class="form-control" style="padding:5px 8px;min-width:165px;" name="account_id">
                        <option value="">-- Pick Account --</option>
                        ${accounts.map((a) => `<option value="${a.id}" ${Number(it.account_id) === a.id ? "selected" : ""}>${esc(a.name)}${a.last4 ? ` ••${esc(a.last4)}` : ""}</option>`).join("")}
                      </select>
                      <div style="font-size:0.7rem;color:var(--text-muted);margin-top:2px;">${esc(it.match_reason)}</div>
                    </td>
                    <td><input class="form-control" style="padding:5px 8px;min-width:150px;" name="merchant" value="${esc(it.merchant)}" /></td>
                    <td>
                      <select class="form-control" style="padding:5px 8px;" name="category">
                        ${state.tags.map((t) => `<option value="${esc(t.name)}" ${it.category === t.name ? "selected" : ""}>${esc(t.name)}</option>`).join("")}
                      </select>
                    </td>
                    <td>
                      ${it.is_duplicate ? `<span class="badge badge-amber">Duplicate?</span>` : it.confidence === "high" ? `<span class="badge badge-green">Matched</span>` : `<span class="badge badge-purple">${esc(it.confidence)}</span>`}
                    </td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>`
        : ""
    }

    <!-- CSV/Excel Preview Table -->
    ${
      state.importPreview
        ? `
        <div class="card">
          <div class="section-header">
            <div>
              <h3 class="section-title" style="font-size:0.98rem;">Statement Import Preview (${state.importPreview.rows.length} rows detected)</h3>
              ${state.importPreview.warnings?.length ? `<p style="font-size:0.78rem;color:var(--warning);">${esc(state.importPreview.warnings.join(" · "))}</p>` : ""}
            </div>
            <div style="display:flex;gap:8px;">
              <button class="btn btn-outline btn-sm" id="cancelImportPreviewBtn">Discard</button>
              <button class="btn btn-primary btn-sm" id="commitImportBtn">Import ${state.importPreview.rows.filter((r) => !r.is_duplicate).length} Rows</button>
            </div>
          </div>
          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr><th>Date</th><th>Type</th><th>Amount (₹)</th><th>Merchant</th><th>Category</th><th>Status</th></tr>
              </thead>
              <tbody>
                ${state.importPreview.rows
                  .slice(0, 100)
                  .map(
                    (r) => `
                    <tr>
                      <td>${esc(r.tx_date)}</td>
                      <td><span class="badge ${r.tx_type === "income" ? "badge-green" : "badge-purple"}">${esc(r.tx_type)}</span></td>
                      <td><strong>${formatINR(r.amount)}</strong></td>
                      <td>${esc(r.merchant)}</td>
                      <td>${esc(r.category)}</td>
                      <td>${r.is_duplicate ? `<span class="badge badge-amber">Duplicate (will skip)</span>` : `<span class="badge badge-green">New</span>`}</td>
                    </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>`
        : ""
    }
  `;
}

// ---------------------------------------------------------------------------
// View 10: Settings, Import/Export Backup & Android Port Info
// ---------------------------------------------------------------------------
function renderSettingsView() {
  return `
    <div class="section-header">
      <h2 class="section-title">Settings, Backup &amp; Export</h2>
    </div>

    <div class="grid-2" style="margin-bottom:20px;">
      <div class="card">
        <h3 class="section-title" style="font-size:0.98rem;margin-bottom:12px;">Single-User Profile</h3>
        <form id="profileForm" class="form-grid">
          <div class="form-group full">
            <label>Your Name (shown in greeting)</label>
            <input class="form-control" name="user_name" value="${esc(state.settings?.user_name || "")}" required />
          </div>
          <div class="form-group full">
            <button type="submit" class="btn btn-primary btn-sm">Save Profile</button>
          </div>
        </form>
      </div>

      <div class="card">
        <h3 class="section-title" style="font-size:0.98rem;margin-bottom:12px;">Export &amp; Full Backup</h3>
        <p style="font-size:0.8rem;color:var(--text-muted);margin-bottom:14px;">
          Download your complete ನಿಧಿ (Nidhi) database as JSON (for full restore on another device), or export transactions as Excel (.xlsx) / CSV.
        </p>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px;">
          <a class="btn btn-primary btn-sm" href="/api/export/json">↓ Full JSON Backup</a>
          <a class="btn btn-soft btn-sm" href="/api/export/xlsx">↓ Excel (.xlsx)</a>
          <a class="btn btn-outline btn-sm" href="/api/export/csv">↓ CSV</a>
        </div>
        <form id="restoreForm" style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
          <input class="form-control" type="file" name="file" accept=".json" required style="flex:1;min-width:180px;" />
          <button type="submit" class="btn btn-outline btn-sm">Restore JSON Backup</button>
        </form>
      </div>
    </div>

    <div class="card">
      <h3 class="section-title" style="font-size:0.98rem;margin-bottom:8px;">Database Utilities &amp; Android SMS Readiness</h3>
      <p style="font-size:0.82rem;color:var(--text-secondary);margin-bottom:14px;">
        SQLite database runs locally on your machine. Future Android apps can POST captured SMS strings directly to <code>POST /api/sms/parse</code> and <code>POST /api/sms/commit</code> (interactive API docs available at <a href="/docs" target="_blank" rel="noopener">/docs</a>).
      </p>
      <div style="display:flex;gap:10px;flex-wrap:wrap;">
        <button class="btn btn-soft btn-sm" id="loadDemoBtn">Load Sample Indian Demo Data</button>
        <button class="btn btn-danger btn-sm" id="resetDbBtn">Reset Database to Empty</button>
      </div>
    </div>
  `;
}

// ---------------------------------------------------------------------------
// Master Render & Event Wiring
// ---------------------------------------------------------------------------
function renderCurrentView() {
  const root = document.getElementById("viewRoot");
  if (!root) return;

  switch (state.view) {
    case "dashboard":
      root.innerHTML = renderDashboard();
      break;
    case "transactions":
      root.innerHTML = renderTransactionsView();
      break;
    case "banking":
      root.innerHTML = renderBankingView();
      break;
    case "cards":
      root.innerHTML = renderCardsView();
      break;
    case "wallets":
      root.innerHTML = renderWalletsAndCashView();
      break;
    case "bills":
      root.innerHTML = renderBillsAndRemindersView();
      break;
    case "vehicles":
      root.innerHTML = renderVehiclesAndTagsView();
      break;
    case "quotas":
      root.innerHTML = renderQuotasView();
      break;
    case "sms":
      root.innerHTML = renderSmsAndImportView();
      break;
    case "settings":
      root.innerHTML = renderSettingsView();
      break;
    default:
      root.innerHTML = renderDashboard();
  }

  bindViewEvents(root);
}

function bindViewEvents(root) {
  // Period switcher (Week / Month / Qtr / Year)
  root.querySelectorAll("[data-period]").forEach((btn) => {
    btn.onclick = () => refreshDashboardPeriod(btn.dataset.period);
  });

  // Navigation jumps inside views
  root.querySelectorAll("[data-nav-jump]").forEach((el) => {
    el.onclick = () => setView(el.dataset.navJump);
  });

  // Generic Add Transaction
  root.querySelectorAll("[data-action='add-tx']").forEach((btn) => {
    btn.onclick = () => openTransactionModal(state, loadAllData);
  });

  // Add Account by type
  root.querySelectorAll("[data-add-account]").forEach((btn) => {
    btn.onclick = () => openAccountModal(btn.dataset.addAccount, loadAllData);
  });

  // Edit / Delete Account
  root.querySelectorAll("[data-edit-acc]").forEach((btn) => {
    btn.onclick = () => {
      const acc = state.accounts.find((a) => a.id === Number(btn.dataset.editAcc));
      if (acc) openAccountModal(acc.account_type, loadAllData, acc);
    };
  });
  root.querySelectorAll("[data-del-acc]").forEach((btn) => {
    btn.onclick = async () => {
      if (!confirm("Delete this account and its linked transactions?")) return;
      try {
        await api(`/api/accounts/${btn.dataset.delAcc}`, { method: "DELETE" });
        showToast("Account deleted");
        await loadAllData();
      } catch (e) {
        showToast(e.message, true);
      }
    };
  });

  // Preset Transaction for Account / ATM Top-Up
  root.querySelectorAll("[data-tx-preset-acc]").forEach((btn) => {
    btn.onclick = () =>
      openTransactionModal(state, loadAllData, null, { account_id: Number(btn.dataset.txPresetAcc) });
  });
  root.querySelectorAll("[data-atm-to]").forEach((btn) => {
    const bank = state.accounts.find((a) => a.account_type === "bank") || state.accounts[0];
    btn.onclick = () =>
      openTransactionModal(state, loadAllData, null, {
        tx_type: "transfer",
        account_id: bank?.id,
        to_account_id: Number(btn.dataset.atmTo),
        category: "Transfer",
      });
  });

  // Edit / Delete Transaction
  root.querySelectorAll("[data-edit-tx]").forEach((btn) => {
    btn.onclick = () => {
      const tx = state.transactions.find((t) => t.id === Number(btn.dataset.editTx));
      if (tx) openTransactionModal(state, loadAllData, tx);
    };
  });
  root.querySelectorAll("[data-del-tx]").forEach((btn) => {
    btn.onclick = async () => {
      if (!confirm("Delete this transaction? Account balances will revert automatically.")) return;
      try {
        await api(`/api/transactions/${btn.dataset.delTx}`, { method: "DELETE" });
        showToast("Transaction deleted");
        await loadAllData();
      } catch (e) {
        showToast(e.message, true);
      }
    };
  });

  // Dashboard & Ledger filters
  const dashAcc = root.querySelector("#dashAccFilter");
  if (dashAcc) {
    dashAcc.onchange = () => {
      state.txAccountFilter = dashAcc.value;
      renderCurrentView();
    };
  }
  const txAccSel = root.querySelector("#txAccSel");
  if (txAccSel) txAccSel.onchange = () => { state.txAccountFilter = txAccSel.value; renderCurrentView(); };
  const txTypeSel = root.querySelector("#txTypeSel");
  if (txTypeSel) txTypeSel.onchange = () => { state.txTypeFilter = txTypeSel.value; renderCurrentView(); };
  const txTagSel = root.querySelector("#txTagSel");
  if (txTagSel) txTagSel.onchange = () => { state.txTagFilter = txTagSel.value; renderCurrentView(); };
  const clearFilters = root.querySelector("#clearTxFilters");
  if (clearFilters) {
    clearFilters.onclick = () => {
      state.txAccountFilter = "";
      state.txTypeFilter = "";
      state.txTagFilter = "";
      renderCurrentView();
    };
  }

  // Bank / Card / Vehicle selection filters
  root.querySelectorAll("[data-select-bank]").forEach((b) => {
    b.onclick = () => {
      state.selectedBankId = Number(b.dataset.selectBank);
      renderCurrentView();
    };
  });
  const showAllBanks = root.querySelector("#showAllBanksBtn");
  if (showAllBanks) showAllBanks.onclick = () => { state.selectedBankId = null; renderCurrentView(); };

  root.querySelectorAll("[data-select-card]").forEach((b) => {
    b.onclick = () => {
      state.selectedCardId = Number(b.dataset.selectCard);
      renderCurrentView();
    };
  });
  const showAllCards = root.querySelector("#showAllCardsBtn");
  if (showAllCards) showAllCards.onclick = () => { state.selectedCardId = null; renderCurrentView(); };

  // Pay Credit Card Bill
  root.querySelectorAll("[data-pay-card]").forEach((b) => {
    b.onclick = () => {
      const card = state.accounts.find((a) => a.id === Number(b.dataset.payCard));
      if (card) openPayCardModal(card, state.accounts, loadAllData);
    };
  });

  // Bills & Reminders
  const addBill = root.querySelector("#addBillBtn") || root.querySelector("#emptyAddBillBtn");
  if (addBill) addBill.onclick = () => openBillModal(state.accounts, loadAllData);
  const emptyBill = root.querySelector("#emptyAddBillBtn");
  if (emptyBill) emptyBill.onclick = () => openBillModal(state.accounts, loadAllData);
  const addRem = root.querySelector("#addReminderBtn");
  if (addRem) addRem.onclick = () => openReminderModal(loadAllData);

  root.querySelectorAll("[data-pay-bill]").forEach((b) => {
    b.onclick = () => {
      const bill = state.bills.find((x) => x.id === Number(b.dataset.payBill));
      if (bill) openPayBillModal(bill, state.accounts, loadAllData);
    };
  });
  root.querySelectorAll("[data-edit-bill]").forEach((b) => {
    b.onclick = () => {
      const bill = state.bills.find((x) => x.id === Number(b.dataset.editBill));
      if (bill) openBillModal(state.accounts, loadAllData, bill);
    };
  });
  root.querySelectorAll("[data-del-bill]").forEach((b) => {
    b.onclick = async () => {
      if (!confirm("Delete this bill?")) return;
      await api(`/api/bills/${b.dataset.delBill}`, { method: "DELETE" });
      showToast("Bill deleted");
      await loadAllData();
    };
  });
  root.querySelectorAll("[data-done-rem]").forEach((b) => {
    b.onclick = async () => {
      await api(`/api/reminders/${b.dataset.doneRem}`, { method: "PUT", body: { status: "done" } });
      showToast("Reminder marked done");
      await loadAllData();
    };
  });
  root.querySelectorAll("[data-del-rem]").forEach((b) => {
    b.onclick = async () => {
      await api(`/api/reminders/${b.dataset.delRem}`, { method: "DELETE" });
      showToast("Reminder deleted");
      await loadAllData();
    };
  });

  // Vehicles & Tags
  const addVeh = root.querySelector("#addVehicleBtn");
  if (addVeh) addVeh.onclick = () => openVehicleModal(loadAllData);
  const emptyVeh = root.querySelector("#emptyAddVehBtn");
  if (emptyVeh) emptyVeh.onclick = () => openVehicleModal(loadAllData);
  root.querySelectorAll("[data-edit-veh]").forEach((b) => {
    b.onclick = () => {
      const v = state.vehicles.find((x) => x.id === Number(b.dataset.editVeh));
      if (v) openVehicleModal(loadAllData, v);
    };
  });
  root.querySelectorAll("[data-del-veh]").forEach((b) => {
    b.onclick = async () => {
      if (!confirm("Delete this vehicle?")) return;
      await api(`/api/vehicles/${b.dataset.delVeh}`, { method: "DELETE" });
      showToast("Vehicle deleted");
      await loadAllData();
    };
  });
  root.querySelectorAll("[data-select-veh]").forEach((b) => {
    b.onclick = () => {
      state.selectedVehicleId = Number(b.dataset.selectVeh);
      renderCurrentView();
    };
  });
  const clearVeh = root.querySelector("#clearVehSel");
  if (clearVeh) clearVeh.onclick = () => { state.selectedVehicleId = null; renderCurrentView(); };
  root.querySelectorAll("[data-log-veh]").forEach((b) => {
    b.onclick = () =>
      openTransactionModal(state, loadAllData, null, {
        vehicle_id: Number(b.dataset.logVeh),
        category: "Fuel",
      });
  });

  const newTagForm = root.querySelector("#newTagForm");
  if (newTagForm) {
    newTagForm.onsubmit = async (e) => {
      e.preventDefault();
      const name = String(new FormData(newTagForm).get("name") || "").trim();
      if (!name) return;
      await api("/api/tags", { method: "POST", body: { name } });
      showToast(`Tag "${name}" added`);
      await loadAllData();
    };
  }
  root.querySelectorAll("[data-filter-tag]").forEach((el) => {
    el.onclick = (e) => {
      if (e.target.dataset?.delTag) return;
      state.txTagFilter = el.dataset.filterTag;
      setView("transactions");
    };
  });
  root.querySelectorAll("[data-del-tag]").forEach((btn) => {
    btn.onclick = async (e) => {
      e.stopPropagation();
      await api(`/api/tags/${btn.dataset.delTag}`, { method: "DELETE" });
      showToast("Tag removed");
      await loadAllData();
    };
  });

  // Monthly Quotas Form
  const quotaForm = root.querySelector("#quotaForm");
  if (quotaForm) {
    quotaForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(quotaForm);
      await api("/api/quotas", {
        method: "PUT",
        body: {
          credit_card: Number(fd.get("credit_card") || 0),
          bank: Number(fd.get("bank") || 0),
          cash: Number(fd.get("cash") || 0),
          wallet: Number(fd.get("wallet") || 0),
        },
      });
      showToast("Monthly quotas updated");
      await loadAllData();
    };
  }

  // SMS Parser Actions
  const sampleSmsBtn = root.querySelector("#fillSampleSmsBtn");
  if (sampleSmsBtn) {
    sampleSmsBtn.onclick = () => {
      const box = root.querySelector("#smsInputBox");
      const firstBank = state.accounts.find((a) => a.account_type === "bank");
      const firstCard = state.accounts.find((a) => a.account_type === "credit_card");
      const b4 = firstBank?.last4 || "4521";
      const c4 = firstCard?.last4 || "9012";
      box.value = [
        `Spent Rs.2,450.00 on HDFC Bank Credit Card XX${c4} at INDIANOIL PETROL PUMP on 14-Dec-26. Avl Lmt: Rs.1,72,550.`,
        `Rs.1,890.00 debited from A/c XX${b4} on 14-Dec-26 to BESCOM via UPI Ref 634891230122. Avl Bal Rs.98,110.`,
        `Rs.499.00 paid using Amazon Pay balance at KINDLE BOOKS on 14-Dec-26.`,
      ].join("\n\n");
    };
  }

  const clearSmsBtn = root.querySelector("#clearSmsBtn");
  if (clearSmsBtn) {
    clearSmsBtn.onclick = () => {
      root.querySelector("#smsInputBox").value = "";
      state.smsPreview = [];
      renderCurrentView();
    };
  }

  const parseSmsBtn = root.querySelector("#parseSmsBtn");
  if (parseSmsBtn) {
    parseSmsBtn.onclick = async () => {
      const text = root.querySelector("#smsInputBox").value.trim();
      if (!text) {
        showToast("Please paste at least one SMS message first.", true);
        return;
      }
      try {
        const res = await api("/api/sms/parse", { method: "POST", body: { text } });
        state.smsPreview = res.items || [];
        showToast(`Parsed ${state.smsPreview.length} SMS message(s)`);
        renderCurrentView();
      } catch (err) {
        showToast(err.message, true);
      }
    };
  }

  const commitSmsBtn = root.querySelector("#commitSmsBtn");
  if (commitSmsBtn) {
    commitSmsBtn.onclick = async () => {
      const rows = Array.from(root.querySelectorAll("[data-sms-row]"));
      const items = [];
      for (const tr of rows) {
        if (!tr.querySelector(".sms-chk").checked) continue;
        const idx = Number(tr.dataset.smsRow);
        const orig = state.smsPreview[idx];
        const accId = Number(tr.querySelector("[name='account_id']").value);
        const amt = Number(tr.querySelector("[name='amount']").value);
        if (!accId || !amt || amt <= 0) {
          showToast("Each selected SMS row needs an Account and a positive Amount.", true);
          return;
        }
        const cat = tr.querySelector("[name='category']").value;
        items.push({
          tx_date: tr.querySelector("[name='tx_date']").value,
          tx_type: tr.querySelector("[name='tx_type']").value,
          amount: amt,
          account_id: accId,
          to_account_id: orig.to_account_id || null,
          merchant: tr.querySelector("[name='merchant']").value.trim() || "SMS Entry",
          category: cat,
          tags: Array.from(new Set([...(orig.tags || []), cat])),
          payment_mode: orig.payment_mode || "UPI",
          reference_id: orig.reference_id || "",
          raw_sms: orig.raw_sms || "",
        });
      }
      if (!items.length) {
        showToast("No SMS rows selected.", true);
        return;
      }
      try {
        const res = await api("/api/sms/commit", { method: "POST", body: { items } });
        state.smsPreview = [];
        showToast(`Added ${res.created_count} transaction(s) from SMS`);
        await loadAllData();
      } catch (err) {
        showToast(err.message, true);
      }
    };
  }

  // CSV / Excel Upload Preview & Commit
  const uploadForm = root.querySelector("#importUploadForm");
  if (uploadForm) {
    uploadForm.onsubmit = async (e) => {
      e.preventDefault();
      const fd = new FormData(uploadForm);
      const accId = Number(fd.get("account_id"));
      const file = fd.get("file");
      if (!accId || !file || !file.name) {
        showToast("Choose a target account and file.", true);
        return;
      }
      const ext = file.name.toLowerCase().endsWith(".csv") ? "csv" : "excel";
      const upload = new FormData();
      upload.append("file", file);
      try {
        const res = await api(`/api/import/preview?account_id=${accId}`, {
          method: "POST",
          body: upload,
        });
        state.importPreview = res;
        state.importAccountId = accId;
        state.importSource = ext;
        showToast(`Detected ${res.rows.length} transactions in ${file.name}`);
        renderCurrentView();
      } catch (err) {
        showToast(err.message, true);
      }
    };
  }

  const cancelImp = root.querySelector("#cancelImportPreviewBtn");
  if (cancelImp) {
    cancelImp.onclick = () => {
      state.importPreview = null;
      renderCurrentView();
    };
  }

  const commitImp = root.querySelector("#commitImportBtn");
  if (commitImp) {
    commitImp.onclick = async () => {
      try {
        const res = await api("/api/import/commit", {
          method: "POST",
          body: {
            account_id: state.importAccountId,
            source: state.importSource,
            items: state.importPreview.rows,
            skip_duplicates: true,
          },
        });
        state.importPreview = null;
        showToast(`Imported ${res.imported} rows (${res.skipped_duplicates} duplicates skipped)`);
        await loadAllData();
      } catch (err) {
        showToast(err.message, true);
      }
    };
  }

  // Settings Forms
  const profileForm = root.querySelector("#profileForm");
  if (profileForm) {
    profileForm.onsubmit = async (e) => {
      e.preventDefault();
      const user_name = String(new FormData(profileForm).get("user_name") || "").trim();
      await api("/api/settings", { method: "PUT", body: { user_name } });
      showToast("Profile saved");
      await loadAllData();
    };
  }

  const restoreForm = root.querySelector("#restoreForm");
  if (restoreForm) {
    restoreForm.onsubmit = async (e) => {
      e.preventDefault();
      if (!confirm("Restoring a backup replaces your current data. Continue?")) return;
      const fd = new FormData(restoreForm);
      try {
        await api("/api/backup/restore-file", { method: "POST", body: fd });
        showToast("Backup restored successfully");
        await loadAllData();
      } catch (err) {
        showToast(err.message, true);
      }
    };
  }

  const loadDemoBtn = root.querySelector("#loadDemoBtn");
  if (loadDemoBtn) {
    loadDemoBtn.onclick = async () => {
      if (!confirm("Load sample Indian demo data? (Replaces current data)")) return;
      await api("/api/admin/load-demo", { method: "POST" });
      showToast("Indian sample demo data loaded");
      setView("dashboard");
      await loadAllData();
    };
  }

  const resetDbBtn = root.querySelector("#resetDbBtn");
  if (resetDbBtn) {
    resetDbBtn.onclick = async () => {
      if (!confirm("Reset database to completely empty? Export a JSON backup first if needed.")) return;
      await api("/api/admin/reset", { method: "POST" });
      showToast("Database reset to empty");
      setView("dashboard");
      await loadAllData();
    };
  }
}

// ---------------------------------------------------------------------------
// App Bootstrap
// ---------------------------------------------------------------------------
function initApp() {
  initModalShell();

  document.querySelectorAll("[data-nav]").forEach((el) => {
    el.addEventListener("click", () => setView(el.dataset.nav));
  });

  document.getElementById("openDrawerBtn")?.addEventListener("click", () => {
    document.getElementById("sidebar")?.classList.add("open");
    document.getElementById("drawerOverlay")?.classList.remove("hidden");
  });
  document.getElementById("closeDrawerBtn")?.addEventListener("click", closeDrawer);
  document.getElementById("drawerOverlay")?.addEventListener("click", closeDrawer);

  document.getElementById("quickAddBtn")?.addEventListener("click", () =>
    openTransactionModal(state, loadAllData)
  );
  document.getElementById("mobileFabBtn")?.addEventListener("click", () =>
    openTransactionModal(state, loadAllData)
  );
  document.getElementById("notifBellBtn")?.addEventListener("click", () => setView("bills"));

  const searchInput = document.getElementById("globalSearch");
  searchInput?.addEventListener("input", () => {
    state.search = searchInput.value.trim();
    if (state.view !== "dashboard" && state.view !== "transactions") {
      setView("transactions");
    } else {
      renderCurrentView();
    }
  });

  loadAllData().catch((err) => {
    showToast(`Failed to connect to local server: ${err.message}`, true);
  });
}

document.addEventListener("DOMContentLoaded", initApp);
