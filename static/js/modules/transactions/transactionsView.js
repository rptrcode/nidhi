/**
 * Humble view for the Ledger screen: Expense, Income, Pay Card, Paste SMS, and recent entries.
 */

import { escapeHtml, formatDateTime, formatInr, paiseToInput } from "../../core/formatters.js";

const MODES = [
  { id: "expense", label: "Expense" },
  { id: "income", label: "Income" },
  { id: "card_payment", label: "Pay Card" },
  { id: "sms", label: "Paste SMS" },
];

function renderCategoryOptions(categories, selectedId) {
  return [
    `<option value="">Uncategorized</option>`,
    ...categories.map(
      (cat) =>
        `<option value="${cat.id}"${Number(selectedId) === cat.id ? " selected" : ""}>${escapeHtml(cat.name)}</option>`,
    ),
  ].join("");
}

function renderAccountOptions(accounts, selectedId) {
  return accounts
    .map(
      (acc) =>
        `<option value="${acc.id}"${Number(selectedId) === acc.id ? " selected" : ""}>${escapeHtml(acc.name)} (${formatInr(acc.balance_paise)})</option>`,
    )
    .join("");
}

function renderFormPanel(state) {
  const banks = state.accounts.filter((a) => a.account_type === "bank");
  const cards = state.accounts.filter((a) => a.account_type === "credit_card");
  const errHtml = state.formError ? `<div class="form-error" role="alert">${escapeHtml(state.formError)}</div>` : "";

  if (state.mode === "card_payment") {
    if (banks.length === 0 || cards.length === 0) {
      return `<div class="empty-state">Add at least one bank account and one credit card to record a card payment.</div>`;
    }
    return `
      <form id="ledger-form" class="form-stack" novalidate>
        ${errHtml}
        <div class="field">
          <label for="pay-source">From bank account</label>
          <select id="pay-source" name="source_account_id">${renderAccountOptions(banks, state.draft.sourceAccountId)}</select>
        </div>
        <div class="field">
          <label for="pay-card">To credit card</label>
          <select id="pay-card" name="card_account_id">${renderAccountOptions(cards, state.draft.cardAccountId)}</select>
        </div>
        <div class="field">
          <label for="pay-amount">Payment amount (₹)</label>
          <input id="pay-amount" name="amount" type="text" inputmode="decimal" placeholder="1000.00" value="${escapeHtml(state.draft.amount)}" required />
        </div>
        <button type="submit" class="btn btn-primary" ${state.submitting ? "disabled" : ""}>
          ${state.submitting ? "Recording…" : "Pay credit card"}
        </button>
      </form>
    `;
  }

  if (state.mode === "sms") {
    const preview = state.smsPreview;
    return `
      <form id="sms-preview-form" class="form-stack" novalidate>
        ${errHtml}
        <div class="field">
          <label for="sms-message">Bank or card SMS alert</label>
          <textarea id="sms-message" name="message" rows="4" placeholder="Paste an AXIS / HDFC / SBI debit or credit SMS…">${escapeHtml(state.smsMessage)}</textarea>
        </div>
        <button type="submit" class="btn btn-secondary" ${state.submitting ? "disabled" : ""}>
          ${state.submitting ? "Parsing…" : "Preview SMS"}
        </button>
      </form>
      ${
        preview
          ? `
        <form id="sms-commit-form" class="sms-preview-box" style="margin-top: 14px;" novalidate>
          <div><strong>Parsed ${escapeHtml(preview.transaction_type)}</strong> · <span class="num">${formatInr(preview.amount_paise)}</span></div>
          <div class="card-meta">
            ${escapeHtml(preview.bank || "Bank")} •••• ${escapeHtml(preview.account_suffix)}
            ${preview.description ? ` · ${escapeHtml(preview.description)}` : ""}
          </div>
          <div class="field">
            <label for="sms-account">Confirm account</label>
            <select id="sms-account" name="account_id">${renderAccountOptions(state.accounts, preview.suggested_account_id)}</select>
          </div>
          <div class="field">
            <label for="sms-category">Category</label>
            <select id="sms-category" name="category_id">${renderCategoryOptions(state.categories, preview.suggested_category_id)}</select>
          </div>
          <button type="submit" class="btn btn-primary" ${state.submitting ? "disabled" : ""}>
            ${state.submitting ? "Saving…" : "Confirm & Save SMS"}
          </button>
        </form>
      `
          : ""
      }
    `;
  }

  const isIncome = state.mode === "income";
  const eligibleAccounts = isIncome ? banks : state.accounts;
  if (eligibleAccounts.length === 0) {
    return `<div class="empty-state">Create ${isIncome ? "a bank account" : "an account"} first to record ${state.mode}s.</div>`;
  }

  return `
    <form id="ledger-form" class="form-stack" novalidate>
      ${errHtml}
      <div class="field">
        <label for="tx-account">Account</label>
        <select id="tx-account" name="account_id">${renderAccountOptions(eligibleAccounts, state.draft.accountId)}</select>
      </div>
      <div class="form-row">
        <div class="field">
          <label for="tx-amount">Amount (₹)</label>
          <input id="tx-amount" name="amount" type="text" inputmode="decimal" placeholder="125.00" value="${escapeHtml(state.draft.amount)}" required />
        </div>
        <div class="field">
          <label for="tx-category">Category</label>
          <select id="tx-category" name="category_id">${renderCategoryOptions(state.categories, state.draft.categoryId)}</select>
        </div>
      </div>
      <div class="field">
        <label for="tx-description">Description</label>
        <div class="inline-actions">
          <input id="tx-description" name="description" type="text" maxlength="120" placeholder="${isIncome ? "e.g. Monthly salary" : "e.g. Swiggy lunch"}" value="${escapeHtml(state.draft.description)}" style="flex: 1;" required />
          <button type="button" class="btn btn-secondary btn-sm" id="suggest-category-btn">Suggest</button>
        </div>
      </div>
      <div class="field">
        <label for="tx-tags">Tags (comma-separated, optional)</label>
        <input id="tx-tags" name="tags" type="text" placeholder="food, work" value="${escapeHtml(state.draft.tags)}" />
      </div>
      <div class="inline-actions" style="justify-content: space-between;">
        <button type="button" class="btn btn-ghost btn-sm" id="toggle-new-cat-btn">
          ${state.showNewCategory ? "Hide new category" : "+ New category"}
        </button>
        <button type="submit" class="btn btn-primary" ${state.submitting ? "disabled" : ""}>
          ${state.submitting ? "Saving…" : isIncome ? "Record income" : "Record expense"}
        </button>
      </div>
    </form>
    ${
      state.showNewCategory
        ? `
      <form id="new-category-form" class="inline-actions" style="margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--border-subtle);">
        <input type="text" name="cat_name" maxlength="40" placeholder="Category name" style="flex: 1; padding: 8px 10px; border-radius: 8px; border: 1px solid var(--border-strong); background: var(--bg-surface); color: var(--text-primary);" required />
        <input type="color" name="cat_color" value="#4B5EC0" aria-label="Category color" style="width: 38px; height: 36px; border: 0; background: transparent;" />
        <button type="submit" class="btn btn-secondary btn-sm">Add</button>
      </form>
    `
        : ""
    }
  `;
}

