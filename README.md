# Caramel Mobile

Eighteen study variants and one experimental refinement of [Cloudy’s Caramel-2](https://cloudy.so/caramel), the original checkpoint, a native Swift package and an offline listening app for Apple silicon. Each model folder is self-contained. It includes both English voices, the tokenizer, acoustic model, vocoder, configuration, license, attribution and a checksum manifest. Audio output is mono at 48 kHz.

## From a fresh clone

Open `Reports/Upgrade.html` from disk to listen immediately. The page includes the audio. This repository contains the Mac, iPhone and iPad sources, all [20 model manifests](Reports/Manifests/), calibration recipes, tests, benchmark snapshots and selected recordings. Model weights, compiled apps, signing profiles, caches, live job state and the complete raw audio library stay local. The larger `Reports/index.html` dashboard needs the local WAV files for full playback.

On an Apple silicon Mac with Xcode and its Metal toolchain, build one model and the apps from the project root.

```sh
./setup.sh
.venv/bin/python Conversion/convert.py Balanced-4D
./'Build apps.command'
./'Open Caramel Lab.command'
```

To also create the experimental package, run the following after building Balanced-4D. This uses the checked-in sensitivity measurements and two other donor packages.

```sh
.venv/bin/python Conversion/convert.py Lite-4 Studio-8
.venv/bin/python Conversion/refine.py
.venv/bin/python Conversion/refine.py --check
.venv/bin/python Reports/package.py --model Balanced-4DPlus
```

See [Reproduce](#reproduce) for the full study. Paths under `Build/` and `Models/` below refer to local outputs.

## Build 5

Start with the [measured quality and performance changes](Reports/Quality-Performance.md) or [listen to matched clips blind](Reports/Upgrade.html). The latter is a self-contained offline page with the release checks, earlier experiments and a complete conversational script. For a first take, use **Balanced-4D → Reference → Adaptive** on Mac. **Smooth** remains the iPhone and iPad default. Faster schedules change the words on some prompts.

[Balanced-4DPlus](Reports/Manifests/Balanced-4DPlus.json) is an experimental 999.82 MB package. It sits outside the frozen study of 19 models. Its small Mac check gave mixed results. See [how the precision was allocated](Reports/refinement.json).

## Try it on this Mac

1. Open [the listening report](Reports/index.html). Compare both voices on the same two texts, or select **Swift live** or **Swift narration** for the native engine. The original is always on the left on wide screens.
2. Open [Caramel Lab](Open%20Caramel%20Lab.command). Try **Balanced-4D** and **Balanced-5** first. Choose **Lite-Adaptive** for a smaller install. Pick either voice, type text in Studio and choose Live or Narration. The app can save WAV files and run a randomized, loudness-matched comparison.
3. Review [the pilot](Reports/Pilot.md), [all measured panels](Reports/comparison.csv), [native timings](Reports/native.csv) and [selection criteria](Reports/Rankings.md). Results are exploratory until the full panels and device runs finish.

The launcher uses local links to the full library under `.lab/Models`, so it does not duplicate the model weights. Removing one of those links in the app leaves the source model intact and the launcher will list it again next time. Opening the app binary directly uses its separate Application Support library. Inference needs no network connection after setup.

| First packages to try | Installed files | Why test it |
|---|---:|---|
| [Balanced-5](Reports/Models/Balanced-5.md) | 978.94 MB | 5-bit transformer projections and original FP32 vocoder. Strong pilot naturalness under 1 GB. |
| [Lite-Adaptive](Reports/Models/Lite-Adaptive.md) | 749.57 MB | Mixed precision and FP16 vocoder storage. Strongest pilot of the smaller tier. |
| [Balanced-4D](Reports/Models/Balanced-4D.md) | 948.34 MB | 4-bit with higher precision in the acoustic decoder. |
| [Original](Reports/Models/Original.md) | 2,390.18 MB | Reference checkpoint with unmodified source weights. |

Each of the four sub-500 MB packages reached a generation limit on at least two of the four pilot clips. Keep them for research. The model folders use decimal storage units. File size excludes the app and its temporary import copy. A device must also have room for the working set during inference.

The initial [native narration results](Reports/native-narration.csv) put Balanced-4D at 0.755 seconds of synthesis per second of speech on one passage, versus 1.106 for the original. The listening archive `Build/Transfer/Caramel-Listening.zip` is an offline snapshot. Unzip the entire folder before opening its report. The source archive `Build/Transfer/Caramel-Mobile-source.zip` contains the implementation without model weights or built apps.

## Run on iPhone or iPad

Build 5 is packaged for Mac and development-signed for iOS and iPadOS. The last recorded installation on the iPhone 15 Plus was build 4. [Earlier physical results and phone recordings](Reports/iPhone.md) use older builds. [Replaying captured timings](Reports/startup-replay.md) gives estimates for the new buffering algorithm. Physical testing of build 5 remains open.

Studio has 32 editable scripts, including [16 longer scripts](Reports/LongScripts.md). **Prepare voice** warms the selected model, voice and step count before speaking. Use **Preview first line** or **Generate full script**. Try **Smooth** for complete buffering, **Adaptive** to start as soon as the estimated buffer is safe or **Immediate** to hear every chunk as it arrives. Studio can compare a pair with the same script, voice, tone and seed across two models or two step counts. The timed suites always use raw streaming.

The [app project](CaramelLab/CaramelLab.xcodeproj/) builds for iOS and iPadOS 17 or newer. The local copy of the ARM64 app in `Build/iOS` is development-signed using the available development team. Keep the signed copy local. Other devices may require a new development build. [Caramel Lab instructions](CaramelLab/README.md) cover Xcode, signing, physical runs, audio controls and measurements. Hardware targets for this study are the iPhone 15 Plus and the 11-inch iPad Pro (3rd generation). Mac results supply no evidence of mobile latency, memory pressure or battery life.

For the iPhone’s existing Balanced-4D library, connect and unlock the phone and open [Test iPhone playback.command](Test%20iPhone%20playback.command). It installs the signed build once and runs the raw quick suite followed by four Adaptive checks without copying model weights. Leave it unlocked until the checks finish. Reports and recordings go to `Benchmarks/iPhone`.

For a quick physical check, connect and unlock a paired target, then run [Run device benchmarks.command](Run%20device%20benchmarks.command). It selects a development team if there is exactly one and installs a signed test build on eligible targets. Use the following from Terminal for a dry run or a longer campaign.

```sh
./'Run device benchmarks.command' --dry-run
./'Run device benchmarks.command' --target iphone --model Balanced-4D --installed-models --suite playback --script long --playback adaptive
./'Run device benchmarks.command' --suite campaign --model Balanced-4D --model Balanced-5 --model Lite-Adaptive
```

After installing, copy a model ZIP from `Build/Transfer/` to Files, unpack it and import the folder containing `manifest.json` in **Models**. Transfer one package at a time to limit disk use. Keep all eight files together. The app verifies the hashes on import. For development, [integrate CaramelKit](CaramelKit/README.md) as a local Swift package and pass the folder URL to the engine.

## Benchmark controls

- [Check progress](Benchmark%20status.command) counts local attempted and scored recordings, including the current batch. [The listening report](Reports/index.html) updates after each scoring stage. Reload the page to see new results. Select **Evaluation** for partial results and compare equal coverage. The full evaluation is 120 prompts × 2 voices × 2 seeds × 19 packages, or 9,120 attempts.
- [Pause](Pause%20benchmarks.command) requests a stop after the current recording or rating. [Resume](Resume%20benchmarks.command) reuses verified outputs and cached ratings. Wait for the pause to finish before resuming. The local job runs once in this Mac login session. It does not run on a schedule or restart on login. After logout or reboot use Resume. Sleep suspends progress. The job checks for at least 20 GB free while synthesizing. See the local log in `logs/sweep.log` and stage status in `Reports/progress.json`.
- The main sweep is compute-intensive and may run for many hours. For clean interactive use, pause it before generating new speech or timing other work. A separate 40-prompt confirmation panel follows candidate selection. Frozen finalists that pass both Python quality panels advance to a matched native Swift confirmation. The original is shared only when the protocol, compiler output, corpus and model hashes agree. The structured-data stress set, schedule experiments and development runs are reported separately. Read [the corpus notes](Benchmarks/Corpus/README.md) and [scoring method](Benchmarks/scoring/README.md) for exact protocols.
- [Model cards](Reports/Models/) use per-package manifests and measured panels. [The machine-readable ranking](Reports/rankings.json) records candidate exclusions and per-budget results. Physical measurements remain separate for iPhone and iPad. No battery figure is inferred from file size or synthesis speed.

## Reproduce

To generate the full library and evaluation reports from a fresh checkout, use Apple silicon, the Xcode Metal toolchain, and sufficient free disk space. Setup downloads the pinned [upstream source](https://github.com/naklecha/caramel-2/tree/f44268ee688ffb1d857c65905e0e35a5e5dd30f8), [original weights](https://huggingface.co/naklecha/caramel-2/tree/c9d3330b16626cbbf49339387c67386326aed792), Python and evaluation dependencies. Run from this project's root.

```sh
./setup.sh
.venv/bin/python Conversion/convert.py
.venv/bin/python Calibration/calibrate.py collect sensitivity build
.venv/bin/python Tests/check_models.py
.venv/bin/python Conversion/refine.py
.venv/bin/python Conversion/refine.py --check
Benchmarks/scoring/setup.sh
./'Build apps.command'
shasum -a 256 -c Benchmarks/Corpus/SHA256SUMS
.venv/bin/python Benchmarks/run.py pilot
.raters/bin/python Benchmarks/score.py --split pilot --require-complete
.venv/bin/python Tests/reference.py
.venv/bin/python Tests/vocoder.py
.venv/bin/python Benchmarks/native.py --cli Build/bin/CaramelCLI
.raters/bin/python Benchmarks/score_native.py
.venv/bin/python Benchmarks/native_narration.py
.raters/bin/python Benchmarks/native_narration.py --score
.venv/bin/python CaramelKit/Tools/check_parity.py --output Reports/native-parity.json
.venv/bin/python Reports/build.py
.venv/bin/python Reports/cards.py
.venv/bin/python Reports/rank.py
.venv/bin/python Reports/package.py --listening --source --model Balanced-4D --model Balanced-5 --model Lite-Adaptive --model Balanced-4DPlus
Benchmarks/launch.sh
```

The 14 fixed recipes cover 2, 3, 4, 5, 6 and 8 bits, group sizes 32 to 128, several vocoder formats and a higher-precision decoder. Four adaptive recipes use activation samples from 48 disjoint calibration texts. They vary precision by projection under a strict byte budget and fold selected channel scales into adjacent normalization weights. Each quantized package loads packed weights directly using MLX. Conversion skips existing packages. Rebuild changed recipes in a fresh workspace to preserve the provenance of existing runs.

To synthesize a standalone file, run the following command with the packaged CLI. Its two resource bundles must stay beside it.

```sh
Build/bin/CaramelCLI Models/Balanced/Balanced-5 "Can you hear the rain?" \
  --voice female --steps 7 --seed 697 --out recording.wav
```

For the implementation and tests, see [CaramelKit](CaramelKit/README.md), [the SwiftUI player](CaramelLab/README.md) and [evaluation tooling](Benchmarks/scoring/README.md). The older native study used 320 ms chunks and a possible 160 ms tail. Build 5 app timing and the new native comparison use a 160 ms first chunk and segmented narration. Keep these reports separate. When retesting a different binary, use a fresh study folder or a new `--tag` with `Benchmarks/native_screen.py`. The upstream four-take mastered recording is a separate reference.

## Attribution

Caramel-2 is © 2026 Cloudy Softwares Inc. (https://cloudy.so). This project modifies the inference code and creates derivative weights. Preserve [LICENSE](LICENSE), [NOTICE](NOTICE) and Cloudy credit with redistributed models and code. See the [stress panel attribution](Benchmarks/Corpus/README.md) for Gradium and the [scoring notes](Benchmarks/scoring/README.md) for the independent evaluators.
