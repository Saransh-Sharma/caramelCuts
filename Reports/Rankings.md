![The Listening Bench](../Brand/Headers/the-listening-bench.svg)

# Caramel Cuts · Model selection

[Bits & Breath](../README.md) · [Package index](Models/README.md) · [Study notes](Quality-Performance.md)

The preferred package has a strict 1,000 MB storage ceiling. Each budget below includes smaller packages.

| Target | Selection under 1 GB | Evidence |
|---|---|---|
| Mac screening | No finalist yet | 0 variants passed the full quality screen |
| iPhone 15 Plus | No confirmed winner | 4 native report files, 0 variants qualified |
| 11-inch iPad Pro, 3rd generation | No confirmed winner | 0 native report files, 0 variants qualified |

Mobile recommendations remain open until a variant passes held-out quality checks and the required tests on that physical device.

## Results by storage budget

No model has cleared the full evaluation and selection criteria. The pilot counts below show how often a package finished all four clips without a failure or a generation limit. They do not establish speech quality.

| Storage ceiling | Packages | Complete pilots | Pilots without failures or caps |
|---|---:|---:|---:|
| Under 500 MB | 4 | 4 | 0 |
| Under 750 MB | 9 | 9 | 3 |
| Under 1,000 MB | 15 | 15 | 9 |
| Under 1,500 MB | 18 | 18 | 12 |

## Evidence by package

Pilot, development and incomplete results are exploratory. A cap hit means generation reached the length limit. The word error rate can exceed 100% when a transcript contains extra words.

| Package | MB | Latest Mac panel | Clips | Caps | WER | Predicted MOS | Evaluation | Confirmation |
|---|---:|---|---:|---:|---:|---:|---|---|
| [Nano 2](Models/Nano-2.md) (`Nano-2`) | 484.32 | evaluation | 16 | 16 | 130.09% | 1.28 | Partial | Pending |
| [Nano 3V](Models/Nano-3V.md) (`Nano-3V`) | 497.15 | evaluation | 16 | 8 | 106.48% | 1.40 | Partial | Pending |
| [Nano 3E](Models/Nano-3E.md) (`Nano-3E`) | 498.27 | evaluation | 16 | 10 | 77.31% | 1.42 | Partial | Pending |
| [Nano Adaptive](Models/Nano-Adaptive.md) (`Nano-Adaptive`) | 499.58 | evaluation | 16 | 7 | 42.13% | 2.01 | Partial | Pending |
| [Mini 2](Models/Lite-2.md) (`Lite-2`) | 575.71 | evaluation | 16 | 16 | 130.09% | 1.28 | Partial | Pending |
| [Mini 3](Models/Lite-3.md) (`Lite-3`) | 710.12 | evaluation | 16 | 4 | 46.76% | 1.61 | Partial | Pending |
| [Mini 4C](Models/Lite-4C.md) (`Lite-4C`) | 719.54 | evaluation | 16 | 0 | 2.31% | 3.30 | Partial | Pending |
| [Mini 4](Models/Lite-4.md) (`Lite-4`) | 748.44 | evaluation | 16 | 0 | 4.17% | 3.58 | Partial | Pending |
| [Mini Adaptive](Models/Lite-Adaptive.md) (`Lite-Adaptive`) | 749.57 | evaluation | 16 | 0 | 2.78% | 3.59 | Partial | Pending |
| [Core 4](Models/Balanced-4.md) (`Balanced-4`) | 844.53 | evaluation | 16 | 0 | 2.78% | 3.58 | Partial | Pending |
| [Core 4F](Models/Balanced-4F.md) (`Balanced-4F`) | 911.73 | evaluation | 16 | 0 | 1.39% | 3.49 | Partial | Pending |
| [Core 4D](Models/Balanced-4D.md) (`Balanced-4D`) | 948.34 | evaluation | 16 | 0 | 1.39% | 3.71 | Partial | Pending |
| [Core 5](Models/Balanced-5.md) (`Balanced-5`) | 978.94 | evaluation | 16 | 0 | 2.31% | 3.50 | Partial | Pending |
| [Core 6C](Models/Balanced-6C.md) (`Balanced-6C`) | 988.35 | evaluation | 16 | 0 | 0.93% | 3.54 | Partial | Pending |
| [Core Adaptive](Models/Balanced-Adaptive.md) (`Balanced-Adaptive`) | 999.60 | evaluation | 16 | 0 | 1.39% | 3.51 | Partial | Pending |
| [Studio 6](Models/Studio-6.md) (`Studio-6`) | 1,113.35 | evaluation | 16 | 0 | 0.93% | 3.59 | Partial | Pending |
| [Studio 8](Models/Studio-8.md) (`Studio-8`) | 1,382.16 | evaluation | 16 | 0 | 0.93% | 3.78 | Partial | Pending |
| [Studio Adaptive](Models/Studio-Adaptive.md) (`Studio-Adaptive`) | 1,499.58 | evaluation | 16 | 0 | 0.46% | 3.69 | Partial | Pending |
| [Caramel-2 by Cloudy](Models/Original.md) (`Original`) | 2,390.18 | evaluation | 16 | 0 | 0.46% | 3.69 | Partial | Pending |

## Selection rules

- The Mac screen requires a complete 480-clip evaluation of both the candidate and the original. Mobile selection additionally requires the 160 confirmation conditions per model in both the Python and native Swift pipelines. The model manifest and corpus digests must match.
- Each mode and the pooled evaluation must keep the one-sided upper 95% bounds within one percentage point of additional word errors and 0.15 points of predicted naturalness loss. Generation failures and cap hits disqualify a candidate.
- Each physical device needs one consistent app build, reference schedule and protocol 2, a complete 96-trial suite plus at least 600 seconds of sustained live synthesis. The peak process footprint must stay below 2 GB. Failed runs, underruns, missing limit telemetry and cap hits prevent selection.
- Live p95 estimated time to audible speech must be below 500 ms, with median synthesis time at most 0.9 seconds per second of audio, including the sustained run. Narration allows up to 1.5. The app estimates audible onset by including audio setup and adding output latency to the first rendered speech frame. Model loading is separate.
- Device rankings use matched Mac evaluation scores for speech quality and device measurements for performance. Mac screening uses first PCM and peak process RSS. Overall latency uses live speech. Rankings use the raw evaluation scores after the confirmation gate, keeping confirmation independent of tuning.

| Priority | Naturalness | Accuracy | Speed | First audio | Peak memory | Storage | Energy |
|---|---:|---:|---:|---:|---:|---:|---:|
| Overall | 30 | 20 | 15 | 10 | 10 | 10 | 5 |
| Live | 25 | 15 | 20 | 20 | 10 | 5 | 5 |
| Narration | 40 | 25 | 10 | 5 | 10 | 5 | 5 |

Within each budget, remove any candidate matched or beaten on every metric and beaten on at least one. Normalize the remaining metric ranges to zero through one and renormalize the weights after excluding constants. Omit energy for the whole comparison unless every eligible candidate has a positive, unplugged measurement per minute of rendered audio. Break ties by smaller package, then model ID.

[Machine-readable comparisons, disqualifications and Pareto sets](rankings.json)
