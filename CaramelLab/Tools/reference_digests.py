#!/usr/bin/env python3
"""Generate or check the post-vote reference index from recorded Mac reports."""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DESTINATION = ROOT / "CaramelLab/App/ReferenceDigests.json"
MODELS = {"Original", "Balanced-4D", "Balanced-5", "Lite-Adaptive"}


def index():
    entries = {}
    expected = {(model, kind) for model in MODELS for kind in ("live", "female", "male")}
    catalog = json.loads((ROOT / "Brand/catalog.json").read_text())
    manifests = {row["id"]: row["sha256"] for row in catalog["models"]}
    for report, steps in [("native-speech", 7), ("native-narration", 16)]:
        rows = json.loads((ROOT / f"Reports/{report}.json").read_text())
        for row in rows:
            model = row["model"]
            if model not in MODELS:
                continue
            kind = "live" if steps == 7 else row["voice"]
            digest = row["wav_sha256"]
            if (model, kind) not in expected or row["model_hash"] != manifests[model]:
                raise ValueError(f"Unrecognized or duplicate reference for {model} {kind}")
            if digest in entries or not re.fullmatch("[a-f0-9]{64}", digest):
                raise ValueError(f"Invalid or duplicate WAV digest for {model} {kind}")
            expected.remove((model, kind))
            entries[digest] = {"modelID": model, "manifest": manifests[model], "steps": steps}
    if expected:
        raise ValueError(f"Missing references {sorted(expected)}")
    return json.dumps(entries, indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Fail if the bundled index is stale")
    if parser.parse_args().check:
        if DESTINATION.read_text() != index():
            raise SystemExit("Reference digests are stale. Run CaramelLab/Tools/reference_digests.py.")
        print("PASS · 12 reference digests and catalog manifests")
    else:
        DESTINATION.write_text(index())
