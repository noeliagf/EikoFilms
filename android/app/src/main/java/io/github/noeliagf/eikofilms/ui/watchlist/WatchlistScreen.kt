package io.github.noeliagf.eikofilms.ui.watchlist

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.BookmarkRemove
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
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.noeliagf.eikofilms.ui.components.MessageView
import io.github.noeliagf.eikofilms.ui.components.TitleRow
import java.util.UUID

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun WatchlistScreen(onOpenTitle: (UUID) -> Unit, viewModel: WatchlistViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }

    LifecycleResumeEffect(Unit) {
        viewModel.refresh()
        onPauseOrDispose { }
    }
    LaunchedEffect(state.message) {
        state.message?.let { snackbar.showSnackbar(it); viewModel.messageShown() }
    }

    Scaffold(
        topBar = { TopAppBar(title = { Text("Watchlist") }) },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(padding)) {
            when {
                state.isLoading -> CircularProgressIndicator(Modifier.align(Alignment.Center))
                state.error != null && state.items.isEmpty() ->
                    MessageView(state.error!!, actionLabel = "Retry", onAction = viewModel::refresh)
                state.items.isEmpty() -> MessageView("Your watchlist is empty. Add titles from their detail page.")
                else -> LazyColumn {
                    items(state.items, key = { it.title.id }) { item ->
                        TitleRow(
                            title = item.title,
                            supporting = item.note,
                            modifier = Modifier.clickable { onOpenTitle(item.title.id) },
                            trailing = {
                                IconButton(onClick = { viewModel.remove(item) }) {
                                    Icon(Icons.Default.BookmarkRemove, "Remove from watchlist")
                                }
                            },
                        )
                    }
                }
            }
        }
    }
}
