import Foundation
import AVFoundation
import CaramelKit

final class RingStorage: @unchecked Sendable {
    let pointer: OpaquePointer
    // The consumer is real-time even for automated tests. Capacity bounds PCM
    // and leaves room to measure faster-than-real-time generation independently.
    static let capacity = 48_000 * 45
    init() throws {
        guard let p = labCreate(UInt32(Self.capacity)) else { throw LabError("Couldn’t allocate the audio queue.") }
        pointer = p
    }
    deinit { labDestroy(pointer) }
}

final class LiveOutput {
    let queue: RingStorage
    private let audio = AVAudioEngine()
    static let sampleRate: Double = 48_000
    var stats: LabAudioStats { labSnapshot(queue.pointer) }
    var sampleRate: Double { audio.outputNode.outputFormat(forBus: 0).sampleRate }
    var latencyMs: Double { audio.outputNode.presentationLatency * 1000 }

    init(muted: Bool, primed: Bool = false, adaptive: Bool = false) throws {
        #if os(iOS)
        let session = AVAudioSession.sharedInstance()
        try session.setCategory(.playback, mode: .default, options: [.mixWithOthers])
        try session.setPreferredSampleRate(Self.sampleRate)
        try session.setActive(true)
        #endif
        queue = try RingStorage()
        if primed { labPrime(queue.pointer, adaptive ? 46_080 : 0) } // 960 ms after starvation
        guard let format = AVAudioFormat(standardFormatWithSampleRate: Self.sampleRate, channels: 1) else {
            throw LabError("48 kHz audio is unavailable.")
        }
        let source = AVAudioSourceNode(format: format) { [queue] _, _, frames, buffer in
            guard let data = buffer.pointee.mBuffers.mData else { return noErr }
            labRender(queue.pointer, data.assumingMemoryBound(to: Float.self), frames)
            if muted { memset(data, 0, Int(frames) * MemoryLayout<Float>.stride) }
            return noErr
        }
        audio.attach(source)
        audio.connect(source, to: audio.mainMixerNode, format: format)
        audio.prepare()
        try audio.start()
    }
    // The producer is the only caller of these methods. A task cancellation
    // handler may only touch the ring's atomic cancel flag from another thread.
    @discardableResult
    func write(_ samples: [Float]) async throws -> Double {
        try Task.checkCancellation()
        guard !samples.isEmpty, samples.count <= RingStorage.capacity else {
            throw LabError("Invalid audio block length.")
        }
        let began = labClock()
        var waited = false
        while !samples.withUnsafeBufferPointer({ labWrite(queue.pointer, $0.baseAddress, UInt32($0.count)) }) {
            try Task.checkCancellation()
            if millis(began) > 5000 || !audio.isRunning {
                throw LabError("The playback queue stalled. Check your audio route.")
            }
            waited = true
            try await Task.sleep(for: .milliseconds(5))
        }
        return waited ? millis(began) : 0
    }
    func finish() async throws {
        labEnd(queue.pointer)
        var snapshot = stats
        var last = snapshot.consumed
        var progress = labClock()
        while snapshot.consumed < snapshot.written {
            try Task.checkCancellation()
            if snapshot.consumed != last { progress = labClock(); last = snapshot.consumed }
            if millis(progress) > 4000 || !audio.isRunning {
                throw LabError("Playback was interrupted. Check your audio output.")
            }
            try await Task.sleep(for: .milliseconds(10))
            snapshot = stats
        }
        // Consumption means Core Audio requested the final block. Its last
        // frame and the route's presentation latency still need to elapse.
        let remaining = millis(labClock(), snapshot.lastBufferEnd)
        try await Task.sleep(for: .milliseconds(remaining + max(0, latencyMs) + 30))
        guard audio.isRunning else { throw LabError("Playback was interrupted.") }
    }
    func stop() { labCancel(queue.pointer); audio.stop() }
    deinit { stop() }
}

