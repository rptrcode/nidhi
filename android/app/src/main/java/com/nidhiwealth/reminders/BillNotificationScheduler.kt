package com.nidhiwealth.reminders

import android.Manifest
import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.content.ContextCompat
import com.nidhiwealth.MainActivity
import com.nidhiwealth.R
import com.nidhiwealth.core.formatRupees
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime
import org.json.JSONArray
import org.json.JSONObject

private const val PREFS_NAME = "nidhi_bill_notifications"
private const val KEY_ENABLED = "enabled"
private const val KEY_HOUR = "notification_hour"
private const val KEY_SCHEDULE = "scheduled_items"
private const val CHANNEL_ID = "nidhi_bill_reminders"
private const val EXTRA_ID = "reminder_id"
private const val EXTRA_TITLE = "reminder_title"
private const val EXTRA_BODY = "reminder_body"

internal data class ScheduledReminder(
    val requestCode: Int,
    val title: String,
    val body: String,
    val triggerDateIso: String,
)

/**
 * Pure date planner for bill/statement notifications:
 * - If snoozedUntil is set and >= today, honor snoozedUntil.
 * - Otherwise trigger on (dueDate - remindDaysBefore), clamped to today if already inside the window.
 */
internal fun computeReminderTriggerDate(
    dueDate: LocalDate,
    remindDaysBefore: Int,
    snoozedUntil: LocalDate?,
    today: LocalDate,
): LocalDate {
    if (snoozedUntil != null && !snoozedUntil.isBefore(today)) {
        return snoozedUntil
    }
    val leadDate = dueDate.minusDays(remindDaysBefore.coerceAtLeast(0).toLong())
    return if (leadDate.isBefore(today)) today else leadDate
}

