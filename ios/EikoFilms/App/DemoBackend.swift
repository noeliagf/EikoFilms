import Foundation

/// A small in-memory backend for UI tests (launch argument -ui-testing) and previews: the same
/// services as the API, with a handful of titles and no network. Any email logs in; the
/// password "wrong-password" is refused.
actor DemoBackend: AuthService, CatalogService, DiaryService, WatchlistService, StatsService, AssistantService {
    private let tokens: TokenStore
    private let catalog: [TitleRead]
    private var entries: [EntryRead] = []
    private var watchlistItems: [WatchlistItemRead] = []

    init(tokens: TokenStore) {
        self.tokens = tokens
        catalog = [
            Self.title("Dune: Part Two", .movie, 2024, genres: ["Science Fiction", "Adventure"], creators: ["Denis Villeneuve"], runtime: 167, rating: 8.2),
            Self.title("Arrival", .movie, 2016, genres: ["Science Fiction", "Drama"], creators: ["Denis Villeneuve"], runtime: 116, rating: 7.6),
            Self.title("The Bear", .series, 2022, genres: ["Comedy", "Drama"], creators: ["Christopher Storer"], runtime: 32, rating: 8.1),
            Self.title("Severance", .series, 2022, genres: ["Drama", "Mystery"], creators: ["Dan Erickson"], runtime: 50, rating: 8.4),
            Self.title("Hades", .game, 2020, genres: ["Roguelike", "Action"], creators: ["Supergiant Games"], platforms: ["PC", "Nintendo Switch"], rating: 9.0),
            Self.title("Stardew Valley", .game, 2016, genres: ["Simulation", "RPG"], creators: ["ConcernedApe"], platforms: ["PC"], rating: 8.9),
        ]
        let hades = catalog[4]
        entries = [Self.entry(hades.summary, .inProgress, started: CalendarDate(year: 2026, month: 12, day: 1), hours: 12)]
        watchlistItems = [WatchlistItemRead(title: catalog[3].summary, priority: 0, note: "Everyone talks about it", addedAt: .now)]
    }

    private static func title(
        _ name: String, _ type: TitleType, _ year: Int, genres: [String], creators: [String],
        platforms: [String] = [], runtime: Int? = nil, rating: Double
    ) -> TitleRead {
        TitleRead(
            id: UUID(), type: type, title: name, year: year, posterUrl: nil, source: type == .game ? .igdb : .tmdb,
            externalId: name, originalTitle: nil, overview: "\(name): a demo title.", releaseDate: nil, genres: genres,
            creators: creators, platforms: platforms, runtimeMinutes: runtime, publicRating: rating, ratingCount: 1000,
            details: TitleDetails()
        )
    }

    private static func entry(_ title: TitleSummary, _ status: EntryStatus, started: CalendarDate? = nil,
                              finished: CalendarDate? = nil, rating: Int? = nil, hours: Double? = nil) -> EntryRead {
        EntryRead(id: UUID(), title: title, status: status, startedOn: started, finishedOn: finished, rating: rating,
                  review: nil, platform: nil, hoursPlayed: hours, createdAt: .now, updatedAt: .now)
    }

    // MARK: Auth

    func login(email: String, password: String) async throws {
        guard password != "wrong-password" else { throw APIError(status: 401, message: "Incorrect email or password") }
        await tokens.save("demo-token")
    }

    func register(email: String, password: String) async throws {
        try await login(email: email, password: password)
    }

    func logout() async {
        await tokens.clear()
    }

    // MARK: Catalog

    func home() async throws -> [HomeSection] {
        let mine = Set(entries.map(\.title.id) + watchlistItems.map(\.title.id))
        let byId = Dictionary(uniqueKeysWithValues: catalog.map { ($0.id, $0) })
        var sections: [HomeSection] = []
        let inProgress = entries.filter { $0.status == .inProgress }.compactMap { byId[$0.title.id] }
        if !inProgress.isEmpty { sections.append(HomeSection(key: "continue", title: "Continue", titles: inProgress)) }
        let saved = watchlistItems.compactMap { byId[$0.title.id] }
        if !saved.isEmpty { sections.append(HomeSection(key: "watchlist", title: "Up next from your watchlist", titles: saved)) }
        for type in TitleType.allCases {
            let popular = catalog.filter { $0.type == type && !mine.contains($0.id) }
            if !popular.isEmpty {
                sections.append(HomeSection(key: "popular:\(type.rawValue)", title: "Popular \(type.plural.lowercased())", titles: popular))
            }
        }
        return sections
    }

    func search(_ query: String, type: TitleType?) async throws -> [TitleRead] {
        catalog.filter { ($0.title.localizedCaseInsensitiveContains(query)) && (type == nil || $0.type == type) }
    }

    func discover(_ query: String, type: TitleType?) async throws -> [TitleRead] {
        let words = query.lowercased().split(separator: " ")
        return catalog.filter { title in
            (type == nil || title.type == type)
                && words.contains { word in title.genres.contains { $0.lowercased().contains(word) } || title.title.lowercased().contains(word) }
        }
    }

    func title(_ id: UUID) async throws -> TitleRead {
        guard let title = catalog.first(where: { $0.id == id }) else { throw APIError(status: 404, message: "Not found.") }
        return title
    }

    func similar(_ id: UUID) async throws -> [TitleRead] {
        let type = try await title(id).type
        return catalog.filter { $0.type == type && $0.id != id }
    }

    func byGenre(_ genre: String, type: TitleType?, offset: Int) async throws -> [TitleRead] {
        let matching = catalog
            .filter { $0.genres.contains(genre) && (type == nil || $0.type == type) }
            .sorted { ($0.publicRating ?? 0) > ($1.publicRating ?? 0) }
        return Array(matching.dropFirst(offset).prefix(genrePageSize))
    }

    // MARK: Diary

    func entries(type: TitleType?, offset: Int) async throws -> EntryPage {
        let matching = entries.filter { type == nil || $0.title.type == type }
        return EntryPage(items: Array(matching.dropFirst(offset).prefix(30)), total: matching.count, limit: 30, offset: offset)
    }

    func create(_ entry: EntryCreate) async throws -> EntryRead {
        let title = try await title(entry.titleId)
        let new = EntryRead(
            id: UUID(), title: title.summary, status: entry.status, startedOn: entry.startedOn, finishedOn: entry.finishedOn,
            rating: entry.rating, review: entry.review, platform: entry.platform, hoursPlayed: entry.hoursPlayed,
            createdAt: .now, updatedAt: .now
        )
        entries.insert(new, at: 0)
        if entry.status != .dropped { watchlistItems.removeAll { $0.title.id == entry.titleId } }
        return new
    }

    func delete(_ id: UUID) async throws {
        entries.removeAll { $0.id == id }
    }

    // MARK: Watchlist

    func watchlist() async throws -> [WatchlistItemRead] { watchlistItems }

    func add(_ titleId: UUID) async throws {
        let title = try await title(titleId)
        if !watchlistItems.contains(where: { $0.title.id == titleId }) {
            watchlistItems.append(WatchlistItemRead(title: title.summary, priority: 0, note: nil, addedAt: .now))
        }
    }

    func remove(_ titleId: UUID) async throws {
        watchlistItems.removeAll { $0.title.id == titleId }
    }

    // MARK: Stats and assistant

    func myStats() async throws -> StatsRead {
        let byType = TitleType.allCases.map { type in
            let mine = entries.filter { $0.title.type == type }
            let rated = mine.compactMap(\.rating)
            return TypeStats(
                type: type,
                completed: mine.filter { $0.status == .completed }.count,
                inProgress: mine.filter { $0.status == .inProgress }.count,
                dropped: mine.filter { $0.status == .dropped }.count,
                averageRating: rated.isEmpty ? nil : Double(rated.reduce(0, +)) / Double(rated.count),
                hoursPlayed: mine.compactMap(\.hoursPlayed).reduce(0, +)
            )
        }
        let ratings = (1...10).map { r in RatingCount(rating: r, count: entries.filter { $0.rating == r }.count) }
        let today = CalendarDate(.now)
        let months = (0..<12).reversed().map { back -> MonthCount in
            let total = today.year * 12 + (today.month - 1) - back
            let key = String(format: "%04d-%02d", total / 12, total % 12 + 1)
            let done = entries.filter { $0.status == .completed && $0.finishedOn.map { String($0.description.prefix(7)) } == key }
            return MonthCount(month: key, movie: done.filter { $0.title.type == .movie }.count,
                              series: done.filter { $0.title.type == .series }.count,
                              game: done.filter { $0.title.type == .game }.count)
        }
        return StatsRead(byType: byType, movieMinutesWatched: 0, topGenres: [], watchlistSize: watchlistItems.count,
                         ratingDistribution: ratings, completedByMonth: months)
    }

    func chat(_ messages: [ChatMessage]) async throws -> ChatResponse {
        let pick = catalog[1]
        return ChatResponse(
            reply: "Since you liked **Dune**, try *Arrival*: same director, quieter and just as big.",
            recommendations: [Recommendation(title: pick, reason: "Also by Denis Villeneuve.")],
            toolCalls: [ToolCall(name: "get_my_diary"), ToolCall(name: "search_catalog")]
        )
    }
}
