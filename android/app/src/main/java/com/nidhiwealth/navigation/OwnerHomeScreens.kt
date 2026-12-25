package com.nidhiwealth.navigation

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.nidhiwealth.R
import com.nidhiwealth.accounts.AccountsState
import com.nidhiwealth.accounts.BankAccountRow
import com.nidhiwealth.analytics.AnalyticsState
import com.nidhiwealth.analytics.CashflowSummaryCard
import com.nidhiwealth.analytics.CategoryBreakdownCard
import com.nidhiwealth.analytics.MonthlyQuotasCard
import com.nidhiwealth.categories.CategoryOption
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.reminders.CalendarTransactionCard
import com.nidhiwealth.reminders.FinanceCalendarCard
import com.nidhiwealth.reminders.MarkBillPaidDialog
import com.nidhiwealth.reminders.MonthBreakdownCard
import com.nidhiwealth.reminders.PeriodSummaryCard
import com.nidhiwealth.reminders.RecurringBillCard
import com.nidhiwealth.reminders.RecurringBillForm
import com.nidhiwealth.reminders.RecurringBillFormDialog
import com.nidhiwealth.reminders.RecurringBillRow
import com.nidhiwealth.reminders.RecurringBillsState
import com.nidhiwealth.reminders.StatementReminderCard
import com.nidhiwealth.reminders.StatementReminderRow
import com.nidhiwealth.reminders.StatementRemindersState
import com.nidhiwealth.reminders.TimelineFilter
import com.nidhiwealth.reminders.TimelineFilterRow
import com.nidhiwealth.reminders.TimelinePeriod
import com.nidhiwealth.reminders.TimelinePeriodBar
import com.nidhiwealth.reminders.TimelinePeriodHeader
import com.nidhiwealth.reminders.TimelineRange
import com.nidhiwealth.reminders.WeekStripCard
import com.nidhiwealth.reminders.buildCalendarMonth
import com.nidhiwealth.reminders.buildDaySummariesInRange
import com.nidhiwealth.reminders.buildMonthBreakdowns
import com.nidhiwealth.reminders.filterTimelineEvents
import com.nidhiwealth.reminders.formatCalendarDayHeader
import com.nidhiwealth.reminders.resolvePeriodRange
import com.nidhiwealth.reminders.shiftPeriodAnchor
import com.nidhiwealth.reminders.summarizePeriod
import com.nidhiwealth.sms.BankSmsCaptureState
import com.nidhiwealth.transactions.ExpenseRow
import java.time.LocalDate
import java.time.YearMonth
import com.nidhiwealth.ui.components.AccountRowCard
import com.nidhiwealth.ui.components.NidhiCard
import com.nidhiwealth.ui.components.NidhiPrimaryButton
import com.nidhiwealth.ui.components.NidhiScreenHeader
import com.nidhiwealth.ui.components.NidhiSectionHeader
import com.nidhiwealth.ui.components.QuickActionTile
import com.nidhiwealth.ui.components.VisualCreditCard
import com.nidhiwealth.ui.theme.LocalNidhiColors
import com.nidhiwealth.ui.theme.tabular

