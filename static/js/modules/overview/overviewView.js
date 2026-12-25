/**
 * Humble view for Overview: balances hero, cashflow trend SVG, categories, and quotas.
 */

import { escapeHtml, formatInr, paiseToInput } from "../../core/formatters.js";

const RANGES = ["1W", "1M", "3M", "6M"];

function renderTrendSvg(trend) {
  if (!Array.isArray(trend) || trend.length === 0) {
    return `<div class="empty-state">No spending trend data in this period yet.</div>`;
  }

  const width = 560;
  const height = 160;
  const padX = 24;
  const padY = 18;
  const maxVal = Math.max(1, ...trend.map((pt) => Math.max(pt.spending_paise, pt.income_paise)));
  const stepX = trend.length > 1 ? (width - padX * 2) / (trend.length - 1) : 0;

  const points = trend.map((pt, idx) => {
    const x = padX + idx * stepX;
    const y = height - padY - (pt.spending_paise / maxVal) * (height - padY * 2);
    return { x, y, label: pt.label };
  });

  const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const baseline = height - padY;
  const areaPath = `${linePath} L${points[points.length - 1].x.toFixed(1)},${baseline} L${points[0].x.toFixed(1)},${baseline} Z`;

  const circles = points
    .map((p) => `<circle cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="3.5" fill="#4B5EC0" />`)
    .join("");

  const labelStep = Math.max(1, Math.ceil(points.length / 6));
  const labels = points
    .filter((_, idx) => idx % labelStep === 0 || idx === points.length - 1)
    .map(
      (p) =>
        `<text x="${p.x.toFixed(1)}" y="${height - 2}" text-anchor="middle" font-size="10" fill="currentColor" opacity="0.65">${escapeHtml(p.label)}</text>`,
    )
    .join("");

  return `
    <div class="chart-wrap">
      <svg class="trend-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Spending trend chart">
        <defs>
          <linearGradient id="nidhiAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#7AD7E2" stop-opacity="0.55" />
            <stop offset="100%" stop-color="#7AD7E2" stop-opacity="0.04" />
          </linearGradient>
        </defs>
        <path d="${areaPath}" fill="url(#nidhiAreaGrad)" />
        <path d="${linePath}" fill="none" stroke="#4B5EC0" stroke-width="2.5" stroke-linejoin="round" />
        ${circles}
        ${labels}
      </svg>
    </div>
  `;
}

