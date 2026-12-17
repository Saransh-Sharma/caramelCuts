import Foundation
import SwiftUI

extension Notification.Name {
    static let brandSettings = Self("caramel.settings")
    static let brandImport = Self("caramel.import")
}

private struct SettingsAction: EnvironmentKey {
    static let defaultValue: () -> Void = {}
}
extension EnvironmentValues {
    var showBrandSettings: () -> Void {
        get { self[SettingsAction.self] }
        set { self[SettingsAction.self] = newValue }
    }
}

#if os(macOS)
struct BrandCommands: Commands {
    var body: some Commands {
        CommandGroup(replacing: .appInfo) {
            Button("About Caramel Lab") { NotificationCenter.default.post(name: .brandSettings, object: nil) }
        }
        CommandGroup(replacing: .appSettings) {
            Button("Settings…") { NotificationCenter.default.post(name: .brandSettings, object: nil) }
                .keyboardShortcut(",", modifiers: .command)
        }
    }
}
#endif

private enum Introduction: String, Identifiable {
    case welcome, settings
    var id: String { rawValue }
}

struct BrandExperience: ViewModifier {
    @Bindable var lab: Studio
    @AppStorage("bb.appearance") private var appearance = "system"
    @AppStorage("bb.introShown") private var introduced = false
    @State private var page: Introduction?
    @State private var importAfterDismiss = false

    private var scheme: ColorScheme? {
        switch appearance {
        case "dark": .dark
        case "light": .light
        default: nil
        }
    }

    func body(content: Content) -> some View {
        content
            .environment(\.showBrandSettings, { page = .settings })
            .onReceive(NotificationCenter.default.publisher(for: .brandSettings)) { _ in page = .settings }
            .task {
                guard ProcessInfo.processInfo.environment["CARAMEL_JOB"] == nil, !introduced else { return }
                lab.start()
                guard lab.message == nil else { return }
                let folders = [Library.models, Library.reports, Library.audio, Library.votes, Library.incoming]
                let empty = folders.allSatisfy {
                    (try? FileManager.default.contentsOfDirectory(at: $0, includingPropertiesForKeys: nil,
                                                                   options: .skipsHiddenFiles).isEmpty) == true
                }
                if empty && UserDefaults.standard.object(forKey: "selected") == nil { page = .welcome }
                else { introduced = true }
            }
            #if targetEnvironment(simulator) || LAB_REVIEW
            .task {
                guard let route = ProcessInfo.processInfo.environment["LAB_REVIEW_SCREEN"],
                      ProcessInfo.processInfo.environment["CARAMEL_JOB"] == nil else { return }
                lab.start()
                try? await Task.sleep(for: .milliseconds(300))
                if let tab = SectionID(rawValue: route) { lab.tab = tab }
                else if route == "Settings" { page = .settings }
                else if route == "Welcome" { page = .welcome }
                else if let sheet = WorkspaceSheet(rawValue: route) { sheet.present() }
                else if route == "Blind", lab.hasReference {
                    lab.tab = .listen
                    lab.compare([Studio.reference("Original", "live"), Studio.reference("Balanced-4D", "live")])
                }
            }
            #endif
            .sheet(item: $page, onDismiss: {
                introduced = true
                if lab.playingSample { lab.stop() }
                if importAfterDismiss {
                    importAfterDismiss = false
                    NotificationCenter.default.post(name: .brandImport, object: nil)
                }
            }) { item in
                PublisherSheet(lab: lab, welcome: item == .welcome, appearance: $appearance) {
                    importAfterDismiss = true
                    page = nil
                }
                .preferredColorScheme(scheme)
            }
            .preferredColorScheme(scheme)
    }
}

private struct ExampleTake: Decodable, Identifiable {
    let id: String, file: String, seconds: Double, peaks: [Int]
    var url: URL? { Bundle.main.url(forResource: file, withExtension: nil, subdirectory: "Samples") }
    var name: String { BrandCatalog.editions.first { $0.id == id }?.shortName ?? id }
    static let all: [Self] = {
        guard let url = Bundle.main.url(forResource: "sources", withExtension: "json", subdirectory: "Samples"),
              let data = try? Data(contentsOf: url) else { return [] }
        return (try? JSONDecoder().decode([Self].self, from: data)) ?? []
    }()
}

private struct ExampleRow: View {
    @Bindable var lab: Studio
    let take: ExampleTake
    @Environment(\.dynamicTypeSize) private var type
    var body: some View {
        let active = lab.playingSample && lab.sampleURL == take.url
        Button {
            if active { lab.stop() }
            else if let url = take.url { lab.playSample(url) }
        } label: {
            HStack(spacing: 12) {
                Image(systemName: active ? "stop.fill" : "play.fill")
                    .font(.system(size: 14, weight: .semibold)).foregroundStyle(BB.onAction)
                    .frame(width: 36, height: 36).background(BB.action, in: Circle())
                Text(take.name).font(BB.body(15, weight: .semibold)).fixedSize(horizontal: false, vertical: true).layoutPriority(1)
                if !type.isAccessibilitySize {
                    let progress = active ? lab.transport.playedSeconds / take.seconds : 0
                    Canvas { context, size in
                        let step = size.width / CGFloat(max(take.peaks.count, 1))
                        let peak = CGFloat(max(1, take.peaks.max() ?? 1))
                        for (i, value) in take.peaks.enumerated() {
                            let height = max(2, size.height * CGFloat(value) / peak)
                            let x = CGFloat(i) * step
                            let rect = CGRect(x: x, y: (size.height - height) / 2, width: step * 0.64, height: height)
                            context.fill(Path(roundedRect: rect, cornerRadius: 2),
                                         with: .color(x < size.width * progress ? BB.accent : BB.line))
                        }
                    }.frame(height: 28).accessibilityHidden(true)
                    Text(String(format: "%.2fs", take.seconds)).font(BB.mono(12)).foregroundStyle(BB.muted)
                } else { Spacer(minLength: 0) }
            }
            .frame(maxWidth: .infinity, minHeight: 52).contentShape(Rectangle())
        }
        .buttonStyle(.plain).disabled(take.url == nil || (lab.running && !active))
        .accessibilityLabel("\(active ? "Stop" : "Play") \(take.name), \(String(format: "%.2f", take.seconds)) seconds")
        .accessibilityIdentifier("sample.\(take.id)")
    }
}

