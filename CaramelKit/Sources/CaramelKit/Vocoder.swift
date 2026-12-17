// Adapted from Cloudy's Caramel-2, Apache 2.0. See LICENSE and NOTICE.
import Foundation
import MLX

/// Causal convolutions retain only their left context. The transposed-convolution
/// kernels have length 2 × stride, so each requires exactly one overlap tail.
final class Vocoder {
    typealias History = [MLXArray]

    /// Slot 0 of the graph holds the input latents and then the waveform.
    /// Every remaining slot is one fixed-size tail, read and replaced once.
    private static func slot(_ shape: [Int], in history: inout History) -> Int {
        history.append(MLXArray.zeros(shape, dtype: .float32))
        return history.count
    }

    private struct Snake {
        let alpha, inverse: MLXArray
        func callAsFunction(_ x: MLXArray) -> MLXArray {
            let s = sin(alpha * x)
            return x + inverse * (s * s)
        }
    }

    private struct Causal {
        let slot: Int
        let weight, bias: MLXArray
        let groups, dilation: Int

        init(_ tensors: [String: MLXArray], _ history: inout History, _ weight: String, _ bias: String,
             channels: Int, groups: Int, dilation: Int = 1) throws {
            slot = Vocoder.slot([1, 6 * dilation, channels], in: &history)
            self.groups = groups
            self.dilation = dilation
            self.weight = try tensors.require(weight, [groups, 7, channels / groups]).asType(.float32)
            self.bias = try tensors.require(bias, [groups]).asType(.float32)
        }

        func callAsFunction(_ input: MLXArray, _ history: inout History) -> MLXArray {
            let padding = 6 * dilation
            let x = concatenated([history[slot], input], axis: 1)
            history[slot] = x[0..., (-padding)..., 0...].contiguous()
            return conv1d(x, weight, dilation: dilation, groups: groups) + bias
        }
    }

    private struct Residual {
        let a0, a2: Snake
        let bias: MLXArray
        let convolution: Causal
        let projection: Matrix
    }
    private struct Block {
        let slot, stride: Int
        let scale, shift, bias: MLXArray
        let a: Snake
        let upsample: Matrix
        let residuals: [Residual]
    }

    private let input, output: Causal
    private let project: Matrix
    private let bias: MLXArray
    private let outputA: Snake
    private let blocks: [Block]
    private let initial: History
    // Fusion can change FP32 rounding. Keep the compiled path opt-in for A/B tests.
    private let compileVocoder = ProcessInfo.processInfo.environment["CARAMEL_COMPILE_VOCODER"] == "1"

    init(_ cfg: Configuration, directory: URL, manifest: Manifest?) throws {
        let q = manifest?.vocoder_quantization ?? [:]
        var data = try loadArrays(url: directory.appendingPathComponent("vocoder.safetensors"))
        var tails = History()
        var constants = [MLXArray]()

        func tensor(_ k: String, _ shape: [Int]) throws -> MLXArray {
            try data.require(k, shape).asType(.float32)
        }
        func snake(_ key: String, _ width: Int) throws -> Snake {
            let alpha = try tensor(key, [1, 1, width])
            let inverse = 1 / (alpha + 1e-9)
            constants.append(inverse)
            return Snake(alpha: alpha, inverse: inverse)
        }
        func matrix(_ key: String, _ out: Int, _ kernel: Int, _ input: Int) throws -> Matrix {
            if let spec = q[key] {
                guard spec.shape == [out, kernel, input] else { throw CaramelError("Invalid vocoder layout for \(key).") }
            } else {
                let raw = try tensor(key, [out, kernel, input])
                data[key] = raw.transposed(1, 0, 2).reshaped(-1, input)
            }
            let value = try Matrix(data, key: key, shape: [out * kernel, input], spec: q[key], vocoder: true)
            eval([value.weights, value.scales, value.offsets].compactMap { $0 })
            return value
        }
        input = try Causal(data, &tails, "in0.w", "in0.b", channels: 64, groups: 64)
        project = try matrix("in1.w", 2048, 1, 64)
        bias = try tensor("in1.b", [2048])
        var layers = [Block]()
        for (i, stride) in cfg.vocoder_rates.enumerated() {
            let prefix = "b\(i)."
            let width = 1024 >> i
            var residuals = [Residual]()
            for (j, dilation) in [1, 3, 9].enumerated() {
                let p = prefix + "r\(j)."
                let r = try Residual(a0: snake(p + "a0", width),
                                     a2: snake(p + "a2", width),
                                     bias: tensor(p + "b3", [width]),
                                     convolution: Causal(data, &tails, p + "w1", p + "b1",
                                                         channels: width, groups: width, dilation: dilation),
                                     projection: matrix(p + "w3", width, 1, width))
                residuals.append(r)
            }
            let block = try Block(slot: Self.slot([1, 1, stride, width], in: &tails), stride: stride,
                                  scale: tensor(prefix + "sr_scale", [1, 1, width * 2]),
                                  shift: tensor(prefix + "sr_bias", [1, 1, width * 2]),
                                  bias: tensor(prefix + "up_b", [width]),
                                  a: snake(prefix + "up_a", width * 2),
                                  upsample: matrix(prefix + "up_w", width, stride * 2, width * 2),
                                  residuals: residuals)
            layers.append(block)
        }
        blocks = layers
        outputA = try snake("out.a", 32)
        output = try Causal(data, &tails, "out.w", "out.b", channels: 32, groups: 1)
        initial = tails
        eval(Array(data.values) + constants + tails)
    }

    private lazy var compiled: ([MLXArray]) -> [MLXArray] = compile(inputs: []) { [unowned self] args in
        self.synthesize(args)
    }

    private func synthesize(_ args: [MLXArray]) -> [MLXArray] {
        var history = args
        var x = project(input(args[0].asType(.float32), &history)) + bias
        for block in blocks {
            x = block.a(x * block.scale + block.shift)
            let n = x.dim(1), r = block.stride
            let y = block.upsample(x).reshaped(1, n, 2 * r, -1)
            let leading = y[0..., 0..., ..<r, 0...]
            let prior = history[block.slot]
            history[block.slot] = y[0..., (n-1)..., r..., 0...].contiguous()
            let trailing = concatenated([prior, y[0..., ..<(n-1), r..., 0...]], axis: 1)
            x = (leading + trailing).reshaped(1, n * r, -1) + block.bias
            for ru in block.residuals {
                let h = ru.convolution(ru.a0(x), &history)
                x = x + (ru.projection(ru.a2(h)) + ru.bias)
            }
        }
        let waveform = tanh(output(outputA(x), &history))
        history[0] = waveform
        return history
    }

    func decode(_ latents: MLXArray, history: inout History, timer: CaramelStageTimer? = nil) -> [Float] {
        timer?.begin()
        let args = [latents] + (history.isEmpty ? initial : history)
        let results = compileVocoder ? compiled(args) : synthesize(args)
        eval(results)
        history = Array(results.dropFirst())
        let samples = results[0].asArray(Float.self)
        timer?.endVocoder()
        return samples
    }
}
