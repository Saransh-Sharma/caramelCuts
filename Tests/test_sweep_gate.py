"""Exercise orchestration with fake panel results. No real generation or scoring."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Benchmarks"))
import suite


class NativeSweepTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.models = ["Original", "Balanced-4D", "Balanced-5"]
        self.rank = {"models": {m: dict(evaluation_issues=[], confirmation_issues=[]) for m in self.models}}
        (self.root/"Reports").mkdir()
        (self.root/"Reports/rankings.json").write_text(json.dumps(self.rank))
        self.summary = self.root/"Benchmarks/Mac/native-confirmation/Balanced-4D__reference/summary.json"
        self.summary.parent.mkdir(parents=True)

    def test_require_both_matched_panels(self):
        self.rank["models"]["Balanced-5"]["confirmation_issues"] = ["incomplete"]
        self.assertEqual(suite.native_candidates(self.models+["Balanced-4D", "Balanced-4DPlus"], self.rank), ["Balanced-4D"])
        self.rank["models"]["Original"]["evaluation_issues"] = ["incomplete"]
        self.assertEqual(suite.native_candidates(self.models, self.rank), [])

    def test_completed_negative_is_a_result(self):
        self.summary.write_text(json.dumps(dict(model="Balanced-4D", schedule="reference", status="complete", qualified=False)))
        with patch.object(suite, "ROOT", self.root), patch.object(suite, "call",
                side_effect=[None, subprocess.CalledProcessError(2,"score"), None, None, None, None]) as run:
            suite.confirm_native(self.models)
            self.assertEqual([c.args[-1] for c in run.call_args_list], ["--render", "--score", "Reports/rank.py"]*2)
            self.assertEqual(run.call_args_list[3].args[3], "Balanced-5")

    def test_infrastructure_failures_propagate(self):
        for code in (1, 2):
            with patch.object(suite,"ROOT",self.root), patch.object(suite,"call",
                    side_effect=[None, subprocess.CalledProcessError(code,"score")]):
                with self.assertRaises(subprocess.CalledProcessError):
                    suite.confirm_native(self.models)

if __name__ == "__main__":
    unittest.main()
