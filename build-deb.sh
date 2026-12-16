#!/usr/bin/env bash
set -euo pipefail

source_dir="$(cd -- "$(dirname -- "$0")" && pwd)"
version="0.2.1-1"
package="nitro-brightness"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT

install -Dm644 "$source_dir/nitro_brightness.py" "$stage/usr/lib/nitro-brightness/nitro_brightness.py"
install -Dm644 "$source_dir/assets/nitro-brightness.png" "$stage/usr/lib/nitro-brightness/assets/nitro-brightness.png"
install -Dm644 "$source_dir/assets/nitro-brightness.svg" "$stage/usr/share/icons/hicolor/scalable/apps/nitro-brightness.svg"
install -Dm644 "$source_dir/README.md" "$stage/usr/share/doc/nitro-brightness/README.md"
install -Dm644 "$source_dir/copyright" "$stage/usr/share/doc/nitro-brightness/copyright"
install -Dm755 "$source_dir/debian/nitro-brightness" "$stage/usr/bin/nitro-brightness"
install -Dm644 "$source_dir/debian/nitro-brightness.desktop" "$stage/usr/share/applications/nitro-brightness.desktop"
install -Dm644 "$source_dir/debian/control" "$stage/DEBIAN/control"

dpkg-deb --build --root-owner-group "$stage" "$source_dir/${package}_${version}_all.deb"
printf 'Built %s/%s_%s_all.deb\n' "$source_dir" "$package" "$version"
