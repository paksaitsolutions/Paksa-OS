"""Talking with Paksa AI: listening, hands-free conversation and reading aloud, and the window that installs the private voice."""
import os, re

from PyQt6.QtCore import QObject, QSettings, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import QButtonGroup, QCheckBox, QComboBox, QDialog, QFileDialog, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QRadioButton, QVBoxLayout

import private_ai, private_voice
from private_ai_window import Work, fit, wide

FAREWELL = re.compile(r"(ok(ay)?,? |thanks?( you)?,? )*(stop( listening| talking)?|end( the)? (conversation|talk)|good ?bye|bye( bye)?|that'?s all|خدا ?حافظ|اللہ حافظ|بس)", re.I)


class Listener(QThread):
    """Records until the speaker has finished, then turns it into text. The sound stays in memory."""
    level, understanding = pyqtSignal(float), pyqtSignal()
    heard, failed = pyqtSignal(str), pyqtSignal(str)

    def __init__(self, parent, language, quiet, wait):
        super().__init__(parent); self.language, self.quiet, self.wait_for = language, quiet, wait; self.enough = self.cancelled = False

    def run(self):
        try:
            ear = private_voice.Ear(self.quiet); mic = private_voice.microphone()
            try:
                while not (self.enough or self.cancelled):
                    if not (data := mic.stdout.read(3200)): raise private_ai.Problem("The microphone could not be used. Check in Sound settings that one is connected and turned on.")
                    if ear.hear(data) or not ear.spoke and ear.seconds > self.wait_for: break
                    self.level.emit(ear.level)
            finally: mic.kill(); mic.wait(); mic.stdout.close()
            if self.cancelled: return
            if not ear.spoke: return self.heard.emit("")
            self.understanding.emit(); text = private_voice.understand(ear.recording(), self.language, lambda: self.cancelled)
            if not self.cancelled: self.heard.emit(text)
        except private_ai.Stopped: pass
        except Exception as error: self.cancelled or self.failed.emit(str(error))


class Talk(QObject):
    """state: "" nothing, "listen", "understand", "wait" for the answer, "speak"."""
    changed, words, trouble = pyqtSignal(), pyqtSignal(str), pyqtSignal(str)

    def __init__(self, parent):
        super().__init__(parent); self.state, self.hands_free, self.voice, self.listener, self.rest, self.finished, self.missed, self.level = "", False, None, None, "", False, 0, 0.0
        self.old = set(); self.settings = QSettings("PaksaIT", "PaksaAI"); self.clock = QTimer(self); self.clock.setInterval(150); self.clock.timeout.connect(self._look)

    def _set(self, state): self.state = state; self.changed.emit()

    # Listening
    def talk(self): self.hands_free, self.missed = True, 0; self.listen()
    def dictate(self): self.hands_free = False; self.listen()

    def listen(self):
        self.quiet(); self._forget_listener()
        ear = self.listener = Listener(self, self.settings.value("voice_language") or private_voice.own_language(), 1.2 if self.hands_free else 2.2, 20)
        ear.heard.connect(lambda text: self._heard(text) if ear is self.listener else None); ear.failed.connect(lambda text: self._failed(text) if ear is self.listener else None)
        ear.understanding.connect(lambda: self._set("understand") if ear is self.listener else None); ear.level.connect(lambda level: self._level(level) if ear is self.listener else None)
        self.level = 0.0; ear.start(); self._set("listen")

    def _level(self, level):
        if abs(level - self.level) > .04: self.level = level; self.changed.emit()

    def _forget_listener(self):
        if not (old := self.listener): return
        old.cancelled = True; self.listener = None; self.old.add(old); old.finished.connect(lambda: self.old.discard(old))
        if old.isFinished(): self.old.discard(old)

    def enough(self):
        """The user says that they have finished, or interrupts the voice."""
        if self.state == "listen" and self.listener: self.listener.enough = True
        elif self.state == "speak": self.listen() if self.hands_free else self.quiet()

    def _heard(self, text):
        self._forget_listener()
        if not self.hands_free: self._set(""); return self.words.emit(text)
        if not text:
            self.missed += 1
            return self.end() if self.missed > 1 else self.listen()  # nobody is there: the microphone does not stay on
        self.missed = 0
        if FAREWELL.fullmatch(text.strip(" .!?,،۔")): return self.end()
        self._set("wait"); self.words.emit(text)

    def _failed(self, text): self.end(); self.trouble.emit(text)

    # Speaking
    @property
    def follows(self): return self.state in ("wait", "speak") if self.hands_free else self.state in ("", "speak") and self.settings.value("voice_aloud", False, type=bool)

    def begin(self):
        """A new question was sent."""
        if self.state == "speak": self.quiet()
        self.rest = ""

    def piece(self, text):
        """The next words of an answer that is still being written."""
        if not self.follows: return
        now, self.rest = private_voice.cut(self.rest + text)
        if now.strip(): self._say(now)

    def complete(self, text=None):
        """The answer is there. text: all of it, if it did not come in pieces."""
        if not self.follows: self.rest = ""; return
        self._say(self.rest if text is None else text); self.rest = ""; self._done()

    def read(self, text): self.hands_free = False; self._forget_listener(); self.quiet(); self._say(text); self._done()

    def _say(self, text):
        if not (text := private_voice.spoken(text)): return
        try:
            if not self.voice: self.voice = private_voice.Voice(private_voice.language_of(text), float(self.settings.value("voice_speed", 1.0))); self.finished = False; self.clock.start()
            self.voice.say(text)
            if self.state != "speak": self._set("speak")
        except (OSError, ValueError, private_ai.Problem) as error: self._failed(str(error))

    def _done(self):
        if self.voice: self.voice.done(); self.finished = True
        elif self.hands_free and self.state == "wait": self.listen()  # there was nothing to say

    def _look(self):
        if not self.voice: return self.clock.stop()
        if self.voice.speaking(): return
        broken = not self.finished or self.voice.engine.poll(); self.quiet()
        if broken: self._failed("The voice stopped. Try again.")
        elif self.hands_free: self.listen()

    def quiet(self):
        """Stops the voice at once."""
        self.clock.stop(); self.rest = ""
        if self.voice: self.voice.stop(); self.voice = None
        if self.state == "speak": self._set("")

    def end(self): self.hands_free = False; self._forget_listener(); self.quiet(); self._set("")

    def close(self):
        self.end()
        for old in list(self.old): old.wait(3000)


