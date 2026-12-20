import Charts
import SwiftUI

@MainActor @Observable
final class StatsViewModel {
    private(set) var stats: StatsRead?
    private(set) var isLoading = true
    private(set) var error: String?
    /// The month picked in the monthly chart ("YYYY-MM"); the latest by default.
    var selectedMonth: String?

    private let service: any StatsService

    init(service: any StatsService) {
        self.service = service
    }

    func load() async {
        isLoading = true
        error = nil
        do {
            let stats = try await service.myStats()
            self.stats = stats
            selectedMonth = stats.completedByMonth.last?.month
        } catch {
            self.error = error.userMessage
        }
        isLoading = false
    }

    var isEmpty: Bool {
        stats?.byType.allSatisfy { $0.completed + $0.inProgress + $0.dropped == 0 } ?? true
    }
}

struct StatsView: View {
    @State var model: StatsViewModel

    var body: some View {
        Group {
            if model.isLoading {
                ProgressView()
            } else if let stats = model.stats {
                if model.isEmpty {
                    MessageView(message: "Log something you watched or played to see your stats here.")
                } else {
                    StatsContent(stats: stats, selectedMonth: $model.selectedMonth)
                }
            } else {
                MessageView(message: model.error ?? "Couldn't load your stats", actionLabel: "Retry") {
                    Task { await model.load() }
                }
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(Theme.background)
        .navigationTitle("Your stats")
        .navigationBarTitleDisplayMode(.inline)
        .task { await model.load() }
    }
}

private struct StatsContent: View {
    let stats: StatsRead
    @Binding var selectedMonth: String?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 28) {
                headlines
                section("Finished per month") {
                    Legend(items: TitleType.allCases.map { ($0.plural, Theme.color(for: $0)) })
                    MonthlyChart(months: stats.completedByMonth, selected: $selectedMonth)
                    if let month = stats.completedByMonth.first(where: { $0.month == selectedMonth }) {
                        Text("\(monthName(month.month)): \(breakdown(month))").font(.subheadline)
                    }
                }
                section("Your ratings") { RatingsChart(ratings: stats.ratingDistribution) }
                section("Finished by type") {
                    HorizontalBars(rows: stats.byType.map { ($0.type.plural, $0.completed, Theme.color(for: $0.type)) })
                    ForEach(stats.byType.filter { $0.averageRating != nil }, id: \.type) { type in
                        Text(averageLine(type)).font(.footnote).foregroundStyle(.secondary)
                    }
                }
                if !stats.topGenres.isEmpty {
                    section("Top genres") {
                        HorizontalBars(rows: stats.topGenres.map { ($0.genre, $0.count, Color.accentColor) })
                    }
                }
            }
            .padding()
        }
    }

    /// The four numbers people look for first, as tiles.
    private var headlines: some View {
        let finished = stats.byType.map(\.completed).reduce(0, +)
        let gameHours = Int(stats.byType.map(\.hoursPlayed).reduce(0, +))
        let movieHours = stats.movieMinutesWatched / 60
        return Grid(horizontalSpacing: 12, verticalSpacing: 12) {
            GridRow {
                Tile(value: "\(finished)", label: "titles finished")
                // Runtimes come with a title's details: with none known, "0 h" would mislead.
                if movieHours > 0 {
                    Tile(value: "\(movieHours) h", label: "of movies")
                } else {
                    Tile(value: averageRating(stats).map { $0.formatted(.number.precision(.fractionLength(1))) } ?? "–",
                         label: "average rating")
                }
            }
            GridRow {
                Tile(value: "\(gameHours) h", label: "played")
                Tile(value: "\(stats.watchlistSize)", label: "on your watchlist")
            }
        }
    }

    private func section(_ title: String, @ViewBuilder content: () -> some View) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(title).font(.title3.bold()).accessibilityAddTraits(.isHeader)
            content()
        }
    }

    private func averageLine(_ type: TypeStats) -> String {
        var line = "\(type.type.plural): average \(type.averageRating!.formatted(.number.precision(.fractionLength(1))))/10"
        if type.inProgress > 0 { line += " · \(type.inProgress) in progress" }
        if type.dropped > 0 { line += " · \(type.dropped) dropped" }
        return line
    }
}

private struct Tile: View {
    let value: String
    let label: String

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(value).font(.title.bold())
            Text(label).font(.subheadline).foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding()
        .background(Theme.surface, in: RoundedRectangle(cornerRadius: 16))
        .accessibilityElement(children: .combine)  // read as one: "4, titles finished"
    }
}

struct Legend: View {
    let items: [(String, Color)]

    var body: some View {
        HStack(spacing: 16) {
            ForEach(items, id: \.0) { name, color in
                HStack(spacing: 6) {
                    RoundedRectangle(cornerRadius: 2).fill(color).frame(width: 10, height: 10)
                    Text(name).font(.caption).foregroundStyle(.secondary)
                }
            }
        }
        .accessibilityHidden(true)  // the charts describe their own series
    }
}

/// Stacked bars per month, one fixed colour per type, a 2pt gap between segments, rounded
/// tops and the total above each bar. Tapping a month shows its breakdown underneath.
private struct MonthlyChart: View {
    let months: [MonthCount]
    @Binding var selected: String?

    private struct Segment: Identifiable {
        let month: String, type: TitleType, start: Double, end: Double, isTop: Bool
        var id: String { month + type.rawValue }
    }

