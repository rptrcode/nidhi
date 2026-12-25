package com.nidhiwealth.sms

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.ui.components.NidhiCard
import com.nidhiwealth.ui.components.NidhiPrimaryButton
import com.nidhiwealth.ui.components.NidhiScreenHeader
import com.nidhiwealth.ui.components.NidhiStatusBanner
import com.nidhiwealth.ui.theme.LocalNidhiColors
import com.nidhiwealth.ui.theme.tabular

/** Renders bank/card alert groups, inbox import, SMS paste, and the top active review card. */
@Composable
internal fun BankSmsScreen(
    state: BankSmsState,
    capture: BankSmsCaptureState,
    history: BankSmsHistoryState,
    onHistoryStart: (String) -> Unit,
    onHistoryEnd: (String) -> Unit,
    onHistoryScan: () -> Unit,
    onHistoryCancel: () -> Unit,
    onRefreshInbox: () -> Unit,
    onReviewCaptured: (CapturedBankSms) -> Unit,
    onConfirmAccountGroup: (PendingBankSmsGroup) -> Unit,
    onDiscardCaptured: (CapturedBankSms) -> Unit,
    onRememberAccount: () -> Unit,
    onMessage: (String) -> Unit,
    onPreview: () -> Unit,
    onAccount: (Long) -> Unit,
    onAddSuggestedAccount: (accountType: String, name: String, suffix: String) -> Unit,
    onSave: () -> Unit,
    onBack: () -> Unit,
) {
    val focus = LocalFocusManager.current
    val colors = LocalNidhiColors.current
    val listState = rememberLazyListState()
    var pasteOpen by rememberSaveable { mutableStateOf(false) }
    var historyOpen by rememberSaveable { mutableStateOf(false) }
    var visiblePendingCount by rememberSaveable { mutableIntStateOf(20) }
    LaunchedEffect(capture.pending.size) { visiblePendingCount = minOf(20, capture.pending.size) }
    LaunchedEffect(state.review) {
        if (state.review != null) listState.animateScrollToItem(1)
    }

    Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        LazyColumn(
            state = listState,
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .imePadding()
                .padding(horizontal = 20.dp),
            contentPadding = PaddingValues(top = 8.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item {
                NidhiScreenHeader(
                    title = "Bank & card alerts",
                    subtitle = capture.pendingLabel,
                    onBack = onBack,
                    trailing = {
                        TextButton(onClick = onRefreshInbox, enabled = !state.busy) {
                            Text("Refresh", style = MaterialTheme.typography.labelLarge)
                        }
                    },
                )
                Spacer(Modifier.height(6.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    ToolTogglePill(
                        label = if (historyOpen) "Hide inbox import" else "Import past alerts",
                        selected = historyOpen,
                        enabled = !state.busy && !history.busy,
                        onClick = { historyOpen = !historyOpen },
                        modifier = Modifier.weight(1f),
                    )
                    ToolTogglePill(
                        label = if (pasteOpen) "Hide SMS paste" else "Paste SMS",
                        selected = pasteOpen,
                        enabled = !state.busy,
                        onClick = { pasteOpen = !pasteOpen },
                        modifier = Modifier.weight(1f),
                    )
                }
            }

            if (historyOpen) {
                item {
                    NidhiCard(contentPadding = PaddingValues(16.dp)) {
                        HistoricalSmsForm(
                            history, onHistoryStart, onHistoryEnd,
                            onScan = {
                                focus.clearFocus()
                                onHistoryScan()
                            },
                            onCancel = onHistoryCancel,
                        )
                    }
                }
            }

            if (pasteOpen) {
                item {
                    val fieldColors = OutlinedTextFieldDefaults.colors(
                        focusedBorderColor = MaterialTheme.colorScheme.primary,
                        unfocusedBorderColor = colors.subtleBorder,
                    )
                    NidhiCard(contentPadding = PaddingValues(16.dp)) {
                        Text("Paste bank or card SMS", style = MaterialTheme.typography.titleMedium)
                        OutlinedTextField(
                            value = state.message,
                            onValueChange = onMessage,
                            label = { Text("Paste one bank or credit-card alert") },
                            enabled = !state.busy,
                            minLines = 3,
                            shape = RoundedCornerShape(14.dp),
                            colors = fieldColors,
                            modifier = Modifier.fillMaxWidth(),
                        )
                        NidhiPrimaryButton(
                            text = "Review alert",
                            onClick = {
                                focus.clearFocus()
                                onPreview()
                            },
                            enabled = state.canPreview && !state.busy,
                        )
                    }
                }
            }

            state.review?.let { review ->
                item {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(18.dp),
                        color = colors.cardSurface,
                        shadowElevation = 3.dp,
                        border = BorderStroke(1.5.dp, MaterialTheme.colorScheme.primary),
                    ) {
                        Column(
                            modifier = Modifier.padding(16.dp),
                            verticalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            Text("Review alert", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                            Text(review, style = MaterialTheme.typography.titleMedium.tabular())
                            Text(
                                if (state.suggestedAccountName != null) "Matched saved account · ${state.suggestedAccountName}"
                                else if (state.accountSuffix.isNullOrBlank()) "This alert has no masked account number. Choose the bank account to debit."
                                else if (state.newAccountName != null) "No saved account ending ${state.accountSuffix} matched. Add the suggested account or choose another."
                                else if (state.accountType == "credit_card") "Multiple saved cards match. Choose the correct credit card."
                                else "Multiple saved bank accounts match. Choose the correct account.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            val suggestedName = state.newAccountName
                            val suggestedSuffix = state.accountSuffix
                            if (suggestedName != null && suggestedSuffix != null) {
                                Text("Suggested new account · $suggestedName", style = MaterialTheme.typography.titleSmall)
                                NidhiPrimaryButton(
                                    text = if (state.accountType == "credit_card") "Add suggested credit card" else "Add suggested bank account",
                                    onClick = { onAddSuggestedAccount(state.accountType, suggestedName, suggestedSuffix) },
                                    enabled = !state.busy,
                                )
                            }
                            if (state.accounts.isNotEmpty()) {
                                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                    state.accounts.forEach { account ->
                                        FilterChip(
                                            selected = state.accountId == account.id,
                                            onClick = { onAccount(account.id) },
                                            enabled = !state.busy,
                                            label = { Text(account.name) },
                                        )
                                    }
                                }
                            }
                            NidhiPrimaryButton(
                                text = when {
                                    state.accountType == "credit_card" -> "Save card purchase"
                                    state.transactionType == "income" -> "Save income"
                                    else -> "Save expense"
                                },
                                onClick = onSave,
                                enabled = state.canSave,
                                containerColor = colors.positive,
                            )
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                if (state.canLink) {
                                    TextButton(onClick = onRememberAccount) { Text("Remember SMS link") }
                                }
                                state.captured?.let { candidate ->
                                    TextButton(onClick = { onDiscardCaptured(candidate) }, enabled = !state.busy) {
                                        Text("Discard alert", color = colors.debit)
                                    }
                                }
                            }
                        }
                    }
                }
            }

            if (state.busy) {
                item { NidhiCard { Text("Working…", color = MaterialTheme.colorScheme.onSurfaceVariant) } }
            }
            state.feedback?.let { message ->
                item {
                    val isError = message.contains("Could not", ignoreCase = true) ||
                        message.contains("unavailable", ignoreCase = true) ||
                        message.contains("Check ", ignoreCase = true)
                    NidhiStatusBanner(message, isError = isError)
                }
            }

            if (capture.matching) {
                item { NidhiCard { Text("Grouping alerts by saved account…", color = MaterialTheme.colorScheme.onSurfaceVariant) } }
            }
            if (capture.pending.isEmpty() && !capture.matching) {
                item {
                    NidhiCard {
                        Text(
                            "No pending bank alerts.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }

            items(capture.groups, key = { it.key }) { group ->
                val isMatched = group.accountId != null
                val total = group.pending.sumOf { it.candidate.amountPaise }
                val suggestedName = group.suggestedAccountName
                val suggestedSuffix = group.pending.firstOrNull()?.candidate?.suffix?.takeIf { it.length == 4 }

                NidhiCard(contentPadding = PaddingValues(16.dp)) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text(
                                text = group.title,
                                style = MaterialTheme.typography.titleMedium,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                            Text(
                                text = "${group.pending.size} ${if (group.pending.size == 1) "alert" else "alerts"} · Total ${formatRupees(total)}",
                                style = MaterialTheme.typography.bodySmall.tabular(),
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = if (isMatched) colors.positiveSoft else colors.debitSoft,
                        ) {
                            Text(
                                text = if (isMatched) "Matched" else "Needs account",
                                style = MaterialTheme.typography.labelSmall,
                                color = if (isMatched) colors.positive else colors.debit,
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                            )
                        }
                    }

                    if (isMatched) {
                        NidhiPrimaryButton(
                            text = "Save all to ${group.title}",
                            onClick = { onConfirmAccountGroup(group) },
                            enabled = !state.busy && !capture.matching,
                            containerColor = colors.positive,
                        )
                    } else if (suggestedName != null) {
                        Text(
                            text = if (group.accountType == "credit_card") {
                                "No saved credit card matched · Suggested: $suggestedName"
                            } else {
                                "No saved bank account matched · Suggested: $suggestedName"
                            },
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        NidhiPrimaryButton(
                            text = if (group.accountType == "credit_card") {
                                "Review and add suggested credit card"
                            } else {
                                "Review and add suggested bank account"
                            },
                            onClick = {
                                if (suggestedSuffix != null) {
                                    onAddSuggestedAccount(group.accountType, suggestedName, suggestedSuffix)
                                } else {
                                    group.pending.firstOrNull()?.let { onReviewCaptured(it.candidate) }
                                }
                            },
                            enabled = !state.busy && !capture.matching,
                        )
                    } else {
                        Text(
                            "Tap an alert below to choose an existing account.",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }

                    HorizontalDivider(color = colors.subtleBorder)
                    group.pending.forEachIndexed { index, pending ->
                        val isIncome = pending.candidate.transactionType == "income"
                        val typeLabel = when {
                            isIncome -> "Income"
                            pending.candidate.accountType == "credit_card" -> "Card"
                            else -> "Debit"
                        }
                        SmsAlertRow(
                            date = pending.receivedDate,
                            description = pending.candidate.description,
                            amount = formatRupees(pending.candidate.amountPaise),
                            type = typeLabel,
                            isPositive = isIncome,
                            enabled = !state.busy,
                            onClick = { onReviewCaptured(pending.candidate) },
                        )
                        if (index < group.pending.lastIndex) {
                            HorizontalDivider(color = colors.subtleBorder.copy(alpha = 0.7f))
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun ToolTogglePill(
    label: String,
    selected: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = LocalNidhiColors.current
    val shape = RoundedCornerShape(14.dp)
    Surface(
        modifier = modifier.clip(shape).clickable(enabled = enabled, onClick = onClick),
        shape = shape,
        color = if (selected) MaterialTheme.colorScheme.primaryContainer else colors.cardSurface,
        border = BorderStroke(1.dp, if (selected) MaterialTheme.colorScheme.primary else colors.subtleBorder),
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
        )
    }
}

@Composable
private fun SmsAlertRow(
    date: String,
    description: String,
    amount: String,
    type: String,
    isPositive: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
) {
    val colors = LocalNidhiColors.current
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(
                text = description,
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.onSurface,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            Text(
                text = date,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Column(horizontalAlignment = Alignment.End, verticalArrangement = Arrangement.spacedBy(3.dp)) {
            Text(
                text = if (isPositive) "+$amount" else "-$amount",
                style = MaterialTheme.typography.titleSmall.tabular(),
                fontWeight = FontWeight.Bold,
                color = if (isPositive) colors.positive else MaterialTheme.colorScheme.onSurface,
            )
            Surface(
                shape = RoundedCornerShape(6.dp),
                color = if (isPositive) colors.positiveSoft else colors.aquaSoft,
            ) {
                Text(
                    text = type,
                    style = MaterialTheme.typography.labelSmall,
                    color = if (isPositive) colors.positive else MaterialTheme.colorScheme.secondary,
                    modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
                )
            }
        }
    }
}

@Composable
private fun HistoricalSmsForm(
    state: BankSmsHistoryState,
    onStart: (String) -> Unit,
    onEnd: (String) -> Unit,
    onScan: () -> Unit,
    onCancel: () -> Unit,
) {
    val colors = LocalNidhiColors.current
    val fieldShape = RoundedCornerShape(14.dp)
    val fieldColors = OutlinedTextFieldDefaults.colors(
        focusedBorderColor = MaterialTheme.colorScheme.primary,
        unfocusedBorderColor = colors.subtleBorder,
    )
    Text("Import past bank alerts", style = MaterialTheme.typography.titleMedium)
    Text(
        "Choose received dates (DD/MM/YY). Nidhi Wealth reads the inbox on this device and queues supported bank debits, income credits, and card purchases for review.",
        style = MaterialTheme.typography.bodySmall,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
    )
    Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        OutlinedTextField(
            value = state.start,
            onValueChange = onStart,
            enabled = !state.busy,
            singleLine = true,
            label = { Text("From (DD/MM/YY)") },
            shape = fieldShape,
            colors = fieldColors,
            modifier = Modifier.weight(1f),
        )
        OutlinedTextField(
            value = state.end,
            onValueChange = onEnd,
            enabled = !state.busy,
            singleLine = true,
            label = { Text("Through (DD/MM/YY)") },
            shape = fieldShape,
            colors = fieldColors,
            modifier = Modifier.weight(1f),
        )
    }
    NidhiPrimaryButton(
        text = if (state.busy) "Scanning inbox…" else "Scan inbox",
        onClick = onScan,
        enabled = !state.busy && state.range != null,
    )
    if (state.busy) TextButton(onClick = onCancel) { Text("Cancel scan") }
    if (state.range == null) NidhiStatusBanner("Enter a valid date range with the start date first.", isError = true)
    state.feedback?.let { NidhiStatusBanner(it) }
}
