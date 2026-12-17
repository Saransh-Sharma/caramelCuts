![Caramel-2 Core 4D Plus](../../Brand/Covers/Caramel-2-Core-4DPlus-MLX.svg)

# Caramel-2 Core 4D Plus

[Caramel Cuts](README.md) · [Bits & Breath](../../README.md) · [The Listening Bench](../Rankings.md)

**Experimental** · Package ID `Balanced-4DPlus`

Local folder `Models/Experimental/Balanced-4DPlus` · 999.815 MB · 999,815,041 bytes

Cloudy Caramel-2, English, two voice profiles and six tones. Output is mono PCM at 48 kHz. Supports single-take streaming and narration through CaramelKit on Apple silicon.

## Separate experiment

Core 4D Plus is outside the frozen 19-package study. It retains the Core 4D decoder, uses selected Studio 8 projections and has just 184,959 bytes to spare under 1 GB. See the [development checks](../Quality-Performance.md) and [construction record](../refinement.json). No device winner has been established for this edition.

## Format and source

Experimental MLX 4/8-bit affine fusion with calibration-selected LM and encoder projections, retained 8-bit decoder and FP16 vocoder convolutions.

Packed projection counts by precision (other acoustic tensors use BF16)

 | Bits | Count |
 |---|---:|
 | 4 | 52 |
 | 8 | 117 |

The vocoder recipe is `f16`. FP16 packages use compact storage for convolution weights. The reference path uses FP32 arithmetic. The v8 recipe packs large vocoder matrices at 8 bits. The v4 recipe also reduces the two largest upsampling matrices to 4 bits.

[Precision map and SHA-256 checksums](../Manifests/Balanced-4DPlus.json) · [Weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792) · [Original code](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8)

Manifest SHA-256 is `cd4c1ff95f936f8c8c600859e47dcf0a5209964d7fdca28cfc2717b3a264cbf9`

Apache 2.0. Retain [LICENSE](../../LICENSE), [NOTICE](../../NOTICE) and credit [Cloudy](https://cloudy.so) with redistributions.
