import Foundation
import Testing
@testable import EikoFilms

@MainActor
struct LoginViewModelTests {
    let backend = FakeBackend()

    @Test func needsAnEmailAndAPassword() {
        let model = LoginViewModel(auth: backend)
        #expect(!model.canSubmit)
        model.email = "me@example.com"
        #expect(!model.canSubmit)
        model.password = "x"
        #expect(model.canSubmit)
    }

    @Test func registeringNeedsEightCharacters() {
        let model = LoginViewModel(auth: backend)
        model.isRegister = true
        model.email = "me@example.com"
        model.password = "1234567"
        #expect(!model.canSubmit)
        model.password = "12345678"
        #expect(model.canSubmit)
    }

    @Test func logsInOrRegisters() async {
        let model = LoginViewModel(auth: backend)
        model.email = " me@example.com "
        model.password = "secret-password"
        await model.submit()
        model.isRegister = true
        await model.submit()
        let calls = await backend.loggedIn
        #expect(calls.map(\.0) == ["me@example.com", "me@example.com"])
        #expect(calls.map(\.register) == [false, true])
    }

    @Test func showsTheAPIErrorUntilTheUserTypes() async {
        await backend.set { $0.loginError = APIError(status: 401, message: "Incorrect email or password") }
        let model = LoginViewModel(auth: backend)
        model.email = "me@example.com"
        model.password = "wrong"
        await model.submit()
        #expect(model.error == "Incorrect email or password")
        #expect(!model.isLoading)
        model.password = "wrong2"
        #expect(model.error == nil)
    }
}

@MainActor
struct HomeViewModelTests {
    let backend = FakeBackend()
    let section = HomeSection(key: "continue", title: "Continue", titles: [.sample("Dune")])

    @Test func loadsTheSections() async {
        await backend.set { [section] in $0.homeResult = .success([section]) }
        let model = HomeViewModel(catalog: backend)
        await model.load()
        #expect(model.sections == [section])
        #expect(!model.isLoading)
        #expect(model.error == nil)
    }

    @Test func anErrorOnAnEmptyScreenIsShown() async {
        await backend.set { $0.homeResult = .failure(APIError.unreachable) }
        let model = HomeViewModel(catalog: backend)
        await model.load()
        #expect(model.error == APIError.unreachable.message)
    }

    @Test func aFailedRefreshKeepsWhatIsThere() async {
        await backend.set { [section] in $0.homeResult = .success([section]) }
        let model = HomeViewModel(catalog: backend)
        await model.load()
        await backend.set { $0.homeResult = .failure(APIError.unreachable) }
        await model.refresh()
        #expect(model.sections == [section])
        #expect(model.error == nil)
    }
}

@MainActor
struct SearchViewModelTests {
    let backend = FakeBackend()

    init() async {
        await backend.set { $0.searchResult = .success([.sample("Dune")]) }
    }

    private func model() -> SearchViewModel { SearchViewModel(catalog: backend, debounce: .milliseconds(30)) }

    @Test func waitsForTypingToPause() async {
        let model = model()
        model.query = "du"
        model.query = "dun"
        model.query = "dune"
        await model.task?.value
        #expect(await backend.searches.map(\.query) == ["dune"])
        guard case .success(let titles) = model.results else { Issue.record("no results"); return }
        #expect(titles.map(\.title) == ["Dune for dune"])
    }

    @Test func aNewerSearchWinsOverASlowerOlderOne() async {
        await backend.set { $0.searchDelays = ["slow": .milliseconds(300)] }
        let model = model()
        model.query = "slow"
        try? await Task.sleep(for: .milliseconds(60))  // past the pause: "slow" is in flight
        model.query = "fast"
        await model.task?.value
        try? await Task.sleep(for: .milliseconds(350))  // "slow" would have finished by now
        guard case .success(let titles) = model.results else { Issue.record("no results"); return }
        #expect(titles.map(\.title) == ["Dune for fast"])
    }

    @Test func shortQueriesDoNotSearch() async {
        let model = model()
        model.query = "d"
        await model.task?.value
        #expect(model.results == .idle)
        #expect(await backend.searches.isEmpty)
    }

    @Test func modeAndTypeSearchAtOnce() async {
        let model = model()
        model.query = "space"
        await model.task?.value
        model.searchBy = .description
        await model.task?.value
        model.type = .game
        await model.task?.value
        let searches = await backend.searches
        #expect(searches.map(\.byDescription) == [false, true, true])
        #expect(searches.last?.type == .game)
    }

