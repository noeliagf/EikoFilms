package io.github.noeliagf.eikofilms.ui.title

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CalendarMonth
import androidx.compose.material3.Button
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Slider
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import io.github.noeliagf.eikofilms.api.models.TitleRead
import io.github.noeliagf.eikofilms.api.models.TitleType
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import kotlin.math.roundToInt

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun LogEntrySheet(title: TitleRead, onDismiss: () -> Unit, onSave: (EntryForm) -> Unit) {
    val isGame = title.type == TitleType.GAME
    var form by remember { mutableStateOf(EntryForm(platform = title.platforms.singleOrNull())) }
    var showDatePicker by remember { mutableStateOf(false) }

    ModalBottomSheet(onDismissRequest = onDismiss, sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)) {
        Column(
            Modifier.padding(horizontal = 24.dp).verticalScroll(rememberScrollState()).navigationBarsPadding(),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Text("Log ${title.title}", style = MaterialTheme.typography.titleLarge)

            SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                FormStatus.entries.forEachIndexed { index, status ->
                    SegmentedButton(
                        selected = form.status == status,
                        onClick = { form = form.copy(status = status) },
                        shape = SegmentedButtonDefaults.itemShape(index, FormStatus.entries.size),
                    ) { Text(if (isGame) status.gameLabel else status.label) }
                }
            }

            OutlinedButton(onClick = { showDatePicker = true }, modifier = Modifier.fillMaxWidth()) {
                Icon(Icons.Default.CalendarMonth, null)
                Spacer(Modifier.padding(4.dp))
                val prefix = if (form.status == FormStatus.IN_PROGRESS) "Started" else "On"
                Text("$prefix ${form.date.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM))}")
            }

            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Rating", style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
                    Text(form.rating?.let { "$it / 10" } ?: "No rating", color = MaterialTheme.colorScheme.primary)
                }
                // 0 on the slider means "no rating"; the API accepts 1 to 10.
                Slider(
                    value = (form.rating ?: 0).toFloat(),
                    onValueChange = { v -> form = form.copy(rating = v.roundToInt().takeIf { it > 0 }) },
                    valueRange = 0f..10f,
                    steps = 9,
                )
            }

            if (isGame) {
                if (title.platforms.isNotEmpty()) {
                    Text("Platform", style = MaterialTheme.typography.titleSmall)
                    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        title.platforms.forEach { platform ->
                            FilterChip(
                                selected = form.platform == platform,
                                onClick = { form = form.copy(platform = platform.takeIf { form.platform != it }) },
                                label = { Text(platform) },
                            )
                        }
                    }
                }
                OutlinedTextField(
                    value = form.hoursPlayed,
                    onValueChange = { form = form.copy(hoursPlayed = it) },
                    label = { Text("Hours played") },
                    isError = !form.isValid,
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    modifier = Modifier.fillMaxWidth(),
                )
            }

            OutlinedTextField(
                value = form.review,
                onValueChange = { form = form.copy(review = it) },
                label = { Text("Review (optional)") },
                minLines = 3,
                modifier = Modifier.fillMaxWidth(),
            )

            Button(
                onClick = { onSave(form) },
                enabled = form.isValid,
                modifier = Modifier.fillMaxWidth().height(48.dp),
            ) { Text("Save to diary") }
            Spacer(Modifier.height(8.dp))
        }
    }

    if (showDatePicker) {
        // The date picker works in UTC milliseconds; convert at the edges.
        val pickerState = rememberDatePickerState(
            initialSelectedDateMillis = form.date.atStartOfDay().toInstant(ZoneOffset.UTC).toEpochMilli(),
        )
        DatePickerDialog(
            onDismissRequest = { showDatePicker = false },
            confirmButton = {
                TextButton(onClick = {
                    pickerState.selectedDateMillis?.let { millis ->
                        form = form.copy(date = Instant.ofEpochMilli(millis).atZone(ZoneOffset.UTC).toLocalDate())
                    }
                    showDatePicker = false
                }) { Text("OK") }
            },
            dismissButton = { TextButton(onClick = { showDatePicker = false }) { Text("Cancel") } },
        ) { DatePicker(pickerState) }
    }
}

internal fun LocalDate.pretty(): String = format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM))