    var body: some View {
        let maxTotal = Double(months.map { $0.movie + $0.series + $0.game }.max() ?? 0)
        let gap = max(maxTotal, 1) * 0.015
        Chart {
            ForEach(segments(gap: gap)) { s in
                BarMark(x: .value("Month", s.month), yStart: .value("Start", s.start), yEnd: .value("End", s.end), width: .ratio(0.5))
                    .foregroundStyle(Theme.color(for: s.type))
                    .clipShape(UnevenRoundedRectangle(topLeadingRadius: s.isTop ? 4 : 0, topTrailingRadius: s.isTop ? 4 : 0))
                    .opacity(selected == nil || selected == s.month ? 1 : 0.45)
            }
            ForEach(months, id: \.month) { m in
                let total = m.movie + m.series + m.game
                if total > 0 {
                    PointMark(x: .value("Month", m.month), y: .value("Total", Double(total) + gap))
                        .opacity(0)
                        .annotation(position: .top, spacing: 2) {
                            Text("\(total)").font(.caption2).foregroundStyle(.secondary)
                        }
                }
            }
        }
        .chartXScale(domain: months.map(\.month))  // every month, empty ones too
        .chartYScale(domain: 0...max(maxTotal * 1.2, 1))
        .chartYAxis(.hidden)
        .chartXAxis {
            AxisMarks { value in
                AxisValueLabel { Text(monthLetter(value.as(String.self) ?? "")) }
            }
        }
        // Tap a month to see its breakdown underneath.
        .chartOverlay { proxy in
            GeometryReader { geometry in
                Rectangle().fill(.clear).contentShape(Rectangle())
                    .gesture(SpatialTapGesture().onEnded { tap in
                        guard let plot = proxy.plotFrame else { return }
                        let x = tap.location.x - geometry[plot].origin.x
                        if let month: String = proxy.value(atX: x) { selected = month }
                    })
            }
        }
        .frame(height: 180)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Finished per month")
        .accessibilityValue(months.map { "\(monthName($0.month)): \(breakdown($0))" }.joined(separator: "; "))
    }

    private func segments(gap: Double) -> [Segment] {
        months.flatMap { m -> [Segment] in
            var y = 0.0
            let present = TitleType.allCases.filter { m.count($0) > 0 }
            return present.enumerated().map { index, type in
                let start = y + (index > 0 ? gap : 0)
                y = start + Double(m.count(type))
                return Segment(month: m.month, type: type, start: start, end: y, isTop: index == present.count - 1)
            }
        }
    }
}

private struct RatingsChart: View {
    let ratings: [RatingCount]

    var body: some View {
        Chart(ratings, id: \.rating) { r in
            BarMark(x: .value("Rating", String(r.rating)), y: .value("Count", r.count), width: .ratio(0.5))
                .foregroundStyle(Color.accentColor)
                .clipShape(UnevenRoundedRectangle(topLeadingRadius: 4, topTrailingRadius: 4))
                .annotation(position: .top, spacing: 2) {
                    if r.count > 0 { Text("\(r.count)").font(.caption2).foregroundStyle(.secondary) }
                }
        }
        .chartYAxis(.hidden)
        .chartXAxis { AxisMarks { _ in AxisValueLabel() } }  // labels only, no grid
        .frame(height: 160)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Your ratings, from 1 to 10")
        .accessibilityValue(ratings.map { "\($0.rating): \($0.count)" }.joined(separator: "; "))
    }
}

/// Labelled horizontal bars with the value at the end (by type, top genres). Plain views: the
/// labels sit on their own column, which Swift Charts' axis labels don't do well.
private struct HorizontalBars: View {
    let rows: [(String, Int, Color)]

    var body: some View {
        let top = max(rows.map(\.1).max() ?? 0, 1)
        VStack(spacing: 10) {
            ForEach(rows, id: \.0) { name, count, color in
                HStack(spacing: 8) {
                    Text(name).font(.subheadline).lineLimit(1).frame(width: 110, alignment: .leading)
                    GeometryReader { proxy in
                        HStack(spacing: 6) {
                            UnevenRoundedRectangle(bottomTrailingRadius: 4, topTrailingRadius: 4)
                                .fill(color)
                                .frame(width: max((proxy.size.width - 32) * CGFloat(count) / CGFloat(top), count > 0 ? 2 : 0))
                            Text("\(count)").font(.caption).foregroundStyle(.secondary)
                        }
                        .frame(maxHeight: .infinity)
                    }
                    .frame(height: 16)
                }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel("\(name): \(count)")
            }
        }
    }
}

// MARK: Text helpers (internal: tested)

func averageRating(_ stats: StatsRead) -> Double? {
    let rated = stats.ratingDistribution.map(\.count).reduce(0, +)
    guard rated > 0 else { return nil }
    return Double(stats.ratingDistribution.map { $0.rating * $0.count }.reduce(0, +)) / Double(rated)
}

private func yearMonth(_ month: String) -> Date? {
    let parts = month.split(separator: "-").compactMap { Int($0) }
    guard parts.count == 2 else { return nil }
    return Calendar(identifier: .gregorian).date(from: DateComponents(year: parts[0], month: parts[1], day: 1))
}

/// "2026-03" → "M"
func monthLetter(_ month: String) -> String {
    guard let date = yearMonth(month) else { return month }
    return date.formatted(.dateTime.month(.narrow).locale(Locale(identifier: "en")))
}

/// "2026-03" → "March 2026"
func monthName(_ month: String) -> String {
    guard let date = yearMonth(month) else { return month }
    return date.formatted(.dateTime.month(.wide).year().locale(Locale(identifier: "en")))
}

/// "2 movies, 1 series, 1 game", or "nothing finished".
func breakdown(_ month: MonthCount) -> String {
    let parts = [(month.movie, "movie"), (month.series, "series"), (month.game, "game")]
        .filter { $0.0 > 0 }
        .map { n, noun in "\(n) \(noun)" + (n > 1 && noun != "series" ? "s" : "") }
    return parts.isEmpty ? "nothing finished" : parts.joined(separator: ", ")
}
