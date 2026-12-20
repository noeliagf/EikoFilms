package io.github.noeliagf.eikofilms.ui.search

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.SuggestionChip
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.noeliagf.eikofilms.api.models.TitleSummary
import io.github.noeliagf.eikofilms.ui.components.MessageView
import io.github.noeliagf.eikofilms.ui.components.PublicRating
import io.github.noeliagf.eikofilms.ui.components.TitleRow
import io.github.noeliagf.eikofilms.ui.components.TypeFilter
import java.util.UUID

@Composable
fun SearchScreen(onOpenTitle: (UUID) -> Unit, viewModel: SearchViewModel = hiltViewModel()) {
    val query by viewModel.query.collectAsStateWithLifecycle()
    val type by viewModel.type.collectAsStateWithLifecycle()
    val searchBy by viewModel.searchBy.collectAsStateWithLifecycle()
    val results by viewModel.results.collectAsStateWithLifecycle()
    val focus = remember { FocusRequester() }

    // Coming from the home screen's "describe what you're in the mood for": start typing.
    LaunchedEffect(Unit) { if (searchBy == SearchBy.DESCRIPTION && query.isEmpty()) focus.requestFocus() }

    Column(Modifier.fillMaxSize()) {
        OutlinedTextField(
            value = query,
            onValueChange = viewModel::onQueryChange,
            placeholder = {
                Text(if (searchBy == SearchBy.NAME) "Movies, series or games" else "e.g. slow-burn space mystery")
            },
            leadingIcon = { Icon(if (searchBy == SearchBy.NAME) Icons.Default.Search else Icons.Default.AutoAwesome, null) },
            trailingIcon = {
                if (query.isNotEmpty()) {
                    IconButton(onClick = { viewModel.onQueryChange("") }) { Icon(Icons.Default.Clear, "Clear") }
                }
            },
            singleLine = true,
            modifier = Modifier.fillMaxWidth().padding(start = 16.dp, end = 16.dp, top = 16.dp).focusRequester(focus),
        )
        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth().padding(16.dp)) {
            SearchBy.entries.forEachIndexed { index, option ->
                SegmentedButton(
                    selected = searchBy == option,
                    onClick = { viewModel.onSearchByChange(option) },
                    shape = SegmentedButtonDefaults.itemShape(index, SearchBy.entries.size),
                ) { Text(if (option == SearchBy.NAME) "By name" else "By description") }
            }
        }
        TypeFilter(selected = type, onSelect = viewModel::onTypeChange)
        Box(Modifier.fillMaxSize().padding(top = 8.dp)) {
            when (val r = results) {
                SearchResults.Idle -> Suggestions(searchBy, onSuggestion = viewModel::onSuggestion)
                SearchResults.Loading -> CircularProgressIndicator(Modifier.align(Alignment.Center))
                is SearchResults.Error -> MessageView(r.message, actionLabel = "Retry", onAction = viewModel::retry)
                is SearchResults.Success -> if (r.titles.isEmpty()) {
                    MessageView("Nothing found for \"$query\".")
                } else {
                    LazyColumn {
                        items(r.titles, key = { it.id }) { title ->
                            TitleRow(
                                title = TitleSummary(title.id, title.type, title.title, title.year, title.posterUrl),
                                supporting = title.genres.take(3).joinToString(", ").ifEmpty { null },
                                modifier = Modifier.clickable { onOpenTitle(title.id) },
                                trailing = { title.publicRating?.let { PublicRating(it) } },
                            )
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Suggestions(searchBy: SearchBy, onSuggestion: (String) -> Unit) {
    Column(Modifier.verticalScroll(rememberScrollState()).padding(16.dp)) {
        Text(
            if (searchBy == SearchBy.NAME) {
                "Type a name to search TMDB and IGDB, or describe what you feel like:"
            } else {
                "Describe it in your own words, in any language. Try:"
            },
            style = MaterialTheme.typography.bodyLarge,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Spacer(Modifier.height(12.dp))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            SEARCH_SUGGESTIONS.forEach { text ->
                SuggestionChip(
                    onClick = { onSuggestion(text) },
                    label = { Text(text) },
                    icon = { Icon(Icons.Default.AutoAwesome, null) },
                )
            }
        }
    }
}
