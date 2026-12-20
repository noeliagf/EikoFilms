package io.github.noeliagf.eikofilms.ui.title

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.navigation.toRoute
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.noeliagf.eikofilms.api.models.EntryCreate
import io.github.noeliagf.eikofilms.api.models.TitleRead
import io.github.noeliagf.eikofilms.data.repository.CatalogRepository
import io.github.noeliagf.eikofilms.data.repository.DiaryRepository
import io.github.noeliagf.eikofilms.data.repository.WatchlistRepository
import io.github.noeliagf.eikofilms.ui.navigation.TitleDetailRoute
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.UUID
import javax.inject.Inject

data class TitleDetailUiState(
    val title: TitleRead? = null,
    val inWatchlist: Boolean = false,
    /** "More like this": empty until loaded, and when it fails (it's only a bonus). */
    val similar: List<TitleRead> = emptyList(),
    val isLoading: Boolean = true,
    val isSaving: Boolean = false,
    val error: String? = null,
    /** One-off message for a snackbar; cleared once shown. */
    val message: String? = null,
)

@HiltViewModel
class TitleDetailViewModel @Inject constructor(
    savedStateHandle: SavedStateHandle,
    private val catalog: CatalogRepository,
    private val diary: DiaryRepository,
    private val watchlist: WatchlistRepository,
) : ViewModel() {
    private val titleId: UUID = UUID.fromString(savedStateHandle.toRoute<TitleDetailRoute>().titleId)

    private val _state = MutableStateFlow(TitleDetailUiState())
    val state: StateFlow<TitleDetailUiState> = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        _state.update { it.copy(isLoading = true, error = null) }
        viewModelScope.launch {
            // All requests in parallel.
            val title = async { catalog.getTitle(titleId) }
            val list = async { watchlist.list() }
            val similar = async { catalog.similar(titleId) }
            title.await().fold(
                onSuccess = { t ->
                    val inList = list.await().getOrNull().orEmpty().any { it.title.id == titleId }
                    _state.update {
                        it.copy(
                            title = t,
                            inWatchlist = inList,
                            similar = similar.await().getOrNull().orEmpty(),
                            isLoading = false,
                        )
                    }
                },
                onFailure = { e -> _state.update { it.copy(isLoading = false, error = e.message) } },
            )
        }
    }

    fun toggleWatchlist() {
        val adding = !_state.value.inWatchlist
        _state.update { it.copy(isSaving = true) }
        viewModelScope.launch {
            val result = if (adding) watchlist.add(titleId).map { } else watchlist.remove(titleId)
            _state.update {
                result.fold(
                    onSuccess = { _ ->
                        it.copy(
                            isSaving = false,
                            inWatchlist = adding,
                            message = if (adding) "Added to your watchlist" else "Removed from your watchlist",
                        )
                    },
                    onFailure = { e -> it.copy(isSaving = false, message = e.message) },
                )
            }
        }
    }

    fun logEntry(form: EntryForm) {
        _state.update { it.copy(isSaving = true) }
        viewModelScope.launch {
            val result = diary.create(form.toEntryCreate(titleId))
            _state.update {
                result.fold(
                    // The backend removes it from the watchlist when you start or finish it.
                    onSuccess = { _ ->
                        it.copy(
                            isSaving = false,
                            inWatchlist = it.inWatchlist && form.status == FormStatus.DROPPED,
                            message = "Saved to your diary",
                        )
                    },
                    onFailure = { e -> it.copy(isSaving = false, message = e.message) },
                )
            }
        }
    }

    fun messageShown() = _state.update { it.copy(message = null) }
}

private fun EntryForm.toEntryCreate(titleId: UUID) = EntryCreate(
    titleId = titleId,
    status = status.api,
    startedOn = startedOn,
    finishedOn = finishedOn,
    rating = rating,
    review = review.trim().ifEmpty { null },
    platform = platform,
    hoursPlayed = hoursPlayed.replace(',', '.').toBigDecimalOrNull(),
)
