# The Listening Bench · First measurements

[Bits & Breath](../README.md) · [Caramel Lab](../CaramelLab/README.md) · [Edition names and IDs](Models/README.md)

**Balanced-4D is the first model I would test on a phone.** Its complete package takes 948.34 MB, 60.3% less space than the original. On an M4 iMac it produced the first audio buffer in 133 ms versus 198 ms for the original. In the first four evaluation texts it was the closest of three compressed candidates to the original on both word errors and predicted naturalness. **Lite-Adaptive** saves another 199 MB and was slightly faster. Every package below 500 MB truncated at least half its pilot clips.

[Listen side by side](index.html) · [Native measurements](native.csv) · [All scored panels](comparison.csv) · [Model cards](Models/) · [Selection rules](Rankings.md)

These are preliminary Mac findings from 17 December 2026. These first measurements predate the [iPhone checks](iPhone.md). The full evaluation is still open. The live report updates as more clips are scored. This note preserves the initial comparison.

## Four unseen texts

Each model read two short replies and two short passages with both voices and two seeds. That gives 16 clips and 216 normalized reference words per model. All 64 recordings finished without a cutoff. The four models were compared on the same texts using the Python MLX engine. Times below are medians. RTF is elapsed generation time divided by audio duration. An RTF of 0.50 means one second of speech took half a second to synthesize.

| Model | Word edits | WER | UTMOS | Live RTF | Narration RTF | Live first PCM |
|---|---:|---:|---:|---:|---:|---:|
| Original | 1 | 0.46% | 3.689 | 0.615 | 1.161 | 225 ms |
| Balanced-4D | 3 | 1.39% | 3.709 | 0.499 | 0.970 | 172 ms |
| Balanced-5 | 5 | 2.31% | 3.498 | 0.502 | 0.891 | 174 ms |
| Lite-Adaptive | 6 | 2.78% | 3.586 | 0.421 | 0.821 | 144 ms |

Whisper word edits can reflect recognition errors. UTMOS predicts naturalness on a 1–5 scale. There are no human votes in these scores. These four texts give too little independent evidence for confidence bounds. Repeating each text with two voices and seeds does not make it four independent texts. The models have no confirmed ranking.

Listen to the start of “Who had left a basket of pears…” with the male voice and seed 2026. The recognizer heard “They” in the original and two candidates. In the package example, it transcribed additional words in Lite-Adaptive. Check the recordings before attributing either issue to quantization.

| Listen | Original | Balanced-4D | Balanced-5 | Lite-Adaptive |
|---|---|---|---|---|
| Orchard | [WAV](Audio/Original__evaluation_063__male__2026.wav) | [WAV](Audio/Balanced-4D__evaluation_063__male__2026.wav) | [WAV](Audio/Balanced-5__evaluation_063__male__2026.wav) | [WAV](Audio/Lite-Adaptive__evaluation_063__male__2026.wav) |
| Package | [WAV](Audio/Original__evaluation_022__male__697.wav) | [WAV](Audio/Balanced-4D__evaluation_022__male__697.wav) | [WAV](Audio/Balanced-5__evaluation_022__male__697.wav) | [WAV](Audio/Lite-Adaptive__evaluation_022__male__697.wav) |

## Native Swift narration

The [packaged Swift executable](../CaramelKit/README.md) read one 17-word passage in both voices, using the 16-step schedule without sentence splitting. Each voice had a fresh process and two runs. Timings use the warm repeat for each voice. The first runs supply the recorded audio, word edits and predicted naturalness. All 16 runs finished naturally. The numbers describe this single passage on the Mac.

| Model | First PCM | Narration RTF | MLX peak GB | Edits / 34 | UTMOS |
|---|---:|---:|---:|---:|---:|
| Original | 379 ms | 1.106 | 2.65 | 0 | 4.393 |
| Balanced-4D | 258 ms | 0.755 | 1.20 | 0 | 4.389 |
| Balanced-5 | 259 ms | 0.773 | 1.23 | 1 | 4.366 |
| Lite-Adaptive | 262 ms | 0.758 | 1.10 | 0 | 4.101 |

[Native narration CSV](native-narration.csv) · [Both voices and transcripts](native-narration.json) · [Listen to the original](Audio/Original__female.wav) · [Listen to Balanced-4D](Audio/Balanced-4D__female.wav)

## All 19 configurations

The first four numeric columns cover package storage and the separate Python listening pilot. Each model read one live and one narration prompt in both voices with seed 697. Word edits use the same 46 reference words per package. Insertions can drive edits above 46. Limits count recordings stopped by a generation or safety cap.

The last three columns use the release Swift engine on the same M4. Each model had one fresh process and three runs of “Hey, how are you feeling today?” with the female voice. First PCM and RTF are medians of the two warm runs. MLX peak is the higher warm allocator peak. It excludes other app allocations. None of these timings includes speaker playback. A low RTF has little value when the engine fails to pronounce the text.

