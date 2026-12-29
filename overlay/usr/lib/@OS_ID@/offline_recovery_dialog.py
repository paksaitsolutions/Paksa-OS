"""A graphical offline recovery guide. Native disk tools are never started automatically."""
from PyQt6.QtCore import QThread
from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QLabel,
                             QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout)

from offline_recovery import DISK_TOOL, collect_offline, describe_device, guidance, overview


class InventoryTask(QThread):
    def __init__(self, live, parent):
        super().__init__(parent)
        self.live = live
        self.result = {}

    def run(self):
        try:
            self.result = collect_offline(self.live)
        except Exception:
            self.result = {"state": "unavailable", "devices": []}


class OfflineRecovery(QDialog):
    def __init__(self, parent, live=False):
        super().__init__(parent)
        self.live = live
        self.worker = None
        self.result = {}
        self.target = None
        self.setWindowTitle("Paksa Guided Offline Recovery")
        self.resize(690, 590)
        layout = QVBoxLayout(self)
        intro = QLabel("Review disks and recovery guidance without mounting or modifying storage. "
                       "Always protect your files before attempting repairs.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setAccessibleName("Offline storage inventory")
        layout.addWidget(self.report, 2)
        self.selection = QComboBox()
        self.selection.setAccessibleName("Disk or volume to review")
        self.selection.currentIndexChanged.connect(self.review)
        layout.addWidget(self.selection)
        self.detail = QPlainTextEdit()
        self.detail.setReadOnly(True)
        self.detail.setAccessibleName("Selected volume recovery advice")
        layout.addWidget(self.detail, 1)
        self.refresh_button = QPushButton("Refresh inventory")
        self.refresh_button.clicked.connect(self.refresh)
        layout.addWidget(self.refresh_button)
        self.disk_button = QPushButton("Open KDE Partition Manager")
        self.disk_button.setEnabled(False)
        self.disk_button.clicked.connect(self.open_disk_tool)
        self.disk_button.setVisible(live)
        layout.addWidget(self.disk_button)
        self.media_button = QPushButton("Prepare verified recovery USB")
        self.media_button.clicked.connect(self.prepare_media)
        self.media_button.setVisible(not live)
        layout.addWidget(self.media_button)
        self.refresh_button.setVisible(live)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        self.refresh()

    def refresh(self):
        if self.worker is not None:
            return
        self.result = {}
        self.selection.clear()
        self.selection.setEnabled(False)
        self.disk_button.setEnabled(False)
        self.media_button.setEnabled(False)
        self.refresh_button.setEnabled(False)
        self.buttons.setEnabled(False)
        self.report.setPlainText("Checking local disk inventory…" if self.live else "Preparing recovery guidance…")
        self.detail.clear()
        self.worker = InventoryTask(self.live, self)
        self.worker.finished.connect(self.show_results)
        self.worker.start()

    def show_results(self):
        worker = self.worker
        self.worker = None
        self.result = worker.result
        self.report.setPlainText(overview(self.result))
        self.selection.addItem("Select a disk or volume", None)
        if self.result.get("state") == "available":
            for row in self.result["devices"]:
                self.selection.addItem(describe_device(row), row["name"])
        self.selection.setEnabled(self.selection.count() > 1)
        self.disk_button.setEnabled(self.live and self.result.get("state") == "available"
                                    and any(not row["live"] for row in self.result["devices"]))
        self.media_button.setEnabled(not self.live)
        self.refresh_button.setEnabled(True)
        self.buttons.setEnabled(True)
        self.review()
        worker.deleteLater()

    def review(self, *_):
        name = self.selection.currentData()
        row = next((r for r in self.result.get("devices", []) if r["name"] == name), None)
        self.detail.setPlainText(guidance(row) if row else "Choose an inventory entry for targeted guidance.")

    def open_disk_tool(self):
        if not self.live or self.worker is not None or not self.disk_button.isEnabled():
            return
        answer = QMessageBox.warning(
            self, "Review disks carefully",
            "KDE Partition Manager is a separate tool that can erase files or change partitions. "
            "No device is selected for you. Use it to review only unless you have verified the correct device, "
            "a separate backup and a safe repair plan.",
            QMessageBox.StandardButton.Open | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if answer == QMessageBox.StandardButton.Open:
            self.target = list(DISK_TOOL)
            self.accept()

    def prepare_media(self):
        if not self.live and self.worker is None:
            self.target = "recovery-media"
            self.accept()

    def reject(self):
        if self.worker is None:
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
        else:
            super().closeEvent(event)
