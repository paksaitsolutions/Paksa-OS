"""The page “Automations” in Daily jobs."""
import subprocess, sys

import automations as a
from PyQt6.QtCore import Qt, QTime, QTimer
from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                             QMessageBox, QPushButton, QScrollArea, QSpinBox, QTimeEdit, QVBoxLayout, QWidget)

sys.path.append("/usr/lib/paksa-ai")
import look as looks

ICONS = {"time": "appointment-new", "file": "folder-download", "usb": "drive-removable-media-usb", "network": "network-wireless", "new_network": "network-wireless", "battery": "battery-low", "power": "battery-full-charging", "disk": "drive-harddisk", "login": "system-users"}


class Pick(QComboBox):
    """A choice from (value, text). Turning the mouse wheel over it scrolls the page and does not change it."""
    def __init__(self, items, value=None, name=""):
        super().__init__(); self.setAccessibleName(name); self.setFocusPolicy(Qt.FocusPolicy.StrongFocus); self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon); self.setMinimumContentsLength(18)
        for v, text in items: self.addItem(text[:1].upper() + text[1:], v)
        if value is not None: self.setCurrentIndex(max(0, self.findData(value)))

    def wheelEvent(self, event): event.ignore()


class Days(QWidget):
    def __init__(self, days):
        super().__init__(); row = QHBoxLayout(self); row.setContentsMargins(0, 0, 0, 0); row.setSpacing(4); self.buttons = []; self.setStyleSheet("QPushButton { padding: 5px 0; border: 1px solid palette(mid); border-radius: 4px } QPushButton:checked { background: palette(highlight); color: palette(highlighted-text); font-weight: bold } QPushButton:focus { border: 2px solid palette(text) }")
        for i, day in enumerate(a.DAYS):
            b = QPushButton(day[:2]); b.setCheckable(True); b.setChecked(i in days); b.setAccessibleName(day); b.setToolTip(day); b.setFixedWidth(b.fontMetrics().horizontalAdvance("Mo") + 18); row.addWidget(b); self.buttons.append(b)
        row.addStretch(1)

    def value(self): return [i for i, b in enumerate(self.buttons) if b.isChecked()]


class Folder(QWidget):
    def __init__(self, value, name):
        super().__init__(); row = QHBoxLayout(self); row.setContentsMargins(0, 0, 0, 0); self.line = QLineEdit(value); self.line.setAccessibleName(name); row.addWidget(self.line, 1)
        b = QPushButton("Choose…"); b.setAccessibleName(f"Choose: {name}"); b.clicked.connect(self.choose); row.addWidget(b)

    def choose(self):
        import os
        path = QFileDialog.getExistingDirectory(self, "Choose a folder", a.HOME)
        if not path: return
        try: self.line.setText(os.path.relpath(a.place(path), os.path.realpath(a.HOME)))
        except a.Mistake as e: QMessageBox.information(self, "Automations", str(e))


def field(sort, value, name):
    """A widget for one setting, and a function that gives what the user chose."""
    if sort == "clock": w = QTimeEdit(QTime.fromString(value, "HH:mm")); w.setDisplayFormat("HH:mm"); get = lambda: w.time().toString("HH:mm")
    elif sort == "days": w = Days(value); get = w.value
    elif sort == "folder": w = Folder(value, name); get = lambda: w.line.text()
    elif sort == "app": w = Pick(a.apps(), value or None, name); get = lambda: w.currentData() or ""
    elif isinstance(sort, tuple): w = QSpinBox(); w.setRange(*sort); w.setSuffix(" %"); w.setValue(value); get = w.value
    elif isinstance(sort, dict): w = Pick([(k, v[0]) for k, v in sort.items()], value, name); get = w.currentData
    else: w = QLineEdit(value); w.setMaxLength(200); get = w.text
    if not w.accessibleName(): w.setAccessibleName(name)
    return w, get


