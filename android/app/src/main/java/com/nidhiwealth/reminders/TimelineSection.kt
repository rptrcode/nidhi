package com.nidhiwealth.reminders

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.nidhiwealth.categories.CategoryPill
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.transactions.ExpenseRow
import com.nidhiwealth.ui.components.NidhiCard
import com.nidhiwealth.ui.components.NidhiPrimaryButton
import com.nidhiwealth.ui.theme.LocalNidhiColors
import com.nidhiwealth.ui.theme.tabular
import kotlin.math.abs

@Composable
internal fun TimelinePeriodBar(
    selected: TimelinePeriod,
    onSelect: (TimelinePeriod) -> Unit,
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(16.dp),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(4.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            TimelinePeriod.entries.forEach { period ->
                val isSelected = period == selected
                Box(
                    contentAlignment = Alignment.Center,
                    modifier = Modifier
                        .weight(1f)
                        .clip(RoundedCornerShape(12.dp))
                        .background(if (isSelected) MaterialTheme.colorScheme.primary else Color.Transparent)
                        .clickable(role = Role.Tab) { onSelect(period) }
                        .semantics { this.selected = isSelected }
                        .padding(vertical = 8.dp),
                ) {
                    Text(
                        text = period.label,
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                        color = if (isSelected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
internal fun TimelinePeriodHeader(
    label: String,
    showTodayAction: Boolean,
    onPrevious: () -> Unit,
    onNext: () -> Unit,
    onJumpToday: () -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        StepButton("‹", "Previous period", onPrevious)
        Column(
            modifier = Modifier.weight(1f).padding(horizontal = 8.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            if (showTodayAction) {
                TextButton(onClick = onJumpToday) {
                    Text("Today", style = MaterialTheme.typography.labelSmall)
                }
            }
        }
        StepButton("›", "Next period", onNext)
    }
}

@Composable
private fun StepButton(label: String, contentDesc: String, onClick: () -> Unit) {
    Surface(
        onClick = onClick,
        shape = CircleShape,
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
        modifier = Modifier
            .size(36.dp)
            .semantics { contentDescription = contentDesc },
    ) {
        Box(contentAlignment = Alignment.Center) {
            Text(label, style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.onSurface)
        }
    }
}

@Composable
internal fun PeriodSummaryCard(totals: PeriodTotals) {
    val colors = LocalNidhiColors.current
    val netColor = if (totals.netPaise >= 0L) colors.positive else colors.debit
    val netPrefix = if (totals.netPaise > 0L) "+" else if (totals.netPaise < 0L) "-" else ""
    NidhiCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            SummaryMetric(
                label = "Income",
                value = "+${formatRupees(totals.incomePaise)}",
                color = colors.positive,
                modifier = Modifier.weight(1f),
            )
            SummaryMetric(
                label = "Expenses",
                value = "-${formatRupees(totals.expensePaise)}",
                color = colors.debit,
                modifier = Modifier.weight(1f),
            )
            SummaryMetric(
                label = "Net",
                value = "$netPrefix${formatRupees(abs(totals.netPaise))}",
                color = netColor,
                modifier = Modifier.weight(1f),
            )
        }
    }
}

@Composable
private fun SummaryMetric(label: String, value: String, color: Color, modifier: Modifier = Modifier) {
    Column(modifier = modifier, verticalArrangement = Arrangement.spacedBy(2.dp)) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Text(
            text = value,
            style = MaterialTheme.typography.titleSmall.tabular(),
            fontWeight = FontWeight.Bold,
            color = color,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
internal fun TimelineFilterRow(
    selected: TimelineFilter,
    onSelect: (TimelineFilter) -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        TimelineFilter.entries.forEach { filter ->
            val isSelected = filter == selected
            Surface(
                onClick = { onSelect(filter) },
                shape = RoundedCornerShape(12.dp),
                color = if (isSelected) MaterialTheme.colorScheme.primary.copy(alpha = 0.2f) else Color.Transparent,
                border = BorderStroke(
                    1.dp,
                    if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant,
                ),
            ) {
                Text(
                    text = filter.label,
                    style = MaterialTheme.typography.labelMedium,
                    fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                    color = if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                )
            }
        }
    }
}

@Composable
internal fun MonthBreakdownCard(
    row: MonthBreakdownRow,
    onOpenMonth: () -> Unit,
) {
    val colors = LocalNidhiColors.current
    val netColor = if (row.netPaise >= 0L) colors.positive else colors.debit
    val netPrefix = if (row.netPaise > 0L) "+" else if (row.netPaise < 0L) "-" else ""
    NidhiCard(onClick = onOpenMonth) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(row.label, style = MaterialTheme.typography.titleSmall, fontWeight = FontWeight.SemiBold)
            Text(
                text = "Net $netPrefix${formatRupees(abs(row.netPaise))}",
                style = MaterialTheme.typography.labelMedium.tabular(),
                fontWeight = FontWeight.SemiBold,
                color = netColor,
            )
        }
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text(
                text = "In +${formatRupees(row.incomePaise)}",
                style = MaterialTheme.typography.bodySmall.tabular(),
                color = colors.positive,
            )
            Text(
                text = "Out -${formatRupees(row.expensePaise)}",
                style = MaterialTheme.typography.bodySmall.tabular(),
                color = colors.debit,
            )
            if (row.reminderCount > 0) {
                Text(
                    text = "${row.reminderCount} due",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.secondary,
                )
            }
        }
    }
}

@Composable
internal fun CalendarTransactionCard(tx: ExpenseRow) {
    val colors = LocalNidhiColors.current
    val isIncome = tx.transactionType == "income"
    val badgeBg = if (isIncome) colors.positiveSoft else colors.debitSoft
    val badgeFg = if (isIncome) colors.positive else colors.debit
    val amountText = if (isIncome) "+${tx.amount}" else "-${tx.amount}"

    NidhiCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = tx.description,
                    style = MaterialTheme.typography.titleSmall,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    CategoryPill(name = tx.categoryName, colorHex = tx.categoryColor)
                    Text(
                        text = tx.accountName,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
            Text(
                text = amountText,
                style = MaterialTheme.typography.titleSmall.tabular(),
                fontWeight = FontWeight.SemiBold,
                color = badgeFg,
                modifier = Modifier.padding(start = 12.dp),
            )
        }
    }
}

@Composable
internal fun StatementReminderCard(
    reminder: StatementReminderRow,
    onAddToCalendar: (StatementReminderRow) -> Unit,
) {
    val colors = LocalNidhiColors.current
    NidhiCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                "${reminder.bank} •••• ${reminder.suffix}",
                style = MaterialTheme.typography.titleMedium,
                modifier = Modifier.weight(1f),
            )
            Surface(shape = RoundedCornerShape(10.dp), color = colors.aquaSoft) {
                Text(
                    "Due ${reminder.dueDate}",
                    style = MaterialTheme.typography.labelSmall,
                    color = MaterialTheme.colorScheme.secondary,
                    modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                )
            }
        }
        Text(
            "Total ${formatRupees(reminder.totalAmountPaise)} · minimum ${formatRupees(reminder.minimumAmountPaise)}",
            style = MaterialTheme.typography.bodyMedium.tabular(),
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(4.dp))
        NidhiPrimaryButton(
            text = "Add to Calendar",
            onClick = { onAddToCalendar(reminder) },
            containerColor = colors.positive,
        )
    }
}
