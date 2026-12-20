package io.github.noeliagf.eikofilms

import io.github.noeliagf.eikofilms.ui.home.HomeViewModel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Rule
import org.junit.Test

class HomeViewModelTest {
    @get:Rule val main = MainDispatcherRule()
    private val catalog = FakeCatalogRepository()

    @Test
    fun `loads the sections on start`() {
        val viewModel = HomeViewModel(catalog)
        val state = viewModel.state.value
        assertFalse(state.isLoading)
        assertNull(state.error)
        assertEquals(listOf("Popular movies"), state.sections.map { it.title })
    }

    @Test
    fun `an error on an empty screen can be retried`() {
        catalog.failHome = true
        val viewModel = HomeViewModel(catalog)
        assertEquals("Server unavailable", viewModel.state.value.error)

        catalog.failHome = false
        viewModel.load()
        assertNull(viewModel.state.value.error)
        assertEquals(1, viewModel.state.value.sections.size)
    }

    @Test
    fun `a failed refresh keeps the sections and shows no error`() {
        val viewModel = HomeViewModel(catalog)
        catalog.failHome = true
        viewModel.refresh()

        val state = viewModel.state.value
        assertNull(state.error)
        assertFalse(state.isRefreshing)
        assertEquals(1, state.sections.size)
    }

    @Test
    fun `coming back reloads quietly, without a spinner`() {
        val viewModel = HomeViewModel(catalog)
        catalog.homeSections = emptyList()
        viewModel.onShown()

        assertEquals(2, catalog.homeCalls)
        assertFalse(viewModel.state.value.isLoading)
        assertEquals(emptyList<Any>(), viewModel.state.value.sections)
    }
}
