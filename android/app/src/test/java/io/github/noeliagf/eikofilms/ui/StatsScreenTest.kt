package io.github.noeliagf.eikofilms.ui

import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.click
import androidx.compose.ui.test.performTouchInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.FakeStatsRepository
import io.github.noeliagf.eikofilms.MainDispatcherRule
import io.github.noeliagf.eikofilms.api.models.MonthCount
import io.github.noeliagf.eikofilms.stats
import io.github.noeliagf.eikofilms.ui.stats.StatsScreen
import io.github.noeliagf.eikofilms.ui.stats.StatsViewModel
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class StatsScreenTest {
    @get:Rule(order = 0) val main = MainDispatcherRule()
    @get:Rule(order = 1) val compose = createComposeRule()

    private val months = (1..12).map { MonthCount("2026-%02d".format(it), 0, 0, 0) }.toMutableList().apply {
        this[0] = MonthCount("2026-01", 2, 1, 0)
        this[11] = MonthCount("2026-12", 0, 0, 1)
    }
    private val repository = FakeStatsRepository(
        stats(months = months, ratings = mapOf(9 to 2, 6 to 1), completed = Triple(2, 1, 1), movieMinutes = 300),
    )

    private fun show() {
        val viewModel = StatsViewModel(repository)
        compose.setContent { StatsScreen(onBack = {}, viewModel = viewModel) }
    }

    private fun tile(value: String, label: String) = hasText(value) and hasText(label)

    @Test
    fun `headline numbers`() {
        show()
        compose.onNode(tile("4", "titles finished")).assertExists()
        compose.onNode(tile("5 h", "of movies")).assertExists() // 300 minutes
        compose.onNode(tile("12 h", "played")).assertExists() // 12.5 h, whole hours
        compose.onNode(tile("3", "on your watchlist")).assertExists()
    }

    @Test
    fun `without movie runtimes the tile shows the average rating instead`() {
        repository.stats = repository.stats.copy(movieMinutesWatched = 0)
        show()
        compose.onNodeWithText("0 h").assertDoesNotExist()
        compose.onNode(tile("8.0", "average rating")).assertExists() // (9 + 9 + 6) / 3
    }

    @Test
    fun `the latest month is described, and tapping another describes that one`() {
        show()
        compose.onNodeWithText("December 2026: 1 game").assertExists()

        // Twelve equal slots: the first one is January.
        compose.onNodeWithContentDescription("Finished per month", substring = true)
            .performTouchInput { click(androidx.compose.ui.geometry.Offset(width / 24f, height / 3f)) }
        compose.onNodeWithText("January 2026: 2 movies, 1 series").assertExists()
    }

    @Test
    fun `every chart carries its values for screen readers`() {
        show()
        compose.onNodeWithContentDescription("January 2026: 2 movies, 1 series", substring = true).assertExists()
        compose.onNodeWithContentDescription("9: 2", substring = true).performScrollTo()
        compose.onNodeWithContentDescription("Movies: 2; Series: 1; Games: 1", substring = true).assertExists()
        compose.onNodeWithContentDescription("Science Fiction: 2", substring = true).assertExists()
    }

    @Test
    fun `an empty diary says how to get stats`() {
        repository.stats = stats()
        show()
        compose.onNodeWithText("Log something you watched or played to see your stats here.").assertExists()
    }

    @Test
    fun `an error offers a retry`() {
        repository.failWith = "Server unavailable"
        show()
        compose.onNodeWithText("Server unavailable").assertExists()

        repository.failWith = null
        compose.onNodeWithText("Retry").performClick()
        compose.onNodeWithText("Finished per month").assertExists()
    }
}
