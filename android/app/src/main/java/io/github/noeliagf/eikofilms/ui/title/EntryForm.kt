package io.github.noeliagf.eikofilms.ui.title

import io.github.noeliagf.eikofilms.api.models.EntryStatus
import java.time.LocalDate

enum class FormStatus(val api: EntryStatus, val label: String, val gameLabel: String) {
    COMPLETED(EntryStatus.COMPLETED, "Watched", "Finished"),
    IN_PROGRESS(EntryStatus.IN_PROGRESS, "Watching", "Playing"),
    DROPPED(EntryStatus.DROPPED, "Dropped", "Dropped"),
}

/** What the user fills in when logging a title. Dates use the phone's own time zone. */
data class EntryForm(
    val status: FormStatus = FormStatus.COMPLETED,
    val date: LocalDate = LocalDate.now(),
    val rating: Int? = null,
    val review: String = "",
    val platform: String? = null,
    val hoursPlayed: String = "",
) {
    // "Watched on" for completed or dropped titles, "started on" for ones in progress.
    val startedOn: LocalDate? get() = date.takeIf { status == FormStatus.IN_PROGRESS }
    val finishedOn: LocalDate? get() = date.takeIf { status != FormStatus.IN_PROGRESS }

    val isValid: Boolean
        get() = hoursPlayed.isBlank() || hoursPlayed.replace(',', '.').toDoubleOrNull()?.let { it >= 0 } == true
}
