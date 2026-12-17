package io.github.noeliagf.eikofilms.ui

import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.title
import io.github.noeliagf.eikofilms.ui.title.EntryForm
import io.github.noeliagf.eikofilms.ui.title.FormStatus
import io.github.noeliagf.eikofilms.ui.title.LogEntrySheet
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class LogEntrySheetTest {
    @get:Rule val compose = createComposeRule()

    private var saved: EntryForm? = null
    private val movie = title("Dune")
    private val game = title("Hollow Knight", TitleType.GAME).copy(platforms = listOf("PC", "Nintendo Switch"))

    private fun show(title: io.github.noeliagf.eikofilms.api.models.TitleRead) =
        compose.setContent { LogEntrySheet(title, onDismiss = {}, onSave = { saved = it }) }

    private fun save() = compose.onNodeWithText("Save to diary").performScrollTo().performClick()

    @Test
    fun `a movie uses watch words and has no game fields`() {
        show(movie)
        compose.onNodeWithText("Log Dune").assertExists()
        compose.onNodeWithText("Watched").assertExists()
        compose.onNodeWithText("Watching").assertExists()
        compose.onNodeWithText("Hours played").assertDoesNotExist()
        compose.onNodeWithText("Platform").assertDoesNotExist()
    }

    @Test
    fun `the rating slider goes from no rating to a score`() {
        show(movie)
        compose.onNodeWithText("No rating").assertExists()
        compose.onNode(SemanticsMatcher.keyIsDefined(SemanticsProperties.ProgressBarRangeInfo))
            .performSemanticsAction(SemanticsActions.SetProgress) { it(9f) }

        compose.onNodeWithText("9 / 10").assertExists()
        save()
        assertEquals(9, saved?.rating)
        assertEquals(FormStatus.COMPLETED, saved?.status)
    }

    @Test
    fun `a game collects status, platform and hours`() {
        show(game)
        compose.onNodeWithText("Playing").performClick()
        compose.onNodeWithText("Started", substring = true).assertExists()
        compose.onNodeWithText("Nintendo Switch").performScrollTo().performClick()
        compose.onNodeWithText("Hours played").performScrollTo().performTextInput("27,5")
        save()

        val form = saved!!
        assertEquals(FormStatus.IN_PROGRESS, form.status)
        assertEquals("Nintendo Switch", form.platform)
        assertEquals("27,5", form.hoursPlayed)
        assertNull(form.rating)
    }

    @Test
    fun `invalid hours block saving`() {
        show(game)
        compose.onNodeWithText("Hours played").performScrollTo().performTextInput("lots")
        compose.onNodeWithText("Save to diary").performScrollTo().assertIsNotEnabled()
    }

    @Test
    fun `saving with defaults is allowed`() {
        show(movie)
        compose.onNodeWithText("Save to diary").performScrollTo().assertIsEnabled()
        save()
        assertEquals(FormStatus.COMPLETED, saved?.status)
    }
}