@Composable
internal fun OverviewScreen(
    accounts: AccountsState,
    analytics: AnalyticsState,
    onSelectAnalyticsRange: (String) -> Unit,
    onUpdateQuota: (scope: String, limitPaise: Long) -> Unit,
    onOpenAccount: (Long) -> Unit,
    onAddExpense: () -> Unit,
    onPayCard: () -> Unit,
    onBankAlerts: (() -> Unit)?,
    onFinance: () -> Unit,
    onSettings: () -> Unit,
) {
    val colors = LocalNidhiColors.current
    val bankAccounts = accounts.accounts.filter { it.accountType == "bank" }
    val creditCards = accounts.accounts.filter { it.accountType == "credit_card" }
    val totalBankPaise = bankAccounts.sumOf { it.balancePaise }
    val totalCardPaise = creditCards.sumOf { it.balancePaise }

    DestinationPage(
        title = "Overview",
        subtitle = "Your balances at a glance",
        trailing = {
            Surface(
                shape = CircleShape,
                color = colors.cardSurface,
                shadowElevation = 2.dp,
                border = BorderStroke(1.dp, colors.subtleBorder),
            ) {
                IconButton(onClick = onSettings, modifier = Modifier.size(42.dp)) {
                    Icon(
                        painterResource(R.drawable.ic_settings),
                        contentDescription = "Settings",
                        tint = MaterialTheme.colorScheme.onSurface,
                        modifier = Modifier.size(20.dp),
                    )
                }
            }
        },
    ) {
        item {
            OverviewHeroCard(
                totalBankBalance = formatRupees(totalBankPaise),
                totalCardOutstanding = formatRupees(totalCardPaise),
                bankCount = bankAccounts.size,
                cardCount = creditCards.size,
                isLoading = accounts.isLoading && !accounts.hasLoaded,
            )
        }

        item {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                QuickActionTile(
                    label = "Expense",
                    iconRes = R.drawable.ic_expense,
                    onClick = onAddExpense,
                    iconBackground = colors.debitSoft,
                    iconTint = colors.debit,
                    modifier = Modifier.weight(1f),
                )
                QuickActionTile(
                    label = "Pay Card",
                    iconRes = R.drawable.ic_pay_card,
                    onClick = onPayCard,
                    iconBackground = colors.aquaSoft,
                    iconTint = MaterialTheme.colorScheme.secondary,
                    modifier = Modifier.weight(1f),
                )
                if (onBankAlerts != null) {
                    QuickActionTile(
                        label = "Bank SMS",
                        iconRes = R.drawable.ic_sms,
                        onClick = onBankAlerts,
                        iconBackground = colors.positiveSoft,
                        iconTint = colors.positive,
                        modifier = Modifier.weight(1f),
                    )
                }
                QuickActionTile(
                    label = "Finance",
                    iconRes = R.drawable.nav_finance,
                    onClick = onFinance,
                    modifier = Modifier.weight(1f),
                )
            }
        }

        accounts.loadError?.let { error ->
            item {
                Surface(
                    shape = RoundedCornerShape(14.dp),
                    color = colors.debitSoft,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text(
                        text = error,
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.debit,
                        modifier = Modifier.padding(14.dp),
                    )
                }
            }
        }

        item {
            CashflowSummaryCard(
                state = analytics,
                onSelectRange = onSelectAnalyticsRange,
            )
        }
        analytics.summary?.categories?.takeIf { it.isNotEmpty() }?.let { cats ->
            item {
                CategoryBreakdownCard(categories = cats)
            }
        }
        if (analytics.quotas.isNotEmpty()) {
            item {
                MonthlyQuotasCard(
                    quotas = analytics.quotas,
                    isSaving = analytics.isSavingQuota,
                    onUpdateQuota = onUpdateQuota,
                )
            }
        }

        item {
            NidhiSectionHeader("Bank accounts", actionLabel = "Manage", onAction = onFinance)
        }
        if (bankAccounts.isNotEmpty()) {
            items(bankAccounts, key = { it.id }) { account ->
                AccountRowCard(
                    name = account.name,
                    subtitle = "Bank account",
                    balance = account.balance,
                    iconRes = R.drawable.ic_bank,
                    onClick = { onOpenAccount(account.id) },
                )
            }
        } else if (accounts.hasLoaded) {
            item {
                NidhiCard {
                    Text(
                        "No bank accounts added yet.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }

        item {
            NidhiSectionHeader("Credit cards", actionLabel = "Manage", onAction = onFinance)
        }
        if (creditCards.isNotEmpty()) {
            items(creditCards, key = { it.id }) { card ->
                VisualCreditCard(
                    name = card.name,
                    outstanding = card.balance,
                    creditLimit = card.creditLimit,
                    outstandingPaise = card.balancePaise,
                    creditLimitPaise = card.creditLimitPaise,
                    dueDay = card.dueDay,
                    onClick = { onOpenAccount(card.id) },
                )
            }
        } else if (accounts.hasLoaded) {
            item {
                NidhiCard {
                    Text(
                        "No credit cards added yet.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun OverviewHeroCard(
    totalBankBalance: String,
    totalCardOutstanding: String,
    bankCount: Int,
    cardCount: Int,
    isLoading: Boolean,
) {
    val colors = LocalNidhiColors.current
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(22.dp))
            .background(Brush.linearGradient(listOf(colors.cardGradientStart, colors.cardGradientEnd)))
            .padding(20.dp),
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = "Total Bank Balance",
                    style = MaterialTheme.typography.labelMedium,
                    color = Color.White.copy(alpha = 0.80f),
                )
                Text(
                    text = if (isLoading) "Loading…" else totalBankBalance,
                    style = MaterialTheme.typography.headlineLarge.tabular(),
                    color = Color.White,
                    fontWeight = FontWeight.Bold,
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                HeroStatPill(
                    label = "Banks ($bankCount)",
                    value = if (isLoading) "—" else totalBankBalance,
                    modifier = Modifier.weight(1f),
                )
                HeroStatPill(
                    label = "Card Due ($cardCount)",
                    value = if (isLoading) "—" else totalCardOutstanding,
                    modifier = Modifier.weight(1f),
                )
            }
        }
    }
}

@Composable
private fun HeroStatPill(label: String, value: String, modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(14.dp),
        color = Color.White.copy(alpha = 0.14f),
    ) {
        Column(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
            verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
            Text(label, style = MaterialTheme.typography.labelSmall, color = Color.White.copy(alpha = 0.78f))
            Text(value, style = MaterialTheme.typography.titleSmall.tabular(), color = Color.White, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
internal fun FinanceScreen(
    pendingAlerts: String,
    onAccounts: () -> Unit,
    onCards: () -> Unit,
    onExpenses: () -> Unit,
    onIncome: () -> Unit,
    onPayCard: () -> Unit,
    onBankAlerts: (() -> Unit)?,
) {
    val colors = LocalNidhiColors.current
    val alertCountBadge = pendingAlerts.trim().takeIf { it.isNotEmpty() && !it.startsWith("0 ") }?.substringBefore(" ")
    DestinationPage(
        title = "Finance",
        subtitle = "Accounts, cards, ledger & bank alerts",
    ) {
        item {
            NidhiSectionHeader("Operations")
        }
        item {
            Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    QuickActionTile(
                        label = "Bank\naccounts",
                        iconRes = R.drawable.ic_bank,
                        onClick = onAccounts,
                        modifier = Modifier.weight(1f),
                    )
                    QuickActionTile(
                        label = "Credit\ncards",
                        iconRes = R.drawable.ic_card,
                        onClick = onCards,
                        iconBackground = colors.aquaSoft,
                        iconTint = MaterialTheme.colorScheme.secondary,
                        modifier = Modifier.weight(1f),
                    )
                    QuickActionTile(
                        label = "Expenses\n& ledger",
                        iconRes = R.drawable.ic_expense,
                        onClick = onExpenses,
                        iconBackground = colors.debitSoft,
                        iconTint = colors.debit,
                        modifier = Modifier.weight(1f),
                    )
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    QuickActionTile(
                        label = "Record\nincome",
                        iconRes = R.drawable.ic_income,
                        onClick = onIncome,
                        iconBackground = colors.positiveSoft,
                        iconTint = colors.positive,
                        modifier = Modifier.weight(1f),
                    )
                    QuickActionTile(
                        label = "Pay\ncard",
                        iconRes = R.drawable.ic_pay_card,
                        onClick = onPayCard,
                        iconBackground = colors.aquaSoft,
                        iconTint = MaterialTheme.colorScheme.secondary,
                        modifier = Modifier.weight(1f),
                    )
                    if (onBankAlerts != null) {
                        QuickActionTile(
                            label = "Bank\nalerts",
                            iconRes = R.drawable.ic_sms,
                            badge = alertCountBadge,
                            onClick = onBankAlerts,
                            iconBackground = colors.positiveSoft,
                            iconTint = colors.positive,
                            modifier = Modifier.weight(1f),
                        )
                    } else {
                        Spacer(Modifier.weight(1f))
                    }
                }
            }
        }
        if (onBankAlerts != null && pendingAlerts.isNotBlank()) {
            item {
                NidhiCard(onClick = onBankAlerts) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween,
                    ) {
                        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text("Bank SMS inbox", style = MaterialTheme.typography.titleSmall)
                            Text(
                                pendingAlerts,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        Icon(
                            painterResource(R.drawable.ic_chevron_right),
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
        }
    }
}

@Composable
internal fun TimelineScreen(
    state: StatementRemindersState,
    billsState: RecurringBillsState,
    accounts: List<BankAccountRow>,
    categories: List<CategoryOption>,
    transactions: List<ExpenseRow>,
    transactionsLoading: Boolean,
    onRefresh: () -> Unit,
    onSaveBill: (RecurringBillForm) -> Unit,
    onMarkBillPaid: (billId: Long, accountId: Long, amountPaise: Long?) -> Unit,
    onSnoozeBill: (billId: Long, snoozeUntilIso: String) -> Unit,
    onDeleteBill: (Long) -> Unit,
    onAddBillToCalendar: (RecurringBillRow) -> Unit,
    onAddToCalendar: (StatementReminderRow) -> Unit,
) {
    val today = remember { LocalDate.now() }
    var periodName by rememberSaveable { mutableStateOf(TimelinePeriod.Month.name) }
    var filterName by rememberSaveable { mutableStateOf(TimelineFilter.All.name) }
    var anchorDateText by rememberSaveable { mutableStateOf(today.toString()) }
    var selectedDateText by rememberSaveable { mutableStateOf(today.toString()) }
    var filterMonthBySelectedDay by rememberSaveable { mutableStateOf(true) }
    var showBillForm by remember { mutableStateOf(false) }
    var editingBill by remember { mutableStateOf<RecurringBillRow?>(null) }
    var payingBill by remember { mutableStateOf<RecurringBillRow?>(null) }

    val period = TimelinePeriod.valueOf(periodName)
    val filter = TimelineFilter.valueOf(filterName)
    val anchorDate = LocalDate.parse(anchorDateText)
    val selectedDate = LocalDate.parse(selectedDateText)
    val range = remember(period, anchorDate) { resolvePeriodRange(period, anchorDate) }
    val totals = remember(range, transactions, state.rows) {
        summarizePeriod(range, transactions, state.rows)
    }
    val eventRange = if (period == TimelinePeriod.Month && filterMonthBySelectedDay) {
        TimelineRange(selectedDate, selectedDate, formatCalendarDayHeader(selectedDate))
    } else {
        range
    }
    val visibleEvents = remember(eventRange, transactions, state.rows, filter) {
        filterTimelineEvents(eventRange, transactions, state.rows, filter)
    }
    val monthBreakdowns = remember(period, range, transactions, state.rows) {
        when (period) {
            TimelinePeriod.Quarter -> buildMonthBreakdowns(range, transactions, state.rows, includeEmptyMonths = true)
            TimelinePeriod.Year -> buildMonthBreakdowns(range, transactions, state.rows, includeEmptyMonths = false)
            else -> emptyList()
        }
    }

    val jumpToMonth = { month: YearMonth ->
        periodName = TimelinePeriod.Month.name
        val target = if (YearMonth.from(today) == month) today else month.atDay(1)
        anchorDateText = target.toString()
        selectedDateText = target.toString()
        filterMonthBySelectedDay = true
    }

    DestinationPage(
        title = "Timeline",
        subtitle = "Cashflow, calendar & bill reminders",
        trailing = {
            TextButton(onClick = onRefresh) {
                Text("Refresh", style = MaterialTheme.typography.labelLarge)
            }
        },
    ) {
        item {
            TimelinePeriodBar(
                selected = period,
                onSelect = { next ->
                    periodName = next.name
                    if (next == TimelinePeriod.Month) filterMonthBySelectedDay = true
                },
            )
        }
        item {
            TimelinePeriodHeader(
                label = range.label,
                showTodayAction = !range.contains(today),
                onPrevious = {
                    val next = shiftPeriodAnchor(period, anchorDate, -1)
                    anchorDateText = next.toString()
                    selectedDateText = if (resolvePeriodRange(period, next).contains(today)) today.toString() else next.toString()
                },
                onNext = {
                    val next = shiftPeriodAnchor(period, anchorDate, 1)
                    anchorDateText = next.toString()
                    selectedDateText = if (resolvePeriodRange(period, next).contains(today)) today.toString() else next.toString()
                },
                onJumpToday = {
                    anchorDateText = today.toString()
                    selectedDateText = today.toString()
                },
            )
        }
        item { PeriodSummaryCard(totals = totals) }

        if (period == TimelinePeriod.Week) {
            item {
                val weekSummaries = remember(range, transactions, state.rows) {
                    buildDaySummariesInRange(range, transactions, state.rows)
                }
                WeekStripCard(
                    range = range,
                    summaries = weekSummaries,
                    selectedDate = null,
                    today = today,
                    onSelectDate = { tapped ->
                        periodName = TimelinePeriod.Day.name
                        anchorDateText = tapped.toString()
                        selectedDateText = tapped.toString()
                    },
                )
            }
        } else if (period == TimelinePeriod.Month) {
            item {
                val monthGrid = remember(anchorDate, transactions, state.rows) {
                    buildCalendarMonth(YearMonth.from(anchorDate), transactions, state.rows)
                }
                FinanceCalendarCard(
                    grid = monthGrid,
                    selectedDate = selectedDate,
                    today = today,
                    onSelectDate = { tapped ->
                        selectedDateText = tapped.toString()
                        filterMonthBySelectedDay = true
                    },
                )
            }
        }

        if (monthBreakdowns.isNotEmpty()) {
            item { NidhiSectionHeader("Monthly breakdown") }
            items(monthBreakdowns, key = { "mb-${it.month}" }) { row ->
                MonthBreakdownCard(row = row, onOpenMonth = { jumpToMonth(row.month) })
            }
        }

        item {
            TimelineFilterRow(selected = filter, onSelect = { filterName = it.name })
        }
        item {
            val headerTitle = if (period == TimelinePeriod.Month && filterMonthBySelectedDay) {
                formatCalendarDayHeader(selectedDate)
            } else {
                range.label
            }
            val countLabel = when (visibleEvents.totalCount) {
                0 -> "No events"
                1 -> "1 event"
                else -> "${visibleEvents.totalCount} events"
            }
            NidhiSectionHeader(
                title = headerTitle,
                actionLabel = if (period == TimelinePeriod.Month) {
                    if (filterMonthBySelectedDay) "Show full month" else "Show day"
                } else {
                    countLabel
                },
                onAction = if (period == TimelinePeriod.Month) {
                    { filterMonthBySelectedDay = !filterMonthBySelectedDay }
                } else {
                    null
                },
            )
        }
        if (state.loading || transactionsLoading) {
            item {
                NidhiCard {
                    Text("Loading timeline…", color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        if (visibleEvents.totalCount == 0 && !state.loading && !transactionsLoading) {
            item {
                NidhiCard {
                    Text(
                        "No matching transactions or reminders in this period.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
        items(visibleEvents.reminders, key = { "tl-rem-${it.id}" }) { reminder ->
            StatementReminderCard(reminder = reminder, onAddToCalendar = onAddToCalendar)
        }
        items(visibleEvents.transactions, key = { "tl-tx-${it.transactionType}-${it.id}" }) { tx ->
            CalendarTransactionCard(tx = tx)
        }
        item {
            NidhiSectionHeader(
                title = "Bills & subscriptions",
                actionLabel = "+ Add bill",
                onAction = {
                    editingBill = null
                    showBillForm = true
                },
            )
        }
        billsState.message?.let { msg ->
            item {
                NidhiCard {
                    Text(msg, style = MaterialTheme.typography.bodySmall, color = LocalNidhiColors.current.positive)
                }
            }
        }
        billsState.error?.let { err ->
            item {
                NidhiCard {
                    Text(err, style = MaterialTheme.typography.bodySmall, color = LocalNidhiColors.current.debit)
                }
            }
        }
        if (billsState.bills.isEmpty() && !billsState.isLoading) {
            item {
                NidhiCard {
                    Text(
                        "No recurring bills or subscriptions added yet. Tap + Add bill to track utilities, OTT, rent, or insurance renewals.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
        items(billsState.bills, key = { "bill-${it.id}" }) { bill ->
            RecurringBillCard(
                bill = bill,
                enabled = !billsState.isSaving,
                onMarkPaid = { payingBill = bill },
                onSnooze = { snoozeDate -> onSnoozeBill(bill.id, snoozeDate) },
                onEdit = {
                    editingBill = bill
                    showBillForm = true
                },
                onAddToCalendar = { onAddBillToCalendar(bill) },
                onDelete = { onDeleteBill(bill.id) },
            )
        }

        item { NidhiSectionHeader("Upcoming card statements") }
        state.message?.let { message ->
            item {
                NidhiCard {
                    Text(message, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        if (!state.loading && state.rows.isEmpty() && state.message == null) {
            item {
                NidhiCard {
                    Text(
                        "No saved card statement reminders.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
        items(state.rows, key = { "upcoming-rem-${it.id}" }) { reminder ->
            StatementReminderCard(reminder = reminder, onAddToCalendar = onAddToCalendar)
        }
    }

    if (showBillForm) {
        RecurringBillFormDialog(
            initial = editingBill,
            accounts = accounts,
            categories = categories,
            onDismiss = { showBillForm = false; editingBill = null },
            onSave = { form ->
                showBillForm = false
                editingBill = null
                onSaveBill(form)
            },
        )
    }
    payingBill?.let { target ->
        MarkBillPaidDialog(
            bill = target,
            accounts = accounts,
            onDismiss = { payingBill = null },
            onConfirm = { accId, paise ->
                payingBill = null
                onMarkBillPaid(target.id, accId, paise)
            },
        )
    }
}

@Composable
internal fun AlertsUnavailableScreen(onBack: () -> Unit) {
    DestinationPage(
        title = "Alerts",
        subtitle = "Bank SMS review & inbox import",
        onBack = onBack,
    ) {
        item {
            NidhiCard {
                Text(
                    "Sign in to review and import bank SMS alerts.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

@Composable
internal fun SettingsScreen(
    capture: BankSmsCaptureState?,
    billNotificationsEnabled: Boolean,
    billNotificationsDenied: Boolean,
    onToggleBillNotifications: () -> Unit,
    onToggleCapture: () -> Unit,
    onConnection: () -> Unit,
    onSignOut: () -> Unit,
    onBack: () -> Unit,
) {
    val colors = LocalNidhiColors.current
    DestinationPage(title = "Settings", onBack = onBack) {
        item {
            NidhiCard {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Box(
                        modifier = Modifier.size(40.dp).background(colors.aquaSoft, RoundedCornerShape(12.dp)),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(
                            painterResource(R.drawable.ic_bank),
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.secondary,
                            modifier = Modifier.size(20.dp),
                        )
                    }
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text("Bill reminder notifications", style = MaterialTheme.typography.titleSmall)
                        Text(
                            "Schedule local notifications for upcoming bills, subscriptions, and card due dates.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Switch(
                        checked = billNotificationsEnabled,
                        modifier = Modifier.semantics { contentDescription = "Bill reminder notifications" },
                        onCheckedChange = { onToggleBillNotifications() },
                        colors = SwitchDefaults.colors(
                            checkedThumbColor = Color.White,
                            checkedTrackColor = MaterialTheme.colorScheme.primary,
                        ),
                    )
                }
                if (billNotificationsDenied) {
                    Text(
                        "Android notification permission is required for bill reminders.",
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.debit,
                    )
                }
            }
        }
        capture?.let { smsCapture ->
            item {
                NidhiCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Box(
                            modifier = Modifier.size(40.dp).background(colors.positiveSoft, RoundedCornerShape(12.dp)),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(
                                painterResource(R.drawable.ic_sms),
                                contentDescription = null,
                                tint = colors.positive,
                                modifier = Modifier.size(20.dp),
                            )
                        }
                        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text("Incoming bank SMS capture", style = MaterialTheme.typography.titleSmall)
                            Text(
                                "Post alerts with a unique confirmed link and queue other alerts for review.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        Switch(
                            checked = smsCapture.enabled,
                            modifier = Modifier.semantics { contentDescription = "Incoming bank SMS capture" },
                            onCheckedChange = { onToggleCapture() },
                            colors = SwitchDefaults.colors(
                                checkedThumbColor = Color.White,
                                checkedTrackColor = colors.positive,
                            ),
                        )
                    }
                    if (smsCapture.permissionDenied) {
                        Text(
                            "Android SMS permission is required for incoming alerts.",
                            style = MaterialTheme.typography.bodySmall,
                            color = colors.debit,
                        )
                    }
                }
            }
        }
        item {
            NidhiCard(onClick = onConnection) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text("Connection status", style = MaterialTheme.typography.titleSmall)
                        Text(
                            "Check the configured FastAPI server",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                    Icon(
                        painterResource(R.drawable.ic_chevron_right),
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
        item {
            NidhiPrimaryButton(
                text = "Sign out",
                onClick = onSignOut,
                containerColor = colors.debit,
            )
        }
    }
}

@Composable
private fun DestinationPage(
    title: String,
    subtitle: String? = null,
    onBack: (() -> Unit)? = null,
    trailing: (@Composable () -> Unit)? = null,
    content: LazyListScope.() -> Unit,
) {
    LazyColumn(
        modifier = Modifier
            .fillMaxSize()
            .statusBarsPadding()
            .padding(horizontal = 20.dp),
        contentPadding = PaddingValues(top = 8.dp, bottom = 20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            NidhiScreenHeader(
                title = title,
                subtitle = subtitle,
                onBack = onBack,
                trailing = trailing,
            )
        }
        content()
    }
}
