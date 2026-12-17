"""Offline tests. No CLI subprocess, speech model, audio raters or campaign writes."""
from collections import Counter
import contextlib
import copy
import io
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

if __package__:
    from . import native_confirmation as nc
else:
    import native_confirmation as nc


MODEL = "Balanced-4DPlus"
CATALOG = {nc.BASE: ("original", "1" * 64), MODEL: ("candidate", "2" * 64)}


def data(schedule="fast"):
    plan = nc.freeze(MODEL, schedule, "3" * 64, CATALOG)
    return plan, list(nc.conditions(nc.corpus(), plan))


def trace(c):
    return dict(run=1, early=True, profiled=False, script=False, narration=False,
                voice="caramel-2-" + c["voice"], tone=c["tone"], seed=c["seed"],
                model=c["model"], steps=c["steps"], cap_hit=False, peak_mlx_bytes=50, load_ms=10,
                segments=[dict(index=0, seed=c["seed"], frames=nc.PATCH * 5, hit_limit=False, token_count=7)],
                chunk_frames=[nc.PATCH, nc.PATCH * 2, nc.PATCH * 2], chunk_arrivals_s=[.1, .3, .4],
                wall_s=.48, audio_s=.8, rtf=.6, ttfa_ms=100, preroll_ms=140)


def artificial_row(c):
    # Minimal synthetic data to exercise only statistics, never the raters.
    row = dict(c, status="ok", cap_hit=False, safety_cutoff=False, clip_fraction=0,
               n_words=10, n_edits=0, utmos=4.0, normalized_match=True, verbatim_words=10,
               verbatim_edits=0, embedding=[1., 0.], wall_s=.5, audio_s=.8, ttfa_ms=100., rtf=.625,
               segments=[dict(index=0, seed=c["seed"], token_count=10)])
    return row


