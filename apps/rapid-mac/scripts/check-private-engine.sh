#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
app="$work/Private.app"
engine="$app/Contents/Resources/rapid-mlx/bin"
mkdir -p "$app/Contents/MacOS" "$engine"
cp /usr/bin/true "$engine/rapid-mlx"
swiftc Sources/Rapid/Server/DesktopRuntimeTrust.swift scripts/check-private-engine.swift -o "$app/Contents/MacOS/Private"
codesign --force --deep --sign - --identifier com.rapidmlx.rapid "$app"
codesign --verify --deep --strict "$app"
"$app/Contents/MacOS/Private"
cp /usr/bin/false "$engine/rapid-mlx"
"$app/Contents/MacOS/Private" tampered