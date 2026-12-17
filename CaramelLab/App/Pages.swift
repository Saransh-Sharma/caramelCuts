import SwiftUI
import UniformTypeIdentifiers

struct ModelsPage: View {
    @Bindable var lab: Studio
    @Binding var importModel: Bool
    @Binding var showLicence: Bool
    @State private var remove: Model?
    var body: some View {
        Panel {
            Text("Your library").font(.headline)
            Text("Import the folder containing manifest.json and the model weights. Caramel Lab checks each file before installing it on this device.")
                .foregroundStyle(.secondary)
            Button { importModel = true } label: { Label("Import model folder", systemImage: "folder.badge.plus") }
                .buttonStyle(MainButton()).disabled(lab.running)
        }
        if !lab.models.isEmpty {
            Panel {
                HStack {
                    Text("Installed").font(.headline)
                    Spacer()
                    Text(String(format: "%.2f GB", Double(lab.models.reduce(0) { $0 + $1.size }) / 1e9))
                        .font(.subheadline.monospacedDigit()).foregroundStyle(.secondary)
                }
                ForEach(lab.models) { model in
                    Divider()
                    HStack(spacing: 12) {
                        Button { lab.select(model) } label: {
                            HStack {
                                Image(systemName: lab.selected == model.id ? "checkmark.circle.fill" : "circle")
                                    .font(.title2).foregroundStyle(lab.selected == model.id ? Color.accentColor : .secondary)
                                VStack(alignment: .leading, spacing: 5) {
                                    Text(model.id).font(.headline)
                                    Text("\(model.sizeLabel) · \(model.vocoder.uppercased()) vocoder").font(.caption)
                                        .foregroundStyle(.secondary)
                                    if model.experimental { Label("Experimental", systemImage: "exclamationmark.triangle").font(.caption) }
                                    if model.id == lab.activeModelID { Text("In memory").font(.caption).foregroundStyle(.secondary) }
                                }
                                Spacer()
                            }.contentShape(Rectangle())
                        }
                        .buttonStyle(.plain)
                        Menu {
                            Button("Use in Studio", systemImage: "waveform") { lab.select(model); lab.tab = .play }
                            if model.id == lab.activeModelID { Button("Unload from memory") { lab.unload() } }
                            Button("Remove model", systemImage: "trash", role: .destructive) { remove = model }
                        } label: { Image(systemName: "ellipsis.circle").font(.title3).frame(width: 36, height: 40) }
                        .accessibilityLabel("Manage \(model.id)").fixedSize()
                    }
                    .disabled(lab.running)
                }
            }
        }
        Button("Caramel-2 by Cloudy · Credits and license", systemImage: "info.circle") { showLicence = true }
            .buttonStyle(.borderless).font(.footnote)
            .confirmationDialog("Remove \(remove?.id ?? "model") from this library?", isPresented: Binding(get: { remove != nil }, set: { if !$0 { remove = nil } }), titleVisibility: .visible, presenting: remove) { model in
                Button("Remove \(model.id)", role: .destructive) { lab.remove(model) }
            } message: { _ in Text("Your source files, recordings and benchmark history will be kept.") }
    }
}

struct LicencePage: View {
    @Environment(\.dismiss) var dismiss
    var body: some View {
        VStack(spacing: 16) {
            HStack { Text("Credits and license").font(.title2.weight(.semibold)); Spacer(); Button("Done") { dismiss() } }
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Text("Caramel Lab adapts the original inference code and supports modified, quantized Caramel-2 weights.")
                    Link("Cloudy", destination: URL(string: "https://cloudy.so/caramel")!)
                    ForEach(["NOTICE", "LICENSE"], id: \.self) { name in
                        if let file = Bundle.main.url(forResource: name, withExtension: nil),
                           let contents = try? String(contentsOf: file, encoding: .utf8) {
                            Text(contents).font(.callout).textSelection(.enabled)
                        }
                    }
                }
            }
        }.padding(24)
        #if os(macOS)
        .frame(width: 560, height: 530)
        #endif
    }
}

struct ReferencePanel: View {
    @Bindable var lab: Studio
    @State private var model = "Balanced-4D"
    @State private var sample = "live"
    var body: some View {
        Panel {
            Label("Compare with the original", systemImage: "headphones").font(.title3.weight(.semibold))
            Text("These matched clips were generated with the Swift engine on Mac. Listen and vote to reveal the models.")
                .font(.subheadline).foregroundStyle(.secondary)
            HStack {
                Text("Model")
                Spacer()
                Picker("Model", selection: $model) {
                    ForEach(Studio.referenceIDs, id: \.self) { Text($0).tag($0) }
                }.labelsHidden().pickerStyle(.menu)
            }
            Picker("Recording", selection: $sample) {
                Text("Live · Female").tag("live")
                Text("Narration · Female").tag("female")
                Text("Narration · Male").tag("male")
            }.pickerStyle(.menu).labelsHidden()
            Button {
                lab.compare([Studio.reference("Original",sample), Studio.reference(model,sample)])
            } label: { Label("Shuffle and compare", systemImage: "shuffle") }.buttonStyle(MainButton())
        }.disabled(lab.running)
    }
}