struct AudioMetrics: Codable, Sendable {
    let firstPcmMs: Double, firstRenderMs: Double?, speechOnsetMs: Double?
    let generationMs: Double, audioSeconds: Double, rtf: Double
    let underruns: UInt64, underrunMs: Double, minimumCushionMs: Double?, maxQueuedMs: Double
    let peak: Double, clippedFraction: Double, chunks: Int
    let outputHz: Double, outputLatencyMs: Double
    let memoryBytes: UInt64, processPeakBytes: UInt64, mlxPeakBytes: Int, availableBytes: UInt64
    let thermalBefore: String, thermalAfter: String
    let chunkReadyMs: [Double]
    var capHit: Bool? = nil
    // Optional so historical reports can still be decoded. Existing timing
    // keys are relative to inference start, excluding session preparation.
    var stageProfile: CaramelStageProfile? = nil
    var playbackMode: String? = nil
    var startupBufferMs: Double? = nil
    var audioSetupMs: Double? = nil
    // Estimate from callback time, sample offset and route latency. This
    // includes setup but excludes model loading. It is not a mic reading.
    var estimatedAudibleMs: Double? = nil
    var playbackEndMs: Double? = nil
    var queueWaitMs: Double? = nil
    var adaptiveFallback: Bool? = nil
    var protectionApplied: Bool? = nil
    var chunkFrames: [Int]? = nil
}

struct AudioProgress: Sendable {
    let rms: Float, seconds: Double, ttfa: Double, queueMs: Double
    var rendering = false
}

extension PeakEnvelope {
    /// Analyze a prerecorded example in small blocks, never on the UI actor.
    static func read(_ url: URL) throws -> PeakEnvelope {
        let input = try AVAudioFile(forReading: url)
        guard input.processingFormat.sampleRate == 48_000, input.processingFormat.channelCount == 1,
              input.length > 0, input.length <= 120 * 48_000,
              let block = AVAudioPCMBuffer(pcmFormat: input.processingFormat, frameCapacity: 8192) else {
            throw LabError("This example needs a mono 48 kHz recording.")
        }
        var envelope = PeakEnvelope()
        while input.framePosition < input.length {
            try Task.checkCancellation()
            try input.read(into: block)
            guard block.frameLength > 0, let data = block.floatChannelData?[0] else {
                throw LabError("The example ended unexpectedly.")
            }
            envelope.append(UnsafeBufferPointer(start: data, count: Int(block.frameLength)))
        }
        return envelope
    }
}

/// Only allocated by visible Studio sessions. The producer and UI share a
/// short snapshot lock. The audio callback never sees or waits on this object.
final class StudioMeter: @unchecked Sendable {
    private let lock = NSLock()
    private var queue: RingStorage?
    private var envelope = PeakEnvelope()
    private var finished = false
    private var released = false
    private var firstPCM = 0.0
    private var rms: Float = 0

    func attach(_ ring: RingStorage) {
        lock.withLock { queue = ring }
    }

    func append(_ samples: [Float], first: Double, rms: Float, released: Bool) {
        lock.withLock {
            envelope.append(samples)
            self.firstPCM = first
            self.rms = rms
            self.released = released
        }
    }

    func finishGenerating(released: Bool) {
        lock.withLock {
            finished = true
            self.released = released
        }
    }

    func read() -> MeterReading {
        lock.withLock {
            let snapshot = queue.map { labSnapshot($0.pointer) }
            let played = Int(snapshot?.consumed ?? 0)
            return MeterReading(envelope: envelope, playedFrames: played,
                queuedFrames: max(0, Int(snapshot?.written ?? 0) - played),
                finishedGenerating: finished, released: released, firstPCM: firstPCM, rms: rms)
        }
    }
}

enum Speech {
    static func makeFile(_ url: URL) throws -> AVAudioFile {
        let settings: [String: Any] = [
            AVFormatIDKey: kAudioFormatLinearPCM, AVSampleRateKey: 48000,
            AVNumberOfChannelsKey: 1, AVLinearPCMBitDepthKey: 24,
            AVLinearPCMIsFloatKey: false, AVLinearPCMIsBigEndianKey: false
        ]
        return try AVAudioFile(forWriting: url, settings: settings)
    }

