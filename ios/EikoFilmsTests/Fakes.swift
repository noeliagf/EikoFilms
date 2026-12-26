import Foundation
@testable import EikoFilms

struct TestError: LocalizedError {
    let message: String
    init(_ message: String = "Boom") { self.message = message }
    var errorDescription: String? { message }
}

extension TitleRead {
    static func sample(_ name: String, _ type: TitleType = .movie, id: UUID = UUID(), year: Int? = 2020,
                       platforms: [String] = [], rating: Double? = 7.5, genres: [String] = ["Drama"]) -> TitleRead {
        TitleRead(
            id: id, type: type, title: name, year: year, posterUrl: nil, source: type == .game ? .igdb : .tmdb,
            externalId: name, originalTitle: nil, overview: nil, releaseDate: nil, genres: genres, creators: [],
            platforms: platforms, runtimeMinutes: nil, publicRating: rating, ratingCount: 10, details: TitleDetails()
        )
    }
}

extension EntryRead {
    static func sample(_ title: TitleRead, status: EntryStatus = .completed, rating: Int? = nil) -> EntryRead {
        EntryRead(id: UUID(), title: title.summary, status: status, startedOn: nil,
                  finishedOn: CalendarDate(year: 2026, month: 12, day: 1), rating: rating, review: nil,
                  platform: nil, hoursPlayed: nil, createdAt: .now, updatedAt: .now)
    }
}

/// Every service, in memory: tests set what each call returns and read what was asked.
/// `gate` holds calls until the test opens it, to look at the screen mid-request.
actor FakeBackend: AuthService, CatalogService, DiaryService, WatchlistService, StatsService, AssistantService {
    var loginError: Error?
    var loggedIn: [(String, String, register: Bool)] = []
    var loggedOut = false

    var homeResult: Result<[HomeSection], Error> = .success([])
    var titles: [UUID: TitleRead] = [:]
    var titleError: Error?
    var similarResult: Result<[TitleRead], Error> = .success([])
    /// Genre lists come from these titles, filtered by genre and type, in this order.
    var genreCatalog: [TitleRead] = []
    var genreError: Error?
    /// How long each genre request takes, by type (nil: every type).
    var genreDelays: [TitleType?: Duration] = [:]
    var genreRequests: [(genre: String, type: TitleType?, offset: Int)] = []
    var searchResult: Result<[TitleRead], Error> = .success([])
    /// How long each search takes, by query.
    var searchDelays: [String: Duration] = [:]
    var searches: [(query: String, type: TitleType?, byDescription: Bool)] = []

    var pages: [[EntryRead]] = []
    var entriesTotal: Int?
    var entryRequests: [(type: TitleType?, offset: Int)] = []
    var created: [EntryCreate] = []
    var createError: Error?
    var deleteError: Error?
    var deleted: [UUID] = []

    var watchlistItems: [WatchlistItemRead] = []
    var watchlistError: Error?
    var added: [UUID] = []
    var removed: [UUID] = []

    var statsResult: Result<StatsRead, Error> = .failure(TestError())

    var chatResult: Result<ChatResponse, Error> = .success(ChatResponse(reply: "Hi", recommendations: [], toolCalls: []))
    var chats: [[ChatMessage]] = []
    private var gate: CheckedContinuation<Void, Never>?
    private var gated = false

    func set(_ change: @Sendable (isolated FakeBackend) -> Void) { change(self) }

    /// Calls wait until `openGate`.
    func closeGate() { gated = true }
    func openGate() {
        gated = false
        gate?.resume()
        gate = nil
    }
    private func pass() async {
        if gated { await withCheckedContinuation { gate = $0 } }
    }

    // Auth
    func login(email: String, password: String) async throws {
        loggedIn.append((email, password, false))
        if let loginError { throw loginError }
    }
    func register(email: String, password: String) async throws {
        loggedIn.append((email, password, true))
        if let loginError { throw loginError }
    }
    func logout() async { loggedOut = true }

    // Catalog
    func home() async throws -> [HomeSection] { await pass(); return try homeResult.get() }
    func search(_ query: String, type: TitleType?) async throws -> [TitleRead] {
        try await runSearch(query, type, byDescription: false)
    }
    func discover(_ query: String, type: TitleType?) async throws -> [TitleRead] {
        try await runSearch(query, type, byDescription: true)
    }
    private func runSearch(_ query: String, _ type: TitleType?, byDescription: Bool) async throws -> [TitleRead] {
        searches.append((query, type, byDescription))
        if let delay = searchDelays[query] { try await Task.sleep(for: delay) }
        return try searchResult.get().map { title in
            // Tag results with the query, to tell which search they came from.
            .sample("\(title.title) for \(query)", title.type, id: title.id)
        }
    }
    func title(_ id: UUID) async throws -> TitleRead {
        await pass()
        if let titleError { throw titleError }
        guard let title = titles[id] else { throw APIError(status: 404, message: "Not found.") }
        return title
    }
    func similar(_ id: UUID) async throws -> [TitleRead] { try similarResult.get() }
    func byGenre(_ genre: String, type: TitleType?, offset: Int) async throws -> [TitleRead] {
        genreRequests.append((genre, type, offset))
        if let delay = genreDelays[type] { try await Task.sleep(for: delay) }
        if let genreError { throw genreError }
        let matching = genreCatalog.filter { $0.genres.contains(genre) && (type == nil || $0.type == type) }
        return Array(matching.dropFirst(offset).prefix(genrePageSize))
    }

    // Diary
    func entries(type: TitleType?, offset: Int) async throws -> EntryPage {
        entryRequests.append((type, offset))
        await pass()
        let all = pages.flatMap { $0 }
        var start = 0, page: [EntryRead] = []
        for p in pages {
            if start == offset { page = p; break }
            start += p.count
        }
        return EntryPage(items: page, total: entriesTotal ?? all.count, limit: 30, offset: offset)
    }
    func create(_ entry: EntryCreate) async throws -> EntryRead {
        created.append(entry)
        if let createError { throw createError }
        return .sample(titles[entry.titleId] ?? .sample("Logged"))
    }
    func delete(_ id: UUID) async throws {
        deleted.append(id)
        await pass()
        if let deleteError { throw deleteError }
    }

    // Watchlist
    func watchlist() async throws -> [WatchlistItemRead] {
        if let watchlistError { throw watchlistError }
        return watchlistItems
    }
    func add(_ titleId: UUID) async throws {
        if let watchlistError { throw watchlistError }
        added.append(titleId)
    }
    func remove(_ titleId: UUID) async throws {
        removed.append(titleId)
        await pass()
        if let watchlistError { throw watchlistError }
    }

    // Stats and assistant
    func myStats() async throws -> StatsRead { try statsResult.get() }
    func chat(_ messages: [ChatMessage]) async throws -> ChatResponse {
        chats.append(messages)
        await pass()
        return try chatResult.get()
    }
}

extension Services {
    static func fake(_ backend: FakeBackend) -> Services { Services(backend) }
}

/// Lets other tasks run until `condition` holds (or fails after a second).
@MainActor
func eventually(_ condition: () -> Bool) async -> Bool {
    for _ in 0..<200 {
        if condition() { return true }
        try? await Task.sleep(for: .milliseconds(5))
    }
    return condition()
}
