package com.nidhiwealth.transactions

import androidx.annotation.DrawableRes
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.nidhiwealth.R
import com.nidhiwealth.categories.CategoryPickerSection
import com.nidhiwealth.ui.components.NidhiCard
import com.nidhiwealth.ui.components.NidhiPrimaryButton
import com.nidhiwealth.ui.components.NidhiScreenHeader
import com.nidhiwealth.ui.components.NidhiSectionHeader
import com.nidhiwealth.ui.components.NidhiStatusBanner
import com.nidhiwealth.ui.components.TransactionCardRow
import com.nidhiwealth.ui.theme.LocalNidhiColors
import com.nidhiwealth.ui.theme.tabular

/** Renders the transaction entry form (Expense / Income / Pay Card) and color-coded ledger. */
@Composable
internal fun ExpensesScreen(
    state: ExpensesState,
    onAccount: (Long) -> Unit,
    onSourceAccount: (Long) -> Unit,
    onPaymentMode: (Boolean) -> Unit,
    onIncomeMode: (Boolean) -> Unit,
    onDescription: (String) -> Unit,
    onAmount: (String) -> Unit,
    onSelectCategory: (Long?) -> Unit,
    onCreateCategory: (name: String, colorHex: String) -> Unit,
    onTagsInput: (String) -> Unit,
    onEdit: (ExpenseRow) -> Unit,
    onCancelEdit: () -> Unit,
    onSave: () -> Unit,
    onRefresh: () -> Unit,
    onBack: () -> Unit,
) {
    val focusManager = LocalFocusManager.current
    val colors = LocalNidhiColors.current
    val selectableAccounts = state.accounts.filter {
        when {
            state.paymentMode -> it.accountType == "credit_card"
            state.incomeMode -> it.accountType == "bank"
            else -> true
        }
    }
    val bankSourceAccounts = if (state.paymentMode) state.accounts.filter { it.accountType == "bank" } else emptyList()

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
                    title = if (state.editingId == null) "Transactions" else "Edit transaction",
                    subtitle = when {
                        state.editingId != null -> "Updating saved entry"
                        state.paymentMode -> "Pay a credit card from a bank account"
                        state.incomeMode -> "Record income to a bank account"
                        else -> "Record spending & view ledger"
                    },
                    onBack = onBack,
                    trailing = {
                        TextButton(onClick = onRefresh, enabled = state.hasServer && !state.isBusy) {
                            Text("Refresh", style = MaterialTheme.typography.labelLarge)
                        }
                    },
                )
            }

            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    ModeSelectorTile(
                        label = "Expense",
                        iconRes = R.drawable.ic_expense,
                        selected = !state.paymentMode && !state.incomeMode,
                        enabled = state.editingId == null,
                        onClick = { onPaymentMode(false) },
                        modifier = Modifier.weight(1f),
                    )
                    ModeSelectorTile(
                        label = "Income",
                        iconRes = R.drawable.ic_income,
                        selected = state.incomeMode,
                        enabled = state.editingId == null,
                        onClick = { onIncomeMode(true) },
                        modifier = Modifier.weight(1f),
                    )
                    ModeSelectorTile(
                        label = "Pay card",
                        iconRes = R.drawable.ic_pay_card,
                        selected = state.paymentMode,
                        enabled = state.editingId == null,
                        onClick = { onPaymentMode(true) },
                        modifier = Modifier.weight(1f),
                    )
                }
            }

            if (!state.hasServer) item { NidhiStatusBanner("Server URL is not configured.", isError = true) }
            if (state.isLoading && !state.hasLoaded) {
                item { NidhiCard { Text("Loading transactions…", color = MaterialTheme.colorScheme.onSurfaceVariant) } }
            }
            if (state.hasLoaded && state.accounts.isEmpty()) {
                item { NidhiStatusBanner("Add an account first.", isError = true) }
            }

            if (state.paymentMode && bankSourceAccounts.isNotEmpty()) {
                item { NidhiSectionHeader("From bank account") }
                items(bankSourceAccounts, key = { "source-${it.id}" }) { account ->
                    SelectableAccountCard(
                        name = account.name,
                        balance = account.balance,
                        selected = state.sourceAccountId == account.id,
                        enabled = !state.isSaving,
                        iconRes = R.drawable.ic_bank,
                        onClick = { onSourceAccount(account.id) },
                    )
                }
            }

            if (selectableAccounts.isNotEmpty()) {
                item {
                    NidhiSectionHeader(
                        when {
                            state.paymentMode -> "To credit card"
                            state.incomeMode -> "Credit to account"
                            else -> "Account"
                        },
                    )
                }
                items(selectableAccounts, key = { "account-${it.id}" }) { account ->
                    SelectableAccountCard(
                        name = account.name,
                        balance = account.balance,
                        selected = state.accountId == account.id,
                        enabled = !state.isSaving && state.editingId == null,
                        iconRes = if (account.accountType == "credit_card") R.drawable.ic_card else R.drawable.ic_bank,
                        onClick = { onAccount(account.id) },
                    )
                }
            }

            item {
                val fieldShape = RoundedCornerShape(14.dp)
                val fieldColors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = MaterialTheme.colorScheme.primary,
                    unfocusedBorderColor = colors.subtleBorder,
                )
                NidhiCard(contentPadding = PaddingValues(18.dp)) {
                    OutlinedTextField(
                        value = state.amount,
                        onValueChange = onAmount,
                        label = { Text(if (state.incomeMode) "Income amount (₹)" else "Amount (₹)") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        enabled = !state.isSaving,
                        singleLine = true,
                        textStyle = MaterialTheme.typography.titleLarge.tabular(),
                        shape = fieldShape,
                        colors = fieldColors,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        listOf("100", "500", "1000", "2000").forEach { preset ->
                            Surface(
                                modifier = Modifier
                                    .weight(1f)
                                    .clip(RoundedCornerShape(10.dp))
                                    .clickable(enabled = !state.isSaving) { onAmount(preset) },
                                shape = RoundedCornerShape(10.dp),
                                color = colors.aquaSoft,
                            ) {
                                Box(
                                    modifier = Modifier.padding(vertical = 8.dp),
                                    contentAlignment = Alignment.Center,
                                ) {
                                    Text(
                                        "₹$preset",
                                        style = MaterialTheme.typography.labelMedium.tabular(),
                                        color = MaterialTheme.colorScheme.secondary,
                                    )
                                }
                            }
                        }
                    }
                    if (!state.paymentMode) {
                        OutlinedTextField(
                            value = state.description,
                            onValueChange = onDescription,
                            label = { Text(if (state.incomeMode) "Income description" else "Expense description") },
                            enabled = !state.isSaving,
                            singleLine = true,
                            shape = fieldShape,
                            colors = fieldColors,
                            modifier = Modifier.fillMaxWidth(),
                        )
                        CategoryPickerSection(
                            categories = state.categories,
                            selectedCategoryId = state.selectedCategoryId,
                            suggestedCategory = state.suggestedCategory,
                            tagsInput = state.tagsInput,
                            enabled = !state.isSaving,
                            onSelectCategory = onSelectCategory,
                            onCreateCategory = onCreateCategory,
                            onTagsInputChange = onTagsInput,
                        )
                    }
                    Spacer(Modifier.height(4.dp))
                    NidhiPrimaryButton(
                        text = when {
                            state.isSaving -> "Saving…"
                            state.editingId != null -> "Save changes"
                            state.paymentMode -> "Pay card"
                            state.incomeMode -> "Save income"
                            else -> "Save expense"
                        },
                        onClick = {
                            focusManager.clearFocus()
                            onSave()
                        },
                        enabled = state.canSave,
                        containerColor = if (state.incomeMode || state.paymentMode) colors.positive else MaterialTheme.colorScheme.primary,
                    )
                    if (state.editingId != null) {
                        TextButton(
                            onClick = onCancelEdit,
                            enabled = !state.isSaving,
                            modifier = Modifier.align(Alignment.CenterHorizontally),
                        ) {
                            Text("Cancel edit")
                        }
                    }
                    state.savedMessage?.let { NidhiStatusBanner(it) }
                    state.error?.let { NidhiStatusBanner(it, isError = true) }
                }
            }

            item {
                NidhiSectionHeader("Transaction ledger")
            }
            if (state.hasLoaded && state.ledger.isEmpty()) {
                item {
                    NidhiCard {
                        Text("No transactions yet.", color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            items(state.ledger, key = { "${it.transactionType}-${it.id}" }) { expense ->
                val isIncome = expense.transactionType == "income"
                TransactionCardRow(
                    title = expense.description,
                    subtitle = expense.accountName,
                    amount = expense.amount,
                    isPositive = isIncome,
                    typeBadge = if (isIncome) "Income" else "Expense",
                    iconRes = if (isIncome) R.drawable.ic_income else R.drawable.ic_expense,
                    categoryName = expense.categoryName,
                    categoryColorHex = expense.categoryColor,
                    showCategoryPill = true,
                    tags = expense.tags,
                    trailingActionLabel = "Edit",
                    trailingActionEnabled = !state.isBusy,
                    onTrailingAction = { onEdit(expense) },
                )
            }
        }
    }
}

@Composable
private fun ModeSelectorTile(
    label: String,
    @DrawableRes iconRes: Int,
    selected: Boolean,
    enabled: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = LocalNidhiColors.current
    val shape = RoundedCornerShape(16.dp)
    val bg = if (selected) MaterialTheme.colorScheme.primary else colors.cardSurface
    val content = if (selected) Color.White else MaterialTheme.colorScheme.onSurface
    Surface(
        modifier = modifier.clip(shape).clickable(enabled = enabled, onClick = onClick),
        shape = shape,
        color = bg,
        shadowElevation = if (selected) 4.dp else 1.dp,
        border = if (selected) null else BorderStroke(1.dp, colors.subtleBorder),
    ) {
        Column(
            modifier = Modifier.fillMaxWidth().padding(vertical = 12.dp, horizontal = 8.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Icon(
                painterResource(iconRes),
                contentDescription = null,
                tint = content,
                modifier = Modifier.size(20.dp),
            )
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium,
                fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                color = content,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}

@Composable
private fun SelectableAccountCard(
    name: String,
    balance: String,
    selected: Boolean,
    enabled: Boolean,
    @DrawableRes iconRes: Int,
    onClick: () -> Unit,
) {
    val colors = LocalNidhiColors.current
    val shape = RoundedCornerShape(16.dp)
    Surface(
        modifier = Modifier.fillMaxWidth().clip(shape).clickable(enabled = enabled, onClick = onClick),
        shape = shape,
        color = if (selected) MaterialTheme.colorScheme.primaryContainer else colors.cardSurface,
        border = BorderStroke(
            width = if (selected) 1.5.dp else 1.dp,
            color = if (selected) MaterialTheme.colorScheme.primary else colors.subtleBorder,
        ),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(36.dp)
                    .background(
                        if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.primaryContainer,
                        RoundedCornerShape(10.dp),
                    ),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    painterResource(iconRes),
                    contentDescription = null,
                    tint = if (selected) Color.White else MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(18.dp),
                )
            }
            Text(
                text = name,
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.onSurface,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            Text(
                text = balance,
                style = MaterialTheme.typography.titleSmall.tabular(),
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.onSurface,
            )
        }
    }
}
