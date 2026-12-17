# Caramel Lab build 5 · Quality and speed

[Bits & Breath](../README.md) · [Caramel Lab](../CaramelLab/README.md) · [Edition names and IDs](Models/README.md)

17 December 2026 · Apple silicon Mac · [Listen blind](Upgrade.html) · [Launch the Mac app](../Open%20Caramel%20Lab.command) · [Device instructions](../CaramelLab/README.md)

**Start with Balanced-4D and Reference.** Adaptive resolved two reproducible interruptions on Mac. Smooth remains the iPhone and iPad default until the new build is measured on those devices. Keep Fast, Sprint and the new [Balanced-4DPlus package](Manifests/Balanced-4DPlus.json) for comparisons. The small development screen gave different answers for conversational speech and narration.

## What changed for someone listening

- **Speech starts while the rest of a take is still being generated.** Adaptive uses measured arrivals, recent generation speed, estimated duration, pauses and independent phrases to choose a buffer. A slow take can fall back to full buffering on disk. After starvation the player waits for up to 960 ms of audio or the remaining tail. The ring stays bounded at 45 seconds. Immediate and Smooth remain available.
- **Spoken text stays under the author’s control.** The splitter protects decimals, URLs, abbreviations and short conversational beats. It preserves fillers and written laughter, rejects unsupported markup before playing a submitted script, and tapers known phrase joins over 2 ms per side. Studio avoids saving silent, interrupted or truncated recordings. Near-full-scale peaks get a soft knee. The original peak and clipped fraction remain in the report.
- **The model can be prepared before speaking.** Prepare voice runs a short warm-up for the selected model, voice and step count. Preparation time is separate from cold measurements. Studio reports loading, audio setup, generated audio, render timing, estimated audible onset, queue behavior and per-phrase stops. Each WAV has a JSON record with a script hash and settings.
- **Comparisons cover more than an overall preference.** Compare the same text across models or schedules in Studio. Judge words, pauses, expression and glitches independently. The [offline listening page](Upgrade.html) has 81 matched A/B choices across three separate sets. Try “Start again” for filler retention, “The puppy” for a pause and “Wrong car” for five connected beats. Listen before revealing the labels or checking the automatic transcript.

## Playback measured in the packaged Mac app

Balanced-4D, Reference, seed 697. Each preview used a fresh process and muted Core Audio callbacks. The onset estimate includes audio setup, the first rendered sample over −60 dBFS and the reported output route latency. These checks exclude model loading. Studio also shows the wait from the user’s request including loading. No microphone was used.

| Reading | Playback | Audio | Buffered at start | Est. speech onset | Inserted silence |
|---|---|---:|---:|---:|---:|
| Coffee break | Smooth | 2.72 s | 2,720 ms | 1,418 ms | 0 ms |
| Coffee break | Adaptive | 2.72 s | 480 ms | 539 ms | 0 ms |
| Coffee break | Immediate | 2.72 s | 160 ms | 412 ms | 0 ms |
| The key · female | Raw benchmark | 5.60 s | 160 ms | 216 ms | 85 ms |
| The key · female | Adaptive | 5.60 s | 800 ms | 819 ms | 0 ms |
| The key · male | Raw benchmark | 5.28 s | 160 ms | 213 ms | 85 ms |
| The key · male | Adaptive | 5.28 s | 800 ms | 794 ms | 0 ms |
| Wrong car | Adaptive | 31.04 s | 1,440 ms | 742 ms | 0 ms |

All three Coffee exports had identical decoded PCM. On “The key” the next 320 ms block took about 242–244 ms to arrive, longer than the opening 160 ms could cover. Both voices used the same prompt, seed, steps and chunk lengths across policies. The raw measurements came from warm quick-suite trials. Adaptive previews were separate app launches. The longer wait for Adaptive bought continuity. These are individual observations, insufficient to estimate p95.

“Wrong car” generated 31.04 s of audio in 12.17 s. The unprofiled quick suite peaked at 1.494 GB of process memory and silenced the render callback 9.7 ms after cancellation. [Full app measurements and binary hash](player-smoke.json)

