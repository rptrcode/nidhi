package com.nidhiwealth.accounts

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
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp

/** Renders the bank account list and sends form actions to the caller. */
@Composable
internal fun AccountsScreen(
    state: AccountsState,
    onNameChanged: (String) -> Unit,
    onBalanceChanged: (String) -> Unit,
    onSave: () -> Unit,
    onRefresh: () -> Unit,
    onConnectionStatus: () -> Unit,
    onExpenses: () -> Unit,
    onSignOut: () -> Unit,
) {
    val focusManager = LocalFocusManager.current
    Surface(modifier = Modifier.fillMaxSize()) {
        LazyColumn(
            modifier = Modifier.safeDrawingPadding().imePadding().padding(horizontal = 24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text("Bank accounts", style = MaterialTheme.typography.headlineSmall)
                    TextButton(onClick = onRefresh, enabled = state.hasServer && !state.isBusy) {
                        Text("Refresh")
                    }
                }
                TextButton(onClick = onExpenses) { Text("Expenses") }
                if (!state.hasServer) Text("Server URL is not configured.")
                if (state.isLoading) Text("Loading bank accounts…")
                state.loadError?.let { Text(it, color = MaterialTheme.colorScheme.error) }
                if (state.hasLoaded && state.accounts.isEmpty()) Text("No bank accounts yet.")
            }
            items(state.accounts, key = { it.id }) { account ->
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Text(account.name, modifier = Modifier.weight(1f))
                    Text(account.balance)
                }
            }
            item {
                HorizontalDivider()
            }
            item {
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Add bank account", style = MaterialTheme.typography.titleMedium)
                    OutlinedTextField(
                        value = state.name,
                        onValueChange = onNameChanged,
                        label = { Text("Account name") },
                        singleLine = true,
                        enabled = !state.isSaving,
                        isError = state.nameError != null,
                        supportingText = state.nameError?.let { message -> { Text(message) } },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = state.openingBalance,
                        onValueChange = onBalanceChanged,
                        label = { Text("Opening balance (₹, optional)") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                        singleLine = true,
                        enabled = !state.isSaving,
                        isError = state.balanceError != null,
                        supportingText = state.balanceError?.let { message -> { Text(message) } },
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Button(
                        onClick = {
                            focusManager.clearFocus()
                            onSave()
                        },
                        enabled = state.hasServer && !state.isBusy,
                    ) {
                        Text(if (state.isSaving) "Saving…" else "Save bank account")
                    }
                    state.saveMessage?.let { Text(it) }
                }
            }
            item {
                Row {
                    TextButton(onClick = onConnectionStatus) { Text("Connection status") }
                    TextButton(onClick = onSignOut) { Text("Sign out") }
                }
            }
        }
    }
}