struct ComparePage: View {
    @Bindable var lab: Studio
    @State private var importing = false
    var body: some View {
        if lab.pair == nil && lab.hasReference { ReferencePanel(lab: lab) }
        if lab.matchedTakes.count == 2 && lab.pair == nil {
            Button("Compare my last two takes", systemImage: "headphones", action: lab.compareLastTakes)
                .buttonStyle(.bordered).disabled(lab.running)
        }
        Panel {
            Label("Blind listening", systemImage: "headphones").font(.title3.weight(.semibold))
            Text("Select two takes of the same line. The app randomizes their order and matches loudness before you listen.")
                .foregroundStyle(.secondary)
            Button { importing = true } label: {
                Label(lab.pair == nil ? "Choose two WAV files" : "Choose another pair", systemImage: "waveform.badge.plus")
            }.buttonStyle(MainButton()).disabled(lab.running)
            Text("Use 48 kHz mono WAVs, 0.4–120 seconds each.").font(.caption).foregroundStyle(.secondary)
        }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.wav], allowsMultipleSelection: true) { result in
            do { lab.compare(try result.get()) } catch { lab.message = error.localizedDescription }
        }
        if let pair = lab.pair {
            Panel {
                HStack(spacing: 12) {
                    ForEach(["A", "B"], id: \.self) { side in
                        let active = lab.playing == side
                        Button {
                            if active { lab.stop() } else { lab.play(side) }
                        } label: {
                            VStack(spacing: 13) {
                                Text(side).font(.system(.largeTitle, design: .rounded, weight: .bold))
                                Image(systemName: active ? "stop.circle.fill" : "play.circle.fill").font(.largeTitle)
                                Label(active ? "Stop" : (lab.heard.contains(side) ? "Replay" : "Listen"), systemImage: lab.heard.contains(side) ? "checkmark" : "headphones")
                                    .font(.subheadline.weight(.medium))
                            }
                            .frame(maxWidth: .infinity).padding(.vertical, 20).background(Paint.coffee, in: RoundedRectangle(cornerRadius: 18))
                            .foregroundStyle(active ? Paint.amber : .white)
                        }.buttonStyle(.plain).disabled(lab.running && !active)
                    }
                }
                Text(String(format: "Listening level %.1f LUFS", pair.target)).font(.caption.monospacedDigit()).foregroundStyle(.secondary)
                if let vote = lab.vote {
                    Text(vote.preference == "Tie" ? "No preference" : "You preferred \(vote.preference)").font(.headline)
                    Text("A · \(vote.fileA)").textSelection(.enabled)
                    Text("B · \(vote.fileB)").textSelection(.enabled)
                    if let url = lab.voteURL { ShareLink(item: url) { Label("Export vote", systemImage: "square.and.arrow.up") } }
                } else {
                    if lab.heard.count == 2 {
                        DisclosureGroup("Rate the details (optional)") {
                            ForEach(Studio.criteria, id: \.self) { key in
                                VStack(alignment: .leading) {
                                    Text(key).font(.caption)
                                    Picker(key, selection: Binding(get: { lab.judgements[key] ?? "" },
                                        set: { value in lab.judgements[key] = value.isEmpty ? nil : value })) {
                                        Text("Skip").tag("")
                                        ForEach(["A", "Tie", "B"], id: \.self) { Text($0).tag($0) }
                                    }.pickerStyle(.segmented)
                                }
                            }
                        }
                    }
                    Text(lab.heard.count == 2 ? "Which sounds more natural?" : "Listen to both clips to vote.").font(.headline)
                    HStack {
                        ForEach(["A", "Tie", "B"], id: \.self) { item in
                            Button { lab.choose(item) } label: {
                                Text(item == "Tie" ? "Tie" : "Prefer \(item)").frame(maxWidth: .infinity, minHeight: 32)
                            }.buttonStyle(.bordered)
                        }
                    }.disabled(lab.heard.count < 2 || lab.running)
                }
            }
            Button("New comparison", systemImage: "arrow.counterclockwise") {
                lab.pair = nil; lab.vote = nil; lab.heard = []; lab.voteURL = nil
            }.buttonStyle(.bordered).disabled(lab.running)
        } else if lab.busy == "listen" { ProgressView("Matching loudness") }
    }
}

