![Caramel-2 Studio 8](../../Brand/Covers/Caramel-2-Studio-8-MLX.svg)

# Caramel-2 Studio 8

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**Mac pilot** · Package ID `Studio-8`

Local folder `Models/Studio/Studio-8` · 1382.163 MB · 1,382,162,537 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Measurements

| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot | 4 | 0.00 | 3.45 | 0.814 | 0 | 0.453 | 0.867 |
| evaluation | 16 | 0.93 | 3.78 | 0.883 | 0 | 0.588 | 1.082 |

The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).

## Format and source

MLX affine post-training compression and projection fusion.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | 8 | 169 |

The vocoder recipe is `f32`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Studio-8.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `25054ce3c376eee57f0982ebc81b41fba2796f15b35087652914095e13e8be5f`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
