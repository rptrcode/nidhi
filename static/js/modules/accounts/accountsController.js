/**
 * Coordinates Accounts list, account creation, paginated activity, and deletion.
 */

import { parseRupeesToPaise } from "../../core/formatters.js";

const ACTIVITY_PAGE_SIZE = 20;

export function createAccountsController({ accountsApi, accountsView, onNotify, onDataChanged }) {
  const state = {
    loading: false,
    error: "",
    accounts: [],
    selectedAccountId: null,
    activity: [],
    activityOffset: 0,
    activityHasMore: false,
    activityLoading: false,
    activityError: "",
    formType: "bank",
    formError: "",
    submitting: false,
    deleting: false,
  };

  function render() {
    accountsView.render(state, {
      onRetry: () => load(state.selectedAccountId),
      onSelectAccount: handleSelectAccount,
      onFormTypeChange: handleFormTypeChange,
      onCreateAccount: handleCreateAccount,
      onDeleteAccount: handleDeleteAccount,
      onLoadMoreActivity: handleLoadMoreActivity,
    });
  }

  async function load(preferredAccountId = null) {
    state.loading = true;
    state.error = "";
    render();

    try {
      state.accounts = await accountsApi.listAccounts();
      const targetId =
        preferredAccountId ??
        (state.accounts.some((a) => a.id === state.selectedAccountId)
          ? state.selectedAccountId
          : state.accounts[0]?.id ?? null);
      state.selectedAccountId = targetId;
      state.loading = false;
      render();
      if (targetId !== null) {
        await loadActivity(targetId, { append: false });
      }
    } catch (err) {
      state.loading = false;
      state.error = err?.message || "Could not load accounts.";
      render();
    }
  }

  async function loadActivity(accountId, { append = false } = {}) {
    state.activityLoading = !append;
    state.activityError = "";
    if (!append) {
      state.activity = [];
      state.activityOffset = 0;
      state.activityHasMore = false;
    }
    render();

    try {
      const page = await accountsApi.listAccountActivity(accountId, {
        limit: ACTIVITY_PAGE_SIZE,
        offset: append ? state.activityOffset : 0,
      });
      state.activity = append ? [...state.activity, ...page.items] : page.items;
      state.activityOffset = page.offset + page.items.length;
      state.activityHasMore = page.has_more;
    } catch (err) {
      state.activityError = err?.message || "Could not load account activity.";
    } finally {
      state.activityLoading = false;
      render();
    }
  }

  function handleSelectAccount(accountId) {
    if (accountId === state.selectedAccountId) return;
    state.selectedAccountId = accountId;
    loadActivity(accountId, { append: false });
  }

  function handleFormTypeChange(formType) {
    state.formType = formType === "credit_card" ? "credit_card" : "bank";
    state.formError = "";
    render();
  }

  async function handleCreateAccount(formValues) {
    const name = formValues.name.trim();
    if (!name) {
      state.formError = "Account name is required.";
      render();
      return;
    }

    const openingPaise = parseRupeesToPaise(formValues.openingBalance || "0", { allowZero: true });
    if (openingPaise === null) {
      state.formError = "Enter a valid non-negative opening balance in INR.";
      render();
      return;
    }

    const suffix = formValues.smsSuffix.trim();
    if (suffix && !/^\d{4}$/.test(suffix)) {
      state.formError = "SMS suffix must be exactly 4 digits.";
      render();
      return;
    }

    const payload = {
      name,
      account_type: state.formType,
      opening_balance_paise: openingPaise,
      sms_suffix: suffix || null,
    };

    if (state.formType === "credit_card") {
      const limitPaise = parseRupeesToPaise(formValues.creditLimit, { allowZero: false });
      const dueDay = Number(formValues.paymentDueDay);
      if (limitPaise === null) {
        state.formError = "Enter a positive credit limit in INR.";
        render();
        return;
      }
      if (!Number.isInteger(dueDay) || dueDay < 1 || dueDay > 31) {
        state.formError = "Payment due day must be between 1 and 31.";
        render();
        return;
      }
      payload.credit_limit_paise = limitPaise;
      payload.payment_due_day = dueDay;
    }

    state.submitting = true;
    state.formError = "";
    render();

    try {
      const created = await accountsApi.createAccount(payload);
      onNotify(`Saved ${created.name}.`);
      onDataChanged?.();
      await load(created.id);
    } catch (err) {
      state.formError = err?.message || "Could not create account.";
    } finally {
      state.submitting = false;
      render();
    }
  }

  async function handleDeleteAccount(account) {
    const confirmed = window.confirm(
      `Delete "${account.name}" and all of its transaction history? This cannot be undone.`,
    );
    if (!confirmed) return;

    state.deleting = true;
    render();
    try {
      await accountsApi.deleteAccount(account.id);
      onNotify(`Deleted ${account.name}.`);
      state.selectedAccountId = null;
      onDataChanged?.();
      await load(null);
    } catch (err) {
      onNotify(err?.message || "Could not delete account.", { isError: true });
    } finally {
      state.deleting = false;
      render();
    }
  }

  async function handleLoadMoreActivity() {
    if (state.selectedAccountId !== null && state.activityHasMore) {
      await loadActivity(state.selectedAccountId, { append: true });
    }
  }

  return { load };
}
