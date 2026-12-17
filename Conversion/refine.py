"""Assemble the experimental Balanced-4DPlus package without MLX or inference.

Run .venv/bin/python Conversion/refine.py to stage, verify and publish the pack.
--check replays the source checks, allocation and byte comparisons read-only.
--plan verifies the sources and prints the proposed allocation without writing.
Uses the NumPy and safetensors versions in Conversion/requirements.lock.
"""
import argparse
from collections import Counter
from contextlib import ExitStack
import hashlib
import json
import math
from pathlib import Path
import shutil
import struct
import tempfile

import numpy as np
from safetensors import safe_open


ROOT = Path(__file__).resolve().parents[1]
NAME = "Balanced-4DPlus"
DEST = ROOT / "Models" / "Experimental" / NAME
REPORT = ROOT / "Reports" / "refinement.json"
BUDGET = 1_000_000_000  # strict decimal byte limit for all eight files
BASE, HIGH, LITE = "Balanced-4D", "Studio-8", "Lite-4"
PINS = {
    BASE: "8200209a7aabe174394af18066a12885516ecb62e1b2ef0634cfe26ba7c82f91",
    HIGH: "25054ce3c376eee57f0982ebc81b41fba2796f15b35087652914095e13e8be5f",
    LITE: "01ff4587b4ecb443674bc584aef6fa20c38c912da9063bb8a57d523c15352ec3",
}
CALIBRATION = {
    "Calibration/sensitivity.json": "c9ffdb6b3ab8fac2f145ffacda40115e3ca217dafac75f05c991d43458a3b6b5",
    "Benchmarks/Corpus/calibration.jsonl": "64e1b56170e9bba65327d96af69b3f55a6bb77f83bc082813274ab87ffbfe20e",
}
MODEL, VOC = "model.safetensors", "vocoder.safetensors"
COMMON = ("config.json", "tokenizer.json", "voices.safetensors", "LICENSE", "NOTICE")
FOLDERS = {name: ROOT / "Models" / name.split("-")[0] / name for name in PINS}
BLOCK = 1 << 20


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def encoded(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def index(path):
    """Validate with the reference CPU reader, then get offsets for bounded I/O."""
    with safe_open(path, framework="np", device="cpu") as reader:
        keys = set(reader.keys())
    with path.open("rb") as f:
        size, = struct.unpack("<Q", f.read(8))
        require(size < 1 << 20, f"Unexpected tensor header size in {path}")
        tensors = json.loads(f.read(size))
    tensors.pop("__metadata__", None)
    require(tensors.keys() == keys, f"Inconsistent tensor keys in {path}")
    return size + 8, tensors


def sources():
    for name, expected in CALIBRATION.items():
        require(digest(ROOT / name) == expected, f"Unrecognized calibration input {name}")
    manifests = {}
    for name, expected in PINS.items():
        folder = FOLDERS[name]
        path = folder / "manifest.json"
        require(digest(path) == expected, f"Unexpected source manifest for {name}")
        m = manifests[name] = json.loads(path.read_bytes())
        require(m["id"] == name and m["format_version"] == 1 and m["fused"], name)
        require(m["sha256"].keys() == {*COMMON, MODEL, VOC}, f"Incomplete manifest for {name}")
        for filename, fingerprint in m["sha256"].items():
            require(digest(folder / filename) == fingerprint, f"Hash mismatch for {name}/{filename}")
        for field in ("model_revision", "code_revision", "mlx_version", "source"):
            require(m[field] == manifests[BASE][field], f"Incompatible {field} for {name}")
        for filename in COMMON:
            require(m["sha256"][filename] == manifests[BASE]["sha256"][filename], filename)
    require(manifests[LITE]["vocoder"] == "f16" and not manifests[LITE]["vocoder_quantization"],
            "Expected uncompressed FP16 convolution storage in Lite-4")
    return manifests


def verify_vocoder():
    """Every convolution must equal the FP32 donor rounded to FP16.

    Biases and other auxiliary tensors must stay bit-identical FP32. No large
    weights need to be unpacked into memory, even for the largest convolution.
    """
    ref, lite = FOLDERS[BASE] / VOC, FOLDERS[LITE] / VOC
    start, original = index(ref)
    offset, candidate = index(lite)
    require(original.keys() == candidate.keys(), "Vocoder tensor sets differ")
    with ref.open("rb") as f, lite.open("rb") as g:
        for k, item in original.items():
            actual = candidate[k]
            conv = k.endswith((".w", ".up_w", ".w1", ".w3"))
            require(item["dtype"] == "F32" and actual["shape"] == item["shape"]
                    and actual["dtype"] == ("F16" if conv else "F32"), f"Invalid vocoder tensor {k}")
            a, b = item["data_offsets"]
            f.seek(start + a)
            g.seek(offset + actual["data_offsets"][0])
            for pos in range(a, b, BLOCK):
                chunk = f.read(min(BLOCK, b - pos))
                if conv:
                    chunk = np.frombuffer(chunk, dtype="<f4").astype("<f2").tobytes()
                require(g.read(len(chunk)) == chunk, f"Vocoder conversion mismatch at {k}")
    return dict(Counter(t["dtype"] for t in candidate.values()))


def validate_layout(header, quantization, metrics):
    """Match the Swift loader's U32 rows and BF16 affine parameters."""
    for name, spec in quantization.items():
        bits, group = spec["bits"], spec["group_size"]
        rows, columns = metrics[name]["shape"]
        require(group == 64 and bits in (4, 8) and columns % 64 == 0, f"Unexpected kernel for {name}")
        for suffix in ("weight", "scales", "biases"):
            record = header[name + "." + suffix]
            expected = ("U32", columns * bits // 32) if suffix == "weight" else ("BF16", columns // group)
            require((record["dtype"], record["shape"]) == (expected[0], [rows, expected[1]]),
                    f"Invalid packing for {name}.{suffix}")


def choices(metrics, base, high, budget):
    """Exact 0/1 knapsack. One point of relative squared error has equal
    weight across projections, as in Calibration/calibrate.py. No test audio
    or held-out transcripts enter the allocation.
    """
    options = {}
    for name, current in sorted(base.items()):
        if not name.startswith(("base_lm.layers.", "residual_lm.layers.", "feat_encoder.encoder.layers.")):
            continue
        require(current == {"bits": 4, "group_size": 64} and high[name] == {"bits": 8, "group_size": 64}, name)
        metrics_for_layer = metrics[name]
        q4, q8 = [next(row for row in metrics_for_layer["scores"]
                       if row["bits"] == bits and row["group_size"] == 64) for bits in (4, 8)]
        cost = q8["bytes"] - q4["bytes"]
        require(cost * 2 == math.prod(metrics_for_layer["shape"]), f"Incorrect upgrade cost for {name}")
        options[name] = dict(bytes=cost, error_4=q4["error"], error_8=q8["error"],
                             calibration_rows=metrics_for_layer["samples"])
    require(len(options) == 120 and budget > 0, "Expected 120 eligible projections and positive budget")
    # Integer costs have a common divisor of 262,144. Keep only reachable totals.
    states = {0: (0.0, ())}
    for name, option in options.items():
        gain = option["error_4"] - option["error_8"]
        for previous, (value, names) in list(states.items()):
            cost = previous + option["bytes"]
            if cost <= budget and value + gain > states.get(cost, (-math.inf, ()))[0]:
                states[cost] = (value + gain, names + (name,))
    cost, (_, selected) = max(states.items(), key=lambda item: (item[1][0], -item[0]))
    before = math.fsum(row["error_4"] for row in options.values())
    after = math.fsum(row["error_8" if name in selected else "error_4"] for name, row in options.items())
    return {
        "method": "Exact 0/1 knapsack on summed calibration projection relative squared error at group size 64",
        "eligible_projections": len(options), "upgraded_projections": len(selected),
        "upgraded_by_module": dict(Counter(k.split(".")[0] for k in selected)),
        "added_tensor_bytes": cost, "eligible_error_before": before, "eligible_error_after": after,
        "eligible_relative_reduction": (before - after) / before,
        "upgrades": {k: options[k] for k in selected},
    }


def layout(inputs, selected):
    """Emit contiguous, naturally aligned offsets, and map each tensor to its donor."""
    base = inputs[BASE][1]
    require(base.keys() == inputs[HIGH][1].keys(), "Acoustic tensor sets differ")
    header, copies = {}, []
    end = 0
    for key in sorted(base, key=lambda k: (base[k]["dtype"] != "U32", k)):
        layer, suffix = key.rsplit(".", 1)
        source = HIGH if layer in selected and suffix in ("weight", "scales", "biases") else BASE
        start, tensors = inputs[source]
        tensor = tensors[key]
        a, b = tensor["data_offsets"]
        header[key] = {**tensor, "data_offsets": [end, end + b - a]}
        copies.append((source, start + a, b - a, key))
        end += b - a
    raw = json.dumps(header, separators=(",", ":"), sort_keys=True).encode()
    raw += b" " * (-len(raw) % 8)
    return struct.pack("<Q", len(raw)) + raw, copies


def transfer(target, header, copies, *, verify):
    """Write or independently compare each payload with its exact pinned source."""
    with ExitStack() as stack:
        handles = {i: stack.enter_context((FOLDERS[i] / MODEL).open("rb")) for i in (BASE, HIGH)}
        with target.open("rb" if verify else "xb") as out:
            if verify:
                require(out.read(len(header)) == header, "Acoustic header mismatch")
            else:
                out.write(header)
            for donor, position, length, key in copies:
                src = handles[donor]
                src.seek(position)
                for offset in range(0, length, BLOCK):
                    size = min(BLOCK, length - offset)
                    chunk = src.read(size)
                    require(len(chunk) == size, f"Truncated source tensor {key}")
                    if verify:
                        require(out.read(size) == chunk, f"Incorrect data for {key} from {donor}")
                    else:
                        out.write(chunk)
            if verify:
                require(out.read(1) == b"", "Unexpected trailing acoustic bytes")


def prepare():
    manifests = sources()
    voc_counts = verify_vocoder()
    metrics = json.loads((ROOT / "Calibration/sensitivity.json").read_bytes())
    inputs = {name: index(FOLDERS[name] / MODEL) for name in (BASE, HIGH)}
    for name, (_, tensors) in inputs.items():
        validate_layout(tensors, manifests[name]["quantization"], metrics)
    meta = dict(manifests[BASE], id=NAME, vocoder="f16", quantization=manifests[BASE]["quantization"].copy(),
                modifications="Experimental MLX 4/8-bit affine fusion with calibration-selected LM and encoder "
                              "projections, retained 8-bit decoder and FP16 vocoder convolutions")
    meta["sha256"] = dict(meta["sha256"], **{VOC: manifests[LITE]["sha256"][VOC]})
    q = meta["quantization"]
    decoder = [k for k in q if k.startswith("estimator.decoder.layers.")]
    require(len(decoder) == 48 and all(q[k]["bits"] == 8 for k in decoder), "Expected 8-bit decoder")
    baseline_bytes = sum((FOLDERS[BASE] / p).stat().st_size for p in (*COMMON, MODEL, VOC, "manifest.json"))
    voc_savings = (FOLDERS[BASE] / VOC).stat().st_size - (FOLDERS[LITE] / VOC).stat().st_size
    # A 4 -> 8 change never alters manifest length. Solve first with zero header
    # bytes, an optimistic bound. If the actual header fits too, this solution
    # is optimal for the stated budget, even allowing for variable JSON offsets.
    fixed = sum((FOLDERS[BASE] / p).stat().st_size for p in COMMON) + (FOLDERS[LITE] / VOC).stat().st_size
    base_payload = (FOLDERS[BASE] / MODEL).stat().st_size - inputs[BASE][0]
    room = BUDGET - 1 - fixed - base_payload - len(encoded(meta))
    plan = choices(metrics, q, manifests[HIGH]["quantization"], room)
    for name in plan["upgrades"]:
        q[name] = manifests[HIGH]["quantization"][name]
    header, copies = layout(inputs, plan["upgrades"])
    payload = sum(length for _, _, length, _ in copies)
    require(payload == base_payload + plan["added_tensor_bytes"], "Acoustic cost mismatch")
    size = fixed + len(encoded(meta)) + len(header) + payload
    require(size < BUDGET, "The verified header no longer fits the package budget")
    report = {
        "id": NAME, "path": str(DEST.relative_to(ROOT)), "bytes": size, "budget_bytes_exclusive": BUDGET,
        "headroom_bytes": BUDGET - size, "experimental": True, "included_in_frozen_comparison": False,
        "source_manifest_sha256": PINS, "calibration_sha256": CALIBRATION,
        "source_files_sha256": {n: m["sha256"][VOC if n == LITE else MODEL] for n, m in manifests.items()},
        "baseline": BASE, "baseline_bytes": baseline_bytes, "delta_bytes": size - baseline_bytes,
        "matrices": dict(Counter(str(spec["bits"]) for spec in q.values())), "group_size": 64,
        "decoder_8bit_matrices": len(decoder), "acoustic_tensors_by_source": dict(Counter(c[0] for c in copies)),
        "vocoder": "f16", "vocoder_source": LITE, "vocoder_saved_bytes": voc_savings,
        "vocoder_tensors_by_dtype": voc_counts, "selection": plan,
        "interpretation": "Local calibration projection errors exclude vocoder changes and interactions. "
                          "They do not measure speech quality, native speed, runtime memory or device suitability.",
    }
    return meta, report, header, copies, metrics


def verify(folder, meta, report, header, copies, metrics):
    require({p.name for p in folder.iterdir() if not p.name.startswith(".")} ==
            {*COMMON, MODEL, VOC, "manifest.json"}, "Unexpected package contents")
    require(all(p.is_file() and not p.is_symlink() for p in folder.iterdir() if not p.name.startswith(".")),
            "Expected regular package files")
    actual = sum((folder / p).stat().st_size for p in (*COMMON, MODEL, VOC, "manifest.json"))
    require(actual == report["bytes"] and actual < BUDGET, "Package byte count mismatch")
    validate_layout(index(folder / MODEL)[1], meta["quantization"], metrics)
    transfer(folder / MODEL, header, copies, verify=True)
    hashes = {k: digest(folder / k) for k in (*COMMON, MODEL, VOC)}
    expected = dict(meta, sha256=dict(meta["sha256"], **{MODEL: hashes[MODEL]}))
    require(hashes == expected["sha256"], "Incorrect vocoder or common file contents")
    require((folder / "manifest.json").read_bytes() == encoded(expected), "Incorrect model manifest")
    return dict(report, manifest_sha256=digest(folder / "manifest.json"), sha256_files=hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", "--self-check", action="store_true", help="Verify package and report without writing")
    mode.add_argument("--plan", action="store_true", help="Print verified allocation without writing")
    args = parser.parse_args()
    meta, report, header, copies, metrics = prepare()
    if args.plan:
        print(encoded(report).decode(), end="")
        return
    if args.check or DEST.exists():
        result = verify(DEST, meta, report, header, copies, metrics)
    else:
        DEST.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=f".{NAME}.", dir=DEST.parent) as staging:
            folder = Path(staging) / NAME
            folder.mkdir()
            for key in (*COMMON, VOC):
                shutil.copyfile(FOLDERS[LITE if key == VOC else BASE] / key, folder / key)
            transfer(folder / MODEL, header, copies, verify=False)
            meta["sha256"][MODEL] = digest(folder / MODEL)
            (folder / "manifest.json").write_bytes(encoded(meta))
            result = verify(folder, meta, report, header, copies, metrics)
            folder.rename(DEST)
    if args.check or REPORT.exists():
        require(REPORT.read_bytes() == encoded(result), "Existing refinement report does not match the package")
    else:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".refinement.", dir=REPORT.parent) as temp:
            staged = Path(temp) / REPORT.name
            staged.write_bytes(encoded(result))
            staged.rename(REPORT)
    print(f"Verified {NAME} at {result['bytes']:,} bytes, manifest SHA-256 {result['manifest_sha256']}")


if __name__ == "__main__":
    main()
