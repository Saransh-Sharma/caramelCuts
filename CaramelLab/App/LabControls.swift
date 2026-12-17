import SwiftUI

private struct LabMotionKey: EnvironmentKey {
    static let defaultValue = false
}

extension EnvironmentValues {
    var labMotion: Bool {
        get { self[LabMotionKey.self] }
        set { self[LabMotionKey.self] = newValue }
    }
}

/// A single policy for navigation and player decoration. Timing jobs never animate.
struct MotionPolicy: ViewModifier {
    let measuring: Bool
    @Environment(\.accessibilityReduceMotion) private var reduce
    @Environment(\.scenePhase) private var phase
    @State private var lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
    @State private var thermal = ProcessInfo.processInfo.thermalState

    func body(content: Content) -> some View {
        content
            .environment(\.labMotion, !measuring && !reduce && phase == .active && !lowPower && thermal.rawValue < 2)
            .onReceive(NotificationCenter.default.publisher(for: ProcessInfo.thermalStateDidChangeNotification)) { _ in
                thermal = ProcessInfo.processInfo.thermalState
            }
            .onReceive(NotificationCenter.default.publisher(for: .NSProcessInfoPowerStateDidChange)) { _ in
                lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
            }
    }
}

struct Panel<Content: View>: View {
    var dark = false
    var padding: CGFloat = 20
    var spacing: CGFloat = 16
    @ViewBuilder var content: () -> Content
    @Environment(\.colorSchemeContrast) private var contrast

    var body: some View {
        VStack(alignment: .leading, spacing: spacing) { content() }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(padding)
            .foregroundStyle(dark ? BB.playerText : BB.ink)
            .background(dark ? BB.player : BB.surface, in: RoundedRectangle(cornerRadius: 22, style: .continuous))
            .overlay {
                if contrast == .increased {
                    RoundedRectangle(cornerRadius: 22).stroke(dark ? BB.highlight : BB.ink, lineWidth: 1.5)
                }
            }
    }
}

struct MainButton: ButtonStyle {
    var secondary = false
    var stop = false
    @Environment(\.isEnabled) private var enabled
    @Environment(\.labMotion) private var motion
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(BB.body(16, weight: .semibold)).multilineTextAlignment(.center)
            .padding(.horizontal, 14).padding(.vertical, 6)
            .frame(maxWidth: .infinity, minHeight: 49)
            .foregroundStyle(stop ? BB.danger : secondary ? BB.action : BB.onAction)
            .background(secondary || stop ? BB.surface : BB.action, in: Capsule())
            .overlay {
                if secondary || stop { Capsule().strokeBorder(stop ? BB.danger : BB.action, lineWidth: 1.4) }
            }
            .contentShape(Capsule())
            .opacity(!enabled ? 0.52 : configuration.isPressed ? 0.81 : 1)
            .scaleEffect(motion && configuration.isPressed ? 0.975 : 1)
            .animation(motion ? .easeOut(duration: 0.12) : nil, value: configuration.isPressed)
    }
}

struct NumberTile: View {
    let title: String
    let value: String
    @Environment(\.labMotion) private var motion
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(BB.body(12)).foregroundStyle(BB.muted).fixedSize(horizontal: false, vertical: true)
            Text(value).font(BB.mono(16)).monospacedDigit().lineLimit(2).minimumScaleFactor(0.8)
                .contentTransition(motion ? .numericText() : .identity)
                .animation(motion ? .easeOut(duration: 0.16) : nil, value: value)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .accessibilityElement(children: .combine)
    }
}

struct Kicker: View {
    let title: String
    var color: Color = BB.action
    init(_ title: String, color: Color = BB.action) { self.title = title; self.color = color }
    var body: some View {
        Text(title.uppercased()).font(BB.mono(12)).tracking(0.72).foregroundStyle(color)
    }
}

struct LabRule: View {
    var body: some View {
        Rectangle().fill(BB.line).frame(height: 1).accessibilityHidden(true)
    }
}

struct SheetTop: View {
    let title: String
    var close = "Done"
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        HStack {
            Text(title).font(BB.display(34)).accessibilityAddTraits(.isHeader)
            Spacer()
            Button(close) { dismiss() }.buttonStyle(.plain)
                .font(BB.body(15, weight: .semibold)).foregroundStyle(BB.action)
                .frame(minHeight: 44).keyboardShortcut(.cancelAction)
        }
    }
}

struct FlexibleRow<Content: View>: View {
    var spacing: CGFloat = 12
    @ViewBuilder var content: () -> Content
    @Environment(\.dynamicTypeSize) private var size
    var body: some View {
        let row = size.isAccessibilitySize
            ? AnyLayout(VStackLayout(alignment: .leading, spacing: spacing))
            : AnyLayout(HStackLayout(alignment: .center, spacing: spacing))
        row { content() }
    }
}

extension Model {
    var tierNotice: String? {
        if fragile { return "Experimental. Some pilot takes lost words or did not stop at the expected ending." }
        if experimental { return "Experimental precision mix. Check the words and listen for changes in the voice." }
        if !recognized { return "Unrecognized manifest. Measurements for other versions do not apply." }
        return nil
    }
}

struct ExperimentalNotice: View {
    let text: String
    var body: some View {
        Label(text, systemImage: "exclamationmark.triangle")
            .font(BB.body(13, weight: .medium)).foregroundStyle(BB.warning)
            .fixedSize(horizontal: false, vertical: true)
    }
}
