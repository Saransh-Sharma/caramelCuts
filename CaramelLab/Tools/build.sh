#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
args=(-project CaramelLab.xcodeproj -configuration Release -jobs "${BUILD_JOBS:-3}")
args+=(ARCHS=arm64 ONLY_ACTIVE_ARCH=YES)
signing=(CODE_SIGNING_ALLOWED=NO)
case "${1:-mac}" in
    mac)
        args+=(-scheme CaramelLab -destination "platform=macOS,arch=arm64" -derivedDataPath "$PWD/.xcode")
        ;;
    ios)
        # -target can use the bundled iPhoneOS SDK even when no simulator
        # runtimes are registered as eligible Xcode scheme destinations.
        args+=(-target CaramelLab -sdk iphoneos
            "BUILD_DIR=$PWD/.xcode/DeviceBuild" "OBJROOT=$PWD/.xcode/DeviceObjects"
            "SYMROOT=$PWD/.xcode/DeviceBuild")
        if [[ -n "${TEAM_ID:-}" ]]; then
            signing=(-allowProvisioningUpdates "DEVELOPMENT_TEAM=$TEAM_ID" "PRODUCT_BUNDLE_IDENTIFIER=${BUNDLE_ID:-studio.caramel.local.Lab}")
        fi
        ;;
    *) echo 'Usage: Tools/build.sh mac|ios' >&2; exit 2 ;;
esac
xcodebuild "${args[@]}" "${signing[@]}" build
