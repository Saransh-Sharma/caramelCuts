// Adapted from Cloudy's Caramel-2, Apache 2.0. See LICENSE and NOTICE.
import Foundation
import MLX

/// Serial native inference. Each call starts a fresh voice prefix, KV state and
/// vocoder history. Starting another stream cancels the previous utterance.
public actor CaramelEngine {
    public static let voices = ["caramel-2-female", "caramel-2-male"]
    public static let tones = ["normal", "thinking", "happy", "excited", "serious", "shout"]
    public static let sampleRate = 48_000

    /// MLX allocator statistics are process-wide and exclude non-MLX allocations.
    public static func resetPeakMemory() { Memory.peakMemory = 0 }
    public static var peakMemoryBytes: Int { Memory.peakMemory }
    public static func clearCache() { Memory.clearCache() }

    private let tokenizer: CaramelTokenizer
    private let profiles: [String: Voice]
    private let acoustic: Acoustic
    private let vocoder: Vocoder
    private var generation: Task<Void, Never>?
    public private(set) var lastRunHitLimit = false
    /// Diagnostic profiling adds GPU synchronization. Leave it off for timings.
    public private(set) var lastStageProfile: CaramelStageProfile?
    /// Completed utterances, including failed stop decisions, in playback order.
    public private(set) var lastSegments: [CaramelSegment] = []
    private var requestID: UInt64 = 0

    /// Loads a single local model directory. An unmodified upstream checkpoint
    /// can omit manifest.json. Quantized models must include their manifest.
    public init(modelDirectory: URL) throws {
        let cfg = try Configuration(directory: modelDirectory)
        let manifest = try Manifest.read(modelDirectory)
        tokenizer = try CaramelTokenizer(url: modelDirectory.appendingPathComponent("tokenizer.json"))
        Memory.cacheLimit = min(Memory.cacheLimit, 128 << 20)
        let raw = try loadArrays(url: modelDirectory.appendingPathComponent("voices.safetensors"))
        profiles = try Dictionary(uniqueKeysWithValues: Self.voices.map { ($0, try Voice(raw, name: $0)) })
        acoustic = try withError { try Acoustic(cfg, directory: modelDirectory, manifest: manifest) }
        vocoder = try withError { try Vocoder(cfg, directory: modelDirectory, manifest: manifest) }
        Memory.clearCache()
    }

    public func cancel() {
        generation?.cancel()
        generation = nil
    }

    /// Raw mono Float32 waveform at 48 kHz. Each full chunk is 320 ms and an odd
    /// final patch is 160 ms. earlyFirstChunk starts with one 160 ms patch.
    /// The optional noise file is for Python parity tests.
    public func stream(text: String, voice: String = "caramel-2-female", tone: String = "normal",
                       seed: Int = 697, steps: Int = 7, earlyFirstChunk: Bool = false,
                       noiseURL: URL? = nil, profile: Bool = false) -> AsyncThrowingStream<[Float], Error> {
        let source = AsyncStream<String> { $0.yield(text); $0.finish() }
        return start(source, mode: .live, voice: voice, tone: tone, seed: seed, steps: steps,
                     earlyFirstChunk: earlyFirstChunk, noiseURL: noiseURL, profiling: profile)
    }

    /// Read one authored beat per nonempty line. Punctuation inside a beat
    /// does not reset the decoder, so interjections retain their spoken context.
    public func readScript(text: String, voice: String = "caramel-2-female", tone: String = "normal",
                           seed: Int = 697, steps: Int = 7,
                           earlyFirstChunk: Bool = true, profile: Bool = false) -> AsyncThrowingStream<[Float], Error> {
        let source = AsyncStream<String> { $0.yield(text); $0.finish() }
        return start(source, mode: .script, voice: voice, tone: tone, seed: seed, steps: steps,
                     earlyFirstChunk: earlyFirstChunk, noiseURL: nil, profiling: profile)
    }

    /// Split long prose into short sentences with independent KV and vocoder state.
    public func narrate(text: String, voice: String = "caramel-2-female", tone: String = "normal",
                        seed: Int = 697, steps: Int = 7,
                        earlyFirstChunk: Bool = true, profile: Bool = false) -> AsyncThrowingStream<[Float], Error> {
        let source = AsyncStream<String> { $0.yield(text); $0.finish() }
        return narrate(clauses: source, voice: voice, tone: tone, seed: seed, steps: steps,
                       earlyFirstChunk: earlyFirstChunk, profile: profile)
    }

    /// Feed complete, immutable phrases as they become available. Finish the
    /// input stream after the final phrase. The first phrase can play immediately.
    public func narrate(clauses: AsyncStream<String>, voice: String = "caramel-2-female",
                        tone: String = "normal", seed: Int = 697, steps: Int = 7,
                        earlyFirstChunk: Bool = true, profile: Bool = false) -> AsyncThrowingStream<[Float], Error> {
        start(clauses, mode: .narration, voice: voice, tone: tone, seed: seed, steps: steps,
              earlyFirstChunk: earlyFirstChunk, noiseURL: nil, profiling: profile)
    }

    private func start(_ source: AsyncStream<String>, mode: CaramelTextMode, voice: String, tone: String,
                       seed: Int, steps: Int, earlyFirstChunk: Bool,
                       noiseURL: URL?, profiling: Bool) -> AsyncThrowingStream<[Float], Error> {
        cancel()
        requestID &+= 1
        let id = requestID
        lastRunHitLimit = false
        lastStageProfile = nil
        lastSegments = []
        let (audio, continuation) = AsyncThrowingStream<[Float], Error>.makeStream(bufferingPolicy: .bufferingOldest(4))
        let task = Task {
            do {
                try Task.checkCancellation()
                guard let profile = profiles[voice] else { throw CaramelError("Unknown voice \(voice).") }
                guard (2...64).contains(steps) else { throw CaramelError("Choose between 2 and 64 flow steps.") }
                let timer = profiling ? CaramelStageTimer() : nil
                var ordinal = 0
                for await clause in source {
                    try Task.checkCancellation()
                    if clause.allSatisfy(\.isWhitespace) { continue }
                    let sentences = try Self.speechSegments(clause, mode: mode)
                    // Validate a submitted script before playing even its first phrase.
                    let tokens = try sentences.map { sentence in
                        try Task.checkCancellation()
                        return try tokenizer.encode(sentence, tone: tone)
                    }
                    for (index, ids) in tokens.enumerated() {
                        try Task.checkCancellation()
                        var state = try withError {
                            try acoustic.begin(ids: ids, voice: profile, seed: seed &+ ordinal,
                                               steps: steps, noiseURL: noiseURL, timer: timer)
                        }
                        var history = Vocoder.History()
                        var pending = [MLXArray]()
                        var frames = 0
                        while !state.done {
                            try Task.checkCancellation()
                            let patch = try withError { acoustic.advance(&state, timer: timer) }
                            pending.append(patch)
                            let first = earlyFirstChunk && ordinal == 0 && state.index == 1
                            if first || pending.count == 2 || state.done {
                                var chunk = try withError {
                                    vocoder.decode(concatenated(pending, axis: 1), history: &history, timer: timer)
                                }
                                guard chunk.count == pending.count * 7680, chunk.allSatisfy(\.isFinite) else {
                                    throw CaramelError("Invalid audio from vocoder.")
                                }
                                // Only smooth joins of independently generated phrases.
                                // Do not change single-utterance output or add silence.
                                Self.taperJoin(&chunk, leading: frames == 0 && ordinal > 0,
                                               trailing: state.done && index + 1 < tokens.count)
                                frames += chunk.count
                                try await Self.deliver(chunk, to: continuation)
                                pending.removeAll(keepingCapacity: true)
                            }
                            await Task.yield()
                        }
                        try Task.checkCancellation()
                        guard requestID == id else { throw CancellationError() }
                        lastRunHitLimit = lastRunHitLimit || !state.stopped
                        lastSegments.append(CaramelSegment(index: ordinal, frames: frames, seed: seed &+ ordinal,
                                                           tokenCount: ids.count, hitLimit: !state.stopped))
                        ordinal += 1
                        // A failed stop is never a successful middle paragraph.
                        if !state.stopped && mode != .live {
                            throw CaramelError("Generation reached its limit in phrase \(ordinal). Try a shorter phrase or another model.")
                        }
                    }
                }
                try Task.checkCancellation()
                guard ordinal > 0 else { throw CaramelError("Enter some text to synthesize.") }
                guard requestID == id else { throw CancellationError() }
                lastStageProfile = timer?.snapshot
                continuation.finish()
            } catch {
                continuation.finish(throwing: error)
            }
        }
        continuation.onTermination = { @Sendable _ in task.cancel() }
        generation = task
        return audio
    }

    /// Two milliseconds per side at 48 kHz, applied at phrase boundaries only.
    nonisolated static func taperJoin(_ pcm: inout [Float], leading: Bool, trailing: Bool) {
        guard leading || trailing else { return }
        let width = min(96, pcm.count / 2)
        guard width > 1 else { return }
        for i in 0..<width {
            let gain = Float(i) / Float(width - 1)
            if leading { pcm[i] *= gain }
            if trailing { pcm[pcm.count - 1 - i] *= gain }
        }
    }

    /// With bufferingOldest, a full queue rejects the new chunk. Retry that
    /// same chunk before advancing inference, keeping PCM ordered and bounded.
    private static func deliver(_ chunk: [Float], to output: AsyncThrowingStream<[Float], Error>.Continuation) async throws {
        while true {
            try Task.checkCancellation()
            switch output.yield(chunk) {
            case .enqueued: return
            case .terminated: throw CancellationError()
            case .dropped: try await Task.sleep(for: .milliseconds(8))
            @unknown default: throw CancellationError()
            }
        }
    }
}

public struct CaramelSegment: Codable, Sendable {
    public let index: Int
    public let frames: Int
    public let seed: Int
    public let tokenCount: Int
    public let hitLimit: Bool
}
