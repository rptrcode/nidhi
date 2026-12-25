package com.nidhiwealth.reminders

import java.time.LocalDate
import org.junit.Assert.assertEquals
import org.junit.Test

class BillNotificationSchedulerTest {
    @Test
    fun schedulesLeadDaysBeforeDueDateWhenFuture() {
        val today = LocalDate.of(2026, 12, 10)
        val due = LocalDate.of(2026, 12, 20)
        assertEquals(
            LocalDate.of(2026, 12, 17),
            computeReminderTriggerDate(due, remindDaysBefore = 3, snoozedUntil = null, today = today),
        )
    }

    @Test
    fun clampsLeadDateToTodayWhenInsideWindowOrOverdue() {
        val today = LocalDate.of(2026, 12, 19)
        val due = LocalDate.of(2026, 12, 20)
        assertEquals(
            today,
            computeReminderTriggerDate(due, remindDaysBefore = 5, snoozedUntil = null, today = today),
        )
    }

    @Test
    fun honorsFutureSnoozeDateOverLeadDate() {
        val today = LocalDate.of(2026, 12, 19)
        val due = LocalDate.of(2026, 12, 20)
        val snooze = LocalDate.of(2026, 12, 26)
        assertEquals(
            snooze,
            computeReminderTriggerDate(due, remindDaysBefore = 3, snoozedUntil = snooze, today = today),
        )
    }

    @Test
    fun ignoresExpiredSnoozeDate() {
        val today = LocalDate.of(2026, 12, 20)
        val due = LocalDate.of(2026, 12, 25)
        val oldSnooze = LocalDate.of(2026, 12, 18)
        assertEquals(
            LocalDate.of(2026, 12, 22),
            computeReminderTriggerDate(due, remindDaysBefore = 3, snoozedUntil = oldSnooze, today = today),
        )
    }
}
