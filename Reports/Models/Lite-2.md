![Caramel-2 Mini 2](../../Brand/Covers/Caramel-2-Mini-2-MLX.svg)

# Caramel-2 Mini 2

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**Experimental** · Package ID `Lite-2`

Local folder `Models/Lite/Lite-2` · 575.713 MB · 575,712,916 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Measurements

| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot | 4 | 141.30 | 1.28 | 0.019 | 4 | 0.353 | 0.980 |
| evaluation | 16 | 130.09 | 1.28 | 0.043 | 16 | 0.584 | 1.098 |

The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).

**Experimental.** At least one test reached a time or generation limit. Check for missing words, repetition or unintelligible output before using this model.

## Format and source

MLX affine post-training compression and projection fusion.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | 2 | 169 |

The vocoder recipe is `f32`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Lite-2.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `86829ef477361c6dd2edc00b4c2e2877dddc21ccffb265e8a30ae29f449ad053`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
