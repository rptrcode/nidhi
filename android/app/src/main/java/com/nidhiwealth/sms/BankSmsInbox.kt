package com.nidhiwealth.sms

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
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
        val value = JSONObject().put("amount", candidate.amountPaise).put("suffix", candidate.suffix)
        val knownBank = queue.getString(candidate.receipt, null)?.let { JSONObject(it).optString("bank") }
        value.put("bank", candidate.bank ?: knownBank)
        queue.edit().putString(candidate.receipt, value.toString()).commit()
    }

    fun pending(): List<CapturedBankSms> = queue.all.map { (receipt, value) ->
        val fields = JSONObject(value as String)
        CapturedBankSms(
            receipt, fields.getLong("amount"), fields.getString("suffix"),
            fields.optString("bank").takeIf { it.isNotEmpty() },
        )
    }.sortedBy { it.receipt }

    fun remove(receipt: String) {
        queue.edit().remove(receipt).commit()
    }
}
