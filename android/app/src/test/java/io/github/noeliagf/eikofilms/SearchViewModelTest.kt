package io.github.noeliagf.eikofilms

import androidx.lifecycle.SavedStateHandle
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.ui.search.BY_DESCRIPTION_ARG
import io.github.noeliagf.eikofilms.ui.search.SearchBy
import io.github.noeliagf.eikofilms.ui.search.SEARCH_DEBOUNCE_MS
import io.github.noeliagf.eikofilms.ui.search.SearchResults
import io.github.noeliagf.eikofilms.ui.search.SearchViewModel
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class SearchViewModelTest {
    // StandardTestDispatcher: virtual time only moves when the test says so, so debounce is testable.
    @get:Rule val mainDispatcher = MainDispatcherRule(StandardTestDispatcher())
    private val catalog = FakeCatalogRepository()
    // lazy: created inside the test, after the rule has installed the test Main dispatcher.
    private val viewModel by lazy { SearchViewModel(catalog, SavedStateHandle()) }

    @Test
    fun `typing quickly sends a single request after the pause`() = runTest(mainDispatcher.dispatcher) {
        backgroundScope.launch { viewModel.results.collect {} } // results only run while observed

        "dune".forEach { char ->
            viewModel.onQueryChange(viewModel.query.value + char)
            advanceTimeBy(100) // faster than the debounce
        }
        assertTrue(catalog.searches.isEmpty())

        advanceTimeBy(SEARCH_DEBOUNCE_MS + 1)
        runCurrent()
        assertEquals(listOf("dune" to null), catalog.searches)
        assertEquals(3, (viewModel.results.value as SearchResults.Success).titles.size)
    }

    @Test
    fun `one-letter queries don't hit the API`() = runTest(mainDispatcher.dispatcher) {
        backgroundScope.launch { viewModel.results.collect {} }
        viewModel.onQueryChange("d")
        advanceTimeBy(SEARCH_DEBOUNCE_MS + 1)
        runCurrent()
        assertTrue(catalog.searches.isEmpty())
        assertEquals(SearchResults.Idle, viewModel.results.value)
    }

    @Test
    fun `changing the type filter searches again`() = runTest(mainDispatcher.dispatcher) {
        backgroundScope.launch { viewModel.results.collect {} }
        viewModel.onQueryChange("dune")
        advanceTimeBy(SEARCH_DEBOUNCE_MS + 1)
        viewModel.onTypeChange(TitleType.GAME)
        runCurrent()

        assertEquals(listOf("dune" to null, "dune" to TitleType.GAME), catalog.searches)
        val titles = (viewModel.results.value as SearchResults.Success).titles
        assertEquals(listOf("Dune: Awakening"), titles.map { it.title })
    }

    @Test
    fun `errors can be retried`() = runTest(mainDispatcher.dispatcher) {
        backgroundScope.launch { viewModel.results.collect {} }
        catalog.fail = true
        viewModel.onQueryChange("dune")
        advanceTimeBy(SEARCH_DEBOUNCE_MS + 1)
        runCurrent()
        assertEquals(SearchResults.Error("Catalog unavailable"), viewModel.results.value)

        catalog.fail = false
        viewModel.retry()
        runCurrent()
        assertTrue(viewModel.results.value is SearchResults.Success)
    }

    @Test
    fun `description mode asks the local catalog instead of TMDB and IGDB`() = runTest(mainDispatcher.dispatcher) {
        backgroundScope.launch { viewModel.results.collect {} }
        viewModel.onSearchByChange(SearchBy.DESCRIPTION)
        viewModel.onQueryChange("sandworms")
        advanceTimeBy(SEARCH_DEBOUNCE_MS + 1)
        runCurrent()

        assertEquals(listOf("sandworms" to null), catalog.discovers)
        assertTrue(catalog.searches.isEmpty())
    }

    @Test
    fun `switching mode repeats the search the other way`() = runTest(mainDispatcher.dispatcher) {
        backgroundScope.launch { viewModel.results.collect {} }
        viewModel.onQueryChange("dune")
        advanceTimeBy(SEARCH_DEBOUNCE_MS + 1)
        viewModel.onSearchByChange(SearchBy.DESCRIPTION)
        runCurrent()

        assertEquals(listOf("dune" to null), catalog.searches)
        assertEquals(listOf("dune" to null), catalog.discovers)
    }

    @Test
    fun `a suggestion searches by description`() = runTest(mainDispatcher.dispatcher) {
        backgroundScope.launch { viewModel.results.collect {} }
        viewModel.onSuggestion("cozy farming game")
        advanceTimeBy(SEARCH_DEBOUNCE_MS + 1)
        runCurrent()

        assertEquals(SearchBy.DESCRIPTION, viewModel.searchBy.value)
        assertEquals(listOf("cozy farming game" to null), catalog.discovers)
    }

    @Test
    fun `the navigation argument opens in description mode`() {
        val fromHome = SearchViewModel(catalog, SavedStateHandle(mapOf(BY_DESCRIPTION_ARG to true)))
        assertEquals(SearchBy.DESCRIPTION, fromHome.searchBy.value)
        assertEquals(SearchBy.NAME, viewModel.searchBy.value)
    }
}
