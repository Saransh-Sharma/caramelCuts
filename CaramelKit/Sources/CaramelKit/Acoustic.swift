// Adapted from Cloudy's Caramel-2, Apache 2.0. See LICENSE and NOTICE.
import Darwin
import Foundation
import MLX
import MLXNN

/// Immutable model parameters and compiled kernels shared by an engine's utterances.
final class Acoustic {
    private let base, residual, encoder, decoder: Transformer
    private let embedding, encInput, encToLM, lmToDiT, resToDiT, fusion, stopProj, stopHead: Matrix
    private let input, output, condition, time1, time2, delta1, delta2, fsqIn, fsqOut: Matrix
    private let special: MLXArray
    private let reference: [String: MLXArray]
    private let table: RotaryTable
    private let fsqScale: Float
    private let maxLength: Int
    private let zeroMu = MLXArray.zeros([1, 2, 1024], dtype: .bfloat16)
    // Smaller last-layer GEMMs can select a different Metal accumulation
    // kernel. Only enable those shapes in explicit parity/speed experiments.
    private let trimReadout = ProcessInfo.processInfo.environment["CARAMEL_LOCAL_READOUT"] == "1"
    private var schedules: [Int: [Step]] = [:]

    init(_ cfg: Configuration, directory: URL, manifest: Manifest?) throws {
        let w = try AcousticWeights(directory: directory, manifest: manifest)
        guard let tablesURL = Bundle.module.url(forResource: "CaramelTables", withExtension: "safetensors") else {
            throw CaramelError("The CaramelKit reference tables are missing from the app bundle.")
        }
        reference = try loadArrays(url: tablesURL)
        table = try RotaryTable(cfg, reference: reference)
        let b = cfg.backbone
        maxLength = cfg.max_length
        fsqScale = Float(cfg.fsq_scale)
        base = try Transformer(w, "base_lm", count: b.num_layers, hidden: b.hidden_size,
                               intermediate: b.intermediate_size, epsilon: b.rms_eps)
        residual = try Transformer(w, "residual_lm", count: b.residual_layers, hidden: b.hidden_size,
                                   intermediate: b.intermediate_size, epsilon: b.rms_eps)
        encoder = try Transformer(w, "feat_encoder.encoder", count: cfg.encoder.num_layers,
                                  hidden: cfg.encoder.hidden_size, intermediate: cfg.encoder.intermediate_size, epsilon: b.rms_eps)
        decoder = try Transformer(w, "estimator.decoder", count: cfg.flow.num_layers,
                                  hidden: cfg.flow.hidden_size, intermediate: cfg.flow.intermediate_size, epsilon: b.rms_eps)
        embedding = try w.matrix("base_lm.embed_tokens", b.vocab_size, b.hidden_size, bias: false)
        special = try w.tensor("feat_encoder.special_token", [1, 1, 1, 1024]).reshaped(1, 1, 1024)
        encInput = try w.matrix("feat_encoder.in_proj", 1024, 64)
        encToLM = try w.matrix("enc_to_lm_proj", 2048, 1024)
        lmToDiT = try w.matrix("lm_to_dit_proj", 1024, 2048)
        resToDiT = try w.matrix("res_to_dit_proj", 1024, 2048)
        fusion = try w.matrix("fusion_concat_proj", 2048, 4096)
        stopProj = try w.matrix("stop_proj", 2048, 2048)
        stopHead = try w.matrix("stop_head", 2, 2048, bias: false)
        input = try w.matrix("estimator.in_proj", 1024, 64)
        output = try w.matrix("estimator.out_proj", 64, 1024)
        condition = try w.matrix("estimator.cond_proj", 1024, 64)
        time1 = try w.matrix("estimator.time_mlp.linear_1", 1024, 1024)
        time2 = try w.matrix("estimator.time_mlp.linear_2", 1024, 1024)
        delta1 = try w.matrix("estimator.delta_time_mlp.linear_1", 1024, 1024)
        delta2 = try w.matrix("estimator.delta_time_mlp.linear_2", 1024, 1024)
        fsqIn = try w.matrix("fsq_layer.in_proj", 512, 2048)
        fsqOut = try w.matrix("fsq_layer.out_proj", 2048, 512)
    }

    struct Step {
        let time, guidance, dt: MLXArray
    }

