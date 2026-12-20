package io.github.noeliagf.eikofilms.ui.components

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import io.github.noeliagf.eikofilms.api.models.TitleRead
import java.math.BigDecimal
import java.util.UUID

/**
 * The public rating (TMDB or IGDB voters, 0-10), in the secondary colour so it never reads as
 * the user's own rating, which is amber.
 */
@Composable
fun PublicRating(rating: BigDecimal, modifier: Modifier = Modifier) {
    val text = rating.setScale(1, java.math.RoundingMode.HALF_UP).toPlainString()
    Row(
        modifier.semantics(mergeDescendants = true) { contentDescription = "Rated $text out of 10" },
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(Icons.Default.Star, null, Modifier.size(14.dp), tint = MaterialTheme.colorScheme.secondary)
        Spacer(Modifier.width(2.dp))
        Text(text, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.secondary)
    }
}

/** A poster with its name underneath, for carousels. */
@Composable
fun PosterCard(title: TitleRead, onClick: () -> Unit, modifier: Modifier = Modifier, width: Dp = 112.dp) {
    Column(
        modifier
            .width(width)
            .clip(RoundedCornerShape(8.dp))
            .clickable(onClick = onClick),
    ) {
        Poster(title.posterUrl, title.type, width = width)
        Spacer(Modifier.height(6.dp))
        Text(
            title.title,
            style = MaterialTheme.typography.bodyMedium,
            maxLines = 2,
            minLines = 2,
            overflow = TextOverflow.Ellipsis,
        )
        Row(verticalAlignment = Alignment.CenterVertically) {
            title.year?.let {
                Text("$it", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Spacer(Modifier.width(8.dp))
            }
            title.publicRating?.let { PublicRating(it) }
        }
    }
}

/** A titled, horizontally scrolling row of posters. */
@Composable
fun TitleCarousel(
    heading: String,
    titles: List<TitleRead>,
    onOpenTitle: (UUID) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(modifier) {
        Text(
            heading,
            style = MaterialTheme.typography.titleLarge,
            modifier = Modifier.padding(horizontal = 16.dp),
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
        Spacer(Modifier.height(12.dp))
        LazyRow(
            contentPadding = PaddingValues(horizontal = 16.dp),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            items(titles, key = { it.id }) { title ->
                PosterCard(title, onClick = { onOpenTitle(title.id) })
            }
        }
    }
}
