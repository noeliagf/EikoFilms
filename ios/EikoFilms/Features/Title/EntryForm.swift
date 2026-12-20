import Foundation

/// What the user fills in when logging a title. Dates are days in the device's calendar.
struct EntryForm: Equatable {
    enum Status: CaseIterable {
        case completed, inProgress, dropped

        var api: EntryStatus {
            switch self {
            case .completed: .completed
            case .inProgress: .inProgress
            case .dropped: .dropped
            }
        }

        func label(isGame: Bool) -> String {
            switch self {
            case .completed: isGame ? "Finished" : "Watched"
            case .inProgress: isGame ? "Playing" : "Watching"
            case .dropped: "Dropped"
            }
        }
    }

    var status = Status.completed
    var date = Date()
    /// 1 to 10, or nil for no rating.
    var rating: Int?
    var review = ""
    var platform: String?
    var hoursPlayed = ""

    /// Hours as typed, with a comma or a point; nil when empty. Not a number: invalid.
    var hours: Double? {
        Double(hoursPlayed.trimmingCharacters(in: .whitespaces).replacingOccurrences(of: ",", with: "."))
    }

    var isValid: Bool {
        hoursPlayed.trimmingCharacters(in: .whitespaces).isEmpty || (hours.map { $0 >= 0 } ?? false)
    }

    /// "Watched on" for completed or dropped titles, "started on" for ones in progress.
    func entry(for titleId: UUID, calendar: Calendar = .current) -> EntryCreate {
        let day = CalendarDate(date, calendar: calendar)
        let review = review.trimmingCharacters(in: .whitespacesAndNewlines)
        return EntryCreate(
            titleId: titleId,
            status: status.api,
            startedOn: status == .inProgress ? day : nil,
            finishedOn: status == .inProgress ? nil : day,
            rating: rating,
            review: review.isEmpty ? nil : review,
            platform: platform,
            hoursPlayed: hours
        )
    }
}
