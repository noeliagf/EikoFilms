package io.github.noeliagf.eikofilms.ui

import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.FakeAssistantRepository
import io.github.noeliagf.eikofilms.MainDispatcherRule
import io.github.noeliagf.eikofilms.api.models.Recommendation
import io.github.noeliagf.eikofilms.chatResponse
import io.github.noeliagf.eikofilms.title
import io.github.noeliagf.eikofilms.ui.assistant.AssistantScreen
import io.github.noeliagf.eikofilms.ui.assistant.AssistantViewModel
import io.github.noeliagf.eikofilms.ui.assistant.withBold
import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class AssistantScreenTest {
    @get:Rule(order = 0) val main = MainDispatcherRule()
    @get:Rule(order = 1) val compose = createComposeRule()

    private val assistant = FakeAssistantRepository()
    private val opened = mutableListOf<UUID>()

    private fun show() {
        val viewModel = AssistantViewModel(assistant)
        compose.setContent { AssistantScreen(onOpenTitle = { opened += it }, viewModel = viewModel) }
    }

    @Test
    fun `asking shows the answer, what it looked at and tappable recommendations`() {
        val arrival = title("Arrival")
        assistant.reply = chatResponse("You loved Dune, so:", listOf(Recommendation(arrival, "Slow, smart sci-fi")), listOf("get_my_diary"))
        show()

        compose.onNodeWithText("Ask about your diary or what's next").performTextInput("Something like Dune?")
        compose.onNodeWithContentDescription("Send").performClick()

        compose.onNodeWithText("Something like Dune?").assertExists()
        compose.onNodeWithText("You loved Dune, so:").assertExists()
        compose.onNodeWithText("Looked at your diary").assertExists()
        compose.onNodeWithText("Slow, smart sci-fi").assertExists()
        compose.onNodeWithText("Arrival").performClick()
        assertEquals(listOf(arrival.id), opened)
    }

    @Test
    fun `a starter sends right away`() {
        show()
        compose.onNodeWithText("What should I watch tonight?").performClick()
        assertEquals("What should I watch tonight?", assistant.requests.single().single().content)
        compose.onNodeWithText("Try Arrival.").assertExists()
    }

    @Test
    fun `while it answers it shows that it's thinking`() {
        assistant.gate = CompletableDeferred()
        show()
        compose.onNodeWithText("What should I watch tonight?").performClick()
        compose.onNodeWithText("Thinking…").assertExists()

        assistant.gate!!.complete(Unit)
        compose.onNodeWithText("Thinking…").assertDoesNotExist()
        compose.onNodeWithText("Try Arrival.").assertExists()
    }

    @Test
    fun `an unconfigured assistant explains why and keeps the message`() {
        assistant.failWith = "The assistant is not configured"
        show()
        compose.onNodeWithText("What should I watch tonight?").performClick()

        compose.onNodeWithText("The assistant is not configured").assertExists()
        compose.onNode(hasSetTextAction() and hasText("What should I watch tonight?")).assertExists() // back in the box
    }

    @Test
    fun `new chat clears the conversation`() {
        show()
        compose.onNodeWithText("What should I watch tonight?").performClick()
        compose.onNodeWithContentDescription("New chat").performClick()
        compose.onNodeWithText("Try Arrival.").assertDoesNotExist()
        compose.onNodeWithText("What have I rated highest this year?").assertExists()
    }

    @Test
    fun `bold markdown is rendered, unclosed stars are left as typed`() {
        val bold = withBold("Watch **Arrival** tonight")
        assertEquals("Watch Arrival tonight", bold.text)
        assertEquals(1, bold.spanStyles.size)
        assertEquals("Watch **Arrival tonight", withBold("Watch **Arrival tonight").text)
    }
}
