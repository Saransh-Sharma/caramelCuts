import SwiftUI
import UniformTypeIdentifiers

struct ComparePage: View {
    @Bindable var lab: Studio
    @State private var importing = false
    @State private var model = "Balanced-4D"
    @State private var sample = "live"

    var body: some View {
        Group {
            if let pair = lab.pair {
                blindPair(pair)
            } else if lab.busy == "listen" {
                Panel { OperationStrip(lab: lab) }
            } else {
                if lab.hasReference {
                    Panel {
                        Kicker("Mac recordings  /  Reference")
                        Text("Can you hear the difference?").font(BB.display(37))
                        Text("Compare a smaller edition with the original Caramel-2. Both clips were recorded with the Swift engine on Mac.")
                            .font(BB.body(15)).foregroundStyle(BB.muted)
                        Picker("Edition", selection: $model) {
                            ForEach(Studio.referenceIDs, id: \.self) { id in
                                Text(BrandCatalog.editions.first { $0.id == id }?.shortName ?? id).tag(id)
                            }
                        }.pickerStyle(.menu)
                        Picker("Recording", selection: $sample) {
                            Text("Live · Female").tag("live")
                            Text("Narration · Female").tag("female")
                            Text("Narration · Male").tag("male")
                        }.pickerStyle(.menu)
                        Button {
                            lab.compare([Studio.reference("Original", sample), Studio.reference(model, sample)])
                        } label: {
                            Label("Shuffle and compare", systemImage: "shuffle")
                        }.buttonStyle(MainButton()).accessibilityIdentifier("compare.shuffle")
                    }.disabled(lab.running)
                }
                Panel {
                    Kicker("Your recordings")
                    Text("Choose two takes of the same line. The app matches their loudness and hides their order until you vote.")
                    if lab.matchedTakes.count == 2 {
                        Button("Compare my last two takes", systemImage: "headphones", action: lab.compareLastTakes)
                            .buttonStyle(MainButton())
                    }
                    Button { importing = true } label: {
                        Label("Choose two WAV files", systemImage: "waveform.badge.plus")
                    }.buttonStyle(MainButton(secondary: lab.hasReference || lab.matchedTakes.count == 2))
                        .accessibilityIdentifier("compare.import")
                    Text("Use 48 kHz mono WAVs, 0.4–120 seconds each.").font(BB.body(13)).foregroundStyle(BB.muted)
                }.disabled(lab.running)
            }
        }
        .fileImporter(isPresented: $importing, allowedContentTypes: [.wav], allowsMultipleSelection: true) { result in
            do { lab.compare(try result.get()) }
            catch { if (error as NSError).code != NSUserCancelledError { lab.message = error.localizedDescription } }
        }
    }

    @ViewBuilder private func blindPair(_ pair: BlindPair) -> some View {
        FlexibleRow {
            ForEach(["A", "B"], id: \.self) { side in
                BlindControl(lab: lab, side: side)
            }
        }
        Text(String(format: "Matched listening level  /  %.1f LUFS", pair.target))
            .font(BB.mono(12)).foregroundStyle(BB.muted)
        Panel {
            if let vote = lab.vote {
                Kicker("Vote saved")
                Text(vote.preference == "Tie" ? "No preference" : "You preferred \(vote.preference)").font(BB.display(34))
                ForEach(["A", "B"], id: \.self) { side in
                    if let identity = lab.revealedTake(side) {
                        LabRule()
                        reveal(side, identity)
                    }
                }
                if let url = lab.voteURL {
                    ShareLink(item: url) { Label("Export vote", systemImage: "square.and.arrow.up") }
                        .buttonStyle(.borderless)
                }
            } else {
                let ready = lab.heard.count == 2
                Kicker(ready ? "Your vote" : "Blind test   /   \(lab.heard.count) of 2 heard")
                Text(ready ? "Which sounds more natural?" : "Listen to both clips in full to vote.")
                    .font(BB.display(33))
                if ready {
                    DisclosureGroup("Rate the details (optional)") {
                        ForEach(Studio.criteria, id: \.self) { key in
                            VStack(alignment: .leading) {
                                Text(key).font(BB.body(14))
                                Picker(key, selection: Binding(get: { lab.judgements[key] ?? "" },
                                    set: { value in lab.judgements[key] = value.isEmpty ? nil : value })) {
                                    Text("Skip").tag("")
                                    ForEach(["A", "Tie", "B"], id: \.self) { Text($0).tag($0) }
                                }.pickerStyle(.segmented).labelsHidden()
                            }.padding(.top, 8)
                        }
                    }
                }
                FlexibleRow(spacing: 8) {
                    ForEach(["A", "Tie", "B"], id: \.self) { item in
                        Button { lab.choose(item) } label: { Text(item) }
                            .buttonStyle(MainButton(secondary: true))
                            .accessibilityLabel(item == "Tie" ? "Tie" : "Prefer \(item)")
                            .accessibilityIdentifier("compare.vote.\(item)")
                    }
                }.disabled(!ready || lab.running)
            }
        }
        Button("New comparison", systemImage: "arrow.counterclockwise", action: lab.newComparison)
            .buttonStyle(.borderless).disabled(lab.running).frame(minHeight: 44)
    }

