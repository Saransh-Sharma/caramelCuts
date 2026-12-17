import Foundation
import CaramelKit

enum Suite: String, Codable, CaseIterable, Identifiable {
    case cold, quick, full, soak, profile
    var id: String { rawValue }
    var title: String {
        switch self {
        case .profile: "Stage profile"
        case .cold: "Fresh load"
        case .quick: "Quick check"
        case .full: "Full suite"
        case .soak: "10-minute run"
        }
    }
    var details: String {
        switch self {
        case .profile: "Time the flow decoder, language model and vocoder separately. Diagnostic only, with extra GPU waits."
        case .cold: "One first request in a new process."
        case .quick: "Four timed requests across both voices and modes."
        case .full: "96 timed requests using both voices, two seeds and 24 prompts."
        case .soak: "Repeat live requests for at least ten minutes. Tracks performance as the device warms up."
        }
    }
}

struct TrialRecord: Codable {
    let phase: String, prompt: String, mode: String, voice: String, seed: Int, tone: String
    let time: Double
    let metrics: AudioMetrics?
    let failure: String?
}

struct Report: Codable, Identifiable {
    let id: String, model: String, manifestSha256: String
    let suite: Suite, modelBytes: Int
    let device: String, system: String, started: Double
    let startingHeadroomBytes: UInt64, startingThermal: String
    let freshProcess: Bool, lowPowerMode: Bool
    let corpusSha256: String
    // Optional keys preserve older reports. Qualification rejects unknown provenance.
    var build: String?
    var protocolVersion: Int?
    var schedule: String?
    var liveSteps: Int?
    var narrationSteps: Int?
    var earlyFirstChunk: Bool?
    var playback: String?
    var profiled: Bool?
    var loadMs: Double?
    var loadedBytes: UInt64?
    var peakBytes: UInt64?
    var observations = [TrialRecord]()
    var cancellation: [String: Double]?
    var status = "running"
    var error: String?
    var ended: Double?
    var soakSeconds: Double?
    var url: URL { Library.reports.appending(path: id).appending(path: "report.json") }
    var warm: [TrialRecord] { observations.filter { $0.phase == "warm" || $0.phase == "soak" } }
    var failures: Int { observations.filter { $0.failure != nil }.count }
    var underruns: UInt64 { warm.reduce(0) { $0 + ($1.metrics?.underruns ?? 0) } }

    func audible(_ percentile: Double, mode: String) -> Double? {
        let rows = warm.filter { $0.mode == mode }
        let values = rows.compactMap { $0.metrics?.estimatedAudibleMs }.sorted()
        guard values.count == rows.count, !values.isEmpty, percentile < 0.95 || values.count >= 20 else { return nil }
        let index = Double(values.count - 1) * percentile
        let lo = Int(index), hi = min(lo + 1, values.count - 1)
        return values[lo] + (values[hi] - values[lo]) * (index - Double(lo))
    }

    func p(_ percentile: Double, _ metric: KeyPath<AudioMetrics, Double>, mode: String) -> Double? {
        let v = warm.filter { $0.mode == mode }.compactMap { $0.metrics?[keyPath: metric] }.sorted()
        guard !v.isEmpty, percentile < 0.95 || v.count >= 20 else { return nil }
        let index = Double(v.count - 1) * percentile
        let lo = Int(index), hi = min(lo + 1, v.count - 1)
        return v[lo] + (v[hi] - v[lo]) * (index - Double(lo))
    }

    static func history() -> [Report] {
        Library.directories(in: Library.reports)
            .compactMap { try? Library.decode(Report.self, at: $0.appending(path: "report.json")) }
            .sorted { $0.started > $1.started }
    }
}

struct Benchmark {
    let model: Model
    let suite: Suite
    let id: String
    let freshProcess: Bool
    let schedule: FlowSchedule
    let onProgress: @Sendable (String, Double) async -> Void

