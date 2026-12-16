#!/usr/bin/env python3
"""Software brightness boost for KDE Plasma 6 on Wayland."""

from __future__ import annotations

import argparse
import json
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import QLockFile, Qt, QTimer
from PyQt6.QtGui import QAction, QIcon
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)


APP_NAME = "Nitro Brightness Boost"
MAX_BOOST = 60
if sys.platform == "win32":
    CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home() / "AppData/Roaming")) / "NitroBrightnessBoost"
    DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "NitroBrightnessBoost"
else:
    CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "nitro-brightness"
    DATA_DIR = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "nitro-brightness"
STATE_FILE = CONFIG_DIR / "state.json"


def resource_path(name: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "assets" / name


def fixed(value: float) -> bytes:
    return struct.pack(">i", round(value * 65536))


def xyz_tag(x: float, y: float, z: float) -> bytes:
    return b"XYZ " + bytes(4) + fixed(x) + fixed(y) + fixed(z)


def curve_tag(gamma: float) -> bytes:
    # Preserve the sRGB response at 1.0, then steepen its device-to-light
    # curve as boost rises. KWin's inverse output transform then emits higher
    # pixel values for the same source tone.
    count = 256
    samples = []
    for i in range(count):
        value = i / (count - 1)
        linear = value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
        samples.append(round(linear**gamma * 65535))
    return b"curv" + bytes(4) + struct.pack(">I", count) + struct.pack(f">{count}H", *samples)


def text_description(value: str) -> bytes:
    raw = value.encode("ascii", errors="replace") + b"\0"
    # ICC v2 'desc' tag: type, reserved, ASCII length, ASCII string, Unicode/script fields.
    return (
        b"desc"
        + bytes(4)
        + struct.pack(">I", len(raw))
        + raw
        + struct.pack(">I", 0)  # Unicode language code
        + struct.pack(">I", 0)  # Unicode character count
        + struct.pack(">H", 0)  # Macintosh script code
        + bytes(68)  # Macintosh script count and 67-byte string
    )


def make_icc(gamma: float, description: str) -> bytes:
    """Build a minimal matrix/TRC ICC v2 monitor profile."""
    tags = [
        (b"desc", text_description(description)),
        (b"wtpt", xyz_tag(0.9642, 1.0, 0.8249)),
        (b"rXYZ", xyz_tag(0.4360747, 0.2225045, 0.0139322)),
        (b"gXYZ", xyz_tag(0.3850649, 0.7168786, 0.0971045)),
        (b"bXYZ", xyz_tag(0.1430804, 0.0606169, 0.7141733)),
        (b"rTRC", curve_tag(gamma)),
        (b"gTRC", curve_tag(gamma)),
        (b"bTRC", curve_tag(gamma)),
    ]

    tag_table_size = 4 + len(tags) * 12
    offset = 128 + tag_table_size
    table = bytearray(struct.pack(">I", len(tags)))
    payload = bytearray()
    for signature, data in tags:
        padding = (-offset) % 4
        if padding:
            payload.extend(bytes(padding))
            offset += padding
        table.extend(signature + struct.pack(">II", offset, len(data)))
        payload.extend(data)
        offset += len(data)

    header = bytearray(128)
    struct.pack_into(">I", header, 0, 128 + len(table) + len(payload))
    header[4:8] = b"nBst"
    header[8:12] = b"\x02\x10\x00\x00"  # ICC v2.1
    header[12:16] = b"mntr"
    header[16:20] = b"RGB "
    header[20:24] = b"XYZ "
    struct.pack_into(">6H", header, 24, 2026, 1, 1, 0, 0, 0)
    header[36:40] = b"acsp"
    header[40:44] = b"APPL"
    struct.pack_into(">I", header, 64, 0)
    header[68:80] = xyz_tag(0.9642, 1.0, 0.8249)[8:]
    header[80:84] = b"nBst"
    return bytes(header + table + payload)


def run_kscreen(*args: str) -> str:
    result = subprocess.run(
        ["kscreen-doctor", *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return result.stdout


def windows_outputs() -> list[dict[str, str]]:
    import ctypes
    from ctypes import wintypes

    class Rect(ctypes.Structure):
        _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG), ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

    class MonitorInfoEx(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", Rect),
            ("rcWork", Rect),
            ("dwFlags", wintypes.DWORD),
            ("szDevice", wintypes.WCHAR * 32),
        ]

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(Rect), wintypes.LPARAM)
    user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MonitorInfoEx)]
    user32.GetMonitorInfoW.restype = wintypes.BOOL
    outputs: list[dict[str, str]] = []

    def collect(handle, _dc, _rect, _data):
        info = MonitorInfoEx()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            outputs.append({"id": str(len(outputs) + 1), "name": info.szDevice, "source": "Windows", "profile": ""})
        return True

    callback = callback_type(collect)
    user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.POINTER(Rect), callback_type, wintypes.LPARAM]
    user32.EnumDisplayMonitors.restype = wintypes.BOOL
    if not user32.EnumDisplayMonitors(None, None, callback, 0):
        raise ctypes.WinError(ctypes.get_last_error())
    return outputs


