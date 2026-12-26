"""The conversation in Paksa AI's window: who said what, with lists, tables and code of an answer shown as such."""
import re
from math import ceil

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QIcon, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument, QTextFrameFormat, QTextOption, QTextTable
from PyQt6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QScrollArea, QTextEdit, QVBoxLayout, QWidget

from look import Button

WIDEST, FACE = 800, 28   # the widest line of text, and the picture beside an answer
FEATURES = QTextDocument.MarkdownFeature.MarkdownDialectGitHub | QTextDocument.MarkdownFeature.MarkdownNoHTML


def tidy(text):
    """An answer as Markdown that shows what the AI wrote: line ends stay, and a picture's address is never opened."""
    lines, code = re.sub(r"!(?=\[)", "", text).split("\n"), False
    for i, line in enumerate(lines[:-1]):
        fence = line.lstrip().startswith(("```", "~~~"))
        if fence: code = not code
        elif not code and line.strip() and lines[i + 1].strip() and "|" not in line: lines[i] = line.rstrip() + "  "
    return "\n".join(lines) + ("\n```" if code else "")


class Attached(list):
    """What goes along with the next message. The window shows how much there is, so nothing is sent unnoticed."""
    def __init__(self, changed): super().__init__(); self.changed = changed
    def append(self, item): super().append(item); self.changed()
    def clear(self): super().clear(); self.changed()


class Words(QTextEdit):
    """The text of one message. As high as its text: only the whole conversation scrolls."""
    def __init__(self):
        super().__init__(); self.setObjectName("words"); self.setReadOnly(True); self.setTabChangesFocus(True); self.document().setDocumentMargin(0); self.document().setIndentWidth(24); self.setPlaceholderText("Thinking…")
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)

    def loadResource(self, _kind, _address): return None  # nothing in an answer may fetch or open a file
    def wheelEvent(self, event): event.ignore()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown, Qt.Key.Key_Home, Qt.Key.Key_End, Qt.Key.Key_Up, Qt.Key.Key_Down) and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier: event.ignore()
        else: super().keyPressEvent(event)

    def fit(self, width, whole):
        text = self.document(); text.setTextWidth(-1); wide = width if whole else min(ceil(text.idealWidth()) + 2, width); text.setTextWidth(wide); self.setFixedSize(wide, max(ceil(text.size().height()), self.fontMetrics().height()) + 2)


class Message(QFrame):
    def __init__(self, speaker):
        super().__init__(); self.mine = speaker.startswith("You"); self.answer = ""; self.words = Words(); self.words.setAccessibleName(speaker); self.name = QLabel(speaker); self.name.setObjectName("who"); outer = QHBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(12)
        if self.mine:
            bubble = QFrame(); bubble.setObjectName("you"); inside = QVBoxLayout(bubble); inside.setContentsMargins(14, 10, 14, 10); inside.setSpacing(2); inside.addWidget(self.words); self.name.setVisible(speaker != "You"); inside.insertWidget(0, self.name); outer.addStretch(1); outer.addWidget(bubble); return
        face = QLabel(); face.setPixmap(QIcon.fromTheme("paksa-ai").pixmap(QSize(FACE, FACE), QApplication.instance().devicePixelRatio())); face.setFixedWidth(FACE); outer.addWidget(face, 0, Qt.AlignmentFlag.AlignTop)
        inside = QVBoxLayout(); inside.setSpacing(5); inside.addWidget(self.name); inside.addWidget(self.words); outer.addLayout(inside, 1); self.copy = Button(); self.copy.setObjectName("copy"); self.copy.setIcon(QIcon.fromTheme("edit-copy")); self.copy.setText("Copy"); self.copy.setToolTip("Copy this answer")
        self.copy.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon); self.copy.setIconSize(QSize(14, 14)); self.copy.clicked.connect(self.to_clipboard); self.copy.hide(); inside.addWidget(self.copy, 0, Qt.AlignmentFlag.AlignLeft)

    def to_clipboard(self): QApplication.clipboard().setText(self.answer or self.words.toPlainText()); self.copy.setText("Copied"); QTimer.singleShot(1500, self.not_new)
    def not_new(self): self.copy.setText("Copy")
    def fit(self, width): self.words.fit(max(int(width * .8) - 28, 80) if self.mine else max(width - FACE - 12, 80), not self.mine)

    def ready(self):
        if not self.mine: self.copy.show()


