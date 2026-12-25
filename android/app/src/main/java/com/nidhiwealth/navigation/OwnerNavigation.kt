package com.nidhiwealth.navigation

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.nidhiwealth.R
import com.nidhiwealth.ui.theme.LocalNidhiColors

internal enum class OwnerDestination(val label: String, val icon: Int) {
    Overview("Overview", R.drawable.nav_overview),
    Finance("Finance", R.drawable.nav_finance),
    Alerts("Alerts", R.drawable.ic_sms),
    Timeline("Timeline", R.drawable.ic_calendar),
}

/** Keep top-level navigation consistent across the signed-in app with a floating indigo pill bar. */
@Composable
internal fun OwnerNavigation(
    selected: OwnerDestination,
    onDestination: (OwnerDestination) -> Unit,
    content: @Composable () -> Unit,
) {
    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        bottomBar = {
            FloatingPillBottomBar(
                selected = selected,
                onDestination = onDestination,
            )
        },
    ) { padding ->
        Box(
            Modifier
                .fillMaxSize()
                .background(MaterialTheme.colorScheme.background)
                .padding(padding)
                .consumeWindowInsets(padding),
        ) {
            content()
        }
    }
}

@Composable
private fun FloatingPillBottomBar(
    selected: OwnerDestination,
    onDestination: (OwnerDestination) -> Unit,
) {
    val colors = LocalNidhiColors.current
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .navigationBarsPadding()
            .padding(horizontal = 18.dp, vertical = 12.dp),
    ) {
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(26.dp),
            color = colors.navBarContainer,
            shadowElevation = 8.dp,
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = 10.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                OwnerDestination.entries.forEach { destination ->
                    val isSelected = destination == selected
                    val pillShape = RoundedCornerShape(18.dp)
                    Row(
                        modifier = Modifier
                            .clip(pillShape)
                            .background(if (isSelected) colors.navPillSelected else Color.Transparent)
                            .clickable(role = Role.Tab) { onDestination(destination) }
                            .semantics {
                                this.selected = isSelected
                                contentDescription = destination.label
                            }
                            .padding(
                                horizontal = if (isSelected) 16.dp else 14.dp,
                                vertical = 10.dp,
                            ),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        Icon(
                            painter = painterResource(destination.icon),
                            contentDescription = null,
                            tint = if (isSelected) colors.navPillSelectedContent else Color.White.copy(alpha = 0.82f),
                            modifier = Modifier.size(21.dp),
                        )
                        if (isSelected) {
                            Text(
                                text = destination.label,
                                style = MaterialTheme.typography.labelMedium,
                                fontWeight = FontWeight.Bold,
                                color = colors.navPillSelectedContent,
                            )
                        }
                    }
                }
            }
        }
    }
}
