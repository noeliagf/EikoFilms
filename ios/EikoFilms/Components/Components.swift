import SwiftUI

extension TitleType {
    var label: String {
        switch self {
        case .movie: "Movie"
        case .series: "Series"
        case .game: "Game"
        }
    }

    var plural: String {
        switch self {
        case .movie: "Movies"
        case .series: "Series"
        case .game: "Games"
        }
    }

    var symbol: String {
        switch self {
        case .movie: "film"
        case .series: "tv"
        case .game: "gamecontroller"
        }
    }
}

/// Poster with a type icon behind it, visible while loading or when there's no image.
struct Poster: View {
    let url: String?
    let type: TitleType
    var width: CGFloat = 56

    var body: some View {
        RoundedRectangle(cornerRadius: 8)
            .fill(Theme.surfaceHigh)
            .overlay { Image(systemName: type.symbol).foregroundStyle(.secondary) }
            .overlay {
                if let url, let link = URL(string: url) {
                    AsyncImage(url: link) { image in
                        image.resizable().scaledToFill()
                    } placeholder: {
                        Color.clear
                    }
                }
            }
            .frame(width: width, height: width * 1.5)
            .clipShape(RoundedRectangle(cornerRadius: 8))
            .accessibilityHidden(true)
    }
}

/// One row in a list of titles: poster, name, year and type, plus optional extra text.
struct TitleRow<Trailing: View>: View {
    let title: TitleSummary
    var supporting: String?
    @ViewBuilder var trailing: () -> Trailing

    var body: some View {
        HStack(spacing: 16) {
            Poster(url: title.posterUrl, type: title.type)
            VStack(alignment: .leading, spacing: 2) {
                Text(title.title).font(.headline).lineLimit(2)
                Label {
                    Text([title.type.label, title.year.map(String.init)].compactMap { $0 }.joined(separator: " · "))
                } icon: {
                    Image(systemName: title.type.symbol)
                }
                .font(.caption)
                .foregroundStyle(.secondary)
                if let supporting {
                    Text(supporting).font(.footnote).lineLimit(2).padding(.top, 2)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            trailing()
        }
        .contentShape(Rectangle())
    }
}

extension TitleRow where Trailing == EmptyView {
    init(title: TitleSummary, supporting: String? = nil) {
        self.init(title: title, supporting: supporting) { EmptyView() }
    }
}

/// The user's own rating, in amber.
struct RatingBadge: View {
    let rating: Int

    var body: some View {
        Label("\(rating)", systemImage: "star.fill")
            .labelStyle(.compact)
            .font(.subheadline.weight(.semibold))
            .foregroundStyle(.tint)
            .accessibilityLabel("Your rating: \(rating) out of 10")
    }
}

/// The public rating (TMDB or IGDB voters, 0-10), in teal.
struct PublicRating: View {
    let rating: Double

    var body: some View {
        let text = rating.formatted(.number.precision(.fractionLength(1)))
        Label(text, systemImage: "star.fill")
            .labelStyle(.compact)
            .font(.caption.weight(.medium))
            .foregroundStyle(Theme.publicRating)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("Rated \(text) out of 10")
    }
}

/// Icon and text close together, for small badges.
struct CompactLabelStyle: LabelStyle {
    func makeBody(configuration: Configuration) -> some View {
        HStack(spacing: 2) {
            configuration.icon.imageScale(.small)
            configuration.title
        }
    }
}

extension LabelStyle where Self == CompactLabelStyle {
    static var compact: CompactLabelStyle { CompactLabelStyle() }
}

/// "All / Movies / Series / Games" filter.
struct TypeFilter: View {
    @Binding var selection: TitleType?

    var body: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                Chip("All", isSelected: selection == nil) { selection = nil }
                ForEach(TitleType.allCases) { type in
                    Chip(type.plural, systemImage: type.symbol, isSelected: selection == type) { selection = type }
                }
            }
            .padding(.horizontal)
        }
    }
}

/// A rounded, toggleable chip, like Material's filter chips.
struct Chip: View {
    let title: String
    var systemImage: String?
    var isSelected = false
    let action: () -> Void

    init(_ title: String, systemImage: String? = nil, isSelected: Bool = false, action: @escaping () -> Void) {
        self.title = title
        self.systemImage = systemImage
        self.isSelected = isSelected
        self.action = action
    }

    var body: some View {
        Button(action: action) {
            HStack(spacing: 6) {
                if let systemImage { Image(systemName: systemImage).imageScale(.small) }
                Text(title)
            }
            .font(.subheadline)
            .padding(.horizontal, 14)
            .padding(.vertical, 8)
            .background(isSelected ? Theme.accentContainer : Theme.surface, in: Capsule())
            .overlay(Capsule().strokeBorder(isSelected ? Color.clear : Color.secondary.opacity(0.3)))
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(isSelected ? .isSelected : [])
    }
}

/// A message in the middle of the screen (empty list, error), with an optional button.
struct MessageView: View {
    let message: String
    var actionLabel: String?
    var action: () -> Void = {}

    var body: some View {
        VStack(spacing: 16) {
            Text(message).multilineTextAlignment(.center)
            if let actionLabel {
                Button(actionLabel, action: action).buttonStyle(.borderedProminent)
            }
        }
        .padding(32)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }
}

/// A poster with its name underneath, for carousels.
struct PosterCard: View {
    let title: TitleRead
    var width: CGFloat = 112

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Poster(url: title.posterUrl, type: title.type, width: width)
            Text(title.title)
                .font(.subheadline)
                .lineLimit(2, reservesSpace: true)
                .padding(.top, 2)
            HStack(spacing: 8) {
                if let year = title.year { Text(String(year)).font(.caption).foregroundStyle(.secondary) }
                if let rating = title.publicRating { PublicRating(rating: rating) }
            }
        }
        .frame(width: width)
        .accessibilityElement(children: .combine)
    }
}

/// A titled, horizontally scrolling row of posters. Tapping one opens it (a NavigationLink).
struct TitleCarousel: View {
    let heading: String
    let titles: [TitleRead]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(heading).font(.title3.bold()).lineLimit(1).padding(.horizontal)
                .accessibilityAddTraits(.isHeader)
            ScrollView(.horizontal, showsIndicators: false) {
                LazyHStack(alignment: .top, spacing: 12) {
                    ForEach(titles) { title in
                        NavigationLink(value: TitleRoute(id: title.id)) { PosterCard(title: title) }
                            .buttonStyle(.plain)
                    }
                }
                .padding(.horizontal)
            }
        }
    }
}

/// Opens a title's page from anywhere inside a tab's NavigationStack.
struct TitleRoute: Hashable {
    let id: UUID
}

/// A short message at the bottom of the screen that goes away by itself (a "snackbar").
struct Toast: ViewModifier {
    @Binding var message: String?

    func body(content: Content) -> some View {
        content.overlay(alignment: .bottom) {
            if let message {
                Text(message)
                    .font(.subheadline)
                    .padding(.horizontal, 16)
                    .padding(.vertical, 12)
                    .background(.regularMaterial, in: Capsule())
                    .padding(.bottom, 16)
                    .transition(.move(edge: .bottom).combined(with: .opacity))
                    .task(id: message) {
                        AccessibilityNotification.Announcement(message).post()
                        try? await Task.sleep(for: .seconds(3))
                        withAnimation { self.message = nil }
                    }
                    .accessibilityIdentifier("toast")
            }
        }
        .animation(.default, value: message)
    }
}

extension View {
    func toast(_ message: Binding<String?>) -> some View { modifier(Toast(message: message)) }
}
