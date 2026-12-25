package com.nidhiwealth.reminders

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.nidhiwealth.core.network.ApiClient
import com.nidhiwealth.core.network.ApiHttpException
import java.io.IOException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONException
import org.json.JSONObject

internal data class RecurringBillRow(
    val id: Long,
    val name: String,
    val billType: String,
    val amountPaise: Long,
    val cadence: String,
    val nextDueDate: String,
    val remindDaysBefore: Int,
    val accountId: Long?,
    val categoryId: Long?,
    val categoryName: String?,
    val categoryColor: String?,
    val notes: String,
    val isActive: Boolean,
    val lastPaidAt: String?,
    val snoozedUntil: String? = null,
    val daysUntilDue: Int,
    val status: String,
)

internal data class RecurringBillForm(
    val id: Long? = null,
    val name: String,
    val billType: String,
    val amountPaise: Long,
    val cadence: String,
    val nextDueDate: String,
    val remindDaysBefore: Int?,
    val accountId: Long?,
    val categoryId: Long?,
    val notes: String,
    val isActive: Boolean = true,
)

internal class RecurringBillsApi(private val client: ApiClient) {
    suspend fun list(): List<RecurringBillRow> {
        val values = client.getJsonArray("/api/reminders/bills")
        return List(values.length()) { idx -> parseBill(values.getJSONObject(idx)) }
    }

    suspend fun create(form: RecurringBillForm): RecurringBillRow {
        val payload = JSONObject()
            .put("name", form.name)
            .put("bill_type", form.billType)
            .put("amount_paise", form.amountPaise)
            .put("cadence", form.cadence)
            .put("next_due_date", form.nextDueDate)
            .put("notes", form.notes)
        if (form.remindDaysBefore != null) payload.put("remind_days_before", form.remindDaysBefore)
        if (form.accountId != null) payload.put("account_id", form.accountId)
        if (form.categoryId != null) payload.put("category_id", form.categoryId)
        return parseBill(client.postJson("/api/reminders/bills", payload))
    }

    suspend fun update(billId: Long, form: RecurringBillForm): RecurringBillRow {
        val payload = JSONObject()
            .put("name", form.name)
            .put("bill_type", form.billType)
            .put("amount_paise", form.amountPaise)
            .put("cadence", form.cadence)
            .put("next_due_date", form.nextDueDate)
            .put("remind_days_before", form.remindDaysBefore ?: JSONObject.NULL)
            .put("account_id", form.accountId ?: JSONObject.NULL)
            .put("category_id", form.categoryId ?: JSONObject.NULL)
            .put("notes", form.notes)
            .put("is_active", form.isActive)
        return parseBill(client.putJson("/api/reminders/bills/$billId", payload))
    }

    suspend fun markPaid(billId: Long, accountId: Long, amountPaise: Long? = null): RecurringBillRow {
        val payload = JSONObject().put("account_id", accountId)
        if (amountPaise != null) payload.put("amount_paise", amountPaise)
        val result = client.postJson("/api/reminders/bills/$billId/mark-paid", payload)
        return parseBill(result.getJSONObject("bill"))
    }

    suspend fun snooze(billId: Long, snoozeUntilIso: String): RecurringBillRow {
        val result = client.postJson(
            "/api/reminders/bills/$billId/snooze",
            JSONObject().put("snooze_until", snoozeUntilIso),
        )
        return parseBill(result)
    }

    suspend fun notificationHour(): Int =
        runCatching {
            client.getJson("/api/reminders/config").optInt("default_notification_hour", 9)
        }.getOrDefault(9)

    suspend fun delete(billId: Long) {
        client.delete("/api/reminders/bills/$billId")
    }

    private fun parseBill(obj: JSONObject): RecurringBillRow = RecurringBillRow(
        id = obj.getLong("id"),
        name = obj.getString("name"),
        billType = obj.getString("bill_type"),
        amountPaise = obj.getLong("amount_paise"),
        cadence = obj.getString("cadence"),
        nextDueDate = obj.getString("next_due_date"),
        remindDaysBefore = obj.getInt("remind_days_before"),
        accountId = if (obj.isNull("account_id")) null else obj.optLong("account_id").takeIf { it > 0 },
        categoryId = if (obj.isNull("category_id")) null else obj.optLong("category_id").takeIf { it > 0 },
        categoryName = if (obj.isNull("category_name")) null else obj.optString("category_name").takeIf { it.isNotBlank() },
        categoryColor = if (obj.isNull("category_color")) null else obj.optString("category_color").takeIf { it.isNotBlank() },
        notes = obj.optString("notes", ""),
        isActive = obj.optBoolean("is_active", true),
        lastPaidAt = if (obj.isNull("last_paid_at")) null else obj.optString("last_paid_at").takeIf { it.isNotBlank() },
        snoozedUntil = if (obj.isNull("snoozed_until")) null else obj.optString("snoozed_until").takeIf { it.isNotBlank() },
        daysUntilDue = obj.optInt("days_until_due", 0),
        status = obj.optString("status", "upcoming"),
    )
}

