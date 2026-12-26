import Foundation
import Testing
@testable import EikoFilms

/// The app's models against openapi/openapi.json, the contract the backend exports: every
/// response type must decode what the schema allows (all fields, and only the required ones),
/// and every request must send only fields the schema knows. A backend change that breaks the
/// app fails here instead of on a phone.
struct ContractTests {
    nonisolated(unsafe) static let spec: [String: Any] = {
        let url = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .appending(path: "openapi/openapi.json")
        let data = try! Data(contentsOf: url)
        return try! JSONSerialization.jsonObject(with: data) as! [String: Any]
    }()

    static var schemas: [String: [String: Any]] {
        (spec["components"] as! [String: Any])["schemas"] as! [String: [String: Any]]
    }

    enum Fill { case everything, requiredOnly }

    /// An example value for a schema: every property, or only the required ones with nulls
    /// wherever null is allowed.
    static func example(_ schema: [String: Any], _ fill: Fill) -> Any {
        if let ref = schema["$ref"] as? String {
            return example(schemas[String(ref.split(separator: "/").last!)]!, fill)
        }
        if let options = schema["anyOf"] as? [[String: Any]] {
            let nonNull = options.filter { $0["type"] as? String != "null" }
            return fill == .requiredOnly && nonNull.count < options.count ? NSNull() : example(nonNull[0], fill)
        }
        if let values = schema["enum"] as? [Any] { return values[0] }
        switch schema["type"] as? String {
        case "object":
            let properties = schema["properties"] as? [String: [String: Any]] ?? [:]
            let required = Set(schema["required"] as? [String] ?? [])
            var object: [String: Any] = [:]
            for (name, property) in properties where fill == .everything || required.contains(name) {
                object[name] = example(property, fill)
            }
            return object
        case "array": return [example(schema["items"] as! [String: Any], fill)]
        case "integer": return 7
        case "number": return 7.5
        case "boolean": return true
        default:
            switch schema["format"] as? String {
            case "uuid": return UUID().uuidString.lowercased()
            case "date": return "2026-03-15"
            case "date-time": return "2026-03-15T10:20:30.123456Z"
            case "email": return "me@example.com"
            default: return "text"
            }
        }
    }

    nonisolated(unsafe) static let responses: [(String, any Decodable.Type)] = [
        ("TitleRead", TitleRead.self), ("TitleSummary", TitleSummary.self), ("TitleDetails", TitleDetails.self),
        ("DiscoverResult", DiscoverResult.self), ("HomeRead", HomeRead.self), ("EntryRead", EntryRead.self),
        ("EntryPage", EntryPage.self), ("WatchlistItemRead", WatchlistItemRead.self), ("StatsRead", StatsRead.self),
        ("TokenResponse", TokenResponse.self), ("ChatResponse", ChatResponse.self),
    ]

    @Test(arguments: responses.map(\.0))
    func responsesDecode(name: String) throws {
        let type = Self.responses.first { $0.0 == name }!.1
        for fill in [Fill.everything, .requiredOnly] {
            let json = try JSONSerialization.data(withJSONObject: Self.example(Self.schemas[name]!, fill))
            #expect(throws: Never.self, "\(name), \(fill)") { _ = try APIClient.decoder.decode(type, from: json) }
        }
    }

    static func encoded(_ value: some Encodable) throws -> [String: Any] {
        try JSONSerialization.jsonObject(with: APIClient.encoder.encode(value)) as! [String: Any]
    }

    @Test func requestsSendOnlyKnownFields() throws {
        let full = EntryCreate(titleId: UUID(), status: .inProgress, startedOn: CalendarDate(year: 2026, month: 1, day: 2),
                               finishedOn: CalendarDate(year: 2026, month: 2, day: 3), rating: 7, review: "Good",
                               platform: "PC", hoursPlayed: 3.5)
        let requests: [(String, [String: Any])] = [
            ("EntryCreate", try Self.encoded(full)),
            ("WatchlistAdd", try Self.encoded(WatchlistAdd(titleId: UUID(), note: "Soon"))),
            ("LoginRequest", try Self.encoded(LoginRequest(email: "a@b.dev", password: "secret-password"))),
            ("ChatRequest", try Self.encoded(ChatRequest(messages: [ChatMessage(role: .user, content: "Hi")]))),
        ]
        for (name, body) in requests {
            let schema = Self.schemas[name]!
            let known = Set((schema["properties"] as! [String: Any]).keys)
            let required = Set(schema["required"] as? [String] ?? [])
            #expect(Set(body.keys).isSubset(of: known), "\(name) sends \(Set(body.keys).subtracting(known))")
            #expect(required.isSubset(of: Set(body.keys)), "\(name) misses \(required.subtracting(body.keys))")
        }
    }

    @Test func enumsMatch() {
        func values(_ name: String) -> Set<String> { Set(Self.schemas[name]!["enum"] as! [String]) }
        #expect(values("TitleType") == Set(TitleType.allCases.map(\.rawValue)))
        #expect(values("EntryStatus") == Set(EntryStatus.allCases.map(\.rawValue)))
        #expect(values("CatalogSource") == ["tmdb", "igdb"])
        #expect(values("SearchMethod") == ["keyword", "semantic"])
    }

    /// The paths the client calls, with their methods, all exist in the API.
    @Test func endpointsExist() {
        let paths = Self.spec["paths"] as! [String: [String: Any]]
        let used = [
            ("post", "/auth/login"), ("post", "/auth/register"), ("get", "/home"), ("get", "/titles/search"),
            ("get", "/titles/discover"), ("get", "/titles/{title_id}"), ("get", "/titles/{title_id}/similar"),
            ("get", "/titles/by-genre"),
            ("get", "/entries"), ("post", "/entries"), ("delete", "/entries/{entry_id}"), ("get", "/watchlist"),
            ("post", "/watchlist"), ("delete", "/watchlist/{title_id}"), ("get", "/stats/me"), ("post", "/assistant/chat"),
        ]
        for (method, path) in used {
            #expect(paths[path]?[method] != nil, "\(method.uppercased()) \(path)")
        }
    }
}
