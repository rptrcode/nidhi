/**
 * Coordinates Monthly Finance Calendar, recurring bills CRUD, Mark Paid, Snooze, and .ics export.
 */

import { formatInr, parseRupeesToPaise } from "../../core/formatters.js";
import { buildCalendarEvents, buildIcsEvent, todayIsoDate } from "./calendarModel.js";

function downloadIcsFile(filename, content) {
  const blob = new Blob([content], { type: "text/calendar;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function createRemindersController({ remindersApi, remindersView, onNotify }) {
  const now = new Date();
  const state = {
    loading: false,
    error: "",
    year: now.getFullYear(),
    monthIndex: now.getMonth(),
    selectedDate: todayIsoDate(),
    filter: "all",
    bills: [],
    statements: [],
    accounts: [],
    categories: [],
    events: [],
    config: { default_notification_hour: 9, default_calendar_duration_minutes: 30 },
    payingBillId: null,
    snoozingBillId: null,
    editingBill: null,
    formError: "",
    submitting: false,
  };

  function render() {
    remindersView.render(state, {
      onRetry: load,
      onShiftMonth: handleShiftMonth,
      onJumpToday: handleJumpToday,
      onFilterChange: handleFilterChange,
      onSelectDate: handleSelectDate,
      onTogglePay: handleTogglePay,
      onToggleSnooze: handleToggleSnooze,
      onMarkPaid: handleMarkPaid,
      onSnooze: handleSnooze,
      onEditBill: handleEditBill,
      onCancelBillEdit: handleCancelBillEdit,
      onDeleteBill: handleDeleteBill,
      onSaveBill: handleSaveBill,
      onExportBillIcs: handleExportBillIcs,
      onExportStatementIcs: handleExportStatementIcs,
    });
  }

  async function load() {
    state.loading = true;
    state.error = "";
    render();

    try {
      const [bills, statements, config, accounts, categories, expenses, incomes] = await Promise.all([
        remindersApi.listBills(),
        remindersApi.listStatements(),
        remindersApi.getConfig(),
        remindersApi.listAccounts(),
        remindersApi.listCategories(),
        remindersApi.listExpenses(),
        remindersApi.listIncomes(),
      ]);
      state.bills = bills;
      state.statements = statements;
      state.config = config;
      state.accounts = accounts;
      state.categories = categories;
      state.events = buildCalendarEvents({ bills, statements, expenses, incomes });
    } catch (err) {
      state.error = err?.message || "Could not load reminders and calendar.";
    } finally {
      state.loading = false;
      render();
    }
  }

  function handleShiftMonth(delta) {
    const d = new Date(state.year, state.monthIndex + delta, 1);
    state.year = d.getFullYear();
    state.monthIndex = d.getMonth();
    state.selectedDate = `${state.year}-${String(state.monthIndex + 1).padStart(2, "0")}-01`;
    render();
  }

  function handleJumpToday() {
    const today = new Date();
    state.year = today.getFullYear();
    state.monthIndex = today.getMonth();
    state.selectedDate = todayIsoDate();
    render();
  }

  function handleFilterChange(filter) {
    state.filter = filter;
    render();
  }

  function handleSelectDate(isoDate) {
    state.selectedDate = isoDate;
    render();
  }

  function handleTogglePay(billId) {
    state.snoozingBillId = null;
    state.payingBillId = state.payingBillId === billId ? null : billId;
    render();
  }

  function handleToggleSnooze(billId) {
    state.payingBillId = null;
    state.snoozingBillId = state.snoozingBillId === billId ? null : billId;
    render();
  }

  async function handleMarkPaid(billId, accountId, rawAmount) {
    if (!accountId) {
      onNotify("Choose an account to pay from.", { isError: true });
      return;
    }
    const amountPaise = parseRupeesToPaise(rawAmount, { allowZero: false });
    if (amountPaise === null) {
      onNotify("Enter a positive INR payment amount.", { isError: true });
      return;
    }
    try {
      const result = await remindersApi.markBillPaid(billId, {
        account_id: accountId,
        amount_paise: amountPaise,
      });
      state.payingBillId = null;
      onNotify(`Paid ${formatInr(result.paid_amount_paise)}. Next due: ${result.bill.next_due_date}`);
      await load();
    } catch (err) {
      onNotify(err?.message || "Could not mark bill paid.", { isError: true });
    }
  }

  async function handleSnooze(billId, snoozeUntil) {
    if (!snoozeUntil) return;
    try {
      await remindersApi.snoozeBill(billId, snoozeUntil);
      state.snoozingBillId = null;
      onNotify(`Reminder snoozed until ${snoozeUntil}.`);
      await load();
    } catch (err) {
      onNotify(err?.message || "Could not snooze reminder.", { isError: true });
    }
  }

  function handleEditBill(billId) {
    state.editingBill = state.bills.find((b) => b.id === billId) || null;
    state.formError = "";
    render();
  }

  function handleCancelBillEdit() {
    state.editingBill = null;
    state.formError = "";
    render();
  }

  async function handleSaveBill(values) {
    const name = String(values.name || "").trim();
    const amountPaise = parseRupeesToPaise(values.amount, { allowZero: false });
    if (!name) {
      state.formError = "Bill name is required.";
      render();
      return;
    }
    if (amountPaise === null) {
      state.formError = "Enter a positive INR amount.";
      render();
      return;
    }
    if (!values.next_due_date) {
      state.formError = "Next due date is required.";
      render();
      return;
    }

    const payload = {
      name,
      bill_type: values.bill_type || "utility",
      amount_paise: amountPaise,
      cadence: values.cadence || "monthly",
      next_due_date: values.next_due_date,
      remind_days_before: values.remind_days_before === "" ? null : Number(values.remind_days_before),
      account_id: values.account_id ? Number(values.account_id) : null,
      category_id: values.category_id ? Number(values.category_id) : null,
      notes: String(values.notes || "").trim(),
    };

    state.submitting = true;
    state.formError = "";
    render();

    try {
      if (state.editingBill) {
        await remindersApi.updateBill(state.editingBill.id, {
          ...payload,
          is_active: state.editingBill.is_active,
        });
        state.editingBill = null;
        onNotify("Recurring bill updated.");
      } else {
        await remindersApi.createBill(payload);
        onNotify("Recurring bill created.");
      }
      await load();
    } catch (err) {
      state.formError = err?.message || "Could not save recurring bill.";
    } finally {
      state.submitting = false;
      render();
    }
  }

  async function handleDeleteBill(billId) {
    const bill = state.bills.find((b) => b.id === billId);
    if (!bill || !window.confirm(`Delete recurring bill "${bill.name}"?`)) return;
    try {
      await remindersApi.deleteBill(billId);
      if (state.editingBill?.id === billId) state.editingBill = null;
      onNotify(`Deleted "${bill.name}".`);
      await load();
    } catch (err) {
      onNotify(err?.message || "Could not delete bill.", { isError: true });
    }
  }

  function handleExportBillIcs(billId) {
    const bill = state.bills.find((b) => b.id === billId);
    if (!bill) return;
    const ics = buildIcsEvent({
      uid: `bill-${bill.id}-${bill.next_due_date}`,
      title: `${bill.name} due (${formatInr(bill.amount_paise)})`,
      description: `${bill.bill_type} · ${bill.cadence}${bill.notes ? ` · ${bill.notes}` : ""}`,
      dateIso: bill.next_due_date,
      notificationHour: state.config.default_notification_hour,
      durationMinutes: state.config.default_calendar_duration_minutes,
    });
    downloadIcsFile(`nidhi-bill-${bill.id}.ics`, ics);
    onNotify("Downloaded calendar .ics event.");
  }

  function handleExportStatementIcs(stmtId) {
    const stmt = state.statements.find((s) => s.id === stmtId);
    if (!stmt) return;
    const ics = buildIcsEvent({
      uid: `statement-${stmt.id}-${stmt.due_date}`,
      title: `${stmt.bank} card payment due · ending ${stmt.account_suffix}`,
      description: `Total due ${formatInr(stmt.total_amount_paise)} · Minimum ${formatInr(stmt.minimum_amount_paise)}`,
      dateIso: stmt.due_date,
      notificationHour: state.config.default_notification_hour,
      durationMinutes: state.config.default_calendar_duration_minutes,
    });
    downloadIcsFile(`nidhi-statement-${stmt.id}.ics`, ics);
    onNotify("Downloaded statement .ics event.");
  }

  return { load };
}
