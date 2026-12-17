![Caramel Lab](../Brand/Headers/caramel-lab.svg)

# Caramel Lab by Bits & Breath

On a fresh install, play three recordings of the same Coffee break line or import a model folder. The clips were recorded on iPhone 15 Plus in buffered mode. Find them again under Settings, alongside System, Light and Dark appearances and the offline notices. Existing installations keep their library, selection and benchmark history. Automated jobs bypass the introduction.

The app shows edition names such as Core 4D. Enter the corresponding ID (`Balanced-4D`) in commands. Search by either name in the model browser. A different manifest or size falls back to its package ID. See the [full catalog](../Reports/Models/README.md).

On iPhone the navigation bar uses Studio, Compare, Tests and Models. A wide iPad or Mac shows the sidebar and a voice inspector when there is room. Narrowing the window keeps the active script and puts controls in a sheet. On Mac use ⌘1–4 for sections, ⌘K for models, ⇧⌘L for scripts, ⌘Return to generate, ⇧⌘Return to preview and ⌘P to play or pause a finished take.

A SwiftUI player, blind listening test and benchmark runner for Caramel-2 on iPhone, iPad and Apple silicon Mac. Inference uses the local CaramelKit package. Each installed model supplies both voices. Speech generation, comparison and timing work offline.

[See the native app and The Listening Bench](../Docs/Screens.md)

## Run the studio

Use Xcode 26.6 or a compatible Swift 6.3 toolchain with its Metal compiler installed. Open `CaramelLab.xcodeproj` and select the CaramelLab scheme. For an upgrade, keep the original team and bundle identifier. Use a distinct identifier for a separate development install. The deployment targets are iOS and iPadOS 17 and macOS 14.

From this directory, choose the Release build for your platform.

```sh
Tools/build.sh mac
Tools/build.sh ios
Tools/build.sh simulator
```

The Mac executable is `.xcode/Build/Products/Release/CaramelLab.app/Contents/MacOS/CaramelLab`. The ARM64 device build is `.xcode/DeviceBuild/Release-iphoneos/CaramelLab.app`. Set `TEAM_ID` and optionally `BUNDLE_ID` for a signed device build. The device build script targets the installed iPhoneOS SDK directly and uses the shared asset catalog with standard, dark and tinted icons. It does not require a running simulator. The third command builds an unsigned Apple silicon simulator app under `.xcode/SimBuild/Release-iphonesimulator`. Use Simulator for interface checks. Use hardware for MLX measurements.

Asset compilation requires an installed iOS simulator runtime that Xcode recognizes. When the 26.5.1 SDK (23F81a) is missing its matching runtime and the 26.5 image (23F73) is ready, the mobile build helper can temporarily pair them through `simctl`. This is a per-user setting while the build runs. The helper respects existing overrides and restores the default when it exits. After an uncatchable interruption, inspect `xcrun simctl runtime match list` and clear a leftover temporary pairing with `xcrun simctl runtime match set iphoneos26.5 --default`.

- In **Models**, import the folder that contains `manifest.json`. The app copies only the required assets, verifies each SHA-256 digest and installs the package atomically. A matching digest detects damage, so use packages from a trusted source. Removing an entry leaves its original import source untouched.
- In **Studio**, tap the script title to browse 32 editable scripts. Search by text or category, move through the dial, then choose **Use script** or **Use draft**. Edits are held in memory for this session. The first 16 are [longer voice notes, outtakes, quiet moments and stories](../Reports/LongScripts.md) of 78–153 words. The remaining 16 are quick tests for conversation, expression, names and numbers, and narration. Use **Preview first line** for a short sample, or **Generate speech** for every line. **Add cue** appends hesitations, written laughter or pause marks. Laughter is expressive text and can vary with model, voice and seed. It has no dedicated control token. Select a different model at the top to rerun the same script and settings. After two consecutive takes with identical settings and different models, tap **Blind test these takes**. The app keeps the seed fixed when you change scripts or models.
- Choose **Smooth**, **Adaptive** or **Immediate**. Smooth (iPhone and iPad default) finishes the WAV before playback. Adaptive (Mac default) estimates the required buffer from actual chunk arrivals, beats, word count and requested pauses. On slow requests it can wait for the entire WAV. If it runs dry, it waits for up to 960 ms of audio or the final tail before restarting. Immediate begins with the first chunk and can stutter. The benchmark suites keep raw streaming separate from these user-facing choices.
- Select **Prepare voice** to load the model and warm the current voice and step count in advance. Changing any of those can require new preparation. Cold tests never call this control. **Flow steps** offers Reference (7 Live, 16 Narration), Fast (5, 10) and Sprint (4, 8). The last two are experiments that can lose words. Use identical text, tone, voice and seed to compare two schedules or two models blind. Judge wording, rhythm, expression and glitches separately.
- On the preloaded iPhone, **Compare** offers nine randomized comparisons of native Mac recordings with the original. Select a model and clip, then tap **Shuffle and compare**. The original weights are unnecessary for this feature. The two takes you create yourself in Studio are generated on the active device.
- In **Studio**, choose a model, voice, tone and seed. Reference uses seven Live steps or sixteen Narration steps. Newlines preserve the intended phrases. Oversized lines split into shorter segments with independent state. The seed advances with each phrase. Both generate an initial 160 ms chunk. When the take is ready, play, pause, drag across its waveform, or share the WAV. The peaks summarize the full recording. Playback position follows rendered audio. A live take can be stopped but cannot yet be scrubbed. The WAV is 24-bit, 48 kHz mono. A soft knee limits Studio peaks above 0.98. The report measures incoming PCM before protection. A capped, silent or interrupted take is withheld. Each completed Studio take has a JSON sidecar containing the script hash, model hash, voice, timing, schedule, seed and segment records. The sidecar omits the typed script. The WAV itself contains the spoken content.
- In **Compare**, select two 48 kHz mono WAV files, each 0.4–120 seconds. Choose alternate takes of the same prompt and speaker. Playback randomizes the assignment and matches gated K-weighted loudness, targeting −20 LUFS with a common gain reduction for peak headroom. The sample-peak limit is −1 dBFS. File names are revealed only after hearing both clips and voting. Share the resulting JSON to retain the randomized assignment.
- In **Benchmarks**, run a quick check, full suite or ten-minute sustained run. Keep the app in the foreground and leave the audio route unchanged. Benchmark playback is muted after counting actual render demand. Saved JSON is available from each result.

