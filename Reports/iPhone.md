# Caramel Lab on iPhone 15 Plus

[Bits & Breath](../README.md) · [Caramel Lab](../CaramelLab/README.md) · [Edition names and IDs](Models/README.md)

> Archived measurements from builds 2–4. See [build 5 results and current testing status](Quality-Performance.md) for the new playback modes.

The development-signed app is installed on an iPhone 15 Plus. In Studio, choose the title to browse 32 scripts. The [16 longer scripts](LongScripts.md) use pauses, false starts, small laughs and conversational fillers. Use the first-line preview for a quick listen, or generate the entire script. The upper-right model picker keeps your script, voice, tone, mode and seed fixed. Make consecutive takes with different models and tap **Blind test these takes**.

## Longer script check

[Listen to Wrong car](../Benchmarks/iPhone/wrong-car-b4/Wrong%20car.wav) · [See the five lines](LongScripts.md) · [Phone measurements](../Benchmarks/iPhone/wrong-car-b4/preview.json)

Balanced-4D generated 35.84 seconds of speech from the first new script in 42.01 seconds on this iPhone. The test used the happy female voice, seed 697, and the live schedule. The app rendered the finished WAV through its muted audio callback. It reported zero gaps, no clipped samples and no generation limit. Timing excludes the initial model load. The device reported a fair thermal state at the start and end. The [automated transcript](../Benchmarks/iPhone/wrong-car-b4/transcript.json) differed from the script by six normalized word edits out of 80. For example, it recognized “would you” in place of “could you.” Recognition may omit fillers or laughter. The transcript alone cannot establish whether a laugh sounded natural.

## On-device playback

All three packages passed SHA-256 verification inside the iPhone app. Together their files use 2.68 GB. The phone generated the following recordings from “Hey, I made coffee. Want to sit outside for a minute?” using the female voice and seed 697. The iPhone rendered each finished WAV through a muted audio callback. I checked the files on the Mac. All three matched the eleven words in the local Whisper transcription. This was a functional check. The phone reported a serious thermal state and the first request of a new model can incur Metal compilation, so these times are unsuitable for ranking models.

| Recording from the iPhone | Package | Speech | Smooth playback gaps | Recognized word edits |
|---|---:|---:|---:|---:|
| [Balanced-4D](../Benchmarks/iPhone/script-balanced-4d-b3/Coffee.wav) | 948.34 MB | 2.40 s | 0 | 0 |
| [Balanced-5](../Benchmarks/iPhone/script-balanced-5-b3/Coffee.wav) | 978.94 MB | 2.72 s | 0 | 0 |
| [Lite-Adaptive](../Benchmarks/iPhone/script-lite-adaptive-b3/Coffee.wav) | 749.57 MB | 2.72 s | 0 | 0 |

Smooth playback is on by default in Studio on iOS. It finishes generating the file before starting playback. Turn it off to listen as speech is generated. The Compare tab also contains nine volume-matched blind comparisons against the original using preloaded Mac recordings. The full original model is not installed on the phone.

## Raw streaming

The Balanced-4D quick suite used one initial request, two warm-ups, four timed requests and a cancellation check. Both voices read the same live prompt and the same narration prompt. None reached a generation limit. The first request took 7.86 seconds to yield PCM after loading. This can include first-use compilation. Peak process memory was 1.33 GB. The device started at nominal thermal state and ended at serious.

| Mode | Warm requests | Median first PCM | Median RTF | Playback gaps |
|---|---:|---:|---:|---:|
| Live | 2 | 437 ms | 1.216 | 17 |
| Narration | 2 | 851 ms | 2.632 | 49 |

RTF is synthesis time divided by generated audio duration. Above 1 means playback can run out of audio. Those gaps explain the Smooth playback default. Benchmarks always use raw streaming. These two observations per mode are insufficient to establish a reliable latency percentile. Full hardware qualification and iPad tests remain open.

[Quick benchmark JSON](../Benchmarks/iPhone/first-4d-quick-b2/report.json) · [Per-request timings](../Benchmarks/iPhone/first-4d-quick-b2/timings.csv) · [Script transcriptions](iphone-scripts.json)
