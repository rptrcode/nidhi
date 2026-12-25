package com.nidhiwealth.transactions

import android.util.Log
import java.io.IOException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONException

/** Coordinates paginated account activity loading and retries. */
internal class AccountHistoryLoader(
    private val expensesApi: ExpensesApi?,
    private val scope: CoroutineScope,
    private val stateFlow: MutableStateFlow<ExpensesState>,
) {
    fun open(accountId: Long) {
        val existing = stateFlow.value.accountHistory
        if (existing?.accountId == accountId && (existing.isLoading || existing.items.isNotEmpty())) return
        stateFlow.update {
            it.copy(accountHistory = AccountHistoryState(accountId = accountId, isLoading = true))
        }
        scope.launch { loadPage(accountId, 0, replace = true) }
    }

    fun loadMore() {
        val history = stateFlow.value.accountHistory ?: return
        if (history.isLoading || !history.hasMore) return
        stateFlow.update { it.copy(accountHistory = history.copy(isLoading = true, error = null)) }
        scope.launch { loadPage(history.accountId, history.nextOffset, replace = false) }
    }

    fun retry() {
        val history = stateFlow.value.accountHistory ?: return
        if (history.isLoading) return
        val replace = history.items.isEmpty()
        stateFlow.update { it.copy(accountHistory = history.copy(isLoading = true, error = null)) }
        scope.launch { loadPage(history.accountId, history.nextOffset, replace) }
    }

    private suspend fun loadPage(accountId: Long, offset: Int, replace: Boolean) {
        val api = expensesApi ?: return
        try {
            val page = api.listForAccount(accountId, offset, PAGE_SIZE)
            val fetched = page.items.map(::mapAccountHistoryItem)
            stateFlow.update { state ->
                val current = state.accountHistory?.takeIf { it.accountId == accountId } ?: return@update state
                state.copy(
                    accountHistory = current.copy(
                        items = if (replace) fetched else current.items + fetched,
                        nextOffset = page.offset + fetched.size,
                        hasMore = page.hasMore,
                        isLoading = false,
                        error = null,
                    ),
                )
            }
        } catch (error: IOException) {
            Log.w(TAG, "Could not load account transaction page", error)
            setError(accountId)
        } catch (error: JSONException) {
            Log.w(TAG, "Account transaction page response was invalid", error)
            setError(accountId)
        }
    }

    private fun setError(accountId: Long) {
        stateFlow.update { state ->
            val current = state.accountHistory?.takeIf { it.accountId == accountId } ?: return@update state
            state.copy(
                accountHistory = current.copy(
                    isLoading = false,
                    error = "Couldn’t load these transactions. Tap to retry.",
                ),
            )
        }
    }

    private companion object {
        const val TAG = "NidhiExpenses"
        const val PAGE_SIZE = 20
    }
}
