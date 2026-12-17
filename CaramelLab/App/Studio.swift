import AVFoundation
import CryptoKit
import SwiftUI
import Observation
import CaramelKit

enum SectionID: String, CaseIterable, Identifiable {
    case play = "Studio", listen = "Compare", bench = "Benchmarks", library = "Models"
    var id: String { rawValue }
    var icon: String {
        switch self {
        case .play: "waveform"
        case .listen: "headphones"
        case .bench: "chart.bar.xaxis"
        case .library: "shippingbox"
        }
    }
}

/// Studio examples are deliberately independent from the scored evaluation corpus.
struct StudioScript: Identifiable {
    let title: String, group: String, voice: String, tone: String, text: String
    var id: String { title }
    var mode: String { (group == "Narration" || group == "Longer stories") ? "narration" : "live" }

    init(_ title: String, _ group: String, _ voice: String, _ tone: String, _ text: String) {
        self.title = title
        self.group = group
        self.voice = "caramel-2-" + voice
        self.tone = tone
        self.text = text
    }

    static let groups = ["Voice notes", "Outtakes", "Quiet moments", "Longer stories", "Conversation", "Expression", "Names and numbers", "Narration"]
    static let examples: [StudioScript] = [
        .init("Wrong car", "Voice notes", "female", "happy", """
            Okay, so, um... you know how you said you'd pick me up in a little white car?
            Well, I just got into one. <p:500> I put my bag down, buckled up, and said, "God, I'm starving."
            And this very sweet man goes, <p:200> "Yeah, me too. Where are we going?"
            Ha ha, oh my god, I didn't even look at him! <p:500> Anyway, I'm back outside the bakery.
            Could you, uh, maybe get out and wave when you get here? Please?
            """),
        .init("Save me a seat", "Voice notes", "male", "normal", """
            Hey, it's me. Uh, don't hang up, I know I said I'd be there ten minutes ago.
            I'm at the right cinema. <p:200> I'm just on the wrong side of this enormous building.
            There's a guy here selling phone cases who keeps pointing me towards a door marked staff only.
            Oh, hang on... <p:500> ha, he was right. I'm in the lobby.
            Do you still want the salty popcorn? Actually, you know what, I'll get both. Save me a seat on the end.
            """),
        .init("Sunday on the balcony", "Voice notes", "female", "thinking", """
            Listen. <p:500> Can you hear that little squeaky sound behind me? That's the swing on the balcony.
            Mum keeps saying she'll get somebody to oil it, and I keep, um... conveniently forgetting to call them.
            I sat out here this morning with my chai, and just for a second I was twelve again.
            You were on the other end, bouncing your knee, making the whole thing shake.
            Heh, you used to drive me absolutely mad. <p:500> I wish you were here doing it now.
            Anyway, give me a ring when you're up. There's something I want to ask you.
            """),
        .init("The emergency", "Voice notes", "male", "excited", """
            Right, before you listen to the other message, everybody's fine. <p:200> The dog's fine. The kitchen's fine.
            I came downstairs and there was this, uh, this awful banging sound coming from under the table.
            And I'm thinking, okay, something's got in through the back door. So I grab a broom.
            It's the dog. <p:500> He's got his head in an empty cereal box and he's walking backwards into the chairs.
            Ha ha, sorry, I know I shouldn't laugh. He looked so offended when I took it off.
            He's sitting on my foot now. <p:200> We're both having a little lie down.
            """),
        .init("Still recording", "Outtakes", "female", "happy", """
            Welcome back to the... <p:200> oh, wait. Sorry, can we do that again?
            I've just noticed you've been holding the microphone upside down for the last, what, twenty minutes?
            Ha, no, don't turn it around now! I want to know what we sound like.
            Go on, play a bit. <p:900> Oh, that's actually quite nice. You can hear the rain.
            You can also hear me opening that packet of biscuits incredibly slowly, trying to be quiet.
            Okay, um, let's keep the rain. <p:200> Maybe lose the bit where I ask you what day it is.
            """),
        .init("The airport wave", "Outtakes", "male", "happy", """
            You know that thing where somebody waves at you, and you wave back, and then you realize they're waving at the person behind you?
            I did that at the airport yesterday. <p:500> Except, uh, I was holding a big cardboard sign with his name on it.
            So I couldn't really turn the wave into, you know, fixing my hair or something.
            And the guy walks straight past me, hugs his wife, then comes back to read the sign.
            Ha ha, he goes, "I'm David too, if that helps." <p:200> It did, actually. Lovely bloke.
            """),
        .init("The wedding toast", "Outtakes", "female", "happy", """
            Hi, everyone. Um, I was told to keep this short, so I've left the other eleven pages under my chair.
            Relax, Dad. <p:500> Ha ha, look at his face. No, I'm kidding, there's only one page.
            When my sister first brought Ravi home, he spent half the afternoon fixing a loose handle on our fridge.
            And I remember thinking, wow, this guy really doesn't want to sit down and talk to us.
            Then I saw he'd fixed the little light inside as well. <p:200> She'd mentioned it once, weeks before.
            That's the bit I love about you, Ravi. You hear the small stuff. <p:500> Welcome to the family.
            """),
        .init("A cooking lesson", "Outtakes", "male", "normal", """
            Okay, turn the heat down a little. <p:200> A little more. Yeah, there you go.
            Now, when I said a clove of garlic, what did you think I meant?
            Oh, you put the whole thing in? <p:500> Ha ha, well, that explains why I could smell it from the lift.
            No, no, leave it. We'll make twice as much sauce and take some round to the neighbors.
            Actually, hang on. <p:200> Is that the second one you've got in your hand?
            Right. Um, we're gonna need a bigger pan. And possibly a few more neighbors.
            """),
        .init("I got the keys", "Quiet moments", "female", "excited", """
            Hey. <p:500> I'm standing in the middle of my new flat, and I keep saying things out loud just to hear the echo.
            Hello? <p:900> Ha, did you hear that? It's completely empty in here.
            The guy handed me the keys downstairs, and I, um... I had this whole little speech planned.
            You know, thank you for waiting, sorry about the paperwork, all of that.
            What came out was, "These are very shiny." <p:500> So, yeah. Good start.
            Anyway, there's a patch of sun on the kitchen floor about the size of a small table.
            I think that's where we'll have breakfast when you come over. How does Saturday sound?
            """),
        .init("An apology", "Quiet moments", "male", "serious", """
            Hey, um... I nearly sent you a text, but I didn't love how it sounded when I read it back.
            I keep thinking about last night. <p:500> You were halfway through telling me what happened, and I jumped in with a solution.
            And then, when you said you just wanted me to listen, I got a bit defensive.
            I... I do that sometimes. <p:500> I'm sorry. You shouldn't have had to ask twice.
            If you still feel like talking, I'm going to be home all evening.
            And if you don't, that's okay too. <p:200> I just wanted you to hear me say it.
            """),
        .init("A familiar voice", "Quiet moments", "female", "thinking", """
            I was looking for a recording of the boiler making that funny noise, and, um, I found an old message from Gran.
            It's eleven seconds long. <p:500> She's asking if I want anything from the shops.
            And then there's this little rustle, and she says, "Oh, hang on, I've rung the wrong one."
            You can hear her laughing at herself as she tries to hang up.
            I must've played it, I don't know, fifteen times this morning. <p:900> I'd forgotten how she said my name.
            Anyway, I'm sending it to you. <p:200> Turn it up a bit at the end.
            """),
        .init("First night home", "Quiet moments", "male", "thinking", """
            It's, uh, a quarter past three in the morning, and your mum's finally asleep.
            You're lying here on my chest with one tiny fist wrapped around the collar of my shirt.
            I tried to move you just now, and you made this little noise. <p:500> Heh, all right. Message received.
            The funny thing is, I spent months worrying I wouldn't know what to say to you.
            And now I've told you about the weather, the leaking tap, and every dog I had when I was little.
            So, um... <p:500> what else would you like to know? We've got some time.
            """),
        .init("The lost umbrella", "Longer stories", "female", "normal", """
            There's a green umbrella by my front door. It's been there for six years, and, uh, technically it belongs to a stranger.
            I was waiting for a bus in Pune when the sky went almost black. <p:200> You know that minute before the monsoon really starts?
            A woman next to me opened this enormous umbrella and pulled me under it by the elbow.
            We stood there for a while, shoulder to shoulder, watching the water climb up over the pavement.
            When her bus came, she pushed the handle into my hand. <p:500> I said, "Wait, how do I get this back to you?"
            And she laughed and said, "Oh, just give it to the next idiot who goes out without one."
            Ha, well, I tried. <p:200> The next idiot was my brother, and he brought it straight back.
            So if it's raining when you leave tonight, take the green one. And, please, don't bring it back.
            """),
        .init("The late train", "Longer stories", "male", "normal", """
            The last train out of the city used to stop at our station for exactly forty seconds.
            My dad knew that because, well, he'd timed it. <p:500> Several times, actually, with the little stopwatch he used for boiling eggs.
            On Friday nights we'd stand halfway down the platform with a paper bag of hot samosas.
            My sister would lean out of the second carriage, grab the bag and hand us a bundle of washing.
            She was at college two stops further up the line. <p:200> This was her idea of coming home for the weekend.
            One night the train stopped, the doors opened, and out she stepped with two suitcases and a tiny, furious kitten.
            Dad looked down at his watch. <p:900> "Well," he said, "you've got twenty-three seconds to explain the cat."
            Heh, she didn't manage it. <p:500> That cat slept on his pillow for the next fourteen years.
            """),
        .init("The borrowed piano", "Longer stories", "female", "thinking", """
            The first time I heard somebody playing the piano upstairs, I was, um, putting price stickers on a box of secondhand books.
            It was a Thursday, just before six. <p:200> I remember because I was already wearing my coat.
            Whoever it was kept getting stuck on the same four notes. They'd stop, take a breath, and go right back to the beginning.
            After about ten minutes, I caught myself whispering, "Come on, come on, you've got it."
            And then they did. <p:500> They got it exactly right, and I clapped. Just once, quite loudly.
            The music stopped. <p:900> A woman's voice came down through the ceiling and said, "Oh, thank goodness. I thought you'd gone home."
            Ha ha, apparently she'd been trying to play me happy birthday. <p:200> My birthday was in March.
            It was November. She said she'd needed a bit more practice than she'd expected.
            """),
        .init("Last call on the radio", "Longer stories", "male", "serious", """
            Every night, just before midnight, my father would push back his chair, lean into the microphone, and say the same four words.
            "Good night, safe passage." <p:500> Then he'd switch off the radio, wash out his mug and come upstairs.
            I asked him once who he was talking to. He shrugged and said, "Oh, anybody who's still out there, I suppose."
            On his last night at the lighthouse, he let me sit beside him and watch the little green needle on the dial.
            He said his four words. <p:900> And just as he reached for the switch, somebody answered.
            "Good night, Frank." <p:500> Then another voice came through, a little fainter, and another after that.
            Fishing boats, mostly. A couple of ferries. Someone who sounded, uh, a very long way from home.
            Dad sat there with his hand on the switch until the room went quiet again. <p:500> His tea was stone cold.
            """),
        .init("Coffee break", "Conversation", "female", "normal", "Hey, I made coffee. Want to sit outside for a minute?"),
        .init("On my way", "Conversation", "male", "normal", "I'm just around the corner. Can you see the blue umbrella?"),
        .init("A little favor", "Conversation", "female", "thinking", "Could you, um, hold this for a second? I think my keys are in here."),
        .init("Change of plans", "Conversation", "male", "happy", "Actually, let's walk. The rain's finally stopped."),
        .init("The surprise", "Expression", "female", "excited", "Wait, wait. <p:200> You got us front row seats?"),
        .init("Finding the words", "Expression", "male", "thinking", "I... I thought I'd know what to say. <p:500> Give me a minute."),
        .init("A long pause", "Expression", "female", "serious", "I opened the envelope. <p:900> There was nothing inside."),
        .init("Across the park", "Expression", "male", "shout", "Hey, over here! By the big oak tree!"),
        .init("Three names", "Names and numbers", "female", "normal", "Mira, could you ask Arjun and Zoe to meet us at the library?"),
        .init("Platform change", "Names and numbers", "male", "serious", "The eight forty-five train to Brighton now leaves from platform thirteen."),
        .init("The receipt", "Names and numbers", "female", "normal", "Two teas and a slice of cake came to twelve dollars and fifty cents."),
        .init("Booking code", "Names and numbers", "male", "normal", "Your booking code is K, R, seven, zero, nine. <p:500> I'll say it again. K, R, seven, zero, nine."),
        .init("The bookshop", "Narration", "female", "thinking", "At the back of the bookshop, a narrow staircase curled out of sight. Every Thursday, a little before closing time, someone upstairs started playing the piano. Nobody had ever seen a piano go up those stairs."),
        .init("After the storm", "Narration", "male", "normal", "By morning, the tide had drawn a thin line of shells across the beach. A boy in red boots followed it all the way to the pier. His father followed the trail of tiny footprints."),
        .init("Kitchen science", "Narration", "female", "happy", "Cut an apple in half and leave it on the counter. Before long, the pale flesh begins to turn brown. A squeeze of lemon juice slows that change, which is why it works so well in a fruit salad."),
        .init("The last broadcast", "Narration", "male", "serious", "For thirty years, the lighthouse keeper had signed off with the same four words. <p:500> Good night, safe passage. Tonight, for the first time, a voice on the radio answered him.")
    ]
}

