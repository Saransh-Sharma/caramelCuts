![Caramel-2 Mini Adaptive](../../Brand/Covers/Caramel-2-Mini-Adaptive-MLX.svg)

# Caramel-2 Mini Adaptive

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**iPhone sample** · Package ID `Lite-Adaptive`

Local folder `Models/Lite/Lite-Adaptive` · 749.575 MB · 749,574,949 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Measurements

| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot | 4 | 0.00 | 3.72 | 0.656 | 0 | 0.379 | 0.764 |
| evaluation | 16 | 2.78 | 3.59 | 0.790 | 0 | 0.421 | 0.821 |

The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).

[Play the Coffee example](../../Brand/Samples/Mini-Adaptive.wav) · iPhone 15 Plus, buffered, build 3. This recording does not measure streaming latency.

## Format and source

MLX affine post-training compression and projection fusion with activation-aware mixed precision and folded RMSNorm scales.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | 2 | 1 |
 | 3 | 4 |
 | 4 | 43 |
 | 5 | 99 |
 | 6 | 33 |

The vocoder recipe is `f16`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Lite-Adaptive.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `e706fa29890dc3c8fc9bfbc793fd73975b7ad5421cc409063af749da2fd91731`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
