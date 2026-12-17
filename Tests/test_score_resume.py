"""Exercise resumable scoring in isolated temporary folders, without loading the neural raters."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"Benchmarks"))
import numpy as np
import soundfile as sf
import score


class ScoreResumeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT/".cache" if (ROOT/".cache").exists() else ROOT)
        self.addCleanup(tmp.cleanup)
        self.top = Path(tmp.name)
        self.bench = self.top/"Benchmarks"
        self.dest = self.bench/"Mac/pilot"
        (self.bench/"Corpus").mkdir(parents=True)
        (self.top/"logs").mkdir()
        (self.bench/"Corpus/dev.jsonl").write_bytes((ROOT/"Benchmarks/Corpus/dev.jsonl").read_bytes())
        patches = patch.multiple(score,ROOT=self.top,BENCH=self.bench,CACHE=self.top/".cache")
        patches.start()
        self.addCleanup(patches.stop)
        prompts, expected = score.corpus("pilot")
        for model in ("Original","Nano"):
            folder = self.dest/model
            folder.mkdir(parents=True)
            for index,(prompt,voice,seed) in enumerate(sorted(expected)):
                row = prompts[prompt] | dict(model=model,voice=voice,seed=seed,model_hash=model,
                    cap_hit=False,status="failed",audio_s=0,wall_s=0,rtf=None,ttfa_ms=None)
                path = folder/f"{prompt}__{voice}__{seed}.json"
                clip = path.with_suffix(".wav")
                if model=="Nano" and index < 3:
                    row.update(status="ok",audio_s=.2,wall_s=.11,rtf=.55,ttfa_ms=80.)
                    if index==0:
                        sf.write(clip,np.zeros(9600),48000)
                    elif index==1:
                        sf.write(clip,np.zeros(3200),16000)
                    else:
                        clip.write_bytes(b"broken wave header")
                path.write_text(json.dumps(row))

    def run_cli(self,*args):
        with patch.object(sys,"argv",["score","--split","pilot",*args]),contextlib.redirect_stdout(io.StringIO()):
            score.main()

    def test_failed_outputs_keep_their_denominators(self):
        self.run_cli("--require-complete")
        report = (self.dest/"summary.json").read_bytes()
        group = json.loads(report)["Nano"]
        self.assertTrue(group["coverage"]["complete"])
        self.assertEqual(group["all"]["n_failed"],4)
        self.assertEqual(group["all"]["wer_pct"],100)
        self.assertEqual(group["all"]["n_silent"],1)
        self.assertEqual(group["all"]["n_utmos"],0)
        self.assertIsNone(group["all"]["utmos"])
        self.assertEqual(group["all"]["quality_evidence"],"insufficient")
        self.run_cli("--models","Original","--require-complete")
        self.assertEqual((self.dest/"summary.json").read_bytes(),report)
        self.run_cli("--cached-only","--require-complete")
        self.assertEqual((self.dest/"summary.json").read_bytes(),report)

    def test_incomplete_group_cannot_replace_completed_report(self):
        self.run_cli("--require-complete")
        report = (self.dest/"summary.json").read_bytes()
        next((self.dest/"Nano").glob("*.json")).unlink()
        with self.assertRaisesRegex(SystemExit,"Incomplete results for Nano"):
            self.run_cli("--models","Nano","--require-complete")
        self.assertEqual((self.dest/"summary.json").read_bytes(),report)
        self.run_cli("--models","Nano")
        partial = json.loads((self.dest/"summary.json").read_text())["Nano"]
        self.assertEqual(partial["coverage"]["missing"],1)
        self.assertFalse(partial["coverage"]["complete"])
        self.assertEqual(partial["all"]["quality_evidence"],"insufficient")

    def test_pause_during_scoring_retains_previous_report(self):
        self.run_cli("--require-complete")
        report = (self.dest/"summary.json").read_bytes()
        saved = score.audio
        def pause_after_first(*args):
            (self.top/"logs/PAUSE-SCORING").touch()
            return saved(*args)
        with patch.object(score,"audio",pause_after_first):
            self.run_cli("--models","Nano")
        self.assertEqual((self.dest/"summary.json").read_bytes(),report)

    def test_all_reference_transcripts_survive_normalization(self):
        for file in (ROOT/"Benchmarks/Corpus").glob("*.jsonl"):
            for row in map(json.loads,file.read_text().splitlines()):
                ref=row.get("reference",row["text"])
                metric=score.text_metrics(ref,ref)
                self.assertGreater(metric["n_words"],0,row["id"])
                self.assertEqual(metric["n_edits"],0,row["id"])


if __name__=="__main__":
    unittest.main()
