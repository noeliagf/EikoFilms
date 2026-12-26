import SwiftUI

@MainActor @Observable
final class TitleDetailViewModel {
    let id: UUID
    private(set) var title: TitleRead?
    private(set) var inWatchlist = false
    /// "More like this": empty until loaded, and when it fails (it's only a bonus).
    private(set) var similar: [TitleRead] = []
    private(set) var isLoading = true
    private(set) var isSaving = false
    private(set) var error: String?
    /// A one-off message for the toast.
    var message: String?

    private let services: Services

    init(id: UUID, services: Services) {
        self.id = id
        self.services = services
    }

    func load() async {
        isLoading = true
        error = nil
        // All three requests at once.
        async let title = services.catalog.title(id)
        async let list = services.watchlist.watchlist()
        async let similar = services.catalog.similar(id)
        do {
            self.title = try await title
            inWatchlist = (try? await list)?.contains { $0.title.id == id } ?? false
            self.similar = (try? await similar) ?? []
        } catch {
            self.error = error.userMessage
        }
        isLoading = false
    }

    func toggleWatchlist() async {
        let adding = !inWatchlist
        isSaving = true
        defer { isSaving = false }
        do {
            if adding { try await services.watchlist.add(id) } else { try await services.watchlist.remove(id) }
            inWatchlist = adding
            message = adding ? "Added to your watchlist" : "Removed from your watchlist"
        } catch {
            message = error.userMessage
        }
    }

    func log(_ form: EntryForm) async {
        isSaving = true
        defer { isSaving = false }
        do {
            _ = try await services.diary.create(form.entry(for: id))
            // The backend takes it off the watchlist when you start or finish it.
            inWatchlist = inWatchlist && form.status == .dropped
            message = "Saved to your diary"
        } catch {
            message = error.userMessage
        }
    }
}

struct TitleDetailView: View {
    @State var model: TitleDetailViewModel
    @State private var showLogSheet = false

    private static let heroHeight: CGFloat = 240
    private static let posterWidth: CGFloat = 120

