"""Graphical selected-service startup repair; all work is off the GUI thread."""
from PyQt6.QtCore import QThread, Qt
from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QLabel,
                             QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout)

from startup_repair import SERVICES, collect_repair, repair_summary, retry_service


class StartupTask(QThread):
    def __init__(self, live, unit, parent):
        super().__init__(parent)
        self.live, self.unit = live, unit
        self.result, self.notice = {}, ""

    def run(self):
        try:
            if self.unit is not None:
                self.notice = retry_service(self.unit, self.live)
            self.result = collect_repair(self.live)
        except Exception:
            if self.unit is not None and not self.notice:
                self.notice = "The request could not be verified. Check startup status before retrying."


class StartupRepair(QDialog):
    def __init__(self, parent, live=False):
        super().__init__(parent)
        self.live, self.worker = live, None
        self.setWindowTitle("Paksa Secure Startup Repair")
        self.resize(640, 480)
        layout = QVBoxLayout(self)
        intro = QLabel("Check startup failures and retry one supported service. "
                       "Administrator authorization is required for a repair.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setAccessibleName("Startup repair status")
        layout.addWidget(self.report, 1)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.notice)
        self.services = QComboBox()
        self.services.setAccessibleName("Failed service to start")
        self.services.currentIndexChanged.connect(self.update_action)
        layout.addWidget(self.services)
        self.retry = QPushButton("Start selected service")
        self.retry.setEnabled(False)
        self.retry.clicked.connect(self.confirm)
        layout.addWidget(self.retry)
        self.refresh_button = QPushButton("Refresh startup status")
        self.refresh_button.clicked.connect(lambda: self.refresh())
        layout.addWidget(self.refresh_button)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.refresh()

    def update_action(self, *_):
        self.retry.setEnabled(not self.live and self.worker is None
                              and self.services.currentData() in SERVICES)

    def refresh(self, unit=None):
        if self.worker is not None or (unit is not None and (self.live or unit not in SERVICES)):
            return
        self.services.clear()
        self.services.setEnabled(False)
        self.retry.setEnabled(False)
        self.refresh_button.setEnabled(False)
        self.buttons.setEnabled(False)
        self.report.setPlainText("Checking startup status…" if unit is None else "Waiting for authorization and checking service status…")
        self.worker = StartupTask(self.live, unit, self)
        self.worker.finished.connect(self.show_results)
        self.worker.start()

    def show_results(self):
        worker = self.worker
        self.worker = None
        self.report.setPlainText(repair_summary(worker.result))
        self.notice.setText(worker.notice)
        self.services.addItem("Select an eligible service", None)
        if not self.live:
            for unit in worker.result.get("eligible", []):
                if unit in SERVICES:
                    self.services.addItem(SERVICES[unit], unit)
        self.services.setEnabled(not self.live and self.services.count() > 1)
        self.refresh_button.setEnabled(True)
        self.buttons.setEnabled(True)
        self.update_action()
        worker.deleteLater()

    def confirm(self):
        unit = self.services.currentData()
        if self.live or self.worker is not None or unit not in SERVICES:
            return
        choice = QMessageBox.question(
            self, "Confirm startup repair",
            f"Try starting {SERVICES[unit]} ({unit})? This may start that service and its normal dependencies. "
            "An administrator must authorize the request.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if choice == QMessageBox.StandardButton.Yes:
            self.refresh(unit)

    def reject(self):
        if self.worker is None:
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
        else:
            super().closeEvent(event)
