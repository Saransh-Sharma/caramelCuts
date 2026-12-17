import Foundation
import CryptoKit
import CaramelKit

struct LabError: LocalizedError {
    let errorDescription: String?
    init(_ explanation: String) { errorDescription = explanation }
}

struct Model: Identifiable, Hashable, Sendable {
    struct Manifest: Decodable {
        let id: String, format_version: Int, sha256: [String: String]
        let vocoder: String
    }
    let id: String, directory: URL, size: Int, checksum: String, vocoder: String
    var fragile: Bool { id.hasPrefix("Nano-") || ["Lite-2", "Lite-3"].contains(id) }
    var experimental: Bool { fragile || id == "Balanced-4DPlus" }
    var sizeLabel: String { String(format: "%.1f MB", Double(size) / 1e6) }

    static let files = ["config.json", "tokenizer.json", "model.safetensors",
                        "voices.safetensors", "vocoder.safetensors", "LICENSE", "NOTICE"]

    static func checksumOf(_ url: URL) throws -> String {
        let f = try FileHandle(forReadingFrom: url)
        defer { try? f.close() }
        var digest = SHA256()
        while try autoreleasepool(invoking: {
            guard let part = try f.read(upToCount: 1 << 20), !part.isEmpty else { return false }
            digest.update(data: part)
            return true
        }) { try Task.checkCancellation() }
        return digest.finalize().map { String(format: "%02x", $0) }.joined()
    }

    static func inspect(_ folder: URL, verify: Bool) throws -> Model {
        let manifestURL = folder.appending(path: "manifest.json")
        var size = 0
        for name in files + ["manifest.json"] {
            let f = folder.appending(path: name)
            let resource = try f.resourceValues(forKeys: [.isSymbolicLinkKey, .isRegularFileKey, .fileSizeKey])
            guard resource.isSymbolicLink != true, resource.isRegularFile == true, let bytes = resource.fileSize,
                  bytes > 0, name != "manifest.json" || bytes < 8_000_000 else {
                throw LabError("Invalid package file \(name).")
            }
            size += bytes
        }
        let info = try JSONDecoder().decode(Manifest.self, from: Data(contentsOf: manifestURL))
        guard info.format_version == 1, info.id.range(of: "^[a-zA-Z0-9][a-zA-Z0-9._-]{0,80}$", options: .regularExpression) != nil,
              files.allSatisfy({ info.sha256[$0]?.count == 64 }) else {
            throw LabError("Choose a Caramel Cuts or Original folder with a complete version 1 manifest.json.")
        }
        if verify {
            for name in files {
                guard try checksumOf(folder.appending(path: name)) == info.sha256[name] else {
                    throw LabError("Checksum mismatch for \(name). Import a fresh copy of the model.")
                }
            }
        }
        return Model(id: info.id, directory: folder, size: size,
                     checksum: try checksumOf(manifestURL), vocoder: info.vocoder)
    }

    static func install(_ source: URL) throws -> Model {
        let access = source.startAccessingSecurityScopedResource()
        defer { if access { source.stopAccessingSecurityScopedResource() } }
        let info = try inspect(source, verify: false)
        let final = Library.models.appending(path: info.id, directoryHint: .isDirectory)
        let staging = Library.models.appending(path: ".import-\(UUID().uuidString)")
        let fm = FileManager.default
        if fm.fileExists(atPath: final.path) {
            throw LabError("\(info.id) is installed. Remove it first to replace it.")
        }
        try fm.createDirectory(at: staging, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: staging) }
        for name in files + ["manifest.json"] {
            try Task.checkCancellation()
            try fm.copyItem(at: source.appending(path: name), to: staging.appending(path: name))
        }
        let checked = try inspect(staging, verify: true)
        guard checked.id == info.id && checked.checksum == info.checksum else {
            throw LabError("The package changed during import.")
        }
        try fm.moveItem(at: staging, to: final)
        return try inspect(final, verify: false)
    }
}

enum Library {
    static let home: URL = {
        #if os(macOS)
        if let path = ProcessInfo.processInfo.environment["CARAMEL_LAB_HOME"] {
            return URL(fileURLWithPath: path, isDirectory: true)
        }
        return URL.applicationSupportDirectory.appending(path: "CaramelLab")
        #else
        return URL.documentsDirectory
        #endif
    }()
    static let models = home.appending(path: "Models")
    static let reports = home.appending(path: "Benchmarks")
    static let audio = home.appending(path: "Audio")
    static let votes = home.appending(path: "Votes")
    static let incoming = home.appending(path: "Incoming")

    static func prepare() throws {
        for folder in [models, reports, audio, votes, incoming] {
            try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        }
        #if os(iOS)
        for var folder in [models, incoming] {
            var flags = URLResourceValues()
            flags.isExcludedFromBackup = true
            try folder.setResourceValues(flags)
        }
        #endif
    }

