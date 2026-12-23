package com.nidhiwealth.connection

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import org.json.JSONException

internal enum class ConnectionState(val message: String, val canRetry: Boolean) {
    Checking("Checking the connection…", false),
    Connected("Connected to FastAPI", true),
    Unavailable("Couldn’t connect to FastAPI", true),
    Unconfigured("Server URL is not configured", false),
}

/** Runs the health check and exposes the latest connection state. */
internal class ConnectionViewModel(private val api: HealthApi?) : ViewModel() {
    private val mutableState = MutableStateFlow(ConnectionState.Unconfigured)
    val state = mutableState.asStateFlow()

    init {
        checkConnection()
    }

    fun checkConnection() {
        val healthApi = api ?: return
        if (mutableState.value == ConnectionState.Checking) return
        mutableState.value = ConnectionState.Checking
        viewModelScope.launch {
            val healthy = try {
                healthApi.isHealthy()
            } catch (error: IOException) {
                Log.w(TAG, "FastAPI health request failed", error)
                false
            } catch (error: JSONException) {
                Log.w(TAG, "FastAPI health response was invalid JSON")
                false
            }
            if (healthy) Log.i(TAG, "FastAPI health check passed")
            mutableState.value = if (healthy) ConnectionState.Connected else ConnectionState.Unavailable
        }
    }

    private companion object {
        const val TAG = "NidhiConnection"
    }
}
