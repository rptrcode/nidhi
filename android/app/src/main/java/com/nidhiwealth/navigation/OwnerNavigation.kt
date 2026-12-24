package com.nidhiwealth.navigation

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import com.nidhiwealth.R

internal enum class OwnerDestination(val label: String, val icon: Int) {
    Overview("Overview", R.drawable.nav_overview),
    Finance("Finance", R.drawable.nav_finance),
    Tasks("Tasks", R.drawable.nav_tasks),
    Journal("Journal", R.drawable.nav_journal),
}

/** Keep top-level navigation consistent across the signed-in app. */
@Composable
internal fun OwnerNavigation(
    selected: OwnerDestination,
    onDestination: (OwnerDestination) -> Unit,
    content: @Composable () -> Unit,
) {
    Scaffold(
        contentWindowInsets = WindowInsets(0, 0, 0, 0),
        bottomBar = {
            NavigationBar {
                OwnerDestination.entries.forEach { destination ->
                    NavigationBarItem(
                        selected = destination == selected,
                        onClick = { onDestination(destination) },
                        icon = { Icon(painterResource(destination.icon), contentDescription = null) },
                        label = { Text(destination.label) },
                    )
                }
            }
        },
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(padding).consumeWindowInsets(padding)) {
            content()
        }
    }
}
