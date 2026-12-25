package com.nidhiwealth.sms

import android.icu.lang.UCharacter
import java.security.MessageDigest
import java.text.SimpleDateFormat
import java.util.GregorianCalendar
import java.util.Locale

internal data class CapturedBankSms(
    val receipt: String,
    val amountPaise: Long,
    val suffix: String,
    val bank: String?,
    val autoPending: Boolean = false,
    val receivedAtMillis: Long? = null,
    val accountType: String = "bank",
    val description: String = "Bank debit",
    val transactionType: String = "expense",
    val transactionDate: String? = null,
)

internal data class StatementSmsCandidate(
    val receipt: String,
    val bank: String,
    val suffix: String,
    val dueDate: String,
    val totalAmountPaise: Long,
    val minimumAmountPaise: Long,
)

internal data class SmsHistoryScanResult(
    val transactions: List<CapturedBankSms>,
    val statements: List<StatementSmsCandidate>,
)

private const val amount =
    """(?:Rs\.?|INR|₹)\s*(?<amount>(?:[0-9]{1,3}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?)(?!\w|,|\.[0-9])"""
private const val account = """(?:a/c|acct|account)\s*(?:no\.?\s*)?[x*]+(?<suffix>[0-9]{4})\b"""
private val debitPatterns = listOf(
    Regex("""^$amount\s+debited\s+from\s+(?:your\s+)?$account""", RegexOption.IGNORE_CASE),
    Regex("""^(?:[a-z][a-z .-]*?\s+)?$account\s*[-:]?\s+debited\s+(?:for\s+|by\s+|with\s+)?$amount""",
        RegexOption.IGNORE_CASE),
)
private val cardPurchasePattern = Regex(
    """^Spent\s+(?:INR|Rs\.?|₹)\s*(?<amount>(?:[0-9]{1,3}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?).*?(?:using\s+(?<bank>Axis|HDFC)\s+Bank\s+Credit\s+Card\s+no\.\s*[x*]+|on\s+your\s+(?<issuer>SBI)\s+Credit\s+Card\s+ending\s+)(?<suffix>[0-9]{4})\b""",
    setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL),
)
private val sbiCardPurchasePattern = Regex(
    """^(?:Rs\.?|INR|₹)\s*(?<amount>(?:[0-9]{1,3}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?)\s+spent\s+on\s+your\s+(?<bank>SBI)\s+Credit\s+Card\s+ending\s+(?<suffix>[0-9]{4})\b""",
    RegexOption.IGNORE_CASE,
)
private val cardMerchantPattern = Regex(
    """\bat\s+(?<merchant>[A-Za-z0-9][A-Za-z0-9 &,'()/-]{1,79}?)(?=\.|\s+(?:Avl|Available|Not you|SMS|Ref|on)\b|$)""",
    RegexOption.IGNORE_CASE,
)
private val debitMerchantPattern = Regex(
    """\bto\s+(?<merchant>[A-Za-z0-9][A-Za-z0-9 &,'()/-]{1,79}?)(?=\s+(?:via|ref(?:erence)?|on)\b|$)""",
    RegexOption.IGNORE_CASE,
)
private val whitespace = Regex("""[\p{javaWhitespace}\p{Z}\u0085]+""")
private val debitWord = Regex("""\bdebited\b""", RegexOption.IGNORE_CASE)
private val unsupported = Regex(
    """\b(?:credit card|wallet|atm|withdrawal|reversal|reversed|refund|will be debited|otp|one.time.password)\b""",
    RegexOption.IGNORE_CASE,
)

