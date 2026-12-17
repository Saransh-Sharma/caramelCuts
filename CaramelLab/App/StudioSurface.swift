import SwiftUI
import CaramelKit

struct StudioPage: View {
    @Bindable var lab: Studio
    @Binding var sheet: WorkspaceSheet?
    @Binding var importModel: Bool
    @Binding var editing: Bool
    let inspect: Bool, wide: Bool

    var body: some View {
        HStack(alignment: .top, spacing: 20) {
            VStack(spacing: 15) {
                TakeDeck(lab: lab, wide: wide)
                ScriptPad(lab: lab, sheet: $sheet, editing: $editing, wide: wide)
                if !inspect {
                    Button { sheet = .controls } label: {
                        HStack(spacing: 12) {
                            Image(systemName: "slider.horizontal.3").foregroundStyle(BB.action)
                            VStack(alignment: .leading, spacing: 3) {
                                Text([lab.voice.hasSuffix("-male") ? "Male" : "Female", lab.tone.capitalized,
                                      lab.mode.capitalized].joined(separator: "  ·  ")).font(BB.body(16, weight: .medium))
                                Text("Playback \(lab.playback.title)  ·  Seed \(lab.seed.formatted(.number.grouping(.never)))")
                                    .font(BB.body(13)).foregroundStyle(BB.muted)
                            }
                            Spacer()
                            Image(systemName: "chevron.right").font(.caption.bold())
                        }
                        .padding(.horizontal, 17).padding(.vertical, 12)
                        .background(BB.surface, in: RoundedRectangle(cornerRadius: 18)).contentShape(Rectangle())
                    }
                    .buttonStyle(.plain).disabled(lab.running).accessibilityHint("Change voice, tone and playback")
                    .accessibilityIdentifier("studio.controls")
                }
                if lab.schedule != .reference && !inspect { ExperimentalNotice(text: SchedulePicker.warning) }
                LastTake(lab: lab)
            }
            if inspect {
                VStack(spacing: 14) {
                    Panel(padding: 17, spacing: 10) {
                        HStack { Kicker("Model"); Spacer(); ModelPill(lab: lab) { sheet = .models } }
                        LabRule()
                        VoiceControls(lab: lab)
                    }
                    if !editing && lab.busy != "import" {
                        StudioActions(lab: lab, importModel: $importModel, horizontal: false, editing: false)
                    }
                }.frame(width: 264)
            }
        }
        if wide, let model = lab.model {
            LabRule()
            FlexibleRow {
                Text(model.displayName).font(BB.body(17, weight: .semibold))
                    .frame(maxWidth: .infinity, alignment: .leading)
                Kicker(model.sizeLabel + "    /    " + String(CaramelEngine.voices.count) + " voices")
            }
        }
    }
}

struct StudioActions: View {
    @Bindable var lab: Studio
    @Binding var importModel: Bool
    let horizontal: Bool, editing: Bool
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        let row = (horizontal || editing) && !size.isAccessibilitySize
        let layout = row ? AnyLayout(HStackLayout(spacing: 12)) : AnyLayout(VStackLayout(spacing: 3))
        layout {
            if lab.running {
                Button { lab.stop() } label: {
                    Label(lab.busy == "benchmark" ? "Stop test" : "Stop", systemImage: "stop.fill")
                }.buttonStyle(MainButton(stop: true)).accessibilityIdentifier("studio.stop")
            } else if lab.model == nil {
                Button { importModel = true } label: {
                    Label("Import a model", systemImage: "folder.badge.plus")
                }.buttonStyle(MainButton())
            } else {
                Button { lab.speak() } label: {
                    Label(editing ? "Generate" : "Generate speech", systemImage: "play.fill")
                }.buttonStyle(MainButton()).disabled(lab.wordCount == 0)
                .accessibilityIdentifier("studio.generate")
                #if os(iOS)
                .keyboardShortcut(.return, modifiers: .command)
                #endif
                if lab.previewLine != nil && !editing {
                    Button { lab.speak(openingOnly: true) } label: {
                        Label("Preview first line", systemImage: "waveform")
                            .font(BB.body(14, weight: .medium)).foregroundStyle(BB.action)
                            .frame(minHeight: 44).padding(.horizontal, 14).contentShape(Rectangle())
                    }.buttonStyle(.plain).accessibilityIdentifier("studio.preview")
                    #if os(iOS)
                    .keyboardShortcut(.return, modifiers: [.command, .shift])
                    #endif
                }
            }
        }
    }
}

