#!/usr/bin/python3
"""Speak instead of typing, in any app (Meta+H). What is said is understood on this computer by the private voice.

The words go where the cursor is: they are put on the clipboard and pasted. A program can press keys for another one only through
the desktop's own permission, which the user gives once. Without it the words stay on the clipboard. Line breaks are taken out, so
that a dictated text can never start a command in a terminal."""
import os, re, secrets, signal, subprocess, time

from PyQt6.QtCore import QMimeData, QObject, QSettings, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

import private_voice
from private_ai_window import fit, wide
from voice_window import Listener, PrivateVoice

OS_ID, OS_NAME = "@OS_ID@", "@OS_NAME@"
NAME = f"{OS_ID}-dictate"
TOKEN = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "paksa-ai", "typing-permission")
SHIFT, INSERT = 42, 110  # Shift+Insert pastes in every app, in terminals too


def ready_to_type(text):
    """One line, without signs that a program could take for a key."""
    text = re.sub(r"\s+", " ", "".join(c if c.isprintable() or c.isspace() or c in "\u200c\u200d" else "" for c in text)).strip()
    return text + " " if text else ""


class Keys(QObject):
    """Presses “paste” through the desktop portal. The desktop asks the user, and shows while it is in use."""
    ready, refused = pyqtSignal(), pyqtSignal(bool)  # refused: True if the user said no, False if it did not work
    PORTAL, PATH, REMOTE = "org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.RemoteDesktop"

    def __init__(self, parent):
        super().__init__(parent); self.session = None; self.allowed = False
        from gi.repository import Gio, GLib
        self.Gio, self.GLib = Gio, GLib; self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        try: self.bus.call_sync(self.PORTAL, self.PATH, "org.freedesktop.host.portal.Registry", "Register", GLib.Variant("(sa{sv})", (NAME, {})), None, 0, 2000)  # so that the question names us
        except GLib.Error: pass

    def ask(self, method, before, options, then):
        V = self.GLib.Variant; token = "p" + secrets.token_hex(8); request = f"/org/freedesktop/portal/desktop/request/{self.bus.get_unique_name()[1:].replace('.', '_')}/{token}"
        def answer(_bus, _from, _path, _interface, _signal, values):
            self.bus.signal_unsubscribe(watch); code, results = values.unpack(); then(results) if code == 0 else self.fail(code == 1)
        watch = self.bus.signal_subscribe(self.PORTAL, "org.freedesktop.portal.Request", "Response", request, None, 0, answer)
        kinds = {"CreateSession": "(a{sv})", "SelectDevices": "(oa{sv})", "Start": "(osa{sv})"}
        def sent(bus, result):
            try: bus.call_finish(result)
            except self.GLib.Error: self.bus.signal_unsubscribe(watch); self.fail()
        self.bus.call(self.PORTAL, self.PATH, self.REMOTE, method, V(kinds[method], (*before, {"handle_token": V("s", token), **options})), None, 0, 5000, None, sent)

    def fail(self, by_user=False): self.allowed = False; self.refused.emit(by_user)

    def start(self):
        V = self.GLib.Variant
        def created(results):
            self.session = results["session_handle"]; old = {}
            try: old = {"restore_token": V("s", open(TOKEN).read().strip())}
            except OSError: pass
            self.ask("SelectDevices", (self.session,), {"types": V("u", 1), "persist_mode": V("u", 2), **old}, lambda _: self.ask("Start", (self.session, ""), {}, started))
        def started(results):
            if not results.get("devices", 0) & 1: return self.fail(True)
            if token := results.get("restore_token"):
                os.makedirs(os.path.dirname(TOKEN), 0o700, exist_ok=True)
                with open(os.open(TOKEN, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: f.write(token)
            self.allowed = True; self.ready.emit()
        self.ask("CreateSession", (), {"session_handle_token": V("s", "p" + secrets.token_hex(8))}, created)

    def desktop_caught_up(self):
        """Its answer comes after what it was doing, however slow the computer is."""
        for _ in range(3):
            try: self.bus.call_sync("org.kde.KWin", "/KWin", "org.kde.KWin", "currentDesktop", None, None, 0, 5000)
            except self.GLib.Error: return time.sleep(.3)  # another desktop
            time.sleep(.05)

    def paste(self):
        """The app has to be in front, and Shift has to count, before Insert comes: alone that is another key."""
        for key, down in ((SHIFT, 1), (INSERT, 1), (INSERT, 0), (SHIFT, 0)):
            self.desktop_caught_up() if down else time.sleep(.05); self.bus.call_sync(self.PORTAL, self.PATH, self.REMOTE, "NotifyKeyboardKeycode", self.GLib.Variant("(oa{sv}iu)", (self.session, {}, key, down)), None, 0, 2000)

    def close(self):
        if self.session: self.bus.call(self.PORTAL, self.session, "org.freedesktop.portal.Session", "Close", None, None, 0, 2000, None, None); self.bus.flush_sync(); self.session = None


class Dictate(QDialog):
    def __init__(self):
        super().__init__(); self.settings = QSettings("PaksaIT", "PaksaAI"); self.listener = self.keys = None; self.text = ""; self.state = ""; self.rest = QTimer(self); self.rest.setSingleShot(True); self.rest.timeout.connect(self.leave)
        self.setWindowTitle("Speak to type"); self.setMinimumWidth(min(440, wide(self))); self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        box = QVBoxLayout(self); box.setContentsMargins(20, 16, 20, 14); box.setSpacing(8)
        self.title, self.note, self.level = QLabel(), QLabel(), QProgressBar(); font = self.title.font(); font.setPointSize(font.pointSize() + 4); font.setBold(True); self.title.setFont(font); self.note.setWordWrap(True); self.level.setTextVisible(False); self.level.setAccessibleName("How loud you are")
        for w in (self.title, self.level, self.note): box.addWidget(w)
        row = QHBoxLayout(); box.addLayout(row); self.settings_button, self.cancel, self.go = QPushButton("Settings"), QPushButton("Cancel"), QPushButton(); self.go.setDefault(True)
        row.addWidget(self.settings_button); row.addStretch(1); row.addWidget(self.cancel); row.addWidget(self.go)
        self.settings_button.clicked.connect(self.change); self.cancel.clicked.connect(self.reject); self.go.clicked.connect(self.next)

    def show_state(self, state, title, note, button=None):
        self.state = state; self.title.setText(title); self.note.setText(note); self.level.setVisible(state in ("listen", "understand")); self.level.setRange(0, 0 if state == "understand" else 100); self.level.setValue(0)
        self.go.setVisible(bool(button)); self.go.setText(button or ""); self.settings_button.setVisible(state in ("listen", "ask", "end")); self.cancel.setText("Close" if state == "end" else "Not now" if state == "ask" else "Cancel")
        if button: self.go.setFocus()
        if self.isVisible(): self.setMinimumHeight(0); fit(self)

    def showEvent(self, event): super().showEvent(event); self.setMinimumHeight(0); fit(self)

    # What happens, in this order
    def begin(self):
        self.rest.stop(); self.close_keys(); self.show(); self.activateWindow()
        self.state = ""
        if not private_voice.ready() and not self.change(): return self.reject()
        if self.settings.value("voice_types", "ask") == "ask":
            return self.show_state("ask", "Type what you say?", "The desktop now asks whether “Speak to type” may control the keyboard. Allow it, and choose to remember it: then your words appear where the cursor is. "
                                                               "If you do not allow it, your words are put on the clipboard and you paste them with Ctrl+V.", "Continue")
        if self.settings.value("voice_types") == "yes": self.connect_keys()
        self.listen()

    def next(self):
        if self.state == "ask": self.go.setEnabled(False); self.connect_keys(first=True)
        elif self.state == "listen": self.listener.enough = True
        elif self.state == "end": self.begin()

    def connect_keys(self, first=False):
        try: self.keys = Keys(self)
        except Exception: self.keys = None; return self.permission(first, None)  # no portal, as in an X11 session
        self.keys.ready.connect(lambda: self.permission(first, True)); self.keys.refused.connect(lambda by_user: self.permission(first, False if by_user else None)); self.keys.start()

    def permission(self, first, given):
        """given: True, False, or None if the desktop could not ask."""
        if given is not None: self.settings.setValue("voice_types", "yes" if given else "no")
        if first: self.go.setEnabled(True); self.activateWindow(); self.listen()
        elif self.state == "wait": self.insert()

    def listen(self):
        ear = self.listener = Listener(self, self.settings.value("voice_language") or private_voice.own_language(), 2.2, 15)
        ear.level.connect(lambda level: self.level.setValue(min(100, int(level * 250))) if self.state == "listen" else None); ear.heard.connect(self.heard); ear.failed.connect(lambda text: self.end("This did not work", text))
        ear.understanding.connect(lambda: self.show_state("understand", "Understanding what you said…", "On this computer: nothing is sent anywhere."))
        ear.start(); self.show_state("listen", "Listening… speak now", "Stops by itself when you have finished.", "I have finished")

    def heard(self, text):
        self.text = ready_to_type(text)
        if not self.text: return self.end("Nothing was heard", "Speak a little louder or closer to the microphone. In Sound settings you can check which microphone is used.")
        if self.keys and not self.keys.allowed and self.settings.value("voice_types") == "yes": self.state = "wait"; QTimer.singleShot(4000, lambda: self.insert() if self.state == "wait" else None)
        else: self.insert()

    def insert(self):
        """While this window is in front it may use the clipboard. When it goes, the app from before is in front again."""
        self.state = "insert"; types = bool(self.keys and self.keys.allowed); data = QMimeData(); data.setText(self.text)
        if types: data.setData("x-kde-passwordManagerHint", b"secret")  # not kept in the clipboard's history
        QApplication.clipboard().setMimeData(data); QTimer.singleShot(120, lambda: self.hand_over(types))

    def hand_over(self, types):
        self.hide()
        if types: QTimer.singleShot(500, self.paste)  # the app has to be in front again, and must have seen the new clipboard
        else: subprocess.Popen(["notify-send", "-a", "Speak to type", "-i", "edit-paste", "Your words are on the clipboard", "Press Ctrl+V where you want them."]); QTimer.singleShot(1500, self.leave)

    def paste(self):
        try: self.keys.paste()
        except Exception: self.keys.allowed = False; self.show(); return self.insert()
        # If the cursor was in no text field, Ctrl+V still gives the words for a while. When this ends, the clipboard from before is back.
        self.state = "done"; self.rest.start(30000); QTimer.singleShot(1500, lambda: self.close_keys() if self.state == "done" else None)

    def close_keys(self):
        if self.keys: self.keys.close(); self.keys = None

    def end(self, title, note): self.show_state("end", title, note, "Try again")

    def change(self):
        """Language, models, and whether to type."""
        self.stop_listening(); done = PrivateVoice(self).exec() == QDialog.DialogCode.Accepted
        if self.settings.value("voice_types") == "no": self.settings.setValue("voice_types", "ask")  # the way to say yes after all
        if self.state in ("listen", "ask", "end"): self.begin()
        return done and private_voice.ready()

    def stop_listening(self):
        if self.listener: old, self.listener = self.listener, None; old.blockSignals(True); old.cancelled = True; old.wait(3000)

    def leave(self):
        self.stop_listening(); self.close_keys(); QApplication.quit()

    def reject(self): self.leave()


def main():
    signal.signal(signal.SIGINT, signal.SIG_DFL); QApplication.setDesktopFileName(NAME); app = QApplication(["Speak to type"]); app.setQuitOnLastWindowClosed(False); app.setWindowIcon(QIcon.fromTheme("audio-input-microphone"))
    other = QLocalSocket(); other.connectToServer(NAME)
    if other.waitForConnected(300): return  # pressing the keys again means: I have finished
    QLocalServer.removeServer(NAME); server = QLocalServer(); server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption); server.listen(NAME)
    window = Dictate(); server.newConnection.connect(lambda: (server.nextPendingConnection().close(), window.next() if window.state == "listen" else window.begin() if window.state == "done" else None)); window.begin(); app.exec()


if __name__ == "__main__": main()
