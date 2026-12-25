package com.nidhiwealth.reminders

import com.nidhiwealth.transactions.ExpenseRow
import java.time.LocalDate
import java.time.YearMonth
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class TimelineModelTest {
    private val sampleTransactions = listOf(
        ExpenseRow(1, 10, "Groceries", "HDFC", "₹500.00", 50_000, "expense", "2026-12-25 10:00:00"),
        ExpenseRow(2, 10, "Salary", "HDFC", "₹50,000.00", 5_000_000, "income", "2026-12-24 09:00:00"),
        ExpenseRow(3, 10, "Rent", "HDFC", "₹15,000.00", 1_500_000, "expense", "2026-11-05 12:00:00"),
        ExpenseRow(4, 10, "Bonus", "HDFC", "₹10,000.00", 1_000_000, "income", "2026-06-15 12:00:00"),
    )
    private val sampleReminders = listOf(
        StatementReminderRow(1, "AXIS", "7131", "2026-12-25", 184_245, 15_720),
        StatementReminderRow(2, "HDFC", "9901", "2027-01-15", 425_000, 25_000),
    )

    @Test
    fun parseIsoDateHandlesTimestampsAndInvalidInput() {
        assertEquals(LocalDate.of(2026, 12, 25), parseIsoDate("2026-12-25"))
        assertEquals(LocalDate.of(2026, 12, 25), parseIsoDate("2026-12-25 14:32:01"))
        assertEquals(LocalDate.of(2026, 12, 25), parseIsoDate("2026-12-25T14:32:01Z"))
        assertNull(parseIsoDate("invalid"))
    }

    @Test
    fun resolvePeriodRangeCoversAllFivePeriods() {
        val anchor = LocalDate.of(2026, 12, 25)
        val day = resolvePeriodRange(TimelinePeriod.Day, anchor)
        assertEquals(anchor, day.start)
        assertEquals(anchor, day.end)

        val week = resolvePeriodRange(TimelinePeriod.Week, anchor)
        assertEquals(LocalDate.of(2026, 12, 20), week.start)
        assertEquals(LocalDate.of(2026, 12, 26), week.end)

        val month = resolvePeriodRange(TimelinePeriod.Month, anchor)
        assertEquals(LocalDate.of(2026, 12, 1), month.start)
        assertEquals(LocalDate.of(2026, 12, 31), month.end)

        val quarter = resolvePeriodRange(TimelinePeriod.Quarter, anchor)
        assertEquals(LocalDate.of(2026, 10, 1), quarter.start)
        assertEquals(LocalDate.of(2026, 12, 31), quarter.end)
        assertEquals("Q4 2026 · Oct–Dec", quarter.label)

        val year = resolvePeriodRange(TimelinePeriod.Year, anchor)
        assertEquals(LocalDate.of(2026, 1, 1), year.start)
        assertEquals(LocalDate.of(2026, 12, 31), year.end)
    }

    @Test
    fun summarizePeriodComputesIncomeExpenseAndNetAcrossPeriods() {
        val anchor = LocalDate.of(2026, 12, 25)
        val q4 = summarizePeriod(resolvePeriodRange(TimelinePeriod.Quarter, anchor), sampleTransactions, sampleReminders)
        assertEquals(5_000_000L, q4.incomePaise)
        assertEquals(1_550_000L, q4.expensePaise)
        assertEquals(3_450_000L, q4.netPaise)
        assertEquals(3, q4.transactionCount)
        assertEquals(1, q4.reminderCount)

        val year = summarizePeriod(resolvePeriodRange(TimelinePeriod.Year, anchor), sampleTransactions, sampleReminders)
        assertEquals(6_000_000L, year.incomePaise)
        assertEquals(1_550_000L, year.expensePaise)
        assertEquals(4_450_000L, year.netPaise)
    }

    @Test
    fun buildMonthBreakdownsReturnsQuarterAndActiveYearMonths() {
        val q4Range = resolvePeriodRange(TimelinePeriod.Quarter, LocalDate.of(2026, 12, 25))
        val q4Months = buildMonthBreakdowns(q4Range, sampleTransactions, sampleReminders, includeEmptyMonths = true)
        assertEquals(3, q4Months.size)
        assertEquals(YearMonth.of(2026, 10), q4Months[0].month)
        assertEquals(1_500_000L, q4Months[1].expensePaise)
        assertEquals(5_000_000L, q4Months[2].incomePaise)

        val yearRange = resolvePeriodRange(TimelinePeriod.Year, LocalDate.of(2026, 12, 25))
        val activeYearMonths = buildMonthBreakdowns(yearRange, sampleTransactions, sampleReminders, includeEmptyMonths = false)
        assertEquals(listOf(YearMonth.of(2026, 6), YearMonth.of(2026, 11), YearMonth.of(2026, 12)), activeYearMonths.map { it.month })
    }

    @Test
    fun filterTimelineEventsAndShiftPeriodAnchorWorkCorrectly() {
        val decRange = resolvePeriodRange(TimelinePeriod.Month, LocalDate.of(2026, 12, 25))
        assertEquals(1, filterTimelineEvents(decRange, sampleTransactions, sampleReminders, TimelineFilter.Expenses).transactions.size)
        assertEquals(1, filterTimelineEvents(decRange, sampleTransactions, sampleReminders, TimelineFilter.Income).transactions.size)
        assertEquals(1, filterTimelineEvents(decRange, sampleTransactions, sampleReminders, TimelineFilter.Reminders).reminders.size)

        val prevQ = shiftPeriodAnchor(TimelinePeriod.Quarter, LocalDate.of(2026, 12, 25), -1)
        assertEquals(LocalDate.of(2026, 7, 1), prevQ)
        assertTrue(buildCalendarMonth(YearMonth.of(2028, 2), emptyList(), emptyList()).days.size == 29)
    }
}