    @Test func aSuggestionSearchesByDescription() async {
        let model = model()
        model.useSuggestion("cozy farming game")
        await model.task?.value
        let searches = await backend.searches
        #expect(searches.count == 1)
        #expect(searches.first?.query == "cozy farming game")
        #expect(searches.first?.byDescription == true)
    }

    @Test func errorsCanBeRetried() async {
        await backend.set { $0.searchResult = .failure(APIError.unreachable) }
        let model = model()
        model.query = "dune"
        await model.task?.value
        #expect(model.results == .failure(APIError.unreachable.message))
        await backend.set { $0.searchResult = .success([.sample("Dune")]) }
        model.retry()
        await model.task?.value
        guard case .success = model.results else { Issue.record("retry didn't search"); return }
    }

}

@MainActor
struct TitleDetailViewModelTests {
    let backend = FakeBackend()
    let dune = TitleRead.sample("Dune")

    init() async {
        await backend.set { [dune] in $0.titles = [dune.id: dune] }
    }

    private func model() -> TitleDetailViewModel { TitleDetailViewModel(id: dune.id, services: .fake(backend)) }

    @Test func loadsTheTitleWatchlistAndSimilar() async {
        await backend.set { [dune] in
            $0.watchlistItems = [WatchlistItemRead(title: dune.summary, priority: 0, note: nil, addedAt: .now)]
            $0.similarResult = .success([.sample("Arrival")])
        }
        let model = model()
        await model.load()
        #expect(model.title == dune)
        #expect(model.inWatchlist)
        #expect(model.similar.map(\.title) == ["Arrival"])
    }

    @Test func similarAndWatchlistAreOnlyABonus() async {
        await backend.set {
            $0.similarResult = .failure(TestError())
            $0.watchlistError = TestError()
        }
        let model = model()
        await model.load()
        #expect(model.title == dune)
        #expect(model.similar.isEmpty)
        #expect(!model.inWatchlist)
        #expect(model.error == nil)
    }

    @Test func aMissingTitleIsAnError() async {
        await backend.set { $0.titleError = APIError(status: 404, message: "Not found.") }
        let model = model()
        await model.load()
        #expect(model.title == nil)
        #expect(model.error == "Not found.")
    }

    @Test func togglesTheWatchlist() async {
        let model = model()
        await model.load()
        await model.toggleWatchlist()
        #expect(model.inWatchlist)
        #expect(model.message == "Added to your watchlist")
        await model.toggleWatchlist()
        #expect(!model.inWatchlist)
        #expect(await backend.added == [dune.id])
        #expect(await backend.removed == [dune.id])
    }

    @Test func loggingTakesItOffTheWatchlistUnlessDropped() async {
        let model = model()
        await model.load()
        await model.toggleWatchlist()
        await model.log(EntryForm(status: .dropped))
        #expect(model.inWatchlist)
        await model.log(EntryForm(status: .completed, rating: 9))
        #expect(!model.inWatchlist)
        #expect(model.message == "Saved to your diary")
        #expect(await backend.created.last?.rating == 9)
    }

    @Test func aFailedSaveSaysWhy() async {
        await backend.set { $0.createError = APIError(status: 422, message: "finished_on can't be before started_on") }
        let model = model()
        await model.load()
        await model.log(EntryForm())
        #expect(model.message == "finished_on can't be before started_on")
        #expect(!model.isSaving)
    }
}

@MainActor
struct EntryFormTests {
    let id = UUID()
    let calendar = Calendar(identifier: .gregorian)
    var day: Date { calendar.date(from: DateComponents(year: 2026, month: 12, day: 20, hour: 23, minute: 30))! }

    @Test func finishedTitlesGetAFinishDate() {
        let entry = EntryForm(status: .completed, date: day, rating: 8, review: "  Great  ").entry(for: id, calendar: calendar)
        #expect(entry.finishedOn == CalendarDate(year: 2026, month: 12, day: 20))
        #expect(entry.startedOn == nil)
        #expect(entry.rating == 8)
        #expect(entry.review == "Great")
        #expect(entry.status == .completed)
    }

    @Test func inProgressGetsAStartDate() {
        let entry = EntryForm(status: .inProgress, date: day).entry(for: id, calendar: calendar)
        #expect(entry.startedOn == CalendarDate(year: 2026, month: 12, day: 20))
        #expect(entry.finishedOn == nil)
        #expect(entry.review == nil)
    }

    @Test(arguments: [("", true, nil), ("12", true, 12.0), ("12,5", true, 12.5), ("1.5", true, 1.5),
                      ("-1", false, -1.0), ("lots", false, nil)] as [(String, Bool, Double?)])
    func hoursPlayed(text: String, valid: Bool, hours: Double?) {
        let form = EntryForm(hoursPlayed: text)
        #expect(form.isValid == valid)
        #expect(form.hours == hours)
    }
}

