![Caramel Lab](../Brand/Headers/caramel-lab.svg)

# Caramel Lab 1.0 · Build 6

The app still uses `studio.caramel.local.Lab`. The signing team, model IDs, eight-file package layout, data locations, voices, synthesis engine, schedules and protocol 2 benchmark records carry forward. The name in the Dock and on the Home Screen is **Caramel Lab**. The publisher is **Bits & Breath**.

## What was verified

| Area | Result |
|---|---|
| Native apps | Built Release for Apple silicon Mac, iPhoneOS and Simulator. Verified the Mac signature and the development signature of the universal iPhone/iPad app. Checked compiled color channels, names, fonts, samples and notices. All 48 tested foreground and background combinations met the contrast checks. |
| Compatibility | Verified the 19 frozen packages and separate Core 4D Plus manifest. Checked known, modified and unknown identities. Package IDs, script text, cold-start rules, corpus and data locations remain stable. |
| Studio | The 16 CaramelKit tests passed. The Studio tests covered all 32 drafts, undo, peak pooling, seeking, Stop, anonymous comparison, vote gating and error privacy. Hash checks covered three iPhone samples and 12 Mac references. |
| Simulator | Captured the first launch on an iPhone 15 Plus and an 11-inch iPad Pro (M5) with iOS 26.5. Reinstalled a Build 6 test copy over a Build 6 Release copy on each. Four model manifests, one WAV and test files in Votes and Benchmarks were byte-identical afterwards. Also checked Studio at 320, 375, 507 and 1,210 points in a simulator test host, including the second accessibility text size at 375 points. [View the screens](../Docs/Screens.md). |
| Offline reports | Checked the extracted HTML locally in Chrome at 360 and 1,360 pixels, including theme selection, switching sources and playback. Checked CSV cells against the embedded measurements, model and media digests, 76 lossless round trips, 81 pairings and 58 embedded clips. |
| Physical devices | The iPhone 15 Plus and 11-inch iPad Pro (3rd generation) were unavailable. A physical upgrade from an older build and on-device performance remain unverified. The simulator tests do not establish mobile latency, memory use or power consumption. |

## Packaged Mac player

The [Build 6 player run](build-6-player.json) used the packaged Release executable and Core 4D. On the complete run, all six muted previews matched the [Build 5 PCM hashes](player-smoke.json). They finished with zero buffer underruns, clipped samples or length caps. These are individual observations. The estimated audible time includes startup buffering and output latency. The visible Studio test below also counts work before the engine request.

| Script and playback | First PCM | Estimated audible | Generation |
|---|---:|---:|---:|
| Coffee break · Smooth | 130 ms | 1,382 ms | 1,063 ms |
| Coffee break · Adaptive | 131 ms | 556 ms | 1,129 ms |
| Coffee break · Immediate | 123 ms | 433 ms | 1,085 ms |
| Narration · Female · Adaptive | 242 ms | 1,937 ms | 6,225 ms |
| Narration · Male · Adaptive | 248 ms | 2,749 ms | 5,834 ms |
| Wrong car · Adaptive | 182 ms | 992 ms | 22,042 ms |

### Raw streaming stress tests

The unprofiled Quick suite ran in a nominal thermal state. Its four Live requests played without gaps. Three narration requests including warm-up had five underruns in total. The worst request stalled for 149 ms in total. The [Build 5 Quick suite](player-smoke.json) had three underruns across the same narration requests.

The thermal state changed from nominal to fair during the female Adaptive narration preview. The subsequent Profile suite, which also instruments the engine stages, recorded 51 raw underruns. Three of four Live requests had one each. All three narration requests had 16 each and lost 1.40–2.54 seconds per request to stalls. These observations include warm-up. Thermal state, system load and profiling overhead confound comparisons. The test shows why raw streaming is unsuitable as a playback default. It cannot isolate a change in model speed.

An earlier run under load stopped during the Immediate Coffee preview. Its temporary library was removed before the cause could be identified. The complete retry and the final packaged build both passed. The table and binary digest refer to the final build.

## Matched Studio runs on Mac

### Final Build 6 measurements

