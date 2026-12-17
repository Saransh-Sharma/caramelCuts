![The Listening Bench · Offline scoring](../../Brand/Headers/the-listening-bench.svg)

# The Listening Bench · Offline scoring

[Bits & Breath](../../README.md) · [Model catalog](../../Reports/Models/README.md) · [Evidence](../../Reports/Rankings.md)

Run from the project root on an Apple Silicon Mac. Each measurement needs a sibling WAV and JSON sidecar from the benchmark runner. An explicitly failed generation only needs its JSON. Score after timing so the Whisper GPU work does not distort synthesis speed.

```sh
Benchmarks/scoring/setup.sh
.raters/bin/python Benchmarks/scoring/test_scores.py
.raters/bin/python Tests/test_score_resume.py
.raters/bin/python Benchmarks/score.py --split pilot
.raters/bin/python Benchmarks/score.py --split evaluation --require-complete
```

For a partial run, omit `--require-complete`. The same command can be resumed after an interruption. The neural and signal ratings cache uses the WAV SHA-256 and the scorer version. It recomputes references and paired statistics even when the WAV is unchanged. Use `--force` to redo selected ratings. Use `--cached-only` to process only cached ratings and failed records. A fresh report includes only the JSON sidecars present when the command starts. Set `logs/PAUSE-SCORING` or the sweep-wide `logs/PAUSE` to stop after the current clip. A pause or failed `--require-complete` check leaves the previous summary intact. Clear the corresponding flag before resuming.

Choose `--device iPhone` or `--device iPad` to score captured device audio laid out under the corresponding benchmark folder. Results stay separate for each device and split. The scorer never substitutes Mac timings for mobile timings. A model can be selected with `--models Balanced-4 Studio-8`. The baseline is also scored, and previously cached clips from unselected models remain visible in the summary. Use `--baseline` to override the default model ID, Original.

## Outputs

- `scores.jsonl` has one row per attempted clip. It includes the transcript, reference and word operations, signal diagnostics, timing and memory, WAV path, and hash.
- `summary.json` is keyed by model and then by group. Use `all`, `live`, `narration`, `female`, `male`, or `category/<name>`. Coverage is checked against the full requested split. A partial run can show descriptive values without passing quality criteria.
- `original_seed_spread.json` measures absolute differences between the original's two seeds for matched prompts and voices. It is empty in single-seed runs.

The three inference models are downloaded only by setup. Revisions and SHA-256 digests are pinned in `assets.py`. These scoring dependencies are local and independent of the Swift product. A brief check of a few prompts is a smoke test. Its tail percentiles, scores and rankings are preliminary.

## Interpretation

**Content.** [Whisper large-v3-turbo](https://huggingface.co/openai/whisper-large-v3-turbo) (MIT) runs through the [MLX conversion](https://huggingface.co/mlx-community/whisper-large-v3-turbo) in English at temperature zero, without prompts or previous-transcript conditioning. WER is total substitutions, insertions and deletions divided by total normalized reference words. The OpenAI Whisper English normalizer can erase filled pauses or standardize numbers. A second case-folded, punctuation-insensitive verbatim score retains these words. Recognition mistakes can therefore contribute to either score. The reported pace is normalized reference words per minute of generated audio, including pauses. Interpret it alongside errors and cap hits. The stress panel checks whole-utterance matches against the written input or one accepted spoken form and retains the original entities to support listening review. Inspect the recordings for ambiguous words and codes.

**Naturalness.** [SpeechMOS UTMOS22 Strong v1.2.0](https://github.com/tarepan/SpeechMOS/tree/v1.2.0) (MIT) predicts a naturalness score. It is a model estimate. Human listening results should be reported separately. [SpeechBrain ECAPA](https://huggingface.co/speechbrain/spkrec-ecapa-voxceleb) (Apache 2.0) produces speaker embeddings. The primary cosine score compares each utterance to the normalized mean of the same original voice over other prompt IDs in this split. A paired cosine compares it to the exact original prompt, voice and seed. When no independent reference is available the primary score is null. For clips longer than 20 seconds, UTMOS and ECAPA combine equal-length sections weighted by duration.

**Signal.** The neural evaluators receive a consistent polyphase resampling to 16 kHz mono. Diagnostics on the original 48 kHz PCM record clipping, integrated loudness when a clip lasts at least 400 ms, energy above 8 kHz and the largest change across nominal 320 ms chunk boundaries relative to the 99.9th percentile of all sample changes. The last value is a review cue. It can flag a loud consonant. The median autocorrelation pitch estimate covers approximately 70–400 Hz. Silence gaps of 100 ms or more between active frames, onset and maximum pause estimates use 10 ms RMS windows. No exact pause duration is required by the model.

**Failures.** Empty, silent, malformed and failed generations contribute all reference words as deletions. The cache preserves silent and malformed clips as failed observations across model-by-model updates. They have no estimated naturalness or speaker score. Capped or safety-truncated clips retain their actual transcript and signal scores and remain flagged. Missing attempts reduce coverage. Missing files for a successful attempt are an error. A failure of an evaluation tool stops scoring and preserves the completed cache.

**Paired comparisons.** Pair prompt, voice and seed under identical text, reference, mode, tone and generation step count. Positive WER change in percentage points and positive predicted-MOS loss mean a degradation. Draw 5,000 paired bootstrap resamples of prompt IDs stratified by mode, carrying all voices and seeds for each ID together. Report two-sided 95% intervals and one-sided upper 95% bounds. Do not compute intervals from fewer than five independent prompts. The two one-sided bounds must be at most 1 percentage point for WER and 0.15 for predicted-MOS loss to count as within the target margins. Require complete matched coverage and no candidate failures or cap hits. The rule is evaluated on evaluation and confirmation panels only. Review both modes and voices, device memory and latency, and listening samples before selecting a model. The confidence bounds apply to a single prespecified comparison. Use the independent confirmation panel on frozen finalists to limit selection bias.

The full and held-out panel design and Gradium CC BY 4.0 attribution are in [the corpus notes](../Corpus/README.md).

## Ranking and physical evidence

Run `python3 Reports/rank.py` after scoring. It reads the package catalog, Mac evaluation and confirmation summaries, and native reports under `Benchmarks/iPhone` and `Benchmarks/iPad`. It writes [the selection report](../../Reports/Rankings.md) and [machine-readable outcomes](../../Reports/rankings.json). The JSON records every matched model's exclusion reasons, candidate vectors, Pareto sets, normalized weights and selections. All three priorities use the same eligibility checks.

A pilot or partial panel is descriptive only. The complete evaluation can nominate a Mac finalist. A mobile selection also needs a separate confirmation panel, a full matching physical test and a sustained run on the intended device. The app's muted playback still exercises the audio render callback. First audible speech is an estimate based on speech onset plus the measured output-route latency. It is not a microphone recording. If attached to a sustained report, optional `energy_j_per_audio_minute` is included only with `charging: false` and positive values for every eligible candidate in the comparison. Do not enter battery percentages into this field. The exported app reports normally omit it.

Use `python3 Tests/test_rankings.py` to exercise the selection logic offline. Its synthetic report fixtures never enter the measurement folders.
