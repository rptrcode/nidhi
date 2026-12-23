package com.nidhiwealth.connection

import com.nidhiwealth.core.network.ApiClient

/** Reads the backend liveness contract. */
internal class HealthApi(private val client: ApiClient) {
    suspend fun isHealthy(): Boolean = client.getJson("/api/health").optString("status") == "ok"
}
