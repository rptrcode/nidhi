package com.nidhiwealth.transactions

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.nidhiwealth.accounts.AccountsApi
import com.nidhiwealth.accounts.BankAccountRow
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.core.network.ApiClient
import com.nidhiwealth.core.network.ApiHttpException
import com.nidhiwealth.core.parseRupees
import java.io.IOException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONException

internal data class ExpenseRow(
    val id: Long,
    val description: String,
    val accountName: String,
    val amount: String,
)

internal data class ExpensesState(
    val accounts: List<BankAccountRow> = emptyList(),
    val ledger: List<ExpenseRow> = emptyList(),
    val accountId: Long? = null,
    val description: String = "",
    val amount: String = "",
    val error: String? = null,
    val savedMessage: String? = null,
    val isLoading: Boolean = false,
    val isSaving: Boolean = false,
    val hasLoaded: Boolean = false,
    val hasServer: Boolean = true,
) {
    val isBusy: Boolean get() = isLoading || isSaving
    val canSave: Boolean get() = hasServer && !isBusy && accountId != null
}

/** Validates input and refreshes balances and ledger from confirmed server state. */
internal class ExpensesViewModel(client: ApiClient?) : ViewModel() {
    private val accountsApi = client?.let(::AccountsApi)
    private val expensesApi = client?.let(::ExpensesApi)
    private val mutableState = MutableStateFlow(ExpensesState(hasServer = client != null))
    val state = mutableState.asStateFlow()

    fun selectAccount(accountId: Long) {
        mutableState.update { it.copy(accountId = accountId, error = null, savedMessage = null) }
    }

    fun updateDescription(value: String) {
        mutableState.update { it.copy(description = value, error = null, savedMessage = null) }
    }

    fun updateAmount(value: String) {
        mutableState.update { it.copy(amount = value, error = null, savedMessage = null) }
    }

    fun refresh() {
        if (expensesApi == null || mutableState.value.isBusy) return
        mutableState.update { it.copy(isLoading = true, error = null) }
        viewModelScope.launch { load() }
    }

    fun save() {
        val api = expensesApi ?: return
        val form = mutableState.value
        val accountId = form.accountId ?: return
        if (form.isBusy) return
        val description = form.description.trim()
        if (description.length !in 1..120) {
            showError("Enter a description of 1–120 characters.")
            return
        }
        val paise = parseRupees(form.amount)
        if (paise == null || paise == 0L) {
            showError("Enter an amount greater than zero, with up to two decimal places.")
            return
        }

        mutableState.update { it.copy(isSaving = true, error = null, savedMessage = null) }
        viewModelScope.launch {
            try {
                api.record(accountId, description, paise)
                mutableState.update {
                    it.copy(description = "", amount = "", savedMessage = "Expense saved.")
                }
                load()
            } catch (error: ApiHttpException) {
                Log.w(TAG, "Expense request returned HTTP ${error.statusCode}")
                showError(
                    when (error.statusCode) {
                        404 -> "Bank account no longer exists. Refresh the account list."
                        409 -> "The selected account has insufficient funds."
                        422 -> "Check the expense description and amount."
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
                BankAccountRow(it.id, it.name, formatRupees(it.balancePaise))
            }
            val accountsById = accounts.associateBy { it.id }
            val ledger = expenses.list().map {
                ExpenseRow(
                    it.id, it.description, accountsById[it.accountId]?.name ?: "Bank account",
                    formatRupees(it.amountPaise),
                )
            }
            mutableState.update {
                val selected = accountsById[it.accountId] ?: accounts.firstOrNull()
                it.copy(accounts = accounts, ledger = ledger, accountId = selected?.id, hasLoaded = true)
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
