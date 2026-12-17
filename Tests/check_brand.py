"""Check distributable assets, manifest identity, offline samples and contrast."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import plistlib
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "Brand"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def contrast():
    def lightness(value):
        values = [v / 255 for v in bytes.fromhex(value[1:])]
        linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in values]
        return sum(c * w for c, w in zip(linear, [.2126, .7152, .0722]))
    palette = load(BRAND / "palette.json")
    for theme in range(2):
        targets = {("player-text", "player"), ("highlight", "player"), ("on-action", "action")}
        targets |= {(ink, bg) for ink in ["ink", "muted", "accent", "warning", "danger", "action", "line"]
                    for bg in ["paper", "surface", "panel"]}
        for ink, bg in targets:
            low, high = sorted(lightness(palette[name][theme]) for name in (ink, bg))
            ratio = (high + .05) / (low + .05)
            assert ratio >= (3 if ink == "line" else 4.5), (theme, ink, bg, ratio)
    print("PASS", 2 * len(targets), "light and dark color combinations")


def assets():
    for path, source in load(BRAND / "provenance.json").items():
        file = BRAND / path
        assert digest(file) == source["sha256"], path
        if file.suffix == ".svg":
            for element in ET.parse(file).iter():
                assert element.tag.rsplit("}", 1)[-1] not in {"script", "foreignObject", "text", "image"}, file
                for attribute, value in element.attrib.items():
                    if attribute.endswith("href"):
                        assert value.startswith("#"), file
    folder = BRAND / "Apple/AppIcon.appiconset"
    entries = load(folder / "Contents.json")["images"]
    assert Counter(row["idiom"] for row in entries) == {"mac": 10, "universal": 3}
    for row in entries:
        data = (folder / row["filename"]).read_bytes()
        px = int(row["size"].split("x")[0]) * int(row.get("scale", "1x")[0])
        assert data[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", data[16:24]) == (px, px)
        if row["idiom"] == "universal" and "appearances" not in row:
            assert data[25] in (0, 2, 3) and b"tRNS" not in data, row
    for tool in ("Brand/generate.py", "CaramelLab/Tools/reference_digests.py"):
        subprocess.run([sys.executable, str(ROOT / tool), "--check"], check=True)
    print("PASS artwork, licenses and 13 icon renditions")


def catalog():
    info = load(BRAND / "catalog.json")
    by_id = {item["id"]: item for item in info["models"]}
    assert info["version"] == 1 and len(by_id) == len(info["models"]) == 20
    assert Counter(row["family"] for row in by_id.values()) == dict(Nano=4, Mini=5, Core=7, Studio=3, Reference=1)
    assert len({m["short"] for m in by_id.values()}) == len({m["sha256"] for m in by_id.values()}) == 20
    records = load(ROOT / "Reports/models.json")
    plus = load(ROOT / "Reports/refinement.json")
    assert plus["experimental"] and not plus["included_in_frozen_comparison"]
    records.append(dict(plus, sha256=plus["manifest_sha256"]))
    assert set(by_id) == {m["id"] for m in records}
    for model in records:
        mid = model["id"]
        row = by_id[mid]
        manifest = ROOT / "Reports/Manifests" / (mid + ".json")
        assert load(manifest)["id"] == mid and digest(manifest) == row["sha256"] == model["sha256"]
        assert model["bytes"] == row["bytes"]
        if mid != "Original":
            assert (BRAND / "Covers" / row["cover"]).is_file()
        assert (row["evidence"] == "Experimental") == (mid.startswith("Nano-") or mid in {"Lite-2", "Lite-3", plus["id"]})
        card = (ROOT / "Reports/Models" / (mid + ".md")).read_text()
        assert row["name"] in card and row["sha256"] in card and mid in card
    print("PASS 18 study editions, independent Plus experiment and Cloudy reference")


def samples():
    import numpy as np
    import soundfile as sf
    rows = load(BRAND / "Samples/sources.json")
    assert len(rows) == 3 and {r["id"] for r in rows} == {"Lite-Adaptive", "Balanced-4D", "Balanced-5"}
    for row in rows:
        file = BRAND / "Samples" / row["file"]
        assert digest(file) == row["sha256"]
        if (ROOT / row["source"]).is_file():
            assert digest(ROOT / row["source"]) == row["sha256"]
        pcm, hz = sf.read(file)
        assert hz == 48000 and pcm.ndim == 1 and len(pcm) == round(hz * row["seconds"])
        assert row["peaks"] == [int(round(255 * max(abs(part)))) for part in np.array_split(pcm, 48)]
    print("PASS three phone recordings, durations and measured peak strips")


def app(bundle):
    contents = bundle / "Contents" if (bundle / "Contents").is_dir() else bundle
    resources = contents / "Resources" if contents != bundle else bundle
    plist = plistlib.loads((contents / "Info.plist").read_bytes())
    assert plist["CFBundleIdentifier"] == "studio.caramel.local.Lab"
    assert plist["CFBundleVersion"] == "6" and plist["CFBundleDisplayName"] == "Caramel Lab"
    compiled = json.loads(subprocess.check_output(["xcrun", "assetutil", "--info", str(resources / "Assets.car")]))
    palette = load(BRAND / "palette.json")
    for role, colors in palette.items():
        token = "BB" + role.title().replace("-", "")
        rows = [r for r in compiled if r.get("Name") == token and r.get("AssetType") == "Color"]
        assert len(rows) >= 2, token
        assert {bool(r.get("Appearance")) for r in rows} == {True, False}
        for row in rows:
            rgb = bytes.fromhex(colors[int(bool(row.get("Appearance")))][1:])
            assert [round(c * 255) for c in row["Color components"]] == [*rgb, 255], row
    if contents == bundle:
        assert sorted(plist["UIDeviceFamily"]) == [1, 2]
        assert "CFBundlePrimaryIcon" in plist["CFBundleIcons"]
    assert b"Caramel Mobile" not in (contents / ("MacOS/CaramelLab" if contents != bundle else "CaramelLab")).read_bytes()
    for name in ["LICENSE", "NOTICE", "CaramelLab/App/ReferenceDigests.json", "Brand/catalog.json"]:
        assert digest(resources / Path(name).name) == digest(ROOT / name), name
    for folder in ["Fonts", "Samples"]:
        for p in (BRAND / folder).glob("*"):
            if p.is_file() and not p.name.startswith("."):
                assert digest(resources / folder / p.name) == digest(p), p
    print("PASS packaged app", bundle)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", action="append", type=Path, default=[])
    args = parser.parse_args()
    assets()
    contrast()
    catalog()
    samples()
    for bundle in args.app:
        app(bundle)
