"""How the windows of Paksa AI, the Center and Daily jobs look. Every colour comes from the desktop's own colours, so light, dark and high contrast all fit."""
from PyQt6.QtCore import QPointF, QRect, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPalette, QPen
from PyQt6.QtWidgets import QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QLayout, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QToolButton, QVBoxLayout, QWidget


def mix(a, b, part):
    """“part” of b in a, as #rrggbb."""
    return "#" + "".join(f"{round(x + (y - x) * part):02x}" for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))


def light(colour):
    """How bright the eye sees it, from 0 to 1 (WCAG)."""
    r, g, b = (c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4 for c in (x / 255 for x in colour.getRgb()[:3])); return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b): high, low = sorted((light(a), light(b)), reverse=True); return (high + .05) / (low + .05)


def colours(palette):
    get = lambda role: palette.color(QPalette.ColorGroup.Active, role); R = QPalette.ColorRole
    window, base, text, accent = get(R.Window), get(R.Base), get(R.WindowText), get(R.Highlight); dark = light(base) < .2
    white, black = QColor("#ffffff"), QColor("#101418")
    while not dark and contrast(accent, white) < 4.5: accent = QColor(mix(accent, black, .1))   # white words on the button have to be readable
    muted = .35
    while muted > 0 and contrast(QColor(mix(text, window, muted)), window) < 4.5: muted -= .05
    return {"side": window.name(), "page": base.name(), "text": text.name(), "muted": mix(text, window, max(muted, 0)), "line": mix(base, text, .16), "card": mix(base, window, .5), "hover": mix(window, text, .07), "press": mix(window, text, .13),
            "accent": accent.name(), "accent_hover": mix(accent, white if dark else black, .12), "on_accent": max((white, black), key=lambda c: contrast(c, accent)).name(), "soft": mix(base, accent, .22 if dark else .12), "chosen": mix(window, accent, .24), "warn": mix(base, QColor("#f39c12"), .13), "warn_line": mix(base, QColor("#f39c12"), .6), "bad": mix(base, QColor("#da4453"), .13), "bad_line": mix(base, QColor("#da4453"), .6)}


