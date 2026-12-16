#!/usr/bin/env bash
set -euo pipefail

source_dir="$(cd -- "$(dirname -- "$0")" && pwd)"
app_dir="$HOME/.local/share/nitro-brightness"
bin_dir="$HOME/.local/bin"
applications_dir="$HOME/.local/share/applications"

mkdir -p "$app_dir" "$bin_dir" "$applications_dir"
install -m 755 "$source_dir/nitro_brightness.py" "$app_dir/nitro_brightness.py"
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
Icon=display-brightness-high
Terminal=false
Type=Application
Categories=Settings;HardwareSettings;
EOF
printf 'Installed. Launch “Nitro Brightness Boost” from the application menu. PyQt6 and kscreen-doctor must be installed.\n'
