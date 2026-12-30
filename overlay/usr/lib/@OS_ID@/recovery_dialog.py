"""Paksa's graphical recovery readiness and guided routes to existing recovery tools."""
from PyQt6.QtCore import QThread
from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QLabel, QPushButton,
                             QGridLayout, QPlainTextEdit, QVBoxLayout)

from recovery_readiness import OS_ID, collect_recovery


class RecoveryCheck(QThread):
    def __init__(self, live, parent):
        super().__init__(parent)
        self.live = live
        self.rows = None

    def run(self):
        try:
            self.rows = collect_recovery(self.live)
        except Exception:
            self.rows = None


class RecoveryCenter(QDialog):
    def __init__(self, parent, live=False):
        super().__init__(parent)
        self.live = live
        self.worker = None
        self.target = None
        self.setWindowTitle("Paksa Recovery Center")
        self.resize(650, 540)
        layout = QVBoxLayout(self)
        summary = QLabel("Review your recovery options before making changes. A check is not a guarantee that a backup, snapshot or bootloader can be restored.")
        summary.setWordWrap(True)
        layout.addWidget(summary)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setAccessibleName("Recovery readiness results")
        layout.addWidget(self.report, 1)
        self.refresh_button = QPushButton("Check readiness")
        self.refresh_button.clicked.connect(self.refresh)
        layout.addWidget(self.refresh_button)
        self.actions = []
        grid = QGridLayout()
        if not live:
            routes = (("Personal file backup", [f"{OS_ID}-backup"]),
                      ("System restore points", ["timeshift-launcher"]),
                      ("Software Diagnostics", [f"{OS_ID}-jobs", "--page", "Software Diagnostics"]),
                      ("Secure Startup Repair", "startup-repair"),
                      ("Guided Offline Recovery", "offline-recovery"),
                      ("Secure System Reset and Rollback", "secure-reset"),
                      ("Startup Diagnostics", [f"{OS_ID}-jobs", "--page", "Startup Diagnostics"]),
                      ("Check and repair", "repair"),
                      ("Review updates", ["plasma-discover", "--mode", "update"]),
                      ("Create recovery USB", "recovery-media"))
            for index, (title, route) in enumerate(routes):
                button = QPushButton(title)
                button.clicked.connect(lambda _checked=False, command=route: self.choose(command))
                grid.addWidget(button, index // 2, index % 2)
                self.actions.append(button)
        else:
            guidance = QLabel("If the installed system cannot start, use trusted installation media and seek help before changing partitions, restoring snapshots or reinstalling. Encrypted volumes require their recovery credentials. This screen does not repair an offline installation.")
            guidance.setWordWrap(True)
            layout.addWidget(guidance)
            button = QPushButton("Guided Offline Recovery")
            button.clicked.connect(lambda: self.choose("offline-recovery"))
            grid.addWidget(button, 0, 0)
            self.actions.append(button)
            button = QPushButton("Secure System Reset and Rollback")
            button.clicked.connect(lambda: self.choose("secure-reset"))
            grid.addWidget(button, 0, 1)
            self.actions.append(button)
        layout.addLayout(grid)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.refresh()

    def refresh(self):
        if self.worker is not None:
            return
        self.report.setPlainText("Checking local recovery readiness…")
        self.refresh_button.setEnabled(False)
        self.buttons.setEnabled(False)
        for button in self.actions:
            button.setEnabled(False)
        self.worker = RecoveryCheck(self.live, self)
        self.worker.finished.connect(self.show_results)
        self.worker.start()

    def show_results(self):
        worker = self.worker
        self.worker = None
        rows = worker.rows
        worker.deleteLater()
        if rows is None:
            self.report.setPlainText("Readiness could not be checked. Try again or open a diagnostic tool.")
        else:
            self.report.setPlainText("\n\n".join(f"{title} — {status}\n{detail}" for title, status, detail in rows))
        self.refresh_button.setEnabled(True)
        self.buttons.setEnabled(True)
        for button in self.actions:
            button.setEnabled(True)

    def choose(self, command):
        if self.worker is None and (not self.live or command in ("offline-recovery", "secure-reset")):
            self.target = command
            self.accept()

    def reject(self):
        if self.worker is None:
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
        else:
            super().closeEvent(event)