private struct TakeDeck: View {
    let lab: Studio
    let wide: Bool
    @Environment(\.labMotion) private var motion
    private var title: String {
        if lab.playingSample { return "Example" }
        if lab.busy != "speak", let id = lab.lastTakeID, lab.audioURL != nil {
            return BrandCatalog.label(id, hash: lab.lastTakeManifest) + (lab.lastTakeOpening ? " · Preview" : "")
        }
        return lab.model?.shortName ?? "Local speech"
    }
    private var status: String {
        if lab.running && !lab.isReplaying && !lab.playingSample && (lab.busy != "speak" || lab.transport.peaks.isEmpty) {
            return lab.status
        }
        if !lab.running && ["Stopped", "Unable to complete"].contains(lab.status) { return lab.status }
        if lab.model == nil && lab.audioURL == nil { return "Import a model to begin" }
        return lab.transport.label
    }
    var body: some View {
        let clock = lab.transport
        let live = lab.busy == "speak"
        let mayPlay = clock.canSeek && (!lab.running || lab.isReplaying || lab.playingSample)
        Panel(dark: true, padding: wide ? 22 : 17, spacing: 9) {
            FlexibleRow(spacing: 5) {
                Kicker(title, color: BB.highlight).lineLimit(2).frame(maxWidth: .infinity, alignment: .leading)
                Kicker("48 kHz  /  Mono", color: BB.playerText.opacity(0.86)).fixedSize(horizontal: true, vertical: false)
            }
            EnvelopeStrip(clock: clock, seekable: mayPlay, seek: lab.seek)
                .frame(height: wide ? 105 : 68)
            FlexibleRow(spacing: 5) {
                HStack(spacing: 11) {
                    Button {
                        if live { lab.stop() } else { lab.toggleReplay() }
                    } label: {
                        let reacting = motion && clock.isPlaying
                        Image(systemName: live ? "stop.fill" : clock.isPlaying ? "pause.fill" : "play.fill")
                            .font(.system(size: 17, weight: .semibold)).foregroundStyle(BB.player)
                            .frame(width: 45, height: 45)
                            .background(BB.highlight.opacity(mayPlay || live ? 1 : 0.56), in: Circle())
                            .background {
                                if reacting {
                                    Circle().fill(BB.highlight.opacity(0.24)).scaleEffect(1.06 + CGFloat(clock.level) * 0.55)
                                        .animation(.easeOut(duration: 0.1), value: clock.level)
                                }
                            }
                    }
                    .buttonStyle(.plain).disabled(!live && !mayPlay)
                    .accessibilityLabel(live ? "Stop generation" : clock.isPlaying ? "Pause" : clock.isPaused ? "Resume" : "Play take")
                    Text(status).font(BB.body(14, weight: .medium)).fixedSize(horizontal: false, vertical: true)
                }.frame(maxWidth: .infinity, alignment: .leading)
                if let total = clock.totalSeconds {
                    Text(time(clock.playedSeconds) + " / " + time(total)).font(BB.mono(12))
                        .accessibilityLabel("\(time(clock.playedSeconds)) of \(time(total))")
                } else if clock.generatedSeconds > 0 {
                    Text(time(clock.generatedSeconds) + " generated").font(BB.mono(12))
                }
            }
        }.accessibilityIdentifier("studio.player")
    }
    private func time(_ seconds: Double) -> String {
        let hundredths = Int((seconds * 100).rounded())
        if hundredths < 6000 { return String(format: "%d.%02ds", hundredths / 100, hundredths % 100) }
        return String(format: "%d:%02d", hundredths / 6000, (hundredths / 100) % 60)
    }
}

