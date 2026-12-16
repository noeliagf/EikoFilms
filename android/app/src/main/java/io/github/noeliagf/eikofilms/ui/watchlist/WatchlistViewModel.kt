package io.github.noeliagf.eikofilms.ui.watchlist

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.noeliagf.eikofilms.api.models.WatchlistItemRead
import io.github.noeliagf.eikofilms.data.repository.WatchlistRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class WatchlistUiState(
    val items: List<WatchlistItemRead> = emptyList(),
    val isLoading: Boolean = true,
    val error: String? = null,
    val message: String? = null,
)

@HiltViewModel
class WatchlistViewModel @Inject constructor(private val watchlist: WatchlistRepository) : ViewModel() {
    private val _state = MutableStateFlow(WatchlistUiState())
    val state: StateFlow<WatchlistUiState> = _state.asStateFlow()

    fun refresh() {
        viewModelScope.launch {
            val result = watchlist.list()
            _state.update { s ->
                result.fold(
                    onSuccess = { s.copy(items = it, isLoading = false, error = null) },
                    onFailure = { e -> s.copy(isLoading = false, error = e.message) },
                )
            }
        }
    }

    fun remove(item: WatchlistItemRead) {
        val before = _state.value.items
        _state.update { it.copy(items = it.items - item) }
        viewModelScope.launch {
            watchlist.remove(item.title.id).onFailure { e -> _state.update { it.copy(items = before, message = e.message) } }
        }
    }

    fun messageShown() = _state.update { it.copy(message = null) }
}
