"""Paksa's in-Center controls. Native OS policy is the only authority."""
import time

from PyQt6.QtCore import Qt, QProcess, QProcessEnvironment, QTimer
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
                             QLabel, QMessageBox, QPushButton, QSpinBox, QComboBox,
                             QVBoxLayout)

import settings_backend as backend


def plain_label(text=""):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setWordWrap(True)
    return widget


class NativeDialog(QDialog):
    """Run a fixed executable/argument vector asynchronously, with a bounded wait."""
    def __init__(self, title, parent):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(440)
        self._process = None
        self._busy = False
        self.body = QVBoxLayout(self)
        self.status = plain_label()
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.buttons.rejected.connect(self.reject)

    def finish_layout(self):
        self.body.addWidget(self.status)
        self.body.addWidget(self.buttons)

    def busy(self, value):
        self._busy = value
        self.buttons.setEnabled(not value)
        self.update_controls()

    def reject(self):
        if not self._busy:
            super().reject()

    def closeEvent(self, event):
        if self._busy:
            event.ignore()
        else:
            super().closeEvent(event)

    def run_native(self, arguments, done, timeout_ms=5000):
        if self._process is not None:
            raise RuntimeError("A native operation is already active")
        process = self._process = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("LC_ALL", "C")
        process.setProcessEnvironment(env)
        timer = QTimer(process)
        timer.setSingleShot(True)
        timer.setInterval(timeout_ms)
        timed_out = False

        def finish(success):
            if self._process is not process:
                return
            timer.stop()
            self._process = None
            output = bytes(process.readAllStandardOutput()).decode(errors="replace")
            process.deleteLater()
            # A failed native call is never presented as success, including timeout.
            done(output if success and not timed_out else None)

        def timeout():
            nonlocal timed_out
            timed_out = True
            process.kill()

        timer.timeout.connect(timeout)
        process.finished.connect(lambda code, status: finish(
            code == 0 and status == QProcess.ExitStatus.NormalExit))
        process.errorOccurred.connect(lambda error: finish(False)
                                      if error == QProcess.ProcessError.FailedToStart else None)
        timer.start()
        process.start(arguments[0], list(arguments[1:]))


