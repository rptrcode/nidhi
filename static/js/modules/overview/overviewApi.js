/**
 * Network boundary for Overview balances, analytics summary, and spending quotas.
 */

export function createOverviewApi(apiClient) {
  return {
    listAccounts() {
      return apiClient.get("/api/accounts");
    },
    getSummary(rangeKey = "1M") {
      return apiClient.get(`/api/analytics/summary?range=${encodeURIComponent(rangeKey)}`);
    },
    listQuotas() {
      return apiClient.get("/api/analytics/quotas");
    },
    updateQuota(scope, limitPaise) {
      return apiClient.put(`/api/analytics/quotas/${encodeURIComponent(scope)}`, {
        limit_paise: limitPaise,
      });
    },
  };
}
