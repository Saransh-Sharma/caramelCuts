import CaramelKit
import Foundation

private struct UsageError: LocalizedError {
    let errorDescription: String?
    init(_ message: String) { errorDescription = message }
}

private struct Options {
    let model, text: String
    var voice = CaramelEngine.voices[0]
    var tone = "normal"
    var seed = 697, steps = 7, repeats = 1
    var noise, out: URL?
    var early = false, narrate = false, script = false, profile = false
    static let usage = """
    CaramelKit by Bits & Breath · Local speech with Caramel-2 by Cloudy
    CaramelCLI MODEL_DIRECTORY "Text to speak" [--out output.wav] [--voice female|male]
        [--tone normal|thinking|happy|excited|serious|shout] [--seed 697] [--steps 7]
        [--repeat 1] [--noise FILE.safetensors] [--early] [--narrate | --script] [--profile]
    """
    init(_ input: [String]) throws {
        let args = Array(input.prefix(2)) + input.dropFirst(2).filter { !["--early", "--narrate", "--script", "--profile"].contains($0) }
        early = input.dropFirst(2).contains("--early")
        narrate = input.dropFirst(2).contains("--narrate")
        profile = input.dropFirst(2).contains("--profile")
        script = input.dropFirst(2).contains("--script")
        guard !(script && narrate) else { throw UsageError(Self.usage) }
        guard args.count >= 2, args.count.isMultiple(of: 2) else { throw UsageError(Self.usage) }
        model = args[0]
        text = args[1]
        for i in stride(from: 2, to: args.count, by: 2) {
            let val = args[i+1]
            func number() throws -> Int {
                guard let n = Int(val) else { throw UsageError("Expected a number after \(args[i]).") }
                return n
            }
            switch args[i] {
            case "--voice": voice = val.hasPrefix("caramel-2-") ? val : "caramel-2-" + val
            case "--tone": tone = val
            case "--steps": steps = try number()
            case "--seed": seed = try number()
            case "--repeat": repeats = try number()
            case "--out": out = URL(fileURLWithPath: val)
            case "--noise": noise = URL(fileURLWithPath: val)
            default: throw UsageError(Self.usage)
            }
        }
        if noise != nil && (narrate || script) { throw UsageError("--noise requires a single utterance.") }
        guard repeats > 0 else { throw UsageError("Expected a positive --repeat.") }
    }
}

@main
struct CLI {
    static func main() async {
        do {
            let args = Array(CommandLine.arguments.dropFirst())
            if args == ["--help"] { print(Options.usage); return }
            let opts = try Options(args)
            let directory = URL(fileURLWithPath: opts.model, isDirectory: true)
            CaramelEngine.resetPeakMemory()
            let loadStart = ProcessInfo.processInfo.systemUptime
            let engine = try CaramelEngine(modelDirectory: directory)
            let loadMS = (ProcessInfo.processInfo.systemUptime - loadStart) * 1000
            let loadPeak = CaramelEngine.peakMemoryBytes
            for run in 1...opts.repeats {
                CaramelEngine.resetPeakMemory()
                var waveform = [Float](), arrivals = [Double](), chunkFrames = [Int]()
                let start = ProcessInfo.processInfo.systemUptime
                var preroll: Double = 0
                let audio: AsyncThrowingStream<[Float], Error>
                if opts.script {
                    audio = await engine.readScript(text: opts.text, voice: opts.voice, tone: opts.tone,
                                                    seed: opts.seed, steps: opts.steps, earlyFirstChunk: opts.early,
                                                    profile: opts.profile)
                } else if opts.narrate {
                    audio = await engine.narrate(text: opts.text, voice: opts.voice, tone: opts.tone,
                                                 seed: opts.seed, steps: opts.steps, earlyFirstChunk: opts.early, profile: opts.profile)
                } else {
                    audio = await engine.stream(text: opts.text, voice: opts.voice, tone: opts.tone,
                                                seed: opts.seed, steps: opts.steps, earlyFirstChunk: opts.early,
                                                noiseURL: opts.noise, profile: opts.profile)
                }
                for try await chunk in audio {
                    let elapsed = ProcessInfo.processInfo.systemUptime - start
                    arrivals.append(elapsed)
                    chunkFrames.append(chunk.count)
                    preroll = max(preroll, elapsed - Double(waveform.count) / 48000)
                    waveform += chunk
                }
                let wall = ProcessInfo.processInfo.systemUptime - start
                guard let first = arrivals.first, !waveform.isEmpty else { throw UsageError("No audio generated.") }
                let duration = Double(waveform.count) / 48000
                var record: [String: Any] = [
                    "model": directory.lastPathComponent, "run": run, "wall_s": wall, "audio_s": duration,
                    "rtf": wall / duration, "ttfa_ms": 1000 * first, "preroll_ms": 1000 * preroll,
                    "load_ms": loadMS, "load_peak_mlx_bytes": loadPeak, "peak_mlx_bytes": CaramelEngine.peakMemoryBytes,
                    "chunk_arrivals_s": arrivals, "cap_hit": await engine.lastRunHitLimit,
                    "early": opts.early, "narration": opts.narrate, "script": opts.script,
                    "chunk_frames": chunkFrames, "profiled": opts.profile,
                    "seed": opts.seed, "steps": opts.steps, "tone": opts.tone, "voice": opts.voice,
                ]
                let encoder = JSONEncoder()
                encoder.keyEncodingStrategy = .convertToSnakeCase
                record["segments"] = try JSONSerialization.jsonObject(with: encoder.encode(await engine.lastSegments))
                if let diagnostic = await engine.lastStageProfile {
                    record["stages"] = try JSONSerialization.jsonObject(with: encoder.encode(diagnostic))
                }
                let data = try JSONSerialization.data(withJSONObject: record, options: [.sortedKeys])
                print(String(decoding: data, as: UTF8.self))
                if let url = opts.out, run == 1 { try writeWave(waveform, to: url) }
            }
        } catch {
            FileHandle.standardError.write(Data((error.localizedDescription + "\n").utf8))
            exit(1)
        }
    }

    /// Use IEEE float WAV to avoid adding PCM quantization error to numerical tests.
    static func writeWave(_ samples: [Float], to url: URL) throws {
        var bytes = Data()
        func ascii(_ text: String) { bytes.append(contentsOf: text.utf8) }
        func append<T: FixedWidthInteger>(_ n: T) {
            withUnsafeBytes(of: n.littleEndian) { bytes.append(contentsOf: $0) }
        }
        let count = UInt32(samples.count * 4)
        ascii("RIFF")
        append(36 + count)
        ascii("WAVEfmt ")
        append(UInt32(16))
        append(UInt16(3))
        append(UInt16(1))
        append(UInt32(48000))
        append(UInt32(192000))
        append(UInt16(4))
        append(UInt16(32))
        ascii("data")
        append(count)
        samples.withUnsafeBytes { bytes.append(contentsOf: $0) }
        try bytes.write(to: url, options: .atomic)
    }
}
