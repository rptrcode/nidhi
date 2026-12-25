/**
 * Coordinates Ledger modes (Expense, Income, Pay Card, Paste SMS), categories, and edits.
 */

import { parseRupeesToPaise, parseTagsInput } from "../../core/formatters.js";

function emptyDraft() {
  return {
    accountId: "",
    sourceAccountId: "",
    cardAccountId: "",
    amount: "",
    description: "",
    categoryId: "",
    tags: "",
  };
}

export function createTransactionsController({ transactionsApi, transactionsView, onNotify, onDataChanged }) {
  const state = {
    loading: false,
    error: "",
    mode: "expense",
    filter: "all",
    accounts: [],
    categories: [],
    expenses: [],
    incomes: [],
    draft: emptyDraft(),
    showNewCategory: false,
    smsMessage: "",
    smsPreview: null,
    editingKey: null,
    formError: "",
    submitting: false,
  };

  function render() {
    transactionsView.render(state, {
      onRetry: load,
      onModeChange: handleModeChange,
      onFilterChange: handleFilterChange,
      onSubmitLedger: handleSubmitLedger,
      onSuggestCategory: handleSuggestCategory,
      onToggleNewCategory: handleToggleNewCategory,
      onCreateCategory: handleCreateCategory,
      onPreviewSms: handlePreviewSms,
      onCommitSms: handleCommitSms,
      onStartEdit: handleStartEdit,
      onCancelEdit: handleCancelEdit,
      onSaveEdit: handleSaveEdit,
    });
  }

  async function load({ mode = null } = {}) {
    if (mode) {
      state.mode = mode;
      state.formError = "";
    }
    state.loading = true;
    state.error = "";
    render();

    try {
      const [accounts, categories, expenses, incomes] = await Promise.all([
        transactionsApi.listAccounts(),
        transactionsApi.listCategories(),
        transactionsApi.listExpenses(),
        transactionsApi.listIncomes(),
      ]);
      state.accounts = accounts;
      state.categories = categories;
      state.expenses = expenses;
      state.incomes = incomes;
    } catch (err) {
      state.error = err?.message || "Could not load ledger.";
    } finally {
      state.loading = false;
      render();
    }
  }

  function handleModeChange(mode) {
    state.mode = mode;
    state.formError = "";
    render();
  }

  function handleFilterChange(filter) {
    state.filter = filter;
    render();
  }

  function syncDraftFromForm(values) {
    state.draft = {
      ...state.draft,
      accountId: values.account_id ?? state.draft.accountId,
      sourceAccountId: values.source_account_id ?? state.draft.sourceAccountId,
      cardAccountId: values.card_account_id ?? state.draft.cardAccountId,
      amount: values.amount ?? state.draft.amount,
      description: values.description ?? state.draft.description,
      categoryId: values.category_id ?? state.draft.categoryId,
      tags: values.tags ?? state.draft.tags,
    };
  }

  async function handleSubmitLedger(values) {
    syncDraftFromForm(values);
    const amountPaise = parseRupeesToPaise(values.amount, { allowZero: false });
    if (amountPaise === null) {
      state.formError = "Enter a positive INR amount (e.g. 125.00).";
      render();
      return;
    }

    state.submitting = true;
    state.formError = "";
    render();

    try {
      if (state.mode === "card_payment") {
        await transactionsApi.payCard({
          source_account_id: Number(values.source_account_id),
          card_account_id: Number(values.card_account_id),
          amount_paise: amountPaise,
        });
        onNotify("Card payment recorded.");
      } else {
        const description = String(values.description || "").trim();
        if (!description) {
          state.formError = "Description is required.";
          state.submitting = false;
          render();
          return;
        }
        const payload = {
          account_id: Number(values.account_id),
          description,
          amount_paise: amountPaise,
          category_id: values.category_id ? Number(values.category_id) : null,
          tags: parseTagsInput(values.tags),
        };
        if (state.mode === "income") {
          await transactionsApi.createIncome(payload);
          onNotify("Income recorded.");
        } else {
          await transactionsApi.createExpense(payload);
          onNotify("Expense recorded.");
        }
      }
      state.draft = emptyDraft();
      onDataChanged?.();
      await load();
    } catch (err) {
      state.formError = err?.message || "Could not save transaction.";
    } finally {
      state.submitting = false;
      render();
    }
  }

  async function handleSuggestCategory(description, currentValues) {
    syncDraftFromForm(currentValues);
    const trimmed = String(description || "").trim();
    if (!trimmed) {
      onNotify("Enter a description first to get a category suggestion.", { isError: true });
      return;
    }
    try {
      const suggestion = await transactionsApi.suggestCategory(
        trimmed,
        state.mode === "income" ? "income" : "expense",
      );
      if (suggestion?.category_id) {
        state.draft.categoryId = String(suggestion.category_id);
        onNotify(`Suggested: ${suggestion.category_name}`);
        render();
      } else {
        onNotify("No automatic category match found.");
      }
    } catch (err) {
      onNotify(err?.message || "Category suggestion failed.", { isError: true });
    }
  }

  function handleToggleNewCategory() {
    state.showNewCategory = !state.showNewCategory;
    render();
  }

  async function handleCreateCategory(name, colorHex) {
    const trimmed = name.trim();
    if (!trimmed) return;
    try {
      const created = await transactionsApi.createCategory({ name: trimmed, color_hex: colorHex });
      state.categories = [...state.categories, created];
      state.draft.categoryId = String(created.id);
      state.showNewCategory = false;
      onNotify(`Added category "${created.name}".`);
      render();
    } catch (err) {
      onNotify(err?.message || "Could not create category.", { isError: true });
    }
  }

  async function handlePreviewSms(message) {
    state.smsMessage = message;
    if (!message.trim()) {
      state.formError = "Paste a bank SMS alert first.";
      render();
      return;
    }
    state.submitting = true;
    state.formError = "";
    render();
    try {
      state.smsPreview = await transactionsApi.previewSms(message.trim());
    } catch (err) {
      state.smsPreview = null;
      state.formError = err?.message || "Could not parse this SMS alert.";
    } finally {
      state.submitting = false;
      render();
    }
  }

  async function handleCommitSms(accountId, categoryId) {
    if (!accountId || !state.smsMessage.trim()) return;
    state.submitting = true;
    state.formError = "";
    render();
    try {
      await transactionsApi.commitSms({
        message: state.smsMessage.trim(),
        account_id: accountId,
        category_id: categoryId,
        tags: [],
      });
      state.smsMessage = "";
      state.smsPreview = null;
      onNotify("SMS transaction confirmed and saved.");
      onDataChanged?.();
      await load();
    } catch (err) {
      state.formError = err?.message || "Could not save SMS transaction.";
    } finally {
      state.submitting = false;
      render();
    }
  }

  function handleStartEdit(key) {
    state.editingKey = key;
    render();
  }

  function handleCancelEdit() {
    state.editingKey = null;
    render();
  }

  async function handleSaveEdit(key, values) {
    const [kind, idStr] = key.split(":");
    const id = Number(idStr);
    const amountPaise = parseRupeesToPaise(values.amount, { allowZero: false });
    const description = String(values.description || "").trim();
    if (!description || amountPaise === null) {
      onNotify("Provide a valid description and positive INR amount.", { isError: true });
      return;
    }

    const payload = {
      description,
      amount_paise: amountPaise,
      category_id: values.category_id ? Number(values.category_id) : null,
      tags: parseTagsInput(values.tags),
    };

    try {
      if (kind === "income") {
        await transactionsApi.updateIncome(id, payload);
      } else {
        await transactionsApi.updateExpense(id, payload);
      }
      state.editingKey = null;
      onNotify("Transaction updated.");
      onDataChanged?.();
      await load();
    } catch (err) {
      onNotify(err?.message || "Could not update transaction.", { isError: true });
    }
  }

  return { load };
}
