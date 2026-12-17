import SwiftUI
import CaramelKit
import UniformTypeIdentifiers

@main @MainActor struct CaramelLab: App {
    @State private var studio = Studio()
    var body: some Scene {
        #if os(macOS)
        Window("Caramel Lab", id: "studio") {
            RootView(lab: studio).frame(minWidth: 710, minHeight: 620)
        }
        .defaultSize(width: 940, height: 820)
        .windowResizability(.contentMinSize)
        #else
        WindowGroup { RootView(lab: studio) }
        #endif
    }
}

enum Paint {
    static let amber = Color(red: 1, green: 0.57, blue: 0.27)
    static let sienna = Color(red: 0.66, green: 0.24, blue: 0.07)
    static let ink = Color(red: 0.105, green: 0.09, blue: 0.078)
    static let cream = Color(red: 0.977, green: 0.967, blue: 0.943)
    static let coffee = Color(red: 0.155, green: 0.126, blue: 0.105)
    static let milk = Color(red: 1, green: 0.92, blue: 0.80)
}

struct Panel<Content: View>: View {
    @Environment(\.colorScheme) var scheme
    var dark = false
    @ViewBuilder var content: () -> Content
    var body: some View {
        VStack(alignment: .leading, spacing: 16) { content() }
            .frame(maxWidth: .infinity, alignment: .leading).padding(19)
            .background(dark ? Paint.coffee : (scheme == .dark ? Color.white.opacity(0.065) : .white),
                        in: RoundedRectangle(cornerRadius: 22, style: .continuous))
            .overlay(RoundedRectangle(cornerRadius: 22, style: .continuous)
                .stroke(.primary.opacity(0.065), lineWidth: 1))
    }
}

struct MainButton: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label.font(.headline).frame(maxWidth: .infinity, minHeight: 46)
            .foregroundStyle(Paint.ink).background(Paint.amber, in: Capsule())
            .opacity(configuration.isPressed ? 0.75 : 1)
    }
}

struct NumberTile: View {
    var title: String
    var value: String
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(title).font(.caption).foregroundStyle(.secondary)
            Text(value).font(.system(.title3, design: .rounded, weight: .semibold))
                .monospacedDigit().lineLimit(1).minimumScaleFactor(0.7)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .combine)
    }
}