    private func reveal(_ side: String, _ take: RevealedTake) -> some View {
        let label = take.modelID.map { id in
            if take.source == "Mac reference" {
                return BrandCatalog.editions.first { $0.id == id }?.displayName ?? id
            }
            return BrandCatalog.label(id, hash: take.manifest)
        }
        return VStack(alignment: .leading, spacing: 7) {
            Text("\(side)  ·  \(label ?? take.source)").font(BB.body(18, weight: .semibold))
            Text(take.file).font(BB.mono(12)).textSelection(.enabled)
            if let id = take.modelID { Text(take.source + "  ·  " + id).font(BB.body(14)) }
            if let steps = take.steps { Text("\(steps) flow steps").font(BB.mono(12)) }
            if let hash = take.manifest { Text(hash).font(BB.mono(12)).textSelection(.enabled) }
        }
    }
}

/// Side controls deliberately receive no file, duration, waveform or model fields.
private struct BlindControl: View {
    let lab: Studio
    let side: String
    var body: some View {
        let active = lab.playing == side, heard = lab.heard.contains(side)
        let title = active ? "Stop" : heard ? "Replay" : "Listen"
        Button {
            if active { lab.stop() } else { lab.play(side) }
        } label: {
            VStack(spacing: 13) {
                Text(side).font(BB.display(56))
                Image(systemName: active ? "stop.circle.fill" : "play.circle.fill")
                    .font(.system(size: 45)).foregroundStyle(BB.highlight)
                Label(title, systemImage: heard ? "checkmark" : "headphones").font(BB.body(15, weight: .medium))
                ProgressView(value: active ? lab.comparisonProgress : heard ? 1 : 0)
                    .tint(BB.highlight).frame(maxWidth: 175)
            }.padding(20).frame(maxWidth: .infinity).foregroundStyle(BB.playerText)
                .background(BB.player, in: RoundedRectangle(cornerRadius: 22))
        }.buttonStyle(.plain).disabled(lab.running && !active)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel("\(title) clip \(side)")
            .accessibilityValue(heard ? "Heard" : "Not yet heard")
            .accessibilityIdentifier("compare.play.\(side)")
    }
}

struct BenchmarkPage: View {
    @Bindable var lab: Studio
    @Binding var importModel: Bool
    @State private var query = ""
    private var history: [Report] {
        lab.reports.filter { row in
            let name = BrandCatalog.label(row.model, hash: row.manifestSha256)
            return query.isEmpty || [name, row.model, row.device, row.suite.title, row.status, row.schedule ?? ""]
                .joined(separator: " ").localizedCaseInsensitiveContains(query)
        }
    }

