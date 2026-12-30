"""Backup-first system reset/rollback guide with explicit, fixed native handoffs."""
from PyQt6.QtCore import QThread, Qt
from PyQt6.QtWidgets import (QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit,
                             QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QFrame, QSizePolicy,
                             QVBoxLayout, QWidget)

from reset_recovery import CHECKLIST, CONFIRM_WORD, POST_RECOVERY, collect_reset, describe_reset, gate, route_for


class ResetCheck(QThread):
    def __init__(self, live, parent):
        super().__init__(parent)
        self.live = live
        self.status = {}

    def run(self):
        try:
            self.status = collect_reset(self.live)
        except Exception:
            self.status = {"session": "unknown", "management": "unknown", "available": ()}


class ResetRecovery(QDialog):
    def __init__(self, parent, live=False):
        super().__init__(parent)
        self.live, self.worker = live, None
        self.status, self.target = {}, None
        self.action = "reinstall" if live else "rollback"
        self.setWindowTitle("Paksa Secure System Reset and Rollback")
        self.resize(710, 680)
        outer = QVBoxLayout(self)
        # Preserve readable recovery instructions at low resolution and large
        # text sizes. Close remains outside the scrollable content.
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        area.setWidget(content)
        outer.addWidget(area, 1)
        title = QLabel("Reinstall Paksa from trusted live media" if live else "Prepare a system rollback or reinstall")
        title.setWordWrap(True)
        layout.addWidget(title)
        self.report = QPlainTextEdit()
        self.report.setReadOnly(True)
        self.report.setMinimumHeight(90)
        self.report.setAccessibleName("Recovery readiness")
        layout.addWidget(self.report, 1)
        self.prepare = QPushButton("Review offline disks" if live else "Open personal backup")
        self.prepare.clicked.connect(lambda: self.open_preparation("offline" if self.live else "backup"))
        layout.addWidget(self.prepare)
        self.media = QPushButton("Prepare verified recovery USB")
        self.media.setVisible(not live)
        self.media.clicked.connect(lambda: self.open_preparation("media"))
        layout.addWidget(self.media)
        self.refresh_button = QPushButton("Refresh readiness")
        self.refresh_button.clicked.connect(self.refresh)
        layout.addWidget(self.refresh_button)
        self.checks = []
        for text in CHECKLIST[self.action]:
            # Use a separate wrapping label to keep the full statement readable.
            checkbox = QCheckBox()
            checkbox.setAccessibleName(text)
            label = QLabel(text)
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setBuddy(checkbox)
            line = QHBoxLayout()
            line.addWidget(checkbox)
            line.addWidget(label, 1)
            layout.addLayout(line)
            checkbox.toggled.connect(self.update_action)
            self.checks.append(checkbox)
        word = CONFIRM_WORD[self.action]
        label = QLabel(f"Type {word} to confirm you understand the risk:")
        label.setWordWrap(True)
        layout.addWidget(label)
        self.confirmation = QLineEdit()
        self.confirmation.setAccessibleName(f"Type {word}")
        label.setBuddy(self.confirmation)
        self.confirmation.textChanged.connect(self.update_action)
        layout.addWidget(self.confirmation)
        self.handoff = QPushButton("Open native installer" if live else "Open Timeshift rollback review")
        self.handoff.clicked.connect(self.confirm)
        layout.addWidget(self.handoff)
        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.notice)
        post = QLabel(POST_RECOVERY)
        post.setWordWrap(True)
        layout.addWidget(post)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.buttons.rejected.connect(self.reject)
        outer.addWidget(self.buttons)
        for label in content.findChildren(QLabel):
            if label.wordWrap():
                label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.refresh()

    def checks_value(self):
        return [box.isChecked() for box in self.checks]

    def update_action(self, *_):
        self.handoff.setEnabled(self.worker is None and route_for(
            self.status, self.action, self.checks_value(), self.confirmation.text()) is not None)

    def refresh(self):
        if self.worker is not None:
            return
        self.status = {}
        self.notice.clear()
        self.report.setPlainText("Checking recovery readiness…")
        for box in self.checks:
            box.setChecked(False)
            box.setEnabled(False)
        self.confirmation.clear()
        self.confirmation.setEnabled(False)
        for button in (self.prepare, self.media, self.refresh_button, self.handoff, self.buttons):
            button.setEnabled(False)
        self.worker = ResetCheck(self.live, self)
        self.worker.finished.connect(self.show_results)
        self.worker.start()

    def show_results(self):
        worker = self.worker
        self.worker = None
        self.status = worker.status
        self.report.setPlainText(describe_reset(self.status))
        available = self.status.get("available", ())
        self.prepare.setEnabled(("offline" if self.live else "backup") in available)
        self.media.setEnabled("media" in available)
        offered = self.action in available
        for box in self.checks:
            box.setEnabled(offered)
        self.confirmation.setEnabled(offered)
        if not offered:
            self.notice.setText("The native recovery handoff is unavailable or blocked by preflight. Review the readiness information.")
        self.refresh_button.setEnabled(True)
        self.buttons.setEnabled(True)
        self.update_action()
        worker.deleteLater()

    def open_preparation(self, action):
        if self.worker is not None or route_for(self.status, action) is None:
            return
        target = route_for(gate(self.live), action)
        if target is None:
            self.refresh()
            self.notice.setText("Preflight changed; check readiness again.")
            return
        self.target = target
        self.accept()

    def confirm(self):
        if self.worker is not None or route_for(self.status, self.action, self.checks_value(), self.confirmation.text()) is None:
            return
        risk = ("The installer may erase your files, applications, partitions and other operating systems. "
                "This guide will not select a disk or start an installation." if self.live else
                "Timeshift may replace system files and settings and restore older security configuration. "
                "This guide will not select a snapshot or start a restore.")
        reply = QMessageBox.warning(self, "Confirm native tool handoff",
                                    risk + " Review the native tool carefully before authorizing any changes.",
                                    QMessageBox.StandardButton.Open | QMessageBox.StandardButton.Cancel,
                                    QMessageBox.StandardButton.Cancel)
        if reply != QMessageBox.StandardButton.Open:
            return
        # Re-read session, management marker and tool availability after confirmation.
        target = route_for(gate(self.live), self.action, self.checks_value(), self.confirmation.text())
        if target is None:
            self.refresh()
            self.notice.setText("Preflight changed; check readiness again.")
            return
        self.target = target
        self.accept()

    def reject(self):
        if self.worker is None:
            super().reject()

    def closeEvent(self, event):
        if self.worker is not None:
            event.ignore()
        else:
            super().closeEvent(event)
