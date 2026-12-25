package com.nidhiwealth.navigation

import android.Manifest
import android.os.Build
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.ViewModelStore
import androidx.lifecycle.ViewModelStoreOwner
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import com.nidhiwealth.accounts.AccountDetailScreen
import com.nidhiwealth.accounts.AccountsApi
import com.nidhiwealth.accounts.AccountsScreen
import com.nidhiwealth.accounts.AccountsState
import com.nidhiwealth.accounts.AccountsViewModel
import com.nidhiwealth.analytics.AnalyticsApi
import com.nidhiwealth.analytics.AnalyticsViewModel
import com.nidhiwealth.auth.OwnerAuthViewModel
import com.nidhiwealth.connection.ConnectionScreen
import com.nidhiwealth.connection.ConnectionViewModel
import com.nidhiwealth.connection.HealthApi
import com.nidhiwealth.reminders.BillNotificationScheduler
import com.nidhiwealth.reminders.RecurringBillsApi
import com.nidhiwealth.reminders.RecurringBillsViewModel
import com.nidhiwealth.reminders.StatementReminderApi
import com.nidhiwealth.reminders.StatementRemindersViewModel
import com.nidhiwealth.reminders.openRecurringBillInCalendar
import com.nidhiwealth.reminders.openStatementReminderInCalendar
import com.nidhiwealth.sms.BankSmsApi
import com.nidhiwealth.sms.BankSmsHistory
import com.nidhiwealth.sms.BankSmsHistoryViewModel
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
    Cards(OwnerDestination.Finance),
    AccountDetail(OwnerDestination.Finance),
    Expenses(OwnerDestination.Finance),
    BankSms(OwnerDestination.Alerts),
    Timeline(OwnerDestination.Timeline),
}

