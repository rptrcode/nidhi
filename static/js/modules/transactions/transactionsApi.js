/**
 * Network boundary for expenses, incomes, card payments, SMS paste, and categories.
 */

export function createTransactionsApi(apiClient) {
  return {
    listAccounts() {
      return apiClient.get("/api/accounts");
    },
    listCategories() {
      return apiClient.get("/api/categories");
    },
    createCategory(payload) {
      return apiClient.post("/api/categories", payload);
    },
    suggestCategory(description, transactionType = "expense") {
      return apiClient.post("/api/categories/suggest", {
        description,
        transaction_type: transactionType,
      });
    },
    listExpenses() {
      return apiClient.get("/api/transactions/expenses");
    },
    createExpense(payload) {
      return apiClient.post("/api/transactions/expenses", payload);
    },
    updateExpense(expenseId, payload) {
      return apiClient.put(`/api/transactions/expenses/${expenseId}`, payload);
    },
    listIncomes() {
      return apiClient.get("/api/transactions/incomes");
    },
    createIncome(payload) {
      return apiClient.post("/api/transactions/incomes", payload);
    },
    updateIncome(incomeId, payload) {
      return apiClient.put(`/api/transactions/incomes/${incomeId}`, payload);
    },
    payCard(payload) {
      return apiClient.post("/api/transactions/card-payments", payload);
    },
    previewSms(message) {
      return apiClient.post("/api/transactions/expenses/sms/preview", { message });
    },
    commitSms(payload) {
      return apiClient.post("/api/transactions/expenses/sms", payload);
    },
  };
}
