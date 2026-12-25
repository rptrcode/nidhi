package com.nidhiwealth.accounts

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
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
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
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.nidhiwealth.R
import com.nidhiwealth.core.formatRupees
import com.nidhiwealth.core.parseRupees
import com.nidhiwealth.transactions.AccountHistoryState
import com.nidhiwealth.ui.components.AccountRowCard
import com.nidhiwealth.ui.components.NidhiCard
import com.nidhiwealth.ui.components.NidhiPrimaryButton
import com.nidhiwealth.ui.components.NidhiScreenHeader
import com.nidhiwealth.ui.components.NidhiSectionHeader
import com.nidhiwealth.ui.components.NidhiStatusBanner
import com.nidhiwealth.ui.components.TransactionCardRow
import com.nidhiwealth.ui.components.VisualCreditCard
import com.nidhiwealth.ui.theme.LocalNidhiColors
import com.nidhiwealth.ui.theme.tabular

/** Renders the bank account or credit card list and rounded add-account form. */
@Composable
internal fun AccountsScreen(
    state: AccountsState,
    accountTypeFilter: String,
    onNameChanged: (String) -> Unit,
    onBalanceChanged: (String) -> Unit,
    onSmsSuffixChanged: (String) -> Unit,
    onCreditLimit: (String) -> Unit,
    onDueDay: (String) -> Unit,
    onSave: () -> Unit,
    onDelete: (Long) -> Unit,
    onOpenAccount: (Long) -> Unit,
    onRefresh: () -> Unit,
    onBack: () -> Unit,
) {
    val focusManager = LocalFocusManager.current
    val colors = LocalNidhiColors.current
    val isCard = accountTypeFilter == "credit_card"
    val filtered = state.accounts.filter { it.accountType == accountTypeFilter }
    var accountPendingDeletion by remember { mutableStateOf<BankAccountRow?>(null) }

    Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        LazyColumn(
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
                    title = if (isCard) "Credit cards" else "Bank accounts",
                    subtitle = if (isCard) "Limits, outstanding & due dates" else "Balances & SMS matching",
                    onBack = onBack,
                    trailing = {
                        TextButton(onClick = onRefresh, enabled = state.hasServer && !state.isBusy) {
                            Text("Refresh", style = MaterialTheme.typography.labelLarge)
                        }
                    },
                )
            }
            if (!state.hasServer) {
                item { NidhiStatusBanner("Server URL is not configured.", isError = true) }
            }
            state.loadError?.let { error ->
                item { NidhiStatusBanner(error, isError = true) }
            }
            if (state.isLoading && !state.hasLoaded) {
                item { NidhiCard { Text("Loading accounts…", color = MaterialTheme.colorScheme.onSurfaceVariant) } }
            }
            if (state.hasLoaded && filtered.isEmpty()) {
                item {
                    NidhiCard {
                        Text(
                            if (isCard) "No credit cards added yet." else "No bank accounts added yet.",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }
            items(filtered, key = { it.id }) { account ->
                if (isCard) {
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        VisualCreditCard(
                            name = account.name,
                            outstanding = account.balance,
                            creditLimit = account.creditLimit,
                            outstandingPaise = account.balancePaise,
                            creditLimitPaise = account.creditLimitPaise,
                            dueDay = account.dueDay,
                            onClick = { onOpenAccount(account.id) },
                        )
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                            TextButton(onClick = { accountPendingDeletion = account }, enabled = !state.isBusy) {
                                Text("Remove", color = colors.debit, style = MaterialTheme.typography.labelMedium)
                            }
                        }
                    }
                } else {
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        AccountRowCard(
                            name = account.name,
                            subtitle = "Bank account",
                            balance = account.balance,
                            iconRes = R.drawable.ic_bank,
                            onClick = { onOpenAccount(account.id) },
                        )
                        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                            TextButton(onClick = { accountPendingDeletion = account }, enabled = !state.isBusy) {
                                Text("Remove", color = colors.debit, style = MaterialTheme.typography.labelMedium)
                            }
                        }
                    }
                }
            }

            item {
                NidhiSectionHeader(if (isCard) "Add new credit card" else "Add new bank account")
            }

            if (isCard) {
                item {
                    val previewBalancePaise = parseRupees(state.openingBalance) ?: 0L
                    val previewLimitPaise = parseRupees(state.creditLimit)
                    val previewSuffix = state.smsSuffix.trim().takeIf { it.isNotEmpty() }?.let { " •••• $it" }.orEmpty()
                    VisualCreditCard(
                        name = (state.name.trim().ifBlank { "New Credit Card" }) + previewSuffix,
                        outstanding = formatRupees(previewBalancePaise),
                        creditLimit = previewLimitPaise?.let(::formatRupees) ?: "",
                        outstandingPaise = previewBalancePaise,
                        creditLimitPaise = previewLimitPaise,
                        dueDay = state.dueDay.toIntOrNull()?.takeIf { it in 1..31 },
                        onClick = {},
                    )
                }
            }

            item {
                val fieldColors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = MaterialTheme.colorScheme.primary,
                    unfocusedBorderColor = colors.subtleBorder,
                )
                val fieldShape = RoundedCornerShape(14.dp)
                NidhiCard(contentPadding = PaddingValues(18.dp)) {
                    OutlinedTextField(
                        value = state.name,
                        onValueChange = onNameChanged,
                        label = { Text(if (isCard) "Card name" else "Account name") },
                        singleLine = true,
                        enabled = !state.isSaving,
                        isError = state.nameError != null,
                        supportingText = state.nameError?.let { message -> { Text(message) } },
                        shape = fieldShape,
                        colors = fieldColors,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    if (isCard) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(10.dp),
                        ) {
                            OutlinedTextField(
                                value = state.creditLimit,
                                onValueChange = onCreditLimit,
                                label = { Text("Credit limit (₹)") },
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                                singleLine = true,
                                enabled = !state.isSaving,
                                shape = fieldShape,
                                colors = fieldColors,
                                modifier = Modifier.weight(1.3f),
                            )
                            OutlinedTextField(
                                value = state.dueDay,
                                onValueChange = onDueDay,
                                label = { Text("Due day") },
                                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                                singleLine = true,
                                enabled = !state.isSaving,
                                shape = fieldShape,
                                colors = fieldColors,
                                modifier = Modifier.weight(0.9f),
                            )
                        }
                        state.cardFieldsError?.let { NidhiStatusBanner(it, isError = true) }
                    }
                    OutlinedTextField(
                        value = state.openingBalance,
                        onValueChange = onBalanceChanged,
                        label = { Text(if (isCard) "Current outstanding (₹, optional)" else "Opening balance (₹, optional)") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        singleLine = true,
                        enabled = !state.isSaving,
                        isError = state.balanceError != null,
                        supportingText = state.balanceError?.let { message -> { Text(message) } },
                        shape = fieldShape,
                        colors = fieldColors,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = state.smsSuffix,
                        onValueChange = onSmsSuffixChanged,
                        label = { Text(if (isCard) "Card SMS last 4 digits (optional)" else "SMS account last 4 digits (optional)") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
                        singleLine = true,
                        enabled = !state.isSaving,
                        isError = state.smsSuffixError != null,
                        supportingText = state.smsSuffixError?.let { message -> { Text(message) } },
                        shape = fieldShape,
                        colors = fieldColors,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Spacer(Modifier.height(4.dp))
                    NidhiPrimaryButton(
                        text = if (state.isSaving) "Saving…" else if (isCard) "Save credit card" else "Save bank account",
                        onClick = {
                            focusManager.clearFocus()
                            onSave()
                        },
                        enabled = state.hasServer && !state.isBusy,
                    )
                    state.saveMessage?.let { NidhiStatusBanner(it, isError = it.startsWith("Couldn")) }
                }
            }
        }
    }
    accountPendingDeletion?.let { account ->
        AlertDialog(
            onDismissRequest = { accountPendingDeletion = null },
            title = { Text("Remove ${account.name}?") },
            text = { Text("This permanently deletes this account and all its associated transactions. You can reimport supported transactions from SMS alerts, but the deleted history cannot be restored from the app.") },
            confirmButton = {
                Button(onClick = { accountPendingDeletion = null; onDelete(account.id) }, enabled = !state.isBusy) {
                    Text(if (state.deletingAccountId == account.id) "Removing…" else "Remove account")
                }
            },
            dismissButton = { TextButton(onClick = { accountPendingDeletion = null }) { Text("Cancel") } },
        )
    }
}

