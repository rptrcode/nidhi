package com.nidhiwealth.analytics

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.nidhiwealth.categories.parseHexColor
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.core.parseRupees
import com.nidhiwealth.ui.components.NidhiCard
import com.nidhiwealth.ui.theme.LocalNidhiColors
import com.nidhiwealth.ui.theme.tabular
import java.math.BigDecimal

private val RANGES = listOf("1W", "1M", "3M", "6M")

/** Overview card showing server-calculated Income vs. Spending, timeframe chips, and aqua area chart. */
@Composable
internal fun CashflowSummaryCard(
    state: AnalyticsState,
    onSelectRange: (String) -> Unit,
) {
    val colors = LocalNidhiColors.current
    val summary = state.summary
    NidhiCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("Cashflow", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                RANGES.forEach { key ->
                    val selected = state.selectedRange == key
                    Surface(
                        shape = RoundedCornerShape(8.dp),
                        color = if (selected) MaterialTheme.colorScheme.primary else colors.aquaSoft,
                        modifier = Modifier
                            .clip(RoundedCornerShape(8.dp))
                            .clickable(enabled = !state.isLoading) { onSelectRange(key) },
                    ) {
                        Text(
                            text = key,
                            style = MaterialTheme.typography.labelSmall,
                            fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                            color = if (selected) Color.White else MaterialTheme.colorScheme.secondary,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                        )
                    }
                }
            }
        }

        if (summary == null && state.isLoading) {
            Text(
                "Loading analytics…",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            return@NidhiCard
        }

        if (summary != null) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                MetricBox(
                    label = "Income",
                    value = "+${formatRupees(summary.incomePaise)}",
                    bg = colors.positiveSoft,
                    fg = colors.positive,
                    modifier = Modifier.weight(1f),
                )
                MetricBox(
                    label = "Spending",
                    value = "-${formatRupees(summary.spendingPaise)}",
                    bg = colors.debitSoft,
                    fg = colors.debit,
                    modifier = Modifier.weight(1f),
                )
            }

            if (summary.trend.isNotEmpty()) {
                SpendingAreaChart(
                    points = summary.trend,
                    lineColor = MaterialTheme.colorScheme.secondary,
                    fillTop = MaterialTheme.colorScheme.secondary.copy(alpha = 0.28f),
                    fillBottom = MaterialTheme.colorScheme.secondary.copy(alpha = 0.02f),
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(110.dp)
                        .padding(top = 6.dp),
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(
                        summary.trend.first().label,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Text(
                        summary.trend[summary.trend.size / 2].label,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Text(
                        summary.trend.last().label,
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@Composable
private fun MetricBox(
    label: String,
    value: String,
    bg: Color,
    fg: Color,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(14.dp),
        color = bg,
    ) {
        Column(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
            verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
            Text(label, style = MaterialTheme.typography.labelSmall, color = fg.copy(alpha = 0.85f))
            Text(
                value,
                style = MaterialTheme.typography.titleSmall.tabular(),
                fontWeight = FontWeight.Bold,
                color = fg,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}

@Composable
private fun SpendingAreaChart(
    points: List<TrendPoint>,
    lineColor: Color,
    fillTop: Color,
    fillBottom: Color,
    modifier: Modifier = Modifier,
) {
    Canvas(modifier = modifier) {
        val maxVal = (points.maxOfOrNull { it.spendingPaise } ?: 0L).coerceAtLeast(1L)
        val count = points.size
        val padTop = 10f
        val padBottom = 8f
        val chartHeight = (size.height - padTop - padBottom).coerceAtLeast(1f)
        val stepX = if (count > 1) size.width / (count - 1) else 0f

        val coords = points.mapIndexed { index, point ->
            val x = if (count > 1) index * stepX else size.width / 2f
            val ratio = point.spendingPaise.toFloat() / maxVal.toFloat()
            val y = padTop + chartHeight * (1f - ratio)
            Offset(x, y)
        }

        if (coords.size >= 2) {
            val linePath = Path().apply {
                moveTo(coords.first().x, coords.first().y)
                for (i in 1 until coords.size) {
                    val prev = coords[i - 1]
                    val curr = coords[i]
                    val midX = (prev.x + curr.x) / 2f
                    cubicTo(midX, prev.y, midX, curr.y, curr.x, curr.y)
                }
            }
            val fillPath = Path().apply {
                addPath(linePath)
                lineTo(coords.last().x, size.height)
                lineTo(coords.first().x, size.height)
                close()
            }
            drawPath(
                path = fillPath,
                brush = Brush.verticalGradient(listOf(fillTop, fillBottom)),
            )
            drawPath(
                path = linePath,
                color = lineColor,
                style = Stroke(width = 5f, cap = StrokeCap.Round),
            )
        }
        coords.forEach { pt ->
            drawCircle(color = lineColor, radius = 5f, center = pt)
        }
    }
}

/** Category spending breakdown bars for the active timeframe. */
@Composable
internal fun CategoryBreakdownCard(categories: List<CategoryBreakdown>) {
    if (categories.isEmpty()) return
    NidhiCard {
        Text("Spending by category", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            categories.take(6).forEach { row ->
                val accent = parseHexColor(row.categoryColor, MaterialTheme.colorScheme.primary)
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            modifier = Modifier.weight(1f),
                        ) {
                            Box(
                                modifier = Modifier
                                    .size(9.dp)
                                    .clip(CircleShape)
                                    .background(accent),
                            )
                            Text(
                                text = row.categoryName,
                                style = MaterialTheme.typography.bodyMedium,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                        Text(
                            text = "${formatRupees(row.amountPaise)} · ${row.sharePct}%",
                            style = MaterialTheme.typography.labelMedium.tabular(),
                            fontWeight = FontWeight.SemiBold,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                    Box(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(6.dp)
                            .clip(RoundedCornerShape(4.dp))
                            .background(accent.copy(alpha = 0.14f)),
                    ) {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth((row.sharePct / 100f).coerceIn(0.04f, 1f))
                                .height(6.dp)
                                .clip(RoundedCornerShape(4.dp))
                                .background(accent),
                        )
                    }
                }
            }
        }
    }
}

/** Monthly spending quotas card with progress bars and tap-to-edit limit dialog. */
@Composable
internal fun MonthlyQuotasCard(
    quotas: List<QuotaProgress>,
    isSaving: Boolean,
    onUpdateQuota: (scope: String, limitPaise: Long) -> Unit,
) {
    if (quotas.isEmpty()) return
    val colors = LocalNidhiColors.current
    var editingQuota by remember { mutableStateOf<QuotaProgress?>(null) }

    NidhiCard {
        Text("Monthly quotas", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            quotas.forEach { quota ->
                val barColor = when (quota.status) {
                    "exceeded" -> colors.debit
                    "warn" -> Color(0xFFF59E0B)
                    "ok" -> colors.positive
                    else -> MaterialTheme.colorScheme.outline
                }
                Surface(
                    shape = RoundedCornerShape(12.dp),
                    color = colors.cardSurface,
                    border = BorderStroke(1.dp, colors.subtleBorder),
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(12.dp))
                        .clickable(enabled = !isSaving) { editingQuota = quota },
                ) {
                    Column(
                        modifier = Modifier.padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(quota.label, style = MaterialTheme.typography.titleSmall)
                            Text(
                                text = if (quota.limitPaise > 0) {
                                    "${formatRupees(quota.spentPaise)} / ${formatRupees(quota.limitPaise)}"
                                } else {
                                    "${formatRupees(quota.spentPaise)} · Tap to set limit"
                                },
                                style = MaterialTheme.typography.labelMedium.tabular(),
                                color = if (quota.limitPaise > 0) barColor else MaterialTheme.colorScheme.primary,
                                fontWeight = FontWeight.SemiBold,
                            )
                        }
                        if (quota.limitPaise > 0) {
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .height(7.dp)
                                    .clip(RoundedCornerShape(4.dp))
                                    .background(barColor.copy(alpha = 0.16f)),
                            ) {
                                Box(
                                    modifier = Modifier
                                        .fillMaxWidth((quota.percentUsed / 100f).coerceIn(0.02f, 1f))
                                        .height(7.dp)
                                        .clip(RoundedCornerShape(4.dp))
                                        .background(barColor),
                                )
                            }
                        }
                    }
                }
            }
        }
    }

    editingQuota?.let { target ->
        EditQuotaDialog(
            quota = target,
            onDismiss = { editingQuota = null },
            onSave = { paise ->
                editingQuota = null
                onUpdateQuota(target.scope, paise)
            },
        )
    }
}

@Composable
private fun EditQuotaDialog(
    quota: QuotaProgress,
    onDismiss: () -> Unit,
    onSave: (Long) -> Unit,
) {
    var input by remember(quota.scope) {
        mutableStateOf(
            if (quota.limitPaise > 0) BigDecimal.valueOf(quota.limitPaise, 2).stripTrailingZeros().toPlainString()
            else "",
        )
    }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("${quota.label} quota") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    "Set a monthly spending limit in ₹ (leave blank or enter 0 to disable).",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                OutlinedTextField(
                    value = input,
                    onValueChange = { input = it },
                    label = { Text("Monthly limit (₹)") },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = {
            Button(
                onClick = {
                    val trimmed = input.trim()
                    val paise = if (trimmed.isEmpty() || trimmed == "0") 0L else (parseRupees(trimmed) ?: return@Button)
                    onSave(paise)
                },
            ) {
                Text("Save")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("Cancel") }
        },
    )
}
