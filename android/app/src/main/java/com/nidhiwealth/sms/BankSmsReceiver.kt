package com.nidhiwealth.sms

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.provider.Telephony

/** Capture opt-in bank debit candidates from the platform SMS broadcast. */
class BankSmsReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Telephony.Sms.Intents.SMS_RECEIVED_ACTION) return
        val inbox = BankSmsInbox(context)
        if (!inbox.enabled) return
        val parts = Telephony.Sms.Intents.getMessagesFromIntent(intent)
        val sender = parts.firstOrNull()?.originatingAddress
        val senderAddress = sender?.takeIf { address -> parts.all { it.originatingAddress == address } }
        inbox.capture(parts.joinToString("") { it.messageBody.orEmpty() }, senderAddress)
    }
}
