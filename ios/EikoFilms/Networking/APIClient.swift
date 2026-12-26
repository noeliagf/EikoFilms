import Foundation

/// The EikoFilms API over HTTP. Adds the login token to every request and, when the API
/// answers 401 to a request that carried one, forgets it: the app goes back to login.
final class APIClient: Sendable {
    let baseURL: URL
    private let session: URLSession
    private let tokens: TokenStore

    init(baseURL: URL, tokens: TokenStore, session: URLSession = .shared) {
        self.baseURL = baseURL
        self.tokens = tokens
        self.session = session
    }

    /// The assistant runs several lookups and model calls before answering.
    static let assistantTimeout: TimeInterval = 120

    static let decoder: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        decoder.dateDecodingStrategy = .custom { decoder in
            let text = try decoder.singleValueContainer().decode(String.self)
            // FastAPI sends ISO 8601, with or without fractions of a second.
            for style in [Date.ISO8601FormatStyle(includingFractionalSeconds: true), Date.ISO8601FormatStyle()] {
                if let date = try? style.parse(text) { return date }
            }
            throw DecodingError.dataCorrupted(.init(codingPath: decoder.codingPath, debugDescription: "Not a date: \(text)"))
        }
        return decoder
    }()

    static let encoder: JSONEncoder = {
        let encoder = JSONEncoder()
        encoder.keyEncodingStrategy = .convertToSnakeCase
        return encoder
    }()

    // MARK: Requests

    private struct Empty: Decodable {}

    func send<Response: Decodable>(
        _ method: String,
        _ path: String,
        query: [String: String?] = [:],
        body: (some Encodable)? = nil as String?,
        timeout: TimeInterval = 30
    ) async throws -> Response {
        var components = URLComponents(url: baseURL.appending(path: path), resolvingAgainstBaseURL: false)!
        let items = query.compactMap { key, value in value.map { URLQueryItem(name: key, value: $0) } }
        if !items.isEmpty {
            components.queryItems = items.sorted { $0.name < $1.name }
            // URLComponents leaves "+" as is, and servers read it as a space: "C++" would arrive as "C  ".
            components.percentEncodedQuery = components.percentEncodedQuery?.replacingOccurrences(of: "+", with: "%2B")
        }

        var request = URLRequest(url: components.url!, timeoutInterval: timeout)
        request.httpMethod = method
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        let token = await tokens.token
        if let token { request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization") }
        if let body {
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try Self.encoder.encode(body)
        }

        let data: Data, response: URLResponse
        do {
            (data, response) = try await session.data(for: request)
        } catch is CancellationError {
            throw CancellationError()
        } catch let error as URLError where error.code == .cancelled {
            throw CancellationError()  // a newer request replaced this one
        } catch {
            throw APIError.unreachable
        }
        let status = (response as? HTTPURLResponse)?.statusCode ?? 0
        guard (200..<300).contains(status) else {
            if status == 401, token != nil { await tokens.clear() }
            throw APIError.from(status: status, body: data)
        }
        if Response.self == Empty.self { return Empty() as! Response }
        do {
            return try Self.decoder.decode(Response.self, from: data)
        } catch {
            throw APIError.unexpectedResponse
        }
    }

    private func sendNoContent(_ method: String, _ path: String, body: (some Encodable)? = nil as String?) async throws {
        let _: Empty = try await send(method, path, body: body)
    }

    private static func id(_ uuid: UUID) -> String { uuid.uuidString.lowercased() }
}

extension APIClient: AuthService {
    func login(email: String, password: String) async throws {
        let response: TokenResponse = try await send("POST", "auth/login", body: LoginRequest(email: email, password: password))
        await tokens.save(response.accessToken)
    }

    func register(email: String, password: String) async throws {
        let response: TokenResponse = try await send("POST", "auth/register", body: LoginRequest(email: email, password: password))
        await tokens.save(response.accessToken)
    }

    func logout() async {
        await tokens.clear()
    }
}

extension APIClient: CatalogService {
    func home() async throws -> [HomeSection] {
        let home: HomeRead = try await send("GET", "home")
        return home.sections
    }

    func search(_ query: String, type: TitleType?) async throws -> [TitleRead] {
        try await send("GET", "titles/search", query: ["q": query, "type": type?.rawValue, "limit": "20"])
    }

    func discover(_ query: String, type: TitleType?) async throws -> [TitleRead] {
        let hits: [DiscoverResult] = try await send(
            "GET", "titles/discover", query: ["q": query, "type": type?.rawValue, "limit": "20"]
        )
        return hits.map(\.title)
    }

    func title(_ id: UUID) async throws -> TitleRead {
        try await send("GET", "titles/\(Self.id(id))")
    }

    func similar(_ id: UUID) async throws -> [TitleRead] {
        try await send("GET", "titles/\(Self.id(id))/similar")
    }

    func byGenre(_ genre: String, type: TitleType?, offset: Int) async throws -> [TitleRead] {
        try await send("GET", "titles/by-genre", query: [
            "genre": genre, "type": type?.rawValue, "limit": String(genrePageSize), "offset": String(offset),
        ])
    }
}

extension APIClient: DiaryService {
    static let pageSize = 30

    func entries(type: TitleType?, offset: Int) async throws -> EntryPage {
        try await send("GET", "entries", query: [
            "type": type?.rawValue, "limit": "\(Self.pageSize)", "offset": "\(offset)",
        ])
    }

    func create(_ entry: EntryCreate) async throws -> EntryRead {
        try await send("POST", "entries", body: entry)
    }

    func delete(_ id: UUID) async throws {
        try await sendNoContent("DELETE", "entries/\(Self.id(id))")
    }
}

extension APIClient: WatchlistService {
    func watchlist() async throws -> [WatchlistItemRead] {
        try await send("GET", "watchlist")
    }

    func add(_ titleId: UUID) async throws {
        let _: WatchlistItemRead = try await send("POST", "watchlist", body: WatchlistAdd(titleId: titleId))
    }

    func remove(_ titleId: UUID) async throws {
        try await sendNoContent("DELETE", "watchlist/\(Self.id(titleId))")
    }
}

extension APIClient: StatsService {
    func myStats() async throws -> StatsRead {
        try await send("GET", "stats/me")
    }
}

extension APIClient: AssistantService {
    func chat(_ messages: [ChatMessage]) async throws -> ChatResponse {
        try await send("POST", "assistant/chat", body: ChatRequest(messages: messages), timeout: Self.assistantTimeout)
    }
}