    var body: some View {
        Panel {
            HStack(spacing: 10) {
                BrandMark(width: 39, bench: true).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 1) {
                    Kicker("The Listening Bench")
                    Text(lab.busy == "benchmark" ? "Testing locally" : "On-device test").font(BB.display(32))
                }
            }
            if lab.busy == "benchmark" {
                Text(lab.model?.displayName ?? "Benchmark").font(BB.body(17, weight: .semibold))
                ProgressView(value: lab.fraction)
                Text(lab.status).font(BB.mono(13))
                Button("Stop benchmark", systemImage: "stop.fill", action: lab.stop)
                    .buttonStyle(MainButton(stop: true)).accessibilityIdentifier("tests.stop")
            } else if lab.model == nil {
                Text("Choose a model to test on this device.")
                Button { importModel = true } label: { Label("Import model", systemImage: "folder.badge.plus") }
                    .buttonStyle(MainButton()).disabled(lab.running)
            } else {
                Group {
                    Picker("Suite", selection: $lab.suite) {
                        // A genuine fresh-process request is run by the launch harness.
                        ForEach([Suite.quick, .full, .soak, .profile], id: \.self) { Text($0.title).tag($0) }
                    }.pickerStyle(.menu).accessibilityIdentifier("tests.suite")
                    Text(lab.suite.details).font(BB.body(15)).foregroundStyle(BB.muted)
                    SchedulePicker(lab: lab)
                    Button { lab.benchmark() } label: { Label("Run benchmark", systemImage: "play.fill") }
                        .buttonStyle(MainButton()).accessibilityIdentifier("tests.start")
                    Text("Playback is muted. Keep the app in front and leave the audio route unchanged.")
                        .font(BB.body(13)).foregroundStyle(BB.muted)
                }.disabled(lab.running)
            }
        }
        if !lab.reports.isEmpty {
            Kicker("Recent results  /  \(lab.reports.count)").padding(.top, 5)
            SearchInput(label: "Search runs", query: $query)
            if history.isEmpty { ContentUnavailableView.search(text: query) }
            LazyVStack(spacing: 13) {
                ForEach(history) { report in ReportView(report: report) }
            }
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
                    Text(BrandCatalog.label(report.model, hash: report.manifestSha256)).font(BB.body(20, weight: .semibold))
                    Text(Date(timeIntervalSince1970: report.started).formatted(date: .abbreviated, time: .shortened))
                        .font(BB.mono(12)).foregroundStyle(BB.muted)
                    Text("\(report.suite.title) · \(report.status == "running" ? "Interrupted" : report.status.capitalized)")
                        .font(BB.body(14, weight: .medium)).foregroundStyle(report.status == "complete" ? BB.action : BB.warning)
                }
                Spacer()
                ShareLink(item: report.url) { Image(systemName: "square.and.arrow.up").frame(width: 44, height: 44) }
                    .buttonStyle(.borderless).accessibilityLabel("Export benchmark JSON")
            }
            if let error = report.error { Text(error).font(.callout).foregroundStyle(BB.danger) }
            if !report.warm.isEmpty {
                FlexibleRow {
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
                    LabeledContent("Model ID", value: report.model)
                    Text(report.manifestSha256).font(BB.mono(12)).textSelection(.enabled)
                    LabeledContent("Hardware", value: report.device)
                    LabeledContent("Operating system", value: report.system)
                    LabeledContent("Thermal state at start", value: report.startingThermal)
                    LabeledContent("Low power mode", value: report.lowPowerMode ? "On" : "Off")
                    LabeledContent("Fresh process", value: report.freshProcess ? "Yes" : "No")
                    if let first = report.observations.first(where: { $0.phase == "first" })?.metrics {
                        LabeledContent("First request PCM", value: display(first.firstPcmMs, format: "%.0f ms"))
                        LabeledContent("First request onset", value: display(first.estimatedAudibleMs, format: "%.0f ms"))
                    }
                    LabeledContent("Build", value: report.build ?? "Legacy")
                    LabeledContent("Schedule", value: report.schedule ?? "Legacy")
                    Text("Estimated onset includes audio setup and output latency, excluding model load. P95 requires 20 timed observations per mode.")
                        .font(BB.body(13)).foregroundStyle(BB.muted)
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
                    if report.failures > 0 {
                        ForEach(report.observations.indices, id: \.self) { i in
                            if let failure = report.observations[i].failure {
                                Text(report.observations[i].prompt + " · " + failure).foregroundStyle(BB.warning)
                            }
                        }
                    }
                    if let stop = report.cancellation?["render_stop_ms"] {
                        LabeledContent("Render stop", value: display(stop, format: "%.1f ms"))
                    }
                    Text("A real-time factor below 1 means the model generated audio faster than playback. First audio is measured when PCM is ready.")
                        .font(BB.body(13)).foregroundStyle(BB.muted)
                }.font(BB.body(14)).monospacedDigit().padding(.top, 10)
            }
        }
    }
}
