![Caramel-2 Nano 3V](../../Brand/Covers/Caramel-2-Nano-3V-MLX.svg)

# Caramel-2 Nano 3V

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**Experimental** · Package ID `Nano-3V`

Local folder `Models/Nano/Nano-3V` · 497.151 MB · 497,151,344 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Measurements

| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot | 4 | 41.30 | 1.27 | 0.277 | 2 | 0.355 | 0.715 |
| evaluation | 16 | 106.48 | 1.40 | 0.339 | 8 | 0.426 | 0.809 |

The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).

**Experimental.** At least one test reached a time or generation limit. Check for missing words, repetition or unintelligible output before using this model.

## Format and source

MLX affine post-training compression and projection fusion.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | 3 | 169 |
 | 8 | 11 |

The vocoder recipe is `v4`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Nano-3V.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `e85575699f5d450bd6ef54b443b0c3ababee7dc8e33bdb017a0e568154c76513`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
