import Foundation
import Observation
import Security

/// Where the login token is kept between launches.
protocol TokenStorage {
    func read() -> String?
    func write(_ token: String?)
}

/// The session: logged in while there's a token. The app shows login or the tabs from it.
@MainActor @Observable
final class TokenStore {
    private(set) var token: String?
    @ObservationIgnored private let storage: any TokenStorage

    init(storage: any TokenStorage) {
        self.storage = storage
        token = storage.read()
    }

    var isLoggedIn: Bool { token != nil }

    func save(_ token: String) {
        storage.write(token)
        self.token = token
    }

    func clear() {
        storage.write(nil)
        token = nil
    }
}

/// The Keychain, encrypted by iOS and readable only by this app on this device once it has
/// been unlocked after a restart (it is not copied to backups or other devices).
struct KeychainTokenStorage: TokenStorage {
    private let query: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword,
        kSecAttrService as String: "io.github.noeliagf.eikofilms",
        kSecAttrAccount as String: "access_token",
    ]

    func read() -> String? {
        var result: CFTypeRef?
        let search = query.merging([kSecReturnData as String: true, kSecMatchLimit as String: kSecMatchLimitOne]) { $1 }
        guard SecItemCopyMatching(search as CFDictionary, &result) == errSecSuccess, let data = result as? Data else {
            return nil
        }
        return String(data: data, encoding: .utf8)
    }

    func write(_ token: String?) {
        SecItemDelete(query as CFDictionary)
        guard let token else { return }
        let item = query.merging([
            kSecValueData as String: Data(token.utf8),
            kSecAttrAccessible as String: kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly,
        ]) { $1 }
        SecItemAdd(item as CFDictionary, nil)
    }
}

/// For tests and the UI-test mode: forgets everything when the app quits.
final class InMemoryTokenStorage: TokenStorage {
    private var value: String?
    init(_ value: String? = nil) { self.value = value }
    func read() -> String? { value }
    func write(_ token: String?) { value = token }
}
