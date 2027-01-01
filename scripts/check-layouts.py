#!/usr/bin/env python3
"""check-layouts.py NAME PROGRAM [PICTURES-FOLDER]: opens a program of ours without a screen, on every common screen size,
and reports windows larger than the screen, text that is cut off and controls that are squeezed.
It runs inside the finished system (scripts/try-apps.sh), because it needs our programs, KDE's style and the fonts."""
import os, runpy, sys
from contextlib import ExitStack
from importlib import import_module
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import QEvent, QTimer
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (QAbstractButton, QAbstractScrollArea, QApplication, QComboBox, QDialog, QHeaderView, QLabel, QLineEdit, QMenu, QMessageBox, QScrollArea,
                             QStackedWidget, QTabBar, QTabWidget, QWidget)

# What a window can use, in the desktop's own units: the taskbar (44) and the title bar (32) are taken off.
SCREENS = [("1366x768", 1366, 692, 10), ("1280x720", 1280, 644, 10), ("1024x600", 1024, 524, 10), ("portrait 800x1280", 800, 1204, 10),
           ("1920x1080", 1920, 1004, 10), ("large text 1366x768", 1366, 692, 14)]
NAME, PROGRAM = sys.argv[1:3]
PICTURES = sys.argv[3] if len(sys.argv) > 3 else None
problems, seen, count = [], set(), 0


def settle():
    for _ in range(4): QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest); QApplication.processEvents()


def words(w):
    text = w.text() if hasattr(w, "text") and callable(w.text) else ""
    return type(w).__name__ + (f" “{str(text)[:45]}”" if text else "")


def faults(window):
    for w in window.findChildren(QWidget):
        if not w.isVisible() or w.window() is not window: continue
        need = w.minimumSizeHint()
        if isinstance(w, QLabel) and w.text():
            if w.wordWrap():
                if w.height() + 2 < w.heightForWidth(w.width()): yield f"text cut off: {words(w)} ({w.height()} of {w.heightForWidth(w.width())} high)"
            elif w.width() + 1 < w.sizeHint().width() or w.height() + 1 < w.sizeHint().height(): yield f"text cut off: {words(w)}"
        elif isinstance(w, QAbstractButton) and not isinstance(w.parentWidget(), (QTabBar, QLineEdit, QAbstractScrollArea)):
            if w.width() + 1 < need.width() or w.height() + 1 < need.height(): yield f"squeezed: {words(w)}"
        elif isinstance(w, (QComboBox, QLineEdit, QAbstractScrollArea)) and not isinstance(w, QHeaderView) and w.height() + 3 < min(need.height(), 60): yield f"squeezed: {words(w)}"
        if isinstance(w, QScrollArea) and w.widget() and w.horizontalScrollBar().maximum() > 0: yield f"must be scrolled sideways: {type(w.widget()).__name__}"


def measure(window, title):
    global count
    before, app = window.size(), QApplication.instance()
    for screen, width, height, points in SCREENS:
        font = QFont("Inter", points); app.setFont(font); settle()
        big = max(1.0, points / 10)
        window.resize(min(width, int(before.width() * big)), min(height, int(before.height() * big))); settle(); count += 1
        if window.width() > width or window.height() > height:
            problems.append((title, screen, f"window needs {window.width()}x{window.height()}, there is {width}x{height}"))
        for fault in dict.fromkeys(faults(window)): problems.append((title, screen, fault))
        if PICTURES: window.grab().save(f"{PICTURES}/{NAME}-{title}-{screen}.png".replace(" ", "_"))
    app.setFont(QFont("Inter", 10)); window.resize(before); settle()


