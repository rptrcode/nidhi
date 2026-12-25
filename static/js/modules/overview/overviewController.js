/**
 * Coordinates Overview data loading, timeframe changes, and quota updates.
 */

import { parseRupeesToPaise } from "../../core/formatters.js";

export function createOverviewController({ overviewApi, overviewView, onNotify, onNavigateAccounts }) {
  const state = {
    loading: false,
    error: "",
    rangeKey: "1M",
    accounts: [],
    summary: null,
    quotas: [],
    editingScope: null,
  };

  function render() {
    overviewView.render(state, {
      onRetry: load,
      onRangeChange: handleRangeChange,
      onToggleQuotaEdit: handleToggleQuotaEdit,
      onSaveQuota: handleSaveQuota,
      onOpenAccounts: () => onNavigateAccounts(null),
      onOpenAccountDetail: (accountId) => onNavigateAccounts(accountId),
    });
  }

  async function load() {
    state.loading = true;
    state.error = "";
    render();

    try {
      const [accounts, summary, quotas] = await Promise.all([
        overviewApi.listAccounts(),
        overviewApi.getSummary(state.rangeKey),
        overviewApi.listQuotas(),
      ]);
      state.accounts = accounts;
      state.summary = summary;
      state.quotas = quotas;
    } catch (err) {
      state.error = err?.message || "Could not load overview.";
    } finally {
      state.loading = false;
      render();
    }
  }

  async function handleRangeChange(rangeKey) {
    if (rangeKey === state.rangeKey) return;
    state.rangeKey = rangeKey;
    await load();
  }

  function handleToggleQuotaEdit(scope) {
    state.editingScope = state.editingScope === scope ? null : scope;
    render();
  }

  async function handleSaveQuota(scope, rawRupees) {
    const limitPaise = parseRupeesToPaise(rawRupees, { allowZero: true });
    if (limitPaise === null) {
      onNotify("Enter a valid non-negative INR amount (e.g. 25000 or 0).", { isError: true });
      return;
    }
    try {
      await overviewApi.updateQuota(scope, limitPaise);
      state.editingScope = null;
      onNotify("Monthly quota updated.");
      await load();
    } catch (err) {
      onNotify(err?.message || "Could not update quota.", { isError: true });
    }
  }

  return { load };
}
