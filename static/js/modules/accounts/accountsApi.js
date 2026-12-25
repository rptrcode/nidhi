/**
 * Network boundary for accounts CRUD and paginated account activity.
 */

export function createAccountsApi(apiClient) {
  return {
    listAccounts() {
      return apiClient.get("/api/accounts");
    },
    createAccount(payload) {
      return apiClient.post("/api/accounts", payload);
    },
    deleteAccount(accountId) {
      return apiClient.del(`/api/accounts/${accountId}`);
    },
    listAccountActivity(accountId, { limit = 20, offset = 0 } = {}) {
      return apiClient.get(
        `/api/transactions/expenses/by-account/${accountId}?limit=${limit}&offset=${offset}`,
      );
    },
  };
}
