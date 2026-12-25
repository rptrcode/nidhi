package com.nidhiwealth.sms

import com.nidhiwealth.core.network.ApiClient
import org.json.JSONArray
import org.json.JSONObject

internal data class BankSmsPreview(
    val amountPaise: Long,
    val accountSuffix: String,
    val accountType: String,
    val bank: String?,
    val suggestedAccountId: Long?,
    val accountMatchCount: Int,
    val transactionType: String,
    val description: String?,
    val transactionDate: String?,
)

/** Sends pasted alerts through the signed-in API client. */
internal class BankSmsApi(private val client: ApiClient) {
    suspend fun preview(message: String): BankSmsPreview {
        val result = client.postJson(
            "/api/transactions/expenses/sms/preview", JSONObject().put("message", message),
        )
        return BankSmsPreview(
            result.getLong("amount_paise"), result.getString("account_suffix"),
            result.getString("account_type"), result.optString("bank").takeIf { it.isNotBlank() },
            if (result.isNull("suggested_account_id")) null else result.getLong("suggested_account_id"),
            result.getInt("account_match_count"),
            result.optString("transaction_type", "expense"),
            result.optString("description").takeIf { it.isNotBlank() && it != "null" },
            result.optString("transaction_date").takeIf { it.isNotBlank() && it != "null" },
        )
    }

    suspend fun save(message: String, accountId: Long): Long =
        client.postJson(
            "/api/transactions/expenses/sms",
            JSONObject().put("message", message).put("account_id", accountId),
        ).getLong("amount_paise")

    suspend fun autoPost(candidate: CapturedBankSms): Boolean {
        val result = client.postJson(
            "/api/transactions/expenses/sms/captured/auto",
            JSONObject().put("suffix", candidate.suffix)
                .put("bank", candidate.bank)
                .put("account_type", candidate.accountType)
                .put("description", candidate.description)
                .put("amount_paise", candidate.amountPaise)
                .put("receipt", candidate.receipt),
        )
        return !result.isNull("expense")
    }

    suspend fun saveCaptured(candidate: CapturedBankSms, accountId: Long): Long =
        client.postJson(
            "/api/transactions/expenses/sms/captured",
            JSONObject().put("account_id", accountId)
                .put("amount_paise", candidate.amountPaise)
                .put("receipt", candidate.receipt)
                .put("account_type", candidate.accountType)
                .put("transaction_type", candidate.transactionType)
                .put("description", candidate.description)
                .put("transaction_date", candidate.transactionDate),
        ).getLong("amount_paise")

    suspend fun recordedReceipts(receipts: Collection<String>): Set<String> =
        receipts.distinct().chunked(200).flatMap { chunk ->
            val request = JSONObject().put("receipts", JSONArray().apply { chunk.forEach { put(it) } })
            val result = client.postJson("/api/transactions/expenses/sms/receipts/status", request)
                .getJSONArray("recorded_receipts")
            List(result.length()) { index -> result.getString(index) }
        }.toSet()
}

