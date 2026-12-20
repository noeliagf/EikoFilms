import SwiftUI
import UIKit

/// "Cinema at night", as on Android: warm amber accents (marquee lights) over deep plum.
/// The accent itself is the AccentColor asset.
enum Theme {
    static let background = Color(light: 0xFFF8F4, dark: 0x121016)
    static let surface = Color(light: 0xF6ECE4, dark: 0x1C1921)
    static let surfaceHigh = Color(light: 0xF0E6DE, dark: 0x2A2630)
    static let accentContainer = Color(light: 0xFFDDB0, dark: 0x4A3300)
    /// Public ratings (TMDB, IGDB) in teal, so they never read as the user's own, in amber.
    static let publicRating = Color(light: 0x006B5E, dark: 0x6ED3C4)

    /// One fixed colour per type in charts (categorical slots 1-3, checked for colour blindness).
    static func color(for type: TitleType) -> Color {
        switch type {
        case .movie: Color(light: 0x257DE0, dark: 0x338CED)
        case .series: Color(light: 0xF47230, dark: 0xE76624)
        case .game: Color(light: 0x00B894, dark: 0x00A888)
        }
    }
}

extension Color {
    /// A colour that follows light and dark mode, from two 0xRRGGBB values.
    init(light: UInt32, dark: UInt32) {
        self.init(uiColor: UIColor { $0.userInterfaceStyle == .dark ? UIColor(rgb: dark) : UIColor(rgb: light) })
    }
}

private extension UIColor {
    convenience init(rgb: UInt32) {
        self.init(
            red: CGFloat((rgb >> 16) & 0xFF) / 255, green: CGFloat((rgb >> 8) & 0xFF) / 255,
            blue: CGFloat(rgb & 0xFF) / 255, alpha: 1
        )
    }
}
