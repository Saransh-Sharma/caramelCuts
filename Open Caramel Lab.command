#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export CARAMEL_LAB_HOME="$PWD/.lab"
mkdir -p "$CARAMEL_LAB_HOME/Models"
for src in "$PWD"/Models/Original "$PWD"/Models/{Nano,Lite,Balanced,Studio,Experimental}/*; do
    if [[ -e "$src/manifest.json" && ! -e "$CARAMEL_LAB_HOME/Models/${src##*/}" ]]; then
        ln -s "$src" "$CARAMEL_LAB_HOME/Models/${src##*/}"
    fi
done
app="$PWD/Build/CaramelLab.app"
if [[ ! -d "$app" ]]; then app="$PWD/CaramelLab/.xcode/Build/Products/Release/CaramelLab.app"; fi
open -n --env "CARAMEL_LAB_HOME=$CARAMEL_LAB_HOME" "$app"
