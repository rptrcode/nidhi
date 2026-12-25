package com.nidhiwealth.reminders

import android.content.Context
import android.content.Intent
import android.provider.CalendarContract
import com.nidhiwealth.core.formatRupees
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Locale

/** Builds a prefilled Calendar insert intent for a saved credit-card statement reminder. */
internal fun buildStatementReminderCalendarIntent(reminder: StatementReminderRow): Intent {
    val dueDate = requireNotNull(
        SimpleDateFormat("yyyy-MM-dd", Locale.ROOT).apply { isLenient = false }
            .parse(reminder.dueDate),
    )
    val start = Calendar.getInstance().apply {
        time = dueDate
        set(Calendar.HOUR_OF_DAY, 9)
        set(Calendar.MINUTE, 0)
        set(Calendar.SECOND, 0)
        set(Calendar.MILLISECOND, 0)
    }.timeInMillis
    return Intent(Intent.ACTION_INSERT, CalendarContract.Events.CONTENT_URI)
        .putExtra(
            CalendarContract.Events.TITLE,
            "${reminder.bank} card payment due · ending ${reminder.suffix}",
        )
        .putExtra(
            CalendarContract.Events.DESCRIPTION,
            "Statement total ${formatRupees(reminder.totalAmountPaise)}. " +
                "Minimum due ${formatRupees(reminder.minimumAmountPaise)}.",
        )
        .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, start)
        .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, start + 30 * 60 * 1000L)
}

/** Opens the system Calendar chooser prefilled with the given statement reminder. */
internal fun openStatementReminderInCalendar(context: Context, reminder: StatementReminderRow) {
    val event = buildStatementReminderCalendarIntent(reminder)
    context.startActivity(Intent.createChooser(event, "Add payment reminder to Calendar"))
}

/** Opens the system Calendar chooser prefilled with a recurring bill or renewal due date. */
internal fun openRecurringBillInCalendar(context: Context, bill: RecurringBillRow) {
    val dueDate = requireNotNull(
        SimpleDateFormat("yyyy-MM-dd", Locale.ROOT).apply { isLenient = false }
            .parse(bill.nextDueDate),
    )
    val start = Calendar.getInstance().apply {
        time = dueDate
        set(Calendar.HOUR_OF_DAY, 9)
        set(Calendar.MINUTE, 0)
        set(Calendar.SECOND, 0)
        set(Calendar.MILLISECOND, 0)
    }.timeInMillis
    val event = Intent(Intent.ACTION_INSERT, CalendarContract.Events.CONTENT_URI)
        .putExtra(CalendarContract.Events.TITLE, "${bill.name} due")
        .putExtra(
            CalendarContract.Events.DESCRIPTION,
            "Amount ${formatRupees(bill.amountPaise)} (${bill.cadence.replace("_", " ")}). ${bill.notes}".trim(),
        )
        .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, start)
        .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, start + 30 * 60 * 1000L)
    context.startActivity(Intent.createChooser(event, "Add bill reminder to Calendar"))
}
