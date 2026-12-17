// Adapted from Cloudy's Caramel-2, Apache 2.0. See LICENSE and NOTICE.
import Darwin
import MLX
import MLXNN

/// Caramel uses split-half RoPE with a separate linear extension factor per frequency.
struct RotaryTable {
    struct Position {
        let cosines, sines: MLXArray
        func rotate(_ x: MLXArray) -> MLXArray {
            let values = x.asType(.float32)
            let a = values[.ellipsis, ..<64], b = values[.ellipsis, 64...]
            let rotated = concatenated([-b, a], axis: -1)
            return (values * cosines + rotated * sines).asType(x.dtype)
        }
    }

    private let cosines, sines: MLXArray

    init(_ cfg: Configuration, reference: [String: MLXArray]) throws {
        let b = cfg.backbone
        let half = b.head_dim / 2
        let inverse = (0..<half).map { 1 / powf(b.rope_theta, Float($0) / Float(half)) }
        let factors = b.rope_short_factor.map { 1 / $0 }
        var cosTable = [Float](), sinTable = [Float]()
        cosTable.reserveCapacity(cfg.max_length * half)
        sinTable.reserveCapacity(cfg.max_length * half)
        let limit = 512
        for i in limit..<cfg.max_length {
            for j in 0..<half {
                let angle = Float(i) * factors[j] * inverse[j]
                cosTable.append(cosf(angle))
                sinTable.append(sinf(angle))
            }
        }
        let c = try concatenated([reference.require("cos", [limit, half]),
                                  MLXArray(cosTable, [cfg.max_length - limit, half])], axis: 0)
        let s = try concatenated([reference.require("sin", [limit, half]),
                                  MLXArray(sinTable, [cfg.max_length - limit, half])], axis: 0)
        cosines = concatenated([c, c], axis: -1)
        sines = concatenated([s, s], axis: -1)
        eval(cosines, sines)
    }

    func slice(_ length: Int, offset: Int = 0) -> Position {
        let range = offset..<(offset + length)
        return Position(cosines: cosines[range], sines: sines[range])
    }

    func at(_ position: MLXArray) -> Position {
        Position(cosines: cosines[position].reshaped(1, 1, 1, -1),
                 sines: sines[position].reshaped(1, 1, 1, -1))
    }
}

struct Transformer {
    private struct Block {
        let qkv, out, gateUp, down: Matrix
        let inputNorm, postNorm: MLXArray
        let epsilon: Float

        init(_ data: AcousticWeights, _ prefix: String, hidden: Int, intermediate: Int, epsilon: Float) throws {
            self.epsilon = epsilon
            qkv = try data.matrix(prefix + ".self_attn.qkv_proj", 2560, hidden, bias: false)
            out = try data.matrix(prefix + ".self_attn.o_proj", hidden, 2048, bias: false)
            gateUp = try data.matrix(prefix + ".mlp.gate_up_proj", 2 * intermediate, hidden, bias: false)
            down = try data.matrix(prefix + ".mlp.down_proj", hidden, intermediate, bias: false)
            inputNorm = try data.tensor(prefix + ".input_layernorm.weight", [hidden])
            postNorm = try data.tensor(prefix + ".post_attention_layernorm.weight", [hidden])
        }

