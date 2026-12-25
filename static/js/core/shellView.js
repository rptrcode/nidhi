/**
 * Humble view for the top-level application shell, navigation, banners, and toasts.
 */

const ROUTE_META = {
  overview: {
    title: "Overview",
    subtitle: "Server-confirmed INR balances, cashflow trends, and monthly quotas",
  },
  accounts: {
    title: "Accounts",
    subtitle: "Manage bank accounts, credit cards, and account activity",
  },
  transactions: {
    title: "Ledger",
    subtitle: "Record expenses, incomes, card payments, and bank SMS alerts",
  },
  reminders: {
    title: "Reminders & Calendar",
    subtitle: "Monthly finance calendar, recurring bills, renewals, and card statements",
  },
};

const THEME_STORAGE_KEY = "nidhi_web_theme";

export function createShellView() {
  const authRoot = document.getElementById("auth-root");
  const appShell = document.getElementById("app-shell");
  const pageTitle = document.getElementById("page-title");
  const pageSubtitle = document.getElementById("page-subtitle");
  const globalBanner = document.getElementById("global-banner");
  const connectionPill = document.getElementById("connection-status");
  const toastRegion = document.getElementById("toast-region");
  const themeToggleBtn = document.getElementById("theme-toggle-btn");
  const signOutBtn = document.getElementById("sign-out-btn");
  const refreshBtn = document.getElementById("refresh-btn");
  const quickExpenseBtn = document.getElementById("quick-expense-btn");

  const sections = {
    overview: document.getElementById("view-overview"),
    accounts: document.getElementById("view-accounts"),
    transactions: document.getElementById("view-transactions"),
    reminders: document.getElementById("view-reminders"),
  };

  function applyTheme(theme) {
    const resolved = theme === "dark" ? "dark" : "light";
    document.documentElement.dataset.theme = resolved;
    themeToggleBtn.textContent = resolved === "dark" ? "Light mode" : "Dark mode";
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, resolved);
    } catch {
      // Ignore storage restrictions.
    }
  }

  function initTheme() {
    let saved = "light";
    try {
      saved = window.localStorage.getItem(THEME_STORAGE_KEY) || "light";
    } catch {
      saved = "light";
    }
    applyTheme(saved);
  }

  function showAuth() {
    authRoot.hidden = false;
    appShell.hidden = true;
    clearBanner();
  }

  function showApp() {
    authRoot.hidden = true;
    appShell.hidden = false;
  }

  function setActiveRoute(route) {
    const key = ROUTE_META[route] ? route : "overview";
    pageTitle.textContent = ROUTE_META[key].title;
    pageSubtitle.textContent = ROUTE_META[key].subtitle;

    Object.entries(sections).forEach(([name, el]) => {
      el.hidden = name !== key;
    });

    document.querySelectorAll("[data-route]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.route === key);
    });
  }

  function setConnectionStatus(ok, message) {
    connectionPill.classList.toggle("is-ok", ok);
    connectionPill.classList.toggle("is-error", !ok);
    const label = connectionPill.querySelector(".status-text");
    if (label) {
      label.textContent = message;
    }
  }

  function showBanner(message) {
    globalBanner.textContent = message;
    globalBanner.hidden = false;
  }

  function clearBanner() {
    globalBanner.textContent = "";
    globalBanner.hidden = true;
  }

  function showToast(message, { isError = false } = {}) {
    const el = document.createElement("div");
    el.className = `toast${isError ? " is-error" : ""}`;
    el.textContent = message;
    toastRegion.appendChild(el);
    window.setTimeout(() => {
      el.remove();
    }, 3400);
  }

  function bindShellEvents({ onRoute, onSignOut, onRefresh, onQuickExpense }) {
    document.querySelectorAll("[data-route]").forEach((btn) => {
      btn.addEventListener("click", () => onRoute(btn.dataset.route));
    });
    signOutBtn.addEventListener("click", () => onSignOut());
    refreshBtn.addEventListener("click", () => onRefresh());
    quickExpenseBtn.addEventListener("click", () => onQuickExpense());
    themeToggleBtn.addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      applyTheme(next);
    });
  }

  return {
    authRoot,
    sections,
    initTheme,
    showAuth,
    showApp,
    setActiveRoute,
    setConnectionStatus,
    showBanner,
    clearBanner,
    showToast,
    bindShellEvents,
  };
}