    private func sinusoid(_ value: Float) -> MLXArray {
        let exponent = Float(-log(10_000.0) / 511)
        let angles = (0..<512).map { (1_000 * value) * expf(Float($0) * exponent) }
        return MLXArray(angles.map(sinf) + angles.map(cosf), [1, 1024]).asType(.bfloat16)
    }

    private func schedule(_ n: Int) -> [Step] {
        if let cached = schedules[n] { return cached }
        let times: [Float] = reference["t" + String(n)]?.asArray(Float.self) ?? (0...n).map { i in
            let t = Float(1.0 - Double(i) / Double(n))
            return t + (cosf(Float(Double.pi / 2) * t) - 1 + t)
        }
        let skip = max(1, Int(Double(n + 1) * 0.04))
        func embedding(_ i: Int) -> MLXArray {
            if let values = reference["emb" + String(n)] { return values[i..<(i+1)] }
            return sinusoid(times[i])
        }
        let delta = delta2(silu(delta1(embedding(n))))
        var steps = [Step]()
        for i in skip..<n {
            let phase = Double(i - skip) / Double(max(1, n - skip - 1))
            let guidance = Float(1.25 + 0.55 * (1 - cos(Double.pi * phase)) / 2)
            let t = time2(silu(time1(embedding(i)))) + delta
            let bothTimes = broadcast(t.reshaped(1, 1, 1024), to: [2, 1, 1024])
            steps.append(Step(time: bothTimes, guidance: MLXArray(guidance),
                              dt: MLXArray(times[i] - times[i+1]).asType(.bfloat16)))
        }
        eval(steps.flatMap { [$0.time, $0.guidance, $0.dt] })
        schedules[n] = steps
        return steps
    }

    private lazy var flowStep: ([MLXArray]) -> [MLXArray] = compile(inputs: []) { [unowned self] args in
        let x = args[0], mu = args[1], t = args[2], cond = args[3], guidance = args[4], dt = args[5]
        let xp = self.input(x)
        let seq = concatenated([mu, t, cond, broadcast(xp, to: [2, 4, 1024])], axis: 1)
        let hidden = self.decoder.local(seq, rope: self.table.slice(seq.dim(1)),
                                        outputRows: self.trimReadout ? 7..<11 : nil)
        let velocity = self.output(self.trimReadout ? hidden : hidden[0..., 7..., 0...])
        let pos = velocity[..<1], neg = velocity[1...]
        let pf = pos.asType(.float32).reshaped(1, -1)
        let nf = neg.asType(.float32).reshaped(1, -1)
        let scale = (pf * nf).sum(axis: 1, keepDims: true) / ((nf * nf).sum(axis: 1, keepDims: true) + 1e-8)
        let base = neg * scale.reshaped(1, 1, 1).asType(pos.dtype)
        let guided = base + (guidance * (pos - base).asType(.float32)).asType(pos.dtype)
        return [x - dt * guided]
    }

    private lazy var arStep: ([MLXArray]) -> [MLXArray] = compile(inputs: []) { [unowned self] args in
        let patch = args[0], pos = args[1]
        let features = self.encInput(patch.expandedDimensions(axis: 1))
        let tokens = concatenated([self.special.expandedDimensions(axis: 1), features], axis: 2).reshaped(1, 5, -1)
        let encoded = self.encoder.local(tokens, rope: self.table.slice(tokens.dim(1)),
                                         outputRows: self.trimReadout ? 0..<1 : nil)
        let emb = self.encToLM(encoded[0..., 0, 0...].reshaped(1, 1, -1))
        let idx = MLXArray.arange(args[2].dim(2))
        let mask = which(idx .<= pos, MLXArray(Float(0)).asType(.bfloat16),
                         MLXArray(Float(-1e9)).asType(.bfloat16)).reshaped(1, 1, 1, -1)
        let update = pos.reshaped(1, 1, 1, 1)
        let (lm, bk) = self.base.step(emb, rope: self.table.at(pos), mask: mask, update: update,
                                      caches: args, offset: 2)
        let h = tanh(self.fsqIn(lm))
        let q = self.fsqOut((h * self.fsqScale).round() / self.fsqScale)
        // The stop head consumes the *incoming* hidden state of a patch.
        // Evaluate the next decision here, while that state is already live.
        let next = q[0..., 0, 0...]
        let stop = self.stopHead(silu(self.stopProj(next))).argMax(axis: -1)
        let r = self.fusion(concatenated([q, emb], axis: -1))
        let (res, rk) = self.residual.step(r, rope: nil, mask: mask, update: update,
                                          caches: args, offset: 2 + 2 * self.base.count)
        return [stop, next, res[0..., 0, 0...]] + bk + rk
    }