def pages(window, title):
    """Every tab and page of a window, also those inside another one."""
    tabs = ([window] if isinstance(window, (QTabWidget, QStackedWidget)) else []) + window.findChildren(QTabWidget) + [s for s in window.findChildren(QStackedWidget) if not isinstance(s.parentWidget(), QTabWidget)]
    tabs = [t for t in tabs if t.count() > 1]
    if not tabs: return measure(window, title)
    for i in range(tabs[0].count()):
        tabs[0].setCurrentIndex(i); settle()
        measure(window, f"{title}-{tabs[0].tabText(i) if isinstance(tabs[0], QTabWidget) else i}")


def dialog(self, *_):
    """In place of waiting for an answer: measure the dialog and close it."""
    title = self.windowTitle() or (self.text()[:20] if isinstance(self, QMessageBox) else type(self).__name__)
    if not isinstance(self, QMessageBox) and title not in seen: seen.add(title); self.show(); settle(); pages(self, title.replace("/", "-"))
    self.close(); return 0


def everything(scope):
    window = max((w for w in QApplication.topLevelWidgets() if w.isVisible() and not isinstance(w, QMenu)), key=lambda w: w.width() * w.height())
    seen.add(window.windowTitle()); pages(window, window.windowTitle())
    for opener in OPENERS.get(NAME, []):
        try: opener(window, sys.modules["__main__"].__dict__ if scope is None else scope)
        except Exception as error: problems.append((opener.__name__, "-", f"could not be opened: {type(error).__name__}: {error}")); continue
        settle()
        for w in QApplication.topLevelWidgets():
            if isinstance(w, QDialog) and w.isVisible() and w is not window: dialog(w)


def opener(call, name):
    call.__name__ = name; return call


# Measure the new Center dialogs with deterministic, non-mutating fixtures.
# The normal installed-payload journey suite tests routing separately.
def center_dialog(window, module, name, suppress=(), live=None):
    source = import_module(module)
    cls = getattr(source, name)
    with ExitStack() as stack:
        for method in suppress:
            stack.enter_context(patch.object(cls, method, lambda *_: None))
        options = {} if live is None else {"live": live}
        if name == "FileExplorer":
            options["lookup"] = lambda key: "/home/fixture/Localized documents and photos" if key == "DocumentsLocation" else "/home/fixture"
            options["available"] = lambda _name: True
        elif name == "DeviceOverview":
            stack.enter_context(patch.object(source.backend, "device_details", return_value=[("Computer", "Fixture laptop"), ("Memory", "8 GiB")]))
        elif name == "RecoveryMedia":
            stack.enter_context(patch.object(source.backend, "writer_available", return_value=False))
            stack.enter_context(patch.object(source.backend, "policy_allows_writer", return_value=False))
        view = cls(window, **options)
        if live is not None:
            view.setWindowTitle(view.windowTitle() + (" - live" if live else " - installed"))
        try:
            dialog(view)
        finally:
            view.deleteLater()


def center_favorites(window, _scope):
    """Measure both empty and populated Favorites using isolated scanner preferences."""
    from desktop_experience import FAVORITES_KEY
    previous = window.settings.value(FAVORITES_KEY, "", str)
    try:
        for raw, title in (("[]", "Empty favorite settings"),
                           ('["Keyboard and languages", "Display and accessibility", "Secure System Reset and Rollback"]', "Pinned favorite settings")):
            window.settings.setValue(FAVORITES_KEY, raw)
            window.open_at({"section": "favorites"})
            settle()
            measure(window, title)
    finally:
        window.settings.setValue(FAVORITES_KEY, previous)
        window.open_at({"section": ""})


def center_app_status(window, scope):
    """Measure recommended app cards with each status, not just the loading page."""
    if window.looking_up:
        window.looking_up.wait()
        settle()
    if not window.application_entries:
        window.application_entries = scope["load_application_catalogue"]()
    statuses = ("Installed", "Not installed", "Needs attention", "Status unavailable")
    with patch.object(window, "show_applications", lambda: None):
        window.tabs.setCurrentIndex(scope["APPLICATIONS_TAB"])
        window.application_ready = True
        window.application_error = ""
        window.application_states = {entry["package_id"]: statuses[i % len(statuses)]
                                     for i, entry in enumerate(window.application_entries)}
        window.application_status_filter.setCurrentIndex(0)
        window.app_search.clear()
        window.filter_applications()
        settle()
        measure(window, "App Store installation statuses")
        window.tabs.setCurrentIndex(scope["SETTINGS_TAB"])


