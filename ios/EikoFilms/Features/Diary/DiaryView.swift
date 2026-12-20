import SwiftUI

@MainActor @Observable
final class DiaryViewModel {
    private(set) var entries: [EntryRead] = []
    private(set) var total = 0
    private(set) var isLoading = true
    private(set) var isLoadingMore = false
    private(set) var error: String?
    var message: String?
    var type: TitleType? {
        didSet {
            guard type != oldValue else { return }
            entries = []
            total = 0
            isLoading = true
            reload()
        }
    }

    private let diary: any DiaryService
    private let auth: any AuthService
    /// The reload in flight: a newer one (tapping filters quickly) cancels it.
    private(set) var loadTask: Task<Void, Never>?

    init(diary: any DiaryService, auth: any AuthService) {
        self.diary = diary
        self.auth = auth
    }

    var canLoadMore: Bool { entries.count < total && !isLoadingMore && !isLoading }

    /// From the first page: when the screen appears, on pull to refresh and on a filter change.
    func refresh() async {
        reload()
        await loadTask?.value
    }

    private func reload() {
        loadTask?.cancel()
        error = nil
        let type = type
        loadTask = Task {
            do {
                let page = try await diary.entries(type: type, offset: 0)
                guard !Task.isCancelled else { return }
                entries = page.items
                total = page.total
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
        do {
            let page = try await diary.entries(type: type, offset: entries.count)
            // An entry added meanwhile can shift pages and repeat an item.
            let known = Set(entries.map(\.id))
            entries += page.items.filter { !known.contains($0.id) }
            total = page.total
        } catch {
            message = error.userMessage
        }
    }

    /// Optimistic: gone at once, back if the server says no.
    func delete(_ entry: EntryRead) async {
        let (before, beforeTotal) = (entries, total)
        entries.removeAll { $0.id == entry.id }
        total -= 1
        do {
            try await diary.delete(entry.id)
        } catch {
            entries = before
            total = beforeTotal
            message = error.userMessage
        }
    }

    func logout() async {
        await auth.logout()
    }
}

struct DiaryView: View {
    @State var model: DiaryViewModel
    @State private var confirmDelete: EntryRead?

    var body: some View {
        VStack(spacing: 8) {
            TypeFilter(selection: $model.type)
            content.frame(maxHeight: .infinity)
        }
        .background(Theme.background)
        .navigationTitle("My diary")
        .toolbar {
            ToolbarItem(placement: .topBarTrailing) {
                NavigationLink(value: StatsRoute()) { Image(systemName: "chart.bar") }
                    .accessibilityLabel("Your stats")
            }
            ToolbarItem(placement: .topBarTrailing) {
                Button { Task { await model.logout() } } label: {
                    Image(systemName: "rectangle.portrait.and.arrow.right")
                }
                .accessibilityLabel("Log out")
            }
        }
        .toast($model.message)
        // Every time the tab shows, e.g. after logging something on a title's page.
        .task { await model.refresh() }
        .confirmationDialog("Delete entry?", isPresented: isConfirming, titleVisibility: .visible,
                            presenting: confirmDelete) { entry in
            Button("Delete", role: .destructive) { Task { await model.delete(entry) }; confirmDelete = nil }
            Button("Cancel", role: .cancel) { confirmDelete = nil }
        } message: { entry in
            Text("\u{201C}\(entry.title.title)\u{201D} will be removed from your diary.")
        }
    }

    private var isConfirming: Binding<Bool> {
        Binding(get: { confirmDelete != nil }, set: { if !$0 { confirmDelete = nil } })
    }

    @ViewBuilder private var content: some View {
        if model.isLoading {
            ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
        } else if let error = model.error, model.entries.isEmpty {
            MessageView(message: error, actionLabel: "Retry") { Task { await model.refresh() } }
        } else if model.entries.isEmpty {
            MessageView(message: "Nothing here yet. Search for something you've watched or played and log it.")
        } else {
            List {
                ForEach(model.entries) { entry in
                    NavigationLink(value: TitleRoute(id: entry.title.id)) {
                        TitleRow(title: entry.title, supporting: describe(entry)) {
                            if let rating = entry.rating { RatingBadge(rating: rating) }
                        }
                    }
                    .swipeActions {
                        Button("Delete", systemImage: "trash", role: .destructive) { confirmDelete = entry }
                    }
                    .contextMenu {
                        Button("Delete", systemImage: "trash", role: .destructive) { confirmDelete = entry }
                    }
                    .onAppear {
                        if entry.id == model.entries.dropLast(4).last?.id || entry.id == model.entries.last?.id {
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
            .refreshable { await model.refresh() }
        }
    }
}

struct StatsRoute: Hashable {}

/// "Watched · 1 Dec 2026 · PlayStation 5 · 63.5 h"
func describe(_ entry: EntryRead) -> String {
    let isGame = entry.title.type == .game
    let status = switch entry.status {
    case .completed: isGame ? "Finished" : "Watched"
    case .inProgress: isGame ? "Playing" : "Watching"
    case .dropped: "Dropped"
    }
    let date = (entry.finishedOn ?? entry.startedOn)?.date().formatted(date: .abbreviated, time: .omitted)
    let hours = entry.hoursPlayed.map { "\($0.formatted(.number.precision(.fractionLength(0...1)))) h" }
    return [status, date, entry.platform, hours].compactMap { $0 }.joined(separator: " · ")
}
