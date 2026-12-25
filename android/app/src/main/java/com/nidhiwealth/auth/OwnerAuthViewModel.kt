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
    val rememberOnDevice: Boolean = false,
    val enrollmentPending: Boolean = false,
    val hasSavedSession: Boolean = false,
)

/** Owns password input and the in-memory owner session lifecycle. */
internal class OwnerAuthViewModel(
    val client: ApiClient?,
    private val secureSessionStore: SecureSessionStore,
) : ViewModel() {
    private val api = client?.let(::OwnerAuthApi)
    private val mutableState = MutableStateFlow(
        OwnerAuthState(hasSavedSession = secureSessionStore.hasValidSession()),
    )
    val state = mutableState.asStateFlow()
    val session = client?.session ?: MutableStateFlow<String?>(null).asStateFlow()
    private var expiry: Job? = null
    private var activeSession: StoredOwnerSession? = null

    init {
        client?.let { apiClient ->
            viewModelScope.launch {
                var observedSession: String? = null
                apiClient.session.collect { current ->
                    val previous = observedSession
                    observedSession = current
                    if (previous != null && current == null) {
                        secureSessionStore.clear()
                        mutableState.update { it.copy(hasSavedSession = false) }
                    }
                }
            }
        }
    }

    fun updatePassword(password: String) {
        mutableState.update { it.copy(password = password, message = null) }
    }

    fun setRememberOnDevice(enabled: Boolean) {
        mutableState.update { it.copy(rememberOnDevice = enabled, message = null) }
    }

    fun signIn() {
        val current = mutableState.value
        if (current.busy || current.password.isEmpty()) return
        val auth = api
        if (auth == null || client == null) {
            mutableState.update { it.copy(message = "Server URL is not configured.") }
            return
        }
        mutableState.update { it.copy(busy = true, message = null, enrollmentPending = false) }
        viewModelScope.launch {
            try {
                val session = auth.signIn(current.password)
                val expiresAtMillis = System.currentTimeMillis() + session.expiresIn * 1_000
                secureSessionStore.clear()
                activeSession = StoredOwnerSession(session.token, expiresAtMillis)
                startSession(session.token, expiresAtMillis)
                mutableState.update {
                    it.copy(
                        password = "",
                        enrollmentPending = current.rememberOnDevice,
                        hasSavedSession = false,
                    )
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
                activeSession = null
                secureSessionStore.clear()
                client?.endSession(token)
                mutableState.update { it.copy(busy = false) }
            }
        }
    }

    /** Saves the live server token after Android confirms a biometric or device credential. */
    fun saveSessionAfterDeviceAuthentication() {
        val current = activeSession ?: run {
            cancelEnrollment("Sign in again before enabling device unlock.")
            return
        }
        try {
            secureSessionStore.save(current.token, current.expiresAtMillis)
            mutableState.update {
                it.copy(enrollmentPending = false, hasSavedSession = true, message = null)
            }
        } catch (error: Exception) {
            secureSessionStore.clear()
            android.util.Log.w("NidhiAuth", "Could not save the encrypted session", error)
            mutableState.update {
                it.copy(enrollmentPending = false, hasSavedSession = false, message = "Device unlock could not be enabled. You are still signed in.")
            }
        }
    }

    /** Restores an unexpired token after Android confirms a biometric or device credential. */
    fun restoreSessionAfterDeviceAuthentication() {
        try {
            val saved = secureSessionStore.restore()
            if (saved == null || saved.expiresAtMillis <= System.currentTimeMillis()) {
                secureSessionStore.clear()
                mutableState.update {
                    it.copy(hasSavedSession = false, message = "Saved session expired. Sign in with your owner password.")
                }
                return
            }
            activeSession = saved
            startSession(saved.token, saved.expiresAtMillis)
            mutableState.update { it.copy(password = "", message = null, hasSavedSession = true) }
        } catch (error: Exception) {
            secureSessionStore.clear()
            android.util.Log.w("NidhiAuth", "Could not unlock the encrypted session", error)
            mutableState.update {
                it.copy(hasSavedSession = false, message = "Saved session is unavailable. Sign in with your owner password.")
            }
        }
    }

    fun cancelEnrollment(message: String? = null) {
        mutableState.update { it.copy(enrollmentPending = false, message = message) }
    }

    fun reportDeviceUnlockFailure(message: String) {
        mutableState.update { it.copy(message = message) }
    }

    private fun startSession(token: String, expiresAtMillis: Long) {
        val authClient = client ?: return
        authClient.startSession(token)
        expiry?.cancel()
        expiry = viewModelScope.launch {
            delay((expiresAtMillis - System.currentTimeMillis()).coerceAtLeast(0L))
            authClient.endSession(token)
            secureSessionStore.clear()
            activeSession = null
            mutableState.update { it.copy(hasSavedSession = false) }
        }
    }
}
