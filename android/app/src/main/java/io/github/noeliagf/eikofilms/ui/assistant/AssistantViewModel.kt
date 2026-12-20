package io.github.noeliagf.eikofilms.ui.assistant

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.noeliagf.eikofilms.api.models.ChatMessage
import io.github.noeliagf.eikofilms.api.models.Recommendation
import io.github.noeliagf.eikofilms.data.repository.AssistantRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

sealed interface ChatTurn {
    data class User(val text: String) : ChatTurn
    data class Assistant(
        val reply: String,
        val recommendations: List<Recommendation>,
        /** What it looked up to answer ("your diary", "the catalog"), shown under the reply. */
        val lookedAt: List<String>,
    ) : ChatTurn
}

data class AssistantUiState(
    val turns: List<ChatTurn> = emptyList(),
    val input: String = "",
    val isSending: Boolean = false,
    val error: String? = null,
)

/** Ideas shown on an empty chat. */
val CHAT_STARTERS = listOf(
    "What should I watch tonight?",
    "Recommend a game like the ones I loved",
    "What have I rated highest this year?",
    "¿Qué tengo pendiente en mi watchlist?",
)

// The API's limits (ChatRequest): at most 30 messages of at most 4000 characters each.
const val MAX_MESSAGE_LENGTH = 4000
const val MAX_HISTORY = 30

private val TOOL_LABELS = mapOf(
    "get_my_diary" to "your diary",
    "get_my_stats" to "your stats",
    "get_my_watchlist" to "your watchlist",
    "search_catalog" to "the catalog",
    "get_title" to "title details",
)

/**
 * The conversation lives here, not on the server: every request sends the history again
 * (the API is stateless), trimmed to the API's limits.
 */
@HiltViewModel
class AssistantViewModel @Inject constructor(private val assistant: AssistantRepository) : ViewModel() {
    private val _state = MutableStateFlow(AssistantUiState())
    val state: StateFlow<AssistantUiState> = _state.asStateFlow()

    fun onInputChange(value: String) = _state.update { it.copy(input = value.take(MAX_MESSAGE_LENGTH)) }

    fun sendStarter(text: String) {
        onInputChange(text)
        send()
    }

    fun send() {
        val current = _state.value
        val text = current.input.trim()
        if (text.isEmpty() || current.isSending) return

        val turns = current.turns + ChatTurn.User(text)
        _state.update { it.copy(turns = turns, input = "", isSending = true, error = null) }

        viewModelScope.launch {
            val result = assistant.chat(history(turns))
            _state.update { state ->
                result.fold(
                    onSuccess = { response ->
                        val lookedAt = response.toolCalls.map { TOOL_LABELS[it.name] ?: it.name }.distinct()
                        state.copy(
                            turns = state.turns + ChatTurn.Assistant(response.reply, response.recommendations, lookedAt),
                            isSending = false,
                        )
                    },
                    // Take the message back out and return it to the box, so "send" retries it.
                    onFailure = { e ->
                        state.copy(
                            turns = state.turns.dropLast(1),
                            input = text,
                            isSending = false,
                            error = e.message ?: "The assistant didn't answer",
                        )
                    },
                )
            }
        }
    }

    fun newChat() {
        if (_state.value.isSending) return
        _state.value = AssistantUiState()
    }

    private fun history(turns: List<ChatTurn>): List<ChatMessage> = turns.map { turn ->
        when (turn) {
            is ChatTurn.User -> ChatMessage(ChatMessage.Role.USER, turn.text)
            // A long reply would otherwise make the next request fail validation.
            is ChatTurn.Assistant -> ChatMessage(ChatMessage.Role.ASSISTANT, turn.reply.take(MAX_MESSAGE_LENGTH))
        }
    }.filter { it.content.isNotBlank() } // the API rejects empty messages
        .takeLast(MAX_HISTORY)
}
