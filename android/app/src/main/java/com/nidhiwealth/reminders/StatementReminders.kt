package com.nidhiwealth.reminders

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.nidhiwealth.core.network.ApiClient
import com.nidhiwealth.sms.StatementSmsCandidate
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import org.json.JSONObject

internal data class StatementReminderRow(
    val id: Long,
    val bank: String,
    val suffix: String,
    val dueDate: String,
    val totalAmountPaise: Long,
    val minimumAmountPaise: Long,
)

internal class StatementReminderApi(private val client: ApiClient) {
    suspend fun create(candidate: StatementSmsCandidate): String {
        val result = client.postJson(
            "/api/reminders/statements",
            JSONObject().put("bank", candidate.bank)
                .put("account_suffix", candidate.suffix)
                .put("due_date", candidate.dueDate)
                .put("total_amount_paise", candidate.totalAmountPaise)
                .put("minimum_amount_paise", candidate.minimumAmountPaise)
                .put("receipt", candidate.receipt),
        )
        return result.getString("status")
    }

    suspend fun list(): List<StatementReminderRow> {
        val values = client.getJsonArray("/api/reminders/statements")
        return (0 until values.length()).map { index ->
            val row = values.getJSONObject(index)
            StatementReminderRow(
                row.getLong("id"), row.getString("bank"), row.getString("account_suffix"),
                row.getString("due_date"), row.getLong("total_amount_paise"),
                row.getLong("minimum_amount_paise"),
            )
        }
    }
}

internal data class StatementRemindersState(
    val rows: List<StatementReminderRow> = emptyList(),
    val loading: Boolean = false,
    val message: String? = null,
)

internal class StatementRemindersViewModel(private val api: StatementReminderApi?) : ViewModel() {
    private val mutableState = MutableStateFlow(StatementRemindersState())
    val state = mutableState.asStateFlow()

    fun refresh() {
        if (mutableState.value.loading) return
        mutableState.value = mutableState.value.copy(loading = true, message = null)
        viewModelScope.launch {
            try {
                mutableState.value = StatementRemindersState(rows = api?.list().orEmpty())
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: IOException) {
                mutableState.value = StatementRemindersState(message = "Couldn’t load statement reminders.")
            }
        }
    }
}
