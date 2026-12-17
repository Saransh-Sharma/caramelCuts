// Adapted from Cloudy's Caramel-2, Apache 2.0. See LICENSE and NOTICE.
import Foundation

public struct CaramelError: LocalizedError, CustomStringConvertible {
    public let description: String
    public var errorDescription: String? { description }
    init(_ message: String) { description = message }
}

/// Caramel's BPE has no pre-tokenizer. Merges may cross word boundaries.
/// A pause is a boundary and restarts the SentencePiece-style leading space.
struct CaramelTokenizer {
    private struct File: Decodable {
        struct Model: Decodable { let vocab: [String: Int32]; let merges: [String] }
        struct Added: Decodable { let content: String; let id: Int32 }
        let model: Model
        let added_tokens: [Added]
    }
    private struct Merge {
        let rank: Int
        let result: Int32
    }
    private let alphabet: [Unicode.Scalar: Int32]
    private let byteFallback: [Int32]
    private let merges: [UInt64: Merge]
    private let specials: [String: Int32]
    static let maxPromptBytes = 32_768
    static let pauseIDs: [String: Int32] = ["<p:200>": 73442, "<p:500>": 73443, "<p:900>": 73444]
    private static let tones = [
        "normal": "",
        "thinking": "thoughtful and warm, speaking clearly with little pauses",
        "happy": "warm, smiling, cheerful tone",
        "excited": "joyful, warm and animated, speaking clearly at an easy pace",
        "serious": "serious, lower pitched, slow and restrained",
        "shout": "shouting loudly, projecting the voice over a long distance",
    ]
    private static func pair(_ a: Int32, _ b: Int32) -> UInt64 {
        UInt64(UInt32(bitPattern: a)) << 32 | UInt64(UInt32(bitPattern: b))
    }

    init(url: URL) throws {
        let file = try JSONDecoder().decode(File.self, from: Data(contentsOf: url))
        let vocab = file.model.vocab
        var alphabet = [Unicode.Scalar: Int32]()
        for (piece, id) in vocab where piece.unicodeScalars.count == 1 {
            alphabet[piece.unicodeScalars.first!] = id
        }
        self.alphabet = alphabet
        byteFallback = try (0...255).map {
            let byte = String(format: "<0x%02X>", $0)
            guard let id = vocab[byte] else { throw CaramelError("Missing tokenizer byte fallback \(byte).") }
            return id
        }
        var ranks = [UInt64: Merge]()
        ranks.reserveCapacity(file.model.merges.count)
        for (rank, entry) in file.model.merges.enumerated() {
            guard let space = entry.firstIndex(of: " ") else {
                throw CaramelError("Malformed tokenizer merge at rank \(rank).")
            }
            let left = String(entry[..<space])
            let right = String(entry[entry.index(after: space)...])
            guard let a = vocab[left], let b = vocab[right], let id = vocab[left + right] else {
                throw CaramelError("Missing token for merge at rank \(rank).")
            }
            ranks[Self.pair(a, b)] = Merge(rank: rank, result: id)
        }
        merges = ranks
        specials = Dictionary(file.added_tokens.map { ($0.content, $0.id) }, uniquingKeysWith: { a, _ in a })
    }

    /// Split around recognized tags only. An ordinary '<' remains part of the text.
    private func pieces(_ text: String, tags: [String: Int32], trim: Bool,
                        plain: (String) -> [Int32]) -> [Int32] {
        var output = [Int32]()
        var start = text.startIndex
        var cursor = start
        func flush(_ end: String.Index) {
            let chunk = String(text[start..<end])
            let value = trim ? chunk.trimmingCharacters(in: .whitespacesAndNewlines) : chunk
            if !value.isEmpty { output += plain(value) }
        }
        while let at = text[cursor...].firstIndex(of: "<") {
            if let (tag, id) = tags.first(where: { text[at...].hasPrefix($0.key) }) {
                flush(at)
                output.append(id)
                start = text.index(at, offsetBy: tag.count)
                cursor = start
            } else {
                cursor = text.index(after: at)
            }
        }
        flush(text.endIndex)
        return output
    }

