"""Synthetic fixtures are confined to a disposable directory. No audio or GPU required."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from copy import deepcopy
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"Reports"))
import rank


def candidate(quality=3.9, wer=3., rtf=.8, ms=330., memory=1_000_000_000, size=700_000_000, energy=None):
    return dict(zip(rank.DIMENSIONS,(quality,wer,rtf,ms,memory,size,energy)))


def panel(package,n,digest):
    data = {"coverage":dict(expected=n,observed=n,complete=True,manifest_sha256=package["sha256"],corpus_sha256=digest)}
    for mode in ("all","live","narration"):
        count = n if mode=="all" else n//2
        data[mode] = dict(n=count,n_utmos=count,n_failed=0,utmos=3.9,wer_pct=3.0,
                          cap_hits=0,safety_cutoffs=0,n_pairs=count,n_mos_pairs=count,
                          wer_delta_upper95_pp=1.0,utmos_loss_upper95=.15,quality_evidence="within_margins",
                          p50_rtf=.7,p95_ttfa_ms=210,peak_rss_bytes=1_500_000_000)
    return data


def native_fixture(packages, corpus, cli):
    """Complete synthetic rows using the native_confirmation.py score schema."""
    corpus_hash, binary_hash = sha256(corpus).hexdigest(), sha256(cli).hexdigest()
    rows, groups = [], {}
    for pkg in packages:
        model = pkg["id"]
        for prompt in map(json.loads, corpus.splitlines()):
            narration = prompt["mode"] == "narration"
            count = len(prompt["text"].split(". ")) if narration else 1
            reference = prompt.get("reference", prompt["text"])
            for voice in ("female", "male"):
                for seed in (697, 2026):
                    stem = f"{prompt['id']}__{voice}__{seed}"
                    wav = f"Benchmarks/Mac/native-confirmation/{model}/{stem}.wav"
                    rows.append(dict(prompt, model=model, voice=voice, seed=seed, reference=reference,
                         model_hash=pkg["sha256"], corpus_sha256=corpus_hash, binary_sha256=binary_hash,
                         scorer="fixture-v1", schedule="reference", steps=16 if narration else 7,
                         kind="narrate" if narration else "stream", narration=narration, script=False,
                         early=True, profiled=False, run=1, status="ok", failure=None, cap_hit=False,
                         safety_cutoff=False, clip_fraction=0., utmos=3.9, transcript=reference,
                         speaker_cosine=.96, paired_cosine=.97, n_words=len(reference.split()),
                         n_edits=0, wer_pct=0., pcm_s=count*.8, audio_s=count*.8, wall_s=count*.4,
                         rtf=.5, ttfa_ms=110., wav=wav, wav_sha256=sha256(wav.encode()).hexdigest(),
                         segments=[dict(index=i, seed=seed+i, hit_limit=False, token_count=10,
                                        frames=38400) for i in range(count)]))
        group = groups[model] = panel(pkg, 160, corpus_hash)
        group["coverage"]["binary_sha256"] = binary_hash
        for mode in ("all", *rank.MODES):
            words = sum(r["n_words"] for r in rows if r["model"]==model and (mode=="all" or r["mode"]==mode))
            group[mode].update(n_words=words, n_edits=0, wer_pct=0.)
    data = dict(protocol_version=1,status="complete",model=packages[1]["id"],manifest_sha256=packages[1]["sha256"],
                corpus_sha256=corpus_hash,schedule="reference",live_steps=7,narration_steps=16,
                baseline="Original",baseline_manifest_sha256=packages[0]["sha256"],baseline_schedule="reference",
                baseline_live_steps=7,baseline_narration_steps=16,binary_sha256=binary_hash,
                scorer="fixture-v1",qualified=True,profiled=False,early_first_chunk=True,resamples=5000,
                results=groups)
    return data, rows


def score_bytes(rows):
    return "".join(json.dumps(r)+"\n" for r in rows).encode()


def report(package,suite,keys,digest):
    rows = []
    for prompt, mode, tone, voice, seed in sorted(keys):
        if suite=="soak" and mode!="live":
            continue
        value=dict(rtf=.9 if mode=="live" else 1.5,speech_onset_ms=480.,output_latency_ms=19.,
                   process_peak_bytes=1_700_000_000,cap_hit=False,underruns=0,underrun_ms=0,
                   playback_mode="raw",clipped_fraction=0,audio_setup_ms=0,estimated_audible_ms=499.)
        rows.append(dict(phase="soak" if suite=="soak" else "warm",prompt=prompt,
                         mode=mode,tone=tone,voice="caramel-2-"+voice,seed=seed,metrics=value))
    return dict(id="fixture-"+suite,suite=suite,status="complete",manifest_sha256=package["sha256"],
                model=package["id"],model_bytes=package["bytes"],peak_bytes=1_600_000_000,
                device=rank.TARGETS["iPhone"],corpus_sha256=digest,system="test",build="5",
                playback="raw",protocol_version=2,early_first_chunk=True,schedule="reference",profiled=False,
                live_steps=7,narration_steps=16,fresh_process=True,low_power_mode=False,starting_thermal="nominal",
                cancellation={"render_stop_ms":15.},
                soak_seconds=600 if suite=="soak" else None,observations=rows)


class TestRanking(unittest.TestCase):
    def setUp(self):
        self.original=dict(id="Original",bytes=2_390_000_000,sha256="a"*64)
        self.pkg=dict(id="Variant",bytes=740_000_000,sha256="b"*64)
        self.corpus = (ROOT/"Benchmarks/Corpus/evaluation.jsonl").read_bytes()
        self.expected = rank.expected_trials(list(map(json.loads,self.corpus.splitlines())))
        self.sha = sha256(self.corpus).hexdigest()
        self.full,self.soak=[report(self.pkg,s,self.expected,self.sha) for s in ("full","soak")]

    def native(self,*reports):
        return rank.device_result(self.pkg, reports,rank.TARGETS["iPhone"], self.sha,self.expected)

    def test_pareto_and_strict_caps(self):
        rows = {"A":candidate(), "B":candidate(quality=3.5,wer=5.,size=710_000_000),
                "C":candidate(quality=4.1,size=750_000_000)}
        self.assertEqual(rank.rank(rows,"live",750)["pareto"],["A"])
        self.assertEqual(rank.rank(rows,"live",1000)["selected"],"C")
        self.assertIsNone(rank.rank(rows,"narration",500)["selected"])

    def test_partial_energy_is_omitted_globally(self):
        rows = {"A":candidate(energy=80), "B":candidate(quality=3.6,rtf=.6)}
        result = rank.rank(rows,"overall",1000)
        self.assertNotIn("energy_j_per_audio_minute", result["weights"])
        self.assertAlmostEqual(sum(result["weights"].values()),1.)
        self.assertEqual(result["selected"],"A")
        rows["B"]["energy_j_per_audio_minute"]=40
        self.assertIn("energy_j_per_audio_minute", rank.rank(rows,"overall",1000)["weights"])

    def test_deterministic_ties(self):
        rows = {"Zone":candidate(),"Alpha":candidate()}
        for profile in rank.WEIGHTS:
            self.assertEqual(rank.rank(rows,profile,750),rank.rank(dict(reversed(list(rows.items()))),profile,750))
            self.assertEqual(rank.rank(rows,profile,750)["selected"],"Alpha")

    def test_device_gates(self):
        self.assertEqual(len(self.expected),96)
        self.assertEqual(self.native(self.full,self.soak)["reasons"],[])
        self.assertEqual(self.native(self.full,self.soak)["timing"]["live"]["first_audio_p95_ms"],499)
        self.assertTrue(self.native()["reasons"])
        self.assertTrue(self.native(self.full)["reasons"])
        self.assertTrue(self.native(self.soak)["reasons"])
        self.assertTrue(self.native(self.full,self.soak|{"soak_seconds":599.99})["reasons"])
        for key,bad in (("device","Mac16,3"), ("status","running"), ("status","failed"),
                        ("corpus_sha256","stale"), ("system","another build"),
                        ("manifest_sha256","wrong"), ("peak_bytes",2_000_000_000),
                        ("model_bytes",1234), ("observations", self.full["observations"][:-1])):
            with self.subTest(key=key):
                self.assertTrue(self.native(self.full|{key:bad},self.soak)["reasons"])
        for key,bad in (("underruns",1),("cap_hit",True),("cap_hit",None),
                        ("speech_onset_ms",None),("process_peak_bytes",2_100_000_000)):
            with self.subTest(key=key):
                f=deepcopy(self.full)
                f["observations"][0]["metrics"][key]=bad
                self.assertTrue(self.native(f,self.soak)["reasons"])
        for mode,key,bad in (("live","output_latency_ms",20),("live","rtf",.901),("narration","rtf",1.501)):
            f=deepcopy(self.full)
            for item in f["observations"]:
                if item["mode"]==mode:
                    item["metrics"][key] = bad
            self.assertTrue(self.native(f,self.soak)["reasons"])

    def test_power_and_mixed_device(self):
        self.assertIsNone(self.native(self.full,self.soak|{"energy_j_per_audio_minute":0,"charging":True})["energy_j_per_audio_minute"])
        self.assertEqual(self.native(self.full,self.soak|{"energy_j_per_audio_minute":42,"charging":False})["energy_j_per_audio_minute"],42)
        self.assertTrue(self.native(self.full,self.soak|{"device":rank.TARGETS["iPad"]})["reasons"])

    def test_incompatible_measurements_cannot_qualify(self):
        for key,bad in [("build","6"),("build",None),("schedule","fast"),("live_steps",5),
                        ("profiled",True),("protocol_version",None),("playback","adaptive"),
                        ("early_first_chunk",False),("fresh_process",False),("low_power_mode",True),
                        ("starting_thermal","serious"),("cancellation",None)]:
            with self.subTest(key=key):
                self.assertTrue(self.native(self.full | {key:bad},self.soak)["reasons"])
        f=deepcopy(self.full)
        for row in f["observations"]:
            row["metrics"].update(audio_setup_ms=5,estimated_audible_ms=504)
        self.assertIn("live timing outside target",self.native(f,self.soak)["reasons"])
        # Experimental runs cannot pollute an otherwise comparable cohort.
        self.assertFalse(self.native(self.full,self.soak,self.soak|{"schedule":"fast","status":"failed"})["reasons"])

    def test_quality_gates(self):
        base=panel(self.pkg,480,self.sha)
        self.assertFalse(rank.valid_panel(self.pkg,base,"evaluation",self.sha))
        for key,bad in (("n",239),("n_failed",1),("cap_hits",1),("n_pairs",230),
                        ("wer_delta_upper95_pp",1.0001),("utmos_loss_upper95",.151),
                        ("quality_evidence","inconclusive")):
            row=deepcopy(base)
            row["live"][key]=bad
            self.assertTrue(rank.valid_panel(self.pkg,row,"evaluation",self.sha),key)

    def test_native_score_identity(self):
        corpus = (ROOT/"Benchmarks/Corpus/confirmation.jsonl").read_bytes()
        evidence, rows = native_fixture([self.original,self.pkg], corpus, b"fixture")
        bank = list(map(json.loads, corpus.splitlines()))
        def issues(values, data=evidence):
            return rank.native_score_issues(data, score_bytes(values).splitlines(), bank)
        self.assertEqual(issues(rows[::-1]), [])
        self.assertTrue(issues(rows[:-1]))
        self.assertTrue(issues([rows[1]] + rows[1:]))
        self.assertTrue(issues(rows[:160] * 2))
        for field, value in (("model", "wrong"), ("id", "other"), ("voice", "other"), ("seed", 9),
                             ("mode", "narration"), ("text", "altered"), ("reference", "altered"),
                             ("tone", "happy"), ("category", "bad"), ("model_hash", "stale"),
                             ("corpus_sha256", "stale"), ("binary_sha256", "stale"), ("scorer", "old"),
                             ("schedule", "fast"), ("steps", 5), ("profiled", True), ("early", False),
                             ("narration", True), ("script", True), ("kind", "narrate"), ("run", 2),
                             ("wav", rows[1]["wav"]), ("wav_sha256", "bad"), ("cap_hit", True),
                             ("failure", "error"), ("status", "failed"), ("safety_cutoff", True),
                             ("clip_fraction", .01), ("utmos", None), ("utmos", float("nan")),
                             ("speaker_cosine", None), ("paired_cosine", 1.1), ("wer_pct", None),
                             ("n_edits", -1), ("n_words", 0), ("segments", []), ("pcm_s", .1),
                             ("rtf", 1.), ("ttfa_ms", 0.), ("transcript", None)):
            with self.subTest(field=field):
                self.assertTrue(issues([rows[0] | {field:value}] + rows[1:]))
        for field, value in (("hit_limit", True), ("seed", 999), ("token_count", 99), ("frames", 7680)):
            with self.subTest(segment=field):
                modified = deepcopy(rows[160])
                modified["segments"][0][field] = value
                self.assertTrue(issues(rows[:160]+[modified]+rows[161:]))
        for field, value in (("n_edits", 1), ("n_words", 1), ("utmos", 4.), ("wer_pct", .1)):
            with self.subTest(aggregate=field):
                changed=deepcopy(evidence)
                changed["results"]["Variant"]["narration"][field] = value
                self.assertTrue(issues(rows, changed))

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory(dir=ROOT/".cache" if (ROOT/".cache").is_dir() else ROOT) as directory:
            top=Path(directory)
            def put(name,obj):
                p=top/name
                p.parent.mkdir(exist_ok=True,parents=True)
                p.write_bytes(obj if isinstance(obj,bytes) else json.dumps(obj).encode())
            packages=[self.original,self.pkg]
            put("Reports/models.json",packages)
            put("Benchmarks/Corpus/evaluation.jsonl",self.corpus)
            confirmation=(ROOT/"Benchmarks/Corpus/confirmation.jsonl").read_bytes()
            put("Benchmarks/Corpus/confirmation.jsonl",confirmation)
            put("Benchmarks/Mac/pilot/summary.json",{m["id"]:panel(m,4,self.sha) for m in packages})
            self.assertIsNone(rank.build(top)["rankings"]["Mac"]["provisional_finalist"])
            put("Benchmarks/Mac/evaluation/summary.json",{m["id"]:panel(m,480,self.sha) for m in packages})
            put("Benchmarks/iPhone/first/report.json",self.full)
            put("Benchmarks/iPhone/second/report.json",self.soak)
            provisional=rank.build(top)
            self.assertEqual(provisional["rankings"]["Mac"]["provisional_finalist"],"Variant")
            self.assertIsNone(provisional["rankings"]["iPhone"]["confirmed_winner"])
            put("Benchmarks/Mac/confirmation/summary.json",{m["id"]:panel(m,160,sha256(confirmation).hexdigest()) for m in packages})
            python_only=rank.build(top)
            self.assertIsNone(python_only["rankings"]["iPhone"]["confirmed_winner"])
            self.assertEqual(python_only["models"]["Variant"]["native_confirmation_issues"],
                             ["native confirmation missing"])
            cli=b"release fixture"
            put("Build/bin/CaramelCLI",cli)
            prefix="Benchmarks/Mac/native-confirmation/Variant__reference/"
            evidence, rows = native_fixture(packages, confirmation, cli)
            records = score_bytes(rows)
            evidence["scores_sha256"] = sha256(records).hexdigest()
            put(prefix+"scores.jsonl",records)
            put(prefix+"summary.json",evidence)
            confirmed=rank.build(top)
            self.assertEqual(confirmed["rankings"]["iPhone"]["confirmed_winner"],"Variant")
            self.assertIsNone(confirmed["rankings"]["iPad"]["confirmed_winner"])
            self.assertIn("Variant",rank.markdown(confirmed))
            self.assertEqual(confirmed,rank.build(top))
            for field,value in [("profiled",True),("qualified",False),("resamples",100),("binary_sha256","stale"),
                                ("manifest_sha256","wrong"),("schedule","fast"),("baseline","different")]:
                put(prefix+"summary.json",evidence|{field:value})
                self.assertIsNone(rank.build(top)["rankings"]["iPhone"]["confirmed_winner"])
            # Keep the outer checksum valid. A plausible row count and matching hash
            # must not conceal duplicates, absent fields, garbage or switched identities.
            for altered in (b"{}\n"*320, b"invalid\n"*320, score_bytes(rows[1:]+[rows[1]]),
                            score_bytes([rows[0] | {"steps":5}] + rows[1:]),
                            score_bytes([{k:v for k,v in rows[0].items() if k!="utmos"}]+rows[1:])):
                put(prefix+"scores.jsonl", altered)
                put(prefix+"summary.json", evidence | {"scores_sha256":sha256(altered).hexdigest()})
                self.assertIsNone(rank.build(top)["rankings"]["iPhone"]["confirmed_winner"])
            put(prefix+"summary.json",evidence)
            put(prefix+"scores.jsonl",records[:-3])
            self.assertIsNone(rank.build(top)["rankings"]["iPhone"]["confirmed_winner"])


if __name__=="__main__":
    unittest.main()