/** Composes the signed-in owner shell, session-scoped ViewModels, and screen routing. */
@Composable
internal fun OwnerAppShell(auth: OwnerAuthViewModel, onSignOut: () -> Unit) {
    val context = LocalContext.current
    val appContext = context.applicationContext
    val client = auth.client
    val smsInbox = remember { BankSmsInbox(appContext) }
    val scope = remember {
        object : ViewModelStoreOwner { override val viewModelStore = ViewModelStore() }
    }
    DisposableEffect(scope) { onDispose { scope.viewModelStore.clear() } }
    val accountsViewModel = ViewModelProvider(scope, viewModelFactory {
        initializer { AccountsViewModel(client?.let(::AccountsApi), smsInbox::forgetImported) }
    })[AccountsViewModel::class.java]
    val expensesViewModel = ViewModelProvider(scope, viewModelFactory {
        initializer { ExpensesViewModel(client) }
    })[ExpensesViewModel::class.java]
    val connectionViewModel = ViewModelProvider(scope, viewModelFactory {
        initializer { ConnectionViewModel(client?.let(::HealthApi)) }
    })[ConnectionViewModel::class.java]
    val remindersViewModel = ViewModelProvider(scope, viewModelFactory {
        initializer { StatementRemindersViewModel(client?.let(::StatementReminderApi)) }
    })[StatementRemindersViewModel::class.java]
    val analyticsViewModel = ViewModelProvider(scope, viewModelFactory {
        initializer { AnalyticsViewModel(client?.let(::AnalyticsApi)) }
    })[AnalyticsViewModel::class.java]
    val billsViewModel = ViewModelProvider(scope, viewModelFactory {
        initializer {
            RecurringBillsViewModel(
                api = client?.let(::RecurringBillsApi),
                onLedgerChanged = {
                    accountsViewModel.refresh()
                    expensesViewModel.refresh()
                    analyticsViewModel.refresh()
                },
                onBillsSynced = { bills, hour ->
                    BillNotificationScheduler.sync(
                        appContext,
                        bills,
                        remindersViewModel.state.value.rows,
                        hour,
                    )
                },
            )
        }
    })[RecurringBillsViewModel::class.java]
    var billNotificationsEnabled by rememberSaveable { mutableStateOf(BillNotificationScheduler.isEnabled(appContext)) }
    var billNotificationsDenied by rememberSaveable { mutableStateOf(false) }
    val notificationPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        billNotificationsEnabled = granted
        billNotificationsDenied = !granted
        BillNotificationScheduler.setEnabled(appContext, granted)
        if (granted) {
            BillNotificationScheduler.sync(
                appContext,
                billsViewModel.state.value.bills,
                remindersViewModel.state.value.rows,
                billsViewModel.state.value.notificationHour,
            )
        }
    }
    val bankSmsViewModel = client?.let {
        ViewModelProvider(scope, viewModelFactory {
            initializer { BankSmsViewModel(BankSmsApi(it), AccountsApi(it), smsInbox) }
        })[BankSmsViewModel::class.java]
    }
    val smsHistory = ViewModelProvider(scope, viewModelFactory {
        initializer {
            BankSmsHistoryViewModel(
                BankSmsHistory(appContext), smsInbox,
                client?.let(::StatementReminderApi), client?.let(::BankSmsApi),
            )
        }
    })[BankSmsHistoryViewModel::class.java]
    val smsReadPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        smsHistory.onPermissionResult(it)
    }
    var screen by rememberSaveable { mutableStateOf(Screen.Overview) }
    var selectedAccountId by rememberSaveable { mutableStateOf<Long?>(null) }
    var accountDetailReturnScreen by rememberSaveable { mutableStateOf(Screen.Overview) }
    var accountListReturnScreen by rememberSaveable { mutableStateOf(Screen.Finance) }
    val accounts by accountsViewModel.state.collectAsStateWithLifecycle()
    val expenseState by expensesViewModel.state.collectAsStateWithLifecycle()
    val analyticsState by analyticsViewModel.state.collectAsStateWithLifecycle()
    val capture = bankSmsViewModel?.capture?.collectAsStateWithLifecycle()?.value
    val showOverview = { screen = Screen.Overview }
    val showFinance = { screen = Screen.Finance }
    val showSettings = { screen = Screen.Settings }
    val openAccount = { accountId: Long ->
        accountDetailReturnScreen = screen
        selectedAccountId = accountId
        expensesViewModel.openAccountHistory(accountId)
        screen = Screen.AccountDetail
    }
    val smsPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        bankSmsViewModel?.setCaptureEnabled(it, permissionDenied = !it)
    }
    LifecycleResumeEffect(bankSmsViewModel) {
        bankSmsViewModel?.refreshInbox()
        onPauseOrDispose {}
    }
    LaunchedEffect(bankSmsViewModel, screen) {
        bankSmsViewModel?.autoPosts?.collect { posted ->
            if (posted > 0) refreshScreenData(screen, accountsViewModel, expensesViewModel, analyticsViewModel)
        }
    }
    LaunchedEffect(screen) {
        when (screen) {
            Screen.Finance, Screen.BankSms, Screen.Settings -> bankSmsViewModel?.refreshInbox()
            else -> refreshScreenData(screen, accountsViewModel, expensesViewModel, analyticsViewModel)
        }
    }
    BackHandler(enabled = screen != Screen.Overview) {
        when (screen) {
            Screen.Accounts, Screen.Cards -> screen = accountListReturnScreen
            Screen.Expenses -> showFinance()
            Screen.AccountDetail -> screen = accountDetailReturnScreen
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
                OwnerDestination.Alerts -> Screen.BankSms
                OwnerDestination.Timeline -> Screen.Timeline
            }
        },
    ) {
        when (screen) {
            Screen.Overview -> OverviewScreen(
                accounts = accounts,
                analytics = analyticsState,
                onSelectAnalyticsRange = analyticsViewModel::selectRange,
                onUpdateQuota = analyticsViewModel::updateQuota,
                onOpenAccount = openAccount,
                onAddExpense = {
                    expensesViewModel.setPaymentMode(false)
                    screen = Screen.Expenses
                },
                onPayCard = {
                    expensesViewModel.setPaymentMode(true)
                    screen = Screen.Expenses
                },
                onBankAlerts = if (bankSmsViewModel != null) ({ screen = Screen.BankSms }) else null,
                onFinance = showFinance,
                onSettings = showSettings,
            )
            Screen.Finance -> FinanceScreen(
                pendingAlerts = capture?.pendingLabel.orEmpty(),
                onAccounts = {
                    accountListReturnScreen = Screen.Finance
                    accountsViewModel.setAccountType("bank")
                    screen = Screen.Accounts
                },
                onCards = {
                    accountListReturnScreen = Screen.Finance
                    accountsViewModel.setAccountType("credit_card")
                    screen = Screen.Cards
                },
                onExpenses = {
                    expensesViewModel.setPaymentMode(false)
                    screen = Screen.Expenses
                },
                onIncome = {
                    expensesViewModel.setIncomeMode(true)
                    screen = Screen.Expenses
                },
                onPayCard = {
                    expensesViewModel.setPaymentMode(true)
                    screen = Screen.Expenses
                },
                onBankAlerts = if (bankSmsViewModel != null) ({ screen = Screen.BankSms }) else null,
            )
            Screen.Timeline -> {
                val reminders by remindersViewModel.state.collectAsStateWithLifecycle()
                val billsState by billsViewModel.state.collectAsStateWithLifecycle()
                LaunchedEffect(Unit) {
                    remindersViewModel.refresh()
                    billsViewModel.refresh()
                    expensesViewModel.refresh()
                    accountsViewModel.refresh()
                }
                TimelineScreen(
                    state = reminders,
                    billsState = billsState,
                    accounts = accounts.accounts,
                    categories = expenseState.categories,
                    transactions = expenseState.ledger,
                    transactionsLoading = expenseState.isLoading,
                    onRefresh = {
                        remindersViewModel.refresh()
                        billsViewModel.refresh()
                        expensesViewModel.refresh()
                    },
                    onSaveBill = billsViewModel::saveBill,
                    onMarkBillPaid = billsViewModel::markPaid,
                    onSnoozeBill = billsViewModel::snoozeBill,
                    onDeleteBill = billsViewModel::deleteBill,
                    onAddBillToCalendar = { bill ->
                        openRecurringBillInCalendar(context, bill)
                    },
                    onAddToCalendar = { reminder ->
                        openStatementReminderInCalendar(context, reminder)
                    },
                )
            }
            Screen.Settings -> SettingsScreen(
                capture = capture,
                billNotificationsEnabled = billNotificationsEnabled,
                billNotificationsDenied = billNotificationsDenied,
                onToggleBillNotifications = {
                    if (billNotificationsEnabled) {
                        billNotificationsEnabled = false
                        billNotificationsDenied = false
                        BillNotificationScheduler.setEnabled(appContext, false)
                    } else if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
                        notificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
                    } else {
                        billNotificationsEnabled = true
                        billNotificationsDenied = false
                        BillNotificationScheduler.setEnabled(appContext, true)
                    }
                },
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
                val viewModel = bankSmsViewModel
                if (viewModel == null) {
                    AlertsUnavailableScreen(onBack = showOverview)
                } else {
                    val state by viewModel.state.collectAsStateWithLifecycle()
                    val smsCapture by viewModel.capture.collectAsStateWithLifecycle()
                    val history by smsHistory.state.collectAsStateWithLifecycle()
                    DisposableEffect(smsHistory) { onDispose { smsHistory.cancel() } }
                    BankSmsScreen(
                        state = state, capture = smsCapture, history = history,
                        onHistoryStart = smsHistory::updateStart, onHistoryEnd = smsHistory::updateEnd,
                        onHistoryScan = {
                            viewModel.clearFeedback()
                            if (smsHistory.hasPermission()) smsHistory.scan()
                            else smsReadPermission.launch(Manifest.permission.READ_SMS)
                        },
                        onHistoryCancel = smsHistory::cancel, onRefreshInbox = viewModel::refreshInbox,
                        onReviewCaptured = viewModel::reviewCaptured,
                        onConfirmAccountGroup = viewModel::confirmAccountGroup,
                        onDiscardCaptured = viewModel::discardCaptured,
                        onRememberAccount = viewModel::rememberAccount,
                        onMessage = viewModel::updateMessage, onPreview = viewModel::preview,
                        onAccount = viewModel::selectAccount,
                        onAddSuggestedAccount = { accountType, name, suffix ->
                            accountListReturnScreen = Screen.BankSms
                            accountsViewModel.prepareSmsSuggestion(accountType, name, suffix)
                            screen = if (accountType == "credit_card") Screen.Cards else Screen.Accounts
                        },
                        onSave = viewModel::save, onBack = showOverview,
                    )
                }
            }
            Screen.Expenses -> ExpensesScreen(
                state = expenseState,
                onAccount = expensesViewModel::selectAccount,
                onSourceAccount = expensesViewModel::selectSourceAccount,
                onPaymentMode = expensesViewModel::setPaymentMode,
                onIncomeMode = expensesViewModel::setIncomeMode,
                onDescription = expensesViewModel::updateDescription,
                onAmount = expensesViewModel::updateAmount,
                onSelectCategory = expensesViewModel::selectCategory,
                onCreateCategory = expensesViewModel::createCategory,
                onTagsInput = expensesViewModel::updateTagsInput,
                onEdit = expensesViewModel::edit, onCancelEdit = expensesViewModel::cancelEdit,
                onSave = expensesViewModel::save, onRefresh = expensesViewModel::refresh,
                onBack = showFinance,
            )
            Screen.AccountDetail -> AccountDetailScreen(
                account = accounts.accounts.firstOrNull { it.id == selectedAccountId },
                history = expenseState.accountHistory?.takeIf { it.accountId == selectedAccountId },
                isBusy = accounts.isBusy, deletingAccountId = accounts.deletingAccountId,
                onLoadMore = expensesViewModel::loadMoreAccountHistory,
                onRetry = expensesViewModel::retryAccountHistory,
                onDelete = { accountId ->
                    accountsViewModel.delete(accountId)
                    screen = accountDetailReturnScreen
                },
                onBack = { screen = accountDetailReturnScreen },
            )
            Screen.Accounts -> AccountsListRoute(accounts, "bank", accountsViewModel, openAccount) { screen = accountListReturnScreen }
            Screen.Cards -> AccountsListRoute(accounts, "credit_card", accountsViewModel, openAccount) { screen = accountListReturnScreen }
        }
    }
}

