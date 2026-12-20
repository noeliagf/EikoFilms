package io.github.noeliagf.eikofilms.ui.stats

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.RoundRect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import io.github.noeliagf.eikofilms.api.models.TitleType

/*
 * Small hand-drawn charts (no chart library). Following the data-viz rules: thin bars with
 * 4dp rounded tops on a shared baseline, a 2dp surface gap between stacked segments, no
 * gridlines, labels in text colours (never the series colour), a legend for the series and a
 * contentDescription with every value, so nothing depends on colour alone.
 */

/** One fixed colour per type, the same in every chart: categorical slots 1-3 (blue, orange, aqua). */
@Composable
fun typeColor(type: TitleType): Color {
    val dark = MaterialTheme.colorScheme.surface.luminance() < 0.5f
    return when (type) {
        TitleType.MOVIE -> if (dark) Color(0xFF338CED) else Color(0xFF257DE0)
        TitleType.SERIES -> if (dark) Color(0xFFE76624) else Color(0xFFF47230)
        TitleType.GAME -> if (dark) Color(0xFF00A888) else Color(0xFF00B894)
    }
}

/** A bar's segments, bottom to top. */
data class BarSegments(val values: List<Int>) {
    val total get() = values.sum()
}

private val Gap = 2.dp
private val Corner = 4.dp

/**
 * Vertical bars on one baseline, stacked when a bar has several segments. Totals are written
 * above the bars that aren't empty; a tap selects a bar.
 */
@Composable
fun BarChart(
    bars: List<BarSegments>,
    colors: List<Color>,
    labels: List<String>,
    description: String,
    modifier: Modifier = Modifier,
    selected: Int? = null,
    onSelect: ((Int) -> Unit)? = null,
) {
    val measurer = rememberTextMeasurer()
    val labelStyle = MaterialTheme.typography.labelSmall
    val textColor = MaterialTheme.colorScheme.onSurfaceVariant
    val strong = MaterialTheme.colorScheme.onSurface
    val baselineColor = MaterialTheme.colorScheme.outlineVariant
    val selectionColor = MaterialTheme.colorScheme.surfaceContainerHigh
    val max = (bars.maxOfOrNull { it.total } ?: 0).coerceAtLeast(1)

    Column(modifier.semantics { contentDescription = description }) {
        Canvas(
            Modifier
                .fillMaxWidth()
                .height(140.dp)
                .then(
                    if (onSelect == null) Modifier else Modifier.pointerInput(bars.size) {
                        detectTapGestures { offset ->
                            val i = (offset.x / (size.width / bars.size)).toInt().coerceIn(0, bars.lastIndex)
                            onSelect(i)
                        }
                    },
                ),
        ) {
            val slot = size.width / bars.size
            val barWidth = (slot * 0.6f).coerceAtMost(28.dp.toPx())
            val top = 18.dp.toPx() // room for the total above the tallest bar
            val unit = (size.height - top) / max
            bars.forEachIndexed { i, bar ->
                val x = i * slot + (slot - barWidth) / 2
                if (i == selected) {
                    drawRect(selectionColor, Offset(i * slot, 0f), Size(slot, size.height))
                }
                var y = size.height
                val drawn = bar.values.withIndex().filter { it.value > 0 }
                drawn.forEachIndexed { n, (series, value) ->
                    val h = value * unit
                    val isTop = n == drawn.lastIndex
                    // The gap comes out of the segment, so totals stay to scale.
                    val gap = if (isTop) 0f else Gap.toPx()
                    roundedTopBar(colors[series], x, y - h, barWidth, h - gap, rounded = isTop)
                    y -= h
                }
                if (bar.total > 0) {
                    val text = measurer.measure("${bar.total}", labelStyle.copy(color = if (i == selected) strong else textColor))
                    drawText(text, topLeft = Offset(x + barWidth / 2 - text.size.width / 2, y - text.size.height - 2.dp.toPx()))
                }
            }
            drawLine(baselineColor, Offset(0f, size.height), Offset(size.width, size.height), 1.dp.toPx())
        }
        Row(Modifier.fillMaxWidth().padding(top = 4.dp)) {
            labels.forEachIndexed { i, label ->
                Text(
                    label,
                    style = labelStyle,
                    color = if (i == selected) strong else textColor,
                    textAlign = TextAlign.Center,
                    maxLines = 1,
                    modifier = Modifier.weight(1f),
                )
            }
        }
    }
}

private fun DrawScope.roundedTopBar(color: Color, x: Float, y: Float, width: Float, height: Float, rounded: Boolean) {
    if (height <= 0f) return
    val r = if (rounded) CornerRadius(Corner.toPx().coerceAtMost(height)) else CornerRadius.Zero
    val path = Path().apply {
        addRoundRect(RoundRect(x, y, x + width, y + height, topLeftCornerRadius = r, topRightCornerRadius = r))
    }
    drawPath(path, color)
}

/** Horizontal bars from a common left edge, the value written at the end. */
@Composable
fun HorizontalBars(
    rows: List<Triple<String, Int, Color>>,
    description: String,
    modifier: Modifier = Modifier,
) {
    val max = (rows.maxOfOrNull { it.second } ?: 0).coerceAtLeast(1)
    Column(modifier.semantics(mergeDescendants = true) { contentDescription = description }, verticalArrangement = Arrangement.spacedBy(10.dp)) {
        rows.forEach { (label, value, color) ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    label,
                    style = MaterialTheme.typography.bodyMedium,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.width(112.dp),
                )
                Box(Modifier.weight(1f)) {
                    if (value > 0) {
                        Box(
                            Modifier
                                .fillMaxWidth(value.toFloat() / max)
                                .height(12.dp)
                                .background(color, RoundedCornerShape(topEnd = Corner, bottomEnd = Corner)),
                        )
                    }
                }
                Text(
                    "$value",
                    style = MaterialTheme.typography.labelLarge,
                    textAlign = TextAlign.End,
                    modifier = Modifier.width(36.dp),
                )
            }
        }
    }
}

@Composable
fun Legend(items: List<Pair<String, Color>>, modifier: Modifier = Modifier) {
    Row(modifier, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
        items.forEach { (label, color) ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(10.dp).background(color, RoundedCornerShape(2.dp)))
                Spacer(Modifier.width(6.dp))
                Text(label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}
