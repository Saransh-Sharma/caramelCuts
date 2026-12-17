import AVFoundation
import Foundation
import Observation

/// A streaming max-pool. The first bins cover 20 ms each at 48 kHz. When full,
/// adjacent bins combine in place, retaining both ends of even very long takes.
struct PeakEnvelope: Sendable {
    static let capacity = 512
    private(set) var framesPerBin = 960
    private(set) var frameCount = 0
    private(set) var bins: [Float] = []

    mutating func append(_ samples: [Float]) {
        samples.withUnsafeBufferPointer { append($0) }
    }

    mutating func append(_ samples: UnsafeBufferPointer<Float>) {
        var offset = 0
        while offset < samples.count {
            if frameCount % framesPerBin == 0 {
                if bins.count == Self.capacity {
                    for i in 0..<(Self.capacity / 2) {
                        bins[i] = max(bins[i * 2], bins[i * 2 + 1])
                    }
                    bins.removeLast(Self.capacity / 2)
                    framesPerBin *= 2
                }
                bins.append(0)
            }
            let count = min(samples.count - offset, framesPerBin - frameCount % framesPerBin)
            let index = bins.count - 1
            var peak = bins[index]
            for i in offset..<(offset + count) { peak = max(peak, abs(samples[i])) }
            bins[index] = min(1, peak)
            frameCount += count
            offset += count
        }
    }

}

struct MeterReading: Sendable {
    let envelope: PeakEnvelope
    let playedFrames: Int
    let queuedFrames: Int
    let finishedGenerating: Bool
    let released: Bool
    let firstPCM: Double
    let rms: Float
}

/// Follows actual render demand. Generation may overlap playback. A finished
/// file is the only source with pause and seek controls.
@MainActor @Observable final class TakeTransport {
    private(set) var playedSeconds: Double = 0
    private(set) var generatedSeconds: Double = 0
    private(set) var totalSeconds: Double?
    private(set) var isGenerating = false
    private(set) var isBuffering = false
    private(set) var isPlaying = false
    private(set) var isPaused = false
    private(set) var canSeek = false
    private(set) var label = "Ready to record"
    private(set) var peaks: [Float] = []
    private var framesPerBin = 960
    var level: Float {
        guard isPlaying, !peaks.isEmpty else { return 0 }
        return peaks[min(peaks.count - 1, Int(playedSeconds * 48_000) / framesPerBin)]
    }

    func begin() {
        playedSeconds = 0
        generatedSeconds = 0
        totalSeconds = nil
        isGenerating = false
        isBuffering = false
        isPlaying = false
        isPaused = false
        canSeek = false
        label = "Preparing"
        peaks = []
    }

    func update(_ reading: MeterReading) {
        let frames = reading.envelope.frameCount
        if frames == 0 { return }
        if generatedSeconds != Double(frames) / 48_000 {
            peaks = reading.envelope.bins
            framesPerBin = reading.envelope.framesPerBin
            generatedSeconds = Double(frames) / 48_000
        }
        playedSeconds = Double(min(frames, reading.playedFrames)) / 48_000
        totalSeconds = reading.finishedGenerating ? generatedSeconds : nil
        isGenerating = !reading.finishedGenerating
        isBuffering = isGenerating && reading.playedFrames > 0 && reading.queuedFrames == 0
        isPlaying = reading.released && reading.playedFrames > 0 && !isBuffering
        if isBuffering {
            label = "Buffering"
        } else if isPlaying {
            label = isGenerating ? "Generating and playing" : "Playing recording"
        } else {
            label = isGenerating ? "Generating audio" : "Preparing playback"
        }
    }

    func ready(_ envelope: PeakEnvelope, at seconds: Double = 0) {
        begin()
        guard envelope.frameCount > 0 else { label = "Ready to record"; return }
        framesPerBin = envelope.framesPerBin
        peaks = envelope.bins
        generatedSeconds = Double(envelope.frameCount) / 48_000
        totalSeconds = generatedSeconds
        canSeek = true
        position(seconds)
        label = "Take ready"
    }

    func position(_ time: Double) {
        guard canSeek, time.isFinite, let totalSeconds else { return }
        playedSeconds = min(totalSeconds, max(0, time))
    }

    func setFilePlayback(playing: Bool, paused: Bool, label: String) {
        isPlaying = playing
        isPaused = paused
        self.label = label
    }
}

/// An interruption also changes AVAudioPlayer.isPlaying to false. The delegate
/// distinguishes that from a natural ending, and a paused take stays loaded.
@MainActor final class PlaybackCompletion: NSObject, AVAudioPlayerDelegate {
    private(set) var finished: Bool?
    nonisolated func audioPlayerDidFinishPlaying(_ player: AVAudioPlayer, successfully flag: Bool) {
        Task { @MainActor [weak self] in self?.finished = flag }
    }
    nonisolated func audioPlayerDecodeErrorDidOccur(_ player: AVAudioPlayer, error: Error?) {
        Task { @MainActor [weak self] in self?.finished = false }
    }
}