def center_accessibility_guide(window, _scope):
    window.accessibility_guide()
    dialog = window.accessibility_window
    try:
        settle()
        measure(dialog, "Accessibility guide English")
        window.guide_language.setCurrentIndex(1)
        settle()
        measure(dialog, "Accessibility guide Urdu")
    finally:
        dialog.close()


def center_compatibility_guide(window, _scope):
    window.compatibility_guide()
    dialog = window.compatibility_window
    try:
        settle()
        measure(dialog, "Software compatibility guide")
        window.compatibility_choice.setCurrentIndex(window.compatibility_choice.findData("spreadsheets"))
        window.compatibility_status.setText("Wine: Not found on PATH\nNative Bottles: Not found on PATH\nFlatpak Bottles: Status unavailable\nDiscover: Found on PATH\nPresence does not establish application compatibility.")
        settle()
        measure(dialog, "Software compatibility inventory")
    finally:
        dialog.close()


def center_health_guide(window, _scope):
    window.health_guide()
    dialog = window.health_window
    try:
        settle()
        measure(dialog, "System health and diagnostics")
        from health_review import CHECKS, report
        window.health_status.setText(report({key: ("security-medium",) for _, key, _ in CHECKS}, refreshing=True))
        settle()
        measure(dialog, "System health findings")
    finally:
        dialog.close()


def center_identity_guide(window, _scope):
    window.identity_guide()
    dialog = window.identity_window
    try:
        settle()
        measure(dialog, "Accounts and identity overview")
        window.identity_status.setText("Current process: Non-root process\nLocal sudo group: Not reported in current process groups\nCompany login record: Present\nManaged policy record: Unavailable\nFamily configuration record: Not found\nAdministrator authorization, sign-in success and policy enforcement: Not verified")
        settle()
        measure(dialog, "Accounts and identity readings")
    finally:
        dialog.close()


def center_maintenance_guide(window, _scope):
    window.maintenance_guide()
    dialog = window.maintenance_window
    try:
        settle()
        measure(dialog, "Update and maintenance overview")
        window.maintenance_status.setText("Restart marker: Present — save your work and plan a restart\nPackage index refresh: Configured every 1 day(s)\nUnattended upgrades: Configured every 1 day(s)\nCurrent APT history: Read (recent portion)\nLatest transaction started: 2027-01-01 09:00:00\nLatest transaction: End not recorded\nLatest transaction: Error recorded; review Software Diagnostics\nLatest upgrade with end recorded: 2026-12-31 10:01:00 — Error recorded\nUpdate availability, security coverage and installation success: Not verified")
        settle()
        measure(dialog, "Update and maintenance readings")
    finally:
        dialog.close()


def center_presentation_guide(window, _scope):
    window.presentation_guide()
    dialog = window.presentation_window
    try:
        settle()
        measure(dialog, "Projectors and multiple screens")
        window.presentation_status.setText("Desktop session: Wayland\nConnected outputs: 3 reported\nActive outputs: 2 reported\nConnected but inactive: 1 reported\n  Active output 1: 1920x1080 — 60 Hz\n  Active output 2: 3840x2160 — 59.94 Hz\nMirroring, visible image, scaling and projector privacy: Not verified")
        settle()
        measure(dialog, "Presentation display readings")
    finally:
        dialog.close()