struct RootView: View {
    @Bindable var lab: Studio
    @Environment(\.colorScheme) private var scheme
    @Environment(\.scenePhase) private var phase
    @State private var importModel = false
    @State private var showLicence = false
    var accent: Color { scheme == .dark ? Paint.amber : Paint.sienna }
    var body: some View {
        GeometryReader { geo in
            let wide = geo.size.width >= 740
            HStack(spacing: 0) {
                if wide { navigation(sidebar: true).frame(width: 192); Divider() }
                VStack(spacing: 0) {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 16) {
                            HStack {
                                Text(lab.tab.rawValue).font(.system(.largeTitle, design: .rounded, weight: .bold))
                                    .accessibilityAddTraits(.isHeader)
                                Spacer()
                                if lab.tab == .play || lab.tab == .bench {
                                    modelMenu
                                }
                            }
                            if lab.model?.fragile == true && (lab.tab == .play || lab.tab == .bench) {
                                Label("Experimental model. Pilot tests produced garbled speech or continued past the intended ending.", systemImage: "exclamationmark.triangle.fill")
                                    .font(.callout).foregroundStyle(accent)
                            }
                            if let model = lab.model, model.experimental && !model.fragile && (lab.tab == .play || lab.tab == .bench) {
                                Label("Experimental precision mix. Compare the words and timing with Balanced-4D.", systemImage: "flask")
                                    .font(.callout).foregroundStyle(accent)
                            }
                            if lab.busy == "import" { progress }
                            if lab.busy == "benchmark" && lab.tab != .bench {
                                Button { lab.tab = .bench } label: { Label(lab.status, systemImage: "chart.bar") }
                            }
                            switch lab.tab {
                            case .play: StudioPage(lab: lab, importModel: $importModel)
                            case .listen: ComparePage(lab: lab)
                            case .bench: BenchmarkPage(lab: lab, importModel: $importModel)
                            case .library: ModelsPage(lab: lab, importModel: $importModel, showLicence: $showLicence)
                            }
                        }
                        .padding(.horizontal, wide ? 26 : 16).padding(.vertical, 22)
                        .frame(maxWidth: 770, alignment: .leading).frame(maxWidth: .infinity)
                    }
                    .scrollDismissesKeyboard(.interactively)
                    .id(lab.tab)
                    if !wide { Divider(); navigation(sidebar: false) }
                }
            }
        }
        .background((scheme == .dark ? Paint.ink : Paint.cream).ignoresSafeArea())
        .tint(accent)
        .onAppear { lab.start() }
        .onChange(of: phase) { _, value in
            #if os(iOS)
            if value == .background {
                if lab.running { lab.stop() }
                lab.unload()
            }
            #endif
        }
        #if os(iOS)
        .onReceive(NotificationCenter.default.publisher(for: UIApplication.didReceiveMemoryWarningNotification)) { _ in
            if lab.running { lab.stop() }
            lab.unload()
            lab.message = "Memory is low. The model was unloaded. Close other apps or try a smaller model."
        }
        #endif
        .fileImporter(isPresented: $importModel, allowedContentTypes: [.folder]) { result in
            do { lab.install(try result.get()) } catch { lab.message = error.localizedDescription }
        }
        .alert("Caramel Lab", isPresented: Binding(get: { lab.message != nil }, set: { if !$0 { lab.message = nil } })) {
            Button("OK") { lab.message = nil }
        } message: { Text(lab.message ?? "") }
        .sheet(isPresented: $showLicence) { LicencePage() }
    }

    @ViewBuilder func navigation(sidebar: Bool) -> some View {
        let layout = sidebar ? AnyLayout(VStackLayout(alignment: .leading, spacing: 8)) : AnyLayout(HStackLayout(spacing: 0))
        layout {
            if sidebar {
                Label("Caramel Lab", systemImage: "waveform").foregroundStyle(accent)
                    .font(.system(.title3, design: .rounded, weight: .bold)).padding(.leading, 8).padding(.bottom, 19)
            }
            ForEach(SectionID.allCases) { tab in
                Button { lab.tab = tab } label: {
                    let inner = sidebar ? AnyLayout(HStackLayout(spacing: 10)) : AnyLayout(VStackLayout(spacing: 5))
                    inner {
                        Image(systemName: tab.icon).font(.system(size: sidebar ? 16 : 19, weight: .medium))
                            .frame(width: 24, height: 22)
                        Text(tab.rawValue).font(sidebar ? .body : .caption2)
                            .fontWeight(lab.tab == tab ? .semibold : .regular)
                            .lineLimit(1).minimumScaleFactor(0.8)
                    }
                    .padding(.horizontal, sidebar ? 12 : 0)
                    .frame(maxWidth: .infinity, minHeight: sidebar ? 44 : 54, alignment: sidebar ? .leading : .center)
                    .foregroundStyle(lab.tab == tab ? accent : Color.secondary)
                    .background(lab.tab == tab && sidebar ? accent.opacity(0.1) : Color.clear, in: RoundedRectangle(cornerRadius: 12))
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(lab.tab == tab ? .isSelected : [])
            }
            if sidebar {
                Spacer()
                Button { showLicence = true } label: {
                    Label("Caramel-2 by Cloudy", systemImage: "info.circle").font(.caption)
                }.buttonStyle(.plain).foregroundStyle(.secondary).padding(.leading, 8)
            }
        }.padding(sidebar ? 12 : 4).padding(.top, sidebar ? 18 : 0)
    }

    var modelMenu: some View {
        Menu {
            ForEach(lab.models) { model in
                Button { lab.select(model) } label: {
                    let title = model.id + (model.experimental ? " · Experimental" : "")
                    if model.id == lab.selected { Label(title, systemImage: "checkmark") }
                    else { Text(title) }
                }
            }
            Divider()
            Button("Import model…", systemImage: "folder.badge.plus") { importModel = true }
        } label: {
            Label(lab.model?.id ?? "Import", systemImage: lab.model == nil ? "plus" : "shippingbox")
                .font(.subheadline.weight(.semibold)).lineLimit(1)
        }.fixedSize().disabled(lab.running)
    }
    var progress: some View {
        HStack { ProgressView().controlSize(.small); Text(lab.status); Spacer(); Button("Stop") { lab.stop() } }
    }
}