/// Only this identity-free summary is published to the comparison controls.
struct BlindPair {
    let target: Double
}

struct RevealedTake {
    let file: String
    let source: String
    let modelID: String?
    let manifest: String?
    let steps: Int?
}

struct Vote: Codable {
    let date: Double, fileA: String, fileB: String, lufsA: Double, lufsB: Double
    let targetLufs: Double, preference: String
    var judgements: [String: String]?
}

struct TakeRecord: Codable {
    let model: String, manifest: String, file: String, voice: String, tone: String, mode: String
    let seed: Int, steps: Int, schedule: String, scriptHash: String
    let metrics: AudioMetrics
    let modelLoadMs: Double
    let requestToAudibleMs: Double?
    let preparedInAdvance: Bool
    let segments: [CaramelSegment]
}

@MainActor @Observable
final class Studio {
    var tab: SectionID = .play
    var models: [Model] = []
    var selected = ""
    var model: Model? { models.first { $0.id == selected } }
    #if os(iOS)
    var playback = PlaybackPolicy.buffered
    #else
    var playback = PlaybackPolicy.adaptive
    #endif
    var schedule = FlowSchedule.reference
    var prepared = ""
    private var warmedKey = ""
    private var preparationKey: String { "\(selected)/\(voice)/\(schedule.steps(mode))" }
    var preparedForSelection: Bool { warmedKey == preparationKey && activeModelID == selected }
    var judgements: [String: String] = [:]
    var lastReportURL: URL?
    var lastLoadMs: Double = 0
    var lastWaitMs: Double?
    private var progressID: UUID?
    static let criteria = ["Correct words", "Pauses and rhythm", "Expression and laughter", "Fewer glitches"]
    var mode = "live"
    var voice = "caramel-2-female"
    var tone = StudioScript.examples[0].tone
    var seed = 697
    private(set) var scriptIndex = 0
    var script: StudioScript { StudioScript.examples[scriptIndex] }
    var text = StudioScript.examples[0].text
    var lastTakeModel = ""
    var lastTakeID: String? { previousTake?.model }
    var lastTakeManifest: String? { previousTake?.manifest }
    var lastTakeSteps: Int? { previousTake?.steps }
    var lastTakeVoice: String? { previousTake?.voice }
    var lastTakeOpening: Bool { previousTake?.opening ?? false }