private struct EnvelopeStrip: View {
    let clock: TakeTransport
    let seekable: Bool
    let seek: (Double) -> Void

    var body: some View {
        let peaks = clock.peaks, duration = clock.totalSeconds ?? clock.generatedSeconds
        let position = duration > 0 ? min(1, clock.playedSeconds / duration) : 0
        GeometryReader { box in
            Canvas { context, size in
                let count = min(max(1, Int(size.width / 5)), max(peaks.count, 1))
                let pitch = size.width / CGFloat(count)
                if peaks.isEmpty {
                    let y = size.height / 2
                    var baseline = Path()
                    baseline.move(to: CGPoint(x: 0, y: y))
                    baseline.addLine(to: CGPoint(x: size.width, y: y))
                    context.stroke(baseline, with: .color(BB.highlight.opacity(0.55)),
                                   style: StrokeStyle(lineWidth: 2, lineCap: .round, dash: [1, 5]))
                    return
                }
                for i in 0..<count {
                    let low = peaks.count * i / count, high = peaks.count * (i + 1) / count
                    let level = CGFloat(peaks[low..<high].max() ?? 0)
                    let height = max(3, sqrt(level) * size.height * 0.94)
                    let x = pitch * (CGFloat(i) + 0.5), width = min(3, pitch * 0.68)
                    let rect = CGRect(x: x - width / 2, y: (size.height - height) / 2, width: width, height: height)
                    let opacity = position == 0 || x <= position * size.width ? 1.0 : 0.44
                    context.fill(Path(roundedRect: rect, cornerRadius: width / 2), with: .color(BB.highlight.opacity(opacity)))
                }
                if position > 0 && position < 1 {
                    let rect = CGRect(x: position * size.width, y: 0, width: 2, height: size.height)
                    context.fill(Path(rect), with: .color(BB.playerText))
                }
            }
            .contentShape(Rectangle())
            .gesture(DragGesture(minimumDistance: 0).onChanged { value in
                guard seekable, box.size.width > 0 else { return }
                seek(duration * min(1, max(0, value.location.x / box.size.width)))
            }, including: seekable ? .all : .none)
        }
        .accessibilityElement()
        .accessibilityLabel("Playback position")
        .accessibilityValue(position.formatted(.percent.precision(.fractionLength(0))))
        .accessibilityAdjustableAction { direction in
            guard seekable else { return }
            seek(clock.playedSeconds + (direction == .increment ? 1 : -1))
        }
        .accessibilityHidden(!seekable)
    }
}

