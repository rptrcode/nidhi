package com.nidhiwealth.sms

import com.nidhiwealth.core.network.ApiClient
import org.json.JSONObject

internal data class BankSmsPreview(val amountPaise: Long, val accountSuffix: String)

/** Sends pasted alerts through the signed-in API client. */
internal class BankSmsApi(private val client: ApiClient) {
    suspend fun preview(message: String): BankSmsPreview {
        val result = client.postJson(
            "/api/transactions/expenses/sms/preview", JSONObject().put("message", message),
        )
        return BankSmsPreview(result.getLong("amount_paise"), result.getString("account_suffix"))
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
                .put("receipt", candidate.receipt),
        ).getLong("amount_paise")
}
