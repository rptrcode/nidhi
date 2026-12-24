package com.nidhiwealth.sms

import android.Manifest
import android.content.Context
import android.content.SharedPreferences
import android.content.pm.PackageManager
import android.util.Log
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.flow.callbackFlow
import org.json.JSONObject

/** Private device storage for pending candidates and the owner's capture preference. */
internal class BankSmsInbox(context: Context) {
    private val app = context.applicationContext
    private val settings = app.getSharedPreferences("bank_sms_capture", Context.MODE_PRIVATE)
    private val queue = app.getSharedPreferences("bank_sms_inbox", Context.MODE_PRIVATE)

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
            val value = JSONObject().put("amount", candidate.amountPaise).put("suffix", candidate.suffix)
                .put("bank", candidate.bank ?: previous?.optString("bank"))
                .put("autoPending", previous?.optBoolean("autoPending") ?: (candidate.bank != null))
            if (!queue.edit().putString(candidate.receipt, value.toString()).commit()) {
                Log.w("BankSmsInbox", "Could not persist a captured bank alert")
            }
        }
    }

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
            fields.optBoolean("autoPending"),
        )
    }.sortedBy { it.receipt }

    fun remove(receipt: String) {
        queue.edit().remove(receipt).commit()
    }
}
