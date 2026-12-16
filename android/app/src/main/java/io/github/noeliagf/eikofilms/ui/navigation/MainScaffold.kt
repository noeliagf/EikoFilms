package io.github.noeliagf.eikofilms.ui.navigation

import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.MenuBook
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import io.github.noeliagf.eikofilms.ui.diary.DiaryScreen
import io.github.noeliagf.eikofilms.ui.search.SearchScreen
import io.github.noeliagf.eikofilms.ui.title.TitleDetailScreen
import io.github.noeliagf.eikofilms.ui.watchlist.WatchlistScreen
import java.util.UUID
import kotlin.reflect.KClass

private data class Tab(val route: Any, val routeClass: KClass<*>, val label: String, val icon: ImageVector)

private val tabs = listOf(
    Tab(DiaryRoute, DiaryRoute::class, "Diary", Icons.AutoMirrored.Filled.MenuBook),
    Tab(SearchRoute, SearchRoute::class, "Search", Icons.Default.Search),
    Tab(WatchlistRoute, WatchlistRoute::class, "Watchlist", Icons.Default.Bookmark),
)

/** The logged-in app: three tabs at the bottom, and title details pushed on top. */
@Composable
fun MainScaffold() {
    val navController = rememberNavController()
    val backStackEntry by navController.currentBackStackEntryAsState()
    val destination = backStackEntry?.destination
    val openTitle: (UUID) -> Unit = { navController.navigate(TitleDetailRoute(it.toString())) }

    Scaffold(
        bottomBar = {
            NavigationBar {
                tabs.forEach { tab ->
                    NavigationBarItem(
                        selected = destination?.hasRoute(tab.routeClass) == true,
                        onClick = {
                            navController.navigate(tab.route) {
                                // Standard tab behaviour: one copy of each tab, state restored.
                                popUpTo(navController.graph.findStartDestination().id) { saveState = true }
                                launchSingleTop = true
                                restoreState = true
                            }
                        },
                        icon = { Icon(tab.icon, contentDescription = null) },
                        label = { Text(tab.label) },
                    )
                }
            }
        },
    ) { padding ->
        NavHost(navController, startDestination = DiaryRoute, modifier = Modifier.padding(padding)) {
            composable<DiaryRoute> { DiaryScreen(onOpenTitle = openTitle) }
            composable<SearchRoute> { SearchScreen(onOpenTitle = openTitle) }
            composable<WatchlistRoute> { WatchlistScreen(onOpenTitle = openTitle) }
            composable<TitleDetailRoute> { TitleDetailScreen(onBack = { navController.popBackStack() }) }
        }
    }
}
