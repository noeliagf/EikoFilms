package io.github.noeliagf.eikofilms

import io.github.noeliagf.eikofilms.api.models.ChatMessage
import io.github.noeliagf.eikofilms.api.models.Recommendation
import io.github.noeliagf.eikofilms.ui.assistant.AssistantViewModel
import io.github.noeliagf.eikofilms.ui.assistant.ChatTurn
import io.github.noeliagf.eikofilms.ui.assistant.MAX_HISTORY
import io.github.noeliagf.eikofilms.ui.assistant.MAX_MESSAGE_LENGTH
import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class AssistantViewModelTest {
    @get:Rule val main = MainDispatcherRule()
    private val assistant = FakeAssistantRepository()
    private val viewModel by lazy { AssistantViewModel(assistant) }

    private fun say(text: String) {
        viewModel.onInputChange(text)
        viewModel.send()
    }

    @Test
    fun `a question and its answer become two turns, and the box empties`() {
        val arrival = title("Arrival")
        assistant.reply = chatResponse("Try **Arrival**.", listOf(Recommendation(arrival, "Quiet sci-fi")), listOf("get_my_diary", "search_catalog", "search_catalog"))
        say("  What should I watch?  ")

        val state = viewModel.state.value
        assertEquals("", state.input)
        assertFalse(state.isSending)
        assertEquals(ChatTurn.User("What should I watch?"), state.turns[0])
        val answer = state.turns[1] as ChatTurn.Assistant
        assertEquals("Try **Arrival**.", answer.reply)
        assertEquals(listOf(arrival.id), answer.recommendations.map { it.title.id })
        assertEquals(listOf("your diary", "the catalog"), answer.lookedAt)
    }

    @Test
    fun `every request carries the whole conversation, ending with the user`() {
        assistant.reply = chatResponse("Arrival.")
        say("Something sci-fi")
        say("Shorter?")

        assertEquals(
            listOf(
                ChatMessage(ChatMessage.Role.USER, "Something sci-fi"),
                ChatMessage(ChatMessage.Role.ASSISTANT, "Arrival."),
                ChatMessage(ChatMessage.Role.USER, "Shorter?"),
            ),
            assistant.requests.last(),
        )
    }

    @Test
    fun `history is trimmed to the API's limits`() {
        assistant.reply = chatResponse("x".repeat(MAX_MESSAGE_LENGTH + 500))
        repeat(20) { say("question $it") }

        val last = assistant.requests.last()
        assertEquals(MAX_HISTORY, last.size)
        assertEquals("question 19", last.last().content)
        assertTrue(last.all { it.content.length <= MAX_MESSAGE_LENGTH })
    }

    @Test
    fun `a failed message goes back into the box to retry`() {
        assistant.failWith = "The assistant is not configured"
        say("Hello")

        val state = viewModel.state.value
        assertEquals("The assistant is not configured", state.error)
        assertEquals("Hello", state.input)
        assertTrue(state.turns.isEmpty())

        assistant.failWith = null
        viewModel.send()
        assertNull(viewModel.state.value.error)
        assertEquals(2, viewModel.state.value.turns.size)
    }

    @Test
    fun `blank messages and double sends are ignored`() {
        say("   ")
        assertTrue(assistant.requests.isEmpty())

        assistant.gate = CompletableDeferred()
        say("One")
        viewModel.onInputChange("Two")
        viewModel.send()
        assertTrue(viewModel.state.value.isSending)
        assertEquals(1, assistant.requests.size)

        assistant.gate!!.complete(Unit)
        assertFalse(viewModel.state.value.isSending)
    }

    @Test
    fun `an empty answer is left out of the next request`() {
        assistant.reply = chatResponse("")
        say("Hello")
        say("Still there?")
        assertEquals(
            listOf(ChatMessage(ChatMessage.Role.USER, "Hello"), ChatMessage(ChatMessage.Role.USER, "Still there?")),
            assistant.requests.last(),
        )
    }

    @Test
    fun `input is capped at the API's message length`() {
        viewModel.onInputChange("a".repeat(MAX_MESSAGE_LENGTH + 10))
        assertEquals(MAX_MESSAGE_LENGTH, viewModel.state.value.input.length)
    }

    @Test
    fun `new chat starts over`() {
        say("Hello")
        viewModel.newChat()
        assertTrue(viewModel.state.value.turns.isEmpty())
    }
}
