package com.nidhiwealth.accounts

import android.util.Log
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.core.parseRupees
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONException

internal data class BankAccountRow(
    val id: Long,
    val name: String,
    val balance: String,
    val accountType: String = "bank",
    val creditLimit: String = "",
    val dueDay: Int? = null,
    val balancePaise: Long = 0L,
    val creditLimitPaise: Long? = null,
)

internal data class AccountsState(
    val accounts: List<BankAccountRow> = emptyList(),
    val name: String = "",
    val openingBalance: String = "",
    val smsSuffix: String = "",
    val accountType: String = "bank",
    val creditLimit: String = "",
    val dueDay: String = "",
    val smsSuffixError: String? = null,
    val nameError: String? = null,
    val balanceError: String? = null,
    val cardFieldsError: String? = null,
    val loadError: String? = null,
    val saveMessage: String? = null,
    val isLoading: Boolean = false,
    val isSaving: Boolean = false,
    val deletingAccountId: Long? = null,
    val hasLoaded: Boolean = false,
    val hasServer: Boolean = true,
) {
    val isBusy: Boolean get() = isLoading || isSaving
}

/** Coordinates account reads, form validation, and saves. */
internal class AccountsViewModel(
    private val api: AccountsApi?,
    private val forgetImportedSmsReceipts: (List<String>) -> Boolean = { true },
) : ViewModel() {
    private val mutableState = MutableStateFlow(AccountsState(hasServer = api != null))
    val state = mutableState.asStateFlow()

    init {
        refresh()
    }

    fun updateName(value: String) {
        mutableState.update { it.copy(name = value, nameError = null, saveMessage = null) }
    }

    fun updateOpeningBalance(value: String) {
        mutableState.update { it.copy(openingBalance = value, balanceError = null, cardFieldsError = null, saveMessage = null) }
    }

    fun updateSmsSuffix(value: String) {
        mutableState.update { it.copy(smsSuffix = value, smsSuffixError = null, saveMessage = null) }
    }

    fun updateAccountType(value: String) { mutableState.update { it.copy(accountType = value, cardFieldsError = null, saveMessage = null) } }
    fun setAccountType(value: String) {
        mutableState.update {
            it.copy(
                accountType = value, name = "", openingBalance = "", creditLimit = "", dueDay = "", smsSuffix = "",
                nameError = null, balanceError = null, smsSuffixError = null, cardFieldsError = null, saveMessage = null,
            )
        }
    }
    fun prepareSmsSuggestion(accountType: String, name: String, suffix: String) {
        mutableState.update {
            it.copy(accountType = accountType, name = name, openingBalance = "", smsSuffix = suffix,
                creditLimit = "", dueDay = "", nameError = null, smsSuffixError = null,
                balanceError = null, cardFieldsError = null, saveMessage = null)
        }
    }
    fun updateCreditLimit(value: String) { mutableState.update { it.copy(creditLimit = value, cardFieldsError = null, saveMessage = null) } }
    fun updateDueDay(value: String) { mutableState.update { it.copy(dueDay = value, cardFieldsError = null, saveMessage = null) } }

    fun refresh() {
        val accountApi = api ?: return
        if (mutableState.value.isBusy) return
        mutableState.update { it.copy(isLoading = true, loadError = null) }
        viewModelScope.launch { loadAccounts(accountApi) }
    }

    fun delete(accountId: Long) {
        val accountApi = api ?: return
        if (mutableState.value.isBusy) return
        mutableState.update { it.copy(deletingAccountId = accountId, saveMessage = null, loadError = null) }
        viewModelScope.launch {
            try {
                val deletedReceipts = accountApi.delete(accountId)
                val inboxUpdated = forgetImportedSmsReceipts(deletedReceipts)
                loadAccounts(accountApi)
                mutableState.update {
                    it.copy(saveMessage = if (inboxUpdated) {
                        "Account and associated transactions deleted."
                    } else {
                        "Account deleted, but the device could not update its SMS receipt history. Some alerts may remain hidden."
                    })
                }
            } catch (error: IOException) {
                Log.w(TAG, "Account deletion could not be confirmed", error)
                mutableState.update { it.copy(loadError = "Couldn’t confirm deletion. Refresh the account list before retrying.") }
            } catch (error: JSONException) {
                Log.w(TAG, "Account deletion response was invalid", error)
                mutableState.update { it.copy(loadError = "Couldn’t confirm deletion. Refresh the account list before retrying.") }
            } finally {
                mutableState.update { it.copy(deletingAccountId = null) }
            }
        }
    }

    fun save() {
        val accountApi = api ?: return
        val form = mutableState.value
        if (form.isBusy) return

        val name = form.name.trim()
        val nameError = if (name.length !in 1..120) "Enter a name of 1–120 characters." else null
        val paise = if (form.openingBalance.isBlank()) 0L else parseRupees(form.openingBalance)
        val balanceError = if (paise == null) "Enter a nonnegative amount with up to two decimal places." else null
        val suffix = form.smsSuffix.trim().takeIf { it.isNotEmpty() }
        val limit = if (form.accountType == "credit_card") parseRupees(form.creditLimit) else null
        val dueDay = if (form.accountType == "credit_card") form.dueDay.toIntOrNull()?.takeIf { it in 1..31 } else null
        val smsSuffixError = if (suffix != null && !Regex("[0-9]{4}").matches(suffix)) "Enter four digits." else null
        val cardFieldsError = form.accountType == "credit_card" && (limit == null || dueDay == null || (paise ?: 0) > (limit ?: 0))
        if (nameError != null || paise == null || smsSuffixError != null || cardFieldsError) {
            mutableState.update {
                it.copy(nameError = nameError, balanceError = balanceError, smsSuffixError = smsSuffixError,
                    cardFieldsError = if (cardFieldsError) "Enter a valid credit limit and due day. Outstanding must not exceed the limit." else null)
            }
            return
        }

        mutableState.update {
            it.copy(
                isSaving = true, nameError = null, balanceError = null,
                smsSuffixError = null, cardFieldsError = null, saveMessage = null,
            )
        }
        viewModelScope.launch {
            try {
                val saved = accountApi.create(name, paise, suffix, form.accountType, limit, dueDay).toRow()
                mutableState.update {
                    it.copy(
                        accounts = (it.accounts.filterNot { row -> row.id == saved.id } + saved)
                            .sortedBy { row -> row.id },
                        name = "",
                        openingBalance = "",
                        smsSuffix = "",
                        creditLimit = "", dueDay = "", accountType = form.accountType,
                        saveMessage = if (saved.accountType == "credit_card") "Credit card saved." else "Bank account saved.",
                        loadError = null,
                    )
                }
                loadAccounts(accountApi)
            } catch (error: IOException) {
                Log.w(TAG, "Bank account save could not be confirmed", error)
                showUnconfirmedSave()
            } catch (error: JSONException) {
                Log.w(TAG, "Bank account save returned an invalid response", error)
                showUnconfirmedSave()
            } finally {
                mutableState.update { it.copy(isSaving = false) }
            }
        }
    }

    private suspend fun loadAccounts(accountApi: AccountsApi) {
        try {
            val accounts = accountApi.list().map { it.toRow() }
            mutableState.update { it.copy(accounts = accounts, hasLoaded = true, loadError = null) }
        } catch (error: IOException) {
            Log.w(TAG, "Could not load bank accounts", error)
            showLoadError()
        } catch (error: JSONException) {
            Log.w(TAG, "Bank accounts response was invalid", error)
            showLoadError()
        } finally {
            mutableState.update { it.copy(isLoading = false) }
        }
    }

    private fun showLoadError() {
        mutableState.update { it.copy(loadError = "Couldn’t load bank accounts. Check the server and refresh.") }
    }

    private fun showUnconfirmedSave() {
        mutableState.update { it.copy(saveMessage = "Couldn’t confirm the save. Refresh before trying again.") }
    }

    private fun BankAccount.toRow() = BankAccountRow(
        id = id,
        name = name,
        balance = formatRupees(balancePaise),
        accountType = accountType,
        creditLimit = creditLimitPaise?.let(::formatRupees) ?: "",
        dueDay = paymentDueDay,
        balancePaise = balancePaise,
        creditLimitPaise = creditLimitPaise,
    )

    private companion object {
        const val TAG = "NidhiAccounts"
    }
}