private val senderHeader = Regex("""(?:[A-Z]{2}-)?([A-Z]{4,6})(?:-[STPG])?""")
private val statementPattern = Regex(
    """Your statement for (?<bank>Axis|HDFC|SBI)(?: Bank)? Credit Card no\.\s*[x*]+(?<suffix>[0-9]{4}).*?Due on:\s*(?<due>[0-9]{2}-[0-9]{2}-[0-9]{2}).*?Total amt:\s*(?:INR|Rs\.?|₹)\s*(?:Dr\.\s*)?(?<total>[0-9,]+(?:\.[0-9]{1,2})?).*?Min amt due:\s*(?:INR|Rs\.?|₹)\s*(?:Dr\.\s*)?(?<minimum>[0-9,]+(?:\.[0-9]{1,2})?)""",
    setOf(RegexOption.IGNORE_CASE, RegexOption.DOT_MATCHES_ALL),
)
private val incomePattern = Regex(
    """(?:Update!\s*)?(?:INR|Rs\.?|₹)\s*(?<amount>(?:[0-9]{1,3}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?)\s+deposited\s+in\s+(?<bank>HDFC)\s+Bank\s+(?:A/c|Acct|Account)\s*[x*]+(?<suffix>[0-9]{4})\s+on\s+(?<date>[0-9]{2}-[A-Za-z]{3}-[0-9]{2})\s+for\s+""",
    RegexOption.IGNORE_CASE,
)
private val atmWithdrawalPattern = Regex(
    """^$amount\s+withdrawn\s+via\s+ATM\s+from\s+(?:a/c|acct|account)\s*[x*]+(?<suffix>[0-9]{4})\b""",
    RegexOption.IGNORE_CASE,
)
private val rtgsOutgoingPattern = Regex(
    """\bRTGS\s+Money\s+Deposited\s*\\?~\s*(?:INR|Rs\.?|₹)\s*(?<amount>(?:[0-9]{1,3}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?)\s*\\?~\s*To\s+(?<description>.*?)\s*\\?~\s*Txn\s+No:\s*[^~]+\s*\\?~\s*On\s+(?<date>[0-9]{2}-[0-9]{2}-[0-9]{4})""",
    RegexOption.IGNORE_CASE,
)

internal fun receiptFor(normalized: String): String {
    val digest = MessageDigest.getInstance("SHA-256")
        .digest(UCharacter.foldCase(normalized, true).toByteArray(Charsets.UTF_8))
    return digest.joinToString("") { "%02x".format(it.toInt() and 0xff) }
}

private fun bankFromSender(address: String?): String? {
    val header = address?.trim()?.uppercase(Locale.ROOT) ?: return null
    return when (senderHeader.matchEntire(header)?.groupValues?.get(1)) {
        "AXIS", "AXISBK", "AXISBN" -> "AXIS"
        "HDFC", "HDFCBK" -> "HDFC"
        else -> null
    }
}

