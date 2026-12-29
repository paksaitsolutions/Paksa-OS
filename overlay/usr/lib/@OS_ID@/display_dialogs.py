"""Display, personalization and accessible native tools inside Paksa Center."""
from PyQt6.QtCore import QProcess, QTimer
from PyQt6.QtGui import QGuiApplication
from PyQt6.QtWidgets import (QComboBox, QFormLayout, QHBoxLayout, QPushButton, QSpinBox)

from control_dialogs import NativeDialog, plain_label
import display_backend as backend


class DisplayControls(NativeDialog):
    def __init__(self, parent=None):
        super().__init__("Display and accessibility", parent)
        self.scheme = None
        self.inventory = None
        self.body.addWidget(plain_label("Adjust colors and supported screen backlights without changing your desktop layout."))
        self.scheme_label = plain_label("Reading colors…")
        self.scheme_choice = QComboBox()
        self.scheme_choice.setAccessibleName("Paksa color scheme")
        self.scheme_choice.addItem("Paksa Light", "light")
        self.scheme_choice.addItem("Paksa Dark", "dark")
        self.apply_scheme = QPushButton("Apply colors")
        self.apply_scheme.clicked.connect(self.change_scheme)
        row = QHBoxLayout()
        row.addWidget(self.scheme_choice)
        row.addWidget(self.apply_scheme)
        form = QFormLayout()
        form.addRow("Current colors", self.scheme_label)
        form.addRow("Color scheme", row)
        self.backlight = QComboBox()
        self.backlight.setAccessibleName("Detected screen backlight")
        self.backlight.currentIndexChanged.connect(self.select_device)
        self.brightness_label = plain_label("Reading brightness…")
        self.brightness = QSpinBox()
        self.brightness.setRange(10, 100)
        self.brightness.setSuffix("%")
        self.brightness.setAccessibleName("Screen brightness percentage")
        self.apply_brightness = QPushButton("Apply brightness")
        self.apply_brightness.clicked.connect(self.change_brightness)
        row = QHBoxLayout()
        row.addWidget(self.brightness)
        row.addWidget(self.apply_brightness)
        form.addRow("Screen backlight", self.backlight)
        form.addRow("Current brightness", self.brightness_label)
        form.addRow("Brightness", row)
        self.body.addLayout(form)
        screens = QGuiApplication.screens()
        if screens:
            summary = [f"Display {i + 1}: {screen.size().width()} × {screen.size().height()} logical pixels, "
                       f"{screen.devicePixelRatio():g}× scale" for i, screen in enumerate(screens[:4])]
            if len(screens) > 4:
                summary.append(f"Plus {len(screens) - 4} more displays.")
            self.body.addWidget(plain_label("\n".join(summary)))
        self.body.addWidget(plain_label("Use the native display settings for monitor arrangement, resolution and scale. External monitor brightness may not be supported here."))
        self.assistance = []
        for options in (
            (("Display settings", "scaling"), ("Text size and fonts", "fonts")),
            (("Start screen reader", "reader"), ("Screen reader preferences", "reader-preferences")),
            (("More accessibility options", "accessibility"),),
        ):
            row = QHBoxLayout()
            for title, action in options:
                button = QPushButton(title)
                button.clicked.connect(lambda _checked=False, key=action: self.open_assistance(key))
                row.addWidget(button)
                self.assistance.append(button)
            self.body.addLayout(row)
        self.refresh_button = QPushButton("Refresh status")
        self.refresh_button.clicked.connect(self.refresh_status)
        self.body.addWidget(self.refresh_button)
        self.finish_layout()
        self.update_controls()
        QTimer.singleShot(0, self.refresh_status)

    def selected(self):
        if self.inventory is None:
            return None
        name = self.backlight.currentData()
        return next((device for device in self.inventory if device.name == name), None)

    def update_controls(self):
        ready = not self._busy
        self.scheme_choice.setEnabled(ready and self.scheme is not None)
        self.apply_scheme.setEnabled(ready and self.scheme is not None)
        available = ready and self.selected() is not None
        for widget in (self.backlight, self.brightness, self.apply_brightness):
            widget.setEnabled(available)
        for button in self.assistance:
            button.setEnabled(ready)
        self.refresh_button.setEnabled(ready)

    def select_device(self, *_):
        device = self.selected()
        if device is None:
            self.brightness_label.setText("No supported backlight detected")
        else:
            self.brightness_label.setText(f"{device.percent}%")
            self.brightness.setValue(max(10, device.percent))

    def refresh_status(self, *_):
        if not self._busy:
            self.busy(True)
            self.read_status()

    def read_status(self, expected=None, command_ok=True):
        selected = self.backlight.currentData()

        def read_colors(output):
            self.scheme = backend.scheme_status(output)
            self.scheme_label.setText({None: "Unavailable", "light": "Paksa Light", "dark": "Paksa Dark",
                                       "other": "Another color scheme"}[self.scheme])
            self.scheme_choice.setCurrentIndex(self.scheme_choice.findData(self.scheme))
            self.run_native(backend.BACKLIGHT_STATUS, read_brightness)

        def read_brightness(output):
            self.inventory = backend.backlights(output)
            self.backlight.blockSignals(True)
            self.backlight.clear()
            for device in self.inventory or ():
                self.backlight.addItem(device.name, device.name)
            previous = self.backlight.findData(selected)
            if previous >= 0:
                self.backlight.setCurrentIndex(previous)
            self.backlight.blockSignals(False)
            self.select_device()
            if expected is not None:
                kind, wanted = expected
                confirmed = (self.scheme == wanted if kind == "scheme" else
                             any((dev.name, dev.maximum, dev.raw) == wanted for dev in self.inventory or ()))
                self.status.setText("Change confirmed." if command_ok and confirmed else
                                    "The change was not confirmed. Review the current status.")
            elif self.scheme is None or self.inventory is None:
                self.status.setText("Some controls are unavailable. Use the native settings or refresh.")
            else:
                self.status.setText("")
            self.busy(False)

        self.run_native(backend.SCHEME_STATUS, read_colors)

    def change_scheme(self):
        choice = self.scheme_choice.currentData()
        if self._busy or self.scheme is None or choice not in backend.SCHEMES:
            return
        self.busy(True)
        self.status.setText("Applying colors…")
        self.run_native(backend.scheme_command(choice),
                        lambda output: self.read_status(("scheme", choice), output is not None), 30000)

    def change_brightness(self):
        device = self.selected()
        if self._busy or device is None:
            return
        percent = self.brightness.value()
        self.busy(True)
        self.status.setText("Checking the selected backlight…")

        def checked(output):
            current = backend.backlights(output)
            current_device = next((item for item in current or () if item.name == device.name
                                   and item.maximum == device.maximum), None)
            if current_device is None:
                self.status.setText("Backlight changed or disconnected; refresh and try again.")
                self.busy(False)
                self.inventory = None
                self.select_device()
                self.update_controls()
                return
            target = backend.brightness_target(current_device, percent)
            arguments = backend.brightness_command(current_device, percent, current)
            self.status.setText("Applying brightness…")
            self.run_native(arguments, lambda result: self.read_status(
                ("brightness", (device.name, device.maximum, target)), result is not None), 30000)

        self.run_native(backend.BACKLIGHT_STATUS, checked)

    def open_assistance(self, action):
        if self._busy:
            return
        command = backend.assistance_command(action)
        started, _pid = QProcess.startDetached(command[0], list(command[1:]))
        self.status.setText("Requested the native accessibility or display tool." if started else
                            "This tool could not be opened. Check that it is installed.")
