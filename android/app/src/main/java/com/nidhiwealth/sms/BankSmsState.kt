package com.nidhiwealth.sms

import com.nidhiwealth.accounts.BankAccount
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.core.network.ApiHttpException
import org.json.JSONObject

internal data class BankSmsState(
    val message: String = "",
    val review: String? = null,
    val accounts: List<BankAccount> = emptyList(),
    val accountType: String = "bank",
    val transactionType: String = "expense",
    val accountId: Long? = null,
    val busy: Boolean = false,
    val feedback: String? = null,
    val canPreview: Boolean = false,
    val captured: CapturedBankSms? = null,
    val matchedAccountId: Long? = null,
    val suggestedAccountName: String? = null,
    val accountSuffix: String? = null,
    val newAccountName: String? = null,
) {
    val canSave get() = !busy && review != null && accountId != null
    val canLink get() = canSave && captured?.bank != null &&
        captured.accountType == "bank" && captured.transactionType == "expense" &&
        captured.receivedAtMillis == null && captured.suffix.length == 4 && accountId != matchedAccountId
}

internal data class PendingBankSms(val candidate: CapturedBankSms, val receivedDate: String)

internal data class PendingBankSmsGroup(
    val key: String,
    val title: String,
    val accountId: Long?,
    val accountName: String?,
    val pending: List<PendingBankSms>,
    val accountType: String,
    val suggestedAccountName: String?,
)

internal data class BankSmsCaptureState(
    val enabled: Boolean = false,
    val pending: List<PendingBankSms> = emptyList(),
    val groups: List<PendingBankSmsGroup> = emptyList(),
    val matching: Boolean = false,
    val permissionDenied: Boolean = false,
) {
    val pendingLabel: String
        get() = when (pending.size) {
            0 -> "Review alerts or paste an SMS"
            1 -> "1 pending alert"
            else -> "${pending.size} pending alerts"
        }
}

internal fun suggestedAccountNameForAlert(bank: String?, suffix: String, accountType: String): String? {
    if (suffix.length != 4) return null
    val issuer = bank?.let { "$it Bank " }.orEmpty()
    val kind = if (accountType == "credit_card") "Credit Card" else "Account"
    return "$issuer$kind $suffix"
}

internal fun reviewLabel(
    amountPaise: Long,
    suffix: String,
    transactionType: String = "expense",
    description: String? = null,
): String =
    "${formatRupees(amountPaise)} · ${description ?: if (transactionType == "income") "Income" else "Account"} ending $suffix"

internal fun parseValidationDetails(error: ApiHttpException): List<String> {
    val details = runCatching { JSONObject(error.responseBody).optJSONArray("detail") }.getOrNull()
        ?: return emptyList()
    return buildList {
        for (index in 0 until details.length()) {
            val item = details.optJSONObject(index) ?: continue
            val location = item.optJSONArray("loc") ?: continue
            val field = (0 until location.length()).mapNotNull { part ->
                location.optString(part).takeIf { it.isNotBlank() && it != "body" }
            }.joinToString(".")
            if (field.isNotBlank()) {
                val message = item.optString("msg", "validation error")
                val type = item.optString("type")
                add("$field: $message${if (type.isBlank()) "" else " ($type)"}")
            }
        }
    }.distinct()
}