    func run() async throws -> Report {
        let trials = try Trial.corpus().map { $0.applying(schedule) }
        guard let corpus = Bundle.main.url(forResource: "evaluation", withExtension: "jsonl"),
              let live = trials.first(where: { $0.mode == "live" }),
              let narration = trials.first(where: { $0.mode == "narration" }) else {
            throw LabError("Both live and narration prompts are required.")
        }
        let process = ProcessInfo.processInfo
        var report = Report(id: id, model: model.id, manifestSha256: model.checksum, suite: suite, modelBytes: model.size,
            device: hardware(), system: process.operatingSystemVersionString, started: Date().timeIntervalSince1970,
            startingHeadroomBytes: labHeadroom(), startingThermal: thermalState(), freshProcess: freshProcess,
            lowPowerMode: process.isLowPowerModeEnabled, corpusSha256: try Model.checksumOf(corpus))
        report.build = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String
        report.protocolVersion = 2
        report.schedule = schedule.rawValue
        report.liveSteps = live.steps
        report.narrationSteps = narration.steps
        report.earlyFirstChunk = live.early
        report.profiled = suite == .profile
        report.playback = "raw"
        let folder = report.url.deletingLastPathComponent()
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        try Library.save(report, to: report.url)
        do {
            await onProgress("Loading \(model.id)", 0)
            let start = labClock()
            let engine = try await loadEngine(model)
            report.loadMs = millis(start)
            report.loadedBytes = labFootprint(false)
            try Library.save(report, to: report.url)
            func record(_ prompt: Trial, _ phase: String, _ voice: String, _ seed: Int) async throws {
                try Task.checkCancellation()
                guard thermalState() != "critical" else { throw LabError("Critical thermal state. Cool the device before resuming.") }
                let date = Date().timeIntervalSince1970
                var metrics: AudioMetrics?
                var failure: String?
                do {
                    metrics = try await withTaskCancellationHandler {
                        try await Speech.synthesize(engine: engine, prompt: prompt, voice: voice, seed: seed, file: nil, muted: true, profile: suite == .profile)
                    } onCancel: { Task { await engine.cancel() } }
                    if metrics?.estimatedAudibleMs == nil { failure = "No measured speech onset." }
                    if let clipped = metrics?.clippedFraction, clipped > 0 { failure = "Clipping detected in model output." }
                    if metrics?.capHit == true { failure = "Generation reached its length limit." }
                    if let peak = metrics?.peak, peak < 0.001 { failure = "No speech above −60 dBFS." }
                } catch is CancellationError { throw CancellationError() }
                catch { failure = error.localizedDescription }
                report.observations.append(TrialRecord(phase: phase, prompt: prompt.id, mode: prompt.mode,
                    voice: voice, seed: seed, tone: prompt.tone, time: date, metrics: metrics, failure: failure))
                report.peakBytes = labFootprint(true)
                try Library.save(report, to: report.url)
                if let failure, metrics == nil, phase == "first" || report.observations.suffix(3).allSatisfy({ $0.metrics == nil }) {
                    throw LabError(failure)
                }
            }
            let voices = CaramelEngine.voices
            await onProgress("First request", 0.02)
            try await record(live, "first", voices[0], 697)
            if suite != .cold {
                for (n, prompt) in [live, narration].enumerated() {
                    await onProgress("Warm-up \(n + 1) of 2", 0.03 + Double(n) * 0.02)
                    try await record(prompt, "warmup", voices[n], 697)
                }
                if suite == .soak {
                    let t0 = labClock()
                    let livePrompts = trials.filter { $0.mode == "live" }
                    var i = 0
                    while millis(t0) < 600_000 {
                        let seconds = Int(millis(t0) / 1_000)
                        await onProgress("Sustained run · \(seconds) of 600 seconds", Double(seconds) / 600)
                        let pass = i / livePrompts.count
                        let voice = voices[(i + pass) % voices.count]
                        let seed = (i + pass / voices.count).isMultiple(of: 2) ? 697 : 2026
                        try await record(livePrompts[i % livePrompts.count], "soak", voice, seed)
                        i += 1
                        report.soakSeconds = millis(t0) / 1000
                    }
                } else {
                    let prompts = suite == .full ? trials : [live, narration]
                    let seeds = suite == .full ? [697, 2026] : [697]
                    let count = prompts.count * voices.count * seeds.count
                    var done = 0
                    let short = prompts.filter { $0.mode == "live" }
                    let long = prompts.filter { $0.mode == "narration" }
                    for (n, pair) in zip(short, long).enumerated() {
                        for seed in seeds {
                            for v in 0..<voices.count {
                                for prompt in [pair.0, pair.1] {
                                    await onProgress("Request \(done + 1) of \(count) · \(prompt.mode)",
                                                     0.08 + 0.89 * Double(done) / Double(count))
                                    try await record(prompt, suite == .profile ? "profile" : "warm", voices[(v + n) % voices.count], seed)
                                    done += 1
                                }
                            }
                        }
                    }
                }
                await onProgress("Measuring cancellation", 0.98)
                report.cancellation = try await Speech.cancellationTest(engine: engine)
            }
            report.status = report.failures == 0 ? "complete" : "partial"
        } catch {
            report.status = error is CancellationError ? "cancelled" : "failed"
            report.error = error.localizedDescription
        }
        report.ended = Date().timeIntervalSince1970
        report.peakBytes = labFootprint(true)
        try Library.save(report, to: report.url)
        return report
    }
}
