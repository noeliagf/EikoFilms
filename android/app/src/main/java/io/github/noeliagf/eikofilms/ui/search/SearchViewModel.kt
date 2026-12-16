package io.github.noeliagf.eikofilms.ui.search

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import io.github.noeliagf.eikofilms.api.models.TitleRead
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.data.repository.CatalogRepository
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import javax.inject.Inject

sealed interface SearchResults {
    data object Idle : SearchResults
    data object Loading : SearchResults
    data class Success(val titles: List<TitleRead>) : SearchResults
    data class Error(val message: String) : SearchResults
}

const val SEARCH_DEBOUNCE_MS = 350L
private const val MIN_QUERY_LENGTH = 2

@OptIn(FlowPreview::class, ExperimentalCoroutinesApi::class)
@HiltViewModel
class SearchViewModel @Inject constructor(private val catalog: CatalogRepository) : ViewModel() {
    private val _query = MutableStateFlow("")
    val query: StateFlow<String> = _query.asStateFlow()

    private val _type = MutableStateFlow<TitleType?>(null)
    val type: StateFlow<TitleType?> = _type.asStateFlow()

    private val retries = MutableStateFlow(0)

    /**
     * Search as you type: wait until typing pauses ([debounce]) and, if a new search starts
     * while one is in flight, cancel the old one ([flatMapLatest]) so stale results never
     * overwrite newer ones.
     */
    val results: StateFlow<SearchResults> = combine(
        _query.debounce(SEARCH_DEBOUNCE_MS).map { it.trim() }.distinctUntilChanged(),
        _type,
        retries,
    ) { query, type, _ -> query to type }
        .flatMapLatest { (query, type) ->
            if (query.length < MIN_QUERY_LENGTH) {
                flowOf<SearchResults>(SearchResults.Idle)
            } else {
                flow<SearchResults> {
                    emit(SearchResults.Loading)
                    emit(
                        catalog.search(query, type).fold(
                            onSuccess = { SearchResults.Success(it) },
                            onFailure = { SearchResults.Error(it.message ?: "Search failed") },
                        ),
                    )
                }
            }
        }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), SearchResults.Idle)

    fun onQueryChange(value: String) = _query.update { value }
    fun onTypeChange(value: TitleType?) = _type.update { value }
    fun retry() = retries.update { it + 1 }
}
