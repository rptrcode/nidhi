package com.nidhiwealth.accounts

import com.nidhiwealth.core.network.ApiClient
import org.json.JSONObject

internal data class BankAccount(val id: Long, val name: String, val balancePaise: Long)

/** Reads and creates the owner's bank accounts through FastAPI. */
internal class AccountsApi(private val client: ApiClient) {
    suspend fun list(): List<BankAccount> {
        val accounts = client.getJsonArray("/api/accounts")
        return List(accounts.length()) { index -> accounts.getJSONObject(index).toBankAccount() }
    }

    suspend fun create(name: String, openingBalancePaise: Long, smsSuffix: String?): BankAccount =
        client.postJson(
            "/api/accounts",
            JSONObject().put("name", name).put("opening_balance_paise", openingBalancePaise)
                .put("sms_suffix", smsSuffix),
        ).toBankAccount()

    suspend fun uniqueSmsMatch(suffix: String, bank: String): Long? {
        val match = client.postJson("/api/accounts/sms-match", smsLinkPayload(suffix, bank))
        return if (match.isNull("account_id")) null else match.getLong("account_id")
    }

    suspend fun linkBankSms(accountId: Long, suffix: String, bank: String): Long =
        client.postJson("/api/accounts/$accountId/sms-link", smsLinkPayload(suffix, bank)).getLong("account_id")

    private fun smsLinkPayload(suffix: String, bank: String) =
        JSONObject().put("suffix", suffix).put("bank", bank)

    private fun JSONObject.toBankAccount() = BankAccount(
        id = getLong("id"),
        name = getString("name"),
        balancePaise = getLong("balance_paise"),
    )
}
