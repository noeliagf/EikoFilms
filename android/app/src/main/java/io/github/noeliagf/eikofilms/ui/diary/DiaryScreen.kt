package io.github.noeliagf.eikofilms.ui.diary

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
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material.icons.filled.BarChart
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.noeliagf.eikofilms.api.models.EntryRead
import io.github.noeliagf.eikofilms.api.models.EntryStatus
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.ui.components.MessageView
import io.github.noeliagf.eikofilms.ui.components.RatingBadge
import io.github.noeliagf.eikofilms.ui.components.TitleRow
import io.github.noeliagf.eikofilms.ui.components.TypeFilter
import io.github.noeliagf.eikofilms.ui.title.pretty
import java.util.UUID

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DiaryScreen(
    onOpenTitle: (UUID) -> Unit,
    onOpenStats: () -> Unit = {},
    viewModel: DiaryViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    val listState = rememberLazyListState()
    var confirmDelete by remember { mutableStateOf<EntryRead?>(null) }

    // Reload whenever the screen comes back (e.g. after logging something in the detail screen).
    LifecycleResumeEffect(Unit) {
        viewModel.refresh()
        onPauseOrDispose { }
    }
    LaunchedEffect(state.message) {
        state.message?.let { snackbar.showSnackbar(it); viewModel.messageShown() }
    }
    // Infinite scroll: fetch the next page when the last few items become visible.
    val nearEnd by remember {
        derivedStateOf { (listState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0) >= listState.layoutInfo.totalItemsCount - 5 }
    }
    LaunchedEffect(nearEnd, state.canLoadMore) { if (nearEnd && state.canLoadMore) viewModel.loadMore() }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("My diary") },
                actions = {
                    IconButton(onClick = onOpenStats) { Icon(Icons.Default.BarChart, "Your stats") }
                    IconButton(onClick = viewModel::logout) { Icon(Icons.AutoMirrored.Filled.Logout, "Log out") }
                },
            )
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            TypeFilter(selected = state.type, onSelect = viewModel::setType)
            PullToRefreshBox(
                isRefreshing = state.isRefreshing,
                onRefresh = { viewModel.refresh(showSpinner = true) },
                modifier = Modifier.fillMaxSize().padding(top = 8.dp),
            ) {
                when {
                    state.isLoading -> CircularProgressIndicator(Modifier.align(Alignment.Center))
                    state.error != null && state.entries.isEmpty() ->
                        MessageView(state.error!!, actionLabel = "Retry", onAction = { viewModel.refresh() })
                    state.entries.isEmpty() ->
                        MessageView("Nothing here yet. Search for something you've watched or played and log it.")
                    else -> LazyColumn(state = listState, modifier = Modifier.fillMaxSize()) {
                        items(state.entries, key = { it.id }) { entry ->
                            DiaryRow(entry, onClick = { onOpenTitle(entry.title.id) }, onDelete = { confirmDelete = entry })
                        }
                        if (state.isLoadingMore) {
                            item { Box(Modifier.fillMaxWidth().padding(16.dp)) { CircularProgressIndicator(Modifier.align(Alignment.Center)) } }
                        }
                    }
                }
            }
        }
    }

    confirmDelete?.let { entry ->
        AlertDialog(
            onDismissRequest = { confirmDelete = null },
            title = { Text("Delete entry?") },
            text = { Text("\"${entry.title.title}\" will be removed from your diary.") },
            confirmButton = {
                TextButton(onClick = { viewModel.delete(entry); confirmDelete = null }) { Text("Delete") }
            },
            dismissButton = { TextButton(onClick = { confirmDelete = null }) { Text("Cancel") } },
        )
    }
}

@Composable
private fun DiaryRow(entry: EntryRead, onClick: () -> Unit, onDelete: () -> Unit) {
    var menuOpen by remember { mutableStateOf(false) }
    TitleRow(
        title = entry.title,
        supporting = describe(entry),
        modifier = Modifier.clickable(onClick = onClick),
        trailing = {
            entry.rating?.let { RatingBadge(it, Modifier.padding(horizontal = 8.dp)) }
            Box {
                IconButton(onClick = { menuOpen = true }) { Icon(Icons.Default.MoreVert, "More") }
                DropdownMenu(expanded = menuOpen, onDismissRequest = { menuOpen = false }) {
                    DropdownMenuItem(
                        text = { Text("Delete", color = MaterialTheme.colorScheme.error) },
                        leadingIcon = { Icon(Icons.Default.Delete, null) },
                        onClick = { menuOpen = false; onDelete() },
                    )
                }
            }
        },
    )
}

private fun describe(entry: EntryRead): String {
    val isGame = entry.title.type == TitleType.GAME
    val status = when (entry.status) {
        EntryStatus.COMPLETED -> if (isGame) "Finished" else "Watched"
        EntryStatus.IN_PROGRESS -> if (isGame) "Playing" else "Watching"
        EntryStatus.DROPPED -> "Dropped"
    }
    val date = (entry.finishedOn ?: entry.startedOn)?.pretty()
    val hours = entry.hoursPlayed?.let { "${it.stripTrailingZeros().toPlainString()} h" }
    return listOfNotNull(status, date, entry.platform, hours).joinToString(" · ")
}
