import SwiftUI

enum ChatTurn: Identifiable, Equatable {
    case user(id: UUID = UUID(), text: String)
    /// `lookedAt`: what it looked up to answer ("your diary", "the catalog"), shown under the reply.
    case assistant(id: UUID = UUID(), reply: String, recommendations: [Recommendation], lookedAt: [String])

    var id: UUID {
        switch self {
        case .user(let id, _), .assistant(let id, _, _, _): id
        }
    }
}

@MainActor @Observable
final class AssistantViewModel {
    /// Ideas shown on an empty chat.
    static let starters = [
        "What should I watch tonight?",
        "Recommend a game like the ones I loved",
        "What have I rated highest this year?",
        "¿Qué tengo pendiente en mi watchlist?",
    ]
    // The API's limits (ChatRequest): at most 30 messages of at most 4000 characters each.
    static let maxMessageLength = 4000
    static let maxHistory = 30

    private static let toolLabels = [
        "get_my_diary": "your diary",
        "get_my_stats": "your stats",
        "get_my_watchlist": "your watchlist",
        "search_catalog": "the catalog",
        "get_title": "title details",
    ]

    private(set) var turns: [ChatTurn] = []
    var input = "" {
        didSet { if input.count > Self.maxMessageLength { input = String(input.prefix(Self.maxMessageLength)) } }
    }
    private(set) var isSending = false
    private(set) var error: String?

    private let assistant: any AssistantService

    init(assistant: any AssistantService) {
        self.assistant = assistant
    }

    func sendStarter(_ text: String) async {
        input = text
        await send()
    }

    /// The conversation lives here, not on the server: every request sends it again (the API is
    /// stateless), trimmed to the API's limits.
    func send() async {
        let text = input.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !text.isEmpty, !isSending else { return }
        turns.append(.user(text: text))
        input = ""
        isSending = true
        error = nil
        defer { isSending = false }
        do {
            let response = try await assistant.chat(Self.history(turns))
            var lookedAt: [String] = []
            for call in response.toolCalls {
                let label = Self.toolLabels[call.name] ?? call.name
                if !lookedAt.contains(label) { lookedAt.append(label) }
            }
            turns.append(.assistant(reply: response.reply, recommendations: response.recommendations, lookedAt: lookedAt))
        } catch {
            // Take the message back out and return it to the box, so "send" retries it.
            turns.removeLast()
            input = text
            self.error = error.userMessage
        }
    }

    func newChat() {
        guard !isSending else { return }
        turns = []
        input = ""
        error = nil
    }

    static func history(_ turns: [ChatTurn]) -> [ChatMessage] {
        var messages = turns.compactMap { turn -> ChatMessage? in
            let message = switch turn {
            case .user(_, let text): ChatMessage(role: .user, content: text)
            // A long reply would otherwise make the next request fail validation.
            case .assistant(_, let reply, _, _): ChatMessage(role: .assistant, content: String(reply.prefix(maxMessageLength)))
            }
            // The API rejects empty messages.
            return message.content.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty ? nil : message
        }
        messages = Array(messages.suffix(maxHistory))
        // Cut to the limit, the oldest message can be a reply: start with the user's question.
        while messages.first?.role == .assistant { messages.removeFirst() }
        return messages
    }
}

struct AssistantView: View {
    @State var model: AssistantViewModel

