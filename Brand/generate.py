#!/usr/bin/env python3
"""Generate native assets and browser tokens from the checked-in brand sources."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT.parent / "CaramelLab/App/Assets.xcassets"
INFO = {"author": "xcode", "version": 1}
DARK = [{"appearance": "luminosity", "value": "dark"}]


def dump(data):
    return (json.dumps(data, indent=2) + "\n").encode()


def sources():
    colors = json.loads((ROOT / "palette.json").read_text())
    def rules(index):
        return "".join(f"  --bb-{k}: {c[index]};\n" for k, c in colors.items())
    css = (":root {\n" + rules(0) + "}\n:root[data-theme=dark] {\n" + rules(1)
           + "}\n@media (prefers-color-scheme: dark) {\n:root:not([data-theme=light]) {\n"
           + rules(1) + "}\n}\n")
    yield ROOT / "theme.css", css.encode()
    for name, variants in colors.items():
        values = []
        for dark, value in enumerate(variants):
            rgb = bytes.fromhex(value[1:])
            components = {ch: f"{n / 255:.8f}" for ch, n in zip(("red","green","blue"), rgb)}
            entry = {"idiom": "universal", "color": {"color-space": "srgb", "components": dict(components, alpha="1.000")}}
            if dark:
                entry["appearances"] = DARK
            values.append(entry)
        token = "BB" + name.title().replace("-", "")
        yield ASSETS / (token + ".colorset") / "Contents.json", dump(dict(colors=values, info=INFO))
    for child in (ROOT / "Apple/AppIcon.appiconset").iterdir():
        if not child.name.startswith("."):
            yield ASSETS / "AppIcon.appiconset" / child.name, child.read_bytes()
    for name, marks in {"BBSymbol": ["symbol", "symbol-reverse"], "BBLockup": ["primary", "reverse"],
                        "BBBench": ["bench"]}.items():
        entries = []
        folder = ASSETS / (name + ".imageset")
        for dark, mark in enumerate(marks):
            filename = mark + ".svg"
            entry = {"filename": filename, "idiom": "universal"}
            if dark:
                entry["appearances"] = DARK
            entries.append(entry)
            yield folder / filename, (ROOT / "Marks" / filename).read_bytes()
        props = {"preserves-vector-representation": True, "template-rendering-intent": "original"}
        yield folder / "Contents.json", dump(dict(images=entries, info=INFO, properties=props))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    options = parser.parse_args()
    files = dict(sources())
    for dest, value in files.items():
        if options.check:
            if not dest.is_file() or dest.read_bytes() != value:
                raise SystemExit(f"Stale or missing {dest.name}. Run python3 Brand/generate.py.")
        else:
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(value)
    print("Verified" if options.check else "Generated", len(files), "brand resources.")