function renderLedgerRow(entry, accountMap, categories, editingKey) {
  const key = `${entry.kind}:${entry.id}`;
  const isEditing = editingKey === key;
  const accountName = accountMap.get(entry.account_id)?.name || `Account #${entry.account_id}`;
  const isIncome = entry.kind === "income";

  if (isEditing) {
    return `
      <form class="row-card form-stack" style="align-items: stretch;" data-edit-form="${key}">
        <div class="form-row">
          <div class="field">
            <label>Description</label>
            <input type="text" name="description" maxlength="120" value="${escapeHtml(entry.description)}" required />
          </div>
          <div class="field">
            <label>Amount (₹)</label>
            <input type="text" name="amount" inputmode="decimal" value="${escapeHtml(paiseToInput(entry.amount_paise))}" required />
          </div>
        </div>
        <div class="form-row">
          <div class="field">
            <label>Category</label>
            <select name="category_id">${renderCategoryOptions(categories, entry.category_id)}</select>
          </div>
          <div class="field">
            <label>Tags</label>
            <input type="text" name="tags" value="${escapeHtml((entry.tags || []).join(", "))}" />
          </div>
        </div>
        <div class="inline-actions">
          <button type="submit" class="btn btn-primary btn-sm">Save changes</button>
          <button type="button" class="btn btn-ghost btn-sm" data-cancel-edit="true">Cancel</button>
        </div>
      </form>
    `;
  }

  return `
    <div class="row-card">
      <div class="row-main">
        <div class="row-title">${escapeHtml(entry.description)}</div>
        <div class="row-sub">
          <span class="pill ${isIncome ? "pill-positive" : ""}">${isIncome ? "Income" : "Expense"}</span>
          <span>${escapeHtml(accountName)}</span>
          ${
            entry.category_name
              ? `<span class="pill"><span class="pill-dot" style="background: ${escapeHtml(entry.category_color || "#6366F1")}"></span>${escapeHtml(entry.category_name)}</span>`
              : `<span class="pill">Uncategorized</span>`
          }
          <span>${escapeHtml(formatDateTime(entry.recorded_at))}</span>
        </div>
      </div>
      <div class="row-right">
        <div class="row-amount num ${isIncome ? "amount-positive" : "amount-debit"}">
          ${isIncome ? "+" : "-"}${formatInr(entry.amount_paise)}
        </div>
        <button type="button" class="btn btn-ghost btn-sm" data-start-edit="${key}">Edit</button>
      </div>
    </div>
  `;
}

export function createTransactionsView(container) {
  function render(state, handlers) {
    if (state.loading) {
      container.innerHTML = `<div class="card loading-state">Loading ledger…</div>`;
      return;
    }

    if (state.error) {
      container.innerHTML = `
        <div class="card empty-state">
          <p>${escapeHtml(state.error)}</p>
          <button type="button" class="btn btn-primary btn-sm" id="ledger-retry-btn">Retry</button>
        </div>
      `;
      container.querySelector("#ledger-retry-btn")?.addEventListener("click", handlers.onRetry);
      return;
    }

    const accountMap = new Map(state.accounts.map((a) => [a.id, a]));
    const combined = [
      ...state.expenses.map((e) => ({ ...e, kind: "expense" })),
      ...state.incomes.map((i) => ({ ...i, kind: "income" })),
    ]
      .filter((item) => state.filter === "all" || item.kind === state.filter)
      .sort((a, b) => String(b.recorded_at).localeCompare(String(a.recorded_at)));

    container.innerHTML = `
      <div class="split-layout">
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Recent Transactions (${combined.length})</h2>
            <div class="chip-row">
              ${["all", "expense", "income"]
                .map(
                  (f) =>
                    `<button type="button" class="chip${state.filter === f ? " is-active" : ""}" data-filter="${f}">${f === "all" ? "All" : f === "expense" ? "Expenses" : "Incomes"}</button>`,
                )
                .join("")}
            </div>
          </div>
          ${
            combined.length === 0
              ? `<div class="empty-state">No transactions recorded yet.</div>`
              : `<div class="list-stack">
                  ${combined.map((item) => renderLedgerRow(item, accountMap, state.categories, state.editingKey)).join("")}
                </div>`
          }
        </div>

        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Record Entry</h2>
          </div>
          <div class="chip-row" style="margin-bottom: 14px;">
            ${MODES.map(
              (m) =>
                `<button type="button" class="chip${state.mode === m.id ? " is-active" : ""}" data-mode="${m.id}">${m.label}</button>`,
            ).join("")}
          </div>
          ${renderFormPanel(state)}
        </div>
      </div>
    `;

    container.querySelectorAll("[data-mode]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onModeChange(btn.dataset.mode));
    });
    container.querySelectorAll("[data-filter]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onFilterChange(btn.dataset.filter));
    });
    container.querySelector("#ledger-form")?.addEventListener("submit", (event) => {
      event.preventDefault();
      handlers.onSubmitLedger(Object.fromEntries(new FormData(event.currentTarget).entries()));
    });
    container.querySelector("#suggest-category-btn")?.addEventListener("click", () => {
      const form = container.querySelector("#ledger-form");
      const desc = form?.querySelector('[name="description"]')?.value ?? "";
      handlers.onSuggestCategory(desc, Object.fromEntries(new FormData(form).entries()));
    });
    container.querySelector("#toggle-new-cat-btn")?.addEventListener("click", handlers.onToggleNewCategory);
    container.querySelector("#new-category-form")?.addEventListener("submit", (event) => {
      event.preventDefault();
      const fd = new FormData(event.currentTarget);
      handlers.onCreateCategory(String(fd.get("cat_name") || ""), String(fd.get("cat_color") || "#4B5EC0"));
    });
    container.querySelector("#sms-preview-form")?.addEventListener("submit", (event) => {
      event.preventDefault();
      const message = String(new FormData(event.currentTarget).get("message") || "");
      handlers.onPreviewSms(message);
    });
    container.querySelector("#sms-commit-form")?.addEventListener("submit", (event) => {
      event.preventDefault();
      const fd = new FormData(event.currentTarget);
      handlers.onCommitSms(Number(fd.get("account_id")), fd.get("category_id") ? Number(fd.get("category_id")) : null);
    });
    container.querySelectorAll("[data-start-edit]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onStartEdit(btn.dataset.startEdit));
    });
    container.querySelectorAll("[data-cancel-edit]").forEach((btn) => {
      btn.addEventListener("click", handlers.onCancelEdit);
    });
    container.querySelectorAll("[data-edit-form]").forEach((form) => {
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        handlers.onSaveEdit(form.dataset.editForm, Object.fromEntries(new FormData(form).entries()));
      });
    });
  }

  return { render };
}
