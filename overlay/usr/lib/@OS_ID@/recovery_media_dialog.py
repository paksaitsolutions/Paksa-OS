"""Graphical ISO verification and explicit native writer hand-off."""
from PyQt6.QtCore import QThread, Qt, QProcess, pyqtSignal
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QLabel, QLineEdit,
                             QMessageBox, QProgressBar, QPushButton, QVBoxLayout)

import recovery_media as backend


def words(text):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


class VerifyWorker(QThread):
    progress = pyqtSignal(int)

    def __init__(self, path, checksum, parent):
        super().__init__(parent)
        self.path, self.checksum = path, checksum
        self.checked = None
        self.error = None

    def run(self):
        try:
            self.checked = backend.verify_image(self.path, self.checksum,
                                                self.isInterruptionRequested, self.progress.emit)
        except backend.MediaError as error:
            self.error = str(error)
        except Exception:
            self.error = "Verification could not complete. No USB device was written."


class RecoveryMedia(QDialog):
    def __init__(self, parent, live=False):
        super().__init__(parent)
        self.live = live
        self.path = ""
        self.checked = None
        self.worker = None
        self.cancelled = False
        self.setWindowTitle("Paksa Recovery USB")
        self.resize(600, 500)
        layout = QVBoxLayout(self)
        layout.addWidget(words("1. Download the official Paksa ISO and obtain its SHA-256 checksum from a trusted release. Verify build provenance separately. A checksum match alone does not prove authenticity or that an image will boot."))
        self.file_label = words("No ISO selected")
        self.file_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(self.file_label)
        self.pick = QPushButton("Choose ISO…")
        self.pick.clicked.connect(self.select_image)
        layout.addWidget(self.pick)
        layout.addWidget(words("2. Paste the expected SHA-256 (64 hexadecimal characters)."))
        self.checksum = QLineEdit()
        self.checksum.setAccessibleName("Expected SHA-256")
        self.checksum.setMaxLength(128)
        self.checksum.textChanged.connect(self.invalidate)
        layout.addWidget(self.checksum)
        self.verify = QPushButton("Verify ISO")
        self.verify.clicked.connect(self.start_check)
        layout.addWidget(self.verify)
        self.progress = QProgressBar()
        self.progress.setAccessibleName("ISO verification progress")
        layout.addWidget(self.progress)
        self.status = words("Select an ISO and enter its trusted checksum.")
        layout.addWidget(self.status)
        layout.addWidget(words("3. Writing an image erases the selected USB drive. Back up its contents, disconnect other removable drives, and select the verified image and intended USB drive in KDE ISO Image Writer. Paksa never chooses a drive, writes it, or bypasses authentication."))
        self.open_writer = QPushButton("Open KDE ISO Image Writer")
        self.open_writer.clicked.connect(self.launch_writer)
        layout.addWidget(self.open_writer)
        self.availability = words("")
        layout.addWidget(self.availability)
        self.cancel = QPushButton("Cancel verification")
        self.cancel.clicked.connect(self.cancel_check)
        layout.addWidget(self.cancel)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.update_controls()

    def update_controls(self):
        active = self.worker is not None
        installed = backend.writer_available()
        allowed = backend.policy_allows_writer()
        self.pick.setEnabled(not active)
        self.checksum.setEnabled(not active)
        self.verify.setEnabled(not active and bool(self.path and self.checksum.text().strip()))
        self.cancel.setEnabled(active)
        self.buttons.setEnabled(not active)
        self.open_writer.setEnabled(not active and self.checked is not None and installed and allowed and not self.live)
        if self.live:
            self.availability.setText("USB writing is unavailable in the live session. Verify media on an installed trusted computer.")
        elif not allowed:
            self.availability.setText("USB writing is restricted or policy could not be checked. Contact your administrator.")
        elif not installed:
            self.availability.setText("KDE ISO Image Writer is not installed yet. It is available after the normal Paksa app download, or through Discover.")
        else:
            self.availability.setText("The native writer is available. Choose the exact verified image again in the writer.")

    def select_image(self):
        path, _filter = QFileDialog.getOpenFileName(self, "Choose Paksa ISO", "", "ISO images (*.iso *.ISO)")
        if path:
            self.path = path
            self.file_label.setText(path)
            self.invalidate()

    def invalidate(self, *_):
        self.checked = None
        self.progress.setValue(0)
        self.status.setText("Select an ISO and enter its trusted checksum, then verify.")
        self.update_controls()

    def start_check(self):
        if self.worker is not None or not self.path:
            return
        self.checked = None
        self.progress.setValue(0)
        try:
            checksum = backend.expected_digest(self.checksum.text())
        except backend.MediaError as error:
            self.status.setText(str(error))
            self.update_controls()
            return
        self.cancelled = False
        self.status.setText("Verifying ISO…")
        self.worker = VerifyWorker(self.path, checksum, self)
        self.worker.progress.connect(self.progress.setValue)
        self.worker.finished.connect(self.show_result)
        self.update_controls()
        self.worker.start()

    def cancel_check(self):
        if self.worker is not None:
            self.cancelled = True
            self.worker.requestInterruption()
            self.status.setText("Cancelling verification…")

    def show_result(self):
        worker = self.worker
        self.worker = None
        # An interruption after the final byte still invalidates this verification.
        if self.cancelled:
            self.checked = None
            self.status.setText("Verification cancelled. No USB device was written.")
        else:
            self.checked = worker.checked
            self.status.setText(worker.error or "SHA-256 matches the supplied checksum. Bootability and provenance are not verified.")
        worker.deleteLater()
        self.update_controls()

    def launch_writer(self):
        if self.worker is not None or self.live or self.checked is None:
            return
        if not backend.writer_available() or not backend.policy_allows_writer():
            self.update_controls()
            return
        if not backend.unchanged(self.path, self.checked):
            self.invalidate()
            self.status.setText("The ISO changed or moved. Verify it again before opening the writer.")
            return
        reply = QMessageBox.warning(self, "Confirm recovery media",
            "Writing will erase the USB drive selected in KDE ISO Image Writer. Back up the USB and confirm the exact image and drive in the writer. Open it now?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if reply != QMessageBox.StandardButton.Yes:
            return
        if not backend.unchanged(self.path, self.checked):
            self.invalidate()
            self.status.setText("The ISO changed. Verify it again.")
            return
        if not backend.writer_available() or not backend.policy_allows_writer():
            self.update_controls()
            return
        # No device or unchecked file argument is passed; native UI controls all writing.
        started, _pid = QProcess.startDetached(backend.WRITER, [])
        self.status.setText("Writer opened. Select the same verified ISO and your intended USB. Boot testing remains necessary."
                            if started else "The writer could not be opened. No USB write was started.")

    def reject(self):
        if self.worker is not None:
            self.cancel_check()
        else:
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            self.cancel_check()
            event.ignore()
        else:
            super().closeEvent(event)
