# The Listening Bench · Offline playback replay

The table estimates when playback could start and how much silence the queue would insert using archived iPhone 15 Plus chunk arrivals. These are simulations in seconds. They do not measure a new app build or audible output on a phone. The first seven requests used Balanced-4D.

**Wrong car** could start after 11.991–18.225 seconds with adaptive buffering, compared with 42.011 seconds for full buffering. The adaptive simulation had no queue starvation on 11 of 11 traces across every tested layout. The two warm live traces both needed more than half a second of startup delay even with perfect knowledge of future arrivals.

| Archived trace | Audio | Immediate start | Immediate gaps | Adaptive start | Adaptive gaps | Full start | Earliest gap-free start |
|---|---:|---:|---:|---:|---:|---:|---:|
| [First · live · female](../Benchmarks/iPhone/first-4d-quick-b2/report.json) | 3.04 | 7.860 | 0.138 | 9.239 | 0.000 | 10.846 | 7.998 |
| [Warmup · live · female](../Benchmarks/iPhone/first-4d-quick-b2/report.json) | 3.04 | 0.442 | 0.107 | 1.430 | 0.000 | 3.286 | 0.549 |
| [Warmup · narration · male](../Benchmarks/iPhone/first-4d-quick-b2/report.json) | 8.96 | 0.878 | 12.711 | 19.782 | 0.000 | 22.232 | 13.589 |
| [Warm · live · female](../Benchmarks/iPhone/first-4d-quick-b2/report.json) | 3.04 | 0.451 | 0.433 | 2.303 | 0.000 | 3.642 | 0.884 |
| [Warm · narration · female](../Benchmarks/iPhone/first-4d-quick-b2/report.json) | 7.20 | 0.851 | 10.744 | 18.636 | 0.000 | 18.636 | 11.595 |
| [Warm · live · male](../Benchmarks/iPhone/first-4d-quick-b2/report.json) | 3.36 | 0.423 | 0.634 | 2.746 | 0.000 | 4.148 | 1.057 |
| [Warm · narration · male](../Benchmarks/iPhone/first-4d-quick-b2/report.json) | 8.96 | 0.852 | 14.488 | 22.175 | 0.000 | 23.982 | 15.340 |
| [Coffee · Balanced-4D](../Benchmarks/iPhone/script-balanced-4d-b3/preview.json) | 2.40 | 0.231 | 0.287 | 1.558 | 0.000 | 2.600 | 0.517 |
| [Coffee · Balanced-5](../Benchmarks/iPhone/script-balanced-5-b3/preview.json) | 2.72 | 0.701 | 0.988 | 3.612 | 0.000 | 4.091 | 1.689 |
| [Coffee · Lite-Adaptive](../Benchmarks/iPhone/script-lite-adaptive-b3/preview.json) | 2.72 | 3.578 | 0.794 | 5.421 | 0.000 | 6.776 | 4.373 |
| [Wrong car · Balanced-4D](../Benchmarks/iPhone/wrong-car-b4/preview.json) | 35.84 | 0.737 | 5.592–5.871 | 11.991–18.225 | 0.000 | 42.011 | 6.329–6.608 |

Full buffering starts at generation completion and has zero simulated gaps. The last column uses future knowledge of every chunk. It gives the earliest continuous start possible if all timing were known in advance. Adaptive playback only sees the chunks already delivered.

## How to read the estimates

- The clock starts at inference. A gate can release as soon as a whole chunk arrives. PCM drains continuously at 48 kHz. Gaps are the total inserted silence between chunks. Model loading, audio session setup, WAV finalization, render scheduling, device latency and leading silence are excluded. Actual callbacks consume audio in blocks, so measured gaps can differ.
- The replay runs the app's C startup policy. It estimates duration from 120 words per minute, explicit pauses and 320 ms per beat. It reserves extra audio for timing variation and rising generation costs. After starvation it waits for 960 ms of PCM or generation completion. All takes fit the 45-second queue.
- The historical quick suite used 320 ms blocks and an optional last 160 ms block. Its narration came from one decoder stream. The playback prior counts two sentences. Changing synthesis or segmentation could change the arrivals.
- Coffee uses one 160 ms opening followed by 320 ms blocks. The 2.40 s take has eight blocks. Wrong car has 114 blocks totaling 35.84 s, including four 160 ms blocks. The historical Studio mode fixes the opening at 160 ms. The ranges cover all 234,136 placements of the three other short blocks. This conservative set can include unlikely beat boundaries. No durations were guessed from arrival gaps.
- Reproduce on macOS with `python3 Benchmarks/replay_startup.py`. The script compiles [AudioRing.c](../CaramelLab/App/AudioRing.c) in a temporary directory. Its SHA-256 prefix for this replay is `1e30dfd44f6c7663`.
