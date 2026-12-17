import AppKit

// A continuous waveform cut from the same warm shades used by the player.
let assets = URL(fileURLWithPath: "App/Assets.xcassets", isDirectory: true)
let folder = assets.appendingPathComponent("AppIcon.appiconset")
try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
let meta = ["version": 1, "author": "xcode"] as [String : Any]
try JSONSerialization.data(withJSONObject: ["info": meta], options: [.prettyPrinted, .sortedKeys]).write(to: assets.appendingPathComponent("Contents.json"))
var records = [[String:String]]()
func draw(_ dim: Int, mac: Bool, destination: URL? = nil) throws -> String {
    let name = (mac ? "Mac" : "iOS") + String(dim) + ".png"
    let space = CGColorSpace(name: CGColorSpace.sRGB)!
    let context = CGContext(data: nil, width: dim, height: dim, bitsPerComponent: 8, bytesPerRow: 0, space: space, bitmapInfo: mac ? CGImageAlphaInfo.premultipliedLast.rawValue : CGImageAlphaInfo.noneSkipLast.rawValue)!
    let scale = CGFloat(dim)/1024
    context.scaleBy(x: scale, y: scale)
    if mac {
        context.translateBy(x: 86, y: 86)
        context.scaleBy(x: 0.832, y: 0.832)
        context.addPath(CGPath(roundedRect: CGRect(x: 0, y: 0, width: 1024, height: 1024), cornerWidth: 215, cornerHeight: 215, transform: nil))
        context.clip()
    }
    let colors = [CGColor(red: 1, green: 0.57, blue: 0.19, alpha: 1), CGColor(red: 0.84, green: 0.24, blue: 0.06, alpha: 1)]
    let gradient = CGGradient(colorsSpace: space, colors: colors as CFArray, locations: [0,1])!
    context.drawLinearGradient(gradient, start: CGPoint(x: 256, y: 1024), end: CGPoint(x: 768, y: 0), options: [.drawsBeforeStartLocation,.drawsAfterEndLocation])
    context.setLineCap(.round)
    context.setLineWidth(79)
    for (n, v) in [66, 226, 442, 235, 386, 178, 48].enumerated() {
        let x = CGFloat(512 + (n-3)*105)
        let center: CGFloat = n == 2 ? 550 : (n == 4 ? 458 : 512)
        context.setStrokeColor(CGColor(red: 1.0, green: 0.948, blue: 0.82, alpha: 1))
        context.move(to: CGPoint(x: x, y: center-CGFloat(v)/2))
        context.addLine(to: CGPoint(x: x, y: center+CGFloat(v)/2))
        context.strokePath()
    }
    let png = NSBitmapImageRep(cgImage: context.makeImage()!).representation(using: .png, properties: [:])!
    try png.write(to: destination ?? folder.appendingPathComponent(name))
    return name
}
records.append(["filename": try draw(1024, mac: false), "idiom": "universal", "platform": "ios", "size": "1024x1024"])
for n in [16, 32, 128, 256, 512] {
    for scale in [1,2] {
        let file = try draw(n*scale, mac: true)
        records.append(["filename": file, "idiom": "mac", "size": "\(n)x\(n)", "scale": "\(scale)x"])
    }
}
try JSONSerialization.data(withJSONObject: ["images": records, "info": meta], options: [.prettyPrinted,.sortedKeys]).write(to: folder.appendingPathComponent("Contents.json"))

let icons = URL(fileURLWithPath: "App/iOSIcons", isDirectory: true)
try FileManager.default.createDirectory(at: icons, withIntermediateDirectories: true)
for (name, pixels) in [("Caramel60@2x", 120), ("Caramel60@3x", 180), ("Caramel76@2x", 152), ("Caramel83@2x", 167)] {
    _ = try draw(pixels, mac: false, destination: icons.appendingPathComponent(name + ".png"))
}