def style(c, size=10):
    """Only for the parts named here: dialogs and menus keep the look of the desktop."""
    return """
#page, #talk, #talk > QWidget, #column, #start, #start > QWidget, #startpage { background: %(page)s; }
#side, #side QScrollArea, #sidelist { background: %(side)s; } #side { border: none; border-right: 1px solid %(line)s; }
#bar { background: %(page)s; border: none; border-bottom: 1px solid %(line)s; }
#brand { font-size: %(brand)spt; font-weight: 600; } #title { font-weight: 600; } #section, #note, #hint, #status, #who { color: %(muted)s; }
#section { font-size: %(small)spt; font-weight: 600; } #hint { font-size: %(small)spt; } #who { font-weight: 600; }
#side QToolButton { border: none; border-radius: 7px; padding: 6px 8px; text-align: left; background: transparent; }
#side QToolButton:hover, #bar QToolButton:hover, #tools QToolButton:hover, #copy:hover { background: %(hover)s; } #side QToolButton:pressed, #bar QToolButton:pressed, #tools QToolButton:pressed { background: %(press)s; }
#side QToolButton:checked { background: %(chosen)s; }
#bar QToolButton, #tools QToolButton { border: 1px solid transparent; border-radius: 8px; padding: 6px 9px; background: transparent; }
#bar QToolButton#source { border-color: %(line)s; border-radius: 15px; padding: 6px 12px; }
#bar QToolButton::menu-indicator, #tools QToolButton::menu-indicator { image: none; width: 0; }
#side QToolButton:focus, #bar QToolButton:focus, #tools QToolButton:focus, #copy:focus { border: 1px solid %(accent)s; }
#main, #side QToolButton#new { background: %(accent)s; color: %(on_accent)s; border: 1px solid %(accent)s; border-radius: 9px; padding: 7px 16px; font-weight: 600; }
#main:hover, #side QToolButton#new:hover { background: %(accent_hover)s; } #main:disabled { background: %(hover)s; border-color: %(line)s; color: %(muted)s; } #main:focus, #side QToolButton#new:focus { border: 1px solid %(text)s; }
#second, #busy QToolButton, #busy QPushButton { background: %(page)s; border: 1px solid %(line)s; border-radius: 9px; padding: 7px 14px; } #second:hover, #busy QToolButton:hover, #busy QPushButton:hover { background: %(hover)s; } #second:focus, #busy QToolButton:focus, #busy QPushButton:focus { border-color: %(accent)s; }
#composer { background: %(page)s; border: 1px solid %(line)s; border-radius: 14px; } #composer[active="true"] { border-color: %(accent)s; } #composer QPlainTextEdit { border: none; background: transparent; }
#card { background: %(card)s; border: 1px solid %(line)s; border-radius: 12px; text-align: left; } QPushButton#card:hover { border-color: %(accent)s; background: %(soft)s; } #card:focus { border-color: %(accent)s; }
#card[state="good"] { background: %(soft)s; border-color: %(soft)s; } #card[state="warn"] { background: %(warn)s; border-color: %(warn_line)s; } #card[state="bad"] { background: %(bad)s; border-color: %(bad_line)s; }
#tile { background: %(card)s; border: 1px solid %(line)s; border-radius: 10px; padding: 9px 10px; text-align: left; } #tile:hover { border-color: %(accent)s; background: %(soft)s; } #tile:pressed { background: %(press)s; } #tile:focus { border-color: %(accent)s; }
#search { background: %(card)s; border: 1px solid %(line)s; border-radius: 10px; padding: 7px 8px; } #search:focus { border-color: %(accent)s; } #log { background: %(card)s; border: 1px solid %(line)s; border-radius: 10px; padding: 6px; } #heading { font-size: %(heading)spt; font-weight: 600; }
#cardtitle { font-weight: 600; } #cardtext { color: %(muted)s; } #number { font-size: %(heading)spt; font-weight: 600; }
#list { background: %(card)s; border: 1px solid %(line)s; border-radius: 10px; padding: 4px; } #list::item { padding: 5px 6px; color: %(text)s; } #list::item:selected { background: %(chosen)s; color: %(text)s; } #list:focus { border-color: %(accent)s; } #list QHeaderView, #list QHeaderView::section { background: transparent; border: none; color: %(muted)s; padding: 3px 6px; } #hello { font-size: %(hello)spt; font-weight: 600; }
#notice { background: %(soft)s; border: none; border-radius: 12px; } #you { background: %(soft)s; border: none; border-radius: 14px; } #words { background: transparent; border: none; }
#copy { border: 1px solid transparent; border-radius: 6px; padding: 3px 7px; background: transparent; color: %(muted)s; }
""" % {**c, "brand": round(size * 1.3, 1), "hello": round(size * 1.9, 1), "heading": round(size * 1.6, 1), "small": round(max(size * .8, 7.5), 1)}


def tinted(name, colour, size=18):
    """A one-colour icon in the given colour, such as white on the main button."""
    ratio = QApplication.instance().devicePixelRatio(); picture = QIcon.fromTheme(name).pixmap(QSize(size, size), ratio)
    if picture.isNull(): return QIcon()
    painter = QPainter(picture); painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn); painter.fillRect(picture.rect(), QColor(colour)); painter.end(); icon = QIcon(picture); icon.addPixmap(picture, QIcon.Mode.Disabled); return icon


def themed(icon): return QIcon.fromTheme(icon) if isinstance(icon, str) else QIcon.fromTheme(icon[0], QIcon.fromTheme(icon[1]))