@MainActor
struct DiaryViewModelTests {
    let backend = FakeBackend()
    let a = EntryRead.sample(.sample("A")), b = EntryRead.sample(.sample("B")), c = EntryRead.sample(.sample("C"))

    @Test func loadsTheFirstPageThenMore() async {
        await backend.set { [a, b, c] in $0.pages = [[a, b], [c]] }
        let model = DiaryViewModel(diary: backend, auth: backend)
        await model.refresh()
        #expect(model.entries == [a, b])
        #expect(model.canLoadMore)
        await model.loadMore()
        #expect(model.entries == [a, b, c])
        #expect(!model.canLoadMore)
        #expect(await backend.entryRequests.map(\.offset) == [0, 2])
    }

    @Test func aRepeatedEntryOnTheNextPageIsShownOnce() async {
        await backend.set { [a, b, c] in
            $0.pages = [[a, b], [b, c]]
            $0.entriesTotal = 3
        }
        let model = DiaryViewModel(diary: backend, auth: backend)
        await model.refresh()
        await model.loadMore()
        #expect(model.entries == [a, b, c])
    }

    @Test func changingTheFilterReloadsFromTheStart() async {
        await backend.set { [a] in $0.pages = [[a]] }
        let model = DiaryViewModel(diary: backend, auth: backend)
        await model.refresh()
        model.type = .game
        #expect(model.isLoading)
        await model.loadTask?.value
        let requests = await backend.entryRequests
        #expect(requests.last?.type == .game)
        #expect(requests.last?.offset == 0)
    }

    @Test func deleteIsOptimisticAndUndoneOnFailure() async {
        await backend.set { [a, b] in
            $0.pages = [[a, b]]
            $0.deleteError = APIError(status: 500, message: "Server error. Please try again later.")
        }
        let model = DiaryViewModel(diary: backend, auth: backend)
        await model.refresh()
        await backend.closeGate()
        let deleting = Task { await model.delete(a) }
        #expect(await eventually { model.entries == [b] })
        #expect(model.total == 1)
        await backend.openGate()
        await deleting.value
        #expect(model.entries == [a, b])
        #expect(model.total == 2)
        #expect(model.message == "Server error. Please try again later.")
    }

    @Test func logsOut() async {
        let model = DiaryViewModel(diary: backend, auth: backend)
        await model.logout()
        #expect(await backend.loggedOut)
    }
}

@MainActor
struct WatchlistViewModelTests {
    let backend = FakeBackend()

    @Test func removeIsOptimisticAndUndoneOnFailure() async {
        let item = WatchlistItemRead(title: TitleRead.sample("Dune").summary, priority: 0, note: nil, addedAt: .now)
        await backend.set { $0.watchlistItems = [item] }
        let model = WatchlistViewModel(watchlist: backend)
        await model.refresh()
        #expect(model.items == [item])
        await backend.set { $0.watchlistError = TestError("Nope") }
        await model.remove(item)
        #expect(model.items == [item])
        #expect(model.message == "Nope")
    }
}

@MainActor
struct AssistantViewModelTests {
    let backend = FakeBackend()