def airy(document):
    """A little more room between the lines."""
    look = QTextBlockFormat(); look.setLineHeight(118, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value); cursor = QTextCursor(document); cursor.select(QTextCursor.SelectionType.Document); cursor.mergeBlockFormat(look)


def dress(document):
    """Code on a panel of its own, and tables with room in them. Half-clear grey fits light and dark."""
    grey = QColor(128, 128, 128, 38); block = document.begin()
    while block.isValid():
        look = block.blockFormat()
        if look.nonBreakableLines(): look.setNonBreakableLines(False); look.setBackground(grey); look.setLeftMargin(6); look.setRightMargin(6); QTextCursor(block).setBlockFormat(look)
        block = block.next()
    for table in document.rootFrame().childFrames():
        if isinstance(table, QTextTable): look = table.format(); look.setCellPadding(6); look.setCellSpacing(0); look.setBorder(1); look.setBorderCollapse(True); look.setBorderBrush(QColor(128, 128, 128, 110)); look.setBorderStyle(QTextFrameFormat.BorderStyle.BorderStyle_Solid); look.setTopMargin(6); look.setBottomMargin(8); table.setFormat(look)


class Transcript(QScrollArea):
    """The whole conversation, in the middle of the window, in lines that are not too long to read."""
    def __init__(self):
        super().__init__(); self.setObjectName("talk"); self.setFrameShape(QFrame.Shape.NoFrame); self.setWidgetResizable(True); self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.messages, self.follow = [], True
        column = QWidget(); column.setObjectName("column"); self.column = QVBoxLayout(column); self.column.setSpacing(22); self.column.addStretch(1); self.setWidget(column); bar = self.verticalScrollBar(); bar.rangeChanged.connect(lambda *_: self.follow and bar.setValue(bar.maximum())); bar.valueChanged.connect(self.moved)

    def moved(self, value): self.follow = value >= self.verticalScrollBar().maximum() - 8   # whoever scrolls up to read stays there
    def isEmpty(self): return not self.messages
    def toPlainText(self): return "\n\n".join(m.name.text() + "\n" + m.words.toPlainText() for m in self.messages)

    def room(self):
        whole = self.viewport().width(); wide = min(whole - 40, WIDEST); side = (whole - wide) // 2; self.column.setContentsMargins(side, 22, side, 18); return wide

    def resizeEvent(self, event):
        super().resizeEvent(event); wide = self.room()
        if event.size().width() != event.oldSize().width():
            for message in self.messages: message.fit(wide)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == event.Type.FontChange: QTimer.singleShot(0, self.refit)

    def refit(self): wide = self.room(); [message.fit(wide) for message in self.messages]

    def begin(self, speaker):
        message = Message(speaker); self.messages.append(message); self.follow = self.follow or message.mine; self.column.insertWidget(self.column.count() - 1, message); airy(message.words.document()); message.fit(self.room())

    def write(self, text):
        if not self.messages or self.messages[-1].mine: self.begin("Paksa AI")
        message = self.messages[-1]; cursor = QTextCursor(message.words.document()); cursor.movePosition(QTextCursor.MoveOperation.End); cursor.insertText(text, QTextCharFormat()); message.fit(self.room())

    def finish(self, answer):
        """The answer is complete: show it again, now with its lists, tables and code."""
        if not self.messages or self.messages[-1].mine: self.begin("Paksa AI")
        message = self.messages[-1]; message.answer = answer; message.words.clear(); QTextCursor(message.words.document()).insertMarkdown(tidy(answer), FEATURES); dress(message.words.document()); airy(message.words.document()); message.fit(self.room()); message.ready()

    def say(self, speaker, text, markdown=False):
        self.begin(speaker)
        if markdown: self.finish(text)
        else: self.write_plain(text.rstrip("\n"))

    def write_plain(self, text): message = self.messages[-1]; message.words.setPlainText(text); airy(message.words.document()); message.answer = text; message.fit(self.room()); message.ready()

    def clear(self):
        for message in self.messages: self.column.removeWidget(message); message.hide(); message.deleteLater()
        self.messages, self.follow = [], True