class Picture(QLabel):
    """An icon that is drawn anew each time, so that it follows when the desktop changes from light to dark."""
    def __init__(self, icon=None, size=28): super().__init__(); self.drawn, self.size_ = QIcon(), size; icon and self.show_icon(icon)
    def show_icon(self, icon): self.drawn = icon if isinstance(icon, QIcon) else themed(icon); self.setFixedSize(self.size_, self.size_); self.update()
    def paintEvent(self, _event): painter = QPainter(self); self.drawn.paint(painter, self.rect(), Qt.AlignmentFlag.AlignCenter, QIcon.Mode.Normal if self.isEnabled() else QIcon.Mode.Disabled); painter.end()


class Button(QToolButton):
    """A flat button with a little room between its icon and its text. A click leaves no frame around it, only the Tab key does."""
    def __init__(self): super().__init__(); self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def initStyleOption(self, option):
        super().initStyleOption(option)
        if option.text and not self.icon().isNull(): option.text = "\u2002" + option.text


class MenuButton(Button):
    """A button with a menu, and a small arrow that says so."""
    def sizeHint(self): hint = super().sizeHint(); return hint + QSize(8, 0) if self.menu() and self.text() else hint
    def minimumSizeHint(self): return self.sizeHint()

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.menu() or not self.text(): return
        painter = QPainter(self); painter.setRenderHint(QPainter.RenderHint.Antialiasing); painter.setPen(QPen(self.palette().color(QPalette.ColorRole.WindowText), 1.4)); x = 13 if self.isRightToLeft() else self.width() - 13; y = self.height() / 2
        painter.drawPolyline([QPointF(x - 3.5, y - 1.7), QPointF(x, y + 1.8), QPointF(x + 3.5, y - 1.7)]); painter.end()


class SideButton(Button):
    """One line in the side panel. A long title is cut off, and shown whole when pointed at."""
    def __init__(self):
        super().__init__(); self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed); self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon); self.whole = ""; self.number = 0
    def count(self, number, about): self.number = number; self.setAccessibleName(f"{self.whole}, {number} {about}" if number else self.whole); self.setToolTip(self.accessibleName()); self.update()

    def paintEvent(self, event):
        """How many things need attention stands at the end of the line."""
        super().paintEvent(event)
        if not self.number: return
        painter = QPainter(self); painter.setRenderHint(QPainter.RenderHint.Antialiasing); text = str(self.number); slim = self.toolButtonStyle() == Qt.ToolButtonStyle.ToolButtonIconOnly; font = self.font(); font.setPointSizeF(font.pointSizeF() * .8); font.setBold(True); painter.setFont(font)
        high = painter.fontMetrics().height() + 2; wide = max(high, painter.fontMetrics().horizontalAdvance(text) + 10); x = self.width() - wide - (1 if slim else 8); x = self.width() - wide - x if self.isRightToLeft() else x; spot = QRectF(x, 1 if slim else (self.height() - high) / 2, wide, high)
        painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor("#f6b042")); painter.drawRoundedRect(spot, high / 2, high / 2); painter.setPen(QColor("#2a1c00")); painter.drawText(spot, Qt.AlignmentFlag.AlignCenter, text); painter.end()

    def minimumSizeHint(self): return QSize(40, super().minimumSizeHint().height())
    def say(self, text): self.whole = text; self.setToolTip(text); self.setAccessibleName(text); self.cut()
    def cut(self): self.setText(self.fontMetrics().elidedText(self.whole, Qt.TextElideMode.ElideRight, max(self.width() - (22 if self.icon().isNull() else 48), 30)).replace("&", "&&"))
    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.whole: self.cut()


