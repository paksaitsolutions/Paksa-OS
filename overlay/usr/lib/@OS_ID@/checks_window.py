"""The pages in Daily jobs that check one part of this computer: first what is wrong, in plain words and with a button that repairs it, then all details.

The checks only read. A repair is one of those in repair.py, and the part is checked again afterwards."""
import datetime, os, re, subprocess, sys, threading

from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QVBoxLayout, QWidget

sys.path.append("/usr/lib/paksa-ai")
import look as looks
import catalogue, check_up, repair


class Task(QObject):
    """Work that would make the window hang. done gives the result, or None and what kind of fault it was."""
    done = pyqtSignal(object, str)
    def __init__(self, work, parent, then): super().__init__(parent); self.work = work; self.done.connect(then); threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        try: answer = self.work(), ""
        except Exception as fault: print(f"{type(fault).__name__}: {fault}", file=sys.stderr); answer = None, type(fault).__name__
        try: self.done.emit(*answer)
        except RuntimeError: pass  # the window was closed in the meantime


def start(command): subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def open_from_catalogue(parent, name):
    try: start(next(thing[4] for thing in catalogue.THINGS if thing[1] == name))
    except (OSError, StopIteration): QMessageBox.information(parent, "Daily jobs", f"“{name}” could not be opened. Look for it in the application menu.")


def sections(report):
    """A report as [(title, [lines])]. Titles stand at the start of a line, everything else is set in."""
    found = []
    for line in report.split("\n")[1:]:
        if line and not line[0].isspace(): found.append((line.strip(), []))
        elif line.strip() and found: found[-1][1].append(line[2:].rstrip() if line.startswith("  ") else line.rstrip())
    return [(title, lines) for title, lines in found if lines]


