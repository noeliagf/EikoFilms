package io.github.noeliagf.eikofilms

import io.github.noeliagf.eikofilms.api.models.CatalogSource
import io.github.noeliagf.eikofilms.api.models.GenreCount
import io.github.noeliagf.eikofilms.api.models.MonthCount
import io.github.noeliagf.eikofilms.api.models.RatingCount
import io.github.noeliagf.eikofilms.api.models.StatsRead
import io.github.noeliagf.eikofilms.api.models.TypeStats
import io.github.noeliagf.eikofilms.data.repository.StatsRepository
import java.math.BigDecimal
import io.github.noeliagf.eikofilms.api.models.ChatMessage
import io.github.noeliagf.eikofilms.api.models.ChatResponse
import io.github.noeliagf.eikofilms.api.models.Recommendation
import io.github.noeliagf.eikofilms.api.models.ToolCall
import io.github.noeliagf.eikofilms.data.repository.AssistantRepository
import kotlinx.coroutines.CompletableDeferred
import io.github.noeliagf.eikofilms.api.models.EntryCreate
import io.github.noeliagf.eikofilms.api.models.EntryPage
import io.github.noeliagf.eikofilms.api.models.EntryRead
import io.github.noeliagf.eikofilms.api.models.EntryStatus
import io.github.noeliagf.eikofilms.api.models.EntryUpdate
import io.github.noeliagf.eikofilms.api.models.HomeSection
import io.github.noeliagf.eikofilms.api.models.TitleDetails
import io.github.noeliagf.eikofilms.api.models.TitleRead
import io.github.noeliagf.eikofilms.api.models.TitleSummary
import io.github.noeliagf.eikofilms.api.models.TitleType
import io.github.noeliagf.eikofilms.data.auth.Session
import io.github.noeliagf.eikofilms.data.network.ApiException
import io.github.noeliagf.eikofilms.data.repository.AuthRepository
import io.github.noeliagf.eikofilms.data.repository.CatalogRepository
import io.github.noeliagf.eikofilms.data.repository.DiaryRepository
import io.github.noeliagf.eikofilms.data.repository.WatchlistRepository
import io.github.noeliagf.eikofilms.api.models.WatchlistItemRead
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import kotlinx.coroutines.Dispatchers
import org.junit.rules.TestWatcher
import org.junit.runner.Description
import java.time.OffsetDateTime
import java.util.UUID

/** ViewModels launch on Dispatchers.Main, which doesn't exist on the JVM: swap in a test one. */
class MainDispatcherRule(val dispatcher: TestDispatcher = UnconfinedTestDispatcher()) : TestWatcher() {
    override fun starting(description: Description) = Dispatchers.setMain(dispatcher)
    override fun finished(description: Description) = Dispatchers.resetMain()
}

fun title(name: String, type: TitleType = TitleType.MOVIE) = TitleRead(
    id = UUID.randomUUID(), type = type, title = name, year = 2021, posterUrl = null,
    source = if (type == TitleType.GAME) CatalogSource.IGDB else CatalogSource.TMDB,
    externalId = "1", originalTitle = null, overview = null, releaseDate = null,
    genres = emptyList(), creators = emptyList(), platforms = emptyList(), runtimeMinutes = null,
    details = TitleDetails(), publicRating = null, ratingCount = null,
)

fun entry(name: String, type: TitleType = TitleType.MOVIE) = EntryRead(
    id = UUID.randomUUID(),
    title = TitleSummary(UUID.randomUUID(), type, name, 2021, null),
    status = EntryStatus.COMPLETED, startedOn = null, finishedOn = null, rating = 8, review = null,
    platform = null, hoursPlayed = null, createdAt = OffsetDateTime.now(), updatedAt = OffsetDateTime.now(),
)

class FakeAuthRepository : AuthRepository {
    override val session = MutableStateFlow<Session>(Session.LoggedOut)
    var failWith: String? = null
    val calls = mutableListOf<String>()

    override suspend fun login(email: String, password: String) = respond("login $email")
    override suspend fun register(email: String, password: String) = respond("register $email")
    override suspend fun logout() { session.value = Session.LoggedOut }

    private fun respond(call: String): Result<Unit> {
        calls += call
        failWith?.let { return Result.failure(ApiException(401, it)) }
        session.value = Session.LoggedIn("token")
        return Result.success(Unit)
    }
}

class FakeCatalogRepository : CatalogRepository {
    val titles = mutableListOf(title("Dune"), title("Dune: Prophecy", TitleType.SERIES), title("Dune: Awakening", TitleType.GAME))
    val searches = mutableListOf<Pair<String, TitleType?>>()
    val discovers = mutableListOf<Pair<String, TitleType?>>()
    var fail = false
    var homeSections = listOf(HomeSection("popular_movie", "Popular movies", titles.take(1)))
    var homeCalls = 0
    var failHome = false
    /** "More like this" for any title. */
    var similarTitles = emptyList<TitleRead>()
    var failSimilar = false

    override suspend fun search(query: String, type: TitleType?): Result<List<TitleRead>> {
        searches += query to type
        if (fail) return Result.failure(ApiException(503, "Catalog unavailable"))
        return Result.success(titles.filter { it.title.contains(query, ignoreCase = true) && (type == null || it.type == type) })
    }

    override suspend fun discover(query: String, type: TitleType?): Result<List<TitleRead>> {
        discovers += query to type
        if (fail) return Result.failure(ApiException(503, "Catalog unavailable"))
        return Result.success(titles.filter { type == null || it.type == type })
    }

