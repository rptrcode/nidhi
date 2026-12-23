package com.nidhiwealth.core

import java.math.BigDecimal
import java.text.NumberFormat
import java.util.Locale

private val rupeeAmount = Regex("[0-9]+(\\.[0-9]{1,2})?")

/** Convert a form value to exact paise without rounding or floating point. */
internal fun parseRupees(value: String): Long? {
    val amount = value.trim()
    if (!rupeeAmount.matches(amount)) return null
    return try {
        amount.toBigDecimal().movePointRight(2).longValueExact()
    } catch (_: ArithmeticException) {
        null
    }
}

/** Format an exact INR balance for presentation. */
internal fun formatRupees(paise: Long): String =
    NumberFormat.getCurrencyInstance(Locale.forLanguageTag("en-IN"))
        .format(BigDecimal.valueOf(paise, 2))
