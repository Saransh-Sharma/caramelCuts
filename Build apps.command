#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p Build/bin Build/iOS logs
CaramelLab/Tools/build.sh mac >logs/build-mac.log 2>&1 || { tail -40 logs/build-mac.log; exit 1; }
ditto CaramelLab/.xcode/Build/Products/Release/CaramelLab.app Build/CaramelLab.app
codesign --force --deep --sign - Build/CaramelLab.app
codesign --verify --strict --deep Build/CaramelLab.app
(
    cd CaramelKit
    xcodebuild -scheme CaramelCLI -configuration Release -destination 'platform=macOS,arch=arm64' -derivedDataPath .xcode -jobs 3 build
) >logs/build-cli.log 2>&1 || { tail -40 logs/build-cli.log; exit 1; }
for asset in CaramelCLI CaramelKit_CaramelKit.bundle mlx-swift_Cmlx.bundle; do
    ditto "CaramelKit/.xcode/Build/Products/Release/$asset" "Build/bin/$asset"
done
CaramelLab/Tools/build.sh ios >logs/build-ios.log 2>&1 || { tail -40 logs/build-ios.log; exit 1; }
ditto CaramelLab/.xcode/DeviceBuild/Release-iphoneos/CaramelLab.app Build/iOS/CaramelLab.app
echo 'The Mac app, CLI and iPhone/iPad build are in Build/.'