    static func synthesize(engine: CaramelEngine, prompt: Trial, voice: String, seed: Int,
                           file: URL?, muted: Bool, buffered: Bool = false, progressive: Bool = false,
                           profile: Bool = false, meter: StudioMeter? = nil)
    async throws -> AudioMetrics {
        try Task.checkCancellation()
        let requested = labClock()
        let adaptive = progressive && !buffered
        let output = try LiveOutput(muted: muted, primed: buffered || adaptive, adaptive: adaptive)
        defer { output.stop() }
        let queue = output.queue
        meter?.attach(queue)
        return try await withTaskCancellationHandler {
            try await generate(engine: engine, prompt: prompt, voice: voice, seed: seed, file: file,
                               output: output, requested: requested, buffered: buffered,
                               adaptive: adaptive, profile: profile, meter: meter)
        } onCancel: { labCancel(queue.pointer) }
    }

    private static func generate(engine: CaramelEngine, prompt: Trial, voice: String, seed: Int,
                                 file: URL?, output: LiveOutput, requested: UInt64,
                                 buffered: Bool, adaptive: Bool, profile: Bool,
                                 meter: StudioMeter?) async throws -> AudioMetrics {
        try Task.checkCancellation()
        // Publish a take only after synthesis, frame-count verification and
        // playback succeed. A long adaptive preroll can spill to this same WAV.
        let folder = file?.deletingLastPathComponent() ?? FileManager.default.temporaryDirectory
        let staging = (file != nil || buffered || adaptive)
            ? folder.appending(path: ".take-\(UUID().uuidString).wav") : nil
        var sink: AVAudioFile?
        defer {
            sink = nil
            if let staging { try? FileManager.default.removeItem(at: staging) }
        }
        sink = try staging.map { try makeFile($0) }
        let words = prompt.text.split(whereSeparator: \.isWhitespace)
        let script = prompt.text.contains(where: \.isNewline) || (prompt.mode == "live" && words.count > 32)
        let narration = !script && prompt.mode == "narration"
        var startup = LabStartup()
        var expectedMs = 0.0, beats: UInt32 = 1
        if adaptive {
            if script { beats = UInt32(CaramelEngine.scriptSegments(prompt.text).count) }
            if narration { beats = UInt32(CaramelEngine.narrationSegments(prompt.text).count) }
            // Conservative duration prior of 120 words/minute with room for
            // each new decoder prefix, plus explicit author-specified pauses.
            expectedMs = Double(beats) * 320
            for word in words {
                switch word {
                case "<p:200>": expectedMs += 200
                case "<p:900>": expectedMs += 900
                default: expectedMs += 500 // Includes <p:500>.
                }
            }
        }
        let studio = prompt.category == "custom" || file != nil
        var released = !adaptive && !buffered
        var spoolOnly = buffered
        let thermal = thermalState()
        var arrivals: [Double] = []
        var lengths: [Int] = []
        var frameCount = 0, clipped = 0
        var peak: Float = 0
        var protected = false
        var queueWait = 0.0
        CaramelEngine.resetPeakMemory()
        let start = labClock()
        let audio: AsyncThrowingStream<[Float], Error>
        if script {
            audio = await engine.readScript(text: prompt.text, voice: voice, tone: prompt.tone,
                                            seed: seed, steps: prompt.steps, earlyFirstChunk: prompt.early, profile: profile)
        } else if narration {
            audio = await engine.narrate(text: prompt.text, voice: voice, tone: prompt.tone,
                                         seed: seed, steps: prompt.steps, earlyFirstChunk: prompt.early, profile: profile)
        } else {
            audio = await engine.stream(text: prompt.text, voice: voice, tone: prompt.tone,
                                        seed: seed, steps: prompt.steps, earlyFirstChunk: prompt.early, profile: profile)
        }
        for try await pcm in audio {
            try Task.checkCancellation()
            guard !pcm.isEmpty else { continue }
            let arrival = millis(start)
            arrivals.append(arrival)
            lengths.append(pcm.count)
            var energy = 0.0
            var samples = pcm
            for (index, sample) in pcm.enumerated() {
                guard sample.isFinite else { throw LabError("The model generated invalid samples.") }
                let magnitude = abs(sample)
                peak = max(peak, magnitude)
                if magnitude >= 1 { clipped += 1 }
                energy += Double(sample) * Double(sample)
                // Soft knee only on near-full-scale Studio samples. Measure
                // unmodified PCM even when protecting playback and 24-bit WAV.
                if studio && magnitude > 0.98 {
                    let value: Float = 0.98 + 0.019 * tanh((magnitude - 0.98) / 0.019)
                    samples[index] = sample < 0 ? -value : value
                    protected = true
                }
            }
            frameCount += pcm.count
            if adaptive && !released && frameCount > RingStorage.capacity {
                // A held ring cannot drain. Finish generating to disk, then
                // read from the first frame that did not fit in the ring.
                spoolOnly = true
            }
            if !spoolOnly {
                queueWait += try await output.write(samples)
                if adaptive && !released &&
                    labReadyToPlay(&startup, arrival, UInt32(pcm.count), expectedMs, beats) {
                    labStart(output.queue.pointer)
                    released = true
                }
            }
            if let sink {
                guard let buffer = AVAudioPCMBuffer(pcmFormat: sink.processingFormat, frameCapacity: UInt32(pcm.count)),
                      let channel = buffer.floatChannelData?[0] else { throw LabError("Unable to create a WAV buffer.") }
                buffer.frameLength = AVAudioFrameCount(pcm.count)
                channel.update(from: samples, count: samples.count)
                try sink.write(from: buffer)
            }
            meter?.append(samples, first: arrivals[0], rms: Float(sqrt(energy / Double(pcm.count))), released: released)
        }
        try Task.checkCancellation()
        let elapsed = millis(start)
        let capHit = await engine.lastRunHitLimit
        let stageProfile = profile ? await engine.lastStageProfile : nil
        guard let first = arrivals.first, frameCount > 0 else { throw LabError("No audio was generated.") }
        if studio && capHit { throw LabError("The model reached its length limit. Try shorter lines. No take was saved.") }
        if studio && peak < 0.001 { throw LabError("The model produced no audible speech. No take was saved.") }
        let fallback = adaptive && !released
        meter?.finishGenerating(released: released)
        sink = nil
        if let staging {
            let input = try AVAudioFile(forReading: staging)
            guard input.length == AVAudioFramePosition(frameCount) else {
                throw LabError("The completed recording was shorter or longer than expected.")
            }
            if !released && output.stats.written == UInt64(frameCount) {
                labStart(output.queue.pointer)
                released = true
                meter?.finishGenerating(released: true)
            } else if !released {
                let queued = output.stats.written
                input.framePosition = AVAudioFramePosition(queued)
                guard let block = AVAudioPCMBuffer(pcmFormat: input.processingFormat, frameCapacity: 15_360)
                else { throw LabError("The completed recording could not be read.") }
                // Start disk playback with at least 1.28 s queued, or every
                // available frame for a short take. A spill resumes exactly
                // where the original in-memory PCM ended.
                while true {
                    try Task.checkCancellation()
                    let written = output.stats.written
                    if !released && (written >= 61_440 || written == UInt64(frameCount)) {
                        labStart(output.queue.pointer)
                        released = true
                        meter?.finishGenerating(released: true)
                    }
                    if input.framePosition >= input.length { break }
                    try input.read(into: block, frameCount: block.frameCapacity)
                    guard block.frameLength > 0, let pcm = block.floatChannelData?[0]
                    else { throw LabError("The recording ended unexpectedly.") }
                    let samples = Array(UnsafeBufferPointer(start: pcm, count: Int(block.frameLength)))
                    queueWait += try await output.write(samples)
                }
            }
        }
        guard output.stats.written == UInt64(frameCount) else {
            throw LabError("Playback did not receive the complete recording.")
        }
        try await output.finish()
        let playbackEnd = millis(requested)
        let s = output.stats
        guard s.firstRender > 0, s.consumed == UInt64(frameCount) else { throw LabError("Incomplete playback.") }
        try Task.checkCancellation()
        if let staging, let file {
            if FileManager.default.fileExists(atPath: file.path) {
                _ = try FileManager.default.replaceItemAt(file, withItemAt: staging)
            } else {
                try FileManager.default.moveItem(at: staging, to: file)
            }
        }
        let duration = Double(frameCount) / 48_000
        let route = output.latencyMs
        return AudioMetrics(firstPcmMs: first, firstRenderMs: millis(start, s.firstRender),
            speechOnsetMs: s.firstSpeech > 0 ? millis(start, s.firstSpeech) : nil,
            generationMs: elapsed, audioSeconds: duration, rtf: elapsed / (duration * 1000),
            underruns: s.gaps, underrunMs: Double(s.gapFrames)/48, minimumCushionMs: s.minCushion == UInt64.max ? nil : Double(s.minCushion)/48,
            maxQueuedMs: Double(s.maxQueued)/48, peak: Double(peak), clippedFraction: Double(clipped)/Double(frameCount),
            chunks: arrivals.count, outputHz: output.sampleRate, outputLatencyMs: route,
            memoryBytes: labFootprint(false), processPeakBytes: labFootprint(true),
            mlxPeakBytes: CaramelEngine.peakMemoryBytes, availableBytes: labHeadroom(),
            thermalBefore: thermal, thermalAfter: thermalState(), chunkReadyMs: arrivals, capHit: capHit,
            stageProfile: stageProfile, playbackMode: buffered ? "buffered" : adaptive ? "adaptive" : "raw",
            startupBufferMs: Double(s.startupFrames)/48, audioSetupMs: millis(requested, start),
            estimatedAudibleMs: s.firstSpeech > 0 ? millis(requested, s.firstSpeech) + route : nil,
            playbackEndMs: playbackEnd, queueWaitMs: queueWait, adaptiveFallback: fallback,
            protectionApplied: protected, chunkFrames: lengths)
    }

