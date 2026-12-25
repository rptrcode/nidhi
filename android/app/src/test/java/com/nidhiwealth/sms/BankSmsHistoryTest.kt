package com.nidhiwealth.sms

import java.util.Calendar
import java.util.TimeZone
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class BankSmsHistoryTest {
    @Test
    fun deletingAccountMakesOnlyItsImportedAlertsEligibleForRescan() {
        val imported = setOf("deleted-account-receipt", "other-account-receipt")
        val afterDeletion = importedReceiptsAfterAccountDeletion(
            imported, listOf("deleted-account-receipt"),
        )

        assertTrue(shouldStageHistoryReceipt("deleted-account-receipt", emptySet(), afterDeletion))
        assertFalse(shouldStageHistoryReceipt("other-account-receipt", emptySet(), afterDeletion))
        assertFalse(shouldStageHistoryReceipt("queued-receipt", setOf("queued-receipt"), afterDeletion))
    }

    @Test
    fun rescanReconcilesImportedMarkersForAccountsDeletedBeforeTheFix() {
        val imported = setOf("deleted-account-receipt", "other-account-receipt")
        val scanned = imported
        val recordedOnServer = setOf("other-account-receipt")
        val stale = importedReceiptsMissingFromServer(scanned, recordedOnServer)
        val afterReconciliation = importedReceiptsAfterAccountDeletion(imported, stale)

        assertTrue(shouldStageHistoryReceipt("deleted-account-receipt", emptySet(), afterReconciliation))
        assertFalse(shouldStageHistoryReceipt("other-account-receipt", emptySet(), afterReconciliation))
    }

    @Test
    fun suggestsCreditCardAtGroupLevelWhenNoAccountMatchesItsSuffix() {
        assertEquals("AXIS Bank Credit Card 7131", suggestedAccountNameForAlert("AXIS", "7131", "credit_card"))
        assertNull(suggestedAccountNameForAlert("AXIS", "713", "credit_card"))
    }

    @Test
    fun dateRangeIncludesBothLocalCalendarDates() {
        val zone = TimeZone.getDefault()
        val start = localMillis(2026, Calendar.JANUARY, 4)
        val lastMoment = localMillis(2026, Calendar.JANUARY, 5, 23, 59, 59)
        val nextDay = localMillis(2026, Calendar.JANUARY, 6)

        val range = SmsDateRange.parse("04/01/26", "05/01/26")

        assertNotNull(range)
        assertEquals(start, range!!.startMillis)
        assertEquals(localMillis(2026, Calendar.JANUARY, 6), range.endExclusiveMillis)
        assert(lastMoment < range.endExclusiveMillis)
        assert(nextDay >= range.endExclusiveMillis)
        assertEquals(zone, TimeZone.getDefault())
        assertEquals("04/01/26", formatSmsDate(start))
        assertEquals("04/01", formatSmsAlertDate(start))
    }

    @Test
    fun rejectsInvalidAndReversedDates() {
        assertNull(SmsDateRange.parse("29/02/26", "01/03/26"))
        assertNull(SmsDateRange.parse("02/01/26", "01/01/26"))
        assertNull(SmsDateRange.parse("2/01/26", "02/01/26"))
        assertNull(SmsDateRange.parse("2026-01-02", "2026-01-03"))
    }

    @Test
    fun filtersUnsupportedMessagesAndPreservesReceivedTime() {
        val receivedAt = 1_766_000_000_000L
        val results = parseSmsInboxRows(
            listOf(
                SmsInboxRow("VM-HDFCBK-S", "Rs. 125.50 debited from A/C XX4521", receivedAt),
                SmsInboxRow("VM-OTHER", "Rs 250 debited from account 1122", receivedAt + 1),
                SmsInboxRow("VM-AXISBK", "OTP Rs 125.50 debited from A/C XX4521", receivedAt + 2),
            ),
            receiptFactory = { "fixture-receipt" },
        )

        assertEquals(1, results.size)
        assertEquals(12_550L, results.single().amountPaise)
        assertEquals("4521", results.single().suffix)
        assertEquals("HDFC", results.single().bank)
        assertEquals(receivedAt, results.single().receivedAtMillis)
        assertEquals(false, results.single().autoPending)
    }

    @Test
    fun capturesAxisCardPurchaseFromHistoryUsingCardSuffix() {
        val result = parseSmsInboxRows(
            listOf(SmsInboxRow(
                "VM-AXISBK-S",
                "Spent INR 220 using Axis Bank Credit Card no. XX7131 on 23-12-26 at Merchant. " +
                    "Avl limit INR 572642.14. Not you? SMS BLOCK 7131",
                1_766_000_000_000L,
            )),
            receiptFactory = { "fixture-receipt" },
        ).single()

        assertEquals(22_000L, result.amountPaise)
        assertEquals("7131", result.suffix)
        assertEquals("AXIS", result.bank)
        assertEquals("credit_card", result.accountType)
        assertEquals("Merchant", result.description)
        assertEquals(false, result.autoPending)
    }

    @Test
    fun capturesSbiCardPurchaseFromHistoryUsingCardSuffix() {
        val result = parseSmsInboxRows(
            listOf(SmsInboxRow(
                "VM-SBICRD-S",
                "Rs.790.00 spent on your SBI Credit Card ending 5529 at AMAZONPAYINDIAPRIVA " +
                    "on 19/12/26. Trxn. not done by you? Report at https\\://sbicard.com/Dispute",
                1_766_000_000_000L,
            )),
            receiptFactory = { "fixture-receipt" },
        ).single()

        assertEquals(79_000L, result.amountPaise)
        assertEquals("5529", result.suffix)
        assertEquals("SBI", result.bank)
        assertEquals("credit_card", result.accountType)
        assertEquals("AMAZONPAYINDIAPRIVA", result.description)
    }

    @Test
    fun detectsAxisStatementAndExtractsDueAmounts() {
        val result = parseSmsHistoryRows(
            listOf(SmsInboxRow(
                "VM-AXISBK-S",
                "Your statement for Axis Bank Credit Card no. XX7131 is generated.\n" +
                    "Due on: 11-01-27\nTotal amt: INR  Dr. 18424.54\n" +
                    "Min amt due: INR  Dr. 1572.00\nPay at axis.bank.in/ccpaynow\n" +
                    "To view fees & charges: axis.bank.in/kfs\n" +
                    "To view/download statement: https://ccm.axis.bank.in/AXISBK/B3Pepqs0",
                1_800_000_000_000L,
            )),
            receiptFactory = { "c".repeat(64) },
        )

        assertEquals(0, result.transactions.size)
        val reminder = result.statements.single()
        assertEquals("AXIS", reminder.bank)
        assertEquals("7131", reminder.suffix)
        assertEquals("2027-01-11", reminder.dueDate)
        assertEquals(1_842_454L, reminder.totalAmountPaise)
        assertEquals(157_200L, reminder.minimumAmountPaise)
    }

    @Test
    fun detectsSecondAxisStatementAndRejectsInvalidDueDate() {
        val message = "Your statement for Axis Bank Credit Card no. XX9824 is generated. " +
            "Due on: 06-01-27 Total amt: INR Dr. 3887.92 Min amt due: INR Dr. 100.00"
        val result = parseSmsHistoryRows(
            listOf(SmsInboxRow("VM-AXISBK-S", message, 1L)),
            receiptFactory = { "d".repeat(64) },
        )
        assertEquals("9824", result.statements.single().suffix)
        assertEquals("2027-01-06", result.statements.single().dueDate)
        assertEquals(388_792L, result.statements.single().totalAmountPaise)
        assertEquals(10_000L, result.statements.single().minimumAmountPaise)

        val invalid = captureStatementReminder(
            message.replace("06-01-27", "31-02-27"), { "e".repeat(64) },
        )
        assertNull(invalid)
    }

    @Test
    fun queuesHdfcSalaryCreditAsReviewableIncome() {
        val result = parseSmsInboxRows(
            listOf(SmsInboxRow(
                "VM-HDFCBK-S",
                "Update! INR 3,26,050.00 deposited in HDFC Bank A/c XX8279 on 24-DEC-26 " +
                    "for NEFT Cr-CHAS0INBX01-Salary for DEC 2026 CISCO SYSTEMS (INDIA) PRIVATE " +
                    "-Puttaraju Rangaramaiah-CHASH00069702982.Avl bal INR 3,29,511.86. " +
                    "Cheque deposits in A/C are subject to clearing",
                1_766_592_000_000L,
            )),
            receiptFactory = { "f".repeat(64) },
        ).single()

        assertEquals(32_605_000L, result.amountPaise)
        assertEquals("8279", result.suffix)
        assertEquals("HDFC", result.bank)
        assertEquals("income", result.transactionType)
        assertEquals("2026-12-24", result.transactionDate)
        assertEquals("Salary for DEC 2026 CISCO SYSTEMS (INDIA) PRIVATE", result.description)
        assertEquals(false, result.autoPending)
    }

    @Test
    fun queuesHdfcNeftCreditAsReviewableIncome() {
        val result = parseSmsInboxRows(
            listOf(SmsInboxRow(
                "VM-HDFCBK-S",
                "Update! INR 28,707.85 deposited in HDFC Bank A/c XX8279 on 22-JUL-25 " +
                    "for NEFT Cr-CITI0100000-RTGS FTU PAYLINK P32 TRANSIT AC-PUTTARAJU " +
                    "RANGARAMAIAH-CITIN52025072296734638.Avl bal INR 47,023.22. " +
                    "Cheque deposits in A/C are subject to clearing",
                1L,
            )),
            receiptFactory = { "b".repeat(64) },
        ).single()

        assertEquals(2_870_785L, result.amountPaise)
        assertEquals("8279", result.suffix)
        assertEquals("HDFC", result.bank)
        assertEquals("income", result.transactionType)
        assertEquals("2025-07-22", result.transactionDate)
        assertEquals("Bank income", result.description)
        assertEquals(false, result.autoPending)
    }

    @Test
    fun queuesHdfcRtgsPaymentForExplicitSourceAccountReview() {
        val result = parseSmsInboxRows(
            listOf(SmsInboxRow(
                "VM-HDFCBK-S",
                "RTGS Money Deposited\\~INR 9,95,212.00\\~To VIDHATRI MOTORS PRIVATE LIMITED" +
                    "\\~Txn No: HDFCR52026050755031727\\~On 07-05-2026 at 12:05:55\\~-HDFC Bank",
                1L,
            )),
            receiptFactory = { "a".repeat(64) },
        ).single()

        assertEquals(99_521_200L, result.amountPaise)
        assertEquals("", result.suffix)
        assertEquals("HDFC", result.bank)
        assertEquals("expense", result.transactionType)
        assertEquals("2026-05-07", result.transactionDate)
        assertEquals("VIDHATRI MOTORS PRIVATE LIMITED", result.description)
        assertEquals(false, result.autoPending)
    }

    @Test
    fun queuesCitiAtmWithdrawalAsBankExpense() {
        val candidate = captureBankDebit(
            "Rs.10000 withdrawn via ATM from a/c XX5804. The balance is now Rs.17676.41. " +
                "NonCiti ATM usage this month: Metro 8, NonMetro 0. Charges as per TnC.",
            "CITI-S",
        ) { "c".repeat(64) }

        assertNotNull(candidate)
        assertEquals(1_000_000L, candidate?.amountPaise)
        assertEquals("5804", candidate?.suffix)
        assertNull(candidate?.bank)
        assertEquals("expense", candidate?.transactionType)
        assertEquals("ATM cash withdrawal", candidate?.description)
    }

    @Test
    fun ignoresCitiBalanceSnapshotAndLeavesInterAccountImpsForTransferSupport() {
        val balance = captureBankDebit(
            "As on 19-MAY-2022, balance in your Citibank account No. XXXXXX5804 is Rs 64061.17. " +
                "You can withdraw upto Rs 64061.17.",
            "CITI-S",
        )
        val transfer = captureBankDebit(
            "Your a/c no.XXXXXX5804 is debited for Rs.40000.00 on 18-04-22 and " +
                "a/c XXXXXXXXXXX279 credited (IMPS Ref no 210818887670). - Citi",
            "CITI-S",
        )

        assertNull(balance)
        assertNull(transfer)
    }

    private fun localMillis(
        year: Int,
        month: Int,
        day: Int,
        hour: Int = 0,
        minute: Int = 0,
        second: Int = 0,
    ): Long = Calendar.getInstance().apply {
        clear()
        set(year, month, day, hour, minute, second)
    }.timeInMillis
}