class WindowsGammaRamp:
    """SetDeviceGammaRamp backend for Windows displays."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self.ctypes = ctypes
        self.gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
        self.gdi32.CreateDCW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPVOID]
        self.gdi32.CreateDCW.restype = wintypes.HDC
        self.gdi32.DeleteDC.argtypes = [wintypes.HDC]
        self.gdi32.DeleteDC.restype = wintypes.BOOL
        self.ramp_type = ctypes.c_ushort * 768
        self.gdi32.GetDeviceGammaRamp.argtypes = [wintypes.HDC, ctypes.POINTER(ctypes.c_ushort)]
        self.gdi32.GetDeviceGammaRamp.restype = wintypes.BOOL
        self.gdi32.SetDeviceGammaRamp.argtypes = [wintypes.HDC, ctypes.POINTER(ctypes.c_ushort)]
        self.gdi32.SetDeviceGammaRamp.restype = wintypes.BOOL

    def capture(self, output_name: str) -> list[int]:
        hdc = self.gdi32.CreateDCW("DISPLAY", output_name, None, None)
        if not hdc:
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        try:
            ramp = self.ramp_type()
            if not self.gdi32.GetDeviceGammaRamp(hdc, ramp):
                raise self.ctypes.WinError(self.ctypes.get_last_error())
            return list(ramp)
        finally:
            self.gdi32.DeleteDC(hdc)

    def apply(self, output_name: str, original: list[int], boost: int) -> None:
        hdc = self.gdi32.CreateDCW("DISPLAY", output_name, None, None)
        if not hdc:
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        try:
            gamma = 1.0 + boost / 100.0
            adjusted = list(original)
            for channel in range(3):
                base = channel * 256
                for index in range(256):
                    source_index = round((index / 255.0) ** (1.0 / gamma) * 255)
                    adjusted[base + index] = original[base + source_index]
            if not self.gdi32.SetDeviceGammaRamp(hdc, self.ramp_type(*adjusted)):
                raise self.ctypes.WinError(self.ctypes.get_last_error())
        finally:
            self.gdi32.DeleteDC(hdc)

    def restore(self, output_name: str, original: list[int]) -> None:
        hdc = self.gdi32.CreateDCW("DISPLAY", output_name, None, None)
        if not hdc:
            raise self.ctypes.WinError(self.ctypes.get_last_error())
        try:
            if not self.gdi32.SetDeviceGammaRamp(hdc, self.ramp_type(*original)):
                raise self.ctypes.WinError(self.ctypes.get_last_error())
        finally:
            self.gdi32.DeleteDC(hdc)


def read_outputs() -> list[dict[str, str]]:
    if sys.platform == "win32":
        return windows_outputs()
    text = run_kscreen("--outputs")
    # kscreen-doctor colorizes its report even when stdout is piped.
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
    outputs: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in text.splitlines():
        match = re.match(r"^Output:\s+(\d+)\s+([A-Za-z0-9_.-]+)(?:\s|$)", line)
        if match:
            if current:
                outputs.append(current)
            current = {"id": match.group(1), "name": match.group(2), "source": "sRGB", "profile": ""}
            continue
        if current:
            source = re.match(r"^\s*Color profile source:\s*(\S+)", line)
            profile = re.match(r"^\s*ICC profile:\s*(.*?)\s*$", line)
            if source:
                current["source"] = source.group(1)
            if profile and profile.group(1).lower() not in ("none", ""):
                current["profile"] = profile.group(1)
    if current:
        outputs.append(current)
    return outputs


def output_arg(output: dict[str, str], key: str, value: str) -> str:
    return f"output.{output['name']}.{key}.{value}"


class BrightnessWindow(QMainWindow):
    def __init__(self, preview: bool = False) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setMinimumWidth(360)
        self.preview = preview
        self.state = self._load_state()
        self.outputs: list[dict[str, str]] = []
        self.windows_gamma = WindowsGammaRamp() if sys.platform == "win32" else None

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.addWidget(QLabel("Display"))
        self.output_box = QComboBox()
        layout.addWidget(self.output_box)

        self.value_label = QLabel("Software boost: 0%")
        layout.addWidget(self.value_label)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0, MAX_BOOST)
        self.slider.setSingleStep(1)
        self.slider.setPageStep(5)
        layout.addWidget(self.slider)

        self.note = QLabel("Boost reshapes tones; it cannot raise the panel's physical backlight.")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)

        self.reset_button = QPushButton("Restore original display settings")
        layout.addWidget(self.reset_button)
        self.setCentralWidget(root)

        self.output_box.currentIndexChanged.connect(self._select_output)
        self.slider.valueChanged.connect(self._set_boost)
        self.reset_button.clicked.connect(self._reset_output)
        self._refresh_outputs()

    def _load_state(self) -> dict:
        try:
            data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_state(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        temp = STATE_FILE.with_suffix(".tmp")
        temp.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
        temp.replace(STATE_FILE)

    def _refresh_outputs(self) -> None:
        if self.preview:
            self.outputs = [{"id": "1", "name": "Built-in Display", "source": "sRGB", "profile": ""}]
            self.output_box.addItem(self.outputs[0]["name"], self.outputs[0])
            self._select_output(0)
            return
        try:
            self.outputs = read_outputs()
        except (OSError, subprocess.SubprocessError) as error:
            QMessageBox.critical(self, APP_NAME, f"Could not read KDE display outputs.\n\n{error}")
            return
        if not self.outputs:
            QMessageBox.critical(self, APP_NAME, "KScreen did not report any displays.")
            return
        self.output_box.blockSignals(True)
        self.output_box.clear()
        for output in self.outputs:
            self.output_box.addItem(output["name"], output)
        preferred = next((i for i, o in enumerate(self.outputs) if o["name"].startswith("eDP")), 0)
        self.output_box.setCurrentIndex(preferred)
        self.output_box.blockSignals(False)
        self._select_output(preferred)

    def _output(self) -> dict[str, str] | None:
        value = self.output_box.currentData()
        return value if isinstance(value, dict) else None

    def _select_output(self, _index: int) -> None:
        output = self._output()
        if not output:
            return
        saved = self.state.get(output["name"], {})
        self.slider.blockSignals(True)
        self.slider.setValue(int(saved.get("boost", 0)))
        self.slider.blockSignals(False)
        self._update_label(self.slider.value())
        if self.slider.value() > 0:
            QTimer.singleShot(100, lambda: self._apply(self.slider.value(), report_errors=False))

    def _update_label(self, value: int) -> None:
        self.value_label.setText(f"Software boost: {value}%  (tone curve {1 + value / 100:.2f}×)")

    def _set_boost(self, value: int) -> None:
        self._update_label(value)
        self._apply(value)

    def _apply(self, value: int, report_errors: bool = True) -> None:
        if self.preview:
            return
        output = self._output()
        if not output:
            return
        name = output["name"]
        saved = self.state.setdefault(name, {})
        if self.windows_gamma:
            if "original_ramp" not in saved:
                saved["original_ramp"] = self.windows_gamma.capture(name)
        elif "original_source" not in saved:
            saved["original_source"] = output.get("source", "sRGB")
            saved["original_profile"] = output.get("profile", "")
        saved["boost"] = value
        try:
            if self.windows_gamma:
                original = saved["original_ramp"]
                if value == 0:
                    self.windows_gamma.restore(name, original)
                else:
                    self.windows_gamma.apply(name, original, value)
            elif value == 0:
                self._restore(output, saved)
            else:
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                profile_path = DATA_DIR / f"profile-{name}-{value}.icc"
                profile_path.write_bytes(make_icc(1.0 + value / 100.0, f"Nitro Brightness Boost {value}%"))
                run_kscreen(
                    output_arg(output, "iccprofile", str(profile_path)),
                    output_arg(output, "colorProfileSource", "ICC"),
                )
            self._save_state()
            self.note.setText("Boost applied. Higher values brighten midtones and may wash out highlights or colors.")
        except (OSError, subprocess.SubprocessError, ValueError) as error:
            self.note.setText(f"Could not apply the profile: {error}")
            if report_errors:
                QMessageBox.warning(self, APP_NAME, f"KDE could not apply the brightness profile.\n\n{error}")

    def _restore(self, output: dict[str, str], saved: dict) -> None:
        source = saved.get("original_source", "sRGB")
        profile = saved.get("original_profile", "")
        commands = []
        if source == "ICC" and profile:
            commands.append(output_arg(output, "iccprofile", profile))
        commands.append(output_arg(output, "colorProfileSource", source if source in ("ICC", "sRGB", "EDID") else "sRGB"))
        run_kscreen(*commands)

    def _reset_output(self) -> None:
        if self.slider.value() == 0:
            self._apply(0)
        else:
            self.slider.setValue(0)

    def restore_windows_on_exit(self) -> None:
        if not self.windows_gamma:
            return
        for output in self.outputs:
            saved = self.state.get(output["name"], {})
            original = saved.get("original_ramp")
            if original:
                try:
                    self.windows_gamma.restore(output["name"], original)
                except OSError:
                    pass

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API spelling
        if hasattr(self, "tray") and self.tray.isVisible():
            self.hide()
            event.ignore()
        else:
            event.accept()


def main() -> int:
    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument("--preview", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--screenshot", help=argparse.SUPPRESS)
    parser.add_argument("--boost", type=int, default=32, help=argparse.SUPPRESS)
    args = parser.parse_args()
    preview = args.preview or bool(args.screenshot)
    instance_lock = None
    if not preview:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        instance_lock = QLockFile(str(CONFIG_DIR / "instance.lock"))
        if not instance_lock.tryLock(0):
            return 0
    app = QApplication([sys.argv[0]])
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    window = BrightnessWindow(preview=preview)
    if preview:
        window.slider.setValue(max(0, min(MAX_BOOST, args.boost)))
    if args.screenshot:
        window.show()
        QTimer.singleShot(300, lambda: (window.grab().save(args.screenshot), app.quit()))
        return app.exec()
    app.aboutToQuit.connect(window.restore_windows_on_exit)
    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.warning(window, APP_NAME, "No system tray was detected; the control window will stay open.")
        window.show()
        return app.exec()

    tray_icon = QIcon.fromTheme("nitro-brightness")
    if tray_icon.isNull():
        tray_icon = QIcon(str(resource_path("nitro-brightness.png")))
    tray = QSystemTrayIcon(tray_icon, app)
    if tray.icon().isNull():
        from PyQt6.QtWidgets import QStyle

        tray.setIcon(app.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
    menu = QMenu()
    open_action = QAction("Brightness boost…", menu)
    open_action.triggered.connect(window.show)
    menu.addAction(open_action)
    menu.addSeparator()
    quit_action = QAction("Quit", menu)
    quit_action.triggered.connect(app.quit)
    menu.addAction(quit_action)
    tray.setContextMenu(menu)
    tray.setToolTip(APP_NAME)
    tray.activated.connect(lambda reason: window.show() if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
    window.tray = tray
    tray.show()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
