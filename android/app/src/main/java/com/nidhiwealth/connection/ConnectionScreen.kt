package com.nidhiwealth.connection

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

/** Displays server connection state and emits a request to check again. */
@Composable
internal fun ConnectionScreen(
    state: ConnectionState,
    onCheckConnection: () -> Unit,
    onBack: () -> Unit,
) {
    Surface(modifier = Modifier.fillMaxSize()) {
        Column(
            modifier = Modifier.safeDrawingPadding().padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text("Nidhi Wealth", style = MaterialTheme.typography.headlineMedium)
            Text(state.message)
            Button(onClick = onCheckConnection, enabled = state.canRetry) {
                Text("Check connection")
            }
            TextButton(onClick = onBack) { Text("Back to bank accounts") }
        }
    }
}
