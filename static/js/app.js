/**
 * Composition root for Nidhi Wealth Desktop Web.
 * Wires apiClient, shellView, and feature modules without global window state.
 */

import { createApiClient } from "./core/apiClient.js";
import { createShellView } from "./core/shellView.js";
import { createAuthApi } from "./modules/auth/authApi.js";
import { createAuthController } from "./modules/auth/authController.js";
import { createAuthView } from "./modules/auth/authView.js";
import { createOverviewApi } from "./modules/overview/overviewApi.js";
import { createOverviewController } from "./modules/overview/overviewController.js";
import { createOverviewView } from "./modules/overview/overviewView.js";
import { createAccountsApi } from "./modules/accounts/accountsApi.js";
import { createAccountsController } from "./modules/accounts/accountsController.js";
import { createAccountsView } from "./modules/accounts/accountsView.js";
import { createTransactionsApi } from "./modules/transactions/transactionsApi.js";
import { createTransactionsController } from "./modules/transactions/transactionsController.js";
import { createTransactionsView } from "./modules/transactions/transactionsView.js";
import { createRemindersApi } from "./modules/reminders/remindersApi.js";
import { createRemindersController } from "./modules/reminders/remindersController.js";
import { createRemindersView } from "./modules/reminders/remindersView.js";

const VALID_ROUTES = new Set(["overview", "accounts", "transactions", "reminders"]);

function routeFromHash() {
  const raw = window.location.hash.replace(/^#\/?/, "").trim();
  return VALID_ROUTES.has(raw) ? raw : "overview";
}

function bootstrap() {
  const apiClient = createApiClient();
  const shell = createShellView();
  shell.initTheme();

  let activeRoute = routeFromHash();

  const authApi = createAuthApi(apiClient);
  const authView = createAuthView(shell.authRoot);

  const overviewController = createOverviewController({
    overviewApi: createOverviewApi(apiClient),
    overviewView: createOverviewView(shell.sections.overview),
    onNotify: (msg, opts) => shell.showToast(msg, opts),
    onNavigateAccounts: (accountId) => {
      navigate("accounts", { accountId });
    },
  });

  const accountsController = createAccountsController({
    accountsApi: createAccountsApi(apiClient),
    accountsView: createAccountsView(shell.sections.accounts),
    onNotify: (msg, opts) => shell.showToast(msg, opts),
  });

  const transactionsController = createTransactionsController({
    transactionsApi: createTransactionsApi(apiClient),
    transactionsView: createTransactionsView(shell.sections.transactions),
    onNotify: (msg, opts) => shell.showToast(msg, opts),
  });

  const remindersController = createRemindersController({
    remindersApi: createRemindersApi(apiClient),
    remindersView: createRemindersView(shell.sections.reminders),
    onNotify: (msg, opts) => shell.showToast(msg, opts),
  });

  const authController = createAuthController({
    authApi,
    authView,
    apiClient,
    onSignedIn: async () => {
      shell.showApp();
      await checkHealth();
      await navigate(activeRoute);
    },
    onSignedOut: (notice) => {
      shell.showAuth();
      authController.showSignIn({ notice });
    },
  });

  apiClient.onUnauthorized(() => {
    shell.showAuth();
    authController.showSignIn({ error: "Your owner session expired. Please sign in again." });
  });

  async function checkHealth() {
    try {
      await authApi.checkHealth();
      shell.setConnectionStatus(true, "Server connected");
      shell.clearBanner();
    } catch {
      shell.setConnectionStatus(false, "Server unreachable");
      shell.showBanner("Cannot reach the Nidhi Wealth server. Check that FastAPI is running.");
    }
  }

  async function navigate(route, opts = {}) {
    const next = VALID_ROUTES.has(route) ? route : "overview";
    activeRoute = next;
    if (window.location.hash !== `#${next}`) {
      window.history.replaceState(null, "", `#${next}`);
    }
    shell.setActiveRoute(next);
    if (next === "overview") {
      await overviewController.load();
    } else if (next === "accounts") {
      await accountsController.load(opts.accountId ?? null);
    } else if (next === "transactions") {
      await transactionsController.load({ mode: opts.mode ?? null });
    } else if (next === "reminders") {
      await remindersController.load();
    }
  }

  shell.bindShellEvents({
    onRoute: (route) => navigate(route),
    onSignOut: () => authController.signOut(),
    onRefresh: async () => {
      await checkHealth();
      await navigate(activeRoute);
      shell.showToast("Synced with server.");
    },
    onQuickExpense: () => navigate("transactions", { mode: "expense" }),
  });

  window.addEventListener("hashchange", () => {
    if (apiClient.getToken()) {
      navigate(routeFromHash());
    }
  });

  if (apiClient.getToken()) {
    shell.showApp();
    checkHealth();
    navigate(activeRoute);
  } else {
    shell.showAuth();
    authController.showSignIn();
  }
}

bootstrap();
