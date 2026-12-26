package io.github.noeliagf.eikofilms.ui.title

import androidx.compose.foundation.background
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
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.BookmarkBorder
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.IconButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.blur
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import io.github.noeliagf.eikofilms.api.models.TitleRead
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.ui.components.MessageView
import io.github.noeliagf.eikofilms.ui.components.Poster
import io.github.noeliagf.eikofilms.ui.components.PublicRating
import io.github.noeliagf.eikofilms.ui.components.TitleCarousel
import io.github.noeliagf.eikofilms.ui.components.label
import java.util.UUID

private val HeroHeight = 240.dp
private val PosterWidth = 120.dp
private val PosterOverlap = 110.dp

@Composable
fun TitleDetailScreen(
    onBack: () -> Unit,
    onOpenTitle: (UUID) -> Unit = {},
    onOpenGenre: (genre: String, type: TitleType) -> Unit = { _, _ -> },
    viewModel: TitleDetailViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    var showLogSheet by remember { mutableStateOf(false) }

    LaunchedEffect(state.message) {
        state.message?.let {
            snackbar.showSnackbar(it)
            viewModel.messageShown()
        }
    }

    Scaffold(snackbarHost = { SnackbarHost(snackbar) }) { padding ->
        Box(Modifier.fillMaxSize().padding(padding)) {
            val title = state.title
            when {
                state.isLoading -> CircularProgressIndicator(Modifier.align(Alignment.Center))
                state.error != null || title == null ->
                    MessageView(state.error ?: "Not found", actionLabel = "Retry", onAction = viewModel::load)
                else -> TitleDetailContent(
                    title = title,
                    similar = state.similar,
                    inWatchlist = state.inWatchlist,
                    isSaving = state.isSaving,
                    onLog = { showLogSheet = true },
                    onToggleWatchlist = viewModel::toggleWatchlist,
                    onOpenTitle = onOpenTitle,
                    onOpenGenre = { onOpenGenre(it, title.type) },
                )
            }
            // Over the hero image, on a translucent circle so it shows on any poster.
            IconButton(
                onClick = onBack,
                colors = IconButtonDefaults.iconButtonColors(
                    containerColor = MaterialTheme.colorScheme.surfaceContainerHigh.copy(alpha = 0.92f),
                ),
                modifier = Modifier.padding(8.dp),
            ) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back") }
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

/** The poster again, blurred and fading into the page: a backdrop in the title's colours. */
@Composable
private fun Hero(title: TitleRead) {
    val surface = MaterialTheme.colorScheme.surface
    Box(
        Modifier
            .fillMaxWidth()
            .height(HeroHeight)
            .background(MaterialTheme.colorScheme.surfaceContainerHigh),
    ) {
        if (title.posterUrl != null) {
            AsyncImage(
                model = title.posterUrl,
                contentDescription = null,
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize().blur(24.dp).alpha(0.75f),
            )
        }
        Box(
            Modifier.fillMaxSize().background(
                Brush.verticalGradient(0.3f to Color.Transparent, 1f to surface),
            ),
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun TitleDetailContent(
    title: TitleRead,
    similar: List<TitleRead>,
    inWatchlist: Boolean,
    isSaving: Boolean,
    onLog: () -> Unit,
    onToggleWatchlist: () -> Unit,
    onOpenTitle: (UUID) -> Unit,
    onOpenGenre: (String) -> Unit,
) {
    Column(Modifier.verticalScroll(rememberScrollState())) {
        // The poster overlaps the bottom of the hero.
        Box {
            Hero(title)
            Row(
                Modifier.padding(start = 16.dp, end = 16.dp, top = HeroHeight - PosterOverlap),
                verticalAlignment = Alignment.Bottom,
            ) {
                Poster(title.posterUrl, title.type, width = PosterWidth)
                Spacer(Modifier.width(16.dp))
                Column {
                    Text(title.title, style = MaterialTheme.typography.headlineSmall)
                    if (title.originalTitle != null && title.originalTitle != title.title) {
                        Text(title.originalTitle!!, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Spacer(Modifier.height(4.dp))
                    Text(facts(title), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    title.publicRating?.let { rating ->
                        Spacer(Modifier.height(4.dp))
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            PublicRating(rating)
                            title.ratingCount?.let {
                                Spacer(Modifier.width(6.dp))
                                Text(
                                    "($it votes)",
                                    style = MaterialTheme.typography.labelMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                }
            }
        }

        Column(Modifier.padding(top = 16.dp)) {
            Column(Modifier.padding(horizontal = 16.dp)) {
                if (title.creators.isNotEmpty()) {
                    val role = when (title.type) {
                        TitleType.MOVIE -> "Directed by"
                        TitleType.SERIES -> "Created by"
                        TitleType.GAME -> "Developed by"
                    }
                    Text("$role ${title.creators.joinToString(", ")}", style = MaterialTheme.typography.bodyMedium)
                    Spacer(Modifier.height(16.dp))
                }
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
                        // Each genre opens the best-rated titles of that genre.
                        title.genres.forEach { genre ->
                            AssistChip(
                                onClick = { onOpenGenre(genre) },
                                label = { Text(genre) },
                                trailingIcon = { Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, null, Modifier.size(18.dp)) },
                            )
                        }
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
            }
            if (similar.isNotEmpty()) {
                Spacer(Modifier.height(28.dp))
                TitleCarousel("More like this", similar, onOpenTitle)
            }
            Spacer(Modifier.height(24.dp))
            Text(
                if (title.type == TitleType.GAME) "Data from IGDB" else "Data from TMDB",
                style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.outline,
                modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp),
            )
        }
    }
}

private fun facts(title: TitleRead): String = buildList {
    add(title.type.label)
    title.year?.let { add(it.toString()) }
    title.runtimeMinutes?.let { add(if (title.type == TitleType.SERIES) "$it min/episode" else "${it / 60}h ${it % 60}m") }
    title.details.numberOfSeasons?.let { add("$it season" + if (it == 1) "" else "s") }
    title.details.gameModes?.takeIf { it.isNotEmpty() }?.let { add(it.joinToString(", ")) }
}.joinToString(" · ")
