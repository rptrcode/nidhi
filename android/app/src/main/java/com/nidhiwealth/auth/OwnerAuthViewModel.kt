package com.nidhiwealth.auth

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.nidhiwealth.core.network.ApiClient
import com.nidhiwealth.core.network.ApiHttpException
import java.io.IOException
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONException

internal data class OwnerAuthState(
    val password: String = "",
    val busy: Boolean = false,
    val message: String? = null,
)

/** Owns password input and the in-memory owner session lifecycle. */
internal class OwnerAuthViewModel(val client: ApiClient?) : ViewModel() {
    private val api = client?.let(::OwnerAuthApi)
    private val mutableState = MutableStateFlow(OwnerAuthState())
    val state = mutableState.asStateFlow()
    val session = client?.session ?: MutableStateFlow<String?>(null).asStateFlow()
    private var expiry: Job? = null

    fun updatePassword(password: String) {
        mutableState.update { it.copy(password = password, message = null) }
    }

    fun signIn() {
        val current = mutableState.value
        if (current.busy || current.password.isEmpty()) return
        val auth = api
        if (auth == null || client == null) {
            mutableState.update { it.copy(message = "Server URL is not configured.") }
            return
        }
        mutableState.value = OwnerAuthState(busy = true)
        viewModelScope.launch {
            try {
                val session = auth.signIn(current.password)
                client.startSession(session.token)
                expiry?.cancel()
                expiry = launch {
                    delay(session.expiresIn * 1_000)
                    client.endSession(session.token)
                }
            } catch (error: ApiHttpException) {
                val message = when (error.statusCode) {
                    401 -> "Incorrect owner password."
                    429 -> "Too many attempts. Try again in a minute."
                    else -> "Sign-in failed. Try again."
                }
                mutableState.update { it.copy(message = message) }
            } catch (_: IOException) {
                Log.w("NidhiAuth", "Sign-in request failed")
                mutableState.update { it.copy(message = "Couldn’t reach the server. Check your connection.") }
            } catch (_: JSONException) {
                Log.w("NidhiAuth", "Sign-in returned an invalid response")
                mutableState.update { it.copy(message = "Sign-in failed. Try again.") }
            } finally {
                mutableState.update { it.copy(busy = false) }
            }
        }
    }

    fun signOut() {
        val token = session.value ?: return
        val auth = api ?: return
        if (mutableState.value.busy) return
        mutableState.value = OwnerAuthState(busy = true)
        viewModelScope.launch {
            try {
                auth.signOut()
            } catch (_: IOException) {
                Log.w("NidhiAuth", "Could not confirm server sign-out")
                mutableState.update { it.copy(message = "Signed out on this phone. Server revocation could not be confirmed.") }
            } finally {
                expiry?.cancel()
                client?.endSession(token)
                mutableState.update { it.copy(busy = false) }
            }
        }
    }
}
