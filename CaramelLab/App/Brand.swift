import SwiftUI
import CoreText

/// Public labels are presentation data. Use the stored manifest ID for all I/O.
struct BrandEdition: Identifiable, Hashable, Decodable {
    let id: String
    let shortName: String
    let displayName: String
    let family: String
    let packageBytes: Int
    let evidence: String
    let sha256: String
    enum CodingKeys: String, CodingKey {
        case id, family, evidence, sha256
        case shortName = "short", displayName = "name", packageBytes = "bytes"
    }
}

enum BrandCatalog {
    private struct Index: Decodable { let version: Int, models: [BrandEdition] }
    static let editions: [BrandEdition] = {
        guard let url = Bundle.main.url(forResource: "catalog", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let index = try? JSONDecoder().decode(Index.self, from: data), index.version == 1,
              Set(index.models.map(\.id)).count == index.models.count else { return [] }
        return index.models
    }()
    static func resolve(_ id: String, hash: String?) -> BrandEdition? {
        guard let hash else { return nil }
        return editions.first { $0.id == id && $0.sha256 == hash }
    }
    static func label(_ id: String, hash: String? = nil) -> String {
        resolve(id, hash: hash)?.shortName ?? id
    }
}

extension Model {
    var edition: BrandEdition? {
        guard let item = BrandCatalog.resolve(id, hash: checksum), item.packageBytes == size else { return nil }
        return item
    }
    var recognized: Bool { edition != nil }
    var shortName: String { edition?.shortName ?? id }
    var displayName: String { edition?.displayName ?? id }
    var family: String { edition?.family ?? "Other" }
    var evidence: String { edition?.evidence ?? "Unverified" }
}

enum BB {
    static let paper = Color("BBPaper")
    static let ink = Color("BBInk")
    static let surface = Color("BBSurface")
    static let panel = Color("BBPanel")
    static let accent = Color("BBAccent")
    static let action = Color("BBAction")
    static let onAction = Color("BBOnAction")
    static let highlight = Color("BBHighlight")
    static let player = Color("BBPlayer")
    static let playerText = Color("BBPlayerText")
    static let muted = Color("BBMuted")
    static let line = Color("BBLine")
    static let warning = Color("BBWarning")
    static let danger = Color("BBDanger")

    private static let registered: Set<String> = {
        var names = Set<String>()
        for file in ["Geist-variable", "GeistMono-variable", "InstrumentSerif-Regular", "InstrumentSerif-Italic"] {
            guard let url = Bundle.main.url(forResource: file, withExtension: "ttf", subdirectory: "Fonts"),
                  let descriptors = CTFontManagerCreateFontDescriptorsFromURL(url as CFURL) as? [CTFontDescriptor] else { continue }
            CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil)
            for descriptor in descriptors {
                let font = CTFontCreateWithFontDescriptor(descriptor, 14, nil)
                names.insert(CTFontCopyPostScriptName(font) as String)
            }
        }
        return names
    }()
    static func display(_ size: CGFloat, italic: Bool = false) -> Font {
        let name = italic ? "InstrumentSerif-Italic" : "InstrumentSerif-Regular"
        if registered.contains(name) { return .custom(name, size: size, relativeTo: .largeTitle) }
        let text = Font.system(.largeTitle, design: .serif)
        return italic ? text.italic() : text
    }
    static func body(_ size: CGFloat = 16, weight: Font.Weight = .regular) -> Font {
        let font: Font = registered.contains("Geist-Regular") ? .custom("Geist-Regular", size: size, relativeTo: .body) : .body
        return font.weight(weight)
    }
    static func mono(_ size: CGFloat = 12) -> Font {
        let font: Font = registered.contains("GeistMono-Regular") ? .custom("GeistMono-Regular", size: size, relativeTo: .caption) : .system(.caption, design: .monospaced)
        return font.monospacedDigit()
    }
}

struct BrandMark: View {
    var width: CGFloat = 40
    var lockup = false
    var bench = false
    var body: some View {
        Image(bench ? "BBBench" : lockup ? "BBLockup" : "BBSymbol")
            .resizable().renderingMode(.original).scaledToFit()
            .frame(width: width, height: width * (bench ? 1 : lockup ? 0.19 : 0.61))
            .clipShape(RoundedRectangle(cornerRadius: bench ? width * 0.23 : 0))
            .accessibilityLabel(bench ? "The Listening Bench" : "Bits and Breath")
    }
}
