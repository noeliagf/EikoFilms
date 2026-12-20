import SwiftUI

struct LogEntrySheet: View {
    let title: TitleRead
    let onSave: (EntryForm) -> Void
    @State private var form: EntryForm
    @Environment(\.dismiss) private var dismiss

    init(title: TitleRead, onSave: @escaping (EntryForm) -> Void) {
        self.title = title
        self.onSave = onSave
        _form = State(initialValue: EntryForm(platform: title.platforms.count == 1 ? title.platforms[0] : nil))
    }

    private var isGame: Bool { title.type == .game }

    var body: some View {
        NavigationStack {
            Form {
                Picker("Status", selection: $form.status) {
                    ForEach(EntryForm.Status.allCases, id: \.self) { Text($0.label(isGame: isGame)) }
                }
                .pickerStyle(.segmented)
                .listRowBackground(Color.clear)
                .listRowInsets(EdgeInsets())

                Section {
                    DatePicker(form.status == .inProgress ? "Started" : "On", selection: $form.date,
                               in: ...Date(), displayedComponents: .date)
                    VStack(alignment: .leading) {
                        HStack {
                            Text("Rating")
                            Spacer()
                            Text(form.rating.map { "\($0) / 10" } ?? "No rating").foregroundStyle(.tint)
                        }
                        // 0 on the slider means "no rating"; the API accepts 1 to 10.
                        Slider(value: ratingBinding, in: 0...10, step: 1)
                            .accessibilityValue(form.rating.map { "\($0) out of 10" } ?? "No rating")
                            .accessibilityIdentifier("ratingSlider")
                    }
                }

                if isGame {
                    Section("Game") {
                        if !title.platforms.isEmpty {
                            FlowLayout(spacing: 8) {
                                ForEach(title.platforms, id: \.self) { platform in
                                    Chip(platform, isSelected: form.platform == platform) {
                                        form.platform = form.platform == platform ? nil : platform
                                    }
                                }
                            }
                            .padding(.vertical, 4)
                        }
                        TextField("Hours played", text: $form.hoursPlayed)
                            .keyboardType(.decimalPad)
                            .foregroundStyle(form.isValid ? Color.primary : .red)
                    }
                }

                Section("Review (optional)") {
                    TextField("What did you think?", text: $form.review, axis: .vertical)
                        .lineLimit(3...8)
                }
            }
            .navigationTitle("Log \(title.title)")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        onSave(form)
                        dismiss()
                    }
                    .disabled(!form.isValid)
                    .accessibilityIdentifier("saveEntry")
                }
            }
        }
    }

    private var ratingBinding: Binding<Double> {
        Binding(
            get: { Double(form.rating ?? 0) },
            set: { form.rating = $0 >= 1 ? Int($0.rounded()) : nil }
        )
    }
}
