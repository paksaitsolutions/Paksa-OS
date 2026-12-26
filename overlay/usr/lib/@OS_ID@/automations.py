"""Automations: “when this happens, do that”. The user's own rules, for Daily jobs and Paksa AI.

A rule can only do what stands in STEPS. There are no commands or scripts in it, it opens only apps that belong to the system,
works only on files in the home folder, never overwrites one, and moving a file can be undone in History."""
import contextlib, datetime, fcntl, glob, json, os, re, shutil, subprocess, tempfile, time

OS_ID, OS_NAME = "@OS_ID@", "@OS_NAME@"
HOME = os.path.expanduser("~")
FILE = os.path.join(os.environ.get("XDG_CONFIG_HOME") or f"{HOME}/.config", OS_ID, "automations.json")
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
MOST = 100          # rules
FILES_AT_ONCE = 200  # for each rule and round
KINDS = {"any": ("file", ""), "pdf": ("PDF", "pdf"), "document": ("document", "pdf doc docx odt rtf txt md xls xlsx xlsm ods csv ppt pptx odp epub"),
         "picture": ("picture", "jpg jpeg png gif webp svg bmp tif tiff heic avif"), "media": ("video or song", "mp4 mkv webm mov avi mp3 flac ogg opus wav m4a"),
         "archive": ("archive", "zip 7z rar tar gz tgz xz bz2 zst"), "program": ("program", "deb rpm exe msi appimage run sh jar iso img flatpakref")}
UNFINISHED = (".part", ".crdownload", ".download", ".tmp")
DESKTOPS = ("/usr/share/applications", "/var/lib/flatpak/exports/share/applications")


class Mistake(Exception):
    """Something to tell the user, in plain words."""


# ---------- What a rule can be made of. The window is built from these lists too: (field, what it is, its name, usual value) ----------
WHEN = {
    "time": ("At a time", [("time", "clock", "Time", "09:00"), ("days", "days", "On", list(range(7)))]),
    "file": ("A file arrives in a folder", [("folder", "folder", "Folder", "Downloads"), ("type", KINDS, "Which files", "any"), ("name", "text", "Only if the name contains", "")]),
    "usb": ("A USB drive is connected", [("name", "text", "Only the drive called", "")]),
    "network": ("The computer joins a network", [("name", "text", "Only the network called", "")]),
    "new_network": ("The computer joins a network it never used before", []),
    "battery": ("The battery gets low", [("below", (5, 90), "Below this percentage", 20)]),
    "power": ("The charger", [("state", {"plugged": ("is connected", ""), "unplugged": ("is disconnected", "")}, "What happens", "plugged")]),
    "disk": ("The disk gets full", [("below", (1, 50), "Less free than this percentage", 10)]),
    "login": ("I log in", []),
}
STEPS = {
    "notify": ("Tell me", [("text", "text", "Message", "")]),
    "open": ("Open an app", [("app", "app", "App", "")]),
    "show": ("Open a folder", [("folder", "folder", "Folder", "Documents")]),
    "scan": ("Check the file for viruses", []),
    "move": ("Move the file", [("folder", "folder", "To the folder", "Documents"), ("sort", {"": ("no folders inside", ""), "year": ("a folder for each year", ""), "month": ("a folder for each month", "")}, "Sorted into", "")]),
    "copy": ("Copy the file", [("folder", "folder", "To the folder", "Documents")]),
    "rename": ("Put the date before the file's name", []),
    "pdf": ("Make a PDF of the file", []),
    "backup": ("Back up my files", []),
    "sort": ("Sort Downloads into folders", []),
    "check": ("Check the computer, and tell me if something is wrong", []),
    "power": ("Change the power mode", [("mode", {"power-saver": ("save power", ""), "balanced": ("balanced", ""), "performance": ("best speed", "")}, "Mode", "power-saver")]),
    "look": ("Change the colours", [("mode", {"dark": ("dark", ""), "light": ("light", "")}, "Colours", "dark")]),
    "volume": ("Set the volume", [("percent", (0, 100), "Percentage", 30)]),
    "lock": ("Lock the screen", []),
}
ONLY = {"": "always", "plugged": "only while the charger is connected", "unplugged": "only while it runs on the battery", "work": "only from Monday to Friday", "weekend": "only on Saturday and Sunday"}
OWN = {"Downloads": "DOWNLOAD", "Documents": "DOCUMENTS", "Pictures": "PICTURES", "Music": "MUSIC", "Videos": "VIDEOS", "Desktop": "DESKTOP"}
NEEDS_FILE = {"scan", "move", "copy", "rename", "pdf"}

READY = [  # name, explanation, rule
    ("Check every download for viruses", "An infected file goes to the Trash, and you get a message.", {"when": {"kind": "file", "folder": "Downloads"}, "do": [{"kind": "scan"}]}),
    ("Back up when I connect my drive", "Connect your backup drive and the rest goes by itself.", {"when": {"kind": "usb"}, "do": [{"kind": "backup"}]}),
    ("File my invoices", "PDFs with “invoice” in the name go to Documents, one folder for each year.", {"when": {"kind": "file", "folder": "Downloads", "type": "pdf", "name": "invoice"}, "do": [{"kind": "move", "folder": "Documents/Invoices", "sort": "year"}]}),
    ("Sort my pictures by month", "New pictures in Downloads go to Pictures.", {"when": {"kind": "file", "folder": "Downloads", "type": "picture"}, "do": [{"kind": "move", "folder": "Pictures", "sort": "month"}]}),
    ("Save power when the battery is low", "Below 25% it switches to saving power and tells you.", {"when": {"kind": "battery", "below": 25}, "do": [{"kind": "power", "mode": "power-saver"}, {"kind": "notify", "text": "The battery is getting low. Power saving is on."}]}),
    ("Normal speed when the charger is connected", "Goes back from saving power by itself.", {"when": {"kind": "power", "state": "plugged"}, "do": [{"kind": "power", "mode": "balanced"}]}),
    ("Warn me on an unknown network", "For cafés, hotels and airports.", {"when": {"kind": "new_network"}, "do": [{"kind": "notify", "text": "This network is new. Don't accept warnings about certificates, and use Safe banking for your bank."}]}),
    ("Check my computer every Monday", "You only hear from it if something is wrong.", {"when": {"kind": "time", "time": "10:00", "days": [0]}, "do": [{"kind": "check"}]}),
    ("Dark colours in the evening", "Every day at 19:00.", {"when": {"kind": "time", "time": "19:00", "days": list(range(7))}, "do": [{"kind": "look", "mode": "dark"}]}),
    ("Light colours in the morning", "Every day at 07:00.", {"when": {"kind": "time", "time": "07:00", "days": list(range(7))}, "do": [{"kind": "look", "mode": "light"}]}),
    ("Tell me before the disk is full", "When less than 10% is free.", {"when": {"kind": "disk", "below": 10}, "do": [{"kind": "notify", "text": "The disk is nearly full. Daily jobs → Storage Analyzer shows what takes the space."}]}),
    ("Open my mail when work starts", "Monday to Friday at 09:00.", {"when": {"kind": "time", "time": "09:00", "days": list(range(5))}, "do": [{"kind": "open", "app": "org.gnome.Evolution"}]}),
]