class Part(QFrame):
    """An event or a step: a list to choose from, with the settings of the choice below it."""
    def __init__(self, table, part, name, changed, remove=None):
        super().__init__(); self.table, self.part, self.gets = table, part, {}; self.setFrameShape(QFrame.Shape.StyledPanel)
        box = QVBoxLayout(self); top = QHBoxLayout(); box.addLayout(top); self.pick = Pick([(k, v[0]) for k, v in table.items()], part["kind"], name); top.addWidget(self.pick, 1)
        if remove: b = QPushButton("Remove"); b.setAccessibleName(f"Remove: {name}"); b.clicked.connect(lambda: remove(self)); top.addWidget(b)
        self.inside = QWidget(); box.addWidget(self.inside); self.fill(); self.pick.currentIndexChanged.connect(lambda _: (self.fill(), changed()))

    def fill(self):
        new = QWidget(); grid = QGridLayout(new); grid.setContentsMargins(0, 0, 0, 0); grid.setColumnStretch(1, 1); self.gets = {}; kind = self.pick.currentData()
        for row, (key, sort, label, usual) in enumerate(self.table[kind][1]):
            w, self.gets[key] = field(sort, self.part.get(key, usual) if self.part["kind"] == kind else usual, label); text = QLabel(label); text.setBuddy(w); grid.addWidget(text, row, 0); grid.addWidget(w, row, 1)
        self.inside.hide(); self.layout().replaceWidget(self.inside, new); self.inside.deleteLater(); self.inside = new; new.setVisible(bool(self.gets))

    def value(self): return {"kind": self.pick.currentData(), **{k: get() for k, get in self.gets.items()}}


class Editor(QDialog):
    def __init__(self, parent, rule):
        super().__init__(parent); self.setWindowTitle("Automation"); self.rule, self.steps = rule, []
        outer = QVBoxLayout(self); area = QScrollArea(); area.setWidgetResizable(True); area.setFrameShape(QFrame.Shape.NoFrame); page = QWidget(); box = QVBoxLayout(page); area.setWidget(page); outer.addWidget(area, 1)
        box.addWidget(self.title("When this happens")); self.when = Part(a.WHEN, rule["when"], "When this happens", self.fit); box.addWidget(self.when)
        box.addWidget(self.title("do this")); self.list = QVBoxLayout(); box.addLayout(self.list); self.more = QPushButton("Add another step"); self.more.clicked.connect(lambda: self.add({"kind": "notify"})); box.addWidget(self.more, 0, Qt.AlignmentFlag.AlignLeft)
        box.addWidget(self.title("but")); self.only = Pick(a.ONLY.items(), rule.get("only", ""), "Condition"); box.addWidget(self.only); box.addStretch(1)
        for s in rule["do"]: self.add(s)
        self.wrong = QLabel(); self.wrong.setWordWrap(True); self.wrong.setStyleSheet("font-weight: bold"); self.wrong.hide(); outer.addWidget(self.wrong)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(self.save); buttons.rejected.connect(self.reject); outer.addWidget(buttons)
        room = parent.screen().availableSize(); size = self.fontMetrics().height(); self.resize(min(max(620, size * 40), room.width() - 40), min(max(560, size * 34), room.height() - 60))

    def title(self, text): w = QLabel(text); f = w.font(); f.setPointSize(f.pointSize() + 3); f.setBold(True); w.setFont(f); return w

    def add(self, step):
        part = Part(a.STEPS, step, "Step", self.fit, self.remove); self.steps.append(part); self.list.addWidget(part); self.fit()

    def remove(self, part): self.steps.remove(part); self.list.removeWidget(part); part.deleteLater(); self.fit()

    def fit(self): self.more.setEnabled(len(self.steps) < 6)

    def save(self):
        try: self.rule = a.put({**self.rule, "when": self.when.value(), "do": [s.value() for s in self.steps], "only": self.only.currentData()})
        except (a.Mistake, OSError) as e: self.wrong.setText(str(e) if isinstance(e, a.Mistake) else "It could not be saved. Is the disk full?"); self.wrong.show(); return
        self.accept()