internal data class RecurringBillsState(
    val bills: List<RecurringBillRow> = emptyList(),
    val notificationHour: Int = 9,
    val isLoading: Boolean = false,
    val isSaving: Boolean = false,
    val message: String? = null,
    val error: String? = null,
)

internal class RecurringBillsViewModel(
    private val api: RecurringBillsApi?,
    private val onLedgerChanged: () -> Unit = {},
    private val onBillsSynced: (List<RecurringBillRow>, Int) -> Unit = { _, _ -> },
) : ViewModel() {
    private val mutableState = MutableStateFlow(RecurringBillsState())
    val state = mutableState.asStateFlow()

    fun refresh() {
        val client = api ?: return
        mutableState.update { it.copy(isLoading = true, error = null) }
        viewModelScope.launch {
            try {
                val bills = client.list()
                val hour = client.notificationHour()
                mutableState.update { it.copy(bills = bills, notificationHour = hour, isLoading = false, error = null) }
                onBillsSynced(bills, hour)
            } catch (error: IOException) {
                Log.w(TAG, "Could not load recurring bills", error)
                mutableState.update { it.copy(isLoading = false, error = "Couldn’t load bills.") }
            } catch (_: Exception) {
                mutableState.update { it.copy(isLoading = false, error = "Couldn’t load bills.") }
            }
        }
    }

    fun saveBill(form: RecurringBillForm) {
        val client = api ?: return
        mutableState.update { it.copy(isSaving = true, error = null, message = null) }
        viewModelScope.launch {
            try {
                if (form.id != null) {
                    client.update(form.id, form)
                } else {
                    client.create(form)
                }
                val bills = client.list()
                val hour = mutableState.value.notificationHour
                mutableState.update {
                    it.copy(
                        bills = bills,
                        isSaving = false,
                        message = if (form.id != null) "Bill updated." else "Bill added.",
                    )
                }
                onBillsSynced(bills, hour)
            } catch (error: ApiHttpException) {
                mutableState.update {
                    it.copy(isSaving = false, error = "Couldn’t save bill (HTTP ${error.statusCode}).")
                }
            } catch (_: IOException) {
                mutableState.update { it.copy(isSaving = false, error = "Couldn’t save bill. Check connection.") }
            } catch (_: JSONException) {
                mutableState.update { it.copy(isSaving = false, error = "Invalid bill response.") }
            }
        }
    }

    fun snoozeBill(billId: Long, snoozeUntilIso: String) {
        val client = api ?: return
        mutableState.update { it.copy(isSaving = true, error = null, message = null) }
        viewModelScope.launch {
            try {
                client.snooze(billId, snoozeUntilIso)
                val bills = client.list()
                val hour = mutableState.value.notificationHour
                mutableState.update {
                    it.copy(bills = bills, isSaving = false, message = "Reminder snoozed until $snoozeUntilIso.")
                }
                onBillsSynced(bills, hour)
            } catch (_: Exception) {
                mutableState.update { it.copy(isSaving = false, error = "Couldn’t snooze reminder.") }
            }
        }
    }

    fun markPaid(billId: Long, accountId: Long, amountPaise: Long? = null) {
        val client = api ?: return
        mutableState.update { it.copy(isSaving = true, error = null, message = null) }
        viewModelScope.launch {
            try {
                client.markPaid(billId, accountId, amountPaise)
                val bills = client.list()
                val hour = mutableState.value.notificationHour
                mutableState.update { it.copy(bills = bills, isSaving = false, message = "Bill marked paid & recorded.") }
                onBillsSynced(bills, hour)
                onLedgerChanged()
            } catch (error: ApiHttpException) {
                val msg = when (error.statusCode) {
                    409 -> "Insufficient balance/limit or bill already completed."
                    404 -> "Selected account or bill no longer exists."
                    else -> "Couldn’t record bill payment."
                }
                mutableState.update { it.copy(isSaving = false, error = msg) }
            } catch (_: IOException) {
                mutableState.update { it.copy(isSaving = false, error = "Couldn’t record payment. Check connection.") }
            }
        }
    }

    fun deleteBill(billId: Long) {
        val client = api ?: return
        mutableState.update { it.copy(isSaving = true, error = null, message = null) }
        viewModelScope.launch {
            try {
                client.delete(billId)
                val bills = client.list()
                val hour = mutableState.value.notificationHour
                mutableState.update { it.copy(bills = bills, isSaving = false, message = "Bill removed.") }
                onBillsSynced(bills, hour)
            } catch (_: Exception) {
                mutableState.update { it.copy(isSaving = false, error = "Couldn’t delete bill.") }
            }
        }
    }

    private companion object {
        const val TAG = "NidhiBills"
    }
}
