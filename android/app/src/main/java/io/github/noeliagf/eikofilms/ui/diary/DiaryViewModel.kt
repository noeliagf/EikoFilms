package io.github.noeliagf.eikofilms.ui.diary

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.noeliagf.eikofilms.api.models.EntryRead
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.data.repository.AuthRepository
import io.github.noeliagf.eikofilms.data.repository.DiaryRepository
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class DiaryUiState(
    val entries: List<EntryRead> = emptyList(),
    val total: Int = 0,
    val type: TitleType? = null,
    val isLoading: Boolean = true,
    val isRefreshing: Boolean = false,
    val isLoadingMore: Boolean = false,
    val error: String? = null,
    val message: String? = null,
) {
    val canLoadMore: Boolean get() = entries.size < total && !isLoadingMore && !isLoading
}

@HiltViewModel
class DiaryViewModel @Inject constructor(
    private val diary: DiaryRepository,
    private val auth: AuthRepository,
) : ViewModel() {
    private val _state = MutableStateFlow(DiaryUiState())
    val state: StateFlow<DiaryUiState> = _state.asStateFlow()
    private var loadJob: Job? = null

    /** Reload from the first page. Called when the screen appears, on pull-to-refresh and filter change. */
    fun refresh(showSpinner: Boolean = false) {
        loadJob?.cancel() // a newer request wins (e.g. tapping filters quickly)
        _state.update { it.copy(isRefreshing = showSpinner, error = null) }
        loadJob = viewModelScope.launch {
            val result = diary.list(_state.value.type, status = null, offset = 0)
            _state.update { s ->
                result.fold(
                    onSuccess = { page -> s.copy(entries = page.items, total = page.total, isLoading = false, isRefreshing = false) },
                    onFailure = { e -> s.copy(error = e.message, isLoading = false, isRefreshing = false) },
                )
            }
        }
    }

    fun loadMore() {
        val current = _state.value
        if (!current.canLoadMore) return
        _state.update { it.copy(isLoadingMore = true) }
        loadJob = viewModelScope.launch {
            val result = diary.list(current.type, status = null, offset = current.entries.size)
            _state.update { s ->
                result.fold(
                    onSuccess = { page ->
                        // distinctBy: an entry added meanwhile can shift pages and repeat an item.
                        s.copy(entries = (s.entries + page.items).distinctBy { it.id }, total = page.total, isLoadingMore = false)
                    },
                    onFailure = { e -> s.copy(isLoadingMore = false, message = e.message) },
                )
            }
        }
    }

    fun setType(type: TitleType?) {
        if (type == _state.value.type) return
        _state.update { it.copy(type = type, isLoading = true, entries = emptyList(), total = 0) }
        refresh()
    }

    fun delete(entry: EntryRead) {
        // Optimistic: remove now, put it back if the server says no.
        val before = _state.value
        _state.update { it.copy(entries = it.entries - entry, total = it.total - 1) }
        viewModelScope.launch {
            diary.delete(entry.id).onFailure { e ->
                _state.update { it.copy(entries = before.entries, total = before.total, message = e.message) }
            }
        }
    }

    fun logout() = viewModelScope.launch { auth.logout() }
    fun messageShown() = _state.update { it.copy(message = null) }
}
