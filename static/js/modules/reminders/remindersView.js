/**
 * Humble view for Reminders & Calendar: monthly grid, recurring bills, and card statements.
 */

import { escapeHtml, formatInr, paiseToInput } from "../../core/formatters.js";
import { buildMonthGrid, formatMonthTitle } from "./calendarModel.js";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const FILTERS = [
  { id: "all", label: "All" },
  { id: "bill", label: "Bills" },
  { id: "statement", label: "Statements" },
  { id: "expense", label: "Expenses" },
  { id: "income", label: "Incomes" },
];
const BILL_TYPES = [
  ["utility", "Utility"],
  ["subscription", "Subscription"],
  ["insurance", "Insurance"],
  ["rent", "Rent"],
  ["loan_emi", "Loan / EMI"],
  ["vehicle", "Vehicle"],
  ["other", "Other"],
];
const CADENCES = [
  ["monthly", "Monthly"],
  ["quarterly", "Quarterly"],
  ["half_yearly", "Half-yearly"],
  ["yearly", "Yearly"],
  ["one_time", "One-time"],
];

function statusBadgeClass(status) {
  if (status === "overdue") return "pill-debit";
  if (status === "due_soon") return "pill-warn";
  if (status === "completed") return "pill-positive";
  return "";
}

function renderBillCard(bill, state) {
  const isPaying = state.payingBillId === bill.id;
  const isSnoozing = state.snoozingBillId === bill.id;
  const dueText =
    bill.days_until_due < 0
      ? `${Math.abs(bill.days_until_due)}d overdue`
      : bill.days_until_due === 0
        ? "Due today"
        : `In ${bill.days_until_due}d`;

  return `
    <div class="row-card" style="flex-direction: column; align-items: stretch;">
      <div style="display: flex; justify-content: space-between; gap: 12px; align-items: flex-start;">
        <div class="row-main">
          <div class="row-title">${escapeHtml(bill.name)}</div>
          <div class="row-sub">
            <span class="pill ${statusBadgeClass(bill.status)}">${escapeHtml(bill.status.replace("_", " "))}</span>
            <span class="pill">${escapeHtml(bill.cadence.replace("_", " "))}</span>
            <span>Due ${escapeHtml(bill.next_due_date)} (${dueText})</span>
            ${bill.snoozed_until ? `<span class="pill">Snoozed → ${escapeHtml(bill.snoozed_until)}</span>` : ""}
          </div>
          ${bill.notes ? `<div class="card-meta" style="margin-top: 4px;">${escapeHtml(bill.notes)}</div>` : ""}
        </div>
        <div class="row-right">
          <div class="row-amount num">${formatInr(bill.amount_paise)}</div>
        </div>
      </div>

      <div class="inline-actions" style="margin-top: 8px;">
        ${
          bill.is_active
            ? `<button type="button" class="btn btn-primary btn-sm" data-toggle-pay="${bill.id}">${isPaying ? "Cancel" : "Mark paid"}</button>
               <button type="button" class="btn btn-secondary btn-sm" data-toggle-snooze="${bill.id}">${isSnoozing ? "Cancel" : "Snooze"}</button>`
            : ""
        }
        <button type="button" class="btn btn-secondary btn-sm" data-export-bill-ics="${bill.id}">.ics Calendar</button>
        <button type="button" class="btn btn-ghost btn-sm" data-edit-bill="${bill.id}">Edit</button>
        <button type="button" class="btn btn-danger btn-sm" data-delete-bill="${bill.id}">Delete</button>
      </div>

      ${
        isPaying
          ? `
        <form class="form-row" data-mark-paid-form="${bill.id}" style="margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--border-subtle);">
          <div class="field">
            <label>Pay from account</label>
            <select name="account_id" required>
              ${state.accounts
                .map(
                  (acc) =>
                    `<option value="${acc.id}"${bill.account_id === acc.id ? " selected" : ""}>${escapeHtml(acc.name)} (${formatInr(acc.balance_paise)})</option>`,
                )
                .join("")}
            </select>
          </div>
          <div class="field">
            <label>Amount paid (₹)</label>
            <div class="inline-actions">
              <input type="text" name="amount" inputmode="decimal" value="${escapeHtml(paiseToInput(bill.amount_paise))}" style="flex: 1;" required />
              <button type="submit" class="btn btn-primary btn-sm">Confirm</button>
            </div>
          </div>
        </form>
      `
          : ""
      }

      ${
        isSnoozing
          ? `
        <form class="inline-actions" data-snooze-form="${bill.id}" style="margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--border-subtle);">
          <label class="card-meta" for="snooze-date-${bill.id}">Snooze until:</label>
          <input id="snooze-date-${bill.id}" type="date" name="snooze_until" value="${escapeHtml(bill.snoozed_until || bill.next_due_date)}" required style="padding: 6px 10px; border-radius: 8px; border: 1px solid var(--border-strong); background: var(--bg-surface); color: var(--text-primary);" />
          <button type="submit" class="btn btn-secondary btn-sm">Save snooze</button>
        </form>
      `
          : ""
      }
    </div>
  `;
}

