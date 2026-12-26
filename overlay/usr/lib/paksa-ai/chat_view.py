"""The conversation in Paksa AI's window: who said what, with lists, tables and code of an answer shown as such."""
import re

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QFont, QPalette, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument
from PyQt6.QtWidgets import QTextEdit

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


class Transcript(QTextEdit):
    def __init__(self):
        super().__init__(); self.setReadOnly(True); self.document().setDocumentMargin(12); self.start = None

    def loadResource(self, _kind, _address): return None  # nothing in an answer may fetch or open a file

    def end(self): cursor = QTextCursor(self.document()); cursor.movePosition(QTextCursor.MoveOperation.End); return cursor

    def change(self, work):
        """Follows the text, unless the user has scrolled up to read."""
        bar = self.verticalScrollBar(); follow = bar.value() >= bar.maximum() - 8
        cursor = self.end(); cursor.beginEditBlock(); work(cursor); cursor.endEditBlock()
        if follow: bar.setValue(bar.maximum()); QTimer.singleShot(0, lambda: bar.setValue(bar.maximum()))

    def new_block(self, cursor, space=0):
        block = QTextBlockFormat(); block.setTopMargin(space)
        if self.document().isEmpty(): cursor.setBlockFormat(QTextBlockFormat()); cursor.setCharFormat(QTextCharFormat())
        else: cursor.insertBlock(block, QTextCharFormat())

    def begin(self, speaker):
        def work(cursor):
            self.new_block(cursor, 14); name = QTextCharFormat(); name.setFontWeight(QFont.Weight.Bold)
            name.setForeground(self.palette().color(QPalette.ColorRole.Text if speaker.startswith("You") else QPalette.ColorRole.Link)); cursor.insertText(speaker, name)
            self.new_block(cursor, 2); self.start = cursor.position()
        self.change(work)

    def write(self, text): self.change(lambda cursor: cursor.insertText(text, QTextCharFormat()))

    def finish(self, answer):
        """The answer is complete: show it again, now with its lists, tables and code."""
        def work(cursor):
            cursor.setPosition(self.start); cursor.movePosition(QTextCursor.MoveOperation.End, QTextCursor.MoveMode.KeepAnchor); cursor.removeSelectedText(); cursor.insertMarkdown(tidy(answer), FEATURES)
        if self.start is not None: self.change(work)
        self.start = None

    def say(self, speaker, text, markdown=False):
        self.begin(speaker)
        if markdown: self.finish(text)
        else: self.write(text.rstrip("\n")); self.start = None

    def clear(self): super().clear(); self.start = None
