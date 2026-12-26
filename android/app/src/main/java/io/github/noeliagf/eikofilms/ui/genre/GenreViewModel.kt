package io.github.noeliagf.eikofilms.ui.genre

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.navigation.toRoute
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.noeliagf.eikofilms.api.models.TitleRead
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.data.repository.CatalogRepository
import io.github.noeliagf.eikofilms.data.repository.GENRE_PAGE_SIZE
import io.github.noeliagf.eikofilms.ui.navigation.GenreRoute
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class GenreUiState(
    val genre: String,
    val type: TitleType?,
    val titles: List<TitleRead> = emptyList(),
    val isLoading: Boolean = true,
    val isLoadingMore: Boolean = false,
    /** A page shorter than the page size: there is nothing after it. */
    val endReached: Boolean = false,
    val error: String? = null,
    /** One-off message for a snackbar (a later page failed); cleared once shown. */
    val message: String? = null,
) {
    val canLoadMore: Boolean get() = !endReached && !isLoading && !isLoadingMore && error == null
}

/** "More Role-playing (RPG)": the best-rated titles of the genre tapped on a title page. */
@HiltViewModel
class GenreViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val catalog: CatalogRepository,
) : ViewModel() {
    private val route = savedStateHandle.toRoute<GenreRoute>()

    private val _state = MutableStateFlow(GenreUiState(route.genre, TitleType.decode(route.type)))
    val state: StateFlow<GenreUiState> = _state.asStateFlow()
    private var loadJob: Job? = null

    init {
        load()
    }

    /** From the first page: on open, on retry and when the type filter changes. */
    fun load() {
        loadJob?.cancel() // a newer filter wins over a slower older request
        _state.update { it.copy(isLoading = true, error = null, titles = emptyList(), endReached = false) }
        val type = _state.value.type
        loadJob = viewModelScope.launch {
            val result = catalog.byGenre(route.genre, type, offset = 0)
            _state.update { s ->
                result.fold(
                    onSuccess = { page -> s.copy(titles = page, isLoading = false, endReached = page.size < GENRE_PAGE_SIZE) },
                    onFailure = { e -> s.copy(isLoading = false, error = e.message ?: "Couldn't load titles") },
                )
            }
        }
    }

    fun loadMore() {
        val current = _state.value
        if (!current.canLoadMore) return
        _state.update { it.copy(isLoadingMore = true) }
        loadJob = viewModelScope.launch {
            val result = catalog.byGenre(route.genre, current.type, offset = current.titles.size)
            _state.update { s ->
                result.fold(
                    onSuccess = { page ->
                        s.copy(
                            titles = (s.titles + page).distinctBy { it.id },
                            isLoadingMore = false,
                            endReached = page.size < GENRE_PAGE_SIZE,
                        )
                    },
                    onFailure = { e -> s.copy(isLoadingMore = false, message = e.message ?: "Couldn't load more") },
                )
            }
        }
    }

    fun setType(type: TitleType?) {
        if (type == _state.value.type) return
        _state.update { it.copy(type = type) }
        load()
    }

    fun messageShown() = _state.update { it.copy(message = null) }
}
