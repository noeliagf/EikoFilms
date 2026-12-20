package io.github.noeliagf.eikofilms.ui

import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.FakeWatchlistRepository
import io.github.noeliagf.eikofilms.MainDispatcherRule
import io.github.noeliagf.eikofilms.ui.watchlist.WatchlistScreen
import io.github.noeliagf.eikofilms.ui.watchlist.WatchlistViewModel
import io.github.noeliagf.eikofilms.watchlistItem
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class WatchlistScreenTest {
    @get:Rule(order = 0) val main = MainDispatcherRule()
    @get:Rule(order = 1) val compose = createComposeRule()

    private val severance = watchlistItem("Severance", note = "Season 2 first")
    private val watchlist = FakeWatchlistRepository(mutableListOf(severance))
    private val opened = mutableListOf<UUID>()

    private fun show() {
        val viewModel = WatchlistViewModel(watchlist)
        compose.setContent { WatchlistScreen(onOpenTitle = { opened += it }, viewModel = viewModel) }
    }

    @Test
    fun `lists titles with their note and opens one on tap`() {
        show()
        compose.onNodeWithText("Season 2 first").assertExists()
        compose.onNodeWithText("Severance").performClick()
        assertEquals(listOf(severance.title.id), opened)
    }

    @Test
    fun `remove takes the title off the list`() {
        show()
        compose.onNodeWithContentDescription("Remove from watchlist").performClick()

        compose.onNodeWithText("Severance").assertDoesNotExist()
        compose.onNodeWithText("Your watchlist is empty. Add titles from their detail page.").assertExists()
        assertTrue(watchlist.items.isEmpty())
    }

    @Test
    fun `a failed remove puts the title back and says why`() {
        watchlist.failRemove = true
        show()
        compose.onNodeWithContentDescription("Remove from watchlist").performClick()

        compose.onNodeWithText("Severance").assertExists()
        compose.onNodeWithText("Server error").assertExists()
    }

    @Test
    fun `a load error offers a retry`() {
        watchlist.failList = true
        show()
        compose.onNodeWithText("Server unavailable").assertExists()

        watchlist.failList = false
        compose.onNodeWithText("Retry").performClick()
        compose.onNodeWithText("Severance").assertExists()
    }
}
