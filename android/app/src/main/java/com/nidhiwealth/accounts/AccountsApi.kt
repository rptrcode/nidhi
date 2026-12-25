package com.nidhiwealth.accounts

import com.nidhiwealth.core.network.ApiClient
import com.nidhiwealth.core.network.ApiHttpException
import org.json.JSONObject

internal data class BankAccount(val id: Long, val name: String, val balancePaise: Long,
    val accountType: String, val creditLimitPaise: Long?, val paymentDueDay: Int?)
internal data class SmsAccountMatch(val accountId: Long?, val count: Int)

/** Reads and creates the owner's bank accounts through FastAPI. */
internal class AccountsApi(private val client: ApiClient) {
    suspend fun list(): List<BankAccount> {
        val accounts = client.getJsonArray("/api/accounts")
        return List(accounts.length()) { index -> accounts.getJSONObject(index).toBankAccount() }
    }

    suspend fun create(name: String, openingBalancePaise: Long, smsSuffix: String?, accountType: String,
        creditLimitPaise: Long?, paymentDueDay: Int?): BankAccount =
        client.postJson(
            "/api/accounts",
            JSONObject().put("name", name).put("opening_balance_paise", openingBalancePaise)
                .put("sms_suffix", smsSuffix).put("account_type", accountType)
                .put("credit_limit_paise", creditLimitPaise).put("payment_due_day", paymentDueDay),
        ).toBankAccount()

    suspend fun delete(accountId: Long): List<String> {
        val receipts = client.deleteJson("/api/accounts/$accountId").getJSONArray("deleted_sms_receipts")
        return List(receipts.length()) { index -> receipts.getString(index) }
    }

    suspend fun uniqueSmsMatch(suffix: String, bank: String?, accountType: String = "bank"): Long? {
        val payload = JSONObject().put("suffix", suffix).put("account_type", accountType)
        if (bank == null) payload.put("bank", JSONObject.NULL) else payload.put("bank", bank)
        val match = client.postJson("/api/accounts/sms-match", payload)
        return if (match.isNull("account_id")) null else match.getLong("account_id")
    }

    suspend fun smsMatchStatus(suffix: String, bank: String?, accountType: String): SmsAccountMatch {
        val payload = JSONObject().put("suffix", suffix).put("account_type", accountType)
        if (bank == null) payload.put("bank", JSONObject.NULL) else payload.put("bank", bank)
        val result = try {
            client.postJson("/api/accounts/sms-match/status", payload)
        } catch (error: ApiHttpException) {
            // Older deployed APIs expose the unique-match contract without the status route.
            if (error.statusCode != 404) throw error
            val accountId = uniqueSmsMatch(suffix, bank, accountType)
            return SmsAccountMatch(accountId, if (accountId == null) 0 else 1)
        }
        val accountId = if (result.isNull("account_id")) null else result.getLong("account_id")
        return SmsAccountMatch(accountId, result.getInt("match_count"))
    }

    suspend fun linkBankSms(accountId: Long, suffix: String, bank: String): Long =
        client.postJson("/api/accounts/$accountId/sms-link", smsLinkPayload(suffix, bank)).getLong("account_id")

    private fun smsLinkPayload(suffix: String, bank: String) =
        JSONObject().put("suffix", suffix).put("bank", bank)

    private fun JSONObject.toBankAccount() = BankAccount(
        id = getLong("id"),
        name = getString("name"),
        balancePaise = getLong("balance_paise"),
        accountType = optString("account_type", "bank"),
        creditLimitPaise = if (isNull("credit_limit_paise")) null else getLong("credit_limit_paise"),
        paymentDueDay = if (isNull("payment_due_day")) null else getInt("payment_due_day"),
    )
}
