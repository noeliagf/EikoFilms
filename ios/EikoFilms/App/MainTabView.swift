import SwiftUI

enum AppTab: Hashable {
    case home, search, assistant, diary, watchlist
}

/// The logged-in app: five tabs, each with its own navigation stack for title pages.
struct MainTabView: View {
    let services: Services
    @State private var tab = AppTab.home
    @State private var search: SearchViewModel
    @State private var focusSearch = false

    init(services: Services) {
        self.services = services
        _search = State(initialValue: SearchViewModel(catalog: services.catalog))
    }

    var body: some View {
        TabView(selection: $tab) {
            Tab("Home", systemImage: "house", value: AppTab.home) {
                stack { HomeView(model: HomeViewModel(catalog: services.catalog), onSearchByDescription: searchByDescription) }
            }
            Tab("Search", systemImage: "magnifyingglass", value: AppTab.search) {
                stack { SearchView(model: search, focusRequest: $focusSearch) }
            }
            Tab("Assistant", systemImage: "bubble.left.and.text.bubble.right", value: AppTab.assistant) {
                stack { AssistantView(model: AssistantViewModel(assistant: services.assistant)) }
            }
            Tab("Diary", systemImage: "book", value: AppTab.diary) {
                stack { DiaryView(model: DiaryViewModel(diary: services.diary, auth: services.auth)) }
            }
            Tab("Watchlist", systemImage: "bookmark", value: AppTab.watchlist) {
                stack { WatchlistView(model: WatchlistViewModel(watchlist: services.watchlist)) }
            }
        }
    }

    /// Home's "describe what you're in the mood for": a fresh search by description, ready to type.
    private func searchByDescription() {
        search.searchBy = .description
        search.query = ""
        tab = .search
        focusSearch = true
    }

    private func stack(@ViewBuilder _ root: () -> some View) -> some View {
        NavigationStack {
            root()
                .navigationDestination(for: TitleRoute.self) { route in
                    TitleDetailView(model: TitleDetailViewModel(id: route.id, services: services))
                }
                .navigationDestination(for: StatsRoute.self) { _ in
                    StatsView(model: StatsViewModel(service: services.stats))
                }
                .navigationDestination(for: GenreRoute.self) { route in
                    GenreView(model: GenreViewModel(genre: route.genre, type: route.type, catalog: services.catalog))
                }
        }
    }
}
