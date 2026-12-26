package io.github.noeliagf.eikofilms.data.repository

import io.github.noeliagf.eikofilms.api.models.ChatMessage
import io.github.noeliagf.eikofilms.api.models.ChatResponse
import io.github.noeliagf.eikofilms.api.models.EntryCreate
import io.github.noeliagf.eikofilms.api.models.EntryPage
import io.github.noeliagf.eikofilms.api.models.EntryRead
import io.github.noeliagf.eikofilms.api.models.EntryStatus
import io.github.noeliagf.eikofilms.api.models.EntryUpdate
import io.github.noeliagf.eikofilms.api.models.HomeSection
import io.github.noeliagf.eikofilms.api.models.StatsRead
import io.github.noeliagf.eikofilms.api.models.TitleRead
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.api.models.WatchlistItemRead
import io.github.noeliagf.eikofilms.data.auth.Session
import kotlinx.coroutines.flow.StateFlow
import java.util.UUID

const val GENRE_PAGE_SIZE = 30

// Interfaces, so ViewModels can be unit-tested with in-memory fakes.

interface AuthRepository {
    val session: StateFlow<Session>
    suspend fun login(email: String, password: String): Result<Unit>
    suspend fun register(email: String, password: String): Result<Unit>
    suspend fun logout()
}

interface CatalogRepository {
    /** By name, live from TMDB and IGDB. */
    suspend fun search(query: String, type: TitleType?): Result<List<TitleRead>>
    /** By meaning ("cozy farming game"), over the titles the catalog already holds. */
    suspend fun discover(query: String, type: TitleType?): Result<List<TitleRead>>
    suspend fun getTitle(id: UUID): Result<TitleRead>
    suspend fun similar(id: UUID): Result<List<TitleRead>>
    /** The best-rated titles of a genre, a page at a time; a short page means the end. */
    suspend fun byGenre(genre: String, type: TitleType?, offset: Int, limit: Int = GENRE_PAGE_SIZE): Result<List<TitleRead>>
    suspend fun home(): Result<List<HomeSection>>
}

interface AssistantRepository {
    /** The whole conversation, oldest first, ending with the user's message: the API keeps no state. */
    suspend fun chat(messages: List<ChatMessage>): Result<ChatResponse>
}

interface StatsRepository {
    suspend fun mine(): Result<StatsRead>
}

interface DiaryRepository {
    suspend fun list(type: TitleType?, status: EntryStatus?, offset: Int, limit: Int = 30): Result<EntryPage>
    suspend fun create(entry: EntryCreate): Result<EntryRead>
    suspend fun update(id: UUID, update: EntryUpdate): Result<EntryRead>
    suspend fun delete(id: UUID): Result<Unit>
}

interface WatchlistRepository {
    suspend fun list(): Result<List<WatchlistItemRead>>
    suspend fun add(titleId: UUID): Result<WatchlistItemRead>
    suspend fun remove(titleId: UUID): Result<Unit>
}
