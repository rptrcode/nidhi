package com.nidhiwealth.reminders

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.nidhiwealth.accounts.BankAccountRow
import com.nidhiwealth.categories.CategoryOption
import com.nidhiwealth.categories.CategoryPill
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.core.parseRupees
import com.nidhiwealth.ui.components.NidhiCard
import com.nidhiwealth.ui.theme.LocalNidhiColors
import com.nidhiwealth.ui.theme.tabular
import java.math.BigDecimal
import java.time.LocalDate

private val BILL_TYPES = listOf(
    "utility" to "Utility",
    "subscription" to "Subscription",
    "insurance" to "Insurance",
    "rent" to "Rent",
    "loan_emi" to "Loan EMI",
    "vehicle" to "Vehicle",
    "other" to "Other",
)

private val CADENCES = listOf(
    "monthly" to "Monthly",
    "quarterly" to "Quarterly",
    "half_yearly" to "Half-yearly",
    "yearly" to "Yearly",
    "one_time" to "One-time",
)

/** Displays one recurring bill/subscription with due status, Mark Paid, Edit, Calendar, and Delete. */
@Composable
internal fun RecurringBillCard(
    bill: RecurringBillRow,
    enabled: Boolean,
    onMarkPaid: () -> Unit,
    onSnooze: (String) -> Unit,
    onEdit: () -> Unit,
    onAddToCalendar: () -> Unit,
    onDelete: () -> Unit,
) {
    val colors = LocalNidhiColors.current
    var showSnoozeDialog by remember { mutableStateOf(false) }
    val (statusLabel, statusBg, statusFg) = when (bill.status) {
        "overdue" -> Triple("Overdue", colors.debitSoft, colors.debit)
        "due_soon" -> Triple(
            if (bill.daysUntilDue == 0) "Due today" else "Due in ${bill.daysUntilDue}d",
            Color(0xFFFEF3C7),
            Color(0xFFB45309),
        )
        "completed" -> Triple("Completed", colors.positiveSoft, colors.positive)
        else -> Triple("Due ${bill.nextDueDate}", colors.aquaSoft, MaterialTheme.colorScheme.secondary)
    }

    NidhiCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.Top,
        ) {
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(
                    text = bill.name,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Surface(shape = RoundedCornerShape(6.dp), color = statusBg) {
                        Text(
                            text = statusLabel,
                            style = MaterialTheme.typography.labelSmall,
                            color = statusFg,
                            fontWeight = FontWeight.SemiBold,
                            modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
                        )
                    }
                    if (bill.categoryName != null) {
                        CategoryPill(name = bill.categoryName, colorHex = bill.categoryColor)
                    } else {
                        Text(
                            text = bill.cadence.replace("_", " ").replaceFirstChar { it.uppercase() },
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
                if (!bill.snoozedUntil.isNullOrBlank()) {
                    Text(
                        text = "Snoozed until ${bill.snoozedUntil}",
                        style = MaterialTheme.typography.labelSmall,
                        color = MaterialTheme.colorScheme.secondary,
                    )
                }
            }
            Text(
                text = formatRupees(bill.amountPaise),
                style = MaterialTheme.typography.titleSmall.tabular(),
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.onSurface,
                modifier = Modifier.padding(start = 10.dp),
            )
        }

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(2.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (bill.isActive) {
                Surface(
                    shape = RoundedCornerShape(8.dp),
                    color = colors.positiveSoft,
                    modifier = Modifier
                        .clip(RoundedCornerShape(8.dp))
                        .clickable(enabled = enabled, onClick = onMarkPaid),
                ) {
                    Text(
                        text = "Mark Paid",
                        style = MaterialTheme.typography.labelMedium,
                        color = colors.positive,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                    )
                }
                TextButton(onClick = { showSnoozeDialog = true }, enabled = enabled, contentPadding = PaddingValues(horizontal = 6.dp)) {
                    Text("Snooze", style = MaterialTheme.typography.labelMedium)
                }
            }
            TextButton(onClick = onAddToCalendar, enabled = enabled, contentPadding = PaddingValues(horizontal = 6.dp)) {
                Text("Calendar", style = MaterialTheme.typography.labelMedium)
            }
            TextButton(onClick = onEdit, enabled = enabled, contentPadding = PaddingValues(horizontal = 6.dp)) {
                Text("Edit", style = MaterialTheme.typography.labelMedium)
            }
            TextButton(onClick = onDelete, enabled = enabled, contentPadding = PaddingValues(horizontal = 6.dp)) {
                Text("Delete", style = MaterialTheme.typography.labelMedium, color = colors.debit)
            }
        }
    }

    if (showSnoozeDialog) {
        val today = LocalDate.now()
        AlertDialog(
            onDismissRequest = { showSnoozeDialog = false },
            title = { Text("Snooze ${bill.name}") },
            text = {
                Text(
                    "Keep this bill unpaid and reschedule its reminder notification.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            },
            confirmButton = {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TextButton(onClick = {
                        showSnoozeDialog = false
                        onSnooze(today.plusDays(1).toString())
                    }) { Text("Tomorrow") }
                    Button(onClick = {
                        showSnoozeDialog = false
                        onSnooze(today.plusDays(7).toString())
                    }) { Text("Next week") }
                }
            },
            dismissButton = {
                TextButton(onClick = { showSnoozeDialog = false }) { Text("Cancel") }
            },
        )
    }
}

/** Quick dialog to confirm which account pays a recurring bill. */
@Composable
internal fun MarkBillPaidDialog(
    bill: RecurringBillRow,
    accounts: List<BankAccountRow>,
    onDismiss: () -> Unit,
    onConfirm: (accountId: Long, amountPaise: Long?) -> Unit,
) {
    val colors = LocalNidhiColors.current
    var selectedAccountId by remember(bill.id) {
        mutableStateOf(
            accounts.firstOrNull { it.id == bill.accountId }?.id ?: accounts.firstOrNull()?.id,
        )
    }
    var amountText by remember(bill.id) {
        mutableStateOf(BigDecimal.valueOf(bill.amountPaise, 2).stripTrailingZeros().toPlainString())
    }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Mark ${bill.name} paid") },
        text = {
            Column(
                modifier = Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                OutlinedTextField(
                    value = amountText,
                    onValueChange = { amountText = it },
                    label = { Text("Paid amount (₹)") },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Text("Pay from account", style = MaterialTheme.typography.labelMedium)
                if (accounts.isEmpty()) {
                    Text("Add an account first.", color = colors.debit, style = MaterialTheme.typography.bodySmall)
                } else {
                    accounts.forEach { acc ->
                        val selected = selectedAccountId == acc.id
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = if (selected) MaterialTheme.colorScheme.primaryContainer else colors.cardSurface,
                            border = BorderStroke(
                                1.dp,
                                if (selected) MaterialTheme.colorScheme.primary else colors.subtleBorder,
                            ),
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .clickable { selectedAccountId = acc.id },
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                Text(acc.name, style = MaterialTheme.typography.bodyMedium)
                                Text(acc.balance, style = MaterialTheme.typography.bodySmall.tabular())
                            }
                        }
                    }
                }
            }
        },
        confirmButton = {
            val chosen = selectedAccountId
            val paise = parseRupees(amountText)
            Button(
                onClick = { if (chosen != null && paise != null && paise > 0) onConfirm(chosen, paise) },
                enabled = chosen != null && paise != null && paise > 0,
            ) {
                Text("Record payment")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text("Cancel") }
        },
    )
}

