![CaramelKit by Bits & Breath](../Brand/Headers/caramelkit.svg)

# CaramelKit by Bits & Breath

[Bits & Breath](../README.md) · [Model catalog](../Reports/Models/README.md) · [Evidence](../Reports/Rankings.md)

CaramelKit runs Cloudy’s English Caramel-2 model locally on Apple silicon with MLX Swift. The package targets iOS and iPadOS 17 or newer and macOS 14 or newer. Those are build targets. Actual speed and memory limits depend on the device, model and workload.

## Build on a Mac

Use Xcode with Swift 6.3 and the Metal toolchain. Verify it with `xcrun -sdk iphoneos metal -v`. If Xcode reports the Metal component is missing, run `xcodebuild -downloadComponent MetalToolchain`. Xcode builds the Metal library and copies the package resources.

From the repository root, run

```sh
cd CaramelKit
xcodebuild -scheme CaramelCLI -configuration Release \
  -destination 'platform=macOS,arch=arm64' -derivedDataPath .xcode build
.xcode/Build/Products/Release/CaramelCLI ../Models/Balanced/Balanced-4 \
  "One moment. <p:500> I think I found it." \
  --voice female --tone thinking --steps 7 --seed 697 --repeat 2 --out sample.wav
xcodebuild test -scheme CaramelKit-Package -configuration Debug \
  -destination 'platform=macOS,arch=arm64' -derivedDataPath .xcode
```

Keep the executable alongside `mlx-swift_Cmlx.bundle` and `CaramelKit_CaramelKit.bundle`. The CLI writes one JSON record per run and saves the first run as a mono IEEE float WAV at 48 kHz. The first run may include Metal compilation. The timing excludes file I/O and playback. Peak memory counts MLX allocations only. The engine caps the process-wide MLX allocation cache at 128 MiB and leaves a smaller existing limit in place. A true `cap_hit` means the model reached its generation limit and may have stopped speaking mid-sentence.

Use `--early` for a first 160 ms PCM chunk or `--narrate` to split long text. The default matches the upstream seven-step, single-take stream with 320 ms chunks. Setting `--steps 16` increases flow iterations for the same one-take pipeline. The Python offline generator separately selects and masters four candidates.

Use `--script` for authored lines or `--narrate` for sentence splitting. Add `--early` to reproduce the app’s initial chunk size. Each JSON row includes `chunk_frames`, cumulative arrival times, a retrospective minimum startup delay and per-segment frame counts, token counts, seeds and limit flags. Read `await engine.lastSegments` after the stream finishes. Apply `--profile` only in a separate diagnostic pass. Synchronizing Metal at stage boundaries changes timing. Swift callers pass `profile: true` and read `await engine.lastStageProfile`. Keep `CARAMEL_LOCAL_READOUT` and `CARAMEL_COMPILE_VOCODER` unset for reproducible checks. They enable experimental numeric and compilation paths.

## Long conversational scripts

Use `await engine.readScript(text: script, voice: "caramel-2-female", tone: "happy", seed: 697, steps: 7)` to keep conversational phrases intact. Each nonempty line gets its own generation state with a deterministic seed offset. Put laughter, false starts and pauses on the same line as the surrounding words. Long lines split at a maximum of 32 words or 240 characters. The [script collection](../CaramelLab/LongScripts.json) contains both voices and all three supported pause marks.

Call `try CaramelEngine.speechSegments(script, mode: .script)` to preview validated beats, or use `.narration` and `.live` for the other modes. The engine validates and tokenizes each complete submission before emitting it. Unsupported pause markup, hidden control characters, empty or symbol-only phrases, overlong words in split modes and prompts above 32,768 UTF-8 bytes per segment produce an error. The splitter preserves words and protects abbreviations, decimals, URLs and times. It never guesses a spoken expansion. A Latin-script check cannot guarantee English pronunciation.

