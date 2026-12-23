package com.nidhiwealth.transactions

import com.nidhiwealth.core.network.ApiClient
import org.json.JSONObject

internal data class Expense(
    val id: Long,
    val accountId: Long,
    val description: String,
    val amountPaise: Long,
)

/** Reads and records committed expenses through FastAPI. */
internal class ExpensesApi(private val client: ApiClient) {
    suspend fun list(): List<Expense> {
        val entries = client.getJsonArray("/api/transactions/expenses")
        return List(entries.length()) { index ->
            val entry = entries.getJSONObject(index)
            Expense(
                id = entry.getLong("id"),
                accountId = entry.getLong("account_id"),
                description = entry.getString("description"),
                amountPaise = entry.getLong("amount_paise"),
            )
        }
    }

    suspend fun record(accountId: Long, description: String, amountPaise: Long) {
        client.postJson(
            "/api/transactions/expenses",
            JSONObject().put("account_id", accountId)
                .put("description", description)
                .put("amount_paise", amountPaise),
        )
    }
}