# ---------- Checking. The file is treated like typed text, because every program of this user can write to it ----------
def place(folder):
    """A folder in the home folder as a full path. Hidden folders and links that lead out of it are refused."""
    first, slash, rest = os.path.normpath(str(folder)).partition("/")
    if first in OWN and not os.path.isdir(f"{HOME}/{first}"):  # the folders have other names in other languages
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            other = subprocess.run(["xdg-user-dir", OWN[first]], capture_output=True, text=True, timeout=5).stdout.strip()
            if os.path.isdir(other) and os.path.realpath(other) != os.path.realpath(HOME): folder = other + slash + rest
    path = os.path.normpath(os.path.join(HOME, str(folder)))
    real, home = os.path.realpath(path), os.path.realpath(HOME)
    if os.path.commonpath([real, home]) != home or real == home: raise Mistake("Choose a folder inside your home folder.")
    if any(part.startswith(".") for part in os.path.relpath(real, home).split("/")): raise Mistake("Hidden folders can’t be used.")
    return real


def app_file(app):
    """Only apps that belong to the system: a program that got in cannot start itself this way."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,120}", str(app)): return None
    return next((p for p in (f"{d}/{app}.desktop" for d in DESKTOPS) if os.path.isfile(p)), None)


def apps():
    """[(id, name)] of the installed apps that show in the menu."""
    found = {}
    for folder in reversed(DESKTOPS):
        for path in glob.glob(f"{folder}/*.desktop"):
            try:
                with open(path, encoding="utf-8", errors="replace") as f: head = f.read(60_000).partition("\n[Desktop Action")[0]
            except OSError: continue
            get = lambda key: (re.search(rf"^{key}\s*=\s*(.+)$", head, re.M) or ["", ""])[1].strip()
            if get("Name") and get("Exec") and "true" not in (get("NoDisplay").lower(), get("Hidden").lower()) and get("Type") == "Application": found[os.path.basename(path)[:-8]] = get("Name")
    return sorted(found.items(), key=lambda x: x[1].casefold())


def _part(part, table, what):
    if not isinstance(part, dict) or part.get("kind") not in table: raise Mistake(f"The rule has an unknown {what}.")
    clean = {"kind": part["kind"]}
    for field, sort, label, usual in table[part["kind"]][1]:
        value = part.get(field, usual)
        if sort == "clock": ok = isinstance(value, str) and bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value))
        elif sort == "days": value = sorted(set(value)) if isinstance(value, list) and all(type(d) is int and 0 <= d <= 6 for d in value) else []; ok = bool(value)
        elif sort == "folder":
            if not isinstance(value, str) or not value.strip() or len(value) > 300 or "\0" in value: raise Mistake("Choose a folder.")
            value = os.path.relpath(place(value), os.path.realpath(HOME)); ok = True
        elif sort == "app":
            if not value: raise Mistake("Choose an app to open.")
            ok = bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,120}", str(value)))
        elif sort == "text": value = " ".join(str(value).split())[:200]; ok = bool(value) or field != "text"
        elif isinstance(sort, tuple): ok = type(value) is int and sort[0] <= value <= sort[1]
        else: ok = value in sort
        if not ok: raise Mistake("Type a message." if field == "text" else f"“{label}” is not filled in correctly.")
        clean[field] = value
    return clean


def checked(rule):
    """The rule with only what is allowed in it, or a Mistake that says what to change."""
    if not isinstance(rule, dict): raise Mistake("This is not a rule.")
    when = _part(rule.get("when"), WHEN, "event"); steps = rule.get("do")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 6: raise Mistake("Choose one to six things to do.")
    steps = [_part(s, STEPS, "step") for s in steps]
    if when["kind"] != "file" and any(s["kind"] in NEEDS_FILE for s in steps): raise Mistake("Moving, checking or changing a file is only possible in a rule about files that arrive.")
    if when["kind"] == "file":
        for s in steps:
            if (s["kind"] == "copy" or s["kind"] == "move" and not s["sort"]) and place(s["folder"]) == place(when["folder"]): raise Mistake("The file is already in that folder. Choose another one.")
    only = rule.get("only", ""); number, since = (rule[k] if type(rule.get(k)) is int and rule[k] > 0 else int(time.time() * 1000) for k in ("id", "since"))
    return {"id": number, "since": since, "on": rule.get("on", True) is True, "when": when, "only": only if only in ONLY else "", "do": steps}


def load():
    """The rules that are in order. Anything damaged is left out."""
    try:
        with open(FILE, encoding="utf-8") as f: found = json.load(f)
    except (OSError, ValueError): return []
    good, seen = [], set()
    for rule in found[:MOST] if isinstance(found, list) else []:
        try: rule = checked(rule)
        except (Mistake, ValueError, TypeError): continue
        if rule["id"] not in seen: seen.add(rule["id"]); good.append(rule)
    return good


@contextlib.contextmanager
def changing():
    """Reads the rules, lets the caller change them and saves them. The window and Paksa AI may both do this."""
    folder = os.path.dirname(FILE); os.makedirs(folder, mode=0o700, exist_ok=True)
    with open(f"{folder}/automations.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX); rules = load(); yield rules
        if len(rules) > MOST: raise Mistake(f"There can be at most {MOST} automations.")
        fd, new = tempfile.mkstemp(dir=folder)
        with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(rules, f, ensure_ascii=False, indent=1); f.flush(); os.fsync(f.fileno())
        os.replace(new, FILE)


def put(rule):
    """Adds a rule, or replaces the one with the same number. It counts from now on: not for files and times before."""
    given = rule; rule = checked({**rule, "since": int(time.time() * 1000)})
    with changing() as rules:
        while rule["id"] in {r["id"] for r in rules} and "id" not in given: rule["id"] += 1
        at = next((i for i, r in enumerate(rules) if r["id"] == rule["id"]), None)
        if at is None: rules.append(rule)
        else: rules[at] = rule
    return rule


def remove(number):
    with changing() as rules: rules[:] = [r for r in rules if r["id"] != number]


def restart(wait=True):
    """The service reads the rules when it starts. After an update of the system it has to be read anew itself."""
    p = subprocess.Popen(["sh", "-c", f"systemctl --user daemon-reload; systemctl --user restart {OS_ID}-jobs.service"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    if wait: p.wait()


# ---------- In plain words ----------
def on_days(days):
    return "every day" if len(days) == 7 else "from Monday to Friday" if days == [0, 1, 2, 3, 4] else "on Saturday and Sunday" if days == [5, 6] else "every " + " and ".join(filter(None, [", ".join(DAYS[d] for d in days[:-1]), DAYS[days[-1]]]))


def app_name(app): return dict(apps()).get(app, app.rsplit(".", 1)[-1])


def sentence(rule):
    w, k = rule["when"], rule["when"]["kind"]; named = f" with “{w['name']}” in the name" if w.get("name") else ""
    start = {"time": lambda: f"{on_days(w['days'])} at {w['time']}", "file": lambda: f"when a {KINDS[w['type']][0]}{named} arrives in {w['folder']}",
             "usb": lambda: f"when the USB drive “{w['name']}” is connected" if w["name"] else "when a USB drive is connected", "network": lambda: f"when the computer joins the network “{w['name']}”" if w["name"] else "when the computer joins a network",
             "new_network": lambda: "when the computer joins a network it never used before", "battery": lambda: f"when the battery is below {w['below']}%", "power": lambda: "when the charger is " + ("connected" if w["state"] == "plugged" else "disconnected"),
             "disk": lambda: f"when less than {w['below']}% of the disk is free", "login": lambda: "when I log in"}[k]()
    steps = [{"notify": lambda: f"tell me “{s['text']}”", "open": lambda: f"open {app_name(s['app'])}", "show": lambda: f"open the folder {s['folder']}", "scan": lambda: "check it for viruses", "pdf": lambda: "make a PDF of it",
              "move": lambda: f"move it to {s['folder']}" + (f", {STEPS['move'][1][1][1][s['sort']][0]}" if s["sort"] else ""), "copy": lambda: f"copy it to {s['folder']}", "rename": lambda: "put the date before its name", "backup": lambda: "back up my files",
              "sort": lambda: "sort Downloads into folders", "check": lambda: "check the computer and tell me if something is wrong", "power": lambda: f"set the power mode to {STEPS['power'][1][0][1][s['mode']][0]}",
              "look": lambda: f"switch to {s['mode']} colours", "volume": lambda: f"set the volume to {s['percent']}%", "lock": lambda: "lock the screen"}[s["kind"]]() for s in rule["do"]]
    text = f"{start}: {', then '.join(steps)}" + (f" ({ONLY[rule['only']]})" if rule["only"] else "") + "."
    return text[0].upper() + text[1:]


# ---------- From plain words ----------
EXAMPLES = ("every Friday at 17:00 back up my files", "when I connect a USB drive, back up my files", "when a PDF with invoice in the name arrives in Downloads, move it to Documents/Invoices",
            "when the battery is below 20%, save power", "every day at 7 pm switch to dark colours", "when I log in, open Firefox")


def _time(words):
    m = re.search(r"\bat (\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|o['’]?clock)?(?![\d%])", words)
    if m:
        hour, minute = int(m[1]), int(m[2] or 0)
        if m[3] in ("am", "pm"):
            if not 1 <= hour <= 12: raise Mistake(f"“{m[0].strip()}” is not a time. Write it like 17:00 or 5 pm.")
            hour = hour % 12 + (12 if m[3] == "pm" else 0)
        if hour > 23 or minute > 59: raise Mistake(f"“{m[0].strip()}” is not a time. Write it like 17:00 or 5 pm.")
        return f"{hour:02d}:{minute:02d}", words[:m.start()] + " " + words[m.end():]
    for word, clock in (("noon", "12:00"), ("midnight", "00:00"), ("morning", "08:00"), ("evening", "19:00"), ("night", "22:00")):
        if m := re.search(rf"\b(?:at |in the |every )?{word}\b", words): return clock, words[:m.start()] + (" every day " if m[0].startswith("every") else " ") + words[m.end():]
    return None, words


def _days(words):
    names = [d.lower() for d in DAYS]; found = sorted({names.index(m) for m in re.findall(rf"\b({'|'.join(names)})s?\b", words)})
    if found:
        if re.search(r"\bmonday (?:to|till|until|through) friday\b", words): return list(range(5)), re.sub(r"\b(?:from |every )?monday (?:to|till|until|through) friday\b", " ", words)
        one = rf"(?:{'|'.join(names)})s?"; return found, re.sub(rf"\b(?:every |each |on )?{one}(?:(?:\s*,\s*|\s+and\s+|\s*,\s*and\s+){one})*\b", " ", words, count=1)
    for pattern, days in ((r"(?:every |each |on )?(?:weekdays?|work(?:ing)?[ -]?days?)", list(range(5))), (r"(?:every |each |on |at )?(?:the )?weekends?", [5, 6]), (r"every ?day|each day|daily", list(range(7)))):
        if re.search(rf"\b(?:{pattern})\b", words): return days, re.sub(rf"\b(?:{pattern})\b", " ", words, count=1)
    return None, words


def _folder(text):
    """“my documents/Tax 2026” → Documents/Tax 2026"""
    text = re.sub(r"^(?:my |the )+", "", text.strip(" “”\"'.,")); text = re.sub(r"^folder ", "", re.sub(r"\s+folder$", "", text, flags=re.I), flags=re.I)
    if not text or len(text) > 120: return None
    if text.startswith("~/"): text = text[2:]
    elif text.startswith("/"): return text  # refused later, unless it is in the home folder
    first, slash, rest = text.partition("/"); known = {n.lower(): n for n in OWN}
    first = known.get(first.lower(), first)
    return first + slash + rest if first in known.values() else f"Documents/{first}{slash}{rest}"


def _step(text, plain):
    """One thing to do. text keeps capitals, plain is the same in small letters."""
    m = lambda pattern: re.fullmatch(pattern, plain)
    if m(r"(?:make (?:a )?)?back ?up(?: (?:my |the |all )*(?:files|documents|computer|data))?|run (?:my |the |a )?backup|start (?:my |the |a )?backup"): return {"kind": "backup"}
    if m(r"(?:sort|tidy|clean|organi[sz]e)(?: up)? (?:my |the )?downloads?(?: folder)?(?: into folders)?"): return {"kind": "sort"}
    if m(r"(?:check|scan) (?:it|them|the file|this|every file)(?: for viruses| for malware)?|(?:virus )?scan(?: it)?"): return {"kind": "scan"}
    if m(r"(?:check|test|examine) (?:my |the |this )?(?:computer|pc|laptop|system)(?: for (?:problems|errors|faults))?(?: and tell me if something is wrong)?"): return {"kind": "check"}
    if m(r"(?:make|create|convert (?:it )?to) (?:a )?pdf(?: (?:of|from) it)?|convert it (?:in)?to (?:a )?pdf"): return {"kind": "pdf"}
    if m(r"(?:put|add) the date (?:before|to|in front of) (?:its|the)(?: file['’]?s)? name|rename it with the date"): return {"kind": "rename"}
    if m(r"lock (?:my |the )?(?:screen|computer|pc|laptop)"): return {"kind": "lock"}
    if m(r"(?:save|saving) (?:power|energy|battery|the battery)|(?:turn on |switch to |use )?(?:power|battery|energy)[ -]sav(?:er|ing)(?: mode)?"): return {"kind": "power", "mode": "power-saver"}
    if m(r"(?:use |switch to |turn on )?(?:the )?(?:best|full|high) (?:speed|performance)|(?:use |switch to )?performance mode"): return {"kind": "power", "mode": "performance"}
    if m(r"(?:use |switch to )?(?:the )?(?:balanced|normal)(?: mode| speed| power(?: mode)?)"): return {"kind": "power", "mode": "balanced"}
    if g := m(r"(?:switch to |use |turn on |change to )?(?:the )?(dark|light)(?: (?:mode|colou?rs|theme))"): return {"kind": "look", "mode": g[1]}
    if m(r"mute(?: the sound)?|turn (?:the )?sound off|turn off the sound"): return {"kind": "volume", "percent": 0}
    if (g := m(r"(?:set |turn |change )?(?:the )?volume (?:down |up )?(?:to |at )?(\d{1,3}) ?(?:%|percent)")) and int(g[1]) <= 100: return {"kind": "volume", "percent": int(g[1])}
    if g := re.fullmatch(r"(?:remind me (?:to |that |about )?|tell me (?:that |to )?|notify me (?:that |to )?|warn me(?: that)?\s*|show (?:the )?message )(.*)", text, re.I): return {"kind": "notify", "text": g[1].strip(" “”\"'") or "Your automation says hello"}
    if g := re.fullmatch(r"(move|copy|put|file|save) (?:it|them|the file|this)? ?(?:in|into|to|under) (.+?)(,? (?:sorted )?(?:by|per) (?:year|month))?", text, re.I):
        folder = _folder(g[2]); step = {"kind": "copy" if g[1].lower() == "copy" else "move", "folder": folder}
        if g[3] and step["kind"] == "move": step["sort"] = "year" if "year" in g[3].lower() else "month"
        return step if folder else None
    if g := re.fullmatch(r"(?:open|start|launch|show) (?:the |my )?(.+)", text, re.I):
        wanted = g[1].strip(" “”\"'").lower()
        if re.fullmatch(r"(?:documents|downloads|pictures|music|videos|desktop)(?:/.+)?(?: folder)?|.+ folder", wanted): return {"kind": "show", "folder": _folder(g[1])}
        usual = {"mail": "org.gnome.Evolution", "email": "org.gnome.Evolution", "e-mail": "org.gnome.Evolution", "browser": "firefox", "files": "org.kde.dolphin", "calculator": "org.kde.kcalc", "spreadsheet": "libreoffice-calc", "writer": "libreoffice-writer"}
        installed = apps(); app = usual.get(wanted) if usual.get(wanted) in dict(installed) else None
        app = app or next((i for i, name in installed if name.lower() == wanted), None) or next((i for i, name in installed if name.lower().startswith(wanted) or wanted in name.lower().split()), None)
        if not app: raise Mistake(f"No installed app is called “{g[1]}”.")
        return {"kind": "open", "app": app}
    return None


def looks_like_rule(text):
    """Whether someone asks for an automation, and not just something about time or files."""
    words = " ".join(str(text).casefold().split())
    return len(words) <= 400 and bool(re.match(r"(?:please )?(?:when|whenever|if|every|each|as soon as|daily|always when)\b", words) or re.search(r"\b(?:every|each) (?:day|weekday|weekend|morning|evening|night|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b.*", words)) and not words.endswith("?")


def from_words(text):
    """A rule from a sentence such as those in EXAMPLES. Raises a Mistake that says which part was not understood."""
    text = " ".join(str(text).split()).strip(" ."); text = re.sub(r"^(?:please |could you |can you )+", "", text, flags=re.I)
    if not 5 <= len(text) <= 400: raise Mistake("Describe it in one sentence, such as “" + EXAMPLES[0] + "”.")
    plain, only = text.lower(), ""
    for pattern, value in ((r",? ?(?:but )?only (?:when|while|if) (?:the charger is connected|(?:it(?:['’]s| is) )?(?:plugged in|charging))", "plugged"), (r",? ?(?:but )?only (?:on|while on|when on) (?:the )?battery", "unplugged"), (r",? ?(?:but )?only (?:on )?(?:weekdays|work(?:ing)? ?days)", "work"), (r",? ?(?:but )?only (?:on |at )?(?:the )?weekends?", "weekend")):
        if m := re.search(pattern, plain): text, only = text[:m.start()] + text[m.end():], value; plain = text.lower()
    when, rest = None, ""
    if m := re.match(r"(?:when(?:ever)?|if|as soon as|always when|every time|each time) ", plain):
        body = text[m.end():]; low = body.lower(); an = r"(?:a |an |my |the |any |new )*"
        for pattern, make in (
            (rf"(?:i )?(?:connect|plug in|insert) {an}(?:usb|backup|external)(?: ?-?(?:stick|drive|disk))?(?: drive| stick)?(?: (?:called|named) [“\"']?([\w .-]+?)[”\"']?)?(?=,| then |: | back | tell | copy | open | show | lock |$)", lambda g: {"kind": "usb", "name": g[1] or ""}),
            (rf"{an}(?:usb|backup|external) ?(?:stick|drive|disk)? is (?:connected|plugged in|inserted)", lambda g: {"kind": "usb"}),
            (rf"{an}battery (?:is |gets |falls |drops |goes )*(?:below|under|less than) (\d{{1,2}}) ?(?:%|percent)?", lambda g: {"kind": "battery", "below": int(g[1])}),
            (rf"{an}battery (?:is |gets )(?:low|nearly empty)", lambda g: {"kind": "battery"}),
            (rf"(?:i )?(?:connect|plug in) {an}(?:charger|power)|{an}charger is (?:connected|plugged in)|it is plugged in", lambda g: {"kind": "power", "state": "plugged"}),
            (rf"(?:i )?(?:disconnect|unplug|remove) {an}(?:charger|power)|{an}charger is (?:disconnected|unplugged|removed)", lambda g: {"kind": "power", "state": "unplugged"}),
            (rf"{an}disk (?:is |gets )(?:nearly |almost )?full|there is little disk space", lambda g: {"kind": "disk"}),
            (r"(?:i |the computer )?(?:join|joins|connect to|connects to|use) (?:a |an )?(?:new|unknown|unfamiliar|strange) (?:wi-?fi|network)(?: network)?", lambda g: {"kind": "new_network"}),
            (r"(?:i |the computer )?(?:join|joins|connect to|connects to) (?:the |my )?(?:wi-?fi|network)(?: network)?(?: (?:called |named )?[“\"']?([\w .-]+?)[”\"']?)?(?=,| then |: |$)", lambda g: {"kind": "network", "name": g[1] or ""}),
            (r"i (?:log|sign) ?(?:in|on)|(?:the computer|it) starts|i start (?:the |my )?computer", lambda g: {"kind": "login"}),
            (rf"{an}(file|pdf|document|picture|photo|image|video|song|archive|zip|program|download|scan|invoice|receipt)s?(?: file)?(?: (?:with|that has|containing) [“\"']?(.+?)[”\"']?(?: in (?:the|its) name)?| (?:called|named) [“\"']?(.+?)[”\"']?)? (?:arrives?|appears?|comes?|lands?|is (?:saved|downloaded|added|put)|are (?:saved|downloaded|added))(?: (?:in|into|to) (?:my |the )?(.+?))?(?=,| then |: | move | copy | scan | check | make | tell | open | put |$)", None)):
            if g := re.match(pattern, body, re.I):
                if make: when = make(g)
                else:
                    what = g[1].lower(); kinds = {"photo": "picture", "image": "picture", "video": "media", "song": "media", "zip": "archive", "download": "any", "file": "any", "scan": "any", "invoice": "any", "receipt": "any"}
                    when = {"kind": "file", "folder": _folder(g[4] or "Downloads"), "type": kinds.get(what, what), "name": (g[2] or g[3] or (what if what in ("invoice", "receipt") else "")).strip()}
                rest = body[g.end():]; break
        if not when: raise Mistake("I did not understand when it should happen. Try: “" + EXAMPLES[2] + "”.")
    else:
        clock, words = _time(plain); days, words = _days(words)
        if not clock and not days: raise Mistake("I did not understand when it should happen. Say a time, such as “every Friday at 17:00”, or start with “when”.")
        when = {"kind": "time", "time": clock or "09:00", "days": days or list(range(7))}
        words = " ".join(words.split()).strip(" ,:"); at = plain.find(words)  # the same words with their capitals
        rest = text[at:at + len(words)] if words and at >= 0 else words
    steps = []; rest = re.sub(r"^(?:[\s,:]+|then\b|and\b|please\b)+", "", rest, flags=re.I).strip(" ,.")
    if not rest: raise Mistake("What should happen then? For example: “" + EXAMPLES[1] + "”.")
    whole = _step(rest, rest.lower()) if re.match(r"(?:remind|tell|notify|warn)\b", rest, re.I) else None
    for piece in [] if whole else re.split(r"\s*(?:,\s*(?:and\s+)?then|,?\s+and then|,?\s+then|,\s*and|\s+and|,)\s+", rest, flags=re.I):
        step = _step(piece.strip(" ,."), piece.strip(" ,.").lower())
        if not step: raise Mistake(f"I did not understand “{piece.strip()}”. I can: " + ", ".join(s[0].lower() for s in STEPS.values()) + ".")
        steps.append(step)
    return checked({"when": when, "do": [whole] if whole else steps, "only": only})


# ---------- Seeing what happens ----------
def read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f: return f.read(4096).strip()
    except OSError: return ""


def charger(root="/sys/class/power_supply"):
    """(whether the charger is connected, the percentage of the battery). None for what the computer does not have."""
    online, level = None, None
    try: names = sorted(os.listdir(root))
    except OSError: names = []
    for n in names:
        kind = read(f"{root}/{n}/type")
        if kind in ("Mains", "USB") and read(f"{root}/{n}/online") in ("0", "1"): online = bool(online) or read(f"{root}/{n}/online") == "1"
        elif kind == "Battery" and read(f"{root}/{n}/scope") != "Device" and level is None and read(f"{root}/{n}/capacity").isdigit():
            level = int(read(f"{root}/{n}/capacity"))
            if online is None and read(f"{root}/{n}/status") in ("Charging", "Full", "Discharging"): online = read(f"{root}/{n}/status") != "Discharging"
    return online, level


def usb_drives():
    try: r = subprocess.run(["lsblk", "-Jo", "NAME,LABEL,UUID,TRAN,FSTYPE"], capture_output=True, text=True, timeout=10); found = json.loads(r.stdout)["blockdevices"]
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired): return None
    out = {}
    def look(d, usb):
        usb = usb or d.get("tran") == "usb"
        if usb and d.get("uuid") and d.get("fstype"): out[d["uuid"]] = d.get("label") or ""
        for c in d.get("children") or []: look(c, usb)
    for d in found: look(d, False)
    return out


def networks(active=True):
    """{number: name} of the networks the computer is on, or of all it remembers."""
    try: r = subprocess.run(["nmcli", "-t", "-e", "yes", "-f", "UUID,TYPE,NAME", "connection", "show", *["--active"] * active], capture_output=True, text=True, timeout=10, env={**os.environ, "LC_ALL": "C.UTF-8"})
    except (OSError, subprocess.TimeoutExpired): return None
    if r.returncode: return None
    rows = [line.split(":", 2) for line in r.stdout.splitlines() if line.count(":") >= 2]
    return {u: re.sub(r"\\(.)", r"\1", n) for u, t, n in rows if t in ("802-11-wireless", "802-3-ethernet", "wifi", "ethernet")}


class Watcher:
    """Notices what changed since the last look. What is already so when it starts is not an event."""
    def __init__(self, low):
        """low: the rules about the battery or the disk that already had their turn."""
        self.power = charger()[0]; self.drives = self.nets = None; self.disks = self.links = ""; self.low, self.sizes, self.again = low, {}, 0

    def look(self, rules, known):
        """The rules whose turn it is. known: the networks used before; it is added to."""
        kinds = {r["when"]["kind"] for r in rules}; events = []
        add = lambda kind, test=lambda w: True: events.extend(r for r in rules if r["when"]["kind"] == kind and test(r["when"]))
        named = lambda w, name: not w["name"] or w["name"].casefold() in name.casefold()
        power, level = charger()
        if power is not None and self.power is not None and power != self.power: add("power", lambda w: (w["state"] == "plugged") == power)
        for r in rules:
            w = r["when"]
            if w["kind"] == "battery" and level is not None:
                self.once(r, level < w["below"] and power is not True, level < w["below"] + 3 and power is not True, events)
            if w["kind"] == "disk":
                s = os.statvfs(HOME); free = 100 * s.f_bavail / max(1, s.f_blocks); self.once(r, free < w["below"], free < w["below"] + 2, events)
        self.power = power
        if "usb" in kinds:
            disks = " ".join(sorted(os.listdir("/sys/class/block"))) if os.path.isdir("/sys/class/block") else ""
            if self.drives is None or disks != self.disks or time.time() < self.again:
                found = usb_drives()
                if found is not None:
                    new = [] if self.drives is None else [found[u] for u in found if u not in self.drives]
                    for name in new: add("usb", lambda w, name=name: named(w, name))
                    if disks != self.disks: self.again = time.time() + 12  # its name can be read a moment later
                    self.drives, self.disks = found, disks
        else: self.drives = None
        if kinds & {"network", "new_network"}:
            links = read("/proc/net/route") + read("/proc/net/if_inet6")
            if self.nets is None or links != self.links:
                found = networks()
                if self.nets is None: known.update(networks(False) or {})  # everything saved so far is known
                if found is not None:
                    new = {} if self.nets is None else {u: n for u, n in found.items() if u not in self.nets}
                    for name in new.values(): add("network", lambda w, name=name: named(w, name))
                    if any(u not in known for u in new): add("new_network")
                    known.update(found); self.nets, self.links = found, links
        else: self.nets = None
        return events

    def once(self, rule, now, still, events):
        """One turn each time it gets low, and not again for one percent up and down."""
        number = str(rule["id"])
        if now and number not in self.low: events.append(rule); self.low[number] = 1
        elif not now and not still: self.low.pop(number, None)

    def files(self, rule, done, now=None):
        """New files for a rule: finished, unchanged since the last look, and not handled before. Only files that came after the rule was made."""
        w, now = rule["when"], now or time.time()
        try:
            with os.scandir(place(w["folder"])) as entries: found = [e for e in entries if e.is_file(follow_symlinks=False) and not e.name.startswith(".")]
        except (OSError, Mistake): return []
        names, out, ends = {e.name for e in found}, [], KINDS[w["type"]][1].split()
        for e in sorted(found, key=lambda e: e.name):
            low = e.name.lower()
            if low.endswith(UNFINISHED) or any(e.name + u in names for u in UNFINISHED) or f".~lock.{e.name}#" in names: continue
            if ends and os.path.splitext(low)[1][1:] not in ends or w["name"] and w["name"].casefold() not in e.name.casefold(): continue
            try: s = e.stat(follow_symlinks=False)
            except OSError: continue
            if s.st_ctime * 1000 < rule["since"] or f"{s.st_ino}-{s.st_mtime_ns}" in done: continue
            size = (s.st_size, s.st_mtime_ns)
            if self.sizes.get((rule["id"], e.path)) != size or now - s.st_ctime < 4: self.sizes[rule["id"], e.path] = size; continue
            self.sizes.pop((rule["id"], e.path), None); out.append(e.path)
            if len(out) >= FILES_AT_ONCE: break
        return out


def allowed(rule, now=None):
    only = rule["only"]; day = datetime.datetime.fromtimestamp(now or time.time()).weekday()
    if only in ("plugged", "unplugged"): online = charger()[0]; return (online is not False) if only == "plugged" else online is False
    return day < 5 if only == "work" else day > 4 if only == "weekend" else True


# ---------- Doing it ----------
def _run(*command, timeout=60):
    try: r = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError: raise Mistake("A part of the system that this needs is not installed.") from None
    except subprocess.TimeoutExpired: raise Mistake("It took too long.") from None
    if r.returncode: print(r.stderr[-500:], flush=True); raise Mistake("The system refused it.")
    return r.stdout


def _start(*command):
    """Opens something that stays when the service stops. KillMode: “gio launch” itself ends at once, and the app must not end with it."""
    _run("systemd-run", "--user", "--collect", "--quiet", "--property=KillMode=process", "--", *command)


def scan(paths):
    """The infected ones. Raises a Mistake if they could not be checked: that must never look like “no virus”."""
    if any(os.path.getsize(p) > 2_000_000_000 for p in paths): raise Mistake("A file of more than 2 GB is too large to check for viruses.")
    try: r = subprocess.run(["clamscan", "--no-summary", "--stdout", "--follow-file-symlinks=0", "--max-filesize=2000M", "--max-scansize=2000M", "--", *paths], capture_output=True, text=True, errors="replace", timeout=1800)
    except (OSError, subprocess.TimeoutExpired): raise Mistake("It could not be checked for viruses.") from None
    if r.returncode == 0: return set()
    if r.returncode == 1: return set(paths) if len(paths) == 1 else {p for p in paths if scan([p])}  # one by one, because a file name can imitate the output
    raise Mistake("It could not be checked for viruses. The virus lists come by themselves once the computer is on the internet." if "No supported database" in r.stdout + r.stderr else "It could not be checked for viruses.")


def mark(path): s = os.stat(path, follow_symlinks=False); return f"{s.st_ino}-{s.st_mtime_ns}"


def back_up(rule):
    """Starts Backup, like its button “Back up now”. Returns False if another USB drive than the one for backups was connected."""
    try:
        with open(os.path.join(os.path.dirname(FILE), "backup.json"), encoding="utf-8") as f: wanted = json.load(f)["uuid"]
    except (OSError, ValueError, KeyError, TypeError): raise Mistake("Backup is not set up yet. Open Backup from the menu and choose a drive.") from None
    if not any(d.get("uuid") == wanted for d in json.loads(_run(f"/usr/bin/{OS_ID}-backup", "--drives"))):
        if rule["when"]["kind"] == "usb" and not rule.get("tried"): return False
        raise Mistake("The drive for your backups is not connected.")
    state = os.path.join(os.environ.get("XDG_STATE_HOME") or f"{HOME}/.local/state", OS_ID); os.makedirs(state, mode=0o700, exist_ok=True)
    with open(f"{state}/backup-now", "w"): pass
    _run("systemctl", "--user", "start", "--no-block", f"{OS_ID}-backup.service"); return True


def _general(s, rule, jobs):
    """A step that has nothing to do with a file. Returns what it did."""
    match s["kind"]:
        case "open":
            file = app_file(s["app"])
            if not file: raise Mistake(f"The app {s['app']} is not installed any more.")
            _start("gio", "launch", file); return f"opened {app_name(s['app'])}"
        case "show": folder = place(s["folder"]); os.makedirs(folder, exist_ok=True); _start("xdg-open", folder); return f"opened {s['folder']}"
        case "backup": return "started the backup" if back_up(rule) else ""
        case "sort": return f"sorted {jobs.count(jobs.sort_downloads(jobs.sort_plan(0)), 'download')}"
        case "check": _run(f"/usr/bin/{OS_ID}-jobs", "--check-up", timeout=300); return "checked the computer"
        case "power": _run("powerprofilesctl", "set", s["mode"]); return "changed the power mode"
        case "look": _run("plasma-apply-lookandfeel", "-a", f"org.{OS_ID}.{s['mode']}"); return f"switched to {s['mode']} colours"
        case "volume": _run("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{s['percent']}%"); return f"set the volume to {s['percent']}%"
        case "lock": _run("gdbus", "call", "--session", "--dest", "org.freedesktop.ScreenSaver", "--object-path", "/ScreenSaver", "--method", "org.freedesktop.ScreenSaver.Lock"); return "locked the screen"


def carry_out(rule, paths, jobs, before=lambda path: None, now=None):
    """Does the steps one after another, for every file. A step that fails ends it for that file.
    jobs: the Daily jobs program, for its history, notifications and own jobs. before: is told about a file just before its turn. Returns the files it copied or made."""
    date = datetime.datetime.fromtimestamp(now or time.time()); moves, did, notes, wrong, infected, made, once = [], [], {}, [], [], [], set()
    paths = paths or [None]; clean = set()
    if paths[0] and rule["do"][0]["kind"] == "scan" and len(paths) > 1:  # reading the virus lists takes long, so do that once
        try: clean = set(paths) - scan(paths)
        except (Mistake, OSError): pass  # each file says what is wrong with it

    def to(path, folder, name):
        os.makedirs(folder, exist_ok=True); target = jobs.free_name(f"{folder}/{name}"); jobs.move(path, target); moves.append((path, target)); return target
    for path in paths:
        start = path
        if path:
            before(path)
            if not os.path.isfile(path): continue  # another rule moved it
        try:
            for i, s in enumerate(rule["do"]):
                kind, done = s["kind"], ""
                if kind == "notify": notes.setdefault(s["text"], []).append(path)
                elif kind not in NEEDS_FILE:
                    if i not in once: once.add(i); done = _general(s, rule, jobs)
                elif kind == "scan":
                    if path not in clean and scan([path]):
                        if not jobs.trash([path], f"Automation, “{os.path.basename(start)}”: found a virus and moved it to the Trash"): os.chmod(path, 0)
                        infected.append(os.path.basename(start)); break
                    done = "no virus found"
                elif kind == "move":
                    inner = {"year": f"/{date:%Y}", "month": f"/{date:%Y-%m}"}.get(s["sort"], ""); path = to(path, place(s["folder"]) + inner, os.path.basename(path)); done = f"moved to {s['folder']}{inner}"
                elif kind == "copy":
                    folder = place(s["folder"]); os.makedirs(folder, exist_ok=True)
                    with tempfile.TemporaryDirectory(dir=folder, prefix=".") as out:
                        shutil.copy2(path, f"{out}/file", follow_symlinks=False); target = jobs.free_name(f"{folder}/{os.path.basename(path)}"); jobs.move(f"{out}/file", target)
                    made.append(target); done = f"copied to {s['folder']}"
                elif kind == "rename":
                    if not re.match(r"\d{4}-\d{2}-\d{2} ", os.path.basename(path)): path = to(path, os.path.dirname(path), f"{date:%Y-%m-%d} {os.path.basename(path)}"); done = "put the date before the name"
                elif kind == "pdf":
                    new = jobs.one_pdf(path)
                    if not new: raise Mistake("No PDF could be made of it. It may be damaged, have a password or be of another kind.")
                    if new != path: made.append(new); path = new; done = "made a PDF"
                if done and done not in did: did.append(done)
        except (Mistake, OSError, ValueError) as e:
            if not isinstance(e, Mistake): print(f"<3>automation: {type(e).__name__}: {e}", flush=True)
            wrong.append((os.path.basename(start) if start else "", str(e) if isinstance(e, Mistake) else "The file could not be moved or read." if start else "Something went wrong."))
    files = [os.path.basename(p) for p in paths if p]; what = "" if not files else f", “{files[0]}”" if len(files) == 1 else f", {len(files)} files"
    if did or moves: jobs.remember("rule", f"Automation{what}: {', '.join(did)}", moves)
    for text, of in notes.items():
        of = [p for p in of if p]; jobs.tell(text, "Automation" if not of else os.path.basename(of[0]) if len(of) == 1 else f"{len(of)} files", (of[0] if len(of) == 1 else os.path.dirname(of[0])) if of else "", stay=True)
    if infected: jobs.tell("A virus was found and removed", f"{', '.join(infected[:5])} is in the Trash. Don’t restore it; empty the Trash.", stay=True)
    if wrong:
        text = "; ".join(f"“{name}”: {why}" if name else why for name, why in wrong[:3]) + (f" And {len(wrong) - 3} more." if len(wrong) > 3 else "")
        jobs.remember("rule", f"Automation could not finish. {text}"); jobs.tell("An automation could not finish", f"{sentence(rule)}\n{text}")
    return made


# ---------- The service ----------
CALM = {"backup", "sort", "check", "look", "power"}  # still useful hours later; locking the screen or a message is not


def session_start():
    """When this login began, in seconds."""
    try: return int(subprocess.run(["systemctl", "--user", "show", "graphical-session.target", "-P", "ActiveEnterTimestamp", "--timestamp=unix"], capture_output=True, text=True, timeout=10).stdout.strip().lstrip("@"))
    except (OSError, ValueError, subprocess.TimeoutExpired): return 0


class Runner:
    def __init__(self, rules, jobs):
        self.rules, self.jobs = sorted((r for r in rules if r["on"]), key=lambda r: r["do"][0]["kind"] != "scan"), jobs  # a check for viruses comes before anything else happens to the file
        self.done = jobs.load(f"{jobs.STATE}/automations-done.json", {}); self.watcher = Watcher(self._part("low")); self.first = True
        self.busy = any(r["when"]["kind"] not in ("time", "login") for r in self.rules)  # whether it has to look every few seconds

    def _part(self, name):
        if not isinstance(self.done.get(name), dict): self.done[name] = {}
        return self.done[name]

    def keep(self): self.jobs.save(f"{self.jobs.STATE}/automations-done.json", self.done)

    def look(self, now=None):
        now = now or time.time(); events, before = [], json.dumps(self.done, sort_keys=True); last, files = self._part("last"), self._part("files")
        ids = {str(r["id"]) for r in self.rules}
        for part in (last, files, self._part("low")):
            for old in set(part) - ids: del part[old]
        if self.first:
            self.first = False; began = session_start()
            if began and self.done.get("login") != began:
                self.done["login"] = began
                if now - began < 600: events += [r for r in self.rules if r["when"]["kind"] == "login" and r["since"] / 1000 < began]
        for r in self.rules:
            if r["when"]["kind"] != "time": continue
            due = self.jobs.last_due(r["when"]["time"], r["when"]["days"], now); before_due = last.get(str(r["id"]), 0)
            if due and due > max(before_due if isinstance(before_due, (int, float)) else 0, r["since"] / 1000):
                last[str(r["id"])] = due
                if now - due < (12 * 3600 if all(s["kind"] in CALM for s in r["do"]) else 1800): events.append((due, r))
        planned = [r for _, r in sorted((e for e in events if isinstance(e, tuple)), key=lambda e: e[0])]
        events = [e for e in events if not isinstance(e, tuple)] + planned + self.watcher.look(self.rules, self._part("networks"))
        if json.dumps(self.done, sort_keys=True) != before: self.keep()  # before doing anything, so that nothing is done twice after a crash
        for r in events:
            if allowed(r, now): self.do(r, [])
        for r in self.rules:
            if r["when"]["kind"] != "file" or not allowed(r, now): continue
            seen = files.get(str(r["id"])); seen = files[str(r["id"])] = seen if isinstance(seen, list) else []
            found = self.watcher.files(r, set(seen))
            if found: self.do(r, found, seen)

    def do(self, rule, paths, seen=None):
        def before(path):
            try: seen.append(mark(path))
            except OSError: return
            del seen[:-5000]; self.keep()
        try: made = carry_out(rule, paths, self.jobs, before)
        except Exception as e: print(f"<3>automation: {type(e).__name__}: {e}", flush=True); return  # the others still run
        for path in made:  # what a rule made or copied must not start it, or one that copies it back, again
            for r in self.rules:
                if r["when"]["kind"] == "file" and (r["id"] == rule["id"] or any(s["kind"] == "copy" for s in r["do"])):
                    try: self._part("files").setdefault(str(r["id"]), []).append(mark(path))
                    except (OSError, AttributeError): pass
        if made: self.keep()
