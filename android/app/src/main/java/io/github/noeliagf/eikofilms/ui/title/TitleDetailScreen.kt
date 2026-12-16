package io.github.noeliagf.eikofilms.ui.title

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.BookmarkBorder
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.noeliagf.eikofilms.api.models.TitleRead
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.ui.components.MessageView
import io.github.noeliagf.eikofilms.ui.components.Poster
import io.github.noeliagf.eikofilms.ui.components.label

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TitleDetailScreen(onBack: () -> Unit, viewModel: TitleDetailViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    var showLogSheet by remember { mutableStateOf(false) }

    LaunchedEffect(state.message) {
        state.message?.let {
            snackbar.showSnackbar(it)
            viewModel.messageShown()
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(state.title?.title.orEmpty(), maxLines = 1) },
                navigationIcon = {
                    IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back") }
                },
            )
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { padding ->
        Box(Modifier.fillMaxSize().padding(padding)) {
            val title = state.title
            when {
                state.isLoading -> CircularProgressIndicator(Modifier.align(Alignment.Center))
                state.error != null || title == null ->
                    MessageView(state.error ?: "Not found", actionLabel = "Retry", onAction = viewModel::load)
                else -> TitleDetailContent(
                    title = title,
                    inWatchlist = state.inWatchlist,
                    isSaving = state.isSaving,
                    onLog = { showLogSheet = true },
                    onToggleWatchlist = viewModel::toggleWatchlist,
                )
            }
        }
    }

    val title = state.title
    if (showLogSheet && title != null) {
        LogEntrySheet(
            title = title,
            onDismiss = { showLogSheet = false },
            onSave = {
                viewModel.logEntry(it)
                showLogSheet = false
            },
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TitleDetailContent(
    title: TitleRead,
    inWatchlist: Boolean,
    isSaving: Boolean,
    onLog: () -> Unit,
    onToggleWatchlist: () -> Unit,
) {
    Column(Modifier.verticalScroll(rememberScrollState()).padding(16.dp)) {
        Row {
            Poster(title.posterUrl, title.type, width = 120.dp)
            Spacer(Modifier.width(16.dp))
            Column {
                Text(title.title, style = MaterialTheme.typography.headlineSmall)
                if (title.originalTitle != null && title.originalTitle != title.title) {
                    Text(title.originalTitle!!, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Spacer(Modifier.height(4.dp))
                Text(facts(title), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (title.creators.isNotEmpty()) {
                    Spacer(Modifier.height(8.dp))
                    val role = when (title.type) {
                        TitleType.MOVIE -> "Directed by"
                        TitleType.SERIES -> "Created by"
                        TitleType.GAME -> "Developed by"
                    }
                    Text("$role ${title.creators.joinToString(", ")}", style = MaterialTheme.typography.bodyMedium)
                }
            }
        }

        Spacer(Modifier.height(16.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Button(onClick = onLog, enabled = !isSaving, modifier = Modifier.weight(1f)) {
                Icon(Icons.Default.Add, null)
                Spacer(Modifier.width(4.dp))
                Text("Log it")
            }
            OutlinedButton(onClick = onToggleWatchlist, enabled = !isSaving, modifier = Modifier.weight(1f)) {
                Icon(if (inWatchlist) Icons.Default.Bookmark else Icons.Default.BookmarkBorder, null)
                Spacer(Modifier.width(4.dp))
                Text(if (inWatchlist) "In watchlist" else "Watchlist")
            }
        }

        if (title.genres.isNotEmpty()) {
            Spacer(Modifier.height(16.dp))
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                title.genres.forEach { AssistChip(onClick = {}, label = { Text(it) }) }
            }
        }
        title.overview?.let {
            Spacer(Modifier.height(16.dp))
            Text(it, style = MaterialTheme.typography.bodyLarge)
        }
        if (title.platforms.isNotEmpty()) {
            Spacer(Modifier.height(16.dp))
            Text("Platforms", style = MaterialTheme.typography.titleSmall)
            Text(title.platforms.joinToString(", "), style = MaterialTheme.typography.bodyMedium)
        }
        Spacer(Modifier.height(24.dp))
        Text(
            if (title.type == TitleType.GAME) "Data from IGDB" else "Data from TMDB",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.outline,
            modifier = Modifier.fillMaxWidth(),
        )
    }
}

private fun facts(title: TitleRead): String = buildList {
    add(title.type.label)
    title.year?.let { add(it.toString()) }
    title.runtimeMinutes?.let { add(if (title.type == TitleType.SERIES) "$it min/episode" else "${it / 60}h ${it % 60}m") }
    title.details.numberOfSeasons?.let { add("$it season" + if (it == 1) "" else "s") }
    title.details.gameModes?.takeIf { it.isNotEmpty() }?.let { add(it.joinToString(", ")) }
}.joinToString(" · ")