class QuickControls(NativeDialog):
    def __init__(self, parent=None):
        super().__init__("Quick controls", parent)
        self.wifi = self.audio = None
        self.body.addWidget(plain_label("Change Wi-Fi and speaker volume here. These settings use your current desktop services."))
        self.wifi_label = plain_label("Reading Wi-Fi status…")
        self.wifi_button = QPushButton("Change Wi-Fi")
        self.wifi_button.clicked.connect(self.change_wifi)
        form = QFormLayout()
        form.addRow("Wi-Fi", self.wifi_label)
        form.addRow("", self.wifi_button)
        self.audio_label = plain_label("Reading audio status…")
        self.volume = QSpinBox()
        self.volume.setRange(0, 100)
        self.volume.setSuffix("%")
        self.volume.setAccessibleName("Speaker volume percentage")
        self.apply_volume = QPushButton("Apply volume")
        self.apply_volume.clicked.connect(self.change_volume)
        self.mute_button = QPushButton("Change mute")
        self.mute_button.clicked.connect(self.change_mute)
        controls = QHBoxLayout()
        controls.addWidget(self.volume)
        controls.addWidget(self.apply_volume)
        form.addRow("Speakers", self.audio_label)
        form.addRow("Volume", controls)
        form.addRow("", self.mute_button)
        self.body.addLayout(form)
        self.refresh_button = QPushButton("Refresh status")
        self.refresh_button.clicked.connect(self.refresh_status)
        self.body.addWidget(self.refresh_button)
        self.finish_layout()
        self.update_controls()
        QTimer.singleShot(0, self.refresh_status)

    def update_controls(self):
        ready = not self._busy
        self.wifi_button.setEnabled(ready and self.wifi is not None)
        for control in (self.volume, self.apply_volume, self.mute_button):
            control.setEnabled(ready and self.audio is not None)
        self.refresh_button.setEnabled(ready)

    def refresh_status(self, *_):
        if not self._busy:
            self.busy(True)
            self.read_status()

    def read_status(self, expected=None, operation_ok=True):
        def wifi_read(output):
            self.wifi = backend.wifi_status(output)
            self.wifi_label.setText("Unavailable" if self.wifi is None else
                                    ("Radio enabled" if self.wifi else "Radio disabled"))
            self.wifi_button.setText("Turn Wi-Fi off" if self.wifi else "Turn Wi-Fi on")
            self.run_native(backend.AUDIO_STATUS, audio_read)

        def audio_read(output):
            self.audio = backend.audio_status(output)
            if self.audio is None:
                self.audio_label.setText("No default audio output available")
            else:
                percent, muted = self.audio
                self.audio_label.setText(f"{percent}% — " + ("muted" if muted else "unmuted"))
                self.volume.setValue(min(percent, 100))
                self.mute_button.setText("Unmute" if muted else "Mute")
            if expected is not None:
                kind, wanted = expected
                obtained = (self.wifi if kind == "wifi" else
                            (self.audio[0 if kind == "volume" else 1] if self.audio is not None else None))
                self.status.setText("Change confirmed." if operation_ok and wanted == obtained else
                                    "The change was not confirmed. Review the current status.")
            elif self.wifi is None or self.audio is None:
                self.status.setText("Some controls are unavailable. Connect the device and refresh.")
            else:
                self.status.setText("")
            self.busy(False)
        self.run_native(backend.WIFI_STATUS, wifi_read)

    def change(self, arguments, expected):
        if self._busy:
            return
        self.busy(True)
        self.status.setText("Applying change…")
        self.run_native(arguments, lambda result: self.read_status(expected, result is not None), 30000)

    def change_wifi(self):
        if self.wifi is None or self._busy:
            return
        target = not self.wifi
        if not target and QMessageBox.question(self, "Turn off Wi-Fi",
                "This can disconnect your computer from the network. Turn Wi-Fi off?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self.change(backend.wifi_command(target), ("wifi", target))

    def change_volume(self):
        if self.audio is not None:
            value = self.volume.value()
            self.change(backend.volume_command(value), ("volume", value))

    def change_mute(self):
        if self.audio is not None:
            value = not self.audio[1]
            self.change(backend.mute_command(value), ("mute", value))


class RestartSchedule(NativeDialog):
    def __init__(self, parent=None, live=False):
        super().__init__("Schedule a restart", parent)
        self.live, self.schedule = live, None
        self.body.addWidget(plain_label("A scheduled restart affects the whole computer, including other signed-in people. Save work before the scheduled time. Native system authorization may be required."))
        self.schedule_label = plain_label("Reading restart schedule…")
        self.body.addWidget(self.schedule_label)
        row = QHBoxLayout()
        self.delay = QComboBox()
        self.delay.setAccessibleName("Restart after")
        for minutes in backend.DELAYS:
            self.delay.addItem(f"{minutes} minutes", minutes)
        row.addWidget(self.delay)
        self.schedule_button = QPushButton("Schedule restart")
        self.schedule_button.clicked.connect(self.request_schedule)
        row.addWidget(self.schedule_button)
        self.body.addLayout(row)
        self.cancel_button = QPushButton("Cancel scheduled restart")
        self.cancel_button.clicked.connect(self.request_cancel)
        self.body.addWidget(self.cancel_button)
        self.body.addWidget(plain_label("To postpone, cancel the scheduled restart and choose a new delay. The system may prevent a restart when other activity is blocking it."))
        self.refresh_button = QPushButton("Refresh schedule")
        self.refresh_button.clicked.connect(self.refresh_status)
        self.body.addWidget(self.refresh_button)
        self.finish_layout()
        self.update_controls()
        QTimer.singleShot(0, self.refresh_status)

    def update_controls(self):
        ready = not self._busy and not self.live
        self.refresh_button.setEnabled(ready)
        self.delay.setEnabled(ready and self.schedule == ("", 0))
        self.schedule_button.setEnabled(ready and self.schedule == ("", 0))
        self.cancel_button.setEnabled(ready and self.schedule is not None and self.schedule[0] == "reboot")

    def refresh_status(self, *_):
        if self._busy:
            return
        if self.live:
            self.schedule_label.setText("Restart scheduling is not available in a live session.")
            return
        self.busy(True)
        self.read_schedule()

    def read_schedule(self, operation=None, command_ok=False, target=None):
        def read(output):
            self.schedule = backend.restart_status(output)
            self.schedule_label.setText(backend.schedule_text(self.schedule))
            if operation == "schedule":
                confirmed = (self.schedule is not None and self.schedule[0] == "reboot"
                             and target is not None and abs(self.schedule[1] / 1_000_000 - target) < 120)
                self.status.setText("Restart scheduled. Save your work before that time." if command_ok and confirmed else
                                    "Scheduling was not confirmed. Check the current schedule before trying again.")
            elif operation == "cancel":
                self.status.setText("Restart cancelled." if command_ok and self.schedule == ("", 0) else
                                    "Cancellation was not confirmed. Check the current schedule.")
            self.busy(False)
        self.run_native(backend.RESTART_STATUS, read)

    def request_schedule(self):
        if self._busy or self.live or self.schedule != ("", 0):
            return
        minutes = self.delay.currentData()
        if QMessageBox.question(self, "Confirm scheduled restart",
                f"Restart the whole computer in {minutes} minutes? Save all your work first. "
                "The computer may restart even if applications are still open.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self.mutate("schedule", ("", 0), minutes)

    def request_cancel(self):
        if self._busy or self.live or self.schedule is None or self.schedule[0] != "reboot":
            return
        expected = self.schedule
        if QMessageBox.question(self, "Cancel system-wide restart",
                "Cancel the restart currently shown? Other people may be expecting this restart.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            self.mutate("cancel", expected)

    def mutate(self, operation, expected, minutes=None):
        self.busy(True)
        self.status.setText("Checking the current schedule…")

        def checked(output):
            current = backend.restart_status(output)
            try:
                arguments = (backend.schedule_command(minutes, current, self.live) if operation == "schedule" else
                             backend.cancel_command(expected, current, self.live))
            except ValueError:
                self.schedule = current
                self.schedule_label.setText(backend.schedule_text(current))
                self.status.setText("The schedule changed or cannot be read. Review it before trying again.")
                self.busy(False)
                return
            target = time.time() + minutes * 60 if operation == "schedule" else None
            self.status.setText("Waiting for the system to confirm…")
            self.run_native(arguments, lambda result: self.read_schedule(operation, result is not None, target), 30000)
        # Recheck immediately before changes, never overwrite a known existing schedule.
        self.run_native(backend.RESTART_STATUS, checked)


class DeviceOverview(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About this computer")
        self.setMinimumWidth(440)
        body = QVBoxLayout(self)
        body.addWidget(plain_label("Hardware and system information reported by this computer."))
        form = QFormLayout()
        for name, value in backend.device_details():
            label = plain_label(value)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            form.addRow(name, label)
        body.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        body.addWidget(buttons)