def page(parent, restart):
    """The page itself. restart: starts the service again, so that it reads the rules."""
    w = QWidget(); box = QVBoxLayout(w); box.setContentsMargins(24, 20, 24, 20); box.setSpacing(10); box.addWidget(looks.heading("When this happens, do that"))
    box.addWidget(looks.note(f"Describe it in your own words, or choose a ready-made one. For example: “{a.EXAMPLES[2]}”."))
    row = QHBoxLayout(); row.setSpacing(8); words = QLineEdit(); words.setObjectName("search"); words.setMaxLength(400); words.setPlaceholderText(a.EXAMPLES[0]); words.setAccessibleName("Describe an automation"); row.addWidget(words, 1); box.addLayout(row)
    answer = looks.note(""); answer.hide(); box.addWidget(answer); box.addWidget(looks.section("YOUR AUTOMATIONS")); rules = QVBoxLayout(); rules.setSpacing(8); box.addLayout(rules)

    def say(text): answer.setText(text); answer.setVisible(bool(text))

    def show():
        looks.empty(rules); found = a.load()
        for r in found:
            on = looks.Switch(a.sentence(r), r["on"]); on.toggled.connect(lambda now, r=r: turned(r, now)); test = looks.push("Try now", lambda r=r: try_now(r), about=a.sentence(r))
            if r["when"]["kind"] == "file": test.setEnabled(False); test.setToolTip("Put a file in the folder to try this one.")
            rules.addWidget(looks.Row(ICONS.get(r["when"]["kind"], "system-run"), a.sentence(r), "", [on], [test, looks.push("Change…", lambda r=r: open_editor(r), about=a.sentence(r)), looks.push("Remove", lambda r=r: remove(r), about=a.sentence(r))]))
        if not found: rules.addWidget(looks.Row("system-run", "No automations yet", "Choose one of the ready-made ones below, or describe your own above."))

    def open_editor(rule):
        d = Editor(parent, rule)
        if d.exec(): restart(); show(); say("Saved. It is on." if d.rule["on"] else "Saved. It is turned off."); return True

    def from_words():
        if not words.text().strip(): return words.setFocus()
        try: rule = a.from_words(words.text())
        except a.Mistake as e: return say(str(e))
        say("")
        if open_editor(rule): words.clear()

    def turned(rule, on):
        try: a.put({**rule, "on": on}); restart(); say("")
        except (a.Mistake, OSError) as e: say(str(e) if isinstance(e, a.Mistake) else "It could not be saved. Is the disk full?")
        QTimer.singleShot(0, show)  # not at once: this switch is still busy with the click

    def remove(rule):
        if QMessageBox.question(parent, "Automations", f"Remove this automation?\n\n{a.sentence(rule)}") == QMessageBox.StandardButton.Yes: a.remove(rule["id"]); restart(); show(); say("")

    def try_now(rule): subprocess.Popen([f"/usr/bin/{a.OS_ID}-jobs", "--try", str(rule["id"])], start_new_session=True); say("Started. What it did appears in History.")
    row.addWidget(looks.push("Create", from_words, main=True, about="Automation")); row.addWidget(looks.push("Choose from lists…", lambda: open_editor({"when": {"kind": "time"}, "do": [{"kind": "notify"}]}))); words.returnPressed.connect(from_words)
    box.addWidget(looks.section("READY-MADE")); holder = QWidget(); cards = looks.Cards(30 * w.fontMetrics().horizontalAdvance("n"), 10, 3); holder.setLayout(cards); box.addWidget(holder); box.addStretch(1)
    for name, text, rule in a.READY: card = looks.Card("", name, text); card.say(ICONS.get(rule["when"]["kind"], "system-run"), text); card.clicked.connect(lambda _=False, rule=rule: open_editor(rule)); cards.addWidget(card)
    show(); return looks.middle(w)
