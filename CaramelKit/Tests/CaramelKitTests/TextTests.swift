import Foundation
import Testing
@testable import CaramelKit

@Test func preservesLiveTextAndAuthoredBeats() throws {
    let original = "  Ha! Oh, um... <p:500> did you really say that?\r\nI... I had no idea.  "
    #expect(try CaramelEngine.speechSegments(original, mode: .live) == [original])
    #expect(try CaramelEngine.speechSegments(original, mode: .script) == [
        "Ha! Oh, um... <p:500> did you really say that?", "I... I had no idea."
    ])
    #expect(try CaramelEngine.speechSegments("Wait.\n<p:500>\nI remember.", mode: .script) == [
        "Wait. <p:500>", "I remember."
    ])
    #expect(try CaramelEngine.speechSegments("<p:900>\nWell, that was odd!", mode: .script) == [
        "<p:900> Well, that was odd!"
    ])
}

@Test func keepsEnglishPhrasesAndQuotedSpeechTogether() throws {
    let sentences = [
        "Dr. J. R. Brooks called at 3:05 p.m.",
        "She paid $19.99 for version 2.3.1.",
        "No.",
        "Order No. 47 arrived at 2 p.m. Monday.",
        "We slept well.",
        "Send it to sam.jones@example.org or open https://example.org/a.b?x=1.2&n=3.",
        "The U.S. Department of Energy replied.",
        "“You're joking!” she said.",
        "Ha! Ha ha, um... well, I... I thought you knew!",
        "Wait. <p:500> Are you sure?",
        "Okay.<p:200> I’m ready now."
    ]
    let prose = sentences.joined(separator: " ")
    #expect(try CaramelEngine.speechSegments(prose, mode: .narration) == sentences)
    #expect(CaramelEngine.narrationSegments("A single\nwrapped line\n\nNext paragraph") == [
        "A single wrapped line", "Next paragraph"
    ])
}

@Test func longClausesAndPausesRespectBudgets() throws {
    let clause = "That afternoon we spent a few minutes walking along the edge of the river,"
    let rest = "but by the time we had returned to the old bridge all the people who had been waiting for us were gone."
    let long = clause + " " + rest
    for mode in [CaramelTextMode.script, .narration] {
        #expect(try CaramelEngine.speechSegments(long, mode: mode) == [clause, rest])
        let text = Array(repeating: "word", count: 31).joined(separator: " ") + " <p:900> say it again."
        let parts = try CaramelEngine.speechSegments(text, mode: mode)
        #expect(parts.joined(separator: " ") == text)
        #expect(parts.last == "word <p:900> say it again.")
        #expect(parts.allSatisfy { $0.count <= 240 && $0.split(separator: " ").count <= 32 })
    }
}

@Test func reportsUnsupportedInputBeforeSpeakingAnySegment() throws {
    for invalid in ["", "  ", "...", "🧑‍🚀", "你好", "<p:500>", "<p:900><p:200>", "A\u{0000}B",
                    "Read <p:300> this.", "Read <p: 500> this.", "Read <p:500", "<P:500> yes",
                    "Try <s> now.", "<|tool_call|>Hi!", "<unk> text", "<break time=\"300ms\"/> Hi."] {
        #expect(throws: CaramelError.self) { try CaramelEngine.speechSegments(invalid, mode: .live) }
    }
    let url = "https://example.org/" + String(repeating: "q", count: 240)
    for mode in [CaramelTextMode.script, .narration] {
        #expect(throws: CaramelError.self) { try CaramelEngine.speechSegments("First.\nRead \(url)", mode: mode) }
        #expect(throws: CaramelError.self) { try CaramelEngine.speechSegments("First.\nRead <p:400> this.", mode: mode) }
    }
    let valid = "Résumer, Zoë 🧑‍🚀. 2 < 3 and 5 > 4. One<p:500>two."
    #expect(try CaramelEngine.speechSegments(valid, mode: .live) == [valid])
    #expect(try CaramelEngine.speechSegments("42", mode: .live) == ["42"])
    #expect(try CaramelEngine.speechSegments("We did it! 🎉", mode: .narration) == ["We did it! 🎉"])
}

