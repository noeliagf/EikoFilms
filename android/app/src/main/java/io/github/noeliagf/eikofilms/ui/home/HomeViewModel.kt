package io.github.noeliagf.eikofilms.ui.home

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.noeliagf.eikofilms.api.models.HomeSection
import io.github.noeliagf.eikofilms.data.repository.CatalogRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class HomeUiState(
    val sections: List<HomeSection> = emptyList(),
    val isLoading: Boolean = true,
    val isRefreshing: Boolean = false,
    val error: String? = null,
)

@HiltViewModel
class HomeViewModel @Inject constructor(private val catalog: CatalogRepository) : ViewModel() {
    private val _state = MutableStateFlow(HomeUiState())
    val state: StateFlow<HomeUiState> = _state.asStateFlow()

    init {
        load()
    }

    /** First load, or retry after an error: shows a spinner instead of the content. */
    fun load() {
        _state.update { it.copy(isLoading = true, error = null) }
        fetch()
    }

    /** Pull to refresh: keeps the current sections on screen while it reloads. */
    fun refresh() {
        _state.update { it.copy(isRefreshing = true) }
        fetch()
    }

    /**
     * Back on screen (another tab, or a title you just logged): reload quietly so "Continue"
     * and the recommendations reflect it, without a spinner.
     */
    fun onShown() {
        if (!_state.value.isLoading) fetch()
    }

    private fun fetch() = viewModelScope.launch {
        val result = catalog.home()
        _state.update { state ->
            result.fold(
                onSuccess = { HomeUiState(sections = it, isLoading = false) },
                // A failed refresh keeps what's there; only an empty screen shows the error.
                onFailure = { e ->
                    state.copy(
                        isLoading = false,
                        isRefreshing = false,
                        error = if (state.sections.isEmpty()) e.message ?: "Couldn't load" else null,
                    )
                },
            )
        }
    }
}
