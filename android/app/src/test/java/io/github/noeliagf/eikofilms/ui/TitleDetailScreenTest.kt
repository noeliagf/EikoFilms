package io.github.noeliagf.eikofilms.ui

import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.lifecycle.SavedStateHandle
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.FakeCatalogRepository
import io.github.noeliagf.eikofilms.FakeDiaryRepository
import io.github.noeliagf.eikofilms.FakeWatchlistRepository
import io.github.noeliagf.eikofilms.MainDispatcherRule
import io.github.noeliagf.eikofilms.api.models.EntryStatus
import io.github.noeliagf.eikofilms.api.models.TitleRead
import io.github.noeliagf.eikofilms.api.models.TitleSummary
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.api.models.WatchlistItemRead
import io.github.noeliagf.eikofilms.title
import io.github.noeliagf.eikofilms.ui.title.TitleDetailScreen
import io.github.noeliagf.eikofilms.ui.title.TitleDetailViewModel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.math.BigDecimal
import java.time.LocalDate
import java.time.OffsetDateTime
import java.util.UUID

/** The core flow: open a title, log it, manage the watchlist. Checks what reaches the API. */
@RunWith(AndroidJUnit4::class)
class TitleDetailScreenTest {
    @get:Rule(order = 0) val main = MainDispatcherRule()
    @get:Rule(order = 1) val compose = createComposeRule()

    private val game = title("Hollow Knight", TitleType.GAME).copy(platforms = listOf("PC", "Nintendo Switch"))
    private val movie = title("Arrival")
    private val catalog = FakeCatalogRepository().apply { titles += listOf(game, movie) }
    private val diary = FakeDiaryRepository()
    private val watchlist = FakeWatchlistRepository()

    private fun show(title: TitleRead) = show(title.id)

    private fun show(id: UUID) {
        val handle = SavedStateHandle(mapOf("titleId" to id.toString()))
        val viewModel = TitleDetailViewModel(handle, catalog, diary, watchlist)
        compose.setContent { TitleDetailScreen(onBack = {}, viewModel = viewModel) }
    }

    private fun inWatchlist(title: TitleRead) =
        watchlist.items.add(WatchlistItemRead(TitleSummary(title.id, title.type, title.title, title.year, null), 0, null, OffsetDateTime.now()))

    @Test
    fun `logging a game sends status, start date, platform and hours as a number`() {
        show(game)
        compose.onNodeWithText("Log it").performClick()
        compose.onNodeWithText("Playing").performClick()
        compose.onNodeWithText("Nintendo Switch").performScrollTo().performClick()
        compose.onNodeWithText("Hours played").performScrollTo().performTextInput("27,5")
        compose.onNodeWithText("Save to diary").performScrollTo().performClick()

        val sent = diary.created.single()
        assertEquals(game.id, sent.titleId)
        assertEquals(EntryStatus.IN_PROGRESS, sent.status)
        assertEquals(LocalDate.now(), sent.startedOn)
        assertNull(sent.finishedOn)
        assertEquals("Nintendo Switch", sent.platform)
        assertEquals(0, BigDecimal("27.5").compareTo(sent.hoursPlayed))
        assertNull(sent.review)
        compose.onNodeWithText("Saved to your diary").assertExists()
    }

    @Test
    fun `logging a movie as watched sends the finish date and a trimmed review`() {
        show(movie)
        compose.onNodeWithText("Log it").performClick()
        compose.onNodeWithText("Review (optional)").performScrollTo().performTextInput("  Loved it  ")
        compose.onNodeWithText("Save to diary").performScrollTo().performClick()

        val sent = diary.created.single()
        assertEquals(EntryStatus.COMPLETED, sent.status)
        assertNull(sent.startedOn)
        assertEquals(LocalDate.now(), sent.finishedOn)
        assertEquals("Loved it", sent.review)
        assertNull(sent.hoursPlayed)
        assertNull(sent.platform)
    }

    @Test
    fun `finishing a title takes it off the watchlist button`() {
        inWatchlist(movie)
        show(movie)
        compose.onNodeWithText("In watchlist").assertExists()

        compose.onNodeWithText("Log it").performClick()
        compose.onNodeWithText("Save to diary").performScrollTo().performClick()

        compose.onNodeWithText("Watchlist").assertExists()
    }

    @Test
    fun `a rejected entry shows the server's reason`() {
        diary.failCreate = true
        show(movie)
        compose.onNodeWithText("Log it").performClick()
        compose.onNodeWithText("Save to diary").performScrollTo().performClick()

        compose.onNodeWithText("Rating must be between 1 and 10").assertExists()
    }

    @Test
    fun `the watchlist button adds and removes`() {
        show(movie)
        compose.onNodeWithText("Watchlist").performClick()
        assertEquals(listOf(movie.id), watchlist.added)
        compose.onNodeWithText("In watchlist").assertExists()
        compose.onNodeWithText("Added to your watchlist").assertExists()

        compose.onNodeWithText("In watchlist").performClick()
        assertTrue(watchlist.items.none { it.title.id == movie.id })
        compose.onNodeWithText("Watchlist").assertExists()
    }

    @Test
    fun `an unknown title offers a retry`() {
        show(UUID.randomUUID())
        compose.onNodeWithText("Not found").assertExists()
        compose.onNodeWithText("Retry").assertExists()
    }

    @Test
    fun `more like this opens another title`() {
        val similar = title("Interstellar")
        catalog.similarTitles = listOf(similar)
        val opened = mutableListOf<UUID>()
        val viewModel = TitleDetailViewModel(SavedStateHandle(mapOf("titleId" to movie.id.toString())), catalog, diary, watchlist)
        compose.setContent { TitleDetailScreen(onBack = {}, onOpenTitle = { opened += it }, viewModel = viewModel) }

        compose.onNodeWithText("More like this").performScrollTo().assertExists()
        compose.onNodeWithText("Interstellar").performScrollTo().performClick()
        assertEquals(listOf(similar.id), opened)
    }

    @Test
    fun `if similar titles fail the page still loads, without the row`() {
        catalog.failSimilar = true
        show(movie)
        compose.onNodeWithText("Arrival").assertExists()
        compose.onNodeWithText("More like this").assertDoesNotExist()
    }

    @Test
    fun `the public rating shows with its number of votes`() {
        catalog.titles[catalog.titles.indexOf(movie)] = movie.copy(publicRating = BigDecimal("7.6"), ratingCount = 19000)
        show(movie)
        compose.onNodeWithContentDescription("Rated 7.6 out of 10").assertExists()
        compose.onNodeWithText("(19000 votes)").assertExists()
    }

    @Test
    fun `a genre opens the list of that genre, for the same type`() {
        val rpg = game.copy(genres = listOf("Role-playing (RPG)", "Adventure"))
        catalog.titles[catalog.titles.indexOf(game)] = rpg
        val opened = mutableListOf<Pair<String, TitleType>>()
        val viewModel = TitleDetailViewModel(SavedStateHandle(mapOf("titleId" to game.id.toString())), catalog, diary, watchlist)
        compose.setContent {
            TitleDetailScreen(onBack = {}, onOpenGenre = { genre, type -> opened += genre to type }, viewModel = viewModel)
        }

        compose.onNodeWithText("Role-playing (RPG)").performScrollTo().performClick()
        assertEquals(listOf("Role-playing (RPG)" to TitleType.GAME), opened)
    }
}
