// The regression runner copies this file into two throwaway app targets. It
// never ships in CaramelLab. Keep the window active until each sequence ends.
#if os(macOS)
import AppKit
import Foundation

@MainActor enum VisibleStudioProbe {
    static var started = false

    static func start(_ lab: Studio) {
        guard !started else { return }
        started = true
        Task {
            let env = ProcessInfo.processInfo.environment
            guard env["CARAMEL_JOB"] == nil, env["CARAMEL_UI_MUTE"] == "1",
                  let path = env["PROBE_MODEL"], env["CARAMEL_LAB_HOME"] != nil else { exit(2) }
            do {
                let model = try Model.inspect(URL(fileURLWithPath: path, isDirectory: true), verify: false)
                lab.models = [model]
                lab.selected = model.id
                lab.tab = .play
                lab.seed = 697
                lab.playback = .adaptive
                lab.schedule = .reference
                NSApp.activate()
                try await Task.sleep(for: .seconds(2))
                try await run(lab)
                if Bundle.main.object(forInfoDictionaryKey: "CFBundleVersion") as? String == "6" {
                    try await cancelLoadedTake(lab)
                }
                try Data("complete\n".utf8).write(to: Library.home.appending(path: "finished"), options: .atomic)
            } catch {
                try? Data(error.localizedDescription.utf8).write(to: Library.home.appending(path: "failed"))
            }
            NSApp.terminate(nil)
        }
    }

    // With a prepared engine the worker can start before the main actor
    // updates the editor. Test both an immediate Stop and a partial stream.
    static func cancelLoadedTake(_ lab: Studio) async throws {
        let files = try FileManager.default.contentsOfDirectory(atPath: Library.audio.path).sorted()
        guard let wav = lab.audioURL, let record = lab.lastReportURL, lab.preparedForSelection else {
            throw LabError("No previous take to protect.")
        }
        for delay in [0, 450] {
            try visible()
            lab.speak()
            if delay > 0 { try await Task.sleep(for: .milliseconds(delay)) }
            lab.stop()
            await lab.task?.value
            let after = try FileManager.default.contentsOfDirectory(atPath: Library.audio.path).sorted()
            guard !lab.running, lab.status == "Stopped", lab.message == nil, after == files,
                  lab.audioURL == wav, lab.lastReportURL == record else {
                throw LabError("Stopping a loaded take changed the recording library or left work running.")
            }
        }
    }

    static func visible() throws {
        guard NSApp.isActive, let window = NSApp.keyWindow, window.isVisible,
              window.attachedSheet == nil, window.occlusionState.contains(.visible) else {
            throw LabError("The Studio window must stay visible, unobstructed and in the foreground.")
        }
    }

    static func run(_ lab: Studio) async throws {
        for (title, count) in [("Coffee break", 20), ("Wrong car", 1)] {
            guard let index = StudioScript.examples.firstIndex(where: { $0.title == title }) else {
                throw LabError("Missing script: \(title)")
            }
            lab.chooseScript(index)
            try visible()
            if !lab.preparedForSelection {
                lab.prepareVoice()
                await lab.task?.value
            }
            guard lab.preparedForSelection, lab.message == nil else { throw LabError(lab.message ?? "Warm-up failed.") }
            try await Task.sleep(for: .milliseconds(500))
            for n in 1...count {
                try visible()
                let previous = lab.lastReportURL
                let start = labClock()
                lab.speak()
                await lab.task?.value
                let elapsed = millis(start)
                try visible()
                guard let sidecar = lab.lastReportURL, sidecar != previous, lab.status == "Ready", lab.message == nil else {
                    throw LabError(lab.message ?? "No fresh sidecar for \(title) attempt \(n).")
                }
                let prefix = (count > 1 ? "coffee-" : "wrong-car-") + String(format: "%02d", n)
                try FileManager.default.copyItem(at: sidecar, to: Library.home.appending(path: prefix + ".json"))
                try Data(String(elapsed).utf8).write(to: Library.home.appending(path: prefix + ".ms"))
                try await Task.sleep(for: .milliseconds(350))
            }
        }
    }
}
#endif
