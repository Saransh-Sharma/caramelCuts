// Adapted from Cloudy's Caramel-2, Apache 2.0. See LICENSE and NOTICE.
import Foundation
import MLX

struct Configuration: Decodable {
    struct Backbone: Decodable {
        let vocab_size, hidden_size, intermediate_size, num_layers, num_heads, num_kv_heads, head_dim: Int
        let rope_theta, rms_eps: Float
        let rope_short_factor: [Float]
        let residual_layers: Int
        let residual_no_rope: Bool
    }
    struct Local: Decodable {
        let hidden_size, intermediate_size, num_layers, num_heads, head_dim: Int
    }
    let backbone: Backbone
    let encoder, flow: Local
    let sample_rate, patch_size, feat_dim, max_length, fsq_scale, fsq_dim: Int
    let vocoder_rates: [Int]

    init(directory: URL) throws {
        self = try JSONDecoder().decode(Self.self, from: Data(contentsOf: directory.appendingPathComponent("config.json")))
        let b = backbone
        guard sample_rate == 48000, patch_size == 4, feat_dim == 64, max_length == 8192,
              fsq_scale == 9, fsq_dim == 512, vocoder_rates == [8, 6, 5, 2, 2, 2],
              b.vocab_size == 73448, b.hidden_size == 2048, b.intermediate_size == 3072,
              b.num_layers == 14, b.residual_layers == 4, b.residual_no_rope, b.num_heads == 16,
              b.num_kv_heads == 2, b.head_dim == 128, b.rope_short_factor.count == 64,
              [encoder, flow].allSatisfy({ $0.hidden_size == 1024 && $0.intermediate_size == 4096 &&
                  $0.num_layers == 12 && $0.num_heads == 16 && $0.head_dim == 128 }) else {
            throw CaramelError("This package does not contain the supported Caramel-2 architecture.")
        }
    }
}

struct QuantSpec: Decodable {
    let bits, group_size: Int
    let shape: [Int]?
}

struct Manifest: Decodable {
    let format_version: Int
    let fused: Bool
    let quantization: [String: QuantSpec]
    let vocoder_quantization: [String: QuantSpec]?

    static func read(_ directory: URL) throws -> Self? {
        let url = directory.appendingPathComponent("manifest.json")
        guard FileManager.default.fileExists(atPath: url.path) else { return nil }
        let manifest = try JSONDecoder().decode(Self.self, from: Data(contentsOf: url))
        guard manifest.format_version == 1 else { throw CaramelError("Unsupported model format version.") }
        return manifest
    }
}

extension Dictionary where Key == String, Value == MLXArray {
    func require(_ key: String, _ expected: [Int]? = nil) throws -> MLXArray {
        guard let tensor = self[key] else { throw CaramelError("Missing tensor \(key).") }
        if let expected, tensor.shape != expected {
            throw CaramelError("Invalid shape for \(key). Expected \(expected), got \(tensor.shape).")
        }
        return tensor
    }
}

/// Use packed MLX affine matrices directly. The embedding dequantizes selected rows only.
struct Matrix {
    let weights: MLXArray
    let scales: MLXArray?
    let offsets: MLXArray?
    let spec: QuantSpec?
    let bias: MLXArray?

    init(_ data: [String: MLXArray], key: String, shape: [Int], spec: QuantSpec?,
         bias: Bool = false, vocoder: Bool = false) throws {
        let dtype: DType = vocoder ? .float32 : .bfloat16
        let wk = vocoder ? key : key + ".weight"
        self.spec = spec
        self.bias = bias ? try data.require(key + ".bias", [shape[0]]).asType(dtype) : nil
        if let spec {
            let (g, b) = (spec.group_size, spec.bits)
            guard [32, 64, 128].contains(g), [2, 3, 4, 5, 6, 8].contains(b), shape[1] % g == 0 else {
                throw CaramelError("Unsupported quantization on \(key).")
            }
            weights = try data.require(wk, [shape[0], shape[1] * b / 32])
            guard weights.dtype == .uint32 else { throw CaramelError("Expected packed UInt32 for \(wk).") }
            let aux = [shape[0], shape[1] / g]
            scales = try data.require(key + ".scales", aux).asType(dtype)
            offsets = try data.require(key + ".biases", aux).asType(dtype)
        } else {
            let w = try data.require(wk, shape)
            guard w.dtype == .bfloat16 || w.dtype == .float16 || w.dtype == .float32 else {
                throw CaramelError("Missing quantization metadata for \(wk).")
            }
            weights = w.asType(dtype)
            scales = nil
            offsets = nil
        }
    }

