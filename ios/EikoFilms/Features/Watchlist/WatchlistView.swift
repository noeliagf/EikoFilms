import SwiftUI

@MainActor @Observable
final class WatchlistViewModel {
    private(set) var items: [WatchlistItemRead] = []
    private(set) var isLoading = true
    private(set) var error: String?
    var message: String?

    private let watchlist: any WatchlistService

    init(watchlist: any WatchlistService) {
        self.watchlist = watchlist
    }

    func refresh() async {
        do {
            items = try await watchlist.watchlist()
            error = nil
        } catch is CancellationError {
            return
        } catch {
            self.error = error.userMessage
        }
        isLoading = false
    }

    /// Optimistic, like deleting from the diary.
    func remove(_ item: WatchlistItemRead) async {
        let before = items
        items.removeAll { $0.id == item.id }
        do {
            try await watchlist.remove(item.title.id)
        } catch {
            items = before
            message = error.userMessage
        }
    }
}

struct WatchlistView: View {
    @State var model: WatchlistViewModel

    var body: some View {
        Group {
            if model.isLoading {
                ProgressView()
            } else if let error = model.error, model.items.isEmpty {
                MessageView(message: error, actionLabel: "Retry") { Task { await model.refresh() } }
            } else if model.items.isEmpty {
                MessageView(message: "Your watchlist is empty. Add titles from their detail page.")
            } else {
                List(model.items) { item in
                    NavigationLink(value: TitleRoute(id: item.title.id)) {
                        TitleRow(title: item.title, supporting: item.note)
                    }
                    .swipeActions {
                        Button("Remove", systemImage: "bookmark.slash", role: .destructive) {
                            Task { await model.remove(item) }
                        }
                    }
                    .listRowBackground(Theme.background)
                }
                .listStyle(.plain)
                .refreshable { await model.refresh() }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Theme.background)
        .navigationTitle("Watchlist")
        .toast($model.message)
        .task { await model.refresh() }
    }
}