    @Test func sendsTheWholeConversation() async {
        let model = AssistantViewModel(assistant: backend)
        model.input = "Hello"
        await model.send()
        model.input = "  Anything good?  "
        await model.send()
        let last = await backend.chats.last
        #expect(last == [
            ChatMessage(role: .user, content: "Hello"),
            ChatMessage(role: .assistant, content: "Hi"),
            ChatMessage(role: .user, content: "Anything good?"),
        ])
        #expect(model.turns.count == 4)
        #expect(model.input.isEmpty)
    }

    @Test func showsWhatItLookedAt() async {
        await backend.set {
            $0.chatResult = .success(ChatResponse(reply: "Try Arrival", recommendations: [], toolCalls: [
                ToolCall(name: "get_my_diary"), ToolCall(name: "search_catalog"), ToolCall(name: "search_catalog"),
                ToolCall(name: "new_tool"),
            ]))
        }
        let model = AssistantViewModel(assistant: backend)
        await model.sendStarter("What next?")
        guard case .assistant(_, _, _, let lookedAt) = model.turns.last else { Issue.record("no answer"); return }
        #expect(lookedAt == ["your diary", "the catalog", "new_tool"])
    }

    @Test func aFailureGivesTheMessageBack() async {
        await backend.set { $0.chatResult = .failure(APIError(status: 503, message: "The assistant is not configured")) }
        let model = AssistantViewModel(assistant: backend)
        model.input = "Hello"
        await model.send()
        #expect(model.turns.isEmpty)
        #expect(model.input == "Hello")
        #expect(model.error == "The assistant is not configured")
    }

    @Test func showsTheQuestionWhileWaiting() async {
        let model = AssistantViewModel(assistant: backend)
        await backend.closeGate()
        model.input = "Hello"
        let sending = Task { await model.send() }
        #expect(await eventually { model.isSending })
        #expect(model.turns == [model.turns[0]])
        await model.send()  // a second send while waiting does nothing
        #expect(await backend.chats.count == 1)
        await backend.openGate()
        await sending.value
        #expect(!model.isSending)
        #expect(model.turns.count == 2)
    }

    @Test func inputIsCappedToTheAPILimit() {
        let model = AssistantViewModel(assistant: backend)
        model.input = String(repeating: "a", count: 5000)
        #expect(model.input.count == AssistantViewModel.maxMessageLength)
    }

    @Test func historyFitsTheAPI() {
        var turns: [ChatTurn] = []
        for i in 0..<20 {
            turns.append(.user(text: "q\(i)"))
            turns.append(.assistant(reply: i == 3 ? " " : String(repeating: "r", count: 5000), recommendations: [], lookedAt: []))
        }
        turns.append(.user(text: "last"))
        let history = AssistantViewModel.history(turns)
        #expect(history.count <= AssistantViewModel.maxHistory)
        #expect(history.first?.role == .user)  // cut to 30, it must still open with a question
        #expect(history.last == ChatMessage(role: .user, content: "last"))
        #expect(history.allSatisfy { !$0.content.trimmingCharacters(in: .whitespaces).isEmpty })
        #expect(history.allSatisfy { $0.content.count <= AssistantViewModel.maxMessageLength })
    }

    @Test func newChatStartsOver() async {
        let model = AssistantViewModel(assistant: backend)
        await model.sendStarter("Hello")
        model.newChat()
        #expect(model.turns.isEmpty)
    }
}

@MainActor
struct StatsTests {
    let backend = FakeBackend()

    nonisolated static func stats(byType: [TypeStats] = [], ratings: [RatingCount] = []) -> StatsRead {
        StatsRead(byType: byType, movieMinutesWatched: 0, topGenres: [], watchlistSize: 0,
                  ratingDistribution: ratings, completedByMonth: [
                    MonthCount(month: "2026-11", movie: 0, series: 0, game: 0),
                    MonthCount(month: "2026-12", movie: 2, series: 1, game: 0),
                  ])
    }

    @Test func selectsTheLatestMonth() async {
        await backend.set { $0.statsResult = .success(Self.stats()) }
        let model = StatsViewModel(service: backend)
        await model.load()
        #expect(model.selectedMonth == "2026-12")
        #expect(model.isEmpty)
    }

    @Test func notEmptyOnceSomethingIsLogged() async {
        let movies = TypeStats(type: .movie, completed: 0, inProgress: 1, dropped: 0, averageRating: nil, hoursPlayed: 0)
        await backend.set { $0.statsResult = .success(Self.stats(byType: [movies])) }
        let model = StatsViewModel(service: backend)
        await model.load()
        #expect(!model.isEmpty)
    }

    @Test func averageRatingIsWeighted() {
        let stats = Self.stats(ratings: [RatingCount(rating: 10, count: 3), RatingCount(rating: 6, count: 1)])
        #expect(averageRating(stats) == 9)
        #expect(averageRating(Self.stats()) == nil)
    }

    @Test func monthText() {
        #expect(monthName("2026-03") == "March 2026")
        #expect(monthLetter("2026-03") == "M")
        #expect(breakdown(MonthCount(month: "2026-03", movie: 2, series: 2, game: 1)) == "2 movies, 2 series, 1 game")
        #expect(breakdown(MonthCount(month: "2026-03", movie: 0, series: 0, game: 0)) == "nothing finished")
    }
}

struct TextTests {
    @Test func bold() {
        let text = withBold("Try **Arrival** tonight")
        let bold = text.runs.filter { $0.inlinePresentationIntent == .stronglyEmphasized }.map { String(text[$0.range].characters) }
        #expect(bold == ["Arrival"])
        #expect(String(withBold("2 ** 3").characters) == "2 ** 3")  // unclosed: as typed
    }