private struct ScriptPad: View {
    @Bindable var lab: Studio
    @Binding var sheet: WorkspaceSheet?
    @Binding var editing: Bool
    let wide: Bool
    @FocusState private var focus: Bool
    @Environment(\.dynamicTypeSize) private var size
    var body: some View {
        Panel(padding: wide ? 20 : 15, spacing: 7) {
            HStack(spacing: 7) {
                Button { focus = false; sheet = .scripts } label: {
                    HStack(spacing: 7) {
                        Image(systemName: "text.justify.left").foregroundStyle(BB.action)
                        Kicker((wide ? "Script    /    " : "") + lab.script.title).lineLimit(2)
                        Image(systemName: "chevron.down").font(.caption.bold()).foregroundStyle(BB.action)
                    }.frame(minHeight: 44).contentShape(Rectangle())
                }.buttonStyle(.plain).accessibilityLabel("Choose script, \(lab.script.title)")
                .accessibilityIdentifier("studio.scripts")
                #if os(iOS)
                .keyboardShortcut("l", modifiers: [.command, .shift])
                #endif
                Spacer(minLength: 0)
                if lab.isScriptEdited { Text("Edited").font(BB.body(12)).foregroundStyle(BB.muted) }
                Menu {
                    if lab.canUndoScriptReset { Button("Undo change", action: lab.undoScriptReset) }
                    Button("Restore script", action: lab.resetScript).disabled(!lab.isScriptEdited)
                    Button("Clear text") { lab.clearScript(); focus = true }.disabled(lab.text.isEmpty)
                } label: {
                    Image(systemName: "ellipsis.circle").font(.title3).frame(width: 44, height: 44)
                }.menuStyle(.borderlessButton).fixedSize().accessibilityLabel("Script options")
            }
            TextEditor(text: $lab.text)
                .font(BB.body(lab.wordCount > 48 ? 18 : 21)).lineSpacing(3)
                .scrollContentBackground(.hidden).focused($focus)
                .frame(height: size.isAccessibilitySize ? 280 : wide ? 190 : lab.wordCount > 48 ? 165 : 115)
                .accessibilityLabel("Script text").accessibilityIdentifier("studio.text")
                .overlay(alignment: .topLeading) {
                    if lab.text.isEmpty {
                        Text("Write something to hear…").font(BB.body(20)).foregroundStyle(BB.muted)
                            .padding(6).allowsHitTesting(false)
                    }
                }
            LabRule()
            FlexibleRow(spacing: 4) {
                Text("\(lab.wordCount) words").font(BB.mono(12)).foregroundStyle(BB.muted)
                    .frame(maxWidth: .infinity, alignment: .leading)
                if lab.canUndoScriptReset {
                    Button("Undo", action: lab.undoScriptReset).buttonStyle(.borderless).frame(minHeight: 44)
                }
                Menu {
                    Section("Pause") {
                        ForEach([200, 500, 900], id: \.self) { ms in
                            Button("\(ms) ms") { lab.text += " <p:\(ms)> " }
                        }
                    }
                    Section("Speech") {
                        ForEach(["Um...", "Uh, I... I", "Ha ha!", "Heh,"], id: \.self) { cue in
                            Button(cue) { lab.text += " " + cue }
                        }
                    }
                } label: { Label("Add cue", systemImage: "plus").frame(minHeight: 44) }
                .menuStyle(.borderlessButton).fixedSize().accessibilityHint("Append a cue to the script")
                if focus {
                    Button("Done") { focus = false }.buttonStyle(.borderless).frame(minHeight: 44)
                }
            }.font(BB.body(14, weight: .medium))
        }.disabled(lab.running)
        .onChange(of: focus) { _, active in
            #if os(iOS)
            editing = active
            #endif
        }
        .onChange(of: lab.running) { _, active in if active { focus = false } }
    }
}

struct StudioControlsSheet: View {
    @Bindable var lab: Studio
    var body: some View {
        VStack(spacing: 12) {
            SheetTop(title: "Voice settings")
            ScrollView { Panel { VoiceControls(lab: lab) } }
            if lab.busy == "prepare" { OperationStrip(lab: lab) }
        }.padding(20)
        #if os(macOS)
        .frame(width: 460, height: 610)
        #endif
    }
}

private struct VoiceControls: View {
    @Bindable var lab: Studio
    var body: some View {
        Group {
            Picker("Voice", selection: $lab.voice) {
                ForEach(CaramelEngine.voices, id: \.self) { voice in
                    Text(voice.hasSuffix("-male") ? "Male" : "Female").tag(voice)
                }
            }
            .accessibilityIdentifier("studio.voice")
            LabRule()
            Picker("Tone", selection: $lab.tone) {
                ForEach(CaramelEngine.tones, id: \.self) { Text($0.capitalized).tag($0) }
            }
            .accessibilityIdentifier("studio.tone")
            LabRule()
            Picker("Mode", selection: $lab.mode) {
                Text("Live").tag("live")
                Text("Narration").tag("narration")
            }
            .accessibilityIdentifier("studio.mode")
            LabRule()
            HStack {
                Text("Seed")
                TextField("Seed", value: $lab.seed, format: .number.grouping(.never))
                    .multilineTextAlignment(.trailing).font(BB.mono(15)).textFieldStyle(.plain)
                    #if os(iOS)
                    .keyboardType(.numberPad)
                    #endif
                Button { lab.seed = Int.random(in: 1...999999) } label: {
                    Image(systemName: "shuffle").frame(width: 44, height: 44)
                }.buttonStyle(.borderless).accessibilityLabel("Choose a random seed")
            }
            LabRule()
            Picker("Playback", selection: $lab.playback) {
                ForEach(PlaybackPolicy.allCases) { Text($0.title).tag($0) }
            }
            .accessibilityIdentifier("studio.playback")
            Text(lab.playback.details).font(BB.body(13)).foregroundStyle(BB.muted)
            SchedulePicker(lab: lab)
            if let model = lab.model, !model.fragile {
                LabRule()
                Button { lab.prepareVoice() } label: {
                    Label(lab.preparedForSelection ? "Voice prepared" : "Prepare voice", systemImage: lab.preparedForSelection ? "checkmark" : "bolt")
                        .frame(minHeight: 44)
                }.buttonStyle(.borderless).disabled(lab.preparedForSelection)
                Text(lab.preparedForSelection ? lab.prepared : "Warm up the voice silently before recording.")
                    .font(BB.body(13)).foregroundStyle(BB.muted)
            }
        }.font(BB.body(15)).pickerStyle(.menu).disabled(lab.running)
    }
}