function renderBillForm(state) {
  const editing = state.editingBill;
  return `
    <div class="card">
      <div class="card-header">
        <h2 class="card-title">${editing ? `Edit: ${escapeHtml(editing.name)}` : "Add Recurring Bill / Renewal"}</h2>
        ${editing ? `<button type="button" class="btn btn-ghost btn-sm" id="cancel-bill-edit">Cancel</button>` : ""}
      </div>
      <form id="bill-form" class="form-stack" novalidate>
        ${state.formError ? `<div class="form-error" role="alert">${escapeHtml(state.formError)}</div>` : ""}
        <div class="field">
          <label for="bill-name">Bill or renewal name</label>
          <input id="bill-name" name="name" type="text" maxlength="80" placeholder="e.g. BESCOM Electricity" value="${escapeHtml(editing?.name || "")}" required />
        </div>
        <div class="form-row">
          <div class="field">
            <label for="bill-type">Type</label>
            <select id="bill-type" name="bill_type">
              ${BILL_TYPES.map(([val, label]) => `<option value="${val}"${(editing?.bill_type || "utility") === val ? " selected" : ""}>${label}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="bill-cadence">Cadence</label>
            <select id="bill-cadence" name="cadence">
              ${CADENCES.map(([val, label]) => `<option value="${val}"${(editing?.cadence || "monthly") === val ? " selected" : ""}>${label}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="form-row">
          <div class="field">
            <label for="bill-amount">Amount (₹)</label>
            <input id="bill-amount" name="amount" type="text" inputmode="decimal" placeholder="1500.00" value="${editing ? escapeHtml(paiseToInput(editing.amount_paise)) : ""}" required />
          </div>
          <div class="field">
            <label for="bill-due">Next due date</label>
            <input id="bill-due" name="next_due_date" type="date" value="${escapeHtml(editing?.next_due_date || state.selectedDate)}" required />
          </div>
        </div>
        <div class="form-row">
          <div class="field">
            <label for="bill-account">Default account (optional)</label>
            <select id="bill-account" name="account_id">
              <option value="">None</option>
              ${state.accounts.map((acc) => `<option value="${acc.id}"${editing?.account_id === acc.id ? " selected" : ""}>${escapeHtml(acc.name)}</option>`).join("")}
            </select>
          </div>
          <div class="field">
            <label for="bill-category">Category (optional)</label>
            <select id="bill-category" name="category_id">
              <option value="">Uncategorized</option>
              ${state.categories.map((cat) => `<option value="${cat.id}"${editing?.category_id === cat.id ? " selected" : ""}>${escapeHtml(cat.name)}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="form-row">
          <div class="field">
            <label for="bill-remind">Remind days before</label>
            <input id="bill-remind" name="remind_days_before" type="number" min="0" max="90" value="${editing?.remind_days_before ?? 3}" />
          </div>
          <div class="field">
            <label for="bill-notes">Notes (optional)</label>
            <input id="bill-notes" name="notes" type="text" maxlength="200" value="${escapeHtml(editing?.notes || "")}" />
          </div>
        </div>
        <button type="submit" class="btn btn-primary" ${state.submitting ? "disabled" : ""}>
          ${state.submitting ? "Saving…" : editing ? "Save bill changes" : "Add recurring bill"}
        </button>
      </form>
    </div>
  `;
}

export function createRemindersView(container) {
  function render(state, handlers) {
    if (state.loading) {
      container.innerHTML = `<div class="card loading-state">Loading reminders and finance calendar…</div>`;
      return;
    }

    if (state.error) {
      container.innerHTML = `
        <div class="card empty-state">
          <p>${escapeHtml(state.error)}</p>
          <button type="button" class="btn btn-primary btn-sm" id="reminders-retry-btn">Retry</button>
        </div>
      `;
      container.querySelector("#reminders-retry-btn")?.addEventListener("click", handlers.onRetry);
      return;
    }

    const month = buildMonthGrid(state.year, state.monthIndex, state.events, state.filter);
    const selectedDayEvents = month.byDate.get(state.selectedDate) || [];

    container.innerHTML = `
      <div class="card">
        <div class="card-header">
          <div>
            <h2 class="card-title">${escapeHtml(formatMonthTitle(state.year, state.monthIndex))}</h2>
            <div class="card-meta num">
              Income <strong class="amount-positive">+${formatInr(month.monthIncomePaise)}</strong> ·
              Spending <strong class="amount-debit">-${formatInr(month.monthSpendingPaise)}</strong> ·
              Bills Due <strong>${formatInr(month.monthBillsPaise)}</strong>
            </div>
          </div>
          <div class="inline-actions">
            <button type="button" class="btn btn-secondary btn-sm" id="cal-prev-btn">‹ Prev</button>
            <button type="button" class="btn btn-secondary btn-sm" id="cal-today-btn">Today</button>
            <button type="button" class="btn btn-secondary btn-sm" id="cal-next-btn">Next ›</button>
          </div>
        </div>

        <div class="chip-row" style="margin-bottom: 14px;">
          ${FILTERS.map((f) => `<button type="button" class="chip${state.filter === f.id ? " is-active" : ""}" data-cal-filter="${f.id}">${f.label}</button>`).join("")}
        </div>

        <div class="calendar-grid">
          ${WEEKDAYS.map((w) => `<div class="calendar-weekday">${w}</div>`).join("")}
          ${month.cells
            .map((cell) => {
              if (cell.empty) return `<div class="calendar-cell is-empty"></div>`;
              const cls = [
                "calendar-cell",
                cell.isToday ? "is-today" : "",
                cell.iso === state.selectedDate ? "is-selected" : "",
              ]
                .filter(Boolean)
                .join(" ");
              return `
                <button type="button" class="${cls}" data-select-date="${cell.iso}">
                  <span class="calendar-day-num num">${cell.day}</span>
                  <span class="calendar-dots">
                    ${cell.hasIncome ? `<span class="cal-dot is-income" title="Income"></span>` : ""}
                    ${cell.hasExpense ? `<span class="cal-dot is-expense" title="Expense"></span>` : ""}
                    ${cell.hasBill ? `<span class="cal-dot is-bill" title="Bill or statement"></span>` : ""}
                  </span>
                </button>
              `;
            })
            .join("")}
        </div>

        <div style="margin-top: 16px; padding-top: 14px; border-top: 1px solid var(--border-subtle);">
          <div class="card-header" style="margin-bottom: 10px;">
            <h3 class="card-title">Events on ${escapeHtml(state.selectedDate)}</h3>
            <span class="card-meta">${selectedDayEvents.length} item(s)</span>
          </div>
          ${
            selectedDayEvents.length === 0
              ? `<div class="empty-state">No bills, statements, or transactions on this date.</div>`
              : `<div class="list-stack">
                  ${selectedDayEvents
                    .map(
                      (ev) => `
                    <div class="row-card">
                      <div class="row-main">
                        <div class="row-title">${escapeHtml(ev.title)}</div>
                        <div class="row-sub">
                          <span class="pill">${escapeHtml(ev.kind)}</span>
                          <span>${escapeHtml(ev.subtitle)}</span>
                        </div>
                      </div>
                      <div class="row-right">
                        <div class="row-amount num ${ev.kind === "income" ? "amount-positive" : ev.kind === "expense" ? "amount-debit" : ""}">
                          ${ev.kind === "income" ? "+" : ev.kind === "expense" ? "-" : ""}${formatInr(ev.amountPaise)}
                        </div>
                      </div>
                    </div>
                  `,
                    )
                    .join("")}
                </div>`
          }
        </div>
      </div>

      <div class="split-layout">
        <div class="list-stack" style="gap: 18px;">
          <div class="card">
            <div class="card-header">
              <h2 class="card-title">Recurring Bills &amp; Renewals (${state.bills.length})</h2>
            </div>
            ${
              state.bills.length === 0
                ? `<div class="empty-state">No recurring bills yet. Add your utilities, subscriptions, or vehicle renewals.</div>`
                : `<div class="list-stack">${state.bills.map((bill) => renderBillCard(bill, state)).join("")}</div>`
            }
          </div>

          <div class="card">
            <div class="card-header">
              <h2 class="card-title">Upcoming Card Statements (${state.statements.length})</h2>
            </div>
            ${
              state.statements.length === 0
                ? `<div class="empty-state">No saved card statement reminders yet.</div>`
                : `<div class="list-stack">
                    ${state.statements
                      .map(
                        (stmt) => `
                      <div class="row-card">
                        <div class="row-main">
                          <div class="row-title">${escapeHtml(stmt.bank)} card •••• ${escapeHtml(stmt.account_suffix)}</div>
                          <div class="row-sub">
                            <span>Due ${escapeHtml(stmt.due_date)}</span>
                            <span class="num">Min ${formatInr(stmt.minimum_amount_paise)}</span>
                          </div>
                        </div>
                        <div class="row-right">
                          <div class="row-amount num">${formatInr(stmt.total_amount_paise)}</div>
                          <button type="button" class="btn btn-secondary btn-sm" data-export-stmt-ics="${stmt.id}">.ics Calendar</button>
                        </div>
                      </div>
                    `,
                      )
                      .join("")}
                  </div>`
            }
          </div>
        </div>

        ${renderBillForm(state)}
      </div>
    `;

    container.querySelector("#cal-prev-btn")?.addEventListener("click", () => handlers.onShiftMonth(-1));
    container.querySelector("#cal-next-btn")?.addEventListener("click", () => handlers.onShiftMonth(1));
    container.querySelector("#cal-today-btn")?.addEventListener("click", handlers.onJumpToday);
    container.querySelectorAll("[data-cal-filter]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onFilterChange(btn.dataset.calFilter));
    });
    container.querySelectorAll("[data-select-date]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onSelectDate(btn.dataset.selectDate));
    });
    container.querySelectorAll("[data-toggle-pay]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onTogglePay(Number(btn.dataset.togglePay)));
    });
    container.querySelectorAll("[data-toggle-snooze]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onToggleSnooze(Number(btn.dataset.toggleSnooze)));
    });
    container.querySelectorAll("[data-mark-paid-form]").forEach((form) => {
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        const fd = new FormData(event.currentTarget);
        handlers.onMarkPaid(Number(form.dataset.markPaidForm), Number(fd.get("account_id")), String(fd.get("amount") || ""));
      });
    });
    container.querySelectorAll("[data-snooze-form]").forEach((form) => {
      form.addEventListener("submit", (event) => {
        event.preventDefault();
        const fd = new FormData(event.currentTarget);
        handlers.onSnooze(Number(form.dataset.snoozeForm), String(fd.get("snooze_until") || ""));
      });
    });
    container.querySelectorAll("[data-edit-bill]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onEditBill(Number(btn.dataset.editBill)));
    });
    container.querySelector("#cancel-bill-edit")?.addEventListener("click", handlers.onCancelBillEdit);
    container.querySelectorAll("[data-delete-bill]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onDeleteBill(Number(btn.dataset.deleteBill)));
    });
    container.querySelectorAll("[data-export-bill-ics]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onExportBillIcs(Number(btn.dataset.exportBillIcs)));
    });
    container.querySelectorAll("[data-export-stmt-ics]").forEach((btn) => {
      btn.addEventListener("click", () => handlers.onExportStatementIcs(Number(btn.dataset.exportStmtIcs)));
    });
    container.querySelector("#bill-form")?.addEventListener("submit", (event) => {
      event.preventDefault();
      handlers.onSaveBill(Object.fromEntries(new FormData(event.currentTarget).entries()));
    });
  }

  return { render };
}
