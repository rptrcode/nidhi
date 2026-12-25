/**
 * Domain-agnostic INR, date, and HTML escaping helpers for Humble Views.
 */

const INR_FORMATTER = new Intl.NumberFormat("en-IN", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function formatInr(paise, { signed = false } = {}) {
  const safe = Number.isFinite(paise) ? Math.trunc(paise) : 0;
  const absRupees = Math.abs(safe) / 100;
  const formatted = `₹${INR_FORMATTER.format(absRupees)}`;
  if (safe < 0) return `-${formatted}`;
  if (signed && safe > 0) return `+${formatted}`;
  return formatted;
}

/**
 * Parse a user-entered rupee string (e.g. "125.50" or "1,000") into exact integer paise.
 * Returns null if invalid or out of allowed bounds.
 */
export function parseRupeesToPaise(raw, { allowZero = false } = {}) {
  const cleaned = String(raw ?? "").trim().replace(/,/g, "");
  if (!/^\d+(\.\d{1,2})?$/.test(cleaned)) {
    return null;
  }
  const [wholePart, fracPart = ""] = cleaned.split(".");
  const paddedFrac = (fracPart + "00").slice(0, 2);
  const paise = Number(wholePart) * 100 + Number(paddedFrac);
  if (!Number.isSafeInteger(paise)) {
    return null;
  }
  if (!allowZero && paise <= 0) {
    return null;
  }
  return paise;
}

export function paiseToInput(paise) {
  const safe = Number.isFinite(paise) ? Math.trunc(paise) : 0;
  return (safe / 100).toFixed(2);
}

export function formatDateTime(isoString) {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return String(isoString);
  return date.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function parseTagsInput(raw) {
  return String(raw ?? "")
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean)
    .slice(0, 10);
}