The library lives under Application Support/CaramelLab on Mac and Documents on iOS. A Mac launcher can override the root with `CARAMEL_LAB_HOME`. The library scans direct children of `Models` named after their manifest ID. The app stores exports in `Audio`, `Votes` and `Benchmarks`. User files and model packages are separate from the application binary.

## Run the paired-device helper

From the project root, double-click **Run device benchmarks.command** to launch a quick Balanced-5 check on each available target. The helper only runs when explicitly started. It does not wait in the background or schedule future jobs. Connect, unlock and trust the iPhone 15 Plus or 11-inch M1 iPad Pro with Developer Mode enabled.

The wrapper accepts terminal options. Preview the chosen devices and packages first, then use the command that fits your test.

```sh
./"Run device benchmarks.command" --dry-run
./"Run device benchmarks.command" --target iphone --suite quick
./"Run device benchmarks.command" --target iphone --installed-models --model Balanced-4D --suite playback --script long --playback adaptive
./"Run device benchmarks.command" --target iphone --installed-models --model Balanced-4D --no-install --suite playback --script narration-male --playback adaptive
./"Run device benchmarks.command" --target ipad --model Balanced-4DPlus --suite profile
./"Run device benchmarks.command" --target ipad --suite campaign --model Lite-Adaptive --model Balanced-5
./"Run device benchmarks.command" --target both --suite campaign --all-models
```

- `--target auto` is the default. It skips unavailable hardware. `--target both` requires both devices to be ready at the start. Automatic discovery accepts uniquely paired physical iPhone15,5 and iPad13,4 devices. It checks the current unlock state before installing, replacing the staging folder or launching each job. It stops if the identity changes or the lock state cannot be verified.
- `--suite campaign` performs a full test and a ten-minute soak per model and device. Both are required by the mobile rankings. The quick check is a shorter functional test. Individual timing stages are `cold`, `full` and `soak`. A campaign for every package can take many hours. Leave the selected devices powered and available.
- [Test iPhone playback.command](../Test%20iPhone%20playback.command) runs `--suite playback-check` against the imported Balanced-4D package. It installs the current app once and runs the raw quick suite followed by Coffee, both Narration voices and Wrong car using Adaptive. Use `./"Run device benchmarks.command" --target ipad --model Balanced-4D --suite playback-check` to stage the model and repeat on iPad. All runs are explicit and stop if the device is unavailable.
- `--suite playback` renders a muted Studio take with `--script coffee`, `long` (Wrong car), `narration-female` or `narration-male`. Both Narration checks use the quick suite’s first Narration prompt and seed 697. Select `--playback adaptive`, `buffered` or `raw`. The report includes any observed underruns. The two narration trials validate voice, prompt, seed and step count. Use `--installed-models` for already imported packages to skip staging. `--no-install` also skips the app update, so use it only after installing this build.
- `--suite profile` separates prefill, flow, autoregressive and vocoder time with extra GPU waits. Keep it separate from ordinary timing. `--schedule reference` is the default. `fast` and `sprint` are excluded from release rankings. The experimental package is available explicitly via `--model Balanced-4DPlus`.
- Repeat `--model` with IDs from `Reports/models.json`. Use `--all-models` to include the original and all listed variants. By default the helper stages one model at a time, and both parts of a campaign reuse the same package. The staging copy is separate from the Studio library.
- By default, the helper builds and signs once, installs the app on each selected device, and launches the requested tests. It infers the team ID from a unique valid Apple Development certificate. Set `TEAM_ID` to select a team explicitly. Use `--no-install` if the app is already installed. Supply `--bundle` only for a custom Caramel Lab identifier.
- `--dry-run` inspects packages, pairing, lock state and signing availability. It never builds, installs, transfers files or starts a benchmark. Run the offline helper tests with `python3 -B CaramelLab/Tools/test_campaign.py` from the project root.
- Each new report is kept in `Benchmarks/iPhone` or `Benchmarks/iPad`. Rebuild the current rankings with `python3 Reports/rank.py` from the project root after collecting reports.

