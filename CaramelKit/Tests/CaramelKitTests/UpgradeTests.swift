import Foundation
import Testing
@testable import CaramelKit

@Test func rampsOnlyAtRealJoins() {
    let original = [Float](repeating: 0.8, count: 7680)
    var single = original
    CaramelEngine.taperJoin(&single, leading: false, trailing: false)
    #expect(single == original)
    var internalChunk = original
    CaramelEngine.taperJoin(&internalChunk, leading: true, trailing: true)
    #expect(internalChunk.first == 0 && internalChunk.last == 0)
    #expect(internalChunk[95...7584] == original[95...7584])
    #expect(zip(internalChunk.prefix(96), internalChunk.reversed().prefix(96)).allSatisfy { $0 == $1 })
}

#if os(macOS)
private let candidate = URL(fileURLWithPath: #filePath)
    .deletingLastPathComponent().deletingLastPathComponent()
    .deletingLastPathComponent().deletingLastPathComponent()
    .appendingPathComponent("Models/Balanced/Balanced-4D")

@Test(.enabled(if: FileManager.default.fileExists(atPath: candidate.appendingPathComponent("manifest.json").path)))
func validateBeforeFirstAudioAndProfileWholeScript() async throws {
    let engine = try CaramelEngine(modelDirectory: candidate)
    var chunks = 0
    do {
        let invalid = await engine.readScript(text: "This line is valid.\n<p:300>")
        for try await _ in invalid { chunks += 1 }
        Issue.record("Bad second line must fail the entire request.")
    } catch is CaramelError {}
    #expect(chunks == 0)
    var frames = 0
    for try await block in await engine.readScript(text: "Good morning.\nUm, is it ready?", profile: true) {
        if chunks == 0 { #expect(block.count == 7680) }
        frames += block.count
        chunks += 1
    }
    let segments = await engine.lastSegments
    #expect(segments.map(\.seed) == [697, 698])
    #expect(segments.map(\.frames).reduce(0, +) == frames)
    #expect(segments.allSatisfy { !$0.hitLimit })
    let snapshot = await engine.lastStageProfile
    let profile = try #require(snapshot)
    #expect(profile.segments == 2 && profile.chunks == chunks)
    #expect(profile.patches * 7680 == frames)
    #expect(profile.flowEvaluations == profile.patches * 6)
    #expect(profile.autoregressiveUpdates == profile.patches - profile.segments)
    #expect(profile.flowMs > 0 && profile.vocoderMs > 0 && profile.autoregressiveMs > 0 && profile.prefillMs > 0)
    for try await _ in await engine.stream(text: "Hello there.") {}
    let disabled = await engine.lastStageProfile
    #expect(disabled == nil)
}
#endif