        func callAsFunction(_ input: MLXArray, rope: RotaryTable.Position?, mask: MLXFast.ScaledDotProductAttentionMaskMode,
                            past: (MLXArray, MLXArray)?, update: MLXArray?,
                            outputRows: Range<Int>? = nil) -> (MLXArray, MLXArray, MLXArray) {
            let batch = input.dim(0), length = input.dim(1)
            let h = MLXFast.rmsNorm(input, weight: inputNorm, eps: epsilon)
            // Keep Q and K as separate rotations. The joint rotation experiment
            // was slower in both modes on the development Mac.
            let projected = qkv(h).split(indices: [2048, 2304], axis: -1)
            var q = projected[0].reshaped(batch, length, 16, 128).transposed(0, 2, 1, 3)
            var k = projected[1].reshaped(batch, length, 2, 128).transposed(0, 2, 1, 3)
            var v = projected[2].reshaped(batch, length, 2, 128).transposed(0, 2, 1, 3)
            if let rope {
                q = rope.rotate(q)
                k = rope.rotate(k)
            }
            if let (pk, pv) = past {
                if let update {
                    // The scalar position broadcasts over both KV heads and all
                    // 128 channels. A unique cache buffer can be reused by MLX.
                    k = putAlong(pk, update, values: k, axis: 2)
                    v = putAlong(pv, update, values: v, axis: 2)
                } else {
                    k = concatenated([pk, k], axis: 2)
                    v = concatenated([pv, v], axis: 2)
                }
            }
            let attention = MLXFast.scaledDotProductAttention(
                queries: q, keys: k, values: v, scale: 1 / sqrtf(128), mask: mask)
            let mixed = attention.transposed(0, 2, 1, 3).reshaped(batch, length, 2048)
            let x: MLXArray
            if let rows = outputRows {
                x = input[0..., rows, 0...] + out(mixed[0..., rows, 0...])
            } else {
                x = input + out(mixed)
            }
            let (gate, up) = gateUp(MLXFast.rmsNorm(x, weight: postNorm, eps: epsilon)).split(axis: -1)
            return (x + down(silu(gate) * up), k, v)
        }
    }

    private let layers: [Block]
    private let norm: MLXArray
    private let epsilon: Float
    var count: Int { layers.count }

    init(_ weights: AcousticWeights, _ prefix: String, count: Int,
         hidden: Int, intermediate: Int, epsilon: Float) throws {
        self.epsilon = epsilon
        layers = try (0..<count).map {
            try Block(weights, "\(prefix).layers.\($0)", hidden: hidden, intermediate: intermediate, epsilon: epsilon)
        }
        norm = try weights.tensor(prefix + ".norm.weight", [hidden])
    }

    /// Local encoder and flow stacks are bidirectional and have no history.
    func local(_ input: MLXArray, rope: RotaryTable.Position, outputRows: Range<Int>? = nil) -> MLXArray {
        var x = input
        for (i, block) in layers.enumerated() {
            // Keep the full attention context. Only the last block's pointwise
            // projection and MLP may omit rows no later layer will consume.
            x = block(x, rope: rope, mask: .none, past: nil, update: nil,
                      outputRows: i == count - 1 ? outputRows : nil).0
        }
        return MLXFast.rmsNorm(x, weight: norm, eps: epsilon)
    }

    /// Extend both voice caches with the whole text before entering the one-patch loop.
    func prefill(_ input: MLXArray, rope: RotaryTable.Position?, keys: MLXArray, values: MLXArray,
                 padding: Int) -> (MLXArray, [MLXArray]) {
        var x = input
        var ks = [MLXArray](), vs = [MLXArray]()
        let widths: [IntOrPair] = [0, 0, [0, padding], 0]
        for (i, block) in layers.enumerated() {
            let (output, k, v) = block(x, rope: rope, mask: .causal, past: (keys[i], values[i]), update: nil)
            x = output
            ks.append(padded(k, widths: widths))
            vs.append(padded(v, widths: widths))
        }
        return (MLXFast.rmsNorm(x, weight: norm, eps: epsilon), ks + vs)
    }

    /// Fixed-size KV buffers keep the compiled graph reusable across patches.
    func step(_ input: MLXArray, rope: RotaryTable.Position?, mask: MLXArray,
              update: MLXArray, caches: [MLXArray], offset: Int) -> (MLXArray, [MLXArray]) {
        var x = input
        var ks = [MLXArray](), vs = [MLXArray]()
        for (i, block) in layers.enumerated() {
            let past = (caches[offset + i], caches[offset + count + i])
            let (output, k, v) = block(x, rope: rope, mask: .array(mask), past: past, update: update)
            x = output
            ks.append(k)
            vs.append(v)
        }
        return (MLXFast.rmsNorm(x, weight: norm, eps: epsilon), ks + vs)
    }
}
