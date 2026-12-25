package com.nidhiwealth.transactions

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.nidhiwealth.accounts.AccountsApi
import com.nidhiwealth.accounts.BankAccountRow
import com.nidhiwealth.categories.CategoriesApi
import com.nidhiwealth.categories.parseTagsInput
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.core.network.ApiClient
import com.nidhiwealth.core.network.ApiHttpException
import com.nidhiwealth.core.parseRupees
import java.io.IOException
import java.math.BigDecimal
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONException

/** Validates input and refreshes balances, categories, and ledger from confirmed server state. */
internal class ExpensesViewModel(client: ApiClient?) : ViewModel() {
    private val accountsApi = client?.let(::AccountsApi)
    private val expensesApi = client?.let(::ExpensesApi)
    private val categoriesApi = client?.let(::CategoriesApi)
    private val mutableState = MutableStateFlow(ExpensesState(hasServer = client != null))
    val state = mutableState.asStateFlow()
    private val historyLoader = AccountHistoryLoader(expensesApi, viewModelScope, mutableState)
    private var suggestJob: Job? = null

    fun selectAccount(accountId: Long) {
        mutableState.update { it.copy(accountId = accountId, error = null, savedMessage = null) }
    }

    fun selectSourceAccount(accountId: Long) {
        mutableState.update { it.copy(sourceAccountId = accountId, error = null) }
    }

    fun selectCategory(categoryId: Long?) {
        mutableState.update { it.copy(selectedCategoryId = categoryId, error = null, savedMessage = null) }
    }

    fun updateTagsInput(value: String) {
        mutableState.update { it.copy(tagsInput = value, error = null, savedMessage = null) }
    }

    fun createCategory(name: String, colorHex: String) {
        val api = categoriesApi ?: return
        val trimmed = name.trim()
        if (trimmed.isEmpty()) return
        viewModelScope.launch {
            try {
                val created = api.create(trimmed, colorHex)
                mutableState.update { state ->
                    val updated = (state.categories + created).sortedBy { it.name.lowercase() }
                    state.copy(categories = updated, selectedCategoryId = created.id, error = null)
                }
            } catch (error: ApiHttpException) {
                showError(
                    if (error.statusCode == 409) "Category '$trimmed' already exists."
                    else "Couldn’t create category.",
                )
            } catch (_: IOException) {
                showError("Couldn’t create category. Check the server connection.")
            } catch (_: JSONException) {
                showError("Couldn’t create category.")
            }
        }
    }

    fun setPaymentMode(enabled: Boolean) {
        mutableState.update { state ->
            val next = state.accounts.firstOrNull { it.accountType == if (enabled) "credit_card" else "bank" }
            val source = state.accounts.firstOrNull { it.accountType == "bank" }
            state.copy(
                paymentMode = enabled, incomeMode = false,
                accountId = next?.id ?: state.accountId,
                sourceAccountId = source?.id ?: state.sourceAccountId,
                error = null, savedMessage = null,
            )
        }
    }

    fun setIncomeMode(enabled: Boolean) {
        mutableState.update { state ->
            val bank = state.accounts.firstOrNull { it.accountType == "bank" }
            state.copy(
                incomeMode = enabled, paymentMode = false,
                accountId = if (enabled) bank?.id else state.accountId,
                error = null, savedMessage = null,
            )
        }
    }

    fun edit(row: ExpenseRow) {
        mutableState.update { state ->
            state.copy(
                accountId = row.accountId,
                description = row.description,
                amount = BigDecimal.valueOf(row.amountPaise, 2).toPlainString(),
                selectedCategoryId = row.categoryId,
                tagsInput = row.tags.joinToString(", "),
                suggestedCategory = null,
                incomeMode = row.transactionType == "income",
                paymentMode = false,
                editingId = row.id,
                editingType = row.transactionType,
                error = null,
                savedMessage = null,
            )
        }
    }

    fun cancelEdit() {
        mutableState.update {
            it.copy(
                editingId = null, editingType = null, description = "", amount = "",
                selectedCategoryId = null, tagsInput = "", suggestedCategory = null, error = null,
            )
        }
    }

    fun updateDescription(value: String) {
        mutableState.update { it.copy(description = value, error = null, savedMessage = null) }
        scheduleSuggestion(value)
    }

    fun updateAmount(value: String) {
        mutableState.update { it.copy(amount = value, error = null, savedMessage = null) }
    }

    private fun scheduleSuggestion(description: String) {
        suggestJob?.cancel()
        val api = categoriesApi ?: return
        val trimmed = description.trim()
        if (trimmed.length < 3 || mutableState.value.paymentMode) {
            mutableState.update { it.copy(suggestedCategory = null) }
            return
        }
        val txType = if (mutableState.value.incomeMode) "income" else "expense"
        suggestJob = viewModelScope.launch {
            delay(350)
            try {
                val suggestion = api.suggest(trimmed, txType)
                mutableState.update { it.copy(suggestedCategory = suggestion) }
            } catch (_: Exception) {
                // Best-effort hint only; never block manual entry.
            }
        }
    }

    fun refresh() {
        if (expensesApi == null || mutableState.value.isBusy) return
        mutableState.update { it.copy(isLoading = true, error = null) }
        viewModelScope.launch { load() }
    }

    fun openAccountHistory(accountId: Long) = historyLoader.open(accountId)

    fun loadMoreAccountHistory() = historyLoader.loadMore()

