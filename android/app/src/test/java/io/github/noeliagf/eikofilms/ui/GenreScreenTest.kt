package io.github.noeliagf.eikofilms.ui

import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.lifecycle.SavedStateHandle
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.FakeCatalogRepository
import io.github.noeliagf.eikofilms.MainDispatcherRule
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.title
import io.github.noeliagf.eikofilms.ui.genre.GenreScreen
import io.github.noeliagf.eikofilms.ui.genre.GenreViewModel
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class GenreScreenTest {
    @get:Rule(order = 0) val main = MainDispatcherRule()
    @get:Rule(order = 1) val compose = createComposeRule()

    private val rpg = "Role-playing (RPG)"
    private val eldenRing = title("Elden Ring", TitleType.GAME).copy(genres = listOf(rpg, "Adventure"))
    private val catalog = FakeCatalogRepository().apply {
        titles.clear()
        titles += eldenRing
        titles += title("Dungeons & Dragons", TitleType.MOVIE).copy(genres = listOf(rpg))
    }
    private val opened = mutableListOf<UUID>()
    private var wentBack = false

    private fun show(genre: String = rpg, type: String? = "game") {
        val viewModel = GenreViewModel(SavedStateHandle(mapOf("genre" to genre, "type" to type)), catalog)
        compose.setContent { GenreScreen(onBack = { wentBack = true }, onOpenTitle = { opened += it }, viewModel = viewModel) }
    }

    @Test
    fun `shows the genre's titles and opens one`() {
        show()
        compose.onNodeWithText(rpg).assertExists() // the screen's title
        compose.onNodeWithText("Dungeons & Dragons").assertDoesNotExist() // games only
        compose.onNodeWithText("Elden Ring").performClick()
        assertEquals(listOf(eldenRing.id), opened)
    }

    @Test
    fun `the type filter widens the list`() {
        show()
        compose.onNodeWithText("All").performClick()
        compose.onNodeWithText("Dungeons & Dragons").assertExists()
        compose.onNodeWithText("Elden Ring").assertExists()
    }

    @Test
    fun `an empty genre says so`() {
        show(genre = "Visual Novel")
        compose.onNodeWithText("No well-known titles in Visual Novel yet.").assertExists()
    }

    @Test
    fun `a failure offers a retry that works`() {
        catalog.failGenre = true
        show()
        compose.onNodeWithText("Catalog unavailable").assertExists()
        catalog.failGenre = false
        compose.onNodeWithText("Retry").performClick()
        compose.onNodeWithText("Elden Ring").assertExists()
    }

    @Test
    fun `back goes back`() {
        show()
        compose.onNodeWithContentDescription("Back").performClick()
        assertEquals(true, wentBack)
    }
}
