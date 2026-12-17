import SwiftUI

struct ModelPill: View {
    let lab: Studio
    let choose: () -> Void
    var body: some View {
        Button(action: choose) {
            HStack(spacing: 7) {
                Text(lab.model?.shortName ?? "Model").font(BB.body(15, weight: .semibold))
                    .lineLimit(2).minimumScaleFactor(0.8)
                Image(systemName: "chevron.down").font(.caption.weight(.semibold))
            }
            .padding(.horizontal, 13).frame(minHeight: 38)
            .foregroundStyle(BB.action).background(BB.action.opacity(0.09), in: Capsule())
            .frame(minHeight: 44).contentShape(Rectangle())
        }.buttonStyle(.plain)
            .disabled(lab.running)
            .accessibilityIdentifier("models.picker")
            .accessibilityLabel("Choose model, " + (lab.model?.displayName ?? "none selected"))
            #if os(iOS)
            .keyboardShortcut("k", modifiers: .command)
            #endif
    }
}

struct ModelChooser: View {
    let lab: Studio
    let requestImport: () -> Void
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            SheetTop(title: "Choose a model", close: "Cancel")
            ScrollView {
                ModelBrowser(lab: lab, library: false) { model in
                    lab.select(model)
                    dismiss()
                }
            }.scrollDismissesKeyboard(.interactively)
            Button(action: requestImport) {
                Label("Import model folder", systemImage: "folder.badge.plus")
            }.buttonStyle(MainButton(secondary: !lab.models.isEmpty)).disabled(lab.running)
        }.padding(20)
        #if os(macOS)
        .frame(width: 565, height: 640)
        #endif
    }
}

struct ModelsPage: View {
    let lab: Studio
    @Binding var importModel: Bool
    @Environment(\.showBrandSettings) private var settings
    var body: some View {
        Panel {
            FlexibleRow {
                NumberTile(title: "Installed", value: "\(lab.models.count)")
                NumberTile(title: "On disk", value: String(format: "%.2f GB", Double(lab.models.reduce(0) { $0 + $1.size }) / 1e9))
                NumberTile(title: "In memory", value: lab.models.first { $0.id == lab.activeModelID }?.shortName ?? "None")
            }
            Text("Choose a folder containing manifest.json and the model weights. Caramel Lab checks every file before installing a local copy.")
                .font(BB.body(14)).foregroundStyle(BB.muted)
            Button { importModel = true } label: {
                Label("Import model folder", systemImage: "folder.badge.plus")
            }.buttonStyle(MainButton()).disabled(lab.running)
        }
        ModelBrowser(lab: lab, library: true) { model in
            lab.select(model)
            lab.tab = .play
        }
        Button("Credits and licenses", systemImage: "info.circle") { settings() }.buttonStyle(.borderless)
    }
}

/// Treat a catalog entry and an installed package as separate until the manifest
/// identity and package size match. Unknown packages still remain usable.
private struct ModelBrowser: View {
    let lab: Studio
    let library: Bool
    let choose: (Model) -> Void
    @State private var query = ""
    @State private var family = "All"
    @State private var expanded: String?
    @State private var remove: Model?
    @State private var includeCatalog = false
    @Environment(\.labMotion) private var motion
    @Environment(\.dynamicTypeSize) private var size

