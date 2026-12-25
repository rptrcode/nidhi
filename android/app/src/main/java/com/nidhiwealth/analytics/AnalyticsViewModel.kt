package com.nidhiwealth.analytics

import android.util.Log
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.nidhiwealth.core.network.ApiHttpException
import java.io.IOException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.json.JSONException

internal data class AnalyticsState(
    val selectedRange: String = "1M",
    val summary: AnalyticsSummary? = null,
    val quotas: List<QuotaProgress> = emptyList(),
    val isLoading: Boolean = false,
    val isSavingQuota: Boolean = false,
    val error: String? = null,
)

/** Coordinates server-calculated Overview analytics and monthly spending quotas. */
internal class AnalyticsViewModel(private val api: AnalyticsApi?) : ViewModel() {
    private val mutableState = MutableStateFlow(AnalyticsState())
    val state = mutableState.asStateFlow()

    fun selectRange(rangeKey: String) {
        if (rangeKey == mutableState.value.selectedRange) return
        mutableState.update { it.copy(selectedRange = rangeKey) }
        refresh()
    }

    fun refresh() {
        val client = api ?: return
        val range = mutableState.value.selectedRange
        mutableState.update { it.copy(isLoading = true, error = null) }
        viewModelScope.launch {
            try {
                val summary = client.summary(range)
                val quotas = client.listQuotas()
                mutableState.update {
                    it.copy(summary = summary, quotas = quotas, isLoading = false, error = null)
                }
            } catch (error: IOException) {
                Log.w(TAG, "Could not load analytics", error)
                mutableState.update { it.copy(isLoading = false, error = "Couldn’t load analytics.") }
            } catch (error: ApiHttpException) {
                Log.w(TAG, "Analytics HTTP ${error.statusCode}")
                mutableState.update { it.copy(isLoading = false, error = "Couldn’t load analytics.") }
            } catch (_: JSONException) {
                mutableState.update { it.copy(isLoading = false, error = "Invalid analytics response.") }
            }
        }
    }

    fun updateQuota(scope: String, limitPaise: Long) {
        val client = api ?: return
        mutableState.update { it.copy(isSavingQuota = true, error = null) }
        viewModelScope.launch {
            try {
                client.updateQuota(scope, limitPaise)
                val refreshed = client.listQuotas()
                mutableState.update { it.copy(quotas = refreshed, isSavingQuota = false, error = null) }
            } catch (_: Exception) {
                mutableState.update { it.copy(isSavingQuota = false, error = "Couldn’t update quota.") }
            }
        }
    }

    private companion object {
        const val TAG = "NidhiAnalytics"
    }
}
