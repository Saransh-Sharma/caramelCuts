import SwiftUI

struct ScriptDial: View {
    let lab: Studio
    @Environment(\.dismiss) private var dismiss
    @Environment(\.labMotion) private var motion
    @Environment(\.dynamicTypeSize) private var size
    @State private var pending: Int
    @State private var search = ""
    @State private var category = "All"
    @FocusState private var typing: Bool

    init(lab: Studio) {
        self.lab = lab
        _pending = State(initialValue: lab.scriptIndex)
    }

    private var matches: [Int] {
        StudioScript.examples.indices.filter { index in
            let item = StudioScript.examples[index]
            return (category == "All" || item.group == category) &&
                (search.isEmpty || [item.title, item.group, item.voice, item.tone, lab.scriptPreview(index)]
                    .joined(separator: " ").localizedCaseInsensitiveContains(search))
        }
    }

    var body: some View {
        let choices = matches
        VStack(alignment: .leading, spacing: 12) {
            SheetTop(title: "Scripts", close: "Cancel")
            FlexibleRow {
                SearchInput(label: "Find a script", query: $search).focused($typing)
                Picker("Category", selection: $category) {
                    ForEach(["All"] + StudioScript.groups, id: \.self) { Text($0).tag($0) }
                }.labelsHidden().pickerStyle(.menu)
            }
            if choices.isEmpty {
                ContentUnavailableView.search(text: search)
            } else {
                if !typing && !size.isAccessibilitySize { wheel(choices) }
                ScrollViewReader { proxy in
                    ScrollView {
                        LazyVStack(alignment: .leading, spacing: 6) {
                            ForEach(choices, id: \.self) { index in
                                row(index).id(index)
                            }
                        }
                    }.scrollDismissesKeyboard(.interactively)
                    .onChange(of: pending, initial: true) { _, index in
                        withAnimation(motion ? .easeOut(duration: 0.18) : nil) { proxy.scrollTo(index, anchor: .center) }
                    }
                }
                Button { lab.chooseScript(pending); dismiss() } label: {
                    Label(lab.hasDraft(pending) ? "Use draft" : "Use script", systemImage: "checkmark")
                }.buttonStyle(MainButton()).keyboardShortcut(.defaultAction)
                    .disabled(!choices.contains(pending) || lab.running).accessibilityIdentifier("scripts.commit")
            }
        }
        .padding(20)
        .onChange(of: choices) { _, indices in
            if let first = indices.first, !indices.contains(pending) { pending = first }
        }
        #if os(macOS)
        .frame(width: 564, height: 655)
        #endif
    }

    private func wheel(_ choices: [Int]) -> some View {
        let offset = choices.firstIndex(of: pending) ?? 0
        let item = StudioScript.examples[pending]
        return Panel(dark: true, padding: 13, spacing: 5) {
            HStack(spacing: 6) {
                Button { step(-1, choices) } label: { Image(systemName: "chevron.left").frame(width: 44, height: 44) }
                    .accessibilityLabel("Previous script").keyboardShortcut(.leftArrow, modifiers: [])
                VStack(alignment: .center, spacing: 2) {
                    Kicker("\(offset + 1)  /  \(choices.count)", color: BB.highlight)
                    Text(item.title).font(BB.display(30)).lineLimit(2).minimumScaleFactor(0.8).multilineTextAlignment(.center)
                }.frame(maxWidth: .infinity)
                Button { step(1, choices) } label: { Image(systemName: "chevron.right").frame(width: 44, height: 44) }
                    .accessibilityLabel("Next script").keyboardShortcut(.rightArrow, modifiers: [])
            }.buttonStyle(.plain).disabled(choices.count < 2)
            GeometryReader { proxy in
                HStack(alignment: .center, spacing: 0) {
                    ForEach(choices, id: \.self) { index in
                        Capsule().fill(index == pending ? BB.highlight : BB.playerText.opacity(0.50))
                            .frame(width: index == pending ? 4 : 2, height: index == pending ? 28 : 12)
                            .frame(maxWidth: .infinity)
                    }
                }.frame(height: 44).contentShape(Rectangle())
                    .gesture(DragGesture(minimumDistance: 0).onChanged { event in
                        let fraction = event.location.x / max(1, proxy.size.width)
                        let i = min(choices.count - 1, max(0, Int(fraction * CGFloat(choices.count))))
                        pending = choices[i]
                    })
            }.frame(height: 44)
            .accessibilityElement().accessibilityLabel("Script dial")
            .accessibilityValue("\(item.title), \(offset + 1) of \(choices.count)")
            .accessibilityAdjustableAction { step($0 == .increment ? 1 : -1, choices) }
        }
        .animation(motion ? .easeOut(duration: 0.14) : nil, value: pending)
    }

    private func step(_ by: Int, _ choices: [Int]) {
        guard !choices.isEmpty else { return }
        let offset = choices.firstIndex(of: pending) ?? 0
        pending = choices[(offset + by + choices.count) % choices.count]
    }

    private func row(_ index: Int) -> some View {
        let script = StudioScript.examples[index]
        let chosen = pending == index
        return Button {
            pending = index
            typing = false
        } label: {
            HStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 6) {
                    Text(script.title).font(BB.body(16, weight: .semibold))
                    Text(script.group + "  ·  " + script.tone.capitalized + (lab.hasDraft(index) ? "  ·  Edited" : ""))
                        .foregroundStyle(BB.action).font(BB.body(13))
                    Text(lab.scriptPreview(index))
                        .font(BB.body(14)).foregroundStyle(BB.muted).lineLimit(chosen ? 4 : 1)
                }.frame(maxWidth: .infinity, alignment: .leading)
                Image(systemName: chosen ? "checkmark.circle.fill" : "circle")
                    .foregroundStyle(chosen ? BB.action : BB.muted)
            }.padding(14).background(chosen ? BB.panel : BB.surface, in: RoundedRectangle(cornerRadius: 15))
            .contentShape(Rectangle())
        }.buttonStyle(.plain).accessibilityAddTraits(chosen ? .isSelected : [])
            .accessibilityIdentifier("scripts.row.\(index)")
    }
}

struct SearchInput: View {
    let label: String
    @Binding var query: String
    var body: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass").foregroundStyle(BB.muted)
            TextField(label, text: $query).textFieldStyle(.plain)
                .autocorrectionDisabled()
                #if os(iOS)
                .textInputAutocapitalization(.never)
                #endif
            if !query.isEmpty {
                Button { query = "" } label: { Image(systemName: "xmark.circle.fill").frame(width: 36, height: 44) }
                    .accessibilityLabel("Clear search").buttonStyle(.plain)
            }
        }.padding(.horizontal, 12).frame(minHeight: 45)
        .background(BB.surface, in: RoundedRectangle(cornerRadius: 13))
    }
}
