package io.github.noeliagf.eikofilms.ui.navigation

import kotlinx.serialization.Serializable

// Type-safe navigation: each screen is a class, its arguments are its properties.
@Serializable data object HomeRoute
@Serializable data class SearchRoute(val byDescription: Boolean = false)
@Serializable data object AssistantRoute
@Serializable data object DiaryRoute
@Serializable data object WatchlistRoute
@Serializable data object StatsRoute
@Serializable data class TitleDetailRoute(val titleId: String)
/** A genre exactly as titles list it; [type] is a TitleType value, or null for every type. */
@Serializable data class GenreRoute(val genre: String, val type: String? = null)
