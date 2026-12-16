package io.github.noeliagf.eikofilms

import io.github.noeliagf.eikofilms.data.network.errorMessage
import io.github.noeliagf.eikofilms.ui.title.EntryForm
import io.github.noeliagf.eikofilms.ui.title.FormStatus
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class ApiCallTest {
    @Test
    fun `uses the API's detail message`() {
        assertEquals("Email already registered", errorMessage(409, """{"detail":"Email already registered"}"""))
    }

    @Test
    fun `uses the first validation error message`() {
        val body = """{"detail":[{"loc":["body","rating"],"msg":"Input should be less than or equal to 10","type":"x"}]}"""
        assertEquals("Input should be less than or equal to 10", errorMessage(422, body))
    }

    @Test
    fun `falls back to a generic message`() {
        assertEquals("Server error. Please try again later.", errorMessage(502, "<html>Bad gateway</html>"))
        assertEquals("Not found.", errorMessage(404, null))
    }
}

class EntryFormTest {
    private val day = LocalDate.of(2026, 12, 16)

    @Test
    fun `the date is the start date only while in progress`() {
        val watching = EntryForm(status = FormStatus.IN_PROGRESS, date = day)
        assertEquals(day, watching.startedOn)
        assertNull(watching.finishedOn)

        val watched = EntryForm(status = FormStatus.COMPLETED, date = day)
        assertNull(watched.startedOn)
        assertEquals(day, watched.finishedOn)
    }

    @Test
    fun `hours accept a comma and reject nonsense`() {
        assertTrue(EntryForm(hoursPlayed = "").isValid)
        assertTrue(EntryForm(hoursPlayed = "12,5").isValid)
        assertFalse(EntryForm(hoursPlayed = "lots").isValid)
        assertFalse(EntryForm(hoursPlayed = "-3").isValid)
    }
}
