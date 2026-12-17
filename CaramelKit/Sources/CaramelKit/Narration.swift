import Foundation

/// Live uses one unmodified prompt. Narration follows English sentences.
/// Script keeps each authored line together unless it exceeds the segment budget.
public enum CaramelTextMode: String, Sendable {
    case live, narration, script
}

extension CaramelEngine {
    /// Preflight an entire request before generating audio. No spoken words,
    /// pronunciation hints or punctuation are inserted, expanded or discarded.
    /// For a stream, call this on each complete, committed clause.
    public nonisolated static func speechSegments(_ text: String, mode: CaramelTextMode) throws -> [String] {
        try CaramelTokenizer.validateMarkup(text)
        if mode != .live, text.split(whereSeparator: \.isWhitespace).contains(where: { $0.count > SpeechText.maxCharacters }) {
            throw CaramelError("A single word or link exceeds 240 characters. Write out how it should sound or shorten it.")
        }
        let segments: [String]
        switch mode {
        case .live: segments = [text]
        case .narration: segments = narrationSegments(text)
        case .script: segments = scriptSegments(text)
        }
        guard !segments.isEmpty else { throw CaramelError("Enter some text to synthesize.") }
        for (index, segment) in segments.enumerated() {
            let plain = CaramelTokenizer.removingPauses(segment)
            // This is a script check, not language detection. Keep diacritics,
            // mixed names, typed numbers and English alongside emoji intact.
            guard plain.range(of: #"\p{Latin}"#, options: .regularExpression) != nil ||
                    (plain.contains(where: \.isNumber) && !plain.contains(where: \.isLetter)) else {
                throw CaramelError("Segment \(index + 1) needs English words or numbers. Pauses and symbols alone cannot be spoken.")
            }
            guard segment.utf8.count <= CaramelTokenizer.maxPromptBytes else {
                throw CaramelError("Segment \(index + 1) is too long. Use narration or split the passage into shorter lines.")
            }
        }
        return segments
    }

    /// Nonthrowing preview. Use speechSegments(_:mode:) before inference.
    public nonisolated static func narrationSegments(_ text: String) -> [String] {
        SpeechText.split(text, script: false)
    }

    /// Nonthrowing preview of authored beats, preserving short lines as written.
    public nonisolated static func scriptSegments(_ text: String) -> [String] {
        SpeechText.split(text, script: true)
    }
}

/// Split only between whitespace-delimited words. A period, slash, colon or
/// hyphen inside a URL, email address, time, decimal or code is never a cut.
/// A fixed set of rules keeps segment order and seed offsets stable across OSes.
private enum SpeechText {
    static let maxCharacters = 240
    static let maxWords = 32
    private static let prefixes: Set<String> = [
        "mr.", "mrs.", "ms.", "dr.", "prof.", "rev.", "hon.", "jr.", "sr.", "st.", "mt.",
        "gen.", "lt.", "capt.", "sgt.", "col.", "gov.", "sen.", "rep.", "dept.", "ave.",
        "fig.", "vol.", "vs.", "e.g.", "i.e.", "ph.d.", "u.s.", "u.k.",
        "jan.", "feb.", "mar.", "apr.", "jun.", "jul.", "aug.", "sep.", "sept.", "oct.", "nov.", "dec."
    ]
    private static let fillers: Set<String> = [
        "ah", "aha", "er", "erm", "ha", "haha", "hahaha", "heh", "huh", "hm", "hmm", "mm", "mhm",
        "oh", "uh", "um", "uhh", "umm"
    ]
    private static let timeSuffixes: Set<String> = [
        "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
        "gmt", "utc", "est", "edt", "cst", "cdt", "mst", "mdt", "pst", "pdt"
    ]
    private static let joiningWords: Set<String> = [
        "a", "an", "the", "my", "your", "our", "their", "its", "his", "her", "this", "that",
        "to", "of", "at", "by", "for", "from", "in", "on", "with", "into", "as"
    ]
    private static let conjunctions: Set<String> = [
        "and", "but", "or", "so", "yet", "when", "while", "because", "although", "before", "after", "if", "then"
    ]
    private static let quotesAndBrackets = CharacterSet(charactersIn: "\"'“”‘’()[]{}")
    private static let punctuation = CharacterSet.punctuationCharacters.union(.symbols)
    private enum Break: Int { case avoid, weak, word, connective, clause, sentence }

    private struct Word {
        let text: String
        let count: Int
        let end: String
        let bare: String
        let startsPause: Bool
        let endsPause: Bool

