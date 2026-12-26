import Foundation
import Testing
@testable import EikoFilms

/// Answers requests from the test instead of the network.
final class StubProtocol: URLProtocol {
    nonisolated(unsafe) static var handler: ((URLRequest) throws -> (Int, Data))?
    nonisolated(unsafe) static var requests: [URLRequest] = []

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func stopLoading() {}

    override func startLoading() {
        var request = request
        // URLSession moves the body to a stream; read it back so tests can look at it.
        if request.httpBody == nil, let stream = request.httpBodyStream {
            stream.open()
            var data = Data(), buffer = [UInt8](repeating: 0, count: 4096)
            while stream.hasBytesAvailable {
                let n = stream.read(&buffer, maxLength: buffer.count)
                if n <= 0 { break }
                data.append(buffer, count: n)
            }
            stream.close()
            request.httpBody = data
        }
        Self.requests.append(request)
        do {
            let (status, body) = try Self.handler!(request)
            let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil, headerFields: nil)!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: body)
            client?.urlProtocolDidFinishLoading(self)
        } catch {
            client?.urlProtocol(self, didFailWithError: error)
        }
    }
}

@MainActor @Suite(.serialized)
struct APIClientTests {
    let tokens = TokenStore(storage: InMemoryTokenStorage("abc"))
    let api: APIClient

    init() {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [StubProtocol.self]
        api = APIClient(baseURL: URL(string: "http://localhost:8000")!, tokens: tokens, session: URLSession(configuration: config))
        StubProtocol.requests = []
    }

    private func respond(_ json: String) { respond(200, json) }

    private func respond(_ status: Int, _ json: String) {
        StubProtocol.handler = { _ in (status, Data(json.utf8)) }
    }

    private var lastRequest: URLRequest { StubProtocol.requests.last! }

    @Test func sendsTheTokenAndDecodesSnakeCase() async throws {
        respond("""
        {"sections": [{"key": "continue", "title": "Continue", "titles": []}]}
        """)
        let sections = try await api.home()
        #expect(sections.map(\.key) == ["continue"])
        #expect(lastRequest.value(forHTTPHeaderField: "Authorization") == "Bearer abc")
        #expect(lastRequest.url?.path == "/home")
    }