    private struct Take {
        let text: String, mode: String, tone: String, voice: String, model: String
        let seed: Int, steps: Int, url: URL
        let manifest: String, opening: Bool, digest: String?
        var identity: RevealedTake {
            RevealedTake(file: url.lastPathComponent, source: "This device", modelID: model, manifest: manifest, steps: steps)
        }
    }
    private var previousTake: Take?
    private var matchedIdentities: [URL: Take] = [:]
    private(set) var matchedTakes: [URL] = []
    var wordCount: Int {
        text.split(whereSeparator: \.isWhitespace).filter { !$0.hasPrefix("<p:") }.count
    }
    var previewLine: String? {
        let lines = CaramelEngine.scriptSegments(text)
        return lines.count > 1 ? lines.first : nil
    }
    static let referenceIDs = ["Balanced-4D", "Lite-Adaptive", "Balanced-5"]
    static func reference(_ id: String, _ sample: String) -> URL {
        Library.home.appending(path: "Reference").appending(path: id + "__" + sample + ".wav")
    }
    var hasReference: Bool {
        FileManager.default.fileExists(atPath: Self.reference("Original", "live").path)
    }
    func compareLastTakes() {
        guard !running, matchedTakes.count == 2 else { return }
        tab = .listen
        compare(matchedTakes)
    }