@Test func deterministicSegmentationNeverDropsWords() throws {
    let words = ["Wait,", "well,", "I...", "I", "met", "Dr.", "Brooks", "at", "noon.", "<p:200>", "Ha!",
                 "The", "price", "was", "$1,234.56", "per", "box", "of", "six", "chocolates."]
    let prose = Array(repeating: words.joined(separator: " "), count: 45).joined(separator: " ")
    for mode in [CaramelTextMode.script, .narration] {
        let segments = try CaramelEngine.speechSegments(prose, mode: mode)
        #expect(segments.count > 20)
        #expect(segments.joined(separator: " ") == prose)
        #expect(segments.allSatisfy { !$0.hasSuffix("Dr.") && !$0.hasPrefix("<p:200>") && !$0.hasSuffix("<p:200>") })
        #expect(segments.allSatisfy { $0.count <= 240 && $0.split(separator: " ").count <= 32 })
        #expect(try CaramelEngine.speechSegments(prose, mode: mode) == segments)
    }
}

private let originalTokenizer = URL(fileURLWithPath: #filePath)
    .deletingLastPathComponent().deletingLastPathComponent()
    .deletingLastPathComponent().deletingLastPathComponent()
    .appendingPathComponent("Models/Original/tokenizer.json")

@Test(.enabled(if: FileManager.default.fileExists(atPath: originalTokenizer.path)))
func tokenizerRejectsInvalidMarkupWithoutChangingValidIDs() throws {
    let tokenizer = try CaramelTokenizer(url: originalTokenizer)
    #expect(try tokenizer.encode("One<p:200>two!<p:500><p:900>", tone: "normal") ==
        [1, 4502, 73442, 1939, 73, 73443, 73444, 101])
    #expect(try tokenizer.encode("🧑‍🚀", tone: "normal") == [1, 59320, 66774, 72217, 64718, 101])
    #expect(throws: CaramelError.self) { try tokenizer.encode("Here <p:400> now.", tone: "happy") }
    #expect(throws: CaramelError.self) { try tokenizer.encode("Here <|execute_start|> now.", tone: "happy") }
    #expect(throws: CaramelError.self) { try tokenizer.encode(String(repeating: "a", count: 32_769), tone: "normal") }
}


private let project = originalTokenizer.deletingLastPathComponent()
    .deletingLastPathComponent().deletingLastPathComponent()

@Test(.enabled(if: FileManager.default.fileExists(atPath: project.appendingPathComponent("Benchmarks/Corpus/evaluation.jsonl").path)))
func corpusPreservesEveryWrittenWord() throws {
    struct Prompt: Decodable {
        let text: String
        let mode: String?
    }
    let decoder = JSONDecoder()
    func check(_ prompt: Prompt, mode: CaramelTextMode) throws {
        let segments = try CaramelEngine.speechSegments(prompt.text, mode: mode)
        let expected = prompt.text.split(whereSeparator: \.isWhitespace)
        let actual = segments.joined(separator: " ").split(whereSeparator: \.isWhitespace)
        #expect(expected == actual)
        if mode == .script {
            #expect(segments.count == prompt.text.split(whereSeparator: \.isNewline).count)
        }
    }
    for split in ["calibration", "dev", "evaluation", "confirmation", "stress"] {
        let url = project.appendingPathComponent("Benchmarks/Corpus/\(split).jsonl")
        for row in try String(contentsOf: url, encoding: .utf8).split(whereSeparator: \.isNewline) {
            let prompt = try decoder.decode(Prompt.self, from: Data(row.utf8))
            let mode = try #require(CaramelTextMode(rawValue: prompt.mode ?? ""))
            try check(prompt, mode: mode)
        }
    }
    let scripts = project.appendingPathComponent("CaramelLab/LongScripts.json")
    if FileManager.default.fileExists(atPath: scripts.path) {
        for prompt in try decoder.decode([Prompt].self, from: Data(contentsOf: scripts)) {
            try check(prompt, mode: .script)
        }
    }
}
