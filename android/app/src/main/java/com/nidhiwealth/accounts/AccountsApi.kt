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

    suspend fun create(name: String, openingBalancePaise: Long): BankAccount =
        client.postJson(
            "/api/accounts",
            JSONObject().put("name", name).put("opening_balance_paise", openingBalancePaise),
        ).toBankAccount()

    private fun JSONObject.toBankAccount() = BankAccount(
        id = getLong("id"),
        name = getString("name"),
        balancePaise = getLong("balance_paise"),
    )
}
