import SwiftUI

@main
struct EikoFilmsApp: App {
    @State private var tokens: TokenStore
    private let services: Services
    private let isUnitTestHost = ProcessInfo.processInfo.environment["XCTestConfigurationFilePath"] != nil

    init() {
        // UI tests launch with -ui-testing: an in-memory demo backend, no network, no Keychain.
        if ProcessInfo.processInfo.arguments.contains("-ui-testing") {
            let tokens = TokenStore(storage: InMemoryTokenStorage())
            _tokens = State(initialValue: tokens)
            services = Services(DemoBackend(tokens: tokens))
        } else {
            let tokens = TokenStore(storage: KeychainTokenStorage())
            _tokens = State(initialValue: tokens)
            services = Services(APIClient(baseURL: AppConfig.baseURL, tokens: tokens))
        }
    }

    var body: some Scene {
        WindowGroup {
            if isUnitTestHost {
                Color.clear  // unit tests run inside the app: don't call the API meanwhile
            } else {
                RootView(tokens: tokens, services: services)
            }
        }
    }
}

enum AppConfig {
    /// From Info.plist (the API_BASE_URL build setting).
    static var baseURL: URL {
        let value = Bundle.main.object(forInfoDictionaryKey: "APIBaseURL") as? String
        return value.flatMap(URL.init(string:)) ?? URL(string: "http://localhost:8000")!
    }
}

/// Login, or the app once there's a token. Logging out (or a 401) drops all the tabs' state.
struct RootView: View {
    let tokens: TokenStore
    let services: Services

    var body: some View {
        Group {
            if tokens.isLoggedIn {
                MainTabView(services: services)
            } else {
                LoginView(model: LoginViewModel(auth: services.auth))
            }
        }
        .animation(.default, value: tokens.isLoggedIn)
    }
}
