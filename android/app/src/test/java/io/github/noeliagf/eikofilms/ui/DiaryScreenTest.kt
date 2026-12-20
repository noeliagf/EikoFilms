package io.github.noeliagf.eikofilms.ui

import androidx.compose.ui.test.hasScrollToIndexAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.performScrollToIndex
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.FakeAuthRepository
import io.github.noeliagf.eikofilms.FakeDiaryRepository
import io.github.noeliagf.eikofilms.MainDispatcherRule
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.data.auth.Session
import io.github.noeliagf.eikofilms.entry
import io.github.noeliagf.eikofilms.ui.diary.DiaryScreen
import io.github.noeliagf.eikofilms.ui.diary.DiaryViewModel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class DiaryScreenTest {
    @get:Rule(order = 0) val main = MainDispatcherRule()
    @get:Rule(order = 1) val compose = createComposeRule()

    private val dune = entry("Dune")
    private val arrival = entry("Arrival")
    private val diary = FakeDiaryRepository(mutableListOf(dune, arrival))
    private val auth = FakeAuthRepository().apply { session.value = Session.LoggedIn("token") }

    private val opened = mutableListOf<UUID>()

    private fun show() {
        val viewModel = DiaryViewModel(diary, auth)
        compose.setContent { DiaryScreen(onOpenTitle = { opened += it }, viewModel = viewModel) }
    }

    /** Row order matches the repository's, so the first "More" button belongs to Dune. */
    private fun openDeleteDialogForDune() {
        compose.onAllNodesWithContentDescription("More")[0].performClick()
        compose.onNodeWithText("Delete").performClick()
        compose.onNodeWithText("\"Dune\" will be removed from your diary.").assertExists()
    }

    @Test
    fun `empty diary explains what to do`() {
        diary.entries.clear()
        show()
        compose.onNodeWithText("Nothing here yet. Search for something you've watched or played and log it.").assertExists()
    }

    @Test
    fun `deleting asks first, then removes the entry`() {
        show()
        compose.onNodeWithText("Dune").assertExists()
        openDeleteDialogForDune()

        compose.onNodeWithText("Delete").performClick()

        compose.onNodeWithText("Dune").assertDoesNotExist()
        compose.onNodeWithText("Arrival").assertExists()
        assertEquals(listOf(arrival), diary.entries)
    }

    @Test
    fun `cancel keeps the entry`() {
        show()
        openDeleteDialogForDune()
        compose.onNodeWithText("Cancel").performClick()

        compose.onNodeWithText("Delete entry?").assertDoesNotExist()
        compose.onNodeWithText("Dune").assertExists()
        assertEquals(2, diary.entries.size)
    }

    @Test
    fun `a failed delete puts the entry back and says why`() {
        diary.failDelete = true
        show()
        openDeleteDialogForDune()
        compose.onNodeWithText("Delete").performClick()

        compose.onNodeWithText("Dune").assertExists()
        compose.onNodeWithText("Server error").assertExists()
    }

    @Test
    fun `tapping an entry opens its title`() {
        show()
        compose.onNodeWithText("Arrival").performClick()
        assertEquals(listOf(arrival.title.id), opened)
    }

    @Test
    fun `the type filter asks for that type only`() {
        diary.entries += entry("Hollow Knight", TitleType.GAME)
        show()
        compose.onNodeWithText("Games").performClick()

        compose.onNodeWithText("Hollow Knight").assertExists()
        compose.onNodeWithText("Dune").assertDoesNotExist()
        assertEquals(TitleType.GAME, diary.listCalls.last().first)
    }

    @Test
    fun `scrolling to the end loads the next page`() {
        diary.entries = MutableList(40) { entry("Entry ${it + 1}") }
        show()
        compose.onNodeWithText("Entry 40").assertDoesNotExist()

        compose.onNode(hasScrollToIndexAction()).performScrollToIndex(29)
        compose.onNode(hasScrollToIndexAction()).performScrollToNode(hasText("Entry 40"))

        compose.onNodeWithText("Entry 40").assertExists()
        assertTrue(diary.listCalls.any { it.second == 30 })
    }

    @Test
    fun `log out ends the session`() {
        show()
        compose.onNodeWithContentDescription("Log out").performClick()
        assertTrue(auth.session.value is Session.LoggedOut)
    }
}