struct SchedulePicker: View {
    @Bindable var lab: Studio
    static let warning = "Experimental. Short live tests missed or repeated words. Choose Reference for the most faithful reading."
    var body: some View {
        Picker("Flow steps", selection: $lab.schedule) {
            ForEach(FlowSchedule.allCases) { Text($0.title).tag($0) }
        }.pickerStyle(.menu)
        if lab.schedule != .reference { ExperimentalNotice(text: Self.warning) }
    }
}

private struct LastTake: View {
    let lab: Studio
    var body: some View {
        if let metrics = lab.metrics, let url = lab.audioURL {
            Panel {
                FlexibleRow {
                    Kicker(lab.lastTakeOpening ? "Last preview" : "Last take").frame(maxWidth: .infinity, alignment: .leading)
                    ShareLink(item: url) { Label("Share WAV", systemImage: "square.and.arrow.up") }
                        .buttonStyle(.borderless)
                }
                Text(lab.lastTakeModel).font(BB.mono(13)).textSelection(.enabled)
                FlexibleRow {
                    NumberTile(title: "First PCM", value: String(format: "%.0f ms", metrics.firstPcmMs))
                    NumberTile(title: "Real-time factor", value: String(format: "%.2f", metrics.rtf))
                    NumberTile(title: "Duration", value: String(format: "%.2f s", metrics.audioSeconds))
                }
                DisclosureGroup("Take details") {
                    VStack(alignment: .leading, spacing: 9) {
                        if let seconds = lab.lastWaitMs {
                            Text(String(format: "Estimated wait %.2f s · %llu gaps · %.0f ms of gaps", seconds / 1000, metrics.underruns, metrics.underrunMs))
                        }
                        if lab.lastLoadMs > 0 { Text(String(format: "Includes %.2f s to load the model.", lab.lastLoadMs / 1000)) }
                        if metrics.adaptiveFallback == true { Text("Adaptive waited for the full take.") }
                        if let id = lab.lastTakeID { LabeledContent("Model ID", value: id) }
                        if let voice = lab.lastTakeVoice { LabeledContent("Voice", value: voice) }
                        if let steps = lab.lastTakeSteps { LabeledContent("Flow steps", value: String(steps)) }
                        if let hash = lab.lastTakeManifest { Text(hash).font(BB.mono(12)).textSelection(.enabled) }
                        if let report = lab.lastReportURL {
                            ShareLink(item: report) { Label("Export take metrics", systemImage: "chart.bar") }
                                .buttonStyle(.borderless)
                        }
                    }.font(BB.body(14)).padding(.top, 9)
                }
                if lab.matchedTakes.count == 2 {
                    Button("Blind test these takes", systemImage: "headphones", action: lab.compareLastTakes)
                        .buttonStyle(MainButton(secondary: true)).disabled(lab.running)
                } else if lab.models.count > 1 {
                    Text("Generate the same script with another model to compare takes.")
                        .font(BB.body(13)).foregroundStyle(BB.muted)
                }
            }
        }
    }
}
