package com.nidhiwealth.sms

import android.icu.lang.UCharacter
import java.security.MessageDigest
import java.util.Locale

internal data class CapturedBankSms(
    val receipt: String,
    val amountPaise: Long,
    val suffix: String,
    val bank: String?,
    val autoPending: Boolean = false,
)

private const val amount =
    """(?:Rs\.?|INR|₹)\s*(?<amount>(?:[0-9]{1,3}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?)(?!\w|,|\.[0-9])"""
private const val account = """(?:a/c|acct|account)\s*(?:no\.?\s*)?[x*]+(?<suffix>[0-9]{4})\b"""
private val debitPatterns = listOf(
    Regex("""^$amount\s+debited\s+from\s+(?:your\s+)?$account""", RegexOption.IGNORE_CASE),
    Regex("""^(?:[a-z][a-z .-]*?\s+)?$account\s*[-:]?\s+debited\s+(?:for\s+|by\s+|with\s+)?$amount""",
        RegexOption.IGNORE_CASE),
)
private val whitespace = Regex("""[\p{javaWhitespace}\p{Z}\u0085]+""")
private val debitWord = Regex("""\bdebited\b""", RegexOption.IGNORE_CASE)
private val unsupported = Regex(
    """\b(?:credit card|wallet|atm|withdrawal|reversal|reversed|refund|will be debited|otp|one.time.password)\b""",
    RegexOption.IGNORE_CASE,
)

private val senderHeader = Regex("""(?:[A-Z]{2}-)?([A-Z]{4,6})(?:-[STPG])?""")

private fun bankFromSender(address: String?): String? {
    val header = address?.trim()?.uppercase(Locale.ROOT) ?: return null
    return when (senderHeader.matchEntire(header)?.groupValues?.get(1)) {
        "AXIS", "AXISBK", "AXISBN" -> "AXIS"
        "HDFC", "HDFCBK" -> "HDFC"
        else -> null
    }
}

/** Extract a review candidate on the device without retaining the source message. */
internal fun captureBankDebit(message: String, senderAddress: String?): CapturedBankSms? {
    val normalized = whitespace.replace(message, " ").trim(' ')
    if (normalized.length > 2000 || unsupported.containsMatchIn(normalized) ||
        debitWord.findAll(normalized).count() != 1
    ) return null
    val match = debitPatterns.firstNotNullOfOrNull { it.find(normalized) } ?: return null
    val amountPaise = runCatching {
        match.groups["amount"]!!.value.replace(",", "").toBigDecimal().movePointRight(2).longValueExact()
    }.getOrNull()?.takeIf { it > 0 } ?: return null
    // Match the server's whitespace and Unicode case folding for manual paste replays.
    val digest = MessageDigest.getInstance("SHA-256")
        .digest(UCharacter.foldCase(normalized, true).toByteArray(Charsets.UTF_8))
    val receipt = digest.joinToString("") { "%02x".format(it.toInt() and 0xff) }
    return CapturedBankSms(
        receipt, amountPaise, match.groups["suffix"]!!.value, bankFromSender(senderAddress),
    )
}
