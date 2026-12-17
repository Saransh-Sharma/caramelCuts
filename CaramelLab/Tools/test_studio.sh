#!/bin/bash
# Use the Release package modules built by Tools/build.sh mac.
set -euo pipefail
cd "$(dirname "$0")/.."
lib="$PWD/.xcode/Build/Products/Release"
deps="$PWD/.xcode/SourcePackages/checkouts"
if [[ ! -f "$lib/CaramelKit.o" ]]; then Tools/build.sh mac; fi
mkdir -p ../.cache
work="$(mktemp -d "$PWD/../.cache/studio-state.XXXXXX")"
trap 'rm -rf "$work"' EXIT
export CARAMEL_LAB_HOME="$work/library"
mkdir -p "$CARAMEL_LAB_HOME/Reference"
for model in Original Balanced-4D; do
    cp "../Reports/Audio/${model}__female.wav" "$CARAMEL_LAB_HOME/Reference/${model}__live.wav"
done
cp ../Brand/catalog.json App/ReferenceDigests.json "$work/"
xcrun clang -O2 -target arm64-apple-macos14.0 -c App/AudioRing.c -o "$work/Ring.o"
xcrun swiftc -swift-version 5 -parse-as-library -target arm64-apple-macos14.0 \
    -I "$lib" -I "$deps/swift-numerics/Sources/_NumericsShims/include" \
    -I "$deps/mlx-swift/Source/Cmlx/include" -import-objc-header App/AudioRing.h \
    App/{Audio,Benchmarks,Brand,Library,Studio,TakeTransport}.swift Tools/TestStudio.swift \
    "$work/Ring.o" "$lib"/*.o -lc++ -framework Accelerate -framework Metal \
    -framework MetalPerformanceShaders -framework MetalPerformanceShadersGraph -o "$work/StudioState"
"$work/StudioState"
xcrun swiftc -parse-as-library App/TakeTransport.swift Tools/TestTransport.swift -o "$work/Transport"
"$work/Transport"