def center_meeting_guide(window, _scope):
    window.meeting_guide()
    dialog = window.meeting_window
    try:
        settle()
        measure(dialog, "Audio and meeting readiness")
        window.meeting_status.setText("Audio control service: Responded\nOutput devices: 2 reported; default reported\nInput devices: 1 reported; default not confirmed\nOutput volume: 45% — Not muted\nMicrophone level: Unknown\nSound playback, recording, camera and call quality: Not tested")
        settle()
        measure(dialog, "Audio and meeting readings")
    finally:
        dialog.close()


def center_power_guide(window, _scope):
    window.power_guide()
    dialog = window.power_window
    try:
        settle()
        measure(dialog, "Battery and sleep overview")
        window.power_status.setText("External power: Connected\nPower profile: Balanced\nBattery 1: 45% charge — Charging\n  Reported capacity estimate: 82%\nBattery 2: Unknown charge — Unknown\n  Reported capacity estimate: Unknown\nKernel sleep states: light sleep, standby, suspend, hibernate\nReported sleep blockers: 2\nBattery run time and sleep/resume success: Not tested")
        settle()
        measure(dialog, "Battery and sleep readings")
    finally:
        dialog.close()


def center_storage_guide(window, _scope):
    window.storage_guide()
    dialog = window.storage_window
    try:
        settle()
        measure(dialog, "Storage and backup guide")
        window.storage_status.setText("System filesystem: 1.0 GiB free of 100.0 GiB (1% free) — Low free space\nPersonal files filesystem: Unavailable\nThese locations may share one filesystem. Do not add their capacities together.")
        settle()
        measure(dialog, "Storage and backup capacity")
    finally:
        dialog.close()


def center_printing_guide(window, _scope):
    window.printing_guide()
    dialog = window.printing_window
    try:
        settle()
        measure(dialog, "Printing and scanning guide")
        window.printing_choice.setCurrentIndex(window.printing_choice.findData("repair"))
        window.printing_status.setText("Local print service: Inactive\nPrinter settings launcher: Found\nScanning app launcher: Not found\nPDF tools launcher: Found\nDevice Doctor launcher: Found\nPrinter, queue and scanner readiness: Not tested")
        settle()
        measure(dialog, "Printing and scanning readiness")
    finally:
        dialog.close()


def center_connectivity_guide(window, _scope):
    window.connectivity_guide()
    dialog = window.connectivity_window
    try:
        settle()
        measure(dialog, "Network and connectivity guide")
        window.connectivity_status.setText("Networking: Enabled\nWi-Fi radio: Enabled\nRadio block: Hardware blocked — review the physical switch\nWi-Fi: 0 connected / 1 detected\nEthernet: 1 connected / 1 detected\nVPN: Active connection reported\nInternet reachability: Not tested")
        settle()
        measure(dialog, "Local connection overview")
    finally:
        dialog.close()


def center_gaming_guide(window, _scope):
    window.gaming_guide()
    dialog = window.gaming_window
    try:
        settle()
        measure(dialog, "Performance and gaming guide")
        window.gaming_status.setText("Memory available: 3.0 GiB of 8.0 GiB\nPower profile: balanced\nExternal power: Online\nGraphics: PCI inventory available\nFixture graphics controller — driver: amdgpu\nGameMode launcher: Found on PATH\nSteam launcher: Not found on PATH\nThermal sensors:\nx86_pkg_temp: 45.0 °C")
        settle()
        measure(dialog, "Gaming readiness inventory")
    finally:
        dialog.close()


def center_privacy_guide(window, _scope):
    window.privacy_guide()
    dialog = window.privacy_window
    try:
        settle()
        measure(dialog, "Privacy review")
        window.privacy_status.setText("Latest available Center results (not a fresh scan):\nGuard: Attack detection is active, but its events can't be read\nFirewall: Firewall status unavailable\nUpdates: Restart to finish updating\nAppArmor: AppArmor kernel support and service active\nSecure Boot: Secure Boot status unavailable\nDNS: Dangerous site blocking configured")
        settle()
        measure(dialog, "Privacy review findings")
    finally:
        dialog.close()