    static func removingPauses(_ text: String) -> String {
        guard text.contains("<") else { return text }
        return pauseIDs.keys.reduce(text) { $0.replacingOccurrences(of: $1, with: " ") }
    }

    /// Check user input before appending the internal style prefix. Literal
    /// comparisons like "2 < 3" are fine. Unsupported SSML and model control
    /// tokens must never turn into a different pause or a hidden instruction.
    static func validateMarkup(_ text: String) throws {
        guard !text.unicodeScalars.contains(where: {
            ($0.properties.generalCategory == .control && !$0.properties.isWhitespace) ||
                $0 == "\u{FFFD}" || $0.properties.isBidiControl
        }) else {
            throw CaramelError("Remove invalid or hidden control characters before synthesizing.")
        }
        guard text.contains("<") else { return }
        let plain = removingPauses(text)
        let unsupported = #"<(?:\||/?[a-z][\w-]*(?:\s[^<>]*)?/?>)|<\s*/?p(?:ause)?\s*[:=\d]"#
        guard plain.range(of: unsupported, options: [.regularExpression, .caseInsensitive]) == nil else {
            throw CaramelError("Unsupported markup. Use <p:200>, <p:500> or <p:900> for pauses and type laughter or hesitations as words.")
        }
    }

    func encode(_ text: String, tone: String) throws -> [Int32] {
        guard let style = Self.tones[tone] else { throw CaramelError("Unknown tone \(tone).") }
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            throw CaramelError("Enter some text to synthesize.")
        }
        try Self.validateMarkup(text)
        let prompt = style.isEmpty ? text : "(\(style))\(text)"
        let cleaned = prompt.split(whereSeparator: \.isWhitespace).joined(separator: " ")
        guard cleaned.utf8.count <= Self.maxPromptBytes else { throw CaramelError("Split this passage into shorter sentences.") }
        let ids = pieces(cleaned, tags: Self.pauseIDs, trim: true) { chunk in
            pieces(chunk, tags: specials, trim: false, plain: encodePlain)
        }
        return [1] + ids + [101]
    }

    private func encodePlain(_ text: String) -> [Int32] {
        let normalized = "▁" + text.replacingOccurrences(of: " ", with: "▁")
        var tokens = [Int32]()
        for scalar in normalized.unicodeScalars {
            if let id = alphabet[scalar] { tokens.append(id) }
            else { tokens += scalar.utf8.map { byteFallback[Int($0)] } }
        }

        // A min-heap of eligible neighboring merges. The linked list makes updates local.
        struct Candidate: Comparable {
            let rank: Int
            let index: Int
            static func < (l: Self, r: Self) -> Bool { (l.rank, l.index) < (r.rank, r.index) }
        }
        let n = tokens.count
        var before = Array(-1..<(n-1))
        var after = Array(1...n)
        var heap = [Candidate]()
        func enqueue(_ i: Int) {
            guard i >= 0, after[i] < n, let merge = merges[Self.pair(tokens[i], tokens[after[i]])] else { return }
            heap.append(Candidate(rank: merge.rank, index: i))
            var child = heap.count - 1
            while child > 0 {
                let parent = (child - 1) / 2
                guard heap[child] < heap[parent] else { break }
                heap.swapAt(child, parent)
                child = parent
            }
        }
        for i in 0..<n { enqueue(i) }
        while !heap.isEmpty {
            heap.swapAt(0, heap.count - 1)
            let first = heap.removeLast()
            var parent = 0
            while parent * 2 + 1 < heap.count {
                var child = parent * 2 + 1
                if child + 1 < heap.count, heap[child+1] < heap[child] { child += 1 }
                guard heap[child] < heap[parent] else { break }
                heap.swapAt(child, parent)
                parent = child
            }
            let i = first.index, j = after[i]
            guard j < n, let merge = merges[Self.pair(tokens[i], tokens[j])], merge.rank == first.rank else { continue }
            tokens[i] = merge.result
            tokens[j] = -1
            after[i] = after[j]
            if after[i] < n { before[after[i]] = i }
            after[j] = n
            enqueue(before[i])
            enqueue(i)
        }
        return tokens.filter { $0 >= 0 }
    }
}