    struct Utterance {
        let noise: MLXArray
        let schedule: [Step]
        var lm, residual, condition: MLXArray
        var caches: [MLXArray]
        let prefixLength, cap: Int
        var index = 0
        var stopped = false
        var stopAfterNextPatch = false
        var done: Bool { stopped || index >= cap }
    }

    func begin(ids: [Int32], voice: Voice, seed: Int, steps: Int, noiseURL: URL?,
               timer: CaramelStageTimer? = nil) throws -> Utterance {
        timer?.begin()
        let prefixLength = voice.prefixLength + ids.count
        guard prefixLength + 1 < maxLength else { throw CaramelError("The prompt exceeds Caramel's context window.") }
        var cap = min(4096, 6 * (ids.count - 1) + 10)
        var length = 512
        while length < prefixLength + cap + 4 && length < maxLength { length *= 2 }
        cap = min(cap, length - prefixLength - 1)
        let text = embedding.lookup(ids)
        let rope = table.slice(ids.count, offset: voice.prefixLength)
        let (enc, bk) = base.prefill(text, rope: rope, keys: voice.baseKeys, values: voice.baseValues,
                                     padding: length - prefixLength)
        let resIn = fusion(concatenated([enc, MLXArray.zeros(like: enc)], axis: -1))
        let (res, rk) = residual.prefill(resIn, rope: nil, keys: voice.residualKeys, values: voice.residualValues,
                                         padding: length - prefixLength)
        let noise: MLXArray
        if let noiseURL {
            let file = try loadArrays(url: noiseURL)
            noise = try file.require("noise", [cap, 1, 4, 64]).asType(.bfloat16)
        } else {
            let key = MLXRandom.split(key: MLXRandom.key(UInt64(truncatingIfNeeded: seed))).1
            noise = MLXRandom.normal([cap, 1, 4, 64], dtype: .bfloat16, key: key)
        }
        let session = Utterance(noise: noise, schedule: schedule(steps), lm: enc[0..., -1, 0...],
                                residual: res[0..., -1, 0...], condition: MLXArray.zeros([1, 4, 64], dtype: .bfloat16),
                                caches: bk + rk, prefixLength: prefixLength, cap: cap)
        eval([session.lm, session.residual, session.condition, noise] + session.caches)
        timer?.endPrefill()
        return session
    }

    func advance(_ request: inout Utterance, timer: CaramelStageTimer? = nil) -> MLXArray {
        timer?.begin()
        let mu = concatenated([lmToDiT(request.lm), resToDiT(request.residual)], axis: -1).reshaped(1, 2, -1)
        let bothMu = concatenated([mu, zeroMu], axis: 0)
        let cp = condition(request.condition)
        let bothCond = broadcast(cp, to: [2, 4, 1024])
        var pred = request.noise[request.index]
        for step in request.schedule {
            pred = flowStep([pred, bothMu, step.time, bothCond, step.guidance, step.dt])[0]
        }
        let final = request.stopAfterNextPatch || request.index + 1 == request.cap
        if final || timer != nil {
            eval(pred)
            timer?.endFlow(evaluations: request.schedule.count)
        }
        if final {
            // The terminal patch is audible, but its encoder and both LM updates
            // would only affect a nonexistent following patch. Keep cap semantics.
            request.stopped = request.stopAfterNextPatch
            request.index += 1
            request.caches.removeAll()
            return pred
        }
        let pos = MLXArray(Int32(request.prefixLength + request.index))
        let result = arStep([pred, pos] + request.caches)
        // Drop the old handles before evaluation so MLX can donate their buffers
        // to the indexed writes. The pending graph owns the inputs it needs.
        request.caches = Array(result.dropFirst(3))
        eval([pred] + result)
        request.lm = result[1]
        request.residual = result[2]
        request.condition = pred
        request.index += 1
        request.stopAfterNextPatch = request.index > 2 && result[0].item(Int.self) == 1
        timer?.endAutoregressive()
        return pred
    }
}