struct WaveStrip: View {
    var values: [Float]
    var body: some View {
        Canvas { context, size in
            let n = Int(max(1, size.width / 6))
            for i in 0..<n {
                let p = Double(i) / Double(n)
                let magnitude: Double
                if values.isEmpty {
                    let envelope = pow(abs(sin(3.14159 * p)), 0.6)
                    magnitude = envelope * (0.08 + 0.82 * pow(abs(sin(p * 23) * cos(p * 9)), 0.77))
                } else {
                    let index = min(Int(p * Double(values.count)), values.count - 1)
                    magnitude = min(1, sqrt(Double(values[index])) * 2.4)
                }
                let height = max(4, size.height * magnitude)
                let rect = CGRect(x: size.width*p, y: (size.height-height)/2, width: 3.5, height: height)
                context.fill(Path(roundedRect: rect, cornerRadius: 2), with: .color(Paint.amber.opacity(0.55 + 0.45 * magnitude)))
            }
        }.frame(height: 74).accessibilityHidden(true)
    }
}

struct StudioPage: View {
    @Bindable var lab: Studio
    @Binding var importModel: Bool
    @FocusState var editing: Bool
    var body: some View {
        Panel(dark: true) {
            HStack {
                Label(lab.model == nil ? "Offline speech" : "48 kHz · Mono", systemImage: "waveform")
                    .font(.subheadline.weight(.semibold))
                Spacer()
                if let model = lab.model { Text(model.sizeLabel).font(.caption.monospacedDigit()) }
            }
            WaveStrip(values: lab.waveform)
            if let progress = lab.recording {
                HStack {
                    Text(String(format: "%.1f s generated", progress.seconds))
                    Spacer()
                    if progress.rendering { Text("Rendering") }
                    else if lab.playback == .buffered { Text("Playing recording") }
                    else { Text(String(format: "%.0f ms queued", progress.queueMs)) }
                }.font(.caption.monospacedDigit())
            }
            if lab.model == nil {
                Text("Choose a model folder to start. Both voices work offline with a single model.")
                    .font(.subheadline).foregroundStyle(Paint.milk)
                Button { importModel = true } label: { Label("Import a model", systemImage: "folder.badge.plus") }
                    .buttonStyle(MainButton()).disabled(lab.running)
            } else if lab.busy == "speak" || lab.busy == "replay" || lab.busy == "prepare" {
                Button { lab.stop() } label: { Label("Stop · " + (lab.playingSample ? "Replay" : lab.status), systemImage: "stop.fill") }
                    .buttonStyle(MainButton())
            } else {
                Button { editing = false; lab.speak() } label: {
                    Label(lab.previewLine == nil ? "Generate speech" : "Generate full script", systemImage: "play.fill")
                }
                .buttonStyle(MainButton()).keyboardShortcut(.return, modifiers: .command)
                .disabled(lab.running || lab.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                if lab.previewLine != nil {
                    Button { editing = false; lab.speak(openingOnly: true) } label: {
                        Label("Preview first line", systemImage: "play.circle").font(.subheadline.weight(.semibold))
                            .frame(maxWidth: .infinity, minHeight: 34)
                    }.buttonStyle(.plain).disabled(lab.running)
                }
            }
        }.foregroundStyle(.white)
        if let m = lab.metrics, let url = lab.audioURL {
            Panel {
                Text("Last take · " + lab.lastTakeModel).font(.subheadline.weight(.semibold))
                HStack {
                    NumberTile(title: "First PCM", value: String(format: "%.0f ms", m.firstPcmMs))
                    NumberTile(title: "Real-time factor", value: String(format: "%.2f", m.rtf))
                    NumberTile(title: "Duration", value: String(format: "%.2f s", m.audioSeconds))
                }
                HStack {
                    Button("Replay", systemImage: "arrow.counterclockwise", action: lab.replay).disabled(lab.running)
                    Spacer()
                    ShareLink(item: url) { Label("Share WAV", systemImage: "square.and.arrow.up") }
                }.buttonStyle(.borderless)
                if let audible = lab.lastWaitMs {
                    Text(String(format: "Estimated wait %.2f s · %llu gaps · %.0f ms of gaps", audible/1000, m.underruns, m.underrunMs))
                        .font(.caption.monospacedDigit()).foregroundStyle(.secondary)
                }
                if lab.lastLoadMs > 0 {
                    Text(String(format: "Includes %.2f s to load the model.", lab.lastLoadMs / 1000))
                        .font(.caption).foregroundStyle(.secondary)
                }
                if m.adaptiveFallback == true { Text("Adaptive waited for the full take.").font(.caption) }
                if let url = lab.lastReportURL {
                    ShareLink(item: url) { Label("Export take metrics", systemImage: "chart.bar") }.font(.caption)
                }
                if lab.matchedTakes.count == 2 {
                    Button("Blind test these takes", systemImage: "headphones", action: lab.compareLastTakes)
                        .buttonStyle(.bordered).disabled(lab.running)
                } else if lab.models.count > 1 {
                    Text("Change the model or flow schedule and generate the same script again for a blind comparison.")
                        .font(.caption).foregroundStyle(.secondary)
                }
                if m.capHit == true {
                    Label("Generation hit its length limit. The ending may be incomplete.", systemImage: "exclamationmark.triangle")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
        }
        Panel {
            HStack {
                Text("Test script").font(.headline)
                Spacer()
                Menu("Add cue") {
                    Section("Hesitation and laughter") {
                        Button("Um…") { lab.text += " Um..." }
                        Button("Uh, I… I") { lab.text += " Uh, I... I" }
                        Button("Ha ha!") { lab.text += " Ha ha!" }
                        Button("Heh,") { lab.text += " Heh," }
                    }
                    Section("Pause") {
                    ForEach([200, 500, 900], id: \.self) { ms in
                        Button("\(ms) ms") { lab.text += " <p:\(ms)> " }
                    }
                    }
                }.fixedSize()
                if editing { Button("Done") { editing = false } }
            }
            scriptSelector
            TextEditor(text: $lab.text).font(.body).scrollContentBackground(.hidden)
                .focused($editing).frame(height: lab.wordCount > 48 ? 225 : 105)
                .accessibilityLabel("Text to speak")
            HStack {
                Text("\(lab.wordCount) words · \(CaramelEngine.scriptSegments(lab.text).count) lines").foregroundStyle(.secondary)
                Spacer()
                Button("Clear") { lab.text = ""; editing = true }.buttonStyle(.borderless)
            }.font(.caption)
            if lab.wordCount > 48 {
                Text("Each line is voiced as a phrase. Try another seed for a different laugh or pause.")
                    .font(.caption).foregroundStyle(.secondary)
            }
        }
        Panel {
            Picker("Playback", selection: $lab.playback) {
                ForEach(PlaybackPolicy.allCases) { Text($0.title).tag($0) }
            }.pickerStyle(.segmented)
            Text(lab.playback.details)
                .font(.caption).foregroundStyle(.secondary)
            Picker("Mode", selection: $lab.mode) {
                Text("Live").tag("live"); Text("Narration").tag("narration")
            }.pickerStyle(.segmented)
            HStack {
                Picker("Voice", selection: $lab.voice) {
                    ForEach(CaramelEngine.voices, id: \.self) { item in
                        Text(item.hasSuffix("-male") ? "Male" : "Female").tag(item)
                    }
                }
                Spacer()
                Picker("Tone", selection: $lab.tone) {
                    ForEach(CaramelEngine.tones, id: \.self) { Text($0.capitalized).tag($0) }
                }
            }.pickerStyle(.menu)
            Divider()
            HStack {
                Label("Seed", systemImage: "dice")
                TextField("Seed", value: $lab.seed, format: .number.grouping(.never))
                    .multilineTextAlignment(.trailing).monospacedDigit().textFieldStyle(.plain)
                Button { lab.seed = Int.random(in: 1...999999) } label: { Image(systemName: "shuffle").frame(width: 35, height: 34) }
                    .accessibilityLabel("Choose a random seed").buttonStyle(.borderless)
            }
            SchedulePicker(lab: lab)
            if let model = lab.model, !model.fragile {
                Button { lab.prepareVoice() } label: { Label("Prepare voice", systemImage: "bolt") }
                Text(!lab.preparedForSelection ? "Run a silent warm-up to move the first compilation delay before your take." : lab.prepared)
                    .font(.caption).foregroundStyle(.secondary)
            }
        }.disabled(lab.running)
    }

    private var scriptSelector: some View {
        HStack(spacing: 4) {
            Menu {
                ForEach(StudioScript.groups, id: \.self) { group in
                    Menu(group) {
                        ForEach(StudioScript.examples.indices.filter { StudioScript.examples[$0].group == group }, id: \.self) { index in
                            Button { editing = false; lab.chooseScript(index) } label: {
                                if index == lab.scriptIndex {
                                    Label(StudioScript.examples[index].title, systemImage: "checkmark")
                                } else { Text(StudioScript.examples[index].title) }
                            }
                        }
                    }
                }
            } label: {
                VStack(alignment: .leading, spacing: 3) {
                    Text(lab.script.title).font(.subheadline.weight(.semibold)).lineLimit(1)
                    Text("\(lab.scriptIndex + 1) of \(StudioScript.examples.count) · " + (lab.text == lab.script.text ? lab.mode.capitalized : "Edited"))
                        .font(.caption).foregroundStyle(.secondary)
                }
                .frame(maxWidth: .infinity, minHeight: 44, alignment: .leading)
            }
            .accessibilityLabel("Choose test script, " + lab.script.title)
            ForEach([-1, 1], id: \.self) { offset in
                Button {
                    editing = false
                    let count = StudioScript.examples.count
                    lab.chooseScript((lab.scriptIndex + offset + count) % count)
                } label: {
                    Image(systemName: offset < 0 ? "chevron.left" : "chevron.right")
                        .font(.body.weight(.semibold)).frame(width: 44, height: 44).contentShape(Rectangle())
                }
                .buttonStyle(.borderless)
                .accessibilityLabel(offset < 0 ? "Previous script" : "Next script")
            }
        }
        .padding(.horizontal, 8).padding(.vertical, 4)
        .background(.primary.opacity(0.045), in: RoundedRectangle(cornerRadius: 12))
        .disabled(lab.running)
    }
}

struct SchedulePicker: View {
    @Bindable var lab: Studio
    var body: some View {
        Picker("Flow steps", selection: $lab.schedule) {
            ForEach(FlowSchedule.allCases) { Text($0.title).tag($0) }
        }.pickerStyle(.menu)
        Text(lab.schedule == .reference
            ? "Steps for Live / Narration. Lower counts are experimental and can change pronunciation."
            : "Experimental. Short Live tests missed or repeated words at this speed. Use Reference for the most faithful reading.")
            .font(.caption).foregroundStyle(.secondary)
    }
}
