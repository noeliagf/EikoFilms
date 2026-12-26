package io.github.noeliagf.eikofilms

import androidx.lifecycle.SavedStateHandle
import androidx.test.ext.junit.runners.AndroidJUnit4
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.data.repository.GENRE_PAGE_SIZE
import io.github.noeliagf.eikofilms.ui.genre.GenreViewModel
import kotlinx.coroutines.CompletableDeferred
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

/** Robolectric: reading the navigation route needs an Android Bundle. */
@RunWith(AndroidJUnit4::class)
class GenreViewModelTest {
    @get:Rule val mainDispatcher = MainDispatcherRule()

    private val rpg = "Role-playing (RPG)"
    private val catalog = FakeCatalogRepository().apply {
        titles.clear()
        titles += (1..70).map { title("RPG $it", TitleType.GAME).copy(genres = listOf(rpg)) }
        titles += title("RPG The Movie").copy(genres = listOf(rpg))
        titles += title("Stardew Valley", TitleType.GAME).copy(genres = listOf("Simulator"))
    }

    private fun viewModel(genre: String = rpg, type: String? = "game") =
        GenreViewModel(SavedStateHandle(mapOf("genre" to genre, "type" to type)), catalog)

    @Test
    fun `opens on the genre and type of the title it came from`() {
        val vm = viewModel()
        assertEquals(rpg, vm.state.value.genre)
        assertEquals(TitleType.GAME, vm.state.value.type)
        assertEquals(listOf(Triple(rpg, TitleType.GAME, 0)), catalog.genreCalls)
        assertEquals(GENRE_PAGE_SIZE, vm.state.value.titles.size)
        assertFalse(vm.state.value.isLoading)
        assertTrue(vm.state.value.titles.all { it.type == TitleType.GAME })
    }

    @Test
    fun `loads page after page until a short one, then stops asking`() {
        val vm = viewModel()
        vm.loadMore()
        vm.loadMore()
        assertEquals(70, vm.state.value.titles.size)
        assertTrue(vm.state.value.endReached)
        assertEquals(listOf(0, 30, 60), catalog.genreCalls.map { it.third })

        vm.loadMore()
        assertEquals(3, catalog.genreCalls.size)
        assertEquals(70, vm.state.value.titles.map { it.id }.distinct().size)
    }

    @Test
    fun `changing the type starts again from the first page`() {
        val vm = viewModel()
        vm.loadMore()
        vm.setType(null)
        assertEquals(Triple(rpg, null, 0), catalog.genreCalls.last())
        assertNull(vm.state.value.type)
        assertEquals(GENRE_PAGE_SIZE, vm.state.value.titles.size)

        vm.setType(TitleType.MOVIE)
        assertEquals(listOf("RPG The Movie"), vm.state.value.titles.map { it.title })
        assertTrue(vm.state.value.endReached)

        val calls = catalog.genreCalls.size
        vm.setType(TitleType.MOVIE) // same filter: nothing to do
        assertEquals(calls, catalog.genreCalls.size)
    }

    @Test
    fun `a newer filter wins over a slower older request`() {
        val gate = CompletableDeferred<Unit>()
        catalog.genreGate = gate
        val vm = viewModel() // the games request is stuck
        catalog.genreGate = null
        vm.setType(TitleType.MOVIE)
        gate.complete(Unit) // the old request would finish now, but it was cancelled

        assertEquals(listOf("RPG The Movie"), vm.state.value.titles.map { it.title })
        assertEquals(TitleType.MOVIE, vm.state.value.type)
    }

    @Test
    fun `a failure shows an error, and retry loads again`() {
        catalog.failGenre = true
        val vm = viewModel()
        assertEquals("Catalog unavailable", vm.state.value.error)
        assertFalse(vm.state.value.canLoadMore)

        catalog.failGenre = false
        vm.load()
        assertNull(vm.state.value.error)
        assertEquals(GENRE_PAGE_SIZE, vm.state.value.titles.size)
    }

    @Test
    fun `a later page failing keeps what was shown and says so`() {
        val vm = viewModel()
        catalog.failGenre = true
        vm.loadMore()
        assertEquals(GENRE_PAGE_SIZE, vm.state.value.titles.size)
        assertEquals("Catalog unavailable", vm.state.value.message)
        assertFalse(vm.state.value.isLoadingMore)

        vm.messageShown()
        catalog.failGenre = false
        vm.loadMore()
        assertNull(vm.state.value.message)
        assertEquals(2 * GENRE_PAGE_SIZE, vm.state.value.titles.size)
    }

    @Test
    fun `an empty genre is an empty list, not an error`() {
        val vm = viewModel(genre = "Visual Novel")
        assertTrue(vm.state.value.titles.isEmpty())
        assertNull(vm.state.value.error)
        assertTrue(vm.state.value.endReached)
    }
}
