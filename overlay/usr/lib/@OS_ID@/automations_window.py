"""The page “Automations” in Daily jobs."""
import subprocess

import automations as a
from PyQt6.QtCore import Qt, QTime
from PyQt6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                             QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QScrollArea, QSpinBox, QTimeEdit, QVBoxLayout, QWidget)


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
    w = QWidget(); box = QVBoxLayout(w); box.setContentsMargins(24, 20, 24, 16); box.setSpacing(10)
    title = QLabel("When this happens, do that"); f = title.font(); f.setPointSize(16); f.setBold(True); title.setFont(f); box.addWidget(title)
    about = QLabel(f"Describe it in your own words, or choose a ready-made one. For example: “{a.EXAMPLES[2]}”."); about.setWordWrap(True); box.addWidget(about)
    row = QHBoxLayout(); words = QLineEdit(); words.setMaxLength(400); words.setPlaceholderText(a.EXAMPLES[0]); words.setAccessibleName("Describe an automation"); make = QPushButton("Create"); row.addWidget(words, 1); row.addWidget(make); box.addLayout(row)
    answer = QLabel(); answer.setWordWrap(True); answer.hide(); box.addWidget(answer)
    listing = QListWidget(); listing.setWordWrap(True); listing.setAccessibleName("Your automations"); listing.setMinimumHeight(140); listing.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    ready, new, edit, now, gone = (QPushButton(t) for t in ("Ready-made", "Choose from lists…", "Change…", "Try now", "Remove"))
    for group in ((ready, new), (edit, now, gone)):  # in two rows, so that they fit on a small screen
        if edit in group: box.addWidget(listing, 1)
        line = QHBoxLayout(); [line.addWidget(b) for b in group]; line.addStretch(1); box.addLayout(line)
    menu = QMenu(ready); ready.setMenu(menu); menu.setToolTipsVisible(True)

    def say(text): answer.setText(text); answer.setVisible(bool(text))

    def show(chosen=None):
        listing.blockSignals(True); listing.clear(); rules = a.load()
        for r in rules:
            item = QListWidgetItem(a.sentence(r)); item.setData(Qt.ItemDataRole.UserRole, r); item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable); item.setCheckState(Qt.CheckState.Checked if r["on"] else Qt.CheckState.Unchecked); listing.addItem(item)
            if r["id"] == chosen: listing.setCurrentItem(item)
        if not rules: item = QListWidgetItem("No automations yet."); item.setFlags(Qt.ItemFlag.NoItemFlags); listing.addItem(item)
        listing.blockSignals(False); chose()

    def current(): item = listing.currentItem(); return item.data(Qt.ItemDataRole.UserRole) if item else None

    def chose():
        r = current(); edit.setEnabled(bool(r)); gone.setEnabled(bool(r)); now.setEnabled(bool(r) and r["when"]["kind"] != "file"); now.setToolTip("Put a file in the folder to try this one." if r and r["when"]["kind"] == "file" else "")

    def open_editor(rule):
        d = Editor(parent, rule)
        if d.exec(): restart(); show(d.rule["id"]); say("Saved. It is on."  if d.rule["on"] else "Saved. It is turned off."); return True

    def from_words():
        if not words.text().strip(): return words.setFocus()
        try: rule = a.from_words(words.text())
        except a.Mistake as e: return say(str(e))
        say("")
        if open_editor(rule): words.clear()

    def turned(item):
        r = item.data(Qt.ItemDataRole.UserRole)
        if not r: return
        try: a.put({**r, "on": item.checkState() == Qt.CheckState.Checked}); restart()
        except (a.Mistake, OSError): say("It could not be saved. Is the disk full?")
        show(r["id"])

    def remove():
        r = current()
        if r and QMessageBox.question(parent, "Automations", f"Remove this automation?\n\n{a.sentence(r)}") == QMessageBox.StandardButton.Yes: a.remove(r["id"]); restart(); show(); say("")

    def try_now():
        r = current(); subprocess.Popen([f"/usr/bin/{a.OS_ID}-jobs", "--try", str(r["id"])], start_new_session=True); say("Started. What it did appears in History.")
    for name, text, rule in a.READY: act = menu.addAction(name); act.setToolTip(text or name); act.triggered.connect(lambda _=False, rule=rule: open_editor(rule))
    make.clicked.connect(from_words); words.returnPressed.connect(from_words); new.clicked.connect(lambda: open_editor({"when": {"kind": "time"}, "do": [{"kind": "notify"}]}))
    edit.clicked.connect(lambda: open_editor(current())); listing.itemDoubleClicked.connect(lambda _: current() and open_editor(current())); gone.clicked.connect(remove); now.clicked.connect(try_now)
    listing.itemChanged.connect(turned); listing.currentItemChanged.connect(lambda *_: chose()); show(); return w
