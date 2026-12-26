package io.github.noeliagf.eikofilms.ui.genre

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.noeliagf.eikofilms.api.models.TitleSummary
import io.github.noeliagf.eikofilms.ui.components.MessageView
import io.github.noeliagf.eikofilms.ui.components.PublicRating
import io.github.noeliagf.eikofilms.ui.components.TitleRow
import io.github.noeliagf.eikofilms.ui.components.TypeFilter
import java.util.UUID

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun GenreScreen(
    onBack: () -> Unit,
    onOpenTitle: (UUID) -> Unit,
    viewModel: GenreViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    val listState = rememberLazyListState()

    LaunchedEffect(state.message) {
        state.message?.let { snackbar.showSnackbar(it); viewModel.messageShown() }
    }
    // Infinite scroll: fetch the next page when the last few rows become visible.
    val nearEnd by remember {
        derivedStateOf { (listState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0) >= listState.layoutInfo.totalItemsCount - 5 }
    }
    LaunchedEffect(nearEnd, state.canLoadMore) { if (nearEnd && state.canLoadMore) viewModel.loadMore() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(state.genre, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back") } },
            )
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            TypeFilter(selected = state.type, onSelect = viewModel::setType)
            Box(Modifier.fillMaxSize().padding(top = 8.dp)) {
                val error = state.error
                when {
                    state.isLoading -> CircularProgressIndicator(Modifier.align(Alignment.Center))
                    error != null -> MessageView(error, actionLabel = "Retry", onAction = viewModel::load)
                    state.titles.isEmpty() -> MessageView("No well-known titles in ${state.genre} yet.")
                    else -> LazyColumn(state = listState) {
                        items(state.titles, key = { it.id }) { title ->
                            TitleRow(
                                title = TitleSummary(title.id, title.type, title.title, title.year, title.posterUrl),
                                supporting = title.genres.take(3).joinToString(", ").ifEmpty { null },
                                modifier = Modifier.clickable { onOpenTitle(title.id) },
                                trailing = { title.publicRating?.let { PublicRating(it) } },
                            )
                        }
                        if (state.isLoadingMore) {
                            item {
                                Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                                    CircularProgressIndicator()
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
