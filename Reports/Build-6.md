![Caramel Lab](../Brand/Headers/caramel-lab.svg)

# Caramel Lab 1.0 · Build 6

The app still uses `studio.caramel.local.Lab`. The signing team, model IDs, eight-file package layout, data locations, voices, synthesis engine, schedules and protocol 2 benchmark records carry forward. The name in the Dock and on the Home Screen is **Caramel Lab**. The publisher is **Bits & Breath**.

## Verification scope

| Area | Check |
|---|---|
| App bundles | Mac, iPhoneOS and Simulator Release builds. Verify the signature of the Mac and development-signed universal iPhone/iPad app. Inspect the compiled catalog's actual channels in both appearances, the displayed name, bundle ID, local fonts, samples and notices. |
| Compatibility | Recheck all 19 frozen packages and the separate Core 4D Plus manifest. The 32 script texts, import folders and benchmark corpus remain unchanged. Search and controls use edition labels. Commands and machine-readable reports retain package IDs. |
| Audio | Verify the three iPhone examples and 12 Mac reference hashes. Exercise long-take peak pooling, seeking, cancellation and waveform progress. Check a pair’s WAV digest before attributing its source after a vote. |
| Listening | Open an extracted archive without a server, try both appearances, switch sources and play both sides. Verify all CSV cells against the embedded measurement rows, all model and audio digests, all 81 pairings and all 58 embedded clips. |
| Hardware | The physical iPhone 15 Plus and 11-inch iPad Pro were unavailable during this check. Installation, in-place upgrade and on-device performance remain open. Simulator screenshots cannot establish mobile speed or memory limits. |

## Packaged Mac player

The [Build 6 player run](build-6-player.json) used the packaged Release executable and Core 4D. On the complete run, all six muted previews matched the [Build 5 PCM hashes](player-smoke.json). They finished with zero buffer underruns, clipped samples or length caps. These are individual observations. The estimated audible time includes startup buffering and output latency. The visible Studio test below also counts work before the engine request.

| Script and playback | First PCM | Estimated audible | Generation |
|---|---:|---:|---:|
| Coffee break · Buffered | 110 ms | 1,284 ms | 990 ms |
| Coffee break · Adaptive | 117 ms | 519 ms | 997 ms |
| Coffee break · Immediate | 118 ms | 402 ms | 991 ms |
| Narration · Female · Adaptive | 157 ms | 712 ms | 3,941 ms |
| Narration · Male · Adaptive | 164 ms | 710 ms | 3,689 ms |
| Wrong car · Adaptive | 124 ms | 684 ms | 10,765 ms |

An earlier run under load stopped during the Immediate Coffee preview. The temporary library had already been removed, so the cause is unknown. The table shows the complete retry. Keep Adaptive selected for uninterrupted narration. Both Quick and Profile intentionally use raw playback. Each recorded a gap in all three narration observations, including the warm-up, as in Build 5. Build 6 gaps lasted 53–75 ms. Live observations had no gaps. A successful protocol check alone does not certify smooth playback.

## Matched Studio runs on Mac

Both builds produced **identical PCM for all 21 matched takes**. Adaptive playback finished without a gap in either build. This test covers Core 4D on one Mac. It does not establish a mobile ranking.

The [captured summary](build-6-studio.json) records 20 warm Coffee runs and one 31.04-second Wrong car run in each visible app. Both used the same Release engine objects, model hash, voice, seed, Reference schedule, output rate and render queue, with audio muted at output. The reported thermal state was fair throughout. Build 5 ran first and system load fell during the sequence. The timing differences cannot be attributed to the interface. The last clock formatting, keyboard shortcut and import-message edits came after this comparison.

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
