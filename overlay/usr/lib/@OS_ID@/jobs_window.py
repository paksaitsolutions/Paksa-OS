"""The window of Daily jobs. The work itself is in @OS_ID@-jobs, which gives its functions as “j”."""
import csv, datetime, os, re, shutil, sys, time

from PyQt6.QtCore import QDate, QEvent, QSize, Qt, QTime, QTimer
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QDateEdit, QFileDialog, QFrame, QHBoxLayout, QHeaderView, QLineEdit, QMessageBox, QTimeEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

sys.path.append("/usr/lib/paksa-ai")
import look as looks
import automations, automations_window, checks_window, file_renamer
from automations_window import Pick
from checks_window import Task, open_from_catalogue, start
from performance import cpu_percent, io_rates, performance_advice, process_usage, running_services, snapshot, startup_entries
from storage_tools import scan_storage

BROOM = ("sweeper", "edit-clear-all")  # the second one if the icon theme has no first
OS_ID, OS_NAME = "@OS_ID@", "@OS_NAME@"


def how_often(reminder, days):
    chosen = reminder.get("days", [])
    if reminder.get("date"): return datetime.date.fromisoformat(reminder["date"]).strftime("%d %B %Y")
    return "every day" if len(chosen) == 7 else "Monday to Friday" if chosen == [0, 1, 2, 3, 4] else "every " + " and ".join(days[d] for d in chosen)


def next_time(reminder, now):
    """When it is shown next, or None if that is over."""
    hour, minute = map(int, reminder["time"].split(":")); today = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    for ahead in range(8):
        moment = today + datetime.timedelta(ahead)
        if not reminder.get("date") and moment > now and moment.weekday() in reminder.get("days", []): return moment
    if reminder.get("date"):
        moment = datetime.datetime.fromisoformat(f"{reminder['date']} {reminder['time']}"); return moment if moment > now else None
    return None


def when_words(moment, now):
    days = (moment.date() - now.date()).days; return f"{'today' if days == 0 else 'tomorrow' if days == 1 else moment.strftime('%A') if 1 < days < 7 else moment.strftime('%d %B')} at {moment:%H:%M}"


def short_name(command):
    """/usr/bin/python3 /usr/lib/x/app.py --y  →  app.py"""
    words = command.split(); names = [os.path.basename(w) for w in words if not w.startswith("-")] or [command]
    return names[1] if len(names) > 1 and re.fullmatch(r"(python|perl|ruby|node|bash|sh)[\d.]*", names[0]) and names[1] else names[0].rstrip(":") or command


