/**
 * Humble view for Accounts: grouped Bank & Credit Card lists, Create form, and Account Detail.
 */

import { escapeHtml, formatDateTime, formatInr } from "../../core/formatters.js";

function renderAccountRow(acc, selectedId) {
  const isCard = acc.account_type === "credit_card";
  const utilPct =
    isCard && acc.credit_limit_paise
      ? Math.min(100, Math.round((acc.balance_paise / acc.credit_limit_paise) * 100))
      : 0;
  const utilClass = utilPct >= 85 ? "is-exceeded" : utilPct >= 60 ? "is-warn" : "";

  return `
    <div class="row-card is-clickable${acc.id === selectedId ? " is-selected" : ""}" data-select-account="${acc.id}">
      <div class="row-main">
        <div class="row-title">${escapeHtml(acc.name)}</div>
        <div class="row-sub">
          <span class="pill">${isCard ? "Credit card" : "Bank"}</span>
          ${isCard && acc.payment_due_day ? `<span>Due day ${acc.payment_due_day}</span>` : ""}
          ${isCard && acc.credit_limit_paise ? `<span class="num">${utilPct}% of ${formatInr(acc.credit_limit_paise)}</span>` : ""}
        </div>
        ${
          isCard && acc.credit_limit_paise
            ? `<div class="progress-track"><div class="progress-fill ${utilClass}" style="width: ${utilPct}%"></div></div>`
            : ""
        }
      </div>
      <div class="row-right">
        <div class="row-amount num ${isCard && acc.balance_paise > 0 ? "amount-debit" : ""}">
          ${formatInr(acc.balance_paise)}
        </div>
        <span class="card-meta">${isCard ? "Outstanding" : "Balance"}</span>
      </div>
    </div>
  `;
}

