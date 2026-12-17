import SwiftUI
import UniformTypeIdentifiers

@main @MainActor struct CaramelLab: App {
    @State private var studio = Studio()
    var body: some Scene {
        #if os(macOS)
        Window("Caramel Lab", id: "studio") {
            RootView(lab: studio)
                .modifier(BrandExperience(lab: studio))
                .frame(minWidth: 710, minHeight: 620)
        }
        .defaultSize(width: 1170, height: 810)
        .windowResizability(.contentMinSize)
        .commands {
            BrandCommands()
            CommandMenu("Studio") {
                Button("Generate speech") { studio.speak() }
                    .keyboardShortcut(.return, modifiers: .command)
                    .disabled(studio.tab != .play || studio.running || studio.model == nil || studio.wordCount == 0)
                Button("Preview first line") { studio.speak(openingOnly: true) }
                    .keyboardShortcut(.return, modifiers: [.command, .shift])
                    .disabled(studio.tab != .play || studio.running || studio.model == nil || studio.previewLine == nil)
                Button(studio.transport.isPlaying ? "Pause take" : "Play take") { studio.toggleReplay() }
                    .keyboardShortcut("p", modifiers: .command)
                    .disabled(studio.tab != .play || !studio.transport.canSeek ||
                              (studio.running && !studio.isReplaying && !studio.playingSample))
                Button("Stop") { studio.stop() }.disabled(!studio.running)
                Divider()
                Button("Choose model…") { WorkspaceSheet.models.present() }
                    .keyboardShortcut("k", modifiers: .command).disabled(studio.running)
                Button("Browse scripts…") { WorkspaceSheet.scripts.present() }
                    .keyboardShortcut("l", modifiers: [.command, .shift]).disabled(studio.running)
                Button("Show model folder") { NSWorkspace.shared.open(Library.models) }
                Divider()
                ForEach(SectionID.allCases) { tab in
                    Button(tab.rawValue) { studio.tab = tab }
                        .keyboardShortcut(tab.key, modifiers: .command)
                }
            }
        }
        #else
        WindowGroup { RootView(lab: studio).modifier(BrandExperience(lab: studio)) }
        #endif
    }
}

enum WorkspaceSheet: String, Identifiable {
    case models, scripts, controls
    var id: String { rawValue }
    static let request = Notification.Name("lab.workspace.sheet")
    func present() { NotificationCenter.default.post(name: Self.request, object: rawValue) }
}

extension SectionID {
    var ordinal: Int { Self.allCases.firstIndex(of: self)! + 1 }
    var key: KeyEquivalent { KeyEquivalent(Character(String(ordinal))) }
    var compactTitle: String { self == .bench ? "Tests" : rawValue }
    var eyebrow: String {
        switch self {
        case .play: "Local speech"
        case .listen: "Blind listening"
        case .bench: "The Listening Bench"
        case .library: "Caramel Cuts"
        }
    }
}

struct RootView: View {
    @Bindable var lab: Studio
    @Environment(\.scenePhase) private var phase
    @Environment(\.dynamicTypeSize) private var size
    @State private var importModel = false
    @State private var sheet: WorkspaceSheet?
    @State private var importAfterSheet = false
    @State private var railHidden = false
    @State private var inspectorHidden = false
    @State private var editing = false
    private let automated = ProcessInfo.processInfo.environment["CARAMEL_JOB"] != nil