/** Add or edit a recurring bill, subscription, or renewal. */
@Composable
internal fun RecurringBillFormDialog(
    initial: RecurringBillRow?,
    accounts: List<BankAccountRow>,
    categories: List<CategoryOption>,
    onDismiss: () -> Unit,
    onSave: (RecurringBillForm) -> Unit,
) {
    val colors = LocalNidhiColors.current
    var name by remember(initial?.id) { mutableStateOf(initial?.name ?: "") }
    var amount by remember(initial?.id) {
        mutableStateOf(
            if (initial != null) BigDecimal.valueOf(initial.amountPaise, 2).stripTrailingZeros().toPlainString()
            else "",
        )
    }
    var billType by remember(initial?.id) { mutableStateOf(initial?.billType ?: "utility") }
    var cadence by remember(initial?.id) { mutableStateOf(initial?.cadence ?: "monthly") }
    var dueDate by remember(initial?.id) { mutableStateOf(initial?.nextDueDate ?: LocalDate.now().plusDays(7).toString()) }
    var selectedAccountId by remember(initial?.id) { mutableStateOf(initial?.accountId) }
    var selectedCategoryId by remember(initial?.id) { mutableStateOf(initial?.categoryId) }
    var notes by remember(initial?.id) { mutableStateOf(initial?.notes ?: "") }
    var validationError by remember { mutableStateOf<String?>(null) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (initial == null) "Add bill / subscription" else "Edit bill") },
        text = {
            Column(
                modifier = Modifier.verticalScroll(rememberScrollState()),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                OutlinedTextField(
                    value = name,
                    onValueChange = { if (it.length <= 80) name = it; validationError = null },
                    label = { Text("Name (e.g. BESCOM, Netflix, Health Insurance)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = amount,
                    onValueChange = { amount = it; validationError = null },
                    label = { Text("Amount (₹)") },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = dueDate,
                    onValueChange = { dueDate = it; validationError = null },
                    label = { Text("Next due date (YYYY-MM-DD)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                Text("Type", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    items(BILL_TYPES, key = { it.first }) { (key, label) ->
                        val selected = billType == key
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary else colors.cardSurface,
                            border = if (selected) null else BorderStroke(1.dp, colors.subtleBorder),
                            modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable { billType = key },
                        ) {
                            Text(
                                label,
                                style = MaterialTheme.typography.labelSmall,
                                color = if (selected) Color.White else MaterialTheme.colorScheme.onSurface,
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                            )
                        }
                    }
                }
                Text("Cadence", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    items(CADENCES, key = { it.first }) { (key, label) ->
                        val selected = cadence == key
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = if (selected) MaterialTheme.colorScheme.primary else colors.cardSurface,
                            border = if (selected) null else BorderStroke(1.dp, colors.subtleBorder),
                            modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable { cadence = key },
                        ) {
                            Text(
                                label,
                                style = MaterialTheme.typography.labelSmall,
                                color = if (selected) Color.White else MaterialTheme.colorScheme.onSurface,
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                            )
                        }
                    }
                }
                if (categories.isNotEmpty()) {
                    Text("Category (optional)", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        item {
                            val selected = selectedCategoryId == null
                            Surface(
                                shape = RoundedCornerShape(8.dp),
                                color = if (selected) MaterialTheme.colorScheme.primary else colors.cardSurface,
                                border = if (selected) null else BorderStroke(1.dp, colors.subtleBorder),
                                modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable { selectedCategoryId = null },
                            ) {
                                Text(
                                    "None",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = if (selected) Color.White else MaterialTheme.colorScheme.onSurface,
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                                )
                            }
                        }
                        items(categories, key = { it.id }) { cat ->
                            val selected = selectedCategoryId == cat.id
                            Surface(
                                shape = RoundedCornerShape(8.dp),
                                color = if (selected) MaterialTheme.colorScheme.primary else colors.cardSurface,
                                border = if (selected) null else BorderStroke(1.dp, colors.subtleBorder),
                                modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable { selectedCategoryId = cat.id },
                            ) {
                                Text(
                                    cat.name,
                                    style = MaterialTheme.typography.labelSmall,
                                    color = if (selected) Color.White else MaterialTheme.colorScheme.onSurface,
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                                )
                            }
                        }
                    }
                }
                if (accounts.isNotEmpty()) {
                    Text("Default account (optional)", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        items(accounts, key = { it.id }) { acc ->
                            val selected = selectedAccountId == acc.id
                            Surface(
                                shape = RoundedCornerShape(8.dp),
                                color = if (selected) MaterialTheme.colorScheme.primary else colors.cardSurface,
                                border = if (selected) null else BorderStroke(1.dp, colors.subtleBorder),
                                modifier = Modifier.clip(RoundedCornerShape(8.dp)).clickable {
                                    selectedAccountId = if (selected) null else acc.id
                                },
                            ) {
                                Text(
                                    acc.name,
                                    style = MaterialTheme.typography.labelSmall,
                                    color = if (selected) Color.White else MaterialTheme.colorScheme.onSurface,
                                    modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                                )
                            }
                        }
                    }
                }
                OutlinedTextField(
                    value = notes,
                    onValueChange = { if (it.length <= 200) notes = it },
                    label = { Text("Notes (optional)") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                validationError?.let {
                    Text(it, color = colors.debit, style = MaterialTheme.typography.bodySmall)
                }
            }
        },
        confirmButton = {
            Button(
                onClick = {
                    val trimmedName = name.trim()
                    val paise = parseRupees(amount)
                    val parsedDate = try {
                        LocalDate.parse(dueDate.trim()).toString()
                    } catch (_: Exception) {
                        null
                    }
                    when {
                        trimmedName.isEmpty() -> validationError = "Enter a bill name."
                        paise == null || paise <= 0L -> validationError = "Enter a valid amount > 0."
                        parsedDate == null -> validationError = "Use YYYY-MM-DD for due date."
                        else -> onSave(
                            RecurringBillForm(
                                id = initial?.id,
                                name = trimmedName,
                                billType = billType,
                                amountPaise = paise,
                                cadence = cadence,
                                nextDueDate = parsedDate,
                                remindDaysBefore = initial?.remindDaysBefore,
                                accountId = selectedAccountId,
                                categoryId = selectedCategoryId,
                                notes = notes.trim(),
                                isActive = initial?.isActive ?: true,
                            ),
                        )
                    }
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