    // Browsing stays local to the chooser. Committing a choice stores the
    // previous draft in memory, including leading/trailing whitespace and cues.
    private struct Draft: Equatable {
        let text: String, voice: String, tone: String, mode: String
        init(_ script: StudioScript) {
            text = script.text; voice = script.voice; tone = script.tone; mode = script.mode
        }
        @MainActor init(_ lab: Studio) {
            text = lab.text; voice = lab.voice; tone = lab.tone; mode = lab.mode
        }
    }
    private var drafts: [String: Draft] = [:]
    private var resetUndo: [String: (before: Draft, after: Draft)] = [:]
    var isScriptEdited: Bool { Draft(self) != Draft(script) }
    var canUndoScriptReset: Bool { resetUndo[script.id]?.after == Draft(self) }

    func scriptPreview(_ index: Int) -> String {
        guard StudioScript.examples.indices.contains(index) else { return "" }
        if index == scriptIndex { return text }
        let target = StudioScript.examples[index]
        return drafts[target.id]?.text ?? target.text
    }

    func hasDraft(_ index: Int) -> Bool {
        guard StudioScript.examples.indices.contains(index) else { return false }
        if index == scriptIndex { return isScriptEdited }
        let target = StudioScript.examples[index]
        guard let saved = drafts[target.id] else { return false }
        return saved != Draft(target)
    }

    private func restore(_ draft: Draft) {
        text = draft.text; voice = draft.voice; tone = draft.tone; mode = draft.mode
    }

    func chooseScript(_ index: Int) {
        guard !running, index != scriptIndex, StudioScript.examples.indices.contains(index) else { return }
        drafts[script.id] = isScriptEdited ? Draft(self) : nil
        scriptIndex = index
        restore(drafts[script.id] ?? Draft(script))
    }

    func clearScript() {
        guard !running, !text.isEmpty else { return }
        let before = Draft(self)
        text = ""
        resetUndo[script.id] = (before, Draft(self))
    }

    func resetScript() {
        guard !running, isScriptEdited else { return }
        resetUndo[script.id] = (Draft(self), Draft(script))
        restore(Draft(script))
    }

    func undoScriptReset() {
        guard !running, canUndoScriptReset, let undo = resetUndo.removeValue(forKey: script.id) else { return }
        restore(undo.before)
    }

    var task: Task<Void, Never>?
    var running: Bool { task != nil }
    var status = ""
    var fraction = 0.0
    var message: String?
    let transport = TakeTransport()
    var waveform: [Float] { transport.peaks }
    @ObservationIgnored private var savedEnvelope = PeakEnvelope()
    @ObservationIgnored private var filePlayer: AVAudioPlayer?
    private(set) var sampleURL: URL?
    var isReplaying: Bool { busy == "replay" }
    var playingSample: Bool { busy == "sample" }
    var metrics: AudioMetrics?
    var audioURL: URL?
    var suite = Suite.quick
    var reports: [Report] = []
    var recording: AudioProgress?
    @ObservationIgnored private var listeningPair: ListeningPair?
    @ObservationIgnored private var identities: [String: RevealedTake] = [:]
    private(set) var pair: BlindPair?
    private(set) var vote: Vote?
    private(set) var voteURL: URL?
    private(set) var heard: Set<String> = []
    private(set) var playing = ""
    private(set) var comparisonProgress: Double = 0
    var busy: String = ""
    var activeModelID: String?
    @ObservationIgnored private var engine: CaramelEngine?
    @ObservationIgnored private var started = false

    func start() {
        guard !started else { return }
        started = true
        do { try Library.prepare() } catch { message = error.localizedDescription; return }
        let env = ProcessInfo.processInfo.environment
        if let job = env["CARAMEL_JOB"], job.range(of: "^[A-Za-z0-9_-]{1,100}$", options: .regularExpression) != nil {
            tab = .bench
            perform("benchmark") { [self] in try await automate(env, job: job) }
        } else {
            refresh()
        }
    }

    func refresh() {
        models = Library.installed()
        reports = Report.history()
        if !models.contains(where: { $0.id == selected }) {
            let saved = UserDefaults.standard.string(forKey: "selected")
            let candidates = [saved, "Balanced-4D", "Balanced-5", "Lite-Adaptive", "Balanced-4", "Lite-4", "Studio-6"].compactMap { $0 }
            selected = candidates.first { id in models.contains { $0.id == id } }
                ?? models.first { !$0.fragile }?.id ?? models.first?.id ?? ""
        }
    }

    func select(_ model: Model) {
        if model.id != selected && (isReplaying || playingSample || busy == "listen") { stop() }
        if running && !["import", "replay", "sample", "listen"].contains(busy) { return }
        if activeModelID != model.id { unload() }
        selected = model.id
        UserDefaults.standard.set(selected, forKey: "selected")
    }

    func unload() {
        if engine != nil {
            prepared = ""; warmedKey = ""
            engine = nil
            activeModelID = nil
            CaramelEngine.clearCache()
        }
    }

