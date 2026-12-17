![The Listening Bench · English corpus](../../Brand/Headers/the-listening-bench.svg)

# The Listening Bench · English corpus

[Bits & Breath](../../README.md) · [Model catalog](../../Reports/Models/README.md) · [Evidence](../../Reports/Rankings.md)

Each JSONL row specifies one prompt, its intended synthesis mode, a Caramel tone and a category. Synthesis expands the prompt over voices and seeds. The optional reference is the spoken transcript. Pause tags stay in synthesis inputs and are removed from references. The five panels have disjoint IDs and text.

| Panel | Prompts | Use |
|---|---:|---|
| Calibration | 48 | Activation statistics and conversion choices. |
| Development | 24 | Tuning, including two prompts selected for a quick pilot. |
| Evaluation | 120 | Compare frozen variants, both voices and seeds 697 and 2026. |
| Confirmation | 40 | Repeat the original and preselected finalists on new prompts with both voices and both seeds. |
| Stress | 20 | Separately test written entities using both voices and seed 697. |

The evaluation panel has 60 live prompts (20 short replies, 15 dialogues, 15 expressive turns, 10 pauses and hesitations) and 60 narration prompts (15 fiction, 15 informational, 10 paragraphs, 10 pronunciation and 10 numbers or codes). The narration panel deliberately includes longer passages to reveal skipped, repeated, or truncated speech. The confirmation panel follows the same broad distribution. Its scores must stay separate from model tuning. Freeze finalists before running confirmation and preserve the model manifest hashes in the report.

The main collection uses newly written English examples. It is independent of Cloudy's unpublished evaluation corpus. A punctuation or number normalization rule may map different readings to the same transcript. Pause tags indicate relative timing, with no requirement for exact durations.

## Attribution for the stress panel

The 20 stress sentences are from [Gradium, TTS Hard Cases — Structured Data (2026)](https://huggingface.co/datasets/gradium/tts-hard-sentences-202610), distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) through the [Open TTS Leaderboard copy](https://huggingface.co/datasets/hf-audio/gradium-hard-sentences-202610/tree/2911a3d7e55a5b069ff279091ec9691e22aec9da). Changes include selecting the English row with the smallest SHA-256 hash of the source ID in each category, retaining the source ID, category and text unchanged, adding tone and mode, and writing one spoken reference. The extracted original entities are preserved in `stress-entities.json` for review.

Regenerate this panel with `.raters/bin/python Benchmarks/scoring/stress.py`. One plausible reading is stored for each prompt. Ratios and dates can have multiple legitimate readings. Review discrepancies against the original audio before treating a mismatch as a speech error. The diagnostic never enters the everyday WER or predicted naturalness score.

From the repository root, verify the frozen panel files with the following command.

```sh
shasum -a 256 -c Benchmarks/Corpus/SHA256SUMS
```
