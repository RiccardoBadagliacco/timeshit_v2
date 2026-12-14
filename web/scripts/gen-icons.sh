#!/usr/bin/env bash
# Regenerates the PNG icons in public/icons from the SVG sources in assets/ (macOS only: sips renders SVG
# natively and keeps the alpha channel; qlmanage would flatten the rounded corners onto white).
#   icon.svg           rounded tile, purpose "any" (192, 512) and favicon
#   icon-maskable.svg  full-bleed with the poop inside the 80% safe zone: purpose "maskable" and apple-touch-icon
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
out="$root/public/icons"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$out"

sips -s format png "$root/assets/icon.svg" --out "$tmp/any.png" >/dev/null
sips -s format png "$root/assets/icon-maskable.svg" --out "$tmp/maskable.png" >/dev/null

cp "$tmp/any.png" "$out/icon-512.png"
sips -z 192 192 "$tmp/any.png" --out "$out/icon-192.png" >/dev/null
sips -z 32 32 "$tmp/any.png" --out "$out/favicon-32.png" >/dev/null
cp "$tmp/maskable.png" "$out/icon-maskable-512.png"
sips -z 180 180 "$tmp/maskable.png" --out "$out/apple-touch-icon.png" >/dev/null

for file in "$out"/*.png; do
  echo "$(basename "$file") $(sips -g pixelWidth "$file" | awk '/pixelWidth/ { print $2 }')x$(sips -g pixelHeight "$file" | awk '/pixelHeight/ { print $2 }')"
done