    @Test func facts() {
        var details = TitleDetails()
        details.numberOfSeasons = 1
        let series = TitleRead(
            id: UUID(), type: .series, title: "The Bear", year: 2022, posterUrl: nil, source: .tmdb, externalId: "1",
            originalTitle: nil, overview: nil, releaseDate: nil, genres: [], creators: [], platforms: [],
            runtimeMinutes: 30, publicRating: nil, ratingCount: nil, details: details
        )
        #expect(EikoFilms.facts(series) == "Series · 2022 · 30 min/episode · 1 season")
    }

    @Test func diaryLine() {
        let entry = EntryRead(id: UUID(), title: TitleRead.sample("Hades", .game).summary, status: .inProgress,
                              startedOn: nil, finishedOn: nil, rating: nil, review: nil, platform: "PC",
                              hoursPlayed: 12.5, createdAt: .now, updatedAt: .now)
        #expect(describe(entry).hasPrefix("Playing · PC · 12"))
    }
}

@MainActor
struct GenreViewModelTests {
    let backend = FakeBackend()
    let rpg = "Role-playing (RPG)"

    init() async {
        let rpg = rpg
        await backend.set {
            $0.genreCatalog = (1...70).map { TitleRead.sample("RPG \($0)", .game, genres: [rpg]) }
                + [.sample("RPG The Movie", .movie, genres: [rpg]), .sample("Stardew Valley", .game, genres: ["Simulator"])]
        }
    }

    func model(_ genre: String? = nil, type: TitleType? = .game) -> GenreViewModel {
        GenreViewModel(genre: genre ?? rpg, type: type, catalog: backend)
    }

    @Test func opensOnTheGenreAndTypeItCameFrom() async {
        let model = model()
        #expect(model.isLoading)
        await model.load()
        #expect(model.titles.count == genrePageSize)
        #expect(model.titles.allSatisfy { $0.type == .game })
        let requests = await backend.genreRequests
        #expect(requests.map(\.genre) == [rpg])
        #expect(requests.map(\.type) == [.game])
        #expect(requests.map(\.offset) == [0])
    }

    @Test func loadsPagesUntilAShortOneThenStops() async {
        let model = model()
        await model.load()
        await model.loadMore()
        await model.loadMore()
        #expect(model.titles.count == 70)
        #expect(model.endReached)
        await model.loadMore()
        let offsets = await backend.genreRequests.map(\.offset)
        #expect(offsets == [0, 30, 60])
        #expect(Set(model.titles.map(\.id)).count == 70)
    }

    @Test func changingTheTypeStartsAgain() async {
        let model = model()
        await model.load()
        await model.loadMore()
        model.type = .movie
        #expect(model.isLoading)
        #expect(model.titles.isEmpty)
        await model.loadTask?.value
        #expect(model.titles.map(\.title) == ["RPG The Movie"])
        let last = await backend.genreRequests.last
        #expect(last?.type == .movie)
        #expect(last?.offset == 0)

        model.type = .movie // same filter: no request
        let count = await backend.genreRequests.count
        #expect(count == 3)
    }

    @Test func aNewerFilterWinsOverASlowerOlderOne() async {
        await backend.set { $0.genreDelays = [.game: .milliseconds(300)] }
        let model = model()
        let first = Task { await model.load() } // games: slow
        try? await Task.sleep(for: .milliseconds(50))
        model.type = .movie
        await model.loadTask?.value
        await first.value
        try? await Task.sleep(for: .milliseconds(350)) // the games request would be back by now
        #expect(model.titles.map(\.title) == ["RPG The Movie"])
        #expect(!model.isLoading)
    }

    @Test func errorsShowAndCanBeRetried() async {
        await backend.set { $0.genreError = APIError(status: 503, message: "Catalog unavailable") }
        let model = model()
        await model.load()
        #expect(model.error == "Catalog unavailable")
        #expect(!model.canLoadMore)
        await backend.set { $0.genreError = nil }
        await model.load()
        #expect(model.error == nil)
        #expect(model.titles.count == genrePageSize)
    }

    @Test func aFailedLaterPageKeepsTheListAndSaysSo() async {
        let model = model()
        await model.load()
        await backend.set { $0.genreError = APIError(status: 503, message: "Catalog unavailable") }
        await model.loadMore()
        #expect(model.titles.count == genrePageSize)
        #expect(model.message == "Catalog unavailable")
        #expect(!model.isLoadingMore)
    }

    @Test func anEmptyGenreIsNotAnError() async {
        let model = model("Visual Novel")
        await model.load()
        #expect(model.titles.isEmpty)
        #expect(model.error == nil)
        #expect(model.endReached)
    }
}