    private func perform(_ purpose: String, hasStartedWork: Bool = false, _ action: @MainActor @escaping () async throws -> Void) {
        guard task == nil else { return }
        busy = purpose
        status = "Preparing"
        fraction = 0
        task = Task { @MainActor in
            #if os(iOS)
            UIApplication.shared.isIdleTimerDisabled = true
            #endif
            defer {
                #if os(iOS)
                UIApplication.shared.isIdleTimerDisabled = false
                #endif
                progressID = nil
                task = nil; busy = ""; playing = ""; sampleURL = nil; recording = nil
                comparisonProgress = 0
            }
            do {
                // A prestarted request must always enter its cancellation
                // handler and join the worker, even after an immediate Stop.
                if !hasStartedWork { try Task.checkCancellation() }
                try await action()
            } catch {
                if Task.isCancelled || error is CancellationError {
                    status = "Stopped"
                } else {
                    // Never expose an underlying AVFoundation error containing
                    // a candidate's URL or filename during blind listening.
                    message = purpose == "listen"
                        ? (error as? LabError)?.errorDescription ?? "Unable to play this pair. Check both WAV files and your audio output."
                        : error.localizedDescription
                    status = "Unable to complete"
                }
            }
        }
    }

    func stop() {
        progressID = nil
        filePlayer?.stop()
        task?.cancel()
        if busy == "prepare" || busy == "speak" || busy == "benchmark" {
            if let engine { Task { await engine.cancel() } }
        }
    }

    func install(_ source: URL) {
        perform("import") { [self] in
            status = "Copying and verifying files"
            let job = Task.detached(priority: .userInitiated) { try Model.install(source) }
            let info = try await withTaskCancellationHandler { try await job.value } onCancel: { job.cancel() }
            refresh(); select(info); tab = .play
        }
    }

    func remove(_ model: Model) {
        guard !running else { return }
        if model.id == activeModelID { unload() }
        do { try FileManager.default.removeItem(at: model.directory); refresh() }
        catch { message = error.localizedDescription }
    }

    private func obtain(_ model: Model) async throws -> CaramelEngine {
        if activeModelID == model.id, let engine { return engine }
        unload()
        status = "Loading \(model.shortName)"
        let loaded = try await loadEngine(model)
        try Task.checkCancellation()
        engine = loaded
        activeModelID = model.id
        return loaded
    }

    /// Warm both the single-patch and paired vocoder paths. This is an explicit
    /// user operation, never counted as a cold launch or a timed trial.
    func prepareVoice() {
        guard let model, !running else { return }
        let steps = schedule.steps(mode), speaker = voice, key = preparationKey
        perform("prepare") { [self] in
            let engine = try await obtain(model)
            status = "Preparing voice"
            let start = labClock()
            let stream = await engine.stream(text: "Hello there.", voice: speaker,
                                             steps: steps, earlyFirstChunk: true)
            for try await _ in stream { try Task.checkCancellation() }
            try Task.checkCancellation()
            guard await !engine.lastRunHitLimit else { throw LabError("Warm-up hit the generation limit.") }
            warmedKey = key
            prepared = String(format: "%@ · %d steps prepared in %.2f s", model.shortName, steps, millis(start) / 1000)
            status = "Ready"
        }
    }

    /// The producer only updates a bounded envelope. Playback is observed at
    /// 15 Hz independently of chunk arrivals, including full-buffer playback,
    /// spill-to-disk, underruns and the drain after the last generated chunk.
    private func observe(_ meter: StudioMeter, token: UUID, comparisonFrames: Int? = nil) -> Task<Void, Never> {
        Task { @MainActor [weak self] in
            while !Task.isCancelled, let self, self.progressID == token {
                let reading = meter.read()
                if let count = comparisonFrames {
                    self.comparisonProgress = min(1, Double(reading.playedFrames) / Double(max(1, count)))
                } else if reading.envelope.frameCount > 0 {
                    self.transport.update(reading)
                    let state = AudioProgress(rms: reading.rms, seconds: self.transport.generatedSeconds,
                        ttfa: reading.firstPCM, queueMs: Double(reading.queuedFrames) / 48, rendering: !reading.released)
                    if self.recording?.seconds != state.seconds || self.recording?.rendering != state.rendering {
                        self.recording = state
                    }
                    if self.status != self.transport.label { self.status = self.transport.label }
                }
                try? await Task.sleep(for: .milliseconds(67))
            }
        }
    }