### Physical playback remains open

The earlier iPhone 15 Plus [build 4 recording](iPhone.md) lasted 35.84 s and took 42.01 s to generate. Its waveform and device differ from the Mac example above. Replaying archived chunk arrivals through the current C buffer policy predicted a **12.0–18.2 s** start for the phone recording, depending on the location of its short blocks. There were no simulated gaps in the 11 traces. This simulation omits setup, callback timing, leading silence and route latency. Even perfect foresight needed more than 500 ms to start both earlier warm Live examples without gaps. [Replay assumptions and every trace](startup-replay.md)

Build 5 compiled and was development-signed locally. The paired iPhone and iPad were unavailable for installation or new tests. The hardware targets remain unverified, including battery consumption, sustained thermal behavior, memory pressure and audible latency.

## Balanced-4D before and after the engine changes

The same Mac ran two prompts, both voices and one seed through saved and current Release CLIs. Each condition ran three times per binary. The values below use the median of each voice’s two warm runs and then the median across voices. RTF is generation seconds per second of audio. A smaller value is faster. First PCM excludes model load, buffering and acoustic silence.

| Mode | Earlier RTF | Build 5 RTF | Change | First PCM before → after |
|---|---:|---:|---:|---:|
| Live | 0.400 | 0.388 | −3.04% | 71.7 → 72.0 ms |
| Narration | 0.779 | 0.783 | +0.55% | 135.7 → 138.2 ms |

This run shows a small Live improvement and essentially flat Narration. Repetition is too limited to separate small effects from thermal variation. Maximum MLX allocations were about 1.204 GB before and 1.206 GB after. In 883,200 compared frames, 380 changed inside the two intended join tapers. Every other sample matched exactly. Diagnostic output also matched the current unprofiled WAVs. [Before and after evidence](native-upgrade.json)

Separate synchronized profiles attributed 66.5% of Live time and 82.3% of Narration time to the flow decoder. Reusing schedule tensors and reducing repeated work preserves the reference trajectory. Lower step counts save more time but affect pronunciation and voice. The optional compiled vocoder and restricted decoder readout remain off. A changed waveform or an unconvincing warm benefit with added compilation cost was insufficient to change these defaults.

## Candidate and schedule comparisons

The release screen covered two Live and two Narration prompts in both voices at seed 697, five model/schedule combinations and two runs per condition. That gives 40 scored recordings and 80 generations. Each row summarizes four recordings. Rates, onset, predicted quality and paired speaker similarity are medians. Word edits are pooled against the same reference. The scorer used the first saved recording and timing used the second run. No cap, failure or clipped sample occurred in the 40 saved recordings.

| Mode | Model and steps | RTF | First PCM | Normalized edits | Literal edits | UTMOS | Voice similarity |
|---|---|---:|---:|---:|---:|---:|---:|
| Live | Original · 7 | 0.574 | 120 ms | 1/22 | 3/24 | 3.12 | 1.000 |
| Live | Balanced-4D · 7 | 0.389 | 78 ms | 0/22 | 2/24 | 2.81 | 0.898 |
| Live | Balanced-4DPlus · 7 | 0.396 | 79 ms | 1/22 | 3/24 | 2.96 | 0.904 |
| Live | Balanced-4D · 5 | 0.306 | 65 ms | 5/22 | 5/24 | 2.35 | 0.639 |
| Live | Balanced-4D · 4 | 0.263 | 58 ms | 9/22 | 9/24 | 1.39 | 0.566 |
| Narration | Original · 16 | 1.132 | 218 ms | 2/68 | 2/68 | 3.69 | 1.000 |
| Narration | Balanced-4D · 16 | 0.781 | 147 ms | 3/68 | 3/68 | 3.61 | 0.898 |
| Narration | Balanced-4DPlus · 16 | 0.789 | 147 ms | 1/68 | 1/68 | 3.83 | 0.843 |
| Narration | Balanced-4D · 10 | 0.519 | 104 ms | 1/68 | 1/68 | 3.56 | 0.861 |
| Narration | Balanced-4D · 8 | 0.435 | 96 ms | 1/68 | 1/68 | 3.10 | 0.817 |

