package com.nidhiwealth.sms

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.nidhiwealth.accounts.AccountsApi
import com.nidhiwealth.accounts.BankAccount
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.core.network.ApiHttpException
import java.io.IOException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

internal data class BankSmsState(
    val message: String = "",
    val review: String? = null,
    val accounts: List<BankAccount> = emptyList(),
    val accountId: Long? = null,
    val busy: Boolean = false,
    val feedback: String? = null,
    val canPreview: Boolean = false,
    val captured: CapturedBankSms? = null,
    val matchedAccountId: Long? = null,
) {
    val canSave get() = !busy && review != null && accountId != null
    val canLink get() = canSave && captured?.bank != null && accountId != matchedAccountId
}

internal data class PendingBankSms(val candidate: CapturedBankSms, val label: String)

internal data class BankSmsCaptureState(
    val enabled: Boolean = false,
    val pending: List<PendingBankSms> = emptyList(),
    val permissionDenied: Boolean = false,
) {
    val pendingLabel: String
        get() = when (pending.size) {
            0 -> "Review alerts or paste an SMS"
            1 -> "1 pending alert"
            else -> "${pending.size} pending alerts"
        }
}

/** Coordinates preview, explicit account selection, and confirmed saves. */
internal class BankSmsViewModel(
    private val api: BankSmsApi,
    private val accountsApi: AccountsApi,
    private val inbox: BankSmsInbox,
) : ViewModel() {
    private val mutableState = MutableStateFlow(BankSmsState())
    val state = mutableState.asStateFlow()
    private val mutableCapture = MutableStateFlow(BankSmsCaptureState())
    val capture = mutableCapture.asStateFlow()

    private val mutableAutoPosts = MutableStateFlow(0)
    val autoPosts = mutableAutoPosts.asStateFlow()
    private var autoPosting: Job? = null

    init {
        viewModelScope.launch {
            inbox.changes().collect {
                refreshInbox()
                if (autoPosting?.isActive != true && inbox.enabled) {
                    autoPosting = viewModelScope.launch { postPendingAlerts() }
                }
            }
        }
    }

    private suspend fun postPendingAlerts() {
        var retryDelay = 5_000L
        while (inbox.enabled) {
            val candidate = inbox.pending().firstOrNull { it.autoPending } ?: return
            try {
                if (api.autoPost(candidate)) {
                    inbox.remove(candidate.receipt)
                    mutableState.update { draft ->
                        if (draft.captured?.receipt == candidate.receipt && !draft.busy) BankSmsState()
                        else draft
                    }
                    mutableAutoPosts.update { it + 1 }
                } else {
                    inbox.leaveForReview(candidate.receipt)
                }
                retryDelay = 5_000L
            } catch (error: ApiHttpException) {
                if (error.statusCode == 401) return
                if (error.statusCode in listOf(404, 409, 422)) {
                    Log.w("BankSms", "Automatic posting needs review (HTTP ${error.statusCode})")
                    inbox.leaveForReview(candidate.receipt)
                    continue
                }
                delay(retryDelay)
                retryDelay = (retryDelay * 2).coerceAtMost(60_000L)
            } catch (error: IOException) {
                Log.d("BankSms", "Automatic posting will retry after a connection failure")
                delay(retryDelay)
                retryDelay = (retryDelay * 2).coerceAtMost(60_000L)
            }
        }
    }

    fun refreshInbox() {
        mutableCapture.update { current ->
            current.copy(
                enabled = inbox.enabled,
                pending = inbox.pending().map { PendingBankSms(it, capturedLabel(it)) },
            )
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
            val match = candidate.bank?.let { accountsApi.uniqueSmsMatch(candidate.suffix, it) }
                ?.takeIf { id -> accounts.any { it.id == id } }
            mutableState.value = BankSmsState(
                captured = candidate,
                accountId = match,
                matchedAccountId = match,
                review = capturedLabel(candidate),
                accounts = accounts,
                feedback = "Add a bank account before saving.".takeIf { accounts.isEmpty() },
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

    private fun capturedLabel(candidate: CapturedBankSms): String =
        reviewLabel(candidate.amountPaise, candidate.suffix) +
            (candidate.bank?.let { " · $it" } ?: " · Unknown sender")

    private fun reviewLabel(amountPaise: Long, suffix: String): String =
        "${formatRupees(amountPaise)} · Account ending $suffix"


    fun updateMessage(message: String) {
        if (state.value.busy) return
        mutableState.value = BankSmsState(
            message = message,
            canPreview = message.isNotBlank() && message.trim().length <= 2000,
            feedback = "Paste an alert of up to 2,000 characters.".takeIf { message.trim().length > 2000 },
        )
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
            val accounts = accountsApi.list()
            mutableState.value = draft.copy(
                review = reviewLabel(preview.amountPaise, preview.accountSuffix),
                accounts = accounts,
                accountId = null,
                feedback = "Add a bank account before saving.".takeIf { accounts.isEmpty() },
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
                inbox.remove(candidate.receipt)
                refreshInbox()
                confirmed
            } ?: api.save(draft.message, accountId)
            mutableState.value = BankSmsState(feedback = "Expense recorded · ${formatRupees(amount)}")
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
