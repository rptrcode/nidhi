package com.nidhiwealth.analytics

import com.nidhiwealth.core.network.ApiClient
import org.json.JSONObject

internal data class TrendPoint(
    val label: String,
    val startDate: String,
    val endDate: String,
    val incomePaise: Long,
    val spendingPaise: Long,
)

internal data class CategoryBreakdown(
    val categoryId: Long?,
    val categoryName: String,
    val categoryColor: String,
    val amountPaise: Long,
    val transactionCount: Int,
    val sharePct: Int,
)

internal data class AnalyticsSummary(
    val rangeKey: String,
    val startDate: String,
    val endDate: String,
    val incomePaise: Long,
    val spendingPaise: Long,
    val netPaise: Long,
    val trend: List<TrendPoint>,
    val categories: List<CategoryBreakdown>,
)

internal data class QuotaProgress(
    val scope: String,
    val label: String,
    val limitPaise: Long,
    val spentPaise: Long,
    val percentUsed: Int,
    val status: String,
    val warnPct: Int,
    val alertPct: Int,
)

/** Reads server-calculated analytics summaries and manages monthly spending quotas. */
internal class AnalyticsApi(private val client: ApiClient) {
    suspend fun summary(rangeKey: String = "1M"): AnalyticsSummary {
        val body = client.getJson("/api/analytics/summary?range=$rangeKey")
        val trendJson = body.getJSONArray("trend")
        val trend = List(trendJson.length()) { idx ->
            val p = trendJson.getJSONObject(idx)
            TrendPoint(
                label = p.getString("label"),
                startDate = p.getString("start_date"),
                endDate = p.getString("end_date"),
                incomePaise = p.getLong("income_paise"),
                spendingPaise = p.getLong("spending_paise"),
            )
        }
        val catsJson = body.getJSONArray("categories")
        val categories = List(catsJson.length()) { idx ->
            val c = catsJson.getJSONObject(idx)
            CategoryBreakdown(
                categoryId = if (c.isNull("category_id")) null else c.optLong("category_id"),
                categoryName = c.getString("category_name"),
                categoryColor = c.optString("category_color", "#94A3B8"),
                amountPaise = c.getLong("amount_paise"),
                transactionCount = c.getInt("transaction_count"),
                sharePct = c.getInt("share_pct"),
            )
        }
        return AnalyticsSummary(
            rangeKey = body.getString("range_key"),
            startDate = body.getString("start_date"),
            endDate = body.getString("end_date"),
            incomePaise = body.getLong("income_paise"),
            spendingPaise = body.getLong("spending_paise"),
            netPaise = body.getLong("net_paise"),
            trend = trend,
            categories = categories,
        )
    }

    suspend fun listQuotas(): List<QuotaProgress> {
        val array = client.getJsonArray("/api/analytics/quotas")
        return List(array.length()) { idx -> parseQuota(array.getJSONObject(idx)) }
    }

    suspend fun updateQuota(scope: String, limitPaise: Long): QuotaProgress {
        val updated = client.putJson(
            "/api/analytics/quotas/$scope",
            JSONObject().put("limit_paise", limitPaise),
        )
        return parseQuota(updated)
    }

    private fun parseQuota(obj: JSONObject): QuotaProgress = QuotaProgress(
        scope = obj.getString("scope"),
        label = obj.getString("label"),
        limitPaise = obj.getLong("limit_paise"),
        spentPaise = obj.getLong("spent_paise"),
        percentUsed = obj.getInt("percent_used"),
        status = obj.getString("status"),
        warnPct = obj.optInt("warn_pct", 80),
        alertPct = obj.optInt("alert_pct", 100),
    )
}