    func speak(openingOnly: Bool = false) {
        guard !running, let model else { return }
        let prompt = Trial(id: "studio", text: (openingOnly ? previewLine ?? text : text).trimmingCharacters(in: .whitespacesAndNewlines), mode: mode, tone: tone, category: "custom").applying(schedule)
        let readVoice = voice, useSeed = seed, policy = playback, scheduleName = schedule.rawValue
        // Exercise the actual UI, WAV writer and render queue in local tests.
        // Muting affects the output samples only, never the saved file or a job.
        let muted = ProcessInfo.processInfo.environment["CARAMEL_UI_MUTE"] == "1"
        let requested = labClock(), preparedEarlier = preparedForSelection
        let file = Library.audio.appending(path: "\(model.id)-\(prompt.steps)steps-\(UUID().uuidString).wav")
        let sidecar = file.deletingPathExtension().appendingPathExtension("json")
        let meter = StudioMeter()
        // SwiftUI may spend several hundred milliseconds updating controls
        // for the previous take. Start a loaded engine before invalidating
        // those views. Only immutable inputs and the locked meter cross over.
        let startAudio: @Sendable (CaramelEngine) -> Task<(AudioMetrics, Double), Error> = { engine in
            Task.detached(priority: .userInitiated) {
                let delay = millis(requested)
                let metrics = try await Speech.synthesize(engine: engine, prompt: prompt, voice: readVoice,
                    seed: useSeed, file: file, muted: muted, buffered: policy == .buffered,
                    progressive: policy == .adaptive, meter: meter)
                return (metrics, delay)
            }
        }
        let cached = activeModelID == model.id ? engine : nil
        let pending = cached.map(startAudio)
        perform("speak", hasStartedWork: pending != nil) { [self] in
            let token = UUID()
            progressID = token
            let oldPosition = transport.playedSeconds
            transport.begin()
            var published = false
            defer {
                if !published { transport.ready(savedEnvelope, at: oldPosition) }
            }
            let engine: CaramelEngine
            let loadStart = labClock()
            if let cached { engine = cached } else { engine = try await obtain(model) }
            let loadMs = cached == nil ? millis(loadStart) : 0
            status = "Generating audio"
            let updates = observe(meter, token: token)
            defer {
                updates.cancel()
                if !published {
                    try? FileManager.default.removeItem(at: file)
                    try? FileManager.default.removeItem(at: sidecar)
                }
            }
            let worker = pending ?? startAudio(engine)
            let (result, beforeAudioMs) = try await withTaskCancellationHandler {
                try await worker.value
            } onCancel: { worker.cancel() }
            try Task.checkCancellation()
            let textHash = SHA256.hash(data: Data(prompt.text.utf8)).map { String(format: "%02x", $0) }.joined()
            let waitMs = result.estimatedAudibleMs.map { beforeAudioMs + $0 }
            let segments = await engine.lastSegments
            // Capture provenance after the measured run. A later replacement
            // in the shared Documents directory must lose its trusted label.
            let hash = Task.detached(priority: .userInitiated) { try? Model.checksumOf(file) }
            let digest = await withTaskCancellationHandler { await hash.value } onCancel: { hash.cancel() }
            try Task.checkCancellation()
            guard progressID == token else { throw CancellationError() }
            try Library.save(TakeRecord(model: model.id, manifest: model.checksum, file: file.lastPathComponent,
                voice: readVoice, tone: prompt.tone, mode: prompt.mode, seed: useSeed, steps: prompt.steps,
                schedule: scheduleName, scriptHash: textHash, metrics: result, modelLoadMs: loadMs,
                requestToAudibleMs: waitMs, preparedInAdvance: preparedEarlier, segments: segments), to: sidecar)

            // Commit every visible field together. A failed or cancelled attempt
            // cannot replace an earlier recording, export, comparison or label.
            let recorded = Take(text: prompt.text, mode: prompt.mode, tone: prompt.tone, voice: readVoice,
                                model: model.id, seed: useSeed, steps: prompt.steps, url: file,
                                manifest: model.checksum, opening: openingOnly, digest: digest)
            matchedTakes = []
            matchedIdentities = [:]
            if let prior = previousTake,
               (prior.model != model.id || prior.manifest != model.checksum || prior.steps != prompt.steps),
               prior.text == recorded.text, prior.mode == recorded.mode, prior.tone == recorded.tone,
               prior.voice == readVoice, prior.seed == useSeed, FileManager.default.fileExists(atPath: prior.url.path) {
                matchedTakes = [prior.url, file]
                matchedIdentities = [prior.url: prior, file: recorded]
            }
            previousTake = recorded
            lastTakeModel = model.shortName + " · \(prompt.steps) steps" + (openingOnly ? " · Opening" : "")
            lastReportURL = sidecar
            lastLoadMs = loadMs
            lastWaitMs = waitMs
            audioURL = file
            metrics = result
            savedEnvelope = meter.read().envelope
            transport.ready(savedEnvelope, at: result.audioSeconds)
            status = "Ready"
            published = true
        }
    }

    func replay() {
        guard !running, let audioURL else { return }
        playFile(audioURL, sample: false)
    }

    func playSample(_ url: URL) {
        guard !running else { return }
        playFile(url, sample: true)
    }

    private func playFile(_ url: URL, sample: Bool) {
        let oldPosition = transport.playedSeconds
        perform(sample ? "sample" : "replay") { [self] in
            var ended = false
            defer {
                filePlayer?.stop()
                filePlayer = nil
                if sample { transport.ready(savedEnvelope, at: oldPosition) }
                else {
                    transport.position(ended ? transport.totalSeconds ?? 0 : 0)
                    transport.setFilePlayback(playing: false, paused: false, label: ended ? "Take ready" : "Stopped")
                }
            }
            if sample {
                sampleURL = url
                transport.begin()
                let read = Task.detached(priority: .userInitiated) { try PeakEnvelope.read(url) }
                let envelope = try await withTaskCancellationHandler { try await read.value } onCancel: { read.cancel() }
                try Task.checkCancellation()
                transport.ready(envelope)
            }
            #if os(iOS)
            let session = AVAudioSession.sharedInstance()
            try session.setCategory(.playback, mode: .default, options: [.mixWithOthers])
            try session.setActive(true)
            #endif
            let player = try AVAudioPlayer(contentsOf: url)
            let completion = PlaybackCompletion()
            player.delegate = completion
            filePlayer = player
            let position = transport.playedSeconds
            if !sample && position > 0 && position < player.duration - 1.0 / 48_000 {
                player.currentTime = position
            }
            guard player.play() else { throw LabError("Playback failed.") }
            status = sample ? "Playing example" : "Replaying take"
            transport.position(player.currentTime)
            transport.setFilePlayback(playing: true, paused: false, label: status)
            var interrupted = 0
            while completion.finished == nil {
                try Task.checkCancellation()
                if !transport.isPaused {
                    transport.position(player.currentTime)
                    interrupted = player.isPlaying ? 0 : interrupted + 1
                    if interrupted > 5 { throw LabError("Playback was interrupted. Check your audio output.") }
                }
                try await Task.sleep(for: .milliseconds(67))
            }
            try Task.checkCancellation()
            guard completion.finished == true else { throw LabError("Unable to finish playing the recording.") }
            ended = true
            status = "Ready"
        }
    }

