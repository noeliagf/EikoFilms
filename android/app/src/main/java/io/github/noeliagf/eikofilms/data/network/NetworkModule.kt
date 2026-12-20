package io.github.noeliagf.eikofilms.data.network

import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import io.github.noeliagf.eikofilms.BuildConfig
import io.github.noeliagf.eikofilms.api.apis.AssistantApi
import io.github.noeliagf.eikofilms.api.apis.AuthApi
import io.github.noeliagf.eikofilms.api.apis.DiaryApi
import io.github.noeliagf.eikofilms.api.apis.HomeApi
import io.github.noeliagf.eikofilms.api.apis.StatsApi
import io.github.noeliagf.eikofilms.api.apis.TitlesApi
import io.github.noeliagf.eikofilms.api.apis.WatchlistApi
import io.github.noeliagf.eikofilms.api.infrastructure.Serializer
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object NetworkModule {
    private const val ASSISTANT_TIMEOUT_S = 120

    @Provides
    @Singleton
    fun provideOkHttp(authInterceptor: AuthInterceptor): OkHttpClient = OkHttpClient.Builder()
        .addInterceptor(authInterceptor)
        .apply {
            if (BuildConfig.DEBUG) {
                // BASIC: method, URL, status and timing. Never BODY/HEADERS: they'd log the token.
                addInterceptor(HttpLoggingInterceptor().setLevel(HttpLoggingInterceptor.Level.BASIC))
            }
        }
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS) // searches wait on TMDB and IGDB
        // The assistant may look several things up before it answers: give it longer.
        .addInterceptor { chain ->
            val slow = "/assistant/" in chain.request().url.encodedPath // also behind a path prefix
            chain.withReadTimeout(if (slow) ASSISTANT_TIMEOUT_S else 30, TimeUnit.SECONDS).proceed(chain.request())
        }
        .build()

    @Provides
    @Singleton
    fun provideRetrofit(client: OkHttpClient): Retrofit = Retrofit.Builder()
        .baseUrl(BuildConfig.API_BASE_URL)
        .client(client)
        // The generated code's Json knows how to (de)serialize UUID, LocalDate, BigDecimal...
        .addConverterFactory(Serializer.kotlinxSerializationJson.asConverterFactory("application/json".toMediaType()))
        .build()

    @Provides fun provideAuthApi(retrofit: Retrofit): AuthApi = retrofit.create(AuthApi::class.java)
    @Provides fun provideTitlesApi(retrofit: Retrofit): TitlesApi = retrofit.create(TitlesApi::class.java)
    @Provides fun provideDiaryApi(retrofit: Retrofit): DiaryApi = retrofit.create(DiaryApi::class.java)
    @Provides fun provideWatchlistApi(retrofit: Retrofit): WatchlistApi = retrofit.create(WatchlistApi::class.java)
    @Provides fun provideStatsApi(retrofit: Retrofit): StatsApi = retrofit.create(StatsApi::class.java)
    @Provides fun provideAssistantApi(retrofit: Retrofit): AssistantApi = retrofit.create(AssistantApi::class.java)
    @Provides fun provideHomeApi(retrofit: Retrofit): HomeApi = retrofit.create(HomeApi::class.java)
}
