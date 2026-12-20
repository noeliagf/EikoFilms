import SwiftUI

@MainActor @Observable
final class HomeViewModel {
    private(set) var sections: [HomeSection] = []
    private(set) var isLoading = true
    private(set) var error: String?

    private let catalog: any CatalogService

    init(catalog: any CatalogService) {
        self.catalog = catalog
    }

    /// First load, or retry after an error: a spinner instead of the content.
    func load() async {
        isLoading = true
        error = nil
        await fetch()
    }

    /// Pull to refresh, or back on screen after logging something: reload quietly, keeping
    /// what's there, so "Continue" and the recommendations stay current.
    func refresh() async {
        await fetch()
    }

    private func fetch() async {
        do {
            sections = try await catalog.home()
            error = nil
        } catch is CancellationError {
            return
        } catch {
            // A failed refresh keeps what's there; only an empty screen shows the error.
            if sections.isEmpty { self.error = error.userMessage }
        }
        isLoading = false
    }
}

/// What you're in the middle of, what's next, titles like the ones you loved and what's
/// popular, as rows of posters. The search pill jumps to search by description.
struct HomeView: View {
    @State var model: HomeViewModel
    let onSearchByDescription: () -> Void

    var body: some View {
        Group {
            if model.isLoading && model.sections.isEmpty {
                ProgressView()
            } else if let error = model.error {
                MessageView(message: error, actionLabel: "Retry") { Task { await model.load() } }
            } else {
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 28) {
                        header
                        if model.sections.isEmpty {
                            MessageView(message: "Search for something you watched or played to get started.")
                        }
                        ForEach(model.sections) { section in
                            TitleCarousel(heading: section.title, titles: section.titles)
                        }
                    }
                    .padding(.bottom, 24)
                }
                .refreshable { await model.refresh() }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Theme.background)
        .toolbar(.hidden, for: .navigationBar)
        .task { model.sections.isEmpty ? await model.load() : await model.refresh() }
    }

    private var header: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text("EikoFilms").font(.largeTitle.bold()).foregroundStyle(.tint)
                .accessibilityAddTraits(.isHeader)
            Text("What are we watching or playing next?").foregroundStyle(.secondary)
            Button(action: onSearchByDescription) {
                Label("Describe what you're in the mood for", systemImage: "sparkles")
                    .foregroundStyle(.secondary)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal, 20)
                    .padding(.vertical, 16)
                    .background(Theme.surfaceHigh, in: Capsule())
            }
            .buttonStyle(.plain)
            .padding(.top, 12)
            .accessibilityIdentifier("searchByDescription")
        }
        .padding(.horizontal)
        .padding(.top, 24)
    }
}
