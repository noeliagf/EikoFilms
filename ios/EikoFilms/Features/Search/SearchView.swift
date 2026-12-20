import SwiftUI

/// How to search: by name (live from TMDB and IGDB) or by description (meaning, local catalog).
enum SearchBy: CaseIterable {
    case name, description

    var label: String { self == .name ? "By name" : "By description" }
}

enum SearchResults: Equatable {
    case idle
    case loading
    case success([TitleRead])
    case failure(String)
}

@MainActor @Observable
final class SearchViewModel {
    /// Ideas shown before typing: each one searches by description.
    static let suggestions = [
        "cozy farming game",
        "mind-bending sci-fi movie",
        "heist with a twist",
        "funny series about friends",
        "dark fantasy RPG",
        "película de animación japonesa",
    ]
    static let minQueryLength = 2

    /// Typing waits for a pause before searching; filters and mode search at once.
    var query = "" { didSet { if query != oldValue { search(after: debounce) } } }
    var type: TitleType? { didSet { if type != oldValue { search() } } }
    var searchBy = SearchBy.name { didSet { if searchBy != oldValue { search() } } }
    private(set) var results = SearchResults.idle

    /// The search in flight. A new one cancels it, so stale results never replace newer ones.
    private(set) var task: Task<Void, Never>?
    private let catalog: any CatalogService
    private let debounce: Duration

    init(catalog: any CatalogService, debounce: Duration = .milliseconds(350)) {
        self.catalog = catalog
        self.debounce = debounce
    }

    /// Tapping a suggestion: search it by description.
    func useSuggestion(_ text: String) {
        searchBy = .description
        query = text
        search()  // now, not after the typing pause
    }

    func retry() { search() }

    private func search(after delay: Duration = .zero) {
        task?.cancel()
        let text = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard text.count >= Self.minQueryLength else {
            results = .idle
            return
        }
        let (type, searchBy) = (type, searchBy)
        task = Task {
            if delay > .zero {
                try? await Task.sleep(for: delay)
                guard !Task.isCancelled else { return }
            }
            results = .loading
            do {
                let titles = switch searchBy {
                case .name: try await catalog.search(text, type: type)
                case .description: try await catalog.discover(text, type: type)
                }
                guard !Task.isCancelled else { return }
                results = .success(titles)
            } catch {
                guard !Task.isCancelled, !(error is CancellationError) else { return }
                results = .failure(error.userMessage)
            }
        }
    }
}

struct SearchView: View {
    @Bindable var model: SearchViewModel
    /// Set when Home's "describe what you're in the mood for" opens this tab: start typing.
    @Binding var focusRequest: Bool
    @FocusState private var focused: Bool

    var body: some View {
        VStack(spacing: 12) {
            searchField
            Picker("Search", selection: $model.searchBy) {
                ForEach(SearchBy.allCases, id: \.self) { Text($0.label) }
            }
            .pickerStyle(.segmented)
            .padding(.horizontal)
            TypeFilter(selection: $model.type)
            results.frame(maxHeight: .infinity)
        }
        .padding(.top, 12)
        .background(Theme.background)
        .navigationTitle("Search")
        .toolbar(.hidden, for: .navigationBar)
        .onChange(of: focusRequest, initial: true) {
            if focusRequest {
                focused = true
                focusRequest = false
            }
        }
    }

    private var searchField: some View {
        HStack(spacing: 10) {
            Image(systemName: model.searchBy == .name ? "magnifyingglass" : "sparkles").foregroundStyle(.secondary)
            TextField(model.searchBy == .name ? "Movies, series or games" : "e.g. slow-burn space mystery", text: $model.query)
                .focused($focused)
                .submitLabel(.search)
                .autocorrectionDisabled()
                .accessibilityIdentifier("searchField")
            if !model.query.isEmpty {
                Button { model.query = "" } label: { Image(systemName: "xmark.circle.fill") }
                    .foregroundStyle(.secondary)
                    .accessibilityLabel("Clear")
            }
        }
        .padding(12)
        .background(Theme.surface, in: RoundedRectangle(cornerRadius: 12))
        .padding(.horizontal)
    }

    @ViewBuilder private var results: some View {
        switch model.results {
        case .idle:
            suggestions
        case .loading:
            ProgressView().frame(maxWidth: .infinity, maxHeight: .infinity)
        case .failure(let message):
            MessageView(message: message, actionLabel: "Retry", action: model.retry)
        case .success(let titles) where titles.isEmpty:
            MessageView(message: "Nothing found for \u{201C}\(model.query)\u{201D}.")
        case .success(let titles):
            List(titles) { title in
                NavigationLink(value: TitleRoute(id: title.id)) {
                    TitleRow(title: title.summary, supporting: title.genres.prefix(3).joined(separator: ", ").nilIfEmpty) {
                        if let rating = title.publicRating { PublicRating(rating: rating) }
                    }
                }
                .listRowBackground(Theme.background)
            }
            .listStyle(.plain)
            .scrollDismissesKeyboard(.immediately)
        }
    }

    private var suggestions: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                Text(model.searchBy == .name
                     ? "Type a name to search TMDB and IGDB, or describe what you feel like:"
                     : "Describe it in your own words, in any language. Try:")
                    .foregroundStyle(.secondary)
                FlowLayout(spacing: 8) {
                    ForEach(SearchViewModel.suggestions, id: \.self) { text in
                        Chip(text, systemImage: "sparkles") { model.useSuggestion(text) }
                    }
                }
            }
            .padding()
            .frame(maxWidth: .infinity, alignment: .leading)
        }
    }
}

extension String {
    var nilIfEmpty: String? { isEmpty ? nil : self }
}