[Release records and transcripts](native-validation.json) · [Earlier development comparison](native-short.json) · [Earlier long-script comparison](native-long.json)

- **Live** lost wording as the number of steps fell. Normalization can hide omitted interjections. Even Balanced-4D’s 0/22 corresponds to 2/24 edits when fillers count. Speech recognition itself can miss “um” or a laugh. Verify by ear.
- **Narration** at 10 steps used about 34% less generation time per audio second than 16 steps. It had fewer transcript edits on this sample, with lower speaker similarity and slightly lower predicted quality. This warrants more listening before any default change.
- **Balanced-4DPlus** improved the Narration transcript and predicted score in this sample. Its Narration voice embedding moved farther from the original, and its maximum MLX allocation rose to 1.349 GB from 1.206 GB for Balanced-4D. Original peaked at 2.648 GB. MLX allocations are only part of process memory.
- **Long speech** is a separate check from an earlier CLI build. Fast produced six normalized edits in 80 words on “Wrong car” versus four at Reference. Predicted UTMOS fell from 2.20 to 1.59. One take cannot establish how natural the laugh sounds.

UTMOS is a model prediction. The paired cosine compares each voice embedding to the original on the same prompt. The original is its own reference. Neither measure substitutes for a blind human judgment.

## The extra model and selection safeguards

[Balanced-4DPlus](Manifests/Balanced-4DPlus.json) is 999,815,041 bytes, leaving 184,959 bytes below the decimal gigabyte limit. It retains all 48 eight-bit decoder projections, promotes 69 other projections from four to eight bits and uses FP16 vocoder storage. All 627 acoustic and 145 vocoder tensors were checked against the pinned donors. The estimated reduction of 65.7% in calibration projection error only describes that proxy. [Allocation choices and checksums](refinement.json)

The 19-package frozen study continues separately. Each model needs 480 evaluation conditions. Frozen finalists passing the Python evaluation and confirmation panels proceed to native confirmation against Original on 160 pairs. The gate checks individual trial identities, steps, manifests, CLI and corpus hashes, complete ratings and paired confidence bounds. An upper 95% bound above one percentage point of additional word error or 0.15 UTMOS loss blocks approval. Experimental schedules and the new model stay outside that ranking.

Each device requires 96 timed trials and a ten-minute Live run on the same build and OS. Selection requires no failed, clipped, capped or interrupted audio, under 2 GB peak process memory, warm Live p95 estimated audible onset under 500 ms, median Live RTF at most 0.9 and Narration at most 1.5. [Current eligibility](Rankings.md) · [Local sweep status](../Benchmark%20status.command)

## Reproduce in this checkout

Pause the background sweep before taking comparable timings. Existing raw recordings are immutable. Use a new `--tag` when the CLI changes. The matched before/after checker reads the saved Release panels. The listening page can be rebuilt independently of the long-running evaluation.

```sh
.venv/bin/python Conversion/refine.py --check
python3 -B CaramelKit/Tools/check_upgrade.py
python3 -B Benchmarks/replay_startup.py
.venv/bin/python Tests/check_player.py --long --profile
.venv/bin/python Benchmarks/native_screen.py validation --tag repeat
.raters/bin/python Benchmarks/native_screen.py validation --tag repeat --score
.venv/bin/python Reports/upgrade.py
python3 -B Benchmarks/native_confirmation.py --model Balanced-4D --schedule reference --dry-run
```

The tagged screen writes `Reports/native-validation-repeat.json`. The offline page reads the archived untagged screens, so a retest cannot quietly replace the listening set. The [one-click iPhone test](../Test%20iPhone%20playback.command) installs build 5, uses the existing Balanced-4D library and collects the quick suite plus four Adaptive readings. For both Narration voices, the full device campaign and staged or installed models, see the [paired-device helper](../CaramelLab/README.md#run-the-paired-device-helper).