    func callAsFunction(_ x: MLXArray) -> MLXArray {
        if let spec, let scales {
            let y = quantizedMM(x, weights, scales: scales, biases: offsets,
                                groupSize: spec.group_size, bits: spec.bits)
            if let bias { return y + bias }
            return y
        }
        if let bias { return addMM(bias, x, weights.T) }
        return matmul(x, weights.T)
    }

    func lookup(_ ids: [Int32]) -> MLXArray {
        let index = MLXArray(ids)
        let rows: MLXArray
        if let spec, let scales {
            rows = dequantized(weights[index], scales: scales[index], biases: offsets?[index],
                               groupSize: spec.group_size, bits: spec.bits)
        } else {
            rows = weights[index]
        }
        return rows.expandedDimensions(axis: 0)
    }
}

struct AcousticWeights {
    private var tensors: [String: MLXArray]
    private let quantization: [String: QuantSpec]

    init(directory: URL, manifest: Manifest?) throws {
        tensors = try loadArrays(url: directory.appendingPathComponent("model.safetensors"))
        quantization = manifest?.quantization ?? [:]
        if manifest?.fused != true {
            // Materialize one fusion at a time to release its source allocations early.
            for key in Array(tensors.keys) where key.hasPrefix("feat_decoder.estimator.") {
                tensors[String(key.dropFirst("feat_decoder.".count))] = tensors.removeValue(forKey: key)
            }
            for key in Array(tensors.keys) {
                if key.hasSuffix(".self_attn.q_proj.weight") {
                    try fuse(String(key.dropLast("q_proj.weight".count)), ["q", "k", "v"], "qkv")
                } else if key.hasSuffix(".mlp.gate_proj.weight") {
                    try fuse(String(key.dropLast("gate_proj.weight".count)), ["gate", "up"], "gate_up")
                }
            }
        }
        eval(Array(tensors.values))
    }

    private mutating func fuse(_ prefix: String, _ input: [String], _ output: String) throws {
        let pieces = try input.map { name -> MLXArray in
            let key = prefix + name + "_proj.weight"
            guard let tensor = tensors.removeValue(forKey: key) else {
                throw CaramelError("Missing tensor \(key).")
            }
            return tensor.asType(.bfloat16)
        }
        let fused = concatenated(pieces, axis: 0)
        fused.eval()
        tensors[prefix + output + "_proj.weight"] = fused
    }

    func matrix(_ key: String, _ output: Int, _ input: Int, bias: Bool = true) throws -> Matrix {
        try Matrix(tensors, key: key, shape: [output, input], spec: quantization[key], bias: bias)
    }

    func tensor(_ key: String, _ shape: [Int]) throws -> MLXArray {
        try tensors.require(key, shape).asType(.bfloat16)
    }
}

struct Voice {
    let baseKeys, baseValues, residualKeys, residualValues: MLXArray
    var prefixLength: Int { baseKeys.dim(3) }
    init(_ data: [String: MLXArray], name: String) throws {
        let shape = try data.require(name + ".bk").shape
        guard shape.count == 5, (1...512).contains(shape[3]) else { throw CaramelError("Invalid voice data.") }
        func value(_ suffix: String, _ count: Int) throws -> MLXArray {
            try data.require(name + "." + suffix, [count, 1, 2, shape[3], 128]).asType(.bfloat16)
        }
        baseKeys = try value("bk", 14)
        baseValues = try value("bv", 14)
        residualKeys = try value("rk", 4)
        residualValues = try value("rv", 4)
        eval(baseKeys, baseValues, residualKeys, residualValues)
    }
}