def save_diagnostic_report(path, content):
    """Create a private report file without ever replacing an existing file."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    descriptor = os.open(path, flags, 0o600)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            descriptor = -1
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        if descriptor >= 0:
            os.close(descriptor)
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    return path


class Check(QWidget):
    """collect: reads everything. report: makes a text of it. judge: {name of the part: what is wrong with it, from the same result}. more: [(text, work(result))], always there."""
    def __init__(self, title, about, collect, report, judge, more=()):
        super().__init__(); self.collect, self.report, self.judge, self.result, self.task, self.text = collect, report, judge, None, None, ""
        box = QVBoxLayout(self); box.setContentsMargins(24, 20, 24, 20); box.setSpacing(10); self.name = title; self.title = looks.heading(title); self.go = looks.push("Check now", self.check, main=True, about=title); self.copy = looks.push("Copy report", self.copy_report, about=title); self.copy.hide(); self.save = looks.push("Save report", self.save_report, about=title); self.save.hide()
        head = QHBoxLayout(); head.setSpacing(10); head.addWidget(self.title, 1); head.addWidget(self.copy); head.addWidget(self.save); head.addWidget(self.go); box.addLayout(head); box.addWidget(looks.note(about))
        if more: box.addLayout(looks.Flow(looks.push(text, lambda work=work: work(self.result or {})) for text, work in more))
        self.found = QVBoxLayout(); self.found.setSpacing(10); box.addLayout(self.found); self.details = QVBoxLayout(); self.details.setSpacing(10); box.addLayout(self.details); box.addStretch(1)
        self.found.addWidget(looks.Row("view-refresh", "Not checked yet", "Choose “Check now”. It only reads, and changes nothing."))

    def busy(self, text):
        self.setFocus(); self.go.setEnabled(False);  # else the keyboard would jump to some other button
        self.title.setText(text); self.found.parentWidget().setCursor(Qt.CursorShape.BusyCursor)

    def check(self):
        if not self.task: self.busy("Checking…"); self.task = Task(self.collect, self, self.checked)

    def repair(self, name):
        if self.task: return
        if name.startswith("open:"): return open_from_catalogue(self, name[5:])
        self.busy("Repairing…"); [part.setEnabled(False) for part in self.findChildren(looks.Row)]
        self.task = Task(lambda: (repair.run(name), self.collect()), self, lambda answer, fault: self.checked(answer and answer[1], fault, "Nothing was repaired." if not answer else answer[0] or "Repaired."))

    def checked(self, result, fault, said=""):
        self.task.deleteLater(); self.task = None; self.unsetCursor(); self.go.setEnabled(True); self.go.setText("Check again"); self.hasFocus() and self.go.setFocus(); looks.empty(self.found); looks.empty(self.details); self.result = result; self.copy.setVisible(bool(result)); self.save.setVisible(bool(result))
        if not result: self.title.setText(self.name); self.found.addWidget(looks.Row("dialog-warning", "The check did not work", f"Try again. If it stays like this, restart the computer. ({fault})", state="warn")); return
        found = []
        for part, judge in self.judge.items():
            try: found += [(part, *each) for each in judge(result)]
            except Exception as wrong: print(f"{part}: {type(wrong).__name__}: {wrong}", file=sys.stderr); found.append((part, "look", "This could not be judged. The details are below.", ""))
        found.sort(key=lambda each: ("bad", "look", "good").index(each[1])); bad = sum(each[1] == "bad" for each in found); self.title.setText(f"{bad} thing{'s need' if bad > 1 else ' needs'} attention" if bad else self.name)
        if said: self.found.addWidget(looks.Row("dialog-information", said if said != "Repaired." or not bad else "The repair was done, but this still needs attention:"))
        for part, level, what, todo, *more in found:
            name = more[0] if more else None; button = repair.label(name); missing = part in check_up.OPTIONAL and re.match(r"No |This computer has no", what)  # not having one is no fault
            if button: todo = re.sub(r"(?:Then open|Open) Daily jobs → [^.]*\.", "", todo).strip()  # that is here
            self.found.addWidget(looks.Row("dialog-information" if missing else {"bad": "security-low", "look": "security-medium"}.get(level, "security-high"), f"{check_up.CHECKS[part][0]}: {what}" if len(self.judge) > 1 and part in check_up.CHECKS else what, todo,
                                           [looks.push(button, lambda name=name: self.repair(name), main=level != "good" and not missing, about=what)] if button else (), state="" if missing else {"bad": "bad", "look": "warn"}.get(level, "")))
        self.text = self.report(result); parts = sections(self.text); last = [(title, lines) for title, lines in parts if "SAFETY" in title or title == "INTERPRETATION"]; holder = QWidget(); cards = looks.Cards(38 * self.fontMetrics().horizontalAdvance("n"), 10, 2); holder.setLayout(cards)
        rule = holder.sizePolicy(); rule.setHeightForWidth(True); holder.setSizePolicy(rule); self.details.addWidget(looks.section("DETAILS"))
        for title, lines in parts:
            if (title, lines) not in last: cards.addWidget(self.detail(title, lines))
        self.details.addWidget(holder)
        if last: words = QLabel(" ".join(line.strip() for _, lines in last for line in lines)); words.setObjectName("hint"); words.setTextFormat(Qt.TextFormat.PlainText); words.setWordWrap(True); self.details.addWidget(words)

    @staticmethod
    def detail(title, lines):
        card = QFrame(); card.setObjectName("card"); box = QVBoxLayout(card); box.setContentsMargins(14, 10, 14, 12); box.setSpacing(4); name = QLabel(title); name.setObjectName("section"); words = QLabel("\n".join(lines)); words.setTextFormat(Qt.TextFormat.PlainText); words.setWordWrap(True)
        words.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse | Qt.TextInteractionFlag.TextSelectableByKeyboard); words.setAccessibleName(f"{title}: {words.text()}"); box.addWidget(name); box.addWidget(words); box.addStretch(1); return card

    def save_report(self):
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        suggested = os.path.join(os.path.expanduser("~"), f"paksa-diagnostic-{stamp}.txt")
        path, _ = QFileDialog.getSaveFileName(self, "Save diagnostic report", suggested, "Text reports (*.txt)")
        if not path:
            return
        try:
            save_diagnostic_report(path, self.text)
        except FileExistsError:
            QMessageBox.information(self, "Report not saved", "That file already exists. Choose a different name; Paksa never overwrites reports.")
        except OSError as fault:
            QMessageBox.warning(self, "Report not saved", f"The report could not be saved: {fault}")
        else:
            QMessageBox.information(self, "Report saved", f"Saved a private diagnostic report to:\n{path}\n\nReview it before sharing; it may contain device names, queue names and local system details.")

    def copy_report(self): QApplication.clipboard().setText(self.text); self.copy.setText("Copied")


# ---------- What is wrong with the parts that Paksa AI's check-up does not know ----------
def judge_hardware(result):
    found = [each for each in check_up.check_disk(result.get("disks")) if each[0] != "good"]
    found += [("bad", f"A part of this computer is very hot: {each['sensor']}, {each['celsius']} °C.", "Turn it off, let it cool down and clean the air openings. If it happens again, have the fan looked at.") for each in result.get("temperatures", []) if each.get("health") == "warning"]
    return found or [("good", "No part of this computer reports a fault.", "")]


def add_pages(window, tabs):
    """Each of these names is also used by the catalogue and by Paksa AI's advice."""
    from audio_diagnostics import collect_audio, format_audio
    from device_doctor import bluetooth_pairing_guidance, diagnose_devices, format_device_diagnostics, printer_setup_guidance, scanner_setup_guidance
    from device_recovery import diagnose_device_status
    from display_diagnostics import collect_display, format_display
    from hardware_diagnostics import collect_hardware, format_hardware
    from driver_review import collect_driver_review, format_driver_review, judge_driver_review
    from network_diagnostics import format_diagnostics, run_diagnostics
    from package_diagnostics import collect_package_health, format_package_health
    from performance import startup_entries
    from power_diagnostics import collect_power, format_power
    from startup_diagnostics import collect_startup, format_startup
    icon = QIcon.fromTheme; place = lambda name: lambda _result: open_from_catalogue(window, name)

    def guided(title, guidance, part, name):
        """First says what to do, then opens the settings."""
        def work(result): QMessageBox.information(window, title, guidance(result.get(part, {})).split("\n", 1)[1].strip()); open_from_catalogue(window, name)
        return work
    page = lambda *parts, **more: looks.middle(Check(*parts, **more))
    made = page("Internet and network", "Looks at Wi-Fi or cable, VPN, router, website names and the way to the internet. It asks your router and one address on the internet, and reads no passwords.", run_diagnostics, format_diagnostics, {"network": check_up.check_network}, more=[("Network settings", place("Wi-Fi and network"))])
    tabs.addTab(made, icon("network-wired"), "Network Diagnostics")
    def format_devices(result):
        report = format_device_diagnostics(result)
        structured = diagnose_device_status(result)
        if structured["diagnoses"]:
            report += "\n\nLIKELY CAUSES (WITH EVIDENCE)"
            checks = {item["id"]: item for item in structured["checks"]}
            for diagnosis in structured["diagnoses"]:
                evidence = [checks[key]["evidence"] for key in diagnosis["evidence"] if key in checks]
                report += "\n  {} · {} confidence".format(diagnosis["id"].replace("_", " ").capitalize(), diagnosis["confidence"])
                report += "\n    " + diagnosis["explanation"]
                report += "\n    Evidence: " + "; ".join(evidence)
        return report

    made = page("Printer, scanner and Bluetooth", "Looks at the print service, printers that are connected or stopped, scanners and Bluetooth. Looking for network printers takes up to half a minute.", diagnose_devices, format_devices,
                {"printer": lambda r: check_up.check_printer(r.get("printers")), "bluetooth": lambda r: check_up.check_bluetooth(r.get("bluetooth")), "scanner": lambda r: check_up.check_scanner(r.get("scanners"))},
                more=[("Add a printer", guided("Add a printer", printer_setup_guidance, "printers", "Add a printer")), ("Set up a scanner", guided("Set up a scanner", scanner_setup_guidance, "scanners", "Scan a document")), ("Connect Bluetooth", guided("Connect a Bluetooth device", bluetooth_pairing_guidance, "bluetooth", "Bluetooth"))])
    tabs.addTab(made, icon("printer"), "Device Doctor")
    made = page("Sound", "Looks at the sound service, speakers, headphones and microphones, and which of them is in use. It never listens or records.", collect_audio, format_audio, {"sound": check_up.check_sound}, more=[("Sound settings", place("Sound"))])
    tabs.addTab(made, icon("audio-card"), "Audio Diagnostics")
    made = page("Screens and graphics", "Looks at connected screens, their size and speed, and the driver of the graphics chip.", collect_display, format_display, {"screen": check_up.check_screen}, more=[("Screen settings", place("Screens"))])
    tabs.addTab(made, icon("video-display"), "Display Diagnostics")
    made = page("Disk, heat, memory and USB", "Looks at the health of disks, temperatures, fans, processor, memory, cameras and USB devices.", collect_hardware, format_hardware, {"hardware": judge_hardware})
    tabs.addTab(made, icon("computer"), "Hardware Diagnostics")
    made = page("Intelligent Device Manager", "Reviews existing PCI and USB driver binding, distribution driver recommendations and local firmware inventory without installing or changing anything.", collect_driver_review, format_driver_review, {"drivers": judge_driver_review}, more=[("Hardware details", place("Hardware diagnostics")), ("Device Doctor", place("Device Doctor")), ("Additional Drivers", place("Hardware drivers"))])
    tabs.addTab(made, icon("computer"), "Intelligent Device Manager")
    made = page("Battery and power", "Looks at how much the battery still holds compared with a new one, the charger and the power plan.", collect_power, format_power, {"battery": check_up.check_battery})
    tabs.addTab(made, icon("battery"), "Battery & Power")
    made = page("Start of the computer", "Looks at how long the last start took, what was slow and what did not start.", lambda: collect_startup(startup_entries()), format_startup, {"startup": check_up.check_startup}, more=[("Apps that start by themselves", place("Apps that start by themselves")), ("Secure Startup Repair", place("Secure Startup Repair"))])
    tabs.addTab(made, icon("system-reboot"), "Startup Diagnostics")
    made = page("Installed software", "Looks for installations that were interrupted and parts that are missing. It installs and removes nothing.", collect_package_health, format_package_health, {"software": check_up.check_software}, more=[("Open Discover", place("Get apps"))])
    tabs.addTab(made, icon("plasma-discover"), "Software Diagnostics")
