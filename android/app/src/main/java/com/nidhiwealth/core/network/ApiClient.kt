package com.nidhiwealth.core.network

import java.io.IOException
import java.net.HttpURLConnection
import java.net.URI
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.json.JSONArray
import org.json.JSONObject

/** An HTTP response that rejected the request. */
internal class ApiHttpException(val statusCode: Int, val responseBody: String = "") :
    IOException("API returned HTTP $statusCode")

/** Executes JSON requests against the configured FastAPI origin. */
internal class ApiClient(private val baseUrl: String) {
    private val token = MutableStateFlow<String?>(null)
    val session = token.asStateFlow()

    fun startSession(value: String) { token.value = value }

    fun endSession(value: String) { token.compareAndSet(value, null) }

    suspend fun signOut() {
        request("/api/auth/sign-out", byteArrayOf())
    }

    suspend fun getJson(path: String): JSONObject = JSONObject(request(path))

    suspend fun getJsonArray(path: String): JSONArray = JSONArray(request(path))

    suspend fun postJson(path: String, body: JSONObject): JSONObject =
        JSONObject(request(path, body.toString().toByteArray(Charsets.UTF_8)))

    suspend fun putJson(path: String, body: JSONObject): JSONObject =
        JSONObject(request(path, body.toString().toByteArray(Charsets.UTF_8), method = "PUT"))

    suspend fun delete(path: String) {
        request(path, method = "DELETE")
    }

    suspend fun deleteJson(path: String): JSONObject = JSONObject(request(path, method = "DELETE"))

    private suspend fun request(path: String, payload: ByteArray? = null, method: String? = null): String =
        withContext(Dispatchers.IO) {
            val bearer = token.value
            val connection = URI.create(baseUrl.trimEnd('/') + path).toURL()
                .openConnection() as HttpURLConnection
            try {
                connection.connectTimeout = 5_000
                connection.readTimeout = 5_000
                connection.instanceFollowRedirects = false
                connection.setRequestProperty("Accept", "application/json")
                bearer?.let { connection.setRequestProperty("Authorization", "Bearer $it") }
                method?.let { connection.requestMethod = it }
                payload?.let {
                    connection.requestMethod = method ?: "POST"
                    connection.doOutput = true
                    connection.setRequestProperty("Content-Type", "application/json")
                    connection.setFixedLengthStreamingMode(it.size)
                    connection.outputStream.use { stream -> stream.write(it) }
                }
                val statusCode = connection.responseCode
                if (statusCode !in 200..299) {
                    if (statusCode == 401 && bearer != null) endSession(bearer)
                    val errorBody = connection.errorStream?.bufferedReader(Charsets.UTF_8)
                        ?.use { it.readText() }.orEmpty()
                    throw ApiHttpException(statusCode, errorBody)
                }
                if (statusCode == HttpURLConnection.HTTP_NO_CONTENT) ""
                else connection.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
            } finally {
                connection.disconnect()
            }
        }
}