function renderActivityRow(item, accountType) {
  const isIncome = item.transaction_type === "income";
  const isCardPayment = item.transaction_type === "card_payment";
  const isCredit = isIncome || (isCardPayment && accountType === "credit_card");
  const typeLabel = isIncome
    ? "Income"
    : isCardPayment
      ? "Payment"
      : accountType === "credit_card"
        ? "Purchase"
        : "Expense";

  return `
    <div class="row-card">
      <div class="row-main">
        <div class="row-title">${escapeHtml(item.description)}</div>
        <div class="row-sub">
          <span class="pill">${typeLabel}</span>
          ${
            item.category_name
              ? `<span class="pill"><span class="pill-dot" style="background: ${escapeHtml(item.category_color || "#6366F1")}"></span>${escapeHtml(item.category_name)}</span>`
              : ""
          }
          <span>${escapeHtml(formatDateTime(item.recorded_at))}</span>
        </div>
      </div>
      <div class="row-right">
        <div class="row-amount num ${isCredit ? "amount-positive" : "amount-debit"}">
          ${isCredit ? "+" : "-"}${formatInr(item.amount_paise)}
        </div>
      </div>
    </div>
  `;
}

export function createAccountsView(container) {
  function render(state, handlers) {
    if (state.loading) {
      container.innerHTML = `<div class="card loading-state">Loading accounts…</div>`;
      return;
    }

    if (state.error) {
      container.innerHTML = `
        <div class="card empty-state">
          <p>${escapeHtml(state.error)}</p>
          <button type="button" class="btn btn-primary btn-sm" id="accounts-retry-btn">Retry</button>
        </div>
      `;
      container.querySelector("#accounts-retry-btn")?.addEventListener("click", handlers.onRetry);
      return;
    }

    const banks = state.accounts.filter((a) => a.account_type === "bank");
    const cards = state.accounts.filter((a) => a.account_type === "credit_card");
    const selected = state.accounts.find((a) => a.id === state.selectedAccountId) || null;
    const isCardForm = state.formType === "credit_card";

    container.innerHTML = `
      <div class="split-layout">
        <div class="list-stack" style="gap: 18px;">
          <div class="card">
            <div class="card-header">
              <h2 class="card-title">Bank Accounts (${banks.length})</h2>
            </div>
            ${
              banks.length === 0
                ? `<div class="empty-state">No bank accounts saved yet.</div>`
                : `<div class="list-stack">${banks.map((a) => renderAccountRow(a, state.selectedAccountId)).join("")}</div>`
            }
          </div>

          <div class="card">
            <div class="card-header">
              <h2 class="card-title">Credit Cards (${cards.length})</h2>
            </div>
            ${
              cards.length === 0
                ? `<div class="empty-state">No credit cards saved yet.</div>`
                : `<div class="list-stack">${cards.map((a) => renderAccountRow(a, state.selectedAccountId)).join("")}</div>`
            }
          </div>

          ${
            selected
              ? `
            <div class="card" id="account-detail-card">
              <div class="card-header">
                <div>
                  <h2 class="card-title">${escapeHtml(selected.name)}</h2>
                  <div class="card-meta">
                    ${selected.account_type === "credit_card" ? "Credit card" : "Bank account"} ·
                    Balance <strong class="num">${formatInr(selected.balance_paise)}</strong>
                    ${selected.credit_limit_paise ? ` · Limit ${formatInr(selected.credit_limit_paise)}` : ""}
                  </div>
                </div>
                <button type="button" class="btn btn-danger btn-sm" id="delete-account-btn" ${state.deleting ? "disabled" : ""}>
                  ${state.deleting ? "Deleting…" : "Delete"}
                </button>
              </div>
              ${
                state.activityLoading
                  ? `<div class="loading-state">Loading account activity…</div>`
                  : state.activityError
                    ? `<div class="form-error">${escapeHtml(state.activityError)}</div>`
                    : state.activity.length === 0
                      ? `<div class="empty-state">No transactions recorded on this account yet.</div>`
                      : `
                        <div class="list-stack">
                          ${state.activity.map((item) => renderActivityRow(item, selected.account_type)).join("")}
                        </div>
                        ${
                          state.activityHasMore
                            ? `<div style="margin-top: 12px; text-align: center;">
                                <button type="button" class="btn btn-secondary btn-sm" id="load-more-activity-btn">Load more</button>
                              </div>`
                            : ""
                        }
                      `
              }
            </div>
          `
              : ""
          }
        </div>

        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Add Account</h2>
          </div>

          <div class="chip-row" style="margin-bottom: 14px;">
            <button type="button" class="chip${!isCardForm ? " is-active" : ""}" data-form-type="bank">Bank account</button>
            <button type="button" class="chip${isCardForm ? " is-active" : ""}" data-form-type="credit_card">Credit card</button>
          </div>

          <form id="create-account-form" class="form-stack" novalidate>
            ${state.formError ? `<div class="form-error" role="alert">${escapeHtml(state.formError)}</div>` : ""}

            <div class="field">
              <label for="acc-name">Account name</label>
              <input id="acc-name" name="name" type="text" maxlength="120" placeholder="${isCardForm ? "e.g. HDFC Regalia" : "e.g. HDFC Salary"}" required />
            </div>

            <div class="form-row">
              <div class="field">
                <label for="acc-balance">${isCardForm ? "Opening outstanding (₹)" : "Opening balance (₹)"}</label>
                <input id="acc-balance" name="opening_balance" type="text" inputmode="decimal" value="0.00" />
              </div>
              <div class="field">
                <label for="acc-suffix">SMS last 4 digits (optional)</label>
                <input id="acc-suffix" name="sms_suffix" type="text" inputmode="numeric" maxlength="4" placeholder="1234" />
              </div>
            </div>

            ${
              isCardForm
                ? `
              <div class="form-row">
                <div class="field">
                  <label for="acc-limit">Credit limit (₹)</label>
                  <input id="acc-limit" name="credit_limit" type="text" inputmode="decimal" placeholder="150000" required />
                </div>
                <div class="field">
                  <label for="acc-due-day">Payment due day (1–31)</label>
                  <input id="acc-due-day" name="payment_due_day" type="number" min="1" max="31" placeholder="15" required />
                </div>
              </div>
            `
                : ""
            }

            <button type="submit" class="btn btn-primary" ${state.submitting ? "disabled" : ""}>
              ${state.submitting ? "Saving…" : isCardForm ? "Create credit card" : "Create bank account"}
            </button>
          </form>
        </div>
      </div>
    `;

    container.querySelectorAll("[data-select-account]").forEach((row) => {
      row.addEventListener("click", () => handlers.onSelectAccount(Number(row.dataset.selectAccount)));
    });
    container.querySelectorAll("[data-form-type]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onFormTypeChange(btn.dataset.formType));
    });
    container.querySelector("#create-account-form")?.addEventListener("submit", (event) => {
      event.preventDefault();
      const fd = new FormData(event.currentTarget);
      handlers.onCreateAccount({
        name: String(fd.get("name") || ""),
        openingBalance: String(fd.get("opening_balance") || ""),
        smsSuffix: String(fd.get("sms_suffix") || ""),
        creditLimit: String(fd.get("credit_limit") || ""),
        paymentDueDay: String(fd.get("payment_due_day") || ""),
      });
    });
    container.querySelector("#delete-account-btn")?.addEventListener("click", () => {
      if (selected) handlers.onDeleteAccount(selected);
    });
    container.querySelector("#load-more-activity-btn")?.addEventListener("click", handlers.onLoadMoreActivity);
  }

  return { render };
}