    var body: some View {
        GeometryReader { geo in
            let hasRail = geo.size.width >= 740 && !size.isAccessibilitySize
            let sidebar = hasRail && !railHidden
            let canInspect = geo.size.width >= 1040 && size < .xxLarge
            let inspect = canInspect && !inspectorHidden
            HStack(spacing: 0) {
                if sidebar {
                    LabNavigation(lab: lab, sidebar: true)
                        .frame(width: geo.size.width >= 1170 ? 220 : 190)
                }
                VStack(spacing: 0) {
                    ScrollView {
                        VStack(alignment: .leading, spacing: 17) {
                            WorkspaceHeader(lab: lab, sheet: $sheet, railHidden: $railHidden,
                                            inspectorHidden: $inspectorHidden, wide: hasRail,
                                            canInspect: canInspect, inspecting: inspect)
                            if lab.busy == "import" {
                                OperationStrip(lab: lab)
                            } else if lab.running && lab.tab != .play && lab.busy != "listen" &&
                                        !(lab.busy == "benchmark" && lab.tab == .bench) {
                                OperationStrip(lab: lab)
                            }
                            if (lab.tab == .play || lab.tab == .bench), let note = lab.model?.tierNotice {
                                ExperimentalNotice(text: note)
                            }
                            switch lab.tab {
                            case .play:
                                StudioPage(lab: lab, sheet: $sheet, importModel: $importModel,
                                           editing: $editing, inspect: inspect, wide: hasRail)
                            case .listen: ComparePage(lab: lab)
                            case .bench: BenchmarkPage(lab: lab, importModel: $importModel)
                            case .library: ModelsPage(lab: lab, importModel: $importModel)
                            }
                        }
                        .padding(.horizontal, hasRail ? (geo.size.width >= 1200 ? 40 : 25) : 16)
                        .padding(.top, hasRail ? 23 : 10).padding(.bottom, 20)
                        .frame(maxWidth: inspect && lab.tab == .play ? 1190 : 920, alignment: .leading)
                        .frame(maxWidth: .infinity)
                    }
                    .scrollDismissesKeyboard(.interactively)
                    .id(lab.tab)
                    if lab.tab == .play && (!inspect || editing) && lab.busy != "import" {
                        StudioActions(lab: lab, importModel: $importModel, horizontal: hasRail, editing: editing)
                            .padding(.horizontal, hasRail ? 25 : 16).padding(.vertical, editing ? 5 : 10)
                            .frame(maxWidth: 920)
                    }
                    if !sidebar && !editing {
                        LabRule()
                        LabNavigation(lab: lab, sidebar: false)
                    }
                }
            }
        }
        .foregroundStyle(BB.ink).font(BB.body())
        .background(BB.paper.ignoresSafeArea()).tint(BB.action)
        .sheet(item: $sheet, onDismiss: {
            if importAfterSheet { importAfterSheet = false; importModel = true }
        }) { item in
            Group {
                switch item {
                case .models:
                    ModelChooser(lab: lab) { importAfterSheet = true; sheet = nil }
                case .scripts: ScriptDial(lab: lab)
                case .controls: StudioControlsSheet(lab: lab)
                }
            }
            .foregroundStyle(BB.ink).font(BB.body()).tint(BB.action)
            .background(BB.paper.ignoresSafeArea())
        }
        .modifier(MotionPolicy(measuring: automated || lab.busy == "benchmark"))
        .onAppear { lab.start() }
        .onReceive(NotificationCenter.default.publisher(for: .brandImport)) { _ in
            if sheet != nil { importAfterSheet = true; sheet = nil }
            else { importModel = true }
        }
        .onReceive(NotificationCenter.default.publisher(for: WorkspaceSheet.request)) { note in
            guard !lab.running, sheet == nil, let raw = note.object as? String, let requested = WorkspaceSheet(rawValue: raw) else { return }
            if requested == .scripts { lab.tab = .play }
            sheet = requested
        }
        .onChange(of: lab.tab) { old, _ in
            editing = false
            if old == .listen && lab.busy == "listen" { lab.stop() }
        }
        .onChange(of: phase) { _, value in
            #if os(iOS)
            if value == .background {
                sheet = nil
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
        #else
        .onExitCommand { if lab.running { lab.stop() } }
        #endif
        .fileImporter(isPresented: $importModel, allowedContentTypes: [.folder]) { result in
            do { lab.install(try result.get()) }
            catch { if (error as NSError).code != NSUserCancelledError { lab.message = error.localizedDescription } }
        }
        .alert("Caramel Lab", isPresented: Binding(get: { lab.message != nil }, set: { if !$0 { lab.message = nil } })) {
            Button("OK") { lab.message = nil }
        } message: { Text(lab.message ?? "") }
    }
}

private struct WorkspaceHeader: View {
    @Bindable var lab: Studio
    @Binding var sheet: WorkspaceSheet?
    @Binding var railHidden: Bool
    @Binding var inspectorHidden: Bool
    let wide: Bool, canInspect: Bool, inspecting: Bool
    @Environment(\.showBrandSettings) private var settings
    @Environment(\.dynamicTypeSize) private var size
    var body: some View {
        FlexibleRow(spacing: 6) {
            HStack(spacing: 9) {
                if wide {
                    Button { railHidden.toggle() } label: {
                        Image(systemName: "sidebar.left").frame(width: 27, height: 44)
                    }.buttonStyle(.plain).foregroundStyle(BB.muted)
                        .accessibilityLabel(railHidden ? "Show sidebar" : "Hide sidebar")
                } else {
                    Button { settings() } label: {
                        BrandMark(width: 36, bench: lab.tab == .bench).frame(width: 44, height: 44)
                    }.buttonStyle(.plain).accessibilityLabel("Settings and about Caramel Lab").accessibilityIdentifier("app.settings")
                }
                Text(wide ? lab.tab.rawValue : lab.tab.compactTitle)
                    .font(wide ? BB.display(52) : BB.body(30, weight: .bold))
                    .accessibilityAddTraits(.isHeader).minimumScaleFactor(0.78)
                if wide || !size.isAccessibilitySize { Spacer(minLength: 2) }
            }
            HStack(spacing: 10) {
                if wide && ((inspecting && lab.tab == .play) || lab.tab == .listen || lab.tab == .library) {
                    Kicker(lab.tab.eyebrow + "    /    0\(lab.tab.ordinal)")
                }
                if (lab.tab == .play && !inspecting) || lab.tab == .bench {
                    ModelPill(lab: lab) { sheet = .models }
                }
                if lab.tab == .play && canInspect {
                    Button { inspectorHidden.toggle() } label: {
                        Image(systemName: "sidebar.right").frame(width: 34, height: 44)
                    }.buttonStyle(.plain).accessibilityLabel(inspecting ? "Hide voice inspector" : "Show voice inspector").accessibilityIdentifier("studio.inspector")
                }
                if wide && railHidden {
                    Button { settings() } label: { Image(systemName: "gearshape").frame(width: 36, height: 44) }
                        .buttonStyle(.plain).accessibilityLabel("Settings")
                }
            }
        }
    }
}

private struct LabNavigation: View {
    @Bindable var lab: Studio
    let sidebar: Bool
    @Namespace private var rail
    @Environment(\.labMotion) private var motion
    @Environment(\.showBrandSettings) private var settings
    @Environment(\.colorScheme) private var scheme
    @Environment(\.dynamicTypeSize) private var size

    var body: some View {
        let layout = sidebar ? AnyLayout(VStackLayout(alignment: .leading, spacing: 6))
                             : AnyLayout(HStackLayout(spacing: 0))
        layout {
            if sidebar {
                BrandMark(width: 44).accessibilityHidden(true).padding(.leading, 10)
                Text("Caramel Lab").font(BB.display(34)).lineLimit(1).minimumScaleFactor(0.8)
                    .padding(.leading, 10).padding(.bottom, 28)
            }
            ForEach(SectionID.allCases) { tab in
                item(tab)
            }
            if sidebar {
                Spacer(minLength: 14)
                Button { settings() } label: {
                    Label("Settings", systemImage: "gearshape").font(BB.body(15))
                        .frame(minHeight: 44).padding(.leading, 10)
                }.buttonStyle(.plain).foregroundStyle(BB.muted).accessibilityIdentifier("app.settings")
                LabRule().padding(.vertical, 8)
                Button { settings() } label: { BrandMark(width: 150, lockup: true) }
                    .buttonStyle(.plain).accessibilityLabel("About Bits & Breath")
                    .padding(.leading, 6)
            }
        }
        .padding(.horizontal, sidebar ? 14 : 4).padding(.top, sidebar ? 32 : 6)
        .padding(.bottom, sidebar ? 23 : 4)
        .background((sidebar ? BB.panel.opacity(scheme == .dark ? 0.52 : 0.78) : BB.paper).ignoresSafeArea())
        .animation(motion ? .easeInOut(duration: 0.23) : nil, value: lab.tab)
    }

    private func item(_ tab: SectionID) -> some View {
        let active = tab == lab.tab
        let layout = sidebar ? AnyLayout(HStackLayout(spacing: 8)) : AnyLayout(VStackLayout(spacing: 4))
        return Button { lab.tab = tab } label: {
            layout {
                if !sidebar {
                    if tab == .play { BrandMark(width: 25).frame(height: 23).accessibilityHidden(true) }
                    else { Image(systemName: tab.icon).font(.system(size: 19, weight: .medium)).frame(height: 23) }
                }
                Text(sidebar ? tab.rawValue : tab.compactTitle)
                    .font(BB.body(sidebar ? 15 : 12, weight: active ? .semibold : .regular))
                    .dynamicTypeSize(...DynamicTypeSize.xxxLarge)
                    .minimumScaleFactor(0.7).lineLimit(1)
            }
            .foregroundStyle(active && !sidebar ? BB.accent : BB.ink)
            .padding(.horizontal, sidebar ? 15 : 1)
            .frame(maxWidth: .infinity, minHeight: sidebar ? 46 : 54, alignment: sidebar ? .leading : .center)
            .background {
                if active {
                    if sidebar {
                        RoundedRectangle(cornerRadius: 12).fill(BB.accent.opacity(0.12))
                            .overlay(alignment: .leading) { Capsule().fill(BB.accent).frame(width: 3, height: 18) }
                            .matchedGeometryEffect(id: "position", in: rail)
                    } else {
                        VStack { Capsule().fill(BB.accent).frame(width: 25, height: 3); Spacer() }
                            .matchedGeometryEffect(id: "position", in: rail)
                    }
                }
            }
            .contentShape(Rectangle())
        }.buttonStyle(.plain)
        .accessibilityLabel(tab.rawValue)
        .accessibilityIdentifier("nav.\(tab.rawValue.lowercased())")
        .accessibilityAddTraits(active ? .isSelected : [])
        #if os(iOS)
        .keyboardShortcut(tab.key, modifiers: .command)
        #endif
    }
}

struct OperationStrip: View {
    @Bindable var lab: Studio
    var body: some View {
        HStack {
            ProgressView().controlSize(.small)
            Text(lab.status).font(BB.body(14)).frame(maxWidth: .infinity, alignment: .leading)
            Button("Stop", action: lab.stop).buttonStyle(.bordered)
        }
    }
}