    func toggleReplay() {
        guard isReplaying || playingSample else { replay(); return }
        guard let player = filePlayer, transport.canSeek, task?.isCancelled != true else { return }
        if transport.isPaused {
            if player.currentTime >= player.duration - 1.0 / 48_000 { player.currentTime = 0 }
            guard player.play() else { stop(); message = "Unable to resume playback."; return }
            status = playingSample ? "Playing example" : "Replaying take"
            transport.setFilePlayback(playing: true, paused: false, label: status)
        } else if player.isPlaying {
            player.pause()
            transport.position(player.currentTime)
            status = "Paused"
            transport.setFilePlayback(playing: false, paused: true, label: status)
        }
    }

    func seek(to seconds: Double) {
        guard seconds.isFinite, transport.canSeek, let total = transport.totalSeconds,
              !running || isReplaying || playingSample else { return }
        let position = max(0, min(seconds, total))
        if let player = filePlayer {
            player.currentTime = min(position, max(0, player.duration - 1.0 / 48_000))
        }
        transport.position(position)
    }

    func newComparison() {
        guard !running else { return }
        listeningPair = nil
        pair = nil
        identities = [:]
        heard = []
        vote = nil
        voteURL = nil
        judgements = [:]
    }

    private struct ReferenceIdentity: Decodable {
        let modelID: String, manifest: String, steps: Int
    }

