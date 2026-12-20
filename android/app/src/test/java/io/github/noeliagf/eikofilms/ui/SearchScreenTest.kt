package io.github.noeliagf.eikofilms.ui

import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.lifecycle.SavedStateHandle
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.FakeCatalogRepository
import io.github.noeliagf.eikofilms.MainDispatcherRule
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.ui.search.SearchScreen
import io.github.noeliagf.eikofilms.ui.search.SearchViewModel
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class SearchScreenTest {
    @get:Rule(order = 0) val main = MainDispatcherRule()
    @get:Rule(order = 1) val compose = createComposeRule()

    private val catalog = FakeCatalogRepository()
    private val opened = mutableListOf<UUID>()

    private fun show() {
        val viewModel = SearchViewModel(catalog, SavedStateHandle())
        compose.setContent { SearchScreen(onOpenTitle = { opened += it }, viewModel = viewModel) }
    }

    /** The ViewModel waits for typing to pause (debounce): skip that wait in virtual time. */
    private fun typeAndWait(text: String) {
        compose.onNodeWithText("Movies, series or games").performTextInput(text)
        main.dispatcher.scheduler.advanceUntilIdle()
        compose.waitForIdle()
    }

    @Test
    fun `typing shows movies, series and games, and a tap opens the title`() {
        show()
        compose.onNodeWithText("cozy farming game").assertExists()

        typeAndWait("dune")
        compose.onNodeWithText("Dune").assertExists()
        compose.onNodeWithText("Dune: Prophecy").assertExists()
        compose.onNodeWithText("Dune: Awakening").performClick()

        assertEquals(listOf(catalog.titles.first { it.type == TitleType.GAME }.id), opened)
    }

    @Test
    fun `type filter narrows the results`() {
        show()
        typeAndWait("dune")
        compose.onNodeWithText("Games").performClick()
        main.dispatcher.scheduler.advanceUntilIdle()

        compose.onNodeWithText("Dune: Awakening").assertExists()
        compose.onNodeWithText("Dune: Prophecy").assertDoesNotExist()
        assertEquals("dune" to TitleType.GAME, catalog.searches.last())
    }

    @Test
    fun `an error offers a retry that searches again`() {
        catalog.fail = true
        show()
        typeAndWait("dune")
        compose.onNodeWithText("Catalog unavailable").assertExists()

        catalog.fail = false
        compose.onNodeWithText("Retry").performClick()
        main.dispatcher.scheduler.advanceUntilIdle()

        compose.onNodeWithText("Dune").assertExists()
    }

    @Test
    fun `no results says so`() {
        show()
        typeAndWait("zelda")
        compose.onNodeWithText("Nothing found for \"zelda\".").assertExists()
    }

    @Test
    fun `a suggestion switches to description mode and shows what it found`() {
        show()
        compose.onNodeWithText("mind-bending sci-fi movie").performClick()
        main.dispatcher.scheduler.advanceUntilIdle()
        compose.waitForIdle()

        assertEquals(listOf("mind-bending sci-fi movie" to null), catalog.discovers)
        compose.onNodeWithText("Dune: Prophecy").assertExists()
        compose.onNodeWithText("cozy farming game").assertDoesNotExist()
    }

    @Test
    fun `the public rating shows next to a result`() {
        catalog.titles[0] = catalog.titles[0].copy(publicRating = java.math.BigDecimal("8.04"))
        show()
        typeAndWait("dune")
        compose.onNodeWithContentDescription("Rated 8.0 out of 10").assertExists()
    }
}