A known internal join gets a 96-sample linear taper on each side, with no added silence. For externally streamed clauses, an already delivered clause cannot be changed. Only the incoming edge is tapered there. A generation limit stops a script or narration with an error and leaves the stopped segment in the diagnostics. A single live request exposes `lastRunHitLimit`. Discard incomplete files on an error or cancellation. Validate the flag before publishing single takes.

## Integrate

Add CaramelKit as a local Swift package in Xcode. Link the CaramelKit product. Open a single intact model directory containing config, tokenizer, manifest, voice profiles, acoustic weights and vocoder. The original unmodified upstream checkpoint may omit its manifest. Once downloaded, model loading and synthesis require no network access. Verify downloaded files against trusted SHA-256 checksums before loading them.

```swift
import CaramelKit

let engine = try await Task.detached {
    try CaramelEngine(modelDirectory: localModelDirectory)
}.value

let audio = await engine.stream(
    text: "Wait, I... I remember this.",
    voice: "caramel-2-male", tone: "happy", seed: 697, steps: 7,
    earlyFirstChunk: true
)
for try await samples in audio {
    try await playback.write(samples)
}
let reachedLimit = await engine.lastRunHitLimit
```

Here `localModelDirectory` is a file URL and `playback.write` is the app’s PCM sink. See CaramelLab for the audio render queue. Keep heavy initialization off the main actor. Reuse the engine for subsequent requests. Each new request cancels the preceding generation. Call `await engine.cancel()` to stop inference and flush the app’s audio queue separately. If the consumer is slow, generation waits after four queued PCM chunks, retaining the pending chunk until it can be delivered.

Use `engine.narrate(text:)` for long prose. It splits English sentences and subdivides long sentences at clause or word boundaries. Each segment gets fresh KV and convolution state, with the seed incremented by the segment index. For incremental text, pass an `AsyncStream<String>` into `engine.narrate(clauses:)`. Yield complete committed phrases and finish the input stream after the last phrase. Buffer incoming fragments upstream so revisions to partially received words do not get spoken twice.

Both English voices and six tones are listed in `CaramelEngine.voices` and `CaramelEngine.tones`. Pause hints are `<p:200>`, `<p:500>` and `<p:900>`. They do not guarantee exact silence lengths.

## Reproducibility

The packed loader runs MLX affine quantized matrix multiplies and looks up selected embedding rows only. Voice prefixes, the autoregressive decoder and the flow model use BF16. The causal vocoder uses FP32 activations, overlap-add upsampling and persistent convolution history. A shared 341 KiB package resource stores reference trigonometric values for the first 512 rotary positions and the 5, 7, 10 and 16-step schedules. Rebuild it from the project root with `.venv/bin/python CaramelKit/Tools/make_tables.py`. The resource contains no learned weights.

For a fixed-noise comparison, pass `--noise fixture.safetensors` with a tensor named `noise` of shape `[cap, 1, 4, 64]` matching Python’s CaramelEngine._prepare_prefix. Different Metal builds and hardware can diverge numerically over successive autoregressive patches. Compare duration, stop status, speech accuracy and listening samples alongside waveform statistics. Tokenizer and packed inference tests are enabled when the original tokenizer and Balanced-4 model are present at the project’s standard paths.

Adapted from [Cloudy’s Caramel-2](https://github.com/naklecha/caramel-2) under Apache 2.0. The project contains the upstream [license](../LICENSE) and [notices](../NOTICE).

After both the Python pilot and native Mac benchmarks finish, run the following from the project root to compare matched first-run recordings without loading the models again.

```sh
.venv/bin/python CaramelKit/Tools/check_parity.py --output Reports/native-parity.json
```

The checker verifies the model checksum, prompt ID, seed, tone, step count, duration and sample format. It distinguishes the Python pilot’s runaway safety cutoff from a natural stop. Correlations describe the overlapping samples only. The first-patch tolerance accounts for PCM24 rounding and clipping.
