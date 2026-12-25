package com.nidhiwealth.transactions

import com.nidhiwealth.accounts.BankAccountRow
import com.nidhiwealth.categories.CategoryOption
import com.nidhiwealth.categories.CategorySuggestion
import com.nidhiwealth.core.formatAccountDate
import com.nidhiwealth.core.formatRupees

internal data class ExpenseRow(
    val id: Long,
    val accountId: Long,
    val description: String,
    val accountName: String,
    val amount: String,
    val amountPaise: Long,
    val transactionType: String,
    val recordedAt: String,
    val categoryId: Long? = null,
    val categoryName: String? = null,
    val categoryColor: String? = null,
    val tags: List<String> = emptyList(),
)

internal data class AccountHistoryItem(
    val id: Long,
    val description: String,
    val amount: String,
    val date: String,
    val transactionType: String,
    val categoryName: String? = null,
    val categoryColor: String? = null,
    val tags: List<String> = emptyList(),
)

internal data class AccountHistoryState(
    val accountId: Long,
    val items: List<AccountHistoryItem> = emptyList(),
    val nextOffset: Int = 0,
    val hasMore: Boolean = true,
    val isLoading: Boolean = false,
    val error: String? = null,
)

internal data class ExpensesState(
    val accounts: List<BankAccountRow> = emptyList(),
    val categories: List<CategoryOption> = emptyList(),
    val ledger: List<ExpenseRow> = emptyList(),
    val accountHistory: AccountHistoryState? = null,
    val accountId: Long? = null,
    val description: String = "",
    val amount: String = "",
    val selectedCategoryId: Long? = null,
    val tagsInput: String = "",
    val suggestedCategory: CategorySuggestion? = null,
    val paymentMode: Boolean = false,
    val incomeMode: Boolean = false,
    val editingId: Long? = null,
    val editingType: String? = null,
    val sourceAccountId: Long? = null,
    val error: String? = null,
    val savedMessage: String? = null,
    val isLoading: Boolean = false,
    val isSaving: Boolean = false,
    val hasLoaded: Boolean = false,
    val hasServer: Boolean = true,
) {
    val isBusy: Boolean get() = isLoading || isSaving
    val canSave: Boolean get() = hasServer && !isBusy && accountId != null &&
        (!incomeMode || accounts.any { it.id == accountId && it.accountType == "bank" })
}

internal fun mapAccountHistoryItem(expense: Expense): AccountHistoryItem =
    AccountHistoryItem(
        id = expense.id,
        description = expense.description,
        amount = formatRupees(expense.amountPaise),
        date = formatAccountDate(expense.recordedAt),
        transactionType = when (expense.transactionType) {
            "card_payment" -> "Payment"
            "income" -> "Income"
            else -> "Expense"
        },
        categoryName = expense.categoryName,
        categoryColor = expense.categoryColor,
        tags = expense.tags,
    )

internal fun resolveSelectedAccountId(
    accounts: List<BankAccountRow>,
    accountsById: Map<Long, BankAccountRow>,
    currentId: Long?,
    incomeMode: Boolean,
    paymentMode: Boolean,
): Long? {
    fun matchesMode(row: BankAccountRow): Boolean = when {
        incomeMode -> row.accountType == "bank"
        paymentMode -> row.accountType == "credit_card"
        else -> true
    }
    return (accountsById[currentId]?.takeIf(::matchesMode) ?: accounts.firstOrNull(::matchesMode))?.id
}
