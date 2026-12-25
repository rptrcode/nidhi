package com.nidhiwealth.reminders

import com.nidhiwealth.transactions.ExpenseRow
import java.time.LocalDate
import java.time.YearMonth
import java.time.format.DateTimeFormatter
import java.time.format.DateTimeParseException
import java.util.Locale

internal enum class TimelinePeriod(val label: String) {
    Day("Day"),
    Week("Week"),
    Month("Month"),
    Quarter("Qtr"),
    Year("Year"),
}

internal enum class TimelineFilter(val label: String) {
    All("All"),
    Expenses("Expenses"),
    Income("Income"),
    Reminders("Reminders"),
}

internal data class TimelineRange(
    val start: LocalDate,
    val end: LocalDate,
    val label: String,
) {
    fun contains(date: LocalDate): Boolean = !date.isBefore(start) && !date.isAfter(end)
}

internal data class PeriodTotals(
    val incomePaise: Long = 0L,
    val expensePaise: Long = 0L,
    val transactionCount: Int = 0,
    val reminderCount: Int = 0,
) {
    val netPaise: Long get() = incomePaise - expensePaise
}

internal data class MonthBreakdownRow(
    val month: YearMonth,
    val label: String,
    val incomePaise: Long,
    val expensePaise: Long,
    val transactionCount: Int,
    val reminderCount: Int,
) {
    val netPaise: Long get() = incomePaise - expensePaise
}

internal data class CalendarDaySummary(
    val date: LocalDate,
    val hasExpense: Boolean = false,
    val hasIncome: Boolean = false,
    val hasReminder: Boolean = false,
    val totalCount: Int = 0,
)

internal data class CalendarMonthGrid(
    val month: YearMonth,
    val leadingBlankCells: Int,
    val days: List<LocalDate>,
    val summariesByDate: Map<LocalDate, CalendarDaySummary>,
)

internal data class TimelineEvents(
    val transactions: List<ExpenseRow>,
    val reminders: List<StatementReminderRow>,
) {
    val totalCount: Int get() = transactions.size + reminders.size
}

private val MONTH_TITLE_FORMATTER = DateTimeFormatter.ofPattern("MMMM yyyy", Locale.ENGLISH)
private val SHORT_MONTH_FORMATTER = DateTimeFormatter.ofPattern("MMM yyyy", Locale.ENGLISH)
private val DAY_HEADER_FORMATTER = DateTimeFormatter.ofPattern("EEE, dd MMM yyyy", Locale.ENGLISH)
private val SHORT_DAY_FORMATTER = DateTimeFormatter.ofPattern("dd MMM", Locale.ENGLISH)

internal fun parseIsoDate(raw: String): LocalDate? {
    val trimmed = raw.trim()
    if (trimmed.length < 10) return null
    return try {
        LocalDate.parse(trimmed.substring(0, 10))
    } catch (_: DateTimeParseException) {
        null
    }
}

internal fun formatCalendarDayHeader(date: LocalDate): String = date.format(DAY_HEADER_FORMATTER)

internal fun resolvePeriodRange(period: TimelinePeriod, anchor: LocalDate): TimelineRange = when (period) {
    TimelinePeriod.Day -> TimelineRange(anchor, anchor, anchor.format(DAY_HEADER_FORMATTER))
    TimelinePeriod.Week -> {
        val start = anchor.minusDays((anchor.dayOfWeek.value % 7).toLong())
        val end = start.plusDays(6)
        val label = if (start.year == end.year) {
            "${start.format(SHORT_DAY_FORMATTER)} – ${end.format(SHORT_DAY_FORMATTER)} ${end.year}"
        } else {
            "${start.format(SHORT_DAY_FORMATTER)} ${start.year} – ${end.format(SHORT_DAY_FORMATTER)} ${end.year}"
        }
        TimelineRange(start, end, label)
    }
    TimelinePeriod.Month -> {
        val ym = YearMonth.from(anchor)
        TimelineRange(ym.atDay(1), ym.atEndOfMonth(), ym.format(MONTH_TITLE_FORMATTER))
    }
    TimelinePeriod.Quarter -> {
        val qIndex = (anchor.monthValue - 1) / 3
        val startMonth = qIndex * 3 + 1
        val start = LocalDate.of(anchor.year, startMonth, 1)
        val end = YearMonth.of(anchor.year, startMonth + 2).atEndOfMonth()
        val span = listOf("Jan–Mar", "Apr–Jun", "Jul–Sep", "Oct–Dec")[qIndex]
        TimelineRange(start, end, "Q${qIndex + 1} ${anchor.year} · $span")
    }
    TimelinePeriod.Year -> TimelineRange(
        LocalDate.of(anchor.year, 1, 1),
        LocalDate.of(anchor.year, 12, 31),
        anchor.year.toString(),
    )
}

