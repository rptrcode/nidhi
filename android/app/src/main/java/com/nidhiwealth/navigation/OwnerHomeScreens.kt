package com.nidhiwealth.navigation

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.nidhiwealth.accounts.AccountsState
import com.nidhiwealth.sms.BankSmsCaptureState

@Composable
internal fun OverviewScreen(accounts: AccountsState, onFinance: () -> Unit, onSettings: () -> Unit) {
    DestinationPage("Overview", headerAction = {
        TextButton(onClick = onSettings) { Text("Settings") }
    }) {
        item {
            Text("Bank balances", style = MaterialTheme.typography.titleMedium)
            accounts.loadError?.let { Text(it) }
            if (accounts.isLoading) Text("Loading bank balances…")
            if (accounts.hasLoaded && accounts.accounts.isEmpty()) Text("No bank accounts yet.")
        }
        items(accounts.accounts, key = { it.id }) { account ->
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(account.name, modifier = Modifier.weight(1f))
                Text(account.balance)
            }
        }
        item {
            TextButton(onClick = onFinance) { Text("Open Finance") }
        }
    }
}

@Composable
internal fun FinanceScreen(
    pendingAlerts: String,
    onAccounts: () -> Unit,
    onExpenses: () -> Unit,
    onBankAlerts: (() -> Unit)?,
) {
    DestinationPage("Finance") {
        item {
            DestinationLink("Bank accounts", "Balances and new accounts", onAccounts)
            HorizontalDivider()
            DestinationLink("Expenses", "Record spending and view the ledger", onExpenses)
            onBankAlerts?.let {
                HorizontalDivider()
                DestinationLink("Bank alerts", pendingAlerts, it)
            }
        }
    }
}

@Composable
internal fun TasksScreen() {
    DestinationPage("Tasks") {
        item { Text("Task lists, due dates, and reminders are planned here.") }
    }
}

@Composable
internal fun JournalScreen() {
    DestinationPage("Journal") {
        item { Text("Dated entries, photos, and voice notes are planned here.") }
    }
}

@Composable
internal fun SettingsScreen(
    capture: BankSmsCaptureState?,
    onToggleCapture: () -> Unit,
    onConnection: () -> Unit,
    onSignOut: () -> Unit,
    onBack: () -> Unit,
) {
    DestinationPage("Settings", headerAction = {
        TextButton(onClick = onBack) { Text("Back to Overview") }
    }) {
        item {
            capture?.let {
                ListItem(
                    headlineContent = { Text("Incoming bank SMS capture") },
                    supportingContent = {
                        Text("Post alerts with a unique confirmed link and queue other alerts for review.")
                    },
                    trailingContent = {
                        Switch(
                            checked = it.enabled,
                            modifier = Modifier.semantics { contentDescription = "Incoming bank SMS capture" },
                            onCheckedChange = { onToggleCapture() },
                        )
                    },
                )
                if (it.permissionDenied) Text("Android SMS permission is required for incoming alerts.")
                HorizontalDivider()
            }
            DestinationLink("Connection status", "Check the configured FastAPI server", onConnection)
            TextButton(onClick = onSignOut) { Text("Sign out") }
        }
    }
}

@Composable
private fun DestinationPage(
    title: String,
    headerAction: (@Composable () -> Unit)? = null,
    content: LazyListScope.() -> Unit,
) {
    LazyColumn(
        modifier = Modifier.fillMaxSize().safeDrawingPadding().padding(horizontal = 24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Column {
                headerAction?.invoke()
                Text(title, style = MaterialTheme.typography.headlineMedium)
            }
        }
        content()
    }
}

@Composable
private fun DestinationLink(title: String, subtitle: String, onClick: () -> Unit) {
    ListItem(
        headlineContent = { Text(title) },
        supportingContent = { Text(subtitle) },
        modifier = Modifier.clickable(onClick = onClick),
    )
}