    private static let references: [String: ReferenceIdentity] = {
        guard let url = Bundle.main.url(forResource: "ReferenceDigests", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let references = try? JSONDecoder().decode([String: ReferenceIdentity].self, from: data)
        else { return [:] }
        return references
    }()

    private func identity(_ clip: ListeningPair.Clip) -> RevealedTake {
        if let digest = clip.digest {
            if let trusted = matchedIdentities[clip.url], digest == trusted.digest {
                return trusted.identity
            }
            if let reference = Self.references[digest] {
                return RevealedTake(file: clip.name, source: "Mac reference", modelID: reference.modelID,
                    manifest: reference.manifest, steps: reference.steps)
            }
        }
        // A user-selected name is not evidence of which checkpoint produced it.
        return RevealedTake(file: clip.name, source: "Imported WAV", modelID: nil, manifest: nil, steps: nil)
    }

    func revealedTake(_ side: String) -> RevealedTake? {
        guard vote != nil else { return nil }
        return identities[side]
    }

    func compare(_ urls: [URL]) {
        guard !running else { return }
        newComparison()
        perform("listen") { [self] in
            status = "Matching loudness"
            let job = Task.detached(priority: .userInitiated) { try ListeningPair(urls) }
            let result = try await withTaskCancellationHandler { try await job.value } onCancel: { job.cancel() }
            try Task.checkCancellation()
            listeningPair = result
            identities = ["A": identity(result.a), "B": identity(result.b)]
            pair = BlindPair(target: result.target)
            status = "Ready"
        }
    }

    func play(_ side: String) {
        guard !running, let candidate = listeningPair, ["A", "B"].contains(side) else { return }
        perform("listen") { [self] in
            let token = UUID()
            progressID = token
            playing = side
            let clip = side == "A" ? candidate.a : candidate.b
            let meter = StudioMeter()
            let updates = observe(meter, token: token, comparisonFrames: clip.samples.count)
            defer { updates.cancel() }
            try await candidate.play(clip, meter: meter)
            try Task.checkCancellation()
            guard progressID == token else { throw CancellationError() }
            heard.insert(side)
            status = "Ready"
        }
    }

    func choose(_ preference: String) {
        guard !running, let pair = listeningPair, heard == ["A", "B"], vote == nil,
              ["A", "Tie", "B"].contains(preference) else { return }
        let result = Vote(date: Date().timeIntervalSince1970, fileA: pair.a.name, fileB: pair.b.name,
                          lufsA: pair.a.lufs, lufsB: pair.b.lufs, targetLufs: pair.target, preference: preference, judgements: judgements)
        let file = Library.votes.appending(path: "vote-\(UUID().uuidString).json")
        do { try Library.save(result, to: file); vote = result; voteURL = file }
        catch { message = "Couldn’t save your preference. Check available space and try again." }
    }

    private func measure(_ info: Model, id: String, suite: Suite, automated: Bool) async throws -> Report {
        unload()
        let run = Benchmark(model: info, suite: suite, id: id, freshProcess: automated, schedule: schedule) { [weak self] label, portion in
            await self?.update(label, portion)
        }
        let output = try await run.run()
        reports = Report.history()
        status = output.status.capitalized
        return output
    }

    private func update(_ label: String, _ portion: Double) { status = label; fraction = portion }

    func benchmark() {
        guard let model else { return }
        perform("benchmark") { [self] in
            let result = try await measure(model, id: UUID().uuidString, suite: suite, automated: false)
            if result.status == "failed" { message = result.error }
        }
    }

    private func automate(_ env: [String: String], job: String) async throws {
        let folder = Library.reports.appending(path: job)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        var result = ["job": job, "status": "failed"]
        do {
            guard let kind = env["CARAMEL_SUITE"], let run = Suite(rawValue: kind),
                  let id = env["CARAMEL_MODEL"] else { throw LabError("Incomplete automation request.") }
            let root: URL
            #if os(macOS)
            if let path = env["CARAMEL_MODEL_PATH"] { root = URL(fileURLWithPath: path, isDirectory: true) }
            else { root = Library.incoming }
            #else
            root = env["CARAMEL_USE_INSTALLED"] == "1" ? Library.models : Library.incoming
            #endif
            let modelFolder = FileManager.default.fileExists(atPath: root.appending(path: "manifest.json").path)
                ? root : Library.directories(in: root).first { $0.lastPathComponent == id }
            guard let modelFolder else { throw LabError("No staged model.") }
            status = "Checking \(id)"
            let info = try await Task.detached { try Model.inspect(modelFolder, verify: true) }.value
            guard id == info.id else { throw LabError("The staged model ID did not match.") }
            models = [info]; selected = id; suite = run
            guard let selection = FlowSchedule(rawValue: env["CARAMEL_SCHEDULE"] ?? "reference") else {
                throw LabError("Unknown flow schedule.")
            }
            schedule = selection
            if env["CARAMEL_USE_INSTALLED"] == "1" {
                result["models"] = Library.installed().map { $0.id }.sorted().joined(separator: ",")
                result["script_count"] = String(StudioScript.examples.count)
                result["available_bytes"] = String((try? Library.home.resourceValues(forKeys: [.volumeAvailableCapacityKey]).volumeAvailableCapacity) ?? 0)
                if hasReference && env["CARAMEL_PREVIEW"] == "1" {
                    let count = try await Task.detached {
                        var checks = 0
                        for name in ["Balanced-4D", "Lite-Adaptive", "Balanced-5"] {
                            for sample in ["live","female","male"] {
                                let clips = ["Original", name].map { Library.home.appending(path: "Reference").appending(path: $0 + "__" + sample + ".wav") }
                                _ = try ListeningPair(clips)
                                checks += 1
                            }
                        }
                        return checks
                    }.value
                    result["reference_pairs"] = String(count)
                }
            }
            if env["CARAMEL_PREVIEW"] == "1" {
                let script = env["CARAMEL_PREVIEW_SCRIPT"] ?? "coffee"
                let trial: Trial, speaker: String
                switch script {
                case "narration-female", "narration-male":
                    // Match the first quick benchmark pair, including authored punctuation.
                    guard let prompt = try Trial.corpus().first(where: { $0.mode == "narration" }) else {
                        throw LabError("Missing narration benchmark prompt.")
                    }
                    speaker = script == "narration-female" ? "caramel-2-female" : "caramel-2-male"
                    trial = prompt.applying(schedule)
                    result["title"] = prompt.id
                    result["beats"] = String(CaramelEngine.narrationSegments(prompt.text).count)
                case "coffee", "long":
                    let name = script == "long" ? "Wrong car" : "Coffee break"
                    guard let example = StudioScript.examples.first(where: { $0.title == name }) else {
                        throw LabError("Missing Studio example.")
                    }
                    speaker = example.voice
                    trial = Trial(id: "studio", text: example.text, mode: example.mode, tone: example.tone, category: "custom").applying(schedule)
                    result["title"] = name
                    result["beats"] = String(CaramelEngine.scriptSegments(example.text).count)
                default:
                    throw LabError("Unknown playback script.")
                }
                result["script"] = script
                result["voice"] = speaker
                result["seed"] = "697"
                result["steps"] = String(trial.steps)
                guard let policy = PlaybackPolicy(rawValue: env["CARAMEL_PLAYBACK"] ?? "buffered") else {
                    throw LabError("Unknown playback mode.")
                }
                result["device"] = hardware()
                result["build"] = Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String
                result["model_hash"] = info.checksum
                result["schedule"] = schedule.rawValue
                result["playback"] = policy.rawValue
                let output = Library.audio.appending(path: id + "-Script-" + job + ".wav")
                let engine = try await loadEngine(info)
                let check = try await Speech.synthesize(engine: engine, prompt: trial, voice: speaker, seed: 697,
                                                        file: output, muted: true, buffered: policy == .buffered, progressive: policy == .adaptive)
                try Library.save(check, to: folder.appending(path: "preview.json"))
                guard check.underruns == 0 && check.peak > 0.001 && check.capHit == false,
                      check.firstRenderMs != nil, check.speechOnsetMs != nil else {
                    throw LabError("The script playback check did not finish cleanly.")
                }
                result["preview"] = "passed"
            }
            if env["CARAMEL_PREVIEW_ONLY"] == "1" && result["preview"] == "passed" {
                result["status"] = "complete"
            } else {
                let report = try await measure(info, id: job, suite: run, automated: env["CARAMEL_PREVIEW"] != "1")
                result["status"] = report.status
                result["message"] = report.error
            }
        } catch {
            result["message"] = error.localizedDescription
        }
        if env["CARAMEL_USE_INSTALLED"] == "1" {
            refresh()
            if let saved = UserDefaults.standard.string(forKey: "selected"), models.contains(where: { $0.id == saved }) {
                selected = saved
            }
            schedule = .reference
            suite = .quick
            tab = .play
        }
        try Library.save(result, to: folder.appending(path: "finished.json"))
        #if os(macOS)
        if env["CARAMEL_EXIT"] == "1" {
            NSApplication.shared.terminate(nil)
        }
        #endif
    }
}
