package com.nidhiwealth.sms

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.unit.dp

/** Renders the pasted alert and the server-provided review. */
@Composable
internal fun BankSmsScreen(
    state: BankSmsState,
    capture: BankSmsCaptureState,
    onRefreshInbox: () -> Unit,
    onReviewCaptured: (CapturedBankSms) -> Unit,
    onDiscardCaptured: (CapturedBankSms) -> Unit,
    onRememberAccount: () -> Unit,
    onMessage: (String) -> Unit,
    onPreview: () -> Unit,
    onAccount: (Long) -> Unit,
    onSave: () -> Unit,
    onBack: () -> Unit,
) {
    val focus = LocalFocusManager.current
    var pasteOpen by rememberSaveable { mutableStateOf(false) }
    Surface(modifier = Modifier.fillMaxSize()) {
        LazyColumn(
            modifier = Modifier.safeDrawingPadding().imePadding().padding(horizontal = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            item {
                TextButton(onClick = onBack) { Text("Back to Finance") }
                Text("Bank alerts", style = MaterialTheme.typography.headlineSmall)
                TextButton(onClick = onRefreshInbox, enabled = !state.busy) { Text("Refresh pending alerts") }
                if (capture.pending.isEmpty()) Text("No pending bank alerts.")
            }
            items(capture.pending, key = { it.candidate.receipt }) { pending ->
                Button(onClick = { onReviewCaptured(pending.candidate) }, enabled = !state.busy) {
                    Text(pending.label)
                }
            }
            item {
                TextButton(onClick = { pasteOpen = !pasteOpen }, enabled = !state.busy) {
                    Text(if (pasteOpen) "Hide SMS paste" else "Paste SMS")
                }
                if (pasteOpen) {
                    OutlinedTextField(
                        value = state.message,
                        onValueChange = onMessage,
                        label = { Text("Paste one bank debit alert") },
                        enabled = !state.busy,
                        minLines = 3,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    Button(
                        onClick = {
                            focus.clearFocus()
                            onPreview()
                        },
                        enabled = state.canPreview && !state.busy,
                    ) { Text("Review alert") }
                }
            }
            state.review?.let { review ->
                item {
                    Text(review, style = MaterialTheme.typography.titleMedium)
                    Text(
                        if (state.matchedAccountId != null) "A saved bank SMS link matched this alert."
                        else "Choose the bank account to debit.",
                    )
                }
                items(state.accounts, key = { it.id }) { account ->
                    FilterChip(
                        selected = state.accountId == account.id,
                        onClick = { onAccount(account.id) },
                        enabled = !state.busy,
                        label = { Text(account.name) },
                    )
                }
                item {
                    Button(onClick = onSave, enabled = state.canSave) { Text("Save expense") }
                    if (state.canLink) {
                        Text("New alerts matching this link can post automatically.")
                        TextButton(onClick = onRememberAccount) { Text("Remember bank SMS link") }
                    }
                    state.captured?.let { candidate ->
                        TextButton(onClick = { onDiscardCaptured(candidate) }, enabled = !state.busy) {
                            Text("Discard alert")
                        }
                    }
                }
            }
            item {
                if (state.busy) Text("Working…")
                state.feedback?.let { Text(it) }
            }
        }
    }
}
