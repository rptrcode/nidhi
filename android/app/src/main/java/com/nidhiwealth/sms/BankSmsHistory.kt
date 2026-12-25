package com.nidhiwealth.sms

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import android.provider.Telephony
import java.io.IOException
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.withContext

internal data class SmsDateRange(val startMillis: Long, val endExclusiveMillis: Long) {
    companion object {
        fun parse(start: String, end: String): SmsDateRange? {
            val startDate = parseDate(start) ?: return null
            val endDate = parseDate(end) ?: return null
            if (endDate.before(startDate)) return null
            endDate.add(Calendar.DATE, 1)
            return SmsDateRange(startDate.timeInMillis, endDate.timeInMillis)
        }

        private fun parseDate(value: String): Calendar? {
            if (!Regex("[0-9]{2}/[0-9]{2}/[0-9]{2}").matches(value)) return null
            val format = SimpleDateFormat("dd/MM/yy", Locale.ROOT).apply { isLenient = false }
            val date = try {
                format.parse(value)
            } catch (_: java.text.ParseException) {
                return null
            } ?: return null
            return format.calendar.apply { time = date }
        }
    }
}

internal fun formatSmsDate(millis: Long): String =
    SimpleDateFormat("dd/MM/yy", Locale.ROOT).format(java.util.Date(millis))

/** Format a pending alert date without its year for the compact alerts table. */
internal fun formatSmsAlertDate(millis: Long): String =
    SimpleDateFormat("dd/MM", Locale.ROOT).format(java.util.Date(millis))

/** Projection row used by the inbox query and its focused unit tests. */
internal data class SmsInboxRow(val address: String?, val body: String?, val receivedAtMillis: Long)

/** Convert provider rows into supported debit candidates while retaining their received dates. */
internal fun parseSmsInboxRows(
    rows: Iterable<SmsInboxRow>,
    receiptFactory: (String) -> String = ::receiptFor,
): List<CapturedBankSms> = buildList {
    for (row in rows) {
        val candidate = captureBankDebit(row.body.orEmpty(), row.address, receiptFactory)
        if (candidate != null) add(candidate.copy(receivedAtMillis = row.receivedAtMillis))
    }
}

/** Separate statement reminders from transaction candidates during historical review. */
internal fun parseSmsHistoryRows(
    rows: Iterable<SmsInboxRow>,
    receiptFactory: (String) -> String = ::receiptFor,
): SmsHistoryScanResult {
    val transactions = mutableListOf<CapturedBankSms>()
    val statements = mutableListOf<StatementSmsCandidate>()
    for (row in rows) {
        val statement = captureStatementReminder(row.body.orEmpty(), receiptFactory)
        if (statement != null) {
            statements += statement
        } else {
            captureBankDebit(row.body.orEmpty(), row.address, receiptFactory)?.let {
                transactions += it.copy(receivedAtMillis = row.receivedAtMillis)
            }
        }
    }
    return SmsHistoryScanResult(transactions, statements.distinctBy { it.receipt })
}

/** Read only the selected inbox window and retain supported bank and card alert fields. */
internal class BankSmsHistory(context: Context) {
    private val app = context.applicationContext

    fun hasPermission(): Boolean =
        app.checkSelfPermission(Manifest.permission.READ_SMS) == PackageManager.PERMISSION_GRANTED

    suspend fun scan(range: SmsDateRange): SmsHistoryScanResult = withContext(Dispatchers.IO) {
        if (!hasPermission()) throw SecurityException("Inbox access was not granted")
        val cursor = app.contentResolver.query(
            Telephony.Sms.Inbox.CONTENT_URI,
            arrayOf(Telephony.Sms.ADDRESS, Telephony.Sms.BODY, Telephony.Sms.DATE),
            "${Telephony.Sms.DATE} >= ? AND ${Telephony.Sms.DATE} < ?",
            arrayOf(range.startMillis.toString(), range.endExclusiveMillis.toString()),
            "${Telephony.Sms.DATE} DESC",
        ) ?: throw IOException("Inbox provider unavailable")
        cursor.use {
            buildList {
                while (it.moveToNext()) {
                    ensureActive()
                    add(SmsInboxRow(it.getString(0), it.getString(1), it.getLong(2)))
                }
            }.let(::parseSmsHistoryRows)
        }
    }
}
