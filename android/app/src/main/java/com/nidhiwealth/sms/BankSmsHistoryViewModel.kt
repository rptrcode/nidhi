package com.nidhiwealth.sms

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.nidhiwealth.reminders.StatementReminderApi
import java.io.IOException
import java.util.Calendar
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

internal data class BankSmsHistoryState(
    val start: String,
    val end: String,
    val busy: Boolean = false,
    val feedback: String? = null,
) {
    val range get() = SmsDateRange.parse(start, end)
}

/** Coordinate an explicit scan and stage its results for manual review. */
internal class BankSmsHistoryViewModel(
    private val history: BankSmsHistory,
    private val inbox: BankSmsInbox,
    private val reminders: StatementReminderApi?,
    private val smsApi: BankSmsApi?,
) : ViewModel() {
    private val mutableState = MutableStateFlow(
        Calendar.getInstance().let {
            val end = formatSmsDate(it.timeInMillis)
            it.add(Calendar.DATE, -29)
            BankSmsHistoryState(formatSmsDate(it.timeInMillis), end)
        },
    )
    val state = mutableState.asStateFlow()
    private var scanJob: Job? = null

    fun hasPermission(): Boolean = history.hasPermission()

    fun updateStart(value: String) {
        mutableState.update { it.copy(start = value, feedback = null) }
    }

    fun updateEnd(value: String) {
        mutableState.update { it.copy(end = value, feedback = null) }
    }

    fun onPermissionResult(granted: Boolean) {
        if (granted) scan()
        else mutableState.update { it.copy(feedback = "Inbox access was denied. You can still paste an SMS.") }
    }

    fun scan() {
        val range = state.value.range ?: return
        if (state.value.busy) return
        mutableState.update { it.copy(busy = true, feedback = null) }
        scanJob = viewModelScope.launch {
            try {
                val result = history.scan(range)
                var receiptCheckFailed = false
                if (smsApi != null && result.transactions.isNotEmpty()) {
                    val scannedReceipts = result.transactions.map { it.receipt }.toSet()
                    try {
                        val recordedReceipts = smsApi.recordedReceipts(scannedReceipts)
                        if (!inbox.reconcileImportedReceipts(scannedReceipts, recordedReceipts)) {
                            receiptCheckFailed = true
                        }
                    } catch (error: IOException) {
                        // Preserve the offline review flow and keep existing markers until the server can be checked.
                        android.util.Log.w("BankSmsHistory", "Could not reconcile saved SMS receipt markers", error)
                        receiptCheckFailed = true
                    }
                }
                val added = withContext(Dispatchers.IO) { inbox.stageHistory(result.transactions) }
                var created = 0
                var existing = 0
                var unmatched = 0
                var failed = 0
                for (candidate in result.statements) {
                    try {
                        when (reminders?.create(candidate)) {
                            "created" -> created++
                            "existing" -> existing++
                            "unmatched" -> unmatched++
                            else -> failed++
                        }
                    } catch (_: IOException) {
                        failed++
                    }
                }
                val parts = buildList {
                    if (added > 0) add("$added transaction alert${if (added == 1) "" else "s"} queued for review")
                    if (created > 0) add("$created statement reminder${if (created == 1) "" else "s"} added")
                    if (existing > 0) add("$existing statement reminder${if (existing == 1) "" else "s"} already existed")
                    if (unmatched > 0) add("$unmatched statement alert${if (unmatched == 1) "" else "s"} had no unique saved card match")
                    if (failed > 0) add("$failed statement alert${if (failed == 1) "" else "s"} could not be saved")
                    if (receiptCheckFailed) add("Previously saved SMS alerts could not be checked with the server")
                }
                val message = parts.joinToString(". ").ifEmpty {
                    "No supported bank or card statement alerts in this range."
                }
                mutableState.update { it.copy(feedback = message) }
            } catch (_: SecurityException) {
                mutableState.update { it.copy(feedback = "Inbox access is unavailable. You can still paste an SMS.") }
            } catch (_: IOException) {
                mutableState.update { it.copy(feedback = "Couldn’t scan the inbox. Try again.") }
            } finally {
                mutableState.update { it.copy(busy = false) }
            }
        }
    }

    fun cancel() {
        scanJob?.cancel()
    }
}
