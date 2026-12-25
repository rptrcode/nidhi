package com.nidhiwealth.sms

import android.Manifest
import android.content.Context
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.util.Log
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.callbackFlow
import org.json.JSONObject

internal fun importedReceiptsAfterAccountDeletion(
    importedReceipts: Set<String>, deletedReceipts: Collection<String>,
): Set<String> = importedReceipts - deletedReceipts.toSet()

internal fun importedReceiptsMissingFromServer(
    scannedReceipts: Set<String>, recordedReceipts: Set<String>,
): Set<String> = scannedReceipts - recordedReceipts

internal fun shouldStageHistoryReceipt(
    receipt: String, queuedReceipts: Set<String>, importedReceipts: Set<String>,
): Boolean = receipt !in queuedReceipts && receipt !in importedReceipts

/** Private device storage for pending candidates and the owner's capture preference. */
internal class BankSmsInbox(context: Context) {
    private val app = context.applicationContext
    private val settings = app.getSharedPreferences("bank_sms_capture", Context.MODE_PRIVATE)
    private val queue = app.getSharedPreferences("bank_sms_inbox", Context.MODE_PRIVATE)

    private val imported = app.getSharedPreferences("bank_sms_imported", Context.MODE_PRIVATE)

    val enabled: Boolean
        get() = settings.getBoolean("enabled", false) &&
            app.checkSelfPermission(Manifest.permission.RECEIVE_SMS) == PackageManager.PERMISSION_GRANTED

    fun setEnabled(enabled: Boolean) {
        settings.edit().putBoolean("enabled", enabled).commit()
    }

    fun capture(message: String, senderAddress: String?) {
        if (!enabled) return
        val candidate = captureBankDebit(message, senderAddress) ?: return
        synchronized(queue) {
            val previous = queue.getString(candidate.receipt, null)?.let(::JSONObject)
            if (imported.contains(candidate.receipt)) return
            val saved = candidate.copy(
                bank = candidate.bank ?: previous?.optString("bank")?.takeIf { it.isNotBlank() },
                autoPending = previous?.optBoolean("autoPending") ?: (
                    candidate.bank != null && candidate.accountType == "bank" && candidate.transactionType == "expense"
                ),
                receivedAtMillis = previous?.receivedAtMillis(),
            )
            val value = saved.toJson()
            if (!queue.edit().putString(candidate.receipt, value.toString()).commit()) {
                Log.w("BankSmsInbox", "Could not persist a captured bank alert")
            }
        }
    }

    /** Add historical candidates directly to review without scheduling them for posting. */
    fun stageHistory(candidates: List<CapturedBankSms>): Int = synchronized(queue) {
        val distinctCandidates = candidates.distinctBy { it.receipt }
        val queuedReceipts = queue.all.keys
        val importedReceipts = imported.all.keys
        val newCandidates = distinctCandidates.filter {
            shouldStageHistoryReceipt(it.receipt, queuedReceipts, importedReceipts)
        }
        val queuedUpdates = distinctCandidates.filter {
            it.receipt in queuedReceipts && it.receipt !in importedReceipts
        }
        if (newCandidates.isEmpty() && queuedUpdates.isEmpty()) return 0

        val editor = queue.edit()
        newCandidates.forEach { editor.putString(it.receipt, it.copy(autoPending = false).toJson().toString()) }
        queuedUpdates.forEach { candidate ->
            val previous = queue.getString(candidate.receipt, null)?.let(::JSONObject) ?: return@forEach
            editor.putString(
                candidate.receipt,
                candidate.copy(
                    autoPending = previous.optBoolean("autoPending", false) &&
                        candidate.accountType == "bank" && candidate.transactionType == "expense",
                    receivedAtMillis = previous.receivedAtMillis() ?: candidate.receivedAtMillis,
                ).toJson().toString(),
            )
        }
        if (!editor.commit()) throw java.io.IOException("Could not persist historical bank alerts")
        newCandidates.size
    }

    private fun CapturedBankSms.toJson(): JSONObject = JSONObject()
        .put("amount", amountPaise)
        .put("suffix", suffix)
        .put("bank", bank)
        .put("accountType", accountType)
        .put("description", description)
        .put("transactionType", transactionType)
        .put("transactionDate", transactionDate)
        .put("autoPending", autoPending)
        .put("receivedAtMillis", receivedAtMillis)

    private fun JSONObject.receivedAtMillis(): Long? = optLong("receivedAtMillis").takeIf { it > 0 }

    fun changes() = callbackFlow {
        val listener = SharedPreferences.OnSharedPreferenceChangeListener { _, _ -> trySend(Unit) }
        queue.registerOnSharedPreferenceChangeListener(listener)
        settings.registerOnSharedPreferenceChangeListener(listener)
        trySend(Unit)
        awaitClose {
            queue.unregisterOnSharedPreferenceChangeListener(listener)
            settings.unregisterOnSharedPreferenceChangeListener(listener)
        }
    }

    fun leaveForReview(receipt: String) {
        synchronized(queue) {
            val value = queue.getString(receipt, null)?.let(::JSONObject) ?: return
            value.put("autoPending", false)
            queue.edit().putString(receipt, value.toString()).commit()
        }
    }

    fun pending(): List<CapturedBankSms> = queue.all.map { (receipt, value) ->
        val fields = JSONObject(value as String)
        CapturedBankSms(
            receipt, fields.getLong("amount"), fields.getString("suffix"),
            fields.optString("bank").takeIf { it.isNotEmpty() },
            fields.optBoolean("autoPending"), fields.receivedAtMillis(),
            fields.optString("accountType", "bank"),
            fields.optString("description", "Bank debit"),
            fields.optString("transactionType", "expense"),
            fields.optString("transactionDate").takeIf { it.isNotBlank() && it != "null" },
        )
    }.sortedWith(compareByDescending<CapturedBankSms> { it.receivedAtMillis }.thenBy { it.receipt })

    fun remove(receipt: String) {
        synchronized(queue) { queue.edit().remove(receipt).commit() }
    }

    fun markPosted(receipt: String) {
        synchronized(queue) {
            // Keep the receipt after the queue item is removed so another scan skips it.
            if (imported.edit().putBoolean(receipt, true).commit()) {
                remove(receipt)
            } else {
                Log.w("BankSmsInbox", "Could not persist the confirmation receipt")
            }
        }
    }

    /** Forget only receipts removed with the deleted account so a later scan can review them again. */
    fun forgetImported(receipts: Collection<String>): Boolean = synchronized(queue) {
        val existingReceipts = imported.all.keys
        val remainingReceipts = importedReceiptsAfterAccountDeletion(existingReceipts, receipts)
        val removedReceipts = existingReceipts - remainingReceipts
        if (removedReceipts.isEmpty()) return true
        val editor = imported.edit()
        removedReceipts.forEach { editor.remove(it) }
        val saved = editor.commit()
        if (!saved) Log.w("BankSmsInbox", "Could not clear deleted-account SMS receipt markers")
        saved
    }

    /** Reconcile old device markers so alerts deleted before this app version can be reviewed again. */
    fun reconcileImportedReceipts(scannedReceipts: Set<String>, recordedReceipts: Set<String>): Boolean =
        forgetImported(importedReceiptsMissingFromServer(scannedReceipts, recordedReceipts))
}