    static func directories(in folder: URL) -> [URL] {
        (try? FileManager.default.contentsOfDirectory(at: folder,
            includingPropertiesForKeys: [.isDirectoryKey], options: [.skipsHiddenFiles])) ?? []
    }

    static func installed() -> [Model] {
        directories(in: models).compactMap { try? Model.inspect($0, verify: false) }
            .filter { $0.id == $0.directory.lastPathComponent }
            .sorted { $0.size < $1.size }
    }

    static func save<T: Encodable>(_ value: T, to location: URL) throws {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        encoder.keyEncodingStrategy = .convertToSnakeCase
        try encoder.encode(value).write(to: location, options: .atomic)
    }

    static func decode<T: Decodable>(_ type: T.Type, at url: URL) throws -> T {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        return try decoder.decode(type, from: Data(contentsOf: url))
    }
}

/// Names are persisted in benchmark records. A speed experiment is never
/// silently substituted for the matched reference schedule.
enum FlowSchedule: String, Codable, CaseIterable, Identifiable, Sendable {
    case reference, fast, sprint
    var id: String { rawValue }
    var title: String {
        switch self {
        case .reference: "Reference · 7 / 16"
        case .fast: "Fast · 5 / 10"
        case .sprint: "Sprint · 4 / 8"
        }
    }
    func steps(_ mode: String) -> Int {
        switch self {
        case .reference: mode == "live" ? 7 : 16
        case .fast: mode == "live" ? 5 : 10
        case .sprint: mode == "live" ? 4 : 8
        }
    }
}

enum PlaybackPolicy: String, CaseIterable, Identifiable {
    case buffered, adaptive, raw
    var id: String { rawValue }
    var title: String {
        switch self {
        case .buffered: "Smooth"
        case .adaptive: "Adaptive"
        case .raw: "Immediate"
        }
    }
    var details: String {
        switch self {
        case .buffered: "Finish the recording before playback. Safest for longer passages."
        case .adaptive: "Estimate a starting buffer from the generation speed. Slow takes may need the full recording."
        case .raw: "Play the first chunk immediately. You may hear gaps if generation falls behind."
        }
    }
}

struct Trial: Codable, Sendable {
    let id: String, text: String, mode: String, tone: String, category: String
    var stepsOverride: Int?
    var earlyOverride: Bool?
    var early: Bool { earlyOverride ?? true }
    var steps: Int { stepsOverride ?? FlowSchedule.reference.steps(mode) }

    func applying(_ schedule: FlowSchedule) -> Trial {
        var copy = self
        copy.stepsOverride = schedule.steps(mode)
        return copy
    }

    static func corpus() throws -> [Trial] {
        guard let url = Bundle.main.url(forResource: "evaluation", withExtension: "jsonl") else {
            throw LabError("Missing evaluation.jsonl in the app bundle.")
        }
        let rows = try String(contentsOf: url, encoding: .utf8).split(whereSeparator: \.isNewline)
            .map { try JSONDecoder().decode(Trial.self, from: Data($0.utf8)) }
        var selected: [Trial] = []
        // Round-robin categories in corpus order, with a stable tie break.
        for mode in ["live", "narration"] {
            let pool = rows.filter { $0.mode == mode }
            guard pool.count >= 12 else { throw LabError("Expected twelve or more \(mode) prompts.") }
            let groups = Dictionary(grouping: pool, by: \.category)
            var ordered: [Trial] = []
            for i in 0..<pool.count where ordered.count < 12 {
                for key in groups.keys.sorted() {
                    if let group = groups[key], i < group.count { ordered.append(group[i]) }
                }
            }
            selected.append(contentsOf: ordered.prefix(12))
        }
        return selected
    }
}

func millis(_ start: UInt64, _ end: UInt64 = labClock()) -> Double {
    Double(end > start ? end - start : 0) / 1e6
}

func thermalState() -> String {
    switch ProcessInfo.processInfo.thermalState {
    case .nominal: return "nominal"
    case .fair: return "fair"
    case .serious: return "serious"
    case .critical: return "critical"
    @unknown default: return "unknown"
    }
}

func hardware() -> String {
    var n = 0
    #if os(macOS)
    let key = "hw.model"
    #else
    let key = "hw.machine"
    #endif
    sysctlbyname(key, nil, &n, nil, 0)
    var bytes = [CChar](repeating: 0, count: max(n, 1))
    sysctlbyname(key, &bytes, &n, nil, 0)
    return String(cString: bytes)
}

func loadEngine(_ model: Model) async throws -> CaramelEngine {
    #if os(iOS)
    let headroom = labHeadroom()
    if headroom > 0 && headroom < UInt64(model.size) + 256 * 1_048_576 {
        throw LabError("Memory pressure is too high for \(model.id). Close other applications or choose a smaller model.")
    }
    #endif
    return try await Task.detached(priority: .userInitiated) {
        try CaramelEngine(modelDirectory: model.directory)
    }.value
}