/** Extract a review candidate on the device without retaining the source message. */
internal fun captureBankDebit(
    message: String,
    senderAddress: String?,
    receiptFactory: (String) -> String = ::receiptFor,
): CapturedBankSms? {
    val normalized = whitespace.replace(message, " ").trim(' ')
    if (normalized.length > 2000) return null
    val rtgsMatch = rtgsOutgoingPattern.find(normalized)
    if (rtgsMatch != null) {
        val rtgsPaise = runCatching {
            rtgsMatch.groups["amount"]!!.value.replace(",", "").toBigDecimal()
                .movePointRight(2).longValueExact()
        }.getOrNull()?.takeIf { it > 0 } ?: return null
        val date = runCatching {
            val parts = rtgsMatch.groups["date"]!!.value.split('-')
            val calendar = GregorianCalendar().apply {
                isLenient = false
                clear()
                set(parts[2].toInt(), parts[1].toInt() - 1, parts[0].toInt())
            }
            SimpleDateFormat("yyyy-MM-dd", Locale.ROOT).format(calendar.time)
        }.getOrNull() ?: return null
        return CapturedBankSms(
            receiptFactory(normalized), rtgsPaise, "", "HDFC",
            description = rtgsMatch.groups["description"]!!.value.trim().take(120),
            transactionDate = date,
        )
    }
    val atmMatch = atmWithdrawalPattern.find(normalized)
    if (atmMatch != null) {
        val atmPaise = runCatching {
            atmMatch.groups["amount"]!!.value.replace(",", "").toBigDecimal()
                .movePointRight(2).longValueExact()
        }.getOrNull()?.takeIf { it > 0 } ?: return null
        return CapturedBankSms(
            receiptFactory(normalized), atmPaise, atmMatch.groups["suffix"]!!.value,
            bankFromSender(senderAddress), description = "ATM cash withdrawal",
        )
    }
    val incomeMatch = incomePattern.find(normalized)
    if (incomeMatch != null) {
        val incomePaise = runCatching {
            incomeMatch.groups["amount"]!!.value.replace(",", "").toBigDecimal()
                .movePointRight(2).longValueExact()
        }.getOrNull()?.takeIf { it > 0 } ?: return null
        val date = runCatching {
            val parts = incomeMatch.groups["date"]!!.value.split('-')
            val day = parts[0].toInt()
            val month = SimpleDateFormat("MMM", Locale.ENGLISH).parse(parts[1])?.let { parsed ->
                GregorianCalendar().apply { time = parsed }.get(GregorianCalendar.MONTH)
            } ?: return null
            val year = 2000 + parts[2].toInt()
            val calendar = GregorianCalendar().apply {
                isLenient = false
                clear()
                set(year, month, day)
            }
            SimpleDateFormat("yyyy-MM-dd", Locale.ROOT).format(calendar.time)
        }.getOrNull() ?: return null
        val tail = normalized.substring(incomeMatch.range.last + 1)
        val salary = Regex("""\bSalary\b.*?(?=\s+-[A-Za-z][^-]*-CHAS|\.Avl bal\b|$)""", RegexOption.IGNORE_CASE)
            .find(tail)?.value?.trim() ?: "Bank income"
        return CapturedBankSms(
            receiptFactory(normalized), incomePaise, incomeMatch.groups["suffix"]!!.value,
            incomeMatch.groups["bank"]!!.value.uppercase(Locale.ROOT),
            description = salary.take(120), transactionType = "income", transactionDate = date,
        )
    }
    val cardMatch = cardPurchasePattern.find(normalized) ?: sbiCardPurchasePattern.find(normalized)
    if (cardMatch != null && !Regex("\\b(?:refund|reversal|reversed|otp)\\b", RegexOption.IGNORE_CASE).containsMatchIn(normalized)) {
        val cardAmountPaise = runCatching {
            cardMatch.groups["amount"]!!.value.replace(",", "").toBigDecimal().movePointRight(2).longValueExact()
        }.getOrNull()?.takeIf { it > 0 } ?: return null
        return CapturedBankSms(
            receiptFactory(normalized),
            cardAmountPaise,
            cardMatch.groups["suffix"]!!.value,
            (cardMatch.groups["bank"]?.value ?: cardMatch.groups["issuer"]!!.value).uppercase(Locale.ROOT),
            accountType = "credit_card",
            description = cardMerchantPattern.find(normalized.substring(cardMatch.range.last + 1))
                ?.groups?.get("merchant")?.value?.trim() ?: "Card purchase",
        )
    }
    if (unsupported.containsMatchIn(normalized) ||
        debitWord.findAll(normalized).count() != 1
    ) return null
    val match = debitPatterns.firstNotNullOfOrNull { it.find(normalized) } ?: return null
    val amountPaise = runCatching {
        match.groups["amount"]!!.value.replace(",", "").toBigDecimal().movePointRight(2).longValueExact()
    }.getOrNull()?.takeIf { it > 0 } ?: return null
    // Match the server's whitespace and Unicode case folding for manual paste replays.
    return CapturedBankSms(
        receiptFactory(normalized), amountPaise, match.groups["suffix"]!!.value, bankFromSender(senderAddress),
        description = debitMerchantPattern.find(normalized)?.groups?.get("merchant")?.value?.trim() ?: "Bank debit",
    )
}

/** Extract supported statement due details from one inbox message. */
internal fun captureStatementReminder(
    message: String,
    receiptFactory: (String) -> String = ::receiptFor,
): StatementSmsCandidate? {
    val normalized = whitespace.replace(message, " ").trim(' ')
    if (normalized.length > 2000) return null
    val match = statementPattern.find(normalized) ?: return null
    fun paise(group: String): Long? = runCatching {
        match.groups[group]!!.value.replace(",", "").toBigDecimal().movePointRight(2).longValueExact()
    }.getOrNull()
    val total = paise("total")?.takeIf { it > 0 } ?: return null
    val minimum = paise("minimum")?.takeIf { it >= 0 && it <= total } ?: return null
    val parts = match.groups["due"]!!.value.split('-')
    val day = parts[0].toIntOrNull() ?: return null
    val month = parts[1].toIntOrNull() ?: return null
    val year = 2000 + (parts[2].toIntOrNull() ?: return null)
    val dueDate = runCatching {
        val calendar = GregorianCalendar().apply {
            isLenient = false
            clear()
            set(year, month - 1, day)
        }
        SimpleDateFormat("yyyy-MM-dd", Locale.ROOT).format(calendar.time)
    }.getOrNull() ?: return null
    return StatementSmsCandidate(
        receiptFactory(normalized), match.groups["bank"]!!.value.uppercase(Locale.ROOT),
        match.groups["suffix"]!!.value, dueDate, total, minimum,
    )
}
