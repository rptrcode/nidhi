package com.nidhiwealth.auth

import com.nidhiwealth.core.network.ApiClient
import org.json.JSONObject

internal data class OwnerSession(val token: String, val expiresIn: Long)

/** Exchanges owner credentials and revokes the current server session. */
internal class OwnerAuthApi(private val client: ApiClient) {
    suspend fun signIn(password: String): OwnerSession {
        val response = client.postJson("/api/auth/sign-in", JSONObject().put("password", password))
        return OwnerSession(response.getString("access_token"), response.getLong("expires_in"))
    }

    suspend fun signOut() = client.signOut()
}
