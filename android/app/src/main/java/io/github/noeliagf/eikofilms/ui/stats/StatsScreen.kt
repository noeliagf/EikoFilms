package io.github.noeliagf.eikofilms.ui.stats

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.noeliagf.eikofilms.api.models.MonthCount
import io.github.noeliagf.eikofilms.api.models.StatsRead
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.ui.components.MessageView
import java.math.RoundingMode
import java.time.YearMonth
import java.time.format.DateTimeFormatter
import java.time.format.TextStyle
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun StatsScreen(onBack: () -> Unit, viewModel: StatsViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    Column(Modifier.fillMaxSize()) {
        TopAppBar(
            title = { Text("Your stats") },
            navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back") } },
        )
        Box(Modifier.fillMaxSize()) {
            val stats = state.stats
            when {
                state.isLoading -> CircularProgressIndicator(Modifier.align(Alignment.Center))
                state.error != null || stats == null ->
                    MessageView(state.error ?: "Couldn't load your stats", actionLabel = "Retry", onAction = viewModel::load)
                stats.byType.all { it.completed + it.inProgress + it.dropped == 0 } ->
                    MessageView("Log something you watched or played to see your stats here.")
                else -> StatsContent(stats, state.selectedMonth, viewModel::selectMonth)
            }
        }
    }
}

@Composable
private fun StatsContent(stats: StatsRead, selectedMonth: Int?, onSelectMonth: (Int) -> Unit) {
    val types = TitleType.entries
    val typeColors = types.map { typeColor(it) }
    val primary = MaterialTheme.colorScheme.primary

    Column(
        Modifier.verticalScroll(rememberScrollState()).padding(horizontal = 16.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(28.dp),
    ) {
        Headlines(stats)

        Section("Finished per month") {
            val months = stats.completedByMonth
            Legend(types.map { it.plural() to typeColor(it) })
            Spacer(Modifier.height(12.dp))
            BarChart(
                bars = months.map { BarSegments(listOf(it.movie, it.series, it.game)) },
                colors = typeColors,
                labels = months.map { monthLetter(it.month) },
                description = "Finished per month. " + months.joinToString("; ") { "${monthName(it.month)}: ${breakdown(it)}" },
                selected = selectedMonth,
                onSelect = onSelectMonth,
            )
            selectedMonth?.let { months.getOrNull(it) }?.let { month ->
                Spacer(Modifier.height(8.dp))
                Text(
                    "${monthName(month.month)}: ${breakdown(month)}",
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
        }

        Section("Your ratings") {
            val ratings = stats.ratingDistribution
            BarChart(
                bars = ratings.map { BarSegments(listOf(it.count)) },
                colors = listOf(primary),
                labels = ratings.map { "${it.rating}" },
                description = "Your ratings, from 1 to 10. " + ratings.joinToString("; ") { "${it.rating}: ${it.count}" },
            )
        }

        Section("Finished by type") {
            HorizontalBars(
                rows = stats.byType.map { Triple(it.type.plural(), it.completed, typeColor(it.type)) },
                description = "Finished by type. " + stats.byType.joinToString("; ") { "${it.type.plural()}: ${it.completed}" },
            )
            Spacer(Modifier.height(8.dp))
            stats.byType.filter { it.averageRating != null }.forEach {
                Text(
                    "${it.type.plural()}: average ${it.averageRating!!.setScale(1, RoundingMode.HALF_UP)}/10" +
                        (if (it.inProgress > 0) " · ${it.inProgress} in progress" else "") +
                        (if (it.dropped > 0) " · ${it.dropped} dropped" else ""),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }

        if (stats.topGenres.isNotEmpty()) {
            Section("Top genres") {
                HorizontalBars(
                    rows = stats.topGenres.map { Triple(it.genre, it.count, primary) },
                    description = "Top genres. " + stats.topGenres.joinToString("; ") { "${it.genre}: ${it.count}" },
                )
            }
        }
        Spacer(Modifier.height(8.dp))
    }
}

/** The four numbers people look for first, as tiles. */
@Composable
private fun Headlines(stats: StatsRead) {
    val finished = stats.byType.sumOf { it.completed }
    val gameHours = stats.byType.sumOf { it.hoursPlayed.toDouble() }.toInt()
    val movieHours = stats.movieMinutesWatched / 60
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Tile("$finished", "titles finished", Modifier.weight(1f))
            // Runtimes come with a title's details: with none known, "0 h" would mislead.
            if (movieHours > 0) {
                Tile("$movieHours h", "of movies", Modifier.weight(1f))
            } else {
                Tile(averageRating(stats)?.let { "%.1f".format(Locale.ENGLISH, it) } ?: "–", "average rating", Modifier.weight(1f))
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Tile("$gameHours h", "played", Modifier.weight(1f))
            Tile("${stats.watchlistSize}", "on your watchlist", Modifier.weight(1f))
        }
    }
}

@Composable
private fun Tile(value: String, label: String, modifier: Modifier = Modifier) {
    Surface(
        color = MaterialTheme.colorScheme.surfaceContainer,
        shape = RoundedCornerShape(16.dp),
        // Read as one item: "4, titles finished".
        modifier = modifier.semantics(mergeDescendants = true) {},
    ) {
        Column(Modifier.padding(16.dp)) {
            Text(value, style = MaterialTheme.typography.headlineMedium)
            Text(label, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun Section(title: String, content: @Composable () -> Unit) {
    Column(Modifier.fillMaxWidth()) {
        Text(title, style = MaterialTheme.typography.titleLarge, modifier = Modifier.semantics { heading() })
        Spacer(Modifier.height(12.dp))
        content()
    }
}

internal fun averageRating(stats: StatsRead): Double? {
    val rated = stats.ratingDistribution.sumOf { it.count }
    return if (rated == 0) null else stats.ratingDistribution.sumOf { it.rating * it.count }.toDouble() / rated
}

private fun TitleType.plural() = when (this) {
    TitleType.MOVIE -> "Movies"
    TitleType.SERIES -> "Series"
    TitleType.GAME -> "Games"
}

private val MONTH = DateTimeFormatter.ofPattern("yyyy-MM")

internal fun monthLetter(month: String): String =
    YearMonth.parse(month, MONTH).month.getDisplayName(TextStyle.NARROW, Locale.ENGLISH)

internal fun monthName(month: String): String = YearMonth.parse(month, MONTH).let {
    "${it.month.getDisplayName(TextStyle.FULL, Locale.ENGLISH)} ${it.year}"
}

internal fun breakdown(month: MonthCount): String {
    val parts = listOf(month.movie to "movie", month.series to "series", month.game to "game")
        .filter { it.first > 0 }
        .map { (n, noun) -> "$n $noun" + if (n > 1 && noun != "series") "s" else "" }
    return parts.joinToString(", ").ifEmpty { "nothing finished" }
}