The [startup fix](https://github.com/Saransh-Sharma/caramelCuts/commit/4e790c2) starts a loaded engine before updating the editor. The final 20 Coffee takes and one Wrong car take **matched every Build 5 PCM sample** with **zero Adaptive underruns**. The test also stopped a new take immediately and after 450 ms. Both trials preserved the previous WAV, sidecar and library contents. The second Stop tested generation in progress, before the estimated audible start of the long passage.

| Measurement | Build 5 | Build 6 final |
|---|---:|---:|
| Coffee, median wait before audio setup | 38 ms | 0.07 ms |
| Coffee, median time to first PCM | 107 ms | 101 ms |
| Coffee, p95 time to first PCM | 141 ms | 161 ms |
| Coffee, median estimated request-to-audible | 456 ms | 419 ms |
| Coffee, p95 estimated request-to-audible | 496 ms | 504 ms |
| Coffee, median synthesis seconds per audio second | 0.363 | 0.368 |
| Coffee, median process peak | 1,529 MB | 1,547 MB |
| Wrong car, estimated request-to-audible | 838 ms | 801 ms |
| Wrong car, process peak | 1,544 MB | 1,576 MB |

The final pass reuses the nominal-state Build 5 captures from the reverse-order test below. A new Build 6 run also reported nominal thermal state throughout. The median wait before audio setup fell from 314 ms in the first nominal Build 6 pass to 0.07 ms. First PCM measures the engine after setup. Request-to-audible also includes scheduling, buffering, the start of speech and output latency. These are separate intervals.

The short-take median improved, but p95 audible latency was 8 ms higher than Build 5. Peak process memory rose by 18.3 MB for Coffee and 32.6 MB for Wrong car. There is only one long take in each pass. The data supports a shorter startup path on this Mac. It cannot establish a general synthesis speedup or a mobile ranking.

### How the problem was found

The first two passes produced **identical PCM for all 42 matched takes**. Adaptive playback finished without a gap in either build. The comparison used Core 4D on one Mac.

The [captured summary](build-6-studio.json) records 20 warm Coffee runs and one 31.04-second Wrong car run in each visible app per pass. Both used the same Release engine objects, model hash, voice, seed, Reference schedule, output rate and render queue, with audio muted at output.

### First pass under load, before the startup fix

The reported thermal state was fair throughout this pass. Build 5 ran first and system load fell during the sequence. The timing differences cannot be attributed to the interface. The last clock formatting, keyboard shortcut and import-message edits came after this comparison.

| Measurement | Build 5 | Build 6 |
|---|---:|---:|
| Coffee, median time to first PCM | 285 ms | 227 ms |
| Coffee, p95 time to first PCM | 476 ms | 330 ms |
| Coffee, median estimated request-to-audible | 3,788 ms | 2,173 ms |
| Coffee, median synthesis seconds per audio second | 1.371 | 1.053 |
| Coffee, median process peak | 1,550 MB | 1,580 MB |
| Wrong car, estimated request-to-audible | 20.70 s | 11.37 s |
| Wrong car, process peak | 1,553 MB | 1,610 MB |

**Remaining risks.** Audio can take several seconds to begin even when PCM arrives quickly. Adaptive mode reserves audio to avoid a gap. The extra 56.4 MB of peak process memory on the long take warrants repeat measurements under stable load and on mobile. Process peak includes the model, UI and runtime allocations. The run does not isolate their individual contributions.

### Reverse order under lighter load, before the startup fix

This time Build 6 ran first. Both builds reported nominal thermal state throughout. The short-take median synthesis speed was the same to three decimal places. However, the redesigned Studio added a variable wait before starting the audio pipeline.

| Measurement | Build 5 | Build 6 before startup fix |
|---|---:|---:|
| Coffee, median time to first PCM | 107 ms | 106 ms |
| Coffee, p95 time to first PCM | 141 ms | 111 ms |
| Coffee, median estimated request-to-audible | 456 ms | 777 ms |
| Coffee, p95 estimated request-to-audible | 496 ms | 1,051 ms |
| Coffee, median synthesis seconds per audio second | 0.363 | 0.363 |
| Coffee, median process peak | 1,529 MB | 1,543 MB |
| Wrong car, estimated request-to-audible | 838 ms | 835 ms |
| Wrong car, process peak | 1,544 MB | 1,568 MB |

## What stays on this Mac

The publisher snapshot comes from [the last build 5 revision](https://github.com/Saransh-Sharma/caramelCuts/commit/291db5908f9c6caa94c5f4d5a98428b8eeaa715f). The local study has its own partial results. Live summaries continue to update from the verified scoring cache. With the matching WAVs, the full listening archive contains 407 dashboard recordings. The repository and curated ZIP contain 103. Each also includes the two upstream examples and the separate blind page.

Keep the original WAV and its JSON sidecar together. Voice recordings can reveal the spoken content even when a sidecar contains only a text hash. Neither models nor private takes belong in a source archive.

## Repeat the checks

Build and package locally as described in [the project guide](../README.md). Use a separate, writable test library. Keep an older baseline available before changing build numbers. The automated player stays muted and the visible-window test uses two temporary copies of the application.

```sh
.venv/bin/python Tests/check_brand.py --app Build/CaramelLab.app --app Build/iOS/CaramelLab.app
.venv/bin/python Tests/check_report.py
.venv/bin/python Tests/check_player.py --long --profile \
  --baseline Reports/player-smoke.json --output .cache/player-6.json
CaramelLab/Tools/test_studio.sh
python3 Tests/studio_regression.py prepare
python3 Tests/studio_regression.py build
python3 Tests/studio_regression.py run --model Models/Balanced/Balanced-4D
python3 Tests/studio_regression.py report
```

Use a Git checkout with the build 5 history for the visible-window test. Start clean runs with a new `--name`. Keep the window visible and the audio route fixed. A foreground interruption makes that pass incomplete. The [build 5 study](Quality-Performance.md) remains a historical record.

## Upgrade and recovery

1. Record the installed build and selected package, verify the manifests and back up test copies of the Audio, Benchmarks and Votes directories. Preserve the existing signing identity.
2. Install in place. Confirm that a returning library opens directly in Studio and that previous takes, reports, votes and selected package remain. Check the first-use sheet with a separate empty library.
3. On each device, run a short and long take, play, pause, seek, stop, vote in a blind comparison, export a WAV and a test report, and re-open the library. Repeat with larger type, Reduce Motion, VoiceOver, the keyboard and narrow windows. Run the physical protocol separately under stable thermal conditions.
4. To roll back, retain user data and rebuild the prior app sources under the same bundle ID and team with a higher build number. Restore the matching report templates and frozen inputs together. Never replace a model directory to change an edition label.