internal fun shiftPeriodAnchor(period: TimelinePeriod, anchor: LocalDate, delta: Long): LocalDate = when (period) {
    TimelinePeriod.Day -> anchor.plusDays(delta)
    TimelinePeriod.Week -> anchor.plusWeeks(delta)
    TimelinePeriod.Month -> YearMonth.from(anchor).plusMonths(delta).atDay(1)
    TimelinePeriod.Quarter -> {
        val qStartMonth = ((anchor.monthValue - 1) / 3) * 3 + 1
        YearMonth.of(anchor.year, qStartMonth).plusMonths(delta * 3).atDay(1)
    }
    TimelinePeriod.Year -> LocalDate.of(anchor.year + delta.toInt(), 1, 1)
}

internal fun summarizePeriod(
    range: TimelineRange,
    transactions: List<ExpenseRow>,
    reminders: List<StatementReminderRow>,
): PeriodTotals {
    var income = 0L
    var expense = 0L
    var txCount = 0
    for (tx in transactions) {
        val date = parseIsoDate(tx.recordedAt) ?: continue
        if (!range.contains(date)) continue
        txCount++
        if (tx.transactionType == "income") income += tx.amountPaise else expense += tx.amountPaise
    }
    val remCount = reminders.count { parseIsoDate(it.dueDate)?.let(range::contains) == true }
    return PeriodTotals(income, expense, txCount, remCount)
}

internal fun buildDaySummariesInRange(
    range: TimelineRange,
    transactions: List<ExpenseRow>,
    reminders: List<StatementReminderRow>,
): Map<LocalDate, CalendarDaySummary> {
    val summaries = mutableMapOf<LocalDate, CalendarDaySummary>()
    for (tx in transactions) {
        val date = parseIsoDate(tx.recordedAt) ?: continue
        if (!range.contains(date)) continue
        val prev = summaries[date] ?: CalendarDaySummary(date)
        summaries[date] = prev.copy(
            hasIncome = prev.hasIncome || tx.transactionType == "income",
            hasExpense = prev.hasExpense || tx.transactionType != "income",
            totalCount = prev.totalCount + 1,
        )
    }
    for (reminder in reminders) {
        val date = parseIsoDate(reminder.dueDate) ?: continue
        if (!range.contains(date)) continue
        val prev = summaries[date] ?: CalendarDaySummary(date)
        summaries[date] = prev.copy(hasReminder = true, totalCount = prev.totalCount + 1)
    }
    return summaries
}

internal fun buildCalendarMonth(
    month: YearMonth,
    transactions: List<ExpenseRow>,
    reminders: List<StatementReminderRow>,
): CalendarMonthGrid {
    val range = TimelineRange(month.atDay(1), month.atEndOfMonth(), month.format(MONTH_TITLE_FORMATTER))
    return CalendarMonthGrid(
        month = month,
        leadingBlankCells = month.atDay(1).dayOfWeek.value % 7,
        days = (1..month.lengthOfMonth()).map(month::atDay),
        summariesByDate = buildDaySummariesInRange(range, transactions, reminders),
    )
}

internal fun buildMonthBreakdowns(
    range: TimelineRange,
    transactions: List<ExpenseRow>,
    reminders: List<StatementReminderRow>,
    includeEmptyMonths: Boolean,
): List<MonthBreakdownRow> {
    val startMonth = YearMonth.from(range.start)
    val endMonth = YearMonth.from(range.end)
    val rows = mutableListOf<MonthBreakdownRow>()
    var cursor = startMonth
    while (!cursor.isAfter(endMonth)) {
        val monthRange = TimelineRange(cursor.atDay(1), cursor.atEndOfMonth(), cursor.format(SHORT_MONTH_FORMATTER))
        val totals = summarizePeriod(monthRange, transactions, reminders)
        if (includeEmptyMonths || totals.transactionCount > 0 || totals.reminderCount > 0) {
            rows += MonthBreakdownRow(
                month = cursor,
                label = cursor.format(SHORT_MONTH_FORMATTER),
                incomePaise = totals.incomePaise,
                expensePaise = totals.expensePaise,
                transactionCount = totals.transactionCount,
                reminderCount = totals.reminderCount,
            )
        }
        cursor = cursor.plusMonths(1)
    }
    return rows
}

internal fun filterTimelineEvents(
    range: TimelineRange,
    transactions: List<ExpenseRow>,
    reminders: List<StatementReminderRow>,
    filter: TimelineFilter,
): TimelineEvents {
    val inRangeTx = transactions.filter { parseIsoDate(it.recordedAt)?.let(range::contains) == true }
    val inRangeRem = reminders.filter { parseIsoDate(it.dueDate)?.let(range::contains) == true }
    return when (filter) {
        TimelineFilter.All -> TimelineEvents(inRangeTx, inRangeRem)
        TimelineFilter.Expenses -> TimelineEvents(inRangeTx.filter { it.transactionType != "income" }, emptyList())
        TimelineFilter.Income -> TimelineEvents(inRangeTx.filter { it.transactionType == "income" }, emptyList())
        TimelineFilter.Reminders -> TimelineEvents(emptyList(), inRangeRem)
    }
}