export function createOverviewView(container) {
  function render(state, handlers) {
    if (state.loading) {
      container.innerHTML = `<div class="card loading-state">Loading overview from server…</div>`;
      return;
    }

    if (state.error) {
      container.innerHTML = `
        <div class="card empty-state">
          <p>${escapeHtml(state.error)}</p>
          <button type="button" class="btn btn-primary btn-sm" id="overview-retry-btn">Retry</button>
        </div>
      `;
      container.querySelector("#overview-retry-btn")?.addEventListener("click", handlers.onRetry);
      return;
    }

    const banks = state.accounts.filter((a) => a.account_type === "bank");
    const cards = state.accounts.filter((a) => a.account_type === "credit_card");
    const bankTotal = banks.reduce((sum, a) => sum + a.balance_paise, 0);
    const cardTotal = cards.reduce((sum, a) => sum + a.balance_paise, 0);
    const netPosition = bankTotal - cardTotal;
    const summary = state.summary;

    container.innerHTML = `
      <div class="hero-card">
        <div class="hero-label">Net INR Position</div>
        <div class="hero-balance num">${formatInr(netPosition)}</div>
        <div class="hero-stats">
          <div class="hero-stat">
            <div class="hero-stat-label">Bank accounts (${banks.length})</div>
            <div class="hero-stat-value num">${formatInr(bankTotal)}</div>
          </div>
          <div class="hero-stat">
            <div class="hero-stat-label">Card outstanding (${cards.length})</div>
            <div class="hero-stat-value num">${formatInr(cardTotal)}</div>
          </div>
          <div class="hero-stat">
            <div class="hero-stat-label">${escapeHtml(summary.range_key)} Net Cashflow</div>
            <div class="hero-stat-value num">${formatInr(summary.net_paise, { signed: true })}</div>
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Cashflow &amp; Spending Trend</h2>
              <div class="card-meta">${escapeHtml(summary.start_date)} → ${escapeHtml(summary.end_date)}</div>
            </div>
            <div class="chip-row" role="group" aria-label="Timeframe">
              ${RANGES.map(
                (r) =>
                  `<button type="button" class="chip${r === state.rangeKey ? " is-active" : ""}" data-range="${r}">${r}</button>`,
              ).join("")}
            </div>
          </div>

          <div class="grid-2" style="margin-bottom: 14px;">
            <div class="row-card">
              <div class="row-main"><div class="card-meta">Income</div></div>
              <div class="row-amount num amount-positive">${formatInr(summary.income_paise, { signed: true })}</div>
            </div>
            <div class="row-card">
              <div class="row-main"><div class="card-meta">Spending</div></div>
              <div class="row-amount num amount-debit">-${formatInr(summary.spending_paise)}</div>
            </div>
          </div>

          ${renderTrendSvg(summary.trend)}
        </div>

        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Monthly Spending Quotas</h2>
            <span class="card-meta">Current month</span>
          </div>
          <div class="list-stack">
            ${state.quotas
              .map((q) => {
                const isEditing = state.editingScope === q.scope;
                const fillClass =
                  q.status === "exceeded" ? "is-exceeded" : q.status === "warn" ? "is-warn" : "";
                const widthPct = Math.min(100, Math.max(0, q.percent_used));
                return `
                  <div class="row-card" style="flex-direction: column; align-items: stretch;">
                    <div class="card-header" style="margin-bottom: 4px;">
                      <strong>${escapeHtml(q.label)}</strong>
                      <div class="inline-actions">
                        <span class="num card-meta">
                          ${formatInr(q.spent_paise)} / ${q.limit_paise > 0 ? formatInr(q.limit_paise) : "No limit"}
                        </span>
                        <button type="button" class="btn btn-ghost btn-sm" data-edit-quota="${escapeHtml(q.scope)}">
                          ${isEditing ? "Cancel" : "Edit"}
                        </button>
                      </div>
                    </div>
                    <div class="progress-track">
                      <div class="progress-fill ${fillClass}" style="width: ${widthPct}%"></div>
                    </div>
                    ${
                      isEditing
                        ? `
                      <form class="inline-actions" data-quota-form="${escapeHtml(q.scope)}" style="margin-top: 8px;">
                        <input
                          type="text"
                          name="limit_rupees"
                          inputmode="decimal"
                          value="${escapeHtml(paiseToInput(q.limit_paise))}"
                          placeholder="0 to disable"
                          aria-label="Monthly quota in INR"
                          style="flex: 1; padding: 7px 10px; border-radius: 8px; border: 1px solid var(--border-strong); background: var(--bg-surface); color: var(--text-primary);"
                        />
                        <button type="submit" class="btn btn-primary btn-sm">Save</button>
                      </form>
                    `
                        : ""
                    }
                  </div>
                `;
              })
              .join("")}
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Category Breakdown (${escapeHtml(summary.range_key)})</h2>
          </div>
          ${
            summary.categories.length === 0
              ? `<div class="empty-state">No categorized spending in this timeframe yet.</div>`
              : `<div class="list-stack">
                  ${summary.categories
                    .map(
                      (cat) => `
                    <div class="row-card" style="flex-direction: column; align-items: stretch;">
                      <div class="card-header" style="margin-bottom: 4px;">
                        <span class="pill">
                          <span class="pill-dot" style="background: ${escapeHtml(cat.category_color)}"></span>
                          ${escapeHtml(cat.category_name)}
                        </span>
                        <span class="num"><strong>${formatInr(cat.amount_paise)}</strong> · ${cat.share_pct}%</span>
                      </div>
                      <div class="progress-track">
                        <div class="progress-fill" style="width: ${Math.min(100, cat.share_pct)}%; background: ${escapeHtml(cat.category_color)}"></div>
                      </div>
                    </div>
                  `,
                    )
                    .join("")}
                </div>`
          }
        </div>

        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Accounts Snapshot</h2>
            <button type="button" class="btn btn-secondary btn-sm" id="overview-manage-accounts">Manage</button>
          </div>
          ${
            state.accounts.length === 0
              ? `<div class="empty-state">No accounts yet. Add your first bank account or credit card.</div>`
              : `<div class="list-stack">
                  ${state.accounts
                    .map(
                      (acc) => `
                    <div class="row-card is-clickable" data-open-account="${acc.id}">
                      <div class="row-main">
                        <div class="row-title">${escapeHtml(acc.name)}</div>
                        <div class="row-sub">
                          <span class="pill">${acc.account_type === "credit_card" ? "Credit card" : "Bank"}</span>
                          ${acc.payment_due_day ? `<span>Due day ${acc.payment_due_day}</span>` : ""}
                        </div>
                      </div>
                      <div class="row-right">
                        <div class="row-amount num ${acc.account_type === "credit_card" && acc.balance_paise > 0 ? "amount-debit" : ""}">
                          ${formatInr(acc.balance_paise)}
                        </div>
                        ${acc.credit_limit_paise ? `<span class="card-meta num">Limit ${formatInr(acc.credit_limit_paise)}</span>` : ""}
                      </div>
                    </div>
                  `,
                    )
                    .join("")}
                </div>`
          }
        </div>
      </div>
    `;

    container.querySelectorAll("[data-range]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onRangeChange(btn.dataset.range));
    });
    container.querySelectorAll("[data-edit-quota]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onToggleQuotaEdit(btn.dataset.editQuota));
    });
    container.querySelectorAll("[data-quota-form]").forEach((form) => {
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        const raw = form.querySelector('input[name="limit_rupees"]')?.value ?? "";
        handlers.onSaveQuota(form.dataset.quotaForm, raw);
      });
    });
    container.querySelector("#overview-manage-accounts")?.addEventListener("click", handlers.onOpenAccounts);
    container.querySelectorAll("[data-open-account]").forEach((row) => {
      row.addEventListener("click", () => handlers.onOpenAccountDetail(Number(row.dataset.openAccount)));
    });
  }

  return { render };
}
