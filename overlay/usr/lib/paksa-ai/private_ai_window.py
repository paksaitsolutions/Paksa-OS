"""The window that installs the private AI: one choice, one button."""
import os

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QButtonGroup, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QRadioButton, QVBoxLayout

import private_ai

LIVE = private_ai.LIVE


class Work(QThread):
    progress = pyqtSignal(int, float)  # percent, bytes done (a plain int is too small for them)
    ended = pyqtSignal(object)

    def __init__(self, job, parent):
        super().__init__(parent); self.job = job

    def run(self):
        shown = [-1]
        def progress(done, size):
            if (percent := done * 100 // size) != shown[0]: shown[0] = percent; self.progress.emit(percent, float(done))
        try: self.job(progress, self.isInterruptionRequested); self.ended.emit(None)
        except Exception as error: self.ended.emit(error)


def wide(window): return min(max(560, window.fontMetrics().averageCharWidth() * 76), window.screen().availableGeometry().width() - 40)


def fit(window):
    """Wrapped text needs more height with larger letters; Qt does not see to that by itself."""
    box = window.layout(); box.activate(); need = min(max(0, box.totalHeightForWidth(window.width())), window.screen().availableGeometry().height() - 40)
    window.setMinimumHeight(need); window.resize(window.width(), max(window.height(), need))


class PrivateAI(QDialog):
    """Accepted when there is a private AI that can be used."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.work = None; self.setWindowTitle("Private AI"); self.setMinimumWidth(wide(self))
        box = QVBoxLayout(self); box.setContentsMargins(24, 20, 24, 16); box.setSpacing(8)
        title = QLabel("An AI that stays on this computer"); font = title.font(); font.setPointSize(16); font.setBold(True); title.setFont(font); box.addWidget(title)
        about = QLabel("Ask anything without an account. What you type never leaves this computer, and it works without internet. It knows less than the big online services and can be wrong, so check what matters.")
        about.setWordWrap(True); box.addWidget(about); box.addSpacing(6)
        self.now = QLabel(); self.now.setWordWrap(True); font = self.now.font(); font.setBold(True); self.now.setFont(font); box.addWidget(self.now)
        self.group, self.choices, self.notes = QButtonGroup(self), {}, {}
        for name, model in private_ai.MODELS.items():
            choice = self.choices[name] = QRadioButton(); font = choice.font(); font.setBold(True); choice.setFont(font); self.group.addButton(choice); box.addWidget(choice)
            note = self.notes[name] = QLabel(); note.setWordWrap(True); note.setContentsMargins(26, 0, 0, 6); box.addWidget(note)
        self.group.buttonToggled.connect(lambda *_: self.update_button())
        self.bar, self.state = QProgressBar(), QLabel(); self.state.setWordWrap(True); box.addWidget(self.bar); box.addWidget(self.state); self.bar.hide(); self.state.hide()
        row = QHBoxLayout(); box.addSpacing(6); box.addLayout(row)
        self.file = QPushButton("Use a file"); self.file.setToolTip("For computers without internet: choose a model file that was downloaded on another computer."); self.file.clicked.connect(self.from_file)
        self.away = QPushButton("Remove"); self.away.clicked.connect(self.take_away)
        self.close_button = QPushButton("Close"); self.close_button.clicked.connect(self.stop_or_close)
        self.install = QPushButton(); self.install.setDefault(True); self.install.clicked.connect(self.get)
        row.addWidget(self.file); row.addWidget(self.away); row.addStretch(1); row.addWidget(self.close_button); row.addWidget(self.install)
        self.refresh()

    def showEvent(self, event): super().showEvent(event); fit(self)

    def refresh(self):
        memory, cores, free = private_ai.computer(); best = private_ai.suggested(memory, cores, free); found = private_ai.installed(); have = found and found[0]
        own = bool(found and found[1].startswith(private_ai.folder()))
        for name, model in private_ai.MODELS.items():
            why = private_ai.fits(name, memory, free) if name != have else ""
            if LIVE and name != have: why = why or "Install the system first."
            self.choices[name].setText(model["label"] + (" (installed)" if name == have else " (best for this computer)" if name == best else "")); self.choices[name].setEnabled(not why)
            self.notes[name].setText(f"{model['about']} Download {model['size'] / 1e9:.1f} GB, uses about {model['memory']:.1f} GB of memory while it answers." + (f" {why}" if why else ""))
        for name in (have, best):
            if name and self.choices[name].isEnabled(): self.choices[name].setChecked(True); break
        self.have = have
        self.now.setText("The private AI is installed and ready." if have else "" if best else "This computer has too little memory or free space for a private AI." if not LIVE else "You can add a private AI after installing the system."); self.now.setVisible(bool(self.now.text()))
        self.away.setVisible(own); self.file.setEnabled(not LIVE); self.update_button()

    def chosen(self): return next((n for n, c in self.choices.items() if c.isChecked() and c.isEnabled()), None)

    def update_button(self):
        name = self.chosen(); same = bool(name) and name == self.have and os.path.exists(private_ai.ENGINE); self.install.setEnabled(bool(name) and self.work is None)
        self.install.setText("Use it" if same else f"Install ({private_ai.MODELS[name]['size'] / 1e9:.1f} GB)" if name else "Install")

    def get(self):
        name = self.chosen()
        if name == self.have and os.path.exists(private_ai.ENGINE): return self.accept()
        def job(progress, cancelled):
            private_ai.need("private-ai", private_ai.ENGINE)
            if name != self.have: private_ai.download(name, progress, cancelled)
        self.begin(job, private_ai.MODELS[name]["size"], "Downloading")

    def from_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a model file", os.path.expanduser("~"), "Models (*.gguf);;All files (*)")
        if path: self.begin(lambda progress, cancelled: (private_ai.need("private-ai", private_ai.ENGINE), private_ai.bring(path, progress, cancelled)), os.path.getsize(path), "Checking and copying")

    def begin(self, job, size, doing):
        for w in (*self.choices.values(), self.file, self.away, self.install): w.setEnabled(False)
        self.close_button.setText("Stop"); self.bar.setValue(0); self.bar.show(); self.state.setText(f"{doing}…"); self.state.show(); fit(self)
        self.work = Work(job, self); self.work.progress.connect(lambda percent, done: (self.bar.setValue(percent), self.state.setText(f"{doing}: {done / 1e9:.1f} of {size / 1e9:.1f} GB. You can go on working.")))
        self.work.ended.connect(self.ended); self.work.start()

    def ended(self, error):
        self.work.wait(); self.work = None; self.close_button.setText("Close"); self.close_button.setEnabled(True); self.bar.hide(); self.away.setEnabled(True); self.refresh()
        if error is None: private_ai.stop(); return self.accept()  # another model may still be running
        self.state.setText("Stopped. A download goes on where it was when you install again." if isinstance(error, private_ai.Stopped) else str(error) if isinstance(error, private_ai.Problem) else f"This did not work: {error}")

    def stop_or_close(self):
        if self.work: self.close_button.setEnabled(False); self.state.setText("Stopping…"); self.work.requestInterruption()
        else: super().reject()

    def reject(self): self.stop_or_close()  # Esc and the X of the window too

    def take_away(self):
        if QMessageBox.question(self, "Private AI", "Remove the private AI? You can download it again later. Your conversations stay.") != QMessageBox.StandardButton.Yes: return
        private_ai.remove(); self.refresh()
