package com.nidhiwealth.core

import org.junit.Assert.assertEquals
import org.junit.Test

class DateFormattingTest {
    @Test
    fun formatsIsoLedgerDateAsDayMonthTwoDigitYear() {
        assertEquals("24/12/26", formatAccountDate("2026-12-24T14:05:00.000Z"))
    }

    @Test
    fun returnsPlaceholderWhenLedgerDateIsInvalid() {
        assertEquals("—", formatAccountDate("2026-02-30T14:05:00.000Z"))
        assertEquals("—", formatAccountDate("not-a-date"))
    }
}
