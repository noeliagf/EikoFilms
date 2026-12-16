package io.github.noeliagf.eikofilms.ui.navigation

import kotlinx.serialization.Serializable

// Type-safe navigation: each screen is a class, its arguments are its properties.
@Serializable data object DiaryRoute
@Serializable data object SearchRoute
@Serializable data object WatchlistRoute
@Serializable data class TitleDetailRoute(val titleId: String)
