package com.nidhiwealth.categories

import org.junit.Assert.assertEquals
import org.junit.Test

class CategoriesApiTest {
    @Test
    fun parseTagsInputNormalizesDeduplicatesAndCaps() {
        val parsed = parseTagsInput(" Bike , bike,  Fuel , , office , ")
        assertEquals(listOf("bike", "fuel", "office"), parsed)
    }

    @Test
    fun parseTagsInputHandlesBlankString() {
        assertEquals(emptyList<String>(), parseTagsInput("   , , "))
    }
}
