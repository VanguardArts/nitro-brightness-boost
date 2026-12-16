#!/usr/bin/env bash
set -euo pipefail

source_dir="$(cd -- "$(dirname -- "$0")" && pwd)"
app_dir="$HOME/.local/share/nitro-brightness"
bin_dir="$HOME/.local/bin"
applications_dir="$HOME/.local/share/applications"
icon_dir="$HOME/.local/share/icons/hicolor/scalable/apps"

mkdir -p "$app_dir/assets" "$bin_dir" "$applications_dir" "$icon_dir"
install -m 755 "$source_dir/nitro_brightness.py" "$app_dir/nitro_brightness.py"
install -m 644 "$source_dir/assets/nitro-brightness.png" "$app_dir/assets/nitro-brightness.png"
install -m 644 "$source_dir/assets/nitro-brightness.svg" "$icon_dir/nitro-brightness.svg"
cat > "$bin_dir/nitro-brightness" <<EOF
#!/usr/bin/env bash
exec /usr/bin/python3 "$app_dir/nitro_brightness.py" "\$@"
EOF
chmod 755 "$bin_dir/nitro-brightness"
cat > "$applications_dir/nitro-brightness.desktop" <<EOF
[Desktop Entry]
Name=Nitro Brightness Boost
Comment=Software brightness boost for KDE Plasma Wayland
Exec=$bin_dir/nitro-brightness
Icon=nitro-brightness
Terminal=false
Type=Application
Categories=Settings;HardwareSettings;
EOF
printf 'Installed. Launch “Nitro Brightness Boost” from the application menu. PyQt6 and kscreen-doctor must be installed.\n'