class Window(QWidget):
    def __init__(self, j, first=""):
        super().__init__(); self.j, self.s = j, j.settings(); self.setWindowTitle("Daily jobs"); self.resize(QSize(1060, 720).boundedTo(QApplication.primaryScreen().availableSize() - QSize(0, 40)))
        self.tabs = tabs = looks.Pages(QIcon.fromTheme("office-calendar"), "Daily jobs"); icon = QIcon.fromTheme
        tabs.addTab(self.jobs_page(), icon("view-calendar-tasks"), "Jobs")
        tabs.addTab(automations_window.page(self, automations.restart), icon("system-run"), "Automations")
        tabs.addTab(self.reminders_page(), icon("appointment-new"), "Reminders")
        tabs.addTab(self.history_page(), icon("view-history"), "History")
        tabs.addSection("THIS COMPUTER")
        tabs.addTab(self.performance_page(), icon("utilities-system-monitor"), "Performance")
        tabs.addTab(self.storage_page(), icon("folder-search"), "Storage Analyzer")
        tabs.addTab(self.renamer_page(), icon("edit-rename"), "Bulk File Renamer")
        tabs.addTab(self.maintenance_page(), icon("drive-harddisk"), "Maintenance")
        tabs.addSection("CHECK A PART")
        checks_window.add_pages(self, tabs)
        tabs.addButton(icon("go-home"), f"{OS_NAME} Center", lambda: start([f"{OS_ID}-center"])); tabs.addButton(icon("paksa-ai"), "Ask Paksa AI", lambda: start(["/usr/bin/python3", "/usr/lib/paksa-ai/paksa_ai.py"]))
        row = QHBoxLayout(self); row.setContentsMargins(0, 0, 0, 0); row.setSpacing(0); row.addWidget(tabs.side); row.addWidget(tabs, 1)
        for keys, by in (("Ctrl+Tab", 1), ("Ctrl+PgDown", 1), ("Ctrl+Shift+Tab", -1), ("Ctrl+PgUp", -1)): QShortcut(QKeySequence(keys), self, lambda by=by: tabs.step(by))
        self.look_text = ""; self.apply_look(); tabs.currentChanged.connect(self.opened); tabs.open(first); self.opened(); tabs.setFocus()

    # ---------- Look ----------
    def apply_look(self):
        """Also when the desktop changes between light and dark."""
        text = looks.style(looks.colours(QApplication.palette()), max(QApplication.font().pointSizeF(), 7))
        if text != self.look_text: self.look_text = text; self.setStyleSheet(text)

    def changeEvent(self, event):
        super().changeEvent(event)
        if hasattr(self, "look_text") and event.type() in (QEvent.Type.PaletteChange, QEvent.Type.ApplicationPaletteChange, QEvent.Type.ApplicationFontChange): QTimer.singleShot(0, self.apply_look)

    def resizeEvent(self, event): super().resizeEvent(event); self.tabs.fit(self.width())

    def opened(self, *_):
        """What a page shows is read when it is opened. Only the page Performance keeps measuring, and only while it can be seen."""
        name = self.tabs.pages[self.tabs.currentIndex()].whole; {"Jobs": self.show_overview, "Reminders": self.show_reminders, "History": self.show_history, "Maintenance": self.show_disk}.get(name, lambda: None)()
        if name == "Performance": self.measure(); self.show_startup(); self.timer.start()
        else: self.timer.stop()

    @staticmethod
    def page(title, about, *buttons):
        """An empty page with its title and buttons: (what scrolls, the layout to fill, the title)"""
        page = QWidget(); box = QVBoxLayout(page); box.setContentsMargins(24, 20, 24, 20); box.setSpacing(10); head = QHBoxLayout(); head.setSpacing(10); name = looks.heading(title); head.addWidget(name, 1); [head.addWidget(b) for b in buttons]; box.addLayout(head)
        if about: box.addWidget(looks.note(about))
        return looks.middle(page), box, name

    def store(self): self.j.save(self.j.CONFIG, self.s); automations.restart(); self.show_overview()
    def ask(self, text): return QMessageBox.question(self, "Daily jobs", text) == QMessageBox.StandardButton.Yes
    def say(self, text): QMessageBox.information(self, "Daily jobs", text)

    # ---------- Jobs ----------
    def jobs_page(self):
        j = self.j; area, box, self.jobs_title = self.page("Let the computer do the chores", "Every job is off until you turn it on. Nothing is overwritten or deleted for good.")
        em = self.fontMetrics().horizontalAdvance("n"); glance = QWidget(); cards = looks.Cards(26 * em); glance.setLayout(cards); box.addWidget(glance); self.glance = {}
        for page, icon, title in (("Automations", "system-run", "Automations"), ("Reminders", "appointment-new", "Next reminder"), ("History", "view-history", "Last done")): card = looks.Card(icon, title, ""); card.clicked.connect(lambda _=False, page=page: self.tabs.open(page)); cards.addWidget(card); self.glance[page] = card
        box.addWidget(looks.section("EVERY DAY OR WEEK"))
        for row in (
            ("sort", "folder-download", "Sort Downloads", "Once a day, moves files from Downloads into folders such as Documents, Pictures and Installers. You can undo it.", "Sort now", self.sort_now,
             self.choice("sort", "days", [(0, "All files"), (1, "Files older than 1 day"), (3, "Files older than 3 days"), (7, "Files older than a week")], "Which files to sort")),
            ("old", "user-trash", "Move old downloads to Trash", "Once a day. You can restore them from Trash.", "Clean now", self.old_now,
             self.choice("old", "days", [(30, "Older than 30 days"), (90, "Older than 90 days"), (180, "Older than 180 days"), (365, "Older than a year")], "Which downloads count as old")),
            ("cache", BROOM, "Clean old application caches", "Once a day, removes old small preview pictures and font and graphics files that apps make again by themselves. Browser, downloads and your own files are never touched.", "Preview and clean", self.cache_now,
             self.choice("cache", "days", [(7, "Older than 7 days"), (14, "Older than 14 days"), (30, "Older than 30 days"), (60, "Older than 60 days"), (90, "Older than 90 days")], "Age of cache files to clean")),
            ("pdf", "application-pdf", "Make PDFs", "Put documents, spreadsheets, presentations or pictures in the folder “Make PDF” in your Documents. Within a minute or two a PDF appears next to them. Text in scans and photos can then be searched and copied. The originals are kept.", "Open folder", self.open_pdf),
            ("report", "x-office-document", "Weekly report", "Writes a document about security, updates, disk space and what the jobs did, and saves it in Reports in your Documents.", "Write now", self.report_now, self.choice("report", "day", list(enumerate(j.DAYS)), "Day of the report"), self.clock())): box.addWidget(self.job(*row))
        box.addStretch(1); return area

    def job(self, key, icon, name, text, action, run, *options):
        switch = looks.Switch(name, self.s[key]["on"])

        def turned(on):
            self.s[key]["on"] = on
            if key == "report" and on: self.s[key]["since"] = time.time()
            if key == "pdf" and on and self.j.pdf_folder(): os.makedirs(self.j.pdf_folder(), exist_ok=True)
            self.store()
        switch.toggled.connect(turned); return looks.Row(icon, name, text, [switch], [*options, looks.push(action, run, about=name)])

    def choice(self, key, field, items, name):
        pick = Pick(items, self.s[key][field], name); pick.currentIndexChanged.connect(lambda _: (self.s[key].__setitem__(field, pick.currentData()), self.store())); return pick

    def clock(self):
        clock = QTimeEdit(QTime.fromString(self.s["report"]["time"], "HH:mm")); clock.setDisplayFormat("HH:mm"); clock.setAccessibleName("Time of the report")
        clock.editingFinished.connect(lambda: clock.time().toString("HH:mm") != self.s["report"]["time"] and (self.s["report"].__setitem__("time", clock.time().toString("HH:mm")), self.store())); return clock

    def show_overview(self):
        if not hasattr(self, "glance"): return
        now = datetime.datetime.now(); rules = automations.load(); on = sum(bool(r["on"]) for r in rules); past = self.j.history(); jobs = sum(self.s[k]["on"] for k in ("sort", "old", "cache", "pdf", "report"))
        soon = min(((moment, r["text"]) for r in self.s["reminders"] if (moment := next_time(r, now))), default=None); self.jobs_title.setText(f"{jobs} of 5 jobs {'is' if jobs == 1 else 'are'} on" if jobs else "Let the computer do the chores")
        self.glance["Automations"].say("system-run", f"{on} of {len(rules)} on" if rules else "None yet. Choose a ready-made one.")
        self.glance["Reminders"].say("appointment-new", f"{soon[1][:60]}, {when_words(soon[0], now)}" if soon else "None planned"); self.glance["History"].say("view-history", past[-1]["text"][:90] if past else "Nothing yet")

    @staticmethod
    def names(paths): return "\n".join("• " + os.path.basename(p) for p in paths[:12]) + (f"\nand {len(paths) - 12} more" if len(paths) > 12 else "")

    def sort_now(self):
        plan = self.j.sort_plan(0)
        if not plan: return self.say("There is nothing to sort in Downloads.")
        if self.ask(f"Sort {self.j.count(len(plan), 'file')} into folders? You can undo this in History.\n\n{self.names([p for p, _ in plan])}"): self.j.sort_downloads(plan); self.tabs.open("History")

    def old_now(self):
        days = self.s["old"]["days"]; paths = self.j.old_downloads(days)
        if not paths: return self.say(f"No download is older than {days} days.")
        if self.ask(f"Move {self.j.count(len(paths), 'old download')} to Trash?\n\n{self.names(paths)}"): self.j.trash(paths); self.show_overview()

    def cache_now(self):
        days = self.s["cache"]["days"]
        try: plan = self.j.cache_plan(days)
        except (OSError, ValueError) as fault: return self.say(f"The old files could not be listed safely, so nothing was changed. ({fault})")
        if not plan: return self.say("No old cache files were found. Nothing was changed.")
        listing = "\n".join("• " + os.path.relpath(item["path"], self.j.HOME) for item in plan[:12]) + (f"\nand {len(plan) - 12} more" if len(plan) > 12 else ""); size = lambda n: self.j.format_bytes(n)
        if not self.ask(f"Remove {self.j.count(len(plan), 'old cache file')} ({size(sum(item['size'] for item in plan))})? Apps make them again when they need them. Documents, downloads, browser profiles and system files are not touched.\n\n{listing}"): return
        removed, freed = self.j.clean_cache(plan, days)
        if removed: self.j.remember("cache", f"Removed {self.j.count(removed, 'old cache file')} ({size(freed)}).")
        self.say(f"Removed {self.j.count(removed, 'cache file')} ({size(freed)})."); self.show_overview(); self.show_disk()

    def open_pdf(self):
        where = self.j.pdf_folder()
        if not where: return self.say("Your Documents folder is missing.")
        os.makedirs(where, exist_ok=True); start(["xdg-open", where])

    def report_now(self): start([f"/usr/bin/{OS_ID}-jobs", "--report"]); self.say("The report is being written. You get a notification when it is ready.")

    # ---------- Reminders ----------
    def reminders_page(self):
        area, box, _ = self.page("Reminders", "A message on your screen, once or again and again. If the computer was off at that time, it comes up to 12 hours later.")
        soon = datetime.datetime.now() + datetime.timedelta(hours=1); self.what = QLineEdit(); self.what.setPlaceholderText("What do you want to be reminded of?"); self.what.setAccessibleName("What do you want to be reminded of?"); self.what.setMaxLength(150); self.what.setObjectName("search")
        self.at = QTimeEdit(QTime(soon.hour, 0)); self.at.setDisplayFormat("HH:mm"); self.at.setAccessibleName("Time"); self.repeat = Pick([(i, t) for i, t in enumerate(["Once", "Every day", "Monday to Friday"] + [f"Every {d}" for d in self.j.DAYS])], 0, "How often")
        self.date = QDateEdit(QDate(soon.year, soon.month, soon.day)); self.date.setCalendarPopup(True); self.date.setMinimumDate(QDate.currentDate()); self.date.setAccessibleName("Date"); self.repeat.currentIndexChanged.connect(lambda i: self.date.setVisible(i == 0))
        card = QFrame(); card.setObjectName("card"); inside = QVBoxLayout(card); inside.setContentsMargins(14, 12, 14, 12); inside.setSpacing(10); inside.addWidget(self.what); inside.addLayout(looks.Flow([self.at, self.repeat, self.date, looks.push("Add", self.add_reminder, main=True, about="Reminder")])); box.addWidget(card)
        self.what.returnPressed.connect(self.add_reminder); self.reminders = QVBoxLayout(); self.reminders.setSpacing(8); box.addLayout(self.reminders); box.addStretch(1); return area

    def show_reminders(self):
        looks.empty(self.reminders); now = datetime.datetime.now(); never = datetime.datetime.max
        for moment, r in sorted(((next_time(r, now) or never, r) for r in self.s["reminders"]), key=lambda pair: pair[0]):
            self.reminders.addWidget(looks.Row("appointment-new", r["text"], f"{r['time']}, {how_often(r, self.j.DAYS)}" + ("  ·  over" if moment is never else f"  ·  next {when_words(moment, now)}" if not r.get("date") else ""), [looks.push("Remove", lambda r=r: self.remove_reminder(r), about=r["text"])]))
        if not self.s["reminders"]: self.reminders.addWidget(looks.Row("appointment-new", "No reminders yet", "Write above what you don't want to forget."))

    def add_reminder(self):
        if not self.what.text().strip(): return self.what.setFocus()
        i = self.repeat.currentIndex(); r = {"id": int(time.time() * 1000), "text": self.what.text().strip(), "time": self.at.time().toString("HH:mm")}
        if i == 0:
            r["date"] = self.date.date().toString("yyyy-MM-dd")
            if datetime.datetime.fromisoformat(f"{r['date']} {r['time']}").timestamp() <= time.time(): return self.say("That time has already passed.")
        else: r["days"] = list(range(7)) if i == 1 else list(range(5)) if i == 2 else [i - 3]
        self.s["reminders"].append(r); self.store(); self.what.clear(); self.show_reminders()

    def remove_reminder(self, gone): self.s["reminders"] = [r for r in self.s["reminders"] if r["id"] != gone["id"]]; self.store(); self.show_reminders()

    # ---------- History ----------
    def history_page(self): area, box, _ = self.page("History", "What the jobs and automations did. Files that were moved can be put back."); self.past = QVBoxLayout(); self.past.setSpacing(8); box.addLayout(self.past); box.addStretch(1); return area

    def show_history(self, most=40):
        looks.empty(self.past); entries = list(reversed(self.j.history())); day = None; icons = {"sort": "folder-download", "old": "user-trash", "cache": BROOM, "pdf": "application-pdf", "report": "x-office-document", "check": "security-high"}
        for e in entries[:most]:
            moment = datetime.datetime.fromtimestamp(e["time"])
            if moment.date() != day: day = moment.date(); self.past.addWidget(looks.section("TODAY" if day == datetime.date.today() else moment.strftime("%A %d %B %Y").upper()))
            can = bool(e["moves"]) and not e.get("undone"); self.past.addWidget(looks.Row(icons.get(e["job"], "system-run"), e["text"], f"{moment:%H:%M}{', put back' if e.get('undone') else ''}", [looks.push("Undo", lambda e=e: self.put_back(e["id"]), about=e["text"])] if can else ()))
        if not entries: self.past.addWidget(looks.Row("view-history", "Nothing yet", "What the jobs do appears here."))
        if len(entries) > most: self.past.addWidget(looks.push(f"Show all {len(entries)}", lambda: self.show_history(len(entries))), 0, Qt.AlignmentFlag.AlignLeft)

    def put_back(self, number):
        put, left = self.j.undo(number); self.show_history(); self.say(f"{self.j.count(put, 'file')} went back." + (f" {self.j.count(left, 'file')} could not, because you changed or moved something since." if left else ""))

    # ---------- Performance ----------
    def performance_page(self):
        area, box, _ = self.page("Performance", "Live, every two seconds. It only measures: nothing is stopped or changed.", looks.push("System Monitor", lambda: open_from_catalogue(self, "What makes the computer busy")))
        em = self.fontMetrics().horizontalAdvance("n"); holder = QWidget(); cards = looks.Cards(21 * em, 10, 4); holder.setLayout(cards); box.addWidget(holder); self.meters = {name: looks.Meter(name) for name in ("Processor", "Memory", "Memory on disk", "Disk")}; [cards.addWidget(m) for m in self.meters.values()]
        self.advice = QVBoxLayout(); self.advice.setSpacing(8); box.addLayout(self.advice); self.said = None; box.addWidget(looks.section("USES THE MOST")); self.programs = self.table("Programs that use the most", ("Program", "Processor", "Memory", "Number"), 8); box.addWidget(self.programs)
        box.addWidget(looks.section("STARTS BY ITSELF")); self.startup = looks.note(""); self.startup.setTextFormat(Qt.TextFormat.PlainText); box.addWidget(self.startup); box.addWidget(looks.push("Choose what starts", lambda: open_from_catalogue(self, "Apps that start by themselves")), 0, Qt.AlignmentFlag.AlignLeft)
        box.addWidget(looks.section("RUNS IN THE BACKGROUND")); box.addLayout(looks.Flow(looks.push(text, lambda user=user: self.show_services(user)) for text, user in (("Show parts of the system", False), ("Show parts of your session", True))))
        self.services = looks.note(""); self.services.setTextFormat(Qt.TextFormat.PlainText); self.services.hide(); box.addWidget(self.services); box.addStretch(1); self.before = None; self.timer = QTimer(self); self.timer.setInterval(2000); self.timer.timeout.connect(self.measure); return area

    def table(self, name, titles, lines=0):
        """A list with columns. lines: as high as this many, without scrolling."""
        t = QTreeWidget(); t.setObjectName("list"); t.setAccessibleName(name); t.setHeaderLabels(titles); t.setRootIsDecorated(False); t.setUniformRowHeights(True); t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection); t.header().setStretchLastSection(False); t.header().setSectionsMovable(False)
        for column in range(len(titles)): t.header().setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents if column else QHeaderView.ResizeMode.Stretch)
        if lines: t.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return t

    def measure(self):
        if self.isMinimized(): return
        try: now = snapshot()
        except (OSError, ValueError, KeyError) as fault: print(f"performance: {fault}", file=sys.stderr); return
        before, self.before = self.before, now; memory, disk, size = now["memory"], now["disk"], self.j.format_bytes; programs = process_usage(before, now)[:8] if before else []
        busy = cpu_percent(before["cpu"], now["cpu"]) if before else 0; read, write = io_rates(before, now) if before else (0, 0)
        self.meters["Processor"].say(f"{busy:.0f}%" if before else "…", busy / 100, f"{os.cpu_count()} cores"); self.meters["Memory"].say(f"{memory['percent']:.0f}%", memory["percent"] / 100, f"{size(memory['available'])} of {size(memory['total'])} free")
        self.meters["Memory on disk"].say(f"{memory['swap_percent']:.0f}%" if memory["swap_total"] else "None", memory["swap_percent"] / 100, f"{size(memory['swap_used'])} of {size(memory['swap_total'])} used" if memory["swap_total"] else "Not set up"); self.meters["Disk"].say(f"{disk['percent']:.0f}%", disk["percent"] / 100, f"{size(disk['free'])} free. Reads {size(read)}/s, writes {size(write)}/s")
        while self.programs.topLevelItemCount() > len(programs): self.programs.takeTopLevelItem(self.programs.topLevelItemCount() - 1)
        for i, p in enumerate(programs):
            item = self.programs.topLevelItem(i)
            if not item: item = QTreeWidgetItem(); self.programs.addTopLevelItem(item); [item.setTextAlignment(c, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter) for c in (1, 2, 3)]
            for c, text in enumerate((short_name(p["name"])[:60], f"{p['cpu_percent']:.1f}%", size(p["rss"]), str(p["pid"]))): item.setText(c, text)
            item.setToolTip(0, p["name"][:300])
        if programs: self.programs.setFixedHeight(self.programs.header().sizeHint().height() + 8 * self.programs.sizeHintForRow(0) + 14)
        said = [a for a in performance_advice(now, programs) if a["level"] != "good"]; titles = [a["title"] for a in said]
        if titles != self.said:  # only when it changes: a screen reader and the mouse would lose their place
            self.said = titles; looks.empty(self.advice); [self.advice.addWidget(looks.Row("security-low" if a["level"] == "warning" else "security-medium", a["title"], a["detail"], state="bad" if a["level"] == "warning" else "warn")) for a in said]

    def show_startup(self): names = sorted({e["name"] for e in startup_entries()}, key=str.casefold); self.startup.setText(", ".join(names[:60]) + (f" and {len(names) - 60} more" if len(names) > 60 else "") if names else "Nothing starts by itself when you log in.")

    def show_services(self, user):
        self.services.setText("Looking…"); self.services.show()
        def found(names, _fault): self.services.setText(", ".join(n.removesuffix(".service") for n in names[:150]) if names else "The list could not be read.")
        Task(lambda: running_services(user=user), self, found)

    # ---------- Storage ----------
    def storage_page(self):
        self.scan_button = looks.push("Choose a folder", self.choose_folder, main=True); self.export_button = looks.push("Export CSV report", self.export_storage_report); self.export_button.setEnabled(False); area, box, self.storage_title = self.page("Find large files and copies", "Looks through a folder that you choose. It never deletes, moves or changes a file.", self.scan_button, self.export_button)
        self.places = QWidget(); cards = looks.Cards(23 * self.fontMetrics().horizontalAdvance("n"), 10, 4); self.places.setLayout(cards); box.addWidget(self.places)
        for icon, name, kind in (("user-home", "Everything of mine", None), ("folder-download", "Downloads", "DOWNLOAD"), ("folder-documents", "Documents", "DOCUMENTS"), ("folder-videos", "Videos", "VIDEOS")): tile = looks.Tile(QIcon.fromTheme(icon), name); tile.clicked.connect(lambda _=False, kind=kind: self.scan(self.j.folder(kind) if kind else self.j.HOME)); cards.addWidget(tile)
        self.scan_result = None; self.scan_about = looks.note(""); self.scan_about.hide(); box.addWidget(self.scan_about); self.found = QWidget(); inside = QVBoxLayout(self.found); inside.setContentsMargins(0, 0, 0, 0); inside.setSpacing(10); self.found.hide(); box.addWidget(self.found)
        self.largest = self.table("Largest files", ("Name", "Folder", "Size")); self.copies = self.table("Files that exist more than once", ("Name", "Copies", "Size of each"))
        for title, table in (("LARGEST FILES", self.largest), ("THE SAME FILE MORE THAN ONCE", self.copies)): table.setMinimumHeight(230); table.itemActivated.connect(lambda item, _c: self.show_file(item)); inside.addWidget(looks.section(title)); inside.addWidget(table)
        self.largest.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch); inside.addWidget(looks.push("Show in its folder", lambda: self.show_file((self.copies if self.copies.hasFocus() else self.last_table()).currentItem())), 0, Qt.AlignmentFlag.AlignLeft); box.addStretch(1); return area

    def export_storage_report(self):
        if not self.scan_result: return self.say("Run a storage scan first.")
        path, _ = QFileDialog.getSaveFileName(self, "Save storage report", os.path.join(self.j.HOME, "storage-report.csv"), "CSV files (*.csv)")
        if not path: return
        rows = [["Paksa OS Storage Report"], ["Folder", self.scan_result["root"]],
                ["Files scanned", self.scan_result["files_scanned"]], ["Total bytes", self.scan_result["total_bytes"]],
                ["Skipped", self.scan_result["skipped"]], ["Scan truncated", "yes" if self.scan_result["truncated"] else "no"],
                [], ["Category", "File", "Size (bytes)", "Duplicate group"]]
        for item in self.scan_result["largest"]:
            rows.append(["Largest file", item["path"], item["size"], ""])
        for index, group in enumerate(self.scan_result["duplicates"], 1):
            for item in group["paths"]:
                rows.append(["Duplicate", item, group["size"], index])
        try:
            # Exclusive creation prevents accidental overwrite, including a race after the save dialog.
            with open(path, "x", encoding="utf-8", newline="") as stream:
                csv.writer(stream).writerows(rows)
        except FileExistsError:
            return self.say("That file already exists. Choose a new filename so the report cannot overwrite your data.")
        except OSError as fault:
            return self.say(f"The report could not be saved. ({fault})")
        self.say(f"Storage report saved to {path}")

    def last_table(self): return self.copies if self.copies.currentItem() and not self.largest.currentItem() else self.largest

    def show_file(self, item):
        path = item and item.data(0, Qt.ItemDataRole.UserRole)
        if not path: return self.say("Choose a file in the list first.")
        start(["dolphin", "--select", path]) if shutil.which("dolphin") else start(["xdg-open", os.path.dirname(path)])

    def choose_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Choose a folder", self.j.HOME)
        if path: self.scan_result = None; self.export_button.setEnabled(False); self.scan(path)

    def scan(self, path):
        if not path: return self.say("This folder is missing.")
        self.scan_result = None; self.export_button.setEnabled(False); self.scan_button.setEnabled(False); self.places.setEnabled(False); self.storage_title.setText("Looking…"); self.scan_about.setText(path); self.scan_about.show(); Task(lambda: scan_storage(path), self, lambda result, fault: self.scanned(path, result, fault))

    def scanned(self, path, result, fault):
        self.scan_button.setEnabled(True); self.places.setEnabled(True); size = self.j.format_bytes; self.storage_title.setText("Find large files and copies"); self.found.setVisible(bool(result))
        if not result: return self.scan_about.setText(f"This folder could not be read. ({fault})")
        self.scan_result = result; self.export_button.setEnabled(True); home = self.j.HOME; short = lambda p: "Home" + p[len(home):] if p == home or p.startswith(home + "/") else p; self.largest.clear(); self.copies.clear()
        wasted = sum(g["size"] * (len(g["paths"]) - 1) for g in result["duplicates"])
        self.scan_about.setText(f"{short(path)}: {self.j.count(result['files_scanned'], 'file')}, {size(result['total_bytes'])}." + (f" Copies take {size(wasted)}." if wasted else "") + (f" {self.j.count(result['skipped'], 'file')} could not be read or is a link." if result["skipped"] else "") + (" There are more files than can be looked at in one go: choose a smaller folder for the rest." if result["truncated"] else ""))
        for f in result["largest"]: self.line(self.largest, (os.path.basename(f["path"]), short(os.path.dirname(f["path"])), size(f["size"])), [f["path"]])
        for g in filter(lambda g: g["size"], result["duplicates"]): self.line(self.copies, (os.path.basename(g["paths"][0]), str(len(g["paths"])), size(g["size"])), g["paths"], short)
        for table, nothing in ((self.largest, "No files"), (self.copies, "No file exists twice")):
            if not table.topLevelItemCount(): table.addTopLevelItem(QTreeWidgetItem([nothing]))

    @staticmethod
    def line(table, texts, paths, short=str):
        item = QTreeWidgetItem(list(texts)); item.setData(0, Qt.ItemDataRole.UserRole, paths[0]); item.setTextAlignment(2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter); [item.setToolTip(c, "\n".join(paths[:12])) for c in range(3)]; table.addTopLevelItem(item)
        if len(paths) > 1: table.setRootIsDecorated(True); [item.addChild(child) for p in paths[:50] if (child := QTreeWidgetItem([short(p)])) and (child.setData(0, Qt.ItemDataRole.UserRole, p) or True)]

    # ---------- Bulk File Renamer ----------
    def renamer_page(self):
        area, box, self.renamer_title = self.page(
            "Rename many files safely",
            "Preview every change before applying it. Paksa only renames regular files in the selected folder; it never recurses into subfolders or overwrites files."
        )
        self.rename_folder = QLineEdit(); self.rename_folder.setReadOnly(True); self.rename_folder.setPlaceholderText("Choose a folder")
        choose = looks.push("Choose folder", self.choose_rename_folder)
        folder_row = QHBoxLayout(); folder_row.addWidget(self.rename_folder, 1); folder_row.addWidget(choose); box.addLayout(folder_row)
        self.rename_find = QLineEdit(); self.rename_find.setPlaceholderText("Text to find (optional)")
        self.rename_replace = QLineEdit(); self.rename_replace.setPlaceholderText("Replace with")
        self.rename_prefix = QLineEdit(); self.rename_prefix.setPlaceholderText("Add to beginning")
        self.rename_suffix = QLineEdit(); self.rename_suffix.setPlaceholderText("Add to end")
        self.rename_number = QLineEdit(); self.rename_number.setPlaceholderText("Optional starting number, e.g. 1")
        for label, field in (("Find", self.rename_find), ("Replace", self.rename_replace),
                             ("Prefix", self.rename_prefix), ("Suffix", self.rename_suffix),
                             ("Number files from", self.rename_number)):
            row = QHBoxLayout(); row.addWidget(looks.note(label), 0); row.addWidget(field, 1); box.addLayout(row)
        self.rename_extensions = QCheckBox("Include file extensions in text replacement")
        self.rename_extensions.setToolTip("Off: keep extensions such as .jpg and .pdf unchanged.")
        box.addWidget(self.rename_extensions)
        actions = QHBoxLayout()
        self.rename_preview_button = looks.push("Preview changes", self.preview_renames, main=True)
        self.rename_apply_button = looks.push("Apply renames", self.apply_renames); self.rename_apply_button.setEnabled(False)
        self.rename_undo_button = looks.push("Undo last rename", self.undo_renames); self.rename_undo_button.setEnabled(False)
        for button in (self.rename_preview_button, self.rename_apply_button, self.rename_undo_button): actions.addWidget(button)
        box.addLayout(actions)
        self.rename_status = looks.note("Choose a folder to begin."); box.addWidget(self.rename_status)
        self.rename_table = self.table("Preview", ("Current name", "New name")); self.rename_table.setMinimumHeight(260)
        self.rename_table.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.rename_table.header().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        box.addWidget(self.rename_table); box.addStretch(1)
        self.rename_plan = None; self.rename_history = []
        return area

    def choose_rename_folder(self):
        path = QFileDialog.getExistingDirectory(self, "Choose folder to rename files in", self.j.HOME)
        if path:
            self.rename_folder.setText(path); self.rename_plan = None
            self.rename_table.clear(); self.rename_apply_button.setEnabled(False)
            self.rename_status.setText("Folder selected. Set a pattern and preview the changes.")

    def preview_renames(self):
        folder = self.rename_folder.text().strip()
        if not folder: return self.say("Choose a folder first.")
        number = self.rename_number.text().strip()
        try:
            number = int(number) if number else None
            plan = file_renamer.build_plan(
                folder, self.rename_find.text(), self.rename_replace.text(),
                self.rename_prefix.text(), self.rename_suffix.text(), number,
                self.rename_extensions.isChecked()
            )
        except (ValueError, OSError, FileExistsError) as exc:
            self.rename_plan = None; self.rename_apply_button.setEnabled(False)
            return self.say(str(exc))
        self.rename_plan = plan; self.rename_table.clear()
        for entry in plan["entries"]:
            self.rename_table.addTopLevelItem(QTreeWidgetItem([entry["name"], entry["new_name"]]))
        self.rename_status.setText(f"{len(plan['entries'])} file(s) will be renamed. Nothing has changed yet.")
        self.rename_apply_button.setEnabled(bool(plan["entries"]))

    def apply_renames(self):
        if not self.rename_plan or not self.rename_plan["entries"]: return
        count = len(self.rename_plan["entries"])
        if not self.ask(f"Rename {count} file(s) in this folder? Existing files will never be overwritten."):
            return
        try:
            self.rename_history = file_renamer.apply_plan(self.rename_plan)
        except (ValueError, OSError, RuntimeError) as exc:
            self.rename_plan = None; self.rename_apply_button.setEnabled(False)
            return self.say(f"No rename was completed safely. Preview again before retrying.\n\n{exc}")
        self.rename_plan = None; self.rename_apply_button.setEnabled(False)
        self.rename_undo_button.setEnabled(bool(self.rename_history))
        self.rename_status.setText(f"Renamed {len(self.rename_history)} file(s). You can undo this operation if the files have not changed.")

    def undo_renames(self):
        if not self.rename_history: return
        if not self.ask(f"Restore the original names of {len(self.rename_history)} file(s)?"):
            return
        try:
            file_renamer.undo_renames(self.rename_history)
        except (ValueError, OSError, RuntimeError) as exc:
            return self.say(f"Undo was stopped to protect changed or conflicting files.\n\n{exc}")
        count = len(self.rename_history); self.rename_history = []
        self.rename_undo_button.setEnabled(False)
        self.rename_status.setText(f"Restored {count} original filename(s).")

    # ---------- Maintenance ----------
    def maintenance_page(self):
        area, box, _ = self.page("Storage and maintenance", ""); self.space = looks.Meter("Your disk"); box.addWidget(self.space)
        box.addWidget(looks.Row(BROOM, "Clean old application caches", "Shows first what would go. Apps make these files again, which may take a moment the next time you open them.", [looks.push("Preview and clean", self.cache_now)]))
        box.addWidget(looks.Row("folder-search", "Find large files and copies", "Shows what takes the space, so that you can decide.", [looks.push("Look", lambda: self.tabs.open("Storage Analyzer"))]))
        box.addWidget(looks.Row("user-trash", "Trash", "Files in the Trash still take space until you empty it.", [looks.push("Open", lambda: start(["dolphin", "trash:/"]), about="Trash")]))
        words = looks.note("Only four folders with files that apps make again are cleaned: small preview pictures, fonts, and two for graphics. Links, locked files and new files are skipped. The system looks after its own temporary files and downloaded packages itself."); words.setObjectName("hint"); box.addWidget(words); box.addStretch(1); return area

    def show_disk(self): disk = shutil.disk_usage(self.j.HOME); used = disk.total - disk.free; size = self.j.format_bytes; self.space.say(f"{size(disk.free)} free", used / disk.total if disk.total else 0, f"{size(used)} of {size(disk.total)} used")


def window(j, first=""):
    app = QApplication(sys.argv[:1]); app.setApplicationName(f"{OS_ID}-jobs"); app.setDesktopFileName(f"{OS_ID}-jobs"); app.setWindowIcon(QIcon.fromTheme("office-calendar", QIcon(f"/usr/share/{OS_ID}/logo.svg")))
    shown = Window(j, first); shown.show(); return app.exec()
