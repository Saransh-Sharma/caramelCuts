![Caramel-2 Nano Adaptive](../../Brand/Covers/Caramel-2-Nano-Adaptive-MLX.svg)

# Caramel-2 Nano Adaptive

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**Experimental** · Package ID `Nano-Adaptive`

Local folder `Models/Nano/Nano-Adaptive` · 499.582 MB · 499,582,494 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Measurements

| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot | 4 | 45.65 | 2.10 | 0.332 | 2 | 0.359 | 2.531 |
| evaluation | 16 | 42.13 | 2.01 | 0.383 | 7 | 0.395 | 0.791 |

The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).

**Experimental.** At least one test reached a time or generation limit. Check for missing words, repetition or unintelligible output before using this model.

## Format and source

MLX affine post-training compression and projection fusion with activation-aware mixed precision and folded RMSNorm scales.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | 2 | 15 |
 | 3 | 99 |
 | 4 | 66 |

The vocoder recipe is `v8`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Nano-Adaptive.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `6aca8cc22869c5234a87e36dc3604aa17ac487d5da9d9d2d9da22b7aeb3f0c16`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
