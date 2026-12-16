package io.github.noeliagf.eikofilms

import io.github.noeliagf.eikofilms.ui.diary.DiaryViewModel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class DiaryViewModelTest {
    @get:Rule val mainDispatcher = MainDispatcherRule()

    @Test
    fun `pages are appended until everything is loaded`() {
        val diary = FakeDiaryRepository((1..45).map { entry("Movie $it") }.toMutableList())
        val viewModel = DiaryViewModel(diary, FakeAuthRepository())

        viewModel.refresh()
        assertEquals(30, viewModel.state.value.entries.size)
        assertTrue(viewModel.state.value.canLoadMore)

        viewModel.loadMore()
        assertEquals(45, viewModel.state.value.entries.size)
        assertFalse(viewModel.state.value.canLoadMore)
    }

    @Test
    fun `delete is optimistic and rolls back on failure`() {
        val diary = FakeDiaryRepository(mutableListOf(entry("Dune"), entry("Arrival")))
        val viewModel = DiaryViewModel(diary, FakeAuthRepository())
        viewModel.refresh()
        val dune = viewModel.state.value.entries.first()

        diary.failDelete = true
        viewModel.delete(dune)
        assertEquals(2, viewModel.state.value.entries.size) // restored
        assertEquals("Server error", viewModel.state.value.message)

        diary.failDelete = false
        viewModel.delete(dune)
        assertEquals(listOf("Arrival"), viewModel.state.value.entries.map { it.title.title })
        assertEquals(1, viewModel.state.value.total)
    }
}