class Card(QPushButton):
    """An example on the start page: a picture, a title and a line about it."""
    def __init__(self, icon, title, text):
        super().__init__(); self.setObjectName("card"); self.setAccessibleName(title); self.setAccessibleDescription(text); self.setCursor(Qt.CursorShape.PointingHandCursor); self.icon_name = icon
        self.picture = Picture(size=22); self.about = about = QLabel(text); name = QLabel(title); name.setObjectName("cardtitle"); name.setWordWrap(True); about.setObjectName("cardtext"); about.setWordWrap(True)
        box = QHBoxLayout(self); box.setContentsMargins(14, 12, 14, 12); box.setSpacing(12); box.addWidget(self.picture, 0, Qt.AlignmentFlag.AlignTop); words = QVBoxLayout(); words.setSpacing(3); words.addWidget(name); words.addWidget(about); words.addStretch(1); box.addLayout(words, 1)
        for part in (self.picture, name, about): part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        rule = self.sizePolicy(); rule.setHorizontalPolicy(QSizePolicy.Policy.Expanding); rule.setVerticalPolicy(QSizePolicy.Policy.Minimum); rule.setHeightForWidth(True); self.setSizePolicy(rule)

    def say(self, icon, text): self.about.setText(text); self.setAccessibleDescription(text); self.picture.show_icon(icon); self.updateGeometry()
    def paint(self, colour): self.picture.show_icon(tinted(self.icon_name, colour, 22))
    def hasHeightForWidth(self): return True
    def heightForWidth(self, width): return self.layout().totalHeightForWidth(width)
    def sizeHint(self): return QSize(240, self.heightForWidth(240))
    def minimumSizeHint(self): return QSize(150, 40)


