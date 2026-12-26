import SwiftUI

/// A genre exactly as titles list it ("Role-playing (RPG)"), opened from a title's page.
struct GenreRoute: Hashable {
    let genre: String
    let type: TitleType?
}

/// The best-rated titles of a genre, a page at a time, filtered by type.
@MainActor @Observable
final class GenreViewModel {
    let genre: String
    private(set) var titles: [TitleRead] = []
    private(set) var isLoading = true
    private(set) var isLoadingMore = false
    /// A page shorter than the page size came back: there is nothing after it.
    private(set) var endReached = false
    private(set) var error: String?
    var message: String?
    var type: TitleType? {
        didSet {
            guard type != oldValue else { return }
            reload()
        }
    }

    private let catalog: any CatalogService
    /// The load in flight: a newer filter cancels it.
    private(set) var loadTask: Task<Void, Never>?

    init(genre: String, type: TitleType?, catalog: any CatalogService) {
        self.genre = genre
        self.type = type
        self.catalog = catalog
    }

    var canLoadMore: Bool { !endReached && !isLoading && !isLoadingMore && error == nil }

    /// From the first page: when the screen first appears and on retry.
    func load() async {
        reload()
        await loadTask?.value
    }

    private func reload() {
        loadTask?.cancel()
        titles = []
        endReached = false
        error = nil
        isLoading = true
        let type = type
        loadTask = Task {
            do {
                let page = try await catalog.byGenre(genre, type: type, offset: 0)
                guard !Task.isCancelled else { return }
                titles = page
                endReached = page.count < genrePageSize
            } catch {
                guard !Task.isCancelled, !(error is CancellationError) else { return }
                self.error = error.userMessage
            }
            isLoading = false
        }
    }

    /// Infinite scroll: the next page, when the last rows come into view.
    func loadMore() async {
        guard canLoadMore else { return }
        isLoadingMore = true
        defer { isLoadingMore = false }
        let type = type
        do {
            let page = try await catalog.byGenre(genre, type: type, offset: titles.count)
            guard type == self.type else { return } // the filter changed meanwhile
            let known = Set(titles.map(\.id))
            titles += page.filter { !known.contains($0.id) }
            endReached = page.count < genrePageSize
        } catch {
            message = error.userMessage
        }
    }
}

struct GenreView: View {
    @State var model: GenreViewModel
    @State private var loaded = false

    var body: some View {
        VStack(spacing: 8) {
            TypeFilter(selection: $model.type)
            content.frame(maxHeight: .infinity)
        }
        .background(Theme.background)
        .navigationTitle(model.genre)
        .navigationBarTitleDisplayMode(.inline)
        .toast($model.message)
        .task {
            // Once: coming back from a title keeps the list and the scroll position.
            guard !loaded else { return }
            loaded = true
            await model.load()
        }
    }

    @ViewBuilder private var content: some View {
        if model.isLoading {
            ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if let error = model.error {
            MessageView(message: error, actionLabel: "Retry") { Task { await model.load() } }
        } else if model.titles.isEmpty {
            MessageView(message: "No well-known titles in \(model.genre) yet.")
        } else {
            List {
                ForEach(model.titles) { title in
                    NavigationLink(value: TitleRoute(id: title.id)) {
                        TitleRow(title: title.summary, supporting: title.genres.prefix(3).joined(separator: ", ").nilIfEmpty) {
                            if let rating = title.publicRating { PublicRating(rating: rating) }
                        }
                    }
                    .onAppear {
                        if title.id == model.titles.dropLast(4).last?.id || title.id == model.titles.last?.id {
                            Task { await model.loadMore() }
                        }
                    }
                    .listRowBackground(Theme.background)
                }
                if model.isLoadingMore {
                    ProgressView().frame(maxWidth: .infinity).listRowBackground(Theme.background)
                }
            }
            .listStyle(.plain)
        }
    }
}