CENTER_DIALOGS = (
    ("control_dialogs", "QuickControls", ("refresh_status",), None),
    ("control_dialogs", "DeviceOverview", (), None),
    ("display_dialogs", "DisplayControls", ("refresh_status",), None),
    ("control_dialogs", "RestartSchedule", ("refresh_status",), False),
    *((module, name, suppress, live)
      for module, name, suppress in (
          ("recovery_dialog", "RecoveryCenter", ("refresh",)),
          ("startup_repair_dialog", "StartupRepair", ("refresh",)),
          ("offline_recovery_dialog", "OfflineRecovery", ("refresh",)),
          ("reset_recovery_dialog", "ResetRecovery", ("refresh",)),
          ("recovery_media_dialog", "RecoveryMedia", ()),
          ("file_explorer_dialog", "FileExplorer", ()),
      ) for live in (False, True)),
)


AI = ["AssistantMemoryDialog", "KnowledgeLibraryDialog", "ConversationHistoryDialog", "ScriptReviewDialog", "LocalActionHistoryDialog", "FileToolsDialog",
      "DesktopWorkflowDialog", "TaskChecklistDialog", "SettingsDialog", "SecurityCheckDialog"]
RULES = {"web": "filter", "allowed": [], "blocked": [], "limit": True, "minutes": 120, "weekend_minutes": 180, "weekend": [5, 6], "start": "07:00", "end": "20:30", "ask_apps": True}
OPENERS = {
    "center": [center_favorites, center_app_status, center_accessibility_guide, center_compatibility_guide, center_gaming_guide, center_privacy_guide, center_connectivity_guide, center_printing_guide, center_storage_guide, center_power_guide, center_meeting_guide, center_presentation_guide, center_maintenance_guide, center_health_guide, center_identity_guide, opener(lambda w, g: w.first_steps(), "first steps"), opener(lambda w, g: w.connect_phone(), "phone integration"),
               opener(lambda w, g: (w.results.clear(), g.update(can_protect=lambda _: [(k, True) for k in g["PROTECT"]]), w.protect()), "protect"),
               *[opener(lambda w, _g, spec=spec: center_dialog(w, *spec), spec[1] + (" live" if spec[3] else ""))
                 for spec in CENTER_DIALOGS]],
    "ai": [opener(lambda w, g, c=c: g[c](w).exec(), c) for c in AI],
    "family": [opener(lambda w, g: g["Form"](w, "sara", "Sara Khan", RULES, True).exec(), "add"), opener(lambda w, g: g["Form"](w, "sara", "Sara Khan", RULES).exec(), "change")],
    "safe-banking": [opener(lambda w, g: w.edit(None), "add")],
    "console": [opener(lambda w, g: w.connect_here(), "connect"), opener(lambda w, g: w.opened({"console": False}), "start"),
                opener(lambda w, g: (setattr(w, "data", {"groups": {"Head office": {}}, "computers": {}}), w.groups()), "groups")],
}


def run(*_):
    def later():
        code = 1
        try:
            everything(None if not caller else caller); code = 0
        except Exception:
            import traceback; traceback.print_exc()
        kept = {}
        for title, screen, fault in problems: kept.setdefault((title, fault), []).append(screen)
        for (title, fault), screens in kept.items(): print(f"LAYOUT: {NAME} / {title} [{', '.join(screens)}]: {fault}")
        print(f"{NAME}: {count} layouts looked at, {len(kept)} problems"); sys.stdout.flush(); os._exit(1 if kept else code)
    caller = sys._getframe(1).f_globals
    app = QApplication.instance(); app.setStyle("Breeze"); app.setFont(QFont("Inter", 10)); QTimer.singleShot(2500, later)
    return start()


start, QApplication.exec = QApplication.exec, run
QDialog.exec = dialog
sys.argv = [PROGRAM]; sys.path.insert(0, os.path.dirname(PROGRAM)); runpy.run_path(PROGRAM, run_name="__main__")

