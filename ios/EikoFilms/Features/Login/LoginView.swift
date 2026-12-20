import SwiftUI

@MainActor @Observable
final class LoginViewModel {
    var email = "" { didSet { error = nil } }
    var password = "" { didSet { error = nil } }
    var isRegister = false { didSet { error = nil } }
    private(set) var isLoading = false
    private(set) var error: String?

    private let auth: any AuthService

    init(auth: any AuthService) {
        self.auth = auth
    }

    /// Mirrors the backend's rules, so obvious mistakes are caught before a request.
    var canSubmit: Bool {
        !isLoading && email.contains("@") && password.count >= (isRegister ? 8 : 1)
    }

    /// On success the token is saved and the app swaps to the tabs: nothing else to do here.
    func submit() async {
        guard canSubmit else { return }
        isLoading = true
        defer { isLoading = false }
        do {
            let email = email.trimmingCharacters(in: .whitespaces)
            if isRegister {
                try await auth.register(email: email, password: password)
            } else {
                try await auth.login(email: email, password: password)
            }
        } catch {
            self.error = error.userMessage
        }
    }
}

struct LoginView: View {
    @State var model: LoginViewModel
    @FocusState private var focus: Field?

    private enum Field { case email, password }

    var body: some View {
        ScrollView {
            VStack(spacing: 12) {
                Image(systemName: "film").font(.system(size: 52)).foregroundStyle(.tint).padding(.bottom, 4)
                Text("EikoFilms").font(.largeTitle.bold())
                Text("Your diary of movies, series and games").foregroundStyle(.secondary)

                VStack(alignment: .leading, spacing: 12) {
                    TextField("Email", text: $model.email)
                        .textContentType(.username)
                        .keyboardType(.emailAddress)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .submitLabel(.next)
                        .focused($focus, equals: .email)
                        .onSubmit { focus = .password }
                        .fieldStyle()
                    SecureField("Password", text: $model.password)
                        .textContentType(model.isRegister ? .newPassword : .password)
                        .submitLabel(.go)
                        .focused($focus, equals: .password)
                        .onSubmit { Task { await model.submit() } }
                        .fieldStyle()
                    if model.isRegister {
                        Text("At least 8 characters").font(.caption).foregroundStyle(.secondary)
                    }
                    if let error = model.error {
                        Text(error).font(.callout).foregroundStyle(.red).accessibilityIdentifier("loginError")
                    }
                }
                .padding(.top, 24)

                Button {
                    Task { await model.submit() }
                } label: {
                    Group {
                        if model.isLoading {
                            ProgressView()
                        } else {
                            Text(model.isRegister ? "Create account" : "Log in")
                        }
                    }
                    .frame(maxWidth: .infinity, minHeight: 32)
                }
                .buttonStyle(.borderedProminent)
                .disabled(!model.canSubmit)
                .padding(.top, 12)

                Button(model.isRegister ? "I already have an account" : "New here? Create an account") {
                    model.isRegister.toggle()
                }
                .font(.callout)
            }
            .padding(24)
            .frame(maxWidth: 480)
            .frame(maxWidth: .infinity)
        }
        .scrollBounceBehavior(.basedOnSize)
        .defaultScrollAnchor(.center)
        .background(Theme.background)
    }
}

private extension View {
    func fieldStyle() -> some View {
        padding(14)
            .background(Theme.surface, in: RoundedRectangle(cornerRadius: 12))
            .overlay(RoundedRectangle(cornerRadius: 12).strokeBorder(Color.secondary.opacity(0.3)))
    }
}
