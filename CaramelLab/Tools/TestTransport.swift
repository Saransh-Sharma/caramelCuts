// swiftc -parse-as-library App/TakeTransport.swift Tools/TestTransport.swift -o .logs/test-transport
import Foundation

@main struct TransportTests {
    @MainActor static func main() {
        var audio = PeakEnvelope()
        let player = TakeTransport()
        precondition(player.peaks.isEmpty && !player.canSeek && player.totalSeconds == nil)
        audio.append([-0.875])
        audio.append(Array(repeating: 0, count: 47_999))
        precondition(audio.frameCount == 48_000 && audio.bins.count == 50)
        precondition(audio.bins[0] == 0.875 && audio.bins.dropFirst().allSatisfy { $0 == 0 })

        func snapshot(_ played: Int, queued: Int, released: Bool, complete: Bool) -> MeterReading {
            MeterReading(envelope: audio, playedFrames: played, queuedFrames: queued,
                finishedGenerating: complete, released: released, firstPCM: 123, rms: 0.5)
        }
        player.begin()
        player.update(snapshot(0, queued: 48_000, released: false, complete: false))
        precondition(player.generatedSeconds == 1 && player.isGenerating && !player.canSeek)
        precondition(player.playedSeconds == 0 && !player.isPlaying && player.totalSeconds == nil)
        player.position(0.9)
        precondition(player.playedSeconds == 0)
        player.update(snapshot(120, queued: 47_880, released: true, complete: false))
        precondition(player.isPlaying && player.isGenerating && player.level == 0.875)
        player.update(snapshot(24_000, queued: 0, released: true, complete: false))
        precondition(player.isBuffering && !player.isPlaying && player.level == 0)
        player.update(snapshot(24_000, queued: 24_000, released: true, complete: true))
        precondition(player.isPlaying && !player.isGenerating && !player.canSeek)
        precondition(player.playedSeconds == 0.5 && player.totalSeconds == 1)

        player.ready(audio, at: 1)
        precondition(player.canSeek && !player.isPlaying && player.playedSeconds == 1)
        player.position(-1)
        precondition(player.playedSeconds == 0)
        player.position(0.75)
        player.position(.nan)
        precondition(player.playedSeconds == 0.75)
        player.setFilePlayback(playing: false, paused: true, label: "Paused")
        precondition(player.isPaused && player.canSeek)
        player.position(20)
        precondition(player.playedSeconds == 1)

        // Cover more than the queue capacity with uneven chunk boundaries.
        let block = Array(repeating: Float(0), count: 15_360)
        for _ in 0..<240 { audio.append(block) }
        audio.append([-0.65])
        precondition(audio.frameCount == 48_000 + 240 * 15_360 + 1)
        precondition(audio.bins.count <= PeakEnvelope.capacity)
        precondition(audio.bins.first == 0.875 && audio.bins.last == 0.65)
        precondition(audio.bins.dropFirst().dropLast().allSatisfy { $0 == 0 })
        player.ready(audio)
        precondition(player.generatedSeconds > 77 && player.totalSeconds == player.generatedSeconds)
        player.begin()
        precondition(player.peaks.isEmpty && !player.isPaused && !player.isPlaying && !player.canSeek)
        print("PASS · peak bin compaction, silence, live/drain states and finalized transport")
    }
}
