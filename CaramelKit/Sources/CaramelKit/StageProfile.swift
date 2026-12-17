import Foundation

/// Diagnostic wall times for one request, summed across its segments.
/// Profiling waits for the GPU at the flow/AR boundary. Use unprofiled runs
/// for latency and throughput comparisons.
public struct CaramelStageProfile: Codable, Sendable {
    public fileprivate(set) var prefillMs = 0.0
    public fileprivate(set) var flowMs = 0.0
    public fileprivate(set) var autoregressiveMs = 0.0
    public fileprivate(set) var vocoderMs = 0.0
    public fileprivate(set) var segments = 0
    public fileprivate(set) var patches = 0
    public fileprivate(set) var flowEvaluations = 0
    public fileprivate(set) var chunks = 0
    public fileprivate(set) var autoregressiveUpdates = 0
}

/// Owned by a single serial generation task. Nothing is sampled on the audio
/// callback, and disabled profiling adds no clock reads or GPU fences.
final class CaramelStageTimer {
    private(set) var snapshot = CaramelStageProfile()
    private var start: UInt64 = 0

    func begin() {
        start = DispatchTime.now().uptimeNanoseconds
    }

    private func lap() -> Double {
        let now = DispatchTime.now().uptimeNanoseconds
        let elapsed = Double(now - start) / 1_000_000
        start = now
        return elapsed
    }

    func endPrefill() {
        snapshot.prefillMs += lap()
        snapshot.segments += 1
    }

    func endFlow(evaluations: Int) {
        snapshot.flowMs += lap()
        snapshot.patches += 1
        snapshot.flowEvaluations += evaluations
    }

    func endAutoregressive() {
        snapshot.autoregressiveMs += lap()
        snapshot.autoregressiveUpdates += 1
    }

    func endVocoder() {
        snapshot.vocoderMs += lap()
        snapshot.chunks += 1
    }
}
