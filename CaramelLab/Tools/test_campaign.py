"""Run offline with python3 -B Tools/test_campaign.py. No hardware writes or builds."""
import contextlib
import io
import json
import shutil
from pathlib import Path
from types import SimpleNamespace
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import campaign as c
import device


def target(key="iphone", tunnel="connected", paired="paired"):
    return {"identifier": key, "hardwareProperties": {"productType": c.TARGETS[key][0],
            "reality": "physical", "platform": "iOS"}, "deviceProperties": {"developerModeStatus": "enabled"},
            "connectionProperties": {"pairingState": paired, "tunnelState": tunnel}}


def options(**kwargs):
    return SimpleNamespace(**dict(dict(model=None, all_models=False, target="auto", no_install=False,
                                        suite="quick", dry_run=False, timeout=15, team="A1B2C3D4E5", bundle=device.BUNDLE),
                                  **kwargs))


class CampaignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Exercise the real catalog and checksum checks in a model-free checkout.
        fixture = tempfile.TemporaryDirectory()
        cls.addClassCleanup(fixture.cleanup)
        root = Path(fixture.name).resolve()
        reports = root / "Reports"
        reports.mkdir()
        for name in ("models.json", "refinement.json"):
            shutil.copyfile(c.ROOT / "Reports" / name, reports / name)
        entries = json.loads((reports / "models.json").read_text())
        entries.append(json.loads((reports / "refinement.json").read_text()))
        for model in entries:
            folder = root / model["path"]
            folder.mkdir(parents=True)
            source = c.ROOT / "Reports" / "Manifests" / (model["id"] + ".json")
            shutil.copyfile(source, folder / "manifest.json")
        switch = patch.object(c, "ROOT", root)
        switch.start()
        cls.addClassCleanup(switch.stop)

    def setUp(self):
        stream = contextlib.redirect_stdout(io.StringIO())
        stream.__enter__()
        self.addCleanup(stream.__exit__, None, None, None)

    def test_disallowed_devices(self):
        for change in [
                {"reality": "simulator"}, {"platform": "macOS"}, {"productType": "iPhone15,4"}]:
            entry = target()
            entry["hardwareProperties"].update(change)
            with self.assertRaises(c.NotReady):
                c.paired([entry], "iphone")
        for entries in [[], [target(paired="unpaired")], [target(tunnel="unavailable")], [target(), target()]]:
            with self.assertRaises(c.NotReady):
                c.paired(entries, "iphone")

    def test_studio_preview_source_and_completeness(self):
        args=options(expected_hardware="iPhone15,5",schedule="reference",playback="adaptive",script="long")
        status=dict(model_hash="hash",device="iPhone15,5",title="Wrong car",build="5",playback="adaptive",schedule="reference")
        metrics=dict(playback_mode="adaptive",chunk_frames=[7680,15360],chunks=2,audio_seconds=.48,
                     estimated_audible_ms=121.,cap_hit=False)
        device.verify_preview(status,metrics,"hash",args)
        for bad in [dict(title="Coffee break"),dict(playback="raw"),dict(model_hash="wrong"),dict(device="Mac")]:
            with self.assertRaises(SystemExit):
                device.verify_preview({**status,**bad},metrics,"hash",args)
        for bad in [dict(chunks=1),dict(chunk_frames=[]),dict(cap_hit=True),dict(estimated_audible_ms=None)]:
            with self.assertRaises(SystemExit):
                device.verify_preview(status,{**metrics,**bad},"hash",args)

    def test_narration_matches_benchmark(self):
        args=options(expected_hardware="iPhone15,5",schedule="reference",playback="adaptive",script="narration-male")
        marker=dict(model_hash="hash",device="iPhone15,5",title="evaluation_061",build="5",playback="adaptive",
                    schedule="reference",script="narration-male",voice="caramel-2-male",steps="16",seed="697")
        metrics=dict(playback_mode="adaptive",chunk_frames=[7680,15360],chunks=2,audio_seconds=.48,
                     estimated_audible_ms=121.,cap_hit=False)
        device.verify_preview(marker,metrics,"hash",args)
        for bad in [dict(title="evaluation_062"),dict(voice="caramel-2-female"),dict(seed="2026"),
                    dict(script="coffee"),dict(steps="10")]:
            with self.assertRaises(SystemExit):
                device.verify_preview({**marker,**bad},metrics,"hash",args)

    @patch.object(c, "control", side_effect=lambda *args: CampaignTests.connected(*args))
    @patch.object(device, "launch")
    def test_installed_playback(self, launch, control):
        c.run(options(target="iphone",installed_models=True,no_install=True,model=["Balanced-4D"],
                      suite="playback",script="long",schedule="fast",playback="adaptive"))
        req=launch.call_args.args[0]
        self.assertTrue(req.installed_models and req.skip_stage)
        self.assertFalse(req.install)
        self.assertEqual((req.playback,req.script,req.schedule),("adaptive","long","fast"))

    def test_fail_closed_lock(self):
        for response in [{}, {"passcodeRequired": False}, {"unlockedSinceBoot": True},
                         {"passcodeRequired": True, "unlockedSinceBoot": True},
                         {"unlockedSinceBoot": False, "passcodeRequired": False},
                         {"passcodeRequired": False, "unlockedSinceBoot": True, "deviceIdentifier": "wrong"}]:
            with patch.object(c, "control", return_value=response), self.assertRaises(c.NotReady):
                c.verify("iphone", entries=[target()])
        with patch.object(c, "control", return_value={"passcodeRequired": False, "unlockedSinceBoot": True}):
            self.assertEqual(c.verify("iphone", entries=[target()]), "iphone")
            with self.assertRaises(c.NotReady):
                c.verify("iphone", expected="replacement", entries=[target()])

    def test_ambiguous_or_missing_team(self):
        for ids in [set(), {"1111111111", "2222222222"}]:
            with patch.object(c, "signing_teams", return_value=ids):
                self.assertEqual(c.team_id("1111111111"), "1111111111")
                with self.assertRaises(c.NotReady):
                    c.team_id(None)
        with patch.object(c, "signing_teams", return_value={"A1B2C3D4E5"}):
            self.assertEqual(c.team_id(None), "A1B2C3D4E5")
        with self.assertRaises(c.NotReady):
            c.team_id("invalid")

    def test_packages_from_catalog(self):
        self.assertEqual(c.packages(None, False)[0].name, "Balanced-5")
        self.assertEqual(len(c.packages(None, True)), 19)
        self.assertEqual(c.packages(["Balanced-4DPlus"], False)[0].name, "Balanced-4DPlus")
        with self.assertRaises(c.NotReady):
            c.packages(["../../bad"], False)

    @staticmethod
    def connected(*args):
        if args[:2] == ("list", "devices"):
            return {"devices": [target(), target("ipad")]}
        return {"passcodeRequired": False, "unlockedSinceBoot": True, "deviceIdentifier": args[-1]}

    @patch.object(c, "control", side_effect=connected.__func__)
    @patch.object(device, "launch")
    @patch.object(subprocess, "run")
    def test_simulated_campaign(self, build, launch, control):
        c.run(options(suite="campaign", model=["Lite-Adaptive", "Balanced-5"]))
        build.assert_called_once()
        jobs = [x.args[0] for x in launch.call_args_list]
        self.assertEqual(len(jobs), 8)
        for i, label in enumerate(["iPhone", "iPad"]):
            group = jobs[i*4:(i+1)*4]
            self.assertEqual([x.install for x in group], [True, False, False, False])
            self.assertEqual([x.suite for x in group], ["full", "soak", "full", "soak"])
            self.assertEqual([x.skip_stage for x in group], [False, True, False, True])
            self.assertEqual([len(x.model) for x in group], [1]*4)
            self.assertTrue(all(x.out == c.ROOT / "Benchmarks" / label for x in group))
            for job in group:
                self.assertEqual(job.ensure_ready(), label.lower())

    @patch.object(c, "control", side_effect=connected.__func__)
    @patch.object(device, "launch")
    @patch.object(subprocess, "run")
    def test_matched_playback_check(self, build, launch, control):
        c.run(options(target="iphone", suite="playback-check", installed_models=True, model=["Balanced-4D"]))
        build.assert_called_once()
        jobs=[x.args[0] for x in launch.call_args_list]
        self.assertEqual([j.suite for j in jobs], ["quick"]+["playback"]*4)
        self.assertEqual([j.script for j in jobs], [None,"coffee","narration-female","narration-male","long"])
        self.assertEqual([j.install for j in jobs], [True]+[False]*4)
        self.assertTrue(all(j.skip_stage and j.installed_models and j.device=="iphone" and
                            j.playback=="adaptive" and j.schedule=="reference" for j in jobs))

    @patch.object(c, "control", side_effect=connected.__func__)
    @patch.object(device, "launch")
    @patch.object(subprocess, "run")
    def test_dry_run_no_execution(self, build, launch, control):
        c.run(options(dry_run=True))
        build.assert_not_called()
        launch.assert_not_called()

    @patch.object(c, "control", return_value={"devices": [target(tunnel="unavailable")]})
    @patch.object(device, "launch")
    @patch.object(subprocess, "run")
    def test_offline_no_execution(self, build, launch, control):
        with self.assertRaises(c.NotReady):
            c.run(options())
        build.assert_not_called()
        launch.assert_not_called()

    @patch.object(subprocess, "run")
    def test_recheck_before_any_device_operation(self, run):
        def locked():
            raise c.NotReady("locked")
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as folder:
            req = options(ensure_ready=locked, out=Path(folder), install=False,
                          model=c.packages(None, False), device="testing")
            with self.assertRaises(c.NotReady):
                device.launch(req)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
