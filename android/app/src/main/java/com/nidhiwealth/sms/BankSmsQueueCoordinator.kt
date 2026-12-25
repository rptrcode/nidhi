package com.nidhiwealth.sms

import android.util.Log
import com.nidhiwealth.accounts.AccountsApi
import com.nidhiwealth.accounts.SmsAccountMatch
import com.nidhiwealth.core.network.ApiHttpException
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay

/** Handles captured SMS queue grouping, batch confirmation, and unattended posting retries. */
internal class BankSmsQueueCoordinator(
    private val api: BankSmsApi,
    private val accountsApi: AccountsApi,
    private val inbox: BankSmsInbox,
) {
    suspend fun postPendingAlerts(onPosted: (String) -> Unit) {
        var retryDelay = 5_000L
        while (inbox.enabled) {
            val candidate = inbox.pending().firstOrNull { it.autoPending } ?: return
            try {
                if (api.autoPost(candidate)) {
                    inbox.markPosted(candidate.receipt)
                    onPosted(candidate.receipt)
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
            } catch (_: IOException) {
                Log.d("BankSms", "Automatic posting will retry after a connection failure")
                delay(retryDelay)
                retryDelay = (retryDelay * 2).coerceAtMost(60_000L)
            }
        }
    }

    suspend fun groupPending(pending: List<PendingBankSms>): List<PendingBankSmsGroup> {
        if (pending.isEmpty()) return emptyList()
        return try {
            val accounts = accountsApi.list()
            val statuses = pending.map { it.candidate }.distinctBy {
                Triple(it.suffix, it.bank, it.accountType)
            }.associateBy(
                keySelector = { Triple(it.suffix, it.bank, it.accountType) },
                valueTransform = { candidate ->
                    if (candidate.suffix.length == 4) {
                        accountsApi.smsMatchStatus(candidate.suffix, candidate.bank, candidate.accountType)
                    } else SmsAccountMatch(null, 0)
                },
            )
            pending.groupBy { item ->
                val candidate = item.candidate
                val match = statuses[Triple(candidate.suffix, candidate.bank, candidate.accountType)]
                val account = match?.accountId?.takeIf { id -> match.count == 1 && accounts.any { it.id == id } }
                account?.let { "account:$it" } ?: "unmatched:${candidate.accountType}:${candidate.bank}:${candidate.suffix}"
            }.map { (key, items) ->
                val first = items.first().candidate
                val match = statuses[Triple(first.suffix, first.bank, first.accountType)]
                val account = match?.accountId?.takeIf { id -> match.count == 1 }?.let { id -> accounts.firstOrNull { it.id == id } }
                val title = account?.name ?: listOfNotNull(first.bank, first.suffix.takeIf { it.length == 4 })
                    .joinToString(" · ").ifBlank { "Needs account review" }
                val suggestedAccountName = if (account == null && match?.count == 0) {
                    suggestedAccountNameForAlert(first.bank, first.suffix, first.accountType)
                } else null
                PendingBankSmsGroup(
                    key, title, account?.id, account?.name, items,
                    first.accountType, suggestedAccountName,
                )
            }.sortedWith(compareBy<PendingBankSmsGroup> { it.accountId == null }.thenBy { it.title })
        } catch (error: Exception) {
            if (error is CancellationException) throw error
            Log.w("BankSms", "Could not group pending alerts by saved account", error)
            pending.groupBy { "unmatched:${it.candidate.receipt}" }
                .map { (key, items) ->
                    PendingBankSmsGroup(
                        key, "Needs account review", null, null, items,
                        items.first().candidate.accountType, null,
                    )
                }
        }
    }

    suspend fun confirmAccountGroup(group: PendingBankSmsGroup): String {
        val accountId = checkNotNull(group.accountId)
        var saved = 0
        val failuresByStatus = mutableMapOf<Int, Int>()
        val rejectedFields = linkedSetOf<String>()
        group.pending.forEach { item ->
            try {
                api.saveCaptured(item.candidate, accountId)
                inbox.markPosted(item.candidate.receipt)
                saved++
            } catch (error: ApiHttpException) {
                if (error.statusCode == 401) throw error
                Log.w("BankSms", "Captured alert save rejected with HTTP ${error.statusCode}")
                failuresByStatus[error.statusCode] = (failuresByStatus[error.statusCode] ?: 0) + 1
                if (error.statusCode == 422) {
                    val details = parseValidationDetails(error)
                    rejectedFields += details
                    if (details.isNotEmpty()) {
                        Log.w("BankSms", "Captured alert validation: ${details.joinToString("; ")}")
                    }
                }
            }
        }
        val failed = failuresByStatus.values.sum()
        val failureDetail = failuresByStatus.entries.sortedBy { it.key }
            .joinToString(", ") { (status, count) ->
                val fields = if (status == 422 && rejectedFields.isNotEmpty())
                    ": ${rejectedFields.joinToString()}" else ""
                "$count rejected (HTTP $status$fields)"
            }
        return "$saved alerts saved to ${group.title}${if (failed > 0) ". $failureDetail. Pending alerts were kept for review." else "."}"
    }
}
