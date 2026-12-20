package io.github.noeliagf.eikofilms.di

import dagger.Binds
import io.github.noeliagf.eikofilms.data.auth.TokenSource
import io.github.noeliagf.eikofilms.data.auth.TokenStore
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import io.github.noeliagf.eikofilms.data.repository.AssistantRepository
import io.github.noeliagf.eikofilms.data.repository.AssistantRepositoryImpl
import io.github.noeliagf.eikofilms.data.repository.AuthRepository
import io.github.noeliagf.eikofilms.data.repository.AuthRepositoryImpl
import io.github.noeliagf.eikofilms.data.repository.CatalogRepository
import io.github.noeliagf.eikofilms.data.repository.CatalogRepositoryImpl
import io.github.noeliagf.eikofilms.data.repository.DiaryRepository
import io.github.noeliagf.eikofilms.data.repository.DiaryRepositoryImpl
import io.github.noeliagf.eikofilms.data.repository.StatsRepository
import io.github.noeliagf.eikofilms.data.repository.StatsRepositoryImpl
import io.github.noeliagf.eikofilms.data.repository.WatchlistRepository
import io.github.noeliagf.eikofilms.data.repository.WatchlistRepositoryImpl

/** Tells Hilt which implementation to inject for each repository interface. */
@Module
@InstallIn(SingletonComponent::class)
abstract class RepositoryModule {
    @Binds abstract fun auth(impl: AuthRepositoryImpl): AuthRepository
    @Binds abstract fun catalog(impl: CatalogRepositoryImpl): CatalogRepository
    @Binds abstract fun assistant(impl: AssistantRepositoryImpl): AssistantRepository
    @Binds abstract fun diary(impl: DiaryRepositoryImpl): DiaryRepository
    @Binds abstract fun stats(impl: StatsRepositoryImpl): StatsRepository
    @Binds abstract fun watchlist(impl: WatchlistRepositoryImpl): WatchlistRepository
    @Binds abstract fun tokens(impl: TokenStore): TokenSource
}
