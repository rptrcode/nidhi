package com.nidhiwealth.accounts

import org.junit.Assert.assertEquals
import org.junit.Test

class AccountDetailLabelTest {
    @Test
    fun mapsTransactionTypeLabelsForBankAndCreditCardAccounts() {
        assertEquals("Income", accountTransactionTypeLabel("Income", "bank"))
        assertEquals("Expense", accountTransactionTypeLabel("Expense", "bank"))
        assertEquals("Payment", accountTransactionTypeLabel("Payment", "bank"))
        assertEquals("Payment", accountTransactionTypeLabel("Payment", "credit_card"))
        assertEquals("Purchase", accountTransactionTypeLabel("Expense", "credit_card"))
    }
}
