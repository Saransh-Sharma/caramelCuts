![Caramel-2 Core 6C](../../Brand/Covers/Caramel-2-Core-6C-MLX.svg)

# Caramel-2 Core 6C

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**Mac pilot** · Package ID `Balanced-6C`

Local folder `Models/Balanced/Balanced-6C` · 988.352 MB · 988,351,664 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Measurements

| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot | 4 | 2.17 | 3.48 | 0.907 | 0 | 0.368 | 0.703 |
| evaluation | 16 | 0.93 | 3.54 | 0.827 | 0 | 0.427 | 0.818 |

The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).

## Format and source

MLX affine post-training compression and projection fusion.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | 6 | 169 |

The vocoder recipe is `f16`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Balanced-6C.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `1061fdd6713dfa14bb846bf0e206d553f9b27c9e776d52f3f682816050a24f81`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
