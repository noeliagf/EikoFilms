// The app icon: a film strip in marquee amber over deep plum (the app's palette).
import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

let n = 1024
let space = CGColorSpace(name: CGColorSpace.sRGB)!
let ctx = CGContext(data: nil, width: n, height: n, bitsPerComponent: 8, bytesPerRow: 0, space: space,
                    bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
let plum = CGColor(srgbRed: 0x12/255, green: 0x10/255, blue: 0x16/255, alpha: 1)
let amber = CGColor(srgbRed: 1, green: 0.71, blue: 0.28, alpha: 1)
ctx.setFillColor(plum); ctx.fill(CGRect(x: 0, y: 0, width: n, height: n))
// Glow
let glow = CGGradient(colorsSpace: space, colors: [CGColor(srgbRed: 1, green: 0.71, blue: 0.28, alpha: 0.28),
                                                   CGColor(srgbRed: 1, green: 0.71, blue: 0.28, alpha: 0)] as CFArray, locations: [0, 1])!
ctx.drawRadialGradient(glow, startCenter: CGPoint(x: 512, y: 512), startRadius: 0,
                       endCenter: CGPoint(x: 512, y: 512), endRadius: 480, options: [])
// Strip, tilted a little
ctx.translateBy(x: 512, y: 512); ctx.rotate(by: -0.18)
let strip = CGRect(x: -300, y: -220, width: 600, height: 440)
ctx.setFillColor(amber)
ctx.addPath(CGPath(roundedRect: strip, cornerWidth: 56, cornerHeight: 56, transform: nil)); ctx.fillPath()
ctx.setFillColor(plum)
for i in 0..<6 {  // sprocket holes, top and bottom
    let x = -255 + Double(i) * 92
    for y in [-195.0, 157.0] {
        ctx.addPath(CGPath(roundedRect: CGRect(x: x, y: y, width: 54, height: 38), cornerWidth: 10, cornerHeight: 10, transform: nil))
    }
}
ctx.fillPath()
for x in [-262.0, 12.0] {  // two frames
    ctx.addPath(CGPath(roundedRect: CGRect(x: x, y: -128, width: 250, height: 256), cornerWidth: 22, cornerHeight: 22, transform: nil))
}
ctx.fillPath()
// A play triangle in the first frame, a star in the second: watch and rate.
ctx.setFillColor(amber)
ctx.move(to: CGPoint(x: -175, y: -62)); ctx.addLine(to: CGPoint(x: -175, y: 62)); ctx.addLine(to: CGPoint(x: -70, y: 0)); ctx.closePath()
ctx.fillPath()
let c = CGPoint(x: 137, y: 0)
for k in 0..<10 {
    let r = k % 2 == 0 ? 82.0 : 34.0
    let a = Double.pi / 2 + Double(k) * Double.pi / 5
    let p = CGPoint(x: c.x + r * cos(a), y: c.y + r * sin(a))
    k == 0 ? ctx.move(to: p) : ctx.addLine(to: p)
}
ctx.closePath(); ctx.fillPath()
let url = URL(fileURLWithPath: CommandLine.arguments[1]) as CFURL
let dest = CGImageDestinationCreateWithURL(url, UTType.png.identifier as CFString, 1, nil)!
CGImageDestinationAddImage(dest, ctx.makeImage()!, nil); CGImageDestinationFinalize(dest)