class PrivateVoice(QDialog):
    """Accepted when speech can be understood."""
    def __init__(self, parent=None):
        super().__init__(parent); self.work = None; self.setWindowTitle("Private voice"); self.setMinimumWidth(wide(self))
        box = QVBoxLayout(self); box.setContentsMargins(24, 20, 24, 16); box.setSpacing(8)
        title = QLabel("Speak and listen, all on this computer"); font = title.font(); font.setPointSize(16); font.setBold(True); title.setFont(font); box.addWidget(title)
        about = QLabel("Speak instead of typing, and let answers be read aloud. What you say never leaves this computer and is not stored, and it works without internet. The microphone is only on while you see “Listening”."); about.setWordWrap(True); box.addWidget(about); box.addSpacing(6)
        heading = lambda text: (label := QLabel(text), font := label.font(), font.setBold(True), label.setFont(font), box.addWidget(label))[0]
        row = QHBoxLayout(); box.addLayout(row); label = QLabel("Language I speak"); font = label.font(); font.setBold(True); label.setFont(font); self.language = QComboBox(); label.setBuddy(self.language); row.addWidget(label); row.addWidget(self.language); row.addStretch(1); box.addSpacing(6)
        for code, name in private_voice.LANGUAGES.items(): self.language.addItem(name, code)
        self.settings = QSettings("PaksaIT", "PaksaAI"); self.language.setCurrentIndex(self.language.findData(self.settings.value("voice_language") or private_voice.own_language())); self.language.activated.connect(self.speaks)
        heading("Understand what I say"); self.group, self.ears, self.voices = QButtonGroup(self), {}, {}
        for name in ("base", "small"): self.ears[name] = choice = QRadioButton(); self.group.addButton(choice); box.addWidget(choice); note = QLabel(private_voice.MODELS[name]["about"]); note.setWordWrap(True); note.setContentsMargins(26, 0, 0, 4); box.addWidget(note)
        heading("Natural voices for reading aloud"); note = QLabel("Other languages are read by a simple voice that is already here."); note.setWordWrap(True); box.addWidget(note)
        for name in ("en", "ur"): self.voices[name] = choice = QCheckBox(); box.addWidget(choice); choice.toggled.connect(lambda _: self.update_button())
        self.group.buttonToggled.connect(lambda *_: self.update_button())
        self.bar, self.state = QProgressBar(), QLabel(); self.state.setWordWrap(True); box.addWidget(self.bar); box.addWidget(self.state); self.bar.hide(); self.state.hide()
        row = QHBoxLayout(); box.addSpacing(6); box.addLayout(row)
        self.file = QPushButton("Use a file"); self.file.setToolTip("For computers without internet: choose a file that was downloaded on another computer."); self.file.clicked.connect(self.from_file)
        self.away = QPushButton("Remove"); self.away.clicked.connect(self.take_away); self.close_button = QPushButton("Close"); self.close_button.clicked.connect(self.stop_or_close)
        self.install = QPushButton(); self.install.setDefault(True); self.install.clicked.connect(self.get)
        row.addWidget(self.file); row.addWidget(self.away); row.addStretch(1); row.addWidget(self.close_button); row.addWidget(self.install); self.refresh(first=True)

    def showEvent(self, event): super().showEvent(event); fit(self)

    def refresh(self, first=False):
        best = private_voice.suggested(); have = next((n for n in ("small", "base") if private_voice.installed(n)), None)
        for name, choice in (*self.ears.items(), *self.voices.items()):
            model = private_voice.MODELS[name]; there = bool(private_voice.installed(name)); choice.setText(f"{model['label']} ({'installed' if there else str(round(model['size'] / 1e6)) + ' MB'}{', best for this computer' if name == best[0] and not have else ''})")
            choice.setEnabled(name in self.ears or not there); choice.setChecked(there or (name == (have or best[0]) if name in self.ears else first and name in best))
        self.away.setVisible(any(os.path.exists(os.path.join(private_voice.folder(), f)) for n in private_voice.MODELS for f in private_voice.files(n))); self.update_button()

    def speaks(self, _):
        code = self.language.currentData(); self.settings.setValue("voice_language", code)
        if code in self.voices and not private_voice.installed(code): self.voices[code].setChecked(True)

    def chosen(self): return [n for n, c in (*self.ears.items(), *self.voices.items()) if c.isChecked() and not private_voice.installed(n)]

    def update_button(self):
        size = sum(private_voice.MODELS[n]["size"] for n in self.chosen()); self.install.setText(f"Install ({size / 1e6:.0f} MB)" if size else "Use it" if private_voice.here() else "Install"); self.install.setEnabled(self.work is None and not private_ai.LIVE)

    def get(self):
        if not (names := self.chosen()) and private_voice.here(): return self.accept()
        self.begin(lambda progress, cancelled: (private_ai.need("private-voice", *private_voice.ENGINES), private_voice.download(names, progress, cancelled)), sum(private_voice.MODELS[n]["size"] for n in names), "Downloading")

    def from_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a file", os.path.expanduser("~"), "Voice files (*.bin *.bz2);;All files (*)")
        if path: self.begin(lambda progress, cancelled: (private_ai.need("private-voice", *private_voice.ENGINES), private_voice.bring(path, progress, cancelled)), os.path.getsize(path), "Checking and copying")

    def begin(self, job, size, doing):
        for w in (*self.ears.values(), *self.voices.values(), self.file, self.away, self.install): w.setEnabled(False)
        self.close_button.setText("Stop"); self.bar.setValue(0); self.bar.show(); self.state.setText(f"{doing}…"); self.state.show(); fit(self); self.work = Work(job, self)
        self.work.progress.connect(lambda percent, done: (self.bar.setValue(percent), self.state.setText(f"{doing}: {done / 1e6:.0f} of {size / 1e6:.0f} MB."))); self.work.ended.connect(lambda error: self.ended(error, doing)); self.work.start()

    def ended(self, error, doing):
        self.work.wait(); self.work = None; self.close_button.setText("Close"); self.bar.hide(); [w.setEnabled(True) for w in (self.close_button, self.file, self.away)]; self.refresh()
        if error is None and doing == "Downloading" and private_voice.ready(): return self.accept()
        self.state.setText("Added." if error is None else "Stopped. A download goes on where it was when you install again." if isinstance(error, private_ai.Stopped) else str(error) if isinstance(error, private_ai.Problem) else f"This did not work: {error}")

    def stop_or_close(self):
        if self.work: self.close_button.setEnabled(False); self.state.setText("Stopping…"); self.work.requestInterruption()
        else: super().reject()

    def reject(self): self.stop_or_close()

    def take_away(self):
        if QMessageBox.question(self, "Private voice", "Remove the private voice? You can download it again later.") != QMessageBox.StandardButton.Yes: return
        private_voice.remove(); self.refresh()
