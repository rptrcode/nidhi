package com.nidhiwealth.transactions

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp

/** Renders the expense form and the server-confirmed ledger. */
@Composable
internal fun ExpensesScreen(
    state: ExpensesState,
    onAccount: (Long) -> Unit,
    onDescription: (String) -> Unit,
    onAmount: (String) -> Unit,
    onSave: () -> Unit,
    onRefresh: () -> Unit,
    onBack: () -> Unit,
) {
    val focusManager = LocalFocusManager.current
    Surface(modifier = Modifier.fillMaxSize()) {
        LazyColumn(
            modifier = Modifier.safeDrawingPadding().imePadding().padding(horizontal = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            item {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    TextButton(onClick = onBack) { Text("Back to Finance") }
                    TextButton(onClick = onRefresh, enabled = state.hasServer && !state.isBusy) {
                        Text("Refresh expenses")
                    }
                }
                Text("Record expense", style = MaterialTheme.typography.headlineSmall)
                if (!state.hasServer) Text("Server URL is not configured.")
                if (state.isLoading) Text("Loading expenses…")
                if (state.hasLoaded && state.accounts.isEmpty()) Text("Add a bank account first.")
            }
            items(state.accounts, key = { "account-${it.id}" }) { account ->
                FilterChip(
                    selected = account.id == state.accountId,
                    onClick = { onAccount(account.id) },
                    enabled = !state.isSaving,
                    label = { Text("${account.name} · ${account.balance}") },
                )
            }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedTextField(
                        value = state.description,
                        onValueChange = onDescription,
                        label = { Text("Expense description") },
                        enabled = !state.isSaving,
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = state.amount,
                        onValueChange = onAmount,
                        label = { Text("Expense amount (₹)") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        enabled = !state.isSaving,
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Button(
                        onClick = {
                            focusManager.clearFocus()
                            onSave()
                        },
                        enabled = state.canSave,
                    ) {
                        Text(if (state.isSaving) "Saving…" else "Save expense")
                    }
                    state.savedMessage?.let { Text(it) }
                    state.error?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                }
            }
            item {
                HorizontalDivider()
                Text("Expense ledger", style = MaterialTheme.typography.titleMedium)
                if (state.hasLoaded && state.ledger.isEmpty()) Text("No expenses yet.")
            }
            items(state.ledger, key = { "expense-${it.id}" }) { expense ->
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(expense.description)
                        Text(expense.accountName, style = MaterialTheme.typography.bodySmall)
                    }
                    Text(expense.amount)
                }
            }
        }
    }
}