    @Test func buildsTheQuery() async throws {
        respond("[]")
        _ = try await api.search("blade runner", type: .movie)
        let query = URLComponents(url: lastRequest.url!, resolvingAgainstBaseURL: false)!.queryItems!
        #expect(query == [
            URLQueryItem(name: "limit", value: "20"), URLQueryItem(name: "q", value: "blade runner"),
            URLQueryItem(name: "type", value: "movie"),
        ])
        _ = try await api.discover("cozy", type: nil)
        #expect(lastRequest.url?.query == "limit=20&q=cozy")  // no type: left out
    }

    /// Genres have spaces, brackets and ampersands ("Sci-Fi & Fantasy"): each must arrive whole.
    @Test(arguments: ["Role-playing (RPG)", "Sci-Fi & Fantasy", "Hack and slash/Beat 'em up", "C++ = fun?"])
    func sendsTheGenreWhole(genre: String) async throws {
        respond("[]")
        _ = try await api.byGenre(genre, type: .game, offset: 30)
        #expect(lastRequest.url?.path == "/titles/by-genre")
        let query = URLComponents(url: lastRequest.url!, resolvingAgainstBaseURL: false)!.queryItems!
        #expect(query == [
            URLQueryItem(name: "genre", value: genre), URLQueryItem(name: "limit", value: "30"),
            URLQueryItem(name: "offset", value: "30"), URLQueryItem(name: "type", value: "game"),
        ])
        // Servers read a bare "+" as a space; URLComponents would let it through unencoded.
        #expect(!lastRequest.url!.query(percentEncoded: true)!.contains("+"))
    }

    @Test func encodesBodiesInSnakeCaseWithoutEmptyFields() async throws {
        let id = UUID()
        respond(201, entryJSON(titleId: id))
        _ = try await api.create(EntryCreate(titleId: id, finishedOn: CalendarDate(year: 2026, month: 12, day: 1), rating: 9))
        let body = try JSONSerialization.jsonObject(with: lastRequest.httpBody!) as! [String: Any]
        #expect(Set(body.keys) == ["title_id", "status", "finished_on", "rating"])
        #expect(body["title_id"] as? String == id.uuidString)
        #expect(body["finished_on"] as? String == "2026-12-01")
        #expect(lastRequest.httpMethod == "POST")
        #expect(lastRequest.value(forHTTPHeaderField: "Content-Type") == "application/json")
    }

    @Test func idsInPathsAreLowercase() async throws {
        respond(204, "")
        let id = UUID()
        try await api.delete(id)
        #expect(lastRequest.url?.path == "/entries/\(id.uuidString.lowercased())")
        #expect(lastRequest.httpMethod == "DELETE")
    }

    @Test func loginSavesTheToken() async throws {
        tokens.clear()
        respond(#"{"access_token": "new-token", "token_type": "bearer"}"#)
        try await api.login(email: "me@example.com", password: "secret-password")
        #expect(tokens.token == "new-token")
        #expect(lastRequest.value(forHTTPHeaderField: "Authorization") == nil)
    }

    @Test func a401WithATokenLogsOut() async {
        respond(401, #"{"detail": "Could not validate credentials"}"#)
        await #expect(throws: APIError(status: 401, message: "Could not validate credentials")) {
            _ = try await api.myStats()
        }
        #expect(tokens.token == nil)
    }

    @Test(arguments: [
        (#"{"detail": "Title not found"}"#, 404, "Title not found"),
        (#"{"detail": [{"loc": ["body", "rating"], "msg": "Input should be less than or equal to 10"}]}"#, 422,
         "Input should be less than or equal to 10"),
        ("<html>oops</html>", 502, "Server error. Please try again later."),
        ("", 404, "Not found."),
        ("", 418, "Something went wrong (418)."),
    ])
    func errorMessages(body: String, status: Int, message: String) async {
        respond(status, body)
        await #expect(throws: APIError(status: status, message: message)) { _ = try await api.myStats() }
    }

    @Test func noConnectionSaysSo() async {
        StubProtocol.handler = { _ in throw URLError(.notConnectedToInternet) }
        await #expect(throws: APIError.unreachable) { _ = try await api.home() }
    }

    @Test func anUnexpectedBodySaysSo() async {
        respond(#"{"sections": "nope"}"#)
        await #expect(throws: APIError.unexpectedResponse) { _ = try await api.home() }
    }

    @Test func theAssistantGetsALongTimeout() async throws {
        respond(#"{"reply": "Hi", "recommendations": [], "tool_calls": [{"name": "get_my_diary", "input": {"limit": 5}}]}"#)
        let response = try await api.chat([ChatMessage(role: .user, content: "Hi")])
        #expect(response.toolCalls.map(\.name) == ["get_my_diary"])
        #expect(lastRequest.timeoutInterval == APIClient.assistantTimeout)
    }

    @Test func datesWithAndWithoutFractions() async throws {
        let id = UUID()
        for stamp in ["2026-12-20T10:00:00.123456Z", "2026-12-20T10:00:00Z", "2026-12-20T10:00:00+00:00"] {
            respond(entryJSON(titleId: id, createdAt: stamp))
            _ = try await api.create(EntryCreate(titleId: id))
        }
    }

    private func entryJSON(titleId: UUID, createdAt: String = "2026-12-20T10:00:00.5Z") -> String {
        """
        {"id": "\(UUID().uuidString.lowercased())", "status": "completed", "started_on": null,
         "finished_on": "2026-12-01", "rating": 9, "review": null, "platform": null, "hours_played": null,
         "created_at": "\(createdAt)", "updated_at": "\(createdAt)",
         "title": {"id": "\(titleId.uuidString.lowercased())", "type": "movie", "title": "Dune", "year": 2021, "poster_url": null}}
        """
    }
}

@MainActor
struct TokenStoreTests {
    @Test func keepsTheTokenInItsStorage() {
        let storage = InMemoryTokenStorage()
        let store = TokenStore(storage: storage)
        #expect(!store.isLoggedIn)
        store.save("t")
        #expect(TokenStore(storage: storage).token == "t")  // as after a relaunch
        store.clear()
        #expect(storage.read() == nil)
    }

    @Test func theKeychainRoundTrips() {
        let keychain = KeychainTokenStorage()
        let before = keychain.read()
        defer { keychain.write(before) }
        keychain.write("keychain-test")
        #expect(keychain.read() == "keychain-test")
        keychain.write(nil)
        #expect(keychain.read() == nil)
    }
}
