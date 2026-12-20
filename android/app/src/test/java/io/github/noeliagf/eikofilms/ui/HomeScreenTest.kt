package io.github.noeliagf.eikofilms.ui

import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.FakeCatalogRepository
import io.github.noeliagf.eikofilms.MainDispatcherRule
import io.github.noeliagf.eikofilms.api.models.HomeSection
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.title
import io.github.noeliagf.eikofilms.ui.home.HomeScreen
import io.github.noeliagf.eikofilms.ui.home.HomeViewModel
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.math.BigDecimal
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class HomeScreenTest {
    @get:Rule(order = 0) val main = MainDispatcherRule()
    @get:Rule(order = 1) val compose = createComposeRule()

    private val catalog = FakeCatalogRepository()
    private val opened = mutableListOf<UUID>()
    private var searchedByDescription = 0

    private fun show() {
        val viewModel = HomeViewModel(catalog)
        compose.setContent {
            HomeScreen(onOpenTitle = { opened += it }, onSearchByDescription = { searchedByDescription++ }, viewModel = viewModel)
        }
    }

    @Test
    fun `each section is a row of posters, and a tap opens the title`() {
        val celeste = title("Celeste", TitleType.GAME).copy(publicRating = BigDecimal("8.9"))
        catalog.homeSections = listOf(
            HomeSection("continue", "Continue", listOf(title("Severance", TitleType.SERIES))),
            HomeSection("popular_game", "Popular games", listOf(celeste)),
        )
        show()

        compose.onNodeWithText("Continue").assertExists()
        compose.onNodeWithText("Severance").assertExists()
        compose.onNodeWithText("Popular games").assertExists()
        compose.onNodeWithContentDescription("Rated 8.9 out of 10").assertExists()

        compose.onNodeWithText("Celeste").performClick()
        assertEquals(listOf(celeste.id), opened)
    }

    @Test
    fun `the mood box opens search by description`() {
        show()
        compose.onNodeWithText("Describe what you're in the mood for").performClick()
        assertEquals(1, searchedByDescription)
    }

    @Test
    fun `an empty catalog suggests searching`() {
        catalog.homeSections = emptyList()
        show()
        compose.onNodeWithText("Search for something you watched or played to get started.").assertExists()
    }

    @Test
    fun `an error offers a retry`() {
        catalog.failHome = true
        show()
        compose.onNodeWithText("Server unavailable").assertExists()

        catalog.failHome = false
        compose.onNodeWithText("Retry").performClick()
        compose.onNodeWithText("Popular movies").assertExists()
    }
}