class Cards(QLayout):
    """As many equally wide columns as fit, and every row as high as its highest card."""
    def __init__(self, width=230, gap=12, most=3): super().__init__(); self.cards, self.wide, self.most = [], width, most; self.setSpacing(gap); self.setContentsMargins(0, 0, 0, 0)
    def addItem(self, item): self.cards.append(item)
    def count(self): return len(self.cards)
    def itemAt(self, index): return self.cards[index] if 0 <= index < len(self.cards) else None
    def takeAt(self, index): return self.cards.pop(index) if 0 <= index < len(self.cards) else None
    def expandingDirections(self): return Qt.Orientation(0)
    def hasHeightForWidth(self): return True
    def heightForWidth(self, width): return self.place(QRect(0, 0, width, 0), True)
    def setGeometry(self, area): super().setGeometry(area); self.place(area, False)
    def column_width(self):
        # The preferred width is only a starting point. Native styles, icons,
        # translations and large fonts can make a tile's real minimum wider.
        return max(self.wide, self.minimumSize().width())

    def sizeHint(self):
        wide = self.column_width() * self.most + self.spacing() * (self.most - 1)
        return QSize(wide, self.heightForWidth(wide))

    def minimumSize(self):
        shown = [card.minimumSize() for card in self.cards if not card.isEmpty()]
        return QSize(max([160] + [size.width() for size in shown]),
                     max([40] + [size.height() for size in shown]))

    def place(self, area, only_measure):
        gap = self.spacing(); cards = [card for card in self.cards if not card.isEmpty()]
        columns = max(1, min(self.most, (area.width() + gap) // (self.column_width() + gap)))
        width = (area.width() - gap * (columns - 1)) // columns; y = area.y()
        for first in range(0, len(cards), columns):
            row = cards[first:first + columns]; high = max(max(card.minimumSize().height(), card.heightForWidth(width) if card.hasHeightForWidth() else card.sizeHint().height()) for card in row)
            if not only_measure:
                for place, card in enumerate(row): card.setGeometry(QRect(area.x() + place * (width + gap), y, width, high))
            y += high + gap
        return max(y - gap - area.y(), 0)


class Flow(QLayout):
    """Parts of any width next to each other, on as many lines as they need."""
    def __init__(self, parts=(), gap=8): super().__init__(); self.parts = []; self.setSpacing(gap); self.setContentsMargins(0, 0, 0, 0); [self.addWidget(part) for part in parts]
    def addItem(self, item): self.parts.append(item)
    def count(self): return len(self.parts)
    def itemAt(self, index): return self.parts[index] if 0 <= index < len(self.parts) else None
    def takeAt(self, index): return self.parts.pop(index) if 0 <= index < len(self.parts) else None
    def expandingDirections(self): return Qt.Orientation(0)
    def hasHeightForWidth(self): return True
    def heightForWidth(self, width): return self.place(QRect(0, 0, width, 0), True)
    def setGeometry(self, area): super().setGeometry(area); self.place(area, False)
    def minimumSize(self): return QSize(max((part.sizeHint().width() for part in self.parts if not part.isEmpty()), default=0), max((part.sizeHint().height() for part in self.parts), default=0))
    def sizeHint(self): shown = [part.sizeHint() for part in self.parts if not part.isEmpty()]; return QSize(sum(s.width() + self.spacing() for s in shown), max((s.height() for s in shown), default=0))

    def place(self, area, only_measure):
        x = y = 0; lines = [[]]; gap = self.spacing()
        for part in self.parts:
            if part.isEmpty(): continue
            if x and x + part.sizeHint().width() > area.width(): lines.append([]); x = 0
            lines[-1].append((x, part)); x += part.sizeHint().width() + gap
        for line in lines:
            high = max((part.sizeHint().height() for _, part in line), default=0)
            for x, part in line:
                size = part.sizeHint(); wide = min(size.width(), area.width()); left = area.width() - x - wide if self.parentWidget() and self.parentWidget().isRightToLeft() else x
                if not only_measure: part.setGeometry(QRect(area.x() + left, area.y() + y + (high - size.height()) // 2, wide, size.height()))
            y += high + gap
        return y - gap


class Title(QLabel):
    """The name of the conversation, cut off where the room ends."""
    def __init__(self): super().__init__(); self.setObjectName("title"); self.setTextFormat(Qt.TextFormat.PlainText); self.whole = ""
    def minimumSizeHint(self): return QSize(0, super().minimumSizeHint().height())
    def say(self, text): self.whole = text; self.setToolTip(text); self.cut()
    def cut(self): self.setText(self.fontMetrics().elidedText(self.whole, Qt.TextElideMode.ElideRight, max(self.width() - 4, 0)))
    def resizeEvent(self, event): super().resizeEvent(event); self.cut()


class Tile(Button):
    """Opens an app: its icon and its name."""
    def __init__(self, icon, text):
        super().__init__(); self.setObjectName("tile"); self.setText(text); self.setAccessibleName(text); self.setIcon(icon); self.setIconSize(QSize(28, 28)); self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon); self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed); self.setCursor(Qt.CursorShape.PointingHandCursor)


class Switch(QCheckBox):
    """On or off, at once. Works like a check box for the keyboard and for a screen reader."""
    def __init__(self, name, on=False): super().__init__(); self.setAccessibleName(name); self.setChecked(on); self.setCursor(Qt.CursorShape.PointingHandCursor); self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    def sizeHint(self): return QSize(46, 28)
    def minimumSizeHint(self): return self.sizeHint()
    def hitButton(self, place): return self.rect().contains(place)

    def paintEvent(self, _event):
        c = colours(self.palette()); on = self.isChecked(); painter = QPainter(self); painter.setRenderHint(QPainter.RenderHint.Antialiasing); track = QRectF(3, 4, 40, 20)
        if not self.isEnabled(): painter.setOpacity(.5)
        painter.setPen(QPen(QColor(c["accent"] if on else c["muted"]), 1.4)); painter.setBrush(QColor(c["accent"] if on else c["page"])); painter.drawRoundedRect(track, 10, 10)
        painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor(c["on_accent"] if on else c["muted"])); painter.drawEllipse(QPointF(33 if on != self.isRightToLeft() else 13, 14), 6.5, 6.5)
        if self.hasFocus(): painter.setPen(QPen(QColor(c["text"]), 1)); painter.setBrush(Qt.BrushStyle.NoBrush); painter.drawRoundedRect(track.adjusted(-2.5, -2.5, 2.5, 2.5), 12, 12)
        painter.end()


class Bar(QWidget):
    """How full something is. Orange when it is nearly full."""
    def __init__(self): super().__init__(); self.part = 0; self.setFixedHeight(8)
    def say(self, part): self.part = min(max(part, 0), 1); self.update()

    def paintEvent(self, _event):
        c = colours(self.palette()); painter = QPainter(self); painter.setRenderHint(QPainter.RenderHint.Antialiasing); painter.setPen(Qt.PenStyle.NoPen); painter.setBrush(QColor(c["line"])); painter.drawRoundedRect(QRectF(0, 1, self.width(), 6), 3, 3)
        long = self.width() * self.part
        if self.part: painter.setBrush(QColor("#e8850c" if self.part >= .9 else c["accent"])); painter.drawRoundedRect(QRectF(self.width() - long if self.isRightToLeft() else 0, 1, max(long, 6), 6), 3, 3)
        painter.end()


class Meter(QFrame):
    """A name, a number, a bar and a line about it."""
    def __init__(self, name):
        super().__init__(); self.setObjectName("card"); self.name, self.number, self.bar, self.about = QLabel(name), QLabel("…"), Bar(), QLabel(" "); self.name.setObjectName("cardtext"); self.number.setObjectName("number"); self.about.setObjectName("hint"); self.about.setWordWrap(True)
        box = QVBoxLayout(self); box.setContentsMargins(14, 10, 14, 12); box.setSpacing(4); [box.addWidget(part) for part in (self.name, self.number, self.bar, self.about)]; box.addStretch(1)

    def say(self, number, part, about): self.number.setText(number); self.bar.say(part); self.about.setText(about); self.setAccessibleName(f"{self.name.text()}: {number}. {about}")


class Row(QFrame):
    """A line on a page: a picture (its name, or two names if the first may be missing), a title, a text, what stands at its end and what stands below it. state: "", "good", "warn" or "bad"."""
    def __init__(self, icon, title, text="", end=(), below=(), state=""):
        super().__init__(); self.setObjectName("card"); self.setProperty("state", state); self.title, self.text = QLabel(), QLabel(); row = QHBoxLayout(self); row.setContentsMargins(14, 10, 14, 10); row.setSpacing(14)
        if icon: row.addWidget(Picture(icon), 0, Qt.AlignmentFlag.AlignTop if below else Qt.AlignmentFlag.AlignVCenter)
        words = QVBoxLayout(); words.setSpacing(3); row.addLayout(words, 1)
        for label, name, said in ((self.title, "cardtitle", title), (self.text, "cardtext", text)): label.setObjectName(name); label.setTextFormat(Qt.TextFormat.PlainText); label.setWordWrap(True); label.setText(said); label.setVisible(bool(said)); words.addWidget(label)
        if below:
            words.addSpacing(6); words.addLayout(Flow(below))
        for part in end: row.addWidget(part, 0, Qt.AlignmentFlag.AlignVCenter)


def heading(text, big=False): title = QLabel(text); title.setObjectName("hello" if big else "heading"); title.setWordWrap(True); return title
def section(text): title = QLabel(text); title.setObjectName("section"); title.setContentsMargins(2, 10, 0, 0); return title
def note(text): words = QLabel(text); words.setObjectName("note"); words.setWordWrap(True); return words


def push(text, work=None, icon=None, main=False, about=""):
    """A button with a little room between its icon and its text. about: whose button it is, for a screen reader."""
    button = QPushButton((" " if icon else "") + text); button.setObjectName("main" if main else "second"); button.setAccessibleName(f"{text}: {about}" if about else text)
    if icon: button.setIcon(QIcon.fromTheme(icon))
    if work: button.clicked.connect(lambda: work())
    return button


def empty(box):
    """Takes everything out of a layout."""
    while box.count():
        item = box.takeAt(0)
        if item.widget(): item.widget().hide(); item.widget().deleteLater()
        elif item.layout(): empty(item.layout())


def middle(page, scroll=True):
    """A page in the middle of the window, not wider than is easy to read."""
    page.setObjectName("startpage"); page.setMaximumWidth(960)
    if scroll: area = QScrollArea(); area.setObjectName("start"); area.setFrameShape(QFrame.Shape.NoFrame); area.setWidgetResizable(True); area.setAlignment(Qt.AlignmentFlag.AlignHCenter); area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); area.setWidget(page); return area
    outer = QWidget(); outer.setObjectName("startpage"); row = QHBoxLayout(outer); row.setContentsMargins(0, 0, 0, 0); row.addStretch(1); row.addWidget(page, 1000); row.addStretch(1); return outer


