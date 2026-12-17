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
    simulator)
        args+=(-target CaramelLab -sdk iphonesimulator
            "BUILD_DIR=$PWD/.xcode/SimBuild" "OBJROOT=$PWD/.xcode/SimObjects"
            "SYMROOT=$PWD/.xcode/SimBuild")
        ;;
    *) echo 'Usage: Tools/build.sh mac|ios|simulator' >&2; exit 2 ;;
esac
# Xcode's 26.5.1 SDK can ship ahead of its simulator image. actool also
# uses that image for device catalogs. Scope the known 26.5 pairing to this
# build and never replace an explicit developer choice or a ready SDK match.
runtime_override() {
    xcrun simctl runtime match list | awk '
        /^iphoneos26\.5:/ { sdk=1; next }
        sdk && /User Override:/ { print $NF; sdk=0 }
        /^[^[:blank:]]/ { sdk=0 }
    '
}
restore_runtime() {
    if [[ "$(runtime_override)" == 23F73 ]]; then
        xcrun simctl runtime match set iphoneos26.5 --default
    fi
}
if [[ "${1:-mac}" != mac && "$(xcrun --sdk iphoneos --show-sdk-build-version)" == 23F81a ]]; then
    runtimes="$(xcrun simctl runtime list)"
    if [[ "$runtimes" != *"(23F81a)"* &&
          "$(runtime_override)" == "(null)" ]] &&
          grep -Eq '^iOS 26\.5 \(23F73\) .*\(Ready\)' <<<"$runtimes" &&
          grep -Eq 'Chosen Runtime: 23F81a$' <<<"$(xcrun simctl runtime match list)"; then
        echo 'Using the installed iOS 26.5 runtime temporarily for the 26.5.1 asset catalog.'
        trap restore_runtime EXIT
        trap 'exit 130' INT
        trap 'exit 143' TERM
        xcrun simctl runtime match set iphoneos26.5 23F73
    fi
fi
xcodebuild "${args[@]}" "${signing[@]}" build
