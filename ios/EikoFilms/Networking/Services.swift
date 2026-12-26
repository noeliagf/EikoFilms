import Foundation

// What the screens need from the backend, one protocol per area. APIClient implements them all
// against the real API; tests and the UI-test mode use in-memory versions.

protocol AuthService: Sendable {
    func login(email: String, password: String) async throws
    func register(email: String, password: String) async throws
    func logout() async
}

protocol CatalogService: Sendable {
    func home() async throws -> [HomeSection]
    /// By name, live from TMDB and IGDB.
    func search(_ query: String, type: TitleType?) async throws -> [TitleRead]
    /// By description: meaning and keywords over the local catalog.
    func discover(_ query: String, type: TitleType?) async throws -> [TitleRead]
    func title(_ id: UUID) async throws -> TitleRead
    func similar(_ id: UUID) async throws -> [TitleRead]
    /// The best-rated titles of a genre, a page of `genrePageSize` at a time; a short page is the last.
    func byGenre(_ genre: String, type: TitleType?, offset: Int) async throws -> [TitleRead]
}

let genrePageSize = 30

protocol DiaryService: Sendable {
    func entries(type: TitleType?, offset: Int) async throws -> EntryPage
    func create(_ entry: EntryCreate) async throws -> EntryRead
    func delete(_ id: UUID) async throws
}

protocol WatchlistService: Sendable {
    func watchlist() async throws -> [WatchlistItemRead]
    func add(_ titleId: UUID) async throws
    func remove(_ titleId: UUID) async throws
}

protocol StatsService: Sendable {
    func myStats() async throws -> StatsRead
}

protocol AssistantService: Sendable {
    func chat(_ messages: [ChatMessage]) async throws -> ChatResponse
}

/// Everything the screens use, handed down through the SwiftUI environment.
struct Services: Sendable {
    let auth: any AuthService
    let catalog: any CatalogService
    let diary: any DiaryService
    let watchlist: any WatchlistService
    let stats: any StatsService
    let assistant: any AssistantService

    init(
        auth: any AuthService, catalog: any CatalogService, diary: any DiaryService,
        watchlist: any WatchlistService, stats: any StatsService, assistant: any AssistantService
    ) {
        self.auth = auth
        self.catalog = catalog
        self.diary = diary
        self.watchlist = watchlist
        self.stats = stats
        self.assistant = assistant
    }

    /// One object for all of them (the real API client, or the demo backend).
    init(_ all: some AuthService & CatalogService & DiaryService & WatchlistService & StatsService & AssistantService) {
        self.init(auth: all, catalog: all, diary: all, watchlist: all, stats: all, assistant: all)
    }
}