        init(_ text: String) {
            self.text = text
            count = text.count
            end = text.trimmingCharacters(in: quotesAndBrackets).lowercased()
            bare = text.trimmingCharacters(in: punctuation).lowercased()
            startsPause = CaramelTokenizer.pauseIDs.keys.contains { text.hasPrefix($0) }
            endsPause = CaramelTokenizer.pauseIDs.keys.contains { text.hasSuffix($0) }
        }

        func boundary(before next: Word) -> Break {
            if endsPause || next.startsPause || !next.text.contains(where: { $0.isLetter || $0.isNumber }) {
                return .avoid
            }
            if end.hasSuffix("...") || end.hasSuffix("…") || fillers.contains(bare) { return .avoid }
            if end.hasSuffix(".") {
                let letters = end.dropLast()
                let initial = letters.count == 1 && letters.first?.isLetter == true && letters != "i"
                let acronym = letters.contains(".") && letters.split(separator: ".").allSatisfy {
                    $0.count == 1 && $0.first?.isLetter == true
                }
                let time = end == "a.m." || end == "p.m."
                if prefixes.contains(end) || initial || (acronym && !time) ||
                    (end == "no." && next.text.first?.isNumber == true) ||
                    (time && timeSuffixes.contains(next.bare)) ||
                    ((time || end == "etc.") && next.text.first?.isLowercase == true) { return .avoid }
            }
            if let last = end.last, ".!?".contains(last) {
                // Quoted dialogue followed by its attribution belongs together.
                if let final = text.last, "\"'”’".contains(final), next.text.first?.isLowercase == true {
                    return .avoid
                }
                return .sentence
            }
            if let last = end.last, ",;:—–".contains(last) { return .clause }
            if joiningWords.contains(bare) || conjunctions.contains(bare) { return .weak }
            if conjunctions.contains(next.bare) { return .connective }
            return .word
        }
    }

    static func split(_ text: String, script: Bool) -> [String] {
        var segments = [String]()
        var words = [Word]()
        var hasLine = false
        func flush() {
            guard !words.isEmpty else { return }
            append(words, to: &segments, script: script)
            words.removeAll(keepingCapacity: true)
            hasLine = false
        }

        for line in text.split(omittingEmptySubsequences: false, whereSeparator: \.isNewline) {
            let parts = line.split(whereSeparator: \.isWhitespace)
            if parts.isEmpty {
                if !script { flush() } // A blank line starts a new paragraph.
                continue
            }
            // A pause by itself is not an utterance. Attach a standalone
            // pause line to the prior beat, or the first beat at the start.
            if script {
                let pauseOnly = line.contains("<") &&
                    CaramelTokenizer.removingPauses(String(line)).allSatisfy(\.isWhitespace)
                if !pauseOnly {
                    if hasLine { flush() }
                    hasLine = true
                }
            }
            for var part in parts {
                // Compatibility for display-only previews of very long tokens.
                // The throwing entry point always rejects these before synthesis.
                while var cut = part.index(part.startIndex, offsetBy: maxCharacters, limitedBy: part.endIndex),
                      cut < part.endIndex {
                    if let start = part[..<cut].suffix(6).lastIndex(of: "<"),
                       CaramelTokenizer.pauseIDs.keys.contains(where: { part[start...].hasPrefix($0) }) {
                        cut = start
                    }
                    words.append(Word(String(part[..<cut])))
                    part = part[cut...]
                }
                words.append(Word(String(part)))
            }
        }
        flush()
        return segments
    }

    private static func append(_ words: [Word], to output: inout [String], script: Bool) {
        var first = 0
        while first < words.count {
            var end = first, characters = 0
            var best = first, safe = first, bestKind = Break.avoid
            while end < words.count && end - first < maxWords {
                let size = characters + words[end].count + (end == first ? 0 : 1)
                guard size <= maxCharacters else { break }
                characters = size
                end += 1
                guard end < words.count else { break }
                let kind = words[end - 1].boundary(before: words[end])
                if kind == .sentence && !script { break }
                // Avoid tiny fragments at either end of a split wherever possible.
                guard kind != .avoid else { continue }
                safe = end
                if end - first >= 5, words.count - end >= 3, kind.rawValue >= bestKind.rawValue {
                    best = end
                    bestKind = kind
                }
            }
            let complete = end == words.count ||
                (!script && words[end - 1].boundary(before: words[end]) == .sentence)
            let split = best > first ? best : safe
            let cut = complete || split == first ? end : split
            output.append(words[first..<cut].map(\.text).joined(separator: " "))
            first = cut
        }
    }
}