    private var installed: [Model] {
        lab.models.filter { matches($0.displayName, $0.id, $0.family, $0.evidence) }
    }
    private var available: [BrandEdition] {
        BrandCatalog.editions.filter { edition in
            !lab.models.contains(where: { $0.edition == edition }) &&
                matches(edition.displayName, edition.id, edition.family, edition.evidence)
        }
    }
    private func matches(_ name: String, _ id: String, _ group: String, _ evidence: String) -> Bool {
        (family == "All" || group == family) &&
        (query.isEmpty || [name, id, group, evidence].joined(separator: " ").localizedCaseInsensitiveContains(query))
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            FlexibleRow {
                SearchInput(label: "Name, ID or evidence", query: $query)
                Picker("Family", selection: $family) {
                    ForEach(["All", "Nano", "Mini", "Core", "Studio", "Reference", "Other"], id: \.self) {
                        Text($0).tag($0)
                    }
                }.pickerStyle(.menu)
            }
            if lab.models.isEmpty {
                Text("No models installed. Import a Caramel Cuts folder to generate speech offline.")
                    .font(BB.body(15)).foregroundStyle(BB.muted)
            } else if installed.isEmpty {
                Text("No installed models match.").foregroundStyle(BB.muted)
            } else {
                Kicker("Installed  /  \(installed.count)")
                ForEach(installed) { model in
                    entry(model)
                }
            }
            if !available.isEmpty {
                DisclosureGroup(isExpanded: $includeCatalog) {
                    VStack(alignment: .leading, spacing: 14) {
                        Text("These editions are listed for reference. Import their files before selecting them.")
                            .font(BB.body(14)).foregroundStyle(BB.muted)
                        ForEach(available) { edition in
                            LabRule()
                            FlexibleRow {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(edition.displayName).font(BB.body(16, weight: .semibold))
                                    Text(edition.id).font(BB.mono(12)).textSelection(.enabled)
                                }.frame(maxWidth: .infinity, alignment: .leading)
                                VStack(alignment: .trailing, spacing: 4) {
                                    Text(String(format: "%.1f MB", Double(edition.packageBytes) / 1e6)).font(BB.mono(12))
                                    Text(edition.evidence).font(BB.body(13)).foregroundStyle(edition.evidence == "Experimental" ? BB.warning : BB.muted)
                                }
                            }
                        }
                    }.padding(.top, 8)
                } label: {
                    Text("Catalog · \(available.count) uninstalled").font(BB.body(16, weight: .semibold))
                        .frame(minHeight: 44)
                }.padding(.horizontal, 15).padding(.vertical, 6)
                    .background(BB.surface, in: RoundedRectangle(cornerRadius: 16))
            }
        }
        .onAppear { includeCatalog = lab.models.isEmpty }
        .onChange(of: query) { _, value in if !value.isEmpty && installed.isEmpty { includeCatalog = true } }
        .confirmationDialog("Remove \(remove?.shortName ?? "model") from this library?", isPresented: Binding(
            get: { remove != nil }, set: { if !$0 { remove = nil } }), titleVisibility: .visible, presenting: remove) { model in
            Button("Remove \(model.id)", role: .destructive) { lab.remove(model) }
        } message: { _ in Text("Your source files, recordings and benchmark history will be kept.") }
    }

    private func entry(_ model: Model) -> some View {
        let open = expanded == model.id, selected = lab.selected == model.id
        return Panel(padding: 14, spacing: 10) {
            HStack(spacing: 5) {
                Button {
                    if model.tierNotice != nil && !open { expanded = model.id } else { choose(model) }
                } label: {
                    HStack(spacing: 12) {
                        Image(systemName: selected ? "checkmark.circle.fill" : "circle")
                            .font(.title2).foregroundStyle(selected ? BB.action : BB.muted)
                        VStack(alignment: .leading, spacing: 4) {
                            Text(model.shortName).font(BB.body(18, weight: .semibold))
                            Text(model.sizeLabel + "  ·  " + model.evidence)
                                .font(BB.body(13)).foregroundStyle(model.tierNotice == nil ? BB.muted : BB.warning)
                            if model.id == lab.activeModelID { Kicker("In memory") }
                        }.frame(maxWidth: .infinity, alignment: .leading)
                    }.contentShape(Rectangle())
                }.buttonStyle(.plain).disabled(lab.running)
                    .accessibilityAddTraits(selected ? .isSelected : [])
                Button {
                    withAnimation(motion ? .easeInOut(duration: 0.18) : nil) { expanded = open ? nil : model.id }
                } label: {
                    Image(systemName: "chevron.down").rotationEffect(.degrees(open ? 180 : 0))
                        .frame(width: 44, height: 44).contentShape(Rectangle())
                }.buttonStyle(.plain).accessibilityLabel((open ? "Hide details for " : "Show details for ") + model.shortName)
            }
            if open {
                LabRule()
                if let text = model.tierNotice { ExperimentalNotice(text: text) }
                Text(model.displayName).font(BB.body(16, weight: .medium))
                LabeledContent("Model ID", value: model.id).textSelection(.enabled)
                LabeledContent("Vocoder", value: model.vocoder.uppercased())
                Text("Manifest SHA-256").foregroundStyle(BB.muted)
                Text(model.checksum).font(BB.mono(12)).textSelection(.enabled)
                Button { choose(model) } label: {
                    Text(library ? "Use in Studio" : "Choose \(model.shortName)")
                }.buttonStyle(MainButton(secondary: true)).disabled(lab.running)
                if library {
                    FlexibleRow {
                        if model.id == lab.activeModelID { Button("Unload", action: lab.unload) }
                        Button("Remove model", systemImage: "trash", role: .destructive) { remove = model }
                    }.buttonStyle(.borderless).disabled(lab.running).frame(minHeight: 44)
                }
            }
        }.font(BB.body(14))
    }
}