/** Manages opt-in local bill & card-statement notifications using ordinary AlarmManager alarms. */
internal object BillNotificationScheduler {
    fun isEnabled(context: Context): Boolean =
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE).getBoolean(KEY_ENABLED, false)

    fun setEnabled(context: Context, enabled: Boolean) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .putBoolean(KEY_ENABLED, enabled)
            .apply()
        if (!enabled) {
            cancelAllStored(context)
        } else {
            rescheduleFromPrefs(context)
        }
    }

    fun sync(
        context: Context,
        bills: List<RecurringBillRow>,
        statements: List<StatementReminderRow>,
        notificationHour: Int = 9,
        today: LocalDate = LocalDate.now(),
    ) {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val previous = readStored(prefs.getString(KEY_SCHEDULE, null))
        val items = mutableListOf<ScheduledReminder>()

        for (bill in bills) {
            if (!bill.isActive) continue
            val due = runCatching { LocalDate.parse(bill.nextDueDate) }.getOrNull() ?: continue
            val snoozed = bill.snoozedUntil?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
            val trigger = computeReminderTriggerDate(due, bill.remindDaysBefore, snoozed, today)
            items += ScheduledReminder(
                requestCode = (10_000 + bill.id).toInt(),
                title = "${bill.name} due ${bill.nextDueDate}",
                body = "${formatRupees(bill.amountPaise)} · Tap to open Nidhi Wealth",
                triggerDateIso = trigger.toString(),
            )
        }

        for (stmt in statements) {
            val due = runCatching { LocalDate.parse(stmt.dueDate) }.getOrNull() ?: continue
            if (due.isBefore(today)) continue
            val trigger = computeReminderTriggerDate(due, 3, null, today)
            items += ScheduledReminder(
                requestCode = (50_000 + stmt.id).toInt(),
                title = "${stmt.bank} card •••• ${stmt.suffix} due ${stmt.dueDate}",
                body = "Total ${formatRupees(stmt.totalAmountPaise)} · Min ${formatRupees(stmt.minimumAmountPaise)}",
                triggerDateIso = trigger.toString(),
            )
        }

        val activeCodes = items.map { it.requestCode }.toSet()
        previous.filter { it.requestCode !in activeCodes }.forEach { cancelAlarm(context, it.requestCode) }

        val encoded = JSONArray().apply {
            items.forEach { item ->
                put(
                    JSONObject()
                        .put("code", item.requestCode)
                        .put("title", item.title)
                        .put("body", item.body)
                        .put("date", item.triggerDateIso),
                )
            }
        }.toString()

        prefs.edit()
            .putInt(KEY_HOUR, notificationHour.coerceIn(0, 23))
            .putString(KEY_SCHEDULE, encoded)
            .apply()

        if (isEnabled(context)) {
            scheduleItems(context, items, notificationHour.coerceIn(0, 23))
        }
    }

    fun rescheduleFromPrefs(context: Context) {
        if (!isEnabled(context)) return
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val hour = prefs.getInt(KEY_HOUR, 9).coerceIn(0, 23)
        val items = readStored(prefs.getString(KEY_SCHEDULE, null))
        scheduleItems(context, items, hour)
    }

    private fun cancelAllStored(context: Context) {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        readStored(prefs.getString(KEY_SCHEDULE, null)).forEach { cancelAlarm(context, it.requestCode) }
    }

    private fun scheduleItems(context: Context, items: List<ScheduledReminder>, hour: Int) {
        val alarmManager = context.getSystemService(Context.ALARM_SERVICE) as? AlarmManager ?: return
        val zone = ZoneId.systemDefault()
        val nowMillis = System.currentTimeMillis()
        for (item in items) {
            val triggerDate = runCatching { LocalDate.parse(item.triggerDateIso) }.getOrNull() ?: continue
            var triggerAt = ZonedDateTime.of(triggerDate.atTime(hour, 0), zone).toInstant().toEpochMilli()
            if (triggerAt <= nowMillis) {
                // If today's notification hour already passed, schedule for tomorrow at the configured hour.
                triggerAt = ZonedDateTime.of(triggerDate.plusDays(1).atTime(hour, 0), zone).toInstant().toEpochMilli()
            }
            val pending = buildPendingIntent(context, item.requestCode, item.title, item.body)
            alarmManager.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, triggerAt, pending)
        }
    }

    private fun cancelAlarm(context: Context, requestCode: Int) {
        val alarmManager = context.getSystemService(Context.ALARM_SERVICE) as? AlarmManager ?: return
        val pending = buildPendingIntent(context, requestCode, "", "")
        alarmManager.cancel(pending)
        pending.cancel()
    }

    private fun buildPendingIntent(
        context: Context,
        requestCode: Int,
        title: String,
        body: String,
    ): PendingIntent {
        val intent = Intent(context, BillNotificationReceiver::class.java)
            .putExtra(EXTRA_ID, requestCode)
            .putExtra(EXTRA_TITLE, title)
            .putExtra(EXTRA_BODY, body)
        return PendingIntent.getBroadcast(
            context,
            requestCode,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
    }

    private fun readStored(raw: String?): List<ScheduledReminder> {
        if (raw.isNullOrBlank()) return emptyList()
        return runCatching {
            val array = JSONArray(raw)
            List(array.length()) { idx ->
                val obj = array.getJSONObject(idx)
                ScheduledReminder(
                    requestCode = obj.getInt("code"),
                    title = obj.getString("title"),
                    body = obj.getString("body"),
                    triggerDateIso = obj.getString("date"),
                )
            }
        }.getOrDefault(emptyList())
    }
}

/** Posts an ordinary local notification when a scheduled bill or card reminder fires. */
internal class BillNotificationReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (!BillNotificationScheduler.isEnabled(context)) return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(context, Manifest.permission.POST_NOTIFICATIONS) !=
            PackageManager.PERMISSION_GRANTED
        ) {
            return
        }
        val id = intent.getIntExtra(EXTRA_ID, 0)
        val title = intent.getStringExtra(EXTRA_TITLE)?.takeIf { it.isNotBlank() } ?: return
        val body = intent.getStringExtra(EXTRA_BODY).orEmpty()

        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager ?: return
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Bill & renewal reminders",
                NotificationManager.IMPORTANCE_DEFAULT,
            ).apply {
                description = "Upcoming bills, subscriptions, and card statement due dates"
            }
            manager.createNotificationChannel(channel)
        }

        val launchIntent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val contentIntent = PendingIntent.getActivity(
            context,
            id,
            launchIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val notification = NotificationCompat.Builder(context, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_bank)
            .setContentTitle(title)
            .setContentText(body)
            .setAutoCancel(true)
            .setContentIntent(contentIntent)
            .build()
        manager.notify(id, notification)
    }
}

/** Reschedules persisted bill notifications cleanly after device reboot. */
internal class BillReminderBootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED) {
            BillNotificationScheduler.rescheduleFromPrefs(context)
        }
    }
}