    override suspend fun similar(id: UUID): Result<List<TitleRead>> =
        if (failSimilar) Result.failure(ApiException(500, "Server error")) else Result.success(similarTitles)

    /** Genre lists: every title with that genre, in list order; records each call. */
    val genreCalls = mutableListOf<Triple<String, TitleType?, Int>>()
    var failGenre = false
    /** Set to make every genre request wait until it is completed. */
    var genreGate: kotlinx.coroutines.CompletableDeferred<Unit>? = null

    override suspend fun byGenre(genre: String, type: TitleType?, offset: Int, limit: Int): Result<List<TitleRead>> {
        genreCalls += Triple(genre, type, offset)
        genreGate?.await()
        if (failGenre) return Result.failure(ApiException(503, "Catalog unavailable"))
        return Result.success(titles.filter { genre in it.genres && (type == null || it.type == type) }.drop(offset).take(limit))
    }

    override suspend fun home(): Result<List<HomeSection>> {
        homeCalls++
        return if (failHome) Result.failure(ApiException(503, "Server unavailable")) else Result.success(homeSections)
    }

    override suspend fun getTitle(id: UUID) = titles.find { it.id == id }?.let { Result.success(it) }
        ?: Result.failure(ApiException(404, "Not found"))
}

class FakeDiaryRepository(var entries: MutableList<EntryRead> = mutableListOf()) : DiaryRepository {
    var failDelete = false
    var failCreate = false
    val created = mutableListOf<EntryCreate>()
    val listCalls = mutableListOf<Pair<TitleType?, Int>>()

    override suspend fun list(type: TitleType?, status: EntryStatus?, offset: Int, limit: Int): Result<EntryPage> {
        listCalls += type to offset
        val matching = entries.filter { type == null || it.title.type == type }
        return Result.success(EntryPage(matching.drop(offset).take(limit), matching.size, limit, offset))
    }

    override suspend fun create(entry: EntryCreate): Result<EntryRead> {
        if (failCreate) return Result.failure(ApiException(422, "Rating must be between 1 and 10"))
        created += entry
        return Result.success(entry("created"))
    }
    override suspend fun update(id: UUID, update: EntryUpdate) = Result.failure<EntryRead>(NotImplementedError())

    override suspend fun delete(id: UUID): Result<Unit> {
        if (failDelete) return Result.failure(ApiException(500, "Server error"))
        entries.removeAll { it.id == id }
        return Result.success(Unit)
    }
}

fun watchlistItem(name: String, note: String? = null) = WatchlistItemRead(
    title = TitleSummary(UUID.randomUUID(), TitleType.SERIES, name, 2022, null),
    priority = 0, note = note, addedAt = OffsetDateTime.now(),
)

class FakeWatchlistRepository(val items: MutableList<WatchlistItemRead> = mutableListOf()) : WatchlistRepository {
    var failList = false
    var failRemove = false
    val added = mutableListOf<UUID>()

    override suspend fun list(): Result<List<WatchlistItemRead>> =
        if (failList) Result.failure(ApiException(503, "Server unavailable")) else Result.success(items.toList())

    override suspend fun add(titleId: UUID): Result<WatchlistItemRead> {
        added += titleId
        val item = WatchlistItemRead(TitleSummary(titleId, TitleType.MOVIE, "added", 2021, null), 0, null, OffsetDateTime.now())
        items += item
        return Result.success(item)
    }

    override suspend fun remove(titleId: UUID): Result<Unit> {
        if (failRemove) return Result.failure(ApiException(500, "Server error"))
        items.removeAll { it.title.id == titleId }
        return Result.success(Unit)
    }
}

fun chatResponse(reply: String, recommendations: List<Recommendation> = emptyList(), tools: List<String> = emptyList()) =
    ChatResponse(reply, recommendations, tools.map { ToolCall(it, emptyMap()) })

class FakeAssistantRepository : AssistantRepository {
    val requests = mutableListOf<List<ChatMessage>>()
    var reply: ChatResponse = chatResponse("Try Arrival.")
    var failWith: String? = null
    /** Set to hold the answer back until the test completes it (to see the "thinking" state). */
    var gate: CompletableDeferred<Unit>? = null

    override suspend fun chat(messages: List<ChatMessage>): Result<ChatResponse> {
        requests += messages
        gate?.await()
        failWith?.let { return Result.failure(ApiException(503, it)) }
        return Result.success(reply)
    }
}

fun stats(
    months: List<MonthCount> = (1..12).map { MonthCount("2026-%02d".format(it), 0, 0, 0) },
    ratings: Map<Int, Int> = emptyMap(),
    completed: Triple<Int, Int, Int> = Triple(0, 0, 0),
    movieMinutes: Int = 0,
) = StatsRead(
    byType = listOf(
        TypeStats(TitleType.MOVIE, completed.first, 0, 0, null, BigDecimal.ZERO),
        TypeStats(TitleType.SERIES, completed.second, 0, 0, null, BigDecimal.ZERO),
        TypeStats(TitleType.GAME, completed.third, 0, 0, null, BigDecimal("12.5")),
    ),
    movieMinutesWatched = movieMinutes,
    topGenres = listOf(GenreCount("Science Fiction", 2)),
    watchlistSize = 3,
    ratingDistribution = (1..10).map { RatingCount(it, ratings[it] ?: 0) },
    completedByMonth = months,
)

class FakeStatsRepository(var stats: StatsRead = stats()) : StatsRepository {
    var failWith: String? = null
    var calls = 0

    override suspend fun mine(): Result<StatsRead> {
        calls++
        return failWith?.let { Result.failure(ApiException(503, it)) } ?: Result.success(stats)
    }
}
