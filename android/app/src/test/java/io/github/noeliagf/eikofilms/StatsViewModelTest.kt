package io.github.noeliagf.eikofilms

import io.github.noeliagf.eikofilms.api.models.MonthCount
import io.github.noeliagf.eikofilms.ui.stats.StatsViewModel
import io.github.noeliagf.eikofilms.ui.stats.averageRating
import io.github.noeliagf.eikofilms.ui.stats.breakdown
import io.github.noeliagf.eikofilms.ui.stats.monthLetter
import io.github.noeliagf.eikofilms.ui.stats.monthName
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test

class StatsViewModelTest {
    @get:Rule val main = MainDispatcherRule()
    private val repository = FakeStatsRepository()

    @Test
    fun `loads and selects the latest month`() {
        val viewModel = StatsViewModel(repository)
        assertEquals(repository.stats, viewModel.state.value.stats)
        assertEquals(11, viewModel.state.value.selectedMonth)

        viewModel.selectMonth(3)
        assertEquals(3, viewModel.state.value.selectedMonth)
    }

    @Test
    fun `an error can be retried`() {
        repository.failWith = "Server unavailable"
        val viewModel = StatsViewModel(repository)
        assertEquals("Server unavailable", viewModel.state.value.error)

        repository.failWith = null
        viewModel.load()
        assertNull(viewModel.state.value.error)
        assertEquals(2, repository.calls)
    }

    @Test
    fun `month labels and breakdowns read naturally`() {
        assertEquals("M", monthLetter("2026-03"))
        assertEquals("March 2026", monthName("2026-03"))
        assertEquals("1 movie, 2 series, 3 games", breakdown(MonthCount("2026-03", 1, 2, 3)))
        assertEquals("2 movies", breakdown(MonthCount("2026-03", 2, 0, 0)))
        assertEquals("nothing finished", breakdown(MonthCount("2026-03", 0, 0, 0)))
    }

    @Test
    fun `average rating weighs each rating by how often it was given`() {
        assertEquals(8.5, averageRating(stats(ratings = mapOf(10 to 1, 7 to 1)))!!, 0.001)
        assertEquals(9.0, averageRating(stats(ratings = mapOf(10 to 2, 7 to 1)))!!, 0.001)
        assertNull(averageRating(stats()))
    }
}