class Pages(QStackedWidget):
    """The pages of a window, with their names in a panel at the side. In a small window the panel shows only the icons."""
    chosen = pyqtSignal()

    def __init__(self, logo, name):
        super().__init__(); self.buttons, self.pages, self.sections, self.slim = [], [], [], False; self.side = QFrame(); self.side.setObjectName("side"); self.outer = QVBoxLayout(self.side); self.outer.setContentsMargins(10, 12, 10, 10); self.outer.setSpacing(2)
        brand = QHBoxLayout(); mark = QLabel(); mark.setPixmap(logo.pixmap(QSize(28, 28), QApplication.instance().devicePixelRatio())); self.brand = QLabel(name); self.brand.setObjectName("brand"); brand.addWidget(mark); brand.addSpacing(4); brand.addWidget(self.brand, 1); self.outer.addLayout(brand); self.outer.addSpacing(12)
        inside = QWidget(); inside.setObjectName("sidelist"); self.names = QVBoxLayout(inside); self.names.setContentsMargins(0, 0, 0, 0); self.names.setSpacing(2); self.names.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.area = QScrollArea(); self.area.setFrameShape(QFrame.Shape.NoFrame); self.area.setWidgetResizable(True); self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff); self.area.setFocusPolicy(Qt.FocusPolicy.NoFocus); self.area.setWidget(inside); self.area.setMinimumHeight(90); self.outer.addWidget(self.area, 1); self.currentChanged.connect(self.mark)

    def line(self, icon, text, work): button = SideButton(); button.setIcon(icon); button.setIconSize(QSize(18, 18)); button.say(text); button.clicked.connect(work); self.buttons.append(button); return button
    def addTab(self, page, icon, text): place = self.addWidget(page); button = self.line(icon, text, lambda: (self.setCurrentIndex(place), self.mark(), self.chosen.emit())); button.setCheckable(True); self.pages.append(button); self.names.addWidget(button); self.mark(); return place
    def addSection(self, text): title = section(text); self.sections.append(title); self.names.addWidget(title)
    def open(self, name): place = next((i for i, button in enumerate(self.pages) if button.whole == name), None); place is not None and self.setCurrentIndex(place)
    def addButton(self, icon, text, work): button = self.line(icon, text, lambda: work()); self.outer.addWidget(button); return button
    def setTabIcon(self, place, icon): self.pages[place].setIcon(icon)
    def count_at(self, place, number, about="need attention"): self.pages[place].count(number, about)
    def step(self, by): self.setCurrentIndex((self.currentIndex() + by) % self.count()); self.chosen.emit()

    def mark(self, *_):
        for place, button in enumerate(self.pages):
            button.setChecked(place == self.currentIndex())
            if button.isChecked(): self.area.ensureWidgetVisible(button, 0, 20)

    def fit(self, width):
        em = self.fontMetrics().horizontalAdvance("n"); wide = max(200, 27 * em); self.slim = width < wide + 58 * em; self.area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if self.slim else Qt.ScrollBarPolicy.ScrollBarAsNeeded); self.side.setFixedWidth(58 if self.slim else wide); [title.setVisible(not self.slim) for title in (self.brand, *self.sections)]
        for button in self.buttons: button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly if self.slim else Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
