# Caramel-2 by Cloudy

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**Reference** · Package ID `Original`

Local folder `Models/Original` · 2390.184 MB · 2,390,184,090 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Measurements

| Mac panel | Attempts | WER % | UTMOS | Voice cosine | Stops at limit | Live RTF | Narration RTF |
|---|---:|---:|---:|---:|---:|---:|---:|
| pilot | 4 | 2.17 | 3.61 | 1.000 | 0 | 0.642 | 1.138 |
| evaluation | 16 | 0.46 | 3.69 | 1.000 | 0 | 0.615 | 1.161 |

The pilot covers only two prompts with one seed across both voices. UTMOS is a prediction. Mac timings do not establish mobile suitability. See [the full comparison](../index.html) and [eligibility checks](../Rankings.md).

## Format and source

Unmodified upstream weights.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | Uncompressed | All |

The vocoder recipe is `f32`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Original.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `349924e4315d6112227bc76f8154648f1e7db47c43f9915b9bc93f77b1d15249`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