    // Stop on a known chunk boundary. Measure the callback's first discarded
    // buffer separately from how long it takes the producer to acknowledge.
    static func cancellationTest(engine: CaramelEngine) async throws -> [String: Double] {
        let output = try LiveOutput(muted: true)
        defer { output.stop() }
        let stream = await engine.stream(text: "I want you to listen carefully while I explain what happens next. We can take our time with this one.")
        for try await chunk in stream where !chunk.isEmpty {
            try await output.write(chunk)
            let wait = labClock()
            while output.stats.firstRender == 0 && millis(wait) < 1500 {
                try await Task.sleep(for: .milliseconds(2))
            }
            let request = labClock()
            labCancel(output.queue.pointer)
            await engine.cancel()
            let acknowledged = millis(request)
            while output.stats.cancelled == 0 && millis(request) < 1500 {
                try await Task.sleep(for: .milliseconds(2))
            }
            let s = output.stats
            guard s.firstRender > 0, s.cancelled > 0 else { throw LabError("No render callback during cancellation.") }
            return ["render_stop_ms": millis(request, s.cancelled), "cancel_return_ms": acknowledged,
                    "output_latency_ms": output.latencyMs]
        }
        throw LabError("Cancellation test produced no audio.")
    }
}

// BS.1770 K-weighting at 48 kHz, 400 ms windows, 75% overlap. Both clips
// receive a common target adjustment if either would exceed -1 dBFS.
struct ListeningPair: Sendable {
    struct Clip: Sendable {
        let url: URL
        let digest: String?
        var name: String { url.lastPathComponent }
        let samples: [Float], lufs: Double, peak: Double
    }
    let a: Clip, b: Clip, target: Double
    private static func read(_ url: URL) throws -> Clip {
        let access = url.startAccessingSecurityScopedResource()
        defer { if access { url.stopAccessingSecurityScopedResource() } }
        let f = try AVAudioFile(forReading: url)
        guard f.processingFormat.sampleRate == 48000, f.processingFormat.channelCount == 1,
              f.length >= 19_200, f.length <= 48_000 * 120,
              let buf = AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: UInt32(f.length)) else {
            throw LabError("Choose two mono 48 kHz recordings between 0.4 and 120 seconds long.")
        }
        try f.read(into: buf)
        guard let samples = buf.floatChannelData?[0] else { throw LabError("Unreadable audio.") }
        let pcm = Array(UnsafeBufferPointer(start: samples, count: Int(buf.frameLength)))
        guard pcm.allSatisfy(\.isFinite) else { throw LabError("The recording contains invalid samples.") }
        let peak = Double(pcm.reduce(0) { max($0, abs($1)) })
        let lufs = try loudness(pcm)
        // Hash within the security scope on this worker, never on the render
        // thread. An oversized metadata block must not trigger an unbounded read.
        let size = try? url.resourceValues(forKeys: [.fileSizeKey]).fileSize
        let digest = (size ?? .max) <= 32 << 20 ? try? Model.checksumOf(url) : nil
        try Task.checkCancellation()
        return Clip(url: url, digest: digest, samples: pcm, lufs: lufs, peak: peak)
    }
    static func loudness(_ pcm: [Float]) throws -> Double {
        struct Filter {
            let b0, b1, b2, a1, a2: Double
            var s1 = 0.0, s2 = 0.0
            mutating func process(_ x: Double) -> Double {
                let y = b0 * x + s1
                s1 = b1 * x - a1 * y + s2
                s2 = b2 * x - a2 * y
                return y
            }
        }
        var pre = Filter(b0: 1.53512485958697, b1: -2.69169618940638, b2: 1.19839281085285, a1: -1.69065929318241, a2: 0.73248077421585)
        var high = Filter(b0: 1, b1: -2, b2: 1, a1: -1.99004745483398, a2: 0.99007225036621)
        var energy: [Double] = [], block = 0.0
        for (index, value) in pcm.enumerated() {
            let x = high.process(pre.process(Double(value)))
            block += x * x
            if (index + 1).isMultiple(of: 4800) { energy.append(block / 4800); block = 0 }
        }
        func db(_ x: Double) -> Double { -0.691 + 10 * log10(max(x, 1e-20)) }
        let windows = (3..<max(3, energy.count)).map { energy[($0 - 3)...$0].reduce(0, +) / 4 }
        let absolute = windows.filter { db($0) > -70 }
        guard !absolute.isEmpty else { throw LabError("A recording is too quiet to loudness-match.") }
        let gate = db(absolute.reduce(0, +) / Double(absolute.count)) - 10
        let gated = absolute.filter { db($0) > gate }
        return db(gated.reduce(0, +) / Double(gated.count))
    }

    init(_ sources: [URL]) throws {
        guard sources.count == 2, sources[0] != sources[1] else { throw LabError("Select exactly two different WAV files.") }
        let order = sources.shuffled()
        let first = try Self.read(order[0]), second = try Self.read(order[1])
        a = first; b = second
        target = min(-20, first.lufs - 1 - 20 * log10(first.peak), second.lufs - 1 - 20 * log10(second.peak))
    }

    func play(_ clip: Clip, meter: StudioMeter? = nil) async throws {
        let output = try LiveOutput(muted: false)
        defer { output.stop() }
        meter?.attach(output.queue)
        let scale = Float(pow(10, (target - clip.lufs) / 20))
        for start in stride(from: 0, to: clip.samples.count, by: 15_360) {
            try Task.checkCancellation()
            let end = min(clip.samples.count, start + 15_360)
            try await output.write(clip.samples[start..<end].map { $0 * scale })
        }
        try await output.finish()
        try Task.checkCancellation()
        guard output.stats.consumed == UInt64(clip.samples.count) else {
            throw LabError("The clip did not play all the way through.")
        }
    }
}
