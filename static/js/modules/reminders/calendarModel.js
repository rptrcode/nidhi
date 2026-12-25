/**
 * Pure, DOM-free monthly finance calendar model and RFC 5545 .ics event builder.
 */

import { formatInr } from "../../core/formatters.js";

export function isoDateFromTimestamp(value) {
  if (!value) return "";
  const str = String(value);
  return /^\d{4}-\d{2}-\d{2}/.test(str) ? str.slice(0, 10) : "";
}

export function todayIsoDate() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

export function formatMonthTitle(year, monthIndex) {
  return new Date(year, monthIndex, 1).toLocaleDateString("en-IN", {
    month: "long",
    year: "numeric",
  });
}

/**
 * Combine bills, card statements, expenses, and incomes into normalized calendar events.
 */
export function buildCalendarEvents({ bills = [], statements = [], expenses = [], incomes = [] }) {
  const events = [];

  for (const bill of bills) {
    if (!bill.is_active) continue;
    events.push({
      id: `bill:${bill.id}`,
      date: isoDateFromTimestamp(bill.next_due_date),
      kind: "bill",
      title: bill.name,
      subtitle: `${bill.bill_type.replace("_", " ")} · ${bill.status.replace("_", " ")}`,
      amountPaise: bill.amount_paise,
      signed: false,
      status: bill.status,
    });
  }

  for (const stmt of statements) {
    events.push({
      id: `statement:${stmt.id}`,
      date: isoDateFromTimestamp(stmt.due_date),
      kind: "statement",
      title: `${stmt.bank} card •••• ${stmt.account_suffix}`,
      subtitle: `Statement due · Min ${formatInr(stmt.minimum_amount_paise)}`,
      amountPaise: stmt.total_amount_paise,
      signed: false,
      status: "due_soon",
    });
  }

  for (const exp of expenses) {
    events.push({
      id: `expense:${exp.id}`,
      date: isoDateFromTimestamp(exp.recorded_at),
      kind: "expense",
      title: exp.description,
      subtitle: exp.category_name || "Expense",
      amountPaise: exp.amount_paise,
      signed: false,
      status: "recorded",
    });
  }

  for (const inc of incomes) {
    events.push({
      id: `income:${inc.id}`,
      date: isoDateFromTimestamp(inc.recorded_at),
      kind: "income",
      title: inc.description,
      subtitle: inc.category_name || "Income",
      amountPaise: inc.amount_paise,
      signed: true,
      status: "recorded",
    });
  }

  return events.filter((ev) => Boolean(ev.date));
}

/**
 * Build the 7-column month grid and monthly income/spending totals for (year, monthIndex).
 */
export function buildMonthGrid(year, monthIndex, events, filter = "all") {
  const prefix = `${year}-${String(monthIndex + 1).padStart(2, "0")}-`;
  const filtered = filter === "all" ? events : events.filter((e) => e.kind === filter);
  const byDate = new Map();

  let monthIncomePaise = 0;
  let monthSpendingPaise = 0;
  let monthBillsPaise = 0;

  for (const ev of filtered) {
    if (!ev.date.startsWith(prefix)) continue;
    if (!byDate.has(ev.date)) byDate.set(ev.date, []);
    byDate.get(ev.date).push(ev);

    if (ev.kind === "income") monthIncomePaise += ev.amountPaise;
    else if (ev.kind === "expense") monthSpendingPaise += ev.amountPaise;
    else if (ev.kind === "bill" || ev.kind === "statement") monthBillsPaise += ev.amountPaise;
  }

  const firstWeekday = new Date(year, monthIndex, 1).getDay(); // 0 = Sun
  const daysInMonth = new Date(year, monthIndex + 1, 0).getDate();
  const today = todayIsoDate();

  const cells = [];
  for (let i = 0; i < firstWeekday; i += 1) {
    cells.push({ empty: true });
  }
  for (let day = 1; day <= daysInMonth; day += 1) {
    const iso = `${prefix}${String(day).padStart(2, "0")}`;
    const dayEvents = byDate.get(iso) || [];
    const kinds = new Set(dayEvents.map((e) => e.kind));
    cells.push({
      empty: false,
      day,
      iso,
      isToday: iso === today,
      events: dayEvents,
      hasExpense: kinds.has("expense"),
      hasIncome: kinds.has("income"),
      hasBill: kinds.has("bill") || kinds.has("statement"),
    });
  }

  return {
    cells,
    byDate,
    monthIncomePaise,
    monthSpendingPaise,
    monthBillsPaise,
  };
}

function escapeIcsText(value) {
  return String(value ?? "")
    .replaceAll("\\", "\\\\")
    .replaceAll(";", "\\;")
    .replaceAll(",", "\\,")
    .replaceAll("\n", "\\n");
}

function formatIcsDateTime(dateIso, hour, minute) {
  const compact = dateIso.replaceAll("-", "");
  return `${compact}T${String(hour).padStart(2, "0")}${String(minute).padStart(2, "0")}00`;
}

/**
 * Generate an RFC 5545 .ics calendar string for a bill or card statement reminder.
 */
export function buildIcsEvent({ uid, title, description, dateIso, notificationHour = 9, durationMinutes = 30 }) {
  const startMinutes = notificationHour * 60;
  const endTotal = startMinutes + Math.max(15, durationMinutes);
  const endHour = Math.min(23, Math.floor(endTotal / 60));
  const endMin = endTotal % 60;
  const dtStamp = new Date().toISOString().replace(/[-:]/g, "").slice(0, 15) + "Z";

  return [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Nidhi Wealth//Finance Reminders//EN",
    "BEGIN:VEVENT",
    `UID:${escapeIcsText(uid)}@nidhi-wealth`,
    `DTSTAMP:${dtStamp}`,
    `DTSTART:${formatIcsDateTime(dateIso, notificationHour, 0)}`,
    `DTEND:${formatIcsDateTime(dateIso, endHour, endMin)}`,
    `SUMMARY:${escapeIcsText(title)}`,
    `DESCRIPTION:${escapeIcsText(description)}`,
    "END:VEVENT",
    "END:VCALENDAR",
    "",
  ].join("\r\n");
}
