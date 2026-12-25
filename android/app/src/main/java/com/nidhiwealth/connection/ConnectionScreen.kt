package com.nidhiwealth.connection

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.nidhiwealth.ui.components.NidhiCard
import com.nidhiwealth.ui.components.NidhiPrimaryButton
import com.nidhiwealth.ui.components.NidhiScreenHeader
import com.nidhiwealth.ui.theme.LocalNidhiColors

/** Displays server connection state and emits a request to check again. */
@Composable
internal fun ConnectionScreen(
    state: ConnectionState,
    onCheckConnection: () -> Unit,
    onBack: () -> Unit,
) {
    val colors = LocalNidhiColors.current
    val isHealthy = state.message.contains("Connected", ignoreCase = true)
    Surface(
        modifier = Modifier.fillMaxSize(),
        color = MaterialTheme.colorScheme.background,
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            NidhiScreenHeader(
                title = "Connection status",
                subtitle = "FastAPI server reachability",
                onBack = onBack,
            )
            NidhiCard {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text("Server status", style = MaterialTheme.typography.titleMedium)
                    Surface(
                        shape = RoundedCornerShape(10.dp),
                        color = if (isHealthy) colors.positiveSoft else colors.aquaSoft,
                    ) {
                        Text(
                            text = if (isHealthy) "Online" else "Status",
                            style = MaterialTheme.typography.labelSmall,
                            color = if (isHealthy) colors.positive else MaterialTheme.colorScheme.secondary,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                        )
                    }
                }
                Text(
                    text = state.message,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(4.dp))
                NidhiPrimaryButton(
                    text = if (state.canRetry) "Check connection" else "Checking…",
                    onClick = onCheckConnection,
                    enabled = state.canRetry,
                )
            }
        }
    }
}
