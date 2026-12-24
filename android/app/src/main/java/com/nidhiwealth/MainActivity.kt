package com.nidhiwealth

import android.Manifest
import android.os.Bundle
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.lifecycle.compose.LifecycleResumeEffect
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
import androidx.compose.runtime.saveable.rememberSaveable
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
import com.nidhiwealth.navigation.FinanceScreen
import com.nidhiwealth.navigation.JournalScreen
import com.nidhiwealth.navigation.OverviewScreen
import com.nidhiwealth.navigation.OwnerDestination
import com.nidhiwealth.navigation.OwnerNavigation
import com.nidhiwealth.navigation.SettingsScreen
import com.nidhiwealth.navigation.TasksScreen
import com.nidhiwealth.sms.BankSmsApi
import com.nidhiwealth.sms.BankSmsInbox
import com.nidhiwealth.sms.BankSmsScreen
import com.nidhiwealth.sms.BankSmsViewModel
import com.nidhiwealth.transactions.ExpensesScreen
import com.nidhiwealth.transactions.ExpensesViewModel

private enum class Screen(val destination: OwnerDestination) {
    Overview(OwnerDestination.Overview),
    Settings(OwnerDestination.Overview),
    Connection(OwnerDestination.Overview),
    Finance(OwnerDestination.Finance),
    Accounts(OwnerDestination.Finance),
    Expenses(OwnerDestination.Finance),
    BankSms(OwnerDestination.Finance),
    Tasks(OwnerDestination.Tasks),
    Journal(OwnerDestination.Journal),
}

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
        val bankSmsViewModel = client?.let {
            ViewModelProvider(scope, viewModelFactory {
                initializer { BankSmsViewModel(BankSmsApi(it), AccountsApi(it), BankSmsInbox(applicationContext)) }
            })[BankSmsViewModel::class.java]
        }
        var screen by rememberSaveable { mutableStateOf(Screen.Overview) }
        val accounts by accountsViewModel.state.collectAsStateWithLifecycle()
        val capture = bankSmsViewModel?.capture?.collectAsStateWithLifecycle()?.value
        val showOverview = { screen = Screen.Overview }
        val showFinance = { screen = Screen.Finance }
        val showSettings = { screen = Screen.Settings }
        val smsPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
            bankSmsViewModel?.setCaptureEnabled(it, permissionDenied = !it)
        }
        LifecycleResumeEffect(bankSmsViewModel) {
            bankSmsViewModel?.refreshInbox()
            onPauseOrDispose {}
        }
        LaunchedEffect(bankSmsViewModel, screen) {
            bankSmsViewModel?.autoPosts?.collect { posted ->
                if (posted > 0) {
                    when (screen) {
                        Screen.Overview, Screen.Accounts -> accountsViewModel.refresh()
                        Screen.Expenses -> expensesViewModel.refresh()
                        else -> Unit
                    }
                }
            }
        }
        LaunchedEffect(screen) {
            when (screen) {
                Screen.Overview, Screen.Accounts -> accountsViewModel.refresh()
                Screen.Expenses -> expensesViewModel.refresh()
                Screen.Finance, Screen.BankSms, Screen.Settings -> bankSmsViewModel?.refreshInbox()
                else -> Unit
            }
        }
        BackHandler(enabled = screen != Screen.Overview) {
            when (screen) {
                Screen.Accounts, Screen.Expenses, Screen.BankSms -> showFinance()
                Screen.Connection -> showSettings()
                else -> showOverview()
            }
        }

        OwnerNavigation(
            selected = screen.destination,
            onDestination = { destination ->
                screen = when (destination) {
                    OwnerDestination.Overview -> Screen.Overview
                    OwnerDestination.Finance -> Screen.Finance
                    OwnerDestination.Tasks -> Screen.Tasks
                    OwnerDestination.Journal -> Screen.Journal
                }
            },
        ) {
            when (screen) {
                Screen.Overview -> OverviewScreen(accounts, showFinance, showSettings)
                Screen.Finance -> FinanceScreen(
                    pendingAlerts = capture?.pendingLabel.orEmpty(),
                    onAccounts = { screen = Screen.Accounts },
                    onExpenses = { screen = Screen.Expenses },
                    onBankAlerts = if (bankSmsViewModel != null) ({ screen = Screen.BankSms }) else null,
                )
                Screen.Tasks -> TasksScreen()
                Screen.Journal -> JournalScreen()
                Screen.Settings -> SettingsScreen(
                    capture = capture,
                    onToggleCapture = {
                        if (capture?.enabled == true) bankSmsViewModel?.setCaptureEnabled(false)
                        else smsPermission.launch(Manifest.permission.RECEIVE_SMS)
                    },
                    onConnection = { screen = Screen.Connection },
                    onSignOut = onSignOut,
                    onBack = showOverview,
                )
                Screen.Connection -> {
                    val state by connectionViewModel.state.collectAsStateWithLifecycle()
                    ConnectionScreen(state, connectionViewModel::checkConnection, showSettings)
                }
                Screen.BankSms -> {
                    val viewModel = checkNotNull(bankSmsViewModel)
                    val state by viewModel.state.collectAsStateWithLifecycle()
                    val smsCapture by viewModel.capture.collectAsStateWithLifecycle()
                    BankSmsScreen(
                        state = state,
                        capture = smsCapture,
                        onRefreshInbox = viewModel::refreshInbox,
                        onReviewCaptured = viewModel::reviewCaptured,
                        onDiscardCaptured = viewModel::discardCaptured,
                        onRememberAccount = viewModel::rememberAccount,
                        onMessage = viewModel::updateMessage,
                        onPreview = viewModel::preview,
                        onAccount = viewModel::selectAccount,
                        onSave = viewModel::save,
                        onBack = showFinance,
                    )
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
                        onBack = showFinance,
                    )
                }
                Screen.Accounts -> {
                    AccountsScreen(
                        state = accounts,
                        onNameChanged = accountsViewModel::updateName,
                        onBalanceChanged = accountsViewModel::updateOpeningBalance,
                        onSmsSuffixChanged = accountsViewModel::updateSmsSuffix,
                        onSave = accountsViewModel::save,
                        onRefresh = accountsViewModel::refresh,
                        onBack = showFinance,
                    )
                }
            }
        }
    }
}