class Confirmation(unittest.TestCase):
    def test_locked_design_and_cli(self):
        for schedule, steps in {"reference": (7, 16), "fast": (5, 10), "sprint": (4, 8)}.items():
            plan, cases = data(schedule)
            self.assertEqual(len(cases), 320)
            self.assertEqual(len({(c["model"], nc.stem(c)) for c in cases}), 320)
            self.assertEqual(Counter(c["mode"] for c in cases), {"live": 160, "narration": 160})
            self.assertEqual({c["seed"] for c in cases}, {697, 2026})
            self.assertEqual({c["voice"] for c in cases}, {"female", "male"})
            for a, b in zip(cases[::2], cases[1::2]):
                self.assertEqual({a["model"], b["model"]}, {nc.BASE, MODEL})
                for field in ("id", "voice", "seed", "tone", "mode", "text", "reference"):
                    self.assertEqual(a[field], b[field])
            for c in cases:
                expected = (7, 16) if c["model"] == nc.BASE else steps
                self.assertEqual(c["steps"], expected[c["mode"] == "narration"])
                cmd = nc.command(Path("cli"), Path("model"), c, Path("out.wav"))
                self.assertEqual(cmd[2], c["text"])
                self.assertIn("--early", cmd)
                self.assertEqual("--narrate" in cmd, c["mode"] == "narration")
                self.assertNotIn("--profile", cmd)
                self.assertEqual(cmd[cmd.index("--tone") + 1], c["tone"])
                self.assertEqual(int(cmd[cmd.index("--steps") + 1]), c["steps"])

    def test_default_is_dry_without_side_effects(self):
        cli = Path(nc.sys.executable)
        with patch.object(nc, "packages", return_value=(CATALOG, [])), patch.object(nc, "execute") as run, \
             patch.object(nc.subprocess, "run") as subprocess, patch.object(Path, "mkdir") as mkdir, \
             contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(nc.main(["--model", MODEL, "--schedule", "fast", "--cli", str(cli)]), 0)
            self.assertEqual(json.loads(output.getvalue())["total_clips"], 320)
            run.assert_not_called()
            subprocess.assert_not_called()
            mkdir.assert_not_called()

    def test_no_truncated_or_invalid_audio(self):
        n = nc.PATCH
        header = nc.WAVE.pack(b"RIFF", 36 + 4*n, b"WAVEfmt ", 16, 3, 1, 48000, 192000, 4, 32, b"data", 4*n)
        good = header + struct.pack("<f", .25) * n
        self.assertEqual(len(nc.check_audio(good, n)), 64)
        bad = [good[:-4], good + bytes(4), header + bytes(n*4), b"nope" + good[4:]]
        bad.extend(good[:-4] + struct.pack("<f", x) for x in (float("nan"), float("inf"), 1., -1.))
        for wav in bad:
            with self.assertRaises(ValueError):
                nc.check_audio(wav, n)

    def test_trace_rejects_caps_and_frame_loss(self):
        _, cases = data()
        c = next(r for r in cases if r["mode"] == "live")
        r = trace(c)
        self.assertEqual(nc.check_trace(c, r), 5 * nc.PATCH)
        for mutation in (dict(cap_hit=True), dict(script=True), dict(profiled=True), dict(seed=46),
                         dict(ttfa_ms=1000), dict(preroll_ms=0), dict(audio_s=.3), dict(rtf=float("nan")),
                         dict(segments=[]), dict(segments=[dict(r["segments"][0], hit_limit=True)]),
                         dict(chunk_frames=r["chunk_frames"][:-1])):
            with self.assertRaises(ValueError):
                nc.check_trace(c, dict(r, **mutation))
        c = next(r for r in cases if r["id"] == "confirmation_031")
        with self.assertRaisesRegex(ValueError, "spoken segment"):
            nc.check_trace(c, dict(trace(c), narration=True))

    def test_missing_or_duplicate_pair_and_mixed_inputs(self):
        plan, cases = data()
        rows = list(map(artificial_row, cases))
        for corrupt in (rows[1:], rows[:-1] + [rows[0]]):
            with self.assertRaises(ValueError):
                nc.paired_summary(corrupt, cases, plan, None)
        for key, value in (("model_hash", "bad"), ("corpus_sha256", "bad"), ("binary_sha256", "bad"),
                           ("steps", 22), ("seed", 9), ("reference", "changed"), ("tone", "unknown"),
                           ("status", "failed"), ("cap_hit", True), ("clip_fraction", .1), ("utmos", None)):
            with self.assertRaises(ValueError, msg=key):
                nc.paired_summary([dict(rows[0], **{key: value})] + rows[1:], cases, plan, None)
        rows[0]["segments"][0]["token_count"] += 1
        with self.assertRaisesRegex(ValueError, "tokenized"):
            nc.paired_summary(rows, cases, plan, None)

    def test_stratified_paired_bounds_with_different_schedules(self):
        try:
            if __package__:
                from .scoring import stats
            else:
                from scoring import stats
        except ModuleNotFoundError as exc:
            if exc.name != "numpy":
                raise
            self.skipTest("Use the .raters or .venv Python for the existing bootstrap")
        plan, cases = data("sprint")
        rows = list(map(artificial_row, cases))
        groups = nc.paired_summary(rows, cases, plan, stats)
        self.assertEqual(nc.reasons(groups, plan), [])
        for k, n in (("all", 160), ("live", 80), ("narration", 80)):
            group = groups[MODEL][k]
            self.assertEqual(group["n_pairs"], n)
            self.assertEqual(group["paired_prompts"], n // 4)
            self.assertEqual(group["wer_delta_upper95_pp"], 0)
            self.assertEqual(group["utmos_loss_upper95"], 0)
        self.assertEqual({r["steps"] for r in rows}, {4, 7, 8, 16})
        for key in ("wer_delta_upper95_pp", "utmos_loss_upper95"):
            corrupted = copy.deepcopy(groups)
            corrupted[MODEL]["narration"][key] = plan["limits"][key] + .00001
            self.assertTrue(nc.reasons(corrupted, plan))
        for row in rows:
            if row["model"] == MODEL and row["mode"] == "live":
                row["utmos"] -= .22
        degraded = nc.paired_summary(rows, cases, plan, stats)
        self.assertEqual(degraded[MODEL]["all"]["quality_evidence"], "within_margins")
        self.assertTrue(any(r.startswith("live ") for r in nc.reasons(degraded, plan)))


if __name__ == "__main__":
    unittest.main()
