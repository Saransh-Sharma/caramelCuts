![Caramel-2 Nano 3E](../../Brand/Covers/Caramel-2-Nano-3E-MLX.svg)

# Caramel-2 Nano 3E

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**Experimental** · Package ID `Nano-3E`

Local folder `Models/Nano/Nano-3E` · 498.272 MB · 498,271,600 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Measurements

| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot | 4 | 65.22 | 1.35 | 0.231 | 2 | 0.558 | 0.916 |
| evaluation | 16 | 77.31 | 1.42 | 0.280 | 10 | 0.397 | 0.771 |

The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).

**Experimental.** At least one test reached a time or generation limit. Check for missing words, repetition or unintelligible output before using this model.

## Format and source

MLX affine post-training compression and projection fusion.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | 2 | 1 |
 | 3 | 168 |
 | 8 | 11 |

The vocoder recipe is `v8`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Nano-3E.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `6e6f1e4edaf8c1e26add3d65c79fb4af3100bba0ee16c0265071c0335808ef33`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