    fun retryAccountHistory() = historyLoader.retry()

    fun save() {
        val api = expensesApi ?: return
        val form = mutableState.value
        val accountId = form.accountId ?: return
        if (form.isBusy) return
        val description = form.description.trim()
        if (!form.paymentMode && description.length !in 1..120) {
            showError("Enter a description of 1–120 characters.")
            return
        }
        val paise = parseRupees(form.amount)
        if (paise == null || paise == 0L) {
            showError("Enter an amount greater than zero, with up to two decimal places.")
            return
        }
        val tags = parseTagsInput(form.tagsInput)

        mutableState.update { it.copy(isSaving = true, error = null, savedMessage = null) }
        viewModelScope.launch {
            try {
                if (form.editingId != null && form.editingType != null) {
                    api.update(form.editingType, form.editingId, description, paise, form.selectedCategoryId, tags)
                } else if (form.paymentMode) {
                    val source = form.sourceAccountId ?: error("Choose a bank account")
                    api.payCard(source, accountId, paise)
                } else if (form.incomeMode) {
                    api.recordIncome(accountId, description, paise, form.selectedCategoryId, tags)
                } else {
                    api.record(accountId, description, paise, form.selectedCategoryId, tags)
                }
                val message = when {
                    form.editingId != null -> "Transaction updated."
                    form.paymentMode -> "Card payment saved."
                    form.incomeMode -> "Income saved."
                    else -> "Expense saved."
                }
                mutableState.update {
                    it.copy(
                        description = "", amount = "", selectedCategoryId = null, tagsInput = "",
                        suggestedCategory = null, editingId = null, editingType = null, savedMessage = message,
                    )
                }
                load()
            } catch (error: ApiHttpException) {
                Log.w(TAG, "Expense request returned HTTP ${error.statusCode}")
                showError(
                    when (error.statusCode) {
                        404 -> "The selected account or category no longer exists. Refresh and try again."
                        409 -> "Payment or purchase exceeds available funds or card balance."
                        422 -> "Check the description, amount, and tags."
                        else -> UNCONFIRMED_SAVE
                    },
                )
            } catch (error: IOException) {
                Log.w(TAG, "Expense save could not be confirmed", error)
                showError(UNCONFIRMED_SAVE)
            } catch (_: JSONException) {
                Log.w(TAG, "Expense save response was invalid")
                showError(UNCONFIRMED_SAVE)
            } finally {
                mutableState.update { it.copy(isSaving = false) }
            }
        }
    }

    private suspend fun load() {
        val bankAccounts = checkNotNull(accountsApi)
        val expenses = checkNotNull(expensesApi)
        try {
            val accounts = bankAccounts.list().map {
                BankAccountRow(
                    it.id, it.name, formatRupees(it.balancePaise), it.accountType,
                    it.creditLimitPaise?.let(::formatRupees) ?: "", it.paymentDueDay,
                )
            }
            val categories = try {
                categoriesApi?.list() ?: emptyList()
            } catch (_: Exception) {
                mutableState.value.categories
            }
            val accountsById = accounts.associateBy { it.id }
            val ledger = (expenses.list().map {
                ExpenseRow(
                    id = it.id,
                    accountId = it.accountId,
                    description = it.description,
                    accountName = accountsById[it.accountId]?.name ?: "Bank account",
                    amount = formatRupees(it.amountPaise),
                    amountPaise = it.amountPaise,
                    transactionType = "expense",
                    recordedAt = it.recordedAt,
                    categoryId = it.categoryId,
                    categoryName = it.categoryName,
                    categoryColor = it.categoryColor,
                    tags = it.tags,
                )
            } + expenses.listIncomes().map {
                ExpenseRow(
                    id = it.id,
                    accountId = it.accountId,
                    description = it.description,
                    accountName = accountsById[it.accountId]?.name ?: "Bank account",
                    amount = formatRupees(it.amountPaise),
                    amountPaise = it.amountPaise,
                    transactionType = "income",
                    recordedAt = it.recordedAt,
                    categoryId = it.categoryId,
                    categoryName = it.categoryName,
                    categoryColor = it.categoryColor,
                    tags = it.tags,
                )
            }).sortedByDescending { it.recordedAt }
            mutableState.update { state ->
                val selectedId = resolveSelectedAccountId(
                    accounts, accountsById, state.accountId, state.incomeMode, state.paymentMode,
                )
                val source = accounts.firstOrNull { row -> row.accountType == "bank" }
                state.copy(
                    accounts = accounts, categories = categories, ledger = ledger, accountId = selectedId,
                    sourceAccountId = accountsById[state.sourceAccountId]?.id ?: source?.id,
                    hasLoaded = true,
                )
            }
        } catch (error: IOException) {
            Log.w(TAG, "Could not refresh expenses and bank accounts", error)
            showError("Couldn’t refresh expenses and balances. Check the server and refresh.")
        } catch (_: JSONException) {
            Log.w(TAG, "Expense or account list response was invalid")
            showError("Couldn’t refresh expenses and balances. Check the server and refresh.")
        } finally {
            mutableState.update { it.copy(isLoading = false) }
        }
    }

    private fun showError(message: String) {
        mutableState.update { it.copy(error = message) }
    }

    private companion object {
        const val TAG = "NidhiExpenses"
        const val UNCONFIRMED_SAVE = "Couldn’t confirm the save. Refresh before trying again."
    }
}
