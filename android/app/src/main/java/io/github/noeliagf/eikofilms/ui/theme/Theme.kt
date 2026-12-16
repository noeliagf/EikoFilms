package io.github.noeliagf.eikofilms.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// "Cinema at night": warm amber accents (marquee lights) over deep plum.
private val Amber = Color(0xFFFFB547)
private val AmberDark = Color(0xFF8A5A00)
private val Plum = Color(0xFF121016)
private val PlumSurface = Color(0xFF1C1921)
private val PlumSurfaceHigh = Color(0xFF2A2630)
private val Teal = Color(0xFF6ED3C4)

private val DarkColors = darkColorScheme(
    primary = Amber,
    onPrimary = Color(0xFF2B1A00),
    primaryContainer = Color(0xFF4A3300),
    onPrimaryContainer = Color(0xFFFFDDB0),
    secondary = Teal,
    onSecondary = Color(0xFF00382F),
    secondaryContainer = Color(0xFF1F4D45),
    onSecondaryContainer = Color(0xFFB8F0E5),
    background = Plum,
    onBackground = Color(0xFFE9E1EC),
    surface = Plum,
    onSurface = Color(0xFFE9E1EC),
    surfaceVariant = PlumSurfaceHigh,
    onSurfaceVariant = Color(0xFFCAC2CF),
    surfaceContainer = PlumSurface,
    surfaceContainerHigh = PlumSurfaceHigh,
    surfaceContainerLow = Color(0xFF17141B),
    outline = Color(0xFF948D99),
)

private val LightColors = lightColorScheme(
    primary = AmberDark,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFFFDDB0),
    onPrimaryContainer = Color(0xFF2B1A00),
    secondary = Color(0xFF006B5E),
    onSecondary = Color.White,
    // Selected chips, tabs and segmented buttons: warm, not Material's default lilac.
    secondaryContainer = Color(0xFFFFE3BF),
    onSecondaryContainer = Color(0xFF2B1A00),
    background = Color(0xFFFFF8F4),
    surface = Color(0xFFFFF8F4),
    surfaceContainerLow = Color(0xFFFBF1EA),
    surfaceContainer = Color(0xFFF6ECE4),
    surfaceContainerHigh = Color(0xFFF0E6DE),
    surfaceVariant = Color(0xFFF0E0D0),
)

@Composable
fun EikoFilmsTheme(darkTheme: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = if (darkTheme) DarkColors else LightColors, content = content)
}
