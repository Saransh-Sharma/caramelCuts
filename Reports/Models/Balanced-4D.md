![Caramel-2 Core 4D](../../Brand/Covers/Caramel-2-Core-4D-MLX.svg)

# Caramel-2 Core 4D

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**iPhone sample** · Package ID `Balanced-4D`

Local folder `Models/Balanced/Balanced-4D` · 948.339 MB · 948,338,575 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Measurements

| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot | 4 | 0.00 | 3.80 | 0.780 | 0 | 0.364 | 0.738 |
| evaluation | 16 | 1.39 | 3.71 | 0.824 | 0 | 0.499 | 0.970 |

The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).

[Play the Coffee example](../../Brand/Samples/Core-4D.wav) · iPhone 15 Plus, buffered, build 3. This recording does not measure streaming latency.

## Format and source

MLX affine post-training compression and projection fusion.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | 4 | 121 |
 | 8 | 48 |

The vocoder recipe is `f32`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Balanced-4D.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `8200209a7aabe174394af18066a12885516ecb62e1b2ef0634cfe26ba7c82f91`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
