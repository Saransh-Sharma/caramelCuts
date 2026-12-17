import Foundation
import Testing
@testable import CaramelKit

private let models = URL(fileURLWithPath: #filePath)
    .deletingLastPathComponent().deletingLastPathComponent()
    .deletingLastPathComponent().deletingLastPathComponent()
    .appendingPathComponent("Models")

@Test func audioFormat() {
    #expect(CaramelEngine.sampleRate == 48_000)
    #expect(CaramelEngine.voices == ["caramel-2-female", "caramel-2-male"])
    #expect(CaramelEngine.tones == ["normal", "thinking", "happy", "excited", "serious", "shout"])
}

@Test func narrativeBoundaries() {
    let segments = CaramelEngine.narrationSegments("Hello there! This is our first test. Can you hear me?")
    #expect(segments == ["Hello there!", "This is our first test.", "Can you hear me?"])
    let long = Array(repeating: "sentence", count: 65).joined(separator: " ") + " <p:500> now."
    let parts = CaramelEngine.narrationSegments(long)
    #expect(parts.count > 1)
    #expect(parts.joined(separator: " ") == long)
    #expect(parts.allSatisfy { $0.split(separator: " ").count <= 32 })
    #expect(CaramelEngine.narrationSegments("  \n  ").isEmpty)
}

@Test(.enabled(if: FileManager.default.fileExists(atPath: models.appendingPathComponent("Original/tokenizer.json").path)))
func referenceTokenIDs() throws {
    let tokenizer = try CaramelTokenizer(url: models.appendingPathComponent("Original/tokenizer.json"))
    #expect(try tokenizer.encode("  One  \n<p:200> two! <p:500> <p:900>", tone: "normal") ==
            [1, 4502, 73442, 1939, 73, 73443, 73444, 101])
    #expect(try tokenizer.encode("Hey, um... I'm Caramel. This is actually my voice.", tone: "normal") ==
            [1, 28862, 59342, 14527, 72, 72, 72, 1417, 59361, 59335, 3684, 24373, 72, 1900, 1410, 4780, 1863, 10462, 72, 101])
    #expect(try tokenizer.encode("I can’t believe you remembered.", tone: "happy") ==
            [1, 1426, 59341, 2641, 59342, 2192, 9427, 59342, 34438, 2285, 19674, 59347, 59355,
             1571, 59550, 59323, 5842, 1449, 35145, 72, 101])
    #expect(try tokenizer.encode("🧑‍🚀", tone: "normal") == [1, 59320, 66774, 72217, 64718, 101])
    #expect(throws: CaramelError.self) { try tokenizer.encode("  ", tone: "normal") }
    #expect(throws: CaramelError.self) { try tokenizer.encode("Hello", tone: "unknown") }
}

@Test func invalidModelDirectory() {
    #expect(throws: (any Error).self) {
        try CaramelEngine(modelDirectory: models.appendingPathComponent("NotAModel"))
    }
}

#if os(macOS)
@Test(.enabled(if: FileManager.default.fileExists(atPath: models.appendingPathComponent("Balanced/Balanced-4/manifest.json").path)))
func packedStreamingIntegration() async throws {
    let engine = try CaramelEngine(modelDirectory: models.appendingPathComponent("Balanced/Balanced-4"))
    let text = "Hey, um... I'm Caramel. This is actually my voice."
    var reference = [Float]()
    for try await chunk in await engine.stream(text: text) {
        #expect(chunk.count == 15360 || chunk.count == 7680)
        reference.append(contentsOf: chunk)
    }
    let hitLimit = await engine.lastRunHitLimit
    #expect(!hitLimit)
    #expect(reference.count >= 5 * 15360)
    let finite = reference.allSatisfy(\.isFinite)
    #expect(finite)
    #expect(reference.contains(where: { abs($0) > 0.001 }))
    var early = [Float]()
    let stream = await engine.stream(text: text, earlyFirstChunk: true)
    // Deliberately let the producer encounter backpressure.
    try await Task.sleep(for: .seconds(2))
    for try await chunk in stream {
        if early.isEmpty { #expect(chunk.count == 7680) }
        early.append(contentsOf: chunk)
    }
    #expect(early.count == reference.count)
    let maxError = zip(early, reference).map { abs($0 - $1) }.max() ?? 1
    #expect(maxError < 0.001)

    let pending = await engine.stream(text: text)
    await engine.cancel()
    var cancelled = false
    do { for try await _ in pending {} }
    catch is CancellationError { cancelled = true }
    #expect(cancelled)

    let (input, producer) = AsyncStream<String>.makeStream()
    let output = await engine.narrate(clauses: input, voice: "caramel-2-male", tone: "happy")
    producer.yield("Hello, my friend.")
    var count = 0
    for try await chunk in output {
        count += 1
        if count == 1 {
            #expect(chunk.count == 7680)
            producer.yield("How are you?")
            producer.finish()
        }
    }
    #expect(count > 2)
}
#endif

@Test func scriptKeepsAuthoredBeats() {
    let a = "Ha! Wait, um... <p:500> did you really say that?"
    let b = "Oh. I... I had no idea. <p:200> Wow!"
    #expect(CaramelEngine.scriptSegments("  \(a)\r\n\n \t\(b)  ") == [a, b])
    #expect(CaramelEngine.scriptSegments("  \n \r\n ").isEmpty)
}

@Test func scriptSplitsLongBeatsAwayFromPauses() {
    let line = Array(repeating: "word", count: 31).joined(separator: " ") + " <p:900> right here."
    let parts = CaramelEngine.scriptSegments(line)
    #expect(parts.joined(separator: " ") == line)
    #expect(parts.count == 2)
    #expect(parts.last == "word <p:900> right here.")
    #expect(parts.allSatisfy { $0.count <= 240 && $0.split(separator: " ").count <= 32 })
    let token = String(repeating: "x", count: 501)
    let chunks = CaramelEngine.scriptSegments(token)
    #expect(chunks.joined() == token)
    #expect(chunks.allSatisfy { $0.count <= 240 })
}