| Package | MB | Edits | UTMOS | Limits / 4 | Swift first PCM | Swift RTF | MLX peak GB |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Original](Models/Original.md) | 2,390.18 | 1 | 3.606 | 0 | 198 ms | 0.555 | 2.65 |
| [Nano-2](Models/Nano-2.md) | 484.32 | 65 | 1.275 | 4 | 124 ms | 0.353 | 0.83 |
| [Nano-3V](Models/Nano-3V.md) | 497.15 | 19 | 1.267 | 2 | 124 ms | 0.354 | 0.74 |
| [Nano-3E](Models/Nano-3E.md) | 498.27 | 30 | 1.349 | 2 | 121 ms | 0.353 | 0.74 |
| [Nano-Adaptive](Models/Nano-Adaptive.md) | 499.58 | 21 | 2.104 | 2 | 123 ms | 0.352 | 0.75 |
| [Lite-2](Models/Lite-2.md) | 575.71 | 65 | 1.275 | 4 | 123 ms | 0.350 | 0.83 |
| [Lite-3](Models/Lite-3.md) | 710.12 | 33 | 1.432 | 2 | 122 ms | 0.365 | 0.97 |
| [Lite-4C](Models/Lite-4C.md) | 719.54 | 2 | 3.087 | 0 | 125 ms | 0.365 | 1.06 |
| [Lite-4](Models/Lite-4.md) | 748.44 | 1 | 3.095 | 0 | 128 ms | 0.385 | 1.09 |
| [Lite-Adaptive](Models/Lite-Adaptive.md) | 749.57 | 0 | 3.720 | 0 | 128 ms | 0.372 | 1.10 |
| [Balanced-4](Models/Balanced-4.md) | 844.53 | 1 | 3.139 | 0 | 124 ms | 0.368 | 1.10 |
| [Balanced-4F](Models/Balanced-4F.md) | 911.73 | 0 | 3.317 | 0 | 125 ms | 0.370 | 1.16 |
| [Balanced-4D](Models/Balanced-4D.md) | 948.34 | 0 | 3.802 | 0 | 133 ms | 0.382 | 1.20 |
| [Balanced-5](Models/Balanced-5.md) | 978.94 | 0 | 3.838 | 0 | 129 ms | 0.375 | 1.23 |
| [Balanced-6C](Models/Balanced-6C.md) | 988.35 | 1 | 3.484 | 0 | 132 ms | 0.382 | 1.34 |
| [Balanced-Adaptive](Models/Balanced-Adaptive.md) | 999.60 | 1 | 3.752 | 0 | 130 ms | 0.380 | 1.35 |
| [Studio-6](Models/Studio-6.md) | 1,113.35 | 1 | 3.759 | 0 | 137 ms | 0.392 | 1.37 |
| [Studio-8](Models/Studio-8.md) | 1,382.16 | 0 | 3.449 | 0 | 133 ms | 0.389 | 1.64 |
| [Studio-Adaptive](Models/Studio-Adaptive.md) | 1,499.58 | 1 | 3.802 | 0 | 147 ms | 0.429 | 1.75 |

The development pilot used the Mac during setup and compilation, so its Python timings are indicative only. The later Swift timings were collected separately. Both native 2-bit recipes hit their generation limit. The first 160 ms of every Swift sample matched its paired Python sample to within one 24-bit PCM step. Only 12 of 19 complete durations matched. The report therefore keeps [native speech scores](native-speech.json) and [implementation diagnostics](native-parity.json) separate from the Python evaluation.

## Reference and controls

The matched original uses the released weights, a single unmastered take, the same schedules as its candidates and the same optimized overlap-add vocoder. The [stock implementation](upstream.json) was also timed separately on “Honestly, you can make me say anything.” It produced 2.24 seconds of speech in 1.33 seconds for the [stream](Audio/Original-stream.wav) and 5.52 seconds for the [four-take mastered output](Audio/Original-default.wav). On that prompt the optimized original stream agreed with stock at 121.5 dB SNR. These controls use a different text and should stay separate from the warm timing table.

The [isolated vocoder experiment](vocoders.json) sent the same acoustic features through each of four vocoder formats on four recordings. Mean waveform agreement with stock was about 120 dB for the optimized FP32 path, 65 dB with FP16 weights, 39 dB for 8-bit and 23 dB with the two largest upsampling matrices reduced to 4 bits. This isolates waveform error from the much larger changes that can arise when generation follows a different sequence.

## What remains

The main panel has 120 independent texts, both voices and two seeds per model. Finalists need a second 40-text panel. The physical iPhone 15 Plus and M1 iPad Pro each need fresh app launches, 96 measured requests and ten minutes of sustained playback. Their available memory, time to audible speech, underruns, thermal state and power consumption cannot be inferred from the desktop. [Review the criteria](Rankings.md) before choosing a production model.
