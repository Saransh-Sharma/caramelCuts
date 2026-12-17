"""Offline unit tests, no model inference or external services."""
import collections
import json
import os
from pathlib import Path
import re
import sys
import unittest

import numpy as np
from scipy import signal
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import score
from scoring.metrics import text_metrics, signal_metrics
from scoring.stats import compare, pair_key, speaker_scores, summaries


def fixture(idx=0, model="Original", seed=697, voice="female"):
    return dict(model=model, seed=seed, id=f"p{idx}", voice=voice, category="test",
                status="ok", mode="live" if idx % 2 == 0 else "narration",
                text="Ready", tone="normal", n_words=1, n_edits=0,
                verbatim_words=1, verbatim_edits=0, utmos=4., cap_hit=False,
                normalized_match=True, embedding=[1.,0.])


class RatingTests(unittest.TestCase):
    def test_corpus(self):
        seen, texts = set(), set()
        for split, n in {"calibration":48, "dev":24, "evaluation":120, "confirmation":40, "stress":20}.items():
            rows, expected = score.corpus(split)
            self.assertEqual(len(rows),n)
            self.assertEqual(len(expected),n * (4 if split in ("evaluation","confirmation") else 2))
            if split != "stress":
                self.assertEqual(collections.Counter(r["mode"] for r in rows.values()), {"live":n//2, "narration":n//2})
            for k, r in rows.items():
                self.assertRegex(k, r"^[A-Za-z0-9_-]+$")
                self.assertNotIn(k,seen)
                self.assertNotIn(r["text"],texts)
                self.assertIn(r["tone"], ("normal","happy","excited","shout","thinking","serious"))
                self.assertNotIn("<p:",r.get("reference",""))
                seen.add(k)
                texts.add(r["text"])
        self.assertEqual(len(score.corpus("pilot")[1]),4)

    def test_content(self):
        a = text_metrics("Um, I <p:500> left.", "I left.")
        self.assertEqual(a["n_edits"], 0)
        self.assertEqual(a["verbatim_edits"], 1)
        b = text_metrics("The rain stopped.", "")
        self.assertEqual(b["deletions"],3)
        self.assertEqual(b["wer_pct"],100)
        c = text_metrics("Go.","Go go go.")
        self.assertEqual(c["wer_pct"],200)

    def test_signal(self):
        x = np.sin(np.arange(48000)*2*np.pi*170/48000).astype("float32")*.25
        x[19200:28800] = 0
        vals = signal_metrics(x, signal.resample_poly(x,1,3), 48000)
        self.assertAlmostEqual(vals["pitch_hz"],170,delta=3)
        self.assertEqual(vals["clip_fraction"],0)
        self.assertEqual(vals["max_pause_ms"],200)
        self.assertLess(vals["high_band_db"], -40)

    def test_paired_cluster(self):
        rows = [fixture(i, "Q", seed, voice) for i in range(12) for seed in [697,2026] for voice in ("female","male")]
        refs = {pair_key(row): row | {"model":"Original"} for row in rows}
        for row in rows:
            row["utmos"] -= .10
            if row["id"] == "p1":
                row["n_edits"] = 1
        comp = compare(rows,refs,500)
        self.assertEqual(comp["n_pairs"],48)
        self.assertEqual(comp["paired_prompts"],12)
        self.assertAlmostEqual(comp["wer_delta_pp"],100/12)
        self.assertAlmostEqual(comp["utmos_loss"],.10)
        self.assertEqual(comp,compare(rows,refs,500))
        del refs[pair_key(rows[0])]
        self.assertEqual(compare(rows,refs,0)["n_pairs"],47)

    def test_leave_prompt_out(self):
        rows = [fixture(), fixture(1) | {"embedding":[0.,1.]}, fixture(0,"Q")]
        speaker_scores(rows,"Original")
        self.assertEqual(rows[-1]["paired_cosine"],1)
        self.assertEqual(rows[-1]["speaker_cosine"],0)

    def test_evidence(self):
        rows = [fixture(i,m) for i in range(12) for m in ("Original","Q")]
        expected = {pair_key(row) for row in rows}
        def check(stage):
            return summaries(rows,"Original",expected,stage,500)["Q"]["all"]["quality_evidence"]
        self.assertEqual(check("pilot"),"insufficient")
        self.assertEqual(check("confirmation"),"within_margins")
        rows[-1]["cap_hit"] = True
        self.assertEqual(check("confirmation"),"generation_failure")
        rows.pop()
        self.assertEqual(check("confirmation"),"insufficient")


if __name__ == "__main__":
    unittest.main()
