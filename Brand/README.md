![Bits & Breath](Headers/community-header.svg)

# Bits & Breath design sources

Bits & Breath publishes **Caramel Cuts**, the collection of MLX editions of [Caramel-2 by Cloudy](https://cloudy.so/caramel). **Caramel Lab** is the app, **CaramelKit** is the Swift package, and **The Listening Bench** is the listening and measurement report. Keep these names and their capitalization. The repository slug, app bundle ID, library paths and machine-readable package IDs are stable.

## Source and use

| Asset | Use |
|---|---|
| [Vector marks](Marks/) | Use the primary lockup on paper, the reverse on espresso and the compact symbol when space is limited. Keep the mark clear of controls. |
| [Apple icons](Apple/AppIcon.appiconset/) | One catalog supplies Mac sizes and iOS standard, dark and tinted renditions. |
| [Headers](Headers/) and [covers](Covers/) | Project artwork and separate edition cards. The Cloudy reference has no derivative cover. |
| [Catalog](catalog.json) | Join the 18 study editions, the extra Core 4D Plus experiment and the reference by ID, manifest digest and package size. Never use a display label as a filename or infer evidence for a modified package. |
| [Recordings](Samples/sources.json) | The three Coffee break takes come from the iPhone 15 Plus build 3 buffered check. Each entry records its source, digest, duration and 48 evenly spaced peak values. |
| [Typeface files](Fonts/) | Instrument Serif for display, Geist for controls and Geist Mono for figures. See the [Instrument Serif](Fonts/OFL-instrumentserif.txt), [Geist](Fonts/OFL-geist.txt) and [Geist Mono](Fonts/OFL-geistmono.txt) OFL notices. |

[Provenance](provenance.json) records exact SHA-256 values and relative source paths for 54 supplied assets. The Core 4D Plus cover extends the supplied Core artwork to the separate 999.82 MB experiment. The supplied kit remains outside the build. The project's Apache 2.0 license and [Cloudy notice](../NOTICE) accompany the code and models. Preserve the separate font notices.

## Rebuild and check

From the repository root, regenerate after changing a reviewed source. NumPy and SoundFile are required for the sample checks.

```sh
python3 Brand/generate.py
python3 Brand/generate.py --check
python3 Tests/check_brand.py
python3 Reports/build.py --mode snapshot
python3 Reports/upgrade.py
python3 Reports/cards.py --snapshot
python3 Reports/rank.py --snapshot
python3 Tests/check_report.py --no-browser
```

The generator writes named SwiftUI colors, vector assets, icons and browser theme variables. Set fractional alpha explicitly. Xcode reads a whole-number channel as a byte. On a Mac, pass `--app Build/CaramelLab.app --app Build/iOS/CaramelLab.app` to the brand check to inspect compiled colors and bundle bytes. No publisher assets belong inside a model folder.

## Interaction references

[The RareUI component library](https://www.rareui.com/components) informed the voice-note transport, picker, active navigation indicator, segmented appearance control and changing measurements. The [new releases](https://www.rareui.com/components#new) inspired the level-responsive glow and script dial. These are native SwiftUI and offline browser implementations. No RareUI code, network requests or JavaScript runtime dependencies are needed.

The player summarizes real PCM. It remains quiet without a recording. Reduce Motion, Low Power Mode, serious thermal load, inactive scenes and benchmark work turn off decorative native movement. Blind listening withholds file names and identifying labels until voting. A package’s historical evidence tag describes that edition. The recording source appears separately.
