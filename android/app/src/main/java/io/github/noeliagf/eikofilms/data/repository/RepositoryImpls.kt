package io.github.noeliagf.eikofilms.data.repository

import io.github.noeliagf.eikofilms.api.apis.AssistantApi
import io.github.noeliagf.eikofilms.api.models.ChatMessage
import io.github.noeliagf.eikofilms.api.models.ChatRequest
import io.github.noeliagf.eikofilms.api.apis.AuthApi
import io.github.noeliagf.eikofilms.api.apis.StatsApi
import io.github.noeliagf.eikofilms.api.apis.DiaryApi
import io.github.noeliagf.eikofilms.api.apis.HomeApi
import io.github.noeliagf.eikofilms.api.apis.TitlesApi
import io.github.noeliagf.eikofilms.api.apis.WatchlistApi
import io.github.noeliagf.eikofilms.api.models.EntryCreate
import io.github.noeliagf.eikofilms.api.models.EntryStatus
import io.github.noeliagf.eikofilms.api.models.EntryUpdate
import io.github.noeliagf.eikofilms.api.models.LoginRequest
import io.github.noeliagf.eikofilms.api.models.RegisterRequest
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.api.models.WatchlistAdd
import io.github.noeliagf.eikofilms.data.auth.TokenStore
import io.github.noeliagf.eikofilms.data.network.apiCall
import java.util.UUID
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class AuthRepositoryImpl @Inject constructor(
    private val api: AuthApi,
    private val tokenStore: TokenStore,
) : AuthRepository {
    override val session = tokenStore.session

    override suspend fun login(email: String, password: String) =
        apiCall { api.login(LoginRequest(email.trim(), password)) }.map { tokenStore.save(it.accessToken) }

    override suspend fun register(email: String, password: String) =
        apiCall { api.register(RegisterRequest(email.trim(), password)) }.map { tokenStore.save(it.accessToken) }

    override suspend fun logout() = tokenStore.clear()
}

class CatalogRepositoryImpl @Inject constructor(
    private val api: TitlesApi,
    private val homeApi: HomeApi,
) : CatalogRepository {
    override suspend fun search(query: String, type: TitleType?) = apiCall { api.searchTitles(query, type, limit = 20) }

    override suspend fun discover(query: String, type: TitleType?) =
        apiCall { api.discoverTitles(query, type, limit = 20) }.map { hits -> hits.map { it.title } }

    override suspend fun getTitle(id: UUID) = apiCall { api.getTitle(id) }
    override suspend fun similar(id: UUID) = apiCall { api.similarTitles(id) }
    override suspend fun byGenre(genre: String, type: TitleType?, offset: Int, limit: Int) =
        apiCall { api.titlesByGenre(genre, type, limit = limit, offset = offset) }
    override suspend fun home() = apiCall { homeApi.getHome() }.map { it.sections }
}

class AssistantRepositoryImpl @Inject constructor(private val api: AssistantApi) : AssistantRepository {
    override suspend fun chat(messages: List<ChatMessage>) = apiCall { api.chat(ChatRequest(messages)) }
}

class StatsRepositoryImpl @Inject constructor(private val api: StatsApi) : StatsRepository {
    override suspend fun mine() = apiCall { api.getMyStats() }
}

class DiaryRepositoryImpl @Inject constructor(private val api: DiaryApi) : DiaryRepository {
    override suspend fun list(type: TitleType?, status: EntryStatus?, offset: Int, limit: Int) =
        apiCall { api.listEntries(type, status, limit, offset) }

    override suspend fun create(entry: EntryCreate) = apiCall { api.createEntry(entry) }
    override suspend fun update(id: UUID, update: EntryUpdate) = apiCall { api.updateEntry(id, update) }
    override suspend fun delete(id: UUID) = apiCall { api.deleteEntry(id) }
}

class WatchlistRepositoryImpl @Inject constructor(private val api: WatchlistApi) : WatchlistRepository {
    override suspend fun list() = apiCall { api.listWatchlist() }
    override suspend fun add(titleId: UUID) = apiCall { api.addToWatchlist(WatchlistAdd(titleId)) }
    override suspend fun remove(titleId: UUID) = apiCall { api.removeFromWatchlist(titleId) }
}
