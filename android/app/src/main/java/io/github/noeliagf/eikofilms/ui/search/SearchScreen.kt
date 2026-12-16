package io.github.noeliagf.eikofilms.ui.search

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Clear
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.noeliagf.eikofilms.api.models.TitleSummary
import io.github.noeliagf.eikofilms.ui.components.MessageView
import io.github.noeliagf.eikofilms.ui.components.TitleRow
import io.github.noeliagf.eikofilms.ui.components.TypeFilter
import java.util.UUID

@Composable
fun SearchScreen(onOpenTitle: (UUID) -> Unit, viewModel: SearchViewModel = hiltViewModel()) {
    val query by viewModel.query.collectAsStateWithLifecycle()
    val type by viewModel.type.collectAsStateWithLifecycle()
    val results by viewModel.results.collectAsStateWithLifecycle()

    Column(Modifier.fillMaxSize()) {
        OutlinedTextField(
            value = query,
            onValueChange = viewModel::onQueryChange,
            placeholder = { Text("Movies, series or games") },
            leadingIcon = { Icon(Icons.Default.Search, null) },
            trailingIcon = {
                if (query.isNotEmpty()) {
                    IconButton(onClick = { viewModel.onQueryChange("") }) { Icon(Icons.Default.Clear, "Clear") }
                }
            },
            singleLine = true,
            modifier = Modifier.fillMaxWidth().padding(16.dp),
        )
        TypeFilter(selected = type, onSelect = viewModel::onTypeChange)
        Box(Modifier.fillMaxSize().padding(top = 8.dp)) {
            when (val r = results) {
                SearchResults.Idle -> MessageView("Search TMDB and IGDB for something to log.")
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
                            )
                        }
                    }
                }
            }
        }
    }
}
