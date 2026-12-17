// Run with Tools/test_studio.sh against the built Release modules.
import Foundation
import AVFoundation

@main struct Probe {
    @MainActor static func main() async throws {
        guard ProcessInfo.processInfo.environment["CARAMEL_LAB_HOME"] != nil else { exit(2) }
        try Library.prepare()
        let catalog = BrandCatalog.editions
        precondition(catalog.count == 20)
        for item in catalog {
            precondition(BrandCatalog.resolve(item.id, hash: item.sha256) == item)
            precondition(BrandCatalog.resolve(item.id, hash: String(repeating: "0", count: 64)) == nil)
            precondition(BrandCatalog.resolve(item.id, hash: nil) == nil)
            let changed = Model(id: item.id, directory: Library.models, size: item.packageBytes + 1,
                                checksum: item.sha256, vocoder: "f16")
            precondition(!changed.recognized && changed.shortName == changed.id)
        }
        precondition(BrandCatalog.resolve("unknown", hash: catalog[0].sha256) == nil)
        let lab = Studio()
        let all = StudioScript.examples
        precondition(all.count == 32 && Set(all.map(\.id)).count == 32)
        for i in all.indices {
            lab.chooseScript(i)
            precondition(lab.script.id == all[i].id)
            lab.text = "  π☕️ \(i) <p:0.3>\n [laugh] \t"
            lab.mode = "narration"; lab.voice = "draft \(i)"; lab.tone = "x"
            lab.chooseScript(i)
            precondition(lab.isScriptEdited && lab.hasDraft(i))
        }
        for i in all.indices.reversed() {
            lab.chooseScript(i)
            let text = "  π☕️ \(i) <p:0.3>\n [laugh] \t"
            precondition(lab.text.utf8.elementsEqual(text.utf8) && lab.voice == "draft \(i)")
            lab.resetScript()
            precondition(lab.canUndoScriptReset && !lab.isScriptEdited && lab.text == all[i].text)
            lab.undoScriptReset()
            precondition(!lab.canUndoScriptReset && lab.isScriptEdited && lab.text == text)
            lab.clearScript()
            precondition(lab.canUndoScriptReset && lab.text.isEmpty)
            lab.undoScriptReset()
            precondition(lab.isScriptEdited && lab.text == text)
        }
        lab.chooseScript(-1); lab.chooseScript(100)
        precondition(lab.scriptIndex == 0)
        let a = Studio.reference("Original", "live"), b = Studio.reference("Balanced-4D", "live")
        let envelope = try PeakEnvelope.read(a)
        let referenceFile = try AVAudioFile(forReading: a)
        precondition(envelope.frameCount == Int(referenceFile.length) && envelope.bins.count <= PeakEnvelope.capacity)
        precondition((envelope.bins.max() ?? 0) > 0.05)
        let reference = try ListeningPair([a,b])
        let digest = try Model.checksumOf(reference.a.url)
        precondition(reference.a.digest == digest)
        lab.compare([a,b])
        while lab.running { try await Task.sleep(for: .milliseconds(10)) }
        precondition(lab.pair != nil && lab.heard.isEmpty && lab.revealedTake("A") == nil)
        lab.choose("A")
        precondition(lab.vote == nil)
        lab.newComparison()
        precondition(lab.pair == nil && lab.heard.isEmpty && lab.revealedTake("B") == nil)
        let missing = a.deletingLastPathComponent().appending(path: "SECRET-CANDIDATE.wav")
        lab.compare([a,missing])
        while lab.running { try await Task.sleep(for: .milliseconds(10)) }
        precondition(lab.message?.contains("SECRET-CANDIDATE") == false && lab.pair == nil)
        lab.message = nil
        lab.compare([a,b]); lab.stop()
        while lab.running { try await Task.sleep(for: .milliseconds(10)) }
        precondition(lab.pair == nil && lab.vote == nil && lab.heard.isEmpty && lab.status == "Stopped")
        print("PASS · 20 catalog identities, all 32 drafts, undo, PCM envelope, blind compare, vote gate, errors and immediate Stop")
    }
}
