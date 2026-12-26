"""How Paksa AI's window looks. Every colour comes from the desktop's own colours, so light, dark and high contrast all fit."""
from PyQt6.QtCore import QPointF, QRect, QSize, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPalette, QPen
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QLayout, QPushButton, QSizePolicy, QToolButton, QVBoxLayout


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
            "accent": accent.name(), "accent_hover": mix(accent, white if dark else black, .12), "on_accent": max((white, black), key=lambda c: contrast(c, accent)).name(), "soft": mix(base, accent, .22 if dark else .12), "chosen": mix(window, accent, .24)}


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
#card { background: %(card)s; border: 1px solid %(line)s; border-radius: 12px; text-align: left; } #card:hover { border-color: %(accent)s; background: %(soft)s; } #card:focus { border-color: %(accent)s; }
#cardtitle { font-weight: 600; } #cardtext { color: %(muted)s; } #hello { font-size: %(hello)spt; font-weight: 600; }
#notice { background: %(soft)s; border: none; border-radius: 12px; } #you { background: %(soft)s; border: none; border-radius: 14px; } #words { background: transparent; border: none; }
#copy { border: 1px solid transparent; border-radius: 6px; padding: 3px 7px; background: transparent; color: %(muted)s; }
""" % {**c, "brand": round(size * 1.3, 1), "hello": round(size * 1.9, 1), "small": round(max(size * .8, 7.5), 1)}


def tinted(name, colour, size=18):
    """A one-colour icon in the given colour, such as white on the main button."""
    ratio = QApplication.instance().devicePixelRatio(); picture = QIcon.fromTheme(name).pixmap(QSize(size, size), ratio)
    if picture.isNull(): return QIcon()
    painter = QPainter(picture); painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn); painter.fillRect(picture.rect(), QColor(colour)); painter.end(); icon = QIcon(picture); icon.addPixmap(picture, QIcon.Mode.Disabled); return icon


class Button(QToolButton):
    """A flat button with a little room between its icon and its text."""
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
        super().__init__(); self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed); self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon); self.whole = ""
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
        self.picture = QLabel(); name = QLabel(title); name.setObjectName("cardtitle"); name.setWordWrap(True); about = QLabel(text); about.setObjectName("cardtext"); about.setWordWrap(True)
        box = QHBoxLayout(self); box.setContentsMargins(14, 12, 14, 12); box.setSpacing(12); box.addWidget(self.picture, 0, Qt.AlignmentFlag.AlignTop); words = QVBoxLayout(); words.setSpacing(3); words.addWidget(name); words.addWidget(about); words.addStretch(1); box.addLayout(words, 1)
        for part in (self.picture, name, about): part.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        rule = self.sizePolicy(); rule.setHorizontalPolicy(QSizePolicy.Policy.Expanding); rule.setVerticalPolicy(QSizePolicy.Policy.Minimum); rule.setHeightForWidth(True); self.setSizePolicy(rule)

    def paint(self, colour): self.picture.setPixmap(tinted(self.icon_name, colour, 22).pixmap(QSize(22, 22), self.devicePixelRatio()))
    def hasHeightForWidth(self): return True
    def heightForWidth(self, width): return self.layout().totalHeightForWidth(width)
    def sizeHint(self): return QSize(240, self.heightForWidth(240))
    def minimumSizeHint(self): return QSize(150, 40)


class Cards(QLayout):
    """As many equally wide columns as fit, and every row as high as its highest card."""
    def __init__(self, width=230, gap=12): super().__init__(); self.cards, self.wide = [], width; self.setSpacing(gap); self.setContentsMargins(0, 0, 0, 0)
    def addItem(self, item): self.cards.append(item)
    def count(self): return len(self.cards)
    def itemAt(self, index): return self.cards[index] if 0 <= index < len(self.cards) else None
    def takeAt(self, index): return self.cards.pop(index) if 0 <= index < len(self.cards) else None
    def expandingDirections(self): return Qt.Orientation(0)
    def hasHeightForWidth(self): return True
    def heightForWidth(self, width): return self.place(QRect(0, 0, width, 0), True)
    def setGeometry(self, area): super().setGeometry(area); self.place(area, False)
    def sizeHint(self): return QSize(self.wide * 3, self.heightForWidth(self.wide * 3))
    def minimumSize(self): return QSize(160, 40)

    def place(self, area, only_measure):
        gap = self.spacing(); columns = max(1, min(3, (area.width() + gap) // (self.wide + gap))); width = (area.width() - gap * (columns - 1)) // columns; y = area.y()
        for first in range(0, len(self.cards), columns):
            row = self.cards[first:first + columns]; high = max(card.heightForWidth(width) for card in row)
            if not only_measure:
                for place, card in enumerate(row): card.setGeometry(QRect(area.x() + place * (width + gap), y, width, high))
            y += high + gap
        return max(y - gap - area.y(), 0)


class Title(QLabel):
    """The name of the conversation, cut off where the room ends."""
    def __init__(self): super().__init__(); self.setObjectName("title"); self.setTextFormat(Qt.TextFormat.PlainText); self.whole = ""
    def minimumSizeHint(self): return QSize(0, super().minimumSizeHint().height())
    def say(self, text): self.whole = text; self.setToolTip(text); self.cut()
    def cut(self): self.setText(self.fontMetrics().elidedText(self.whole, Qt.TextElideMode.ElideRight, max(self.width() - 4, 0)))
    def resizeEvent(self, event): super().resizeEvent(event); self.cut()
