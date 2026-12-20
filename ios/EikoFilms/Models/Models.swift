import Foundation

// The API's data, as in openapi/openapi.json. Property names are the JSON names in camelCase:
// the client converts snake_case both ways. EikoFilmsTests/ContractTests checks them against
// the schema, so a change on the backend that breaks the app fails a test.

enum TitleType: String, Codable, CaseIterable, Identifiable, Sendable {
    case movie, series, game
    var id: Self { self }
}

enum EntryStatus: String, Codable, CaseIterable, Sendable {
    case inProgress = "in_progress", completed, dropped
}

enum CatalogSource: String, Codable, Sendable { case tmdb, igdb }

enum SearchMethod: String, Codable, Sendable { case keyword, semantic }

/// A day without a time or time zone ("2026-12-20"), like the API's `date` fields.
struct CalendarDate: Codable, Hashable, Comparable, Sendable {
    let year: Int, month: Int, day: Int

    init(year: Int, month: Int, day: Int) {
        self.year = year
        self.month = month
        self.day = day
    }

    /// The day `date` falls on in this device's calendar and time zone.
    init(_ date: Date, calendar: Calendar = .current) {
        let parts = calendar.dateComponents([.year, .month, .day], from: date)
        self.init(year: parts.year!, month: parts.month!, day: parts.day!)
    }

    init?(string: String) {
        let parts = string.split(separator: "-").compactMap { Int($0) }
        guard parts.count == 3, (1...12).contains(parts[1]), (1...31).contains(parts[2]) else { return nil }
        self.init(year: parts[0], month: parts[1], day: parts[2])
    }

    init(from decoder: Decoder) throws {
        let text = try decoder.singleValueContainer().decode(String.self)
        guard let value = CalendarDate(string: text) else {
            throw DecodingError.dataCorrupted(.init(codingPath: decoder.codingPath, debugDescription: "Not a date: \(text)"))
        }
        self = value
    }

    func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        try container.encode(description)
    }

    /// Midnight of this day in the device's calendar, for date pickers and formatting.
    func date(calendar: Calendar = .current) -> Date {
        calendar.date(from: DateComponents(year: year, month: month, day: day))!
    }

    static func < (a: Self, b: Self) -> Bool { (a.year, a.month, a.day) < (b.year, b.month, b.day) }
}

extension CalendarDate: CustomStringConvertible {
    var description: String { String(format: "%04d-%02d-%02d", year, month, day) }
}

struct TitleDetails: Codable, Hashable, Sendable {
    var numberOfSeasons: Int?
    var numberOfEpisodes: Int?
    var status: String?
    var gameModes: [String]?
}

struct TitleRead: Codable, Hashable, Identifiable, Sendable {
    let id: UUID
    let type: TitleType
    let title: String
    let year: Int?
    let posterUrl: String?
    let source: CatalogSource
    let externalId: String
    let originalTitle: String?
    let overview: String?
    let releaseDate: CalendarDate?
    let genres: [String]
    let creators: [String]
    let platforms: [String]
    let runtimeMinutes: Int?
    let publicRating: Double?
    let ratingCount: Int?
    let details: TitleDetails

    var summary: TitleSummary { TitleSummary(id: id, type: type, title: title, year: year, posterUrl: posterUrl) }
}

struct TitleSummary: Codable, Hashable, Identifiable, Sendable {
    let id: UUID
    let type: TitleType
    let title: String
    let year: Int?
    let posterUrl: String?
}

struct DiscoverResult: Codable, Sendable {
    let title: TitleRead
    let score: Double
    let matchedBy: [SearchMethod]
}

struct HomeSection: Codable, Hashable, Identifiable, Sendable {
    let key: String
    let title: String
    let titles: [TitleRead]
    var id: String { key }
}

struct HomeRead: Codable, Sendable {
    let sections: [HomeSection]
}

// MARK: Diary

struct EntryRead: Codable, Hashable, Identifiable, Sendable {
    let id: UUID
    let title: TitleSummary
    let status: EntryStatus
    let startedOn: CalendarDate?
    let finishedOn: CalendarDate?
    let rating: Int?
    let review: String?
    let platform: String?
    let hoursPlayed: Double?
    let createdAt: Date
    let updatedAt: Date
}

struct EntryPage: Codable, Sendable {
    let items: [EntryRead]
    let total: Int
    let limit: Int
    let offset: Int
}

struct EntryCreate: Codable, Equatable, Sendable {
    let titleId: UUID
    var status: EntryStatus = .completed
    var startedOn: CalendarDate?
    var finishedOn: CalendarDate?
    var rating: Int?
    var review: String?
    var platform: String?
    var hoursPlayed: Double?
}

// MARK: Watchlist

struct WatchlistItemRead: Codable, Hashable, Identifiable, Sendable {
    let title: TitleSummary
    let priority: Int
    let note: String?
    let addedAt: Date
    var id: UUID { title.id }
}

struct WatchlistAdd: Codable, Sendable {
    let titleId: UUID
    var priority: Int = 0
    var note: String?
}

// MARK: Stats

struct TypeStats: Codable, Hashable, Sendable {
    let type: TitleType
    let completed: Int
    let inProgress: Int
    let dropped: Int
    let averageRating: Double?
    let hoursPlayed: Double
}

struct GenreCount: Codable, Hashable, Sendable {
    let genre: String
    let count: Int
}

struct RatingCount: Codable, Hashable, Sendable {
    let rating: Int
    let count: Int
}

struct MonthCount: Codable, Hashable, Sendable {
    /// "YYYY-MM"
    let month: String
    let movie: Int
    let series: Int
    let game: Int

    func count(_ type: TitleType) -> Int {
        switch type {
        case .movie: movie
        case .series: series
        case .game: game
        }
    }
}

struct StatsRead: Codable, Hashable, Sendable {
    let byType: [TypeStats]
    let movieMinutesWatched: Int
    let topGenres: [GenreCount]
    let watchlistSize: Int
    let ratingDistribution: [RatingCount]
    let completedByMonth: [MonthCount]
}

// MARK: Auth and assistant

struct LoginRequest: Codable, Sendable {
    let email: String
    let password: String
}

struct TokenResponse: Codable, Sendable {
    let accessToken: String
    var tokenType: String?
}

struct ChatMessage: Codable, Equatable, Sendable {
    enum Role: String, Codable, Sendable { case user, assistant }
    let role: Role
    let content: String
}

struct ChatRequest: Codable, Sendable {
    let messages: [ChatMessage]
}

struct Recommendation: Codable, Hashable, Sendable {
    let title: TitleRead
    let reason: String
}

/// One lookup the assistant made. Its arguments aren't needed here, so they aren't decoded.
struct ToolCall: Codable, Hashable, Sendable {
    let name: String
    var isError: Bool?
}

struct ChatResponse: Codable, Sendable {
    let reply: String
    let recommendations: [Recommendation]
    let toolCalls: [ToolCall]
}
