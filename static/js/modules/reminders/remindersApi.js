/**
 * Network boundary for recurring bills, statement reminders, and calendar ledger data.
 */

export function createRemindersApi(apiClient) {
  return {
    listBills() {
      return apiClient.get("/api/reminders/bills");
    },
    createBill(payload) {
      return apiClient.post("/api/reminders/bills", payload);
    },
    updateBill(billId, payload) {
      return apiClient.put(`/api/reminders/bills/${billId}`, payload);
    },
    deleteBill(billId) {
      return apiClient.del(`/api/reminders/bills/${billId}`);
    },
    markBillPaid(billId, payload) {
      return apiClient.post(`/api/reminders/bills/${billId}/mark-paid`, payload);
    },
    snoozeBill(billId, snoozeUntil) {
      return apiClient.post(`/api/reminders/bills/${billId}/snooze`, {
        snooze_until: snoozeUntil,
      });
    },
    listStatements() {
      return apiClient.get("/api/reminders/statements");
    },
    getConfig() {
      return apiClient.get("/api/reminders/config");
    },
    listAccounts() {
      return apiClient.get("/api/accounts");
    },
    listCategories() {
      return apiClient.get("/api/categories");
    },
    listExpenses() {
      return apiClient.get("/api/transactions/expenses");
    },
    listIncomes() {
      return apiClient.get("/api/transactions/incomes");
    },
  };
}
