import Foundation

/// An error worth showing to the user. `status` is nil when the server couldn't be reached.
struct APIError: LocalizedError, Equatable, Sendable {
    let status: Int?
    let message: String

    var errorDescription: String? { message }

    static let unreachable = APIError(status: nil, message: "Can't reach the server. Check your connection.")
    static let unexpectedResponse = APIError(status: nil, message: "Unexpected response from the server.")

    /// FastAPI errors look like {"detail": "Some message"}, or for validation errors
    /// {"detail": [{"loc": [...], "msg": "...", ...}]}. Otherwise a message for the status.
    static func from(status: Int, body: Data) -> APIError {
        let detail = (try? JSONSerialization.jsonObject(with: body) as? [String: Any])?["detail"]
        let fromAPI: String? = switch detail {
        case let text as String: text
        case let list as [[String: Any]]: list.first?["msg"] as? String
        default: nil
        }
        let fallback = switch status {
        case 401: "Your session has expired. Please log in again."
        case 404: "Not found."
        case 500...599: "Server error. Please try again later."
        default: "Something went wrong (\(status))."
        }
        return APIError(status: status, message: fromAPI ?? fallback)
    }
}

extension Error {
    /// The message to show for any error: the API's own, or a generic one.
    var userMessage: String {
        (self as? APIError)?.message ?? (self as? LocalizedError)?.errorDescription ?? "Something went wrong."
    }
}