internal fun accountTransactionTypeLabel(transactionType: String, accountType: String): String =
    when {
        transactionType == "Payment" -> "Payment"
        transactionType == "Income" -> "Income"
        accountType == "credit_card" -> "Purchase"
        else -> "Expense"
    }

@Composable
internal fun AccountDetailScreen(
    account: BankAccountRow?,
    history: AccountHistoryState?,
    isBusy: Boolean,
    deletingAccountId: Long?,
    onLoadMore: () -> Unit,
    onRetry: () -> Unit,
    onDelete: (Long) -> Unit,
    onBack: () -> Unit,
) {
    val colors = LocalNidhiColors.current
    var confirmDelete by remember { mutableStateOf(false) }

    Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .padding(horizontal = 20.dp),
            contentPadding = PaddingValues(top = 8.dp, bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            item {
                NidhiScreenHeader(
                    title = account?.name ?: "Account",
                    subtitle = if (account?.accountType == "credit_card") "Credit card activity" else "Bank account activity",
                    onBack = onBack,
                    trailing = if (account != null) ({
                        TextButton(onClick = { confirmDelete = true }, enabled = !isBusy) {
                            Text("Remove", color = colors.debit, style = MaterialTheme.typography.labelLarge)
                        }
                    }) else null,
                )
            }
            if (account == null) {
                item {
                    NidhiCard {
                        Text("Account unavailable.", color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            } else {
                item {
                    if (account.accountType == "credit_card") {
                        VisualCreditCard(
                            name = account.name,
                            outstanding = account.balance,
                            creditLimit = account.creditLimit,
                            outstandingPaise = account.balancePaise,
                            creditLimitPaise = account.creditLimitPaise,
                            dueDay = account.dueDay,
                            onClick = {},
                        )
                    } else {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(20.dp))
                                .background(Brush.linearGradient(listOf(colors.cardGradientStart, colors.cardGradientEnd)))
                                .padding(20.dp),
                        ) {
                            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text("Available Balance", style = MaterialTheme.typography.labelMedium, color = Color.White.copy(alpha = 0.80f))
                                Text(account.balance, style = MaterialTheme.typography.headlineLarge.tabular(), color = Color.White, fontWeight = FontWeight.Bold)
                                Text("Bank account", style = MaterialTheme.typography.bodySmall, color = Color.White.copy(alpha = 0.78f))
                            }
                        }
                    }
                }
                item {
                    NidhiSectionHeader("Transactions")
                }
                history?.error?.let { message ->
                    item {
                        NidhiCard(onClick = onRetry) {
                            Text(message, color = colors.debit, style = MaterialTheme.typography.bodySmall)
                            Text("Tap to retry", color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.labelMedium)
                        }
                    }
                }
                if (history?.isLoading == true && history.items.isEmpty()) {
                    item { NidhiCard { Text("Loading transactions…", color = MaterialTheme.colorScheme.onSurfaceVariant) } }
                }
                if (history != null && history.items.isEmpty() && !history.isLoading && history.error == null) {
                    item {
                        NidhiCard {
                            Text("No transactions for this account.", color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                    }
                }
                if (history != null) {
                    items(history.items) { transaction ->
                        val typeLabel = accountTransactionTypeLabel(transaction.transactionType, account.accountType)
                        val isPositive = typeLabel == "Income" || (typeLabel == "Payment" && account.accountType == "credit_card")
                        val iconRes = when (typeLabel) {
                            "Income" -> R.drawable.ic_income
                            "Payment" -> R.drawable.ic_pay_card
                            "Purchase" -> R.drawable.ic_card
                            else -> R.drawable.ic_expense
                        }
                        TransactionCardRow(
                            title = transaction.description,
                            subtitle = transaction.date,
                            amount = transaction.amount,
                            isPositive = isPositive,
                            typeBadge = typeLabel,
                            iconRes = iconRes,
                            categoryName = transaction.categoryName,
                            categoryColorHex = transaction.categoryColor,
                            showCategoryPill = typeLabel != "Payment",
                            tags = transaction.tags,
                        )
                    }
                }
                if (history?.hasMore == true && !history.isLoading && history.error == null) {
                    item {
                        NidhiPrimaryButton(text = "Load more", onClick = onLoadMore)
                    }
                }
            }
        }
    }
    if (confirmDelete && account != null) {
        AlertDialog(
            onDismissRequest = { confirmDelete = false },
            title = { Text("Remove ${account.name}?") },
            text = { Text("This permanently deletes this account and its associated transactions. Supported transactions can be reimported from SMS alerts.") },
            confirmButton = {
                Button(onClick = { confirmDelete = false; onDelete(account.id) }, enabled = !isBusy) {
                    Text(if (deletingAccountId == account.id) "Removing…" else "Remove account")
                }
            },
            dismissButton = { TextButton(onClick = { confirmDelete = false }) { Text("Cancel") } },
        )
    }
}
