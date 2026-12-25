package com.nidhiwealth.sms

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.nidhiwealth.accounts.AccountsApi
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.core.network.ApiHttpException
import java.io.IOException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/** Coordinates preview, explicit account selection, and confirmed saves. */
internal class BankSmsViewModel(
    private val api: BankSmsApi,
    private val accountsApi: AccountsApi,
    private val inbox: BankSmsInbox,
) : ViewModel() {
    private val queue = BankSmsQueueCoordinator(api, accountsApi, inbox)
    private val mutableState = MutableStateFlow(BankSmsState())
    val state = mutableState.asStateFlow()
    private val mutableCapture = MutableStateFlow(BankSmsCaptureState())
    val capture = mutableCapture.asStateFlow()
    private var groupingJob: Job? = null

    private val mutableAutoPosts = MutableStateFlow(0)
    val autoPosts = mutableAutoPosts.asStateFlow()
    private var autoPosting: Job? = null

    init {
        viewModelScope.launch {
            inbox.changes().collect {
                refreshInbox()
                if (autoPosting?.isActive != true && inbox.enabled) {
                    autoPosting = viewModelScope.launch {
                        queue.postPendingAlerts { receipt ->
                            mutableState.update { draft ->
                                if (draft.captured?.receipt == receipt && !draft.busy) BankSmsState()
                                else draft
                            }
                            mutableAutoPosts.update { it + 1 }
                        }
                    }
                }
            }
        }
    }

    fun refreshInbox() {
        val pending = inbox.pending().map {
            PendingBankSms(it, it.receivedAtMillis?.let(::formatSmsAlertDate) ?: "—")
        }
        mutableCapture.update { current ->
            current.copy(enabled = inbox.enabled, pending = pending)
        }
        groupingJob?.cancel()
        groupingJob = viewModelScope.launch {
            if (pending.isEmpty()) {
                mutableCapture.update { it.copy(groups = emptyList(), matching = false) }
                return@launch
            }
            mutableCapture.update { it.copy(matching = true) }
            val grouped = queue.groupPending(pending)
            mutableCapture.update { it.copy(groups = grouped, matching = false) }
        }
    }

    fun confirmAccountGroup(group: PendingBankSmsGroup) {
        if (state.value.busy || group.accountId == null) return
        submit("Some alerts in this group need review.") {
            val feedback = queue.confirmAccountGroup(group)
            refreshInbox()
            mutableState.update { it.copy(feedback = feedback) }
        }
    }

    fun setCaptureEnabled(enabled: Boolean, permissionDenied: Boolean = false) {
        inbox.setEnabled(enabled)
        mutableCapture.update { it.copy(permissionDenied = permissionDenied) }
        refreshInbox()
    }

    fun reviewCaptured(candidate: CapturedBankSms) {
        if (state.value.busy) return
        inbox.leaveForReview(candidate.receipt)
        submit("Could not review the captured alert.") {
            val accounts = accountsApi.list()
            val matchStatus = if (candidate.suffix.length == 4) {
                accountsApi.smsMatchStatus(candidate.suffix, candidate.bank, candidate.accountType)
            } else null
            val match = matchStatus?.accountId?.takeIf { id -> accounts.any { it.id == id } }
            val newAccountName = if (matchStatus?.count == 0) {
                suggestedAccountNameForAlert(candidate.bank, candidate.suffix, candidate.accountType)
            } else null
            mutableState.value = BankSmsState(
                captured = candidate,
                accountId = match,
                matchedAccountId = match,
                suggestedAccountName = accounts.firstOrNull { it.id == match }?.name,
                accountSuffix = candidate.suffix,
                review = reviewLabel(candidate.amountPaise, candidate.suffix, candidate.transactionType, candidate.description),
                accountType = candidate.accountType,
                transactionType = candidate.transactionType,
                accounts = accounts.filter { it.accountType == candidate.accountType },
                newAccountName = newAccountName,
                feedback = (if (candidate.accountType == "credit_card") "Add a credit card before saving."
                    else "Add a bank account before saving.").takeIf { accounts.none { it.accountType == candidate.accountType } },
            )
        }
    }

    fun rememberAccount() {
        val draft = state.value
        if (!draft.canLink) return
        val candidate = draft.captured ?: return
        val bank = candidate.bank ?: return
        val selected = draft.accountId ?: return
        submit("Could not remember the account link.") {
            val linked = accountsApi.linkBankSms(selected, candidate.suffix, bank)
            val match = accountsApi.uniqueSmsMatch(candidate.suffix, bank)
            mutableState.value = draft.copy(
                matchedAccountId = match,
                feedback = if (match == linked) "Bank SMS link saved."
                    else "Bank SMS link saved. Multiple accounts match this bank and suffix.",
            )
        }
    }

    fun discardCaptured(candidate: CapturedBankSms) {
        if (state.value.busy) return
        inbox.remove(candidate.receipt)
        if (state.value.captured == candidate) mutableState.value = BankSmsState()
        refreshInbox()
    }

    fun updateMessage(message: String) {
        if (state.value.busy) return
        mutableState.value = BankSmsState(
            message = message,
            canPreview = message.isNotBlank() && message.trim().length <= 2000,
            feedback = "Paste an alert of up to 2,000 characters.".takeIf { message.trim().length > 2000 },
        )
    }

    fun clearFeedback() {
        mutableState.update { it.copy(feedback = null) }
    }

    fun selectAccount(id: Long) {
        mutableState.update {
            if (it.busy || it.accounts.none { account -> account.id == id }) it
            else it.copy(accountId = id, feedback = null)
        }
    }

    fun preview() {
        val draft = state.value
        if (draft.busy || !draft.canPreview) return
        submit("Use a supported bank debit alert with a masked account number.") {
            val preview = api.preview(draft.message)
            val accounts = accountsApi.list().filter { it.accountType == preview.accountType }
            val suggested = preview.suggestedAccountId?.takeIf { id -> accounts.any { it.id == id } }
            val newAccountName = if (preview.accountMatchCount == 0) {
                suggestedAccountNameForAlert(preview.bank, preview.accountSuffix, preview.accountType)
            } else null
            mutableState.value = draft.copy(
                accounts = accounts,
                accountType = preview.accountType,
                transactionType = preview.transactionType,
                accountSuffix = preview.accountSuffix,
                accountId = suggested,
                matchedAccountId = suggested,
                suggestedAccountName = accounts.firstOrNull { it.id == suggested }?.name,
                newAccountName = newAccountName,
                review = reviewLabel(preview.amountPaise, preview.accountSuffix,
                    preview.transactionType, preview.description),
                feedback = (if (preview.accountType == "credit_card") "Add a credit card before saving."
                    else "Add a bank account before saving.").takeIf { accounts.isEmpty() },
            )
        }
    }

    fun save() {
        val draft = state.value
        val accountId = draft.accountId ?: return
        if (!draft.canSave) return
        submit("Check the account balance and whether the alert was saved to another account.") {
            val amount = draft.captured?.let { candidate ->
                val confirmed = api.saveCaptured(candidate, accountId)
                inbox.markPosted(candidate.receipt)
                refreshInbox()
                confirmed
            } ?: api.save(draft.message, accountId)
            val type = if (draft.transactionType == "income") "Income" else "Expense"
            mutableState.value = BankSmsState(feedback = "$type recorded · ${formatRupees(amount)}")
        }
    }

    private fun submit(conflictMessage: String, action: suspend () -> Unit) {
        mutableState.update { it.copy(busy = true, feedback = null) }
        viewModelScope.launch {
            try {
                action()
            } catch (error: ApiHttpException) {
                mutableState.update {
                    it.copy(feedback = when (error.statusCode) {
                        409 -> conflictMessage
                        404 -> "The selected account is unavailable. Review the alert again."
                        422 -> "Check the pasted alert and account selection."
                        else -> "The server could not complete the request. Try again."
                    })
                }
            } catch (_: IOException) {
                mutableState.update { it.copy(feedback = "Could not reach the server. Try again.") }
            } finally {
                mutableState.update { it.copy(busy = false) }
            }
        }
    }
}