## Manual physical-device campaign

Connect and unlock a trusted device with Developer Mode enabled. Use `xcrun devicectl list devices` to obtain its identifier. From this directory, run the following with your device and signing team.

```sh
python3 Tools/device.py --device "$DEVICE" --install --team "$TEAM_ID" \
  --model ../Models/Balanced/Balanced-5 --suite full --out ../Benchmarks/iPhone
```

Use a separate output directory for the iPad. Omit `--install` to reuse an installed build. Pass `--model` repeatedly to stage multiple packages in sequence. Only the app's dedicated `Documents/Incoming` staging directory is replaced between models. The script leaves previously imported models, recordings, votes and reports intact. It relaunches only this app, verifies the job and model-manifest hashes, and exports JSON and CSV. A devices-only run must not be credited to the Mac or a simulator.

| Suite | Fresh app launches via the script | Measured work |
| --- | ---: | --- |
| cold | 3 | One initial request each |
| quick | 1 | Initial request, two warm-ups and four timed utterances |
| full | 3 | Two cold-only launches followed by a fresh full run with its own first request, two warm-ups and 96 timed utterances |
| soak | 1 | First request and warm-ups followed by at least 600 seconds of live requests |

For full tests the app takes 12 prompts per mode from the bundled evaluation corpus, round-robin by sorted category and then corpus order. Each prompt runs with both voices and seeds 697 and 2026. The protocol 2 schedule introduced with build 5 starts with a 160 ms chunk, then generally uses 320 ms chunks and possible 160 ms tails. It uses Studio’s single-take segmentation for narration and authored lines. Earlier 320 ms opening results stay separate. The on-screen benchmark button reloads the model in the same process. Use the command-line campaign for fresh-process memory peaks. OS file caches may stay warm across launches.

## Automation and results

Every automated job requires the environment variables `CARAMEL_JOB` (unique letters, digits, underscores and hyphens), `CARAMEL_MODEL` (manifest ID) and `CARAMEL_SUITE`. On Mac, `CARAMEL_MODEL_PATH` selects a package directly and `CARAMEL_EXIT=1` exits after the completion marker is written.

```sh
CARAMEL_LAB_HOME="$PWD/.runs" CARAMEL_MODEL_PATH="$PWD/../Models/Balanced/Balanced-5" \
  CARAMEL_JOB="mac-$(date +%s)" CARAMEL_MODEL=Balanced-5 CARAMEL_SUITE=quick CARAMEL_EXIT=1 \
  .xcode/Build/Products/Release/CaramelLab.app/Contents/MacOS/CaramelLab
```

Each `Benchmarks/<job>/report.json` records device and OS, model bytes, model and corpus hashes, thermal state, load time, fresh-process status, process peak, failures, cancellation timings and per-utterance observations. The app rewrites the report atomically after each request. An interrupted process may leave a partial report with status `running`. The separate `finished.json` marker identifies the final job status. A failed import can produce only the marker.

- `first_pcm_ms` measures request to first generated PCM. `first_render_ms` measures the first render callback consuming PCM. `speech_onset_ms` estimates the first sample above −60 dBFS at the render callback. `estimated_audible_ms` adds audio setup and reported output route latency to render-based speech onset, including the first above-threshold sample offset. Studio’s `request_to_audible_ms` includes any model load and preceding request work as well. These are estimates. No microphone is used.
- `rtf` is elapsed generation time divided by audio duration. It excludes post-generation playback drain. Lower is faster. The player uses a bounded 45-second ring. Queue backpressure can affect unusually long, fast generations. `chunk_ready_ms` contains each cumulative chunk timestamp.
- `underruns` and `underrun_ms` count empty render demand between real chunks. Initial silence and post-playback drain are excluded. `minimum_cushion_ms` is the smallest queued duration immediately before a subsequent write. `render_stop_ms` measures cancellation to the first muted callback, separate from the actor cancellation return time.
- `cap_hit` flags a model that reached the generation limit. The report retains failures, silent output and truncated clips. `soak_seconds` is elapsed sustained-run time, excluding warm-ups and cancellation.
- `process_peak_bytes` is the process lifetime high-water mark. `mlx_peak_bytes` is the MLX allocator peak for that request. They overlap and must not be added. A zero `available_bytes` can mean the OS headroom API is unavailable. The dashboard uses linearly interpolated percentiles and suppresses p95 below 20 complete observations. Detailed quality scoring and power profiling remain separate from these timing runs.

Test the native PCM queue independently with `mkdir -p .logs && xcrun clang -std=gnu11 -Wall -Wextra App/AudioRing.c Tools/TestRing.c -o .logs/test-ring && .logs/test-ring`.

Caramel-2 is © 2026 Cloudy Softwares Inc. See the included Apache 2.0 LICENSE and NOTICE. Caramel Lab uses modified inference code and supports derivative quantized model packages.
