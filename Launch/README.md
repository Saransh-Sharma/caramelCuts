# Still Talking

[![Two microphones in the Bits & Breath studio. Watch Still Talking.](posters/launch-wide.jpg)](https://raw.githubusercontent.com/Saransh-Sharma/caramelCuts/main/Launch/release/launch-wide.mp4)

Bit thinks cancelling the cloud plan will cut him off mid-sentence. Breath flips the switch.

| Film | Widescreen | Vertical | Voices only | Captions |
|---|---|---|---|---|
| **Still Talking** · 55 s | [MP4](https://raw.githubusercontent.com/Saransh-Sharma/caramelCuts/main/Launch/release/launch-wide.mp4) | [MP4](https://raw.githubusercontent.com/Saransh-Sharma/caramelCuts/main/Launch/release/launch-tall.mp4) | [FLAC](https://raw.githubusercontent.com/Saransh-Sharma/caramelCuts/main/Launch/sound/launch-dialogue.flac) | [SRT](sound/launch.srt) · [WebVTT](sound/launch.vtt) |
| **One Tiny Suggestion** · 15 s | [MP4](https://raw.githubusercontent.com/Saransh-Sharma/caramelCuts/main/Launch/release/teaser-wide.mp4) | [MP4](https://raw.githubusercontent.com/Saransh-Sharma/caramelCuts/main/Launch/release/teaser-tall.mp4) | [FLAC](https://raw.githubusercontent.com/Saransh-Sharma/caramelCuts/main/Launch/sound/teaser-dialogue.flac) | [SRT](sound/teaser.srt) · [WebVTT](sound/teaser.vtt) |

**Listen offline.** Open [index.html](index.html) from a local checkout in a browser that supports H.264, AAC and FLAC. Select a line to play from that point. Switch between the two camera layouts and **Voices only** to keep your place. GitHub’s HTML viewer displays source code.

## The performances

Both characters use the stock English voices from one [Caramel Cuts Core 4D](../Reports/Models/Balanced-4D.md) package. The Swift CLI synthesized each line locally on an Apple silicon Mac. The edit uses 27 takes selected from 125 candidates. The two voices were recorded separately. This is a scripted, edited dialogue demo.

| Where to listen | What to listen for |
|---|---|
| [Launch · 00:05.73](voices/clips/L03.flac) | Bit stalls on “Wait…” and hesitates before asking why he can still talk. |
| [Launch · 00:17.98](voices/clips/L07.flac) | Two beats of laughter, then a pause before Bit concedes the point. |
| [Launch · 00:31.21](voices/clips/L14.flac) | Breath delivers the rounding-error comeback. The rhythm section drops away. |
| [Teaser · 00:05.28](voices/clips/T03.flac) | A 200 ms pause token separates the approval from the code review. |
| [Teaser · 00:09.58](voices/clips/T04.flac) | Breath laughs at the impression before answering. |

The [dry mono takes](voices/clips/) preserve the chosen speech at 48 kHz in 24-bit FLAC after removing excess boundary silence. The [recording log](voices/takes.json) contains each prompt, voice, tone, seed, step count, original length, retained sample range and checksum. The [script](voices/dialogue.json) uses caption punctuation. The laughter and hesitations come from Caramel itself. There are no time stretches, pitch shifts or sampled laughs.

The [edit](sound/edit.py) places those takes on a shared sample clock. The dialogue-only prints have light stereo placement, short boundary fades, loudness matching and peak control. The [full launch](sound/launch.flac) and [teaser](sound/teaser.flac) add a short room response, an original score and synthesized effects. The [music and effects stems](sound/stems/) include dialogue ducking before final mastering. Each microphone reacts to its own measured speech envelope.

## What the numbers mean

* [Package sizes](../Brand/catalog.json) are decimal bytes on disk. The original contains 2,390.18 MB and Core 4D contains 948.34 MB, a 60.3% reduction. Both speakers share that package.
* [Caramel Lab Build 6](../Reports/Build-6.md#matched-studio-runs-on-mac) measured a median process peak of 1.55 GB, 101 ms to first PCM after setup and an estimated 419 ms from request to audible speech across 20 warm Coffee takes on an M4 iMac. Adaptive playback recorded zero underruns across 21 takes, including a longer Wrong car passage.
* Those [recorded measurements](../Reports/build-6-studio.json) describe that Mac test. The film lines use different prompts and step counts. The results do not establish mobile latency or the memory required by a particular phone.

## Rebuild the films

Playback needs no developer tools, network, model weights or account. The production toolchain targets Apple silicon macOS. Versions used here include Node 24, HyperFrames 0.10.46, FFmpeg 9 with libx264 and Python 3.12. Node dependencies include an arm64 macOS FFprobe binary. The renderer can also use absolute paths in `HYPERFRAMES_FFMPEG_PATH` and `HYPERFRAMES_FFPROBE_PATH`.

From the repository root, use the checked-in mixes and artwork to build the films.

```sh
cd Launch
npm ci
npx --no-install hyperframes browser ensure
npm run compose
npm run proof
npm run posters
npm run render
npm run verify -- --masters
npm run test:player
```

* `npm run render -- teaser-tall` renders one cut. Adjust `WORKERS` to change the default of three Chrome workers. Each project under `.work/` has its own local fonts, images, audio, and a seekable GSAP timeline.
* [HyperFrames](https://github.com/heygen-com/hyperframes) captures the compositions at 30 fps in 3840 × 2160 or 2160 × 3840. Local masters go to `Build/Launch` at the repository root. The [HD releases](release/) use H.264, 4:2:0 color, stereo 48 kHz AAC and a front-loaded MP4 index. Both resolutions encode audio straight from the lossless mix.
* `npm run verify` decodes every HD frame, checks for blank or frozen shots, measures peak and integrated levels, and compares the decoded audio of each line against the master at zero offset. Add `-- --masters` for 4K. The player test uses Google Chrome or the executable set in `CHROME_PATH`.
* Run `shasum -a 256 -c SHA256SUMS` inside this directory to verify the distributed media. Renders may encode differently with other Chrome versions or hardware.

### Rebuild audio

Run these commands from the repository root in an isolated Python environment.

```sh
python3.12 -m venv Launch/.work/audio
Launch/.work/audio/bin/python -m pip install -r Launch/sound/requirements.txt
Launch/.work/audio/bin/python Launch/voices/produce.py check
Launch/.work/audio/bin/python Launch/sound/mix.py --check --stems
```

To edit the conversation, change the takes or timings, run `mix.py` without flags to write the prints and captions, then run `npm run cues` inside `Launch` to refresh the offline transcript. The `--stems` flag writes local music and effects into `Build/Launch/Stems`.

To synthesize again, first prepare `Models/Balanced/Balanced-4D` and `Build/bin/CaramelCLI` using the [project setup](../README.md). Run `Launch/.work/audio/bin/python Launch/voices/produce.py recreate` to compare each regenerated clip against the stored PCM. Append `--line L07` to check just the laugh. The command writes scratch takes under `.cache/launch` and never replaces the selections. Differences across MLX builds or hardware require review.

### Rebuild the set

The [Rust scene](studio/src/main.rs) uses [FFrames 3D](https://crates.io/crates/fframes_three_d/1.5.1-rc.0) to light and rasterize separate microphone heads, rear assemblies and stands. The [room generator](film/room.rs) draws the booth and walnut desk. Rust with the 2024 edition and FFmpeg are needed only to change this art.

```sh
cd Launch/studio
cargo run --release --locked -- art 2250
cd ../film
./bake.sh
```

The [posters](posters/) use a separate sitting with the same performers. The [brand kit](../Brand/README.md) supplies the marks and OFL-licensed Instrument Serif, Geist and Geist Mono. The two screens come from [Caramel Lab and The Listening Bench](../Docs/Screens.md).

[Caramel-2 by Cloudy](https://cloudy.so/caramel) · [Attribution](../NOTICE) · [License](../LICENSE)
