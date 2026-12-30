"""Quick Access to existing Dolphin and Plasma features, not a second file manager."""
import shutil

from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QFrame, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QTabWidget, QVBoxLayout, QWidget,
)

from folder_locations import folder_rows, folder_command

OS_ID = "@OS_ID@"
FILE_TOOLS = (
    ("trash", "Recycle bin (Trash)", "edit-delete", ("dolphin", "trash:/")),
    ("storage", "Storage Analyzer", "drive-harddisk", (f"{OS_ID}-jobs", "--page", "Storage Analyzer")),
    ("rename", "Bulk File Renamer", "edit-rename", (f"{OS_ID}-jobs", "--page", "Bulk File Renamer")),
)
DESKTOP_TOOLS = (
    ("Keyboard shortcuts", "preferences-desktop-keyboard-shortcuts", ("systemsettings", "kcm_keys")),
    ("Display and accessibility", "preferences-desktop-accessibility", "display-controls"),
)


def words(text):
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    return label


class FileExplorer(QDialog):
    """Review configured folders, then hand off only the explicitly selected action."""

    def __init__(self, parent=None, desktop=False, live=False, lookup=None, available=shutil.which):
        super().__init__(parent)
        self.setWindowTitle("Paksa File Explorer Quick Access")
        screen = QApplication.primaryScreen()
        if screen:
            self.resize(QSize(720, 600).boundedTo(screen.availableSize() - QSize(24, 48)))
        self.lookup, self.available, self.target = lookup, available, None
        self.paths, self.folder_buttons, self.folder_labels = {}, {}, {}
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 14)
        heading = words("Desktop and File Explorer")
        heading.setObjectName("heading")
        outer.addWidget(heading)
        self.tabs = QTabWidget()
        self.tabs.setAccessibleName("Desktop and File Explorer sections")
        outer.addWidget(self.tabs, 1)

        folders = QWidget()
        sheet = QVBoxLayout(folders)
        sheet.addWidget(words("Open the personal folders configured for this account in Dolphin. No personal file contents are read, and no files are moved or deleted by Quick Access."))
        if live:
            sheet.addWidget(words("These are the live session’s folders, not the folders of an installed system."))
        self.rows = QVBoxLayout()
        sheet.addLayout(self.rows)
        sheet.addWidget(words("File tools"))
        self.tool_buttons = {}
        for key, label, icon, command in FILE_TOOLS:
            button = QPushButton(QIcon.fromTheme(icon), label)
            button.setAccessibleName("Open " + label)
            button.clicked.connect(lambda _checked=False, cmd=command: self.open_tool(cmd))
            self.tool_buttons[key] = button
            sheet.addWidget(button)
        sheet.addWidget(words("Use Dolphin’s Places sidebar for favorite folders and drives, its search box to find files, and its tabs or split view to work in more than one folder. Right-click a file for Paksa’s existing safety and PDF tools."))
        sheet.addStretch(1)
        self.folders_page = self.scroll(folders)
        self.tabs.addTab(self.folders_page, "Quick Access")

        guide = QWidget()
        tips = QVBoxLayout(guide)
        for title, description in (
            ("Find an app", "Press the Meta (Windows) key on the default Paksa desktop. Type an app or setting name."),
            ("Taskbar", "Click pinned or running apps to switch to them. Use the application or taskbar context menu to change pins and panel settings."),
            ("Arrange windows", "Drag a window to the screen edge to use the default Paksa snapping behavior. Plasma also offers virtual desktops."),
            ("File Explorer", "The pinned Dolphin icon opens your files. Use its location bar, Places, search, tabs and context menus; Items placed in Trash can usually be restored until it is emptied; permanent deletion is different."),
        ):
            title_label = words(title)
            title_label.setObjectName("heading")
            tips.addWidget(title_label)
            tips.addWidget(words(description))
        tips.addWidget(words("Shortcuts and panel behavior can be customized. Review the actual settings on your computer."))
        self.desktop_buttons = []
        for label, icon, command in DESKTOP_TOOLS:
            button = QPushButton(QIcon.fromTheme(icon), label)
            button.setAccessibleName("Open " + label)
            button.clicked.connect(lambda _checked=False, cmd=command: self.open_tool(cmd))
            self.desktop_buttons.append((button, command))
            tips.addWidget(button)
        tips.addStretch(1)
        self.guide_page = self.scroll(guide)
        self.tabs.addTab(self.guide_page, "Desktop guide")

        self.status = words("")
        self.status.setAccessibleName("File Explorer status")
        outer.addWidget(self.status)
        footer = QHBoxLayout()
        refresh = QPushButton(QIcon.fromTheme("view-refresh"), "Refresh locations")
        refresh.clicked.connect(self.refresh)
        footer.addWidget(refresh)
        footer.addStretch(1)
        close = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        close.rejected.connect(self.reject)
        footer.addWidget(close)
        outer.addLayout(footer)
        self.refresh()
        self.select_page(desktop)

    def select_page(self, desktop=False):
        self.tabs.setCurrentWidget(self.guide_page if desktop else self.folders_page)

    @staticmethod
    def scroll(page):
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setWidget(page)
        return area

    def refresh(self):
        dolphin = bool(self.available("dolphin"))
        rows = folder_rows(self.lookup)
        self.paths = {key: path for key, _label, _icon, path in rows}
        home = self.paths.get("home")
        for key, label, icon, path in rows:
            if key not in self.folder_buttons:
                row = QHBoxLayout()
                button = QPushButton(QIcon.fromTheme(icon), label)
                button.setAccessibleName("Open " + label + " in File Explorer")
                button.clicked.connect(lambda _checked=False, name=key: self.open_folder(name))
                self.folder_buttons[key] = button
                location = words("")
                location.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard)
                location.setAccessibleName(label + " configured location")
                self.folder_labels[key] = location
                row.addWidget(button)
                row.addWidget(location, 1)
                self.rows.addLayout(row)
            self.folder_buttons[key].setEnabled(bool(path) and dolphin)
            self.folder_labels[key].setText((path + (" (same location as Home)" if key != "home" and path == home else ""))
                                            if path else "Location unavailable")
        for key, _label, _icon, command in FILE_TOOLS:
            self.tool_buttons[key].setEnabled(bool(self.available(command[0])))
        for button, command in self.desktop_buttons:
            button.setEnabled(isinstance(command, str) or bool(self.available(command[0])))
        self.status.setText("Locations are reported by the desktop; their existence and access have not been checked."
                            if dolphin else "Dolphin is not installed or available. Other available tools can still be opened.")

    def open_folder(self, key):
        # Re-read before opening, so a changed configuration is never opened
        # silently. The native file manager handles access and existence errors.
        if key not in self.paths or not self.paths[key]:
            return
        current = dict((k, path) for k, _, _, path in folder_rows(self.lookup))
        if current.get(key) != self.paths[key]:
            self.refresh()
            self.status.setText("The configured folder changed. Review the updated location and choose it again.")
            return
        # Generate the URI from the reviewed snapshot, without a second lookup.
        command = folder_command(key, lambda _location: current[key])
        if not command or not self.available("dolphin"):
            self.refresh()
            self.status.setText("File Explorer or this folder location is unavailable.")
            return
        self.target = list(command)
        self.accept()

    def open_tool(self, command):
        # Only button-bound, fixed native destinations (including the old
        # display control dialog) are valid, even if called outside the UI.
        known = [item[3] for item in FILE_TOOLS] + [item[2] for item in DESKTOP_TOOLS]
        if command not in known:
            return
        if isinstance(command, tuple) and not self.available(command[0]):
            self.refresh()
            self.status.setText("This tool is not available.")
            return
        self.target = command if isinstance(command, str) else list(command)
        self.accept()