private fun refreshScreenData(
    screen: Screen,
    accountsViewModel: AccountsViewModel,
    expensesViewModel: ExpensesViewModel,
    analyticsViewModel: AnalyticsViewModel,
) {
    when (screen) {
        Screen.Overview -> {
            accountsViewModel.refresh()
            analyticsViewModel.refresh()
        }
        Screen.Accounts, Screen.Cards -> accountsViewModel.refresh()
        Screen.AccountDetail -> {
            accountsViewModel.refresh()
            expensesViewModel.refresh()
        }
        Screen.Expenses -> expensesViewModel.refresh()
        else -> Unit
    }
}

@Composable
private fun AccountsListRoute(
    state: AccountsState,
    accountTypeFilter: String,
    viewModel: AccountsViewModel,
    onOpenAccount: (Long) -> Unit,
    onBack: () -> Unit,
) {
    AccountsScreen(
        state = state,
        accountTypeFilter = accountTypeFilter,
        onNameChanged = viewModel::updateName,
        onBalanceChanged = viewModel::updateOpeningBalance,
        onSmsSuffixChanged = viewModel::updateSmsSuffix,
        onCreditLimit = viewModel::updateCreditLimit,
        onDueDay = viewModel::updateDueDay,
        onSave = viewModel::save,
        onDelete = viewModel::delete,
        onOpenAccount = onOpenAccount,
        onRefresh = viewModel::refresh,
        onBack = onBack,
    )
}
