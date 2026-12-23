package com.nidhiwealth

import android.os.Bundle
import androidx.activity.compose.BackHandler
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.key
import androidx.compose.runtime.remember
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.ViewModelStore
import androidx.lifecycle.ViewModelStoreOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.nidhiwealth.accounts.AccountsApi
import com.nidhiwealth.accounts.AccountsScreen
import com.nidhiwealth.accounts.AccountsViewModel
import com.nidhiwealth.auth.OwnerAuthViewModel
import com.nidhiwealth.auth.OwnerSignInScreen
import com.nidhiwealth.connection.ConnectionScreen
import com.nidhiwealth.connection.ConnectionViewModel
import com.nidhiwealth.connection.HealthApi
import com.nidhiwealth.core.network.ApiClient
import com.nidhiwealth.transactions.ExpensesScreen
import com.nidhiwealth.transactions.ExpensesViewModel

private enum class Screen { Accounts, Expenses, Connection }

/** Composes the Android shell and wires its dependencies. */
class MainActivity : ComponentActivity() {
    private val client = BuildConfig.API_BASE_URL.takeIf { it.isNotBlank() }?.let(::ApiClient)

    private val auth by viewModels<OwnerAuthViewModel> {
        viewModelFactory { initializer { OwnerAuthViewModel(client) } }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val session by auth.session.collectAsStateWithLifecycle()
            val authState by auth.state.collectAsStateWithLifecycle()
            MaterialTheme {
                val current = session
                if (current == null) {
                    OwnerSignInScreen(authState, auth::updatePassword, auth::signIn)
                } else {
                    key(current) { OwnerScreens(auth::signOut) }
                }
            }
        }
    }

    @Composable
    private fun OwnerScreens(onSignOut: () -> Unit) {
        val client = auth.client
        val scope = remember {
            object : ViewModelStoreOwner { override val viewModelStore = ViewModelStore() }
        }
        DisposableEffect(scope) { onDispose { scope.viewModelStore.clear() } }
        val accountsViewModel = ViewModelProvider(scope, viewModelFactory {
            initializer { AccountsViewModel(client?.let(::AccountsApi)) }
        })[AccountsViewModel::class.java]
        val expensesViewModel = ViewModelProvider(scope, viewModelFactory {
            initializer { ExpensesViewModel(client) }
        })[ExpensesViewModel::class.java]
        val connectionViewModel = ViewModelProvider(scope, viewModelFactory {
            initializer { ConnectionViewModel(client?.let(::HealthApi)) }
        })[ConnectionViewModel::class.java]
        var screen by remember { mutableStateOf(Screen.Accounts) }
        val showAccounts = {
            screen = Screen.Accounts
            accountsViewModel.refresh()
        }
        LaunchedEffect(screen) {
            if (screen == Screen.Expenses) expensesViewModel.refresh()
        }
        BackHandler(enabled = screen != Screen.Accounts, onBack = showAccounts)

        MaterialTheme {
            when (screen) {
                Screen.Connection -> {
                    val state by connectionViewModel.state.collectAsStateWithLifecycle()
                    ConnectionScreen(state, connectionViewModel::checkConnection, showAccounts)
                }
                Screen.Expenses -> {
                    val state by expensesViewModel.state.collectAsStateWithLifecycle()
                    ExpensesScreen(
                        state = state,
                        onAccount = expensesViewModel::selectAccount,
                        onDescription = expensesViewModel::updateDescription,
                        onAmount = expensesViewModel::updateAmount,
                        onSave = expensesViewModel::save,
                        onRefresh = expensesViewModel::refresh,
                        onBack = showAccounts,
                    )
                }
                Screen.Accounts -> {
                    val state by accountsViewModel.state.collectAsStateWithLifecycle()
                    AccountsScreen(
                        state = state,
                        onNameChanged = accountsViewModel::updateName,
                        onBalanceChanged = accountsViewModel::updateOpeningBalance,
                        onSave = accountsViewModel::save,
                        onRefresh = accountsViewModel::refresh,
                        onConnectionStatus = { screen = Screen.Connection },
                        onExpenses = { screen = Screen.Expenses },
                        onSignOut = onSignOut,
                    )
                }
            }
        }
    }
}
