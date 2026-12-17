![Caramel-2 Core Adaptive](../../Brand/Covers/Caramel-2-Core-Adaptive-MLX.svg)

# Caramel-2 Core Adaptive

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**Mac pilot** · Package ID `Balanced-Adaptive`

Local folder `Models/Balanced/Balanced-Adaptive` · 999.599 MB · 999,598,928 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Measurements

| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot | 4 | 2.17 | 3.75 | 0.834 | 0 | 0.423 | 0.795 |
| evaluation | 16 | 1.39 | 3.51 | 0.857 | 0 | 0.434 | 0.820 |

The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).

## Format and source

MLX affine post-training compression and projection fusion with activation-aware mixed precision and folded RMSNorm scales.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | 5 | 12 |
 | 6 | 103 |
 | 8 | 65 |

The vocoder recipe is `f16`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Balanced-Adaptive.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `13cd6800358e4f18ee2eed29868699249e1145ccc5e3fc3a9d1bc82480054f44`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