private struct PublisherSheet: View {
    @Bindable var lab: Studio
    let welcome: Bool
    @Binding var appearance: String
    let openImport: () -> Void
    @Environment(\.dismiss) private var dismiss
    private var version: String {
        let info = Bundle.main.infoDictionary
        let version = info?["CFBundleShortVersionString"] as? String ?? "1.0"
        let build = info?["CFBundleVersion"] as? String ?? "–"
        return "v\(version)  /  Build \(build)"
    }

    var body: some View {
        VStack(spacing: 0) {
            HStack {
                BrandMark(width: 166, lockup: true)
                Spacer()
                Button(welcome ? "Skip" : "Done") { dismiss() }
                    .buttonStyle(.plain).foregroundStyle(BB.action).frame(minWidth: 44, minHeight: 44)
                    .keyboardShortcut(.cancelAction)
            }.padding(.horizontal, 22).padding(.top, 14)
            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    if !welcome { preferences }
                    Panel(dark: true, spacing: 10) {
                        Kicker(welcome ? "Welcome to Caramel Lab" : "Coffee break", color: BB.highlight)
                        Text("One line, three takes.").font(BB.display(39))
                            .accessibilityAddTraits(.isHeader).fixedSize(horizontal: false, vertical: true)
                        Text("“Hey, I made coffee. Want to sit outside for a minute?”")
                            .font(BB.body(17)).lineSpacing(3).fixedSize(horizontal: false, vertical: true)
                    }
                    VStack(alignment: .leading, spacing: 6) {
                        Text("Recorded on iPhone 15 Plus · Buffered playback")
                            .font(BB.body(13)).foregroundStyle(BB.muted)
                        ForEach(ExampleTake.all) { take in
                            ExampleRow(lab: lab, take: take)
                            LabRule()
                        }
                    }
                    if welcome {
                        Text("These examples work offline. Import a model folder to read your own words aloud on this device.")
                            .font(BB.body(15)).foregroundStyle(BB.muted)
                        Button("Import a model folder…", action: openImport)
                            .buttonStyle(MainButton()).disabled(lab.running)
                        Button("Explore Caramel Lab") { dismiss() }.buttonStyle(MainButton(secondary: true))
                    } else { credits }
                }
                .padding(.horizontal, 22).padding(.top, 14).padding(.bottom, 22)
                .frame(maxWidth: 540)
            }
        }
        .font(BB.body()).foregroundStyle(BB.ink).tint(BB.action)
        .background(BB.paper.ignoresSafeArea())
        #if os(macOS)
        .frame(width: 495, height: 650)
        #endif
    }

    private var preferences: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Caramel Lab").font(BB.display(42)).accessibilityAddTraits(.isHeader)
            Text("By Bits & Breath   ·   " + version).font(BB.mono()).foregroundStyle(BB.muted)
            Text("Appearance").font(BB.body(15, weight: .semibold))
            Picker("Appearance", selection: $appearance) {
                Text("System").tag("system")
                Text("Light").tag("light")
                Text("Dark").tag("dark")
            }.labelsHidden().pickerStyle(.segmented)
            Text("Your scripts, audio and listening votes stay on this device unless you share them.")
                .font(BB.body(14)).foregroundStyle(BB.muted)
        }
    }

    private var credits: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("Credits & licenses").font(BB.display(31)).accessibilityAddTraits(.isHeader)
            Text("Caramel-2 by [Cloudy](https://cloudy.so), distilled from VoxCPM2 by OpenBMB. Caramel Cuts is an independent collection of MLX editions.")
            Text("Interface design inspired by [RareUI](https://www.rareui.com/components).")
            Link("Source code, Apache 2.0 license and notices", destination: URL(string: "https://github.com/Saransh-Sharma/caramelCuts")!)
            ForEach(["NOTICE", "LICENSE"], id: \.self) { name in
                if let url = Bundle.main.url(forResource: name, withExtension: nil),
                   let text = try? String(contentsOf: url, encoding: .utf8) {
                    DisclosureGroup(name == "NOTICE" ? "Cloudy notice" : "Apache License 2.0") {
                        Text(text).font(BB.body(13)).textSelection(.enabled).padding(.top, 8)
                    }
                }
            }
            ForEach(["Geist", "GeistMono", "InstrumentSerif"], id: \.self) { name in
                if let url = Bundle.main.url(forResource: "OFL-" + name.lowercased(), withExtension: "txt", subdirectory: "Fonts"),
                   let notice = try? String(contentsOf: url, encoding: .utf8) {
                    DisclosureGroup(name + " · SIL Open Font License") {
                        Text(notice).font(BB.body(13)).textSelection(.enabled).padding(.top, 8)
                    }
                }
            }
        }.font(BB.body(15))
    }
}
