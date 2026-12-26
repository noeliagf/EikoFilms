import XCTest

/// The app end to end against its built-in demo backend (`-ui-testing`): no server needed,
/// and every run starts logged out with the same data.
@MainActor
final class EikoFilmsUITests: XCTestCase {
    private var app: XCUIApplication!

    override func setUp() async throws {
        continueAfterFailure = false
        app = XCUIApplication()
        app.launchArguments = ["-ui-testing"]
        app.launch()
    }

    private func logIn(password: String = "demo-password") {
        let email = app.textFields["Email"]
        XCTAssertTrue(email.waitForExistence(timeout: 10))
        type("demo@eikofilms.dev", into: email)
        type(password, into: app.secureTextFields["Password"])
        app.buttons["Log in"].tap()
        dismissSavePasswordPrompt()
    }

    /// Taps the field until it has keyboard focus (on a busy machine the first tap can land
    /// before the field is ready), then types.
    private func type(_ text: String, into field: XCUIElement) {
        let focused = NSPredicate(format: "hasKeyboardFocus == true")
        for _ in 0..<3 {
            field.tap()
            if XCTWaiter.wait(for: [XCTNSPredicateExpectation(predicate: focused, object: field)], timeout: 3) == .completed { break }
        }
        field.typeText(text)
    }

    /// iOS offers to save the password after a login; the prompt takes all touches until closed.
    private func dismissSavePasswordPrompt() {
        let springboard = XCUIApplication(bundleIdentifier: "com.apple.springboard")
        for owner in [springboard, app!] {
            let notNow = owner.buttons["Not Now"]
            if notNow.waitForExistence(timeout: 3) {
                // A tap while the prompt is still sliding in can be lost: try again.
                for _ in 0..<3 where notNow.exists {
                    notNow.tap()
                    _ = notNow.waitForNonExistence(timeout: 3)
                }
                XCTAssertFalse(notNow.exists, "The save-password prompt closed")
                return
            }
        }
    }

    /// Scrolls down until the element can be tapped (XCUITest won't scroll a vertical list to a
    /// card inside a horizontal carousel on its own), then taps it.
    private func scrollToAndTap(_ element: XCUIElement) {
        // isHittable is no help here: SwiftUI lays a clear toolbar layer over the whole screen.
        let visibleBottom = app.tabBars.firstMatch.frame.minY
        for _ in 0..<5 where element.frame.maxY > visibleBottom { app.swipeUp() }
        XCTAssertLessThanOrEqual(element.frame.maxY, visibleBottom, "\(element) is on screen")
        element.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.3)).tap()
    }

    /// Opens a tab and waits for `shows`. Right after login the tab bar can still be settling
    /// and drop a tap, so it tries once more.
    private func open(tab: String, shows: XCUIElement) {
        let button = app.tabBars.buttons[tab]
        XCTAssertTrue(button.waitForExistence(timeout: 10))
        for _ in 0..<2 {
            button.coordinate(withNormalizedOffset: CGVector(dx: 0.5, dy: 0.5)).tap()
            if shows.waitForExistence(timeout: 5) { return }
        }
        XCTFail("The \(tab) tab didn't open")
    }

    func testLogATitleFromHomeAndFindItInTheDiary() {
        logIn()
        let arrival = app.buttons.containing(NSPredicate(format: "label CONTAINS 'Arrival'")).firstMatch
        XCTAssertTrue(arrival.waitForExistence(timeout: 10), "Home shows the popular movies")
        scrollToAndTap(arrival)

        let logIt = app.buttons["logIt"]
        XCTAssertTrue(logIt.waitForExistence(timeout: 10))
        logIt.tap()
        let save = app.buttons["saveEntry"]
        XCTAssertTrue(save.waitForExistence(timeout: 10))
        save.tap()
        XCTAssertTrue(app.staticTexts["Saved to your diary"].waitForExistence(timeout: 10))

        open(tab: "Diary", shows: app.navigationBars["My diary"])
        XCTAssertTrue(app.staticTexts["Arrival"].waitForExistence(timeout: 10), "The new entry is in the diary")
        XCTAssertTrue(app.staticTexts["Hades"].exists, "Alongside what was there")
    }

    func testAGenreOpensMoreOfIt() {
        logIn()
        let arrival = app.buttons.containing(NSPredicate(format: "label CONTAINS 'Arrival'")).firstMatch
        XCTAssertTrue(arrival.waitForExistence(timeout: 10))
        scrollToAndTap(arrival)

        let sciFi = app.buttons["Science Fiction"]
        XCTAssertTrue(sciFi.waitForExistence(timeout: 10), "The title page lists its genres")
        scrollToAndTap(sciFi)
        XCTAssertTrue(app.navigationBars["Science Fiction"].waitForExistence(timeout: 10))

        let dune = app.buttons.containing(NSPredicate(format: "label CONTAINS 'Dune: Part Two'")).firstMatch
        XCTAssertTrue(dune.waitForExistence(timeout: 10), "Other movies of the genre are listed")
        dune.tap()
        XCTAssertTrue(app.buttons["logIt"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.staticTexts["Dune: Part Two"].exists, "Its page opens")
    }

    func testAWrongPasswordSaysSo() {
        logIn(password: "wrong-password")
        XCTAssertTrue(app.staticTexts["loginError"].waitForExistence(timeout: 10))
        XCTAssertTrue(app.textFields["Email"].exists, "Still on the login screen")
    }

    func testAskTheAssistant() {
        logIn()
        let starter = app.buttons["What should I watch tonight?"]
        open(tab: "Assistant", shows: starter)
        starter.tap()
        let answer = app.staticTexts.containing(NSPredicate(format: "label CONTAINS 'Arrival'")).firstMatch
        XCTAssertTrue(answer.waitForExistence(timeout: 20), "The reply recommends a title")
    }
}