struct BenchmarkPage: View {
    @Bindable var lab: Studio
    @Binding var importModel: Bool
    var body: some View {
        Panel {
            if lab.busy == "benchmark" {
                HStack { Text(lab.model?.id ?? "Benchmark").font(.headline); Spacer(); ProgressView().controlSize(.small) }
                ProgressView(value: lab.fraction)
                Text(lab.status).font(.subheadline).monospacedDigit()
                Button("Stop benchmark", role: .destructive) { lab.stop() }.buttonStyle(.bordered)
            } else if lab.model == nil {
                Text("Choose a model to test on this device.").font(.headline)
                Button { importModel = true } label: { Label("Import model", systemImage: "folder.badge.plus") }
                    .buttonStyle(MainButton()).disabled(lab.running)
            } else {
                Text("On-device test").font(.headline)
                Picker("Suite", selection: $lab.suite) {
                    ForEach([Suite.quick, .full, .soak, .profile], id: \.self) { Text($0.title).tag($0) }
                }.pickerStyle(.menu)
                SchedulePicker(lab: lab)
                Text(lab.suite.details)
                Button { lab.benchmark() } label: { Label("Run benchmark", systemImage: "play.fill") }
                    .buttonStyle(MainButton()).disabled(lab.running)
                Text("Immediate streaming is muted for this test. Keep the app in front and the audio route unchanged.")
                    .font(.caption).foregroundStyle(.secondary)
            }
        }
        if !lab.reports.isEmpty {
            Text("Recent results").font(.title3.weight(.semibold)).padding(.top, 5)
            ForEach(lab.reports) { report in ReportView(report: report) }
        }
    }
}

struct ReportView: View {
    let report: Report
    func display(_ value: Double?, format: String) -> String {
        value.map { String(format: format, $0) } ?? "—"
    }
    var body: some View {
        Panel {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text(report.model).font(.headline)
                    Text("\(report.suite.title) · \(report.status.capitalized)").font(.caption).foregroundStyle(.secondary)
                }
                Spacer()
                ShareLink(item: report.url) { Image(systemName: "square.and.arrow.up").frame(width: 36, height: 36) }
                    .buttonStyle(.borderless).accessibilityLabel("Export benchmark JSON")
            }
            if let error = report.error { Text(error).font(.callout).foregroundStyle(.red) }
            if !report.warm.isEmpty {
                HStack {
                    NumberTile(title: "Live onset p50", value: display(report.audible(0.5, mode: "live"), format: "%.0f ms"))
                    NumberTile(title: "Median RTF", value: display(report.p(0.5, \.rtf, mode: "live"), format: "%.2f"))
                    NumberTile(title: "Audio gaps", value: "\(report.underruns)")
                }
            }
            if report.suite == .profile {
                ForEach(["live", "narration"], id: \.self) { mode in
                    let rows = report.observations.filter { $0.mode == mode && $0.phase == "profile" }
                        .compactMap { $0.metrics?.stageProfile }
                    if let first = rows.first {
                        Text("\(mode.capitalized) · first diagnostic take").font(.headline)
                        Text(String(format: "Prefill %.0f · Flow %.0f · AR %.0f · Vocoder %.0f ms",
                                    first.prefillMs, first.flowMs, first.autoregressiveMs, first.vocoderMs))
                            .font(.caption.monospacedDigit())
                    }
                }
            }
            DisclosureGroup("Measurement details") {
                VStack(spacing: 12) {
                    LabeledContent("Hardware", value: report.device)
                    LabeledContent("Build", value: report.build ?? "Legacy")
                    LabeledContent("Schedule", value: report.schedule ?? "Legacy")
                    Text("Estimated onset includes audio setup and output latency, excluding model load. P95 requires 20 timed observations per mode.")
                        .font(.caption).foregroundStyle(.secondary)
                    LabeledContent("Run", value: Date(timeIntervalSince1970: report.started).formatted(date: .abbreviated, time: .shortened))
                    LabeledContent("Load time", value: display(report.loadMs, format: "%.0f ms"))
                    LabeledContent("Process peak", value: display(report.peakBytes.map { Double($0) / 1e6 }, format: "%.1f MB"))
                    LabeledContent("Failed requests", value: "\(report.failures)")
                    LabeledContent("Timed requests", value: "\(report.warm.count)")
                    ForEach(["live", "narration"], id: \.self) { mode in
                        if report.warm.contains(where: { $0.mode == mode }) {
                            Divider()
                            Text(mode.capitalized).fontWeight(.semibold).frame(maxWidth: .infinity, alignment: .leading)
                            ForEach([0.5, 0.95], id: \.self) { p in
                                LabeledContent("First PCM p\(Int(p * 100))", value: display(report.p(p, \.firstPcmMs, mode: mode), format: "%.0f ms"))
                                LabeledContent("Estimated onset p\(Int(p * 100))", value: display(report.audible(p, mode: mode), format: "%.0f ms"))
                                LabeledContent("Real-time factor p\(Int(p * 100))", value: display(report.p(p, \.rtf, mode: mode), format: "%.2f"))
                            }
                        }
                    }
                    if let stop = report.cancellation?["render_stop_ms"] {
                        LabeledContent("Render stop", value: display(stop, format: "%.1f ms"))
                    }
                    Text("A real-time factor below 1 means the model generated audio faster than playback. First audio is measured when PCM is ready.")
                        .font(.caption).foregroundStyle(.secondary)
                }.font(.callout).monospacedDigit().padding(.top, 10)
            }
        }
    }
}
