package com.nidhiwealth.core

import java.text.SimpleDateFormat
import java.util.Locale

/** Format a server ISO date as the app's standard day/month/year display. */
internal fun formatAccountDate(recordedAt: String): String {
    val date = recordedAt.take(10)
    if (!Regex("[0-9]{4}-[0-9]{2}-[0-9]{2}").matches(date)) return "—"
    return try {
        val parsed = SimpleDateFormat("yyyy-MM-dd", Locale.ROOT).apply { isLenient = false }.parse(date)
            ?: return "—"
        SimpleDateFormat("dd/MM/yy", Locale.ROOT).format(parsed)
    } catch (_: java.text.ParseException) {
        "—"
    }
}