    var body: some View {
        Group {
            if model.isLoading && model.title == nil {
                ProgressView()
            } else if let title = model.title {
                content(title)
            } else {
                MessageView(message: model.error ?? "Not found", actionLabel: "Retry") { Task { await model.load() } }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Theme.background)
        .navigationBarTitleDisplayMode(.inline)
        .toolbarBackground(.hidden, for: .navigationBar)
        .toast($model.message)
        .task { if model.title == nil { await model.load() } }
        .sheet(isPresented: $showLogSheet) {
            if let title = model.title {
                LogEntrySheet(title: title) { form in Task { await model.log(form) } }
            }
        }
    }

    private func content(_ title: TitleRead) -> some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                header(title)
                VStack(alignment: .leading, spacing: 16) {
                    if !title.creators.isEmpty {
                        Text("\(role(title.type)) \(title.creators.joined(separator: ", "))").font(.subheadline)
                    }
                    actions
                    if !title.genres.isEmpty {
                        FlowLayout(spacing: 8) {
                            // Each genre opens the best-rated titles of that genre, of this type.
                            ForEach(title.genres, id: \.self) { genre in
                                NavigationLink(value: GenreRoute(genre: genre, type: title.type)) {
                                    HStack(spacing: 4) {
                                        Text(genre)
                                        Image(systemName: "chevron.right").font(.caption2.bold()).foregroundStyle(.secondary)
                                    }
                                    .font(.footnote)
                                    .padding(.horizontal, 12).padding(.vertical, 6)
                                    .overlay(Capsule().strokeBorder(Color.secondary.opacity(0.4)))
                                    .contentShape(Capsule())
                                }
                                .buttonStyle(.plain)
                                .accessibilityLabel(genre)
                                .accessibilityHint("Shows the best-rated titles of this genre")
                            }
                        }
                    }
                    if let overview = title.overview { Text(overview) }
                    if !title.platforms.isEmpty {
                        VStack(alignment: .leading, spacing: 2) {
                            Text("Platforms").font(.subheadline.bold())
                            Text(title.platforms.joined(separator: ", ")).font(.subheadline)
                        }
                    }
                }
                .padding(.horizontal)
                if !model.similar.isEmpty {
                    TitleCarousel(heading: "More like this", titles: model.similar).padding(.top, 12)
                }
                Text(title.source == .igdb ? "Data from IGDB" : "Data from TMDB")
                    .font(.caption2)
                    .foregroundStyle(.tertiary)
                    .padding()
            }
        }
        .ignoresSafeArea(edges: .top)
    }

    /// The poster over a blurred copy of itself that fades into the page.
    private func header(_ title: TitleRead) -> some View {
        ZStack(alignment: .bottomLeading) {
            Theme.surfaceHigh
                .overlay {
                    if let url = title.posterUrl.flatMap(URL.init(string:)) {
                        AsyncImage(url: url) { $0.resizable().scaledToFill() } placeholder: { Color.clear }
                            .blur(radius: 24)
                            .opacity(0.75)
                    }
                }
                .overlay(LinearGradient(stops: [.init(color: .clear, location: 0.3), .init(color: Theme.background, location: 1)],
                                        startPoint: .top, endPoint: .bottom))
                .frame(height: Self.heroHeight)
                .clipped()
                .padding(.bottom, Self.posterWidth * 1.5 - 110)
                .accessibilityHidden(true)

            HStack(alignment: .bottom, spacing: 16) {
                Poster(url: title.posterUrl, type: title.type, width: Self.posterWidth)
                VStack(alignment: .leading, spacing: 4) {
                    Text(title.title).font(.title2.bold()).accessibilityAddTraits(.isHeader)
                    if let original = title.originalTitle, original != title.title {
                        Text(original).font(.subheadline).foregroundStyle(.secondary)
                    }
                    Text(facts(title)).font(.subheadline).foregroundStyle(.secondary)
                    if let rating = title.publicRating {
                        HStack(spacing: 6) {
                            PublicRating(rating: rating)
                            if let votes = title.ratingCount {
                                Text("(\(votes) votes)").font(.caption).foregroundStyle(.secondary)
                            }
                        }
                    }
                }
            }
            .padding(.horizontal)
        }
    }

    private var actions: some View {
        HStack(spacing: 8) {
            Button { showLogSheet = true } label: {
                Label("Log it", systemImage: "plus").frame(maxWidth: .infinity, minHeight: 32)
            }
            .buttonStyle(.borderedProminent)
            .accessibilityIdentifier("logIt")
            Button { Task { await model.toggleWatchlist() } } label: {
                Label(model.inWatchlist ? "In watchlist" : "Watchlist",
                      systemImage: model.inWatchlist ? "bookmark.fill" : "bookmark")
                    .frame(maxWidth: .infinity, minHeight: 32)
            }
            .buttonStyle(.bordered)
            .accessibilityIdentifier("watchlistToggle")
        }
        .disabled(model.isSaving)
    }

    private func role(_ type: TitleType) -> String {
        switch type {
        case .movie: "Directed by"
        case .series: "Created by"
        case .game: "Developed by"
        }
    }
}

/// "Movie · 2021 · 2h 35m", "Series · 2008 · 47 min/episode · 5 seasons", "Game · 2022 · Single player".
func facts(_ title: TitleRead) -> String {
    var parts = [title.type.label]
    if let year = title.year { parts.append(String(year)) }
    if let minutes = title.runtimeMinutes {
        parts.append(title.type == .series ? "\(minutes) min/episode" : "\(minutes / 60)h \(minutes % 60)m")
    }
    if let seasons = title.details.numberOfSeasons { parts.append("\(seasons) season" + (seasons == 1 ? "" : "s")) }
    if let modes = title.details.gameModes, !modes.isEmpty { parts.append(modes.joined(separator: ", ")) }
    return parts.joined(separator: " · ")
}