    var body: some View {
        VStack(spacing: 0) {
            if model.turns.isEmpty && !model.isSending {
                starters
            } else {
                conversation
            }
            if let error = model.error {
                Text(error).font(.callout).foregroundStyle(.red)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.horizontal).padding(.top, 4)
                    .accessibilityIdentifier("chatError")
            }
            inputBar
        }
        .background(Theme.background)
        .navigationTitle("Assistant")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            if !model.turns.isEmpty {
                Button { model.newChat() } label: { Image(systemName: "square.and.pencil") }
                    .disabled(model.isSending)
                    .accessibilityLabel("New chat")
            }
        }
    }

    private var starters: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 12) {
                Image(systemName: "sparkles").font(.largeTitle).foregroundStyle(.tint)
                Text("Ask me anything about what you watch and play").font(.title2.bold())
                Text("I can read your diary, stats and watchlist, and recommend titles from the catalog.")
                    .foregroundStyle(.secondary)
                FlowLayout(spacing: 8) {
                    ForEach(AssistantViewModel.starters, id: \.self) { text in
                        Chip(text) { Task { await model.sendStarter(text) } }
                    }
                }
                .padding(.top, 4)
            }
            .padding(24)
        }
        .defaultScrollAnchor(.center)
        .frame(maxHeight: .infinity)
    }

    private var conversation: some View {
        ScrollView {
            LazyVStack(alignment: .leading, spacing: 12) {
                ForEach(model.turns) { turn in
                    switch turn {
                    case .user(_, let text):
                        UserBubble(text: text)
                    case .assistant(_, let reply, let recommendations, let lookedAt):
                        AssistantAnswer(reply: reply, recommendations: recommendations, lookedAt: lookedAt)
                    }
                }
                if model.isSending {
                    HStack(spacing: 12) {
                        ProgressView()
                        Text("Thinking…").foregroundStyle(.secondary)
                    }
                    .padding(.horizontal, 24)
                    .id("thinking")
                }
            }
            .padding(.vertical, 8)
        }
        // Follow the conversation: keep the newest message in view.
        .defaultScrollAnchor(.bottom)
        .scrollDismissesKeyboard(.interactively)
    }

    private var inputBar: some View {
        HStack(alignment: .bottom, spacing: 8) {
            TextField("Ask about your diary or what's next", text: $model.input, axis: .vertical)
                .lineLimit(1...4)
                .padding(.horizontal, 16)
                .padding(.vertical, 10)
                .background(Theme.surface, in: RoundedRectangle(cornerRadius: 22))
                .overlay(RoundedRectangle(cornerRadius: 22).strokeBorder(Color.secondary.opacity(0.3)))
                .accessibilityIdentifier("chatInput")
            Button { Task { await model.send() } } label: {
                Image(systemName: "arrow.up.circle.fill").font(.system(size: 34))
            }
            .disabled(model.input.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty || model.isSending)
            .accessibilityLabel("Send")
        }
        .padding(.horizontal)
        .padding(.vertical, 10)
    }
}

private struct UserBubble: View {
    let text: String

    var body: some View {
        Text(text)
            .padding(.horizontal, 14)
            .padding(.vertical, 10)
            .background(Theme.accentContainer, in: UnevenRoundedRectangle(
                topLeadingRadius: 20, bottomLeadingRadius: 20, bottomTrailingRadius: 4, topTrailingRadius: 20))
            .frame(maxWidth: .infinity, alignment: .trailing)
            .padding(.leading, 64)
            .padding(.trailing)
    }
}

private struct AssistantAnswer: View {
    let reply: String
    let recommendations: [Recommendation]
    let lookedAt: [String]

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(withBold(reply))
                .padding(.horizontal, 14)
                .padding(.vertical, 10)
                .background(Theme.surfaceHigh, in: UnevenRoundedRectangle(
                    topLeadingRadius: 20, bottomLeadingRadius: 4, bottomTrailingRadius: 20, topTrailingRadius: 20))
                .padding(.leading)
                .padding(.trailing, 48)
            if !lookedAt.isEmpty {
                Text("Looked at " + lookedAt.joined(separator: ", "))
                    .font(.caption2)
                    .foregroundStyle(.tertiary)
                    .padding(.leading, 28)
            }
            ForEach(recommendations, id: \.title.id) { rec in
                NavigationLink(value: TitleRoute(id: rec.title.id)) {
                    TitleRow(title: rec.title.summary, supporting: rec.reason)
                }
                .buttonStyle(.plain)
                .padding(.horizontal)
                .padding(.vertical, 4)
            }
        }
    }
}

/// Replies may use **bold**; that's the only markdown worth rendering in a chat bubble.
func withBold(_ text: String) -> AttributedString {
    let parts = text.components(separatedBy: "**")
    // An odd count of ** means a pair is unclosed: show it as typed.
    guard parts.count % 2 == 1 else { return AttributedString(text) }
    var result = AttributedString()
    for (index, part) in parts.enumerated() {
        var piece = AttributedString(part)
        if index % 2 == 1 { piece.inlinePresentationIntent = .stronglyEmphasized }
        result += piece
    }
    return result
}
