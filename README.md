# Nitro Brightness Boost

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Release](https://img.shields.io/github/v/release/VanguardArts/nitro-brightness-boost)](https://github.com/VanguardArts/nitro-brightness-boost/releases)
[![Platform](https://img.shields.io/badge/platform-Linux%20%7C%20Windows-lightgrey)](https://github.com/VanguardArts/nitro-brightness-boost)

**Push your screen's software brightness past 100%.** Nitro Brightness Boost adds a tray slider for brighter midtones when the panel backlight is already at its maximum.

Only one app instance runs at a time, so repeated launches do not add duplicate tray icons.

<p align="center">
  <img src="assets/nitro-brightness.png" alt="Nitro Brightness Boost app icon" width="128">
</p>

## Screenshots

<p align="center">
  <img src="docs/screenshots/main-window.png" alt="Nitro Brightness Boost window with the software boost slider at 32%" width="452">
</p>

Pick a display, then drag the slider. The label shows the boost and the tone curve it applies.

| No boost (0%) | Maximum boost (60%) |
| --- | --- |
| <img src="docs/screenshots/no-boost.png" alt="Slider at 0%, tone curve 1.00×" width="400"> | <img src="docs/screenshots/maximum-boost.png" alt="Slider at 60%, tone curve 1.60×" width="400"> |

The app lives in the system tray. Click the icon to open the slider, or right-click it to open the window or quit.

<p align="center">
  <img src="docs/screenshots/tray-menu.png" alt="Tray menu with Brightness boost and Quit entries" width="153">
</p>

<sub>Captured on KDE Plasma 6 with a dark theme, in the app's preview mode, which shows a sample display and leaves the real screen unchanged. On Windows the window uses the native Windows style.</sub>

Software boosting remaps the display signal. It cannot make a panel emit more physical light, and stronger settings can wash out colors or lose detail in highlights.

## Supported displays

| Platform | Method | Requirements |
| --- | --- | --- |
| KDE Plasma 6 on Wayland | Generated ICC tone curve applied with `kscreen-doctor` | `libkscreen-bin`, Python 3, PyQt6 |
| Windows 10/11 | Windows GDI display gamma ramp | Python 3, PyQt6, or the packaged `.exe` |

Other Linux desktop environments and HDR modes are not supported yet. On Windows, some graphics drivers, HDR modes, video players, and exclusive full-screen games can ignore or reset gamma ramp adjustments. The app restores captured Windows ramps when you quit it.

## Install on Linux

Download the latest `nitro-brightness_*_all.deb` from [Releases](https://github.com/VanguardArts/nitro-brightness-boost/releases/latest), then install it:

```bash
sudo apt install ./nitro-brightness_0.2.2-1_all.deb
```

Launch **Nitro Brightness Boost** from the app menu, or run `nitro-brightness`. Move the slider to raise the software boost. Choose **Restore original display settings** to undo it.

To run from source instead:

```bash
sudo apt install python3-pyqt6 libkscreen-bin
python3 nitro_brightness.py
```

## Install on Windows

Download `NitroBrightnessBoost.exe` from [Releases](https://github.com/VanguardArts/nitro-brightness-boost/releases/latest) and run it. The tray icon opens the boost slider. Use the **Restore original display settings** button to return the display to its captured gamma ramp; quitting also restores the original ramp.

To run from source with Python 3.10 or later:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install PyQt6
python nitro_brightness.py
```

## Uninstall

First choose **Restore original display settings** in the app, then quit it.

| Platform | Remove the app | Saved settings |
| --- | --- | --- |
| Debian / Ubuntu (`.deb`) | `sudo apt remove nitro-brightness` | `~/.config/nitro-brightness` and `~/.local/share/nitro-brightness` |
| Windows | Delete `NitroBrightnessBoost.exe` (there is no installer) | `%APPDATA%\NitroBrightnessBoost` and `%LOCALAPPDATA%\NitroBrightnessBoost` |

The settings folders hold only the boost level and display state, and are safe
to delete once the display has been restored.

## Build packages

Build the Debian package on a Debian or Ubuntu system:

```bash
./build-deb.sh
```

Build a Windows executable on Windows:

```powershell
py -m pip install PyQt6 pyinstaller
pyinstaller --noconfirm --clean --onefile --windowed --name NitroBrightnessBoost --icon assets/nitro-brightness.ico --add-data "assets/nitro-brightness.png;assets" nitro_brightness.py
```

Tagged GitHub releases build and attach both packages automatically.

## Contributing

Contributions and bug reports are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE) © 2026 [Vanguard Arts SRL](https://vanguardarts.vip/).

## Vanguard Arts

Nitro Brightness Boost is made by **Vanguard Arts SRL**.

- **Website:** https://vanguardarts.vip/
- **Contact and support:** https://vanguardarts.vip/contact
