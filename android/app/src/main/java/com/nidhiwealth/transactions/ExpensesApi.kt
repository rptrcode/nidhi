package com.nidhiwealth.transactions

import com.nidhiwealth.core.network.ApiClient
import org.json.JSONArray
import org.json.JSONObject

internal data class Expense(
    val id: Long,
    val accountId: Long,
    val description: String,
    val amountPaise: Long,
    val recordedAt: String = "",
    val transactionType: String = "expense",
    val categoryId: Long? = null,
    val categoryName: String? = null,
    val categoryColor: String? = null,
    val tags: List<String> = emptyList(),
)
internal data class AccountExpensePage(
    val items: List<Expense>,
    val offset: Int,
    val limit: Int,
    val hasMore: Boolean,
)
internal data class CardPayment(val id: Long, val amountPaise: Long)

/** Reads and records committed expenses through FastAPI. */
internal class ExpensesApi(private val client: ApiClient) {
    suspend fun list(): List<Expense> {
        val entries = client.getJsonArray("/api/transactions/expenses")
        return List(entries.length()) { index -> parseExpense(entries.getJSONObject(index), "expense") }
    }

    suspend fun listIncomes(): List<Expense> {
        val entries = client.getJsonArray("/api/transactions/incomes")
        return List(entries.length()) { index -> parseExpense(entries.getJSONObject(index), "income") }
    }

    suspend fun listForAccount(accountId: Long, offset: Int, limit: Int): AccountExpensePage {
        val page = client.getJson(
            "/api/transactions/expenses/by-account/$accountId?limit=$limit&offset=$offset",
        )
        val entries = page.getJSONArray("items")
        val items = List(entries.length()) { index ->
            val entry = entries.getJSONObject(index)
            parseExpense(entry, entry.optString("transaction_type", "expense"))
        }
        return AccountExpensePage(items, page.getInt("offset"), page.getInt("limit"), page.getBoolean("has_more"))
    }

    suspend fun record(
        accountId: Long,
        description: String,
        amountPaise: Long,
        categoryId: Long? = null,
        tags: List<String> = emptyList(),
    ) {
        val payload = JSONObject()
            .put("account_id", accountId)
            .put("description", description)
            .put("amount_paise", amountPaise)
            .put("tags", JSONArray(tags))
        if (categoryId != null) payload.put("category_id", categoryId)
        client.postJson("/api/transactions/expenses", payload)
    }

    suspend fun recordIncome(
        accountId: Long,
        description: String,
        amountPaise: Long,
        categoryId: Long? = null,
        tags: List<String> = emptyList(),
    ) {
        val payload = JSONObject()
            .put("account_id", accountId)
            .put("description", description)
            .put("amount_paise", amountPaise)
            .put("tags", JSONArray(tags))
        if (categoryId != null) payload.put("category_id", categoryId)
        client.postJson("/api/transactions/incomes", payload)
    }

    suspend fun update(
        transactionType: String,
        id: Long,
        description: String,
        amountPaise: Long,
        categoryId: Long? = null,
        tags: List<String> = emptyList(),
    ) {
        val path = if (transactionType == "income") "/api/transactions/incomes/$id"
            else "/api/transactions/expenses/$id"
        val payload = JSONObject()
            .put("description", description)
            .put("amount_paise", amountPaise)
            .put("category_id", categoryId ?: JSONObject.NULL)
            .put("tags", JSONArray(tags))
        client.putJson(path, payload)
    }

    suspend fun payCard(sourceId: Long, cardId: Long, amountPaise: Long): CardPayment {
        val result = client.postJson(
            "/api/transactions/card-payments",
            JSONObject().put("source_account_id", sourceId).put("card_account_id", cardId)
                .put("amount_paise", amountPaise),
        )
        return CardPayment(result.getLong("id"), result.getLong("amount_paise"))
    }

    private fun parseExpense(entry: JSONObject, transactionType: String): Expense {
        val tagsArray = entry.optJSONArray("tags")
        val tags = if (tagsArray == null) {
            emptyList()
        } else {
            List(tagsArray.length()) { tagsArray.optString(it) }.filter { it.isNotBlank() }
        }
        return Expense(
            id = entry.getLong("id"),
            accountId = entry.getLong("account_id"),
            description = entry.getString("description"),
            amountPaise = entry.getLong("amount_paise"),
            recordedAt = entry.optString("recorded_at"),
            transactionType = transactionType,
            categoryId = if (entry.isNull("category_id")) null else entry.optLong("category_id").takeIf { it > 0 },
            categoryName = if (entry.isNull("category_name")) null else entry.optString("category_name").takeIf { it.isNotBlank() },
            categoryColor = if (entry.isNull("category_color")) null else entry.optString("category_color").takeIf { it.isNotBlank() },
            tags = tags,
        )
    }
}
